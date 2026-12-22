---
title: "Transformations"
minutes: 85
objectives:
  - "Build scaling, rotation, shear and translation matrices in 2D and 3D"
  - "Use homogeneous coordinates to treat translation as a matrix, and tell points from directions"
  - "Compose transformations in the right order, including rotation about a point and hierarchies"
  - "Build a camera's view matrix with look-at, and change between coordinate frames"
  - "Transform surface normals correctly with the inverse transpose"
---

In a racing game, the wheel nut on your car is modelled once, in its own little coordinate system.
Each frame it is turned with the wheel, the wheel is placed on the car, the car is placed on the
track, and the whole world is turned to face the camera. Every one of the car's hundred thousand
vertices goes through that chain sixty times a second. GPUs do it with a single $4 \times 4$
matrix per object, and the strange-looking fourth coordinate, always 1, is what makes this
possible. This lesson builds that machinery from the linear algebra you met in math-221, and
shows why the order of operations is the source of most bugs in graphics code.

## Linear transformations in 2D

From math-221 you know that a **linear map** sends the origin to itself, keeps lines straight and
keeps grids evenly spaced, and that its matrix has the images of the basis vectors as its columns.
The three basic linear transformations of graphics are:

| Transformation | Matrix | What it does |
|---|---|---|
| **Scale** | $\begin{pmatrix} s_x & 0 \\ 0 & s_y \end{pmatrix}$ | stretches by $s_x$ along x, $s_y$ along y; **uniform** if $s_x = s_y$ |
| **Rotation** by $\theta$ | $\begin{pmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{pmatrix}$ | turns anticlockwise about the origin |
| **Shear** along x | $\begin{pmatrix} 1 & k \\ 0 & 1 \end{pmatrix}$ | slides each point sideways by $k$ times its height |

We store a shape as an array of points, one point per **row**, shape `(N, 2)`. To apply a matrix
$M$ to every point at once, use `pts @ M.T`: row $i$ of the result is $(M \mathbf{p}_i)^\top$.
(Writing the points as columns and computing `M @ P` works equally well; just be consistent.)

```python run
import numpy as np
import matplotlib.pyplot as plt

house = np.array([[0, 0], [2, 0], [2, 1.5], [1, 2.5], [0, 1.5], [0, 0]], dtype=float)
t = np.radians(30)
mats = {
    "scale (1.5, 0.5)": np.array([[1.5, 0], [0, 0.5]]),
    "rotate 30 deg": np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]),
    "shear k = 0.6": np.array([[1, 0.6], [0, 1]]),
}
fig, axes = plt.subplots(1, 3, figsize=(10, 3.5))
for ax, (name, M) in zip(axes, mats.items()):
    moved = house @ M.T
    ax.plot(*house.T, "k--", label="original")
    ax.plot(*moved.T, "b-", lw=2, label="transformed")
    ax.set_title(name); ax.set_aspect("equal"); ax.grid(alpha=0.3)
    ax.set_xlim(-2, 4); ax.set_ylim(-1, 3.5)
    print(f"{name:18s} roof tip (1, 2.5) -> {np.round(M @ [1, 2.5], 3)}")
axes[0].legend(loc="upper right")
```

In these plots y points **up**, as in maths. In image coordinates (lesson 1) y points down, so the
same "anticlockwise" matrix turns things clockwise on screen. Neither is wrong; just know which
one you are in.

Two properties of rotation matrices are worth remembering. Their columns are unit vectors at right
angles, so they are **orthogonal** matrices: $R^\top R = I$, which means **the inverse of a rotation
is its transpose**, free to compute. And $\det R = 1$: rotations preserve areas and do not flip
shapes over. A matrix with determinant $-1$ includes a **reflection**, which turns clockwise
triangles into anticlockwise ones; lesson 3 shows why renderers care.

## Translation and homogeneous coordinates

Moving a shape by $(t_x, t_y)$ is the most common transformation of all, yet it is **not linear**:
it moves the origin. So it has no $2 \times 2$ matrix, and we would have to carry "a matrix plus an
offset", $\mathbf{p} \mapsto M\mathbf{p} + \mathbf{t}$ (an **affine** map), everywhere. Composing
two affine maps by hand quickly gets messy.

**Homogeneous coordinates** fix this by adding one dimension. Write the point $(x, y)$ as
$(x, y, 1)$. Then a translation becomes a $3 \times 3$ matrix:

$$
\begin{pmatrix} 1 & 0 & t_x \\ 0 & 1 & t_y \\ 0 & 0 & 1 \end{pmatrix}
\begin{pmatrix} x \\ y \\ 1 \end{pmatrix} =
\begin{pmatrix} x + t_x \\ y + t_y \\ 1 \end{pmatrix}.
$$

Every 2D affine map $\mathbf{p} \mapsto M\mathbf{p} + \mathbf{t}$ is now the single matrix
$\begin{pmatrix} M & \mathbf{t} \\ \mathbf{0}^\top & 1 \end{pmatrix}$, and composing affine maps is
just multiplying matrices. In 3D the same trick gives the famous $4 \times 4$ matrices.

The extra coordinate, usually called $w$, has a second job. It distinguishes **points** from
**directions** (vectors):

* A **point** (a position) has $w = 1$. Translating it moves it.
* A **direction** (a displacement, velocity, light direction or surface normal) has $w = 0$. The
  translation column is multiplied by 0, so translating does **not** change it, exactly as it
  should: moving a whole scene to the left does not change which way the sun shines.

The arithmetic agrees with the meaning. Point minus point is a direction ($1 - 1 = 0$); point plus
direction is a point ($1 + 0 = 1$); point plus point gives $w = 2$, which is meaningless, and
indeed adding two positions has no geometric meaning. (Points with $w \neq 0, 1$ do become
meaningful in lesson 3, where the perspective divide by $w$ makes distant objects smaller.)

```python run
import numpy as np

def translate(tx, ty):
    return np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], dtype=float)

def rotate(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

T = translate(5, 2)
point = np.array([1, 1, 1.0])        # w = 1
direction = np.array([1, 1, 0.0])    # w = 0
print("translated point:    ", T @ point)
print("translated direction:", T @ direction, " (unchanged)")
print("rotation inverse == transpose:", np.allclose(np.linalg.inv(rotate(0.7)), rotate(0.7).T))
```

## Composition: the order matters

Applying $A$ and then $B$ to a point gives $B(A\mathbf{p}) = (BA)\mathbf{p}$. So **the
transformation applied first is written on the right**, and a chain reads right to left:
$M = C\,B\,A$ means "first $A$, then $B$, then $C$". Matrix multiplication is not commutative, so
the order changes the result. Rotate-then-translate swings the object around the origin and then
moves it; translate-then-rotate moves it away and then swings it around the origin on a big arc.

```python run
import numpy as np
import matplotlib.pyplot as plt

def translate(tx, ty):
    return np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], dtype=float)
def rotate(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

square = np.array([[0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1], [0, 0, 1]], dtype=float)
T, R = translate(3, 0), rotate(np.radians(90))
for name, M, style in [("R then T  (M = T @ R)", T @ R, "b-"), ("T then R  (M = R @ T)", R @ T, "r-")]:
    out = square @ M.T
    plt.plot(out[:, 0], out[:, 1], style, lw=2, label=name)
    print(name, "sends corner (1, 0) to", np.round(M @ [1, 0, 1], 3)[:2])
plt.plot(square[:, 0], square[:, 1], "k--", label="original")
plt.gca().set_aspect("equal"); plt.grid(alpha=0.3); plt.legend()
```

:::example Rotating about a point that is not the origin
**Problem.** Rotate the unit square with corners $(0,0)$ to $(1,1)$ by $90°$ anticlockwise about its
corner $(1, 1)$. Where does the corner $(0, 0)$ go?

**Plan.** A rotation matrix always turns about the origin. So: move the pivot to the origin, rotate,
move it back. That is $M = T(1,1)\,R(90°)\,T(-1,-1)$, with the first step on the right.

**Solution.**

1. $T(-1,-1)$ sends $(0,0)$ to $(-1,-1)$.
2. $R(90°)$ sends $(x, y)$ to $(-y, x)$, so $(-1,-1)$ goes to $(1, -1)$.
3. $T(1,1)$ sends $(1,-1)$ to $(2, 0)$.

```python run
import numpy as np

def translate(tx, ty):
    return np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], dtype=float)
def rotate(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

M = translate(1, 1) @ rotate(np.pi / 2) @ translate(-1, -1)
print(np.round(M, 3))
for p in [(0, 0), (1, 0), (1, 1), (0, 1)]:
    print(p, "->", np.round(M @ [p[0], p[1], 1], 3)[:2])
```

**Check.** The pivot $(1,1)$ stays put, as it must. The corner $(0,0)$ was 1 left and 1 below the
pivot; a quarter turn anticlockwise puts it 1 right and 1 below, at $(2, 0)$. The matrix's last
column, $(2, 0)$, is where the origin goes: the whole "move, rotate, move back" collapsed into one
rotation plus one translation.
:::

### Hierarchies and scene graphs

Real scenes are built from parts attached to parts: a hand on a forearm on an upper arm on a
body. Each part is modelled in its own **local frame**, and its matrix says where that frame sits
inside its parent's frame. The matrix from a part's frame to the world is the product of all the
matrices on the path from the root: $M_{\text{hand}} = M_{\text{body}}\,M_{\text{upper}}\,M_{\text{fore}}\,M_{\text{hand,local}}$.
This tree of frames is a **scene graph**. Bend the elbow and the hand follows automatically,
because the hand's world matrix includes the elbow's.

:::example A two-link robot arm
**Problem.** A planar arm has an upper link of length 2 rotated $30°$ at the shoulder (the origin),
and a forearm of length 1 rotated a further $60°$ at the elbow. Find the elbow and the hand
positions.

**Plan.** Each link is "rotate by its joint angle, then move along the link". In homogeneous
coordinates the frame of the forearm's end is $R(30°)\,T(2, 0)\,R(60°)\,T(1, 0)$; the origin of each
frame is its last column.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

def translate(tx, ty):
    return np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], dtype=float)
def rotate(theta):
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

shoulder = rotate(np.radians(30))
elbow = shoulder @ translate(2, 0) @ rotate(np.radians(60))
hand = elbow @ translate(1, 0)
pts = np.array([[0, 0], elbow[:2, 2], hand[:2, 2]])
print("elbow at", np.round(pts[1], 3), " hand at", np.round(pts[2], 3))
plt.plot(pts[:, 0], pts[:, 1], "o-", lw=4)
plt.gca().set_aspect("equal"); plt.grid(alpha=0.3); plt.title("Forward kinematics")
```

**Check.** By trigonometry the elbow is at $2(\cos 30°, \sin 30°) = (1.732, 1)$, and the forearm points
at $30° + 60° = 90°$, straight up, so the hand is at $(1.732, 2)$. The matrices agree. Computing joint
positions from angles like this is called **forward kinematics**; going the other way (which angles
put the hand *there*?) is inverse kinematics, a harder, non-linear problem.
:::

## Three dimensions

Everything carries over to 3D with $4 \times 4$ matrices acting on $(x, y, z, w)$. Scale and
translation look the same with one more row. Rotations about the coordinate axes are

$$
R_x(\theta) = \begin{pmatrix} 1 & 0 & 0 \\ 0 & c & -s \\ 0 & s & c \end{pmatrix},\quad
R_y(\theta) = \begin{pmatrix} c & 0 & s \\ 0 & 1 & 0 \\ -s & 0 & c \end{pmatrix},\quad
R_z(\theta) = \begin{pmatrix} c & -s & 0 \\ s & c & 0 \\ 0 & 0 & 1 \end{pmatrix},
$$

with $c = \cos\theta$, $s = \sin\theta$, each placed in the top-left $3\times 3$ block of a
$4\times 4$ identity. (The signs in $R_y$ look swapped; they are not: it follows the cyclic order
$z \to x$.) We use **right-handed** coordinates: x right, y up, z towards you. Positive angles turn
anticlockwise when you look down the axis towards the origin.

A rotation by angle $\theta$ about any unit axis $\mathbf{k}$ is given by **Rodrigues' formula**

$$
R = I + \sin\theta\, K + (1 - \cos\theta)\, K^2, \qquad
K = \begin{pmatrix} 0 & -k_z & k_y \\ k_z & 0 & -k_x \\ -k_y & k_x & 0 \end{pmatrix},
$$

where $K\mathbf{v} = \mathbf{k} \times \mathbf{v}$. Combining three axis rotations ("Euler angles")
is another way to describe an orientation, but it suffers from **gimbal lock**: at some angles two
of the three axes line up and you lose a degree of freedom. Animation systems therefore store
orientations as axis-angle pairs or **quaternions**, four numbers that interpolate smoothly, and
convert to a matrix only when drawing.

## Frames and the camera

The chain from a model to the screen passes through named coordinate systems, or **spaces**:

```text
 object space --model M--> world space --view V--> camera (eye) space --projection P--> clip space
  (the mesh as             (the shared              (camera at origin,                 (lesson 3)
   modelled)                scene)                   looking down -z)
```

The **model matrix** places an object in the world. The **view matrix** re-expresses the world
relative to the camera. A GPU vertex shader typically computes $P\,V\,M\,\mathbf{p}$, often with
$PVM$ multiplied once per object on the CPU.

A camera is itself a frame: a position $\mathbf{e}$ (the eye) and three orthonormal axes. In the
usual convention (used by OpenGL and WebGL) the camera looks along its own $-z$ axis, with $+x$ to
the right and $+y$ up. The **look-at** construction builds these axes from the eye, a target point
$\mathbf{a}$ and a rough "up" direction $\mathbf{u}_0$:

1. forward $\mathbf{f} = (\mathbf{a} - \mathbf{e}) / \lVert \mathbf{a} - \mathbf{e} \rVert$,
2. right $\mathbf{r} = (\mathbf{f} \times \mathbf{u}_0) / \lVert \mathbf{f} \times \mathbf{u}_0 \rVert$,
3. true up $\mathbf{u} = \mathbf{r} \times \mathbf{f}$.

The camera-to-world matrix has columns $\mathbf{r}, \mathbf{u}, -\mathbf{f}, \mathbf{e}$. The view
matrix is its inverse. Because the $3 \times 3$ part is a rotation, the inverse is cheap: transpose
the rotation and undo the translation,

$$
V = \begin{pmatrix} \mathbf{r}^\top & -\mathbf{r}\cdot\mathbf{e} \\ \mathbf{u}^\top & -\mathbf{u}\cdot\mathbf{e} \\ -\mathbf{f}^\top & \mathbf{f}\cdot\mathbf{e} \\ \mathbf{0}^\top & 1 \end{pmatrix}.
$$

```python run
import numpy as np

def look_at(eye, target, up):
    eye, target, up = (np.asarray(v, dtype=float) for v in (eye, target, up))
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    V = np.eye(4)
    V[0, :3], V[1, :3], V[2, :3] = r, u, -f
    V[:3, 3] = -V[:3, :3] @ eye
    return V

V = look_at(eye=[4, 3, 5], target=[0, 0, 0], up=[0, 1, 0])
print(np.round(V, 3))
print("target in camera space:", np.round(V @ [0, 0, 0, 1], 3), "(on the -z axis)")
print("eye in camera space:   ", np.round(V @ [4, 3, 5, 1], 3), "(the origin)")
```

The target lands on the negative $z$ axis at distance $\sqrt{4^2 + 3^2 + 5^2} \approx 7.07$, straight
ahead of the camera, which is exactly what "look at" means. If the up vector is parallel to the
view direction, $\mathbf{f} \times \mathbf{u}_0 = \mathbf{0}$ and the construction fails: a camera
looking straight down needs a different up hint.

## Transforming normals

A **surface normal** is a unit direction perpendicular to a surface. Lighting (lesson 4) depends
on it completely. Normals are directions ($w = 0$), so translation leaves them alone, but there is
a trap: under a **non-uniform** scale, transforming a normal by the same matrix as the surface
gives a vector that is no longer perpendicular to it.

Here is why, and the fix. Let $\mathbf{t}$ be any tangent vector of the surface, so
$\mathbf{n}^\top\mathbf{t} = 0$. The surface's tangents transform by the $3\times 3$ part $M$ of the
model matrix: $\mathbf{t}' = M\mathbf{t}$. We want a matrix $N$ with
$(N\mathbf{n})^\top (M\mathbf{t}) = \mathbf{n}^\top N^\top M \mathbf{t} = 0$ for every tangent.
Choosing $N^\top M = I$ does it, so

$$
N = (M^{-1})^\top,
$$

the **inverse transpose**, usually called the **normal matrix**. Renormalise the result, because
$N$ changes lengths. For a pure rotation $M^{-1} = M^\top$, so $N = M$ and the trap disappears,
which is why the bug only shows up once someone squashes a model.

```python run
import numpy as np

M = np.diag([2.0, 1.0, 1.0])                 # stretch x by 2
n = np.array([1, 1, 0]) / np.sqrt(2)         # normal of the plane x + y = 0
t = np.array([1, -1, 0])                     # a tangent of that plane
t_new = M @ t
wrong = M @ n
right = np.linalg.inv(M).T @ n
right /= np.linalg.norm(right)
print("transformed tangent:", t_new)
print("M n           . tangent =", round(float(wrong @ t_new), 3), " (not perpendicular!)")
print("inv(M).T n    . tangent =", round(float(right @ t_new), 3))
```

:::warning Common mistakes
1. **Multiplying in the wrong order.** `T @ R` means "rotate, then translate". If an object orbits
   the origin when you wanted it to spin in place, swap the order.
2. **Forgetting $w$.** Directions need $w = 0$ and points $w = 1$. A light direction with $w = 1$
   gets translated and points somewhere silly.
3. **Row vectors versus column vectors.** Some books and APIs (Direct3D, older texts) write points
   as row vectors, so their matrices are the transposes of ours and products read left to right.
   Also, GLSL and many file formats store matrices **column by column**, while NumPy is row by row:
   copying a NumPy matrix straight into a GPU buffer transposes it unless you account for it.
4. **Degrees versus radians.** `np.cos(90)` is $-0.448$, not 0. Convert with `np.radians`.
5. **Transforming normals by the model matrix.** Use the inverse transpose of its $3 \times 3$ part
   and renormalise.
6. **Accumulating rotations forever.** Multiplying a rotation by small rotations every frame lets
   rounding errors build up until the matrix is no longer orthogonal and the object shears.
   Store the angle (or a quaternion) and rebuild the matrix, or re-orthonormalise.
:::

:::quiz Quick check
- q: "In column-vector convention, the matrix `M = T @ R @ S` (T translate, R rotate, S scale) is applied to a point. In what order do the three transformations happen?"
  options: ["Translate, then rotate, then scale", "Scale, then rotate, then translate", "Rotate, then scale, then translate", "The order does not matter for these three"]
  answer: B
  solution: |
    1. `M @ p = T @ (R @ (S @ p))`: the matrix next to the point acts first.
    2. So S (scale) acts first, then R, then T: **scale, rotate, translate**, the usual "TRS" order for placing an object.
    3. A reads the product left to right, the most common mistake. C invents an order. D is wrong because matrix products do not commute; translating before rotating gives a different result.
- q: "Which of these should be stored with w = 0 in homogeneous coordinates? Select all that apply."
  type: multi
  options: ["The direction of sunlight", "The position of a lamp", "A surface normal", "The difference between two vertex positions"]
  answer: [A, C, D]
  solution: |
    1. Sunlight direction is a direction, so w = 0 (A).
    2. A lamp's position is a point; it must move when the scene is translated, so w = 1. B is wrong.
    3. A normal is a direction (C).
    4. Point minus point gives w = 1 − 1 = 0, a direction (D).
- q: "R is a 3 × 3 rotation matrix. Which is its inverse?"
  options: ["`R.T`", "`-R`", "`R @ R`", "Only `np.linalg.inv(R)`; there is no shortcut"]
  answer: A
  solution: |
    1. A rotation's columns are orthonormal, so `R.T @ R = I`.
    2. That means `R.T` is the inverse: **A**.
    3. `-R` reverses every vector rather than undoing the rotation (and in 3D has determinant −1). `R @ R` rotates twice as far. D is true for general matrices but misses the cheap shortcut for rotations.
- q: "A model is scaled by (3, 1, 1). How should its normals be transformed?"
  options: ["By the same scale (3, 1, 1)", "By (1/3, 1, 1), then renormalised", "Not at all, because normals are directions", "By (3, 1, 1), then renormalised"]
  answer: B
  solution: |
    1. The normal matrix is the inverse transpose of the 3 × 3 part. For a diagonal matrix that is just the reciprocal: diag(1/3, 1, 1).
    2. It changes lengths, so renormalise: **B**.
    3. A and D use M itself, which tilts normals away from perpendicular under non-uniform scale (renormalising does not fix the direction). C confuses "unaffected by translation" with "unaffected by everything".
:::

## Exercises

:::exercise [easy] Building blocks
Write `scale(sx, sy)` and `translate(tx, ty)` returning $3\times 3$ homogeneous matrices, and
`apply(M, pts)` that applies `M` to an array of 2D points of shape `(N, 2)` and returns an array of
shape `(N, 2)`.

```python starter
import numpy as np

def scale(sx, sy):
    pass

def translate(tx, ty):
    pass

def apply(M, pts):
    pass
```

```python tests
import numpy as np
pts = np.array([[1.0, 2.0], [0.0, 0.0], [-1.0, 3.0]])
assert np.allclose(apply(translate(2, -1), pts), [[3, 1], [2, -1], [1, 2]])
assert np.allclose(apply(scale(2, 3), pts), [[2, 6], [0, 0], [-2, 9]])
assert apply(scale(2, 3), pts).shape == (3, 2), "return 2D points, without w"
assert np.allclose(apply(translate(1, 0) @ scale(2, 2), [[1.0, 1.0]]), [[3, 2]]), "scale first, then translate"
```

:::solution
```python
import numpy as np

def scale(sx, sy):
    return np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], dtype=float)

def translate(tx, ty):
    return np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], dtype=float)

def apply(M, pts):
    pts = np.asarray(pts, dtype=float)
    h = np.hstack([pts, np.ones((len(pts), 1))])   # add w = 1 to every point
    return (h @ M.T)[:, :2]
```
Points are rows, so `h @ M.T` applies `M` to each. We add a column of ones (they are points, so
$w = 1$) and drop it again afterwards. For affine matrices $w$ stays 1, so no division is needed.
:::
:::

:::exercise [easy] Points and directions in 3D
Write `transform_point(M, p)` and `transform_vector(M, v)` for a $4\times 4$ matrix `M` and 3-vectors
`p`, `v`, returning 3-vectors. Points are affected by translation, vectors are not.

```python starter
import numpy as np

def transform_point(M, p):
    pass

def transform_vector(M, v):
    pass
```

```python tests
import numpy as np
M = np.eye(4); M[:3, 3] = [10, 20, 30]
M[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]   # 90 degrees about z, then translate
assert np.allclose(transform_point(M, [1, 0, 0]), [10, 21, 30])
assert np.allclose(transform_vector(M, [1, 0, 0]), [0, 1, 0]), "a direction is rotated but not moved"
assert len(transform_point(M, [0, 0, 0])) == 3, "return a 3-vector"
```

:::solution
```python
import numpy as np

def transform_point(M, p):
    return (M @ np.append(np.asarray(p, dtype=float), 1.0))[:3]

def transform_vector(M, v):
    return (M @ np.append(np.asarray(v, dtype=float), 0.0))[:3]
```
The only difference is the appended $w$: 1 for a point, 0 for a vector. With $w = 0$ the fourth
column of `M`, the translation, is multiplied by zero, so only the rotation acts.
:::
:::

:::exercise [medium] Rodrigues' rotation
Write `axis_angle(axis, theta)` returning the $3\times 3$ rotation by `theta` radians about `axis`
(which need not be a unit vector), using Rodrigues' formula.

```python starter
import numpy as np

def axis_angle(axis, theta):
    pass
```

```python tests
import numpy as np
R = axis_angle([0, 0, 5], np.pi / 2)
assert np.allclose(R @ [1, 0, 0], [0, 1, 0]), "a quarter turn about +z sends x to y (normalise the axis!)"
R = axis_angle([1, 1, 1], 2 * np.pi / 3)
assert np.allclose(R @ [1, 0, 0], [0, 1, 0]), "a third of a turn about (1,1,1) cycles the axes"
assert np.allclose(R.T @ R, np.eye(3)) and np.isclose(np.linalg.det(R), 1), "must be a rotation"
assert np.allclose(axis_angle([0.3, -2, 1], 0.0), np.eye(3))
```

:::hint
Normalise the axis first: `k = k / np.linalg.norm(k)`. Build the cross-product matrix `K` from the
components of `k`, then `np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)`.
:::

:::solution
```python
import numpy as np

def axis_angle(axis, theta):
    k = np.asarray(axis, dtype=float)
    k = k / np.linalg.norm(k)
    K = np.array([[0, -k[2], k[1]],
                  [k[2], 0, -k[0]],
                  [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(theta) * K + (1 - np.cos(theta)) * (K @ K)
```
`K @ v` equals the cross product $\mathbf{k}\times\mathbf{v}$, which is perpendicular to both. The
formula splits $\mathbf{v}$ into a part along the axis (left alone) and a part around it (turned
by $\theta$ in the plane spanned by $\mathbf{k}\times\mathbf{v}$ and $\mathbf{k}\times(\mathbf{k}\times\mathbf{v})$).
Rotating $120°$ about the diagonal $(1,1,1)$ permutes the axes $x \to y \to z \to x$, a handy check.
:::
:::

:::exercise [medium] A look-at camera
Write `look_at(eye, target, up)` returning the $4\times 4$ view matrix described in the lesson
(camera looking down its $-z$ axis, $+x$ right, $+y$ up).

```python starter
import numpy as np

def look_at(eye, target, up):
    pass
```

```python tests
import numpy as np
V = look_at([0, 0, 5], [0, 0, 0], [0, 1, 0])
assert np.allclose(V, [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -5], [0, 0, 0, 1]]), "a camera on +z looking at the origin is a translation by -5"
V = look_at([3, 0, 0], [0, 0, 0], [0, 1, 0])
assert np.allclose(V @ [0, 0, 0, 1], [0, 0, -3, 1]), "the target must be straight ahead on -z"
assert np.allclose(V @ [3, 0, 0, 1], [0, 0, 0, 1]), "the eye must map to the origin"
assert np.allclose(V @ [3, 1, 0, 1], [0, 1, 0, 1]), "world up stays camera up"
assert np.allclose(V[:3, :3] @ V[:3, :3].T, np.eye(3)), "the 3x3 part must be a rotation"
```

:::hint
Compute `f`, `r` and `u` as in the lesson, put $\mathbf{r}, \mathbf{u}, -\mathbf{f}$ in the first three
**rows** of the top-left block (that is the transpose of the camera-to-world rotation), then set the
last column to minus that block times the eye.
:::

:::solution
```python
import numpy as np

def look_at(eye, target, up):
    eye, target, up = (np.asarray(v, dtype=float) for v in (eye, target, up))
    f = target - eye
    f = f / np.linalg.norm(f)
    r = np.cross(f, up)
    r = r / np.linalg.norm(r)
    u = np.cross(r, f)
    V = np.eye(4)
    V[0, :3], V[1, :3], V[2, :3] = r, u, -f
    V[:3, 3] = -V[:3, :3] @ eye
    return V
```
The camera-to-world matrix is "rotate into the camera's axes, then move to the eye". Its inverse
undoes those in reverse order: subtract the eye, then rotate back with the transpose. Writing the
rows as $\mathbf{r}, \mathbf{u}, -\mathbf{f}$ is that transpose, and the last column is
$-R^\top\mathbf{e}$. The cross product $\mathbf{r}\times\mathbf{f}$ makes "up" exactly perpendicular
even when the hint was only roughly up.
:::
:::

:::exercise [medium] The normal matrix
Write `transform_normal(M, n)` that takes a $4\times 4$ model matrix and a normal 3-vector and returns
the correctly transformed **unit** normal.

```python starter
import numpy as np

def transform_normal(M, n):
    pass
```

```python tests
import numpy as np
M = np.eye(4); M[:3, :3] = np.diag([2.0, 1.0, 1.0]); M[:3, 3] = [5, 5, 5]
n = transform_normal(M, [1, 1, 0])
t = M[:3, :3] @ np.array([1, -1, 0])          # a tangent of the surface, transformed
assert abs(n @ t) < 1e-12, "the normal must stay perpendicular to transformed tangents"
assert abs(np.linalg.norm(n) - 1) < 1e-12, "return a unit vector"
assert np.allclose(n, np.array([0.5, 1, 0]) / np.linalg.norm([0.5, 1, 0]))
R = np.eye(4); R[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
assert np.allclose(transform_normal(R, [1, 0, 0]), [0, 1, 0]), "for a rotation the normal just rotates"
```

:::solution
```python
import numpy as np

def transform_normal(M, n):
    N = np.linalg.inv(M[:3, :3]).T
    out = N @ np.asarray(n, dtype=float)
    return out / np.linalg.norm(out)
```
Only the $3\times 3$ part matters, because normals are directions and ignore translation. The
inverse transpose keeps $\mathbf{n}^\top\mathbf{t} = 0$ for every transformed tangent, as derived in
the lesson. Renderers compute this matrix once per object, not once per vertex.
:::
:::

:::exercise [hard] The affine map between two triangles
Given three source points and three destination points in 2D (arrays of shape `(3, 2)`, the source
not all on one line), write `affine_from_triangles(src, dst)` returning the unique $3\times 3$
homogeneous affine matrix `A` with `A @ [x, y, 1]` equal to the matching destination point for each
pair. This is how texture coordinates and image warps are set up.

```python starter
import numpy as np

def affine_from_triangles(src, dst):
    pass
```

```python tests
import numpy as np
src = np.array([[0, 0], [1, 0], [0, 1.0]])
dst = np.array([[2, 3], [4, 3], [2, 6.0]])
A = affine_from_triangles(src, dst)
assert A.shape == (3, 3) and np.allclose(A[2], [0, 0, 1]), "last row must be (0, 0, 1)"
for s, d in zip(src, dst):
    assert np.allclose(A @ [s[0], s[1], 1], [d[0], d[1], 1])
rng = np.random.default_rng(0)
src2, dst2 = rng.normal(size=(3, 2)), rng.normal(size=(3, 2))
A2 = affine_from_triangles(src2, dst2)
assert np.allclose((np.c_[src2, np.ones(3)] @ A2.T)[:, :2], dst2)
assert np.allclose(A2 @ [*src2.mean(axis=0), 1], [*dst2.mean(axis=0), 1]), "affine maps keep centroids"
```

:::hint
Put the three source points, each with a 1 appended, as the columns of a $3\times 3$ matrix $S$, and
the destination points (with 1s) as the columns of $D$. You need $AS = D$. Since the source points
are not collinear, $S$ is invertible. Prefer `np.linalg.solve` to forming an inverse: $AS = D$ is
the same as $S^\top A^\top = D^\top$.
:::

:::solution
```python
import numpy as np

def affine_from_triangles(src, dst):
    S = np.c_[np.asarray(src, dtype=float), np.ones(3)].T   # columns are (x, y, 1)
    D = np.c_[np.asarray(dst, dtype=float), np.ones(3)].T
    A = np.linalg.solve(S.T, D.T).T                         # A S = D
    A[2] = [0, 0, 1]                                        # clean up rounding
    return A
```
An affine map in 2D has six unknowns (four in the linear part, two in the translation), and each
point pair gives two equations, so three non-collinear pairs determine it exactly. Writing the
pairs as matrix columns turns six scalar equations into one matrix equation $AS = D$. The bottom
row of $D$ is all ones, which forces the bottom row of $A$ to be $(0, 0, 1)$; we set it exactly to
remove rounding noise. If the source points are collinear, $S$ is singular and `solve` raises an
error: a line cannot determine where the rest of the plane goes.
:::
:::

:::exercise [hard] An arm with any number of links
Write `arm_joints(lengths, angles)` for a planar arm whose link $k$ has length `lengths[k]` and whose
joint $k$ turns by `angles[k]` radians **relative to the previous link** (the first relative to the
x axis). Return an array of shape `(n + 1, 2)` holding the base $(0, 0)$, each joint position and
finally the hand. Use homogeneous matrices.

```python starter
import numpy as np

def arm_joints(lengths, angles):
    pass
```

```python tests
import numpy as np
P = arm_joints([2, 1], [np.radians(30), np.radians(60)])
assert P.shape == (3, 2)
assert np.allclose(P, [[0, 0], [np.sqrt(3), 1], [np.sqrt(3), 2]]), "the worked example"
P = arm_joints([1, 1, 1, 1], [np.pi / 2] * 4)
assert np.allclose(P[-1], [0, 0], atol=1e-12), "four quarter turns trace a square back to the base"
assert np.allclose(arm_joints([3], [0])[-1], [3, 0])
```

:::hint
Keep a running $3\times 3$ matrix `M`, starting at the identity. For each link, update
`M = M @ rotate(angle) @ translate(length, 0)` and record the new origin `M[:2, 2]`. Multiplying on
the **right** means each new transformation happens in the current link's local frame.
:::

:::solution
```python
import numpy as np

def arm_joints(lengths, angles):
    def rotate(t):
        c, s = np.cos(t), np.sin(t)
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    def translate(tx, ty):
        return np.array([[1, 0, tx], [0, 1, ty], [0, 0, 1]], dtype=float)
    M = np.eye(3)
    points = [M[:2, 2].copy()]
    for L, a in zip(lengths, angles):
        M = M @ rotate(a) @ translate(L, 0)
        points.append(M[:2, 2].copy())
    return np.array(points)
```
This is a scene graph with a single chain. Right-multiplying composes each joint *inside* the
frame of the link before it, so relative angles add up automatically: after four quarter turns
of unit links the arm has walked round a unit square. The origin of a frame is the last column of
its matrix, which saves multiplying by $(0, 0, 1)$ each time.
:::
:::

:::summary
- Scale, rotation and shear are **linear**: $2\times 2$ (or $3\times 3$) matrices. Rotations are orthogonal, so their inverse is their transpose.
- **Homogeneous coordinates** add $w$: translation becomes a matrix, every affine map is one $3\times 3$ (2D) or $4\times 4$ (3D) matrix, and composing maps is multiplying matrices.
- **Points** have $w = 1$ and are translated; **directions** have $w = 0$ and are not.
- In $M = C\,B\,A$, $A$ acts **first**. To rotate about a point: translate it to the origin, rotate, translate back.
- **Scene graphs** multiply local matrices down a hierarchy; the world matrix of a part is the product along its path.
- The pipeline goes object → world → camera space via model and view matrices; **look-at** builds the camera frame from eye, target and up.
- Normals transform by the **inverse transpose** of the model's $3\times 3$ part, then renormalise.
:::
