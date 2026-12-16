---
title: "Linear algebra and random numbers in NumPy"
minutes: 85
objectives:
  - "Multiply vectors, matrices and stacks of matrices with `@`, and apply one matrix to many vectors at once"
  - "Solve linear systems with `np.linalg.solve` (not `inv`), check the residual, and use a banded solver for large tridiagonal systems"
  - "Find normal modes and other eigenproblems with `np.linalg.eigh`"
  - "Generate reproducible random numbers with `np.random.default_rng` and draw from common distributions"
  - "Estimate quantities by Monte Carlo and attach an honest error bar that shrinks like $1/\\sqrt{N}$"
---

A bridge engineer needs the natural frequencies of a structure so that wind and footsteps never
drive it at resonance. A climate modeller needs the steady temperature of a slab heated from
inside. A physicist needs the volume of a strange region in ten dimensions, and a finance team
needs the spread of possible outcomes of a portfolio. Two toolkits answer all of these: **linear
algebra** (matrices, linear systems, eigenvalues) and **random numbers** (simulation, sampling,
Monte Carlo). You met the mathematics of the first in *Linear algebra for computing*; this
lesson is about doing both well in NumPy: fast, reproducible and with a check on every answer.

## Matrix products with `@`

For arrays, `*` is element-wise. The **matrix product** is the operator `@` (also the function
`np.matmul`). Its rule: the last axis of the left operand is contracted against the first
(for a 1D right operand) or second-to-last axis of the right operand.

```python run
import numpy as np

A = np.array([[2.0, 1.0], [1.0, 3.0]])
x = np.array([1.0, -1.0])

print("A * A (element-wise):\n", A * A)
print("A @ A (matrix product):\n", A @ A)
print("A @ x =", A @ x)            # matrix times vector: shape (2,)
print("x @ x =", x @ x)            # dot product of two vectors: a number
print("outer:\n", np.outer(x, x))
```

A 1D array is neither a row nor a column: `A @ x` treats `x` as a column and `x @ A` as a row,
and both return 1D results. That convenience removes most reshaping.

**One matrix, many vectors.** In science you often apply the same matrix to thousands of
vectors, for example rotating every atom of a molecule. Store the vectors as **rows** of an
`(N, 3)` array. Then $\mathbf{r}_i' = R\,\mathbf{r}_i$ for all $i$ is `pos @ R.T`, because
row $i$ of `pos @ R.T` is $\mathbf{r}_i^T R^T = (R\,\mathbf{r}_i)^T$.

```python run
import numpy as np

th = np.radians(90)
R = np.array([[np.cos(th), -np.sin(th), 0],
              [np.sin(th),  np.cos(th), 0],
              [0,           0,          1]])          # rotation by 90° about z
pos = np.array([[1.0, 0, 0], [0, 2.0, 0], [1.0, 1.0, 5.0]])
print(np.round(pos @ R.T, 12))
print("lengths kept:", np.allclose(np.linalg.norm(pos, axis=1), np.linalg.norm(pos @ R.T, axis=1)))
```

**Stacks of matrices.** `@` broadcasts over leading axes: if `A` has shape `(K, n, n)` and `B`
has shape `(K, n, m)`, `A @ B` performs `K` separate products in one call. The same holds for
`np.linalg.solve`, `inv`, `det` and `eigh`, which accept stacks. For more exotic contractions,
`np.einsum` lets you write the index formula directly: `np.einsum('ij,nj->ni', R, pos)` is the
rotation above.

## Solving linear systems the right way

You know from *Linear algebra for computing* that $A\mathbf{x} = \mathbf{b}$ is solved by
Gaussian elimination (an LU factorisation), not by computing $A^{-1}$. In NumPy:

```python run
import numpy as np

A = np.array([[4.0, -2.0, 1.0],
              [-2.0, 4.0, -2.0],
              [1.0, -2.0, 4.0]])
b = np.array([11.0, -16.0, 17.0])

x = np.linalg.solve(A, b)
print("x =", x)
r = b - A @ x
print("residual norm:", np.linalg.norm(r))
print("relative residual:", np.linalg.norm(r) / (np.linalg.norm(A) * np.linalg.norm(x)))
print("condition number:", np.linalg.cond(A))
```

Three habits are worth building:

1. **Use `solve`, not `inv(A) @ b`.** Computing the inverse does about three times as much work
   and is usually less accurate. If you need to solve with the same `A` for many right-hand
   sides, pass them all at once as the columns of a matrix `B`: `np.linalg.solve(A, B)`, or
   factorise once with `scipy.linalg.lu_factor` and reuse it with `lu_solve`.
2. **Check the residual** $\mathbf{r} = \mathbf{b} - A\mathbf{x}$. A small relative residual
   (near $10^{-16}$) means the solver did its job.
3. **Look at the condition number** $\kappa(A)$. A small residual does not guarantee an accurate
   $\mathbf{x}$: the relative error in $\mathbf{x}$ can be up to about $\kappa(A)$ times the
   machine precision. With $\kappa = 10^{10}$, expect only about 6 correct digits.

**Large structured systems.** Discretising a differential equation gives huge matrices that are
almost all zeros. A **tridiagonal** matrix (non-zeros only on the main diagonal and its two
neighbours) of size $n$ stored densely needs $n^2$ numbers and $O(n^3)$ work to solve; a
**banded solver** stores $3n$ numbers and solves in $O(n)$. SciPy provides
`scipy.linalg.solve_banded` and the whole `scipy.sparse` family for this.

:::example Steady temperature in a heated rod
**Problem.** A rod of length $L = 1$ m with conductivity $k = 1$ W/(m K) is heated uniformly
inside at $q = 100$ W/m³ and its ends are held at 0 °C. The steady temperature satisfies
$-k\,T''(x) = q$ with $T(0) = T(L) = 0$. Solve it on a grid and compare with the exact
solution $T(x) = q\,x(L - x)/(2k)$.

**Plan.** With $n$ interior points spaced $h = L/(n+1)$, the three-point formula from lesson 2
turns the equation into $-T_{i-1} + 2T_i - T_{i+1} = h^2 q / k$ for each interior point, where
the boundary values $T_0 = T_{n+1} = 0$ drop out. That is a tridiagonal system
$A\mathbf{T} = \mathbf{b}$.

**Solution.**

1. Build $A$ with `np.diag`: 2 on the diagonal, $-1$ on the off-diagonals.
2. $\mathbf{b}$ is constant: $h^2 q / k$.
3. Solve with `np.linalg.solve`; also with `scipy.linalg.solve_banded`, which takes the three
   diagonals stacked as rows of a `(3, n)` array.
4. Compare with the exact parabola and time the two solvers for $n = 2000$.

```python run
import time
import numpy as np
from scipy.linalg import solve_banded

L, k, q, n = 1.0, 1.0, 100.0, 2000
h = L / (n + 1)
x = np.linspace(h, L - h, n)                      # interior points
A = (np.diag(2.0 * np.ones(n)) + np.diag(-np.ones(n - 1), 1)
     + np.diag(-np.ones(n - 1), -1))
b = np.full(n, h**2 * q / k)

t0 = time.perf_counter(); T_dense = np.linalg.solve(A, b); t1 = time.perf_counter()
bands = np.vstack([-np.ones(n), 2.0 * np.ones(n), -np.ones(n)])   # upper, main, lower
T_band = solve_banded((1, 1), bands, b); t2 = time.perf_counter()

exact = q * x * (L - x) / (2 * k)
print("max error vs exact:", np.abs(T_dense - exact).max())
print("max temperature   :", T_dense.max(), "°C at x =", x[T_dense.argmax()].round(4))
print("banded = dense    :", np.allclose(T_dense, T_band))
print(f"dense solve {t1 - t0:.4f} s, banded solve {t2 - t1:.5f} s")
```

**Check.** The exact maximum is $qL^2/8k = 12.5$ °C at the middle, and the numerical error is at
rounding level (about $10^{-10}$ or smaller), because the three-point formula is exact for a
parabola. The banded solver gives the same answer much faster, and its memory is $3n$ numbers
instead of $n^2 = 4 \times 10^6$. In two or three dimensions the same idea gives the sparse
systems behind every heat, diffusion and electrostatics solver.
:::

## Eigenvalues: normal modes

An eigenproblem $A\mathbf{v} = \lambda \mathbf{v}$ asks for the special directions a matrix only
stretches. NumPy has two families:

| Function | For | Returns |
|---|---|---|
| `np.linalg.eig(A)` | any square matrix | complex eigenvalues in no particular order |
| `np.linalg.eigh(A)` | symmetric (or Hermitian) matrices | **real** eigenvalues in **increasing** order, orthonormal eigenvectors |
| `np.linalg.eigvalsh(A)` | symmetric, values only | faster when you do not need vectors |

Physics matrices (stiffness matrices, Hamiltonians, covariance matrices) are usually symmetric,
so prefer `eigh`: it is faster, more accurate and guarantees real results. The eigenvectors come
back as the **columns** of the second output: `w, V = np.linalg.eigh(A)`, and `V[:, k]` belongs
to `w[k]`.

:::example Normal modes of three masses on springs
**Problem.** Three equal masses $m$ are joined in a line by four identical springs of stiffness
$k$, with the outer springs fixed to walls. Find the vibration frequencies and the shape of each
mode, and compare with the known formula $\omega_n = 2\sqrt{k/m}\,\sin\bigl(n\pi / 2(N+1)\bigr)$
for $N$ masses.

**Plan.** Newton's law for small displacements $u_i$ gives $m\ddot{\mathbf{u}} = -K\mathbf{u}$
with the stiffness matrix $K = k \begin{pmatrix} 2 & -1 & 0 \\ -1 & 2 & -1 \\ 0 & -1 & 2 \end{pmatrix}$.
Trying $\mathbf{u} = \mathbf{v}\cos(\omega t)$ gives $K\mathbf{v} = m\omega^2\mathbf{v}$: the
squared frequencies are the eigenvalues of $K/m$, and the mode shapes are the eigenvectors.

**Solution.**

1. Build $K/m$ (take $k = m = 1$).
2. `w2, V = np.linalg.eigh(K / m)`; frequencies are `np.sqrt(w2)`.
3. Compare with the formula for $n = 1, 2, 3$ and print each mode shape.

```python run
import numpy as np

N, k, m = 3, 1.0, 1.0
K = k * (2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1))
w2, V = np.linalg.eigh(K / m)
omega = np.sqrt(w2)
n = np.arange(1, N + 1)
print("frequencies:", omega.round(6))
print("formula    :", (2 * np.sqrt(k / m) * np.sin(n * np.pi / (2 * (N + 1)))).round(6))
for j in range(N):
    v = V[:, j] / V[np.abs(V[:, j]).argmax(), j]      # scale so the largest entry is +1
    print(f"mode {j + 1}: shape {np.round(v, 3)}")
print("orthonormal:", np.allclose(V.T @ V, np.eye(N)))
```

**Check.** The frequencies $\sqrt{2 - \sqrt2},\ \sqrt2,\ \sqrt{2 + \sqrt2}$ match the formula.
The mode shapes make physical sense: in the slowest mode all three masses move together (the
middle one most); in the second the middle mass stays still while the outer two move in
opposite directions; in the fastest neighbours move against each other. (The overall sign of an
eigenvector is arbitrary, which is why the code rescales each one so that its largest entry is +1.)
:::

## Random numbers done properly

Computers make **pseudo-random numbers**: a deterministic algorithm produces a sequence that
passes statistical tests for randomness. Its starting state comes from a **seed**. The same seed
gives the same sequence, which is what makes a simulation **reproducible**: you can rerun it,
debug it and let others check it.

Modern NumPy code creates a **generator** object and draws everything from it:

```python run
import numpy as np

rng = np.random.default_rng(seed=2026)       # a Generator (PCG64 algorithm)
print(rng.random(3))                         # uniform on [0, 1)
print(rng.uniform(-1, 1, size=3))            # uniform on [-1, 1)
print(rng.normal(loc=0, scale=2, size=3))    # Gaussian, mean 0, std 2
print(rng.integers(1, 7, size=10))           # dice: 1..6 (the high end is excluded)
print(rng.choice(["H", "T"], size=8))        # pick from a list
print(rng.exponential(scale=5.0, size=3))    # waiting times, mean 5
print(rng.permutation(6))                    # a shuffled 0..5

rng2 = np.random.default_rng(seed=2026)
print("same seed, same numbers:", rng2.random(3))
```

:::tip Old style versus new style
Much code online uses `np.random.seed(0)` and `np.random.rand(...)`: a single hidden global
generator. It still works, but the Generator style is recommended for new code: each part of
a program can own its generator, so adding a random call in one place does not silently change
the numbers elsewhere. Pass `rng` into functions that need randomness rather than creating new
generators inside them.
:::

Draws come as arrays, so they are vectorised like everything else: a million Gaussian numbers
cost a few milliseconds. A **histogram** checks that a sample looks like its distribution:

```python run
import numpy as np
rng = np.random.default_rng(1)
z = rng.normal(size=100_000)
print("mean", z.mean().round(4), " std", z.std().round(4))
print("fraction within 1 sigma:", (np.abs(z) < 1).mean().round(4), " (theory 0.6827)")
counts, edges = np.histogram(z, bins=8, range=(-4, 4))
for c, e in zip(counts, edges):
    print(f"{e:5.1f} {'#' * int(c / 1000)}")
```

## Monte Carlo and its error bar

**Monte Carlo** methods estimate a number by averaging over random samples. If $X_1, \dots, X_N$
are independent samples of a random quantity with mean $\mu$ and standard deviation $\sigma$,
their average $\bar X$ estimates $\mu$, and the **central limit theorem** says its error is about

$$ \text{standard error} = \frac{\sigma}{\sqrt N}, $$

estimated from the data by $s/\sqrt N$ with $s$ the sample standard deviation. Two lessons hide
in that formula. First, a Monte Carlo answer always comes with an **error bar**; reporting one
without the other is incomplete. Second, the error shrinks only like $1/\sqrt N$: one more
correct digit costs **100 times** more samples. In exchange the rate does not depend on the
dimension, which is why Monte Carlo is the method of choice for high-dimensional integrals in
statistical physics, particle transport and finance.

:::example Estimating π and checking the $1/\sqrt N$ law
**Problem.** Throw random points uniformly into the square $[-1, 1]^2$. The fraction landing in
the unit circle is $\pi/4$. Estimate $\pi$ with an error bar for several $N$, and check that
the actual error shrinks like $1/\sqrt N$.

**Plan.** Each point gives $X = 4$ if inside, $0$ otherwise; $\pi$ is the mean of $X$. Its
standard error is the standard deviation of $X$ over $\sqrt N$.

**Solution.**

1. Draw `(N, 2)` uniform points; inside means $x^2 + y^2 \le 1$.
2. `X = 4.0 * inside`; estimate `X.mean()`, error `X.std(ddof=1) / np.sqrt(N)`.
3. Repeat for $N = 10^2, \dots, 10^6$ and compare the error bar with the real error.

```python run
import numpy as np

rng = np.random.default_rng(12)
for N in [100, 10_000, 1_000_000]:
    p = rng.uniform(-1, 1, size=(N, 2))
    X = 4.0 * ((p ** 2).sum(axis=1) <= 1)
    est, err = X.mean(), X.std(ddof=1) / np.sqrt(N)
    print(f"N = {N:>9,}: pi ≈ {est:.5f} ± {err:.5f}   actual error {abs(est - np.pi):.5f}")
```

**Check.** The error bars shrink by a factor 10 for each factor 100 in $N$, from about 0.16 to
0.0016, as $1/\sqrt N$ predicts. The actual errors are of the same size as the bars (sometimes
smaller, occasionally up to two or three times larger, as random errors should be). With a
million points we know $\pi$ to only about three digits, a vivid reminder of how slowly plain
Monte Carlo converges in low dimensions, where a grid method would win easily.
:::

The same recipe integrates any function: $\int_a^b f(x)\,dx \approx (b - a)\,\overline{f(X)}$ with
$X$ uniform on $[a, b]$, error $(b - a)\,s_f/\sqrt N$. Replace one random number per step with a
random step, and you have a **random walk**, the model behind diffusion, polymers and Brownian
motion, which you simulate in this module's project.

:::warning Common mistakes
1. **`*` for matrix products.** `A * B` multiplies element by element. Use `A @ B`.
2. **`inv(A) @ b`.** Slower and less accurate than `np.linalg.solve(A, b)`.
3. **Trusting a solution without checks.** Always look at the residual, and at `np.linalg.cond`
   if the matrix might be nearly singular.
4. **`eig` on a symmetric matrix.** It may return complex numbers with tiny imaginary parts and
   in no order. Use `eigh` and remember the eigenvectors are the **columns** of `V`, not the rows.
5. **Unseeded or reseeded randomness.** No seed means results change every run; creating a new
   generator with the same seed inside a loop gives the *same* numbers every iteration. Create
   one generator, once, and pass it around.
6. **`integers(1, 6)` for a die.** The upper bound is excluded, so this never gives 6. Use
   `integers(1, 7)`.
7. **A Monte Carlo number without an error bar.** Always report $s/\sqrt N$ along with the mean.
:::

:::quiz Quick check
- q: "`pos` has shape `(1000, 3)` and `R` is a 3x3 rotation matrix. Which expression rotates every row of `pos`?"
  options: ["`R @ pos`", "`pos @ R.T`", "`pos * R`", "`R @ pos.T`"]
  answer: B
  solution: |
    1. We want row $i$ of the result to be $(R\,\mathbf{r}_i)^T = \mathbf{r}_i^T R^T$.
    2. Stacking rows: `pos @ R.T`, shape `(1000, 3) @ (3, 3) = (1000, 3)`: **B**.
    3. A fails: `(3, 3) @ (1000, 3)` needs 3 to match 1000. C is element-wise and fails to broadcast `(1000, 3)` with `(3, 3)`. D gives the right numbers but transposed, shape `(3, 1000)`.
- q: "Which statements about `w, V = np.linalg.eigh(S)` for a symmetric `S` are true? Select all that apply."
  type: multi
  options: ["`w` is sorted in increasing order", "`V[0]` is the eigenvector for `w[0]`", "`S @ V[:, 2]` equals `w[2] * V[:, 2]` up to rounding", "`V.T @ V` is the identity up to rounding"]
  answer: [A, C, D]
  solution: |
    1. A: `eigh` returns real eigenvalues in ascending order. True.
    2. B: eigenvectors are the **columns**; `V[0]` is the first row, which mixes all eigenvectors. False.
    3. C: column 2 is the eigenvector for `w[2]`, so this is the eigen-equation. True.
    4. D: for a symmetric matrix the eigenvectors returned are orthonormal. True.
    5. The answer is **A, C and D**.
- q: "A Monte Carlo estimate with $N = 10^4$ samples has a standard error of 0.02. About how many samples would give 0.002?"
  options: ["$10^5$", "$10^6$", "$2 \\times 10^4$", "$10^8$"]
  answer: B
  solution: |
    1. The standard error is proportional to $1/\sqrt N$.
    2. To divide it by 10 we must multiply $\sqrt N$ by 10, so $N$ by 100.
    3. $10^4 \times 100 = 10^6$: **B**. A would only reduce the error by $\sqrt{10} \approx 3.2$; C barely changes it; D overshoots (error 0.0002).
- q: "What does this print?"
  code: |
    import numpy as np
    for i in range(3):
        rng = np.random.default_rng(5)
        print(rng.integers(0, 100))
  options: ["Three different numbers", "The same number three times", "An error", "0, 1, 2"]
  answer: B
  solution: |
    1. Each iteration creates a new generator with the same seed, 5.
    2. A freshly seeded generator always starts the same sequence, so the first draw is the same each time.
    3. The output is **the same number three times**, B. To get different numbers, create the generator once, before the loop.
:::

## Exercises

:::exercise [easy] Solve and check
Write `solve_checked(A, b)` returning a tuple `(x, rel_res)`: the solution of
$A\mathbf{x} = \mathbf{b}$ from `np.linalg.solve`, and the relative residual
$\lVert \mathbf{b} - A\mathbf{x} \rVert / \lVert \mathbf{b} \rVert$.

```python starter
import numpy as np

def solve_checked(A, b):
    pass
```

```python tests
import numpy as np
x, r = solve_checked(np.array([[2.0, 1.0], [1.0, 3.0]]), np.array([3.0, 5.0]))
assert np.allclose(x, [0.8, 1.4]), f"got {x}"
assert r < 1e-14
rng = np.random.default_rng(0)
A = rng.normal(size=(50, 50)) + 10 * np.eye(50); b = rng.normal(size=50)
x, r = solve_checked(A, b)
assert np.allclose(A @ x, b) and r < 1e-12
```

:::solution
```python
import numpy as np

def solve_checked(A, b):
    A = np.asarray(A, dtype=float)
    b = np.asarray(b, dtype=float)
    x = np.linalg.solve(A, b)
    rel_res = np.linalg.norm(b - A @ x) / np.linalg.norm(b)
    return x, rel_res
```
`solve` factorises $A$ and solves; the residual tells us how well the computed $\mathbf{x}$
satisfies the equations. Dividing by $\lVert \mathbf{b} \rVert$ makes it scale-free, so a value
near $10^{-16}$ means "solved to machine precision".
:::
:::

:::exercise [easy] Reproducible dice
Write `roll(n, seed)` returning `n` throws of a fair six-sided die (values 1 to 6) as an integer
array, reproducible from `seed`, and `fraction_sixes(n, seed)` returning the fraction of sixes.

```python starter
import numpy as np

def roll(n, seed):
    pass

def fraction_sixes(n, seed):
    pass
```

```python tests
import numpy as np
r = roll(10_000, seed=3)
assert r.shape == (10_000,) and r.min() == 1 and r.max() == 6, "values must be 1..6"
assert np.array_equal(roll(20, 9), roll(20, 9)), "same seed, same throws"
assert not np.array_equal(roll(20, 9), roll(20, 10))
f = fraction_sixes(60_000, seed=1)
assert abs(f - 1/6) < 0.01, f"expected about 1/6, got {f}"
```

:::solution
```python
import numpy as np

def roll(n, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(1, 7, size=n)

def fraction_sixes(n, seed):
    return (roll(n, seed) == 6).mean()
```
`integers(1, 7)` excludes 7, giving 1 to 6. The fraction is the mean of a boolean mask. With
60,000 throws the standard error of the fraction is $\sqrt{(1/6)(5/6)/60000} \approx 0.0015$,
so the test's tolerance of 0.01 is about six standard errors: a correct solution essentially
never fails.
:::
:::

:::exercise [medium] Normal modes of a long chain
Write `chain_frequencies(N, k=1.0, m=1.0)` returning the $N$ normal-mode angular frequencies
(increasing) of $N$ equal masses joined by $N + 1$ equal springs between two walls, using
`np.linalg.eigvalsh`.

```python starter
import numpy as np

def chain_frequencies(N, k=1.0, m=1.0):
    pass
```

```python tests
import numpy as np
w = chain_frequencies(3)
assert np.allclose(w, np.sqrt([2 - np.sqrt(2), 2, 2 + np.sqrt(2)])), f"got {w}"
for N in [1, 5, 40]:
    n = np.arange(1, N + 1)
    exact = 2 * np.sin(n * np.pi / (2 * (N + 1)))
    assert np.allclose(chain_frequencies(N), exact), f"N = {N}"
assert np.allclose(chain_frequencies(4, k=4.0, m=1.0), 2 * chain_frequencies(4)), "omega scales as sqrt(k/m)"
assert np.all(np.diff(chain_frequencies(10)) > 0), "increasing order"
```

:::hint
`K = k * (2*np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1))`. (Careful: the `k=` argument of
`np.eye` is the diagonal offset, not the spring constant.) Frequencies are square roots of the
eigenvalues of $K/m$.
:::

:::solution
```python
import numpy as np

def chain_frequencies(N, k=1.0, m=1.0):
    K = k * (2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1))
    return np.sqrt(np.linalg.eigvalsh(K / m))
```
Each interior mass feels the springs to both neighbours, giving the $2, -1, -1$ pattern; the
walls make the first and last rows also have 2 on the diagonal. `eigvalsh` returns the
eigenvalues of a symmetric matrix in increasing order, so the frequencies come out sorted. As
$N$ grows they fill the band $0 < \omega < 2\sqrt{k/m}$: the **dispersion relation** of a
one-dimensional crystal, the starting point of phonon physics.
:::
:::

:::exercise [medium] Monte Carlo integration with an error bar
Write `mc_integrate(f, a, b, N, rng)` returning `(estimate, std_error)` for
$\int_a^b f(x)\,dx$, using `N` uniform samples drawn from the generator `rng`. `f` is a
vectorised function.

```python starter
import numpy as np

def mc_integrate(f, a, b, N, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
est, err = mc_integrate(np.sin, 0, np.pi, 200_000, rng)
assert abs(est - 2) < 5 * err, f"{est} ± {err} should be near 2"
assert 0.0005 < err < 0.005, f"error bar {err} has the wrong size"
est, err = mc_integrate(lambda x: 3 * x**2, 0, 2, 100_000, np.random.default_rng(1))
assert abs(est - 8) < 5 * err
e1 = mc_integrate(np.exp, 0, 1, 10_000, np.random.default_rng(2))[1]
e2 = mc_integrate(np.exp, 0, 1, 1_000_000, np.random.default_rng(2))[1]
assert 7 < e1 / e2 < 13, "100 times more samples should shrink the error about 10 times"
c = mc_integrate(lambda x: 5.0 + 0 * x, 0, 2, 1000, np.random.default_rng(3))
assert abs(c[0] - 10) < 1e-12 and c[1] < 1e-12, "a constant has zero Monte Carlo error"
```

:::hint
Sample `x = rng.uniform(a, b, N)` and evaluate `y = (b - a) * f(x)`. The estimate is the mean of
`y`; the standard error is `y.std(ddof=1) / np.sqrt(N)`.
:::

:::solution
```python
import numpy as np

def mc_integrate(f, a, b, N, rng):
    x = rng.uniform(a, b, N)
    y = (b - a) * f(x)
    return y.mean(), y.std(ddof=1) / np.sqrt(N)
```
Each $(b - a) f(X)$ is an unbiased estimate of the integral, so their mean is too, with
standard error $s/\sqrt N$. `ddof=1` divides by $N - 1$, the unbiased sample variance. The
smoother $f$ is (the smaller its variance over the interval), the smaller the error; a constant
has no variance at all.
:::
:::

:::exercise [hard] The volume of a ball in d dimensions
The unit ball in $d$ dimensions has volume $V_d = \pi^{d/2} / \Gamma(d/2 + 1)$. Write
`ball_volume_mc(d, N, rng)` returning `(estimate, std_error)` by sampling `N` points uniformly
in the cube $[-1, 1]^d$, and `ball_volume_exact(d)` using `scipy.special.gamma`. Then think
about this: what happens to the relative error of the Monte Carlo estimate as $d$ grows with
$N$ fixed, and why?

```python starter
import numpy as np
from scipy.special import gamma

def ball_volume_mc(d, N, rng):
    pass

def ball_volume_exact(d):
    pass
```

```python tests
import numpy as np
assert abs(ball_volume_exact(2) - np.pi) < 1e-12
assert abs(ball_volume_exact(3) - 4 * np.pi / 3) < 1e-12
rng = np.random.default_rng(0)
for d in [2, 3, 5]:
    est, err = ball_volume_mc(d, 200_000, rng)
    assert abs(est - ball_volume_exact(d)) < 5 * err, f"d = {d}: {est} ± {err}"
e3, s3 = ball_volume_mc(3, 100_000, np.random.default_rng(1))
e8, s8 = ball_volume_mc(8, 100_000, np.random.default_rng(1))
assert s8 / e8 > 3 * s3 / e3, "the relative error should grow with dimension"
```

:::hint
Inside means the sum of squared coordinates is at most 1. Each sample contributes $2^d$ if
inside, else 0. For the thinking part: compare $V_d$ with the cube's volume $2^d$.
:::

:::solution
```python
import numpy as np
from scipy.special import gamma

def ball_volume_mc(d, N, rng):
    p = rng.uniform(-1, 1, size=(N, d))
    X = 2.0**d * ((p ** 2).sum(axis=1) <= 1)
    return X.mean(), X.std(ddof=1) / np.sqrt(N)

def ball_volume_exact(d):
    return np.pi ** (d / 2) / gamma(d / 2 + 1)
```
Each sample estimates the ball's volume as (cube volume) × (inside or not). The relative error
is $\sqrt{(1-p)/(pN)}$ where $p = V_d / 2^d$ is the fraction of the cube inside the ball. That
fraction collapses with dimension: about 0.52 for $d = 3$, 0.016 for $d = 8$ and
$2.5 \times 10^{-8}$ for $d = 20$. In high dimensions almost all of a cube's volume is in its
corners, so uniform sampling almost never hits the ball. Monte Carlo's $1/\sqrt N$ rate is
dimension-free, but the **constant** is not: good sampling (importance sampling, Markov chain
Monte Carlo) is what makes high-dimensional Monte Carlo work in practice.
:::
:::

:::exercise [hard] A resistor network
Four nodes are joined by resistors: 1 Ω between nodes 0 and 1, 2 Ω between 1 and 2, 2 Ω between
1 and 3, 1 Ω between 2 and 3, and 4 Ω between 0 and 3. Node 0 is held at $V_0 = 10$ V and node 2
is grounded ($V_2 = 0$). Write `node_voltages()` returning the array of the four node voltages,
and `source_current()` returning the current flowing out of the 10 V source into node 0.

Use **nodal analysis**: at each free node (1 and 3), the currents $(V_i - V_j)/R_{ij}$ to its
neighbours sum to zero (Kirchhoff's current law). Write these as a $2 \times 2$ linear system for
$V_1, V_3$, solve it, and assemble all four voltages.

```python starter
import numpy as np

def node_voltages():
    pass

def source_current():
    pass
```

```python tests
import numpy as np
V = node_voltages()
assert V.shape == (4,)
assert abs(V[0] - 10) < 1e-12 and abs(V[2]) < 1e-12, "fixed nodes"
# Kirchhoff's current law at the free nodes
I1 = (V[1] - V[0]) / 1 + (V[1] - V[2]) / 2 + (V[1] - V[3]) / 2
I3 = (V[3] - V[1]) / 2 + (V[3] - V[2]) / 1 + (V[3] - V[0]) / 4
assert abs(I1) < 1e-12 and abs(I3) < 1e-12, "currents must balance at nodes 1 and 3"
assert np.allclose(V, [10, 75/13, 0, 40/13]), f"got {V}"
assert abs(source_current() - 155/26) < 1e-12
```

:::hint
At node 1: $(V_1 - V_0)/1 + (V_1 - V_2)/2 + (V_1 - V_3)/2 = 0$. Move the known $V_0, V_2$ to the
right-hand side: $(1 + \tfrac12 + \tfrac12)V_1 - \tfrac12 V_3 = V_0/1 + V_2/2$. Do the same at
node 3. The source current is the total current leaving node 0 through its two resistors.
:::

:::solution
```python
import numpy as np

def node_voltages():
    V0, V2 = 10.0, 0.0
    # Unknowns: V1, V3
    A = np.array([[1/1 + 1/2 + 1/2, -1/2],
                  [-1/2,            1/2 + 1/1 + 1/4]])
    b = np.array([V0/1 + V2/2,
                  V2/1 + V0/4])
    V1, V3 = np.linalg.solve(A, b)
    return np.array([V0, V1, V2, V3])

def source_current():
    V = node_voltages()
    return (V[0] - V[1]) / 1 + (V[0] - V[3]) / 4
```
Each row of the system is Kirchhoff's current law at one free node: the diagonal entry is the
total conductance meeting that node, the off-diagonal entries are minus the conductances to
other free nodes, and conductances to fixed nodes move to the right-hand side. Solving gives
$V_1 = 75/13 \approx 5.77$ V and $V_3 = 40/13 \approx 3.08$ V. The source supplies
$(10 - V_1)/1 + (10 - V_3)/4 = 155/26 \approx 5.96$ A. The matrix is
symmetric and positive definite, as conductance matrices always are; circuit simulators such as
SPICE build exactly this kind of system with thousands of nodes.
:::
:::

:::summary
- `@` is the matrix product (`*` is element-wise). Apply one matrix to many row-vectors with `pos @ R.T`; `@`, `solve` and `eigh` broadcast over stacks of matrices.
- Solve $A\mathbf{x} = \mathbf{b}$ with `np.linalg.solve`, never `inv(A) @ b`; check the relative residual and the condition number. Use banded or sparse solvers (SciPy) for large structured systems such as discretised PDEs.
- For symmetric matrices use `eigh`/`eigvalsh`: real eigenvalues in increasing order, orthonormal eigenvectors in the **columns**. Normal-mode frequencies are square roots of the eigenvalues of $K/m$.
- Create one generator with `rng = np.random.default_rng(seed)` and draw from it (`random`, `uniform`, `normal`, `integers`, `choice`...). A seed makes results reproducible.
- Monte Carlo estimates come with an error bar $s/\sqrt N$: one more digit costs 100 times more samples, whatever the dimension, but the constant can grow badly with dimension.
:::
