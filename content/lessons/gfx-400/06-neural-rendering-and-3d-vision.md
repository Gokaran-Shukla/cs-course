---
title: "Neural rendering and 3D vision"
minutes: 120
objectives:
  - "Compare 3D representations (depth maps, point clouds, meshes, implicit surfaces, radiance fields, Gaussians) and the photo-to-model pipeline"
  - "Back-project depth maps into point clouds and fit geometry to them"
  - "Align point clouds with the Kabsch algorithm and iterative closest point"
  - "Derive and implement the volume-rendering equation used by neural radiance fields, including positional encoding"
  - "Project 3D Gaussians to the image and composite them, as in Gaussian splatting"
---

Walk around a statue taking forty photos with your phone, and a few minutes later you can spin a photorealistic 3D
model of it on your screen, seeing it from angles you never photographed, with the glint on its bronze shifting as you
turn it. Five years ago that took a laser scanner or a skilled artist. It now combines everything in this module: camera
models (lesson 1), features (lesson 2), multi-view geometry (lesson 3) and learning (lessons 4 and 5), joined to an idea
from graphics run in reverse. Instead of rendering an image from a known scene (gfx-300), we search for the scene whose
renderings match the photos. This lesson covers the representations of 3D shape, how to turn depth into geometry and
align scans, and the two techniques behind today's photo-to-3D systems: **neural radiance fields** and **3D Gaussian
splatting**.

## Representing 3D, and the photo-to-model pipeline

There is no single best representation of 3D shape; each suits different operations.

| Representation | What it stores | Good for | Weak at |
|---|---|---|---|
| **Depth map** | a depth $Z$ per pixel of one view | sensors, stereo, single-view networks | only what one camera sees |
| **Point cloud** | unordered 3D points (maybe with colours, normals) | lidar, SfM output, alignment | no surface, no connectivity |
| **Mesh** | vertices and triangles | rendering, editing, simulation, 3D printing | topology fixed, hard to optimise |
| **Voxel grid** | occupancy or density on a 3D grid | simple, regular | memory grows as $N^3$ |
| **Implicit surface** | a function, e.g. **signed distance** $f(\mathbf{x})$ with surface $f = 0$ | smooth surfaces, any topology | must be extracted to display |
| **Radiance field** | density $\sigma(\mathbf{x})$ and colour $\mathbf{c}(\mathbf{x}, \mathbf{d})$ | view synthesis, reflections | slow to render (NeRF), no explicit surface |
| **3D Gaussians** | millions of coloured, semi-transparent ellipsoids | real-time view synthesis | large files, surfaces approximate |

A classical **photogrammetry** pipeline turns photos into a mesh in four stages:

1. **Structure from motion** (lesson 3): features, matches, RANSAC, incremental reconstruction and bundle adjustment give
   every camera's $K$, $R$, $\mathbf{t}$ and a sparse point cloud. COLMAP is the standard open-source tool.
2. **Multi-view stereo** (MVS): with the cameras known, compute a dense depth map for every image by matching patches
   along epipolar lines in several neighbouring views (lesson 3's block matching, generalised).
3. **Fusion**: back-project all depth maps into one dense point cloud, keeping points that several views agree on.
4. **Surface reconstruction**: fit a surface, for example by **Poisson surface reconstruction** (Michael Kazhdan and
   colleagues), which solves for an indicator function whose gradient matches the oriented point normals, then extracts
   its level set as triangles with **marching cubes**.

Neural rendering replaces stages 2 to 4: given the cameras from SfM, optimise a radiance field or a set of Gaussians so
that rendering it from each camera reproduces each photo. Recent feed-forward networks (DUSt3R, and successors that
predict cameras and dense geometry from a handful of images in one pass) are starting to replace stage 1 too.

## From depth maps to point clouds

A depth map is an image whose pixel $(u, v)$ holds the depth $Z$ of the surface seen there. It comes from an RGB-D sensor
(structured light, time of flight), a stereo pair (lesson 3), MVS, or a **monocular depth network** such as the MiDaS or
Depth Anything families, which predict depth from a single image, usually only up to an unknown scale and shift. Lesson
1's back-projection turns each pixel into a 3D point:

$$
\mathbf{X} = Z\,K^{-1}\begin{pmatrix} u \\ v \\ 1 \end{pmatrix}.
$$

Once you have points, you can fit models to them. A sphere with centre $\mathbf{c}$ and radius $r$ satisfies
$\lVert\mathbf{x} - \mathbf{c}\rVert^2 = r^2$, which expands to $\lVert\mathbf{x}\rVert^2 = 2\mathbf{c}^\top\mathbf{x} + (r^2
- \lVert\mathbf{c}\rVert^2)$: *linear* in the unknowns $\mathbf{c}$ and $k = r^2 - \lVert\mathbf{c}\rVert^2$. Planes,
spheres and cylinders fitted this way (inside RANSAC when there are outliers) are the workhorse of robot perception and
industrial measurement.

:::example Measuring a ball from one depth image
**Problem.** A depth camera ($K$ known) sees a ball of radius 0.25 m whose centre is 1.5 m away. The depth noise is 3 mm.
Recover the ball's centre and radius.

**Plan.** Render the depth map by intersecting each pixel's ray with the sphere, add noise, back-project the valid pixels,
and solve the linear least-squares sphere fit.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
W, H = 160, 120
K = np.array([[150.0, 0, 80], [0, 150.0, 60], [0, 0, 1]])
c_true, r_true = np.array([0.1, -0.05, 1.5]), 0.25

u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)       # pixel centres
rays = np.stack([u, v, np.ones_like(u)], axis=-1) @ np.linalg.inv(K).T   # rays with z = 1
# Ray points s * d; solve |s d - c|^2 = r^2 for the nearer s; with d_z = 1, the depth Z equals s
dd = (rays ** 2).sum(-1); dc = rays @ c_true
disc = dc ** 2 - dd * (c_true @ c_true - r_true ** 2)
hit = disc > 0
depth = np.where(hit, (dc - np.sqrt(np.where(hit, disc, 0))) / dd, np.nan)
depth = depth + rng.normal(0, 0.003, depth.shape)                 # 3 mm sensor noise
print("pixels on the ball:", hit.sum(), "| nearest depth:", round(np.nanmin(depth), 3), "m")

pts = depth[hit][:, None] * rays[hit]                             # back-projection, N x 3
A = np.hstack([2 * pts, np.ones((len(pts), 1))])
b = (pts ** 2).sum(1)
sol, *_ = np.linalg.lstsq(A, b, rcond=None)
c, k = sol[:3], sol[3]
r = np.sqrt(k + c @ c)
print("centre:", np.round(c, 4), " true:", c_true)
print(f"radius: {r:.4f} m   true: {r_true} m")
```

1. About 2,000 pixels see the ball; the nearest is about $1.5 - 0.25 = 1.25$ m away, as it should be.
2. Back-projection gives a cap of points: only the side facing the camera.
3. The linear fit recovers the centre and radius to within a millimetre.

**Check.** The fit finds the centre 25 cm *behind* the visible surface even though no point there was observed: the
model, not the data, supplies the hidden half. That is the general role of shape priors, from spheres to the learned
priors of single-image 3D networks.
:::

## Aligning scans: Kabsch and iterative closest point

Two scans of the same object, taken from different positions, live in different coordinate frames. **Registration**
finds the rigid motion $(R, \mathbf{t})$ that aligns them. If you know which point corresponds to which, the best
rotation in the least-squares sense,

$$
\min_{R, \mathbf{t}} \sum_i \lVert R\mathbf{p}_i + \mathbf{t} - \mathbf{q}_i \rVert^2,
$$

has a closed form, the **Kabsch** (or orthogonal Procrustes) solution: centre both sets at their centroids
$\bar{\mathbf{p}}, \bar{\mathbf{q}}$, form the $3 \times 3$ cross-covariance $C = \sum_i (\mathbf{p}_i -
\bar{\mathbf{p}})(\mathbf{q}_i - \bar{\mathbf{q}})^\top = U\Sigma V^\top$, and set

$$
R = V\,\operatorname{diag}\big(1, 1, \det(VU^\top)\big)\,U^\top, \qquad \mathbf{t} = \bar{\mathbf{q}} - R\bar{\mathbf{p}}.
$$

The middle factor prevents a reflection when the data are noisy or nearly planar. If you do not know the correspondences,
**iterative closest point** (**ICP**; Paul Besl and Neil McKay, 1992) guesses them: pair each source point with its
nearest neighbour in the target (found quickly with a **k-d tree**), solve Kabsch, apply the motion, and repeat until the
error stops falling. ICP converges to a local minimum, so it needs a rough initial alignment (from features, or from
SfM). The **point-to-plane** variant, which measures distance along the target's surface normal, converges much faster on
smooth surfaces, and robust variants drop pairs that are too far apart, to handle partial overlap.

:::example Aligning two scans of a lumpy object
**Problem.** Two scans sample the same irregular object at different points; the second is rotated by $25^\circ$ and
shifted by 10 cm, with 2 mm noise. Align them.

**Plan.** ICP: nearest neighbours by k-d tree, Kabsch, repeat 100 times; watch the mean distance.

**Solution.**

```python run
import numpy as np
from scipy.spatial import cKDTree

rng = np.random.default_rng(1)

def lumpy(n):
    """Random points on a bumpy, asymmetric closed surface."""
    v = rng.normal(size=(n, 3)); v /= np.linalg.norm(v, axis=1, keepdims=True)
    r = 1 + 0.25 * np.sin(3 * v[:, 0]) * np.cos(2 * v[:, 1]) + 0.15 * v[:, 2] ** 3
    return v * r[:, None] * [1.0, 0.7, 0.5]

def rotation(axis, deg):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    S = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    th = np.radians(deg)
    return np.eye(3) + np.sin(th) * S + (1 - np.cos(th)) * S @ S

def kabsch(P, Q):
    p0, q0 = P.mean(0), Q.mean(0)
    U, _, Vt = np.linalg.svd((P - p0).T @ (Q - q0))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    return R, q0 - R @ p0

target = lumpy(3000)
R0, t0 = rotation([1, 2, 3], 25), np.array([0.1, -0.05, 0.08])
source = (lumpy(2000) - t0) @ R0 + rng.normal(0, 0.002, (2000, 3))   # = R0^T (x - t0): the inverse motion

tree = cKDTree(target)
R_tot, t_tot = np.eye(3), np.zeros(3)
cur = source.copy()
for it in range(100):
    dist, idx = tree.query(cur)
    R, t = kabsch(cur, target[idx])
    cur = cur @ R.T + t
    R_tot, t_tot = R @ R_tot, R @ t_tot + t
    if it in (0, 4, 19, 49, 99):
        print(f"iteration {it + 1:2d}: mean distance to target {dist.mean() * 1000:6.1f} mm")
err = np.degrees(np.arccos(np.clip((np.trace(R_tot.T @ R0) - 1) / 2, -1, 1)))
print(f"recovered rotation error: {err:.3f} deg, translation error: {np.linalg.norm(t_tot - t0) * 1000:.1f} mm")
```

1. The first iterations remove most of the misalignment: nearest neighbours are wrong at first but point roughly the
   right way.
2. The mean distance then levels off at about 2.4 cm, set by the sampling density: two different samplings of a surface
   never coincide exactly, so a source point's nearest target point is typically half a sample spacing away.
3. Meanwhile the rotation keeps improving, slowly: point-to-point ICP "slides" along smooth surfaces in many small steps.
   After 100 iterations the accumulated motion matches the true one to within about a degree and a few millimetres. The
   point-to-plane variant would get there in a handful of iterations.

**Check.** Rerun with a rotation of $90^\circ$ instead of $25^\circ$: ICP may lock onto a wrong local minimum, because
nearest neighbours then point the wrong way. That is why pipelines first align coarsely with matched features and use
ICP only to refine.
:::

## Volume rendering: the equation behind NeRF

To render a cloud, smoke or anything semi-transparent, imagine a ray $\mathbf{r}(t) = \mathbf{o} + t\mathbf{d}$ passing
through a medium with **density** $\sigma(\mathbf{x}) \ge 0$ (the probability per unit length that light is absorbed or
scattered) and emitted **colour** $\mathbf{c}(\mathbf{x})$. The fraction of light that survives from the camera to
distance $t$, the **transmittance** $T(t)$, falls in proportion to itself: $dT/dt = -\sigma(\mathbf{r}(t))\,T$, so

$$
T(t) = \exp\Big(-\int_{t_n}^{t} \sigma(\mathbf{r}(s))\,ds\Big), \qquad
C(\mathbf{r}) = \int_{t_n}^{t_f} T(t)\,\sigma(\mathbf{r}(t))\,\mathbf{c}(\mathbf{r}(t))\,dt.
$$

The pixel colour is the colour along the ray weighted by the probability $T\sigma\,dt$ that the light was emitted there
and reached the camera unblocked. With samples $t_1 < \dots < t_N$ and spacings $\delta_i = t_{i+1} - t_i$, assuming
constant density and colour within each interval gives the discrete form

$$
\alpha_i = 1 - e^{-\sigma_i\delta_i}, \qquad T_i = \prod_{j < i}(1 - \alpha_j), \qquad
\hat{C} = \sum_{i=1}^{N} T_i\,\alpha_i\,\mathbf{c}_i .
$$

This is exactly front-to-back **alpha compositing** with the over operator of gfx-300: $\alpha_i$ is the opacity of slab
$i$ and $T_i$ the transparency of everything in front. The weights $w_i = T_i\alpha_i$ sum to $1 - T_{N+1} \le 1$ (the
total opacity), and $\sum_i w_i t_i$ is the **expected depth** of the ray. Everything is differentiable in $\sigma_i$ and
$\mathbf{c}_i$, which is what makes optimisation from photos possible.

```python run
import numpy as np
import matplotlib.pyplot as plt

S, f = 48, 40.0                                      # image size and focal length (pixels)
K = np.array([[f, 0, S / 2], [0, f, S / 2], [0, 0, 1]])
centre, radius = np.array([0.0, 0.0, 3.0]), 1.0

def density(x):                                      # a soft-edged ball
    d = np.linalg.norm(x - centre, axis=-1)
    return 40.0 / (1 + np.exp((d - radius) / 0.03))

def colour(x):                                       # colour varies over the ball
    return np.clip(0.5 + 0.5 * (x - centre) / radius, 0, 1)

u, v = np.meshgrid(np.arange(S) + 0.5, np.arange(S) + 0.5)
dirs = np.stack([u, v, np.ones_like(u)], -1) @ np.linalg.inv(K).T      # rays with z = 1
t = np.linspace(1.5, 4.5, 96)
delta = np.append(np.diff(t), 1e10)
pts = dirs[..., None, :] * t[:, None]                                  # (S, S, 96, 3) sample points
alpha = 1 - np.exp(-density(pts) * delta)
T = np.cumprod(np.concatenate([np.ones((S, S, 1)), 1 - alpha[..., :-1]], axis=-1), axis=-1)
w = T * alpha
rgb = (w[..., None] * colour(pts)).sum(-2)
opacity = w.sum(-1)
depth = (w * t).sum(-1) / np.maximum(opacity, 1e-8)

c = S // 2
print("centre pixel: opacity", round(opacity[c, c], 4), "| expected depth", round(depth[c, c], 3), "m (front surface at 2.0 m)")
print("corner pixel: opacity", round(opacity[0, 0], 4))
fig, ax = plt.subplots(1, 3, figsize=(9, 3))
ax[0].imshow(rgb); ax[0].set_title("colour")
ax[1].imshow(opacity, cmap="gray"); ax[1].set_title("opacity")
ax[2].imshow(np.where(opacity > 0.5, depth, np.nan), cmap="viridis"); ax[2].set_title("expected depth")
for a in ax: a.axis("off")
plt.show()
```

The rendered ball is opaque in the middle, transparent outside, and its expected depth at the centre is the front surface
at 2 m: the weights concentrate where the ray first enters dense material.

## Neural radiance fields

A **neural radiance field** (**NeRF**; Ben Mildenhall and colleagues, 2020) represents the scene as an MLP $F_\Theta:
(\mathbf{x}, \mathbf{d}) \mapsto (\sigma, \mathbf{c})$: density depends only on position, colour also on viewing
direction, which lets it reproduce shiny surfaces. Training needs only posed photos (cameras from SfM):

1. Pick a batch of pixels from the training images; build each pixel's ray from its camera (lesson 1).
2. Sample points along each ray, evaluate the MLP, and volume-render a colour $\hat{C}(\mathbf{r})$.
3. Minimise $\sum_{\mathbf{r}}\lVert\hat{C}(\mathbf{r}) - C(\mathbf{r})\rVert^2$ by gradient descent through the renderer.
4. Use **hierarchical sampling**: a coarse pass finds where the weights $w_i$ are large and a fine pass puts more samples
   there.

Nothing tells the network where surfaces are; consistency across many views forces density into the right places.

A plain MLP fed raw coordinates learns smooth functions and struggles with fine detail, a phenomenon called **spectral
bias**: gradient descent fits low frequencies first and high frequencies very slowly. NeRF's fix is a **positional
encoding** of each coordinate,

$$
\gamma(p) = \big(\sin(2^0\pi p), \cos(2^0\pi p), \dots, \sin(2^{L-1}\pi p), \cos(2^{L-1}\pi p)\big),
$$

which hands the network high-frequency features it can combine linearly (the same idea as **Fourier features**, analysed
by Matthew Tancik and colleagues).

```python run
import numpy as np

x = np.linspace(0, 1, 256)[:, None]
y = np.sin(2 * np.pi * x) + 0.5 * np.sin(2 * np.pi * 12 * x)       # a slow wave plus a fast one

def encode(x, L):
    freqs = 2.0 ** np.arange(L) * np.pi
    return np.hstack([np.sin(x * freqs), np.cos(x * freqs)])

def train_mlp(X, y, hidden=64, steps=2000, lr=3e-3):
    r = np.random.default_rng(0)
    P = [r.normal(0, np.sqrt(2 / X.shape[1]), (X.shape[1], hidden)), np.zeros(hidden),
         r.normal(0, np.sqrt(2 / hidden), (hidden, hidden)), np.zeros(hidden),
         r.normal(0, np.sqrt(1 / hidden), (hidden, 1)), np.zeros(1)]
    m1 = [0 * p for p in P]; m2 = [0 * p for p in P]
    for s in range(1, steps + 1):
        W1, b1, W2, b2, W3, b3 = P
        h1 = np.maximum(X @ W1 + b1, 0); h2 = np.maximum(h1 @ W2 + b2, 0); out = h2 @ W3 + b3
        g = 2 * (out - y) / len(y)
        g2 = g @ W3.T * (h2 > 0); g1 = g2 @ W2.T * (h1 > 0)
        grads = [X.T @ g1, g1.sum(0), h1.T @ g2, g2.sum(0), h2.T @ g, g.sum(0)]
        for i, gr in enumerate(grads):                                  # Adam
            m1[i] = 0.9 * m1[i] + 0.1 * gr; m2[i] = 0.999 * m2[i] + 0.001 * gr ** 2
            P[i] -= lr * (m1[i] / (1 - 0.9 ** s)) / (np.sqrt(m2[i] / (1 - 0.999 ** s)) + 1e-8)
    return np.mean((out - y) ** 2)

print(f"raw coordinate input:        final MSE {train_mlp(x, y):.5f}")
print(f"positional encoding (L = 6): final MSE {train_mlp(encode(x, 6), y):.2e}")
print("variance of the fast wave alone:", 0.5 ** 2 / 2)
```

Same network, same optimiser, same number of steps: with raw input the error stays close to the variance of the fast
wave (it has learned the slow wave and little else), while with the encoding the fit is almost exact.

Plain NeRF trains for hours and renders slowly, because every pixel needs hundreds of MLP evaluations. **Instant-NGP**
(Thomas Müller and colleagues, 2022) replaced most of the MLP by multiresolution hash tables of learned features,
cutting training to minutes; other variants handle unbounded scenes (Mip-NeRF 360), changing lighting, and surfaces
(NeuS, which uses a signed distance function inside the same rendering equation).

## 3D Gaussian splatting

**3D Gaussian splatting** (Bernhard Kerbl, Georgios Kopanas and colleagues, 2023) keeps the volume-rendering image
formation but drops the network and the ray marching. The scene is a set of up to millions of 3D Gaussians, each with a
mean $\boldsymbol{\mu}$, a covariance $\Sigma = R_g S S^\top R_g^\top$ (a rotation $R_g$ and axis scales $S$, which keeps
$\Sigma$ positive definite), an opacity $o$ and a view-dependent colour (spherical-harmonic coefficients). To render:

1. **Project** each Gaussian. The mean goes through the camera as usual. The covariance goes through the camera rotation
   $R$ and the **Jacobian** $J$ of the perspective projection at the mean (a local linear approximation, from Matthias
   Zwicker's EWA splatting):
   $$\Sigma' = J R\,\Sigma\,R^\top J^\top, \qquad
   J = \begin{pmatrix} f_x/z & 0 & -f_x x/z^2 \\ 0 & f_y/z & -f_y y/z^2 \end{pmatrix},$$
   with $(x, y, z)$ the mean in camera coordinates.
2. **Sort** the Gaussians by depth (per screen tile, on the GPU).
3. **Composite** front to back: at pixel $\mathbf{p}$, Gaussian $i$ has opacity $\alpha_i = o_i\exp\big(-\tfrac12
   (\mathbf{p} - \boldsymbol{\mu}'_i)^\top\Sigma_i'^{-1}(\mathbf{p} - \boldsymbol{\mu}'_i)\big)$ and the pixel colour is
   $\sum_i \mathbf{c}_i\alpha_i\prod_{j<i}(1 - \alpha_j)$: the same formula as NeRF's, with Gaussians instead of ray
   samples.

Rasterising sorted splats is what GPUs are good at, so the result renders in real time at high resolution. Training
starts from the SfM point cloud (one small Gaussian per point) and optimises every parameter by gradient descent on the
photo loss, with **adaptive density control**: Gaussians with large gradients are cloned or split, and nearly
transparent ones are pruned.

```python run
import numpy as np
import matplotlib.pyplot as plt

f, S = 60.0, 64
K = np.array([[f, 0, S / 2], [0, f, S / 2], [0, 0, 1]])

def project_gaussian(mu, Sigma):
    """Mean and 2D covariance of a camera-frame Gaussian (camera at the origin, R = I)."""
    x, y, z = mu
    J = np.array([[f / z, 0, -f * x / z ** 2], [0, f / z, -f * y / z ** 2]])
    m = (K @ mu)[:2] / z
    return m, J @ Sigma @ J.T

# Check the linearisation by Monte Carlo: project samples exactly and compare covariances
rng = np.random.default_rng(0)
mu = np.array([0.4, -0.2, 3.0])
Sigma = np.diag([0.02, 0.005, 0.03])
m, Cov = project_gaussian(mu, Sigma)
X = rng.multivariate_normal(mu, Sigma, 200_000)
px = (X @ K.T)[:, :2] / X[:, 2:]
print("2D covariance, EWA formula:\n", np.round(Cov, 3), "\nMonte Carlo:\n", np.round(np.cov(px.T), 3))

# Splat three coloured Gaussians, front to back
scene = [(np.array([0.3, 0.0, 2.5]), np.diag([0.08, 0.01, 0.01]), 0.9, [1.0, 0.3, 0.2]),
         (np.array([-0.1, 0.1, 3.0]), np.diag([0.01, 0.08, 0.02]), 0.9, [0.2, 0.5, 1.0]),
         (np.array([0.0, -0.3, 4.0]), np.diag([0.2, 0.02, 0.05]), 0.7, [0.3, 0.9, 0.3])]
u, v = np.meshgrid(np.arange(S) + 0.5, np.arange(S) + 0.5)
pix = np.stack([u, v], -1)
img, T = np.zeros((S, S, 3)), np.ones((S, S))
for mu, Sig, o, col in sorted(scene, key=lambda g: g[0][2]):        # nearest first
    m, C = project_gaussian(mu, Sig)
    d = pix - m
    a = o * np.exp(-0.5 * np.einsum("...i,ij,...j->...", d, np.linalg.inv(C), d))
    img += (T * a)[..., None] * np.array(col)
    T *= 1 - a
print("pixels more than half covered:", int((T < 0.5).sum()), "of", S * S)
plt.imshow(np.clip(img + T[..., None] * 0.05, 0, 1)); plt.title("Three splatted Gaussians"); plt.axis("off")
plt.show()
```

The projected covariance from the Jacobian matches the Monte Carlo covariance of exactly projected samples to within a
percent or so; the approximation degrades only for Gaussians that are large compared with their distance from the
camera. Where the red Gaussian (the nearest) overlaps the blue one, red dominates, because it is composited first and
leaves less transmittance for what lies behind.

:::warning Common mistakes
1. **Ray parameter versus depth.** If ray directions are normalised to unit length, the ray parameter $t$ is the
   distance along the ray, not the depth $Z$; back-projecting with the wrong one bends flat walls into curved ones.
   Using directions with $z = 1$, as here, makes $t = Z$.
2. **Mixing camera conventions** (lesson 1). NeRF code descended from graphics uses OpenGL cameras ($-z$ forward);
   COLMAP uses vision cameras. Converting poses wrongly gives a training loss that never falls.
3. **Forgetting the last interval.** The final sample needs a spacing (often a very large one) so that a ray that has
   not hit anything can still become opaque at the far bound, or a background colour must be composited behind it.
4. **Kabsch without the determinant fix.** On nearly planar or noisy data the SVD solution can be a reflection
   ($\det R = -1$), which no rigid motion can produce.
5. **ICP from a bad start.** It converges to the nearest local minimum; align coarsely first.
6. **Expecting geometry from a radiance field.** A NeRF optimises appearance; its density can be fuzzy or contain
   "floaters" that look right from training views only. Extracting a clean mesh needs surface-based variants or
   regularisation, and few or badly spread photos make the problem underdetermined.
:::

:::quiz Quick check
- q: 'Along a ray, three samples have opacities $\alpha = 0.5, 0.5, 0.5$. What are their rendering weights $w_i = T_i\alpha_i$?'
  options: ['0.5, 0.25, 0.125', '0.5, 0.5, 0.5', '0.333, 0.333, 0.333', '0.125, 0.25, 0.5']
  answer: A
  solution: |
    1. $T_1 = 1$, so $w_1 = 0.5$.
    2. $T_2 = 1 - 0.5 = 0.5$, so $w_2 = 0.25$.
    3. $T_3 = 0.5 \times 0.5 = 0.25$, so $w_3 = 0.125$: **A**. The weights sum to 0.875, the ray's total opacity.
    4. B ignores occlusion; C normalises as if every sample were equally visible; D reverses the order (back-to-front without occlusion).
- q: 'Why does NeRF apply a positional encoding to its input coordinates?'
  options: ['An MLP fed raw coordinates learns high frequencies very slowly; sinusoidal features let it represent fine detail', 'To make the network invariant to translation', 'To reduce the number of parameters', 'To encode the camera intrinsics']
  answer: A
  solution: |
    1. Gradient descent on an MLP with low-dimensional input fits low-frequency components first (spectral bias).
    2. Feeding $\sin(2^k\pi p)$ and $\cos(2^k\pi p)$ gives the network high-frequency building blocks, so fine detail is learnable: **A**.
    3. B is wrong (the encoding depends on absolute position); C is wrong (the first layer gets wider); D is unrelated: intrinsics are used to build rays.
- q: 'The Kabsch algorithm returns $R$ with $\det R = -1$ unless corrected. What does that mean?'
  options: ['The best orthogonal matrix is a reflection, which is not a rigid motion; flipping the sign of the last singular direction gives the best rotation', 'The point clouds are perfectly aligned', 'The translation is wrong', 'The algorithm has diverged']
  answer: A
  solution: |
    1. The SVD solution is the best *orthogonal* matrix, and orthogonal matrices include reflections.
    2. A physical scan cannot be mirrored, so we want the best matrix with determinant $+1$; inserting $\operatorname{diag}(1, 1, \det(VU^\top))$ gives it: **A**.
    3. B, C and D do not follow: a reflection typically appears with noisy, nearly planar or symmetric data.
- q: 'Which statements about 3D Gaussian splatting are true? Select all that apply.'
  type: multi
  options: ['Each Gaussian''s 2D footprint comes from linearising the projection at its mean', 'Gaussians are composited front to back with the same transmittance formula as NeRF', 'It needs a neural network evaluated at hundreds of points per pixel', 'Training usually starts from the sparse point cloud produced by structure from motion']
  answer: [A, B, D]
  solution: |
    1. The covariance is projected as $J R \Sigma R^\top J^\top$, with $J$ the Jacobian at the mean: A.
    2. After depth sorting, colours are blended with $\alpha_i \prod_{j<i}(1 - \alpha_j)$, the discrete volume-rendering formula: B.
    3. Initialisation from the SfM points is standard: D.
    4. C describes NeRF; splatting has no network and no ray marching, which is why it renders in real time.
:::

## Exercises

:::exercise [easy] Back-project a depth map
Write `backproject(depth, K)` returning an (H*W) x 3 array of camera-frame points, one per pixel in row-major order, using
pixel centres $(u, v) = (\text{col} + 0.5, \text{row} + 0.5)$.

```python starter
import numpy as np

def backproject(depth, K):
    pass
```

```python tests
import numpy as np
K = np.array([[100.0, 0, 2], [0, 100.0, 1.5], [0, 0, 1]])
depth = np.full((3, 4), 2.0)
P = backproject(depth, K)
assert P.shape == (12, 3)
assert np.allclose(P[:, 2], 2.0), "z equals the depth"
assert np.allclose(P[0], [(0.5 - 2) * 2 / 100, (0.5 - 1.5) * 2 / 100, 2.0])
assert np.allclose(P[5], [(1.5 - 2) * 2 / 100, 0.0, 2.0]), "row 1, column 1"
pix = P @ K.T
assert np.allclose(pix[:, :2] / pix[:, 2:], np.stack(np.meshgrid(np.arange(4) + 0.5, np.arange(3) + 0.5), -1).reshape(-1, 2)), "re-projection returns the pixel centres"
```

:::solution
```python
import numpy as np

def backproject(depth, K):
    H, W = depth.shape
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    pix = np.stack([u, v, np.ones_like(u)], axis=-1).reshape(-1, 3)
    rays = pix @ np.linalg.inv(K).T              # each ray has z = 1
    return rays * depth.reshape(-1, 1)
```
$K^{-1}(u, v, 1)^\top$ is the point on the ray at depth 1; multiplying by the depth slides it to the surface. `meshgrid`
with its default indexing gives arrays of shape (H, W) whose row-major flattening matches the order of `depth.ravel()`.
:::
:::

:::exercise [easy] Rendering weights along a ray
Write `render_weights(sigma, delta)` that returns `(w, T)`: the weights $w_i = T_i\alpha_i$ and transmittances $T_i$ for
densities `sigma` and spacings `delta` (1D arrays of the same length).

```python starter
import numpy as np

def render_weights(sigma, delta):
    pass
```

```python tests
import numpy as np
w, T = render_weights(np.zeros(5), np.ones(5))
assert np.allclose(w, 0) and np.allclose(T, 1), "empty space"
w, T = render_weights(np.array([0.0, 1e6, 3.0]), np.ones(3))
assert np.allclose(w, [0, 1, 0]), "an opaque wall takes all the weight"
sig, dl = np.full(1000, 2.0), np.full(1000, 0.001)
w, T = render_weights(sig, dl)
assert np.isclose(w.sum(), 1 - np.exp(-2.0)), "total opacity of a uniform medium of optical depth 2"
assert np.isclose(T[0], 1.0) and T[-1] < T[0]
```

:::solution
```python
import numpy as np

def render_weights(sigma, delta):
    alpha = 1 - np.exp(-np.asarray(sigma) * np.asarray(delta))
    T = np.concatenate([[1.0], np.cumprod(1 - alpha)[:-1]])
    return T * alpha, T
```
$T_i$ is the product of $(1 - \alpha_j)$ for the samples *before* $i$, hence the shifted cumulative product starting at
1. For a uniform medium the weights telescope: $\sum_i T_i\alpha_i = 1 - \prod_i(1 - \alpha_i) = 1 - e^{-\sum\sigma_i
\delta_i}$, the continuous answer exactly.
:::
:::

:::exercise [medium] The Kabsch algorithm
Write `kabsch(P, Q)` returning `(R, t)`, the proper rotation and translation that minimise
$\sum_i\lVert R\mathbf{p}_i + \mathbf{t} - \mathbf{q}_i\rVert^2$ for corresponding rows of `P` and `Q` (N x 3).

```python starter
import numpy as np

def kabsch(P, Q):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
def rot(axis, deg):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    S = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    th = np.radians(deg)
    return np.eye(3) + np.sin(th) * S + (1 - np.cos(th)) * S @ S
P = rng.normal(size=(50, 3))
R0, t0 = rot([1, -1, 2], 70), np.array([0.5, 2.0, -1.0])
R, t = kabsch(P, P @ R0.T + t0)
assert np.allclose(R, R0) and np.allclose(t, t0)
assert np.isclose(np.linalg.det(R), 1.0)
flat = rng.normal(size=(30, 3)) * [1, 1, 0]           # planar points
mirror = flat * [1, 1, -1] + rng.normal(0, 0.01, (30, 3))
R2, _ = kabsch(flat, mirror)
assert np.isclose(np.linalg.det(R2), 1.0), "must never return a reflection"
```

:::hint
Centre both sets, form `H = Pc.T @ Qc`, take `U, S, Vt = np.linalg.svd(H)`. Then `R = Vt.T @ D @ U.T` with
`D = diag(1, 1, sign(det(Vt.T @ U.T)))`, and `t = q_mean - R @ p_mean`.
:::

:::solution
```python
import numpy as np

def kabsch(P, Q):
    p0, q0 = P.mean(axis=0), Q.mean(axis=0)
    H = (P - p0).T @ (Q - q0)
    U, _, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1.0, 1.0, d]) @ U.T
    return R, q0 - R @ p0
```
The objective equals a constant minus $2\operatorname{tr}(R H)$, so we maximise $\operatorname{tr}(RH) = \operatorname{tr}
(R U\Sigma V^\top)$. Over orthogonal matrices the maximum is at $R = VU^\top$; restricted to rotations, if $VU^\top$ is a
reflection the best we can do is flip the direction of the smallest singular value, which costs least. The translation
then just matches the centroids.
:::
:::

:::exercise [medium] Positional encoding
Write `positional_encoding(x, L, include_input=True)` for an N x D array of coordinates, returning the N x (D + 2DL)
array $[\mathbf{x}, \sin(2^0\pi\mathbf{x}), \cos(2^0\pi\mathbf{x}), \dots, \sin(2^{L-1}\pi\mathbf{x}),
\cos(2^{L-1}\pi\mathbf{x})]$, where each sine or cosine block has D columns (without the leading $\mathbf{x}$ if
`include_input` is false).

```python starter
import numpy as np

def positional_encoding(x, L, include_input=True):
    pass
```

```python tests
import numpy as np
x = np.array([[0.25, -0.5, 1.0]])
e = positional_encoding(x, 2)
assert e.shape == (1, 3 + 2 * 3 * 2)
assert np.allclose(e[0, :3], x[0])
assert np.allclose(e[0, 3:6], np.sin(np.pi * x[0]))
assert np.allclose(e[0, 6:9], np.cos(np.pi * x[0]))
assert np.allclose(e[0, 9:12], np.sin(2 * np.pi * x[0]))
assert np.allclose(e[0, 12:15], np.cos(2 * np.pi * x[0]))
assert positional_encoding(np.zeros((4, 2)), 3, include_input=False).shape == (4, 12)
```

:::solution
```python
import numpy as np

def positional_encoding(x, L, include_input=True):
    x = np.asarray(x, float)
    parts = [x] if include_input else []
    for k in range(L):
        parts += [np.sin(2.0 ** k * np.pi * x), np.cos(2.0 ** k * np.pi * x)]
    return np.concatenate(parts, axis=1)
```
NeRF uses $L = 10$ for positions and $L = 4$ for viewing directions: 60 and 24 features from 3 numbers each. The highest
frequency sets the finest detail the field can easily express; too high and the field becomes noisy between training
views.
:::
:::

:::exercise [hard] Iterative closest point
Write `icp(source, target, iters=40)` returning `(R, t)` such that `source @ R.T + t` aligns with `target` (N x 3 and
M x 3, no known correspondences). Use `scipy.spatial.cKDTree` for nearest neighbours and the Kabsch step on each
iteration, and accumulate the motion.

```python starter
import numpy as np
from scipy.spatial import cKDTree

def icp(source, target, iters=40):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
def surface(n):
    v = rng.normal(size=(n, 3)); v /= np.linalg.norm(v, axis=1, keepdims=True)
    r = 1 + 0.3 * np.sin(3 * v[:, 0]) * np.cos(2 * v[:, 1])
    return v * r[:, None] * [1.0, 0.6, 0.4]
def rot(axis, deg):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    S = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    th = np.radians(deg)
    return np.eye(3) + np.sin(th) * S + (1 - np.cos(th)) * S @ S
target = surface(3000)
R0, t0 = rot([2, 1, -1], 15), np.array([0.05, 0.1, -0.05])
source = (surface(2000) - t0) @ R0                      # target frame = R0 source + t0
R, t = icp(source, target)
assert np.allclose(R @ R.T, np.eye(3), atol=1e-9) and np.isclose(np.linalg.det(R), 1)
ang = np.degrees(np.arccos(np.clip((np.trace(R.T @ R0) - 1) / 2, -1, 1)))
assert ang < 1.0, f"rotation off by {ang:.2f} degrees"
assert np.linalg.norm(t - t0) < 0.02, f"translation off by {np.linalg.norm(t - t0):.3f}"
```

:::hint
Keep `R_total = I`, `t_total = 0`. Each iteration: query the tree with the current source points, solve Kabsch between
the current points and their nearest targets, apply it to the current points, and update
`R_total, t_total = R @ R_total, R @ t_total + t` (composition of rigid motions).
:::

:::solution
```python
import numpy as np
from scipy.spatial import cKDTree

def _kabsch(P, Q):
    p0, q0 = P.mean(0), Q.mean(0)
    U, _, Vt = np.linalg.svd((P - p0).T @ (Q - q0))
    D = np.diag([1.0, 1.0, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    return R, q0 - R @ p0

def icp(source, target, iters=40):
    tree = cKDTree(target)
    R_tot, t_tot = np.eye(3), np.zeros(3)
    cur = np.asarray(source, float).copy()
    for _ in range(iters):
        _, idx = tree.query(cur)
        R, t = _kabsch(cur, target[idx])
        cur = cur @ R.T + t
        R_tot, t_tot = R @ R_tot, R @ t_tot + t
    return R_tot, t_tot
```
Applying $(R_1, \mathbf{t}_1)$ then $(R_2, \mathbf{t}_2)$ gives $R_2(R_1\mathbf{x} + \mathbf{t}_1) + \mathbf{t}_2$, so the
composed motion is $(R_2R_1, R_2\mathbf{t}_1 + \mathbf{t}_2)$. Each iteration cannot increase the error: the Kabsch step is
optimal for the current pairs, and re-pairing with nearest neighbours can only shorten each distance. That is why ICP
converges, but only to a local minimum.
:::
:::

:::exercise [hard] Projecting a 3D Gaussian
Write `project_gaussian(mu, Sigma, K, R, t)` for a Gaussian with world-frame mean `mu` and covariance `Sigma`, seen by a
camera with intrinsics `K` (zero skew) and world-to-camera motion `R`, `t`. Return `(m, C)`: the 2D pixel mean and the
$2 \times 2$ covariance from the linearised (EWA) projection.

```python starter
import numpy as np

def project_gaussian(mu, Sigma, K, R, t):
    pass
```

```python tests
import numpy as np
K = np.array([[500.0, 0, 320], [0, 480.0, 240], [0, 0, 1]])
m, C = project_gaussian(np.array([0, 0, 4.0]), np.diag([0.01, 0.04, 0.09]), K, np.eye(3), np.zeros(3))
assert np.allclose(m, [320, 240])
assert np.allclose(C, np.diag([500 ** 2 * 0.01 / 16, 480 ** 2 * 0.04 / 16])), "on axis, depth spread does not show"
a = np.radians(30)
R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
t = np.array([0.2, -0.1, 3.0])
mu = np.array([0.3, 0.2, 1.0]); A = np.array([[0.1, 0.02, 0], [0.0, 0.05, 0.01], [0.03, 0, 0.08]])
Sigma = A @ A.T * 0.05
m, C = project_gaussian(mu, Sigma, K, R, t)
rng = np.random.default_rng(0)
X = rng.multivariate_normal(mu, Sigma, 400_000) @ R.T + t
px = (X @ K.T)[:, :2] / X[:, 2:]
assert np.allclose(m, px.mean(0), rtol=0, atol=0.2), "mean close to the projected samples"
assert np.allclose(C, np.cov(px.T), rtol=0.05), "covariance close to Monte Carlo"
```

:::hint
Move the mean into the camera frame, $\mathbf{x}_c = R\boldsymbol{\mu} + \mathbf{t}$, and project it. The covariance in the
camera frame is $R\Sigma R^\top$; then apply the Jacobian of $(x, y, z) \mapsto (f_x x/z + c_x, f_y y/z + c_y)$ at
$\mathbf{x}_c$.
:::

:::solution
```python
import numpy as np

def project_gaussian(mu, Sigma, K, R, t):
    xc = R @ mu + t
    x, y, z = xc
    fx, fy = K[0, 0], K[1, 1]
    m = np.array([fx * x / z + K[0, 2], fy * y / z + K[1, 2]])
    J = np.array([[fx / z, 0.0, -fx * x / z ** 2],
                  [0.0, fy / z, -fy * y / z ** 2]])
    return m, J @ (R @ Sigma @ R.T) @ J.T
```
A linear map $A$ turns a covariance $\Sigma$ into $A\Sigma A^\top$. The rotation is linear exactly; the perspective
division is not, so we use its first-order Taylor expansion at the mean, whose matrix is $J$. The approximation is good
when the Gaussian is small compared with its depth, which is why the Monte Carlo check agrees to a few percent. On the
optical axis, the third column of $J$ is zero: spread along the viewing direction does not change the footprint.
:::
:::

:::summary
- 3D can be stored as depth maps, point clouds, meshes, voxels, implicit surfaces, radiance fields or Gaussians; photogrammetry goes photos → SfM → multi-view stereo → fused points → surface.
- **Back-projection** $\mathbf{X} = Z K^{-1}(u, v, 1)^\top$ turns depth into points; simple shapes such as spheres fit by **linear least squares**.
- **Kabsch** gives the best rotation from an SVD (with the determinant fix); **ICP** alternates nearest-neighbour pairing and Kabsch, and needs a rough start.
- **Volume rendering**: $\alpha_i = 1 - e^{-\sigma_i\delta_i}$, $T_i = \prod_{j<i}(1 - \alpha_j)$, $\hat{C} = \sum T_i\alpha_i\mathbf{c}_i$: alpha compositing, differentiable in density and colour.
- **NeRF** fits an MLP field to posed photos through this renderer; **positional encoding** overcomes the MLP's spectral bias.
- **3D Gaussian splatting** projects Gaussians with the Jacobian, $\Sigma' = JR\Sigma R^\top J^\top$, sorts them and composites them with the same formula, in real time.
:::
