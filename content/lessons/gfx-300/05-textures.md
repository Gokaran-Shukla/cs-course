---
title: "Textures"
minutes: 90
objectives:
  - "Map an image onto a surface with texture coordinates and look it up"
  - "Sample a texture with nearest and bilinear filtering and with repeat, clamp and mirror wrapping"
  - "Explain why distant textures alias, and fix it with mipmaps and trilinear filtering"
  - "Show why texture coordinates must be interpolated with perspective correction"
  - "Use textures for more than colour: normals, roughness and procedural patterns"
---

Walk up to a brick wall in a video game and look closely. There are hundreds of bricks, each with
its own chips and mortar lines, yet the wall is usually just two triangles. The bricks are a
photograph glued onto those triangles, a technique invented by Ed Catmull in 1974 and called
**texture mapping**. It is the single biggest reason real-time graphics looks rich. It also brings a
famous problem: turn around and look along a tiled floor stretching into the distance, and in a
naive renderer the far tiles dissolve into shimmering, swirling patterns that are not in the
picture at all. This lesson shows how to glue images onto geometry, and how renderers keep distant
textures calm.

## Texture coordinates

A **texture** is an image used to colour a surface; its pixels are called **texels** to avoid
confusion with screen pixels. Each vertex of a mesh stores **texture coordinates** $(u, v)$ saying
which point of the texture belongs at that vertex. By convention $(u, v)$ runs over the unit
square, whatever the texture's resolution, so a mesh works with a $256^2$ or a $4096^2$ version of
the same texture. Rendering then has two steps:

1. The rasteriser interpolates $(u, v)$ across each triangle (perspective-correctly, lesson 3), giving
   a $(u, v)$ for every fragment.
2. The fragment **samples** the texture at $(u, v)$: it reads the texture's colour there.

Creating good texture coordinates for a complex mesh is called **UV unwrapping**: imagine cutting
the surface along seams and flattening it onto the square, like peeling an orange. Artists do it
in modelling tools; for simple shapes (planes, cylinders, spheres) there are formulas.

In this lesson a texture is a NumPy array `tex` of shape `(H, W)` or `(H, W, 3)`. We let $u$ run
across the columns and $v$ down the rows, with $v = 0$ at row 0, so texel $(i, j)$ covers
$u \in [j/W, (j+1)/W)$ and $v \in [i/H, (i+1)/H)$, with its **centre** at
$\big(\tfrac{j + 0.5}{W}, \tfrac{i + 0.5}{H}\big)$: the same half-texel convention as pixels in lesson 1.
(OpenGL puts $v = 0$ at the first row of the uploaded data, which image loaders often store
bottom-up; an upside-down texture is a classic first bug. Know your convention.)

```python run
import numpy as np
import matplotlib.pyplot as plt

def checker(n=8, size=64):
    """A size x size texture with n x n alternating squares."""
    i, j = np.mgrid[0:size, 0:size] * n // size
    return ((i + j) % 2).astype(float)

def sample_nearest(tex, u, v):
    H, W = tex.shape[:2]
    j = np.clip(np.floor(np.asarray(u) * W).astype(int), 0, W - 1)
    i = np.clip(np.floor(np.asarray(v) * H).astype(int), 0, H - 1)
    return tex[i, j]

tex = checker()
print("texture shape:", tex.shape, " value at (u, v) = (0.01, 0.01):", sample_nearest(tex, 0.01, 0.01),
      " at (0.13, 0.01):", sample_nearest(tex, 0.13, 0.01))

# Map the texture onto a rotated square: for each screen pixel, compute its (u, v).
ys, xs = np.mgrid[0:120, 0:120] + 0.5
t = np.radians(20)
u = ((xs - 60) * np.cos(t) + (ys - 60) * np.sin(t)) / 80 + 0.5
v = (-(xs - 60) * np.sin(t) + (ys - 60) * np.cos(t)) / 80 + 0.5
img = np.where((u >= 0) & (u < 1) & (v >= 0) & (v < 1), 0.25 + 0.75 * sample_nearest(tex, u, v), 0.1)
plt.imshow(img, cmap="gray", vmin=0, vmax=1); plt.axis("off"); plt.title("A texture mapped onto a rotated square")
```

## Sampling: nearest and bilinear filtering

A fragment's $(u, v)$ almost never lands exactly on a texel centre, so the sampler must decide what
value to return. Two filters are standard.

**Nearest** (point sampling) returns the texel containing $(u, v)$. It is fast and keeps hard
edges, which suits pixel art, but when a texture is **magnified** (one texel covers many screen
pixels) it looks blocky.

**Bilinear** filtering blends the four texels whose centres surround the sample point. Convert to
continuous texel coordinates measured from the texel centres, $x = uW - 0.5$ and $y = vH - 0.5$. Let
$j_0 = \lfloor x \rfloor$, $i_0 = \lfloor y \rfloor$, and the fractional parts $f_x = x - j_0$,
$f_y = y - i_0$. Then

$$
c = (1 - f_x)(1 - f_y)\,t_{i_0, j_0} + f_x (1 - f_y)\,t_{i_0, j_0+1} + (1 - f_x) f_y\,t_{i_0+1, j_0} + f_x f_y\,t_{i_0+1, j_0+1}.
$$

It is linear interpolation in x on two rows, followed by linear interpolation in y between the
results. GPUs do this in dedicated hardware, the **texture units**, at no cost to the shader.

:::example Bilinear filtering by hand
**Problem.** A $2 \times 2$ greyscale texture has rows $(0, 1)$ and $(1, 1)$, that is $t_{00} = 0$ and the
other three texels 1. Sample it bilinearly at $(u, v) = (0.5, 0.5)$, the centre of the texture, and at
$(u, v) = (0.375, 0.25)$.

**Plan.** Convert to texel coordinates, split into integer and fractional parts, weight the four
neighbours.

**Solution.**

1. At $(0.5, 0.5)$: $x = 0.5 \cdot 2 - 0.5 = 0.5$, $y = 0.5$. So $j_0 = i_0 = 0$ and $f_x = f_y = 0.5$: every texel
   gets weight $\tfrac14$, and $c = \tfrac14(0 + 1 + 1 + 1) = 0.75$.
2. At $(0.375, 0.25)$: $x = 0.25$, $y = 0$. So $f_x = 0.25$, $f_y = 0$: only row 0 counts, and
   $c = 0.75 \cdot 0 + 0.25 \cdot 1 = 0.25$.

```python run
import numpy as np

def sample_bilinear(tex, u, v):
    H, W = tex.shape[:2]
    x, y = u * W - 0.5, v * H - 0.5
    j0, i0 = int(np.floor(x)), int(np.floor(y))
    fx, fy = x - j0, y - i0
    t = lambda i, j: tex[np.clip(i, 0, H - 1), np.clip(j, 0, W - 1)]    # clamp at the borders
    return ((1 - fx) * (1 - fy) * t(i0, j0) + fx * (1 - fy) * t(i0, j0 + 1)
            + (1 - fx) * fy * t(i0 + 1, j0) + fx * fy * t(i0 + 1, j0 + 1))

tex = np.array([[0.0, 1.0], [1.0, 1.0]])
print("at (0.5, 0.5):  ", sample_bilinear(tex, 0.5, 0.5))
print("at (0.375, 0.25):", sample_bilinear(tex, 0.375, 0.25))
print("at a texel centre (0.25, 0.25):", sample_bilinear(tex, 0.25, 0.25))
```

**Check.** At a texel centre ($f_x = f_y = 0$) bilinear filtering returns that texel exactly, as it
must. Halfway between all four it returns their average. The second sample lies on the row of
centres, a quarter of the way from the black texel to the white one, so it is a quarter white.
:::

Here is the difference when a small texture is magnified a lot:

```python run
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(3)
tex = rng.random((6, 6))
H, W = tex.shape
N = 180
v, u = (np.mgrid[0:N, 0:N] + 0.5) / N                  # one (u, v) per screen pixel

near = tex[np.minimum((v * H).astype(int), H - 1), np.minimum((u * W).astype(int), W - 1)]

x, y = u * W - 0.5, v * H - 0.5
j0, i0 = np.floor(x).astype(int), np.floor(y).astype(int)
fx, fy = x - j0, y - i0
T = lambda i, j: tex[np.clip(i, 0, H - 1), np.clip(j, 0, W - 1)]
bil = ((1 - fx) * (1 - fy) * T(i0, j0) + fx * (1 - fy) * T(i0, j0 + 1)
       + (1 - fx) * fy * T(i0 + 1, j0) + fx * fy * T(i0 + 1, j0 + 1))

fig, ax = plt.subplots(1, 2, figsize=(8, 4))
ax[0].imshow(near, cmap="viridis"); ax[0].set_title("nearest: blocky")
ax[1].imshow(bil, cmap="viridis"); ax[1].set_title("bilinear: smooth")
for a in ax: a.axis("off")
print("each texel covers", N // W, "x", N // H, "screen pixels")
```

## Wrapping: what lies outside the square?

Texture coordinates outside $[0, 1]$ are common and useful: a floor with $u$ from 0 to 10 should show
the tile ten times. The **wrap mode** decides what happens:

| Mode | Rule | Use |
|---|---|---|
| **repeat** | $u - \lfloor u \rfloor$ | tiling floors, walls, fabrics |
| **clamp to edge** | $\min(\max(u, 0), 1)$ | decals, sky boxes, anything that must not tile |
| **mirrored repeat** | reflect every other tile | hides seams in textures that do not tile perfectly |

Bilinear filtering needs care at the edges, because its four texels can straddle the border: with
repeat, the neighbour of the last column is the first column; with clamp, it is the last column
again. Getting this wrong leaves a thin line at every tile seam.

```python run
import numpy as np

u = np.array([-1.25, -0.25, 0.0, 0.25, 0.99, 1.25, 2.6])
repeat = u - np.floor(u)
clamp = np.clip(u, 0, 1)
mirror = 1 - np.abs((u % 2) - 1)
for name, vals in [("u", u), ("repeat", repeat), ("clamp", clamp), ("mirror", mirror)]:
    print(f"{name:7s}", np.round(vals, 2))
```

## Minification, aliasing and mipmaps

Now the shimmering floor. When a texture is **minified** (one screen pixel covers many texels),
sampling once per pixel picks one texel almost at random out of the many the pixel covers. Neighbouring
pixels pick unrelated texels, so fine detail turns into noise, and regular patterns turn into
false, large-scale patterns called **moiré**. This is aliasing again (lesson 1): the pixel grid
samples the texture far too sparsely to represent its detail. The *correct* colour for such a pixel
is the **average** of all the texels in its footprint; for a black-and-white checkerboard far away,
that is grey.

Averaging hundreds of texels per pixel is too slow, so renderers precompute the averages. A
**mipmap** (from the Latin *multum in parvo*, "much in a small space"; Lance Williams, 1983) is a
pyramid of copies of the texture: level 0 is the original, level 1 is half the size in each
direction with each texel the average of a $2\times 2$ block, level 2 is a quarter, and so on down to
$1 \times 1$. The whole pyramid costs only a third more memory, since
$1 + \tfrac14 + \tfrac1{16} + \dots = \tfrac43$.

At render time, the sampler estimates how many texels the pixel spans, its **footprint** $\rho$, and
reads from level $\lambda = \log_2 \rho$, where each texel already holds the average of $\rho \times \rho$
original texels. How does it know $\rho$? From how fast $(u, v)$ changes between neighbouring pixels:

$$
\rho = \max\left( \sqrt{\left(\tfrac{\partial u}{\partial x} W\right)^2 + \left(\tfrac{\partial v}{\partial x} H\right)^2},\ \sqrt{\left(\tfrac{\partial u}{\partial y} W\right)^2 + \left(\tfrac{\partial v}{\partial y} H\right)^2} \right).
$$

A GPU gets these derivatives almost for free. It shades pixels in $2 \times 2$ blocks called **quads**,
so it can subtract the $(u, v)$ of the neighbour in each block (lesson 7). Since $\lambda$ is rarely a
whole number, **trilinear filtering** samples bilinearly from the two nearest levels and blends
them by the fractional part of $\lambda$, so there is no visible jump between levels.

:::example Calming a checkerboard floor
**Problem.** Render an infinite checkerboard floor in perspective. Compare one nearest sample per
pixel, trilinear mipmapping, and an expensive reference with 64 samples per pixel.

**Plan.** For each pixel, cast a ray from the camera and intersect the plane $y = -1$ (lesson 6 does
this properly; here it is two lines). The hit point's $(x, z)$ gives $(u, v)$, with repeat wrapping.
Estimate the derivatives with `np.gradient` across the image, choose the mip level, and blend two
bilinear samples.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

S, CH = 64, 8                                          # 64 x 64 texture, 8 x 8 checks
i, j = np.mgrid[0:S, 0:S] * CH // S
tex = ((i + j) % 2).astype(float)
mips = [tex]
while mips[-1].shape[0] > 1:                           # build the pyramid by 2 x 2 averaging
    t = mips[-1]
    mips.append(0.25 * (t[0::2, 0::2] + t[1::2, 0::2] + t[0::2, 1::2] + t[1::2, 1::2]))

def floor_uv(W, H, ox=0.0, oy=0.0):
    """(u, v) where each pixel's ray (offset ox, oy inside the pixel) meets the floor y = -1."""
    ys, xs = np.mgrid[0:H, 0:W]
    sx = ((xs + 0.5 + ox) / W * 2 - 1) * W / H
    sy = 1 - (ys + 0.5 + oy) / H * 2 - 0.15            # tilt the view down a little
    with np.errstate(divide="ignore"):
        t = np.where(sy < 0, -1.0 / sy, np.nan)        # ray (sx, sy, -1) hits y = -1 at this t
    return t * sx / 4, t / 4                           # one texture tile per 4 units of floor

def bilinear(tex, u, v):
    n = tex.shape[0]
    x, y = u * n - 0.5, v * n - 0.5
    j0, i0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - j0, y - i0
    T = lambda a, b: tex[a % n, b % n]                 # repeat wrapping
    return ((1 - fx) * (1 - fy) * T(i0, j0) + fx * (1 - fy) * T(i0, j0 + 1)
            + (1 - fx) * fy * T(i0 + 1, j0) + fx * fy * T(i0 + 1, j0 + 1))

W, H = 200, 140
u, v = floor_uv(W, H)
sky = np.isnan(u)
u0, v0 = np.nan_to_num(u), np.nan_to_num(v)

nearest = tex[(np.floor(v0 * S).astype(int)) % S, (np.floor(u0 * S).astype(int)) % S]

dudy, dudx = np.gradient(u0); dvdy, dvdx = np.gradient(v0)
rho = np.maximum(np.hypot(dudx, dvdx), np.hypot(dudy, dvdy)) * S
lam = np.clip(np.log2(np.maximum(rho, 1e-8)), 0, len(mips) - 1)
lo = np.floor(lam).astype(int); hi = np.minimum(lo + 1, len(mips) - 1); f = lam - lo
levels = np.stack([bilinear(m, u0, v0) for m in mips])
rows, cols = np.mgrid[0:H, 0:W]
trilinear = (1 - f) * levels[lo, rows, cols] + f * levels[hi, rows, cols]

ref = np.zeros((H, W))
for a in range(8):
    for b in range(8):
        uu, vv = floor_uv(W, H, (b + 0.5) / 8 - 0.5, (a + 0.5) / 8 - 0.5)
        ref += tex[(np.floor(np.nan_to_num(vv) * S).astype(int)) % S, (np.floor(np.nan_to_num(uu) * S).astype(int)) % S]
ref /= 64

fig, axes = plt.subplots(1, 3, figsize=(12, 3.2))
for ax, img, title in zip(axes, [nearest, trilinear, ref], ["1 nearest sample", "trilinear mipmap", "64 samples (reference)"]):
    ax.imshow(np.where(sky, 0.6, img), cmap="gray", vmin=0, vmax=1); ax.set_title(title); ax.axis("off")
far = slice(H // 2 - 4, H // 2 + 4)
print("near the horizon, standard deviation of pixel values:")
for name, img in [("nearest", nearest), ("trilinear", trilinear), ("reference", ref)]:
    print(f"  {name:10s} {img[far][~sky[far]].std():.3f}")
```

**Check.** Near the camera all three agree. Towards the horizon the single-sample image breaks up
into moiré, while the mipmapped and reference images fade smoothly to grey. The printed standard
deviation in a band near the horizon is 0.5 for the single sample (every pixel is pure black or
pure white, at random), much smaller for the reference, and smallest for the mipmap. Mipmapping matches the reference at a tiny fraction of its cost, though it
blurs slightly more: it uses one square footprint for a pixel whose true footprint on a floor seen
at a glancing angle is a long thin ellipse. **Anisotropic filtering** takes several mipmapped samples
along that ellipse to keep the far floor sharp as well as calm.
:::

## Perspective-correct texture mapping

Lesson 3 showed that attributes must be interpolated as $u/w$ and $1/w$, not linearly in screen
space. Textures make the error impossible to miss. Here is a single floor tile drawn as two
triangles, once with **affine** (screen-linear) interpolation of $(u, v)$ and once perspective-correct:

```python run
import numpy as np
import matplotlib.pyplot as plt

W, H = 160, 120
quad = np.array([[-1.5, -1, -1.5], [1.5, -1, -1.5], [1.5, -1, -7.0], [-1.5, -1, -7.0]])
uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]])
wv = -quad[:, 2]                                             # clip-space w = distance
scr = np.c_[(quad[:, 0] / wv * 1.2 + 1) / 2 * W, (1 - quad[:, 1] / wv * 1.2 - 0.6) / 2 * H]

i, j = np.mgrid[0:64, 0:64] // 8
tex = ((i + j) % 2).astype(float)
ys, xs = np.mgrid[0:H, 0:W] + 0.5
out = {"affine": np.full((H, W), 0.5), "perspective-correct": np.full((H, W), 0.5)}
for tri in [(0, 1, 2), (0, 2, 3)]:
    a, b, c = scr[list(tri)]
    area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    l0 = ((c[0] - b[0]) * (ys - b[1]) - (c[1] - b[1]) * (xs - b[0])) / area
    l1 = ((a[0] - c[0]) * (ys - c[1]) - (a[1] - c[1]) * (xs - c[0])) / area
    l2 = 1 - l0 - l1
    inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
    L = np.stack([l0, l1, l2], -1)
    T, Wt = uv[list(tri)], wv[list(tri)]
    for name in out:
        if name == "affine":
            uvp = L @ T
        else:
            k = L / Wt
            uvp = (k @ T) / k.sum(-1, keepdims=True)
        ti = np.clip((uvp[..., 1] * 64).astype(int), 0, 63)
        tj = np.clip((uvp[..., 0] * 64).astype(int), 0, 63)
        out[name][inside] = tex[ti, tj][inside]

fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
for a, (name, img) in zip(ax, out.items()):
    a.imshow(img, cmap="gray", vmin=0, vmax=1); a.set_title(name); a.axis("off")
```

The affine version has evenly spaced rows of squares (wrong: far rows should be closer together)
and a visible kink where the two triangles meet along the diagonal, because each triangle gets its
own, different linear map. The original PlayStation had no perspective correction, which is why its
textures warped and swam as the camera moved; developers hid it by splitting large polygons into
many small ones.

## Textures as data

A texture is just a function of $(u, v)$ that the shader can look up. Colour is only one use:

* A **normal map** stores a perturbed normal per texel (in RGB, mapped from $[-1, 1]$ to $[0, 1]$).
  Lighting with it (lesson 4) makes a flat wall look bumpy. Its texels are data, not colour, so
  never gamma-decode them.
* **Roughness**, **metalness** and **ambient-occlusion** maps feed the physically based shading
  parameters per texel.
* An **environment map** stores the light arriving from every direction around a point, indexed by
  a direction rather than $(u, v)$. Usually stored as a **cube map** (six square faces), it gives
  cheap reflections of the surroundings.
* A **shadow map** stores, from the light's point of view, the depth of the nearest surface: the
  z-buffer of lesson 3, rendered from the light. A fragment is in shadow if it is farther from the
  light than the stored depth.

**Procedural textures** compute the value from $(u, v)$ (or from the 3D position) with a formula
instead of reading an image. Ken Perlin's **noise** (1985), a smooth random function, made marble,
wood, clouds and terrain possible at any resolution with no stored image; he received a technical
Academy Award for it. The simplest relative, **value noise**, puts random numbers on an integer
lattice and interpolates smoothly between them. You will write it in an exercise.

:::warning Common mistakes
1. **Off-by-half texel.** Texel centres are at $(j + 0.5)/W$. Using $uW$ instead of $uW - 0.5$ for
   bilinear filtering shifts the texture by half a texel and blurs edges asymmetrically.
2. **An upside-down texture.** $v = 0$ may be the top or the bottom row depending on the API and the
   image loader. If text in a texture is mirrored or flipped, check the $v$ convention first.
3. **Forgetting to wrap the neighbours.** Bilinear filtering's second column and row must be
   wrapped (or clamped) too, or tiles show seams and the code reads past the array.
4. **No mipmaps on minified textures.** Moiré and sparkle on distant surfaces almost always mean
   mipmaps are missing or the mip level is computed wrongly.
5. **Mipmapping a texture that holds data.** Averaging normals shortens them (renormalise), and
   averaging depths or IDs can create values that exist nowhere in the scene.
6. **Affine interpolation under perspective.** Texture coordinates must be interpolated as
   $u/w$ and $1/w$.
:::

:::quiz Quick check
- q: "A 256 × 256 texture is sampled with u = 0.5, v = 0.25 using nearest filtering, u across columns and v down rows. Which texel is read (row, column)?"
  options: ["(64, 128)", "(128, 64)", "(63, 127)", "(64, 127)"]
  answer: A
  solution: |
    1. Column = floor(u · W) = floor(0.5 · 256) = 128.
    2. Row = floor(v · H) = floor(0.25 · 256) = 64.
    3. So texel **(row 64, column 128)**. B swaps row and column. C and D subtract 1 or 0.5 by confusing the texel-centre offset (used for bilinear filtering) with the nearest lookup.
- q: "The texture coordinate u = 2.3 is used with each wrap mode. Which results are right? Select all that apply."
  type: multi
  options: ["repeat gives 0.3", "clamp gives 1", "mirrored repeat gives 0.3", "repeat gives 0.7"]
  answer: [A, B, C]
  solution: |
    1. Repeat keeps the fractional part: 2.3 − 2 = 0.3, so A is right and D is wrong.
    2. Clamp limits to [0, 1]: 1 (B).
    3. Mirrored repeat runs forwards on even tiles (0 to 1, 2 to 3, ...) and backwards on odd ones. 2.3 lies in the even tile from 2 to 3, so it goes forwards: 0.3 (C). In the odd tile, 1.3 would give 0.7.
- q: "A pixel's footprint covers about 16 texels across. Which mipmap level should be read?"
  options: ["Level 16", "Level 4", "Level 2", "Level 0"]
  answer: B
  solution: |
    1. Level λ halves the resolution λ times, so each of its texels averages 2^λ original texels across.
    2. We need 2^λ = 16, so λ = log2 16 = **4**.
    3. A uses the footprint itself. C uses its square root. D reads the full-resolution texture, which is what causes aliasing.
- q: "How much extra memory does a full mipmap pyramid need, compared with the original texture alone?"
  options: ["About one third more", "Twice as much", "About one half more", "Nothing; it is computed on the fly"]
  answer: A
  solution: |
    1. Each level has a quarter of the texels of the one before: 1 + 1/4 + 1/16 + ... = 4/3.
    2. So the pyramid is 4/3 of the original: **one third more**.
    3. B and C overestimate; D is wrong because mipmaps are precomputed exactly so that sampling is cheap.
:::

## Exercises

:::exercise [easy] Wrap modes
Write `wrap_repeat(u)`, `wrap_clamp(u)` and `wrap_mirror(u)` that work element-wise on NumPy arrays.

```python starter
import numpy as np

def wrap_repeat(u):
    pass

def wrap_clamp(u):
    pass

def wrap_mirror(u):
    pass
```

```python tests
import numpy as np
u = np.array([-1.25, -0.25, 0.0, 0.25, 1.25, 2.6])
assert np.allclose(wrap_repeat(u), [0.75, 0.75, 0, 0.25, 0.25, 0.6])
assert np.allclose(wrap_clamp(u), [0, 0, 0, 0.25, 1, 1])
assert np.allclose(wrap_mirror(u), [0.75, 0.25, 0, 0.25, 0.75, 0.6])
assert np.all((wrap_mirror(np.linspace(-5, 5, 101)) >= 0) & (wrap_mirror(np.linspace(-5, 5, 101)) <= 1))
```

:::solution
```python
import numpy as np

def wrap_repeat(u):
    u = np.asarray(u, dtype=float)
    return u - np.floor(u)

def wrap_clamp(u):
    return np.clip(np.asarray(u, dtype=float), 0.0, 1.0)

def wrap_mirror(u):
    u = np.asarray(u, dtype=float)
    return 1 - np.abs(np.mod(u, 2) - 1)
```
`u - np.floor(u)` keeps the fractional part and, unlike `u % 1` in some languages, is correct for
negative numbers: $-0.25 - (-1) = 0.75$. For the mirror, `np.mod(u, 2)` folds every pair of tiles
into $[0, 2)$; the expression $1 - |m - 1|$ goes up from 0 to 1 and back down, a triangle wave.
:::
:::

:::exercise [easy] Nearest sampling with repeat
Write `sample_nearest(tex, u, v)` for a texture of shape `(H, W)` or `(H, W, C)` and **arrays** `u`,
`v` of any (matching) shape, using repeat wrapping, with $u$ across the columns and $v$ down the rows.

```python starter
import numpy as np

def sample_nearest(tex, u, v):
    pass
```

```python tests
import numpy as np
tex = np.arange(12.0).reshape(3, 4)          # rows 0..2, columns 0..3
assert sample_nearest(tex, np.array(0.0), np.array(0.0)) == 0
assert sample_nearest(tex, np.array(0.3), np.array(0.5)) == tex[1, 1]
assert sample_nearest(tex, np.array(0.99), np.array(0.99)) == tex[2, 3]
assert sample_nearest(tex, np.array(1.3), np.array(-0.5)) == tex[1, 1], "repeat wrapping: (1.3, -0.5) is (0.3, 0.5)"
rgb = np.zeros((2, 2, 3)); rgb[1, 0] = [1, 2, 3]
out = sample_nearest(rgb, np.array([[0.1, 0.6]]), np.array([[0.9, 0.9]]))
assert out.shape == (1, 2, 3) and np.allclose(out[0, 0], [1, 2, 3])
```

:::solution
```python
import numpy as np

def sample_nearest(tex, u, v):
    H, W = tex.shape[:2]
    u = np.asarray(u, dtype=float); v = np.asarray(v, dtype=float)
    j = np.floor((u - np.floor(u)) * W).astype(int) % W
    i = np.floor((v - np.floor(v)) * H).astype(int) % H
    return tex[i, j]
```
Wrap first, then scale to texels and take the floor. The extra `% W` guards against a wrapped value
that rounds to exactly 1.0. Indexing with two integer arrays (`tex[i, j]`, NumPy's "fancy
indexing") returns one texel per element and keeps any colour channels, so the same function works
for a single sample or a whole image of them.
:::
:::

:::exercise [medium] Bilinear sampling with repeat
Write `sample_bilinear(tex, u, v)` for a greyscale texture `(H, W)` and arrays `u`, `v`, using the
formula in the lesson with **repeat** wrapping for all four texels.

```python starter
import numpy as np

def sample_bilinear(tex, u, v):
    pass
```

```python tests
import numpy as np
tex = np.array([[0.0, 1.0], [1.0, 1.0]])
assert np.isclose(sample_bilinear(tex, np.array(0.5), np.array(0.5)), 0.75)
assert np.isclose(sample_bilinear(tex, np.array(0.375), np.array(0.25)), 0.25)
assert np.isclose(sample_bilinear(tex, np.array(0.25), np.array(0.25)), 0.0), "texel centres return the texel"
assert np.isclose(sample_bilinear(tex, np.array(0.0), np.array(0.25)), 0.5), "at u = 0 we are halfway between the last and first columns"
big = np.random.default_rng(1).random((8, 8))
uu, vv = np.meshgrid(np.linspace(-1, 2, 7), np.linspace(-1, 2, 5))
assert np.allclose(sample_bilinear(big, uu, vv), sample_bilinear(big, uu + 3, vv - 2)), "repeat wrapping"
```

:::hint
Compute `x = u * W - 0.5`, `j0 = np.floor(x).astype(int)`, `fx = x - j0`, and the same for y. Index
with `tex[i % H, j % W]` for all four neighbours: the modulo wraps both negative and too-large
indices.
:::

:::solution
```python
import numpy as np

def sample_bilinear(tex, u, v):
    H, W = tex.shape
    x = np.asarray(u, dtype=float) * W - 0.5
    y = np.asarray(v, dtype=float) * H - 0.5
    j0 = np.floor(x).astype(int); i0 = np.floor(y).astype(int)
    fx = x - j0; fy = y - i0
    T = lambda i, j: tex[i % H, j % W]
    return ((1 - fx) * (1 - fy) * T(i0, j0) + fx * (1 - fy) * T(i0, j0 + 1)
            + (1 - fx) * fy * T(i0 + 1, j0) + fx * fy * T(i0 + 1, j0 + 1))
```
Python's `%` returns a non-negative result for a positive divisor, so `-1 % W` is `W - 1`: the
left neighbour of column 0 is the last column, exactly what repeat wrapping means. At $u = 0$ the
sample point $x = -0.5$ lies halfway between the centres of the last column and the first, so
the result is the average of 1 and 0 in row 0.
:::
:::

:::exercise [medium] Build a mipmap pyramid
Write `build_mipmaps(tex)` for a square greyscale texture whose side is a power of two. Return the
list of levels from the original down to $1 \times 1$, each made by averaging $2 \times 2$ blocks of the
previous one.

```python starter
import numpy as np

def build_mipmaps(tex):
    pass
```

```python tests
import numpy as np
tex = np.random.default_rng(0).random((32, 32))
m = build_mipmaps(tex)
assert [a.shape[0] for a in m] == [32, 16, 8, 4, 2, 1], "6 levels for a 32 x 32 texture"
assert np.allclose(m[0], tex)
assert np.isclose(m[-1][0, 0], tex.mean()), "the last level is the average of the whole texture"
assert np.isclose(m[1][0, 0], tex[:2, :2].mean())
assert np.isclose(sum(a.size for a in m) / tex.size, 1365 / 1024), "about 4/3 of the memory"
```

:::solution
```python
import numpy as np

def build_mipmaps(tex):
    levels = [np.asarray(tex, dtype=float)]
    while levels[-1].shape[0] > 1:
        t = levels[-1]
        levels.append(0.25 * (t[0::2, 0::2] + t[1::2, 0::2] + t[0::2, 1::2] + t[1::2, 1::2]))
    return levels
```
The four slices `t[0::2, 0::2]` and so on pick the top-left, bottom-left, top-right and bottom-right
texel of every $2\times 2$ block, so their average is the box filter. Each level is the average of
averages of equal-sized blocks, so the last one is the mean of the whole texture. The level count
is $\log_2 32 + 1 = 6$, and the memory is $1 + \tfrac14 + \dots$ of the original, approaching
$\tfrac43$. Real mipmap generators use better filters than a box, and should average **linear**
values for colour textures (lesson 1).
:::
:::

:::exercise [medium] Spherical texture coordinates
A common way to texture a sphere is **equirectangular** mapping: longitude becomes $u$ and
latitude becomes $v$. For a unit direction $\mathbf{d} = (x, y, z)$ with $y$ up, write `sphere_uv(d)`
returning $u = \tfrac12 + \tfrac{\operatorname{atan2}(x, z)}{2\pi}$ and $v = \tfrac{\arccos y}{\pi}$
(so $v = 0$ at the north pole). Accept arrays of shape `(..., 3)` and return a tuple `(u, v)`.

```python starter
import numpy as np

def sphere_uv(d):
    pass
```

```python tests
import numpy as np
u, v = sphere_uv(np.array([0, 1.0, 0]))
assert np.isclose(v, 0), "north pole has v = 0"
u, v = sphere_uv(np.array([0, 0, 1.0]))
assert np.isclose(u, 0.5) and np.isclose(v, 0.5), "the point facing +z is the centre of the map"
u, v = sphere_uv(np.array([1.0, 0, 0]))
assert np.isclose(u, 0.75) and np.isclose(v, 0.5), "a quarter turn east"
D = np.array([[0, -1.0, 0], [0, 0, -1.0]])
u, v = sphere_uv(D)
assert u.shape == (2,) and np.isclose(v[0], 1) and np.isclose(u[1] % 1, 0), "south pole v = 1; -z sits on the seam u = 0 or 1"
```

:::solution
```python
import numpy as np

def sphere_uv(d):
    d = np.asarray(d, dtype=float)
    x, y, z = d[..., 0], d[..., 1], d[..., 2]
    u = 0.5 + np.arctan2(x, z) / (2 * np.pi)
    v = np.arccos(np.clip(y, -1, 1)) / np.pi
    return u, v
```
`atan2` returns the full angle in $(-\pi, \pi]$, unlike `arctan(x / z)`, which loses the quadrant;
dividing by $2\pi$ and adding a half maps it to $[0, 1]$. The clip protects `arccos` from values a
hair above 1 caused by rounding. Two weaknesses of this mapping are visible in the tests: a
**seam** where $u$ jumps from 1 back to 0 (here along $-z$), which breaks mip level selection
unless handled, and texels squeezed together near the poles. Cube maps avoid both.
:::
:::

:::exercise [hard] Choosing the mip level
Write `mip_level(dudx, dvdx, dudy, dvdy, W, H, n_levels)` returning $\lambda = \log_2\rho$ with $\rho$
the footprint formula from the lesson, clamped to $[0, n_{\text{levels}} - 1]$. Then write
`trilinear_weights(lam)` returning `(lo, hi, f)`: the two levels to blend and the weight of the
higher one. Both must work element-wise on arrays.

```python starter
import numpy as np

def mip_level(dudx, dvdx, dudy, dvdy, W, H, n_levels):
    pass

def trilinear_weights(lam):
    pass
```

```python tests
import numpy as np
assert np.isclose(mip_level(1 / 256, 0, 0, 1 / 256, 256, 256, 9), 0), "one texel per pixel: level 0"
assert np.isclose(mip_level(16 / 256, 0, 0, 16 / 256, 256, 256, 9), 4), "16 texels per pixel: level 4"
assert np.isclose(mip_level(0.25 / 256, 0, 0, 0.25 / 256, 256, 256, 9), 0), "magnification clamps to 0"
assert np.isclose(mip_level(2 / 256, 0, 0, 8 / 256, 256, 256, 9), 3), "the larger footprint wins"
assert np.isclose(mip_level(3 / 256, 4 / 256, 0, 0, 256, 256, 9), np.log2(5)), "lengths, not sums"
assert np.isclose(mip_level(1.0, 1.0, 1.0, 1.0, 256, 256, 9), 8), "clamped to the last level"
lo, hi, f = trilinear_weights(np.array([0.0, 2.25, 8.0]))
assert list(lo) == [0, 2, 8] and np.allclose(f, [0, 0.25, 0])
assert list(hi) == [1, 3, 9] or list(hi) == [1, 3, 8]
```

:::hint
`rho = np.maximum(np.hypot(dudx * W, dvdx * H), np.hypot(dudy * W, dvdy * H))`. Guard the logarithm
against zero with `np.maximum(rho, 1e-12)`, then clip. For the weights, `lo = np.floor(lam).astype(int)`,
`hi = lo + 1`, `f = lam - lo`.
:::

:::solution
```python
import numpy as np

def mip_level(dudx, dvdx, dudy, dvdy, W, H, n_levels):
    rho = np.maximum(np.hypot(np.asarray(dudx) * W, np.asarray(dvdx) * H),
                     np.hypot(np.asarray(dudy) * W, np.asarray(dvdy) * H))
    lam = np.log2(np.maximum(rho, 1e-12))
    return np.clip(lam, 0, n_levels - 1)

def trilinear_weights(lam):
    lam = np.asarray(lam, dtype=float)
    lo = np.floor(lam).astype(int)
    return lo, lo + 1, lam - lo
```
Multiplying the derivatives by the texture size converts "change in $u$ per pixel" into "texels per
pixel". The two hypotenuses are the lengths of the pixel's footprint along the screen's x and y
directions; taking the larger one errs on the side of blurring rather than aliasing (which is
exactly what anisotropic filtering improves on). Magnification gives $\rho < 1$ and a negative
$\lambda$, clamped to level 0 where bilinear filtering takes over. When `lam` is a whole number
`f` is 0, so the `hi` level gets no weight and it does not matter that it may not exist; a real
sampler clamps it.
:::
:::

:::exercise [hard] Value noise
Write `value_noise(x, y, grid)` where `grid` is a 2D array of random values on an integer lattice
(`grid[i, j]` is the value at the point $x = j$, $y = i$). For arrays `x`, `y` (with
$0 \le x < $ columns $- 1$ and $0 \le y <$ rows $- 1$), return the value interpolated between the four
surrounding lattice values like bilinear filtering, **but** with the fractional parts passed through
the **smoothstep** $s(t) = 3t^2 - 2t^3$ first, so the result has no visible creases at the lattice
lines.

```python starter
import numpy as np

def value_noise(x, y, grid):
    pass
```

```python tests
import numpy as np
g = np.random.default_rng(7).random((5, 6))
assert np.isclose(value_noise(np.array(2.0), np.array(3.0), g), g[3, 2]), "lattice points return the lattice value"
assert np.isclose(value_noise(np.array(1.5), np.array(1.0), g), (g[1, 1] + g[1, 2]) / 2), "smoothstep(0.5) = 0.5"
x = np.linspace(0, 4.999, 400); y = np.full_like(x, 2.3)
n = value_noise(x, y, g)
assert n.min() >= g.min() - 1e-12 and n.max() <= g.max() + 1e-12, "never outside the lattice values"
slope = np.diff(n) / np.diff(x)
assert np.max(np.abs(np.diff(slope))) < 0.05, "smooth: no sudden change of slope at the lattice lines"
assert np.isclose(value_noise(np.array(0.25), np.array(0.0), g), g[0, 0] + (g[0, 1] - g[0, 0]) * (3 * 0.25**2 - 2 * 0.25**3))
```

:::hint
It is bilinear interpolation with `fx` and `fy` replaced by `s(fx)` and `s(fy)`. The smoothstep has
zero slope at $t = 0$ and $t = 1$, so the noise has zero slope at every lattice line from both sides:
that removes the creases plain bilinear interpolation leaves.
:::

:::solution
```python
import numpy as np

def value_noise(x, y, grid):
    x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
    j0 = np.floor(x).astype(int); i0 = np.floor(y).astype(int)
    s = lambda t: t * t * (3 - 2 * t)
    sx, sy = s(x - j0), s(y - i0)
    top = grid[i0, j0] * (1 - sx) + grid[i0, j0 + 1] * sx
    bottom = grid[i0 + 1, j0] * (1 - sx) + grid[i0 + 1, j0 + 1] * sx
    return top * (1 - sy) + bottom * sy
```
The result is a weighted average of four lattice values with non-negative weights, so it never
leaves their range. Plain bilinear interpolation is continuous but its slope jumps at each lattice
line, which the eye sees as a grid of creases. The smoothstep makes the slope zero at both ends of
each cell, so slopes match across cell boundaries. Summing several **octaves** of noise, each at
twice the frequency and half the amplitude, gives **fractal noise**, the basis of procedural
clouds, terrain and marble. Perlin's gradient noise improves on value noise by storing random
*gradients* at the lattice points, which removes the blocky look value noise still has.
:::
:::

:::summary
- **Texture mapping** glues an image onto a surface: vertices carry **texture coordinates** $(u, v)$ in the unit square, which are interpolated (perspective-correctly) and used to **sample** the texture.
- **Nearest** filtering reads one texel; **bilinear** blends the four texels around the sample, with texel centres at $(j + 0.5)/W$.
- **Wrap modes** (repeat, clamp, mirror) define the texture outside $[0, 1]$; bilinear neighbours must be wrapped too.
- **Minified** textures alias into moiré. **Mipmaps** precompute averaged half-size copies (one third more memory); the level is $\log_2$ of the pixel's footprint in texels, found from the derivatives of $(u, v)$; **trilinear** filtering blends two levels, **anisotropic** filtering handles stretched footprints.
- Affine interpolation of $(u, v)$ under perspective warps textures; interpolate $u/w$ and $1/w$.
- Textures also store data (normal, roughness, environment and shadow maps) or are computed procedurally (noise).
:::
