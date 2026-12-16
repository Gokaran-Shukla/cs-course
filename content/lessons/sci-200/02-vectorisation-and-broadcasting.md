---
title: "Vectorisation and broadcasting"
minutes: 80
objectives:
  - "Replace element-by-element Python loops with whole-array expressions and universal functions"
  - "State the broadcasting rules and predict the shape of any broadcast result"
  - "Use `np.newaxis` (or `None`) to build outer products and pairwise-distance matrices"
  - "Vectorise common loop patterns: conditionals with `np.where`, differences with `np.diff`, running totals with `cumsum`"
  - "Integrate many ordinary differential equations at once by vectorising across an ensemble"
---

You have 2,000 charged particles in a box and you want their total electrostatic energy,
$U = \sum_{i<j} k\, q_i q_j / r_{ij}$. That is about two million pairs. A pair of nested
Python loops computes it in a couple of seconds, which sounds fine until you remember that a
simulation needs it at every one of a hundred thousand time steps. The NumPy version is
four lines long, contains no loop at all, and runs about fifty times faster. The two ideas that
make it possible, **vectorisation** and **broadcasting**, are the heart of scientific Python.
Once you think in them, you will rarely write a numerical loop again.

## Vectorisation: operate on whole arrays

**Vectorisation** means writing an operation on whole arrays instead of on one element at a
time, so that the loop runs inside NumPy's compiled code instead of in the Python interpreter.
You already did it in lesson 1 when you wrote `y = v * np.sin(theta) * t - 0.5 * g * t**2`
with `t` an array.

Arithmetic operators (`+ - * / ** // %`) and comparisons (`< == >=` ...) work **element-wise**
on arrays of the same shape. NumPy also provides **universal functions** (**ufuncs**):
element-wise versions of mathematical functions such as `np.sin`, `np.exp`, `np.log`,
`np.sqrt`, `np.abs`, `np.maximum` and `np.hypot`. Use these, not the `math` module's
versions, which only accept single numbers.

```python run
import numpy as np
import math

x = np.linspace(0, np.pi, 5)
print(np.sin(x))
print(np.exp(-x) * np.cos(3 * x))
print(np.maximum(x, 1.0))          # element-wise max against a number
try:
    math.sin(x)
except TypeError as e:
    print("math.sin fails on arrays:", e)
```

Let's time the difference on a typical job: evaluating a Gaussian on a million points.

```python run
import time
import numpy as np

x = np.linspace(-5, 5, 1_000_000)

t0 = time.perf_counter()
y_loop = np.empty_like(x)
for i in range(x.size):
    y_loop[i] = np.exp(-x[i] ** 2 / 2)
t1 = time.perf_counter()
y_vec = np.exp(-x ** 2 / 2)
t2 = time.perf_counter()

print(f"loop      : {t1 - t0:.3f} s")
print(f"vectorised: {t2 - t1:.4f} s")
print("same answer:", np.allclose(y_loop, y_vec))
```

The loop is slow for the reason lesson 1 gave: each iteration does a Python-level index, a
Python call to `np.exp` on one number and a Python-level store. The vectorised line makes
three passes over contiguous memory in C.

:::note Vectorised is also clearer
`y = np.exp(-x**2 / 2)` reads like the formula on paper. Speed is the headline, but the
smaller, loop-free code is easier to check, which matters just as much in science.
:::

## Broadcasting: when shapes differ

What does `x * 2.0` mean when `x` is an array and `2.0` a single number? NumPy pretends the
number is an array of the same shape as `x`, filled with 2.0, without ever making that
array. This is the simplest case of **broadcasting**: NumPy's rule for combining arrays of
*different* shapes by (virtually) stretching the smaller one.

The full rule compares the shapes **from the right**:

1. If the arrays have different numbers of dimensions, pad the shorter shape with 1s on the
   **left**.
2. Two lengths along an axis are **compatible** if they are equal or one of them is 1.
3. An axis of length 1 is stretched to match the other. If any axis is incompatible, NumPy
   raises `ValueError: operands could not be broadcast together`.

The result's shape is the larger length on each axis. Some examples:

| `A.shape` | `B.shape` | padded `B` | result | |
|---|---|---|---|---|
| `(5, 3)` | `()` (a number) | `(1, 1)` | `(5, 3)` | a scalar fits anything |
| `(5, 3)` | `(3,)` | `(1, 3)` | `(5, 3)` | `B` is added to every row |
| `(5, 3)` | `(5,)` | `(1, 5)` | error | 3 and 5 clash |
| `(5, 3)` | `(5, 1)` | `(5, 1)` | `(5, 3)` | `B` is added to every column |
| `(4, 1)` | `(3,)` | `(1, 3)` | `(4, 3)` | both stretch: an "outer" operation |
| `(2, 1, 4)` | `(3, 1)` | `(1, 3, 1)` | `(2, 3, 4)` | works in any dimension |

Look at the third row: a `(5,)` array does **not** broadcast down the columns of a `(5, 3)`
array, because padding on the left makes it `(1, 5)`, a row. To make it a column you must
say so, by giving it shape `(5, 1)`.

```python run
import numpy as np

M = np.arange(15).reshape(5, 3)
row = np.array([100, 200, 300])          # shape (3,)
col = np.array([1, 2, 3, 4, 5])          # shape (5,)

print(M + row)                           # row added to every row
print(M + col[:, np.newaxis])            # col reshaped to (5, 1): added to every column
try:
    M + col
except ValueError as e:
    print("Error:", e)
```

`np.newaxis` is simply `None`, and indexing with it inserts a new axis of length 1:
`col[:, None]` has shape `(5, 1)` and `col[None, :]` has shape `(1, 5)`. You will see both
spellings in real code.

A classic use is subtracting the mean of each column (centring data) or of each row:

```python run
import numpy as np
data = np.array([[1.0, 10.0], [2.0, 20.0], [3.0, 60.0]])
print(data - data.mean(axis=0))                     # (3,2) - (2,): centre each column
print(data - data.mean(axis=1, keepdims=True))      # (3,2) - (3,1): centre each row
```

`keepdims=True` keeps the collapsed axis with length 1, so the row means have shape `(3, 1)`
and broadcast correctly. Without it they would have shape `(3,)`, which pads to `(1, 3)` and
clashes with `(3, 2)`.

## Outer products and pairwise quantities

When one operand has shape `(n, 1)` and the other `(1, m)`, broadcasting builds an `(n, m)`
table of every combination. This is how you vectorise a **double** loop.

```text
 a[:, None]   b[None, :]        a[:, None] * b[None, :]
  shape (3,1)   shape (1,4)       shape (3,4)
   [1]          [1 2 3 4]         [[ 1  2  3  4]
   [2]                             [ 2  4  6  8]
   [3]                             [ 3  6  9 12]]
```

```python run
import numpy as np
a = np.array([1, 2, 3])
b = np.array([1, 2, 3, 4])
print(a[:, None] * b[None, :])         # a multiplication table
print(np.subtract.outer(a, b))         # the same idea with a named method
```

For points in space the same trick gives every pairwise separation. With `pos` of shape
`(N, 3)`, `pos[:, None, :]` is `(N, 1, 3)` and `pos[None, :, :]` is `(1, N, 3)`; their
difference is `(N, N, 3)`: entry `[i, j]` is the vector $\mathbf{r}_i - \mathbf{r}_j$.

:::example Electrostatic energy of a cloud of charges
**Problem.** $N$ point charges $q_i$ sit at positions $\mathbf{r}_i$. Compute the total
energy $U = \sum_{i<j} q_i q_j / |\mathbf{r}_i - \mathbf{r}_j|$ (in units where $k = 1$), with
loops and vectorised, and check they agree.

**Plan.** Build the `(N, N)` distance matrix by broadcasting, then the matrix of
$q_i q_j / r_{ij}$. Each pair appears twice (as $(i,j)$ and $(j,i)$) and the diagonal has
$r_{ii} = 0$, so sum only the upper triangle $j > i$.

**Solution.**

1. `diff = pos[:, None, :] - pos[None, :, :]`, shape `(N, N, 3)`.
2. `r = np.sqrt((diff**2).sum(axis=-1))`, shape `(N, N)`. (`axis=-1` means "the last axis".)
3. `qq = q[:, None] * q[None, :]`, shape `(N, N)`, the outer product of the charges.
4. Take the strict upper triangle with `np.triu_indices(N, k=1)` (index arrays, lesson 3), and sum.

```python run
import time
import numpy as np

rng = np.random.default_rng(42)
N = 600
pos = rng.uniform(0, 1, size=(N, 3))
q = rng.choice([-1.0, 1.0], size=N)

def energy_loops(pos, q):
    U = 0.0
    for i in range(len(q)):
        for j in range(i + 1, len(q)):
            d = pos[i] - pos[j]
            U += q[i] * q[j] / np.sqrt(d @ d)
    return U

def energy_vec(pos, q):
    diff = pos[:, None, :] - pos[None, :, :]
    r = np.sqrt((diff ** 2).sum(axis=-1))
    qq = q[:, None] * q[None, :]
    i, j = np.triu_indices(len(q), k=1)
    return (qq[i, j] / r[i, j]).sum()

t0 = time.perf_counter(); U1 = energy_loops(pos, q); t1 = time.perf_counter()
U2 = energy_vec(pos, q); t2 = time.perf_counter()
print(f"loops     : U = {U1:.6f}  ({t1 - t0:.3f} s)")
print(f"vectorised: U = {U2:.6f}  ({t2 - t1:.4f} s)")
print("agree:", np.isclose(U1, U2))
```

**Check.** The two results agree to all printed digits, and the vectorised version is many
times faster. A further sanity check: two charges $+1, -1$ a distance 1 apart must give
$U = -1$; try it by setting `pos = np.array([[0.,0,0],[1.,0,0]])` and `q = np.array([1., -1.])`.

**The cost.** The vectorised version stores an `(N, N, 3)` array: for $N = 10^4$ that is
$3 \times 10^8$ floats, 2.4 GB. Vectorisation trades memory for speed. For large $N$, process
the pairs in blocks of rows, or use a compiled loop (Numba, sci-301) or a smarter algorithm
(cell lists, Ewald sums, the fast multipole method).
:::

## Vectorising common loop patterns

Most numerical loops follow a handful of patterns, and each has a NumPy idiom.

| Loop pattern | Vectorised form |
|---|---|
| `if x[i] > 0: y[i] = f(x[i]) else: y[i] = g(x[i])` | `y = np.where(x > 0, f(x), g(x))` |
| `y[i] = x[i+1] - x[i]` | `y = np.diff(x)` or `x[1:] - x[:-1]` |
| `s[i] = s[i-1] + x[i]` (running total) | `s = np.cumsum(x)` |
| `best = max(best, x[i])` | `x.max()`, `x.argmax()` |
| `count += (x[i] > c)` | `(x > c).sum()` |
| nested loop over `i, j` of `f(a[i], b[j])` | `f(a[:, None], b[None, :])` |

`np.where(cond, A, B)` takes `A` where the condition is true and `B` elsewhere, all three
broadcast together. Note that **both** `A` and `B` are computed for every element, which
matters if one of them raises a warning (say, `np.sqrt` of negatives) where it is not used.

**Shifted slices** are the key to finite differences. `x[1:]` and `x[:-1]` are the array
without its first and without its last element: lined up, they pair every element with its
right-hand neighbour. The central-difference second derivative
$f''(x_i) \approx (f_{i+1} - 2f_i + f_{i-1})/h^2$ becomes `(f[2:] - 2*f[1:-1] + f[:-2]) / h**2`,
which is the heart of the heat-equation solver in this module's project.

:::example Derivative and integral of sampled data
**Problem.** You have samples of $f(x) = \sin x$ on 1001 points in $[0, \pi]$. Estimate $f'$
with central differences, $f''$ with the three-point formula, and $\int_0^\pi f\,dx$ with the
trapezoidal rule $\sum_i \tfrac{h}{2}(f_i + f_{i+1})$. Compare with the exact $\cos x$, $-\sin x$
and $2$.

**Plan.** Every formula is a combination of shifted slices; no loop needed.

**Solution.**

1. Grid: `x = np.linspace(0, np.pi, 1001)`, `h = x[1] - x[0]`.
2. $f'(x_i) \approx (f_{i+1} - f_{i-1}) / 2h$ for interior points: `(f[2:] - f[:-2]) / (2*h)`.
3. $f''$: `(f[2:] - 2*f[1:-1] + f[:-2]) / h**2`, also for interior points `x[1:-1]`.
4. Trapezoid: `h * (f[1:] + f[:-1]).sum() / 2`.

```python run
import numpy as np

x = np.linspace(0, np.pi, 1001)
h = x[1] - x[0]
f = np.sin(x)

d1 = (f[2:] - f[:-2]) / (2 * h)
d2 = (f[2:] - 2 * f[1:-1] + f[:-2]) / h**2
integral = h * (f[1:] + f[:-1]).sum() / 2

print("max error in f' :", np.abs(d1 - np.cos(x[1:-1])).max())
print("max error in f'':", np.abs(d2 + np.sin(x[1:-1])).max())
print("integral:", integral, " error:", integral - 2)
print("np.gradient agrees:", np.allclose(np.gradient(f, h)[1:-1], d1))
```

**Check.** Each of these formulas has error proportional to $h^2$. With $h \approx 3.1 \times
10^{-3}$, $h^2 \approx 10^{-5}$, and the errors are of order $10^{-6}$, as expected. Halve
$h$ (use 2001 points) and the errors should drop by about four. NumPy's `np.gradient` does the
same central difference (plus one-sided ones at the ends).
:::

## Vectorising across an ensemble: many ODEs at once

Some loops cannot be vectorised: a time-stepping loop where step $n+1$ needs the result of
step $n$ is inherently sequential. But there is often a *second* loop hiding inside it, over
many independent systems, and that one can go.

Take the damped, driven harmonic oscillator
$\ddot x + 2\gamma \dot x + \omega_0^2 x = F\cos(\omega t)$. As a first-order system in
$(x, v)$:

$$ \dot x = v, \qquad \dot v = F\cos(\omega t) - 2\gamma v - \omega_0^2 x. $$

To find the **resonance curve** (steady amplitude against driving frequency) you need to
simulate one oscillator for each of many values of $\omega$. Instead of looping over
frequencies, make `omega`, `x` and `v` arrays with one entry per oscillator, and step them
all together. The time loop remains; the frequency loop disappears.

:::example A resonance curve in one time loop
**Problem.** For $\omega_0 = 1$, $\gamma = 0.1$, $F = 1$, find the steady amplitude for 400
driving frequencies between 0.2 and 2, and compare with the exact
$A(\omega) = F / \sqrt{(\omega_0^2 - \omega^2)^2 + (2\gamma\omega)^2}$.

**Plan.** Integrate with the **semi-implicit Euler** method (update $v$ first, then use the
new $v$ to update $x$), a simple scheme that is stable for oscillators (lesson 6 says why).
Run long enough for the transient to decay (it decays like $e^{-\gamma t}$; $t = 100$ gives
$e^{-10}$), then record the largest $|x|$ over the last stretch.

**Solution.**

1. `omega = np.linspace(0.2, 2, 400)`; `x` and `v` are zero arrays of the same shape.
2. Loop over time steps only; inside, update all 400 oscillators with array arithmetic.
3. After $t = 100$, keep a running `amp = np.maximum(amp, np.abs(x))`.

```python run
import numpy as np

w0, gamma, F = 1.0, 0.1, 1.0
omega = np.linspace(0.2, 2.0, 400)       # one oscillator per driving frequency
x = np.zeros_like(omega)
v = np.zeros_like(omega)
amp = np.zeros_like(omega)

dt, T = 0.01, 160.0
for n in range(int(T / dt)):             # the time loop stays...
    t = n * dt
    a = F * np.cos(omega * t) - 2 * gamma * v - w0**2 * x   # ...but each step is vectorised
    v = v + dt * a
    x = x + dt * v
    if t > 100:
        amp = np.maximum(amp, np.abs(x))

exact = F / np.sqrt((w0**2 - omega**2)**2 + (2 * gamma * omega)**2)
k = amp.argmax()
print(f"peak at omega = {omega[k]:.3f}, amplitude {amp[k]:.3f}")
print(f"exact peak  {exact.max():.3f} at omega = {omega[exact.argmax()]:.3f}")
print("largest relative error:", np.abs(amp / exact - 1).max().round(4))
```

**Check.** Theory puts the peak at $\omega = \sqrt{\omega_0^2 - 2\gamma^2} \approx 0.990$ with
height $F/(2\gamma\sqrt{\omega_0^2 - \gamma^2}) \approx 5.03$. The simulation agrees to within
a fraction of a percent everywhere on the curve, a reasonable error for a first-order method with
this time step (halve `dt` and it roughly halves). One time
loop of 16,000 steps did the work of 400 separate simulations.
:::

The same idea powers Monte Carlo simulations (lesson 4), parameter sweeps and the training
of neural networks on batches of data: put the "many independent things" on an array axis.

:::warning Common mistakes
1. **Using `math` functions on arrays.** `math.exp(x)` raises `TypeError` for an array; use
   `np.exp`.
2. **Expecting a `(n,)` array to broadcast as a column.** Shapes are matched from the right,
   so `(n,)` acts like a row `(1, n)`. Use `v[:, None]` or `keepdims=True` for a column.
3. **Accidental huge broadcasts.** `a - b` with shapes `(n,)` and `(n, 1)` silently gives an
   `(n, n)` matrix, not an element-wise difference. If a result is unexpectedly large or
   slow, print the shapes.
4. **Using `and`, `or`, `if` with arrays.** `if x > 0:` on an array raises "the truth value of
   an array is ambiguous". Use `np.where`, element-wise `&`, `|`, `~`, or `.any()`/`.all()`.
5. **Vectorising the time loop.** A step that needs the previous step's result cannot be done
   all at once; vectorise across the independent systems instead.
6. **Forgetting the memory cost.** An `(N, N)` intermediate is fine for $N = 10^3$ and fatal
   for $N = 10^5$. Work in blocks when it gets big.
:::

:::quiz Quick check
- q: "What is the shape of `np.ones((4, 1)) + np.ones(3)`?"
  options: ["`(4, 1)`", "`(3,)`", "`(4, 3)`", "An error"]
  answer: C
  solution: |
    1. Pad the shorter shape on the left: `(3,)` becomes `(1, 3)`.
    2. Compare axis by axis: 4 against 1 is compatible (1 stretches); 1 against 3 is compatible (1 stretches).
    3. The result takes the larger length on each axis: `(4, 3)`, answer **C**. No axis clashes, so D is wrong.
- q: "`M` has shape `(5, 3)`. Which of these subtract one number from each **row** of `M` (a different number per row)? Select all that apply."
  type: multi
  options: ["`M - M.mean(axis=1)`", "`M - M.mean(axis=1, keepdims=True)`", "`M - M.mean(axis=1)[:, None]`", "`M - M.mean(axis=0)`"]
  answer: [B, C]
  solution: |
    1. `M.mean(axis=1)` has shape `(5,)`: one mean per row.
    2. A: `(5, 3) - (5,)` pads to `(1, 5)` and 3 clashes with 5: a `ValueError`.
    3. B: `keepdims=True` gives `(5, 1)`, which broadcasts across each row. Correct.
    4. C: `[:, None]` also turns `(5,)` into `(5, 1)`. Correct.
    5. D: `M.mean(axis=0)` has shape `(3,)`, one per column: it subtracts per column, not per row.
- q: "Which loop can NOT be replaced by a single vectorised NumPy expression without a recurrence trick?"
  options: ["`y[i] = x[i] ** 2 + 1`", "`y[i] = x[i+1] - x[i]`", "`x[i+1] = x[i] - 0.1 * x[i] ** 3` (a time step)", "`c[i, j] = a[i] * b[j]`"]
  answer: C
  solution: |
    1. A is element-wise: `y = x**2 + 1`.
    2. B is a difference of shifted slices: `np.diff(x)`.
    3. D is an outer product: `a[:, None] * b[None, :]`.
    4. C needs `x[i]` before it can compute `x[i+1]`, and the update is nonlinear, so the steps must be done in order: answer **C**. (Linear recurrences like running sums have special tools such as `cumsum`, but this one does not.)
- q: "`a = np.arange(3)` and `b = np.arange(3)[:, None]`. What is `(a - b).sum()`?"
  options: ["`0`", "`9`", "`-3`", "An error"]
  answer: A
  solution: |
    1. `a` has shape `(3,)` and `b` shape `(3, 1)`, so `a - b` broadcasts to a `(3, 3)` table with entry `[i, j] = j - i`.
    2. The table is antisymmetric: every `j - i` is matched by `i - j`, and the diagonal is 0.
    3. So the sum is **0**. (This is the "accidental outer product" from the warnings: a learner expecting an element-wise difference would also get 0 here, but from a `(3,)` array of zeros, for the wrong reason.)
:::

## Exercises

:::exercise [easy] A vectorised piecewise function
Write `ramp(x)` that returns $0$ where $x < 0$, $x$ where $0 \le x \le 1$ and $1$ where
$x > 1$, for an array `x`, without loops.

```python starter
import numpy as np

def ramp(x):
    pass
```

```python tests
import numpy as np
x = np.array([-2.0, 0.0, 0.25, 1.0, 3.0])
assert np.allclose(ramp(x), [0, 0, 0.25, 1, 1]), f"got {ramp(x)}"
assert ramp(np.linspace(-1, 2, 7)).shape == (7,)
assert np.allclose(ramp(np.array([[2.0, -1.0], [0.5, 0.1]])), [[1, 0], [0.5, 0.1]]), "should work for 2D too"
```

:::solution
```python
import numpy as np

def ramp(x):
    x = np.asarray(x, dtype=float)
    return np.where(x < 0, 0.0, np.where(x > 1, 1.0, x))
```
Nested `np.where` handles three cases. Even shorter: `np.clip(x, 0, 1)`, a ufunc built for
exactly this. Both work for any shape because they are element-wise.
:::
:::

:::exercise [easy] Predict the shape
Write `shapes()` returning a list with the shapes of these four results (as tuples), in
order, or the string `"error"` where broadcasting fails. Work them out by hand first, then
check by computing them.

1. `np.ones((2, 3)) * np.ones(3)`
2. `np.ones((2, 3)) * np.ones((2, 1))`
3. `np.ones((2, 3)) * np.ones(2)`
4. `np.ones((5, 1, 4)) * np.ones((3, 1))`

```python starter
import numpy as np

def shapes():
    return [None, None, None, None]
```

```python tests
s = shapes()
assert s[0] == (2, 3), "item 1: (3,) pads to (1, 3)"
assert s[1] == (2, 3), "item 2: (2, 1) stretches along axis 1"
assert s[2] == "error", "item 3: (2,) pads to (1, 2), and 2 clashes with 3"
assert s[3] == (5, 3, 4), "item 4: (3, 1) pads to (1, 3, 1)"
```

:::solution
```python
import numpy as np

def shapes():
    out = []
    pairs = [((2, 3), (3,)), ((2, 3), (2, 1)), ((2, 3), (2,)), ((5, 1, 4), (3, 1))]
    for a, b in pairs:
        try:
            out.append((np.ones(a) * np.ones(b)).shape)
        except ValueError:
            out.append("error")
    return out
```
By hand: (1) `(3,)` → `(1, 3)`, result `(2, 3)`. (2) `(2, 1)` stretches its 1 to 3: `(2, 3)`.
(3) `(2,)` → `(1, 2)`, and the last axes 3 and 2 clash: error. (4) `(3, 1)` → `(1, 3, 1)`;
axis by axis 5/1, 1/3, 4/1 all fit: `(5, 3, 4)`. `np.broadcast_shapes(a, b)` computes this
without making arrays.
:::
:::

:::exercise [medium] Distance matrix
Write `distances(P, Q)` where `P` has shape `(n, d)` and `Q` has shape `(m, d)`, returning the
`(n, m)` matrix of Euclidean distances $|\mathbf{p}_i - \mathbf{q}_j|$, without loops. Then
write `nearest(P, Q)` returning, for each point of `P`, the index of the closest point of `Q`.

```python starter
import numpy as np

def distances(P, Q):
    pass

def nearest(P, Q):
    pass
```

```python tests
import numpy as np
P = np.array([[0.0, 0.0], [3.0, 4.0]])
Q = np.array([[0.0, 0.0], [3.0, 0.0], [3.0, 5.0]])
D = distances(P, Q)
assert D.shape == (2, 3)
assert np.allclose(D, [[0, 3, np.hypot(3, 5)], [5, 4, 1]]), f"got {D}"
assert list(nearest(P, Q)) == [0, 2]
rng = np.random.default_rng(0)
A = rng.normal(size=(40, 3)); B = rng.normal(size=(30, 3))
slow = np.array([[np.linalg.norm(a - b) for b in B] for a in A])
assert np.allclose(distances(A, B), slow)
```

:::hint
`P[:, None, :] - Q[None, :, :]` has shape `(n, m, d)`. Square, sum over the last axis,
take the square root. For `nearest`, which axis holds the points of `Q`?
:::

:::solution
```python
import numpy as np

def distances(P, Q):
    P = np.asarray(P, dtype=float)
    Q = np.asarray(Q, dtype=float)
    diff = P[:, None, :] - Q[None, :, :]          # (n, m, d)
    return np.sqrt((diff ** 2).sum(axis=-1))      # (n, m)

def nearest(P, Q):
    return distances(P, Q).argmin(axis=1)
```
Broadcasting pairs every `p_i` with every `q_j` in an `(n, m, d)` array. Summing the squares
over the coordinate axis gives squared distances. Row `i` of the matrix holds the distances
from `p_i` to every `q_j`, so the closest is the `argmin` along axis 1. (SciPy's
`scipy.spatial.distance.cdist` does the same in compiled code with less memory.)
:::
:::

:::exercise [medium] The second derivative on a grid
Write `laplacian_1d(f, h)` returning the three-point second derivative
$(f_{i+1} - 2f_i + f_{i-1})/h^2$ at the **interior** points (so the result has length
`len(f) - 2`), using shifted slices.

```python starter
import numpy as np

def laplacian_1d(f, h):
    pass
```

```python tests
import numpy as np
x = np.linspace(0, 1, 11); h = x[1] - x[0]
assert np.allclose(laplacian_1d(x**2, h), 2.0), "the second derivative of x^2 is exactly 2"
assert laplacian_1d(x**2, h).shape == (9,)
assert np.allclose(laplacian_1d(3 * x + 1, h), 0.0, atol=1e-9), "straight lines have zero curvature"
x = np.linspace(0, np.pi, 2001); h = x[1] - x[0]
assert np.abs(laplacian_1d(np.sin(x), h) + np.sin(x[1:-1])).max() < 1e-6
```

:::hint
`f[2:]` is "the right neighbour" of each interior point, `f[:-2]` the left one and
`f[1:-1]` the point itself.
:::

:::solution
```python
import numpy as np

def laplacian_1d(f, h):
    f = np.asarray(f, dtype=float)
    return (f[2:] - 2 * f[1:-1] + f[:-2]) / h**2
```
For interior index $i = 1, \dots, n-2$, `f[2:]` supplies $f_{i+1}$, `f[1:-1]` supplies $f_i$
and `f[:-2]` supplies $f_{i-1}$, all three of length $n - 2$ and lined up. The formula is
exact for quadratics (the Taylor error term involves $f''''$), which the first test checks.
In the project you will use the 2D version of this for the heat equation.
:::
:::

:::exercise [hard] Gravitational accelerations
$N$ bodies with masses `m` (shape `(N,)`) sit at positions `pos` (shape `(N, 3)`). Write
`accelerations(pos, m, G=1.0, eps=0.0)` returning the `(N, 3)` array
$\mathbf{a}_i = G \sum_{j \ne i} m_j (\mathbf{r}_j - \mathbf{r}_i) / (|\mathbf{r}_j - \mathbf{r}_i|^2 + \varepsilon^2)^{3/2}$
without Python loops. (The **softening** $\varepsilon$ avoids infinite forces in close
encounters; with $\varepsilon = 0$ you must still avoid dividing by zero for $j = i$.)

```python starter
import numpy as np

def accelerations(pos, m, G=1.0, eps=0.0):
    pass
```

```python tests
import numpy as np
pos = np.array([[0.0, 0, 0], [1.0, 0, 0]])
m = np.array([1.0, 2.0])
a = accelerations(pos, m)
assert a.shape == (2, 3)
assert np.allclose(a, [[2, 0, 0], [-1, 0, 0]]), f"got {a}"
assert np.allclose((m[:, None] * a).sum(axis=0), 0), "total force must vanish (Newton's third law)"
rng = np.random.default_rng(5)
P = rng.normal(size=(50, 3)); M = rng.uniform(0.5, 1.5, 50)
A = accelerations(P, M, G=2.0, eps=0.1)
slow = np.zeros((50, 3))
for i in range(50):
    for j in range(50):
        if i != j:
            d = P[j] - P[i]
            slow[i] += 2.0 * M[j] * d / (d @ d + 0.01) ** 1.5
assert np.allclose(A, slow)
assert np.allclose((M[:, None] * A).sum(axis=0), 0, atol=1e-10)
```

:::hint
`d = pos[None, :, :] - pos[:, None, :]` gives `d[i, j] = r_j - r_i`, shape `(N, N, 3)`.
Compute `r2 = (d**2).sum(-1) + eps**2`, then `inv = r2 ** -1.5`, and set its diagonal to 0
with `np.fill_diagonal` (computing it may warn about division by zero; you can avoid that
by first putting 1 on the diagonal of `r2`). Weight by `m[None, :, None]` and sum over `j`.
:::

:::solution
```python
import numpy as np

def accelerations(pos, m, G=1.0, eps=0.0):
    pos = np.asarray(pos, dtype=float)
    m = np.asarray(m, dtype=float)
    d = pos[None, :, :] - pos[:, None, :]          # d[i, j] = r_j - r_i, shape (N, N, 3)
    r2 = (d ** 2).sum(axis=-1) + eps ** 2          # (N, N)
    np.fill_diagonal(r2, 1.0)                      # avoid 0 ** -1.5 on the diagonal
    inv = r2 ** -1.5
    np.fill_diagonal(inv, 0.0)                     # no self-force
    return G * (d * (m[None, :] * inv)[:, :, None]).sum(axis=1)
```
`m[None, :] * inv` is an `(N, N)` table of $m_j / r_{ij}^3$; adding a last axis lets it
multiply the `(N, N, 3)` separation vectors. Summing over axis 1 (the index $j$) gives one
vector per body. The test of $\sum_i m_i \mathbf{a}_i = 0$ is Newton's third law: the
`(N, N)` interaction table is antisymmetric, so all internal forces cancel. Checking a
conservation law is one of the best tests for physics code.
:::
:::

:::exercise [hard] Many random walkers at once
Write `walk_ends(n_walkers, n_steps, seed)` that simulates `n_walkers` independent 1D random
walks of `n_steps` steps of $\pm 1$ (equally likely), using a single `(n_walkers, n_steps)`
array of steps and `cumsum`, and returns a tuple `(final, msd)`: the array of final positions
(shape `(n_walkers,)`) and the **mean squared displacement** after each step, averaged over
walkers (shape `(n_steps,)`). Use `np.random.default_rng(seed)`.

```python starter
import numpy as np

def walk_ends(n_walkers, n_steps, seed):
    pass
```

```python tests
import numpy as np
final, msd = walk_ends(4000, 200, seed=1)
assert final.shape == (4000,) and msd.shape == (200,)
assert np.all(np.abs(final) <= 200) and np.all(final % 2 == 0), "after 200 steps of ±1, positions are even"
assert abs(msd[0] - 1) < 1e-12, "after one step every walker is at ±1"
t = np.arange(1, 201)
assert np.abs(msd / t - 1).max() < 0.12, "for an unbiased walk, <x^2> grows like the number of steps"
f2, m2 = walk_ends(10, 5, seed=7)
f3, m3 = walk_ends(10, 5, seed=7)
assert np.array_equal(f2, f3), "the same seed must give the same walks"
```

:::hint
`rng.choice([-1, 1], size=(n_walkers, n_steps))` makes all the steps. `np.cumsum(..., axis=1)`
turns steps into positions along each walk. Square and average over walkers (axis 0).
:::

:::solution
```python
import numpy as np

def walk_ends(n_walkers, n_steps, seed):
    rng = np.random.default_rng(seed)
    steps = rng.choice([-1, 1], size=(n_walkers, n_steps))
    paths = np.cumsum(steps, axis=1)               # position after each step
    final = paths[:, -1]
    msd = (paths.astype(float) ** 2).mean(axis=0)
    return final, msd
```
Each row is one walker. `cumsum` along axis 1 is the running total of its steps, so
`paths[w, k]` is walker `w`'s position after `k + 1` steps. Averaging the squares down the
walkers gives $\langle x^2 \rangle$ after each step, which for an unbiased walk equals the
number of steps: the signature of **diffusion**. The project extends this to 2D, where
$\langle r^2 \rangle = 4Dt$. Random numbers in NumPy are the subject of lesson 4.
:::
:::

:::summary
- **Vectorisation** moves loops from Python into NumPy's compiled code: use array arithmetic and **ufuncs** (`np.sin`, `np.exp`, `np.maximum`...), never the `math` module, on arrays.
- **Broadcasting** combines different shapes: align shapes from the right, pad with 1s on the left, and stretch any length-1 axis. Clashing lengths raise a `ValueError`.
- `x[:, None]` (or `np.newaxis`) and `keepdims=True` turn 1D arrays into columns; `a[:, None] op b[None, :]` replaces a double loop and builds tables such as distance matrices.
- Standard loop patterns have idioms: `np.where` for conditionals, shifted slices and `np.diff` for differences, `cumsum` for running totals, reductions for best-so-far and counting.
- Sequential time loops stay, but the loop over independent systems (frequencies, walkers, particles) can be vectorised away.
- Vectorisation trades memory for speed; watch out for `(N, N)` intermediates when $N$ is large.
:::
