---
title: "Shading and lighting"
minutes: 90
objectives:
  - "Describe a lighting set-up with unit vectors N, L, V and light types (directional, point, ambient)"
  - "Compute Lambertian diffuse and Phong or Blinn-Phong specular reflection"
  - "Compare flat, Gouraud and Phong shading and explain what each misses"
  - "Explain energy conservation, the Fresnel effect and the ideas behind physically based shading"
  - "Take a high-dynamic-range result to the screen with tone mapping and sRGB encoding"
---

Fill a circle with a single orange and you have a flat orange disc. Make its centre a little
brighter and its rim darker, add a small white spot near the top left, and the same circle
becomes a ball sitting under a lamp. Nothing about the geometry changed; only the colours did.
Your brain reads the third dimension from how brightness varies across a surface, and the rules
that produce those variations are called **shading**. This lesson develops them from one physical
fact about light hitting a surface at an angle, up to the "physically based" models used by
modern film and game renderers, and you will render lit spheres in NumPy as you go.

## The geometry of lighting

Shading a point on a surface needs a few **unit vectors**, all pointing *away* from the point:

```text
              N (surface normal)
        L     ^     V
         \    |    /         L: towards the light
          \   |   /          V: towards the viewer (the eye)
           \  |  /           R: L mirrored about N
            \ | /            H: halfway between L and V
   ==========\|/==========   (the surface)
```

* $\mathbf{N}$, the **normal**: perpendicular to the surface (lesson 2 showed how to transform it).
* $\mathbf{L}$, the **light vector**: from the point towards the light.
* $\mathbf{V}$, the **view vector**: from the point towards the eye.

Normalise every one of them. All the formulas below use dot products such as $\mathbf{N}\cdot\mathbf{L}$
as cosines of angles, which is only true for unit vectors.

Lights come in a few standard kinds:

| Light | Direction $\mathbf{L}$ | Strength at the point |
|---|---|---|
| **Directional** (the sun) | the same everywhere | constant |
| **Point** (a bulb) at position $\mathbf{q}$ | $(\mathbf{q} - \mathbf{p}) / \lVert\mathbf{q} - \mathbf{p}\rVert$ | $I / d^2$, with $d = \lVert\mathbf{q} - \mathbf{p}\rVert$ |
| **Spot** | like a point light | also fades outside a cone |
| **Ambient** | none | a constant, standing in for light bounced around the room |

The $1/d^2$ fall-off is the **inverse-square law**: the light from a point spreads over a sphere
whose area grows as $4\pi d^2$, so at twice the distance the same power covers four times the area.

## Diffuse reflection: Lambert's cosine law

A matte surface (paper, chalk, unpolished wood) scatters the light it receives equally in all
directions. How bright it looks then depends only on how much light *arrives* per unit area. A beam
of light with cross-section $A$ hitting a surface head-on covers an area $A$; tilted by an angle
$\theta$ from the normal, the same beam is smeared over an area $A/\cos\theta$, so each unit of
surface receives a factor $\cos\theta$ less. This is **Lambert's cosine law**, and a surface obeying
it is **Lambertian**. The diffuse term is

$$
C_{\text{diffuse}} = \mathbf{k}_d \odot \mathbf{c}_{\text{light}}\, \max(0,\ \mathbf{N}\cdot\mathbf{L}),
$$

where $\mathbf{k}_d$ is the surface's **diffuse colour** (its **albedo**, the fraction of each
primary it reflects), $\mathbf{c}_{\text{light}}$ the light's colour and intensity, and $\odot$ the
component-wise product from lesson 1. The `max` clamps away negative cosines: a point facing away
from the light receives nothing (it does not receive "negative light"). Note that the diffuse term
does not depend on $\mathbf{V}$: a matte surface looks the same from every angle.

The quickest way to see shading is a sphere seen from far away (an **orthographic** view, with
$\mathbf{V} = (0, 0, 1)$ everywhere). For a unit sphere centred at the origin, the point in front of
image position $(x, y)$ is $(x, y, \sqrt{1 - x^2 - y^2})$, and since the sphere has radius 1, that
point *is* its own normal. No triangles needed:

```python run
import numpy as np
import matplotlib.pyplot as plt

def sphere(W):
    """Per-pixel unit normals of a unit sphere filling a W x W image, and the mask of hits."""
    j = (np.arange(W) + 0.5) / W * 2 - 1
    x, y = np.meshgrid(j, -j)                     # y up in the scene, row 0 at the top
    r2 = x ** 2 + y ** 2
    mask = r2 < 1
    N = np.dstack([x, y, np.sqrt(np.clip(1 - r2, 0, None))])
    return N, mask

def normalise(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

N, mask = sphere(200)
L = normalise(np.array([-1.0, 1.0, 1.0]))      # light from top left, in front
kd = np.array([1.0, 0.5, 0.1])                 # orange albedo
diffuse = kd * np.clip(N @ L, 0, None)[..., None]
img = np.where(mask[..., None], diffuse, 0.0)
print("brightest:", img.max().round(3), " fraction of the sphere in shadow:",
      round(float(((N @ L) <= 0)[mask].mean()), 3))
plt.imshow(np.clip(img, 0, 1) ** (1 / 2.2)); plt.axis("off"); plt.title("Lambertian sphere")
```

(The `** (1 / 2.2)` is an approximate sRGB encode for display; we compute in linear light, as
lesson 1 insisted.) The dark side is completely black, which real photographs almost never show:
in a real room, light bounces off walls and fills the shadows. Simple renderers fake this with a
small **ambient** term $\mathbf{k}_a \odot \mathbf{c}_{\text{ambient}}$ added everywhere. Lesson 6 shows
how ray tracing computes that bounced light properly.

## Specular reflection: Phong and Blinn-Phong

Shiny surfaces (plastic, polished metal, wet skin) show **highlights**: bright spots where the
light is reflected almost like a mirror towards the eye. A perfect mirror reflects $\mathbf{L}$ about
the normal into

$$
\mathbf{R} = 2(\mathbf{N}\cdot\mathbf{L})\,\mathbf{N} - \mathbf{L}.
$$

Bui Tuong Phong's 1975 model says a glossy surface reflects most strongly along $\mathbf{R}$ and
falls off as the view direction moves away from it, as a power of the cosine:

$$
C_{\text{specular}} = \mathbf{k}_s \odot \mathbf{c}_{\text{light}}\, \max(0,\ \mathbf{R}\cdot\mathbf{V})^{\,s}.
$$

The **shininess** exponent $s$ controls the size of the highlight: about 5 for a dull rubber, 50 for
plastic, several hundred for polished metal. $\mathbf{k}_s$ is the **specular colour**: white for
plastics and paints (the highlight shows the light's colour), tinted for metals (gold's highlight
is gold).

Jim Blinn's 1977 variant replaces $\mathbf{R}\cdot\mathbf{V}$ with $\mathbf{N}\cdot\mathbf{H}$, using the
**half vector**

$$
\mathbf{H} = \frac{\mathbf{L} + \mathbf{V}}{\lVert \mathbf{L} + \mathbf{V} \rVert}.
$$

$\mathbf{H}$ is the normal a tiny mirror would need to bounce $\mathbf{L}$ exactly into $\mathbf{V}$, so
$\mathbf{N}\cdot\mathbf{H}$ asks "how close is this surface to being such a mirror?". **Blinn-Phong**
is cheaper (no reflection vector), behaves better at grazing angles, and was the fixed-function
lighting model of OpenGL and Direct3D for two decades. Its highlights are wider than Phong's for
the same exponent; multiplying $s$ by about 4 gives a similar look. The complete classic model is

$$
C = \mathbf{k}_a \odot \mathbf{c}_a + \sum_{\text{lights}} \mathbf{c}_{\text{light}} \odot \Big( \mathbf{k}_d \max(0, \mathbf{N}\cdot\mathbf{L}) + \mathbf{k}_s \max(0, \mathbf{N}\cdot\mathbf{H})^s \Big).
$$

Light from several lights simply adds, because light is linear.

```python run
import numpy as np
import matplotlib.pyplot as plt

def sphere(W):
    j = (np.arange(W) + 0.5) / W * 2 - 1
    x, y = np.meshgrid(j, -j)
    r2 = x ** 2 + y ** 2
    return np.dstack([x, y, np.sqrt(np.clip(1 - r2, 0, None))]), r2 < 1

def normalise(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

def blinn_phong(N, L, V, kd, ks, s, light=1.0, ambient=0.05):
    H = normalise(L + V)
    diff = np.clip(N @ L, 0, None)[..., None]
    spec = (np.clip(N @ H, 0, None) ** s)[..., None] * (diff > 0)   # no highlight on the dark side
    return ambient * kd + light * (kd * diff + ks * spec)

N, mask = sphere(160)
L, V = normalise(np.array([-1.0, 1.0, 1.0])), np.array([0.0, 0.0, 1.0])
fig, axes = plt.subplots(1, 4, figsize=(12, 3.2))
for ax, s in zip(axes, [5, 20, 80, 400]):
    img = blinn_phong(N, L, V, kd=np.array([0.1, 0.25, 0.8]), ks=np.array([0.6, 0.6, 0.6]), s=s)
    img = np.where(mask[..., None], img, 0)
    ax.imshow(np.clip(img, 0, 1) ** (1 / 2.2)); ax.set_title(f"shininess s = {s}"); ax.axis("off")
print("the highlight is centred where N = H:", np.round(normalise(L + V), 3))
```

:::example Shading one point by hand
**Problem.** A point has normal $\mathbf{N} = (0, 0, 1)$. The light is directional and white,
$\mathbf{c} = (1, 1, 1)$, arriving from direction $\mathbf{L} \propto (1, 0, 1)$; the viewer is straight
above, $\mathbf{V} = (0, 0, 1)$. The material has $\mathbf{k}_d = (0.8, 0.2, 0.2)$, $\mathbf{k}_s = 0.5$
(grey), $s = 32$, and an ambient term $0.1\,\mathbf{k}_d$. Find the Blinn-Phong colour.

**Plan.** Normalise, compute the two cosines, then assemble the three terms.

**Solution.**

1. $\mathbf{L} = (1, 0, 1)/\sqrt2 = (0.707, 0, 0.707)$, so $\mathbf{N}\cdot\mathbf{L} = 0.707$ (the light is $45°$ from the normal).
2. $\mathbf{L} + \mathbf{V} = (0.707, 0, 1.707)$, length $1.848$, so $\mathbf{H} = (0.383, 0, 0.924)$ and $\mathbf{N}\cdot\mathbf{H} = 0.924 = \cos 22.5°$.
3. Specular factor: $0.924^{32} \approx 0.079$, times $k_s = 0.5$ gives $0.040$ in each channel.
4. Diffuse: $0.707 \times (0.8, 0.2, 0.2) = (0.566, 0.141, 0.141)$. Ambient: $(0.08, 0.02, 0.02)$.
5. Total: $(0.686, 0.201, 0.201)$.

```python run
import numpy as np
N = np.array([0, 0, 1.0]); V = np.array([0, 0, 1.0])
L = np.array([1, 0, 1.0]); L /= np.linalg.norm(L)
H = (L + V) / np.linalg.norm(L + V)
kd, ks, s = np.array([0.8, 0.2, 0.2]), 0.5, 32
colour = 0.1 * kd + kd * max(0, N @ L) + ks * max(0, N @ H) ** s
print("N.L =", round(N @ L, 3), " N.H =", round(N @ H, 3), " colour =", np.round(colour, 3))
```

**Check.** The highlight contributes only 4%: the viewer is $45°$ away from the mirror direction,
and with $s = 32$ the lobe has fallen to under 8% of its peak. Halve the angle between $\mathbf{V}$ and
the mirror direction and it would be far brighter. The result is still a dark red in linear light;
encoded for display it becomes roughly $(0.84, 0.48, 0.48)$.
:::

## Where to evaluate: flat, Gouraud and Phong shading

A mesh is made of flat triangles, but we usually want it to look smoothly curved. Each vertex stores
a normal averaged from the faces around it, and the question is where to evaluate the lighting:

* **Flat shading**: once per triangle, with the face normal. Cheap; every facet is visible.
* **Gouraud shading** (Henri Gouraud, 1971): once per **vertex**, then interpolate the resulting
  *colours* across the triangle with barycentric coordinates. Smooth, and cheap because lighting
  runs only at vertices. But a highlight that falls inside a triangle, away from every vertex, is
  simply missed, and highlights that hit a vertex smear into star shapes along the edges.
* **Phong shading** (not to be confused with the Phong *reflection model*): interpolate the
  *normals* across the triangle, renormalise, and evaluate the lighting at every pixel. Correct
  highlights at the cost of lighting every pixel. This is what every modern renderer does, in the
  fragment shader (lesson 7).

:::example Gouraud misses the highlight
**Problem.** Light a sphere using lighting computed only on a coarse $9 \times 9$ grid of vertices
(Gouraud), and compare with per-pixel lighting (Phong shading) and with flat shading.

**Plan.** Evaluate Blinn-Phong at the coarse vertices. Upsample the *colours* bilinearly for
Gouraud and by nearest neighbour for flat. Evaluate per pixel for Phong shading. Compare the peak
brightness of the highlight.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import zoom

def sphere(W):
    j = (np.arange(W) + 0.5) / W * 2 - 1
    x, y = np.meshgrid(j, -j)
    r2 = x ** 2 + y ** 2
    return np.dstack([x, y, np.sqrt(np.clip(1 - r2, 0, None))]), r2 < 1

def shade(N):
    L = np.array([-0.3, 0.3, 1.0]); L /= np.linalg.norm(L)
    H = L + [0, 0, 1.0]; H /= np.linalg.norm(H)
    d = np.clip(N @ L, 0, None)
    return 0.05 + 0.6 * d + 0.9 * np.clip(N @ H, 0, None) ** 150

W, coarse = 144, 9
N_fine, mask = sphere(W)
N_coarse, _ = sphere(coarse)
vertex_colours = shade(N_coarse)                                # lighting at 81 "vertices" only
gouraud = zoom(vertex_colours, W / coarse, order=1)             # interpolate colours
flat = zoom(vertex_colours, W / coarse, order=0)                # one colour per cell
phong = shade(N_fine)                                           # lighting at every pixel

fig, axes = plt.subplots(1, 3, figsize=(10, 3.4))
for ax, img, t in zip(axes, [flat, gouraud, phong], ["flat", "Gouraud", "Phong shading"]):
    ax.imshow(np.where(mask, np.clip(img, 0, 1), 0) ** (1 / 2.2), cmap="gray", vmin=0, vmax=1)
    ax.set_title(f"{t}: peak {np.where(mask, img, 0).max():.2f}"); ax.axis("off")
```

**Check.** The per-pixel version reaches a peak of about $1.5$ (a highlight brighter than the
display can show, which the next sections handle). The Gouraud version peaks below 1, because the
true peak lies between vertices and colour interpolation can never exceed the brightest vertex.
Its highlight is a blurry diamond following the grid. Move the light a little and the Gouraud
highlight jumps from vertex to vertex while the Phong one glides smoothly.
:::

## Towards physically based shading

Blinn-Phong is an empirical recipe, and it breaks physics in two visible ways. First, it does not
**conserve energy**: raise the shininess and the highlight gets narrower *without* getting brighter,
so a polished surface reflects less total light than a dull one, which is backwards. Normalising the
lobe fixes this; for Blinn-Phong the factor $\tfrac{s + 8}{8\pi}$ makes the total reflected energy
independent of $s$, so tight highlights are correspondingly brighter. Second, it ignores the
**Fresnel effect**.

The **Fresnel effect** is why a lake reflects the sky strongly when you look across it but lets you
see the bottom when you look straight down. The fraction of light a smooth surface reflects depends
on the angle: for glass or water about 4% at normal incidence, rising to 100% at grazing angles.
Augustin-Jean Fresnel's equations give it exactly; Christophe Schlick's 1994 approximation is used
almost everywhere:

$$
F(\theta) \approx F_0 + (1 - F_0)(1 - \cos\theta)^5, \qquad F_0 = \left(\frac{n_1 - n_2}{n_1 + n_2}\right)^2,
$$

where $\theta$ is the angle between the incoming light and the normal and $n_1, n_2$ are the
**refractive indices** on either side (air $\approx 1$, water $1.33$, glass $\approx 1.5$, so
$F_0 = 0.04$ for glass).

```python run
import numpy as np
import matplotlib.pyplot as plt

def schlick(cos_t, f0):
    return f0 + (1 - f0) * (1 - cos_t) ** 5

angles = np.linspace(0, 90, 200)
for name, f0 in [("glass / plastic (F0 = 0.04)", 0.04), ("water (F0 = 0.02)", 0.02), ("gold, green channel (F0 ~ 0.78)", 0.78)]:
    plt.plot(angles, schlick(np.cos(np.radians(angles)), f0), label=name)
plt.xlabel("angle from the normal (degrees)"); plt.ylabel("fraction reflected")
plt.legend(); plt.title("Schlick's Fresnel approximation")
print("glass at 0, 60, 80, 89 degrees:", np.round(schlick(np.cos(np.radians([0, 60, 80, 89])), 0.04), 3))
```

**Physically based rendering** (PBR) models, now standard in film and games, combine these ideas
in a **microfacet** model. A rough surface is imagined as millions of tiny perfect mirrors with
randomly tilted normals. The specular reflection in direction $\mathbf{V}$ comes from the facets whose
normal equals $\mathbf{H}$, so it is a product of three factors (the Cook–Torrance form):

* $D(\mathbf{H})$, the **normal distribution**: what fraction of facets face along $\mathbf{H}$. A
  **roughness** parameter widens it, playing the role of $1/s$.
* $F$, the Fresnel term above, evaluated with $\mathbf{V}\cdot\mathbf{H}$.
* $G$, the **geometry** (shadowing and masking) term: facets hiding each other at grazing angles.

Artists then describe a material with a few physically meaningful numbers: a base colour, a
roughness, and whether it is a **metal** (metals have no diffuse term and a coloured $F_0$) or a
**dielectric** (insulators like plastic have a diffuse base colour and $F_0 \approx 0.04$). The book
*Physically Based Rendering* by Pharr, Jakob and Humphreys covers this in full depth.

## From light to pixels: tone mapping

Shading produces **linear, high-dynamic-range** (HDR) values. A highlight can easily be 5 or 50,
and a sunlit scene can be thousands of times brighter than a shadowed one. A display shows only
$[0, 1]$. Simply clipping turns every bright area into flat white. **Tone mapping** compresses the
range smoothly first. The simplest operator, from Erik Reinhard and colleagues (2002), is

$$
\ell_{\text{display}} = \frac{\ell}{1 + \ell},
$$

which is nearly linear for dark values and squeezes large values towards 1 without ever reaching
it. Film and game engines use more elaborate curves (with a "shoulder" and "toe" designed to look
like photographic film), plus an **exposure** multiplier applied first, like a camera's. The
order is always:

```text
shade in linear HDR  ->  multiply by exposure  ->  tone map to [0, 1]  ->  encode to sRGB  ->  bytes
```

:::warning Common mistakes
1. **Unnormalised vectors.** Interpolated normals are shorter than 1; $\mathbf{L}$ from a point light
   has length $d$. Dot products are then not cosines and the shading is wrong. Normalise after
   every interpolation and subtraction.
2. **Pointing $\mathbf{L}$ the wrong way.** By convention $\mathbf{L}$ points *towards* the light. A
   "light direction" in a scene file often points *from* the light; negate it.
3. **Forgetting the clamp.** Without $\max(0, \cdot)$ the dark side receives negative light, which
   subtracts from other lights and the ambient term.
4. **Highlights on the dark side.** $\mathbf{N}\cdot\mathbf{H}$ can be positive even where
   $\mathbf{N}\cdot\mathbf{L} \le 0$. Zero the specular term there.
5. **Lighting in sRGB, or clipping instead of tone mapping.** Shade in linear light; tone map, then
   encode once.
6. **Interpolating colours and expecting highlights.** Gouraud shading cannot show a highlight
   between vertices. Interpolate normals and light per pixel.
:::

:::quiz Quick check
- q: "For a Lambertian surface, the light arrives at 60° from the normal. Compared with head-on light of the same strength, how bright is the surface?"
  options: ["Half as bright", "About 87% as bright", "Equally bright, because matte surfaces scatter equally", "A quarter as bright"]
  answer: A
  solution: |
    1. Lambert's cosine law: brightness is proportional to cos θ = N·L.
    2. cos 60° = 0.5, so the surface is **half as bright**.
    3. B uses sin 60°. C confuses "scatters equally in all *outgoing* directions" (true) with "receives equally from all incoming directions" (false). D squares the cosine.
- q: "Which quantities change if the viewer moves but the light and surface stay still? Select all that apply."
  type: multi
  options: ["The Lambertian diffuse term", "The Blinn-Phong half vector H", "The Phong specular term", "The Fresnel factor evaluated with V·H"]
  answer: [B, C, D]
  solution: |
    1. The diffuse term uses only N and L, so it does not depend on the viewer: A is wrong.
    2. H is the normalised L + V, so it changes with V (B).
    3. Phong's specular uses R·V, which changes with V (C).
    4. V·H changes with V, so the Fresnel factor does too (D).
- q: "A mesh is rendered with Gouraud shading. A small, sharp highlight should appear in the middle of a large triangle. What do you see?"
  options: ["The highlight, slightly blurred", "No highlight at all, or only a faint one", "A highlight that is too bright", "The highlight, but in the wrong colour"]
  answer: B
  solution: |
    1. Gouraud shading evaluates lighting only at the vertices and interpolates the colours.
    2. If no vertex lies in the highlight, all three vertex colours are dull, and interpolation can never exceed the brightest of them.
    3. So the highlight is missing or faint: **B**. A describes Phong shading on a coarse image; C and D have no mechanism behind them.
- q: "What does Schlick's approximation give for glass (F0 = 0.04) at grazing incidence, θ = 90°?"
  options: ["0.04", "0.5", "1", "0"]
  answer: C
  solution: |
    1. At θ = 90°, cos θ = 0, so (1 − cos θ)^5 = 1.
    2. F = 0.04 + (1 − 0.04)·1 = **1**: at grazing angles every surface becomes a perfect mirror.
    3. A is the value at normal incidence. B and D have no basis in the formula.
:::

## Exercises

:::exercise [easy] The diffuse factor
Write `lambert(n, l)` returning $\max(0, \hat{\mathbf{n}}\cdot\hat{\mathbf{l}})$ for 3-vectors that are
**not** necessarily unit length.

```python starter
import numpy as np

def lambert(n, l):
    pass
```

```python tests
import numpy as np
assert np.isclose(lambert([0, 0, 2], [0, 0, 5]), 1.0), "normalise both vectors"
assert np.isclose(lambert([0, 0, 1], [1, 0, 1]), np.cos(np.pi / 4))
assert lambert([0, 0, 1], [0, 0, -1]) == 0, "light from behind gives 0, not -1"
assert np.isclose(lambert([0, 1, 0], [0, 1, np.sqrt(3)]), 0.5), "60 degrees gives one half"
```

:::solution
```python
import numpy as np

def lambert(n, l):
    n = np.asarray(n, dtype=float); l = np.asarray(l, dtype=float)
    return max(0.0, float(n @ l / (np.linalg.norm(n) * np.linalg.norm(l))))
```
Dividing the dot product by both lengths gives the cosine of the angle between them, which is the
fraction of light received per unit area. The clamp stops surfaces facing away from the light from
receiving negative light.
:::
:::

:::exercise [easy] Mirror reflection
Write `reflect(l, n)` returning the mirror reflection of the vector `l` about the unit normal `n`,
$\mathbf{R} = 2(\mathbf{n}\cdot\mathbf{l})\mathbf{n} - \mathbf{l}$, with `l` pointing **away** from the surface.

```python starter
import numpy as np

def reflect(l, n):
    pass
```

```python tests
import numpy as np
assert np.allclose(reflect([1, 0, 1], [0, 0, 1]), [-1, 0, 1]), "45 degrees in, 45 degrees out on the other side"
assert np.allclose(reflect([0, 0, 1], [0, 0, 1]), [0, 0, 1]), "head-on light goes straight back"
l = np.array([0.3, -0.5, 0.8]); n = np.array([0, 1.0, 0])
r = reflect(l, n)
assert np.isclose(np.linalg.norm(r), np.linalg.norm(l)), "reflection keeps length"
assert np.isclose(r @ n, l @ n), "the angle to the normal is preserved"
```

:::solution
```python
import numpy as np

def reflect(l, n):
    l = np.asarray(l, dtype=float); n = np.asarray(n, dtype=float)
    return 2 * (n @ l) * n - l
```
Split $\mathbf{l}$ into its part along the normal, $(\mathbf{n}\cdot\mathbf{l})\mathbf{n}$, and the rest. A
mirror keeps the normal part and reverses the tangential part:
$(\mathbf{n}\cdot\mathbf{l})\mathbf{n} - (\mathbf{l} - (\mathbf{n}\cdot\mathbf{l})\mathbf{n}) = 2(\mathbf{n}\cdot\mathbf{l})\mathbf{n} - \mathbf{l}$.
GLSL's built-in `reflect(I, N)` uses the opposite convention (incident vector pointing *towards*
the surface) and returns $\mathbf{I} - 2(\mathbf{N}\cdot\mathbf{I})\mathbf{N}$; the two differ by a sign.
:::
:::

:::exercise [medium] Blinn-Phong
Write `blinn_phong(n, l, v, kd, ks, s, light)` for one point and one light. All direction vectors
point away from the surface and may be unnormalised; `kd`, `ks` and `light` are RGB 3-vectors.
Return the RGB colour (diffuse plus specular, no ambient), with the specular term zero wherever
$\mathbf{N}\cdot\mathbf{L} \le 0$.

```python starter
import numpy as np

def blinn_phong(n, l, v, kd, ks, s, light):
    pass
```

```python tests
import numpy as np
c = blinn_phong([0, 0, 1], [1, 0, 1], [0, 0, 1], [0.8, 0.2, 0.2], [0.5, 0.5, 0.5], 32, [1, 1, 1])
assert np.allclose(c, [0.6054, 0.1811, 0.1811], atol=1e-3), "the worked example without its ambient term"
c = blinn_phong([0, 0, 1], [0, 0, 1], [0, 0, 1], [0.5, 0.5, 0.5], [1, 1, 1], 10, [2, 1, 0])
assert np.allclose(c, [3.0, 1.5, 0.0]), "mirror configuration: full diffuse plus full specular, times the light colour"
c = blinn_phong([0, 0, 1], [0, 0.2, -1], [0, 0.2, 1], [1, 1, 1], [1, 1, 1], 5, [1, 1, 1])
assert np.allclose(c, 0), "light behind the surface: no diffuse and no highlight"
```

:::hint
Normalise `n`, `l` and `v` first. `H = l + v`, normalised. If `n @ l <= 0` return zeros.
Otherwise return `light * (kd * (n @ l) + ks * max(0, n @ H) ** s)` with NumPy arrays.
:::

:::solution
```python
import numpy as np

def blinn_phong(n, l, v, kd, ks, s, light):
    unit = lambda a: np.asarray(a, dtype=float) / np.linalg.norm(a)
    n, l, v = unit(n), unit(l), unit(v)
    kd, ks, light = (np.asarray(a, dtype=float) for a in (kd, ks, light))
    ndl = n @ l
    if ndl <= 0:
        return np.zeros(3)
    h = unit(l + v)
    return light * (kd * ndl + ks * max(0.0, n @ h) ** s)
```
The light colour multiplies both terms component-wise, so a red light shows a red highlight even
on a white-specular plastic. In the mirror test $\mathbf{N} = \mathbf{L} = \mathbf{V}$, so both cosines are
1. Returning early when $\mathbf{N}\cdot\mathbf{L} \le 0$ avoids the "highlight on the dark side"
mistake.
:::
:::

:::exercise [medium] A point light
Write `point_light(p, n, q, intensity)` returning the scalar irradiance at surface point `p` with
unit normal `n`, from a point light at `q` with the given intensity: $\tfrac{I}{d^2}\max(0, \mathbf{n}\cdot\mathbf{L})$.
Make it work on arrays of many points at once: `p` and `n` may have shape `(..., 3)`.

```python starter
import numpy as np

def point_light(p, n, q, intensity):
    pass
```

```python tests
import numpy as np
assert np.isclose(point_light([0, 0, 0], [0, 0, 1], [0, 0, 2], 8), 2.0), "8 / 2^2, head on"
assert np.isclose(point_light([0, 0, 0], [0, 0, 1], [0, 0, 4], 8), 0.5), "twice as far: a quarter as bright"
assert np.isclose(point_light([0, 0, 0], [0, 0, 1], [3, 0, 3], 18), np.cos(np.pi / 4)), "18/18 times cos 45"
P = np.array([[0, 0, 0], [1, 0, 0], [0, 0, 5]], float); Nn = np.array([[0, 0, 1]] * 3, float)
out = point_light(P, Nn, [0, 0, 1], 1.0)
assert out.shape == (3,) and np.isclose(out[0], 1) and np.isclose(out[1], 0.5 ** 1.5) and out[2] == 0
```

:::hint
Compute `d = q - p` (broadcasts over the leading axes), its length with
`np.linalg.norm(d, axis=-1)`, the unit direction `d / dist[..., None]`, and the dot product with
`np.sum(n * L, axis=-1)`.
:::

:::solution
```python
import numpy as np

def point_light(p, n, q, intensity):
    d = np.asarray(q, dtype=float) - np.asarray(p, dtype=float)
    dist = np.linalg.norm(d, axis=-1)
    L = d / dist[..., None]
    cos = np.clip(np.sum(np.asarray(n, dtype=float) * L, axis=-1), 0, None)
    return intensity * cos / dist ** 2
```
Two effects multiply: the inverse-square fall-off and Lambert's cosine. For the point $(1, 0, 0)$ and
a light at $(0, 0, 1)$, $d^2 = 2$ and $\cos\theta = 1/\sqrt2$, giving $2^{-1.5}$. The point at
$(0, 0, 5)$ is above the light, which is behind its surface, so it gets nothing. Using
`axis=-1` everywhere makes the same code shade one point or a whole image of points.
:::
:::

:::exercise [hard] Exact Fresnel versus Schlick
For light going from a medium of index `n1` into one of index `n2`, write `fresnel(cos_i, n1, n2)`
returning the exact reflectance of **unpolarised** light,
$R = \tfrac12(R_s + R_p)$ with

$$
R_s = \left(\frac{n_1\cos\theta_i - n_2\cos\theta_t}{n_1\cos\theta_i + n_2\cos\theta_t}\right)^2,\quad
R_p = \left(\frac{n_1\cos\theta_t - n_2\cos\theta_i}{n_1\cos\theta_t + n_2\cos\theta_i}\right)^2,
$$

where $\sin\theta_t = \tfrac{n_1}{n_2}\sin\theta_i$ (Snell's law). If $\sin\theta_t > 1$ there is **total
internal reflection**: return 1. Also write `schlick(cos_i, n1, n2)`.

```python starter
import numpy as np

def fresnel(cos_i, n1, n2):
    pass

def schlick(cos_i, n1, n2):
    pass
```

```python tests
import numpy as np
assert np.isclose(fresnel(1.0, 1.0, 1.5), 0.04), "air to glass head on reflects 4%"
assert np.isclose(schlick(1.0, 1.0, 1.5), 0.04)
assert np.isclose(fresnel(0.0, 1.0, 1.5), 1.0), "grazing incidence reflects everything"
assert fresnel(np.cos(np.radians(50)), 1.5, 1.0) == 1.0, "glass to air beyond about 41.8 degrees: total internal reflection"
brewster = np.arctan(1.5)
assert np.isclose(fresnel(np.cos(brewster), 1.0, 1.5), 0.073964, atol=1e-5), "at Brewster's angle R_p vanishes, leaving half of R_s"
for deg in [0, 30, 60, 75]:
    c = np.cos(np.radians(deg))
    assert abs(fresnel(c, 1.0, 1.5) - schlick(c, 1.0, 1.5)) < 0.02, f"Schlick should be close at {deg} degrees"
```

:::hint
$\sin\theta_i = \sqrt{1 - \cos^2\theta_i}$. Compute $\sin\theta_t$; if it exceeds 1 return 1.0. Otherwise
$\cos\theta_t = \sqrt{1 - \sin^2\theta_t}$, then the two formulas. For Schlick, $F_0$ uses the same
$n_1, n_2$. (At Brewster's angle, $\tan\theta_i = n_2/n_1$, $R_p$ is exactly zero, which is why
polarised sunglasses cut glare.)
:::

:::solution
```python
import numpy as np

def fresnel(cos_i, n1, n2):
    cos_i = float(np.clip(cos_i, 0.0, 1.0))
    sin_t = n1 / n2 * np.sqrt(1 - cos_i ** 2)
    if sin_t > 1:
        return 1.0                         # total internal reflection
    cos_t = np.sqrt(1 - sin_t ** 2)
    rs = ((n1 * cos_i - n2 * cos_t) / (n1 * cos_i + n2 * cos_t)) ** 2
    rp = ((n1 * cos_t - n2 * cos_i) / (n1 * cos_t + n2 * cos_i)) ** 2
    return float(0.5 * (rs + rp))

def schlick(cos_i, n1, n2):
    f0 = ((n1 - n2) / (n1 + n2)) ** 2
    return f0 + (1 - f0) * (1 - cos_i) ** 5
```
Light is an electromagnetic wave, and the two formulas are the reflectances for its two
polarisations (electric field perpendicular to, or in, the plane of incidence). Unpolarised light is
an equal mix. At normal incidence both reduce to $F_0 = ((n_1 - n_2)/(n_1 + n_2))^2 = 0.04$ for glass.
Schlick's polynomial matches the end points exactly and stays within about 0.02 in between for
air to glass, which is why renderers use it. Going from glass to air, rays steeper than the
**critical angle** $\arcsin(1/1.5) \approx 41.8°$ cannot leave at all: that is total internal
reflection, the effect behind optical fibres and the sparkle of cut diamonds. Lesson 6 uses both
functions.
:::
:::

:::exercise [hard] Bumps from a height map
A **height map** stores a surface's height $h(x, y)$ on a grid with spacing `dx`. The surface
$z = h(x, y)$ has the (unnormalised) normal $(-\partial h/\partial x,\ -\partial h/\partial y,\ 1)$.
Write `normals_from_height(h, dx)` that estimates the derivatives with central differences
(`np.gradient` does this) and returns unit normals of shape `(H, W, 3)`. Treat axis 1 of `h` as x
and axis 0 as y.

```python starter
import numpy as np

def normals_from_height(h, dx):
    pass
```

```python tests
import numpy as np
yy, xx = np.mgrid[0:20, 0:30] * 0.1
N = normals_from_height(2 * xx - 3 * yy, 0.1)
assert N.shape == (20, 30, 3)
assert np.allclose(N, np.array([-2, 3, 1]) / np.sqrt(14)), "a plane has one constant normal"
assert np.allclose(np.linalg.norm(N, axis=-1), 1), "unit normals"
flat = normals_from_height(np.zeros((5, 5)), 1.0)
assert np.allclose(flat, [0, 0, 1])
bump = np.exp(-((xx - 1.5) ** 2 + (yy - 1.0) ** 2) * 4)
Nb = normals_from_height(bump, 0.1)
assert Nb[10, 20, 0] > 0.1 and Nb[10, 10, 0] < -0.1, "normals lean away from the top of a bump"
```

:::hint
`gy, gx = np.gradient(h, dx)` returns the derivatives along axis 0 (y) and axis 1 (x) in that order.
Stack $(-g_x, -g_y, 1)$ with `np.dstack` and divide by the norm along the last axis.
:::

:::solution
```python
import numpy as np

def normals_from_height(h, dx):
    gy, gx = np.gradient(np.asarray(h, dtype=float), dx)
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    return n / np.linalg.norm(n, axis=-1, keepdims=True)
```
The vectors $(1, 0, \partial h/\partial x)$ and $(0, 1, \partial h/\partial y)$ are tangent to the surface;
their cross product is $(-\partial h/\partial x, -\partial h/\partial y, 1)$, the normal. Central
differences are exact for a plane, which the first test checks. On the bump, at the column right of
the peak the height falls as x grows, so $-\partial h/\partial x > 0$ and the normal leans towards $+x$,
away from the top. This is the idea behind **bump mapping** and **normal mapping** (lesson 5):
shading a flat surface with perturbed normals makes it look detailed without adding a single
triangle.
:::
:::

:::summary
- Shading uses unit vectors pointing away from the surface: normal $\mathbf{N}$, light $\mathbf{L}$, view $\mathbf{V}$. Point lights fall off as $1/d^2$.
- **Lambertian diffuse** is $\mathbf{k}_d \odot \mathbf{c}\,\max(0, \mathbf{N}\cdot\mathbf{L})$: Lambert's cosine law, independent of the viewer. An **ambient** term fakes bounced light.
- **Phong** specular uses $\max(0, \mathbf{R}\cdot\mathbf{V})^s$; **Blinn-Phong** uses the half vector, $\max(0, \mathbf{N}\cdot\mathbf{H})^s$. Light from several sources adds.
- **Flat** shading lights once per face, **Gouraud** per vertex (interpolating colours, missing highlights), **Phong shading** per pixel (interpolating normals). Modern renderers shade per pixel.
- Physically based shading conserves energy, includes the **Fresnel** effect ($F_0 + (1-F_0)(1-\cos\theta)^5$) and models rough surfaces as **microfacets** with a roughness parameter.
- Shade in linear HDR, apply exposure, **tone map** (e.g. $\ell/(1+\ell)$), then encode to sRGB.
:::
