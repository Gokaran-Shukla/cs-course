---
title: "Multiple-view geometry"
minutes: 130
objectives:
  - "Estimate a homography with the normalised DLT and explain when two views are related by one"
  - "Fit models robustly with RANSAC and choose its number of iterations"
  - "Derive the epipolar constraint, estimate the fundamental matrix with the eight-point algorithm, and recover relative pose from the essential matrix"
  - "Triangulate 3D points and refine a reconstruction with bundle adjustment"
  - "Compute depth from a rectified stereo pair by block matching"
---

One photo cannot tell a small toy car close up from a real car far away: projection threw the depth away. Two photos
from slightly different places can. Your two eyes, 6.5 cm apart, do it all the time, and so does every phone that blurs
the background of a portrait or builds a 3D model from a walk around an object. This lesson answers three questions in
order. When are two images related by a simple 2D transformation (and how do we stitch them)? What constraint ties
matching points together when the camera moves through a 3D scene? And how do we turn matches into camera poses and 3D
points, robustly, when a third of the matches are wrong?

We use the vision camera conventions of lesson 1 ($P = K[R \mid \mathbf{t}]$, $z$ forward, $y$ down) and the
"smallest singular vector" trick from its DLT.

## Homographies: when one view is a warp of another

A **homography** is an invertible $3 \times 3$ matrix $H$ acting on homogeneous image points, $\tilde{\mathbf{x}}_2
\simeq H\tilde{\mathbf{x}}_1$ (equal up to scale). It has $9 - 1 = 8$ degrees of freedom and maps lines to lines; it is
the most general such map of the plane, also called a **projective transformation**. Two images are related exactly by a
homography in two important cases.

* **The scene is a plane.** Points on the plane $\mathbf{n}^\top\mathbf{X} = d$ (in camera 1's frame) satisfy
  $\mathbf{n}^\top\mathbf{X}/d = 1$, so $R\mathbf{X} + \mathbf{t} = (R + \mathbf{t}\mathbf{n}^\top/d)\,\mathbf{X}$ and
  $$H = K_2\left(R + \frac{\mathbf{t}\,\mathbf{n}^\top}{d}\right)K_1^{-1}.$$
  Documents, posters, floors, and the checkerboard of Zhang's calibration (lesson 1) all use this.
* **The camera only rotates** about its centre ($\mathbf{t} = \mathbf{0}$), whatever the scene: $H = K_2 R K_1^{-1}$.
  This is why a panorama must be shot by turning, not walking: any translation makes near and far objects shift by
  different amounts (**parallax**), and no single warp can align them.

Estimating $H$ from $n \ge 4$ matches is a DLT like the camera's. Writing $\tilde{\mathbf{x}}_2 \times
H\tilde{\mathbf{x}}_1 = \mathbf{0}$ gives two independent linear equations per match in the nine entries
$\mathbf{h}$ (rows of $H$, stacked):

$$
\begin{pmatrix}
-x & -y & -1 & 0 & 0 & 0 & ux & uy & u \\
0 & 0 & 0 & -x & -y & -1 & vx & vy & v
\end{pmatrix}\mathbf{h} = \mathbf{0},
$$

for a match $(x, y) \to (u, v)$. Normalise both point sets first, as in lesson 1, take the smallest right singular vector,
and undo the normalisation: $H = T_2^{-1} H_n T_1$.

```python run
import numpy as np

def normaliser(pts):
    c = pts.mean(axis=0)
    s = np.sqrt(2) / np.linalg.norm(pts - c, axis=1).mean()
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])

def homog(p):
    return np.hstack([p, np.ones((len(p), 1))])

def apply_h(H, p):
    q = homog(p) @ H.T
    return q[:, :2] / q[:, 2:]

def homography_dlt(src, dst):
    T1, T2 = normaliser(src), normaliser(dst)
    a, b = apply_h(T1, src), apply_h(T2, dst)
    A = []
    for (x, y), (u, v) in zip(a, b):
        A.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        A.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    Hn = np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)
    H = np.linalg.inv(T2) @ Hn @ T1
    return H / H[2, 2]

# A camera that only turns by 20 degrees: H = K R K^-1, whatever the depths
K = np.array([[700.0, 0, 320], [0, 700.0, 240], [0, 0, 1]])
a = np.radians(20)
R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
rng = np.random.default_rng(0)
X = rng.uniform([-3, -2, 2], [3, 2, 30], (50, 3))          # depths from 2 m to 30 m
x1 = (X @ K.T)[:, :2] / X[:, 2:]
x2c = X @ R.T @ K.T
x2 = x2c[:, :2] / x2c[:, 2:]
H_true = K @ R @ np.linalg.inv(K)
H = homography_dlt(x1, x2)
print("H estimated:\n", np.round(H, 5))
print("largest difference from K R K^-1:", np.abs(H - H_true / H_true[2, 2]).max())
print("max transfer error:", np.abs(apply_h(H, x1) - x2).max(), "px")
```

The estimated homography matches $KRK^{-1}$ to many decimals even though the points lie at very different depths: a pure
rotation has no parallax.

## RANSAC: fitting with outliers

Feature matching (lesson 2) always leaves wrong matches, often 20 to 50 percent of them. Least squares is ruined by a
single gross outlier, because squared errors let one bad point pull the fit arbitrarily far. Martin Fischler and Robert
Bolles's **RANSAC** (random sample consensus, 1981) turns the problem around:

1. Pick a **minimal sample** at random: the fewest matches that determine the model ($s = 4$ for a homography, 8 or
   fewer for a fundamental matrix, 2 for a line).
2. Fit the model to the sample.
3. Count the **inliers**: matches whose error under the model is below a threshold $\tau$ (a few pixels).
4. Repeat, keep the model with the most inliers, and finally **refit** to all its inliers by least squares.

How many iterations? If a fraction $w$ of matches are inliers, a random sample is all-inlier with probability $w^s$. To
draw at least one clean sample with probability $p$ after $N$ tries we need $1 - (1 - w^s)^N \ge p$:

$$
N = \left\lceil \frac{\log(1 - p)}{\log(1 - w^s)} \right\rceil.
$$

With $w = 0.5$, $s = 4$ and $p = 0.99$, $N = 72$. The count grows quickly with $s$ and with the outlier fraction, which is
why **minimal solvers** (such as David Nistér's five-point algorithm for the essential matrix) matter. In practice $w$ is
unknown, so $N$ is updated adaptively from the best inlier count found so far.

:::example Stitching a poster despite bad matches
**Problem.** Two photos show a poster on a wall. Of 120 matches, 45 are wrong. Estimate the homography from photo 1 to
photo 2.

**Plan.** Simulate the poster plane seen by two cameras, add 1 px noise to all matches and replace 45 with random
points. Compare plain least squares (DLT on everything) with RANSAC.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(3)

def normaliser(pts):
    c = pts.mean(axis=0)
    s = np.sqrt(2) / np.linalg.norm(pts - c, axis=1).mean()
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])

def apply_h(H, p):
    q = np.hstack([p, np.ones((len(p), 1))]) @ H.T
    return q[:, :2] / q[:, 2:]

def homography_dlt(src, dst):
    T1, T2 = normaliser(src), normaliser(dst)
    a, b = apply_h(T1, src), apply_h(T2, dst)
    A = []
    for (x, y), (u, v) in zip(a, b):
        A.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        A.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    H = np.linalg.inv(T2) @ np.linalg.svd(np.array(A))[2][-1].reshape(3, 3) @ T1
    return H / H[2, 2]

H_true = np.array([[0.9, 0.08, 40.0], [-0.05, 1.05, 12.0], [2e-4, -1e-4, 1.0]])
x1 = rng.uniform(0, 640, (120, 2))
x2 = apply_h(H_true, x1) + rng.normal(0, 1.0, (120, 2))
bad = rng.choice(120, 45, replace=False)
x2[bad] = rng.uniform(0, 640, (45, 2))                 # wrong matches

def ransac_h(x1, x2, tau=3.0, p=0.99, rng=rng):
    best, N, it = np.zeros(len(x1), bool), 1000, 0
    while it < N:
        idx = rng.choice(len(x1), 4, replace=False)
        H = homography_dlt(x1[idx], x2[idx])
        inl = np.linalg.norm(apply_h(H, x1) - x2, axis=1) < tau
        if inl.sum() > best.sum():
            best = inl
            w = inl.mean()                              # adapt N to the best inlier ratio so far
            N = min(1000, int(np.ceil(np.log(1 - p) / np.log(1 - w ** 4))))
        it += 1
    H = homography_dlt(x1[best], x2[best])              # refit on the inliers ...
    best = np.linalg.norm(apply_h(H, x1) - x2, axis=1) < tau
    return homography_dlt(x1[best], x2[best]), best, it   # ... recount, and refit once more

grid = rng.uniform(0, 640, (200, 2))                   # judge each H on fresh poster points
err = lambda H: np.linalg.norm(apply_h(H, grid) - apply_h(H_true, grid), axis=1).mean()
H_ls = homography_dlt(x1, x2)
H_r, inliers, iters = ransac_h(x1, x2)
truly_good = np.ones(120, bool); truly_good[bad] = False
print(f"least squares on all matches: mean error {err(H_ls):8.2f} px")
print(f"RANSAC ({iters} iterations):  mean error {err(H_r):8.2f} px")
print("inliers found:", inliers.sum(), "| correct matches among them:", (inliers & truly_good).sum(), "of", truly_good.sum())
```

1. The least-squares fit is dragged tens of pixels off by the outliers.
2. RANSAC stops after about a hundred iterations: the adaptive rule ends the loop once enough samples have been drawn
   for the best inlier ratio seen so far.
3. The model from the best minimal sample is itself noisy, so it misses some correct matches. Refitting on its inliers,
   recounting and refitting again recovers essentially all 75 correct matches (a wrong match that happens to land within
   3 px would also be kept, and would do little harm).

**Check.** The RANSAC homography transfers fresh poster points with sub-pixel error, consistent with the 1 px noise. The
threshold $\tau = 3$ px is about three noise standard deviations, a standard choice.
:::

## Epipolar geometry

When the camera translates through a 3D scene, no homography relates the views. But a weaker constraint still holds
for every match. A point $\mathbf{x}_1$ in image 1 back-projects to a ray. Its match in image 2 must lie on the image of
that ray, a line called the **epipolar line**. All epipolar lines in image 2 pass through one point, the **epipole**
$\mathbf{e}_2$: the image of camera 1's centre.

```text
                  X  (3D point)
                 /\
                /  \
   image 1   x1/    \x2   image 2
     -------*/-      -\*-------
           / \  plane  / \
          /   \       /   \
        C1 -----------------  C2      baseline C1-C2 meets the images at the epipoles
```

The two centres and the 3D point span the **epipolar plane**. Algebraically, in **normalised coordinates**
$\hat{\mathbf{x}} = K^{-1}\tilde{\mathbf{x}}$ (rays) with $\mathbf{X}_2 = R\mathbf{X}_1 + \mathbf{t}$: take the cross
product with $\mathbf{t}$ and then the dot product with $\mathbf{X}_2$,

$$
\mathbf{X}_2^\top[\mathbf{t}]_\times\mathbf{X}_2 = 0 = \mathbf{X}_2^\top[\mathbf{t}]_\times R\,\mathbf{X}_1
\quad\Longrightarrow\quad \hat{\mathbf{x}}_2^\top E\,\hat{\mathbf{x}}_1 = 0, \qquad E = [\mathbf{t}]_\times R,
$$

where $[\mathbf{t}]_\times$ is the **skew-symmetric matrix** with $[\mathbf{t}]_\times\mathbf{v} = \mathbf{t} \times
\mathbf{v}$, and we divided by the depths. $E$ is the **essential matrix** (H. C. Longuet-Higgins, 1981). It has 5
degrees of freedom (3 rotation, 2 for the direction of $\mathbf{t}$: its length cannot be known from images alone) and
its singular values are $(\sigma, \sigma, 0)$. In pixel coordinates the same constraint is

$$
\tilde{\mathbf{x}}_2^\top F\,\tilde{\mathbf{x}}_1 = 0, \qquad F = K_2^{-\top}E\,K_1^{-1},
$$

with the **fundamental matrix** $F$: rank 2, 7 degrees of freedom, and usable without calibration. The epipolar line of
$\mathbf{x}_1$ is $\mathbf{l}_2 = F\tilde{\mathbf{x}}_1$ (a line $(a, b, c)$ means $au + bv + c = 0$), and the epipoles
are the null vectors, $F\mathbf{e}_1 = \mathbf{0}$ and $F^\top\mathbf{e}_2 = \mathbf{0}$.

The constraint is linear in $F$: $\tilde{\mathbf{x}}_2^\top F\tilde{\mathbf{x}}_1 = (\tilde{\mathbf{x}}_2 \otimes
\tilde{\mathbf{x}}_1)^\top\mathbf{f}$ with $\mathbf{f}$ the rows of $F$ stacked. Eight matches determine $\mathbf{f}$ up
to scale: the **eight-point algorithm**. Normalise, solve by SVD, then **enforce rank 2** by zeroing the smallest
singular value (the closest rank-2 matrix in the Frobenius norm), and denormalise, $F = T_2^\top F_n T_1$.

Going from $E$ to the camera motion: with $E = U\operatorname{diag}(1, 1, 0)V^\top$ and $W = \begin{pmatrix} 0 & -1 & 0
\\ 1 & 0 & 0 \\ 0 & 0 & 1\end{pmatrix}$, the rotation is $UWV^\top$ or $UW^\top V^\top$ and $\mathbf{t} = \pm\mathbf{u}_3$
(the last column of $U$): four candidates. Only one puts the reconstructed points in front of *both* cameras, the
**cheirality** test.

## Triangulation and two-view reconstruction

Given two cameras and a match, the 3D point is where the two rays meet. With noise they miss each other, so we solve
for the best point. The **linear triangulation** uses $\tilde{\mathbf{x}} \times P\tilde{\mathbf{X}} = \mathbf{0}$: with
rows $\mathbf{p}^{1\top}, \mathbf{p}^{2\top}, \mathbf{p}^{3\top}$ of each camera,

$$
\begin{pmatrix}
u_1\mathbf{p}_1^{3\top} - \mathbf{p}_1^{1\top} \\ v_1\mathbf{p}_1^{3\top} - \mathbf{p}_1^{2\top} \\
u_2\mathbf{p}_2^{3\top} - \mathbf{p}_2^{1\top} \\ v_2\mathbf{p}_2^{3\top} - \mathbf{p}_2^{2\top}
\end{pmatrix}\tilde{\mathbf{X}} = \mathbf{0},
$$

solved again by the smallest singular vector. Depth precision depends on the angle between the rays: points far away
compared with the **baseline** (the distance between the centres) are triangulated poorly.

:::example From two photos to cameras and 3D points
**Problem.** A calibrated camera ($K$ known) photographs an object from two positions. From 60 noisy matches, recover the
relative pose and the 3D points.

**Plan.** (1) Normalised eight-point for $F$, then $E = K^\top F K$, projected to singular values $(1, 1, 0)$.
(2) Decompose $E$ into four poses and keep the one passing the cheirality test. (3) Triangulate. (4) Compare with the
truth, which we can only match up to the unknown scale.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(1)
K = np.array([[800.0, 0, 320], [0, 800.0, 240], [0, 0, 1]])

def look_at(eye, target, up=(0, -1, 0)):            # vision convention, y down
    eye, target, up = (np.asarray(v, float) for v in (eye, target, up))
    z = target - eye; z /= np.linalg.norm(z)
    x = np.cross(z, up); x /= np.linalg.norm(x)
    R = np.stack([x, np.cross(z, x), z])
    return R, -R @ eye

def project(P, X):
    x = np.hstack([X, np.ones((len(X), 1))]) @ P.T
    return x[:, :2] / x[:, 2:]

X = rng.uniform([-1, -1, 4], [1, 1, 6], (60, 3))      # the object, in camera 1's frame
R_true, t_true = look_at([1.0, 0.1, 0.0], [0, 0, 5])    # camera 2: 1 m to the right, turned to the object
P1 = K @ np.hstack([np.eye(3), np.zeros((3, 1))])
P2 = K @ np.hstack([R_true, t_true[:, None]])
x1 = project(P1, X) + rng.normal(0, 0.5, (60, 2))
x2 = project(P2, X) + rng.normal(0, 0.5, (60, 2))

def normaliser(pts):
    c = pts.mean(axis=0)
    s = np.sqrt(2) / np.linalg.norm(pts - c, axis=1).mean()
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])

def eight_point(x1, x2):
    T1, T2 = normaliser(x1), normaliser(x2)
    a = np.hstack([x1, np.ones((len(x1), 1))]) @ T1.T
    b = np.hstack([x2, np.ones((len(x2), 1))]) @ T2.T
    A = np.array([np.kron(q, p) for p, q in zip(a, b)])  # rows: x2 (kron) x1
    F = np.linalg.svd(A)[2][-1].reshape(3, 3)
    U, S, Vt = np.linalg.svd(F)
    F = U @ np.diag([S[0], S[1], 0]) @ Vt                # enforce rank 2
    return T2.T @ F @ T1

def triangulate(P1, P2, u1, u2):
    A = np.array([u1[0] * P1[2] - P1[0], u1[1] * P1[2] - P1[1],
                  u2[0] * P2[2] - P2[0], u2[1] * P2[2] - P2[1]])
    Xh = np.linalg.svd(A)[2][-1]
    return Xh[:3] / Xh[3]

F = eight_point(x1, x2)
E = K.T @ F @ K
U, _, Vt = np.linalg.svd(E)
if np.linalg.det(U) < 0: U = -U
if np.linalg.det(Vt) < 0: Vt = -Vt
W = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])
best = None
for R in (U @ W @ Vt, U @ W.T @ Vt):
    for t in (U[:, 2], -U[:, 2]):
        P2e = K @ np.hstack([R, t[:, None]])
        Xe = np.array([triangulate(P1, P2e, a, b) for a, b in zip(x1, x2)])
        in_front = ((Xe[:, 2] > 0) & ((Xe @ R.T + t)[:, 2] > 0)).sum()
        print(f"candidate: points in front of both cameras = {in_front}")
        if best is None or in_front > best[0]:
            best = (in_front, R, t, Xe)

_, R, t, Xe = best
ang = np.degrees(np.arccos(np.clip((np.trace(R.T @ R_true) - 1) / 2, -1, 1)))
print(f"rotation error {ang:.3f} deg, translation direction error "
      f"{np.degrees(np.arccos(t @ t_true / np.linalg.norm(t_true))):.3f} deg")
scale = np.linalg.norm(t_true)                          # the one thing images cannot tell us
print("median 3D error after fixing the scale:", np.round(np.median(np.linalg.norm(Xe * scale - X, axis=1)), 4), "m")
```

1. Exactly one of the four candidates puts all 60 points in front of both cameras; the others put most of them behind
   one camera or the other.
2. The recovered rotation is within a fraction of a degree of the truth and the translation direction within a degree
   or two.
3. After multiplying by the true baseline length, the median point is about 10 cm from the truth. The eight-point
   algorithm minimises an *algebraic* error, not the reprojection error, and small errors in the translation direction
   move every point; the next section's bundle adjustment is the cure.

**Check.** The reconstruction is correct only **up to scale**: shrinking the whole world and the baseline together
gives identical photos. A phone fixes the scale with its accelerometer (visual-inertial odometry), a known object, or
a second, calibrated camera.
:::

## Many views: structure from motion and bundle adjustment

**Structure from motion** (SfM) extends this to hundreds of photos: match features between pairs, verify each pair
geometrically with RANSAC on $F$ or $E$, initialise from a good pair, then add cameras one at a time. A new camera is
placed from matches to already-reconstructed 3D points (the **perspective-n-point** problem, a cousin of the DLT
resection of lesson 1), and new points are triangulated. Errors accumulate, so the reconstruction is regularly
refined by **bundle adjustment**: minimise the total reprojection error over all camera parameters and all points,

$$
\min_{\{R_j, \mathbf{t}_j\},\,\{\mathbf{X}_i\}} \sum_{(i, j)\ \text{observed}}
\big\lVert \pi(K_j, R_j, \mathbf{t}_j, \mathbf{X}_i) - \mathbf{x}_{ij} \big\rVert^2,
$$

with $\pi$ the projection. It is a nonlinear least-squares problem, solved by Levenberg–Marquardt. The name refers to
the bundles of rays from each camera, adjusted until they meet their points. Its Jacobian is very sparse (each residual
depends on one camera and one point), which solvers such as Ceres and the one inside COLMAP exploit through the **Schur
complement**. Some freedom is left over, the **gauge**: the whole scene can be moved, rotated and scaled without changing
any image, so one camera and the scale are fixed by hand.

```python run
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

rng = np.random.default_rng(5)
K = np.array([[800.0, 0, 320], [0, 800.0, 240], [0, 0, 1]])

def proj(R, t, X):
    x = (X @ R.T + t) @ K.T
    return x[:, :2] / x[:, 2:]

X_true = rng.uniform([-1, -1, 4], [1, 1, 6], (40, 3))
R_true = Rotation.from_rotvec([0, -0.2, 0.02]).as_matrix()
t_true = np.array([-0.98, 0.05, 0.2]); t_true /= np.linalg.norm(t_true)   # baseline length 1 fixes the scale
x1 = proj(np.eye(3), np.zeros(3), X_true) + rng.normal(0, 0.5, (40, 2))
x2 = proj(R_true, t_true, X_true) + rng.normal(0, 0.5, (40, 2))

def residuals(p):
    R = Rotation.from_rotvec(p[:3]).as_matrix()
    t, X = p[3:6], p[6:].reshape(-1, 3)
    r1 = proj(np.eye(3), np.zeros(3), X) - x1          # camera 1 is fixed: part of the gauge
    r2 = proj(R, t, X) - x2
    return np.concatenate([r1.ravel(), r2.ravel(), [100 * (np.linalg.norm(t) - 1)]])   # scale gauge

# A rough start: pose off by a few degrees, points off by about 10 cm
p0 = np.concatenate([[0.03, -0.16, 0.0], t_true + [0.05, -0.05, 0.1],
                     (X_true + rng.normal(0, 0.1, X_true.shape)).ravel()])
rms = lambda p: np.sqrt(np.mean(residuals(p)[:-1] ** 2) * 2)
fit = least_squares(residuals, p0)
print(f"RMS reprojection error: start {rms(p0):6.2f} px -> after bundle adjustment {rms(fit.x):.3f} px")
print("rotation vector found:", np.round(fit.x[:3], 4), " true:", [0, -0.2, 0.02])
print("parameters:", len(p0), "| residuals:", len(residuals(p0)))
```

The reprojection error falls to the noise level, in fact a little below it: we fit 126 parameters to 160 numbers, so
the fit absorbs part of the noise (the expected RMS is about $0.71\sqrt{34/160} \approx 0.33$ px). The camera rotation
comes back to within about 0.01 radian, half a degree, from only two views; every extra view tightens it. A real SfM problem has thousands of cameras and millions of points, but the same
residual function.

## Rectified stereo and depth from disparity

The special case of two identical cameras side by side, with parallel optical axes separated by a baseline $B$ along
$x$, is the **rectified** stereo pair. Its epipolar lines are the image rows, so matching becomes a 1D search along each
row. A point at depth $Z$ appears at column $u_L$ in the left image and $u_R = u_L - d$ in the right; by similar
triangles the **disparity** is

$$
d = u_L - u_R = \frac{fB}{Z}, \qquad Z = \frac{fB}{d}.
$$

Near objects have large disparity, the horizon has zero. Depth uncertainty grows quadratically with depth: a disparity
error $\delta d$ gives $\delta Z \approx Z^2\,\delta d / (fB)$, which is why stereo rigs for distant scenes need wide
baselines. General camera pairs are **rectified** first by applying a homography to each image that makes the epipolar
lines horizontal.

**Block matching** compares a small window around each left pixel with windows along the same row of the right image,
for every candidate disparity, using the **sum of absolute differences** (SAD) or normalised cross-correlation, and keeps
the best. It fails in textureless regions (nothing to match: the aperture problem again) and at **occlusions** (points
seen by one camera only). Better methods add a smoothness prior along rows or over the whole image (semi-global matching,
graph cuts) or learn the matching cost with a network.

```python run
import numpy as np
from scipy import ndimage as ndi
import matplotlib.pyplot as plt

rng = np.random.default_rng(0)
Hh, Ww = 80, 120
true_d = np.full((Hh, Ww), 4)
true_d[25:55, 40:80] = 10                          # a box closer to the cameras
left = rng.uniform(0, 1, (Hh, Ww))                 # a random-dot texture
right = rng.uniform(0, 1, (Hh, Ww))                # unmatched pixels (occlusions) get fresh dots
for d in (4, 10):                                  # paint far first, so near surfaces win
    ys, xs = np.nonzero(true_d == d)
    ok = xs - d >= 0
    right[ys[ok], xs[ok] - d] = left[ys[ok], xs[ok]]
right += rng.normal(0, 0.02, right.shape)

max_d = 16
cost = np.empty((max_d, Hh, Ww))
for d in range(max_d):
    shifted = np.roll(right, d, axis=1)            # shifted[:, x] = right[:, x - d]
    cost[d] = ndi.uniform_filter(np.abs(left - shifted), size=7)   # SAD over a 7 x 7 window
disp = cost.argmin(axis=0)

valid = np.zeros_like(true_d, bool); valid[4:-4, 20:-4] = True
print("pixels with exactly the right disparity:", f"{(disp == true_d)[valid].mean():.1%}")
f, B = 700.0, 0.10                                 # focal length (px) and baseline (m)
print("depth of the box:       ", f * B / np.median(disp[30:50, 50:70]), "m")
print("depth of the background:", f * B / np.median(disp[5:20, 30:100]), "m")
plt.imshow(disp, cmap="viridis"); plt.colorbar(label="disparity (px)"); plt.title("Block-matching disparity")
plt.show()
```

About 98 percent of pixels get the exact disparity; the errors sit at the box's left edge, where the background is
occluded in one view, and near the image border. The box is at $700 \times 0.1 / 10 = 7$ m and the background at 17.5 m.

:::warning Common mistakes
1. **Using a homography for a translating camera.** Stitching photos taken while walking gives ghosting on near objects:
   parallax cannot be undone by one warp.
2. **Forgetting to normalise.** The unnormalised eight-point algorithm is notoriously unstable; Hartley's normalisation
   costs three lines.
3. **Skipping the rank-2 step.** A fundamental matrix of rank 3 has no epipole, and its epipolar lines do not meet.
4. **Confusing $E$ and $F$.** $E$ relates normalised coordinates $K^{-1}\tilde{\mathbf{x}}$; $F$ relates pixels. Mixing
   them gives pose estimates that are wrong by the calibration.
5. **Expecting metric scale from images alone.** Two-view reconstruction is up to an unknown scale; so is monocular SfM.
6. **Trusting the RANSAC model without refitting.** The best minimal sample is noisy; refit on all inliers, and then
   refine nonlinearly.
7. **Triangulating with a tiny baseline.** Nearly parallel rays give huge depth errors; check the triangulation angle
   and drop points below a degree or two.
:::

:::quiz Quick check
- q: 'Half of your matches are outliers. How many RANSAC iterations does a homography ($s = 4$) need for a 99% chance of one all-inlier sample?'
  options: ['72', '8', '16', '293']
  answer: A
  solution: |
    1. The chance that a sample of 4 is all inliers is $0.5^4 = 0.0625$.
    2. $N = \log(1 - 0.99) / \log(1 - 0.0625) = -4.605 / -0.0645 \approx 71.4$, rounded up to **72**: A.
    3. B and C ignore the probability. D is what a 6-point minimal sample would need at this outlier rate ($\log 0.01 / \log(1 - 0.5^6) \approx 292.4$): $N$ grows fast with $s$.
- q: 'In which situations are two photos related exactly by a homography? Select all that apply.'
  type: multi
  options: ['The scene is a flat poster', 'The camera turns about its optical centre without moving', 'The camera moves sideways past a nearby statue', 'Two different cameras with different focal lengths take photos from exactly the same spot']
  answer: [A, B, D]
  solution: |
    1. A plane induces $H = K_2(R + \mathbf{t}\mathbf{n}^\top/d)K_1^{-1}$: A is right.
    2. A pure rotation gives $H = K R K^{-1}$ for any scene: B is right.
    3. D is a pure rotation (possibly the identity) with different intrinsics, $H = K_2 R K_1^{-1}$: also right.
    4. In C the camera translates in front of a 3D object, so near and far parts shift differently (parallax); no single homography fits: C is wrong.
- q: 'A rectified stereo rig has $f = 700$ px and baseline $B = 0.1$ m. A point has disparity 14 px. How far away is it?'
  options: ['5 m', '0.2 m', '98 m', '2 m']
  answer: A
  solution: |
    1. $Z = fB/d = 700 \times 0.1 / 14 = 70 / 14 = 5$ m: **A**.
    2. B inverts the formula ($d B / ...$); C multiplies $f$ and $d$ and ignores the division; D has no basis.
- q: 'How many degrees of freedom does a fundamental matrix have?'
  options: ['7', '8', '9', '5']
  answer: A
  solution: |
    1. A $3 \times 3$ matrix has 9 entries; overall scale is arbitrary, leaving 8.
    2. The rank-2 condition $\det F = 0$ removes one more: **7**, A.
    3. 8 is a homography; 5 is the essential matrix (calibrated case: 3 rotation plus 2 for the translation direction).
- q: 'Where do all the epipolar lines of image 2 meet?'
  options: ['At the epipole: the image of camera 1''s centre in image 2', 'At the principal point of image 2', 'At the vanishing point of the optical axis', 'They are always parallel']
  answer: A
  solution: |
    1. Every epipolar plane contains both camera centres, so every epipolar line in image 2 contains the image of camera 1's centre: the epipole, A.
    2. B holds only by coincidence; D happens only in the special case where the epipole is at infinity, such as a rectified pair (where the lines are parallel rows), so it is not always true; C has no general connection.
:::

## Exercises

:::exercise [easy] How many RANSAC iterations?
Write `ransac_iterations(p, w, s)` returning the number of iterations needed to draw at least one all-inlier minimal
sample of size `s` with probability `p` when the inlier ratio is `w`. Return 1 if `w == 1` and raise `ValueError` if
`w == 0`.

```python starter
import math

def ransac_iterations(p, w, s):
    pass
```

```python tests
assert ransac_iterations(0.99, 0.5, 4) == 72
assert ransac_iterations(0.99, 0.5, 8) == 1177
assert ransac_iterations(0.99, 0.9, 2) == 3
assert ransac_iterations(0.99, 1.0, 4) == 1
try:
    ransac_iterations(0.99, 0.0, 4)
    assert False, "w = 0 should raise ValueError"
except ValueError:
    pass
```

:::solution
```python
import math

def ransac_iterations(p, w, s):
    if w <= 0:
        raise ValueError("no inliers: RANSAC cannot succeed")
    if w >= 1:
        return 1
    return math.ceil(math.log(1 - p) / math.log(1 - w ** s))
```
Each sample succeeds independently with probability $w^s$, so all $N$ fail with probability $(1 - w^s)^N$; setting this
to $1 - p$ and solving gives the formula. Compare $s = 4$ (72 iterations) and $s = 8$ (1,177) at 50% inliers: minimal
samples matter.
:::
:::

:::exercise [easy] Depth from disparity
A rectified stereo pair has focal length `f` (pixels) and baseline `B` (metres). Write `depth(d, f, B)` (works on NumPy
arrays; return `np.inf` where `d == 0`) and `depth_error(Z, f, B, dd)`, the first-order depth uncertainty for a disparity
error `dd`.

```python starter
import numpy as np

def depth(d, f, B):
    pass

def depth_error(Z, f, B, dd):
    pass
```

```python tests
import numpy as np
assert np.isclose(depth(14, 700, 0.1), 5.0)
out = depth(np.array([0.0, 7.0, 70.0]), 700, 0.1)
assert np.isinf(out[0]) and np.allclose(out[1:], [10.0, 1.0])
assert np.isclose(depth_error(5.0, 700, 0.1, 0.25), 0.0892857, atol=1e-6)
assert np.isclose(depth_error(10.0, 700, 0.1, 0.25) / depth_error(5.0, 700, 0.1, 0.25), 4.0), "quadratic in Z"
```

:::solution
```python
import numpy as np

def depth(d, f, B):
    d = np.asarray(d, float)
    with np.errstate(divide="ignore"):
        return np.where(d == 0, np.inf, f * B / d)

def depth_error(Z, f, B, dd):
    return Z ** 2 * dd / (f * B)
```
Differentiating $Z = fB/d$ gives $|dZ/dd| = fB/d^2 = Z^2/(fB)$. At 5 m a quarter-pixel error costs 9 cm; at 10 m it costs
36 cm. Doubling the baseline halves the error, at the price of more occlusion and harder matching.
:::
:::

:::exercise [medium] The essential matrix and epipolar lines
Write `skew(t)`, `essential(R, t)` and `epipolar_line(F, x)`. The last takes a pixel `x = (u, v)` in image 1 and returns
the line `(a, b, c)` in image 2, scaled so that $a^2 + b^2 = 1$ (then $|au + bv + c|$ is a distance in pixels).

```python starter
import numpy as np

def skew(t):
    pass

def essential(R, t):
    pass

def epipolar_line(F, x):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
t = rng.normal(size=3); v = rng.normal(size=3)
assert np.allclose(skew(t) @ v, np.cross(t, v))
a = 0.3
R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
t = np.array([-1.0, 0.1, 0.2])
E = essential(R, t)
X1 = rng.uniform([-1, -1, 4], [1, 1, 6], (10, 3))
X2 = X1 @ R.T + t
n1, n2 = X1 / X1[:, 2:], X2 / X2[:, 2:]
assert np.abs(np.einsum("ij,jk,ik->i", n2, E, n1)).max() < 1e-12, "epipolar constraint"
s = np.linalg.svd(E, compute_uv=False)
assert np.isclose(s[0], s[1]) and abs(s[2]) < 1e-12, "singular values (s, s, 0)"
K = np.array([[700.0, 0, 320], [0, 700.0, 240], [0, 0, 1]])
F = np.linalg.inv(K).T @ E @ np.linalg.inv(K)
x1 = (n1 @ K.T)[:, :2]; x2 = (n2 @ K.T)[:, :2]
for p, q in zip(x1, x2):
    l = epipolar_line(F, p)
    assert np.isclose(l[0] ** 2 + l[1] ** 2, 1.0)
    assert abs(l[0] * q[0] + l[1] * q[1] + l[2]) < 1e-8, "the match lies on the line"
```

:::solution
```python
import numpy as np

def skew(t):
    return np.array([[0, -t[2], t[1]], [t[2], 0, -t[0]], [-t[1], t[0], 0]], float)

def essential(R, t):
    return skew(t) @ R

def epipolar_line(F, x):
    l = F @ np.array([x[0], x[1], 1.0])
    return l / np.hypot(l[0], l[1])
```
`skew(t) @ v` reproduces $\mathbf{t} \times \mathbf{v}$ component by component. $E$ has two equal singular values because
$[\mathbf{t}]_\times$ does (it rotates the plane perpendicular to $\mathbf{t}$ by $90^\circ$ and scales by
$\lVert\mathbf{t}\rVert$, and kills $\mathbf{t}$), and multiplying by a rotation does not change singular values.
Normalising the line by $\sqrt{a^2 + b^2}$ makes $au + bv + c$ the signed distance, which RANSAC for $F$ uses as its
error.
:::
:::

:::exercise [medium] Linear triangulation
Write `triangulate(P1, P2, x1, x2)` that returns the 3D point (a length-3 array) seen at pixel `x1` by camera `P1` and at
`x2` by `P2`.

```python starter
import numpy as np

def triangulate(P1, P2, x1, x2):
    pass
```

```python tests
import numpy as np
K = np.array([[800.0, 0, 320], [0, 800.0, 240], [0, 0, 1]])
P1 = K @ np.hstack([np.eye(3), np.zeros((3, 1))])
a = -0.2
R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
P2 = K @ np.hstack([R, np.array([[-1.0], [0], [0.1]])])
rng = np.random.default_rng(1)
for X in rng.uniform([-1, -1, 3], [1, 1, 8], (5, 3)):
    Xh = np.append(X, 1)
    p, q = P1 @ Xh, P2 @ Xh
    Y = triangulate(P1, P2, p[:2] / p[2], q[:2] / q[2])
    assert np.allclose(Y, X, atol=1e-8), f"expected {X}, got {Y}"
Y = triangulate(3 * P1, -2 * P2, (P1 @ Xh)[:2] / (P1 @ Xh)[2], (P2 @ Xh)[:2] / (P2 @ Xh)[2])
assert np.allclose(Y, X, atol=1e-8), "the scale of P must not matter"
```

:::solution
```python
import numpy as np

def triangulate(P1, P2, x1, x2):
    A = np.array([x1[0] * P1[2] - P1[0],
                  x1[1] * P1[2] - P1[1],
                  x2[0] * P2[2] - P2[0],
                  x2[1] * P2[2] - P2[1]])
    Xh = np.linalg.svd(A)[2][-1]
    return Xh[:3] / Xh[3]
```
Each row says that the projected point, divided by its depth, equals the measured coordinate: $u\,(\mathbf{p}^3 \cdot
\tilde{\mathbf{X}}) = \mathbf{p}^1 \cdot \tilde{\mathbf{X}}$. Four equations, four homogeneous unknowns, solved up to scale
by the smallest singular vector; scaling either $P$ just scales two rows and does not change the null vector. With
noise this minimises an algebraic error; the optimal method minimises the reprojection error, as bundle adjustment does.
:::
:::

:::exercise [hard] A normalised homography DLT
Write `homography(src, dst)` returning the $3 \times 3$ homography (with `H[2, 2] == 1`) that maps N ≥ 4 points `src`
(N x 2) to `dst` (N x 2), using Hartley normalisation.

```python starter
import numpy as np

def homography(src, dst):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
H0 = np.array([[1.1, 0.2, 30.0], [-0.1, 0.9, -20.0], [3e-4, 2e-4, 1.0]])
def apply(H, p):
    q = np.hstack([p, np.ones((len(p), 1))]) @ H.T
    return q[:, :2] / q[:, 2:]
src = rng.uniform(0, 800, (4, 2))
H = homography(src, apply(H0, src))
assert np.allclose(H, H0, atol=1e-6), "four exact points determine H"
src = rng.uniform(0, 800, (50, 2))
dst = apply(H0, src) + rng.normal(0, 0.5, (50, 2))
H = homography(src, dst)
test = rng.uniform(0, 800, (100, 2))
assert np.abs(apply(H, test) - apply(H0, test)).max() < 1.0
square = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]])
quad = np.array([[10, 10], [200, 30], [180, 220], [20, 190.0]])
assert np.allclose(apply(homography(square, quad), square), quad)
```

:::hint
Normalise each set with a similarity $T$ (centroid to the origin, mean distance $\sqrt{2}$), build two rows per point as
in the lesson, take `np.linalg.svd(A)[2][-1]`, then $H = T_2^{-1} H_n T_1$ and divide by `H[2, 2]`.
:::

:::solution
```python
import numpy as np

def _norm(pts):
    c = pts.mean(axis=0)
    s = np.sqrt(2) / np.linalg.norm(pts - c, axis=1).mean()
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1.0]])

def homography(src, dst):
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    T1, T2 = _norm(src), _norm(dst)
    a = np.hstack([src, np.ones((len(src), 1))]) @ T1.T
    b = np.hstack([dst, np.ones((len(dst), 1))]) @ T2.T
    A = []
    for (x, y, _), (u, v, _) in zip(a, b):
        A.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        A.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    Hn = np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)
    H = np.linalg.inv(T2) @ Hn @ T1
    return H / H[2, 2]
```
The two rows come from the first two components of $\tilde{\mathbf{x}}_2 \times H\tilde{\mathbf{x}}_1 = \mathbf{0}$ (the
third is a combination of them). If $H_n$ maps normalised source points to normalised destination points, then
$T_2^{-1}H_nT_1$ maps the originals. The square-to-quadrilateral test is the classic use: rectifying a photographed
document or sports field.
:::
:::

:::exercise [hard] The normalised eight-point algorithm
Write `fundamental(x1, x2)` that estimates $F$ from N ≥ 8 matches (pixels, N x 2 each) with Hartley normalisation and
rank-2 enforcement, so that $\tilde{\mathbf{x}}_2^\top F\tilde{\mathbf{x}}_1 \approx 0$. Scale $F$ to unit Frobenius norm.

```python starter
import numpy as np

def fundamental(x1, x2):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
K = np.array([[750.0, 0, 330], [0, 760.0, 250], [0, 0, 1]])
a = 0.25
R = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
t = np.array([1.0, 0.05, 0.1])
X = rng.uniform([-1, -1, 4], [1, 1, 7], (40, 3))
def pix(Xc):
    x = Xc @ K.T
    return x[:, :2] / x[:, 2:]
x1, x2 = pix(X), pix(X @ R.T + t)
tx = np.array([[0, -t[2], t[1]], [t[2], 0, -t[0]], [-t[1], t[0], 0]])
F0 = np.linalg.inv(K).T @ tx @ R @ np.linalg.inv(K); F0 /= np.linalg.norm(F0)
F = fundamental(x1, x2)
assert np.isclose(np.linalg.norm(F), 1.0)
assert np.linalg.svd(F, compute_uv=False)[2] < 1e-10, "F must have rank 2"
assert min(np.abs(F - F0).max(), np.abs(F + F0).max()) < 1e-6, "noise-free data recovers F up to sign"
h1 = np.hstack([x1, np.ones((40, 1))]); h2 = np.hstack([x2, np.ones((40, 1))])
Fn = fundamental(x1 + rng.normal(0, 0.5, x1.shape), x2 + rng.normal(0, 0.5, x2.shape))
L = h1 @ Fn.T
dist = np.abs((h2 * L).sum(1)) / np.hypot(L[:, 0], L[:, 1])
assert np.median(dist) < 1.0, "true matches should lie within a pixel of their epipolar lines"
```

:::hint
For each match the row is `np.kron(x2h, x1h)` with homogeneous, *normalised* points (`x2` first, so that
the row-major flattening of $F$ lines up). After the SVD, zero the smallest singular value of $F_n$, then denormalise with
$F = T_2^\top F_n T_1$ (the transpose, because $F$ acts on both sides).
:::

:::solution
```python
import numpy as np

def _norm(pts):
    c = pts.mean(axis=0)
    s = np.sqrt(2) / np.linalg.norm(pts - c, axis=1).mean()
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1.0]])

def fundamental(x1, x2):
    x1, x2 = np.asarray(x1, float), np.asarray(x2, float)
    T1, T2 = _norm(x1), _norm(x2)
    a = np.hstack([x1, np.ones((len(x1), 1))]) @ T1.T
    b = np.hstack([x2, np.ones((len(x2), 1))]) @ T2.T
    A = np.array([np.kron(q, p) for p, q in zip(a, b)])
    Fn = np.linalg.svd(A)[2][-1].reshape(3, 3)
    U, S, Vt = np.linalg.svd(Fn)
    Fn = U @ np.diag([S[0], S[1], 0.0]) @ Vt
    F = T2.T @ Fn @ T1
    return F / np.linalg.norm(F)
```
Why $T_2^\top F_n T_1$: in normalised coordinates $\hat{\mathbf{x}}_i = T_i\tilde{\mathbf{x}}_i$, the constraint is
$\hat{\mathbf{x}}_2^\top F_n\hat{\mathbf{x}}_1 = \tilde{\mathbf{x}}_2^\top(T_2^\top F_n T_1)\tilde{\mathbf{x}}_1 = 0$.
Rank enforcement must happen in the normalised frame, where the Frobenius norm is meaningful; denormalising by full-rank
$T$ matrices keeps rank 2. Noise-free data gives the true $F$ only up to sign, since $-F$ satisfies the same equations.
:::
:::

:::summary
- A **homography** ($3 \times 3$, 8 degrees of freedom) relates two views exactly for a planar scene or a purely rotating camera; estimate it with the **normalised DLT**.
- **RANSAC** fits minimal samples, counts inliers and refits; it needs $N = \log(1-p)/\log(1-w^s)$ iterations, so small minimal samples matter.
- For general motion, matches satisfy the **epipolar constraint** $\tilde{\mathbf{x}}_2^\top F\tilde{\mathbf{x}}_1 = 0$, with $F = K_2^{-\top}[\mathbf{t}]_\times R\,K_1^{-1}$; the **essential matrix** $E = [\mathbf{t}]_\times R$ is its calibrated form.
- The **eight-point algorithm** (normalised, rank 2 enforced) estimates $F$; decomposing $E$ gives four poses, and **cheirality** picks one.
- **Triangulation** intersects rays; **bundle adjustment** minimises total reprojection error over cameras and points, up to a gauge (position, orientation and scale of the whole scene).
- **Rectified stereo** turns matching into a search along rows; depth is $Z = fB/d$, with error growing like $Z^2$.
:::
