---
title: "Vectors and vector spaces"
minutes: 75
objectives:
  - "Represent data as vectors and compute with them in NumPy"
  - "Form linear combinations and decide whether a vector lies in a span"
  - "Test a set of vectors for linear independence and find coordinates in a basis"
  - "Recognise vector spaces and subspaces, and prove or disprove that a set is one"
  - "Use dot products, lengths and angles to measure similarity"
---

A film website knows how three of its users rated the same five films, on a scale of 1 to 5.
Alice gave $(5, 4, 1, 1, 2)$, Bob gave $(4, 5, 2, 1, 1)$ and Carol gave $(1, 2, 5, 4, 5)$. The
site wants to recommend Bob's next favourite film to whichever user has the most similar taste.
Is that Alice or Carol, and by how much? To a person the answer is obvious; to a computer it is a
calculation, and the calculation treats each list of ratings as a **vector**: a point, or an arrow,
in five-dimensional space. Search engines, recommender systems, image classifiers and language
models all work this way. They turn things into vectors and then do geometry. This lesson builds
that geometry from the ground up.

## Vectors as data and as arrows

A **vector** in $\mathbb{R}^n$ is an ordered list of $n$ real numbers, called its **components**
or **entries**:

$$
\mathbf{v} = (v_1, v_2, \dots, v_n), \qquad v_i \in \mathbb{R}.
$$

The number $n$ is the vector's **dimension**. In linear algebra we usually write vectors as
columns, but in text a row in round brackets is easier to read; both mean the same object.

There are two ways to picture a vector, and you need both.

* **As data.** A vector is a record of $n$ measurements: a user's ratings, the red, green and
  blue intensities of a pixel, the word counts of a document, the 784 grey levels of a
  handwritten digit.
* **As an arrow.** In $\mathbb{R}^2$ or $\mathbb{R}^3$ a vector is an arrow from the origin to the
  point with those coordinates. The pictures do not exist in five dimensions, but the algebra
  that we discover from them carries over unchanged.

Two operations make vectors useful. **Vector addition** adds component by component, and
**scalar multiplication** multiplies every component by a number (a **scalar**):

$$
\mathbf{u} + \mathbf{v} = (u_1 + v_1, \dots, u_n + v_n), \qquad
c\,\mathbf{v} = (c v_1, \dots, c v_n).
$$

As arrows, $\mathbf{u} + \mathbf{v}$ is "walk along $\mathbf{u}$, then along $\mathbf{v}$" (the
parallelogram rule), and $c\,\mathbf{v}$ stretches $\mathbf{v}$ by the factor $c$, reversing it
when $c < 0$.

Python lists do not behave like vectors: `[1, 2] + [3, 4]` glues the lists together, and
`2 * [1, 2]` repeats the list. The **NumPy** library provides arrays that do behave like vectors,
and it is the tool scientists and machine-learning engineers use every day. Import it once as
`np`:

```python run
import numpy as np

print("lists:  ", [1, 2] + [3, 4], 2 * [1, 2])      # not vector arithmetic!

u = np.array([1.0, 2.0])
v = np.array([3.0, 4.0])
print("arrays: ", u + v, 2 * v, u - v)
print("shape of u:", u.shape, " dimension:", u.size, " type:", u.dtype)

alice = np.array([5, 4, 1, 1, 2])
bob   = np.array([4, 5, 2, 1, 1])
print("average of Alice and Bob:", (alice + bob) / 2)
```

A NumPy array has a **shape** (here `(2,)`, a one-dimensional array of length 2) and a single
**dtype** (data type) shared by all its entries, usually `float64`, a 64-bit floating-point
number. Arithmetic on arrays is **vectorised**: NumPy runs a fast compiled loop over the entries
for you. That matters, because real vectors have millions of entries:

```python run
import numpy as np
import time

n = 1_000_000
x = np.random.default_rng(0).random(n)
y = np.random.default_rng(1).random(n)

t0 = time.perf_counter()
total = 0.0
for i in range(n):                 # a Python loop, one entry at a time
    total += x[i] * y[i]
t1 = time.perf_counter()
fast = x @ y                       # the same sum of products, vectorised
t2 = time.perf_counter()

print(f"loop:  {total:.6f}  in {t1 - t0:.3f} s")
print(f"numpy: {fast:.6f}  in {t2 - t1:.5f} s")
print("same answer (to rounding):", np.isclose(total, fast))
```

The two answers agree to about twelve digits (floating-point sums depend slightly on the order
of addition), and the vectorised version is usually hundreds of times faster. From now on, if
you find yourself writing a Python loop over the entries of a vector, stop and look for the
NumPy operation that does it.

## Linear combinations and span

Almost everything in linear algebra starts from one construction. A **linear combination** of
vectors $\mathbf{v}_1, \dots, \mathbf{v}_k$ is any vector of the form

$$
c_1 \mathbf{v}_1 + c_2 \mathbf{v}_2 + \dots + c_k \mathbf{v}_k, \qquad c_1, \dots, c_k \in \mathbb{R}.
$$

The numbers $c_i$ are the **coefficients** or **weights**. A recipe is a linear combination of
ingredients; a mixed colour is a linear combination of primary colours; a portfolio's daily
return is a linear combination of its stocks' returns.

The **span** of $\mathbf{v}_1, \dots, \mathbf{v}_k$, written
$\operatorname{span}\{\mathbf{v}_1, \dots, \mathbf{v}_k\}$, is the set of **all** their linear
combinations. Geometrically:

| Vectors in $\mathbb{R}^3$ | Their span |
|---|---|
| one non-zero vector | a line through the origin |
| two vectors, not on one line | a plane through the origin |
| three vectors, not in one plane | all of $\mathbb{R}^3$ |
| any vectors at all | always contains $\mathbf{0}$ (take every $c_i = 0$) |

The question "is $\mathbf{w}$ in the span of $\mathbf{v}_1, \dots, \mathbf{v}_k$?" is the same as
"can I find coefficients with $c_1 \mathbf{v}_1 + \dots + c_k \mathbf{v}_k = \mathbf{w}$?", and
writing that out component by component gives a **system of linear equations**. Lesson 3 is all
about solving such systems; for now, small ones can be solved by hand.

:::example Is a vector in the span?
**Problem.** Let $\mathbf{u} = (1, 2, 0)$ and $\mathbf{v} = (0, 1, 1)$. Decide whether
$\mathbf{w} = (1, 0, -2)$ and $\mathbf{x} = (1, 1, 1)$ lie in $\operatorname{span}\{\mathbf{u}, \mathbf{v}\}$.

**Plan.** Look for $a, b$ with $a\mathbf{u} + b\mathbf{v} = \mathbf{w}$. That is three equations
in two unknowns: use two of them to find $a$ and $b$, then check the third.

**Solution.**

1. Componentwise, $a\mathbf{u} + b\mathbf{v} = (a,\ 2a + b,\ b)$.
2. For $\mathbf{w}$: the first component gives $a = 1$; the second gives $2 + b = 0$, so $b = -2$;
   the third needs $b = -2$, which holds. So $\mathbf{w} = \mathbf{u} - 2\mathbf{v}$ is in the span.
3. For $\mathbf{x}$: the first component gives $a = 1$; the second gives $2 + b = 1$, so $b = -1$;
   but the third needs $b = 1$. Contradiction, so $\mathbf{x}$ is **not** in the span.

**Check.**

```python run
import numpy as np
u, v = np.array([1, 2, 0]), np.array([0, 1, 1])
print("u - 2v =", u - 2 * v)          # should be (1, 0, -2)
print("u - v  =", u - v, "but x = (1, 1, 1)")
```

Geometrically, $\mathbf{u}$ and $\mathbf{v}$ span a plane through the origin in $\mathbb{R}^3$;
$\mathbf{w}$ lies in that plane and $\mathbf{x}$ sticks out of it.
:::

## Linear independence

In the example, $\mathbf{w} = \mathbf{u} - 2\mathbf{v}$, so adding $\mathbf{w}$ to the set
$\{\mathbf{u}, \mathbf{v}\}$ does not enlarge the span: $\mathbf{w}$ is redundant. Linear
independence makes "no redundancy" precise.

:::definition Linear independence
Vectors $\mathbf{v}_1, \dots, \mathbf{v}_k$ are **linearly independent** if the only solution of

$$
c_1 \mathbf{v}_1 + c_2 \mathbf{v}_2 + \dots + c_k \mathbf{v}_k = \mathbf{0}
$$

is $c_1 = c_2 = \dots = c_k = 0$. Otherwise they are **linearly dependent**: some non-trivial
combination gives $\mathbf{0}$.
:::

The two ways of saying it are equivalent, and the proof is short enough to do in your head.
If some combination with, say, $c_j \neq 0$ gives $\mathbf{0}$, divide by $c_j$ and rearrange to
write $\mathbf{v}_j$ as a combination of the others. Conversely, if
$\mathbf{v}_j = \sum_{i \neq j} a_i \mathbf{v}_i$, then
$\sum_{i \ne j} a_i \mathbf{v}_i - \mathbf{v}_j = \mathbf{0}$ is a non-trivial combination (the
coefficient of $\mathbf{v}_j$ is $-1$). So: **dependent means at least one vector is a combination
of the others.** For $\{\mathbf{u}, \mathbf{v}, \mathbf{w}\}$ above,
$\mathbf{u} - 2\mathbf{v} - \mathbf{w} = \mathbf{0}$.

Some quick facts that follow from the definition:

* Any set containing $\mathbf{0}$ is dependent ($1 \cdot \mathbf{0} = \mathbf{0}$).
* Two vectors are dependent exactly when one is a multiple of the other.
* More than $n$ vectors in $\mathbb{R}^n$ are always dependent. (You will see why in lesson 3:
  a system with more unknowns than equations and right-hand side $\mathbf{0}$ always has a
  non-zero solution.)

For larger sets, put the vectors side by side as the columns of a matrix and ask NumPy for its
**rank**, the largest number of linearly independent columns. Lesson 3 explains how the rank is
computed; for now, treat `np.linalg.matrix_rank` as a trustworthy tool. The vectors are
independent exactly when the rank equals the number of vectors.

```python run
import numpy as np

u, v, w = np.array([1, 2, 0]), np.array([0, 1, 1]), np.array([1, 0, -2])
x = np.array([1, 1, 1])

M = np.column_stack([u, v, w])        # the vectors become the columns
print(M)
print("rank of [u v w]:", np.linalg.matrix_rank(M), "-> dependent")
print("rank of [u v x]:", np.linalg.matrix_rank(np.column_stack([u, v, x])), "-> independent")
```

:::warning Rank is computed in floating point
`matrix_rank` decides whether something is "zero" using a small tolerance, because rounding
errors mean a dependent set rarely gives an exact zero in floating point. Its answer is reliable
for vectors with modest whole-number or decimal entries, as here. When the vectors are *nearly*
dependent, the honest answer is "it depends on the tolerance", and lesson 6 (the SVD) shows how
to measure exactly how close to dependent they are.
:::

## Vector spaces and subspaces

So far every vector has been a list of numbers. But the rules we used (add, scale, combine)
work for many other objects: polynomials, functions, images, sound clips. Mathematicians collect
the rules into a definition, so that every theorem proved once applies to all of them.

A **vector space** is a set $V$ with an addition and a scalar multiplication such that, for all
$\mathbf{u}, \mathbf{v}, \mathbf{w} \in V$ and scalars $a, b$:

1. $\mathbf{u} + \mathbf{v}$ and $a\mathbf{u}$ are again in $V$ (**closure**);
2. addition is commutative and associative, there is a **zero vector** $\mathbf{0}$ with
   $\mathbf{u} + \mathbf{0} = \mathbf{u}$, and every $\mathbf{u}$ has a negative $-\mathbf{u}$;
3. $a(\mathbf{u} + \mathbf{v}) = a\mathbf{u} + a\mathbf{v}$, $(a + b)\mathbf{u} = a\mathbf{u} + b\mathbf{u}$,
   $a(b\mathbf{u}) = (ab)\mathbf{u}$ and $1\mathbf{u} = \mathbf{u}$.

You do not need to memorise the list; it says "addition and scaling behave as they do for
arrows". Examples:

* $\mathbb{R}^n$ itself.
* $\mathcal{P}_2$, the polynomials of degree at most 2, $p(x) = a_0 + a_1 x + a_2 x^2$. Adding two
  such polynomials, or scaling one, gives another.
* All $m \times n$ matrices (lesson 2), and all grayscale images of a fixed size, which are the same
  thing.

In practice you rarely meet a brand-new vector space. You meet a **subset** of a known one and ask
whether it is a space in its own right. A **subspace** of $V$ is a subset $W \subseteq V$ that is
itself a vector space with the same operations. Most of the axioms are inherited from $V$, so
there is a much shorter test.

:::theorem Subspace test
A subset $W$ of a vector space $V$ is a subspace if and only if

1. $\mathbf{0} \in W$,
2. $\mathbf{u} + \mathbf{v} \in W$ whenever $\mathbf{u}, \mathbf{v} \in W$, and
3. $c\,\mathbf{u} \in W$ whenever $\mathbf{u} \in W$ and $c \in \mathbb{R}$.
:::

Conditions 2 and 3 together say that $W$ is closed under linear combinations. So **every span is
a subspace**: a combination of combinations is a combination. Conversely, to show a set is
**not** a subspace, one explicit counterexample to one condition is enough (math-120, lesson 4).

| Set in $\mathbb{R}^2$ | Subspace? | Why |
|---|---|---|
| the line $y = 3x$ | yes | it is $\operatorname{span}\{(1, 3)\}$ |
| the line $y = 3x + 1$ | no | does not contain $(0, 0)$ |
| the first quadrant $x, y \ge 0$ | no | $(1, 1)$ is in it but $-1 \cdot (1, 1)$ is not |
| the two axes together, $xy = 0$ | no | $(1, 0) + (0, 1) = (1, 1)$ is not in it |
| $\{\mathbf{0}\}$ and $\mathbb{R}^2$ | yes | the smallest and largest subspaces |

The rule of thumb: **subspaces are flat and pass through the origin.** Lines and planes through
the origin are subspaces; anything curved, bounded, shifted or "only positive" is not.

## Basis, dimension and coordinates

A set of vectors can fail to be useful in two opposite ways: it can be too small to reach
everything, or so big that it contains redundancy. A basis is exactly right.

:::definition Basis and dimension
A **basis** of a vector space $V$ is a set of vectors that is linearly independent **and** spans
$V$. Every basis of $V$ has the same number of vectors; that number is the **dimension**,
$\dim V$.
:::

The **standard basis** of $\mathbb{R}^n$ is $\mathbf{e}_1 = (1, 0, \dots, 0), \dots, \mathbf{e}_n = (0, \dots, 0, 1)$,
so $\dim \mathbb{R}^n = n$. The polynomials $1, x, x^2$ form a basis of $\mathcal{P}_2$, so
$\dim \mathcal{P}_2 = 3$. The plane $\operatorname{span}\{\mathbf{u}, \mathbf{v}\}$ from our example
has dimension 2.

Why is a basis useful? Because every vector can be written as a combination of the basis vectors
in **exactly one** way. Spanning gives at least one way. If there were two,
$\sum a_i \mathbf{b}_i = \sum c_i \mathbf{b}_i$, subtracting would give
$\sum (a_i - c_i)\mathbf{b}_i = \mathbf{0}$, and independence forces every $a_i = c_i$. The unique
coefficients are the **coordinates** of the vector in that basis.

This is how a computer can store a polynomial, a signal or an image as an ordinary array: choose
a basis, and store the coordinates. Choosing a *good* basis, one in which the data has few large
coordinates, is the idea behind JPEG and MP3 compression, and behind the SVD of lesson 6.

:::example Coordinates of a polynomial
**Problem.** Show that $\mathbf{b}_1 = 1 + x$, $\mathbf{b}_2 = 1 - x$, $\mathbf{b}_3 = x^2$ form a basis
of $\mathcal{P}_2$, and find the coordinates of $p(x) = 3 + 5x + 2x^2$ in this basis.

**Plan.** Identify each polynomial $a_0 + a_1 x + a_2 x^2$ with its coefficient vector
$(a_0, a_1, a_2)$ in the standard basis. Then the question becomes one about vectors in
$\mathbb{R}^3$.

**Solution.**

1. In standard coordinates, $\mathbf{b}_1 = (1, 1, 0)$, $\mathbf{b}_2 = (1, -1, 0)$, $\mathbf{b}_3 = (0, 0, 1)$
   and $p = (3, 5, 2)$.
2. We need $a\mathbf{b}_1 + b\mathbf{b}_2 + c\mathbf{b}_3 = p$, that is
   $a + b = 3$, $a - b = 5$, $c = 2$.
3. Adding the first two equations gives $2a = 8$, so $a = 4$ and $b = -1$. So the system has
   exactly one solution: $(a, b, c) = (4, -1, 2)$.
4. The same working with any right-hand side $(p_0, p_1, p_2)$ gives exactly one solution
   ($a = \tfrac{p_0 + p_1}{2}$, $b = \tfrac{p_0 - p_1}{2}$, $c = p_2$). Exactly one solution for every
   right-hand side means the three vectors span $\mathcal{P}_2$ and are independent: a basis.

**Check.** $4(1 + x) - (1 - x) + 2x^2 = 3 + 5x + 2x^2$. In NumPy, `np.linalg.solve` (lesson 3)
finds the coordinates directly:

```python run
import numpy as np
B = np.column_stack([[1, 1, 0], [1, -1, 0], [0, 0, 1]])   # basis vectors as columns
p = np.array([3, 5, 2])
coords = np.linalg.solve(B, p)
print("coordinates:", coords)
print("rebuilt p:  ", B @ coords)     # B @ coords = 4*b1 - 1*b2 + 2*b3
```
:::

## Length, dot product and angle

Back to the film ratings. To say which user is "closest" to Bob we need to measure lengths and
angles, and both come from one operation.

The **dot product** (or **inner product**) of $\mathbf{u}, \mathbf{v} \in \mathbb{R}^n$ is the number

$$
\mathbf{u} \cdot \mathbf{v} = u_1 v_1 + u_2 v_2 + \dots + u_n v_n = \sum_{i=1}^n u_i v_i .
$$

The **length** or **norm** of $\mathbf{v}$ is
$\lVert \mathbf{v} \rVert = \sqrt{\mathbf{v} \cdot \mathbf{v}} = \sqrt{v_1^2 + \dots + v_n^2}$,
which is Pythagoras' theorem in $n$ dimensions: $\lVert (3, 4) \rVert = 5$. A vector of length 1 is
a **unit vector**, and $\mathbf{v} / \lVert \mathbf{v} \rVert$ **normalises** any non-zero
$\mathbf{v}$ to one. The distance between two points is $\lVert \mathbf{u} - \mathbf{v} \rVert$.

The geometric meaning of the dot product is the key fact of this section:

$$
\mathbf{u} \cdot \mathbf{v} = \lVert \mathbf{u} \rVert \, \lVert \mathbf{v} \rVert \cos\theta,
$$

where $\theta$ is the angle between the arrows. (In two dimensions it follows from the cosine rule;
in $n$ dimensions we turn it around and use it to *define* the angle.) It only makes sense because
of the **Cauchy–Schwarz inequality**, $\lvert \mathbf{u} \cdot \mathbf{v} \rvert \le \lVert \mathbf{u} \rVert \, \lVert \mathbf{v} \rVert$,
which guarantees that the "cosine" lies between $-1$ and $1$.

The ratio $\cos\theta = \dfrac{\mathbf{u} \cdot \mathbf{v}}{\lVert \mathbf{u} \rVert \, \lVert \mathbf{v} \rVert}$
is called the **cosine similarity**. It is $1$ when the vectors point the same way, $0$ when they
are perpendicular (**orthogonal**, the subject of lesson 4) and $-1$ when they point in opposite
directions. It ignores length, so a user who rates everything generously is still "similar" to
one with the same pattern of likes and dislikes.

In NumPy, `u @ v` (or `np.dot(u, v)`) is the dot product and `np.linalg.norm(v)` the length.

:::example Who has Bob's taste?
**Problem.** Using cosine similarity, decide whether Alice $(5, 4, 1, 1, 2)$ or Carol
$(1, 2, 5, 4, 5)$ is more similar to Bob $(4, 5, 2, 1, 1)$.

**Plan.** Compute the dot products and the lengths, then the two cosines.

**Solution.**

1. Bob $\cdot$ Alice $= 20 + 20 + 2 + 1 + 2 = 45$ and Bob $\cdot$ Carol $= 4 + 10 + 10 + 4 + 5 = 33$.
2. $\lVert \text{Alice} \rVert^2 = 25 + 16 + 1 + 1 + 4 = 47$, $\lVert \text{Bob} \rVert^2 = 16 + 25 + 4 + 1 + 1 = 47$,
   $\lVert \text{Carol} \rVert^2 = 1 + 4 + 25 + 16 + 25 = 71$.
3. $\cos\theta_{\text{Bob,Alice}} = 45 / \sqrt{47 \cdot 47} = 45/47 \approx 0.957$, an angle of about $17°$.
4. $\cos\theta_{\text{Bob,Carol}} = 33 / \sqrt{47 \cdot 71} \approx 0.571$, an angle of about $55°$.

Alice is much closer: recommend her favourites to Bob.

**Check.**

```python run
import numpy as np

def cosine(u, v):
    return (u @ v) / (np.linalg.norm(u) * np.linalg.norm(v))

alice = np.array([5, 4, 1, 1, 2])
bob   = np.array([4, 5, 2, 1, 1])
carol = np.array([1, 2, 5, 4, 5])
for name, other in [("Alice", alice), ("Carol", carol)]:
    c = cosine(bob, other)
    print(f"Bob vs {name}: cos = {c:.3f}, angle = {np.degrees(np.arccos(c)):.1f} degrees")
```

**Reflection.** Carol's similarity, 0.571, looks surprisingly high for someone whose taste is the
opposite of Bob's. All ratings are positive, so every rating vector lies in the same "corner" of
$\mathbb{R}^5$, and no two can be more than $90°$ apart. The fix used by real recommenders is to
**centre** each user's ratings first, subtracting that user's mean rating; then "liked more than
usual" is positive and "liked less than usual" is negative. Exercise 6 asks you to do this.
:::

:::warning Common mistakes
1. **Using Python lists as vectors.** `[1, 2] + [3, 4]` is `[1, 2, 3, 4]`, and `3 * [1, 2]` is
   `[1, 2, 1, 2, 1, 2]`. Convert with `np.array` first.
2. **Integer arrays.** `np.array([1, 2])` has an integer dtype. Assigning `v[0] = 0.5` silently
   stores `0`. Write `np.array([1.0, 2.0])` or `np.array([1, 2], dtype=float)` when values will
   become fractions.
3. **Confusing `*` and `@`.** For arrays, `u * v` multiplies entry by entry and gives a vector;
   `u @ v` is the dot product and gives a number.
4. **"Contains zero, so it's a subspace."** Containing $\mathbf{0}$ is necessary, not sufficient.
   The first quadrant contains $\mathbf{0}$ and is not a subspace.
5. **Testing independence pair by pair.** Three vectors can be pairwise non-parallel and still
   dependent, like $\mathbf{u}, \mathbf{v}, \mathbf{w}$ above, which lie in one plane. Independence
   is a property of the whole set.
6. **Comparing floats with `==`.** `0.1 + 0.2 == 0.3` is `False`. Use `np.isclose` or
   `np.allclose` to compare computed numbers.
:::

:::quiz Quick check
- q: "Which of these sets are subspaces of $\\mathbb{R}^2$? Select all that apply."
  type: multi
  options: ["The line $y = -2x$", "The line $y = x + 1$", "The set $\\{(x, y) : x \\ge 0\\}$", "The set containing only $(0, 0)$"]
  answer: [A, D]
  solution: |
    1. A is the span of $(1, -2)$, a line through the origin, so it is a subspace.
    2. B does not contain $(0, 0)$, since $0 \ne 0 + 1$. Not a subspace.
    3. C contains $(1, 0)$ but not $-1 \cdot (1, 0) = (-1, 0)$, so it is not closed under scaling.
    4. D contains $\mathbf{0}$, and sums and multiples of $\mathbf{0}$ are $\mathbf{0}$: the zero subspace.
    5. So the answer is **A and D**.
- q: "Are $(1, 2, 3)$, $(4, 5, 6)$ and $(7, 8, 9)$ linearly independent?"
  options: ["Yes, because no vector is a multiple of another", "No, because $(7, 8, 9) = 2(4, 5, 6) - (1, 2, 3)$", "Yes, because three vectors in $\\mathbb{R}^3$ are always independent", "No, because they contain no zero"]
  answer: B
  solution: |
    1. Try a combination: $2(4, 5, 6) - (1, 2, 3) = (8 - 1, 10 - 2, 12 - 3) = (7, 8, 9)$.
    2. So the third vector is a combination of the other two, and the set is dependent.
    3. A is the "pairwise" mistake: no two are parallel, but the three lie in one plane.
    4. C is false: three vectors in $\mathbb{R}^3$ *can* be independent but need not be. D gives an irrelevant reason.
- q: "What is printed by `print(np.array([1, 2, 3]) @ np.array([4, 5, 6]))`?"
  options: ["`[ 4 10 18]`", "`32`", "`[5 7 9]`", "An error"]
  answer: B
  solution: |
    1. `@` between two one-dimensional arrays is the dot product.
    2. $1 \cdot 4 + 2 \cdot 5 + 3 \cdot 6 = 4 + 10 + 18 = 32$.
    3. A is what `*` gives (entry by entry), and C is what `+` gives.
- q: "Two non-zero vectors have cosine similarity $0$. What can you conclude?"
  options: ["They are equal", "They are orthogonal (perpendicular)", "One is a multiple of the other", "One of them is the zero vector"]
  answer: B
  solution: |
    1. Cosine similarity is $\cos\theta$, where $\theta$ is the angle between the vectors.
    2. $\cos\theta = 0$ means $\theta = 90°$: the vectors are orthogonal, and their dot product is $0$.
    3. A and C would give cosine $1$ (or $-1$ for a negative multiple). D is excluded: the vectors are non-zero, and the cosine of a zero vector is undefined anyway.
:::

## Exercises

:::exercise [easy] Dot product and length by hand
Without NumPy, write `dot(u, v)` returning the dot product of two equal-length lists of numbers,
and `norm(v)` returning the length of `v`. Raise `ValueError` if the lengths in `dot` differ.

```python starter
import math

def dot(u, v):
    pass

def norm(v):
    pass
```

```python tests
import numpy as np
assert dot([1, 2, 3], [4, 5, 6]) == 32, "1*4 + 2*5 + 3*6 = 32"
assert dot([], []) == 0, "the empty sum is 0"
assert abs(norm([3, 4]) - 5) < 1e-12, "norm of (3, 4) is 5"
rng = np.random.default_rng(1)
x, y = rng.normal(size=7), rng.normal(size=7)
assert abs(dot(list(x), list(y)) - x @ y) < 1e-9, "should agree with NumPy's x @ y"
assert abs(norm(list(x)) - np.linalg.norm(x)) < 1e-9, "should agree with np.linalg.norm"
try:
    dot([1, 2], [1, 2, 3])
    raise AssertionError("lengths 2 and 3 should raise ValueError")
except ValueError:
    pass
```

:::solution
```python
import math

def dot(u, v):
    if len(u) != len(v):
        raise ValueError("vectors must have the same length")
    return sum(a * b for a, b in zip(u, v))

def norm(v):
    return math.sqrt(dot(v, v))
```
`zip` pairs up the components, and the generator multiplies each pair; `sum` of nothing is `0`,
which is the right answer for empty vectors. The norm reuses the dot product, because
$\lVert \mathbf{v} \rVert = \sqrt{\mathbf{v} \cdot \mathbf{v}}$. Without the length check, `zip`
would silently stop at the shorter list and return a wrong answer instead of an error.
:::
:::

:::exercise [easy] A linear combination
Write `combine(coeffs, vectors)` that returns the NumPy array
$c_1 \mathbf{v}_1 + \dots + c_k \mathbf{v}_k$, given a list of $k$ numbers and a list of $k$
equal-length vectors (lists or arrays). Use it to check that
$2(1, 0, 1) - (0, 1, 1) + 3(1, 1, 0) = (5, 2, 1)$.

```python starter
import numpy as np

def combine(coeffs, vectors):
    pass

print(combine([2, -1, 3], [[1, 0, 1], [0, 1, 1], [1, 1, 0]]))
```

```python tests
import numpy as np
assert np.allclose(combine([2, -1, 3], [[1, 0, 1], [0, 1, 1], [1, 1, 0]]), [5, 2, 1])
assert np.allclose(combine([1], [[7, 8]]), [7, 8])
assert np.allclose(combine([0, 0], [[1, 2], [3, 4]]), [0, 0]), "all-zero coefficients give the zero vector"
assert isinstance(combine([1, 1], [[1, 2], [3, 4]]), np.ndarray), "return a NumPy array"
```

:::solution
```python
import numpy as np

def combine(coeffs, vectors):
    V = np.array(vectors, dtype=float)        # shape (k, n): one vector per row
    c = np.array(coeffs, dtype=float)         # shape (k,)
    return c @ V                              # sum over k of c[k] * V[k]
```
Stacking the vectors as rows of a $k \times n$ array and computing `c @ V` forms exactly
$\sum_k c_k \mathbf{v}_k$ in one vectorised step. A loop `total += c * v` also works and is
easier to read at first. Lesson 2 shows that `c @ V` is a matrix product, and that "a matrix times
a vector is a linear combination of columns" is one of the most useful ideas in the module.
:::
:::

:::exercise [medium] Safe cosine similarity
Write `cosine_similarity(u, v)` for NumPy arrays. It should raise `ValueError` if either vector is
zero (the angle is undefined), and its result must always lie in $[-1, 1]$, even when rounding
pushes the raw ratio slightly outside. (That matters: `np.arccos(1.0000000000000002)` is `nan`.)

```python starter
import numpy as np

def cosine_similarity(u, v):
    pass
```

```python tests
import numpy as np
assert abs(cosine_similarity(np.array([4, 5, 2, 1, 1]), np.array([5, 4, 1, 1, 2])) - 45 / 47) < 1e-12
assert abs(cosine_similarity(np.array([1.0, 0]), np.array([0, 2.0]))) < 1e-12, "perpendicular gives 0"
assert abs(cosine_similarity(np.array([1, 2]), np.array([-2, -4])) + 1) < 1e-12, "opposite gives -1"
v = np.array([0.1, 0.2, 0.3]) * 3
c = cosine_similarity(v, v)
assert -1 <= c <= 1 and abs(c - 1) < 1e-12, "a vector with itself gives exactly within [-1, 1]"
try:
    cosine_similarity(np.zeros(3), np.ones(3))
    raise AssertionError("a zero vector should raise ValueError")
except ValueError:
    pass
```

:::hint
`np.clip(x, -1, 1)` forces a number into an interval. Compute the two norms first and test whether
either is `0`.
:::

:::solution
```python
import numpy as np

def cosine_similarity(u, v):
    nu, nv = np.linalg.norm(u), np.linalg.norm(v)
    if nu == 0 or nv == 0:
        raise ValueError("cosine similarity is undefined for a zero vector")
    return float(np.clip((u @ v) / (nu * nv), -1.0, 1.0))
```
Cauchy–Schwarz guarantees that the exact ratio lies in $[-1, 1]$, but each floating-point
operation rounds, so for parallel vectors the computed ratio can come out as
$1 + 2 \times 10^{-16}$. Clipping restores the mathematical guarantee. Testing `nu == 0` is fine
here because the norm of a vector is exactly 0 only when every entry is exactly 0.
:::
:::

:::exercise [medium] Is it in the span?
Write `in_span(vectors, w)` that returns `True` if `w` is a linear combination of the given
vectors and `False` otherwise. Use ranks: adding `w` as an extra column leaves the rank unchanged
exactly when `w` adds nothing new.

```python starter
import numpy as np

def in_span(vectors, w):
    pass
```

```python tests
import numpy as np
u, v = [1, 2, 0], [0, 1, 1]
assert in_span([u, v], [1, 0, -2]) is True, "(1, 0, -2) = u - 2v"
assert in_span([u, v], [1, 1, 1]) is False
assert in_span([[1, 0], [0, 1]], [3.5, -7]) is True, "two independent vectors span the plane"
assert in_span([[1, 2], [2, 4]], [1, 3]) is False, "both vectors lie on the line y = 2x"
assert in_span([[1, 2, 3]], [0, 0, 0]) is True, "the zero vector is in every span"
```

:::hint
`np.column_stack(vectors)` makes the matrix whose columns are the vectors. Compare
`np.linalg.matrix_rank` of that matrix with the rank after appending `w` as one more column.
Return a real `bool`, not a NumPy boolean.
:::

:::solution
```python
import numpy as np

def in_span(vectors, w):
    A = np.column_stack(vectors)
    Aw = np.column_stack(list(vectors) + [w])
    return bool(np.linalg.matrix_rank(Aw) == np.linalg.matrix_rank(A))
```
The rank is the dimension of the span of the columns. If `w` is in the span, the span does not grow
when `w` joins, so the rank is the same; if it is not, the span gains a new direction and the rank
goes up by exactly one. Lesson 3 meets this test again as the condition for a linear system
$A\mathbf{x} = \mathbf{w}$ to have a solution.
:::
:::

:::exercise [hard] Coordinates in a basis
Write `coordinates(basis, v)` that returns the coordinates of `v` in the given basis of
$\mathbb{R}^n$ (a list of $n$ vectors) as a NumPy array. If the list is not a basis (wrong number
of vectors, or dependent), raise `ValueError`. Then find the coordinates of $(2, 3)$ in the basis
$(1, 1), (1, -1)$ by hand and check your function agrees.

```python starter
import numpy as np

def coordinates(basis, v):
    pass
```

```python tests
import numpy as np
assert np.allclose(coordinates([[1, 1], [1, -1]], [2, 3]), [2.5, -0.5])
assert np.allclose(coordinates([[1, 1, 0], [1, -1, 0], [0, 0, 1]], [3, 5, 2]), [4, -1, 2])
rng = np.random.default_rng(7)
B = rng.normal(size=(4, 4)); v = rng.normal(size=4)
c = coordinates(list(B), v)
assert np.allclose(np.column_stack(list(B)) @ c, v), "the coordinates must rebuild v"
for bad in ([[1, 2], [2, 4]], [[1, 0, 0], [0, 1, 0]]):
    try:
        coordinates(bad, [1, 2] if len(bad[0]) == 2 else [1, 2, 3])
        raise AssertionError(f"{bad} is not a basis and should raise ValueError")
    except ValueError:
        pass
```

:::hint
Put the basis vectors in the columns of a square matrix $B$; the coordinates $\mathbf{c}$ solve
$B\mathbf{c} = \mathbf{v}$. Check the shape is square and the rank is $n$ before calling
`np.linalg.solve(B, v)`.
:::

:::solution
```python
import numpy as np

def coordinates(basis, v):
    B = np.column_stack(basis).astype(float)
    n = B.shape[0]
    if B.shape != (n, n):
        raise ValueError(f"need exactly {n} vectors for a basis of R^{n}")
    if np.linalg.matrix_rank(B) < n:
        raise ValueError("the vectors are linearly dependent")
    return np.linalg.solve(B, np.asarray(v, dtype=float))
```
By hand: $a(1, 1) + b(1, -1) = (2, 3)$ gives $a + b = 2$ and $a - b = 3$, so $a = 2.5$ and
$b = -0.5$. Check: $2.5(1, 1) - 0.5(1, -1) = (2, 3)$. A basis of $\mathbb{R}^n$ needs exactly $n$
independent vectors: fewer cannot span, and more cannot be independent. Both failures must be
caught before solving, because `np.linalg.solve` refuses non-square matrices and raises its own
`LinAlgError` for singular ones.
:::
:::

:::exercise [hard] Centred similarity
Real recommenders centre each user's ratings before comparing them (the **Pearson correlation**).
Write `most_similar(ratings, i)` where `ratings` is a 2D array with one user per row. It should
centre every row (subtract that row's mean), compute the cosine similarity between user `i` and
every other user, and return the index of the most similar other user. Users whose centred
ratings are all zero (they gave every film the same score) carry no information: skip them.
Then compute the centred similarities of Bob with Alice and with Carol.

```python starter
import numpy as np

def most_similar(ratings, i):
    pass

R = np.array([[5, 4, 1, 1, 2],    # Alice
              [4, 5, 2, 1, 1],    # Bob
              [1, 2, 5, 4, 5]])   # Carol
print(most_similar(R, 1))
```

```python tests
import numpy as np
R = np.array([[5, 4, 1, 1, 2], [4, 5, 2, 1, 1], [1, 2, 5, 4, 5]])
assert most_similar(R, 1) == 0, "Bob's closest is Alice (row 0)"
assert most_similar(R, 2) in (0, 1)
R2 = np.array([[3, 3, 3], [1, 2, 3], [2, 4, 6], [3, 2, 1]])
assert most_similar(R2, 1) == 2, "(2,4,6) centred is a multiple of (1,2,3) centred"
assert most_similar(R2, 3) != 0, "the constant user must be skipped"
```

:::hint
`R - R.mean(axis=1, keepdims=True)` centres every row at once (`keepdims` keeps the means as a
column so that the subtraction lines up row by row). Loop over the other users, skip rows whose
norm is zero, and keep the best-so-far.
:::

:::solution
```python
import numpy as np

def most_similar(ratings, i):
    R = np.asarray(ratings, dtype=float)
    C = R - R.mean(axis=1, keepdims=True)          # centre each user
    best, best_sim = None, -np.inf
    for j in range(len(C)):
        if j == i or np.linalg.norm(C[j]) == 0:
            continue
        sim = (C[i] @ C[j]) / (np.linalg.norm(C[i]) * np.linalg.norm(C[j]))
        if sim > best_sim:
            best, best_sim = j, sim
    return best

R = np.array([[5, 4, 1, 1, 2], [4, 5, 2, 1, 1], [1, 2, 5, 4, 5]])
C = R - R.mean(axis=1, keepdims=True)
cos = lambda a, b: a @ b / (np.linalg.norm(a) * np.linalg.norm(b))
print("Bob-Alice:", round(cos(C[1], C[0]), 3), " Bob-Carol:", round(cos(C[1], C[2]), 3))
```
After centring, Bob and Alice have similarity $0.848$ and Bob and Carol $-0.848$: Carol's taste is
now correctly shown as nearly the *opposite* of Bob's, instead of the misleading $0.571$ from the
uncentred vectors. Centring removes each user's personal "generosity", which is a shift along the
all-ones direction $(1, 1, 1, 1, 1)$, and keeps only the pattern of preferences.
:::
:::

:::exercise [hard] Extending an independent set
Prove: if $\mathbf{v}_1, \dots, \mathbf{v}_k$ are linearly independent and $\mathbf{w}$ is not in
$\operatorname{span}\{\mathbf{v}_1, \dots, \mathbf{v}_k\}$, then $\mathbf{v}_1, \dots, \mathbf{v}_k, \mathbf{w}$
are linearly independent. Then explain how this gives an algorithm that grows any independent set
in $\mathbb{R}^n$ into a basis.

:::hint
Start from $c_1 \mathbf{v}_1 + \dots + c_k \mathbf{v}_k + d\,\mathbf{w} = \mathbf{0}$ and consider two
cases: $d \neq 0$ and $d = 0$. One case contradicts the hypothesis about $\mathbf{w}$; the other
uses independence of the $\mathbf{v}_i$.
:::

:::solution
**Proof.** Suppose $c_1 \mathbf{v}_1 + \dots + c_k \mathbf{v}_k + d\,\mathbf{w} = \mathbf{0}$. We show
every coefficient is $0$.

1. Suppose $d \neq 0$. Then $\mathbf{w} = -\tfrac{c_1}{d}\mathbf{v}_1 - \dots - \tfrac{c_k}{d}\mathbf{v}_k$,
   so $\mathbf{w}$ is in the span of the $\mathbf{v}_i$. That contradicts the hypothesis, so $d = 0$.
2. With $d = 0$ the equation reads $c_1 \mathbf{v}_1 + \dots + c_k \mathbf{v}_k = \mathbf{0}$, and since
   the $\mathbf{v}_i$ are independent, $c_1 = \dots = c_k = 0$.

So the only solution is the trivial one, and the enlarged set is independent. $\blacksquare$

**Algorithm.** Start with the independent set. Go through the standard basis vectors
$\mathbf{e}_1, \dots, \mathbf{e}_n$; whenever $\mathbf{e}_j$ is not in the current span (test with
`in_span` from exercise 4), add it. By the theorem the set stays independent at every step. At the
end every $\mathbf{e}_j$ is in the span, so the span is all of $\mathbb{R}^n$, and the set is
independent and spanning: a basis. It has at most $n$ vectors, because more than $n$ vectors in
$\mathbb{R}^n$ are dependent; so it has exactly $n$.
:::
:::

:::summary
- A **vector** in $\mathbb{R}^n$ is a list of $n$ numbers: data, or an arrow. NumPy arrays add and scale like vectors; Python lists do not.
- A **linear combination** is $\sum c_i \mathbf{v}_i$; the **span** is the set of all of them, always a flat set through the origin.
- Vectors are **linearly independent** if only the all-zero combination gives $\mathbf{0}$; dependent means one of them is a combination of the others. Test with `np.linalg.matrix_rank`.
- A **vector space** is any set where addition and scaling behave like arrows; a **subspace** contains $\mathbf{0}$ and is closed under addition and scaling.
- A **basis** is an independent spanning set; every vector has unique **coordinates** in it, and the number of basis vectors is the **dimension**.
- The **dot product** gives lengths, distances and angles: $\mathbf{u} \cdot \mathbf{v} = \lVert \mathbf{u} \rVert \lVert \mathbf{v} \rVert \cos\theta$. **Cosine similarity** compares directions, and centring first gives a fairer comparison of ratings.
:::
