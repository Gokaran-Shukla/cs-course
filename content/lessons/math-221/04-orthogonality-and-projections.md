---
title: "Orthogonality and projections"
minutes: 80
objectives:
  - "Test vectors and subspaces for orthogonality, and use the orthogonal complement"
  - "Project a vector onto a line or a subspace, and find the distance to it"
  - "Work with orthonormal bases and orthogonal matrices, and explain why computers love them"
  - "Run Gram–Schmidt by hand and in code, and use NumPy's QR decomposition"
---

A delivery drone is meant to fly along a straight corridor that leaves the depot in the
direction $(4, 3)$ (in hundreds of metres: four east, three north). Its GPS puts it at $(2, 6)$.
Where is the nearest point of the corridor, and how far off course is the drone? You could
minimise a distance formula with calculus, but there is a faster way that needs nothing but a dot
product, and it scales from this two-dimensional picture to fitting a model with a million data
points. The answer is a **projection**, and the key to it is the right angle. This lesson builds
everything that right angles give you: projections, orthonormal bases, orthogonal matrices and
the QR decomposition. They are the tools behind least squares (lesson 7), the SVD (lesson 6) and
almost every numerically careful algorithm in this module.

## Orthogonal vectors and orthogonal subspaces

Lesson 1 defined the dot product and showed that $\mathbf{u} \cdot \mathbf{v} = \lVert \mathbf{u}
\rVert \lVert \mathbf{v} \rVert \cos\theta$. Two vectors are **orthogonal** (perpendicular),
written $\mathbf{u} \perp \mathbf{v}$, when

$$
\mathbf{u} \cdot \mathbf{v} = 0.
$$

The zero vector is orthogonal to everything. In $\mathbb{R}^2$ and $\mathbb{R}^3$ this is the usual
right angle; in higher dimensions it is the *definition* of a right angle, and all the geometry
follows from it. The first consequence is **Pythagoras' theorem** in any dimension: if
$\mathbf{u} \perp \mathbf{v}$ then

$$
\lVert \mathbf{u} + \mathbf{v} \rVert^2 = (\mathbf{u} + \mathbf{v}) \cdot (\mathbf{u} + \mathbf{v})
= \lVert \mathbf{u} \rVert^2 + 2\,\mathbf{u} \cdot \mathbf{v} + \lVert \mathbf{v} \rVert^2
= \lVert \mathbf{u} \rVert^2 + \lVert \mathbf{v} \rVert^2 .
$$

A set of vectors is **orthogonal** if every pair in it is orthogonal, and **orthonormal** if, in
addition, every vector has length 1. Orthogonal non-zero vectors are automatically linearly
independent: if $c_1\mathbf{q}_1 + \dots + c_k\mathbf{q}_k = \mathbf{0}$, dot both sides with
$\mathbf{q}_i$; every term but one vanishes, leaving $c_i \lVert \mathbf{q}_i \rVert^2 = 0$, so
$c_i = 0$.

Orthogonality also applies to whole subspaces. Two subspaces $V$ and $W$ are orthogonal if every
vector of $V$ is orthogonal to every vector of $W$. The **orthogonal complement** of a subspace
$V$ of $\mathbb{R}^n$ is the set of *all* vectors orthogonal to $V$:

$$
V^\perp = \{\, \mathbf{w} \in \mathbb{R}^n : \mathbf{w} \cdot \mathbf{v} = 0 \text{ for every } \mathbf{v} \in V \,\}.
$$

The complement of a line through the origin in $\mathbb{R}^3$ is the plane perpendicular to it,
and the complement of that plane is the line again. In general $\dim V + \dim V^\perp = n$.

You have already met an orthogonal complement without its name. The equation $A\mathbf{x} =
\mathbf{0}$ says that $\mathbf{x}$ has dot product zero with **every row** of $A$. So the kernel of
$A$ is exactly the orthogonal complement of the **row space** (the span of the rows):

$$
\ker A = (\text{row space of } A)^\perp, \qquad \ker A^T = (\text{column space of } A)^\perp.
$$

The second statement is the first one applied to $A^T$, whose rows are the columns of $A$. These
four subspaces (row space, kernel, column space and the kernel of $A^T$) are Strang's **four
fundamental subspaces**, and they pair up at right angles. Rank–nullity from lesson 3 is the
dimension count $\dim(\text{row space}) + \dim \ker A = n$.

```python run
import numpy as np
from scipy.linalg import null_space

A = np.array([[1, 2, 0, 3],
              [0, 0, 1, 4],
              [1, 2, 1, 7]], dtype=float)
K = null_space(A)                 # columns: a basis of ker A
print("dim ker A =", K.shape[1], "  rank A =", np.linalg.matrix_rank(A))
print("rows of A dotted with the kernel basis (all ~0):")
print((A @ K).round(12))

u, v = np.array([3.0, 4, 0]), np.array([-4.0, 3, 5])
print("u . v =", u @ v)
print("|u+v|^2 =", np.linalg.norm(u + v)**2, " |u|^2 + |v|^2 =", u @ u + v @ v)
```

## Projection onto a line

Back to the drone. The corridor is the line of all multiples $t\mathbf{a}$ of $\mathbf{a} = (4,
3)$, and the drone is at $\mathbf{b} = (2, 6)$. The nearest point $\mathbf{p} = \hat t\,\mathbf{a}$
is the one where the **error** $\mathbf{e} = \mathbf{b} - \mathbf{p}$ meets the line at a right
angle. That single condition gives $\hat t$:

$$
\mathbf{a} \cdot (\mathbf{b} - \hat t\,\mathbf{a}) = 0
\quad\Longrightarrow\quad
\hat t = \frac{\mathbf{a} \cdot \mathbf{b}}{\mathbf{a} \cdot \mathbf{a}},
\qquad
\mathbf{p} = \frac{\mathbf{a} \cdot \mathbf{b}}{\mathbf{a} \cdot \mathbf{a}}\,\mathbf{a}.
$$

Why is the right-angle point the nearest? Any other point $t\mathbf{a}$ of the line differs from
$\mathbf{p}$ by a multiple of $\mathbf{a}$, which is orthogonal to $\mathbf{e}$. Pythagoras gives
$\lVert \mathbf{b} - t\mathbf{a} \rVert^2 = \lVert \mathbf{e} \rVert^2 + \lVert (\hat t - t)\mathbf{a}
\rVert^2 \ge \lVert \mathbf{e} \rVert^2$, with equality only at $t = \hat t$. This is the whole idea
of the lesson in one line, and it will be reused for planes, for subspaces of any dimension and,
in lesson 7, for fitting models to data.

The vector $\mathbf{p}$ is the **orthogonal projection** of $\mathbf{b}$ onto the line, and
$\lVert \mathbf{e} \rVert$ is the **distance** from $\mathbf{b}$ to the line. The projection is a
linear map of $\mathbf{b}$, so it has a matrix (lesson 2). Writing $\mathbf{a}\,(\mathbf{a} \cdot
\mathbf{b}) = (\mathbf{a}\mathbf{a}^T)\mathbf{b}$ gives the **projection matrix**

$$
P = \frac{\mathbf{a}\mathbf{a}^T}{\mathbf{a}^T\mathbf{a}},
$$

an $n \times n$ matrix of rank 1 (every column is a multiple of $\mathbf{a}$).

:::example The drone and the corridor
**Problem.** The corridor has direction $\mathbf{a} = (4, 3)$ and the drone is at $\mathbf{b} =
(2, 6)$. Find the nearest point of the corridor and the distance off course.

**Plan.** Compute $\hat t = \mathbf{a} \cdot \mathbf{b} / \mathbf{a} \cdot \mathbf{a}$, then
$\mathbf{p} = \hat t\,\mathbf{a}$ and $\mathbf{e} = \mathbf{b} - \mathbf{p}$.

**Solution.**

1. $\mathbf{a} \cdot \mathbf{b} = 4 \cdot 2 + 3 \cdot 6 = 26$ and $\mathbf{a} \cdot \mathbf{a} = 16 + 9 = 25$, so $\hat t = 26/25 = 1.04$.
2. $\mathbf{p} = 1.04\,(4, 3) = (4.16, 3.12)$: the nearest point is 416 m east and 312 m north of the depot.
3. $\mathbf{e} = (2, 6) - (4.16, 3.12) = (-2.16, 2.88)$, and $\lVert \mathbf{e} \rVert = \sqrt{2.16^2 + 2.88^2} = \sqrt{12.96} = 3.6$.

The drone is **360 m** off course.

**Check.** $\mathbf{e} \cdot \mathbf{a} = -8.64 + 8.64 = 0$, so the error really is perpendicular
to the corridor. Independently, the distance from a point to a line through the origin in the
plane is $\lvert a_1 b_2 - a_2 b_1 \rvert / \lVert \mathbf{a} \rVert = \lvert 24 - 6 \rvert / 5 =
3.6$. ✓
:::

```python run
import numpy as np

a = np.array([4.0, 3.0])
b = np.array([2.0, 6.0])
p = (a @ b) / (a @ a) * a
e = b - p
print("p =", p, " e =", e, " distance =", np.linalg.norm(e))
print("e . a =", e @ a)

P = np.outer(a, a) / (a @ a)       # the projection matrix a a^T / a^T a
print("P =\n", P)
print("P @ b =", P @ b)
print("P @ P == P:", np.allclose(P @ P, P), "  rank P =", np.linalg.matrix_rank(P))
```

The last line shows the defining property of every projection: $P^2 = P$. Projecting a second time
changes nothing, because $\mathbf{p}$ is already on the line.

## Orthonormal bases and orthogonal matrices

Lesson 1 showed how to find the coordinates of a vector in a basis: solve a linear system. With an
**orthonormal** basis $\mathbf{q}_1, \dots, \mathbf{q}_n$ that system disappears. If $\mathbf{v} =
c_1\mathbf{q}_1 + \dots + c_n\mathbf{q}_n$, dot both sides with $\mathbf{q}_i$: every term but one
is zero, and $\mathbf{q}_i \cdot \mathbf{q}_i = 1$, so

$$
c_i = \mathbf{q}_i \cdot \mathbf{v}.
$$

Each coordinate is one dot product. Put the basis vectors into the columns of a matrix $Q$. The
entries of $Q^TQ$ are the dot products $\mathbf{q}_i \cdot \mathbf{q}_j$, so "orthonormal columns"
is the matrix equation

$$
Q^TQ = I .
$$

A *square* matrix with orthonormal columns is called an **orthogonal matrix** (the name is
traditional; "orthonormal matrix" would be more accurate). For such a $Q$, $Q^TQ = I$ means
$Q^{-1} = Q^T$: inverting costs nothing, and the coordinates of $\mathbf{v}$ are simply
$Q^T\mathbf{v}$. Orthogonal matrices have three more properties that make them the favourite
matrices of numerical analysts:

1. **They preserve lengths and angles.** $\lVert Q\mathbf{x} \rVert^2 = \mathbf{x}^TQ^TQ\mathbf{x} =
   \lVert \mathbf{x} \rVert^2$, and similarly $(Q\mathbf{x}) \cdot (Q\mathbf{y}) = \mathbf{x} \cdot
   \mathbf{y}$. Geometrically they are rotations and reflections (lesson 2's gallery).
2. **Their determinant is $\pm 1$**, because $\det(Q^T)\det(Q) = \det(I) = 1$ and $\det Q^T = \det
   Q$. Rotations have $+1$, reflections $-1$.
3. **They never amplify errors.** A rounding error of size $\varepsilon$ in $\mathbf{x}$ is still of
   size $\varepsilon$ in $Q\mathbf{x}$. In the language of lesson 3, $\kappa(Q) = 1$, the best
   possible condition number. Algorithms built from orthogonal matrices are therefore stable.

A non-square $Q$ with orthonormal columns ($m \times n$ with $m > n$) still has $Q^TQ = I_n$, and
still preserves lengths, but $QQ^T$ is **not** the identity. It is something just as useful, as
the next section shows.

```python run
import numpy as np

theta = 0.6
Q = np.array([[np.cos(theta), -np.sin(theta)],
              [np.sin(theta),  np.cos(theta)]])          # a rotation
print("Q^T Q =\n", (Q.T @ Q).round(12))
x = np.array([3.0, -1.0])
print("|x| =", np.linalg.norm(x), " |Qx| =", np.linalg.norm(Q @ x))
print("det Q =", np.linalg.det(Q).round(12), "  cond(Q) =", np.linalg.cond(Q))

# coordinates in an orthonormal basis: one dot product each, no system to solve
q1 = np.array([1.0, 1, 0]) / np.sqrt(2)
q2 = np.array([1.0, -1, 2]) / np.sqrt(6)
q3 = np.array([-1.0, 1, 1]) / np.sqrt(3)
Qb = np.column_stack([q1, q2, q3])
v = np.array([2.0, 0, 5])
c = Qb.T @ v
print("coordinates c =", c.round(6))
print("rebuilt v =", (Qb @ c).round(12))
```

## Projection onto a subspace

Now project onto a subspace of any dimension. Let the subspace be the column space of an $m
\times n$ matrix $A$ with independent columns $\mathbf{a}_1, \dots, \mathbf{a}_n$. The projection
$\mathbf{p}$ of $\mathbf{b}$ lies in the column space, so $\mathbf{p} = A\hat{\mathbf{x}}$ for some
coefficients $\hat{\mathbf{x}}$, and the error $\mathbf{e} = \mathbf{b} - A\hat{\mathbf{x}}$ must
be orthogonal to the whole subspace, which means orthogonal to every column:
$\mathbf{a}_i \cdot (\mathbf{b} - A\hat{\mathbf{x}}) = 0$ for each $i$. Stacked as rows, that is
$A^T(\mathbf{b} - A\hat{\mathbf{x}}) = \mathbf{0}$, or

$$
A^TA\,\hat{\mathbf{x}} = A^T\mathbf{b}.
$$

These are the **normal equations** ("normal" being an old word for perpendicular). The $n \times
n$ matrix $A^TA$ is invertible exactly when the columns of $A$ are independent: if
$A^TA\mathbf{x} = \mathbf{0}$ then $\mathbf{x}^TA^TA\mathbf{x} = \lVert A\mathbf{x} \rVert^2 = 0$, so
$A\mathbf{x} = \mathbf{0}$, so $\mathbf{x} = \mathbf{0}$. Then

$$
\hat{\mathbf{x}} = (A^TA)^{-1}A^T\mathbf{b}, \qquad
\mathbf{p} = A\hat{\mathbf{x}}, \qquad
P = A(A^TA)^{-1}A^T.
$$

For a single column $\mathbf{a}$, $A^TA$ is the number $\mathbf{a}^T\mathbf{a}$ and these formulas
become the ones for a line. The same Pythagoras argument shows $\mathbf{p}$ is the nearest point of
the subspace to $\mathbf{b}$. Every projection matrix is **idempotent** ($P^2 = P$) and
**symmetric** ($P^T = P$); conversely, any matrix with both properties is an orthogonal projection
onto its column space. And $I - P$ is the projection onto the orthogonal complement: it turns
$\mathbf{b}$ into the error $\mathbf{e}$.

:::example Projecting onto a plane
**Problem.** Project $\mathbf{b} = (1, 2, 3)$ onto the plane spanned by $\mathbf{a}_1 = (1, 0, 1)$
and $\mathbf{a}_2 = (1, 1, 0)$, and find the distance from $\mathbf{b}$ to the plane.

**Plan.** Put the spanning vectors into the columns of $A$, solve the normal equations for
$\hat{\mathbf{x}}$, then $\mathbf{p} = A\hat{\mathbf{x}}$.

**Solution.**

1. $A = \begin{pmatrix} 1 & 1 \\ 0 & 1 \\ 1 & 0 \end{pmatrix}$, so $A^TA = \begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix}$ and $A^T\mathbf{b} = \begin{pmatrix} 1 + 3 \\ 1 + 2 \end{pmatrix} = \begin{pmatrix} 4 \\ 3 \end{pmatrix}$.
2. Solve $2x_1 + x_2 = 4$, $x_1 + 2x_2 = 3$: subtracting twice the second from the first gives $-3x_2 = -2$, so $x_2 = 2/3$ and $x_1 = 3 - 4/3 = 5/3$.
3. $\mathbf{p} = \tfrac53 (1, 0, 1) + \tfrac23 (1, 1, 0) = (\tfrac73, \tfrac23, \tfrac53)$.
4. $\mathbf{e} = \mathbf{b} - \mathbf{p} = (-\tfrac43, \tfrac43, \tfrac43)$, with length $\tfrac43\sqrt3 \approx 2.309$.

**Check.** $\mathbf{e} \cdot \mathbf{a}_1 = -\tfrac43 + \tfrac43 = 0$ and $\mathbf{e} \cdot
\mathbf{a}_2 = -\tfrac43 + \tfrac43 = 0$. ✓ Another check: the plane's normal direction is the cross
product $\mathbf{a}_1 \times \mathbf{a}_2 = (-1, 1, 1)$, and $\mathbf{e}$ is indeed a multiple of
it, as it must be in $\mathbb{R}^3$.
:::

```python run
import numpy as np

A = np.array([[1.0, 1], [0, 1], [1, 0]])
b = np.array([1.0, 2, 3])
x_hat = np.linalg.solve(A.T @ A, A.T @ b)       # the normal equations
p = A @ x_hat
e = b - p
print("x_hat =", x_hat, "\np =", p, "\ne =", e, " distance =", np.linalg.norm(e))
print("A^T e =", (A.T @ e).round(12), "(error is orthogonal to both columns)")

P = A @ np.linalg.solve(A.T @ A, A.T)           # A (A^T A)^{-1} A^T without inv
print("3P =\n", (3 * P).round(10))
print("P symmetric:", np.allclose(P, P.T), "  P^2 = P:", np.allclose(P @ P, P))
print("(I - P) b =", ((np.eye(3) - P) @ b).round(10), "= e")
```

With an **orthonormal** basis of the subspace in the columns of $Q$, everything simplifies:
$Q^TQ = I$, so the normal equations become $\hat{\mathbf{x}} = Q^T\mathbf{b}$ and

$$
P = QQ^T, \qquad \mathbf{p} = QQ^T\mathbf{b} = (\mathbf{q}_1 \cdot \mathbf{b})\,\mathbf{q}_1 + \dots + (\mathbf{q}_n \cdot \mathbf{b})\,\mathbf{q}_n .
$$

The projection is a sum of projections onto the separate lines, *because* the lines are
perpendicular. With a non-orthogonal basis this shortcut gives the wrong answer (see the common
mistakes). So the question becomes: how do we get an orthonormal basis?

## Gram–Schmidt and the QR decomposition

The **Gram–Schmidt process** turns independent vectors $\mathbf{a}_1, \dots, \mathbf{a}_n$ into
orthonormal vectors $\mathbf{q}_1, \dots, \mathbf{q}_n$ with the same span, one at a time. The idea
is the projection you already know: from each new vector, subtract its projections onto the
$\mathbf{q}$'s found so far, leaving only the part that points in a genuinely new direction, then
scale that part to length 1:

$$
\mathbf{v}_j = \mathbf{a}_j - \sum_{i < j} (\mathbf{q}_i \cdot \mathbf{a}_j)\,\mathbf{q}_i,
\qquad
\mathbf{q}_j = \frac{\mathbf{v}_j}{\lVert \mathbf{v}_j \rVert}.
$$

If $\mathbf{v}_j = \mathbf{0}$, then $\mathbf{a}_j$ was already in the span of the earlier vectors:
Gram–Schmidt doubles as a test for independence.

:::example Gram–Schmidt by hand
**Problem.** Make an orthonormal basis from $\mathbf{a}_1 = (1, 1, 0)$, $\mathbf{a}_2 = (1, 0, 1)$
and $\mathbf{a}_3 = (0, 1, 1)$.

**Plan.** Normalise $\mathbf{a}_1$; remove from $\mathbf{a}_2$ its component along
$\mathbf{q}_1$ and normalise; remove from $\mathbf{a}_3$ its components along $\mathbf{q}_1$ and
$\mathbf{q}_2$ and normalise.

**Solution.**

1. $\lVert \mathbf{a}_1 \rVert = \sqrt2$, so $\mathbf{q}_1 = \tfrac{1}{\sqrt2}(1, 1, 0)$.
2. $\mathbf{q}_1 \cdot \mathbf{a}_2 = \tfrac{1}{\sqrt2}$, so $\mathbf{v}_2 = (1, 0, 1) - \tfrac12(1, 1, 0) = (\tfrac12, -\tfrac12, 1)$. Its length is $\sqrt{3/2}$, and $\mathbf{q}_2 = \tfrac{1}{\sqrt6}(1, -1, 2)$.
3. $\mathbf{q}_1 \cdot \mathbf{a}_3 = \tfrac{1}{\sqrt2}$ and $\mathbf{q}_2 \cdot \mathbf{a}_3 = \tfrac{1}{\sqrt6}$, so $\mathbf{v}_3 = (0, 1, 1) - \tfrac12(1, 1, 0) - \tfrac16(1, -1, 2) = (-\tfrac23, \tfrac23, \tfrac23)$, and $\mathbf{q}_3 = \tfrac{1}{\sqrt3}(-1, 1, 1)$.

**Check.** $\mathbf{q}_1 \cdot \mathbf{q}_2 \propto 1 - 1 + 0 = 0$, $\mathbf{q}_1 \cdot \mathbf{q}_3
\propto -1 + 1 + 0 = 0$, $\mathbf{q}_2 \cdot \mathbf{q}_3 \propto -1 - 1 + 2 = 0$, and each has
length 1 by construction. ✓ (These are the vectors used in the code of the previous section.)
:::

Gram–Schmidt records itself as a factorisation, just as elimination recorded itself as $A = LU$.
Rearranging the formula, $\mathbf{a}_j = \lVert \mathbf{v}_j \rVert\,\mathbf{q}_j + \sum_{i<j}
(\mathbf{q}_i \cdot \mathbf{a}_j)\,\mathbf{q}_i$: each $\mathbf{a}_j$ is a combination of
$\mathbf{q}_1, \dots, \mathbf{q}_j$ only. In matrix form,

$$
A = QR, \qquad r_{ij} = \mathbf{q}_i \cdot \mathbf{a}_j \ (i < j), \quad r_{jj} = \lVert \mathbf{v}_j \rVert, \quad r_{ij} = 0 \ (i > j),
$$

with $Q$ ($m \times n$) having orthonormal columns and $R$ ($n \times n$) upper triangular. This
is the **QR decomposition**. For the worked example, $R$ has diagonal $\sqrt2$, $\sqrt{3/2}$ and
$2/\sqrt3$.

On a computer, the formula above (**classical** Gram–Schmidt) has a flaw: rounding errors make
the $\mathbf{q}$'s gradually lose their orthogonality when the columns of $A$ are nearly dependent.
A small reordering, **modified** Gram–Schmidt, subtracts each projection from the *updated*
vector instead of from the original $\mathbf{a}_j$. It is the same in exact arithmetic but much
better in floating point. Library routines such as `np.linalg.qr` use a third method,
**Householder reflections** (exercise 6), which keeps orthogonality to full precision whatever the
matrix. Here is the comparison on Hilbert matrices, the badly conditioned family from lesson 3; the
number printed is $\lVert Q^TQ - I \rVert$, which should be 0:

```python run
import numpy as np
from scipy.linalg import hilbert

def classical_gs(A):
    A = np.array(A, dtype=float); m, n = A.shape
    Q = np.zeros((m, n))
    for j in range(n):
        v = A[:, j] - Q[:, :j] @ (Q[:, :j].T @ A[:, j])    # all projections of the ORIGINAL a_j
        Q[:, j] = v / np.linalg.norm(v)
    return Q

def modified_gs(A):
    A = np.array(A, dtype=float); m, n = A.shape
    Q = np.zeros((m, n))
    for j in range(n):
        v = A[:, j].copy()
        for i in range(j):
            v -= (Q[:, i] @ v) * Q[:, i]                    # project the UPDATED v each time
        Q[:, j] = v / np.linalg.norm(v)
    return Q

for n in [4, 8, 12]:
    H = hilbert(n)
    for name, Q in [("classical", classical_gs(H)), ("modified", modified_gs(H)),
                    ("np.linalg.qr", np.linalg.qr(H)[0])]:
        print(f"n = {n:2}  {name:13} |Q^T Q - I| = {np.linalg.norm(Q.T @ Q - np.eye(n)):.1e}")
```

For $n = 8$, classical Gram–Schmidt has lost orthogonality completely (an error of order 1),
modified Gram–Schmidt keeps about 6 or 7 digits, and Householder QR keeps all 16. The exact digits
depend on your machine, but the ranking never changes. Trefethen and Bau's *Numerical Linear
Algebra* (lectures 7 to 10) has the full story.

Why care? Because QR is the safe way to project, and so the safe way to do least squares: with
$A = QR$, the projection is $QQ^T\mathbf{b}$ and the normal equations $A^TA\hat{\mathbf{x}} =
A^T\mathbf{b}$ become $R^TQ^TQR\hat{\mathbf{x}} = R^TQ^T\mathbf{b}$, that is, the triangular system
$R\hat{\mathbf{x}} = Q^T\mathbf{b}$. Lesson 7 shows how much accuracy this saves compared with
forming $A^TA$.

```python run
import numpy as np

A = np.array([[1.0, 1], [0, 1], [1, 0]])
b = np.array([1.0, 2, 3])
Q, R = np.linalg.qr(A)              # "reduced" QR: Q is 3x2, R is 2x2
print("Q =\n", Q.round(4), "\nR =\n", R.round(4))
print("Q^T Q = I:", np.allclose(Q.T @ Q, np.eye(2)), "  Q R = A:", np.allclose(Q @ R, A))
print("Q Q^T b =", (Q @ Q.T @ b).round(6), " (the projection from before)")
x_hat = np.linalg.solve(R, Q.T @ b)   # R is triangular; scipy.linalg.solve_triangular is faster
print("x_hat from R x = Q^T b:", x_hat.round(6))
```

NumPy may return some columns of $Q$ (and rows of $R$) with the opposite sign from your hand
calculation. Both are correct: $-\mathbf{q}_j$ is as good a unit vector as $\mathbf{q}_j$, and the
sign flips cancel in $QR$.

:::warning Common mistakes
1. **Using $QQ^T = I$ for a tall $Q$.** Only $Q^TQ = I$ holds when $Q$ is $m \times n$ with $m > n$.
   $QQ^T$ is the projection onto the column space, an $m \times m$ matrix of rank $n$.
2. **Adding projections onto non-orthogonal vectors.** $\mathbf{p} = \sum (\mathbf{q}_i \cdot
   \mathbf{b})\mathbf{q}_i$ needs an orthonormal basis. For the plane example with the original
   $\mathbf{a}_1, \mathbf{a}_2$, adding the two line projections gives $(3.5, 1.5, 2)$, not the
   correct $(\tfrac73, \tfrac23, \tfrac53)$. Orthogonalise first, or use the normal equations.
3. **Forgetting to divide by $\mathbf{a} \cdot \mathbf{a}$.** $(\mathbf{a} \cdot \mathbf{b})\,\mathbf{a}$
   is the projection only if $\lVert \mathbf{a} \rVert = 1$.
4. **"Orthogonal" versus "orthonormal".** An orthogonal *set* may have vectors of any length; an
   orthogonal *matrix* has orthonormal columns. Check both $Q^TQ = I$ (not merely a diagonal
   $Q^TQ$).
5. **Classical Gram–Schmidt on real data.** It is fine for teaching and small, well-conditioned
   examples. For anything else use `np.linalg.qr`, or at least the modified version.
6. **Testing orthogonality with `== 0`.** Floating-point dot products of perpendicular vectors are
   tiny, not zero. Compare with a tolerance (`np.isclose`, or `abs(u @ v) < 1e-10 * norms`).
:::

:::quiz Quick check
- q: "What is the projection of $\\mathbf{b} = (3, 1)$ onto the line through $\\mathbf{a} = (1, 1)$?"
  options: ["$(2, 2)$", "$(4, 4)$", "$(1, -1)$", "$(3, 0)$"]
  answer: A
  solution: |
    1. $\mathbf{a} \cdot \mathbf{b} = 3 + 1 = 4$ and $\mathbf{a} \cdot \mathbf{a} = 2$, so $\hat t = 2$.
    2. $\mathbf{p} = 2(1, 1) = (2, 2)$. Check: $\mathbf{e} = (1, -1)$, and $\mathbf{e} \cdot \mathbf{a} = 0$.
    3. B forgets to divide by $\mathbf{a} \cdot \mathbf{a}$. C is the error $\mathbf{e}$, not the projection. D projects onto the $x$-axis instead.
- q: "Which properties does every orthogonal projection matrix $P$ have? Select all that apply."
  type: multi
  options: ["$P^2 = P$", "$P^T = P$", "$P$ is invertible", "$I - P$ is also a projection matrix"]
  answer: [A, B, D]
  solution: |
    1. A: projecting twice changes nothing, so $P^2 = P$.
    2. B: $P = A(A^TA)^{-1}A^T$ equals its own transpose, because $A^TA$ is symmetric.
    3. C is false unless $P = I$: a projection onto a smaller subspace sends the complement to $\mathbf{0}$, so it has a non-trivial kernel.
    4. D: $I - P$ is symmetric and $(I - P)^2 = I - 2P + P^2 = I - P$; it projects onto the orthogonal complement.
- q: "$Q$ is a $5 \\times 3$ matrix with orthonormal columns. Which statement is true?"
  options: ["$Q^TQ = I_3$ and $QQ^T = I_5$", "$Q^TQ = I_3$ but $QQ^T \\ne I_5$", "$QQ^T = I_5$ but $Q^TQ \\ne I_3$", "Neither product is an identity"]
  answer: B
  solution: |
    1. The entries of $Q^TQ$ are the dot products of the columns, which are orthonormal: $Q^TQ = I_3$.
    2. $QQ^T$ is $5 \times 5$ but has rank at most 3, so it cannot be $I_5$. It is the projection onto the column space of $Q$.
    3. So **B**. A would need $Q$ to be square; C has the roles reversed.
- q: "Why do numerical libraries compute least-squares solutions and projections through QR (or the SVD) rather than by forming $A^TA$?"
  options: ["$A^TA$ is not symmetric", "Orthogonal matrices do not magnify rounding errors, while forming $A^TA$ squares the condition number", "QR needs fewer flops than a single matrix product", "$A^TA$ is never invertible"]
  answer: B
  solution: |
    1. Orthogonal matrices have condition number 1 and preserve lengths, so algorithms built from them are stable.
    2. Forming $A^TA$ squares the condition number (lesson 7 shows this), so digits are lost before solving even starts.
    3. A is false ($A^TA$ is always symmetric); C is false (QR costs more flops); D is false ($A^TA$ is invertible whenever the columns are independent).
:::

## Exercises

:::exercise [easy] Is it orthonormal?
Write `is_orthonormal(Q, tol=1e-10)` that returns `True` exactly when the columns of the
(possibly non-square) matrix `Q` are orthonormal, by comparing $Q^TQ$ with the identity.

```python starter
import numpy as np

def is_orthonormal(Q, tol=1e-10):
    pass
```

```python tests
import numpy as np
t = 0.3
R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
assert is_orthonormal(R), "a rotation matrix is orthogonal"
assert is_orthonormal(np.eye(4)[:, :2]), "two columns of the identity are orthonormal"
assert not is_orthonormal([[2.0, 0], [0, 1]]), "orthogonal columns but not unit length"
assert not is_orthonormal([[1.0, 1], [0, 1]]), "unit first column, but columns not perpendicular"
Q = np.column_stack([[1, 1, 0], [1, -1, 2]]) / np.array([np.sqrt(2), np.sqrt(6)])
assert is_orthonormal(Q)
assert is_orthonormal([[1.0], [0.0], [0.0]])
```

:::solution
```python
import numpy as np

def is_orthonormal(Q, tol=1e-10):
    Q = np.asarray(Q, dtype=float)
    n = Q.shape[1]
    return bool(np.abs(Q.T @ Q - np.eye(n)).max() < tol)
```
Entry $(i, j)$ of $Q^TQ$ is $\mathbf{q}_i \cdot \mathbf{q}_j$, so one matrix comparison checks all
pairs at once: off-diagonal zeros mean orthogonal, diagonal ones mean unit length. We compare
with the $n \times n$ identity (the number of **columns**), not $m \times m$, because $QQ^T$ is not
the identity for a tall $Q$. The tolerance absorbs rounding: $\cos^2 t + \sin^2 t$ is rarely exactly
1 in floating point.
:::
:::

:::exercise [easy] Projection onto a line
Write `project_onto_line(b, a)` returning a pair `(p, d)`: the projection of `b` onto the line
through the origin in direction `a`, and the distance from `b` to that line.

```python starter
import numpy as np

def project_onto_line(b, a):
    pass
```

```python tests
import numpy as np
p, d = project_onto_line([2, 6], [4, 3])
assert np.allclose(p, [4.16, 3.12]) and abs(d - 3.6) < 1e-12, "the drone example"
p, d = project_onto_line([3, 1], [1, 1])
assert np.allclose(p, [2, 2]) and abs(d - np.sqrt(2)) < 1e-12
p, d = project_onto_line([1, 2, 3], [2, 4, 6])
assert np.allclose(p, [1, 2, 3]) and abs(d) < 1e-12, "b already on the line"
p, d = project_onto_line([0, 0, 5], [1, 0, 0])
assert np.allclose(p, [0, 0, 0]) and abs(d - 5) < 1e-12, "b perpendicular to the line"
```

:::solution
```python
import numpy as np

def project_onto_line(b, a):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    p = (a @ b) / (a @ a) * a
    return p, float(np.linalg.norm(b - p))
```
The coefficient $\hat t = \mathbf{a} \cdot \mathbf{b} / \mathbf{a} \cdot \mathbf{a}$ comes from
requiring the error to be perpendicular to $\mathbf{a}$. Dividing by $\mathbf{a} \cdot \mathbf{a}$
makes the answer independent of the length of $\mathbf{a}$: the direction $(2, 4, 6)$ gives the same
line, and so the same projection, as $(1, 2, 3)$. The two edge cases are good sanity tests: a
vector on the line is its own projection, and a perpendicular vector projects to $\mathbf{0}$.
:::
:::

:::exercise [medium] The projection matrix
Write `projection_matrix(A)` returning the matrix $P = A(A^TA)^{-1}A^T$ that projects onto the
column space of `A` (assume the columns are independent). Do **not** call `np.linalg.inv`; solve a
system instead.

```python starter
import numpy as np

def projection_matrix(A):
    pass
```

```python tests
import numpy as np
P = projection_matrix([[1, 1], [0, 1], [1, 0]])
assert np.allclose(3 * P, [[2, 1, 1], [1, 2, -1], [1, -1, 2]]), "the plane example"
assert np.allclose(P @ [1, 2, 3], [7/3, 2/3, 5/3])
rng = np.random.default_rng(1)
A = rng.normal(size=(7, 3))
P = projection_matrix(A)
assert P.shape == (7, 7)
assert np.allclose(P, P.T), "P must be symmetric"
assert np.allclose(P @ P, P), "P must be idempotent"
assert np.allclose(P @ A, A), "vectors already in the column space must not move"
assert np.linalg.matrix_rank(P) == 3
assert np.allclose(projection_matrix([[4], [3]]), np.outer([4, 3], [4, 3]) / 25), "a line"
```

:::hint
$(A^TA)^{-1}A^T$ is the solution $X$ of the matrix equation $(A^TA)X = A^T$, and
`np.linalg.solve` accepts a matrix as its right-hand side.
:::

:::solution
```python
import numpy as np

def projection_matrix(A):
    A = np.asarray(A, dtype=float)
    return A @ np.linalg.solve(A.T @ A, A.T)
```
`np.linalg.solve(A.T @ A, A.T)` solves $(A^TA)X = A^T$ for all $m$ columns of $A^T$ at once, using
one LU factorisation; that gives $X = (A^TA)^{-1}A^T$ without ever forming an inverse (lesson 3).
Multiplying by $A$ on the left finishes $P$. The tests check the characteristic properties:
symmetry, $P^2 = P$, and $PA = A$ (each column of $A$ is already in the subspace). An even more
accurate way is `Q, _ = np.linalg.qr(A)` followed by `Q @ Q.T`.
:::
:::

:::exercise [medium] Modified Gram–Schmidt
Write `gram_schmidt(A)` that returns a matrix `Q` whose columns are the orthonormal vectors that
the **modified** Gram–Schmidt process makes from the columns of `A` (assume they are independent).
Keep the signs the process produces (do not flip any column).

```python starter
import numpy as np

def gram_schmidt(A):
    pass
```

```python tests
import numpy as np
Q = gram_schmidt(np.array([[1, 1, 0], [1, 0, 1], [0, 1, 1]]).T)
expected = np.column_stack([np.array([1, 1, 0]) / np.sqrt(2),
                            np.array([1, -1, 2]) / np.sqrt(6),
                            np.array([-1, 1, 1]) / np.sqrt(3)])
assert np.allclose(Q, expected), "the worked example"
rng = np.random.default_rng(5)
A = rng.normal(size=(8, 4))
Q = gram_schmidt(A)
assert Q.shape == (8, 4)
assert np.allclose(Q.T @ Q, np.eye(4)), "columns must be orthonormal"
assert np.allclose(Q @ (Q.T @ A), A), "Q must span the same space as A"
assert np.allclose(np.triu(Q.T @ A), Q.T @ A), "Q^T A should be upper triangular (it is R)"
```

:::hint
For column $j$, start with `v = A[:, j].copy()` and, for each earlier `i`, subtract
`(Q[:, i] @ v) * Q[:, i]`. Note that the dot product uses the **current** `v`, not the original
column: that is what makes it "modified". Then divide `v` by its norm.
:::

:::solution
```python
import numpy as np

def gram_schmidt(A):
    A = np.asarray(A, dtype=float)
    m, n = A.shape
    Q = np.zeros((m, n))
    for j in range(n):
        v = A[:, j].copy()
        for i in range(j):
            v -= (Q[:, i] @ v) * Q[:, i]
        Q[:, j] = v / np.linalg.norm(v)
    return Q
```
After the inner loop, `v` has had its component along every earlier $\mathbf{q}_i$ removed, so it
is orthogonal to all of them; dividing by its length makes it a unit vector. In exact arithmetic
$\mathbf{q}_i \cdot \mathbf{v}$ (updated) equals $\mathbf{q}_i \cdot \mathbf{a}_j$ (original),
because the parts already removed are orthogonal to $\mathbf{q}_i$; in floating point the updated
version also removes the errors made in the earlier subtractions, which is why it loses
orthogonality far more slowly. The last test checks that $R = Q^TA$ is upper triangular: column
$j$ of $A$ only involves $\mathbf{q}_1, \dots, \mathbf{q}_j$.
:::
:::

:::exercise [hard] A basis for the orthogonal complement
Write `complement_basis(A)` that returns a matrix `N` whose columns are an **orthonormal** basis of
the orthogonal complement of the column space of the $m \times n$ matrix `A` (assume the columns of
`A` are independent, so `N` has $m - n$ columns). Also write `distance_to_subspace(b, A)`, the
distance from `b` to the column space, using `N`.

```python starter
import numpy as np

def complement_basis(A):
    pass

def distance_to_subspace(b, A):
    pass
```

```python tests
import numpy as np
A = np.array([[1.0, 1], [0, 1], [1, 0]])
N = complement_basis(A)
assert N.shape == (3, 1), "a plane in R^3 has a line as complement"
assert np.allclose(np.abs(N[:, 0]), np.ones(3) / np.sqrt(3)), "the normal (-1, 1, 1)/sqrt(3), up to sign"
assert abs(distance_to_subspace([1, 2, 3], A) - 4 / np.sqrt(3)) < 1e-12, "the worked example"
rng = np.random.default_rng(3)
A = rng.normal(size=(9, 4))
N = complement_basis(A)
assert N.shape == (9, 5)
assert np.allclose(N.T @ N, np.eye(5)), "orthonormal columns"
assert np.allclose(A.T @ N, 0), "every column of N is orthogonal to every column of A"
b = rng.normal(size=9)
p = A @ np.linalg.solve(A.T @ A, A.T @ b)
assert abs(distance_to_subspace(b, A) - np.linalg.norm(b - p)) < 1e-10
```

:::hint
`np.linalg.qr(A, mode="complete")` returns a square $m \times m$ orthogonal $Q$. Its first $n$
columns span the column space of $A$; what do the remaining $m - n$ columns span? For the distance,
the error $\mathbf{e} = \mathbf{b} - \mathbf{p}$ lies in the complement, so its length is the length
of its coordinates in an orthonormal basis of the complement.
:::

:::solution
```python
import numpy as np

def complement_basis(A):
    A = np.asarray(A, dtype=float)
    n = A.shape[1]
    Q, _ = np.linalg.qr(A, mode="complete")
    return Q[:, n:]

def distance_to_subspace(b, A):
    N = complement_basis(A)
    return float(np.linalg.norm(N.T @ np.asarray(b, dtype=float)))
```
The complete $Q$ is an orthogonal $m \times m$ matrix, so its columns are an orthonormal basis of
$\mathbb{R}^m$. Since $A = QR$ with the last $m - n$ rows of $R$ equal to zero, the first $n$ columns
span the column space of $A$ (its independence guarantees all of it), and the remaining columns are
orthogonal to those, so they lie in the complement; there are $m - n$ of them, which is the
complement's dimension, so they are a basis of it. For the distance, split $\mathbf{b} = \mathbf{p} +
\mathbf{e}$; $N^T\mathbf{p} = \mathbf{0}$, so $N^T\mathbf{b} = N^T\mathbf{e}$, the coordinates of
$\mathbf{e}$ in the orthonormal basis $N$, and orthonormal coordinates preserve length. This is
also the general way to compute $\ker A^T$, the fourth fundamental subspace.
:::
:::

:::exercise [hard] Householder reflections
A **Householder reflection** is $H = I - 2\,\dfrac{\mathbf{u}\mathbf{u}^T}{\mathbf{u}^T\mathbf{u}}$:
the mirror image in the hyperplane perpendicular to $\mathbf{u}$. Write `householder(x)` returning
the $n \times n$ matrix $H$ that reflects the vector `x` onto $(\lVert \mathbf{x} \rVert, 0, \dots,
0)$. If `x` is already of that form, return the identity. Explain why $H$ is symmetric and
orthogonal.

```python starter
import numpy as np

def householder(x):
    pass
```

```python tests
import numpy as np
H = householder([3, 4])
assert np.allclose(H @ [3, 4], [5, 0]), "reflect (3, 4) onto (5, 0)"
rng = np.random.default_rng(7)
x = rng.normal(size=6)
H = householder(x)
assert np.allclose(H @ x, [np.linalg.norm(x), 0, 0, 0, 0, 0])
assert np.allclose(H, H.T), "H is symmetric"
assert np.allclose(H @ H.T, np.eye(6)), "H is orthogonal"
assert np.allclose(H @ H, np.eye(6)), "reflecting twice is the identity"
assert abs(np.linalg.det(H) + 1) < 1e-10, "a reflection has determinant -1"
assert np.allclose(householder([2, 0, 0]), np.eye(3)), "already on the axis"
```

:::hint
The mirror that swaps $\mathbf{x}$ and $\mathbf{y} = \lVert \mathbf{x} \rVert \mathbf{e}_1$ (two
vectors of equal length) is perpendicular to $\mathbf{u} = \mathbf{x} - \mathbf{y}$. If
$\mathbf{u}$ is (almost) zero, there is nothing to reflect.
:::

:::solution
```python
import numpy as np

def householder(x):
    x = np.asarray(x, dtype=float)
    n = len(x)
    y = np.zeros(n)
    y[0] = np.linalg.norm(x)
    u = x - y
    if np.linalg.norm(u) < 1e-14 * max(y[0], 1e-300):
        return np.eye(n)
    return np.eye(n) - 2 * np.outer(u, u) / (u @ u)
```
Because $\mathbf{x}$ and $\mathbf{y}$ have the same length, $\mathbf{u} = \mathbf{x} - \mathbf{y}$
is perpendicular to $\mathbf{x} + \mathbf{y}$ (expand $(\mathbf{x} - \mathbf{y}) \cdot (\mathbf{x} +
\mathbf{y}) = \lVert \mathbf{x} \rVert^2 - \lVert \mathbf{y} \rVert^2 = 0$). The reflection keeps the
component of a vector perpendicular to $\mathbf{u}$ and negates the component along $\mathbf{u}$.
Writing $\mathbf{x} = \tfrac12(\mathbf{x} + \mathbf{y}) + \tfrac12(\mathbf{x} - \mathbf{y})$, the
first half is kept and the second negated, giving $\tfrac12(\mathbf{x} + \mathbf{y}) - \tfrac12
(\mathbf{x} - \mathbf{y}) = \mathbf{y}$. $H$ is symmetric because $\mathbf{u}\mathbf{u}^T$ is, and
$H^2 = I - 4P + 4P^2 = I$ where $P = \mathbf{u}\mathbf{u}^T/\mathbf{u}^T\mathbf{u}$ is a projection;
so $H^TH = H^2 = I$ and $H$ is orthogonal. Householder QR applies one such reflection per column to
create the zeros below the diagonal, and because every step is orthogonal, no error is amplified.
(Production code chooses $\mathbf{y} = -\operatorname{sign}(x_1)\lVert \mathbf{x} \rVert
\mathbf{e}_1$ instead, to avoid subtracting two nearly equal numbers when $\mathbf{x}$ is already
close to the axis.)
:::
:::

:::summary
- $\mathbf{u} \perp \mathbf{v}$ means $\mathbf{u} \cdot \mathbf{v} = 0$; Pythagoras holds in every dimension, and orthogonal non-zero vectors are independent.
- The **orthogonal complement** $V^\perp$ has dimension $n - \dim V$; $\ker A$ is the complement of the row space and $\ker A^T$ of the column space (the four fundamental subspaces).
- The **projection** of $\mathbf{b}$ onto a line is $\frac{\mathbf{a} \cdot \mathbf{b}}{\mathbf{a} \cdot \mathbf{a}}\mathbf{a}$; onto the column space of $A$ it is $A\hat{\mathbf{x}}$ with $A^TA\hat{\mathbf{x}} = A^T\mathbf{b}$ (the **normal equations**). It is the nearest point, and the error is perpendicular to the subspace.
- Projection matrices satisfy $P^2 = P$ and $P^T = P$; $I - P$ projects onto the complement.
- An **orthonormal** basis makes coordinates dot products; **orthogonal matrices** ($Q^TQ = I$) preserve lengths, have $\det = \pm 1$ and condition number 1. For a tall $Q$, $QQ^T$ is a projection, not $I$.
- **Gram–Schmidt** gives $A = QR$; use the modified version or, better, Householder-based `np.linalg.qr`. QR turns projection and least squares into the triangular system $R\hat{\mathbf{x}} = Q^T\mathbf{b}$.
:::
