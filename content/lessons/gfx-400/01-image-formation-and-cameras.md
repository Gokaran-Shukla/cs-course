---
title: "Image formation and cameras"
minutes: 110
objectives:
  - "Derive perspective projection from the pinhole model and predict vanishing points"
  - "Write a camera as intrinsics and extrinsics, $P = K[R \\mid t]$, and move between pixels, rays and world points"
  - "Model radial lens distortion and remove it by fixed-point iteration"
  - "Calibrate a camera from known 3D points with the direct linear transform and decompose the result into $K$, $R$ and $t$"
  - "Explain how light becomes pixel values: fall-off, shot noise and the camera's processing"
---

Stand in the middle of a straight road and take a photo with your phone. The two edges of the road, which never meet in
the world, meet in the picture at a point on the horizon. A door ten metres away is half as tall in the image as the same
door five metres away. And yet the measuring-tape app on the same phone can tell you, from pictures alone, that the door
is 2.03 m tall. To do that, the phone needs an exact mathematical model of how a 3D point becomes a pixel. This lesson
builds that model, the foundation of everything else in computer vision, and then shows how to measure its numbers for a
real camera.

You met the graphics version of this pipeline in gfx-300 (model, view and projection matrices). Vision runs it in
reverse: given pixels, recover the camera and the world. The two fields use the same mathematics with different
conventions, and we will be careful about the differences.

## The pinhole camera and perspective projection

A **pinhole camera** is a dark box with a tiny hole in one side. Each point of the scene sends exactly one ray through
the hole onto the back wall, the **image plane**, so the wall shows a sharp, upside-down picture. Real cameras replace
the hole by a lens, which gathers far more light but, to first order, bends rays to the same places. The pinhole model
is the mathematical abstraction of every camera you will meet.

Put the hole, the **centre of projection** or **optical centre**, at the origin. In the **camera frame** used throughout
computer vision, $x$ points right, $y$ points *down* and $z$ points forward along the **optical axis**, out of the camera
into the scene. Put a virtual image plane in front of the centre at distance $f$, the **focal length** (this avoids the
upside-down image without changing any geometry).

```text
            image plane (z = f)
                 |
    scene point  |   x
      (X, Y, Z)  |   *  <- image of the point
            *    |  /
             \   | /
              \  |/
               \ /
                O ---------------> z (optical axis)
           optical centre
```

By similar triangles, the point $(X, Y, Z)$ meets the image plane at

$$
x = f\,\frac{X}{Z}, \qquad y = f\,\frac{Y}{Z}.
$$

That division by depth $Z$ is **perspective projection**, and it explains the road photo. Distant things shrink in
proportion to $1/Z$. A line in 3D projects to a line in the image (a plane through the centre cuts the image plane in a
line). But parallel lines do not stay parallel: take the line $\mathbf{X}(s) = \mathbf{A} + s\,\mathbf{d}$ with
direction $\mathbf{d} = (d_x, d_y, d_z)$, $d_z \neq 0$. As $s \to \infty$,

$$
x(s) = f\,\frac{A_x + s d_x}{A_z + s d_z} \;\longrightarrow\; f\,\frac{d_x}{d_z},
$$

which does not depend on the starting point $\mathbf{A}$. Every line with direction $\mathbf{d}$ ends at the same image
point, the **vanishing point** of that direction. Lines parallel to the image plane ($d_z = 0$) have no finite vanishing
point and stay parallel in the picture.

**Homogeneous coordinates** (from gfx-300) turn the division into a matrix product followed by a single division at the
end: write the image point as $(u, v, w)$ and recover pixels as $(u/w, v/w)$. Then $\lambda\,(x, y, 1)^\top =
\operatorname{diag}(f, f, 1)\,(X, Y, Z)^\top$ with $\lambda = Z$.

```python run
import numpy as np

f = 800.0                      # focal length, in pixels
cx, cy = 320.0, 240.0          # principal point: the centre of a 640 x 480 image
K = np.array([[f, 0, cx],
              [0, f, cy],
              [0, 0, 1.0]])

def project(K, Xc):
    """Project N x 3 points in the camera frame to N x 2 pixel coordinates."""
    x = Xc @ K.T                    # homogeneous image points, one per row
    return x[:, :2] / x[:, 2:3]     # the perspective division by depth

# The two rails of a track, 1.5 m apart and 1.6 m below the camera (y points down)
Z = np.array([2.0, 5.0, 10.0, 20.0, 50.0, 1000.0])
for X in (-0.75, 0.75):
    rail = np.column_stack([np.full_like(Z, X), np.full_like(Z, 1.6), Z])
    print(f"rail X={X:+.2f}:", np.round(project(K, rail), 1).tolist())
print("vanishing point of d = (0, 0, 1):", (K @ [0, 0, 1.0])[:2])
```

Both rails crawl towards pixel $(320, 240)$, the vanishing point of the forward direction, which here is the image
centre. Their image separation, $f \cdot 1.5 / Z$, halves every time the distance doubles.

```python run
import numpy as np
import matplotlib.pyplot as plt

K = np.array([[500.0, 0, 320], [0, 500.0, 240], [0, 0, 1]])
# A unit cube, turned 30 degrees about the vertical axis, 4 m in front of the camera
c, s = np.cos(np.radians(30)), np.sin(np.radians(30))
Ry = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
V = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
V = V @ Ry.T + [0.3, 0.2, 4.0]
uv = (V @ K.T)[:, :2] / (V @ K.T)[:, 2:]
edges = [(i, j) for i in range(8) for j in range(i + 1, 8) if bin(i ^ j).count("1") == 1]
fig, ax = plt.subplots(figsize=(5, 4))
for i, j in edges:
    ax.plot(*uv[[i, j]].T, "k-")
# Extend the four edges that run along the cube's rotated z axis: they meet at one vanishing point
d = Ry @ [0, 0, 1.0]
vp = (K @ d)[:2] / (K @ d)[2]
for i in range(0, 8, 2):            # vertices i and i+1 differ only in z
    ax.plot([uv[i, 0], vp[0]], [uv[i, 1], vp[1]], "r:", lw=0.8)
ax.plot(*vp, "ro")
ax.set_xlim(0, 640); ax.set_ylim(480, 0); ax.set_aspect("equal")
ax.set_title("Parallel edges meet at a vanishing point")
plt.show()
print("vanishing point:", np.round(vp, 1))
```

Here the vanishing point lands near the right edge of the frame, at the height of the principal point because the edges
are horizontal. It often lies far outside the picture: it is a property of the direction, not of what the camera happens
to see.

## Intrinsics: from metres on the sensor to pixels

The sensor measures position in pixels, not metres, and the pixel grid starts at a corner, not at the optical axis. The
**intrinsic matrix** $K$ handles both:

$$
K = \begin{pmatrix} f_x & s & c_x \\ 0 & f_y & c_y \\ 0 & 0 & 1 \end{pmatrix}, \qquad
\lambda \begin{pmatrix} u \\ v \\ 1 \end{pmatrix} = K \begin{pmatrix} X \\ Y \\ Z \end{pmatrix}.
$$

* $f_x = F / p_x$ and $f_y = F / p_y$ are the focal length $F$ (in mm) divided by the pixel pitch (mm per pixel). For
  square pixels $f_x = f_y$. A phone lens with $F = 4.25$ mm and $1.4\ \mu$m pixels has $f \approx 3036$ px.
* $(c_x, c_y)$ is the **principal point**, where the optical axis meets the sensor: near, but rarely exactly at, the
  image centre.
* $s$ is the **skew**, non-zero only if the pixel axes are not perpendicular; it is zero for every modern sensor.

Intrinsics and the **field of view** are two views of one number. Half the image width $W/2$ seen from distance $f_x$
subtends half the horizontal field of view $\theta$:

$$
\tan\frac{\theta}{2} = \frac{W/2}{f_x}.
$$

A wide-angle camera has a small focal length in pixels; a telephoto camera a large one. **Zooming** changes $f$;
moving closer changes $Z$. They are not the same: walking towards a face makes the nose look bigger relative to the
ears, because the nose is proportionally much closer; zooming scales everything equally.

Going backwards, a pixel defines a **ray**, not a point. The **back-projection** of pixel $(u, v)$ is the set of points
$Z\,K^{-1}(u, v, 1)^\top$ for all depths $Z > 0$. Recovering the lost $Z$ is the subject of most of this module.

:::example How far away is the door?
**Problem.** A phone takes $4000 \times 3000$ photos with a horizontal field of view of $70^\circ$. A door known to be
2.0 m tall spans 400 pixels vertically in a photo taken face-on. How far away is it?

**Plan.** Get $f$ in pixels from the field of view, then invert $h = f H / Z$.

**Solution.**

1. $f = (W/2) / \tan(\theta/2) = 2000 / \tan 35^\circ = 2000 / 0.7002 \approx 2856$ px.
2. A face-on door at depth $Z$ has image height $h = f H / Z$, so $Z = f H / h = 2856 \times 2.0 / 400 \approx 14.3$ m.

```python run
import numpy as np
W, fov = 4000, np.radians(70)
f = (W / 2) / np.tan(fov / 2)
Z = f * 2.0 / 400
print(f"f = {f:.0f} px, distance = {Z:.2f} m")
# Check: project the top and bottom of a door at that depth
K = np.array([[f, 0, 2000], [0, f, 1500], [0, 0, 1]])
top, bottom = K @ [0, -1.0, Z], K @ [0, 1.0, Z]
print("image height:", bottom[1] / bottom[2] - top[1] / top[2], "px")
```

**Check.** Projecting a 2 m door at 14.28 m gives back exactly 400 pixels. The "face-on" assumption matters: a tilted
door is foreshortened and would look shorter, which would make us overestimate its distance.
:::

## Extrinsics: where the camera is

Points usually come in a **world frame** shared by many cameras. The **extrinsics** are the rotation $R$ and translation
$\mathbf{t}$ that take world coordinates into the camera frame, $\mathbf{X}_c = R\,\mathbf{X}_w + \mathbf{t}$. Put
together with the intrinsics, a camera is one $3 \times 4$ **projection matrix**:

$$
\lambda\,\tilde{\mathbf{x}} = P\,\tilde{\mathbf{X}}_w, \qquad P = K\,[\,R \mid \mathbf{t}\,].
$$

The tildes mark homogeneous vectors. $P$ has 12 entries but is defined only up to scale (multiplying it by any non-zero
number gives the same pixels), so it has **11 degrees of freedom**: 5 intrinsic ($f_x, f_y, s, c_x, c_y$), 3 for
rotation and 3 for translation. The **camera centre** $\mathbf{C}$ is the one world point that projects to nothing: it
satisfies $R\mathbf{C} + \mathbf{t} = \mathbf{0}$, so $\mathbf{C} = -R^\top\mathbf{t}$ and
$P\,(\mathbf{C}, 1)^\top = \mathbf{0}$. The centre is the **null vector** of $P$.

:::warning Two conventions, one mathematics
Graphics (OpenGL, WebGL, and gfx-300) puts the camera looking down its $-z$ axis with $y$ up. Vision (OpenCV, COLMAP and
most papers) looks down $+z$ with $y$ down, so that $y$ grows with the pixel row. The two camera frames differ by the
rotation $\operatorname{diag}(1, -1, -1)$. Mixing them gives cameras that look backwards and images that are upside down;
when you combine tools, convert once, at the border, and write down which convention each matrix uses.
:::

```python run
import numpy as np

def look_at_cv(eye, target, up=(0, 0, 1)):
    """World-to-camera R, t for a camera at `eye` looking at `target` (vision convention)."""
    eye, target, up = (np.asarray(v, float) for v in (eye, target, up))
    z = target - eye; z /= np.linalg.norm(z)          # forward
    x = np.cross(z, up); x /= np.linalg.norm(x)       # right
    y = np.cross(z, x)                                # down
    R = np.stack([x, y, z])                           # rows are the camera axes in world coordinates
    return R, -R @ eye

K = np.array([[1000.0, 0, 640], [0, 1000.0, 360], [0, 0, 1]])
R, t = look_at_cv(eye=[3, -4, 2], target=[0, 0, 0.5])
P = K @ np.hstack([R, t[:, None]])
print("P =\n", np.round(P, 1))

Xw = np.array([[0, 0, 0.5, 1], [0, 0, 1.5, 1], [1, 0, 0.5, 1]]).T   # target, a point above it, one to its right
x = P @ Xw
print("pixels:\n", np.round((x[:2] / x[2]).T, 1))
print("depths:", np.round(x[2], 3), "(all positive: in front of the camera)")

_, _, Vt = np.linalg.svd(P)
C = Vt[-1, :3] / Vt[-1, 3]
print("camera centre from the null vector of P:", np.round(C, 6))
```

The target lands exactly on the principal point $(640, 360)$; the point above it has a *smaller* row number (up in the
image); the point to its right in the world lands to the right in the image. The SVD recovers the eye position from $P$
alone, which is the first hint that a camera can be measured from its images.

## Lens distortion

Real lenses bend straight lines, most visibly near the edges of wide-angle shots: **barrel distortion** bows lines
outwards, **pincushion distortion** pinches them inwards. The standard **radial distortion** model acts on
**normalised image coordinates** $\mathbf{n} = (X/Z, Y/Z)$, that is, before $K$ is applied:

$$
\mathbf{n}_d = \mathbf{n}\,(1 + k_1 r^2 + k_2 r^4), \qquad r^2 = n_x^2 + n_y^2,
$$

and then $(u, v) = (f_x n_{d,x} + c_x,\ f_y n_{d,y} + c_y)$. Negative $k_1$ gives barrel distortion. Full models (such as
the one in OpenCV) add higher powers and **tangential** terms for a lens not quite parallel to the sensor; fisheye lenses
need a different model altogether, because their field of view can exceed $180^\circ$ and no pinhole can represent that.

Distorting is a formula; **undistorting** has no closed form. Since the correction factor depends only weakly on
$\mathbf{n}$, a **fixed-point iteration** works: guess $\mathbf{n} = \mathbf{n}_d$, then repeat
$\mathbf{n} \leftarrow \mathbf{n}_d / (1 + k_1 r(\mathbf{n})^2 + k_2 r(\mathbf{n})^4)$.

```python run
import numpy as np

k1, k2 = -0.25, 0.05

def distort(n):
    r2 = (n ** 2).sum(axis=1, keepdims=True)
    return n * (1 + k1 * r2 + k2 * r2 ** 2)

def undistort(nd, iters=10):
    n = nd.copy()
    for _ in range(iters):
        r2 = (n ** 2).sum(axis=1, keepdims=True)
        n = nd / (1 + k1 * r2 + k2 * r2 ** 2)
    return n

# A straight vertical line near the edge of a wide-angle image
line = np.column_stack([np.full(5, 0.6), np.linspace(-0.45, 0.45, 5)])
bent = distort(line)
print("distorted x along the line:", np.round(bent[:, 0], 4), "(no longer constant: the line bows)")
for it in (1, 3, 10):
    err = np.abs(undistort(bent, it) - line).max()
    print(f"undistort with {it:2d} iterations: max error {err:.2e}")
```

The line is pulled towards the centre at its ends (barrel), and ten iterations remove the distortion to below $10^{-7}$.
In practice you undistort the **keypoints** you detect, not whole images, and then use the clean pinhole model.

## Calibration: measuring $K$, $R$ and $t$

**Calibration** estimates a camera's parameters from images of something whose geometry you know. The simplest method,
the **direct linear transform** (**DLT**), starts from $n \ge 6$ known world points $\tilde{\mathbf{X}}_i$ and their
measured pixels $(u_i, v_i)$. Write the rows of $P$ as $\mathbf{p}_1^\top, \mathbf{p}_2^\top, \mathbf{p}_3^\top$. The
projection equations $u_i = \mathbf{p}_1^\top\tilde{\mathbf{X}}_i / \mathbf{p}_3^\top\tilde{\mathbf{X}}_i$ (and the same
for $v_i$) become, after multiplying out, two equations *linear* in the 12 unknowns:

$$
\begin{pmatrix}
\tilde{\mathbf{X}}_i^\top & \mathbf{0}^\top & -u_i\tilde{\mathbf{X}}_i^\top \\
\mathbf{0}^\top & \tilde{\mathbf{X}}_i^\top & -v_i\tilde{\mathbf{X}}_i^\top
\end{pmatrix}
\begin{pmatrix} \mathbf{p}_1 \\ \mathbf{p}_2 \\ \mathbf{p}_3 \end{pmatrix} = \mathbf{0}.
$$

Stack all points into a $2n \times 12$ matrix $A$. With noise there is no exact solution, so minimise
$\lVert A\mathbf{p}\rVert$ subject to $\lVert\mathbf{p}\rVert = 1$ (the constraint rules out $\mathbf{p} = \mathbf{0}$).
The minimiser is the right singular vector of $A$ for its smallest singular value: the last row of $V^\top$ in
`np.linalg.svd`. You will use this "smallest singular vector" trick again for homographies, fundamental matrices and
triangulation in lesson 3.

Two refinements matter in practice. First, **normalise** the data: translate the points so their centroid is the origin
and scale them so their average distance from it is $\sqrt{2}$ (image) or $\sqrt{3}$ (world). Without this, pixel values
near 1000 and the constant 1 in the same matrix make $A$ badly conditioned (Hartley's observation, in his paper *In
defense of the eight-point algorithm*). Second, the points must not all lie on one plane, or the solution is not unique.

To get $K$ and $R$ back, notice that the left $3 \times 3$ block of $P$ is $M = KR$: an upper-triangular matrix times a
rotation. The **RQ decomposition** factors any square matrix in exactly this form, unique once you require $K$ to have a
positive diagonal. Then $\mathbf{t} = K^{-1}\mathbf{p}_4$, where $\mathbf{p}_4$ is the last column of $P$.

:::example Calibrating a camera with a calibration box
**Problem.** A camera photographs a box corner with two printed grids of dots, on the walls $x = 0$ and $y = 0$. The dot
positions are known; their pixels are measured with half-pixel noise. Recover $K$.

**Plan.** (1) Simulate the measurements from a true camera. (2) Normalise, build $A$, take the smallest singular vector,
undo the normalisation. (3) RQ-decompose. (4) Measure the **reprojection error**: the pixel distance between measured
points and the estimated camera's projections.

**Solution.**

```python run
import numpy as np
from scipy.linalg import rq

rng = np.random.default_rng(0)
K_true = np.array([[1000.0, 0, 640], [0, 1000.0, 360], [0, 0, 1]])

def look_at_cv(eye, target, up=(0, 0, 1)):
    eye, target, up = (np.asarray(v, float) for v in (eye, target, up))
    z = target - eye; z /= np.linalg.norm(z)
    x = np.cross(z, up); x /= np.linalg.norm(x)
    R = np.stack([x, np.cross(z, x), z])
    return R, -R @ eye

R_true, t_true = look_at_cv([2.0, 2.0, 1.4], [0.2, 0.2, 0.3])
P_true = K_true @ np.hstack([R_true, t_true[:, None]])

g = np.arange(0.05, 0.6, 0.1)
a, b = np.meshgrid(g, g)
wall1 = np.column_stack([np.zeros(a.size), a.ravel(), b.ravel()])   # x = 0
wall2 = np.column_stack([a.ravel(), np.zeros(a.size), b.ravel()])   # y = 0
Xw = np.vstack([wall1, wall2])
x = np.hstack([Xw, np.ones((len(Xw), 1))]) @ P_true.T
uv = x[:, :2] / x[:, 2:] + rng.normal(0, 0.5, (len(Xw), 2))         # half-pixel noise

def normaliser(pts):
    c = pts.mean(axis=0)
    s = np.sqrt(pts.shape[1]) / np.linalg.norm(pts - c, axis=1).mean()
    T = np.eye(pts.shape[1] + 1)
    T[:-1, :-1] *= s
    T[:-1, -1] = -s * c
    return T

def dlt_camera(Xw, uv):
    T3, T2 = normaliser(Xw), normaliser(uv)
    Xn = np.hstack([Xw, np.ones((len(Xw), 1))]) @ T3.T
    xn = np.hstack([uv, np.ones((len(uv), 1))]) @ T2.T
    rows = []
    for X, (u, v, _) in zip(Xn, xn):
        rows.append(np.concatenate([X, np.zeros(4), -u * X]))
        rows.append(np.concatenate([np.zeros(4), X, -v * X]))
    p = np.linalg.svd(np.array(rows))[2][-1]
    return np.linalg.inv(T2) @ p.reshape(3, 4) @ T3

P = dlt_camera(Xw, uv)
K, R = rq(P[:, :3])
D = np.diag(np.sign(np.diag(K)))
K, R = K @ D, D @ R                   # make the diagonal of K positive
t = np.linalg.solve(K, P[:, 3])
if np.linalg.det(R) < 0:              # P is only known up to sign
    R, t = -R, -t
K = K / K[2, 2]
print("estimated K:\n", np.round(K, 1))
print("rotation error (deg):", np.degrees(np.arccos((np.trace(R.T @ R_true) - 1) / 2)).round(3))
proj = np.hstack([Xw, np.ones((len(Xw), 1))]) @ P.T
rms = np.sqrt(((proj[:, :2] / proj[:, 2:] - uv) ** 2).sum(axis=1).mean())
print(f"RMS reprojection error: {rms:.3f} px")
```

**Check.** The focal lengths come back within about one percent of 1000 and the principal point within a few pixels,
with a small skew that should really be zero. The RMS reprojection error is about 0.7 px, consistent with the noise: 0.5 px
per coordinate gives an RMS distance of $0.5\sqrt{2} \approx 0.71$ px. That is how you judge calibration: an error much larger than your measurement noise means a wrong
model, such as unmodelled lens distortion.
:::

The DLT is the start, not the end. Practical calibration, as in the widely used method of Zhengyou Zhang (implemented in
OpenCV's `calibrateCamera`), photographs a flat checkerboard in 10 to 20 poses, gets each pose's homography (lesson 3),
solves linearly for $K$, and then **refines** every parameter, including distortion, by minimising the total reprojection
error with the Levenberg–Marquardt method. That final nonlinear least-squares step is called **bundle adjustment** when
it also refines 3D points, and you will meet it again in lesson 3.

## From light to pixel values

Geometry says *where* a point lands; **radiometry** says *how bright* its pixel is. A few facts matter every day in
vision:

* **Fall-off.** A lens images a surface of radiance $L$ with irradiance $E = L\,\frac{\pi}{4}\left(\frac{D}{F}\right)^2
  \cos^4\alpha$, where $D/F$ is the aperture ratio and $\alpha$ the angle off-axis. The $\cos^4$ term makes image corners
  darker than the centre, the main cause of **vignetting**.
* **Shot noise.** A pixel counts photons, which arrive at random as a Poisson process. If it collects $N$ photons on
  average, the standard deviation is $\sqrt{N}$ and the **signal-to-noise ratio** is $\sqrt{N}$. Dark images are noisy
  because they collect few photons, not because the sensor is bad.
* **Colour.** Most sensors put a **Bayer mosaic** of red, green and blue filters over the pixels (twice as many green);
  **demosaicing** interpolates the two missing colours at every pixel.
* **Processing.** The camera's image signal processor then applies white balance, denoising, sharpening, a tone curve
  and the sRGB transfer function from gfx-300. A JPEG pixel value is therefore *not* proportional to light. Algorithms
  that need linear light (photometric stereo, high-dynamic-range merging, many neural-rendering methods) use the camera's
  raw files or undo the transfer function first.

```python run
import numpy as np
rng = np.random.default_rng(1)
for N in (10, 100, 1000, 10000):
    counts = rng.poisson(N, size=100_000)          # a flat grey wall, 100,000 pixels
    print(f"mean photons {N:6d}: SNR = {counts.mean() / counts.std():7.1f}   sqrt(N) = {np.sqrt(N):7.1f}")

# cos^4 fall-off in the corner of a 4:3 image with a 70 degree horizontal field of view
half_w = np.tan(np.radians(35))
half_diag = half_w * 5 / 4                          # the 3-4-5 triangle of a 4:3 frame
alpha = np.arctan(half_diag)
print(f"corner angle {np.degrees(alpha):.1f} deg: relative brightness cos^4 = {np.cos(alpha) ** 4:.2f}")
```

Ten times more light buys only $\sqrt{10} \approx 3.2$ times better signal-to-noise. And the corners of a wide phone
image receive about a third of the light of its centre before the camera corrects them.

:::warning Common mistakes
1. **Forgetting the perspective division.** $K\mathbf{X}$ is a homogeneous vector; pixels are its first two entries
   divided by the third. Plotting $K\mathbf{X}$ directly gives nonsense.
2. **Mixing camera conventions.** A camera that "looks backwards" (all depths negative) or images that come out
   upside down usually mean an OpenGL matrix was used where an OpenCV one was expected, or the other way round.
3. **World-to-camera versus camera-to-world.** $[R \mid \mathbf{t}]$ maps world to camera; the camera's *position* is
   $-R^\top\mathbf{t}$, not $\mathbf{t}$. Many tools store the inverse pose; read their documentation.
4. **Skipping normalisation in the DLT.** Results become sensitive to tiny noise and depend on where the image origin is.
5. **Applying distortion to pixels instead of normalised coordinates.** $k_1$ and $k_2$ are defined on
   $(X/Z, Y/Z)$; using them on pixel coordinates changes their meaning by factors of $f^2$ and $f^4$.
6. **Trusting a calibration because it converged.** Always check the reprojection error against your measurement noise,
   and photograph the target near the image corners, where distortion is strongest.
:::

:::quiz Quick check
- q: 'A pole at depth $Z = 10$ m appears 60 pixels tall. The camera moves straight back so the pole is at $Z = 30$ m. How tall does it appear?'
  options: ['20 pixels', '30 pixels', '180 pixels', '6.7 pixels']
  answer: A
  solution: |
    1. Image size is $h = fH/Z$, inversely proportional to depth.
    2. Tripling the depth divides the height by 3: $60/3 = 20$ pixels, **A**.
    3. B halves instead of thirds; C multiplies; D divides by 9, as if size fell with $1/Z^2$ (that is how *area* falls).
- q: 'Which properties does perspective projection preserve? Select all that apply.'
  type: multi
  options: ['Straight lines stay straight', 'Parallel lines stay parallel', 'A point on a line still lies on the image of that line', 'Ratios of lengths along a line']
  answer: [A, C]
  solution: |
    1. A plane through the optical centre meets the image plane in a line, so lines map to lines: A is preserved.
    2. Incidence is preserved because projection is a function of points: if a point is on a line, its image is on the line's image: C.
    3. Parallel lines meet at a vanishing point unless they are parallel to the image plane, so B fails in general.
    4. Equal steps along a receding line shrink with distance (the rails example), so ratios of lengths are not preserved: D fails. (The *cross-ratio* of four points is preserved, a fact used in lesson 3.)
- q: 'How many degrees of freedom does a general $3 \times 4$ projection matrix $P$ have?'
  options: ['12', '11', '9', '6']
  answer: B
  solution: |
    1. $P$ has 12 entries, but $P$ and $\lambda P$ give the same pixels, so one degree of freedom is the arbitrary scale.
    2. That leaves $12 - 1 = 11$: five intrinsic parameters, three for rotation and three for translation, **B**.
    3. D counts only the extrinsics; C would be a homography between planes (lesson 3: $3 \times 3$ minus scale is 8, not 9).
- q: 'Given only a projection matrix $P$, how do you find the camera centre?'
  options: ['Take the last column of $P$', 'Take the null vector of $P$ and divide by its fourth entry', 'Invert $P$', 'Take the first row of $P$']
  answer: B
  solution: |
    1. The centre $\mathbf{C}$ satisfies $P(\mathbf{C}, 1)^\top = \mathbf{0}$: it is the only point with no image.
    2. So compute the null vector of $P$ (the last right singular vector) and dehomogenise: **B**.
    3. A gives $K\mathbf{t}$, which is not a position; C fails because $P$ is not square; D has no geometric meaning on its own.
:::

## Exercises

:::exercise [easy] Project world points
Write `project(K, R, t, Xw)` that takes intrinsics `K` (3 x 3), rotation `R` (3 x 3), translation `t` (length 3) and an
N x 3 array of world points, and returns the N x 2 array of pixel coordinates.

```python starter
import numpy as np

def project(K, R, t, Xw):
    # your code here
    pass
```

```python tests
import numpy as np
K = np.array([[800.0, 0, 320], [0, 800.0, 240], [0, 0, 1]])
R = np.eye(3); t = np.array([0.0, 0, 5])
out = project(K, R, t, np.array([[0.0, 0, 0], [1.0, 0, 0], [0, -0.5, 5]]))
assert out.shape == (3, 2), "return one row per point"
assert np.allclose(out[0], [320, 240]), "the origin is on the optical axis"
assert np.allclose(out[1], [480, 240]), "1 m to the right at 5 m depth is 160 px right"
assert np.allclose(out[2], [320, 200]), "depth 10 m: 0.5 m up is 40 px up"
c, s = np.cos(0.3), np.sin(0.3)
R2 = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
X = np.array([[0.2, 0.1, 3.0]])
Xc = R2 @ X[0] + t
assert np.allclose(project(K, R2, t, X)[0], (K @ Xc)[:2] / (K @ Xc)[2])
```

:::solution
```python
import numpy as np

def project(K, R, t, Xw):
    Xc = Xw @ R.T + t          # world -> camera, one point per row
    x = Xc @ K.T               # homogeneous pixels
    return x[:, :2] / x[:, 2:3]
```
Rows are points, so $R\mathbf{X}$ for every point at once is `Xw @ R.T`. The division by the third column is the
perspective division; forgetting it is the most common bug.
:::
:::

:::exercise [easy] Focal length and field of view
Write `focal_from_fov(width, fov_deg)` returning the focal length in pixels for an image `width` pixels wide with
horizontal field of view `fov_deg` degrees, and `fov_from_focal(width, f)` for the inverse.

```python starter
import numpy as np

def focal_from_fov(width, fov_deg):
    pass

def fov_from_focal(width, f):
    pass
```

```python tests
assert abs(focal_from_fov(4000, 70) - 2856.0) < 1.0
assert abs(focal_from_fov(640, 90) - 320.0) < 1e-9, "a 90 degree view: f equals half the width"
assert abs(fov_from_focal(640, 320) - 90.0) < 1e-9
for fov in (20, 45, 100, 150):
    assert abs(fov_from_focal(1920, focal_from_fov(1920, fov)) - fov) < 1e-9
```

:::solution
```python
import numpy as np

def focal_from_fov(width, fov_deg):
    return (width / 2) / np.tan(np.radians(fov_deg) / 2)

def fov_from_focal(width, f):
    return np.degrees(2 * np.arctan((width / 2) / f))
```
Half the image width seen from distance $f$ subtends half the field of view: $\tan(\theta/2) = (W/2)/f$. A
$90^\circ$ view has $\tan 45^\circ = 1$, so $f = W/2$.
:::
:::

:::exercise [medium] Vanishing points and the horizon
Write `vanishing_point(K, R, d)` returning the pixel where all world lines with direction `d` meet, for a camera with
intrinsics `K` and world-to-camera rotation `R`. (Translation does not matter: explain why in a comment.) Return `None`
if the lines are parallel to the image plane.

```python starter
import numpy as np

def vanishing_point(K, R, d):
    pass
```

```python tests
import numpy as np
K = np.array([[800.0, 0, 320], [0, 800.0, 240], [0, 0, 1]])
assert np.allclose(vanishing_point(K, np.eye(3), [0, 0, 1]), [320, 240])
assert np.allclose(vanishing_point(K, np.eye(3), [0, 0, -5]), [320, 240]), "direction sign does not matter"
assert vanishing_point(K, np.eye(3), [1, 0, 0]) is None, "lines parallel to the image plane"
c, s = np.cos(np.radians(10)), np.sin(np.radians(10))
Rx = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])      # camera pitched by 10 degrees
vp = vanishing_point(K, Rx, [0, 0, 1])
assert np.allclose(vp, [320, 240 - 800 * np.tan(np.radians(10))])
vp2 = vanishing_point(K, np.eye(3), [1, 0, 1])
assert np.allclose(vp2, [1120, 240])
```

:::hint
A direction is a point at infinity, $(d_x, d_y, d_z, 0)$ in homogeneous coordinates. Multiply it by $P = K[R \mid
\mathbf{t}]$ and see what happens to $\mathbf{t}$.
:::

:::solution
```python
import numpy as np

def vanishing_point(K, R, d):
    # A direction is the point at infinity (d, 0); P (d, 0) = K R d, so t drops out:
    # translating the camera does not move vanishing points.
    v = K @ (R @ np.asarray(d, float))
    if abs(v[2]) < 1e-12:
        return None
    return v[:2] / v[2]
```
The fourth homogeneous coordinate of a direction is 0, so the translation column of $P$ is multiplied by 0. This is why
the Moon seems to follow you on a drive: it is so far away that it behaves like a direction, and its image does not move
when you translate. Vanishing points of the horizontal directions all lie on one line, the **horizon**, the image of the
plane through the optical centre parallel to the ground.
:::
:::

:::exercise [medium] Undistort points
Write `undistort(nd, k1, k2, iters=20)` that takes an N x 2 array of *distorted* normalised coordinates and returns the
undistorted ones, inverting $\mathbf{n}_d = \mathbf{n}(1 + k_1 r^2 + k_2 r^4)$.

```python starter
import numpy as np

def undistort(nd, k1, k2, iters=20):
    pass
```

```python tests
import numpy as np
def distort(n, k1, k2):
    r2 = (n ** 2).sum(axis=1, keepdims=True)
    return n * (1 + k1 * r2 + k2 * r2 ** 2)
rng = np.random.default_rng(3)
n = rng.uniform(-0.6, 0.6, (50, 2))
for k1, k2 in [(-0.2, 0.03), (0.1, 0.0), (0.0, 0.0)]:
    back = undistort(distort(n, k1, k2), k1, k2)
    assert back.shape == n.shape
    assert np.abs(back - n).max() < 1e-8, f"round trip failed for k1={k1}, k2={k2}"
assert np.allclose(undistort(np.zeros((1, 2)), -0.3, 0.1), 0), "the centre does not move"
```

:::solution
```python
import numpy as np

def undistort(nd, k1, k2, iters=20):
    nd = np.asarray(nd, float)
    n = nd.copy()
    for _ in range(iters):
        r2 = (n ** 2).sum(axis=1, keepdims=True)
        n = nd / (1 + k1 * r2 + k2 * r2 ** 2)
    return n
```
The iteration $\mathbf{n} \leftarrow \mathbf{n}_d / g(r(\mathbf{n})^2)$ converges because the correction factor $g$
changes slowly with $\mathbf{n}$ (the map is a contraction for moderate distortion). For extreme fisheye distortion it
can fail, and Newton's method or a dedicated fisheye model is used instead.
:::
:::

:::exercise [hard] Camera resection by DLT
Write `dlt_camera(Xw, uv)` that estimates the $3 \times 4$ projection matrix from N ≥ 6 world points (N x 3) and their
pixels (N x 2), with Hartley normalisation. Any overall scale of `P` is fine: the tests compare projections, not
entries.

```python starter
import numpy as np

def dlt_camera(Xw, uv):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
K = np.array([[900.0, 0, 500], [0, 880.0, 380], [0, 0, 1]])
a = 0.4
R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
t = np.array([0.1, -0.2, 6.0])
P_true = K @ np.hstack([R, t[:, None]])
Xw = rng.uniform(-1, 1, (20, 3))
def proj(P, X):
    x = np.hstack([X, np.ones((len(X), 1))]) @ P.T
    return x[:, :2] / x[:, 2:]
uv = proj(P_true, Xw)
P = dlt_camera(Xw, uv)
assert P.shape == (3, 4)
assert np.abs(proj(P, Xw) - uv).max() < 1e-6, "noise-free data must be reproduced exactly"
Xnew = rng.uniform(-1, 1, (5, 3))
assert np.abs(proj(P, Xnew) - proj(P_true, Xnew)).max() < 1e-5, "P must also predict new points"
uv_noisy = uv + rng.normal(0, 0.3, uv.shape)
P2 = dlt_camera(Xw, uv_noisy)
assert np.sqrt(((proj(P2, Xw) - uv_noisy) ** 2).sum(1).mean()) < 0.6
```

:::hint
Build two rows per point, `[X, 0, -u X]` and `[0, X, -v X]` with `X` the homogeneous 4-vector, after normalising both
point sets. The answer is the last row of `Vt` from `np.linalg.svd(A)`, reshaped to 3 x 4. Undo the normalisation with
$P = T_2^{-1}\,P_n\,T_3$.
:::

:::solution
```python
import numpy as np

def _normaliser(pts):
    c = pts.mean(axis=0)
    s = np.sqrt(pts.shape[1]) / np.linalg.norm(pts - c, axis=1).mean()
    T = np.eye(pts.shape[1] + 1)
    T[:-1, :-1] *= s
    T[:-1, -1] = -s * c
    return T

def dlt_camera(Xw, uv):
    Xw, uv = np.asarray(Xw, float), np.asarray(uv, float)
    T3, T2 = _normaliser(Xw), _normaliser(uv)
    Xn = np.hstack([Xw, np.ones((len(Xw), 1))]) @ T3.T
    xn = np.hstack([uv, np.ones((len(uv), 1))]) @ T2.T
    A = []
    for X, (u, v, _) in zip(Xn, xn):
        A.append(np.concatenate([X, np.zeros(4), -u * X]))
        A.append(np.concatenate([np.zeros(4), X, -v * X]))
    p = np.linalg.svd(np.array(A))[2][-1]
    return np.linalg.inv(T2) @ p.reshape(3, 4) @ T3
```
Why it works: each correspondence gives two linear equations in the 12 entries of $P$; the homogeneous least-squares
problem $\min\lVert A\mathbf{p}\rVert$ with $\lVert\mathbf{p}\rVert = 1$ is solved by the smallest right singular vector.
Normalisation makes every column of $A$ comparable in size, so the smallest singular vector reflects geometry rather than
the units. The normalised camera $P_n$ maps normalised world points to normalised pixels, so $T_2^{-1}P_nT_3$ maps the
original ones.
:::
:::

:::exercise [hard] Decompose a projection matrix
Write `decompose(P)` that returns `K, R, t` with `K` upper triangular, positive diagonal and `K[2, 2] == 1`, `R` a proper
rotation (determinant +1), and `P` proportional to `K @ [R | t]`. Your function must work whatever the scale of `P`,
including a negative one.

```python starter
import numpy as np
from scipy.linalg import rq

def decompose(P):
    pass
```

```python tests
import numpy as np
K0 = np.array([[1200.0, 0.5, 600], [0, 1150.0, 410], [0, 0, 1]])
def rot(ax, a):
    ax = np.asarray(ax, float) / np.linalg.norm(ax)
    S = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(a) * S + (1 - np.cos(a)) * S @ S
R0 = rot([1, 2, 0.5], 0.7)
t0 = np.array([0.3, -1.0, 8.0])
for scale in (1.0, 0.002, -3.7):
    P = scale * K0 @ np.hstack([R0, t0[:, None]])
    K, R, t = decompose(P)
    assert np.allclose(K, K0), f"K wrong for scale {scale}"
    assert np.allclose(R, R0), f"R wrong for scale {scale}"
    assert np.allclose(t, t0), f"t wrong for scale {scale}"
    assert abs(np.linalg.det(R) - 1) < 1e-9
```

:::hint
`scipy.linalg.rq(M)` returns an upper-triangular `K` and orthogonal `R` with `M = K @ R`, but signs are arbitrary. A
diagonal matrix `D` of ±1 satisfies `D @ D = I`, so `K @ D` and `D @ R` are another valid factorisation. If after that
`det(R) = -1`, the whole `P` had a negative scale.
:::

:::solution
```python
import numpy as np
from scipy.linalg import rq

def decompose(P):
    K, R = rq(P[:, :3])
    D = np.diag(np.sign(np.diag(K)))
    K, R = K @ D, D @ R               # positive diagonal for K
    t = np.linalg.solve(K, P[:, 3])
    if np.linalg.det(R) < 0:          # P = lambda K [R | t] with lambda < 0
        R, t = -R, -t
    return K / K[2, 2], R, t
```
Step by step: the left block of $P$ is $\lambda KR$. RQ factors it into upper-triangular times orthogonal, unique up to
the signs of the diagonal, which `D` fixes. If $\lambda < 0$, the orthogonal factor comes out as $-R$ (determinant $-1$),
and the translation $K'^{-1}\mathbf{p}_4$ as $-\mathbf{t}$, so we flip both. Finally the scale $|\lambda|$ sits in $K$
and is removed by dividing by $K_{33}$; $\mathbf{t}$ was computed with the scaled $K$ from the scaled column, so it is
already correct.
:::
:::

:::summary
- The **pinhole model** projects $(X, Y, Z)$ to $(fX/Z, fY/Z)$: size falls as $1/Z$, lines stay lines, and parallel lines meet at the **vanishing point** $K R\,\mathbf{d}$ of their direction.
- A camera is $P = K[R \mid \mathbf{t}]$: **intrinsics** $K$ (focal lengths in pixels, principal point, skew) and **extrinsics** (world-to-camera rotation and translation). $P$ has 11 degrees of freedom; its null vector is the camera centre $-R^\top\mathbf{t}$.
- Vision cameras look down $+z$ with $y$ down; graphics cameras look down $-z$ with $y$ up. Convert once, explicitly.
- **Radial distortion** acts on normalised coordinates; undistort keypoints by fixed-point iteration.
- The **DLT** turns projection into a homogeneous linear system solved by the smallest singular vector, after **Hartley normalisation**; **RQ decomposition** splits $P$ into $K$ and $R$. Refine with nonlinear least squares and judge by the **reprojection error**.
- Pixel values are not light: vignetting, Poisson **shot noise** (SNR $= \sqrt{N}$), demosaicing and the camera's tone curve all stand between the scene and the number.
:::
