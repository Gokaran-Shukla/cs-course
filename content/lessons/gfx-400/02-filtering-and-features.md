---
title: "Filtering and features"
minutes: 120
objectives:
  - "Smooth and differentiate images with Gaussian filters, using separability and scale space"
  - "Detect edges with the Canny pipeline and corners with the Harris structure tensor"
  - "Select the scale of a blob with the scale-normalised Laplacian of Gaussian"
  - "Describe and match keypoints robustly with normalised descriptors and the ratio test"
  - "Estimate optical flow with Lucas–Kanade and explain the aperture problem"
---

You take two photos of a bookshelf, one step to the left between them, and want your phone to stitch them into one
picture. The first thing it must answer is: which pixel in the second photo shows the same point as this pixel in the
first? Comparing every pixel with every other pixel is hopeless: millions squared comparisons, and most pixels (a patch
of white wall, the middle of a book spine) look like thousands of others. The answer, which powered panorama stitching,
3D reconstruction and robot navigation for twenty years and still underlies them, is to find a few hundred
**distinctive** points in each image, describe each by its neighbourhood, and match the descriptions. This lesson builds
that machinery from filters up, and ends with its close relative, measuring motion between video frames.

## Linear filters and scale space

A **linear filter** replaces each pixel by a weighted sum of its neighbours. With a kernel $h$ this is the
**convolution** $(h * I)(x, y) = \sum_{u,v} h(u, v)\,I(x - u, y - v)$; as in ai-300, libraries often compute the
unflipped **correlation** instead, which is the same for symmetric kernels. The workhorse is the **Gaussian**

$$
G_\sigma(x, y) = \frac{1}{2\pi\sigma^2}\,e^{-(x^2 + y^2)/(2\sigma^2)}.
$$

Three properties make it special:

* **Separable.** $G_\sigma(x, y) = g_\sigma(x)\,g_\sigma(y)$, so a 2D blur is a 1D blur along rows followed by one along
  columns. A $k \times k$ kernel costs $k^2$ multiplications per pixel directly but only $2k$ separably.
* **Smoothing without new structure.** As $\sigma$ grows, Gaussian blurring removes detail without inventing it: in one
  dimension it never creates new extrema or zero crossings, a property that singles it out among smoothing kernels
  (in two dimensions the guarantee is weaker, but spurious new structure is rare). The family of blurred images $L(x, y, \sigma) = G_\sigma * I$ is
  the **scale space** of the image: fine detail at small $\sigma$, coarse structure at large $\sigma$.
* **Cascades.** Blurring with $\sigma_1$ then $\sigma_2$ equals one blur with $\sqrt{\sigma_1^2 + \sigma_2^2}$, so a
  scale space can be built incrementally.

Smoothing trades detail for noise reduction. For independent pixel noise of standard deviation $s$, a 2D Gaussian of
width $\sigma$ leaves noise of standard deviation $s / (2\sqrt{\pi}\,\sigma)$, because the output variance is $s^2$
times the sum of the squared kernel weights.

```python run
import numpy as np
from scipy import ndimage as ndi

def gauss1d(sigma):
    r = int(np.ceil(3 * sigma))                 # +-3 sigma holds 99.7% of the weight
    x = np.arange(-r, r + 1)
    g = np.exp(-x ** 2 / (2 * sigma ** 2))
    return g / g.sum()

rng = np.random.default_rng(0)
noise = rng.normal(0, 1.0, (256, 256))
g = gauss1d(2.0)
full = ndi.convolve(noise, np.outer(g, g), mode="wrap")                      # 13 x 13 kernel
sep = ndi.convolve1d(ndi.convolve1d(noise, g, axis=0, mode="wrap"), g, axis=1, mode="wrap")
print("kernel length:", len(g), "| multiplications per pixel:", len(g) ** 2, "vs", 2 * len(g))
print("max difference full vs separable:", np.abs(full - sep).max())
for s in (1.0, 2.0, 4.0):
    out = ndi.gaussian_filter(noise, s, mode="wrap")
    print(f"sigma={s}: noise std {out.std():.4f}, predicted {1 / (2 * np.sqrt(np.pi) * s):.4f}")
```

## Gradients and edges

An **edge** is a place where brightness changes sharply. The **image gradient** $\nabla I = (I_x, I_y)$ points in the
direction of fastest increase; its **magnitude** $\lVert\nabla I\rVert$ is large at edges, and its **orientation**
$\operatorname{atan2}(I_y, I_x)$ is perpendicular to the edge. Differentiating amplifies noise (a difference of two noisy
pixels is noisier than either), so we always smooth first. Since differentiation and convolution commute,
$\partial_x(G_\sigma * I) = (\partial_x G_\sigma) * I$: one filter with the **derivative of Gaussian** does both. The
classic **Sobel** kernel is a cheap $3 \times 3$ approximation: a central difference across, a $[1, 2, 1]$ smoothing
along.

Thresholding $\lVert\nabla I\rVert$ gives thick, broken edges. John Canny's 1986 detector, still the standard, adds two
steps:

1. **Non-maximum suppression**: keep a pixel only if its gradient magnitude is at least that of its two neighbours along
   the gradient direction. Edges become one pixel thick.
2. **Hysteresis thresholding**: keep pixels above a high threshold, plus pixels above a low threshold that are connected
   to them. Strong edges pull their weaker continuations along, while isolated noise above the low threshold is dropped.

:::example Canny edges on a noisy image
**Problem.** A noisy image holds a bright rectangle and a grey disc. Find clean, thin edges and compare with a plain
threshold on the gradient magnitude.

**Plan.** Smooth and differentiate with a derivative of Gaussian, quantise the gradient direction to four directions for
non-maximum suppression, then apply hysteresis using connected components.

**Solution.**

```python run
import numpy as np
from scipy import ndimage as ndi
import matplotlib.pyplot as plt

n = 96
rng = np.random.default_rng(0)
img = np.full((n, n), 0.2)
img[15:45, 10:55] = 0.8
yy, xx = np.mgrid[:n, :n]
img[(yy - 68) ** 2 + (xx - 66) ** 2 < 16 ** 2] = 0.55
img += rng.normal(0, 0.05, img.shape)

def canny(img, sigma=1.5, low=0.03, high=0.07):
    gx = ndi.gaussian_filter(img, sigma, order=(0, 1))    # derivative along columns (x)
    gy = ndi.gaussian_filter(img, sigma, order=(1, 0))    # derivative along rows (y)
    mag = np.hypot(gx, gy)
    ang = np.degrees(np.arctan2(gy, gx)) % 180
    q = np.round(ang / 45).astype(int) % 4                # 0, 45, 90 or 135 degrees
    steps = [(0, 1), (1, 1), (1, 0), (1, -1)]             # (row, col) step along each direction
    keep = np.zeros(mag.shape, bool)
    for k, (dr, dc) in enumerate(steps):
        ahead = np.roll(mag, (-dr, -dc), axis=(0, 1))
        behind = np.roll(mag, (dr, dc), axis=(0, 1))
        keep |= (q == k) & (mag >= ahead) & (mag >= behind)
    thin = np.where(keep, mag, 0)
    labels, _ = ndi.label(thin > low, structure=np.ones((3, 3)))
    strong_labels = np.unique(labels[thin > high])
    return np.isin(labels, strong_labels[strong_labels > 0]), mag

edges, mag = canny(img)
plain = mag > 0.03
print("edge pixels, plain threshold:", plain.sum())
print("edge pixels, Canny:          ", edges.sum())
print("expected perimeter: about", 2 * (30 + 45) + round(2 * np.pi * 16))
fig, ax = plt.subplots(1, 3, figsize=(9, 3))
for a, im, t in zip(ax, (img, plain, edges), ("image", "|grad| > 0.03", "Canny")):
    a.imshow(im, cmap="gray"); a.set_title(t); a.axis("off")
plt.show()
```

1. The derivative of Gaussian with $\sigma = 1.5$ reduces the pixel noise of 0.05 to about 0.004 in the gradient, while
   a step of height 0.35 (disc against background) still gives a gradient peak of about $0.35 / (\sigma\sqrt{2\pi})
   \approx 0.09$.
2. Non-maximum suppression thins each edge to one pixel.
3. Hysteresis keeps whole connected contours that contain at least one strong pixel.

**Check.** The plain threshold marks several times more pixels than the true perimeter (thick bands); Canny marks close
to the perimeter of the two shapes. The thresholds were chosen from the predicted noise and edge strengths, not by trial
and error, which is how you should set them too.
:::

## Corners: the structure tensor

Edges are not good enough for matching: a point on a straight edge can slide along the edge without changing its
neighbourhood. We want points whose neighbourhood changes in *every* direction when shifted. Measure the change caused
by shifting a window by $\boldsymbol{\delta}$:

$$
E(\boldsymbol{\delta}) = \sum_{\mathbf{x}} w(\mathbf{x})\,\big[I(\mathbf{x} + \boldsymbol{\delta}) - I(\mathbf{x})\big]^2
\approx \sum_{\mathbf{x}} w(\mathbf{x})\,(\nabla I^\top\boldsymbol{\delta})^2
= \boldsymbol{\delta}^\top M \boldsymbol{\delta},
$$

using a first-order Taylor expansion, where $w$ is a Gaussian window of width $\sigma_i$ (the **integration scale**) and

$$
M = \sum_{\mathbf{x}} w(\mathbf{x}) \begin{pmatrix} I_x^2 & I_x I_y \\ I_x I_y & I_y^2 \end{pmatrix}
$$

is the **structure tensor** (or second-moment matrix). It is symmetric and positive semi-definite, so its eigenvalues
$\lambda_1 \ge \lambda_2 \ge 0$ say everything:

| $\lambda_1$ | $\lambda_2$ | Region | Why |
|---|---|---|---|
| small | small | flat | no shift changes the patch |
| large | small | edge | shifts along the edge (eigenvector of $\lambda_2$) change nothing |
| large | large | **corner** | every shift changes the patch |

Chris Harris and Mike Stephens (1988) avoided the eigenvalues with the **Harris response**
$R = \det M - k\,(\operatorname{tr} M)^2 = \lambda_1\lambda_2 - k(\lambda_1 + \lambda_2)^2$ with $k \approx 0.04$ to
$0.06$: positive at corners, negative at edges, near zero on flat regions. Jianbo Shi and Carlo Tomasi's variant uses
$\lambda_2$ directly ("good features to track"). **Keypoints** are local maxima of $R$ above a threshold, found by
**non-maximum suppression** in a small neighbourhood.

```python run
import numpy as np
from scipy import ndimage as ndi

n = 96
img = np.full((n, n), 0.2)
img[15:45, 10:55] = 0.8                                     # rectangle: 4 corners
yy, xx = np.mgrid[:n, :n]
img[(yy - 70) ** 2 + (xx - 70) ** 2 < 14 ** 2] = 0.6        # disc: no corners
img[(yy >= 55) & (yy <= 85) & (xx >= 10) & (xx - 10 <= yy - 55)] = 0.9   # right triangle: 3 corners
img += np.random.default_rng(0).normal(0, 0.02, img.shape)

def harris(img, sigma_d=1.0, sigma_i=2.0, k=0.05):
    Ix = ndi.gaussian_filter(img, sigma_d, order=(0, 1))
    Iy = ndi.gaussian_filter(img, sigma_d, order=(1, 0))
    Sxx = ndi.gaussian_filter(Ix * Ix, sigma_i)
    Syy = ndi.gaussian_filter(Iy * Iy, sigma_i)
    Sxy = ndi.gaussian_filter(Ix * Iy, sigma_i)
    return Sxx * Syy - Sxy ** 2 - k * (Sxx + Syy) ** 2

R = harris(img)
peaks = (R == ndi.maximum_filter(R, size=9)) & (R > 0.05 * R.max())
for r, c in np.argwhere(peaks):
    print(f"corner at row {r:2d}, col {c:2d}   R / max = {R[r, c] / R.max():.2f}")
print("response on the rectangle's top edge:", f"{R[15, 30]:.2e}", "(negative)")
print("response in the middle of the disc:  ", f"{R[70, 70]:.2e}", "(about zero)")
```

Exactly seven corners: four on the rectangle and three on the triangle, each found within a pixel or two of the true
corner, and none on the smooth disc. The response is negative on straight edges, as the table predicts.

## Scale: blobs and the Laplacian of Gaussian

The Harris detector is invariant to rotation (eigenvalues do not change when the image rotates) and to adding a constant
to the brightness, but not to **scale**: a corner seen close up looks like a gently curved edge at a fixed window size.
The fix is to search over scale as well as position, and pick for each feature its **characteristic scale**.

The tool is the **Laplacian of Gaussian** $\nabla^2 G_\sigma = \partial_{xx}G_\sigma + \partial_{yy}G_\sigma$, a
"Mexican hat" that responds strongly to a **blob** (a roughly round region brighter or darker than its surroundings) of
matching size. Derivative responses shrink as $\sigma$ grows, so Tony Lindeberg's **scale-normalised** Laplacian
$\sigma^2\nabla^2 G_\sigma$ is used to compare scales fairly. For a bright disc of radius $r$, the response at its centre
is extreme at

$$
\sigma^\ast = r / \sqrt{2},
$$

so the scale of the strongest response measures the size of the blob. David Lowe's **SIFT** detector approximates the
normalised Laplacian by a **difference of Gaussians**, $G_{k\sigma} * I - G_\sigma * I \approx (k - 1)\sigma^2\nabla^2
G_\sigma * I$, which is cheap because the blurred images are needed anyway, and finds extrema in $(x, y, \sigma)$ at
once.

```python run
import numpy as np
from scipy import ndimage as ndi

n = 96
yy, xx = np.mgrid[:n, :n]
sigmas = np.linspace(1, 20, 96)
for radius in (4, 8, 16):
    disc = ((yy - 48) ** 2 + (xx - 48) ** 2 < radius ** 2).astype(float)
    response = [-s ** 2 * ndi.gaussian_laplace(disc, s)[48, 48] for s in sigmas]
    best = sigmas[int(np.argmax(response))]
    print(f"disc radius {radius:2d}: best sigma {best:5.2f}   r/sqrt(2) = {radius / np.sqrt(2):5.2f}")
```

The best scale doubles when the radius doubles: the detector reports the same feature whether the object is near or far.

## Descriptors and matching

A detector says *where*; a **descriptor** says *what it looks like*, as a vector that should be nearly the same for the
same scene point in two images and different for different points. The simplest descriptor is the patch itself, made
**zero-mean and unit-norm** so that it ignores brightness offsets and contrast changes (equivalently, matching by
**normalised cross-correlation**). It fails under rotation, scale change and viewpoint change.

**SIFT** (Lowe, 2004) is the classic robust design. Around each keypoint, at its characteristic scale:

1. Compute a histogram of gradient orientations and rotate the patch so that the dominant orientation points one way
   (rotation invariance).
2. Split a $16 \times 16$ window into $4 \times 4$ cells and build an 8-bin histogram of gradient orientations in each,
   weighted by gradient magnitude: $4 \times 4 \times 8 = 128$ numbers.
3. Normalise the vector to unit length, clip entries above 0.2 and renormalise (robustness to lighting).

Gradient histograms tolerate small shifts and deformations because a gradient that moves a pixel stays in the same bin.
Binary descriptors such as **ORB** compare pairs of pixel intensities and match by **Hamming distance**, which is far
faster on phones. Learned descriptors (SuperPoint) and learned matchers (SuperGlue, LightGlue) now beat hand-designed ones
on hard cases, but the pipeline is the same.

Matching compares descriptors by Euclidean distance. The nearest neighbour is not enough: a point with no true partner
(it left the field of view) still has a nearest neighbour, and repeated patterns (windows on a building) have several
near-equal candidates. Lowe's **ratio test** keeps a match only if the nearest distance is clearly smaller than the
second nearest, $d_1 < 0.8\,d_2$. A **mutual** (cross) check, which keeps $(i, j)$ only if $i$ is also $j$'s nearest
neighbour, is another common filter.

:::example Matching keypoints between two views
**Problem.** Two images of a scene of overlapping rectangles differ by a shift of $(-5, +8)$ pixels (rows, columns), a
contrast change of 0.7, a brightness offset and new noise. Detect, describe, match, and recover the shift.

**Plan.** Harris keypoints away from the border; $11 \times 11$ zero-mean, unit-norm patches; nearest neighbour with and
without the ratio test; the shift is the median displacement of the matches.

**Solution.**

```python run
import numpy as np
from scipy import ndimage as ndi

rng = np.random.default_rng(4)
canvas = np.full((160, 160), 0.3)
for _ in range(30):
    r, c = rng.integers(0, 140, 2); h, w = rng.integers(8, 30, 2)
    canvas[r:r + h, c:c + w] = rng.uniform(0, 1)
img1 = canvas[10:138, 10:138] + rng.normal(0, 0.02, (128, 128))
img2 = 0.7 * canvas[15:143, 2:130] + 0.2 + rng.normal(0, 0.02, (128, 128))   # true shift (-5, +8)

def harris(img, sigma_d=1.0, sigma_i=2.0, k=0.05):
    Ix = ndi.gaussian_filter(img, sigma_d, order=(0, 1))
    Iy = ndi.gaussian_filter(img, sigma_d, order=(1, 0))
    Sxx, Syy, Sxy = (ndi.gaussian_filter(a, sigma_i) for a in (Ix * Ix, Iy * Iy, Ix * Iy))
    return Sxx * Syy - Sxy ** 2 - k * (Sxx + Syy) ** 2

def keypoints(img, radius=4, rel=0.05, border=8):
    R = harris(img)
    ok = (R == ndi.maximum_filter(R, size=2 * radius + 1)) & (R > rel * R.max())
    ok[:border] = ok[-border:] = False
    ok[:, :border] = ok[:, -border:] = False
    return np.argwhere(ok)

def describe(img, pts, h=5):
    sm = ndi.gaussian_filter(img, 1.0)
    D = []
    for r, c in pts:
        p = sm[r - h:r + h + 1, c - h:c + h + 1].ravel()
        p = p - p.mean()
        D.append(p / (np.linalg.norm(p) + 1e-12))
    return np.array(D)

p1, p2 = keypoints(img1), keypoints(img2)
D1, D2 = describe(img1, p1), describe(img2, p2)
dist = np.sqrt(((D1[:, None, :] - D2[None, :, :]) ** 2).sum(-1))   # all pairwise distances
order = np.argsort(dist, axis=1)
nn, second = order[:, 0], order[:, 1]
rows = np.arange(len(D1))
ratio_ok = dist[rows, nn] < 0.8 * dist[rows, second]

def correct(i, j):
    return tuple(p2[j] - p1[i]) == (-5, 8)

print("keypoints:", len(p1), "and", len(p2))
print("nearest neighbour only: ", sum(correct(i, j) for i, j in zip(rows, nn)), "correct of", len(rows))
kept = [(i, nn[i]) for i in rows[ratio_ok]]
print("with the ratio test:    ", sum(correct(i, j) for i, j in kept), "correct of", len(kept))
print("estimated shift (median):", np.median([p2[j] - p1[i] for i, j in kept], axis=0))
```

1. Both images give about thirty keypoints; some keypoints of image 1 lie outside the region seen by image 2.
2. Plain nearest neighbour is right for only about two thirds of them: points with no true partner still get a "match".
3. The ratio test discards the ambiguous ones and keeps only correct matches.

**Check.** The median displacement is exactly $(-5, 8)$, the true shift. The contrast change did not matter because each
descriptor was normalised. In lesson 3 you will replace "median shift" by a robust fit of a full geometric model, and
the remaining wrong matches will be handled by RANSAC.
:::

## Motion: optical flow

Between consecutive video frames, every point moves a little. The **optical flow** is the field of apparent 2D motions
$(u, v)$. Assume **brightness constancy**: a point keeps its brightness as it moves,
$I(x + u, y + v, t + 1) = I(x, y, t)$. A first-order Taylor expansion gives the **optical flow constraint**

$$
I_x u + I_y v + I_t = 0,
$$

one equation per pixel in two unknowns. Only the flow component along the gradient, the **normal flow**, is determined.
This is the **aperture problem**: through a small window, a moving straight edge looks the same whatever its motion
along the edge (the "barber's pole" illusion is this effect).

Bruce Lucas and Takeo Kanade (1981) assumed the flow is constant over a small window and solved the stacked equations by
least squares:

$$
\underbrace{\begin{pmatrix} \sum I_x^2 & \sum I_x I_y \\ \sum I_x I_y & \sum I_y^2 \end{pmatrix}}_{M}
\begin{pmatrix} u \\ v \end{pmatrix} = -\begin{pmatrix} \sum I_x I_t \\ \sum I_y I_t \end{pmatrix}.
$$

The matrix is the **structure tensor** again. So the points where flow can be measured reliably are exactly the corners:
on an edge $M$ is singular (the aperture problem), on a flat region it is near zero. This is why trackers such as the
Kanade–Lucas–Tomasi (KLT) tracker track Shi–Tomasi corners.

The Taylor expansion only holds for motions below about a pixel at the scale of the gradients. Two standard fixes:
**iterate** (warp the second image by the current estimate and solve again) and use an **image pyramid** (estimate at a
coarse, downsampled level where the motion is small, then refine at finer levels). Berthold Horn and Brian Schunck (1981)
instead solved for a dense field with a global smoothness penalty; modern methods such as RAFT learn the whole problem
with a deep network, but still build in correlation volumes and iterative refinement.

```python run
import numpy as np
from scipy import ndimage as ndi

rng = np.random.default_rng(2)
centres, amps = rng.uniform(8, 56, (12, 2)), rng.uniform(0.3, 1, 12)
n = 64
yy, xx = np.mgrid[:n, :n].astype(float)

def blobs(dx=0.0, dy=0.0):
    """A smooth textured image, shifted right by dx and down by dy (exactly, not by interpolation)."""
    return sum(a * np.exp(-((xx - dx - cx) ** 2 + (yy - dy - cy) ** 2) / (2 * 5.0 ** 2))
               for (cy, cx), a in zip(centres, amps))

def lucas_kanade(I0, I1, r, c, h=7, sigma=1.0):
    Ix = ndi.gaussian_filter((I0 + I1) / 2, sigma, order=(0, 1))
    Iy = ndi.gaussian_filter((I0 + I1) / 2, sigma, order=(1, 0))
    It = ndi.gaussian_filter(I1 - I0, sigma)
    win = (slice(r - h, r + h + 1), slice(c - h, c + h + 1))
    ix, iy, it = Ix[win].ravel(), Iy[win].ravel(), It[win].ravel()
    M = np.array([[ix @ ix, ix @ iy], [ix @ iy, iy @ iy]])
    b = -np.array([ix @ it, iy @ it])
    return np.linalg.lstsq(M, b, rcond=1e-8)[0], M

I0, I1 = blobs(), blobs(0.6, -0.4)
for r, c in [(20, 20), (32, 32), (45, 40)]:
    uv, M = lucas_kanade(I0, I1, r, c)
    print(f"textured window at ({r},{c}): flow = {np.round(uv, 3)}  (true [0.6, -0.4])")

# The aperture problem: vertical stripes moving right AND down
stripes = lambda dx, dy: np.sin(2 * np.pi * (xx - dx) / 16)     # the image ignores dy entirely
uv, M = lucas_kanade(stripes(0, 0), stripes(0.6, 0.5), 32, 32)
print("stripes: eigenvalues of M =", np.round(np.linalg.eigvalsh(M), 3), " flow =", np.round(uv, 3),
      " (true [0.6, 0.5])")
```

On textured windows the estimate is accurate to a few thousandths of a pixel. On the stripes, one eigenvalue of $M$ is
zero, and the least-squares answer recovers only the horizontal (normal) motion: the vertical half-pixel is invisible.

:::warning Common mistakes
1. **Differentiating without smoothing.** Raw finite differences of noisy images are mostly noise. Use derivative of
   Gaussian filters, and choose $\sigma$ from the noise level and the size of the structures you care about.
2. **Mixing up rows and columns.** In an array, axis 0 is the row ($y$, down) and axis 1 the column ($x$, right).
   `gaussian_filter(img, s, order=(0, 1))` differentiates along $x$. Swapping them rotates every gradient by $90^\circ$.
3. **Thresholds that depend on image contrast.** A fixed Harris threshold finds hundreds of corners in a contrasty image
   and none in a dim one. Use a threshold relative to the maximum, or keep the best $N$ responses spread over the image.
4. **Matching without a ratio test.** Plain nearest neighbour always returns an answer, often wrong. Expect 20 to 50
   percent outliers even after the ratio test on real photos, and plan to remove them with RANSAC.
5. **Using Lucas–Kanade for large motions.** A single step assumes motion well below the blur scale; use iteration and a
   pyramid, and check that $M$ is well conditioned before trusting a flow vector.
:::

:::quiz Quick check
- q: 'Blurring with a $13 \times 13$ Gaussian kernel directly costs 169 multiplications per pixel. How many does the separable version need?'
  options: ['26', '13', '169', '84']
  answer: A
  solution: |
    1. A separable 2D Gaussian is a 1D blur along rows followed by a 1D blur along columns.
    2. Each 1D pass of a 13-tap kernel costs 13 multiplications per pixel, so the total is $2 \times 13 = 26$: **A**.
    3. B counts only one pass; C is the direct cost; D has no basis.
- q: 'At a pixel, the structure tensor has eigenvalues $\lambda_1 = 50$ and $\lambda_2 = 0.1$. What is there?'
  options: ['A corner', 'A straight edge', 'A flat region', 'A blob']
  answer: B
  solution: |
    1. One large eigenvalue means brightness changes strongly in one direction (across the edge).
    2. One near-zero eigenvalue means a shift along the other direction changes nothing: you can slide along the edge.
    3. That is a straight edge: **B**. A corner needs both eigenvalues large; a flat region has both small; the structure tensor at one scale does not detect blobs (the Laplacian does).
- q: 'A keypoint''s nearest descriptor is at distance 0.30 and its second nearest at 0.35. With the ratio test at 0.8, what happens?'
  options: ['The match is kept', 'The match is rejected as ambiguous', 'Both candidates are kept', 'The second candidate is kept']
  answer: B
  solution: |
    1. The ratio is $0.30 / 0.35 \approx 0.857$.
    2. The test keeps a match only if the ratio is below 0.8, so this one is rejected: **B**.
    3. Two nearly equally good candidates suggest a repeated pattern or no true match; keeping either (A, D) or both (C) would add likely outliers.
- q: 'Which changes leave the set of Harris corners (essentially) unchanged? Select all that apply.'
  type: multi
  options: ['Rotating the image', 'Shifting the image', 'Halving the image size', 'Adding a constant to every pixel']
  answer: [A, B, D]
  solution: |
    1. Rotation: the structure tensor rotates as $R M R^\top$, whose eigenvalues, and so $\det M$ and $\operatorname{tr} M$, are unchanged. A is right.
    2. Shifting: every filter is shift-invariant, so the corners shift with the image. B is right.
    3. Adding a constant does not change any gradient, so $M$ is unchanged. D is right.
    4. Halving the size changes how much of the structure falls in the fixed window; Harris is not scale-invariant, which is why scale-space detectors exist. C is wrong.
- q: 'Why can Lucas–Kanade measure flow reliably only at corner-like points?'
  options: ['Because its normal matrix is the structure tensor, which is singular on edges and near zero on flat regions', 'Because corners move faster', 'Because brightness constancy only holds at corners', 'Because the Taylor expansion fails on edges']
  answer: A
  solution: |
    1. Stacking the flow constraint over a window gives the normal equations with matrix $\sum \nabla I\,\nabla I^\top$, the structure tensor.
    2. Solving needs this matrix to be well conditioned, which means two large eigenvalues: a corner. **A**.
    3. B and C are false; D is false because the Taylor expansion is as good on an edge as anywhere: the problem is that one equation cannot fix two unknowns.
:::

## Exercises

:::exercise [easy] A Gaussian kernel
Write `gaussian_kernel(sigma)` returning a normalised 1D Gaussian kernel (a NumPy array) on the integers from
$-\lceil 3\sigma\rceil$ to $\lceil 3\sigma\rceil$.

```python starter
import numpy as np

def gaussian_kernel(sigma):
    pass
```

```python tests
import numpy as np
g = gaussian_kernel(1.0)
assert len(g) == 7, "radius ceil(3*1) = 3 gives 7 taps"
assert abs(g.sum() - 1) < 1e-12, "weights must sum to 1"
assert np.allclose(g, g[::-1]), "the kernel is symmetric"
assert np.argmax(g) == 3
assert len(gaussian_kernel(2.5)) == 17
x = np.arange(-6, 7)
assert abs((gaussian_kernel(2.0) * x ** 2).sum() - 4.0) < 0.05, "variance should be close to sigma^2"
```

:::solution
```python
import numpy as np

def gaussian_kernel(sigma):
    r = int(np.ceil(3 * sigma))
    x = np.arange(-r, r + 1)
    g = np.exp(-x ** 2 / (2 * sigma ** 2))
    return g / g.sum()
```
Normalising makes the filter preserve the average brightness (a flat image stays flat). Truncating at $3\sigma$ loses
only 0.3 percent of the weight, which the normalisation redistributes. The discrete variance is slightly below
$\sigma^2$ because of the truncation.
:::
:::

:::exercise [easy] Sobel gradients
Write `sobel(img)` returning `(gx, gy)`, the Sobel derivatives along columns ($x$) and rows ($y$), using
`scipy.ndimage.correlate` with the kernels below and `mode="nearest"`. Positive values must mean "brighter to the right"
and "brighter downwards". Then write `orientation(gx, gy)` returning the gradient angle in degrees in $(-180, 180]$.

$$
K_x = \begin{pmatrix} -1 & 0 & 1 \\ -2 & 0 & 2 \\ -1 & 0 & 1 \end{pmatrix}, \qquad K_y = K_x^\top.
$$

```python starter
import numpy as np
from scipy import ndimage as ndi

def sobel(img):
    pass

def orientation(gx, gy):
    pass
```

```python tests
import numpy as np
ramp_x = np.tile(np.arange(8.0), (8, 1))           # brighter to the right, by 1 per pixel
gx, gy = sobel(ramp_x)
assert np.allclose(gx[3, 3], 8.0), "a unit ramp gives 8 with this unnormalised kernel"
assert np.allclose(gy[3, 3], 0.0)
gx2, gy2 = sobel(ramp_x.T)                           # brighter downwards
assert np.allclose(gy2[3, 3], 8.0) and np.allclose(gx2[3, 3], 0.0)
assert np.isclose(orientation(1.0, 0.0), 0.0)
assert np.isclose(orientation(0.0, 1.0), 90.0), "downwards is +90 in image coordinates"
assert np.isclose(orientation(-1.0, 0.0), 180.0)
```

:::solution
```python
import numpy as np
from scipy import ndimage as ndi

def sobel(img):
    Kx = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], float)
    gx = ndi.correlate(img, Kx, mode="nearest")
    gy = ndi.correlate(img, Kx.T, mode="nearest")
    return gx, gy

def orientation(gx, gy):
    return np.degrees(np.arctan2(gy, gx))
```
Correlation places the kernel as written, so the right column (+1, +2, +1) multiplies the pixels to the right. A ramp
rising by 1 per pixel gives a difference of 2 across the kernel in each of the three rows, weighted 1 + 2 + 1, so 8.
Divide by 8 for a calibrated derivative. With convolution instead of correlation, the sign would flip.
:::
:::

:::exercise [medium] The Harris response
Write `harris_response(img, sigma_d=1.0, sigma_i=2.0, k=0.05)` returning the Harris response map, with derivative of
Gaussian gradients at scale `sigma_d` and Gaussian integration at scale `sigma_i`.

```python starter
import numpy as np
from scipy import ndimage as ndi

def harris_response(img, sigma_d=1.0, sigma_i=2.0, k=0.05):
    pass
```

```python tests
import numpy as np
img = np.zeros((60, 60)); img[20:60, 20:60] = 1.0      # a single corner at (20, 20)
R = harris_response(img)
assert R.shape == img.shape
r, c = np.unravel_index(np.argmax(R), R.shape)
assert abs(r - 20) <= 2 and abs(c - 20) <= 2, f"the maximum should be at the corner, got {(r, c)}"
assert R[40, 20] < 0, "a straight edge gives a negative response"
assert abs(R[45, 45]) < 1e-6, "a flat region gives about zero"
Rrot = harris_response(img.T)
assert np.allclose(Rrot, R.T), "transposing the image transposes the response"
```

:::hint
Compute `Ix`, `Iy` with `ndi.gaussian_filter(img, sigma_d, order=...)`; blur the products `Ix*Ix`, `Iy*Iy`, `Ix*Iy` with
`sigma_i`; then $\det M - k(\operatorname{tr}M)^2$ element by element.
:::

:::solution
```python
import numpy as np
from scipy import ndimage as ndi

def harris_response(img, sigma_d=1.0, sigma_i=2.0, k=0.05):
    Ix = ndi.gaussian_filter(img, sigma_d, order=(0, 1))
    Iy = ndi.gaussian_filter(img, sigma_d, order=(1, 0))
    Sxx = ndi.gaussian_filter(Ix * Ix, sigma_i)
    Syy = ndi.gaussian_filter(Iy * Iy, sigma_i)
    Sxy = ndi.gaussian_filter(Ix * Iy, sigma_i)
    return Sxx * Syy - Sxy ** 2 - k * (Sxx + Syy) ** 2
```
The window must blur the *products* of derivatives, not the derivatives themselves: blurring $I_x$ first and squaring
would let opposite gradients cancel. On the edge, $\det M \approx 0$ and the $-k(\operatorname{tr} M)^2$ term makes the
response negative; at the corner both eigenvalues are large and the determinant wins.
:::
:::

:::exercise [medium] Non-maximum suppression with a budget
Write `top_keypoints(R, n, radius)` that returns at most `n` keypoints as a list of `(row, col)` tuples: local maxima of
`R` within a $(2\,\text{radius}+1)^2$ window, with `R > 0`, sorted by decreasing response.

```python starter
import numpy as np
from scipy import ndimage as ndi

def top_keypoints(R, n, radius):
    pass
```

```python tests
import numpy as np
R = np.zeros((30, 30))
R[5, 5], R[5, 7], R[20, 20], R[10, 25], R[25, 3] = 3.0, 2.0, 5.0, 1.0, 4.0
out = top_keypoints(R, 10, 2)
assert out[0] == (20, 20) and out[1] == (25, 3) and out[2] == (5, 5), out
assert (5, 7) not in out, "(5, 7) is within radius 2 of a stronger peak"
assert len(out) == 4
assert top_keypoints(R, 2, 2) == [(20, 20), (25, 3)]
assert top_keypoints(-np.ones((5, 5)), 3, 1) == [], "only positive responses count"
```

:::hint
`ndi.maximum_filter(R, size=2*radius+1)` gives the neighbourhood maximum at every pixel; a pixel is a local maximum if it
equals that value. Then sort the survivors by `R`.
:::

:::solution
```python
import numpy as np
from scipy import ndimage as ndi

def top_keypoints(R, n, radius):
    is_max = (R == ndi.maximum_filter(R, size=2 * radius + 1)) & (R > 0)
    pts = np.argwhere(is_max)
    order = np.argsort(-R[is_max])          # argwhere and boolean indexing use the same order
    return [tuple(int(v) for v in pts[i]) for i in order[:n]]
```
Keeping the best $n$ instead of thresholding makes the number of features independent of image contrast. Real systems go
further with **adaptive non-maximal suppression**, which also spreads the points over the image so that one textured
region does not take the whole budget.
:::
:::

:::exercise [hard] A ratio-test matcher with a mutual check
Write `match(D1, D2, ratio=0.8)` that takes two arrays of descriptors (rows) and returns a list of `(i, j)` pairs such
that `j` is the nearest neighbour of `D1[i]` in `D2`, the ratio test passes (`d1 < ratio * d2`, Euclidean distances),
and `i` is also the nearest neighbour of `D2[j]` in `D1`. Return pairs sorted by `i`. If `D2` has a single row, skip the
ratio test.

```python starter
import numpy as np

def match(D1, D2, ratio=0.8):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
A = rng.normal(size=(20, 16))
B = A[[3, 7, 1, 0, 12]] + rng.normal(0, 0.05, (5, 16))     # 5 noisy copies of rows 3, 7, 1, 0, 12
m = match(A, B)
assert sorted(m) == m, "sort by i"
assert set(m) == {(3, 0), (7, 1), (1, 2), (0, 3), (12, 4)}, m
# a repeated pattern: two near-identical candidates must be rejected by the ratio test
e = np.full(16, 0.05)
C = np.vstack([A[5] + e, A[5] - e, A[9]])          # two equally good candidates for A[5]
assert (5, 0) not in match(A, C) and (5, 1) not in match(A, C)
assert (9, 2) in match(A, C)
assert match(A[:1], A[:1]) == [(0, 0)]
```

:::hint
Build the full distance matrix with broadcasting: `np.sqrt(((D1[:, None] - D2[None]) ** 2).sum(-1))`. `argsort` along
axis 1 gives the nearest and second nearest; `argmin` along axis 0 gives the reverse nearest neighbour.
:::

:::solution
```python
import numpy as np

def match(D1, D2, ratio=0.8):
    D1, D2 = np.asarray(D1, float), np.asarray(D2, float)
    d = np.sqrt(((D1[:, None, :] - D2[None, :, :]) ** 2).sum(-1))
    nn12 = d.argmin(axis=1)
    nn21 = d.argmin(axis=0)
    out = []
    for i, j in enumerate(nn12):
        if nn21[j] != i:
            continue                                   # not mutual
        if d.shape[1] > 1:
            d2 = np.partition(d[i], 1)[1]              # second smallest distance
            if not d[i, j] < ratio * d2:
                continue                               # ambiguous
        out.append((i, int(j)))
    return out
```
The mutual check removes matches where many points of one image map to the same point of the other; the ratio test
removes matches where one point has two good candidates, as in the repeated-pattern test. `np.partition` finds the
second-smallest distance in linear time instead of sorting the whole row.
:::
:::

:::exercise [hard] Iterative Lucas–Kanade
Write `track(I0, I1, r, c, h=7, iters=10)` that estimates the flow `(u, v)` (in $x$ and $y$) of the window centred at
`(r, c)` from frame `I0` to frame `I1`, for motions of a few pixels. Use Lucas–Kanade steps, warping `I1` back by the
current estimate before each step.

```python starter
import numpy as np
from scipy import ndimage as ndi

def track(I0, I1, r, c, h=7, iters=10):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
centres, amps = rng.uniform(8, 56, (12, 2)), rng.uniform(0.3, 1, 12)
yy, xx = np.mgrid[:64, :64].astype(float)
def blobs(dx=0.0, dy=0.0):
    return sum(a * np.exp(-((xx - dx - cx) ** 2 + (yy - dy - cy) ** 2) / 50.0)
               for (cy, cx), a in zip(centres, amps))
I0 = blobs()
for true in [(2.3, -1.7), (-1.2, 2.6), (0.4, 0.1)]:
    for r, c in [(20, 20), (32, 32), (45, 40)]:
        uv = track(I0, blobs(*true), r, c)
        assert np.allclose(uv, true, atol=0.05), f"at {(r, c)} expected {true}, got {uv}"
```

:::hint
One step: gradients `Ix`, `Iy` of the average frame, `It = I1w - I0` (both lightly smoothed), the 2 x 2 system over the
window, solved by least squares. If the content moved by $(u, v)$, shifting `I1` by `(-v, -u)` (rows, columns) with
`ndi.shift(..., order=3, mode="nearest")` moves it back; the next step measures only the remaining motion.
:::

:::solution
```python
import numpy as np
from scipy import ndimage as ndi

def _lk_step(I0, I1, r, c, h, sigma=1.0):
    avg = (I0 + I1) / 2
    Ix = ndi.gaussian_filter(avg, sigma, order=(0, 1))
    Iy = ndi.gaussian_filter(avg, sigma, order=(1, 0))
    It = ndi.gaussian_filter(I1 - I0, sigma)
    win = (slice(r - h, r + h + 1), slice(c - h, c + h + 1))
    ix, iy, it = Ix[win].ravel(), Iy[win].ravel(), It[win].ravel()
    M = np.array([[ix @ ix, ix @ iy], [ix @ iy, iy @ iy]])
    b = -np.array([ix @ it, iy @ it])
    return np.linalg.lstsq(M, b, rcond=1e-8)[0]

def track(I0, I1, r, c, h=7, iters=10):
    uv = np.zeros(2)
    for _ in range(iters):
        I1w = ndi.shift(I1, (-uv[1], -uv[0]), order=3, mode="nearest")
        uv += _lk_step(I0, I1w, r, c, h)
    return uv
```
Each step linearises around the current estimate, so the residual motion shrinks quickly (Newton-like convergence)
as long as the first step points the right way, which needs the motion to be within the support of the image gradients:
here blobs of width 5 px tolerate motions of 2 to 3 px. For larger motions you would start on a downsampled pyramid level.
Warping the whole image for each point is wasteful; real trackers warp only the window.
:::
:::

:::summary
- Gaussian filters are separable, cascade, and build a **scale space**; derivative of Gaussian filters smooth and differentiate in one step.
- **Canny** edges: gradient magnitude, **non-maximum suppression** along the gradient, and **hysteresis** thresholds.
- The **structure tensor** $M = \sum w\,\nabla I\,\nabla I^\top$ classifies flat, edge and corner regions by its eigenvalues; the **Harris** response $\det M - k(\operatorname{tr}M)^2$ finds corners invariant to rotation and brightness offsets.
- The **scale-normalised Laplacian** (or its difference-of-Gaussians approximation in SIFT) gives each blob a characteristic scale, $\sigma^\ast = r/\sqrt{2}$ for a disc.
- **Descriptors** (normalised patches, SIFT, ORB, learned ones) are matched by nearest neighbour, filtered with the **ratio test** and a mutual check; outliers remain and are removed geometrically.
- **Optical flow** from brightness constancy gives one equation per pixel (the **aperture problem**); **Lucas–Kanade** solves it over a window with the structure tensor, so it works at corners, and needs iteration and pyramids for large motions.
:::
