---
title: "Rasterisation"
minutes: 95
objectives:
  - "Draw lines with integer arithmetic using Bresenham's algorithm"
  - "Decide which pixels a triangle covers with edge functions, and compute barycentric coordinates"
  - "Project 3D points to the screen with a perspective matrix, the divide by w and the viewport map"
  - "Resolve visibility with a z-buffer, and explain why sorting triangles is not enough"
  - "Interpolate vertex attributes across a triangle, correctly under perspective"
---

A modern game draws a few million triangles every frame, and the graphics card turns them into
the eight million pixels of a 4K screen sixty times a second. That is hundreds of millions of
"is this pixel inside this triangle, and is it in front of everything drawn so far?" decisions per
second. The process is called **rasterisation**: converting geometry described by numbers
(vertices) into a raster of pixels. It is the algorithm inside every GPU, and it is surprisingly
small. In this lesson you will write a complete one in NumPy: project a 3D cube onto the screen,
fill its triangles and hide the faces at the back.

## Drawing lines

Start with the simplest primitive: a line segment from pixel $(x_0, y_0)$ to $(x_1, y_1)$. Which
pixels should light up? A good line is **connected** (no gaps), **thin** (one pixel per column for a
shallow line) and close to the ideal line.

The obvious method, the **DDA** (digital differential analyser), steps one pixel at a time along
the longer axis and adds the slope to the other coordinate, rounding each time. It works, but it
uses floating point and rounding in the inner loop, which was expensive on the hardware of the
1960s and still costs silicon today.

**Bresenham's algorithm** (1962) does the same with only integer additions. Take a shallow line
($0 \le \text{slope} \le 1$) going right. At each step x increases by 1, and the only decision is
whether y also increases. Keep an **error term** that tracks, in scaled integer units, how far the
ideal line is above the current pixel; when it passes half a pixel, step y and subtract one. A
compact form that handles all eight directions (**octants**) at once:

```python run
import numpy as np
import matplotlib.pyplot as plt

def line_pixels(x0, y0, x1, y1):
    """Bresenham: every pixel on the line from (x0, y0) to (x1, y1), integers only."""
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    pixels = []
    while True:
        pixels.append((x0, y0))
        if x0 == x1 and y0 == y1:
            return pixels
        e2 = 2 * err
        if e2 >= dy:        # time to step in x
            err += dy
            x0 += sx
        if e2 <= dx:        # time to step in y
            err += dx
            y0 += sy

print(line_pixels(0, 0, 6, 4))

img = np.zeros((32, 32))
cx, cy = 16, 16
for k in range(16):                                  # a starburst of lines in every octant
    t = 2 * np.pi * k / 16
    for x, y in line_pixels(cx, cy, int(round(cx + 14 * np.cos(t))), int(round(cy + 14 * np.sin(t)))):
        img[y, x] = 1
plt.imshow(img, cmap="gray", interpolation="nearest"); plt.title("Bresenham lines in all octants")
```

:::example Tracing Bresenham by hand
**Problem.** Which pixels does the line from $(0, 0)$ to $(6, 4)$ use, and why?

**Plan.** The ideal line is $y = \tfrac{2}{3}x$. The line is shallow, so there is exactly one pixel per
column, $x = 0, \dots, 6$, and in each column y should be the integer nearest to $\tfrac{2}{3}x$.

**Solution.**

| x | ideal $y = 2x/3$ | nearest integer |
|---|---|---|
| 0 | 0 | 0 |
| 1 | 0.67 | 1 |
| 2 | 1.33 | 1 |
| 3 | 2.00 | 2 |
| 4 | 2.67 | 3 |
| 5 | 3.33 | 3 |
| 6 | 4.00 | 4 |

**Check.** The program printed `(0,0) (1,1) (2,1) (3,2) (4,3) (5,3) (6,4)`, matching the table.
Bresenham's error term is just a scaled, integer version of "distance from the ideal line to the
pixel centre", so it makes the same choices as rounding, without ever computing a fraction.
:::

## Filling triangles with edge functions

Everything solid in real-time graphics is made of **triangles**. They are the simplest polygon, they
are always flat (three points define a plane) and always convex, which makes the inside test easy.

For a directed edge from $\mathbf{a}$ to $\mathbf{b}$, define the **edge function** at a point
$\mathbf{p}$ as the 2D cross product

$$
E_{ab}(\mathbf{p}) = (b_x - a_x)(p_y - a_y) - (b_y - a_y)(p_x - a_x).
$$

Its sign says which side of the line $\mathbf{p}$ is on; it is zero on the line. A point is inside
the triangle $\mathbf{v}_0\mathbf{v}_1\mathbf{v}_2$ exactly when the three edge functions
$E_{12}, E_{20}, E_{01}$ all have the **same sign** as the triangle's own **signed area**
$E_{01}(\mathbf{v}_2)$ (twice the area, to be precise). The sign of the area tells you the triangle's
**winding**: whether its vertices go round clockwise or anticlockwise on screen.

That gives a rasteriser in three steps, due to Juan Pineda (1988) and still used by GPUs:

1. Find the triangle's **bounding box**, clipped to the screen.
2. Evaluate the three edge functions at the centre of every pixel in the box.
3. Fill the pixels where all three agree in sign.

Edge functions are **affine** in $x$ and $y$: moving one pixel right changes $E$ by a constant. So
hardware evaluates them with additions and can test many pixels in parallel. In NumPy we evaluate
them on a whole grid at once.

```python run
import numpy as np
import matplotlib.pyplot as plt

def edge(a, b, px, py):
    return (b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])

def fill_triangle(img, v0, v1, v2, colour):
    H, W = img.shape[:2]
    xs = [v0[0], v1[0], v2[0]]; ys = [v0[1], v1[1], v2[1]]
    x_lo, x_hi = max(int(np.floor(min(xs))), 0), min(int(np.ceil(max(xs))), W)
    y_lo, y_hi = max(int(np.floor(min(ys))), 0), min(int(np.ceil(max(ys))), H)
    py, px = np.mgrid[y_lo:y_hi, x_lo:x_hi] + 0.5            # pixel centres in the box
    area = edge(v0, v1, v2[0], v2[1])
    if area == 0:
        return                                              # degenerate: no pixels
    w0, w1, w2 = edge(v1, v2, px, py), edge(v2, v0, px, py), edge(v0, v1, px, py)
    inside = (w0 * area >= 0) & (w1 * area >= 0) & (w2 * area >= 0)
    img[y_lo:y_hi, x_lo:x_hi][inside] = colour

img = np.zeros((40, 60, 3))
fill_triangle(img, (5, 35), (30, 3), (55, 30), [1, 0.6, 0.1])
fill_triangle(img, (2, 2), (20, 4), (8, 20), [0.2, 0.5, 1.0])     # the other winding works too
print("orange pixels:", int((img[..., 1] == 0.6).sum()), "  exact area:", abs(5*(3-30) + 30*(30-35) + 55*(35-3)) / 2)
plt.imshow(img, interpolation="nearest"); plt.title("Triangles filled with edge functions")
```

When two triangles share an edge, a pixel centre lying exactly on that edge would be filled by
both (or neither). GPUs break such ties with the **top-left rule**: a pixel on an edge belongs to
the triangle only if that edge is a top edge or a left edge. Then every pixel is drawn exactly once,
which matters when triangles are transparent.

### Barycentric coordinates

Divide each edge function by the signed area and you get three numbers that sum to 1:

$$
\lambda_0 = \frac{E_{12}(\mathbf{p})}{E_{01}(\mathbf{v}_2)},\quad
\lambda_1 = \frac{E_{20}(\mathbf{p})}{E_{01}(\mathbf{v}_2)},\quad
\lambda_2 = \frac{E_{01}(\mathbf{p})}{E_{01}(\mathbf{v}_2)},\qquad
\mathbf{p} = \lambda_0\mathbf{v}_0 + \lambda_1\mathbf{v}_1 + \lambda_2\mathbf{v}_2.
$$

These are the **barycentric coordinates** of $\mathbf{p}$: the weights that express it as a
weighted average of the corners. Each $\lambda_i$ is 1 at vertex $i$ and 0 on the opposite edge, and
$\mathbf{p}$ is inside exactly when all three are non-negative. They are how a rasteriser blends
anything stored at the vertices (colour, depth, texture coordinates, normals) across the triangle:
the value at $\mathbf{p}$ is $\lambda_0 c_0 + \lambda_1 c_1 + \lambda_2 c_2$.

## From 3D to the screen: projection

So far the vertices were already in pixels. Real vertices live in 3D. After the model and view
matrices of lesson 2 they are in **camera space**: camera at the origin looking down $-z$. A
**pinhole camera** maps a point $(x, y, z)$ with $z < 0$ to the image plane at distance $d$ by similar
triangles:

$$
x' = \frac{d\,x}{-z}, \qquad y' = \frac{d\,y}{-z}.
$$

Dividing by depth is what makes far things small. It is not linear, but homogeneous coordinates
absorb it: let a matrix produce a $w$ equal to $-z$, and **divide by $w$** afterwards. The standard
**perspective projection matrix** (as used by OpenGL and WebGL) with vertical field of view
$\varphi$, aspect ratio $a = W/H$ and near and far planes at distances $n$ and $f$ is

$$
P = \begin{pmatrix}
\frac{c}{a} & 0 & 0 & 0 \\
0 & c & 0 & 0 \\
0 & 0 & \frac{f + n}{n - f} & \frac{2fn}{n - f} \\
0 & 0 & -1 & 0
\end{pmatrix}, \qquad c = \frac{1}{\tan(\varphi/2)}.
$$

The last row copies $-z$ into $w$. The pipeline from camera space to pixels is then:

1. **Clip space**: $(x_c, y_c, z_c, w_c) = P\,(x, y, z, 1)$. Points inside the viewing **frustum**
   (the truncated pyramid the camera sees) satisfy $-w_c \le x_c, y_c, z_c \le w_c$. Triangles
   crossing its boundary are **clipped** here (lesson 7).
2. **Perspective divide**: $(x_n, y_n, z_n) = (x_c, y_c, z_c)/w_c$, the **normalised device
   coordinates** (NDC), each in $[-1, 1]$. The near plane maps to $z_n = -1$, the far plane to $+1$.
3. **Viewport transform** to pixels: $x_p = \tfrac{x_n + 1}{2} W$, $y_p = \tfrac{1 - y_n}{2} H$.
   The minus sign flips y, because NDC has y up and images have y down.

```python run
import numpy as np

def perspective(fovy_deg, aspect, near, far):
    c = 1 / np.tan(np.radians(fovy_deg) / 2)
    return np.array([[c / aspect, 0, 0, 0],
                     [0, c, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)],
                     [0, 0, -1, 0]])

P = perspective(90, 1.0, 1, 10)
for p in [(0, 0, -1), (1, 1, -1), (1, 1, -2), (2, 2, -10), (0, 0, -10)]:
    clip = P @ [*p, 1]
    ndc = clip[:3] / clip[3]
    print(f"camera {p!s:13s} -> w = {clip[3]:4.1f}, NDC = {np.round(ndc, 3)}")
```

The point $(1, 1, -1)$ on the near plane lands at the corner $(1, 1)$ of NDC, while $(1, 1, -2)$, twice as
far away, lands halfway to the centre: perspective. Notice also that NDC depth is not spread evenly:
$z = -2$ already maps to $0.111$ and $z = -5$ to $0.778$, more than halfway from $-1$ to $1$. Most depth precision is spent near
the camera, which is why you should never set the near plane closer than you need.

## Visibility and the z-buffer

When triangles overlap on screen, which one do we see? The **painter's algorithm** sorts triangles
far to near and draws them in that order, letting near ones paint over far ones. It fails when
triangles intersect each other or overlap cyclically (A in front of B in front of C in front of A),
and sorting every frame costs time.

The **z-buffer** (or **depth buffer**), introduced by Ed Catmull in 1974, solves visibility one pixel
at a time. Keep a second image, `depth`, initialised to $+\infty$. For each pixel a triangle covers
(each **fragment**), compute its depth by interpolating the vertices' NDC $z$ with barycentric
coordinates; if it is smaller than `depth[y, x]`, write the colour and the new depth, otherwise
discard the fragment. Order no longer matters, and intersecting triangles are handled exactly. The
cost is one depth value per pixel, a price every GPU pays. (NDC $z$ is affine in screen position,
so interpolating it linearly with screen-space barycentrics is exactly right. Lesson 5 shows that
the same is *not* true of other attributes.)

:::example Two intersecting triangles
**Problem.** A red triangle tilts back to front through a blue one. Show that sorting by average
depth gets it wrong and the z-buffer gets it right.

**Plan.** Give each vertex a screen position and a depth. Draw with the painter's algorithm (sort by
mean depth) and with a z-buffer, and compare.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

def edge(a, b, px, py):
    return (b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])

def draw(img, depth, V, colour, use_depth):
    H, W = depth.shape
    py, px = np.mgrid[0:H, 0:W] + 0.5
    area = edge(V[0], V[1], *V[2][:2])
    l0, l1, l2 = edge(V[1], V[2], px, py) / area, edge(V[2], V[0], px, py) / area, edge(V[0], V[1], px, py) / area
    inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
    z = l0 * V[0][2] + l1 * V[1][2] + l2 * V[2][2]          # interpolated depth
    if use_depth:
        inside &= z < depth
    img[inside] = colour
    depth[inside] = z[inside]

blue = [(5, 5, 0.5), (75, 10, 0.5), (40, 55, 0.5)]           # flat, at depth 0.5
red = [(10, 50, 0.1), (70, 45, 0.1), (40, 2, 0.9)]           # near at the bottom, far at the top
tris = [(blue, [0.2, 0.4, 1]), (red, [1, 0.2, 0.2])]

fig, axes = plt.subplots(1, 2, figsize=(9, 3.5))
for ax, use_depth in zip(axes, [False, True]):
    img, depth = np.ones((60, 80, 3)), np.full((60, 80), np.inf)
    order = sorted(tris, key=lambda t: -np.mean([v[2] for v in t[0]])) if not use_depth else tris
    for V, col in order:
        draw(img, depth, V, col, use_depth)
    ax.imshow(img); ax.set_title("z-buffer" if use_depth else "painter's (sorted by mean depth)"); ax.axis("off")
print("mean depths: blue 0.5, red", round(np.mean([0.1, 0.1, 0.9]), 3))
```

**Check.** Red's mean depth is $0.367$, nearer than blue's $0.5$, so the painter draws all of red on
top. But red's top vertex is at depth $0.9$, behind blue, so the top of red should be hidden. The
z-buffer image shows red passing *through* blue along the line where the two depths are equal,
which no ordering of whole triangles can produce.
:::

## Putting it together: a rasterised cube

Here is the whole pipeline in one block: a cube's 8 vertices and 12 triangles, a model rotation, a
look-at camera, perspective projection, the divide, the viewport map and a z-buffered triangle
filler. Each face gets a flat colour. This is, in miniature, what a GPU does.

```python run
import numpy as np
import matplotlib.pyplot as plt

def look_at(eye, target, up):
    eye, target, up = (np.asarray(v, float) for v in (eye, target, up))
    f = (target - eye) / np.linalg.norm(target - eye)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = r, u, -f
    V[:3, 3] = -V[:3, :3] @ eye
    return V

def perspective(fovy_deg, aspect, near, far):
    c = 1 / np.tan(np.radians(fovy_deg) / 2)
    return np.array([[c / aspect, 0, 0, 0], [0, c, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]])

def rot_y(t):
    c, s = np.cos(t), np.sin(t)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]])

def edge(a, b, px, py):
    return (b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])

def raster(img, depth, S, colour):
    """S: 3 screen-space vertices (x, y, z_ndc). z-buffered flat fill."""
    H, W = depth.shape
    x_lo, x_hi = max(int(S[:, 0].min()), 0), min(int(np.ceil(S[:, 0].max())), W)
    y_lo, y_hi = max(int(S[:, 1].min()), 0), min(int(np.ceil(S[:, 1].max())), H)
    if x_lo >= x_hi or y_lo >= y_hi:
        return
    py, px = np.mgrid[y_lo:y_hi, x_lo:x_hi] + 0.5
    area = edge(S[0], S[1], *S[2][:2])
    if area == 0:
        return
    l0, l1, l2 = (edge(S[1], S[2], px, py) / area, edge(S[2], S[0], px, py) / area,
                  edge(S[0], S[1], px, py) / area)
    z = l0 * S[0, 2] + l1 * S[1, 2] + l2 * S[2, 2]
    box = depth[y_lo:y_hi, x_lo:x_hi]
    hit = (l0 >= 0) & (l1 >= 0) & (l2 >= 0) & (z < box)
    box[hit] = z[hit]
    img[y_lo:y_hi, x_lo:x_hi][hit] = colour

verts = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
faces = [((0, 1, 3), (0, 3, 2)), ((4, 6, 7), (4, 7, 5)), ((0, 4, 5), (0, 5, 1)),
         ((2, 3, 7), (2, 7, 6)), ((0, 2, 6), (0, 6, 4)), ((1, 5, 7), (1, 7, 3))]
colours = [[1, .3, .3], [.3, 1, .3], [.3, .3, 1], [1, 1, .3], [1, .3, 1], [.3, 1, 1]]

W, H = 160, 120
M = rot_y(np.radians(-25))
V = look_at([3, 2.5, 4], [0, 0, 0], [0, 1, 0])
P = perspective(50, W / H, 0.5, 20)
clip = (P @ V @ M @ np.c_[verts, np.ones(8)].T).T          # 8 x 4 clip-space vertices
ndc = clip[:, :3] / clip[:, 3:4]                           # perspective divide
screen = np.c_[(ndc[:, 0] + 1) / 2 * W, (1 - ndc[:, 1]) / 2 * H, ndc[:, 2]]

img, depth = np.full((H, W, 3), 0.1), np.full((H, W), np.inf)
for (t1, t2), col in zip(faces, colours):
    for tri in (t1, t2):
        raster(img, depth, screen[list(tri)], col)
print("pixels covered:", int(np.isfinite(depth).sum()), " depth range:",
      np.round(depth[np.isfinite(depth)].min(), 3), "to", np.round(depth[np.isfinite(depth)].max(), 3))
plt.imshow(img); plt.axis("off"); plt.title("12 triangles, perspective, z-buffer")
```

Change the rotation angle or the eye position and run it again. Every face that turns away from you
is hidden by the z-buffer. A real renderer would not even rasterise them: in a closed mesh whose
triangles are all wound the same way, a triangle seen from behind appears with the opposite winding
on screen, so its signed area has the other sign and it can be skipped before rasterising. This is
**back-face culling**, and it removes about half the work for free.

## Interpolating attributes, and the perspective trap

Barycentric interpolation in screen space is exactly right for NDC depth, but **wrong for almost
everything else**. The perspective divide squeezes the far part of a triangle, so equal steps on
screen are *not* equal steps on the surface. A texture coordinate interpolated with screen-space
weights slides and bends (you will see the effect in lesson 5; it was famous on 1990s games
consoles that skipped the correction).

The fix uses a neat fact: although an attribute $u$ is not affine in screen space, both $u/w$ and
$1/w$ are. So interpolate those two with the screen-space barycentrics $\lambda_i$ and divide:

$$
u(\mathbf{p}) = \frac{\sum_i \lambda_i\, u_i / w_i}{\sum_i \lambda_i / w_i},
$$

where $w_i$ is vertex $i$'s clip-space $w$ (its distance in front of the camera). When all three
$w_i$ are equal (a triangle facing the camera squarely) this reduces to ordinary interpolation.
GPUs apply the correction to every attribute automatically; in GLSL you can ask for the cheaper
uncorrected version with the `noperspective` qualifier.

```python run
import numpy as np

# A segment from a near vertex (w = 1, u = 0) to a far vertex (w = 4, u = 1).
w = np.array([1.0, 4.0]); u = np.array([0.0, 1.0])
for s in [0.25, 0.5, 0.75]:                     # fraction of the way across the SCREEN
    lam = np.array([1 - s, s])
    naive = lam @ u
    correct = (lam @ (u / w)) / (lam @ (1 / w))
    print(f"screen fraction {s:.2f}: naive u = {naive:.3f}, perspective-correct u = {correct:.3f}")
```

Halfway across the screen you are only $0.2$ of the way along the surface: the near half of the
segment takes up most of the screen, as it should.

:::warning Common mistakes
1. **Forgetting the perspective divide**, or dividing $w$ by itself and then using it. Keep $w$
   (you need it for perspective-correct interpolation) and divide only $x$, $y$, $z$.
2. **Sampling at pixel corners.** Test pixel *centres*, $(j + 0.5, i + 0.5)$, or the image shifts by
   half a pixel and thin triangles vanish unpredictably.
3. **Assuming one winding.** Users and file formats supply both. Either use the sign of the area
   (as above) or cull deliberately, but do not lose half your triangles by accident.
4. **Flipping y twice or not at all.** NDC has y up; images have y down. The viewport map flips it
   exactly once.
5. **Interpolating attributes linearly in screen space** under perspective. Interpolate $u/w$ and
   $1/w$ and divide.
6. **A near plane that is far too close.** Setting $n = 0.0001$ to avoid clipping crushes the depth
   precision and causes **z-fighting**: distant surfaces flicker as their depths round to the same
   value.
:::

:::quiz Quick check
- q: "Bresenham's algorithm draws the line from (0, 0) to (3, 9). How many pixels does it light?"
  options: ["4", "9", "10", "12"]
  answer: C
  solution: |
    1. The line is steep: y changes by 9, x by only 3, so y is the major axis.
    2. Bresenham plots one pixel per step of the major axis, including both end points: 9 + 1 = **10** pixels.
    3. A counts columns (that would leave gaps). B forgets an end point. D adds the two lengths, which would give a thicker, 4-connected line.
- q: "A triangle's signed area is negative. A pixel's three edge functions are −3, −1 and −7. What follows? Select all that apply."
  type: multi
  options: ["The pixel is inside the triangle", "The pixel is outside, because the edge functions are negative", "Its barycentric coordinates are all positive", "The triangle has the opposite winding to one with positive area"]
  answer: [A, C, D]
  solution: |
    1. Inside means the three edge functions share the sign of the area. All are negative, like the area, so the pixel is inside (A); B ignores the area's sign.
    2. Barycentrics are edge function / area: negative / negative is positive (C).
    3. The sign of the area encodes winding, so a negative area means the opposite winding (D).
- q: "With the OpenGL-style perspective matrix, what is clip-space w for a camera-space point with z = −5?"
  options: ["−5", "5", "1/5", "1"]
  answer: B
  solution: |
    1. The bottom row of P is (0, 0, −1, 0), so w = −z.
    2. With z = −5, w = **5**: the distance in front of the camera.
    3. A forgets the minus sign (then every visible point would have negative w). C is what you multiply by after the divide. D is w before projection.
- q: "Why does the z-buffer handle intersecting triangles when the painter's algorithm cannot?"
  options: ["It sorts triangles more accurately", "It decides visibility separately for every pixel instead of for whole triangles", "It splits intersecting triangles into smaller ones", "It draws triangles front to back"]
  answer: B
  solution: |
    1. The z-buffer compares depths per fragment: at each pixel, the nearest surface wins.
    2. Intersecting triangles are in front at some pixels and behind at others, which only a per-pixel decision can capture: **B**.
    3. A and D are still whole-triangle orderings, which cannot represent "partly in front". C describes a different (expensive) fix used by some painter's-style renderers, not the z-buffer.
:::

## Exercises

:::exercise [easy] Inside or outside?
Write `edge(a, b, p)` (the 2D edge function for points given as pairs) and `inside(v0, v1, v2, p)`
that returns `True` when `p` is inside the triangle or on its boundary, for **either** winding.

```python starter
def edge(a, b, p):
    pass

def inside(v0, v1, v2, p):
    pass
```

```python tests
assert edge((0, 0), (1, 0), (0, 1)) == 1, "(0, 1) gives +1 against the edge from (0, 0) to (1, 0)"
assert edge((0, 0), (1, 0), (0, -1)) == -1
tri = [(0, 0), (4, 0), (0, 4)]
assert inside(*tri, (1, 1)) and not inside(*tri, (3, 3))
assert inside(tri[0], tri[2], tri[1], (1, 1)), "must work for the other winding too"
assert inside(*tri, (2, 0)), "points on an edge count as inside"
assert not inside(*tri, (-0.1, 1))
```

:::solution
```python
def edge(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

def inside(v0, v1, v2, p):
    area = edge(v0, v1, v2)
    w0, w1, w2 = edge(v1, v2, p), edge(v2, v0, p), edge(v0, v1, p)
    if area < 0:
        w0, w1, w2 = -w0, -w1, -w2
    return w0 >= 0 and w1 >= 0 and w2 >= 0
```
Multiplying every edge function by the sign of the area turns "all have the area's sign" into
"all are non-negative", so one test handles both windings. Using `>= 0` includes the boundary.
:::
:::

:::exercise [easy] The viewport map
Write `ndc_to_pixel(xn, yn, W, H)` that maps NDC coordinates in $[-1, 1]$ to continuous pixel
coordinates with y pointing down, returning `(x, y)`.

```python starter
def ndc_to_pixel(xn, yn, W, H):
    pass
```

```python tests
assert ndc_to_pixel(-1, 1, 640, 480) == (0, 0), "top-left corner of NDC is pixel (0, 0)"
assert ndc_to_pixel(1, -1, 640, 480) == (640, 480), "bottom-right corner"
assert ndc_to_pixel(0, 0, 640, 480) == (320, 240), "centre"
assert ndc_to_pixel(0.5, 0.5, 200, 100) == (150, 25)
```

:::solution
```python
def ndc_to_pixel(xn, yn, W, H):
    return ((xn + 1) / 2 * W, (1 - yn) / 2 * H)
```
$(x_n + 1)/2$ maps $[-1, 1]$ to $[0, 1]$; multiplying by the width gives pixels. For y we use
$(1 - y_n)/2$ instead, which maps $y_n = 1$ (top) to 0, because image rows count downward.
:::
:::

:::exercise [medium] Barycentric coordinates
Write `barycentric(v0, v1, v2, p)` returning the tuple $(\lambda_0, \lambda_1, \lambda_2)$ for 2D points.
Then use it in `interpolate(v0, v1, v2, c0, c1, c2, p)` to blend three values (numbers or NumPy
arrays) stored at the vertices.

```python starter
import numpy as np

def barycentric(v0, v1, v2, p):
    pass

def interpolate(v0, v1, v2, c0, c1, c2, p):
    pass
```

```python tests
import numpy as np
v = [(0, 0), (4, 0), (0, 4)]
assert np.allclose(barycentric(*v, (0, 0)), (1, 0, 0)), "at vertex 0"
assert np.allclose(barycentric(*v, (2, 2)), (0, 0.5, 0.5)), "midpoint of the edge from v1 to v2"
l = barycentric(*v, (1, 1))
assert np.isclose(sum(l), 1) and np.allclose(l, (0.5, 0.25, 0.25))
assert np.allclose(barycentric(v[0], v[2], v[1], (1, 1)), (0.5, 0.25, 0.25)), "winding must not matter"
col = interpolate(*v, np.array([1, 0, 0]), np.array([0, 1, 0]), np.array([0, 0, 1]), (1, 1))
assert np.allclose(col, [0.5, 0.25, 0.25])
```

:::hint
Each $\lambda_i$ is the edge function of the edge *opposite* vertex $i$, divided by the signed area.
Because both numerator and denominator change sign together when the winding flips, the result
does not depend on winding.
:::

:::solution
```python
import numpy as np

def _edge(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

def barycentric(v0, v1, v2, p):
    area = _edge(v0, v1, v2)
    return (_edge(v1, v2, p) / area, _edge(v2, v0, p) / area, _edge(v0, v1, p) / area)

def interpolate(v0, v1, v2, c0, c1, c2, p):
    l0, l1, l2 = barycentric(v0, v1, v2, p)
    return l0 * np.asarray(c0) + l1 * np.asarray(c1) + l2 * np.asarray(c2)
```
$\lambda_0$ is the ratio of the area of the sub-triangle $\mathbf{p}\mathbf{v}_1\mathbf{v}_2$ to the
whole triangle, which is why it is 1 at $\mathbf{v}_0$ and 0 on the opposite edge. At $(1, 1)$ the
sub-triangle opposite $\mathbf{v}_0$ has area 4 out of 8, giving $\tfrac12$, and the other two share the
rest equally by symmetry. This is exactly how a GPU blends vertex colours (before perspective
correction).
:::
:::

:::exercise [medium] Bresenham in every direction
Write `line_pixels(x0, y0, x1, y1)` returning the list of integer pixels on the line, in order from
the first point to the second, for any direction, using integer arithmetic only.

```python starter
def line_pixels(x0, y0, x1, y1):
    pass
```

```python tests
assert line_pixels(0, 0, 6, 4) == [(0, 0), (1, 1), (2, 1), (3, 2), (4, 3), (5, 3), (6, 4)]
assert line_pixels(2, 2, 2, 2) == [(2, 2)], "a single point"
for (x0, y0, x1, y1) in [(0, 0, 7, -3), (5, 5, -2, 9), (3, -4, -1, -9), (0, 0, 0, 5)]:
    px = line_pixels(x0, y0, x1, y1)
    assert px[0] == (x0, y0) and px[-1] == (x1, y1), "must start and end at the end points"
    assert len(px) == max(abs(x1 - x0), abs(y1 - y0)) + 1, "one pixel per step of the major axis"
    for (a, b), (c, d) in zip(px, px[1:]):
        assert max(abs(a - c), abs(b - d)) == 1, "consecutive pixels must touch"
    if abs(x1 - x0) >= abs(y1 - y0) and x1 != x0:
        for x, y in px:
            ideal = y0 + (y1 - y0) * (x - x0) / (x1 - x0)
            assert abs(y - ideal) <= 0.5 + 1e-9, "pixels must stay within half a pixel of the line"
```

:::hint
Use the compact form from the lesson: keep `dx = abs(x1 - x0)` and `dy = -abs(y1 - y0)`, the step
signs `sx`, `sy`, and `err = dx + dy`. In each loop: record the pixel, stop at the end, set
`e2 = 2 * err`, and step x if `e2 >= dy`, step y if `e2 <= dx`.
:::

:::solution
```python
def line_pixels(x0, y0, x1, y1):
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    out = []
    while True:
        out.append((x0, y0))
        if x0 == x1 and y0 == y1:
            return out
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
```
`err` measures, in integer units scaled by $2\,dx\,dy$, how far the current pixel is from the ideal
line. The two tests decide independently whether stepping in x and in y each bring us closer, so
diagonal steps happen when both do. Storing `dy` as a negative number lets one formula cover all
octants.
:::
:::

:::exercise [medium] The perspective matrix
Write `perspective(fovy_deg, aspect, near, far)` returning the $4\times 4$ OpenGL-style matrix, and
`project(P, p)` that maps a camera-space 3-vector to NDC (a 3-vector).

```python starter
import numpy as np

def perspective(fovy_deg, aspect, near, far):
    pass

def project(P, p):
    pass
```

```python tests
import numpy as np
P = perspective(90, 2.0, 1.0, 100.0)
assert np.isclose(project(P, [0, 0, -1])[2], -1), "near plane maps to z = -1"
assert np.isclose(project(P, [0, 0, -100])[2], 1), "far plane maps to z = +1"
assert np.allclose(project(P, [0, 1, -1])[:2], [0, 1]), "with a 90 degree fov, y = -z is the top edge"
assert np.allclose(project(P, [2, 0, -1])[:2], [1, 0]), "aspect 2: the frustum is twice as wide"
assert np.allclose(project(P, [0, 1, -4])[:2], [0, 0.25]), "four times as far looks four times smaller"
assert np.allclose((P @ [3, 4, -7, 1])[3], 7), "w must equal -z"
```

:::solution
```python
import numpy as np

def perspective(fovy_deg, aspect, near, far):
    c = 1 / np.tan(np.radians(fovy_deg) / 2)
    return np.array([[c / aspect, 0, 0, 0],
                     [0, c, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)],
                     [0, 0, -1, 0]])

def project(P, p):
    clip = P @ np.append(np.asarray(p, dtype=float), 1.0)
    return clip[:3] / clip[3]
```
The $c = 1/\tan(\varphi/2)$ entries scale the frustum so that its edges land at $\pm 1$ after the
divide. The third row is chosen so that $z_c / w_c$ equals $-1$ at $z = -n$ and $+1$ at $z = -f$: two
conditions that fix its two unknowns. Check the first by substituting $z = -n$:
$z_c = \tfrac{-n(f+n) + 2fn}{n-f} = \tfrac{n(f-n)}{n-f} = -n$ and $w_c = n$, so $z_n = -1$.
:::
:::

:::exercise [hard] A z-buffered rasteriser
Write `render(tris, colours, W, H)` where `tris` is a list of triangles, each a list of three
`(x, y, z)` screen-space vertices (pixels, with depth), and `colours` a matching list of RGB triples.
Return `(img, depth)`: a `(H, W, 3)` image with a black background and a `(H, W)` depth buffer
filled with `np.inf` where nothing was drawn. Test pixel centres, accept either winding, include
edges, and keep the nearest fragment (smaller z). Skip degenerate triangles.

```python starter
import numpy as np

def render(tris, colours, W, H):
    pass
```

```python tests
import numpy as np
far = [(0, 0, 0.8), (10, 0, 0.8), (0, 10, 0.8)]
near = [(10, 10, 0.2), (0, 10, 0.2), (10, 0, 0.2)]
for order in ([far, near], [near, far]):
    cols = [(1, 0, 0), (0, 1, 0)] if order[0] is far else [(0, 1, 0), (1, 0, 0)]
    img, depth = render(order, cols, 10, 10)
    assert img.shape == (10, 10, 3) and depth.shape == (10, 10)
    assert np.allclose(img[1, 1], (1, 0, 0)) and np.allclose(img[8, 8], (0, 1, 0))
    assert np.isclose(depth[1, 1], 0.8) and np.isclose(depth[8, 8], 0.2)
img, depth = render([[(0, 0, 0.5), (8, 0, 0.5), (0, 8, 0.5)]], [(1, 1, 1)], 10, 10)
assert np.isinf(depth[9, 9]) and np.allclose(img[9, 9], 0), "background stays black and infinitely far"
assert int(np.isfinite(depth).sum()) == 36, "a right triangle with legs 8 covers 36 pixel centres"
tilted = [(0, 0, 0.0), (20, 0, 1.0), (0, 20, 0.0)]
_, d = render([tilted], [(1, 1, 1)], 20, 20)
assert np.isclose(d[0, 9], 0.475), "depth must be interpolated with barycentric coordinates"
img, _ = render([[(1, 1, 0), (5, 5, 0), (9, 9, 0)]], [(1, 1, 1)], 10, 10)
assert img.sum() == 0, "degenerate triangles draw nothing"
```

:::hint
Loop over triangles; for each, vectorise over the pixels of its bounding box (or the whole image,
which is simpler and fine here). Compute the three barycentric coordinates by dividing edge
functions by the signed area, interpolate z, and update only where all three are $\ge 0$ **and**
z is less than the stored depth.
:::

:::solution
```python
import numpy as np

def render(tris, colours, W, H):
    img = np.zeros((H, W, 3))
    depth = np.full((H, W), np.inf)
    py, px = np.mgrid[0:H, 0:W] + 0.5
    def e(a, b):
        return (b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])
    for (v0, v1, v2), col in zip(tris, colours):
        area = (v1[0] - v0[0]) * (v2[1] - v0[1]) - (v1[1] - v0[1]) * (v2[0] - v0[0])
        if area == 0:
            continue
        l0, l1, l2 = e(v1, v2) / area, e(v2, v0) / area, e(v0, v1) / area
        z = l0 * v0[2] + l1 * v1[2] + l2 * v2[2]
        hit = (l0 >= 0) & (l1 >= 0) & (l2 >= 0) & (z < depth)
        depth[hit] = z[hit]
        img[hit] = col
    return img, depth
```
The two-triangle test draws the same scene in both orders and expects the same picture, which is
the whole point of the z-buffer: the result does not depend on drawing order. Dividing by the
signed area makes the barycentrics positive inside for either winding. The tilted triangle checks
the depth interpolation: at the pixel centre $(9.5, 0.5)$ the weight of the far vertex is
$\lambda_1 = 9.5/20 = 0.475$, so $z = 0.475$.
:::
:::

:::exercise [hard] Perspective-correct interpolation
Write `perspective_interp(lam, w, attr)` where `lam` holds the three **screen-space** barycentric
coordinates of a fragment, `w` the three vertices' clip-space $w$ values and `attr` the three vertex
values of an attribute (numbers, or arrays of the same shape). Return the perspective-correct value.

```python starter
import numpy as np

def perspective_interp(lam, w, attr):
    pass
```

```python tests
import numpy as np
assert np.isclose(perspective_interp([0.5, 0.5, 0], [1, 4, 1], [0, 1, 0]), 0.2), "halfway on screen is 20% along the surface"
assert np.isclose(perspective_interp([0.2, 0.3, 0.5], [2, 2, 2], [10, 20, 30]), 2 + 6 + 15), "equal w: ordinary interpolation"
assert np.isclose(perspective_interp([1, 0, 0], [3, 5, 7], [4, 8, 9]), 4), "at a vertex you get its own value"
uv = perspective_interp([0.25, 0.25, 0.5], [1, 2, 4], [np.array([0, 0]), np.array([1, 0]), np.array([0, 1])])
assert np.allclose(uv, [0.125 / 0.5, 0.125 / 0.5]), "works for vector attributes"
```

:::hint
Compute the weights $\lambda_i / w_i$, multiply them into the attributes, sum, and divide by the
sum of the weights. For vector attributes, `np.tensordot(weights, np.asarray(attr, dtype=float), axes=1)`
does the weighted sum along the first axis.
:::

:::solution
```python
import numpy as np

def perspective_interp(lam, w, attr):
    k = np.asarray(lam, dtype=float) / np.asarray(w, dtype=float)
    a = np.asarray(attr, dtype=float)
    return np.tensordot(k, a, axes=1) / k.sum()
```
The divide by $w$ squeezes far parts of a triangle, so the attribute is not affine on screen; but
$u/w$ and $1/w$ are, because they are what you get by dividing affine functions of position by the
same $w$. Interpolating both linearly and dividing recovers $u$. In the first test the far vertex
has $w = 4$, so its weight is $0.5/4 = 0.125$ against $0.5$ for the near one, and the result is
$0.125/0.625 = 0.2$. In the vector test the weights are $0.25, 0.125, 0.125$, summing to $0.5$.
:::
:::

:::summary
- **Rasterisation** turns triangles into pixels. **Bresenham** draws lines with integer additions; triangles are filled with **edge functions**, which are affine and test inside/outside by sign.
- Normalising edge functions gives **barycentric coordinates** $\lambda_i$, which sum to 1 and blend vertex attributes.
- The pipeline: camera space → (projection matrix) → **clip space** → (divide by $w$) → **NDC** $[-1, 1]^3$ → (viewport, flip y) → pixels. The projection matrix puts $-z$ in $w$, so the divide makes far things small.
- The **z-buffer** stores the nearest depth per pixel and keeps a fragment only if it is nearer; it handles any order and intersecting triangles, unlike the painter's algorithm.
- **Back-face culling** skips triangles whose screen winding shows they face away.
- NDC depth interpolates linearly on screen, but other attributes need **perspective-correct** interpolation of $u/w$ and $1/w$.
:::
