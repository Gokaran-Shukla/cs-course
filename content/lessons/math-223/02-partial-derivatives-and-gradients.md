---
title: "Partial derivatives and gradients"
minutes: 80
objectives:
  - "Compute partial derivatives of functions of several variables, by hand and numerically"
  - "Form the gradient and use it for directional derivatives and the direction of steepest ascent"
  - "Differentiate common vector expressions such as $a^\\top x$, $x^\\top A x$ and $\\lVert Ax - b\\rVert^2$"
  - "Build Jacobians and Hessians, and classify stationary points with the Hessian's eigenvalues"
---

You are standing on a hillside in thick fog. You cannot see the valley, but you can feel the ground
under your feet: it slopes a little to the east and steeply to the north. Which way should you step
to go down as fast as possible? A model with two weights faces the same question about its loss,
and a model with a billion weights faces it in a billion dimensions. The answer is a single vector,
the **gradient**, built from one ordinary derivative per input. This lesson shows how to compute
it, what it means geometrically, and how to differentiate the vector-and-matrix expressions that
machine learning is written in.

## Functions of several variables

Most quantities depend on more than one thing. The loss of a linear model
$\hat y = w_1 x + w_0$ on a dataset depends on both weights, $L(w_0, w_1)$. We write a
function of $n$ variables as $f : \mathbb{R}^n \to \mathbb{R}$, with input vector
$\mathbf{x} = (x_1, \dots, x_n)$. In this module vectors are column vectors (as in math-221),
and you will see $f(\mathbf{x})$ and $f(x_1, \dots, x_n)$ used for the same thing.

You cannot draw a graph in $n + 1$ dimensions, but for $n = 2$ you can draw a **contour plot**,
like the height lines on a hiking map. Each curve is a **level set** $\{\mathbf{x} : f(\mathbf{x})
= c\}$, the points where $f$ has one particular value $c$.

```python run
import numpy as np
import matplotlib.pyplot as plt

f = lambda x, y: x**2 + 3 * y**2          # an elliptical bowl
X, Y = np.meshgrid(np.linspace(-2, 2, 200), np.linspace(-2, 2, 200))
plt.figure(figsize=(5, 4))
cs = plt.contour(X, Y, f(X, Y), levels=[0.5, 1, 2, 4, 6, 8])
plt.clabel(cs)
plt.gca().set_aspect("equal")
plt.title("Level sets of $x^2 + 3y^2$")
plt.show()
print("f(1, 1) =", f(1, 1), " f(0, 0) =", f(0, 0))
```

Where contour lines are close together, the function changes quickly: the hill is steep. This
bowl is steeper in $y$ than in $x$, because $y$ has the coefficient 3.

## Partial derivatives

The simplest way to measure how $f$ changes is to change **one** input and freeze all the others.

:::definition Partial derivative
The **partial derivative** of $f$ with respect to $x_i$ at $\mathbf{x}$ is the ordinary derivative
when every other variable is held constant:

$$
\frac{\partial f}{\partial x_i}(\mathbf{x}) = \lim_{h \to 0}
\frac{f(x_1, \dots, x_i + h, \dots, x_n) - f(x_1, \dots, x_n)}{h}.
$$

Other notations: $f_{x_i}$, $\partial_i f$, and for two variables $f_x$ and $f_y$.
:::

You already know how to compute it: treat the other variables as constants and use the rules from
lesson 1. For $f(x, y) = x^2 y + \sin(xy)$:

* With $y$ held constant, $x^2 y$ is "a constant times $x^2$" and $\sin(xy)$ needs the chain rule
  with inner derivative $y$:
  $\frac{\partial f}{\partial x} = 2xy + y\cos(xy)$.
* With $x$ held constant:
  $\frac{\partial f}{\partial y} = x^2 + x\cos(xy)$.

At $(1, 2)$ these are $4 + 2\cos 2 \approx 3.1677$ and $1 + \cos 2 \approx 0.5839$. Check them with
SymPy and with central differences, nudging one coordinate at a time:

```python run
import numpy as np
import sympy as sp

x, y = sp.symbols('x y')
f = x**2 * y + sp.sin(x * y)
print("df/dx =", sp.diff(f, x), "   df/dy =", sp.diff(f, y))

F = lambda v: v[0]**2 * v[1] + np.sin(v[0] * v[1])
p, h = np.array([1.0, 2.0]), 1e-6
for i, name in enumerate("xy"):
    e = np.zeros(2); e[i] = h              # step along one axis only
    print(f"numerical df/d{name} at (1,2) = {(F(p + e) - F(p - e)) / (2 * h):.6f}")
```

Geometrically, $\frac{\partial f}{\partial x}$ is the slope you feel walking due east, and
$\frac{\partial f}{\partial y}$ the slope walking due north.

**Second partial derivatives** are partials of partials: $f_{xx} = \frac{\partial^2 f}{\partial x^2}$,
$f_{xy} = \frac{\partial}{\partial y}\frac{\partial f}{\partial x}$, and so on. For every function
you will meet in this course (smooth ones), the order does not matter: $f_{xy} = f_{yx}$. This is
**Schwarz's theorem** (also called Clairaut's), and it is why the Hessian below is symmetric.

## The gradient and the direction of steepest ascent

Collect all the partial derivatives into one vector:

:::definition Gradient
The **gradient** of $f : \mathbb{R}^n \to \mathbb{R}$ at $\mathbf{x}$ is the vector

$$
\nabla f(\mathbf{x}) = \begin{pmatrix} \frac{\partial f}{\partial x_1}(\mathbf{x}) \\ \vdots \\
\frac{\partial f}{\partial x_n}(\mathbf{x}) \end{pmatrix}.
$$

The symbol $\nabla$ is read "nabla" or "del". The gradient has the same shape as the input.
:::

The gradient gives the multivariable **linear approximation**: for a small step $\mathbf{h}$,

$$
f(\mathbf{x} + \mathbf{h}) \approx f(\mathbf{x}) + \nabla f(\mathbf{x})^\top \mathbf{h}.
$$

Each coordinate of the step contributes its own partial derivative times its own size, and the
contributions add. (A function for which this approximation holds, with an error much smaller than
$\lVert\mathbf{h}\rVert$, is **differentiable**. Every function built from smooth pieces is.)

Now walk in some direction given by a **unit vector** $\mathbf{u}$ (length 1). The rate of change
of $f$ in that direction, the **directional derivative**, follows from the approximation with
$\mathbf{h} = t\mathbf{u}$:

$$
D_{\mathbf{u}} f(\mathbf{x}) = \lim_{t \to 0} \frac{f(\mathbf{x} + t\mathbf{u}) - f(\mathbf{x})}{t}
= \nabla f(\mathbf{x})^\top \mathbf{u} = \lVert \nabla f \rVert \cos\theta,
$$

where $\theta$ is the angle between $\mathbf{u}$ and the gradient. Read off three facts, all from
$\cos\theta$:

1. **Steepest ascent.** The rate is largest when $\theta = 0$: the gradient points in the direction
   in which $f$ increases fastest, and its length $\lVert\nabla f\rVert$ is that fastest rate.
2. **Steepest descent.** The rate is most negative when $\theta = 180^\circ$, in the direction
   $-\nabla f$. That is the direction a hiker in fog, or gradient descent, should step.
3. **Level sets.** The rate is zero when $\theta = 90^\circ$. Walking along a contour line keeps $f$
   constant, so the gradient is **perpendicular to the level sets**.

```python run
import numpy as np

f = lambda v: v[0]**2 + 3 * v[1]**2
grad = lambda v: np.array([2 * v[0], 6 * v[1]])

p = np.array([1.0, 1.0])
g = grad(p)
print("gradient at (1,1):", g, "  steepest rate:", np.linalg.norm(g))
for deg in range(0, 360, 45):
    u = np.array([np.cos(np.radians(deg)), np.sin(np.radians(deg))])
    print(f"direction {deg:3d} deg: rate {g @ u:7.3f}")
best = np.degrees(np.arctan2(g[1], g[0]))
print(f"the gradient points at {best:.1f} deg")
```

Among the eight compass directions the 45° direction is best (rate $8/\sqrt2 \approx 5.657$), but the
gradient's own direction, at about 71.6°, does better: $\sqrt{40} \approx 6.325$. No direction beats
the gradient.

:::example Which way is downhill?
**Problem.** A robot's battery drain on a hilly site is modelled by
$E(x, y) = x^2 y + \sin(xy)$. It is at $(1, 2)$. Find the direction in which $E$ decreases fastest,
the rate of decrease in that direction, and the rate if the robot instead drives due east.

**Plan.** Compute $\nabla E(1, 2)$; steepest descent is $-\nabla E / \lVert\nabla E\rVert$ with rate
$-\lVert\nabla E\rVert$; east is $\mathbf{u} = (1, 0)$.

**Solution.**

1. From the previous section, $\nabla E(1, 2) = (4 + 2\cos 2,\; 1 + \cos 2) \approx (3.1677, 0.5839)$.
2. Its length is $\sqrt{3.1677^2 + 0.5839^2} \approx 3.221$.
3. Steepest descent direction: $-\nabla E / 3.221 \approx (-0.983, -0.181)$, roughly west and a bit
   south. The rate there is $-3.221$ per unit distance.
4. Due east, $D_{\mathbf{u}} E = \nabla E^\top (1, 0) = 3.1677$: energy use *rises* that way.

```python run
import numpy as np
E = lambda v: v[0]**2 * v[1] + np.sin(v[0] * v[1])
g = np.array([4 + 2 * np.cos(2), 1 + np.cos(2)])
d = -g / np.linalg.norm(g)
print("descent direction:", d.round(3), " rate:", -np.linalg.norm(g).round(4))
t = 1e-6                                         # check by a tiny step along d
print("numerical rate along d:", (E(np.array([1, 2]) + t * d) - E(np.array([1, 2]))) / t)
```

**Check.** A tiny step along the computed direction changes $E$ at rate $-3.221$, matching
$-\lVert \nabla E\rVert$.
:::

## Gradients of vector expressions

Machine learning is written with vectors and matrices, so you need the gradients of a few standard
expressions. You can derive each by writing out the sums and taking partial derivatives, and
then check it numerically. Here $\mathbf{a}, \mathbf{b}$ are constant vectors and $A$ a constant
matrix.

| $f(\mathbf{x})$ | $\nabla f(\mathbf{x})$ | Analogue in one variable |
|---|---|---|
| $\mathbf{a}^\top \mathbf{x}$ | $\mathbf{a}$ | $ax \to a$ |
| $\mathbf{x}^\top \mathbf{x} = \lVert\mathbf{x}\rVert^2$ | $2\mathbf{x}$ | $x^2 \to 2x$ |
| $\mathbf{x}^\top A \mathbf{x}$ | $(A + A^\top)\mathbf{x}$, which is $2A\mathbf{x}$ if $A$ is symmetric | $ax^2 \to 2ax$ |
| $\lVert A\mathbf{x} - \mathbf{b}\rVert^2$ | $2A^\top(A\mathbf{x} - \mathbf{b})$ | $(ax - b)^2 \to 2a(ax - b)$ |

Let us derive the third row, the hardest. Write $\mathbf{x}^\top A\mathbf{x} = \sum_i \sum_j
x_i A_{ij} x_j$. Differentiating with respect to $x_k$, a term contributes when $i = k$ (giving
$A_{kj} x_j$) or when $j = k$ (giving $x_i A_{ik}$):

$$
\frac{\partial}{\partial x_k} \mathbf{x}^\top A \mathbf{x} = \sum_j A_{kj} x_j + \sum_i A_{ik} x_i
= (A\mathbf{x})_k + (A^\top \mathbf{x})_k.
$$

Never trust a matrix-calculus formula you have not checked. A numerical gradient is the check:

```python run
import numpy as np

def num_grad(f, x, h=1e-6):
    g = np.zeros_like(x)
    for i in range(len(x)):
        e = np.zeros_like(x); e[i] = h
        g[i] = (f(x + e) - f(x - e)) / (2 * h)
    return g

rng = np.random.default_rng(0)
A, b, x = rng.normal(size=(4, 3)), rng.normal(size=4), rng.normal(size=3)
M = rng.normal(size=(3, 3))                  # not symmetric

checks = [
    ("x^T M x",      lambda v: v @ M @ v,                  (M + M.T) @ x),
    ("|Ax - b|^2",   lambda v: np.sum((A @ v - b) ** 2),   2 * A.T @ (A @ x - b)),
]
for name, f, formula in checks:
    err = np.max(np.abs(num_grad(f, x) - formula))
    print(f"{name:12s} max difference from the formula: {err:.1e}")
```

Differences around $10^{-9}$ or smaller mean the formula is right; a wrong formula gives
differences of order 1.

:::example Least squares from the gradient
**Problem.** Fit a line $\hat y = w_0 + w_1 x$ to the points $(0, 1), (1, 3), (2, 4), (3, 4)$ by
minimising the squared error $L(\mathbf{w}) = \lVert X\mathbf{w} - \mathbf{y}\rVert^2$.

**Plan.** Put a column of ones and a column of $x$ values into $X$. At a minimum the gradient is
zero (a flat point, as in lesson 1), and the table gives the gradient.

**Solution.**

1. $X = \begin{pmatrix} 1&0\\1&1\\1&2\\1&3 \end{pmatrix}$, $\mathbf{y} = (1, 3, 4, 4)^\top$.
2. $\nabla L = 2X^\top(X\mathbf{w} - \mathbf{y})$. Setting it to zero gives the **normal equations**
   $X^\top X\, \mathbf{w} = X^\top \mathbf{y}$, which you met in math-221.
3. $X^\top X = \begin{pmatrix} 4 & 6 \\ 6 & 14 \end{pmatrix}$ and
   $X^\top \mathbf{y} = (12, 23)^\top$.
4. Solving: $\mathbf{w} = (1.5, 1.0)$, so $\hat y = 1.5 + x$.

```python run
import numpy as np
X = np.array([[1, 0], [1, 1], [1, 2], [1, 3]], dtype=float)
y = np.array([1, 3, 4, 4], dtype=float)
w = np.linalg.solve(X.T @ X, X.T @ y)
print("w from the normal equations:", w)
print("gradient there:", 2 * X.T @ (X @ w - y))
print("numpy lstsq agrees:", np.linalg.lstsq(X, y, rcond=None)[0])
```

**Check.** The gradient at the solution is zero (up to round-off) and `lstsq` gives the same
weights. Is it a minimum rather than a maximum? The next section answers that with the Hessian,
and lesson 6 shows why for this kind of function a zero gradient always means a global minimum.
:::

## Jacobians and Hessians

### The Jacobian: derivatives of vector-valued functions

A function can also *output* a vector, $\mathbf{F} : \mathbb{R}^n \to \mathbb{R}^m$: a layer of a
neural network maps $n$ inputs to $m$ outputs, and a robot arm maps joint angles to a hand position.
Each output $F_i$ has its own gradient. Stack them as rows:

:::definition Jacobian
The **Jacobian** of $\mathbf{F} : \mathbb{R}^n \to \mathbb{R}^m$ is the $m \times n$ matrix
$J$ with entries $J_{ij} = \frac{\partial F_i}{\partial x_j}$. Row $i$ is $\nabla F_i^\top$.
:::

It gives the linear approximation for vector outputs,
$\mathbf{F}(\mathbf{x} + \mathbf{h}) \approx \mathbf{F}(\mathbf{x}) + J\mathbf{h}$, so the Jacobian is
the matrix of the linear map that best approximates $\mathbf{F}$ near $\mathbf{x}$ (math-221's
"matrices as linear maps" in action). For a linear map $\mathbf{F}(\mathbf{x}) = W\mathbf{x}$, the
Jacobian is simply $W$. For the polar-to-Cartesian map $(r, \theta) \mapsto (r\cos\theta,
r\sin\theta)$,

$$
J = \begin{pmatrix} \cos\theta & -r\sin\theta \\ \sin\theta & r\cos\theta \end{pmatrix}.
$$

Jacobians are the building blocks of the chain rule in lesson 3.

### The Hessian: curvature in many directions

For $f : \mathbb{R}^n \to \mathbb{R}$, the **Hessian** $H$ is the $n \times n$ matrix of second
partial derivatives, $H_{ij} = \frac{\partial^2 f}{\partial x_i \partial x_j}$. It is the Jacobian of
the gradient, and it is symmetric by Schwarz's theorem. It gives the **quadratic approximation**

$$
f(\mathbf{x} + \mathbf{h}) \approx f(\mathbf{x}) + \nabla f(\mathbf{x})^\top \mathbf{h}
+ \tfrac12 \mathbf{h}^\top H \mathbf{h}.
$$

At a stationary point ($\nabla f = \mathbf{0}$) the middle term vanishes, so the shape of $f$ nearby
is decided by $\mathbf{h}^\top H \mathbf{h}$. Because $H$ is symmetric it has real eigenvalues and an
orthonormal basis of eigenvectors (math-221), and along an eigenvector with eigenvalue $\lambda$ the
curvature is $\lambda$. This gives the multivariable **second-derivative test**:

| Eigenvalues of $H$ at a stationary point | Conclusion |
|---|---|
| all $> 0$ ($H$ **positive definite**) | local minimum |
| all $< 0$ ($H$ **negative definite**) | local maximum |
| some $> 0$, some $< 0$ | **saddle point**: up in some directions, down in others |
| some $= 0$, rest one sign | inconclusive |

Saddle points are the new feature of several variables. They are everywhere in high dimensions:
for a stationary point of a neural network's loss to be a minimum, a million eigenvalues must all
be positive, and usually some are not.

:::example Classify the stationary points
**Problem.** Find and classify the stationary points of $f(x, y) = x^4 + y^4 - 4xy$.

**Plan.** Solve $\nabla f = \mathbf{0}$, then look at the eigenvalues of the Hessian at each solution.

**Solution.**

1. $\nabla f = (4x^3 - 4y,\; 4y^3 - 4x)$. Setting both to zero: $y = x^3$ and $x = y^3 = x^9$.
2. So $x(x^8 - 1) = 0$, giving real solutions $x \in \{0, 1, -1\}$ and the points $(0,0)$, $(1,1)$,
   $(-1,-1)$.
3. $H = \begin{pmatrix} 12x^2 & -4 \\ -4 & 12y^2 \end{pmatrix}$.
4. At $(0, 0)$: $H = \begin{pmatrix} 0 & -4 \\ -4 & 0\end{pmatrix}$, eigenvalues $\pm 4$: a **saddle**.
5. At $(1, 1)$ and $(-1, -1)$: $H = \begin{pmatrix} 12 & -4 \\ -4 & 12\end{pmatrix}$, eigenvalues
   8 and 16: both **minima**, with $f = 1 + 1 - 4 = -2$.

```python run
import numpy as np
import sympy as sp

x, y = sp.symbols('x y', real=True)
f = x**4 + y**4 - 4 * x * y
grad = [sp.diff(f, v) for v in (x, y)]
H = sp.hessian(f, (x, y))
for sol in sp.solve(grad, (x, y), dict=True):
    if all(val.is_real for val in sol.values()):
        Hn = np.array(H.subs(sol), dtype=float)
        print(f"point ({sol[x]}, {sol[y]}): f = {f.subs(sol)}, Hessian eigenvalues {np.linalg.eigvalsh(Hn)}")
```

**Check.** SymPy finds the same three real points and eigenvalues. Along the line $y = x$ through
the saddle, $f = 2x^4 - 4x^2$ goes *down*; along $y = -x$, $f = 2x^4 + 4x^2$ goes *up*: exactly a
saddle.
:::

:::warning Common mistakes
1. **Forgetting that the other variables are constants.** In $\frac{\partial}{\partial x}(x^2 y)$, $y$
   is a constant factor, so the answer is $2xy$, not $2x$ or $2xy + x^2$.
2. **A non-unit direction.** $D_{\mathbf{u}} f = \nabla f^\top \mathbf{u}$ needs $\lVert
   \mathbf{u}\rVert = 1$. Divide a direction vector by its length first.
3. **$\nabla(\mathbf{x}^\top A\mathbf{x}) = 2A\mathbf{x}$ for non-symmetric $A$.** It is
   $(A + A^\top)\mathbf{x}$. The shortcut is only valid when $A = A^\top$.
4. **Shape errors.** The gradient has the shape of the input. $A^\top(A\mathbf{x} - \mathbf{b})$ has
   the shape of $\mathbf{x}$; $(A\mathbf{x} - \mathbf{b})^\top A$ is the same numbers as a row. When in
   doubt, check shapes in NumPy.
5. **Reading "gradient zero" as "minimum".** In several variables, saddle points are common. Check
   the Hessian's eigenvalues.
6. **Transposing the Jacobian.** Rows are outputs, columns are inputs: $J$ is $m \times n$ for
   $\mathbb{R}^n \to \mathbb{R}^m$.
:::

:::quiz Quick check
- q: 'For $f(x, y) = x e^{y} + y^3$, what is $\partial f / \partial y$ at $(2, 0)$?'
  options: ['$1$', '$2$', '$3$', '$e^0 + 3 = 4$']
  answer: B
  solution: |
    1. Hold $x$ constant: $\frac{\partial}{\partial y}(x e^y) = x e^y$ and $\frac{\partial}{\partial y} y^3 = 3y^2$.
    2. So $\frac{\partial f}{\partial y} = x e^y + 3y^2$.
    3. At $(2, 0)$: $2 \cdot 1 + 0 = 2$: **B**.
    4. A is $\partial f / \partial x = e^y$ at the point. C and D treat $y^3$ as contributing 3 at $y = 0$ or drop the factor $x$.
- q: 'At a point, $\nabla f = (3, 4)$. What is the largest possible directional derivative there?'
  options: ['$3$', '$4$', '$5$', '$7$']
  answer: C
  solution: |
    1. The directional derivative $\nabla f^\top \mathbf{u}$ is largest when $\mathbf{u}$ points along the gradient.
    2. Then it equals $\lVert \nabla f \rVert = \sqrt{9 + 16} = 5$: **C**.
    3. A and B are the rates due east and due north. D adds the components, which corresponds to the non-unit direction $(1, 1)$.
- q: 'What is the gradient of $f(\mathbf{x}) = \mathbf{x}^\top A \mathbf{x}$ for a general (not necessarily symmetric) square matrix $A$?'
  options: ['$2A\mathbf{x}$', '$(A + A^\top)\mathbf{x}$', '$A^\top \mathbf{x}$', '$\mathbf{x}^\top A$']
  answer: B
  solution: |
    1. Writing $f = \sum_{i,j} x_i A_{ij} x_j$ and differentiating by $x_k$ picks up terms with $i = k$ and with $j = k$.
    2. That gives $(A\mathbf{x})_k + (A^\top\mathbf{x})_k$, so $\nabla f = (A + A^\top)\mathbf{x}$: **B**.
    3. A is correct only when $A$ is symmetric. C keeps only one of the two terms. D is a row vector holding one term.
- q: 'At a stationary point, the Hessian has eigenvalues $5$, $2$ and $-0.1$. Which statements are true? Select all that apply.'
  type: multi
  options: ['It is a saddle point', 'It is a local minimum, because most eigenvalues are positive', 'There is a direction in which $f$ decreases as you move away', 'Gradient descent started exactly at this point will not move']
  answer: [A, C, D]
  solution: |
    1. Mixed signs mean a saddle point: A is true and B is false (one negative eigenvalue is enough to rule out a minimum).
    2. Along the eigenvector with eigenvalue $-0.1$, $f$ curves downwards, so C is true.
    3. At a stationary point the gradient is zero, so the update $-\eta \nabla f$ is zero and gradient descent stays put: D is true. (Any tiny perturbation lets it escape along the negative direction.)
:::

## Exercises

:::exercise [easy] A numerical gradient
Write `num_grad(f, x, h=1e-6)` that returns the central-difference gradient of `f` at the NumPy
array `x`, as a float array of the same shape.

```python starter
import numpy as np

def num_grad(f, x, h=1e-6):
    # your code here
    pass
```

```python tests
import numpy as np
g = num_grad(lambda v: v[0]**2 + 3 * v[1]**2, np.array([1.0, 1.0]))
assert np.allclose(g, [2, 6], atol=1e-6), f"expected [2, 6], got {g}"
a = np.array([1.0, -2.0, 0.5])
assert np.allclose(num_grad(lambda v: a @ v, np.zeros(3)), a, atol=1e-8), "gradient of a.x is a"
assert num_grad(lambda v: np.sum(v**2), np.ones(4)).shape == (4,), "same shape as x"
```

:::solution
```python
import numpy as np

def num_grad(f, x, h=1e-6):
    x = np.asarray(x, dtype=float)
    g = np.zeros_like(x)
    for i in range(x.size):
        e = np.zeros_like(x)
        e[i] = h
        g[i] = (f(x + e) - f(x - e)) / (2 * h)
    return g
```
Each component is a one-variable central difference along one axis, which is exactly the
definition of a partial derivative. It costs $2n$ function evaluations for $n$ inputs, which is why
numerical gradients are used to *check* code rather than to train models.
:::
:::

:::exercise [easy] Directional derivative
Write `directional(grad, v)` that returns the rate of change of $f$ in the direction of the
(not necessarily unit) vector `v`, given the gradient `grad` at the point.

```python starter
import numpy as np

def directional(grad, v):
    # your code here
    pass
```

```python tests
import numpy as np
assert abs(directional(np.array([3.0, 4.0]), np.array([3.0, 4.0])) - 5) < 1e-12, "along the gradient: its length"
assert abs(directional(np.array([3.0, 4.0]), np.array([10.0, 0.0])) - 3) < 1e-12, "due east: the x-partial"
assert abs(directional(np.array([3.0, 4.0]), np.array([-4.0, 3.0]))) < 1e-12, "perpendicular: zero"
assert abs(directional(np.array([2.0, 6.0]), np.array([1.0, 1.0])) - 8 / np.sqrt(2)) < 1e-12
```

:::solution
```python
import numpy as np

def directional(grad, v):
    v = np.asarray(v, dtype=float)
    return float(grad @ (v / np.linalg.norm(v)))
```
The formula $\nabla f^\top \mathbf{u}$ needs a unit vector, so we divide by the length first.
Without that, the direction $(10, 0)$ would give 30, a rate ten times too large. The third test is
the "perpendicular to level sets" fact: a direction at right angles to the gradient has rate zero.
:::
:::

:::exercise [medium] Gradient of a quadratic
For $f(\mathbf{x}) = \tfrac12 \mathbf{x}^\top A\mathbf{x} - \mathbf{b}^\top \mathbf{x} + c$, write
`grad_quadratic(A, b, x)` returning $\nabla f(\mathbf{x})$. Your function must be right even when $A$
is **not** symmetric. Then write `minimiser(A, b)` that returns the stationary point for a symmetric
positive definite $A$.

```python starter
import numpy as np

def grad_quadratic(A, b, x):
    # your code here
    pass

def minimiser(A, b):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
A = rng.normal(size=(3, 3)); b = rng.normal(size=3); x = rng.normal(size=3)
f = lambda v: 0.5 * v @ A @ v - b @ v + 7
num = np.array([(f(x + h) - f(x - h)) / 2e-6 for h in np.eye(3) * 1e-6])
assert np.allclose(grad_quadratic(A, b, x), num, atol=1e-6), "must handle non-symmetric A"
S = np.array([[4.0, 1.0], [1.0, 3.0]]); bb = np.array([1.0, 2.0])
xs = minimiser(S, bb)
assert np.allclose(grad_quadratic(S, bb, xs), 0, atol=1e-12), "gradient is zero at the minimiser"
assert np.allclose(xs, [1/11, 7/11]), f"expected [1/11, 7/11], got {xs}"
```

:::hint
Use the table: $\nabla(\mathbf{x}^\top A\mathbf{x}) = (A + A^\top)\mathbf{x}$, so the factor $\tfrac12$
gives $\tfrac12(A + A^\top)\mathbf{x}$. For symmetric $A$, setting the gradient to zero gives a linear
system; use `np.linalg.solve`, not an inverse.
:::

:::solution
```python
import numpy as np

def grad_quadratic(A, b, x):
    return 0.5 * (A + A.T) @ x - b

def minimiser(A, b):
    return np.linalg.solve(A, b)
```
The constant $c$ disappears, $-\mathbf{b}^\top\mathbf{x}$ contributes $-\mathbf{b}$, and the quadratic
term contributes $\tfrac12(A + A^\top)\mathbf{x}$. For symmetric $A$ this is $A\mathbf{x} - \mathbf{b}$,
so the stationary point solves $A\mathbf{x} = \mathbf{b}$: minimising a quadratic and solving a linear
system are the same problem. For the test matrix, $\mathbf{x} = (1/11, 7/11)$ by Cramer's rule
($\det = 11$). Positive definiteness makes it a minimum, by the Hessian test, since the Hessian is $A$.
:::
:::

:::exercise [medium] A numerical Jacobian
Write `num_jacobian(F, x, h=1e-6)` for a function `F` that maps a NumPy vector of length $n$ to one
of length $m$. Return the $m \times n$ Jacobian by central differences.

```python starter
import numpy as np

def num_jacobian(F, x, h=1e-6):
    # your code here
    pass
```

```python tests
import numpy as np
polar = lambda v: np.array([v[0] * np.cos(v[1]), v[0] * np.sin(v[1])])
r, th = 2.0, 0.5
J = num_jacobian(polar, np.array([r, th]))
expected = np.array([[np.cos(th), -r * np.sin(th)], [np.sin(th), r * np.cos(th)]])
assert J.shape == (2, 2) and np.allclose(J, expected, atol=1e-6), "polar map Jacobian"
W = np.arange(6.0).reshape(3, 2)
assert np.allclose(num_jacobian(lambda v: W @ v, np.ones(2)), W, atol=1e-6), "Jacobian of Wx is W"
assert num_jacobian(lambda v: np.array([v.sum()]), np.ones(4)).shape == (1, 4), "shape is m x n"
```

:::hint
Column $j$ of the Jacobian is how *all* outputs change when you nudge input $j$:
$\frac{\mathbf{F}(\mathbf{x} + h\mathbf{e}_j) - \mathbf{F}(\mathbf{x} - h\mathbf{e}_j)}{2h}$. Fill the
matrix one column at a time.
:::

:::solution
```python
import numpy as np

def num_jacobian(F, x, h=1e-6):
    x = np.asarray(x, dtype=float)
    cols = []
    for j in range(x.size):
        e = np.zeros_like(x)
        e[j] = h
        cols.append((np.asarray(F(x + e)) - np.asarray(F(x - e))) / (2 * h))
    return np.column_stack(cols)
```
Nudging one input changes every output, so one pair of evaluations gives a whole **column**. Notice
the cost: $2n$ evaluations of $\mathbf{F}$ however many outputs there are. In lesson 4 you will see
that forward-mode automatic differentiation also builds the Jacobian one column per pass, and
reverse mode builds it one **row** per pass.
:::
:::

:::exercise [hard] The gradient of softmax cross-entropy
A classifier outputs scores $\mathbf{z} \in \mathbb{R}^K$. The **softmax** turns them into
probabilities $p_k = e^{z_k} / \sum_j e^{z_j}$, and the **cross-entropy loss** for the true class
$y$ is $L = -\ln p_y$. Write `loss(z, y)` and `grad(z, y)` (the gradient of $L$ with respect to
$\mathbf{z}$). Both must work for huge scores such as $z = (1000, 0)$ without overflow.

```python starter
import numpy as np

def loss(z, y):
    # your code here
    pass

def grad(z, y):
    # your code here
    pass
```

```python tests
import numpy as np
z = np.array([2.0, -1.0, 0.5]); y = 0
num = np.array([(loss(z + e, y) - loss(z - e, y)) / 2e-6 for e in np.eye(3) * 1e-6])
assert np.allclose(grad(z, y), num, atol=1e-6), "gradient must match a numerical check"
assert abs(loss(np.zeros(4), 2) - np.log(4)) < 1e-12, "equal scores: loss = ln K"
big = np.array([1000.0, 0.0])
assert np.isfinite(loss(big, 1)) and abs(loss(big, 1) - 1000) < 1e-9, "stable for large scores"
assert np.allclose(grad(big, 0), [0, 0]) and np.allclose(grad(big, 1), [1, -1]), "stable gradient"
assert abs(grad(z, y).sum()) < 1e-12, "gradient components sum to zero"
```

:::hint
Expand: $L = -z_y + \ln \sum_j e^{z_j}$. The partial derivative of $\ln\sum_j e^{z_j}$ with respect
to $z_k$ is $p_k$ (chain rule). For stability, subtract $m = \max_j z_j$ from every score first: it
does not change the probabilities, and $\ln\sum_j e^{z_j} = m + \ln\sum_j e^{z_j - m}$.
:::

:::solution
```python
import numpy as np

def _logsumexp(z):
    m = np.max(z)
    return m + np.log(np.sum(np.exp(z - m)))

def loss(z, y):
    return float(_logsumexp(z) - z[y])

def grad(z, y):
    p = np.exp(z - _logsumexp(z))          # softmax, computed stably
    g = p.copy()
    g[y] -= 1.0
    return g
```
Writing $L = \ln\sum_j e^{z_j} - z_y$ and differentiating: the first term gives
$\frac{e^{z_k}}{\sum_j e^{z_j}} = p_k$ and the second gives $-1$ when $k = y$. So
$\nabla L = \mathbf{p} - \mathbf{e}_y$, "predicted minus true", one of the most important formulas
in machine learning. Its components sum to $1 - 1 = 0$. Computing $e^{1000}$ directly overflows to
infinity, but after subtracting the maximum every exponent is $\le 0$, so nothing overflows. This
**log-sum-exp trick** is in every deep-learning library.
:::
:::

:::exercise [hard] Classify with a numerical Hessian
Write `num_hessian(f, x, h=1e-4)` returning the Hessian by finite differences, and
`classify(f, x, tol=1e-3)` that returns `"min"`, `"max"`, `"saddle"` or `"unknown"` for a stationary
point `x`, using the Hessian's eigenvalues (treat $|\lambda| <$ `tol` as zero).

```python starter
import numpy as np

def num_hessian(f, x, h=1e-4):
    # your code here
    pass

def classify(f, x, tol=1e-3):
    # your code here
    pass
```

```python tests
import numpy as np
f = lambda v: v[0]**4 + v[1]**4 - 4 * v[0] * v[1]
H = num_hessian(f, np.array([1.0, 1.0]))
assert np.allclose(H, [[12, -4], [-4, 12]], atol=1e-4), f"Hessian at (1,1), got {H}"
assert classify(f, np.array([1.0, 1.0])) == "min"
assert classify(f, np.array([0.0, 0.0])) == "saddle"
assert classify(lambda v: -(v[0]**2 + 2 * v[1]**2 + v[2]**2), np.zeros(3)) == "max"
assert classify(lambda v: v[0]**4 + v[1]**2, np.zeros(2)) == "unknown", "a zero eigenvalue is inconclusive"
```

:::hint
The mixed partial can be estimated from four points:
$H_{ij} \approx \frac{f(\mathbf{x} + h\mathbf{e}_i + h\mathbf{e}_j) - f(\mathbf{x} + h\mathbf{e}_i - h\mathbf{e}_j)
- f(\mathbf{x} - h\mathbf{e}_i + h\mathbf{e}_j) + f(\mathbf{x} - h\mathbf{e}_i - h\mathbf{e}_j)}{4h^2}$,
which also works when $i = j$ (with step $2h$). Symmetrise the result, then use `np.linalg.eigvalsh`.
:::

:::solution
```python
import numpy as np

def num_hessian(f, x, h=1e-4):
    x = np.asarray(x, dtype=float)
    n = x.size
    E = np.eye(n) * h
    H = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            H[i, j] = (f(x + E[i] + E[j]) - f(x + E[i] - E[j])
                       - f(x - E[i] + E[j]) + f(x - E[i] - E[j])) / (4 * h * h)
    return 0.5 * (H + H.T)

def classify(f, x, tol=1e-3):
    lam = np.linalg.eigvalsh(num_hessian(f, x))
    if np.any(np.abs(lam) < tol):
        return "unknown"
    if np.all(lam > 0):
        return "min"
    if np.all(lam < 0):
        return "max"
    return "saddle"
```
The four-point formula is a central difference of a central difference, so it is second-order
accurate. Rounding errors now scale like $\varepsilon / h^2$, which is why $h = 10^{-4}$ (not $10^{-6}$)
is a sensible step: $10^{-16}/10^{-8} = 10^{-8}$. Symmetrising removes any tiny asymmetry from
round-off, so `eigvalsh` (for symmetric matrices) applies. For $x^4 + y^2$ at the origin the
eigenvalues are 0 and 2; the zero means the quadratic test cannot see the $x^4$ term, so the answer
is "unknown", even though the point is in fact a minimum.
:::
:::

:::summary
- A **partial derivative** $\partial f / \partial x_i$ is an ordinary derivative with all other variables held constant.
- The **gradient** $\nabla f$ collects the partials. It points in the direction of **steepest ascent**, its length is that steepest rate, and it is **perpendicular to level sets**.
- The **directional derivative** in a unit direction $\mathbf{u}$ is $\nabla f^\top \mathbf{u}$; steepest descent is $-\nabla f$.
- Key gradients: $\nabla(\mathbf{a}^\top\mathbf{x}) = \mathbf{a}$, $\nabla(\mathbf{x}^\top A\mathbf{x}) = (A + A^\top)\mathbf{x}$, $\nabla\lVert A\mathbf{x} - \mathbf{b}\rVert^2 = 2A^\top(A\mathbf{x} - \mathbf{b})$. Always check formulas with a numerical gradient.
- The **Jacobian** ($m \times n$, rows are output gradients) is the best linear approximation of a vector function.
- The **Hessian** of second partials is symmetric; at a stationary point, all-positive eigenvalues mean a minimum, all-negative a maximum, mixed signs a **saddle**.
:::
