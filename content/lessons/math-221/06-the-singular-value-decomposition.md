---
title: "The singular value decomposition"
minutes: 90
objectives:
  - "Describe the SVD geometrically as rotate, stretch, rotate, and compute it with NumPy"
  - "Derive the SVD from the eigenvectors of $A^TA$ and find it by hand for a $2 \\times 2$ matrix"
  - "Read rank, norm, condition number and the four fundamental subspaces from the singular values and vectors"
  - "Build the best rank-$k$ approximation of a matrix and use it to compress data"
  - "Use the pseudoinverse and principal component analysis"
---

A greyscale photo 256 pixels wide and 256 high is a matrix of 65,536 numbers. Could you store it
with 8,000 numbers instead and still recognise it? A film site has a table of ratings, users
down the side and films across the top. Is there a handful of hidden "tastes" that explains most
of it? An experiment records 50 measurements per sample, but are they really just two or three
independent quantities in disguise? These are one question in three costumes: **what is the
simplest matrix that is close to this one?** The singular value decomposition answers it, exactly
and optimally, for every matrix of every shape. Many people consider it the single most useful
factorisation in applied mathematics, and it is the engine of this module's project.

## Rotate, stretch, rotate

Lesson 5's spectral theorem said that a symmetric matrix stretches space along $n$ perpendicular
axes. A general matrix, even a rectangular one, almost does the same thing, except that the
perpendicular axes it starts from and the perpendicular axes it lands on are different.

:::theorem Singular value decomposition (SVD)
Every real $m \times n$ matrix $A$ can be written as

$$
A = U \Sigma V^T,
$$

where $U$ is an $m \times m$ orthogonal matrix, $V$ is an $n \times n$ orthogonal matrix, and
$\Sigma$ is an $m \times n$ matrix that is zero except for its diagonal entries $\sigma_1 \ge
\sigma_2 \ge \dots \ge 0$.
:::

The numbers $\sigma_i$ are the **singular values** of $A$; the columns $\mathbf{u}_i$ of $U$ are the
**left singular vectors** and the columns $\mathbf{v}_i$ of $V$ the **right singular vectors**.
Reading $A\mathbf{x} = U\Sigma V^T\mathbf{x}$ from right to left, every linear map does three
things:

1. $V^T$ **rotates** (or reflects) the input, so that the special directions $\mathbf{v}_i$ line up with the axes;
2. $\Sigma$ **stretches** axis $i$ by $\sigma_i$ (and drops or adds dimensions if $m \ne n$);
3. $U$ **rotates** the result into the output space, so that axis $i$ becomes $\mathbf{u}_i$.

So the unit circle (sphere) always becomes an ellipse (ellipsoid), with semi-axes $\sigma_i
\mathbf{u}_i$. Column by column, the SVD says

$$
A\mathbf{v}_i = \sigma_i \mathbf{u}_i, \qquad i = 1, \dots, \min(m, n):
$$

orthonormal input directions go to orthonormal output directions, stretched by $\sigma_i$.
Compare $A\mathbf{v} = \lambda\mathbf{v}$: eigenvectors need the *same* vector on both sides,
which is why only square matrices have them, and why they may fail to exist or be orthogonal.
Singular vectors always exist and are always orthonormal.

```text
  unit circle        V^T: rotate        Sigma: stretch          U: rotate
     .--.               .--.              .--------.           ellipse with
    (    )   ----->    (    )   ----->   (          )  ----->  semi-axes
     '--'               '--'              '--------'           sigma_i u_i
   axes v_i          axes e_i           axes sigma_i e_i
```

In practice you almost always want the **reduced** (or thin) SVD, which keeps only the first $r =
\min(m, n)$ columns of $U$ and $V$: $A = U_r \Sigma_r V_r^T$ with $\Sigma_r$ a square diagonal
matrix. NumPy gives it with `full_matrices=False`, and it returns the singular values as a 1-D array
`s`, not as a matrix.

```python run
import numpy as np

A = np.array([[3.0, 0.0],
              [4.0, 5.0]])
U, s, Vt = np.linalg.svd(A)          # note: Vt is V transposed, s is a 1-D array
print("singular values:", s)
print("U =\n", U.round(4), "\nV^T =\n", Vt.round(4))
print("U diag(s) V^T == A:", np.allclose(U @ np.diag(s) @ Vt, A))
for i in range(2):
    print(f"A v{i+1} = {A @ Vt[i]},  sigma{i+1} u{i+1} = {s[i] * U[:, i]}")

B = np.arange(12.0).reshape(4, 3)    # a rectangular matrix
U, s, Vt = np.linalg.svd(B, full_matrices=False)
print("thin SVD shapes:", U.shape, s.shape, Vt.shape)
print("singular values of B:", s)
```

The rows of `Vt` are the right singular vectors $\mathbf{v}_i$. Forgetting that NumPy returns
$V^T$, not $V$, is the most common SVD bug. Notice also that $B$ has a tiny singular value, around
$10^{-16}$: in exact arithmetic it is zero, and the matrix has rank 2.

## Where the SVD comes from

Why should such a decomposition exist? Look at $A^TA$, the $n \times n$ matrix of dot products of
the columns of $A$. It is symmetric, and it is positive semi-definite, because $\mathbf{x}^TA^TA
\mathbf{x} = \lVert A\mathbf{x} \rVert^2 \ge 0$. By the spectral theorem it has orthonormal
eigenvectors $\mathbf{v}_1, \dots, \mathbf{v}_n$ and eigenvalues $\lambda_i \ge 0$. Define
$\sigma_i = \sqrt{\lambda_i}$, and for each $\sigma_i > 0$ define $\mathbf{u}_i =
A\mathbf{v}_i / \sigma_i$. These $\mathbf{u}_i$ are orthonormal:

$$
\mathbf{u}_i \cdot \mathbf{u}_j = \frac{\mathbf{v}_i^TA^TA\mathbf{v}_j}{\sigma_i\sigma_j}
= \frac{\lambda_j\,\mathbf{v}_i \cdot \mathbf{v}_j}{\sigma_i\sigma_j}
= \begin{cases} 1 & i = j \\ 0 & i \ne j. \end{cases}
$$

So $A\mathbf{v}_i = \sigma_i\mathbf{u}_i$ with both families orthonormal, which is the SVD
(complete the $\mathbf{u}$'s to a basis of $\mathbb{R}^m$ if there are fewer than $m$ of them).
In the same way, the $\mathbf{u}_i$ are eigenvectors of $AA^T$ with the same non-zero eigenvalues
$\sigma_i^2$:

$$
A^TA = V\Sigma^T\Sigma V^T, \qquad AA^T = U\Sigma\Sigma^TU^T .
$$

:::example The SVD by hand
**Problem.** Find the SVD of $A = \begin{pmatrix} 3 & 0 \\ 4 & 5 \end{pmatrix}$.

**Plan.** Find the eigenvalues and orthonormal eigenvectors of $A^TA$; take square roots for the
$\sigma$'s; compute $\mathbf{u}_i = A\mathbf{v}_i/\sigma_i$.

**Solution.**

1. $A^TA = \begin{pmatrix} 3 & 4 \\ 0 & 5 \end{pmatrix}\begin{pmatrix} 3 & 0 \\ 4 & 5 \end{pmatrix} = \begin{pmatrix} 25 & 20 \\ 20 & 25 \end{pmatrix}$.
2. Its trace is 50 and its determinant $625 - 400 = 225$, so $\lambda^2 - 50\lambda + 225 = 0$, giving $\lambda = 45$ and $\lambda = 5$. So $\sigma_1 = \sqrt{45} = 3\sqrt5 \approx 6.708$ and $\sigma_2 = \sqrt5 \approx 2.236$.
3. For $\lambda = 45$, $A^TA - 45I = \begin{pmatrix} -20 & 20 \\ 20 & -20 \end{pmatrix}$, so $\mathbf{v}_1 = \tfrac{1}{\sqrt2}(1, 1)$; for $\lambda = 5$, $\mathbf{v}_2 = \tfrac{1}{\sqrt2}(-1, 1)$.
4. $A\mathbf{v}_1 = \tfrac{1}{\sqrt2}(3, 9)$, so $\mathbf{u}_1 = \tfrac{1}{\sqrt2 \cdot 3\sqrt5}(3, 9) = \tfrac{1}{\sqrt{10}}(1, 3)$.
5. $A\mathbf{v}_2 = \tfrac{1}{\sqrt2}(-3, 1)$, so $\mathbf{u}_2 = \tfrac{1}{\sqrt2\cdot\sqrt5}(-3, 1) = \tfrac{1}{\sqrt{10}}(-3, 1)$.

**Check.** $\mathbf{u}_1 \cdot \mathbf{u}_2 = (-3 + 3)/10 = 0$. ✓ The product $\sigma_1\sigma_2 =
3\sqrt5 \cdot \sqrt5 = 15$ equals $\lvert\det A\rvert = 15$, as it must, because orthogonal
matrices have determinant $\pm1$. ✓ NumPy's answer above has the same columns up to sign.
:::

This derivation is also a warning. Computing the SVD by forming $A^TA$ squares the condition
number, just like the normal equations (lesson 7), and loses small singular values: a
$\sigma_n$ of $10^{-9}$ becomes an eigenvalue of $10^{-18}$, below the rounding level of numbers
near 1. Library routines (LAPACK's, which NumPy calls) never form $A^TA$; they reduce $A$ to a
two-diagonal (bidiagonal) form with Householder reflections (lesson 4) and then iterate; for
an $m \times n$ matrix with $m \ge n$ the cost is a small multiple of $mn^2$ flops.

## What the singular values tell you

The SVD lays out the whole structure of a matrix in one go.

* **Rank.** The rank is the number of non-zero singular values. In floating point, "non-zero" needs
  a tolerance: `np.linalg.matrix_rank` counts the $\sigma_i$ larger than $\sigma_1 \cdot
  \max(m, n) \cdot \varepsilon$, where $\varepsilon \approx 2.2 \times 10^{-16}$ is the machine
  epsilon. This is the **numerical rank**.
* **The four fundamental subspaces, with orthonormal bases.** If the rank is $r$, then
  $\mathbf{u}_1, \dots, \mathbf{u}_r$ span the column space, $\mathbf{u}_{r+1}, \dots, \mathbf{u}_m$
  span $\ker A^T$, $\mathbf{v}_1, \dots, \mathbf{v}_r$ span the row space and $\mathbf{v}_{r+1},
  \dots, \mathbf{v}_n$ span $\ker A$. (This is how `scipy.linalg.null_space` works.)
* **Size.** The largest stretch is $\sigma_1$, so the **2-norm** (or spectral norm) of the matrix is
  $\lVert A \rVert_2 = \max_{\lVert\mathbf{x}\rVert = 1} \lVert A\mathbf{x} \rVert = \sigma_1$.
  The **Frobenius norm**, the square root of the sum of squares of all entries, is
  $\lVert A \rVert_F = \sqrt{\sigma_1^2 + \dots + \sigma_r^2}$, because orthogonal matrices do not
  change it.
* **Condition number.** For a square invertible matrix, $A^{-1} = V\Sigma^{-1}U^T$ stretches by at
  most $1/\sigma_n$, so lesson 3's condition number is $\kappa(A) = \lVert A\rVert_2\lVert
  A^{-1}\rVert_2 = \sigma_1/\sigma_n$: the ratio of the longest to the shortest axis of the
  ellipse. A long thin ellipse means a sensitive problem.
* **Distance to singularity.** The smallest singular value $\sigma_n$ is exactly the 2-norm distance
  from $A$ to the nearest singular matrix (the next section proves it). This answers lesson 1's
  question of how close a set of vectors is to being dependent.

```python run
import numpy as np

# three vectors that are *almost* dependent: the third is nearly a combination of the others
V = np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9.0001]], dtype=float).T
s = np.linalg.svd(V, compute_uv=False)
print("singular values:", s)
print("sigma_max / sigma_min =", s[0] / s[-1], "  np.linalg.cond =", np.linalg.cond(V))
print("numerical rank:", np.linalg.matrix_rank(V), " (but only 1.7e-5 away from rank 2)")
print("2-norm:", np.linalg.norm(V, 2), " = sigma_1")
print("Frobenius:", np.linalg.norm(V), " = sqrt(sum sigma^2) =", np.sqrt((s**2).sum()))
```

**The pseudoinverse.** Lesson 3 left a loose end: for a system with infinitely many solutions,
`np.linalg.lstsq` returned the solution "of smallest length". The SVD explains it. Invert what can
be inverted and leave the rest: the **Moore–Penrose pseudoinverse** is

$$
A^+ = V\Sigma^+U^T, \qquad \Sigma^+ = \operatorname{diag}(1/\sigma_1, \dots, 1/\sigma_r, 0, \dots, 0) \text{ (transposed to } n \times m).
$$

For an invertible matrix, $A^+ = A^{-1}$. In general, $\mathbf{x}^+ = A^+\mathbf{b}$ is the
**minimum-norm least-squares solution**: among all $\mathbf{x}$ that make $\lVert A\mathbf{x} -
\mathbf{b} \rVert$ as small as possible, it is the shortest. It lies in the row space (it is a
combination of $\mathbf{v}_1, \dots, \mathbf{v}_r$), so it has no component in the kernel, and
adding a kernel vector could only make it longer, by Pythagoras. For lesson 3's echelon system,
whose solutions were $(5, 0, 6, 0)$ plus the kernel, the pseudoinverse picks
$(0.138, 0.277, 0.255, 1.436)$, of length $1.49$ instead of $7.81$:

```python run
import numpy as np

A = np.array([[1.0, 2, 0, 3],
              [0.0, 0, 1, 4]])
b = np.array([5.0, 6.0])
U, s, Vt = np.linalg.svd(A, full_matrices=False)
x_plus = Vt.T @ ((U.T @ b) / s)            # V Sigma^+ U^T b, all sigma > 0 here
print("x+ =", x_plus.round(4), " length", np.linalg.norm(x_plus).round(4))
print("A x+ =", A @ x_plus)
print("np.linalg.pinv agrees:", np.allclose(np.linalg.pinv(A) @ b, x_plus))
print("lstsq agrees:", np.allclose(np.linalg.lstsq(A, b, rcond=None)[0], x_plus))
x_p = np.array([5.0, 0, 6, 0])
print("lesson 3's particular solution has length", np.linalg.norm(x_p).round(4))
```

## The best low-rank approximation

Multiply out $U\Sigma V^T$ "column times row": a product $XY$ equals the sum over $i$ of column $i$
of $X$ times row $i$ of $Y$, each such **outer product** being a rank-1 matrix. Applied to
$(U\Sigma)V^T$, the SVD becomes a sum of rank-1 matrices, in decreasing order of importance:

$$
A = \sigma_1\mathbf{u}_1\mathbf{v}_1^T + \sigma_2\mathbf{u}_2\mathbf{v}_2^T + \dots + \sigma_r\mathbf{u}_r\mathbf{v}_r^T .
$$

Each term $\mathbf{u}_i\mathbf{v}_i^T$ is a "pattern" of the same shape as $A$, and $\sigma_i$ is
its weight. Keeping only the first $k$ terms gives the **truncated SVD**

$$
A_k = \sigma_1\mathbf{u}_1\mathbf{v}_1^T + \dots + \sigma_k\mathbf{u}_k\mathbf{v}_k^T = U_k\Sigma_kV_k^T,
$$

a matrix of rank $k$. The remarkable fact is that no other rank-$k$ matrix does better.

:::theorem Eckart–Young (1936)
For every matrix $B$ of rank at most $k$,

$$
\lVert A - B \rVert_2 \ge \lVert A - A_k \rVert_2 = \sigma_{k+1}
\quad\text{and}\quad
\lVert A - B \rVert_F \ge \lVert A - A_k \rVert_F = \sqrt{\sigma_{k+1}^2 + \dots + \sigma_r^2}.
$$

:::

So the singular values tell you, before you compute anything else, exactly how much you lose by
compressing to rank $k$. With $k = n - 1$ the first statement gives the distance to singularity:
no matrix closer than $\sigma_n$ is singular. A rank-$k$ approximation of an $m \times n$ matrix
needs only $k(m + n + 1)$ numbers ($k$ columns of $U$, $k$ rows of $V^T$ and $k$ singular values)
instead of $mn$. When the singular values fall quickly, a small $k$ captures nearly everything. A
common measure is the fraction of "energy" kept, $(\sigma_1^2 + \dots + \sigma_k^2) / (\sigma_1^2 +
\dots + \sigma_r^2)$, which is $1 - (\text{relative Frobenius error})^2$.

:::example Hidden tastes in a ratings table
**Problem.** Lesson 1's three users rated five films: Alice $(5, 4, 1, 1, 2)$, Bob $(4, 5, 2, 1,
1)$ and Carol $(1, 2, 5, 4, 5)$. How well does a rank-1 and a rank-2 matrix describe the table, and
what do the singular vectors mean?

**Plan.** Put the ratings in the rows of a $3 \times 5$ matrix $R$, compute its SVD, compare the
errors with the Eckart–Young predictions, and look at the signs in the singular vectors.

**Solution.**

1. The singular values are about $11.34$, $5.86$ and $1.41$.
2. Rank 1 keeps $11.34^2 / (11.34^2 + 5.86^2 + 1.41^2) \approx 78\%$ of the energy, and its 2-norm error is $\sigma_2 \approx 5.86$. Every row of $R_1$ is a multiple of the same film profile: it can say "Carol rates more generously" but nothing about *which* films anyone prefers.
3. Rank 2 keeps about $98.8\%$ of the energy; its 2-norm (and here also Frobenius) error is $\sigma_3 \approx 1.41$. Its rows are within about $0.55$ of every rating (run the code).
4. The second right singular vector is about $(-0.55, -0.41, 0.44, 0.38, 0.44)$: negative for films 1 and 2, positive for films 3 to 5. It is a **taste axis**, discovered from the numbers alone. The users' coordinates on it, $\sigma_2$ times the second column of $U$, are negative for Alice and Bob and positive for Carol.

**Check.** The code below confirms that $\lVert R - R_k \rVert_2 = \sigma_{k+1}$ for $k = 1, 2$, as
Eckart–Young predicts. (The signs of a singular-vector pair can both flip, which changes nothing.)
On a real site, $R$ would have millions of rows and many unknown entries: filling in the unknowns
with a low-rank matrix is the recommender in this module's project.
:::

```python run
import numpy as np

R = np.array([[5, 4, 1, 1, 2],     # Alice
              [4, 5, 2, 1, 1],     # Bob
              [1, 2, 5, 4, 5.]])   # Carol
U, s, Vt = np.linalg.svd(R, full_matrices=False)
print("singular values:", s.round(4))
print("energy kept by rank k:", ((s**2).cumsum() / (s**2).sum()).round(4))
for k in (1, 2):
    Rk = U[:, :k] @ np.diag(s[:k]) @ Vt[:k]
    print(f"\nrank {k}:\n{Rk.round(2)}")
    print(f"  2-norm error {np.linalg.norm(R - Rk, 2):.4f}  vs sigma_{k+1} = {s[k]:.4f}")
    print(f"  largest single error {np.abs(R - Rk).max():.2f}")
print("\nfilm pattern v2:", Vt[1].round(3))
print("user scores on it:", (s[1] * U[:, 1]).round(3), " (Alice, Bob, Carol)")
```

## Compressing an image

A greyscale image is a matrix of brightness values between 0 (black) and 1 (white). Real
photographs have quickly falling singular values, because neighbouring rows look alike. The
browser cannot load a photo file here, so the code builds a synthetic $256 \times 256$ "photo"
with a lighting gradient, a bright disc, a dark rectangle, a striped strip and some sensor noise,
then shows it at several ranks.

```python run
import numpy as np
import matplotlib.pyplot as plt

def make_image(n=256):
    y, x = np.mgrid[0:n, 0:n] / n
    img = 0.3 + 0.4 * x * (1 - y)                                    # soft lighting gradient
    img += 0.5 * ((x - 0.35)**2 + (y - 0.4)**2 < 0.04)               # a bright disc
    img -= 0.3 * ((abs(x - 0.72) < 0.12) & (abs(y - 0.7) < 0.18))    # a dark rectangle
    img += 0.08 * np.sin(40 * x) * (y > 0.85)                        # a striped strip
    img += 0.02 * np.random.default_rng(0).normal(size=(n, n))       # sensor noise
    return np.clip(img, 0, 1)

img = make_image()
m, n = img.shape
U, s, Vt = np.linalg.svd(img, full_matrices=False)
print("first singular values:", s[:6].round(2))

fig, axes = plt.subplots(1, 4, figsize=(12, 3.4))
for ax, k in zip(axes, [1, 5, 20, 256]):
    Ak = U[:, :k] @ np.diag(s[:k]) @ Vt[:k]
    rel = np.linalg.norm(img - Ak) / np.linalg.norm(img)
    ratio = k * (m + n + 1) / (m * n)
    ax.imshow(np.clip(Ak, 0, 1), cmap="gray", vmin=0, vmax=1)
    ax.set_title(f"rank {k}: {ratio:.0%} storage\nrel. error {rel:.3f}")
    ax.axis("off")
plt.tight_layout()
plt.show()

for k in [1, 5, 10, 20, 50, 100]:
    Ak = U[:, :k] @ np.diag(s[:k]) @ Vt[:k]
    print(f"k = {k:3}: storage {k * (m + n + 1) / (m * n):5.1%}, "
          f"relative error {np.linalg.norm(img - Ak) / np.linalg.norm(img):.4f}, sigma_k+1 = {s[k]:.3f}")
```

At rank 20, about 16% of the storage, the relative error is about 4.5%, and almost all of what is
left is the random noise: noise spreads its energy thinly over *all* singular values, while the
picture concentrates in the first few. So the truncated SVD also **denoises**. Rank 1 is a blurred
cross of light and dark, because every row is a multiple of the same pattern; rank 5 already
shows the shapes. Real image formats (JPEG) use a fixed basis of
cosines instead of the SVD, because it is cheaper and needs no per-image basis to be stored, but
the principle, "keep the few large coefficients in a good basis", is the same (lesson 1).

## Principal component analysis

Turn the SVD on a **data matrix**: $N$ samples in the rows, $d$ measured features in the columns.
First **centre** it, subtracting each column's mean, to get $X_c$. The **sample covariance
matrix** is $C = X_c^TX_c/(N - 1)$, and its eigenvectors, the directions in which the data varies
most, least and in between, are the **principal components**. By the previous sections they are
exactly the right singular vectors $\mathbf{v}_i$ of $X_c$, with variances $\sigma_i^2/(N-1)$, and
the SVD finds them without forming $C$ (which would square the condition number). This is
**principal component analysis (PCA)**, perhaps the most used method in data analysis:

* the **explained variance ratio** $\sigma_i^2/\sum_j\sigma_j^2$ says how much of the spread each component accounts for;
* projecting onto the first $k$ components, $X_cV_k$ (equivalently $U_k\Sigma_k$), gives $k$ new features that keep as much variance as any $k$ linear features can (Eckart–Young again);
* it is how data is visualised in 2-D, compressed, and decorrelated before other algorithms run.

```python run
import numpy as np

rng = np.random.default_rng(1)
t = rng.normal(size=200)                               # one hidden quantity...
X = np.column_stack([2 * t + 0.3 * rng.normal(size=200),
                     t + 0.3 * rng.normal(size=200)]) + [5, 3]   # ...seen through two noisy features
Xc = X - X.mean(axis=0)
U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
print("principal directions (rows):\n", Vt.round(3))
print("explained variance ratio:", (s**2 / (s**2).sum()).round(4))
print("direction of (2, 1) normalised:", (np.array([2, 1]) / np.sqrt(5)).round(3))

C = np.cov(X, rowvar=False)                            # the covariance route, for comparison
lam, Q = np.linalg.eigh(C)
print("eigenvalues of C:", lam[::-1].round(4), " = sigma^2/(N-1):", (s**2 / 199).round(4))
```

The first component points along $\pm(2, 1)/\sqrt5$, the direction in which the hidden quantity
$t$ moves the data, and it explains about 98% of the variance: two features, essentially one
degree of freedom.

:::warning Common mistakes
1. **Treating `Vt` as $V$.** `np.linalg.svd` returns $V^T$; the right singular vectors are its
   **rows**, `Vt[i]`, or the columns of `Vt.T`.
2. **Using `s` as a matrix.** `s` is a 1-D array. Rebuild with `U @ np.diag(s) @ Vt` (thin SVD) or,
   faster, `(U * s) @ Vt`, which scales the columns of `U` by broadcasting.
3. **Computing the full SVD of a tall matrix.** `full_matrices=True` (the default) builds an $m
   \times m$ matrix $U$; for $m = 10^5$ rows that is $10^{10}$ numbers. Pass `full_matrices=False`.
4. **Confusing singular values with eigenvalues.** They agree (up to sign) only for symmetric
   matrices. For $\begin{pmatrix} 3 & 0 \\ 4 & 5 \end{pmatrix}$ the eigenvalues are 3 and 5 but the
   singular values are 6.71 and 2.24.
5. **Forgetting to centre before PCA.** Without subtracting the mean, the first "component" mostly
   points at the mean of the data, not along its spread.
6. **Testing rank with `s > 0`.** Rounding leaves singular values of $10^{-15}$ that should be zero.
   Use a relative tolerance, as `matrix_rank` does.
7. **Forming $A^TA$ to get the SVD.** It squares the condition number and destroys small singular
   values. Call `np.linalg.svd` on $A$ itself.
:::

:::quiz Quick check
- q: "A $4 \\times 3$ matrix has singular values $5$, $2$ and $0$. Which statements are true? Select all that apply."
  type: multi
  options: ["Its rank is 2", "Its 2-norm is 5", "The best rank-1 approximation has 2-norm error 2", "Its kernel is $\\{\\mathbf{0}\\}$"]
  answer: [A, B, C]
  solution: |
    1. A: the rank is the number of non-zero singular values, 2.
    2. B: $\lVert A \rVert_2 = \sigma_1 = 5$.
    3. C: Eckart–Young gives $\lVert A - A_1 \rVert_2 = \sigma_2 = 2$.
    4. D is false: rank 2 with 3 columns means $\dim\ker A = 3 - 2 = 1$; the kernel is spanned by $\mathbf{v}_3$.
- q: "How many numbers are needed to store a rank-10 truncated SVD of a $1000 \\times 500$ matrix?"
  options: ["15,010", "500,000", "5,000", "1,500"]
  answer: A
  solution: |
    1. Store $k = 10$ columns of $U$ (each 1000 numbers), 10 rows of $V^T$ (each 500 numbers) and 10 singular values.
    2. $10 \times (1000 + 500 + 1) = 15{,}010$, about 3% of the 500,000 entries.
    3. B is the full matrix; C and D forget one of the two factors.
- q: "Which is the right singular vector $\\mathbf{v}_1$ in NumPy's output `U, s, Vt = np.linalg.svd(A)`?"
  options: ["`Vt[0]`", "`Vt[:, 0]`", "`U[:, 0]`", "`U[0]`"]
  answer: A
  solution: |
    1. NumPy returns $V^T$, whose **rows** are the right singular vectors, so $\mathbf{v}_1$ is `Vt[0]`.
    2. B is the first column of $V^T$, which mixes entries of all the $\mathbf{v}_i$. C is the left singular vector $\mathbf{u}_1$. D is a row of $U$, which has no special meaning.
- q: "A square matrix has singular values $10^3$ and $10^{-5}$. What is its condition number, and how far is it (in the 2-norm) from the nearest singular matrix?"
  options: ["$10^8$, and $10^{-5}$", "$10^{-2}$, and $10^3$", "$10^8$, and $10^3$", "$10^{-8}$, and $10^{-5}$"]
  answer: A
  solution: |
    1. $\kappa = \sigma_{\max}/\sigma_{\min} = 10^3/10^{-5} = 10^8$.
    2. By Eckart–Young with $k = n - 1$, the nearest singular matrix is $\sigma_n = 10^{-5}$ away.
    3. A tiny distance relative to the matrix's size ($10^3$) is exactly what a large condition number means.
:::

## Exercises

:::exercise [easy] Numerical rank
Write `numerical_rank(A, tol=None)` that counts the singular values of `A` larger than `tol`. If
`tol` is `None`, use NumPy's default: $\sigma_1 \cdot \max(m, n) \cdot \varepsilon$ with
`np.finfo(float).eps`.

```python starter
import numpy as np

def numerical_rank(A, tol=None):
    pass
```

```python tests
import numpy as np
assert numerical_rank(np.arange(12.0).reshape(4, 3)) == 2
assert numerical_rank(np.eye(5)) == 5
assert numerical_rank(np.zeros((3, 4))) == 0
V = np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9.0001]]).T
assert numerical_rank(V) == 3
assert numerical_rank(V, tol=1e-3) == 2, "with a looser tolerance the near-dependence counts"
rng = np.random.default_rng(0)
B = rng.normal(size=(30, 4)) @ rng.normal(size=(4, 20))
assert numerical_rank(B) == np.linalg.matrix_rank(B) == 4
```

:::solution
```python
import numpy as np

def numerical_rank(A, tol=None):
    A = np.asarray(A, dtype=float)
    s = np.linalg.svd(A, compute_uv=False)
    if s.size == 0 or s[0] == 0:
        return 0
    if tol is None:
        tol = s[0] * max(A.shape) * np.finfo(float).eps
    return int((s > tol).sum())
```
The rank is the number of non-zero singular values, and "non-zero" in floating point means "above
the rounding noise". The default tolerance scales with $\sigma_1$ (the size of the matrix) and with
its dimensions (more entries, more accumulated rounding). The product of a $30 \times 4$ and a $4
\times 20$ matrix has rank 4 in exact arithmetic; its other 16 singular values come out around
$10^{-15}$. Choosing a larger tolerance is a modelling decision: "treat anything within $10^{-3}$ of
dependent as dependent".
:::
:::

:::exercise [easy] Truncate the SVD
Write `truncate(A, k)` returning the best rank-`k` approximation $A_k$ of `A`, computed from the
thin SVD. Use broadcasting instead of `np.diag`.

```python starter
import numpy as np

def truncate(A, k):
    pass
```

```python tests
import numpy as np
R = np.array([[5, 4, 1, 1, 2], [4, 5, 2, 1, 1], [1, 2, 5, 4, 5.]])
s = np.linalg.svd(R, compute_uv=False)
for k in (1, 2):
    Rk = truncate(R, k)
    assert Rk.shape == R.shape
    assert np.linalg.matrix_rank(Rk) == k
    assert abs(np.linalg.norm(R - Rk, 2) - s[k]) < 1e-10, "Eckart-Young: the error is sigma_{k+1}"
assert np.allclose(truncate(R, 3), R), "full rank gives A back"
assert np.allclose(truncate(np.diag([3.0, 2, 1]), 2), np.diag([3.0, 2, 0]))
```

:::solution
```python
import numpy as np

def truncate(A, k):
    U, s, Vt = np.linalg.svd(np.asarray(A, dtype=float), full_matrices=False)
    return (U[:, :k] * s[:k]) @ Vt[:k]
```
`U[:, :k] * s[:k]` multiplies column $i$ of $U_k$ by $\sigma_i$ (broadcasting a length-$k$ array
across the rows), which is $U_k\Sigma_k$ without building a $k \times k$ diagonal matrix. Then
multiplying by the first $k$ rows of $V^T$ gives $\sum_{i \le k} \sigma_i\mathbf{u}_i\mathbf{v}_i^T$.
The tests check the Eckart–Young error formula and a diagonal case you can verify by eye: dropping
the smallest singular value of a diagonal matrix zeroes its smallest entry.
:::
:::

:::exercise [medium] How many components?
Write `rank_for_energy(A, fraction)` returning the smallest $k$ such that the rank-$k$
approximation keeps at least `fraction` of the energy, $\sum_{i \le k}\sigma_i^2 / \sum_i
\sigma_i^2 \ge$ `fraction`.

```python starter
import numpy as np

def rank_for_energy(A, fraction):
    pass
```

```python tests
import numpy as np
R = np.array([[5, 4, 1, 1, 2], [4, 5, 2, 1, 1], [1, 2, 5, 4, 5.]])
assert rank_for_energy(R, 0.75) == 1, "rank 1 keeps about 78%"
assert rank_for_energy(R, 0.9) == 2
assert rank_for_energy(R, 0.99) == 3
assert rank_for_energy(np.diag([3.0, 4.0]), 0.64) == 1, "16 of 25 is exactly 0.64"
assert rank_for_energy(np.eye(4), 1.0) == 4
```

:::hint
`np.cumsum(s**2) / np.sum(s**2)` gives the energy kept for $k = 1, 2, \dots$. Find the first index
where it reaches the fraction; `np.searchsorted` or `np.argmax(energy >= fraction)` both work, but
watch out for rounding when the fraction is exactly reached (allow a tiny tolerance).
:::

:::solution
```python
import numpy as np

def rank_for_energy(A, fraction):
    s = np.linalg.svd(np.asarray(A, dtype=float), compute_uv=False)
    energy = np.cumsum(s**2) / np.sum(s**2)
    return int(np.argmax(energy >= fraction - 1e-12)) + 1
```
The cumulative energy is non-decreasing and ends at 1, so the first index where it reaches the
target exists (for any fraction up to 1). `argmax` on a boolean array returns the position of the
first `True`; adding 1 converts an index to a count. The tolerance handles cases like
`diag(3, 4)`, where $16/25$ might be computed as $0.6399999\ldots$. In practice, analysts often pick
90% or 95% and then look at a plot of the singular values for a visible "elbow".
:::
:::

:::exercise [medium] Minimum-norm solution
Write `min_norm_solve(A, b, rtol=1e-12)` that returns the pseudoinverse solution $A^+\mathbf{b}$
using the thin SVD, treating singular values below `rtol` times $\sigma_1$ as zero. It must work
for rank-deficient and rectangular matrices.

```python starter
import numpy as np

def min_norm_solve(A, b, rtol=1e-12):
    pass
```

```python tests
import numpy as np
A = np.array([[1.0, 2, 0, 3], [0, 0, 1, 4]])
x = min_norm_solve(A, [5, 6])
assert np.allclose(A @ x, [5, 6]), "consistent system: x must solve it"
assert np.allclose(x, np.linalg.pinv(A) @ [5, 6])
S = np.array([[1.0, 1], [1, 1]])
assert np.allclose(min_norm_solve(S, [2, 2]), [1, 1]), "shortest point on the line x + y = 2"
assert np.allclose(min_norm_solve(S, [1, 3]), [1, 1]), "inconsistent: least squares, then shortest"
rng = np.random.default_rng(2)
M = rng.normal(size=(10, 3)) @ rng.normal(size=(3, 6))     # rank 3, 10 x 6
b = rng.normal(size=10)
assert np.allclose(min_norm_solve(M, b), np.linalg.lstsq(M, b, rcond=None)[0])
```

:::hint
$A^+\mathbf{b} = \sum_{\sigma_i > \text{tol}} \frac{\mathbf{u}_i \cdot \mathbf{b}}{\sigma_i}\,\mathbf{v}_i$.
Keep only the components with large enough $\sigma_i$: build a boolean mask `keep = s > rtol * s[0]`
and use it on `s`, the columns of `U` and the rows of `Vt`.
:::

:::solution
```python
import numpy as np

def min_norm_solve(A, b, rtol=1e-12):
    A = np.asarray(A, dtype=float)
    b = np.asarray(b, dtype=float)
    U, s, Vt = np.linalg.svd(A, full_matrices=False)
    keep = s > rtol * s[0]
    coeffs = (U[:, keep].T @ b) / s[keep]      # coordinates along each kept v_i
    return Vt[keep].T @ coeffs
```
Write $\mathbf{b}$ in the $\mathbf{u}$-basis: its components $\mathbf{u}_i \cdot \mathbf{b}$ along the
column space can be matched exactly by $\sigma_i x_i$, and its component outside the column space
cannot be matched at all (that is the least-squares residual). Dividing by $\sigma_i$ and using the
$\mathbf{v}_i$ as the basis gives an $\mathbf{x}$ in the row space, which is the shortest one. Dropping
tiny $\sigma_i$ is essential: dividing by a singular value of $10^{-16}$ would turn rounding noise into
an enormous, meaningless component. For $S$, the vectors with $x + y = 2$ form a line, and $(1, 1)$
is its point nearest the origin; for the inconsistent $(1, 3)$, the best achievable $S\mathbf{x}$ is
$(2, 2)$ (the projection of $(1, 3)$ onto the column space), and the shortest $\mathbf{x}$ giving it is
again $(1, 1)$.
:::
:::

:::exercise [hard] SVD through the eigenvalues of A^T A
Write `svd_via_eigh(A)` returning `(U, s, Vt)`, the thin SVD of a matrix with independent columns,
computed from `np.linalg.eigh(A.T @ A)` exactly as in the derivation: $\sigma_i =
\sqrt{\lambda_i}$ in **decreasing** order and $\mathbf{u}_i = A\mathbf{v}_i/\sigma_i$. Then explain
why libraries do not compute the SVD this way.

```python starter
import numpy as np

def svd_via_eigh(A):
    pass
```

```python tests
import numpy as np
U, s, Vt = svd_via_eigh(np.array([[3.0, 0], [4, 5]]))
assert np.allclose(s, [3 * np.sqrt(5), np.sqrt(5)]), "the worked example"
rng = np.random.default_rng(6)
A = rng.normal(size=(9, 4))
U, s, Vt = svd_via_eigh(A)
assert U.shape == (9, 4) and s.shape == (4,) and Vt.shape == (4, 4)
assert np.all(np.diff(s) <= 0), "singular values in decreasing order"
assert np.allclose(U.T @ U, np.eye(4)) and np.allclose(Vt @ Vt.T, np.eye(4))
assert np.allclose((U * s) @ Vt, A), "U diag(s) V^T must rebuild A"
assert np.allclose(s, np.linalg.svd(A, compute_uv=False))
```

:::hint
`eigh` returns eigenvalues in **increasing** order with eigenvectors in the columns; reverse both
with `[::-1]`. Clip tiny negative eigenvalues (rounding) to 0 before the square root. Then
`U = A @ V / s` divides column $i$ by $\sigma_i$ through broadcasting.
:::

:::solution
```python
import numpy as np

def svd_via_eigh(A):
    A = np.asarray(A, dtype=float)
    lam, V = np.linalg.eigh(A.T @ A)
    lam, V = lam[::-1], V[:, ::-1]               # decreasing order
    s = np.sqrt(np.clip(lam, 0, None))
    U = (A @ V) / s                              # column i divided by sigma_i
    return U, s, V.T
```
This is the proof of the SVD turned into code, and on well-conditioned matrices it gives the right
answer. Its weakness is accuracy. Rounding errors in $A^TA$ are about $\varepsilon\,\sigma_1^2$, so
any $\sigma_i^2$ smaller than that is lost: for a matrix with $\sigma_1 = 1$ and $\sigma_n = 10^{-9}$,
$\sigma_n^2 = 10^{-18}$ is far below $\varepsilon \approx 2 \times 10^{-16}$, and the computed
$\sigma_n$ comes out as noise (try it with `np.diag([1, 1e-9]) @ some_rotation`). Dividing by a
poorly computed small $\sigma_i$ then ruins $\mathbf{u}_i$ too. LAPACK's algorithm works on $A$
directly with orthogonal transformations and gets every singular value to within about $\varepsilon
\sigma_1$, so it can resolve singular values down to $10^{-16}\sigma_1$ instead of
$10^{-8}\sigma_1$.
:::
:::

:::exercise [hard] PCA from scratch
Write `pca(X, k)` for a data matrix `X` (samples in rows) returning a tuple `(components, scores,
ratio)`: the first `k` principal directions as the rows of a $k \times d$ array, the
$N \times k$ coordinates of the centred data along them, and the explained variance ratios of those
`k` components. Use the SVD of the centred data.

```python starter
import numpy as np

def pca(X, k):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
t = rng.normal(size=200)
X = np.column_stack([2 * t + 0.3 * rng.normal(size=200), t + 0.3 * rng.normal(size=200)]) + [5, 3]
comps, scores, ratio = pca(X, 1)
assert comps.shape == (1, 2) and scores.shape == (200, 1) and ratio.shape == (1,)
assert np.allclose(np.abs(comps[0]), [2, 1] / np.sqrt(5), atol=0.02), "roughly along (2, 1)"
assert 0.97 < ratio[0] < 0.99
Y = rng.normal(size=(500, 5)) @ np.diag([5, 3, 1, 0.5, 0.1])
comps, scores, ratio = pca(Y, 3)
assert np.allclose(comps @ comps.T, np.eye(3)), "components are orthonormal"
Yc = Y - Y.mean(axis=0)
assert np.allclose(scores, Yc @ comps.T), "scores are projections of the centred data"
lam = np.linalg.eigvalsh(np.cov(Y, rowvar=False))[::-1]
assert np.allclose(ratio, lam[:3] / lam.sum()), "ratios match the covariance eigenvalues"
assert np.all(np.diff(ratio) <= 0)
```

:::hint
Centre with `Xc = X - X.mean(axis=0)`, take `U, s, Vt = np.linalg.svd(Xc, full_matrices=False)`.
The components are the first `k` rows of `Vt`; the scores are `Xc @ Vt[:k].T` (or `U[:, :k] * s[:k]`);
the ratios are `s[:k]**2 / (s**2).sum()`.
:::

:::solution
```python
import numpy as np

def pca(X, k):
    X = np.asarray(X, dtype=float)
    Xc = X - X.mean(axis=0)
    U, s, Vt = np.linalg.svd(Xc, full_matrices=False)
    components = Vt[:k]
    scores = U[:, :k] * s[:k]
    ratio = s[:k]**2 / (s**2).sum()
    return components, scores, ratio
```
The covariance matrix is $C = X_c^TX_c/(N-1) = V\Sigma^2V^T/(N-1)$, so its eigenvectors are the right
singular vectors of $X_c$ and its eigenvalues are $\sigma_i^2/(N-1)$; the factor $N - 1$ cancels in
the ratios. The scores $X_cV_k = U_k\Sigma_kV^TV_k = U_k\Sigma_k$ are the coordinates of each sample
in the new basis, and the test checks both formulas agree. Working from $X_c$ rather than $C$ avoids
squaring the condition number, the same reason as in the previous exercise. The sign of each
component is arbitrary, which is why the first test compares absolute values.
:::
:::

:::summary
- Every matrix factors as $A = U\Sigma V^T$: rotate, stretch by the **singular values** $\sigma_1 \ge \sigma_2 \ge \dots \ge 0$, rotate. $A\mathbf{v}_i = \sigma_i\mathbf{u}_i$ with both families orthonormal. NumPy returns `U, s, Vt` (rows of `Vt` are the $\mathbf{v}_i$); use `full_matrices=False`.
- The $\mathbf{v}_i$ and $\sigma_i^2$ are the eigenvectors and eigenvalues of $A^TA$, but good software never forms $A^TA$.
- Rank = number of (numerically) non-zero $\sigma_i$; $\lVert A\rVert_2 = \sigma_1$; $\kappa(A) = \sigma_1/\sigma_n$; the singular vectors give orthonormal bases of all four fundamental subspaces.
- The **pseudoinverse** $A^+ = V\Sigma^+U^T$ gives the minimum-norm least-squares solution.
- **Eckart–Young:** the truncated SVD $A_k$ is the best rank-$k$ approximation, with error $\sigma_{k+1}$ (2-norm) or $\sqrt{\sum_{i>k}\sigma_i^2}$ (Frobenius), stored in $k(m+n+1)$ numbers. It compresses, denoises and finds hidden structure.
- **PCA** is the SVD of centred data: the $\mathbf{v}_i$ are the principal directions and $\sigma_i^2/\sum\sigma_j^2$ the explained variance ratios.
:::
