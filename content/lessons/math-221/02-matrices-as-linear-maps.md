---
title: "Matrices as linear maps"
minutes: 80
objectives:
  - "Decide whether a map is linear, and build its matrix from the images of the basis vectors"
  - "Read a matrix-vector product as a combination of columns and as dot products with rows"
  - "Compose maps by matrix multiplication and explain why the order matters"
  - "Interpret the determinant, the kernel, the image and the rank of a matrix"
  - "Work with shapes, `@` and inverses in NumPy without the usual bugs"
---

Open a photo editor, rotate a picture by $90°$ and then slant it with a shear. Now undo both and
do them the other way round: shear first, then rotate. The two pictures are different. Why? And
why can a phone apply either transformation to twelve million pixels instantly? Because each
transformation is a **matrix**, applying it is a matrix-vector product, and doing one after
another is a matrix *product*, which, unlike ordinary multiplication, depends on the order. The
same machinery drives 3D games, robot arms and every layer of a neural network. This lesson
shows what a matrix really *is*: not a table of numbers, but a map that moves vectors.

## Linear maps

A **map** (or function) $T : \mathbb{R}^n \to \mathbb{R}^m$ takes a vector with $n$ components and
returns one with $m$ components. Most maps are complicated. The linear ones are the simplest
non-trivial maps there are, and they are everywhere.

:::definition Linear map
A map $T : \mathbb{R}^n \to \mathbb{R}^m$ is **linear** if, for all vectors $\mathbf{u}, \mathbf{v}$
and scalars $a, b$,

$$
T(a\mathbf{u} + b\mathbf{v}) = a\,T(\mathbf{u}) + b\,T(\mathbf{v}).
$$
:::

In words: **a linear map respects linear combinations.** You can combine first and then map, or
map first and then combine, and you get the same answer. Two consequences are worth knowing by
heart. Taking $a = b = 0$ gives $T(\mathbf{0}) = \mathbf{0}$: a linear map always sends the origin
to the origin. And lines map to lines (or to a single point), with evenly spaced points staying
evenly spaced, so grids stay grids.

| Map on $\mathbb{R}^2$ | Linear? | Reason |
|---|---|---|
| $T(x, y) = (2x, 3y)$ (stretch) | yes | each output component is a fixed combination of $x$ and $y$ |
| $T(x, y) = (x + y, x - y)$ | yes | same reason |
| $T(x, y) = (x + 1, y)$ (translation) | no | $T(0, 0) = (1, 0) \neq \mathbf{0}$ |
| $T(x, y) = (x^2, y)$ | no | $T(2, 0) = (4, 0)$ but $2\,T(1, 0) = (2, 0)$ |
| $T(x, y) = (xy, 0)$ | no | $T(1, 1) = (1, 0)$ but $T(1, 0) + T(0, 1) = (0, 0)$ |

As the table suggests, the linear maps $\mathbb{R}^n \to \mathbb{R}^m$ are exactly those whose
output components are fixed linear combinations of the input components, with no constants, powers
or products. Translation is not linear, which is a real nuisance in computer graphics; exercise 7
shows the standard trick that works around it.

## The matrix of a linear map

Here is the central fact of the lesson. **A linear map is completely determined by what it does
to the basis vectors.** Any $\mathbf{x} = (x_1, \dots, x_n)$ is the combination
$x_1 \mathbf{e}_1 + \dots + x_n \mathbf{e}_n$, so by linearity

$$
T(\mathbf{x}) = x_1\,T(\mathbf{e}_1) + x_2\,T(\mathbf{e}_2) + \dots + x_n\,T(\mathbf{e}_n).
$$

Record the $n$ vectors $T(\mathbf{e}_1), \dots, T(\mathbf{e}_n)$ as the columns of a table with
$m$ rows and $n$ columns. That table is the **matrix** of $T$:

$$
A = \begin{pmatrix} | & | & & | \\ T(\mathbf{e}_1) & T(\mathbf{e}_2) & \cdots & T(\mathbf{e}_n) \\ | & | & & | \end{pmatrix}.
$$

We say $A$ is an $m \times n$ matrix ("$m$ by $n$": rows first, then columns), and $a_{ij}$ is the
entry in row $i$, column $j$. The **matrix-vector product** $A\mathbf{x}$ is *defined* to be
$T(\mathbf{x})$, and the displayed equation says how to compute it:

* **Column picture:** $A\mathbf{x}$ is the linear combination of the **columns** of $A$ with
  weights $x_1, \dots, x_n$.
* **Row picture:** the $i$-th entry of $A\mathbf{x}$ is the dot product of **row** $i$ of $A$
  with $\mathbf{x}$: $(A\mathbf{x})_i = \sum_j a_{ij} x_j$.

Both pictures give the same numbers. The row picture is how you compute by hand; the column
picture is how you *understand*. For example,

$$
\begin{pmatrix} 1 & 2 \\ 3 & 4 \\ 5 & 6 \end{pmatrix}
\begin{pmatrix} 10 \\ 1 \end{pmatrix}
= 10 \begin{pmatrix} 1 \\ 3 \\ 5 \end{pmatrix} + 1 \begin{pmatrix} 2 \\ 4 \\ 6 \end{pmatrix}
= \begin{pmatrix} 12 \\ 34 \\ 56 \end{pmatrix}.
$$

In NumPy a matrix is a two-dimensional array, built from a list of **rows**, and `@` is the
product:

```python run
import numpy as np

A = np.array([[1, 2],
              [3, 4],
              [5, 6]])          # 3 x 2: a map from R^2 to R^3
x = np.array([10, 1])

print("shape of A:", A.shape)
print("A @ x            =", A @ x)
print("column picture   =", 10 * A[:, 0] + 1 * A[:, 1])        # A[:, j] is column j
print("row picture      =", [A[i, :] @ x for i in range(3)])   # A[i, :] is row i
```

:::example Find the matrix from two images
**Problem.** A linear map $T : \mathbb{R}^2 \to \mathbb{R}^2$ satisfies $T(1, 1) = (3, 1)$ and
$T(1, -1) = (1, 3)$. Find its matrix.

**Plan.** We need the columns $T(\mathbf{e}_1)$ and $T(\mathbf{e}_2)$. Write $\mathbf{e}_1$ and
$\mathbf{e}_2$ as combinations of $(1, 1)$ and $(1, -1)$, then use linearity.

**Solution.**

1. $\mathbf{e}_1 = \tfrac12 (1, 1) + \tfrac12 (1, -1)$ and $\mathbf{e}_2 = \tfrac12 (1, 1) - \tfrac12 (1, -1)$.
2. By linearity, $T(\mathbf{e}_1) = \tfrac12 (3, 1) + \tfrac12 (1, 3) = (2, 2)$ and
   $T(\mathbf{e}_2) = \tfrac12 (3, 1) - \tfrac12 (1, 3) = (1, -1)$.
3. These are the columns: $A = \begin{pmatrix} 2 & 1 \\ 2 & -1 \end{pmatrix}$.

**Check.**

```python run
import numpy as np
A = np.column_stack([[2, 2], [1, -1]])      # columns T(e1), T(e2)
print(A)
print("A(1, 1)  =", A @ [1, 1], " expected (3, 1)")
print("A(1, -1) =", A @ [1, -1], " expected (1, 3)")
```

Two images of two independent vectors were enough to pin down the map completely. That is the
power of linearity: a map on infinitely many vectors is stored in four numbers.
:::

## A gallery of maps in the plane

The best way to build intuition is to watch what $2 \times 2$ matrices do to a shape. The columns
tell you where the unit square's edges $\mathbf{e}_1$ and $\mathbf{e}_2$ go, and the rest of the
plane follows like a grid drawn on a rubber sheet.

| Matrix | Name | Effect |
|---|---|---|
| $\begin{pmatrix} s & 0 \\ 0 & t \end{pmatrix}$ | scaling | stretches $x$ by $s$ and $y$ by $t$ |
| $\begin{pmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{pmatrix}$ | rotation | turns anticlockwise by $\theta$ |
| $\begin{pmatrix} 1 & k \\ 0 & 1 \end{pmatrix}$ | shear | slides each point sideways by $k$ times its height |
| $\begin{pmatrix} 1 & 0 \\ 0 & -1 \end{pmatrix}$ | reflection | mirrors in the $x$-axis |
| $\begin{pmatrix} 1 & 0 \\ 0 & 0 \end{pmatrix}$ | projection | flattens everything onto the $x$-axis |

The rotation matrix comes straight from the column rule: rotating $\mathbf{e}_1 = (1, 0)$ by
$\theta$ gives $(\cos\theta, \sin\theta)$, and rotating $\mathbf{e}_2 = (0, 1)$ gives
$(-\sin\theta, \cos\theta)$. Run the code to see all five applied to a little house:

```python run
import numpy as np
import matplotlib.pyplot as plt

# a house outline: each column is one corner, so one matrix product moves every corner
house = np.array([[0, 1, 1, 0.5, 0, 0],
                  [0, 0, 1, 1.5, 1, 0]])
t = np.radians(30)
maps = {
    "scale (1.5, 0.5)": np.array([[1.5, 0], [0, 0.5]]),
    "rotate 30 deg":    np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]),
    "shear k = 1":      np.array([[1, 1], [0, 1]]),
    "reflect in x":     np.array([[1, 0], [0, -1]]),
    "project onto x":   np.array([[1, 0], [0, 0]]),
}
fig, axes = plt.subplots(1, 5, figsize=(15, 3.2))
for ax, (name, M) in zip(axes, maps.items()):
    moved = M @ house                         # all corners at once
    ax.plot(house[0], house[1], color="lightgray", lw=2)
    ax.plot(moved[0], moved[1], color="tab:blue", lw=2)
    ax.set_title(name); ax.set_aspect("equal"); ax.grid(alpha=0.3)
    ax.set_xlim(-1.5, 3); ax.set_ylim(-1.7, 2)
plt.tight_layout()
plt.show()
```

Notice the trick in the code: storing the corners as the **columns** of a $2 \times 6$ matrix lets
one product `M @ house` move all six corners. Graphics cards do exactly this, for millions of
vertices at a time.

## Composition is matrix multiplication

If $B$ is the matrix of a map $S$ and $A$ the matrix of $T$, then "do $S$, then $T$" is the map
$\mathbf{x} \mapsto A(B\mathbf{x})$. It is linear, so it has a matrix, which we call the
**product** $AB$. Its columns are, by the column rule, the images of the basis vectors:

$$
AB = A \begin{pmatrix} | & & | \\ \mathbf{b}_1 & \cdots & \mathbf{b}_p \\ | & & | \end{pmatrix}
   = \begin{pmatrix} | & & | \\ A\mathbf{b}_1 & \cdots & A\mathbf{b}_p \\ | & & | \end{pmatrix}.
$$

Entry by entry, $(AB)_{ij} = \sum_k a_{ik} b_{kj}$, the dot product of row $i$ of $A$ with
column $j$ of $B$. Three consequences:

1. **Shapes must match.** $A$ is $m \times n$ and $B$ is $n \times p$; the inner sizes agree, and
   $AB$ is $m \times p$. Think of the maps: $B$ goes from $\mathbb{R}^p$ to $\mathbb{R}^n$, then
   $A$ goes from $\mathbb{R}^n$ to $\mathbb{R}^m$.
2. **Read right to left.** In $AB\mathbf{x}$, the map $B$ acts **first**. This matches function
   notation $T(S(\mathbf{x}))$.
3. **Order matters.** In general $AB \neq BA$, because doing two things in a different order gives
   a different result. Associativity does hold: $(AB)C = A(BC)$, because both mean "do $C$, then
   $B$, then $A$".

Computing $AB$ for $n \times n$ matrices with the formula takes $n^3$ multiplications. For
$n = 1000$ that is a billion, which NumPy does in well under a second by calling a **BLAS**
library (Basic Linear Algebra Subprograms), hand-tuned for each processor. Matrix multiplication
is the single most optimised computation on Earth; machine-learning hardware is, at heart, a
matrix-multiplication engine.

:::example Rotate then shear, or shear then rotate?
**Problem.** Let $R$ rotate by $90°$ and $S$ be the shear $\begin{pmatrix} 1 & 1 \\ 0 & 1 \end{pmatrix}$.
Compare "shear, then rotate" with "rotate, then shear".

**Plan.** "Shear, then rotate" is $RS$ (the right-hand matrix acts first); "rotate, then shear"
is $SR$. Compute both and apply them to $\mathbf{e}_1$.

**Solution.**

1. $R = \begin{pmatrix} 0 & -1 \\ 1 & 0 \end{pmatrix}$: its columns are $R\mathbf{e}_1 = (0, 1)$ and $R\mathbf{e}_2 = (-1, 0)$.
2. $RS$: rows of $R$ times columns of $S$ give $\begin{pmatrix} 0 & -1 \\ 1 & 1 \end{pmatrix}$.
3. $SR$: rows of $S$ times columns of $R$ give $\begin{pmatrix} 1 & -1 \\ 1 & 0 \end{pmatrix}$.
4. On $\mathbf{e}_1$: $RS\mathbf{e}_1 = (0, 1)$, but $SR\mathbf{e}_1 = (1, 1)$. Different maps.

Geometrically: the shear does not move $\mathbf{e}_1$ (it lies on the $x$-axis, at height 0), so
"shear then rotate" just rotates it to $(0, 1)$. But "rotate then shear" first lifts it to
$(0, 1)$, at height 1, where the shear pushes it sideways to $(1, 1)$.

**Check.**

```python run
import numpy as np
R = np.array([[0, -1], [1, 0]])
S = np.array([[1, 1], [0, 1]])
print("RS =\n", R @ S)
print("SR =\n", S @ R)
print("RS e1 =", R @ S @ [1, 0], "   SR e1 =", S @ R @ [1, 0])
```
:::

## The determinant: how much area changes

Every linear map of the plane turns the unit square into a parallelogram, and every other shape
gets its area multiplied by the **same** factor (a grid of little squares becomes a grid of
identical little parallelograms). That factor, with a sign, is the **determinant**:

$$
\det \begin{pmatrix} a & b \\ c & d \end{pmatrix} = ad - bc.
$$

* $\lvert \det A \rvert$ is the factor by which areas (volumes in 3D, "$n$-volumes" in general) are
  multiplied.
* The sign says whether orientation is kept ($+$) or flipped ($-$, like a mirror image).
* $\det A = 0$ means the map squashes the plane onto a line or a point: some direction is
  flattened to nothing.

In the gallery: scaling by $(1.5, 0.5)$ has determinant $0.75$; rotations and shears have
determinant $1$ (they preserve area); the reflection has $-1$; the projection has $0$. Because
composing maps multiplies their area factors, $\det(AB) = \det(A)\det(B)$. NumPy computes
determinants of any square matrix with `np.linalg.det`; the method (lesson 3's LU decomposition)
is far faster than the cofactor formula you may have seen, which needs about $n!$ operations.

```python run
import numpy as np
A = np.array([[2, 1], [2, -1]])
B = np.array([[1.5, 0], [0, 0.5]])
print("det A =", np.linalg.det(A), "  (2*(-1) - 1*2 = -4: area x4, orientation flipped)")
print("det(AB) =", np.linalg.det(A @ B), " det(A) det(B) =", np.linalg.det(A) * np.linalg.det(B))
```

Notice the tiny rounding error in the printed values: `np.linalg.det` works in floating point,
even for whole-number matrices.

## Kernel, image, rank and inverse

Two subspaces describe what a linear map $T(\mathbf{x}) = A\mathbf{x}$ does, where $A$ is
$m \times n$:

* The **kernel** (or **null space**) $\ker A = \{\mathbf{x} \in \mathbb{R}^n : A\mathbf{x} = \mathbf{0}\}$
  is everything the map flattens to zero.
* The **image** (or **column space**) $\operatorname{im} A = \{A\mathbf{x} : \mathbf{x} \in \mathbb{R}^n\}$
  is everything the map can reach. By the column picture, it is the span of the columns of $A$.

Both are subspaces (exercise 6 asks you to prove it for the kernel). The dimension of the image is
the **rank** of $A$, the number of independent columns you met in lesson 1. The key theorem links
the two:

:::theorem Rank–nullity theorem
For any $m \times n$ matrix $A$,

$$
\operatorname{rank} A + \dim \ker A = n.
$$
:::

Read it as a conservation law: of the $n$ input dimensions, each one is either **kept** (it
survives into the image) or **lost** (it is flattened into the kernel). We will prove it in
lesson 3, where elimination makes both sides visible.

The kernel tells you whether the map can be undone. If two inputs have the same output,
$A\mathbf{x} = A\mathbf{y}$, then $A(\mathbf{x} - \mathbf{y}) = \mathbf{0}$, so $\mathbf{x} - \mathbf{y}$ is in the kernel.
Hence **$A$ is injective (one-to-one) exactly when $\ker A = \{\mathbf{0}\}$.** For a square
$n \times n$ matrix, rank–nullity then gives rank $n$, so the map is also onto, hence a bijection
(math-120, lesson 3), and it has an **inverse** $A^{-1}$ with $A^{-1}A = AA^{-1} = I$, where $I$ is
the **identity matrix** (ones on the diagonal, zeros elsewhere). For a square matrix all of these
say the same thing:

* $A$ is invertible;
* $\det A \neq 0$;
* $\ker A = \{\mathbf{0}\}$, so $A\mathbf{x} = \mathbf{0}$ only for $\mathbf{x} = \mathbf{0}$;
* $\operatorname{rank} A = n$;
* the columns of $A$ form a basis of $\mathbb{R}^n$.

For $2 \times 2$ matrices there is a formula,
$\begin{pmatrix} a & b \\ c & d \end{pmatrix}^{-1} = \dfrac{1}{ad - bc} \begin{pmatrix} d & -b \\ -c & a \end{pmatrix}$,
and the inverse of a product reverses the order: $(AB)^{-1} = B^{-1}A^{-1}$ (to undo "socks then
shoes", take off the shoes first).

:::example Kernel and image of a flat map
**Problem.** Find the kernel, image and rank of $A = \begin{pmatrix} 1 & 2 & 3 \\ 2 & 4 & 6 \end{pmatrix}$, and check rank–nullity.

**Plan.** Every column is a multiple of $(1, 2)$, so the image is easy. For the kernel, solve
$A\mathbf{x} = \mathbf{0}$.

**Solution.**

1. The columns are $(1, 2)$, $2(1, 2)$ and $3(1, 2)$, so the image is the line
   $\operatorname{span}\{(1, 2)\}$ and the rank is 1.
2. The second row is twice the first, so $A\mathbf{x} = \mathbf{0}$ is the single equation
   $x_1 + 2x_2 + 3x_3 = 0$. Choose $x_2 = s$ and $x_3 = t$ freely; then $x_1 = -2s - 3t$, and
   $\mathbf{x} = s(-2, 1, 0) + t(-3, 0, 1)$.
3. So $\ker A = \operatorname{span}\{(-2, 1, 0), (-3, 0, 1)\}$, a plane in $\mathbb{R}^3$, of dimension 2.
4. Rank–nullity: $1 + 2 = 3 = n$. ✓

**Check.**

```python run
import numpy as np
from scipy.linalg import null_space
A = np.array([[1, 2, 3], [2, 4, 6]])
print("rank:", np.linalg.matrix_rank(A))
print("A @ (-2, 1, 0) =", A @ [-2, 1, 0], "  A @ (-3, 0, 1) =", A @ [-3, 0, 1])
N = null_space(A)          # an orthonormal basis of the kernel, as columns
print("kernel dimension from SciPy:", N.shape[1])
```

SciPy's `null_space` returns a *different* basis of the same plane (an orthonormal one, see
lesson 4). A subspace has many bases; what must agree is the dimension.
:::

:::warning Common mistakes
1. **`*` instead of `@`.** For two arrays, `A * B` multiplies entry by entry (and silently
   **broadcasts** when the shapes differ, see below). The matrix product is `A @ B`.
2. **Getting the order of composition backwards.** $AB\mathbf{x}$ applies $B$ first. If you build
   "rotate, then scale" as `R @ S`, you have built "scale, then rotate".
3. **Assuming $AB = BA$.** It is usually false. Likewise $(AB)^{-1} = B^{-1}A^{-1}$ and
   $(AB)^T = B^T A^T$: products reverse order under inverse and transpose.
4. **Shape confusion.** NumPy has 1D arrays of shape `(n,)`, column matrices `(n, 1)` and row
   matrices `(1, n)`. `A @ v` works with any of the first two, but `v[:, None] + v` gives an
   $n \times n$ matrix by broadcasting, not an error. Print `.shape` whenever a result surprises you.
5. **Using the determinant to judge "almost singular".** $\det(0.1\,I_{100}) = 10^{-100}$, yet
   $0.1\,I$ is a perfectly harmless matrix (multiply by 10 to invert it). A small determinant does
   not mean nearly singular; lessons 3 and 6 give the right measure, the **condition number**.
:::

:::quiz Quick check
- q: "A linear map sends $\\mathbf{e}_1 \\mapsto (1, 4)$ and $\\mathbf{e}_2 \\mapsto (2, -1)$. What is its matrix?"
  options: ["$\\begin{pmatrix} 1 & 4 \\\\ 2 & -1 \\end{pmatrix}$", "$\\begin{pmatrix} 1 & 2 \\\\ 4 & -1 \\end{pmatrix}$", "$\\begin{pmatrix} 2 & -1 \\\\ 1 & 4 \\end{pmatrix}$", "$\\begin{pmatrix} 4 & 1 \\\\ -1 & 2 \\end{pmatrix}$"]
  answer: B
  solution: |
    1. The images of the basis vectors are the **columns** of the matrix.
    2. Column 1 is $(1, 4)$ and column 2 is $(2, -1)$, giving rows $(1, 2)$ and $(4, -1)$: option **B**.
    3. Option A writes the images as rows, which is the transpose. C and D shuffle the entries.
- q: "$A$ is $3 \\times 5$ and $B$ is $5 \\times 2$. Which statements are true? Select all that apply."
  type: multi
  options: ["$AB$ is defined and is $3 \\times 2$", "$BA$ is defined", "$A$ maps $\\mathbb{R}^5$ to $\\mathbb{R}^3$", "$AB$ applies $A$ first"]
  answer: [A, C]
  solution: |
    1. A: inner sizes 5 and 5 agree; the result has the outer sizes, $3 \times 2$. True.
    2. B: $BA$ would need $2 = 3$ for the inner sizes. False.
    3. C: an $m \times n$ matrix takes vectors with $n = 5$ entries to vectors with $m = 3$ entries. True.
    4. D: in $AB\mathbf{x}$, $B$ acts first. False.
- q: "A $2 \\times 2$ matrix has determinant $-3$. What does it do to the area of a triangle of area 2?"
  options: ["Area becomes $-6$", "Area becomes 6 and the triangle is mirrored", "Area becomes $2/3$", "Area stays 2 but the triangle is rotated"]
  answer: B
  solution: |
    1. Areas are multiplied by $\lvert \det A \rvert = 3$, so the new area is $6$.
    2. The negative sign means orientation is reversed, like a reflection.
    3. Area itself is never negative, so A is wrong. C divides instead of multiplying; D ignores the determinant.
- q: "A $4 \\times 6$ matrix has rank 4. What is the dimension of its kernel?"
  options: ["0", "2", "4", "6"]
  answer: B
  solution: |
    1. Rank–nullity: $\operatorname{rank} A + \dim\ker A = n$, where $n$ is the number of **columns**, 6.
    2. So $\dim\ker A = 6 - 4 = 2$.
    3. A would mean the map is injective, impossible from $\mathbb{R}^6$ to $\mathbb{R}^4$.
:::

## Exercises

:::exercise [easy] Matrix from images
Write `matrix_from_images(images)` that takes the list $[T(\mathbf{e}_1), \dots, T(\mathbf{e}_n)]$
and returns the matrix of $T$ as a NumPy array. Use it to build the map
$\mathbb{R}^3 \to \mathbb{R}^2$ with $T(\mathbf{e}_1) = (1, 0)$, $T(\mathbf{e}_2) = (1, 1)$,
$T(\mathbf{e}_3) = (0, 2)$, and compute $T(2, -1, 3)$.

```python starter
import numpy as np

def matrix_from_images(images):
    pass

A = matrix_from_images([[1, 0], [1, 1], [0, 2]])
print(A, A @ [2, -1, 3])
```

```python tests
import numpy as np
A = matrix_from_images([[1, 0], [1, 1], [0, 2]])
assert A.shape == (2, 3), "R^3 -> R^2 means 2 rows and 3 columns"
assert np.allclose(A @ [2, -1, 3], [1, 5]), "T(2,-1,3) = 2(1,0) - (1,1) + 3(0,2) = (1, 5)"
assert np.allclose(matrix_from_images([[0, 1], [-1, 0]]) @ [1, 0], [0, 1]), "rotation by 90 degrees"
```

:::solution
```python
import numpy as np

def matrix_from_images(images):
    return np.column_stack(images)
```
The images are the **columns**, so `np.column_stack` is exactly right; `np.array(images)` would
put them in rows and give the transpose. By the column picture,
$T(2, -1, 3) = 2(1, 0) - (1, 1) + 3(0, 2) = (1, 5)$.
:::
:::

:::exercise [easy] Rotation matrices
Write `rotation(theta)` returning the $2 \times 2$ matrix that rotates anticlockwise by `theta`
radians. Check numerically that rotating by $a$ and then by $b$ equals rotating by $a + b$, and
that every rotation has determinant 1.

```python starter
import numpy as np

def rotation(theta):
    pass
```

```python tests
import numpy as np
assert np.allclose(rotation(np.pi / 2) @ [1, 0], [0, 1]), "90 degrees takes e1 to e2"
assert np.allclose(rotation(np.pi) @ [1, 2], [-1, -2]), "180 degrees negates"
a, b = 0.7, -2.1
assert np.allclose(rotation(b) @ rotation(a), rotation(a + b)), "R(b)R(a) = R(a+b)"
assert np.allclose(rotation(a) @ rotation(b), rotation(b) @ rotation(a)), "plane rotations commute"
assert abs(np.linalg.det(rotation(1.234)) - 1) < 1e-12
```

:::solution
```python
import numpy as np

def rotation(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s],
                     [s,  c]])
```
Column 1 is where $\mathbf{e}_1$ lands, $(\cos\theta, \sin\theta)$; column 2 is where $\mathbf{e}_2$
lands, $(-\sin\theta, \cos\theta)$. The determinant is $\cos^2\theta + \sin^2\theta = 1$, so rotations
keep area and orientation. Multiplying out $R(b)R(a)$ and using the angle-addition formulas gives
$R(a + b)$: matrix multiplication *proves* the trigonometric identities. Rotations of the plane
happen to commute; rotations in 3D do not.
:::
:::

:::exercise [medium] Matrix multiplication by hand
Write `matmul(A, B)` that multiplies two matrices given as lists of rows, using three nested loops
and the formula $(AB)_{ij} = \sum_k a_{ik} b_{kj}$. Return a list of rows. Raise `ValueError` if
the shapes do not fit.

```python starter
def matmul(A, B):
    pass
```

```python tests
import numpy as np
A = [[1, 2], [3, 4], [5, 6]]
B = [[1, 0, 2], [0, 1, -1]]
assert np.allclose(matmul(A, B), np.array(A) @ np.array(B)), "3x2 times 2x3 should match NumPy"
assert np.allclose(matmul(B, A), np.array(B) @ np.array(A)), "2x3 times 3x2 is 2x2"
rng = np.random.default_rng(3)
X, Y = rng.normal(size=(4, 5)), rng.normal(size=(5, 2))
assert np.allclose(matmul(X.tolist(), Y.tolist()), X @ Y)
try:
    matmul([[1, 2]], [[1, 2]])
    raise AssertionError("1x2 times 1x2 should raise ValueError")
except ValueError:
    pass
```

:::hint
If $A$ is $m \times n$ and $B$ is $n \times p$, the result has $m$ rows and $p$ columns. The loop
over $k$ runs over the shared size $n$. Check `len(A[0]) == len(B)` first.
:::

:::solution
```python
def matmul(A, B):
    m, n, p = len(A), len(A[0]), len(B[0])
    if len(B) != n:
        raise ValueError(f"cannot multiply {m}x{n} by {len(B)}x{p}")
    C = [[0.0] * p for _ in range(m)]
    for i in range(m):
        for j in range(p):
            for k in range(n):
                C[i][j] += A[i][k] * B[k][j]
    return C
```
The three loops make the $m \cdot n \cdot p$ multiplications visible: for square matrices, $n^3$.
`[[0.0] * p for _ in range(m)]` builds separate rows; `[[0.0] * p] * m` would make $m$ references
to the *same* row (prog-112, lesson 7), and every update would change all rows at once. Try timing
this against `@` for $200 \times 200$ matrices: the gap is a factor of thousands.
:::
:::

:::exercise [medium] Test linearity numerically
Write `looks_linear(f, n, trials=100)` that tests whether a function `f` from $\mathbb{R}^n$ to
some $\mathbb{R}^m$ (taking and returning NumPy arrays) satisfies
$f(a\mathbf{u} + b\mathbf{v}) = a f(\mathbf{u}) + b f(\mathbf{v})$ on `trials` random choices of
$\mathbf{u}, \mathbf{v}, a, b$. Return `False` as soon as one test fails (use `np.allclose`), else
`True`. Why can a `True` answer never be a proof?

```python starter
import numpy as np

def looks_linear(f, n, trials=100):
    pass
```

```python tests
import numpy as np
M = np.array([[1.0, 2, 0], [0, -1, 3]])
assert looks_linear(lambda x: M @ x, 3) is True
assert looks_linear(lambda x: x + 1, 2) is False, "translation is not linear"
assert looks_linear(lambda x: x ** 2, 2) is False
assert looks_linear(lambda x: np.array([x[0] * x[1]]), 2) is False
assert looks_linear(lambda x: np.array([np.linalg.norm(x)]), 3) is False, "the norm is not linear"
```

:::hint
Use `rng = np.random.default_rng()` and `rng.normal(size=n)` for random vectors and `rng.normal()`
for random scalars. Return Python `bool`s.
:::

:::solution
```python
import numpy as np

def looks_linear(f, n, trials=100):
    rng = np.random.default_rng(0)
    for _ in range(trials):
        u, v = rng.normal(size=n), rng.normal(size=n)
        a, b = rng.normal(), rng.normal()
        if not np.allclose(f(a * u + b * v), a * f(u) + b * f(v)):
            return False
    return True
```
A single failure is a counterexample and settles the question (math-120, lesson 4). Passing 100
tests is only evidence: a function could be linear on every vector we happened to try and fail
elsewhere, for example `f(x) = M @ x if abs(x[0]) < 1e6 else 0 * x`. Random tests are still very
useful in practice, because typical non-linear functions fail on almost every random input.
:::
:::

:::exercise [hard] Areas through a map
The **shoelace formula** gives the signed area of a polygon with corners
$(x_1, y_1), \dots, (x_k, y_k)$ listed anticlockwise:
$\tfrac12 \sum_{i=1}^{k} (x_i y_{i+1} - x_{i+1} y_i)$, with $(x_{k+1}, y_{k+1}) = (x_1, y_1)$.
Write `area(P)` for a $2 \times k$ array of corners (one corner per column), and use it to check
that applying a matrix $A$ multiplies the signed area by $\det A$ for random polygons and random
matrices.

```python starter
import numpy as np

def area(P):
    pass

square = np.array([[0, 1, 1, 0], [0, 0, 1, 1]])
print(area(square))
```

```python tests
import numpy as np
square = np.array([[0, 1, 1, 0], [0, 0, 1, 1]])
assert abs(area(square) - 1) < 1e-12, "unit square, anticlockwise: +1"
assert abs(area(square[:, ::-1]) + 1) < 1e-12, "clockwise order gives -1"
tri = np.array([[0, 4, 0], [0, 0, 3]])
assert abs(area(tri) - 6) < 1e-12, "right triangle with legs 4 and 3"
rng = np.random.default_rng(5)
for _ in range(20):
    P = rng.normal(size=(2, 7))
    A = rng.normal(size=(2, 2))
    assert np.isclose(area(A @ P), np.linalg.det(A) * area(P)), "area(AP) = det(A) area(P)"
```

:::hint
`np.roll(x, -1)` shifts an array left by one place, so `x * np.roll(y, -1)` gives all the
products $x_i y_{i+1}$ at once, wrap-around included.
:::

:::solution
```python
import numpy as np

def area(P):
    x, y = np.asarray(P[0], dtype=float), np.asarray(P[1], dtype=float)
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
```
The test holds even for random, self-intersecting "polygons", because both sides are the same
polynomial identity: each term $x_i y_{i+1} - x_{i+1} y_i$ is the $2 \times 2$ determinant of the
corners $\mathbf{p}_i, \mathbf{p}_{i+1}$, and $\det[A\mathbf{p}_i\ A\mathbf{p}_{i+1}] = \det A \cdot \det[\mathbf{p}_i\ \mathbf{p}_{i+1}]$
by the product rule for determinants. So the shoelace formula is just "add up the signed areas of
triangles from the origin", and every one of those triangles is scaled by $\det A$.
:::
:::

:::exercise [hard] Kernels are subspaces; wide maps are never injective
Prove both statements for an $m \times n$ matrix $A$:

1. $\ker A$ is a subspace of $\mathbb{R}^n$.
2. If $n > m$, then $A$ is not injective. (You may use rank–nullity.)

Then give a concrete $2 \times 3$ example: a non-zero vector in its kernel, and two different
vectors with the same image.

:::hint
For part 1, run the three conditions of the subspace test from lesson 1, using linearity. For part
2, the rank is the dimension of a subspace of $\mathbb{R}^m$, so it is at most $m$.
:::

:::solution
**Part 1.** Use the subspace test.

1. $A\mathbf{0} = \mathbf{0}$, so $\mathbf{0} \in \ker A$.
2. If $A\mathbf{u} = \mathbf{0}$ and $A\mathbf{v} = \mathbf{0}$, then $A(\mathbf{u} + \mathbf{v}) = A\mathbf{u} + A\mathbf{v} = \mathbf{0}$.
3. If $A\mathbf{u} = \mathbf{0}$, then $A(c\mathbf{u}) = c\,A\mathbf{u} = \mathbf{0}$.

So $\ker A$ is a subspace. $\blacksquare$

**Part 2.** The image is a subspace of $\mathbb{R}^m$, so $\operatorname{rank} A \le m$. By
rank–nullity, $\dim\ker A = n - \operatorname{rank} A \ge n - m > 0$. So the kernel contains a
non-zero $\mathbf{z}$, and then $A\mathbf{z} = A\mathbf{0}$ with $\mathbf{z} \neq \mathbf{0}$: two
different inputs, one output. $\blacksquare$

**Example.** With $A = \begin{pmatrix} 1 & 2 & 3 \\ 2 & 4 & 6 \end{pmatrix}$, $\mathbf{z} = (-2, 1, 0)$
is in the kernel. Then $\mathbf{x} = (1, 1, 1)$ and $\mathbf{x} + \mathbf{z} = (-1, 2, 1)$ both map
to $(6, 12)$.

```python
import numpy as np
A = np.array([[1, 2, 3], [2, 4, 6]])
print(A @ [1, 1, 1], A @ [-1, 2, 1])     # both (6, 12)
```

The moral for computing: a map that compresses $n$ numbers into fewer than $n$ always loses
information. No clever decoder can recover the input from the output, because different inputs
give the same output.
:::
:::

:::exercise [hard] Translations with homogeneous coordinates
Translation $(x, y) \mapsto (x + t_x, y + t_y)$ is not linear in $\mathbb{R}^2$. Graphics software
fixes this with **homogeneous coordinates**: store the point $(x, y)$ as $(x, y, 1)$ in
$\mathbb{R}^3$. Then translation becomes the $3 \times 3$ matrix
$\begin{pmatrix} 1 & 0 & t_x \\ 0 & 1 & t_y \\ 0 & 0 & 1 \end{pmatrix}$, which is linear on $\mathbb{R}^3$.
Write `translate(tx, ty)`, `rotate(theta)` (a $3 \times 3$ matrix rotating about the origin) and
`rotate_about(px, py, theta)`, which rotates about the point $(p_x, p_y)$, built by composing the
other two.

```python starter
import numpy as np

def translate(tx, ty):
    pass

def rotate(theta):
    pass

def rotate_about(px, py, theta):
    pass
```

```python tests
import numpy as np
p = np.array([2.0, 3.0, 1.0])
assert np.allclose(translate(1, -1) @ p, [3, 2, 1])
assert np.allclose(rotate(np.pi / 2) @ [1, 0, 1], [0, 1, 1])
M = rotate_about(1, 1, np.pi / 2)
assert np.allclose(M @ [1, 1, 1], [1, 1, 1]), "the centre of rotation must not move"
assert np.allclose(M @ [2, 1, 1], [1, 2, 1]), "(2,1) is 1 to the right of (1,1); a quarter turn puts it 1 above"
assert np.allclose(M[2], [0, 0, 1]), "the last row must stay (0, 0, 1)"
```

:::hint
To rotate about $\mathbf{p}$: move $\mathbf{p}$ to the origin, rotate, move back. Remember that
the matrix acting first goes on the **right**.
:::

:::solution
```python
import numpy as np

def translate(tx, ty):
    return np.array([[1.0, 0, tx],
                     [0, 1.0, ty],
                     [0, 0, 1.0]])

def rotate(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0],
                     [s,  c, 0],
                     [0,  0, 1.0]])

def rotate_about(px, py, theta):
    return translate(px, py) @ rotate(theta) @ translate(-px, -py)
```
Reading right to left: `translate(-px, -py)` moves the centre to the origin, `rotate` turns about
the origin, and `translate(px, py)` moves everything back. The centre goes to the origin, stays
there, and returns, so it is fixed. The trick works because $(x, y, 1) \mapsto (x + t_x, y + t_y, 1)$
is linear in $\mathbb{R}^3$: the constant $t_x$ is multiplied by the third coordinate, which is
always 1. Every 3D game engine stores its transformations as $4 \times 4$ matrices for exactly this
reason, so that a whole chain of moves, turns and scalings is one matrix product.
:::
:::

:::summary
- A map is **linear** if it respects linear combinations; linear maps send $\mathbf{0}$ to $\mathbf{0}$, so translations are not linear.
- The **matrix** of a linear map has the images of the basis vectors as its columns. $A\mathbf{x}$ is a combination of the columns (column picture) or a list of row dot products (row picture).
- **Composition is multiplication**: $AB$ means "do $B$, then $A$". Inner sizes must match, the product is associative but usually **not commutative**, and it costs about $n^3$ operations.
- $\lvert\det A\rvert$ is the area (volume) scale factor and its sign is orientation; $\det(AB) = \det A \det B$, and $\det A = 0$ means some direction is flattened.
- The **kernel** is what maps to $\mathbf{0}$, the **image** is the span of the columns, and **rank + nullity = number of columns**.
- A square matrix is **invertible** iff $\det A \ne 0$ iff $\ker A = \{\mathbf{0}\}$ iff it has full rank. In NumPy, use `@`, check `.shape`, and remember that products reverse order under inverse and transpose.
:::
