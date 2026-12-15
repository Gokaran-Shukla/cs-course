---
title: "Eigenvalues and eigenvectors"
minutes: 85
objectives:
  - "Explain what eigenvalues and eigenvectors are, geometrically and algebraically"
  - "Find the eigenvalues and eigenvectors of small matrices by hand and of large ones with NumPy"
  - "Diagonalise a matrix and use it to compute powers and predict long-run behaviour"
  - "State the spectral theorem for symmetric matrices and use `eigh`"
  - "Compute the dominant eigenvector by power iteration and explain its speed"
---

A city bike scheme has 300 bikes and three docking stations: the Railway station, the University
and the Market. Each day, of the bikes that start at the Railway station, 80% end the day back
there, 10% at the University and 10% at the Market. Of the University's bikes, 20% go to the
Railway, 60% stay and 20% go to the Market; of the Market's, 30% go to the Railway, 20% to the
University and 50% stay. The operator starts with 100 bikes at each station. Where will the bikes
be in a month, and is there a distribution that stays the same from one day to the next? The
answer is a single vector that the daily movement matrix leaves unchanged: an **eigenvector**.
The same idea ranks web pages (Google's PageRank), finds the vibration modes of a bridge, the
energy levels of an atom, the principal components of a data set and, in lesson 6, the singular
value decomposition.

## Directions that a matrix only stretches

Most vectors change direction when you multiply them by a matrix. A few special ones do not: the
matrix only stretches them, shrinks them or flips them. An **eigenvector** of a square matrix $A$
is a **non-zero** vector $\mathbf{v}$ with

$$
A\mathbf{v} = \lambda \mathbf{v}
$$

for some number $\lambda$, called the **eigenvalue** belonging to $\mathbf{v}$ ("eigen" is German
for "own": the matrix's own directions). Any non-zero multiple of an eigenvector is again an
eigenvector with the same eigenvalue, so what really matters is the **direction**. All the
eigenvectors for one eigenvalue, together with $\mathbf{0}$, form a subspace, the **eigenspace**
of $\lambda$; it is the kernel of $A - \lambda I$.

The gallery of plane maps from lesson 2 shows every possible behaviour:

| Map | Eigenvalues | Eigenvectors |
|---|---|---|
| scaling by $(3, 2)$ | $3$ and $2$ | the axes |
| projection onto a line | $1$ and $0$ | along the line ($\lambda = 1$), perpendicular to it ($\lambda = 0$) |
| reflection in a line | $1$ and $-1$ | along the mirror ($1$), perpendicular to it ($-1$) |
| rotation by $90°$ | none that are real | no real vector keeps its direction |
| shear $\begin{pmatrix} 1 & 1 \\ 0 & 1 \end{pmatrix}$ | $1$ (twice) | only the $x$-axis |

An eigenvalue of 0 means $A\mathbf{v} = \mathbf{0}$ for a non-zero $\mathbf{v}$: the matrix is
singular, and its eigenspace for 0 is its kernel. So **$A$ is invertible exactly when 0 is not an
eigenvalue**.

```python run
import numpy as np

A = np.array([[4.0, 1.0],
              [2.0, 3.0]])
w, V = np.linalg.eig(A)          # eigenvalues w, eigenvectors in the COLUMNS of V
w, V = np.real_if_close(w), np.real_if_close(V)   # tidy "+0j" parts (newer NumPy returns complex)
print("eigenvalues:", w)
print("eigenvectors (columns):\n", V)
for i in range(2):
    v = V[:, i]
    print(f"A v = {A @ v},  lambda v = {w[i] * v}")
```

NumPy scales each eigenvector to length 1 and may choose either sign, so $(0.707, 0.707)$ is its
way of writing the direction $(1, 1)$. Some versions of NumPy return eigenvalues as complex numbers
with zero imaginary part even when they are real; `np.real_if_close` tidies them up.

## Finding eigenvalues: the characteristic polynomial

Rewrite $A\mathbf{v} = \lambda\mathbf{v}$ as $(A - \lambda I)\mathbf{v} = \mathbf{0}$. A non-zero
solution exists exactly when $A - \lambda I$ is singular, that is (lesson 2) when its determinant is
zero. So the eigenvalues are the roots of the **characteristic polynomial**

$$
p(\lambda) = \det(A - \lambda I),
$$

a polynomial of degree $n$. Once you know an eigenvalue, its eigenvectors are the kernel of $A -
\lambda I$, found by elimination (lesson 3).

For a $2 \times 2$ matrix the polynomial is short:

$$
\det\begin{pmatrix} a - \lambda & b \\ c & d - \lambda \end{pmatrix}
= \lambda^2 - (a + d)\lambda + (ad - bc)
= \lambda^2 - (\operatorname{tr} A)\,\lambda + \det A ,
$$

where the **trace** $\operatorname{tr} A$ is the sum of the diagonal entries. Since $p(\lambda) =
(\lambda - \lambda_1)(\lambda - \lambda_2) = \lambda^2 - (\lambda_1 + \lambda_2)\lambda +
\lambda_1\lambda_2$, comparing coefficients gives two facts that hold for every $n$:

$$
\lambda_1 + \dots + \lambda_n = \operatorname{tr} A, \qquad \lambda_1 \lambda_2 \cdots \lambda_n = \det A .
$$

(Eigenvalues are counted with multiplicity, and may be complex.) These make excellent checks on
a hand calculation.

:::example Eigenvalues and eigenvectors by hand
**Problem.** Find the eigenvalues and eigenvectors of $A = \begin{pmatrix} 4 & 1 \\ 2 & 3 \end{pmatrix}$.

**Plan.** Solve $\lambda^2 - (\operatorname{tr} A)\lambda + \det A = 0$, then find the kernel of
$A - \lambda I$ for each root.

**Solution.**

1. $\operatorname{tr} A = 7$ and $\det A = 12 - 2 = 10$, so $p(\lambda) = \lambda^2 - 7\lambda + 10 = (\lambda - 5)(\lambda - 2)$. The eigenvalues are $\lambda_1 = 5$ and $\lambda_2 = 2$.
2. For $\lambda_1 = 5$: $A - 5I = \begin{pmatrix} -1 & 1 \\ 2 & -2 \end{pmatrix}$. Both rows say $x = y$, so $\mathbf{v}_1 = (1, 1)$.
3. For $\lambda_2 = 2$: $A - 2I = \begin{pmatrix} 2 & 1 \\ 2 & 1 \end{pmatrix}$. Both rows say $2x + y = 0$, so $\mathbf{v}_2 = (1, -2)$.

**Check.** $A(1, 1) = (5, 5) = 5(1, 1)$ and $A(1, -2) = (2, -4) = 2(1, -2)$. ✓ Also $5 + 2 = 7 =
\operatorname{tr} A$ and $5 \cdot 2 = 10 = \det A$. ✓ NumPy's second column above (on most machines),
$(-0.447, 0.894)$, is $-(1, -2)/\sqrt5$: the same direction.
:::

Three special cases are worth remembering.

* **Triangular matrices.** $\det(A - \lambda I)$ is the product of the diagonal entries $a_{ii} -
  \lambda$, so **the eigenvalues of a triangular matrix are its diagonal entries.**
* **Rotations.** The rotation by $\theta$ has $p(\lambda) = \lambda^2 - 2\cos\theta\,\lambda + 1$,
  whose roots are $\cos\theta \pm i\sin\theta$. Real matrices can have **complex** eigenvalues;
  they come in conjugate pairs, and they signal rotation.
* **Repeated eigenvalues.** The shear has $p(\lambda) = (1 - \lambda)^2$, so $\lambda = 1$ twice,
  but $A - I = \begin{pmatrix} 0 & 1 \\ 0 & 0 \end{pmatrix}$ has a one-dimensional kernel: only
  one independent eigenvector. Such a matrix is called **defective**.

## Diagonalisation and powers

Suppose an $n \times n$ matrix $A$ has $n$ independent eigenvectors $\mathbf{v}_1, \dots,
\mathbf{v}_n$ with eigenvalues $\lambda_1, \dots, \lambda_n$. Put the eigenvectors in the columns
of $V$ and the eigenvalues on the diagonal of $\Lambda$. The equations $A\mathbf{v}_i =
\lambda_i\mathbf{v}_i$, side by side, read $AV = V\Lambda$, and since $V$ is invertible,

$$
A = V \Lambda V^{-1}.
$$

This is **diagonalisation**. It says: in the basis of eigenvectors, $A$ is just a scaling, each
coordinate multiplied by its own $\lambda_i$. (Lesson 1: $V^{-1}\mathbf{x}$ gives the coordinates
of $\mathbf{x}$ in the eigenvector basis.) A useful fact: **eigenvectors for different eigenvalues
are independent**, so a matrix with $n$ distinct eigenvalues is always diagonalisable. Defective
matrices, like the shear, are the only ones that cannot be diagonalised, and they are rare: an
arbitrarily small perturbation makes the eigenvalues distinct.

The pay-off is **powers**. Multiplying $V\Lambda V^{-1}$ by itself, the inner $V^{-1}V$ cancels:

$$
A^k = V \Lambda^k V^{-1}, \qquad \Lambda^k = \operatorname{diag}(\lambda_1^k, \dots, \lambda_n^k).
$$

In vector form: write the starting vector in eigen-coordinates, $\mathbf{x}_0 = c_1\mathbf{v}_1 +
\dots + c_n\mathbf{v}_n$. Then

$$
A^k\mathbf{x}_0 = c_1\lambda_1^k\mathbf{v}_1 + c_2\lambda_2^k\mathbf{v}_2 + \dots + c_n\lambda_n^k\mathbf{v}_n .
$$

Each eigen-component grows or decays on its own. In the long run, the eigenvalue of largest
absolute value, the **dominant** eigenvalue, wins: if $\lvert \lambda_1 \rvert > \lvert \lambda_2
\rvert \ge \dots$, then $A^k\mathbf{x}_0$ points more and more along $\mathbf{v}_1$. Components with
$\lvert \lambda \rvert < 1$ die away, those with $\lvert \lambda \rvert > 1$ blow up, and complex
eigenvalues make the components spiral. Any **linear recurrence** $\mathbf{x}_{k+1} =
A\mathbf{x}_k$, from population models to the bike scheme, is understood this way.

:::example A formula for the Fibonacci numbers
**Problem.** The Fibonacci numbers satisfy $F_{k+1} = F_k + F_{k-1}$ with $F_0 = 0$, $F_1 = 1$.
Find a formula for $F_k$ and estimate how fast they grow.

**Plan.** Turn the recurrence into $\mathbf{x}_{k+1} = A\mathbf{x}_k$ with $\mathbf{x}_k = (F_{k+1},
F_k)$, diagonalise $A$, and read off $F_k$.

**Solution.**

1. $\begin{pmatrix} F_{k+2} \\ F_{k+1} \end{pmatrix} = \begin{pmatrix} 1 & 1 \\ 1 & 0 \end{pmatrix}\begin{pmatrix} F_{k+1} \\ F_k \end{pmatrix}$, so $A = \begin{pmatrix} 1 & 1 \\ 1 & 0 \end{pmatrix}$ and $\mathbf{x}_0 = (1, 0)$.
2. $\operatorname{tr} A = 1$, $\det A = -1$, so $\lambda^2 - \lambda - 1 = 0$ and $\lambda = \frac{1 \pm \sqrt5}{2}$: $\varphi = 1.618\ldots$ (the golden ratio) and $\psi = -0.618\ldots$.
3. For each $\lambda$, the first row of $A - \lambda I$ says $(1 - \lambda)x + y = 0$, so $\mathbf{v} = (\lambda, 1)$ works, using $\lambda^2 = \lambda + 1$ to check the second row.
4. Write $\mathbf{x}_0 = (1, 0) = \frac{1}{\sqrt5}\bigl[(\varphi, 1) - (\psi, 1)\bigr]$, which is correct because $\varphi - \psi = \sqrt5$.
5. Then $\mathbf{x}_k = \frac{1}{\sqrt5}\bigl[\varphi^k(\varphi, 1) - \psi^k(\psi, 1)\bigr]$, and the second component gives **Binet's formula**:

$$
F_k = \frac{\varphi^k - \psi^k}{\sqrt5}.
$$

**Check.** $k = 1$: $(\varphi - \psi)/\sqrt5 = 1$. ✓ $k = 2$: $(\varphi^2 - \psi^2)/\sqrt5 = (\varphi +
\psi)(\varphi - \psi)/\sqrt5 = 1 \cdot 1 = 1$. ✓ Because $\lvert \psi \rvert < 1$, the $\psi^k$ term
dies away, so $F_k$ is the nearest whole number to $\varphi^k/\sqrt5$: it grows by a factor of
about $1.618$ per step, the dominant eigenvalue. For $k = 50$, $\varphi^{50}/\sqrt5 \approx
12{,}586{,}269{,}025.00002$ and $F_{50} = 12{,}586{,}269{,}025$.
:::

```python run
import numpy as np

A = np.array([[1.0, 1.0], [1.0, 0.0]])
w, V = np.linalg.eig(A)
w, V = np.real_if_close(w), np.real_if_close(V)
print("eigenvalues:", w)
print("V diag(w) V^-1 == A:", np.allclose(V @ np.diag(w) @ np.linalg.inv(V), A))

def fib_by_eigen(k):
    Ak = V @ np.diag(w**k) @ np.linalg.inv(V)       # A^k without k multiplications
    return int(round(Ak[0, 1]))

print([fib_by_eigen(k) for k in range(12)])
print("F_50 =", fib_by_eigen(50))
print("same as matrix_power:", np.linalg.matrix_power(A.astype(np.int64), 50)[0, 1])
```

Floating point limits this trick: from $k = 71$ on, the 16 digits of a double are no longer enough
to round $F_k$ correctly, while exact integer arithmetic carries on.

:::example Where do the bikes end up?
**Problem.** In the bike scheme from the start, find the distribution of the 300 bikes that does
not change from day to day, and check that the system actually approaches it.

**Plan.** Write the daily movement as $\mathbf{x}_{k+1} = M\mathbf{x}_k$, where column $j$ of $M$
says where station $j$'s bikes go. A distribution that does not change is an eigenvector with
$\lambda = 1$: solve $(M - I)\mathbf{x} = \mathbf{0}$ and scale to 300 bikes.

**Solution.**

1. With stations ordered (Railway, University, Market),
   $M = \begin{pmatrix} 0.8 & 0.2 & 0.3 \\ 0.1 & 0.6 & 0.2 \\ 0.1 & 0.2 & 0.5 \end{pmatrix}$. Each column adds to 1, because every bike ends the day somewhere. Such a matrix is a **Markov matrix** (or column-stochastic matrix).
2. Every Markov matrix has $\lambda = 1$ as an eigenvalue: the rows of $M - I$ add up to the zero row, so $M - I$ is singular.
3. Multiply $M - I$ by 10: $\begin{pmatrix} -2 & 2 & 3 \\ 1 & -4 & 2 \\ 1 & 2 & -5 \end{pmatrix}$. The third row gives $x = 5z - 2y$. Substituting into the second: $5z - 2y - 4y + 2z = 0$, so $y = \tfrac76 z$ and $x = 5z - \tfrac73 z = \tfrac83 z$.
4. Taking $z = 6$ gives the eigenvector $(16, 7, 6)$, whose entries add to 29. Scaled to 300 bikes: $\tfrac{300}{29}(16, 7, 6) \approx (165.5, 72.4, 62.1)$.
5. The other two eigenvalues are $\tfrac{9 \pm \sqrt5}{20} \approx 0.562$ and $0.338$. Both are less than 1, so their components die away, the slower one by a factor of about $0.56$ per day.

**Check.** $0.8(16) + 0.2(7) + 0.3(6) = 16$, $0.1(16) + 0.6(7) + 0.2(6) = 7$ and $0.1(16) + 0.2(7) +
0.5(6) = 6$. ✓ After 30 days, about 166 bikes will be at the Railway station, 72 at the
University and 62 at the Market, whatever the starting distribution: the operator should plan
lorries to move bikes *back* from the Railway station.
:::

```python run
import numpy as np

M = np.array([[0.8, 0.2, 0.3],
              [0.1, 0.6, 0.2],
              [0.1, 0.2, 0.5]])
x = np.array([100.0, 100.0, 100.0])
for day in range(1, 31):
    x = M @ x
    if day in (1, 2, 5, 10, 20, 30):
        print(f"day {day:2}: {x.round(2)}")

w, V = np.linalg.eig(M)
w, V = np.real_if_close(w), np.real_if_close(V)
i = np.argmin(np.abs(w - 1))            # the eigenvalue 1
v = V[:, i] / V[:, i].sum() * 300        # scale so the entries add to 300
print("eigenvalues:", w.round(4))
print("steady state:", v.round(2), " (16, 7, 6) * 300/29 =", (np.array([16, 7, 6]) * 300 / 29).round(2))
```

## Symmetric matrices and the spectral theorem

General matrices can have complex eigenvalues and too few eigenvectors. **Symmetric** matrices
($A^T = A$), which appear everywhere (covariance matrices, $A^TA$, Hessians in optimisation,
stiffness matrices in engineering, graph Laplacians), have none of these problems.

:::theorem Spectral theorem
If $A$ is a real symmetric $n \times n$ matrix, then all its eigenvalues are real, and it has an
**orthonormal** basis of eigenvectors. So

$$
A = Q\Lambda Q^T = \lambda_1\mathbf{q}_1\mathbf{q}_1^T + \dots + \lambda_n\mathbf{q}_n\mathbf{q}_n^T
$$

with $Q$ orthogonal (lesson 4) and $\Lambda$ real and diagonal.
:::

The easiest part to prove is orthogonality. If $A\mathbf{x} = \lambda\mathbf{x}$ and $A\mathbf{y} =
\mu\mathbf{y}$ with $\lambda \ne \mu$, then $\lambda\,\mathbf{x} \cdot \mathbf{y} = (A\mathbf{x})^T\mathbf{y}
= \mathbf{x}^TA^T\mathbf{y} = \mathbf{x}^TA\mathbf{y} = \mu\,\mathbf{x} \cdot \mathbf{y}$, so
$(\lambda - \mu)\,\mathbf{x} \cdot \mathbf{y} = 0$ and $\mathbf{x} \perp \mathbf{y}$. The second
form of the theorem says that a symmetric matrix is a weighted sum of projections onto
perpendicular lines (lesson 4's $\mathbf{q}\mathbf{q}^T$): it stretches space by $\lambda_i$ along
each of $n$ perpendicular axes. Because $Q^{-1} = Q^T$, there is no inverse to compute, and
everything is numerically stable.

Symmetric matrices describe **quadratic forms** $\mathbf{x}^TA\mathbf{x}$. In eigen-coordinates
$\mathbf{y} = Q^T\mathbf{x}$, the form becomes $\lambda_1 y_1^2 + \dots + \lambda_n y_n^2$. A
symmetric matrix is **positive definite** if $\mathbf{x}^TA\mathbf{x} > 0$ for every $\mathbf{x} \ne
\mathbf{0}$, which, by that formula, happens exactly when **all its eigenvalues are positive**.
Positive definite matrices are the matrix version of positive numbers; they make energy positive in
physics and make a minimum a minimum in optimisation (math-223). For $A = \begin{pmatrix} 2 & 1 \\ 1
& 2 \end{pmatrix}$, the eigenvalues are 3 and 1 with eigenvectors along $(1, 1)$ and $(1, -1)$, so
the curve $\mathbf{x}^TA\mathbf{x} = 1$ is an ellipse whose axes point along those directions, with
semi-axis lengths $1/\sqrt3$ and $1$.

For symmetric matrices, use **`np.linalg.eigh`** rather than `eig`: it is faster, it guarantees
real eigenvalues (sorted in increasing order) and exactly orthonormal eigenvectors.

```python run
import numpy as np

rng = np.random.default_rng(0)
B = rng.normal(size=(5, 5))
S = B + B.T                              # a random symmetric matrix
lam, Q = np.linalg.eigh(S)
print("eigenvalues (real, sorted):", lam.round(4))
print("Q orthogonal:", np.allclose(Q.T @ Q, np.eye(5)))
print("Q diag(lam) Q^T == S:", np.allclose(Q @ np.diag(lam) @ Q.T, S))
rebuilt = sum(lam[i] * np.outer(Q[:, i], Q[:, i]) for i in range(5))
print("sum of lambda_i q_i q_i^T == S:", np.allclose(rebuilt, S))

G = B.T @ B                              # A^T A is always symmetric and positive semi-definite
print("eigenvalues of B^T B:", np.linalg.eigvalsh(G).round(4), " all >= 0")
```

The last line previews lesson 6: the eigenvalues of $B^TB$ are never negative, because
$\mathbf{x}^TB^TB\mathbf{x} = \lVert B\mathbf{x} \rVert^2 \ge 0$. Their square roots are the
**singular values** of $B$.

## Computing eigenvalues in practice

The characteristic polynomial is the right idea for $2 \times 2$ matrices and the wrong one for a
computer. There is no formula for the roots of a polynomial of degree 5 or more (the Abel–Ruffini
theorem), so every eigenvalue algorithm for $n \ge 5$ is iterative. Worse, the roots of a polynomial
can be wildly sensitive to its coefficients. Wilkinson's famous example is $(\lambda - 1)(\lambda -
2)\cdots(\lambda - 20)$: the diagonal matrix with entries $1, \dots, 20$ has these eigenvalues, and
any eigenvalue routine finds them exactly. Change one coefficient of the expanded polynomial by
$2^{-23} \approx 10^{-7}$, though, and half the roots become complex:

```python run
import numpy as np

coeffs = np.poly(np.arange(1, 21))          # coefficients of (x-1)(x-2)...(x-20)
print("coefficient of x^19:", coeffs[1])
perturbed = coeffs.copy()
perturbed[1] -= 2.0**-23                    # a change in about the 9th significant digit
roots = np.sort_complex(np.roots(perturbed))
print("roots after the tiny change:")
print(roots.round(3))
print("eigenvalues of diag(1..20):", np.linalg.eigvals(np.diag(np.arange(1.0, 21))).real.max())
```

So libraries never compute the characteristic polynomial. The simplest real algorithm comes
straight from the previous section: since $A^k\mathbf{x}_0$ turns towards the dominant eigenvector,
just keep multiplying. **Power iteration** repeats

$$
\mathbf{x} \leftarrow \frac{A\mathbf{x}}{\lVert A\mathbf{x} \rVert},
\qquad \lambda \approx \mathbf{x}^TA\mathbf{x},
$$

normalising each time so the numbers neither overflow nor underflow. The estimate $\mathbf{x}^TA
\mathbf{x}$ (for unit $\mathbf{x}$) is the **Rayleigh quotient**: if $\mathbf{x}$ is exactly an
eigenvector, it equals $\lambda$. The error in the direction shrinks by a factor of about
$\lvert\lambda_2/\lambda_1\rvert$ per step, so power iteration is fast when the dominant eigenvalue
stands well clear of the rest and slow when it does not.

```python run
import numpy as np

A = np.array([[2.0, 1, 0],
              [1, 3, 1],
              [0, 1, 4]])
print("true eigenvalues:", np.linalg.eigvalsh(A).round(6), " (3 - sqrt 3, 3, 3 + sqrt 3)")
x = np.ones(3)
for k in range(1, 26):
    x = A @ x
    x /= np.linalg.norm(x)
    lam = x @ A @ x                      # Rayleigh quotient
    if k in (1, 2, 5, 10, 25):
        print(f"step {k:2}: lambda ~ {lam:.12f}")
print("3 + sqrt(3) =", 3 + np.sqrt(3))
print("ratio |lambda2 / lambda1| =", 3 / (3 + np.sqrt(3)))
```

The ratio is about $0.634$, so each step gains roughly a factor of $0.634$ in the direction and, for
a symmetric matrix, its square, $0.40$, in the Rayleigh quotient: about 10 correct digits after 25
steps.

Two refinements turn this into a serious tool. **Inverse iteration** applies power iteration to
$(A - \mu I)^{-1}$ (by solving a system with a factorisation from lesson 3, never inverting). The
eigenvalues of $(A - \mu I)^{-1}$ are $1/(\lambda_i - \mu)$, so the dominant one belongs to the
eigenvalue of $A$ **closest to the shift $\mu$**, and a good shift gives extremely fast convergence
(exercise 7). Second, the algorithm inside `np.linalg.eig` and `eigh` is the **QR algorithm**
(Francis, and independently Kublanovskaya, around 1961): factor $A = QR$, form $RQ$ (which has the
same eigenvalues, because $RQ = Q^TAQ$), and repeat, with clever shifts. It finds all eigenvalues of
a dense $n \times n$ matrix in a small multiple of $n^3$ flops (roughly $10n^3$ for a general
matrix, fewer for a symmetric one); it is described in Trefethen and Bau, lectures 25 to 29.

For huge sparse matrices, where even $n^3$ is impossible, power-iteration-style methods are still
the workhorses. Google's original **PageRank** is the dominant eigenvector of a Markov matrix of
the web's links, with billions of rows, computed by power iteration; SciPy's
`scipy.sparse.linalg.eigs` and `eigsh` use the Lanczos and Arnoldi methods, which are clever
descendants of the same idea.

:::warning Common mistakes
1. **Reading eigenvectors from the rows of `V`.** `np.linalg.eig` returns eigenvectors in the
   **columns**: `V[:, i]` goes with `w[i]`.
2. **Expecting a particular scaling or sign.** NumPy returns unit eigenvectors with an arbitrary
   sign; $(1, -2)$ may come back as $(-0.447, 0.894)$. Compare directions, not entries.
3. **Using `eig` for a symmetric matrix.** It works, but `eigh` is faster, returns sorted real
   eigenvalues and exactly orthonormal eigenvectors. `eig` may return complex dtypes and
   non-orthogonal vectors for repeated eigenvalues.
4. **Assuming every matrix is diagonalisable.** Defective matrices such as the shear have too few
   eigenvectors; `np.linalg.inv(V)` then fails or is wildly inaccurate. Symmetric matrices are
   always safe.
5. **Assuming eigenvalues are real.** Rotations and many non-symmetric matrices have complex
   eigenvalues. Comparing complex numbers with `<` raises an error; compare `abs(w)` instead.
6. **Thinking the eigenvalues of $A + B$ or $AB$ come from those of $A$ and $B$.** In general they
   do not (try two non-commuting $2 \times 2$ matrices). Only shared eigenvectors make this work.
7. **Finding eigenvalues via `np.roots(np.poly(A))`.** The characteristic polynomial is badly
   conditioned; use `eigvals` or `eigvalsh`.
:::

:::quiz Quick check
- q: "A $3 \\times 3$ matrix has eigenvalues $2$, $-1$ and $4$. What are its trace and determinant?"
  options: ["trace 5, determinant $-8$", "trace 5, determinant 8", "trace 7, determinant $-8$", "trace $-8$, determinant 5"]
  answer: A
  solution: |
    1. The trace is the sum of the eigenvalues: $2 + (-1) + 4 = 5$.
    2. The determinant is their product: $2 \cdot (-1) \cdot 4 = -8$.
    3. B drops the minus sign; C adds the absolute values; D swaps the two.
- q: "Which matrices are guaranteed to be diagonalisable with real eigenvalues? Select all that apply."
  type: multi
  options: ["Any real symmetric matrix", "Any matrix with $n$ distinct real eigenvalues", "Any invertible matrix", "Any upper-triangular matrix"]
  answer: [A, B]
  solution: |
    1. A: the spectral theorem gives real eigenvalues and an orthonormal eigenvector basis.
    2. B: eigenvectors for distinct eigenvalues are independent, so there are $n$ of them.
    3. C is false: a rotation by $90°$ is invertible with complex eigenvalues, and the shear is invertible but defective.
    4. D is false: the shear $\begin{pmatrix} 1 & 1 \\ 0 & 1 \end{pmatrix}$ is upper triangular and defective.
- q: "Power iteration is run on a matrix with eigenvalues $10$, $9.9$ and $1$. What happens?"
  options: ["It converges quickly to the eigenvector for 10", "It converges, but very slowly, to the eigenvector for 10", "It converges to the eigenvector for 1", "It diverges to infinity"]
  answer: B
  solution: |
    1. The error shrinks by about $\lvert\lambda_2/\lambda_1\rvert = 9.9/10 = 0.99$ per step.
    2. Gaining one decimal digit needs about $\ln 10 / -\ln 0.99 \approx 229$ steps, so convergence is slow, but it does converge.
    3. C describes inverse iteration with shift 0, not power iteration. D does not happen, because each step normalises the vector.
- q: "For a Markov matrix $M$ (non-negative entries, every column adding to 1), which statement is always true?"
  options: ["1 is an eigenvalue of $M$", "$M$ is symmetric", "All eigenvalues of $M$ equal 1", "$M$ is defective"]
  answer: A
  solution: |
    1. The rows of $M - I$ add up to the zero row, because each column of $M$ sums to 1. So the rows are dependent, $M - I$ is singular, and 1 is an eigenvalue.
    2. B is false: the bike matrix is not symmetric. C is false: its other eigenvalues are about 0.562 and 0.338. D is false: the bike matrix has three distinct eigenvalues, so it is diagonalisable.
:::

## Exercises

:::exercise [easy] Is it an eigenpair?
Write `is_eigenpair(A, v, lam, tol=1e-9)` returning `True` exactly when `v` is an eigenvector of
`A` with eigenvalue `lam`: `v` must be non-zero and $A\mathbf{v} = \lambda\mathbf{v}$ up to a
tolerance relative to the size of `A @ v` and `lam * v`.

```python starter
import numpy as np

def is_eigenpair(A, v, lam, tol=1e-9):
    pass
```

```python tests
import numpy as np
A = [[4, 1], [2, 3]]
assert is_eigenpair(A, [1, 1], 5)
assert is_eigenpair(A, [1, -2], 2)
assert is_eigenpair(A, [-3, 6], 2), "any non-zero multiple is also an eigenvector"
assert not is_eigenpair(A, [1, 0], 4), "A(1,0) = (4,2) is not a multiple of (1,0)"
assert not is_eigenpair(A, [0, 0], 5), "the zero vector is never an eigenvector"
assert is_eigenpair([[0, 0], [0, 0]], [1, 0], 0)
assert is_eigenpair(np.diag([1e8, 2e8]), [0, 1], 2e8), "large entries need a relative tolerance"
```

:::solution
```python
import numpy as np

def is_eigenpair(A, v, lam, tol=1e-9):
    A = np.asarray(A, dtype=float)
    v = np.asarray(v, dtype=float)
    if np.linalg.norm(v) == 0:
        return False
    Av, lv = A @ v, lam * v
    scale = max(np.linalg.norm(Av), np.linalg.norm(lv), 1.0)
    return bool(np.linalg.norm(Av - lv) <= tol * scale)
```
The definition has two parts, and both need checking: $\mathbf{v} \ne \mathbf{0}$ (otherwise
every $\lambda$ would "work") and $A\mathbf{v} = \lambda\mathbf{v}$. The tolerance is scaled by the
size of the vectors involved, so the test behaves the same for entries near 1 and near $10^8$; the
`1.0` in the `max` keeps it sensible when both sides are zero (eigenvalue 0).
:::
:::

:::exercise [easy] Eigenvalues of a 2 × 2 matrix
Write `eig2x2(A)` that returns the two eigenvalues of a $2 \times 2$ matrix as a tuple, using only
the trace and determinant: $\lambda = \tfrac12\bigl(t \pm \sqrt{t^2 - 4d}\bigr)$. It must also work
when they are complex (use `cmath.sqrt`).

```python starter
import cmath

def eig2x2(A):
    pass
```

```python tests
import numpy as np
def same(got, M):
    exp = sorted(np.linalg.eigvals(np.array(M, dtype=float)).astype(complex), key=lambda z: (round(z.real, 9), round(z.imag, 9)))
    got = sorted([complex(z) for z in got], key=lambda z: (round(z.real, 9), round(z.imag, 9)))
    return np.allclose(got, exp)
assert same(eig2x2([[4, 1], [2, 3]]), [[4, 1], [2, 3]]), "eigenvalues 5 and 2"
assert same(eig2x2([[0, -1], [1, 0]]), [[0, -1], [1, 0]]), "rotation by 90 degrees: +i and -i"
assert same(eig2x2([[1, 1], [0, 1]]), [[1, 1], [0, 1]]), "shear: 1 twice"
assert same(eig2x2([[1, 1], [1, 0]]), [[1, 1], [1, 0]]), "Fibonacci: golden ratio"
assert len(eig2x2([[2, 0], [0, 3]])) == 2
```

:::solution
```python
import cmath

def eig2x2(A):
    (a, b), (c, d) = A
    t = a + d                     # trace
    det = a * d - b * c           # determinant
    root = cmath.sqrt(t * t - 4 * det)
    return ((t + root) / 2, (t - root) / 2)
```
The characteristic polynomial of a $2 \times 2$ matrix is $\lambda^2 - t\lambda + d$, and the
quadratic formula finishes the job. `cmath.sqrt` returns a complex number for a negative
discriminant (rotations), where `math.sqrt` would raise an error. A zero discriminant (the shear)
gives a repeated eigenvalue. (For badly scaled matrices, a numerically careful version avoids
subtracting nearly equal numbers, as in the stable quadratic formula; `np.linalg.eigvals` handles
that for you.)
:::
:::

:::exercise [medium] Power iteration
Write `power_iteration(A, iters=500, tol=1e-12)` returning `(lam, v)`: the dominant eigenvalue
and a unit eigenvector, by power iteration with the Rayleigh quotient. Start from a vector of ones,
and stop early when the Rayleigh quotient changes by less than `tol` times its size.

```python starter
import numpy as np

def power_iteration(A, iters=500, tol=1e-12):
    pass
```

```python tests
import numpy as np
A = np.array([[2.0, 1, 0], [1, 3, 1], [0, 1, 4]])
lam, v = power_iteration(A)
assert abs(lam - (3 + np.sqrt(3))) < 1e-9, "dominant eigenvalue 3 + sqrt(3)"
assert abs(np.linalg.norm(v) - 1) < 1e-12, "v must be a unit vector"
assert np.allclose(A @ v, lam * v, atol=1e-6)
M = np.array([[0.8, 0.2, 0.3], [0.1, 0.6, 0.2], [0.1, 0.2, 0.5]])
lam, v = power_iteration(M)
assert abs(lam - 1) < 1e-9, "a Markov matrix has dominant eigenvalue 1"
assert np.allclose(v / v.sum(), np.array([16, 7, 6]) / 29, atol=1e-6)
```

:::hint
Each step: `y = A @ x`, then `x = y / np.linalg.norm(y)`, then `lam = x @ A @ x`. Keep the previous
`lam` to test for convergence with `abs(lam - old) < tol * abs(lam)`.
:::

:::solution
```python
import numpy as np

def power_iteration(A, iters=500, tol=1e-12):
    A = np.asarray(A, dtype=float)
    x = np.ones(A.shape[0])
    x /= np.linalg.norm(x)
    lam = x @ A @ x
    for _ in range(iters):
        y = A @ x
        x = y / np.linalg.norm(y)
        new = x @ A @ x
        if abs(new - lam) < tol * abs(new):
            lam = new
            break
        lam = new
    return lam, x
```
Writing the start vector in eigen-coordinates, $A^k\mathbf{x}_0 = \sum c_i\lambda_i^k\mathbf{v}_i$,
so after normalising, the components along $\mathbf{v}_2, \mathbf{v}_3, \dots$ shrink like
$(\lambda_i/\lambda_1)^k$. The Rayleigh quotient of a unit vector is its best estimate of the
eigenvalue. For the Markov matrix, the eigenvector comes out with length 1, and dividing by its sum
turns it into the steady-state proportions $(16, 7, 6)/29$. Power iteration needs the start vector
to have some component along $\mathbf{v}_1$ ($c_1 \ne 0$); a vector of ones is usually fine, and a
random start is safer.
:::
:::

:::exercise [medium] Fibonacci by diagonalisation
Write `fib(k)` that returns the Fibonacci number $F_k$ (as an `int`) by diagonalising
$\begin{pmatrix} 1 & 1 \\ 1 & 0 \end{pmatrix}$ with NumPy and computing $V\Lambda^kV^{-1}$. It
should be exact for $0 \le k \le 60$.

```python starter
import numpy as np

def fib(k):
    pass
```

```python tests
exact = [0, 1]
for _ in range(70):
    exact.append(exact[-1] + exact[-2])
assert [fib(k) for k in range(10)] == [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]
assert all(fib(k) == exact[k] for k in range(61)), "exact up to k = 60"
assert isinstance(fib(5), int), "return a Python int"
```

:::hint
`w, V = np.linalg.eig(A)`; the eigenvalues are real here, so take `w.real` and `V.real` to avoid
complex dtypes. $F_k$ is entry `[0, 1]` (or `[1, 0]`) of $A^k$. Round before converting to `int`.
:::

:::solution
```python
import numpy as np

def fib(k):
    A = np.array([[1.0, 1.0], [1.0, 0.0]])
    w, V = np.linalg.eig(A)
    w, V = w.real, V.real
    Ak = V @ np.diag(w**k) @ np.linalg.inv(V)
    return int(round(Ak[0, 1]))
```
$A^k = \begin{pmatrix} F_{k+1} & F_k \\ F_k & F_{k-1} \end{pmatrix}$ (check it for $k = 1$ and use
induction, math-120), so entry $[0, 1]$ is $F_k$. Diagonalising replaces $k$ matrix products by $k$-th
powers of two numbers. The answer is a float like $832039.99999998$, so we round to the nearest
integer. Beyond $k = 70$ the 16 significant digits of a double cannot hold $F_k$ exactly; for
exact large Fibonacci numbers, use repeated squaring of the integer matrix instead.
:::
:::

:::exercise [medium] Positive definite?
Write `is_positive_definite(A)` that returns `True` exactly when `A` is symmetric (up to
`1e-12` relative tolerance) and all its eigenvalues are positive, using `np.linalg.eigvalsh`.

```python starter
import numpy as np

def is_positive_definite(A):
    pass
```

```python tests
import numpy as np
assert is_positive_definite([[2, 1], [1, 2]]), "eigenvalues 3 and 1"
assert not is_positive_definite([[1, 2], [2, 1]]), "eigenvalues 3 and -1"
assert not is_positive_definite([[1, 1], [1, 1]]), "eigenvalue 0: only semi-definite"
assert not is_positive_definite([[2, 1], [0, 2]]), "not symmetric"
rng = np.random.default_rng(9)
B = rng.normal(size=(6, 4))
assert is_positive_definite(B.T @ B), "B^T B with independent columns"
assert not is_positive_definite(B @ B.T), "6x6 of rank 4: has zero eigenvalues"
```

:::solution
```python
import numpy as np

def is_positive_definite(A):
    A = np.asarray(A, dtype=float)
    if not np.allclose(A, A.T, rtol=1e-12, atol=1e-12 * np.abs(A).max()):
        return False
    lam = np.linalg.eigvalsh(A)
    return bool(lam.min() > 1e-12 * np.abs(lam).max())
```
In eigen-coordinates $\mathbf{x}^TA\mathbf{x} = \sum \lambda_i y_i^2$, which is positive for every
non-zero $\mathbf{y}$ exactly when every $\lambda_i > 0$. The threshold is relative: $BB^T$ has
two eigenvalues that are exactly zero in theory but about $10^{-15}$ in floating point, and they must
count as zero. We check symmetry first because `eigvalsh` reads only one triangle of the matrix and
would silently give a wrong answer for a non-symmetric input. (A faster test in practice is to
attempt a Cholesky factorisation, `np.linalg.cholesky`, which succeeds exactly for positive definite
matrices.)
:::
:::

:::exercise [hard] Steady state of a Markov chain
Write `steady_state(M)` for a Markov matrix `M` (non-negative, columns summing to 1) that returns
the steady-state probability vector: the eigenvector for eigenvalue 1, scaled so its entries add
to 1. Use `np.linalg.eig`, and make sure the result is real and non-negative even if NumPy returns
the eigenvector with a negative sign or a complex dtype.

```python starter
import numpy as np

def steady_state(M):
    pass
```

```python tests
import numpy as np
M = np.array([[0.8, 0.2, 0.3], [0.1, 0.6, 0.2], [0.1, 0.2, 0.5]])
s = steady_state(M)
assert np.allclose(s, np.array([16, 7, 6]) / 29), "the bike scheme"
assert np.allclose(M @ s, s) and abs(s.sum() - 1) < 1e-12
assert np.allclose(steady_state([[0.5, 0.5], [0.5, 0.5]]), [0.5, 0.5])
assert np.allclose(steady_state([[0.9, 0.2], [0.1, 0.8]]), [2/3, 1/3])
P = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], dtype=float)
assert np.allclose(steady_state(P), [1/3, 1/3, 1/3]), "a cycle: eigenvalues are the cube roots of 1"
```

:::hint
Pick the index `i = np.argmin(np.abs(w - 1))` (not `argmax(w)`, since the eigenvalues may be
complex and others may also have absolute value 1). Take `V[:, i].real`, then divide by its sum:
dividing by the sum fixes the sign as well as the scale.
:::

:::solution
```python
import numpy as np

def steady_state(M):
    M = np.asarray(M, dtype=float)
    w, V = np.linalg.eig(M)
    i = np.argmin(np.abs(w - 1))
    v = V[:, i].real
    return v / v.sum()
```
A steady state $\mathbf{s}$ satisfies $M\mathbf{s} = \mathbf{s}$: it is an eigenvector for
$\lambda = 1$, which every Markov matrix has. Choosing the eigenvalue *closest to 1* is robust:
the cyclic permutation matrix has eigenvalues $1$, $e^{2\pi i/3}$ and $e^{-2\pi i/3}$, all of
absolute value 1, and only the real one is the steady state. (That chain never settles down: the
bikes would rotate for ever. Its steady state still exists, but power iteration would not find it.)
The eigenvector for $\lambda = 1$ of a Markov matrix can be chosen with all entries non-negative
(the Perron–Frobenius theorem), so its entries share one sign, and dividing by their sum makes them
positive probabilities whichever sign NumPy picked.
:::
:::

:::exercise [hard] Inverse iteration with a shift
Write `inverse_iteration(A, mu, iters=50)` returning `(lam, v)`: the eigenvalue of `A` closest to
the shift `mu`, with a unit eigenvector. Factor $A - \mu I$ **once** with `scipy.linalg.lu_factor`
and use `lu_solve` in each step (never invert). Estimate $\lambda$ with the Rayleigh quotient of $A$.

```python starter
import numpy as np
import scipy.linalg as sla

def inverse_iteration(A, mu, iters=50):
    pass
```

```python tests
import numpy as np
A = np.array([[2.0, 1, 0], [1, 3, 1], [0, 1, 4]])
lam, v = inverse_iteration(A, 2.9)
assert abs(lam - 3) < 1e-10, "the eigenvalue nearest 2.9 is 3"
assert np.allclose(A @ v, lam * v, atol=1e-8)
lam, v = inverse_iteration(A, 0.0)
assert abs(lam - (3 - np.sqrt(3))) < 1e-10, "shift 0 finds the smallest eigenvalue"
rng = np.random.default_rng(11)
B = rng.normal(size=(8, 8)); S = B + B.T
exact = np.linalg.eigvalsh(S)
lam, v = inverse_iteration(S, exact[3] + 0.05)
assert abs(lam - exact[3]) < 1e-8
assert abs(np.linalg.norm(v) - 1) < 1e-12
```

:::hint
Each step solves $(A - \mu I)\mathbf{y} = \mathbf{x}$ and normalises $\mathbf{y}$. The eigenvalues of
$(A - \mu I)^{-1}$ are $1/(\lambda_i - \mu)$, so the largest one belongs to the $\lambda_i$ nearest
$\mu$. If $\mu$ happens to be an eigenvalue exactly, $A - \mu I$ is singular; the tests avoid that.
:::

:::solution
```python
import numpy as np
import scipy.linalg as sla

def inverse_iteration(A, mu, iters=50):
    A = np.asarray(A, dtype=float)
    n = A.shape[0]
    lu_piv = sla.lu_factor(A - mu * np.eye(n))   # factor once: about (2/3) n^3 flops
    x = np.ones(n) / np.sqrt(n)
    for _ in range(iters):
        y = sla.lu_solve(lu_piv, x)              # each step: about 2 n^2 flops
        x = y / np.linalg.norm(y)
    return x @ A @ x, x
```
Power iteration on $(A - \mu I)^{-1}$ converges at the rate $\lvert \lambda_{\text{near}} - \mu
\rvert / \lvert \lambda_{\text{next}} - \mu \rvert$. With $\mu = 2.9$ and eigenvalues $1.27, 3,
4.73$, that is $0.1 / 1.63 \approx 0.06$ per step: two orders of magnitude faster than the plain
power iteration, which converged at $0.634$. The single LU factorisation is reused in every step,
exactly the "factor once, solve many times" lesson of lesson 3. Updating $\mu$ to the current
Rayleigh quotient every step (**Rayleigh quotient iteration**) converges even faster, cubically for
symmetric matrices, at the cost of a new factorisation each step.
:::
:::

:::summary
- An **eigenvector** is a non-zero $\mathbf{v}$ with $A\mathbf{v} = \lambda\mathbf{v}$: a direction the matrix only stretches. The eigenspace of $\lambda$ is $\ker(A - \lambda I)$.
- Eigenvalues are the roots of $\det(A - \lambda I)$; their sum is the trace and their product the determinant. Triangular matrices show them on the diagonal; real matrices can have complex ones.
- With $n$ independent eigenvectors, $A = V\Lambda V^{-1}$ and $A^k = V\Lambda^kV^{-1}$: each eigen-component evolves on its own, and the **dominant** eigenvalue decides the long run (Fibonacci growth, Markov steady states).
- **Spectral theorem:** a symmetric matrix has real eigenvalues and an orthonormal eigenvector basis, $A = Q\Lambda Q^T$; it is **positive definite** exactly when all eigenvalues are positive. Use `np.linalg.eigh`.
- Never compute eigenvalues from the characteristic polynomial numerically. **Power iteration** finds the dominant eigenpair at rate $\lvert\lambda_2/\lambda_1\rvert$; **inverse iteration** with a shift finds the one nearest $\mu$; libraries use the shifted **QR algorithm**.
:::
