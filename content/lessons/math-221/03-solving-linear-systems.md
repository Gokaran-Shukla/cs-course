---
title: "Solving linear systems"
minutes: 85
objectives:
  - "Interpret $A\\mathbf{x} = \\mathbf{b}$ through the row picture and the column picture, and recognise the three possible outcomes"
  - "Solve a system by Gaussian elimination and back substitution, by hand and in code"
  - "Explain why pivoting is needed in floating point and what the LU decomposition saves"
  - "Use the condition number to predict how many digits of a computed solution to trust"
  - "Describe the complete solution of a singular or rectangular system"
---

A metal rod one metre long has one end held at $0\,°\text{C}$ and the other at $100\,°\text{C}$, and
an electric current heats it evenly along its length. What is the temperature at each point once
everything settles down? An engineer chops the rod into 1000 small pieces. The physics says that
each piece's temperature is tied to its two neighbours by one simple equation, so the answer is
999 equations in 999 unknown temperatures. Weather forecasts, aircraft design, circuit simulators,
computer graphics and the training of many machine-learning models all end the same way: with a
linear system, often with millions of unknowns. This lesson is about solving them: exactly, fast,
and without being fooled by rounding errors.

## Two pictures of $A\mathbf{x} = \mathbf{b}$

A **system of linear equations** with $m$ equations and $n$ unknowns can always be written as one
matrix equation $A\mathbf{x} = \mathbf{b}$, where $A$ is the $m \times n$ **coefficient matrix**,
$\mathbf{x}$ the vector of unknowns and $\mathbf{b}$ the right-hand side:

$$
\begin{aligned} 2x + \phantom{2}y &= 5 \\ x - 3y &= -1 \end{aligned}
\qquad\Longleftrightarrow\qquad
\begin{pmatrix} 2 & 1 \\ 1 & -3 \end{pmatrix} \begin{pmatrix} x \\ y \end{pmatrix} = \begin{pmatrix} 5 \\ -1 \end{pmatrix}.
$$

Lesson 2's two ways of reading $A\mathbf{x}$ give two ways of seeing the problem.

* **Row picture.** Each equation is a line in the plane (a plane in $\mathbb{R}^3$, a
  "hyperplane" in higher dimensions). A solution is a point on all of them at once: here the lines
  $2x + y = 5$ and $x - 3y = -1$ cross at $(2, 1)$.
* **Column picture.** Find weights $x, y$ that combine the columns $(2, 1)$ and $(1, -3)$ into
  $(5, -1)$: $2(2, 1) + 1(1, -3) = (5, -1)$. So solving $A\mathbf{x} = \mathbf{b}$ asks whether
  $\mathbf{b}$ is in the **column space** of $A$, and if so, with which coordinates.

The row picture shows what can happen. Two lines in the plane either cross once, are parallel and
never meet, or are the same line. In every dimension there are exactly the same three possibilities:

| Outcome | Row picture | Column picture |
|---|---|---|
| exactly one solution | the hyperplanes meet in one point | $\mathbf{b}$ is in the column space, and the columns are independent |
| no solution | the hyperplanes have no common point | $\mathbf{b}$ is **not** in the column space |
| infinitely many solutions | they share a line, plane, ... | $\mathbf{b}$ is in the column space, and the columns are dependent |

A system with no solution is **inconsistent**. There is never "exactly two" solutions: if
$\mathbf{x}$ and $\mathbf{y}$ are both solutions then so is every point $\mathbf{x} + t(\mathbf{y} - \mathbf{x})$
on the line through them, because $A(\mathbf{y} - \mathbf{x}) = \mathbf{0}$.

## Gaussian elimination

The method every computer uses is the one you may have met at school, organised into an algorithm.
It rests on one observation: these **row operations** do not change the solutions of a system:

1. subtract a multiple of one equation from another;
2. swap two equations;
3. multiply an equation by a non-zero number.

Each can be undone by another row operation, so no solution is gained or lost. **Gaussian
elimination** uses operation 1 (and 2 when needed) to create zeros below the diagonal, column by
column, until the system is **upper triangular**. The entry used to clear a column is the
**pivot**; the number we multiply its row by is the **multiplier**,
$\ell_{ij} = a_{ij} / a_{jj}$.

A triangular system is easy, because the last equation has one unknown. **Back substitution**
solves it, then substitutes upwards:

$$
x_n = \frac{c_n}{u_{nn}}, \qquad
x_i = \frac{1}{u_{ii}} \Bigl( c_i - \sum_{j > i} u_{ij} x_j \Bigr) \quad \text{for } i = n-1, \dots, 1.
$$

:::example Elimination by hand
**Problem.** Solve

$$
\begin{aligned} 2x + \phantom{3}y + \phantom{9}z &= 3 \\ 4x + 3y + 3z &= 7 \\ 8x + 7y + 9z &= 21 \end{aligned}
$$

**Plan.** Clear column 1 below the first pivot (2), then column 2 below the second pivot, then
back-substitute. Write only the numbers, as the **augmented matrix** $[A \mid \mathbf{b}]$.

**Solution.**

1. Start: $\left(\begin{array}{ccc|c} 2 & 1 & 1 & 3 \\ 4 & 3 & 3 & 7 \\ 8 & 7 & 9 & 21 \end{array}\right)$.
2. Row 2 minus $2 \times$ row 1 (multiplier $\ell_{21} = 4/2 = 2$), and row 3 minus $4 \times$ row 1
   ($\ell_{31} = 8/2 = 4$): $\left(\begin{array}{ccc|c} 2 & 1 & 1 & 3 \\ 0 & 1 & 1 & 1 \\ 0 & 3 & 5 & 9 \end{array}\right)$.
3. The second pivot is 1. Row 3 minus $3 \times$ row 2 ($\ell_{32} = 3$):
   $\left(\begin{array}{ccc|c} 2 & 1 & 1 & 3 \\ 0 & 1 & 1 & 1 \\ 0 & 0 & 2 & 6 \end{array}\right)$.
4. Back substitution: $2z = 6$ gives $z = 3$; $y + z = 1$ gives $y = -2$; $2x + y + z = 3$ gives
   $2x = 2$, so $x = 1$.

**Check.** $2(1) + (-2) + 3 = 3$, $4(1) + 3(-2) + 3(3) = 7$, $8(1) + 7(-2) + 9(3) = 21$. ✓
The pivots were $2, 1, 2$, and their product, $4$, is $\det A$: row operation 1 never changes the
determinant, and the determinant of a triangular matrix is the product of its diagonal.
:::

Here is the algorithm in Python. Read it next to the worked example: the loop over `k` is one
column, and the inner loop over `i` is one row operation.

```python run
import numpy as np

def gauss_solve_naive(A, b):
    """Gaussian elimination WITHOUT pivoting, then back substitution."""
    U = np.array(A, dtype=float)
    c = np.array(b, dtype=float)
    n = len(c)
    for k in range(n - 1):                  # clear column k below the pivot U[k, k]
        for i in range(k + 1, n):
            m = U[i, k] / U[k, k]           # the multiplier
            U[i, k:] -= m * U[k, k:]        # row i minus m times row k
            c[i] -= m * c[k]
    x = np.zeros(n)
    for i in range(n - 1, -1, -1):          # back substitution, bottom row first
        x[i] = (c[i] - U[i, i + 1:] @ x[i + 1:]) / U[i, i]
    return x

A = [[2, 1, 1], [4, 3, 3], [8, 7, 9]]
b = [3, 7, 21]
print("our solution:  ", gauss_solve_naive(A, b))
print("numpy.solve:   ", np.linalg.solve(A, b))
```

How much work is this? Clearing column $k$ updates an $(n-k) \times (n-k)$ block, roughly
$2(n-k)^2$ floating-point operations (**flops**). Adding these up gives about $\tfrac23 n^3$ flops
for elimination, while back substitution is only about $n^2$. For $n = 1000$, elimination is
roughly $7 \times 10^8$ flops: well under a second on a laptop. For $n = 10^6$ it would be
$7 \times 10^{17}$, which is why huge systems are only solvable when they have special structure,
such as the rod's, where each equation involves only three unknowns (exercise 6).

## Pivoting: why the textbook method fails on a computer

The naive code divides by `U[k, k]`. If a pivot is zero, it crashes; the fix is to swap in a lower
row with a non-zero entry in that column (row operation 2). But a pivot that is merely **tiny** is
worse, because it does not crash: it silently returns nonsense. Consider

$$
\begin{pmatrix} 10^{-20} & 1 \\ 1 & 1 \end{pmatrix} \begin{pmatrix} x \\ y \end{pmatrix} = \begin{pmatrix} 1 \\ 2 \end{pmatrix},
$$

whose exact solution is extremely close to $x = y = 1$. Without pivoting, the multiplier is
$10^{20}$, and the second equation becomes $(1 - 10^{20})\,y = 2 - 10^{20}$. In 64-bit floating
point, which keeps about 16 significant digits, $1 - 10^{20}$ and $2 - 10^{20}$ both round to
$-10^{20}$. So $y = 1$ (fine), and then $10^{-20}x = 1 - y = 0$ gives $x = 0$. Completely wrong.

The cure is **partial pivoting**: before clearing column $k$, swap up the row whose entry in
column $k$ is largest in absolute value. Then every multiplier has $\lvert \ell_{ik} \rvert \le 1$,
rounding errors are never magnified by huge multipliers, and the method is reliable in practice.
Every serious solver, including `np.linalg.solve`, pivots.

```python run
import numpy as np

def gauss_solve_naive(A, b):
    U, c = np.array(A, float), np.array(b, float); n = len(c)
    for k in range(n - 1):
        for i in range(k + 1, n):
            m = U[i, k] / U[k, k]; U[i, k:] -= m * U[k, k:]; c[i] -= m * c[k]
    x = np.zeros(n)
    for i in range(n - 1, -1, -1):
        x[i] = (c[i] - U[i, i + 1:] @ x[i + 1:]) / U[i, i]
    return x

A = [[1e-20, 1], [1, 1]]
b = [1, 2]
print("without pivoting:", gauss_solve_naive(A, b))
print("swap the rows first:", gauss_solve_naive(A[::-1], b[::-1]))   # partial pivoting by hand
print("np.linalg.solve:", np.linalg.solve(A, b))
```

:::note Why this matters beyond toy examples
The matrix above is not "nearly singular": its determinant is about $-1$ and its inverse is
harmless. The problem was entirely the *algorithm*. Numerical analysts call an algorithm **stable**
if it gives the exact answer to a slightly perturbed problem. Elimination without pivoting is
unstable; with partial pivoting it is stable for practically every matrix met in practice.
Trefethen and Bau's *Numerical Linear Algebra* (lectures 20 to 22) tells the full story.
:::

## The LU decomposition: elimination, remembered

Elimination does two separate jobs: it transforms $A$ into $U$, and it applies the same steps to
$\mathbf{b}$. If you have to solve with the same $A$ and many right-hand sides (a new $\mathbf{b}$
for every time step, or every load on a bridge), redoing the $\tfrac23 n^3$ work each time is
wasteful. Instead, **record the multipliers**.

Put the multipliers $\ell_{ij}$ below the diagonal of a matrix $L$ with ones on its diagonal.
Then

$$
A = LU, \qquad L \text{ unit lower triangular}, \quad U \text{ upper triangular}.
$$

For the worked example, the multipliers were $\ell_{21} = 2$, $\ell_{31} = 4$, $\ell_{32} = 3$:

$$
\begin{pmatrix} 2 & 1 & 1 \\ 4 & 3 & 3 \\ 8 & 7 & 9 \end{pmatrix}
= \begin{pmatrix} 1 & 0 & 0 \\ 2 & 1 & 0 \\ 4 & 3 & 1 \end{pmatrix}
  \begin{pmatrix} 2 & 1 & 1 \\ 0 & 1 & 1 \\ 0 & 0 & 2 \end{pmatrix}.
$$

Why does this work? Elimination says $U$ is obtained from $A$ by subtracting multiples of earlier
rows; read backwards, row $i$ of $A$ is row $i$ of $U$ **plus** $\ell_{ij}$ times row $j$ of $U$
for each $j < i$, and that is exactly row $i$ of $LU$.

With $A = LU$, solving $A\mathbf{x} = \mathbf{b}$ means solving $L(U\mathbf{x}) = \mathbf{b}$ in two
triangular steps: **forward substitution** for $L\mathbf{c} = \mathbf{b}$, then back substitution
for $U\mathbf{x} = \mathbf{c}$. Each costs about $n^2$ flops. With pivoting, the row swaps are
recorded in a **permutation matrix** $P$ (the identity with its rows shuffled), and the
factorisation reads $PA = LU$; SciPy's `scipy.linalg.lu` returns it as $A = PLU$, with its $P$
being the transpose of ours.

```python run
import numpy as np
import scipy.linalg as sla
import time

A = np.array([[2, 1, 1], [4, 3, 3], [8, 7, 9]], dtype=float)
P, L, U = sla.lu(A)                     # SciPy's convention: A = P @ L @ U
print("L =\n", L.round(4), "\nU =\n", U.round(4))
print("P @ L @ U == A:", np.allclose(P @ L @ U, A))

# factor once, solve many times
rng = np.random.default_rng(0)
n, k = 400, 200
M = rng.normal(size=(n, n))
rhs = rng.normal(size=(k, n))

t0 = time.perf_counter()
x1 = [np.linalg.solve(M, b) for b in rhs]             # factorises M every time
t1 = time.perf_counter()
lu_piv = sla.lu_factor(M)                              # factorise once ...
x2 = [sla.lu_solve(lu_piv, b) for b in rhs]            # ... then two triangular solves each
t2 = time.perf_counter()
print(f"solve each time: {t1 - t0:.3f} s,  factor once: {t2 - t1:.3f} s")
print("same answers:", np.allclose(x1, x2))
```

Notice that SciPy pivoted even on our small example: its $U$ starts with the row $(8, 7, 9)$,
because 8 is the largest entry of the first column.

## Conditioning: how far can you trust the answer?

Pivoting protects against a bad *algorithm*. Some *problems* are sensitive whatever algorithm you
use. Take the lines $x + y = 2$ and $x + 1.0001\,y = 2.0001$: they cross at $(1, 1)$, but they are
almost parallel, so nudging the second right-hand side to $2.0002$ moves the crossing all the way
to $(0, 2)$. A change in the fourth decimal place of the data changed the answer completely.

The **condition number** $\kappa(A)$ measures this sensitivity. It is the largest possible ratio

$$
\frac{\text{relative change in } \mathbf{x}}{\text{relative change in } \mathbf{b}},
$$

and lesson 6 shows it equals $\sigma_{\max}/\sigma_{\min}$, the ratio of the largest and smallest
**singular values** of $A$. NumPy computes it with `np.linalg.cond`. A useful rule of thumb:

> **If $\kappa(A) \approx 10^k$, expect to lose about $k$ of the 16 significant digits of
> double precision.**

A famous badly conditioned family is the **Hilbert matrix**, $h_{ij} = 1/(i + j - 1)$. It appears
naturally when you fit polynomials by least squares (lesson 7). Watch the digits disappear:

```python run
import numpy as np
from scipy.linalg import hilbert

for n in [4, 8, 12, 15]:
    H = hilbert(n)
    x_true = np.ones(n)
    b = H @ x_true
    x = np.linalg.solve(H, b)
    err = np.linalg.norm(x - x_true) / np.linalg.norm(x_true)
    print(f"n = {n:2}: cond = {np.linalg.cond(H):8.1e},  relative error = {err:8.1e}")
```

For $n = 4$ the condition number is about $1.6 \times 10^4$ and the answer is good to about 13
digits; for $n = 8$ ($\kappa \approx 1.5 \times 10^{10}$) only about 7 digits survive; by $n = 12$
($\kappa \approx 10^{16}$) the computed "solution" is wrong in its first or second digit, and by
$n = 15$ it is garbage. (The exact errors depend on your machine's arithmetic library, but their
sizes follow the rule of thumb.) This is not a bug in `solve`: the data itself, rounded to 16
digits, no longer determines the answer.

:::warning Never invert a matrix to solve a system
It is tempting to write `x = np.linalg.inv(A) @ b`, because $\mathbf{x} = A^{-1}\mathbf{b}$ on paper.
Don't. Computing the inverse costs about three times as much as one LU factorisation, it is less
accurate, and for large sparse matrices (like the rod's) the inverse is completely full even when
$A$ has three non-zeros per row. Use `np.linalg.solve(A, b)`, or `lu_factor` and `lu_solve` for
many right-hand sides. When you see $A^{-1}\mathbf{b}$ in a formula, read it as "the solution of
$A\mathbf{x} = \mathbf{b}$".
:::

:::example The heated rod
**Problem.** Model the rod with $N = 999$ interior points $x_i = ih$, $h = 1/1000$, ends
$T_0 = 0$ and $T_{1000} = 100$, and uniform heating. The physics (a balance of heat flowing in from
each neighbour) gives, for each interior point,

$$
-T_{i-1} + 2T_i - T_{i+1} = h^2 q, \qquad q = 200.
$$

Find the temperature at the middle, $x = 0.5$, and compare with the exact solution of the
underlying differential equation, $T(x) = 200x - 100x^2$.

**Plan.** Build the $999 \times 999$ **tridiagonal** matrix (2 on the diagonal, $-1$ just above
and below), put the known end temperatures into the right-hand side, and solve.

**Solution.**

1. Equation $i = 1$ contains $T_0 = 0$ and equation $i = 999$ contains $T_{1000} = 100$. Moving
   them to the right gives $\mathbf{b} = h^2 q\,(1, \dots, 1) + (0, \dots, 0, 100)$.
2. Build $A$ and $\mathbf{b}$ and call `solve`.

```python run
import numpy as np

N, q = 999, 200.0
h = 1 / (N + 1)
x = np.arange(1, N + 1) * h
A = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)     # tridiagonal
b = h**2 * q * np.ones(N)
b[-1] += 100                                              # the hot end, moved to the right
T = np.linalg.solve(A, b)
print("T(0.5) =", T[499].round(6), " at x =", x[499])
print("max difference from 200x - 100x^2:", np.abs(T - (200 * x - 100 * x**2)).max())
print("non-zeros in A:", np.count_nonzero(A), "of", A.size)
```

**Check.** $T(0.5) = 75$, matching $200(0.5) - 100(0.25) = 75$, and the whole computed profile
agrees with the exact one to about $10^{-11}$. (For a quadratic temperature profile, the
three-point formula happens to be exact, so the only errors are rounding errors.)

**Reflection.** Only 2995 of the matrix's 998,001 entries are non-zero. A dense solver ignores
that and spends about $\tfrac23 N^3 \approx 7 \times 10^8$ flops. Exercise 6 asks you to write a
solver that uses the structure and needs only about $8N$ flops.
:::

## Singular and rectangular systems

When $A$ is square and invertible, elimination finds $n$ non-zero pivots and one solution. When
$A$ is singular or not square, elimination still works; it just produces a staircase shape, called
**row echelon form**, instead of a full triangle. For example,

$$
\left(\begin{array}{cccc|c} 1 & 2 & 0 & 3 & 5 \\ 0 & 0 & 1 & 4 & 6 \\ 0 & 0 & 0 & 0 & 0 \end{array}\right).
$$

The first non-zero entry in each row is a pivot. Columns with a pivot hold **pivot variables**
(here $x_1$ and $x_3$); the other columns hold **free variables** ($x_2$ and $x_4$), which can take
any value. Everything about the system can be read off:

* The **rank** of $A$ is the number of pivots (here 2).
* **Consistency.** A row $(0 \ \cdots \ 0 \mid d)$ with $d \neq 0$ says $0 = d$: no solution.
  Equivalently, $A\mathbf{x} = \mathbf{b}$ is solvable exactly when
  $\operatorname{rank}[A \mid \mathbf{b}] = \operatorname{rank} A$ (the test you wrote as `in_span`
  in lesson 1).
* **The complete solution.** Set the free variables to parameters, $x_2 = s$ and $x_4 = t$, and solve
  for the pivot variables: $x_3 = 6 - 4t$ and $x_1 = 5 - 2s - 3t$. So

$$
\mathbf{x} = \underbrace{\begin{pmatrix} 5 \\ 0 \\ 6 \\ 0 \end{pmatrix}}_{\mathbf{x}_p}
+ s \begin{pmatrix} -2 \\ 1 \\ 0 \\ 0 \end{pmatrix}
+ t \begin{pmatrix} -3 \\ 0 \\ -4 \\ 1 \end{pmatrix}.
$$

This is the general pattern: **every solution is one particular solution plus a vector from the
kernel**, $\mathbf{x} = \mathbf{x}_p + \mathbf{x}_n$ with $A\mathbf{x}_n = \mathbf{0}$. The kernel has
one basis vector per free variable. Since every column is either a pivot column (counted by the
rank) or a free column (counted by $\dim\ker A$), this also **proves rank–nullity** from lesson 2:
$\operatorname{rank} A + \dim\ker A = n$.

When there are more equations than unknowns ($m > n$), as with measurements that contain noise,
there is usually **no** exact solution, and asking for one is the wrong question. The right
question, "which $\mathbf{x}$ comes closest?", is **least squares**, the subject of lesson 7.

:::warning Common mistakes
1. **Computing `inv(A) @ b`.** Slower and less accurate than `np.linalg.solve(A, b)`. See the box above.
2. **Forgetting to pivot in your own code.** Naive elimination crashes on a zero pivot and, worse,
   silently returns garbage on a tiny one.
3. **Trusting all 16 printed digits.** The computed answer is only as good as
   $\kappa(A) \times 10^{-16}$ allows. Check `np.linalg.cond(A)` when results look odd.
4. **Integer arrays in elimination.** If `A` has an integer dtype, `U[i] -= m * U[k]` truncates the
   fractions. Convert with `np.array(A, dtype=float)` first.
5. **Treating "singular" as "error".** A singular system has either no solution or infinitely many.
   `np.linalg.solve` refuses both with `LinAlgError`, but the infinite case has a perfectly good
   description: particular solution plus kernel.
6. **Testing singularity with `det(A) == 0`.** In floating point, a singular matrix rarely gives an
   exact zero determinant, and a tiny determinant does not mean near-singularity (lesson 2). Use
   the rank or the condition number.
:::

:::quiz Quick check
- q: "Gaussian elimination on a $3 \\times 3$ system ends with the last row $(0 \\ 0 \\ 0 \\mid 5)$. What can you conclude?"
  options: ["The system has exactly one solution", "The system has no solution", "The system has infinitely many solutions", "$x_3 = 5$"]
  answer: B
  solution: |
    1. The last row encodes the equation $0x_1 + 0x_2 + 0x_3 = 5$, that is $0 = 5$.
    2. No values of the unknowns satisfy it, so the system is inconsistent: **no solution**.
    3. D misreads the row: $x_3$'s coefficient is 0, not 1. C would need the row to be all zeros, *including* the right-hand side.
- q: "Roughly how many flops does Gaussian elimination take for an $n \\times n$ system, and how many does each extra right-hand side cost once $A = LU$ is known?"
  options: ["$n^2$ and $n$", "$\\tfrac23 n^3$ and about $2n^2$", "$n^3$ and $n^3$", "$2^n$ and $n^2$"]
  answer: B
  solution: |
    1. Clearing column $k$ updates an $(n-k) \times (n-k)$ block at about 2 flops per entry; summing over $k$ gives about $\tfrac23 n^3$.
    2. With $L$ and $U$ stored, a new $\mathbf{b}$ needs one forward and one back substitution, about $n^2$ flops each, so about $2n^2$.
    3. That is the whole point of LU: the expensive cubic part is paid once.
- q: "Which statements about partial pivoting are true? Select all that apply."
  type: multi
  options: ["It swaps rows so that the pivot is the largest entry (in absolute value) in its column", "It makes every multiplier at most 1 in absolute value", "It makes a badly conditioned matrix well conditioned", "`np.linalg.solve` uses it"]
  answer: [A, B, D]
  solution: |
    1. A is the definition.
    2. B follows: each multiplier is an entry divided by the largest entry in its column.
    3. C is false: conditioning is a property of the *problem*. Pivoting fixes the *algorithm*; the Hilbert matrix stays just as sensitive.
    4. D is true: NumPy calls LAPACK's LU routine, which pivots.
- q: "A matrix has condition number about $10^{12}$. Working in double precision (about 16 digits), roughly how many correct significant digits should you expect in the solution of $A\\mathbf{x} = \\mathbf{b}$?"
  options: ["16", "12", "4", "0"]
  answer: C
  solution: |
    1. Rule of thumb: a condition number of $10^k$ costs about $k$ digits.
    2. $16 - 12 = 4$ digits remain.
    3. B confuses digits lost with digits kept; A ignores conditioning; D would need $\kappa \approx 10^{16}$.
:::

## Exercises

:::exercise [easy] Back substitution
Write `back_substitute(U, c)` that solves $U\mathbf{x} = \mathbf{c}$ for an upper-triangular $U$
with non-zero diagonal, starting from the last row.

```python starter
import numpy as np

def back_substitute(U, c):
    pass
```

```python tests
import numpy as np
U = np.array([[2.0, 1, 1], [0, 1, 1], [0, 0, 2]])
assert np.allclose(back_substitute(U, [3, 1, 6]), [1, -2, 3]), "the worked example"
rng = np.random.default_rng(2)
T = np.triu(rng.normal(size=(6, 6))) + 5 * np.eye(6)
c = rng.normal(size=6)
assert np.allclose(T @ back_substitute(T, c), c), "U x should give back c"
assert np.allclose(back_substitute(np.array([[4.0]]), [2]), [0.5])
```

:::solution
```python
import numpy as np

def back_substitute(U, c):
    U = np.asarray(U, dtype=float)
    c = np.asarray(c, dtype=float)
    n = len(c)
    x = np.zeros(n)
    for i in range(n - 1, -1, -1):
        x[i] = (c[i] - U[i, i + 1:] @ x[i + 1:]) / U[i, i]
    return x
```
Row $i$ only involves $x_i, \dots, x_n$, and $x_{i+1}, \dots, x_n$ are already known when we reach
it, so one subtraction of a dot product and one division finish it. For the last row the slice
`U[i, i+1:]` is empty and the dot product is 0. The two nested levels (the loop and the dot
product) give about $n^2$ flops in total.
:::
:::

:::exercise [easy] One, none or infinitely many
Write `classify(A, b)` returning the string `"unique"`, `"none"` or `"infinite"`, using ranks:
compare $\operatorname{rank} A$, $\operatorname{rank}[A \mid \mathbf{b}]$ and the number of unknowns.

```python starter
import numpy as np

def classify(A, b):
    pass
```

```python tests
import numpy as np
assert classify([[2, 1], [1, -3]], [5, -1]) == "unique"
assert classify([[1, 1], [2, 2]], [1, 3]) == "none", "parallel lines"
assert classify([[1, 1], [2, 2]], [1, 2]) == "infinite", "the same line twice"
assert classify([[1, 2, 3], [2, 4, 6]], [6, 12]) == "infinite", "more unknowns than equations"
assert classify([[1, 0], [0, 1], [1, 1]], [1, 2, 3]) == "unique", "3 equations, consistent"
assert classify([[1, 0], [0, 1], [1, 1]], [1, 2, 4]) == "none"
```

:::solution
```python
import numpy as np

def classify(A, b):
    A = np.asarray(A, dtype=float)
    Ab = np.column_stack([A, b])
    r, rb, n = np.linalg.matrix_rank(A), np.linalg.matrix_rank(Ab), A.shape[1]
    if rb > r:
        return "none"          # b adds a new direction: not in the column space
    return "unique" if r == n else "infinite"
```
If appending $\mathbf{b}$ raises the rank, $\mathbf{b}$ is outside the column space: no solution.
Otherwise there is a solution, and it is unique exactly when the kernel is $\{\mathbf{0}\}$, which by
rank–nullity means rank $= n$ (no free variables). Note that the number of **equations** does not
decide anything by itself: the last two tests have 3 equations in 2 unknowns, one consistent and
one not.
:::
:::

:::exercise [medium] Elimination with partial pivoting
Write `gauss_solve(A, b)` that solves a square system by Gaussian elimination **with partial
pivoting** and back substitution. Raise `ValueError` if the matrix is singular (treat a pivot with
absolute value below `1e-12` times the largest entry of `A` as zero).

```python starter
import numpy as np

def gauss_solve(A, b):
    pass
```

```python tests
import numpy as np
assert np.allclose(gauss_solve([[2, 1, 1], [4, 3, 3], [8, 7, 9]], [3, 7, 21]), [1, -2, 3])
assert np.allclose(gauss_solve([[1e-20, 1], [1, 1]], [1, 2]), [1, 1]), "pivoting must rescue this"
assert np.allclose(gauss_solve([[0, 1], [1, 0]], [2, 3]), [3, 2]), "a zero pivot needs a swap"
rng = np.random.default_rng(4)
M, v = rng.normal(size=(8, 8)), rng.normal(size=8)
assert np.allclose(gauss_solve(M, v), np.linalg.solve(M, v))
try:
    gauss_solve([[1, 2], [2, 4]], [1, 2])
    raise AssertionError("a singular matrix should raise ValueError")
except ValueError:
    pass
```

:::hint
At step $k$, `p = k + np.argmax(np.abs(U[k:, k]))` is the row of the largest candidate pivot.
Swap rows `k` and `p` of `U` **and** entries `k` and `p` of `c`. In NumPy, `U[[k, p]] = U[[p, k]]`
swaps two rows. Remember to check the last pivot `U[n-1, n-1]` too.
:::

:::solution
```python
import numpy as np

def gauss_solve(A, b):
    U = np.array(A, dtype=float)
    c = np.array(b, dtype=float)
    n = len(c)
    tol = 1e-12 * max(np.abs(U).max(), 1e-300)
    for k in range(n):
        p = k + np.argmax(np.abs(U[k:, k]))      # largest entry in column k, at or below row k
        if abs(U[p, k]) < tol:
            raise ValueError("matrix is singular (to working precision)")
        if p != k:
            U[[k, p]] = U[[p, k]]
            c[[k, p]] = c[[p, k]]
        for i in range(k + 1, n):
            m = U[i, k] / U[k, k]
            U[i, k:] -= m * U[k, k:]
            c[i] -= m * c[k]
    x = np.zeros(n)
    for i in range(n - 1, -1, -1):
        x[i] = (c[i] - U[i, i + 1:] @ x[i + 1:]) / U[i, i]
    return x
```
The loop runs to `n` (not `n - 1`) so that the last pivot is also checked for singularity; for
`k = n - 1` there is nothing below it to clear. The tolerance is **relative** to the size of the
entries: a pivot of `1e-13` is negligible in a matrix of entries near 1 but perfectly healthy in a
matrix whose entries are all near `1e-12`.
:::
:::

:::exercise [medium] LU without pivoting
Write `lu(A)` returning `(L, U)` with $L$ unit lower triangular, $U$ upper triangular and
$LU = A$, by Gaussian elimination without pivoting (assume no zero pivots occur). Store each
multiplier in $L$ as you use it.

```python starter
import numpy as np

def lu(A):
    pass

L, U = lu([[2, 1, 1], [4, 3, 3], [8, 7, 9]])
print(L, U, sep="\n")
```

```python tests
import numpy as np
L, U = lu([[2, 1, 1], [4, 3, 3], [8, 7, 9]])
assert np.allclose(L, [[1, 0, 0], [2, 1, 0], [4, 3, 1]]), "L holds the multipliers 2, 4, 3"
assert np.allclose(U, [[2, 1, 1], [0, 1, 1], [0, 0, 2]])
rng = np.random.default_rng(8)
A = rng.normal(size=(5, 5)) + 6 * np.eye(5)
L, U = lu(A)
assert np.allclose(L @ U, A), "L @ U must rebuild A"
assert np.allclose(np.triu(L, 1), 0) and np.allclose(np.diag(L), 1), "L is unit lower triangular"
assert np.allclose(np.tril(U, -1), 0), "U is upper triangular"
```

:::hint
Start with `L = np.eye(n)` and `U = A` as floats. When you compute `m = U[i, k] / U[k, k]`, store
it with `L[i, k] = m` before updating row `i`.
:::

:::solution
```python
import numpy as np

def lu(A):
    U = np.array(A, dtype=float)
    n = U.shape[0]
    L = np.eye(n)
    for k in range(n - 1):
        for i in range(k + 1, n):
            L[i, k] = U[i, k] / U[k, k]
            U[i, k:] -= L[i, k] * U[k, k:]
    return L, U
```
The code is elimination with one extra line: the multipliers, which elimination computes anyway,
are saved instead of thrown away. That is why the factorisation costs the same $\tfrac23 n^3$ flops
as one solve, and why every later solve is cheap. The test matrix adds $6I$ to make it
**diagonally dominant**, which guarantees non-zero pivots without pivoting.
:::
:::

:::exercise [hard] A tridiagonal solver in linear time
For a tridiagonal system (sub-diagonal `a`, diagonal `d`, super-diagonal `e`; `a[0]` and `e[-1]`
are unused), elimination only ever touches three diagonals. Write `solve_tridiagonal(a, d, e, b)`
that does elimination and back substitution in $O(n)$ operations (this is the **Thomas
algorithm**), without building any $n \times n$ matrix. Use it to solve the rod with $N = 999$ and
confirm $T(0.5) = 75$.

```python starter
import numpy as np

def solve_tridiagonal(a, d, e, b):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(6)
n = 50
a, e = rng.normal(size=n), rng.normal(size=n)
d = 4 + np.abs(a) + np.abs(e)              # diagonally dominant: no pivoting needed
b = rng.normal(size=n)
A = np.diag(d) + np.diag(a[1:], -1) + np.diag(e[:-1], 1)
assert np.allclose(solve_tridiagonal(a, d, e, b), np.linalg.solve(A, b))
N = 999; h = 1 / (N + 1)
rhs = h**2 * 200 * np.ones(N); rhs[-1] += 100
T = solve_tridiagonal(-np.ones(N), 2 * np.ones(N), -np.ones(N), rhs)
assert abs(T[499] - 75) < 1e-6, "the middle of the rod is at 75 degrees"
```

:::hint
Going down: row $i$ has only one entry below the diagonal, `a[i]`, so clearing it needs one
multiplier `m = a[i] / d'[i-1]`, which changes only `d'[i]` (by `m * e[i-1]`) and `b'[i]`. Going
up: `x[i] = (b'[i] - e[i] * x[i+1]) / d'[i]`. Work on copies so you do not change the caller's
arrays.
:::

:::solution
```python
import numpy as np

def solve_tridiagonal(a, d, e, b):
    n = len(d)
    dp = np.array(d, dtype=float)       # modified diagonal
    bp = np.array(b, dtype=float)       # modified right-hand side
    for i in range(1, n):
        m = a[i] / dp[i - 1]
        dp[i] -= m * e[i - 1]
        bp[i] -= m * bp[i - 1]
    x = np.zeros(n)
    x[-1] = bp[-1] / dp[-1]
    for i in range(n - 2, -1, -1):
        x[i] = (bp[i] - e[i] * x[i + 1]) / dp[i]
    return x
```
Each step of the downward sweep does a constant amount of work, so the whole solve is about $8n$
flops instead of $\tfrac23 n^3$; for the rod that is about 8,000 instead of 700 million. Nothing is
filled in: eliminating the single sub-diagonal entry of row $i$ only changes row $i$'s diagonal.
Structure like this (**sparsity**) is what makes systems with millions of unknowns solvable, and
SciPy's `scipy.linalg.solve_banded` and the `scipy.sparse` package exploit it in general. Without
pivoting this is only safe for well-behaved matrices, such as diagonally dominant ones like the rod's.
:::
:::

:::exercise [hard] Interpolation and the Vandermonde trap
The polynomial $p(x) = c_0 + c_1 x + \dots + c_{n-1}x^{n-1}$ passes through $n$ points
$(x_i, y_i)$ with distinct $x_i$ exactly when $V\mathbf{c} = \mathbf{y}$, where $V$ is the
**Vandermonde matrix** with $v_{ij} = x_i^{\,j}$. Write `interpolate(xs, ys)` returning the
coefficients $c_0, \dots, c_{n-1}$. Then print the condition number of $V$ for $n = 5, 10, 20$
equally spaced points in $[0, 1]$ and explain what it means for high-degree interpolation.

```python starter
import numpy as np

def interpolate(xs, ys):
    pass
```

```python tests
import numpy as np
xs = [0, 1, 2, 3]
ys = [1 - 2 * x + x**3 for x in xs]
assert np.allclose(interpolate(xs, ys), [1, -2, 0, 1]), "recovers 1 - 2x + x^3"
assert np.allclose(interpolate([2, 5], [7, 1]), [11, -2]), "the line through (2,7) and (5,1)"
xs = np.linspace(-1, 1, 7); ys = np.cos(xs)
c = interpolate(xs, ys)
assert np.allclose(np.polyval(c[::-1], xs), ys), "the polynomial must pass through every point"
```

:::hint
`np.vander(xs, increasing=True)` builds $V$ with columns $1, x, x^2, \dots$. Then solve.
`np.polyval` wants the highest power first, hence `c[::-1]` in the tests.
:::

:::solution
```python
import numpy as np

def interpolate(xs, ys):
    V = np.vander(np.asarray(xs, dtype=float), increasing=True)
    return np.linalg.solve(V, np.asarray(ys, dtype=float))

for n in [5, 10, 20]:
    V = np.vander(np.linspace(0, 1, n), increasing=True)
    print(n, f"{np.linalg.cond(V):.1e}")
```
The condition numbers grow explosively: roughly $2.6 \times 10^{3}$, $1.6 \times 10^{7}$ and
$3 \times 10^{15}$ (the last one is approximate, because computing such huge condition numbers
is itself inaccurate). The columns $x^{j}$ for large $j$ all look alike on $[0, 1]$ (very flat
near 0, steep near 1), so they are nearly dependent. With 20 points you can trust only a digit or
so of the coefficients, even though the interpolating polynomial is unique in exact arithmetic.
The cure is a better basis, such as Chebyshev polynomials, or barycentric interpolation; see
Trefethen's *Approximation Theory and Approximation Practice*.
:::
:::

:::exercise [hard] The complete solution in code
Write `complete_solution(A, b)` returning a pair `(xp, N)`: a particular solution `xp` of
$A\mathbf{x} = \mathbf{b}$ and a matrix `N` whose columns are a basis of $\ker A$ (with 0 columns
if the kernel is trivial). Raise `ValueError` if the system is inconsistent. You may use
`scipy.linalg.null_space` and `np.linalg.lstsq` (which returns a solution whenever one exists;
lesson 7 explains it). Test it on the echelon example from the lesson.

```python starter
import numpy as np
from scipy.linalg import null_space

def complete_solution(A, b):
    pass
```

```python tests
import numpy as np
A = np.array([[1, 2, 0, 3], [0, 0, 1, 4], [0, 0, 0, 0]], dtype=float)
b = np.array([5, 6, 0], dtype=float)
xp, N = complete_solution(A, b)
assert np.allclose(A @ xp, b), "xp must solve the system"
assert N.shape == (4, 2), "two free variables: a 2-dimensional kernel"
assert np.allclose(A @ N, 0), "kernel vectors map to zero"
assert np.allclose(A @ (xp + N @ [3.0, -1.5]), b), "particular + kernel is still a solution"
xp, N = complete_solution([[2, 1], [1, -3]], [5, -1])
assert np.allclose(xp, [2, 1]) and N.shape == (2, 0), "unique solution: trivial kernel"
try:
    complete_solution([[1, 1], [2, 2]], [1, 3])
    raise AssertionError("inconsistent system should raise ValueError")
except ValueError:
    pass
```

:::hint
Get a candidate with `xp = np.linalg.lstsq(A, b, rcond=None)[0]`, then check whether it really
solves the system with `np.allclose(A @ xp, b)`; if not, no solution exists.
:::

:::solution
```python
import numpy as np
from scipy.linalg import null_space

def complete_solution(A, b):
    A = np.asarray(A, dtype=float)
    b = np.asarray(b, dtype=float)
    xp = np.linalg.lstsq(A, b, rcond=None)[0]
    if not np.allclose(A @ xp, b):
        raise ValueError("the system is inconsistent: b is not in the column space")
    return xp, null_space(A)
```
`lstsq` always returns the $\mathbf{x}$ that makes $\lVert A\mathbf{x} - \mathbf{b} \rVert$ as small
as possible; if that minimum is zero, the system is consistent and $\mathbf{x}$ is a genuine
solution. The particular solution it returns is not $(5, 0, 6, 0)$ from the lesson but another one
(the one of smallest length, lesson 6); both differ by a kernel vector, which is exactly what
"particular plus kernel" predicts. The kernel basis from `null_space` is also different from the
lesson's, but spans the same plane.
:::
:::

:::summary
- $A\mathbf{x} = \mathbf{b}$ has a **row picture** (intersecting hyperplanes) and a **column picture** (is $\mathbf{b}$ a combination of the columns?). There is always exactly one, no, or infinitely many solutions.
- **Gaussian elimination** uses row operations to reach upper-triangular form in about $\tfrac23 n^3$ flops; **back substitution** finishes in about $n^2$.
- **Partial pivoting** (largest pivot in the column) is essential in floating point: tiny pivots silently destroy accuracy.
- Elimination records itself as $PA = LU$. Factor once, then each new right-hand side costs two triangular solves. **Never** compute `inv(A) @ b`.
- The **condition number** $\kappa(A)$ measures sensitivity: with $\kappa \approx 10^k$, expect to lose about $k$ of the 16 digits. Bad conditioning is a property of the problem, not the algorithm.
- In general the solutions are **particular solution + kernel**; pivots count the rank and free variables count the kernel, which proves rank–nullity. Structure such as tridiagonality can make solving dramatically cheaper.
:::
