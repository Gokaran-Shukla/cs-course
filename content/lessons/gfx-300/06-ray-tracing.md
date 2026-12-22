---
title: "Ray tracing"
minutes: 110
objectives:
  - "Generate camera rays for every pixel and intersect them with spheres, planes and triangles"
  - "Shade the nearest hit, and cast shadow rays without self-intersection artefacts"
  - "Trace reflected and refracted rays recursively, with Snell's law, total internal reflection and Fresnel"
  - "Use Monte Carlo sampling for soft shadows and anti-aliasing, and predict how noise falls with samples"
  - "Explain how bounding volume hierarchies make ray tracing fast"
---

In 1980 Turner Whitted published a picture of a glass ball and a mirrored ball floating over a
chequered floor. The reflections showed the floor, the glass bent the scene behind it, and the
shadows were exactly where they should be. The 512 × 512 image took his computer 74 minutes. A
rasteriser could not make that picture at all: it draws triangles one at a time and has no idea
what the rest of the scene looks like from a point on a mirror. Whitted's method answered a
different question: for each pixel, *what does the eye see in that direction?* Follow the line of
sight into the scene, see what it hits, and when it hits a mirror, follow the reflected line too.
Today the same idea, called **ray tracing**, renders every animated feature film, and GPUs have
hardware for it. In this lesson you will write one and render Whitted's scene in a fraction of a
second.

## Rays and the camera

A **ray** is a half-line: an origin $\mathbf{o}$ and a direction $\mathbf{d}$ (we keep $\mathbf{d}$ a unit
vector), with points

$$
\mathbf{r}(t) = \mathbf{o} + t\,\mathbf{d}, \qquad t > 0.
$$

The parameter $t$ is the distance along the ray. Ray tracing turns rasterisation's loops inside out:

```text
rasterisation                          ray tracing
for each triangle:                     for each pixel:
    for each pixel it covers:              make a ray from the eye through the pixel
        keep it if nearest (z-buffer)      for each object: intersect, keep the nearest hit
                                           shade the hit (possibly tracing more rays)
```

A **pinhole camera** at the origin looking down $-z$ (the camera space of lessons 2 and 3) shoots one
**primary ray** through the centre of each pixel. With vertical field of view $\varphi$ and aspect
ratio $a = W/H$, pixel $(i, j)$ has its centre on the image plane $z = -1$ at

$$
p_x = \left(\frac{2(j + 0.5)}{W} - 1\right) a \tan\frac{\varphi}{2}, \qquad
p_y = \left(1 - \frac{2(i + 0.5)}{H}\right) \tan\frac{\varphi}{2},
$$

and the ray direction is $(p_x, p_y, -1)$ normalised. For a camera placed elsewhere, transform these
directions and the origin by the camera-to-world matrix (the inverse of lesson 2's look-at view
matrix).

```python run
import numpy as np

def camera_rays(W, H, fov_deg):
    """Unit directions of the primary rays, shape (H, W, 3), camera at origin looking down -z."""
    h = np.tan(np.radians(fov_deg) / 2)
    ys, xs = np.mgrid[0:H, 0:W] + 0.5
    px = (2 * xs / W - 1) * h * W / H
    py = (1 - 2 * ys / H) * h
    d = np.stack([px, py, -np.ones_like(px)], axis=-1)
    return d / np.linalg.norm(d, axis=-1, keepdims=True)

D = camera_rays(4, 3, 90)
print("top-left ray:   ", np.round(D[0, 0], 3))
print("centre-ish ray: ", np.round(D[1, 1], 3))
print("bottom-right ray:", np.round(D[2, 3], 3))
```

## Intersecting rays with shapes

The heart of a ray tracer is a function that finds where a ray first meets each kind of shape.

**Spheres.** A sphere with centre $\mathbf{c}$ and radius $r$ is the set of points with
$\lVert\mathbf{p} - \mathbf{c}\rVert^2 = r^2$. Substitute the ray and write $\mathbf{oc} = \mathbf{o} - \mathbf{c}$:

$$
\lVert \mathbf{oc} + t\mathbf{d} \rVert^2 = r^2 \iff t^2 + 2(\mathbf{oc}\cdot\mathbf{d})\,t + (\lVert\mathbf{oc}\rVert^2 - r^2) = 0,
$$

using $\mathbf{d}\cdot\mathbf{d} = 1$. With $b = \mathbf{oc}\cdot\mathbf{d}$ and $c' = \lVert\mathbf{oc}\rVert^2 - r^2$, the
**discriminant** $\Delta = b^2 - c'$ decides everything: $\Delta < 0$ means the ray misses, otherwise
the two roots are $t = -b \pm \sqrt{\Delta}$. We want the smallest root that is positive; if the near
root is negative, the ray started inside the sphere and the far root is the exit point. The outward
**normal** at the hit point is simply $(\mathbf{p} - \mathbf{c})/r$.

**Planes.** A plane through a point $\mathbf{q}$ with normal $\mathbf{n}$ contains the points with
$(\mathbf{p} - \mathbf{q})\cdot\mathbf{n} = 0$. Substituting the ray gives

$$
t = \frac{(\mathbf{q} - \mathbf{o})\cdot\mathbf{n}}{\mathbf{d}\cdot\mathbf{n}},
$$

valid when $\mathbf{d}\cdot\mathbf{n} \neq 0$ (otherwise the ray runs parallel to the plane) and $t > 0$.

**Triangles.** Meshes need ray-triangle tests. The standard one, by Tomas Möller and Ben Trumbore
(1997), solves $\mathbf{o} + t\mathbf{d} = (1 - u - v)\mathbf{v}_0 + u\mathbf{v}_1 + v\mathbf{v}_2$ for
$(t, u, v)$ with Cramer's rule, using cross products; the hit is inside the triangle when $u, v \ge 0$
and $u + v \le 1$. The $u, v$ it returns are barycentric coordinates (lesson 3), ready for
interpolating normals and texture coordinates. You will implement it in an exercise.

:::example A ray meets a sphere
**Problem.** A ray starts at the origin with direction $(0, 0, -1)$. Where does it meet the sphere
with centre $(0, 0, -5)$ and radius 1, and what is the normal there? What if the sphere's centre is
$(0, 1.5, -5)$ instead?

**Plan.** Compute $\mathbf{oc}$, $b$, $c'$ and the discriminant.

**Solution.**

1. $\mathbf{oc} = \mathbf{o} - \mathbf{c} = (0, 0, 5)$, so $b = \mathbf{oc}\cdot\mathbf{d} = -5$ and $c' = 25 - 1 = 24$.
2. $\Delta = 25 - 24 = 1$, so $t = 5 \pm 1$: the ray enters at $t = 4$ and leaves at $t = 6$.
3. The nearest hit is $\mathbf{p} = (0, 0, -4)$, with normal $(\mathbf{p} - \mathbf{c})/r = (0, 0, 1)$, pointing back at the viewer.
4. For centre $(0, 1.5, -5)$: $\mathbf{oc} = (0, -1.5, 5)$, $b = -5$, $c' = 2.25 + 25 - 1 = 26.25$, so
   $\Delta = -1.25 < 0$: a miss. The ray passes $1.5$ below the centre, farther than the radius.

```python run
import numpy as np

def hit_sphere(o, d, c, r, eps=1e-4):
    oc = np.asarray(o, float) - c
    b = oc @ d
    disc = b * b - (oc @ oc - r * r)
    if disc < 0:
        return None
    for t in (-b - np.sqrt(disc), -b + np.sqrt(disc)):
        if t > eps:
            return t
    return None

d = np.array([0, 0, -1.0])
t = hit_sphere([0, 0, 0], d, np.array([0, 0, -5.0]), 1.0)
p = t * d
print("t =", t, " point =", p, " normal =", (p - [0, 0, -5]) / 1.0)
print("shifted sphere:", hit_sphere([0, 0, 0], d, np.array([0, 1.5, -5.0]), 1.0))
print("starting inside:", hit_sphere([0, 0, -5], d, np.array([0, 0, -5.0]), 1.0))
```

**Check.** The sphere's front surface is 4 units away, which matches its centre at 5 minus its
radius 1. Starting at the centre, the near root is $-1$ (behind the origin), so the function returns
the exit point at distance 1.
:::

## Shading and shadows

Once the nearest hit is known, we shade it with the models of lesson 4: we know the point $\mathbf{p}$,
the normal $\mathbf{N}$, the view vector $\mathbf{V} = -\mathbf{d}$ and, for each light, $\mathbf{L}$. Ray
tracing adds something rasterisation cannot do directly: we can ask whether the light is actually
visible from $\mathbf{p}$. Cast a **shadow ray** from $\mathbf{p}$ towards the light; if it hits anything
closer than the light, the point is in **shadow** and that light contributes only ambient.

There is one trap, and every ray tracer falls into it once. Because of rounding, the computed hit
point lies a hair above *or below* the true surface. A shadow ray from a point just below the surface
immediately hits the surface itself at $t \approx 10^{-7}$, so random pixels think they are in shadow.
The result is a speckled pattern called **shadow acne**. The cure: start secondary rays from
$\mathbf{p} + \varepsilon\mathbf{N}$ (a tiny step off the surface), and ignore hits with $t < \varepsilon$.

## Reflection and refraction: tracing recursively

A mirror shows whatever its reflected ray sees. So at a reflective surface we **trace a new ray** in
the mirror direction and use its colour. For a ray *arriving* in direction $\mathbf{d}$,

$$
\mathbf{r} = \mathbf{d} - 2(\mathbf{d}\cdot\mathbf{N})\,\mathbf{N}.
$$

(This is lesson 4's formula with the incoming vector pointing *towards* the surface, hence the sign
change.) The new ray may hit another mirror and spawn another ray: ray tracing is naturally
**recursive**, and needs a **maximum depth** to stop two facing mirrors from recursing forever.

Transparent materials **refract**: light bends as it crosses into a medium with a different
refractive index. **Snell's law** relates the angles from the normal, $n_1 \sin\theta_1 = n_2 \sin\theta_2$.
In vector form, with $\eta = n_1/n_2$, $\cos\theta_1 = -\mathbf{d}\cdot\mathbf{N}$ (the normal facing the
incoming ray) and $k = 1 - \eta^2(1 - \cos^2\theta_1)$,

$$
\mathbf{t} = \eta\,\mathbf{d} + \left(\eta\cos\theta_1 - \sqrt{k}\right)\mathbf{N}.
$$

If $k < 0$, no refracted ray exists: this is **total internal reflection**, which happens only when
light goes from a denser to a less dense medium ($\eta > 1$) beyond the critical angle. All the light
reflects instead.

Real glass both reflects and refracts. The **Fresnel** factor $F$ (lesson 4) says how much of each:
the colour is $F \cdot (\text{reflected}) + (1 - F)\cdot(\text{refracted})$. That is why a glass ball is
a dim mirror at its centre and a bright one at its rim. Note how the normal must be flipped when a
ray is *inside* the ball on its way out ($\mathbf{d}\cdot\mathbf{N} > 0$), and $\eta$ inverted.

:::example Bending light into glass
**Problem.** A ray in air hits a flat glass surface ($n = 1.5$, normal $\mathbf{N} = (0, 1, 0)$) at $45°$,
travelling in direction $\mathbf{d} = (0.707, -0.707, 0)$. Find the refracted direction. Then find
the critical angle for light trying to leave the glass.

**Plan.** Use the vector formula with $\eta = 1/1.5$, and check the angle with Snell's law.

**Solution.**

1. $\cos\theta_1 = -\mathbf{d}\cdot\mathbf{N} = 0.707$ and $\eta = 0.667$.
2. $k = 1 - 0.444\,(1 - 0.5) = 0.778$, so $\sqrt{k} = 0.882$.
3. $\mathbf{t} = 0.667\,(0.707, -0.707, 0) + (0.667 \cdot 0.707 - 0.882)(0, 1, 0) = (0.471, -0.882, 0)$.
4. Snell's law check: $\sin\theta_2 = \sin 45° / 1.5 = 0.471$, so $\theta_2 = 28.1°$, and indeed $\mathbf{t}$'s
   component along the surface is $0.471$. The ray bends *towards* the normal on entering the denser
   medium.
5. Leaving the glass, $\eta = 1.5$ and $k < 0$ once $\sin\theta_1 > 1/1.5$, that is beyond
   $\theta_c = \arcsin(2/3) = 41.8°$.

```python run
import numpy as np

def refract(d, n, eta):
    cosi = -d @ n
    k = 1 - eta ** 2 * (1 - cosi ** 2)
    if k < 0:
        return None                     # total internal reflection
    return eta * d + (eta * cosi - np.sqrt(k)) * n

d = np.array([1, -1, 0.0]) / np.sqrt(2)
n = np.array([0, 1, 0.0])
t = refract(d, n, 1 / 1.5)
print("refracted:", np.round(t, 3), " length:", round(np.linalg.norm(t), 6),
      " angle from -N:", round(np.degrees(np.arccos(-t @ n)), 1), "degrees")
for deg in [30, 41, 42, 60]:
    a = np.radians(deg)
    d_in = np.array([np.sin(a), np.cos(a), 0])        # inside the glass, heading up to the surface
    print(f"leaving glass at {deg} degrees:", "total internal reflection" if refract(d_in, -n, 1.5) is None else "escapes")
```

**Check.** The refracted vector has length 1, as the formula guarantees for a unit input. Light
leaving glass at $41°$ escapes and at $42°$ is trapped, bracketing the critical angle of $41.8°$.
:::

## A complete Whitted ray tracer

Here is everything so far, vectorised so that NumPy processes all rays at once: a chequered floor,
a matte red ball, a mirror ball and a glass ball, a point light with shadows, Blinn-Phong shading,
mirror reflection, refraction with Fresnel and total internal reflection, and a recursion limit.
Instead of a recursive call per ray, `trace` takes arrays of rays and calls itself once for the
*subset* that hit mirrors and once for those that hit glass. Read it slowly; then change the scene.

```python run
import numpy as np
import matplotlib.pyplot as plt

EPS = 1e-4
def normalise(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

def hit_sphere(O, D, c, r):
    """Nearest t > EPS for many rays at once; inf where a ray misses."""
    oc = O - c
    b = np.sum(oc * D, axis=-1)
    disc = b * b - (np.sum(oc * oc, axis=-1) - r * r)
    sq = np.sqrt(np.maximum(disc, 0))
    t = np.where(-b - sq > EPS, -b - sq, np.where(-b + sq > EPS, -b + sq, np.inf))
    return np.where(disc >= 0, t, np.inf)

def hit_floor(O, D, y0=-1.0):
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (y0 - O[:, 1]) / D[:, 1]
    return np.where(t > EPS, t, np.inf)

# (centre, radius, colour, mirror reflectivity, is_glass)
spheres = [(np.array([-1.3, -0.3, -4.0]), 0.7, np.array([0.8, 0.15, 0.1]), 0.0, False),
           (np.array([0.2, -0.2, -5.2]), 0.8, np.array([0.9, 0.9, 0.9]), 0.85, False),
           (np.array([1.4, -0.45, -3.6]), 0.55, np.array([1.0, 1.0, 1.0]), 0.0, True)]
LIGHT = np.array([4.0, 5.0, 0.0])

def nearest(O, D):
    t, idx = hit_floor(O, D), np.full(len(O), -1)          # index -1 means the floor
    for k, (c, r, *_) in enumerate(spheres):
        tk = hit_sphere(O, D, c, r)
        idx = np.where(tk < t, k, idx); t = np.minimum(t, tk)
    return t, idx

def trace(O, D, depth=0):
    colour = np.zeros((len(O), 3))
    t, idx = nearest(O, D)
    miss = np.isinf(t)
    colour[miss] = np.array([0.5, 0.7, 1.0]) * (0.5 + 0.5 * D[miss, 1:2])     # sky
    hit = ~miss
    if not hit.any():
        return colour
    O, D, t, idx = O[hit], D[hit], t[hit], idx[hit]
    P = O + t[:, None] * D
    N = np.tile([0, 1.0, 0], (len(P), 1))
    base, refl, glass = np.zeros_like(P), np.full(len(P), 0.1), np.zeros(len(P), bool)
    floor = idx == -1
    check = (np.floor(P[:, 0]) + np.floor(P[:, 2])) % 2
    base[floor] = np.where(check[floor] == 0, 0.9, 0.25)[:, None]
    for k, (c, r, col, rf, g) in enumerate(spheres):
        m = idx == k
        N[m], base[m], refl[m], glass[m] = (P[m] - c) / r, col, rf, g

    # direct light, with a shadow ray from just above the surface
    Lv = LIGHT - P; dist = np.linalg.norm(Lv, axis=1); L = Lv / dist[:, None]
    lit = nearest(P + EPS * N, L)[0] > dist
    diff = np.clip(np.sum(N * L, axis=1), 0, None) * lit
    spec = np.clip(np.sum(N * normalise(L - D), axis=1), 0, None) ** 60 * lit
    out = base * (0.08 + 0.92 * diff[:, None]) + 0.5 * spec[:, None]
    out[glass] = 0.0

    if depth < 4:
        m = (refl > 0) & ~glass                                       # mirrors
        if m.any():
            R = D[m] - 2 * np.sum(D[m] * N[m], axis=1, keepdims=True) * N[m]
            out[m] = (1 - refl[m, None]) * out[m] + refl[m, None] * trace(P[m] + EPS * N[m], R, depth + 1)
        if glass.any():                                               # glass: Fresnel mix
            d, n = D[glass], N[glass]
            cosi = -np.sum(d * n, axis=1)
            inside = cosi < 0                                         # leaving the ball
            n = np.where(inside[:, None], -n, n); cosi = np.abs(cosi)
            eta = np.where(inside, 1.5, 1 / 1.5)
            k = 1 - eta ** 2 * (1 - cosi ** 2)
            tir = k < 0
            F = np.where(tir, 1.0, 0.04 + 0.96 * (1 - cosi) ** 5)     # Schlick
            Rg = d - 2 * np.sum(d * n, axis=1, keepdims=True) * n
            c_refl = trace(P[glass] + EPS * n, Rg, depth + 1)
            c_refr = np.zeros_like(c_refl)
            ok = ~tir
            if ok.any():
                T = eta[ok, None] * d[ok] + (eta[ok] * cosi[ok] - np.sqrt(k[ok]))[:, None] * n[ok]
                c_refr[ok] = trace(P[glass][ok] - EPS * n[ok], normalise(T), depth + 1)
            out[glass] = F[:, None] * c_refl + (1 - F[:, None]) * c_refr
    colour[hit] = out
    return colour

W, H = 200, 150
h = np.tan(np.radians(55) / 2)
ys, xs = np.mgrid[0:H, 0:W] + 0.5
D = normalise(np.stack([(2 * xs / W - 1) * h * W / H, (1 - 2 * ys / H) * h, -np.ones((H, W))], -1).reshape(-1, 3))
img = trace(np.zeros_like(D), D).reshape(H, W, 3)
print("primary rays:", W * H, "  brightest value before tone mapping:", img.max().round(2))
plt.imshow(np.clip(img, 0, 1) ** (1 / 2.2)); plt.axis("off"); plt.title("Whitted-style ray tracing")
```

Look at what came for free: the mirror ball shows the red ball and the floor; the glass ball shows
an upside-down view of the scene behind it (a ball of glass is a lens) and a faint reflection of the
sky at its rim; the floor shows faint reflections too, because we gave it 10% reflectivity. One
simplification is visible: the glass ball casts a black shadow, because our shadow rays treat every
object as opaque. Real glass focuses light into bright **caustics** under it, which needs the
techniques of the next section and beyond.

## Monte Carlo: soft shadows and smooth edges

Everything above is perfectly sharp: hard shadow edges, jagged object outlines, perfect mirrors.
Real lights have a size, and the shadow of a ball under a lamp has a soft edge, the **penumbra**,
where only part of the lamp is visible. The brightness there is the *fraction* of the lamp's area
visible from the point, an integral. Ray tracing estimates integrals by **random sampling**: pick $n$
random points on the light, cast a shadow ray to each, and average. This is the **Monte Carlo
method**.

Monte Carlo estimates are unbiased (right on average) but noisy, and the noise has a universal law:
the standard error falls as $1/\sqrt{n}$. Halving the noise costs **four times** the samples. Two
tricks help. **Stratified** (jittered) sampling divides the light into an $m \times m$ grid and puts one
random sample in each cell, which avoids clumps and gaps. And the same idea fixes the jagged edges:
shoot several primary rays per pixel at jittered positions inside it and average (supersampling
from lesson 1, with random rather than regular positions).

:::example A soft shadow
**Problem.** A ball of radius 0.6 hovers just above a floor, lit by a square lamp of side 2 above it.
Render the floor's lighting (we leave the ball itself out of the picture) with 1, 4, 16 and 64
jittered shadow rays per pixel, and measure the error against a 256-sample reference.

**Plan.** Intersect the camera rays with the floor once. For each sample, choose one point in a
jittered grid cell on the lamp for every pixel, test whether the segment from the floor to it hits
the ball, and accumulate the visible fraction. Multiply by a simple cosine-over-distance-squared
fall-off from the lamp's centre so the floor is not flat white.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(0)
W, H = 150, 100
ball_c, ball_r = np.array([0.0, -0.25, -4.0]), 0.6
lamp_c, lamp_size = np.array([0.0, 1.2, -4.0]), 2.0

ys, xs = np.mgrid[0:H, 0:W] + 0.5
d = np.stack([(2 * xs / W - 1) * 0.6 * W / H, (1 - 2 * ys / H) * 0.6 - 0.5, -np.ones((H, W))], -1)
d /= np.linalg.norm(d, axis=-1, keepdims=True)
t_floor = -1.0 / np.minimum(d[..., 1], -1e-9)            # every ray here points down to y = -1
P = (t_floor[..., None] * d).reshape(-1, 3)              # the floor point seen by each pixel
Lc = lamp_c - P
light = np.clip(Lc[:, 1], 0, None) / np.linalg.norm(Lc, axis=1) ** 3 * 5   # cosine / distance^2

def visible(P, Q):
    """True where the segment from P to Q does not hit the ball."""
    D = Q - P; dist = np.linalg.norm(D, axis=1); D = D / dist[:, None]
    oc = P - ball_c
    b = np.sum(oc * D, axis=1)
    disc = b * b - (np.sum(oc * oc, axis=1) - ball_r ** 2)
    t = -b - np.sqrt(np.maximum(disc, 0))
    return ~((disc > 0) & (t > 1e-4) & (t < dist))

def render(n):
    m = int(np.sqrt(n))
    frac = np.zeros(len(P))
    for a in range(m):
        for b in range(m):                                  # one jittered sample per grid cell
            jit = (np.array([a, b]) + rng.random((len(P), 2))) / m - 0.5
            Q = lamp_c + np.c_[jit[:, 0] * lamp_size, np.zeros(len(P)), jit[:, 1] * lamp_size]
            frac += visible(P, Q)
    return (light * frac / n).reshape(H, W)

reference = render(256)
fig, axes = plt.subplots(1, 4, figsize=(13, 2.6))
for ax, n in zip(axes, [1, 4, 16, 64]):
    img = render(n)
    err = np.sqrt(np.mean((img - reference) ** 2))
    print(f"{n:3d} shadow rays per pixel: RMS error {err:.4f}")
    ax.imshow(np.clip(img, 0, 1) ** (1 / 2.2), cmap="gray", vmin=0, vmax=1)
    ax.set_title(f"{n} shadow rays per pixel"); ax.axis("off")
```

**Check.** With one sample, each floor pixel in the penumbra is either fully lit or fully shadowed,
chosen at random: harsh speckle. With 64 the penumbra is a smooth gradient between the dark
**umbra**, where the whole lamp is hidden, and full light. Look at the printed errors: each fourfold
increase in samples cuts the error by about 2.8, better than the factor of 2 that the $1/\sqrt{n}$
law promises for purely random samples. That bonus is stratification at work: one sample per grid
cell cannot clump, so it beats independent random samples whenever the visible fraction changes
smoothly across the lamp.
:::

The same machinery handles every blurry effect: **glossy** reflections (jitter the mirror direction),
**depth of field** (jitter the ray origin over a lens), **motion blur** (jitter the time). Taken to
its conclusion it gives **path tracing** (James Kajiya, 1986). Kajiya wrote down the **rendering
equation**: the light leaving a point in a direction is the light it emits plus the integral, over
all incoming directions, of incoming light times the surface's reflectance times a cosine. A path
tracer estimates that integral by following one random bounce at each hit, all the way through the
scene, and averaging many such paths per pixel. It captures soft shadows, colour bleeding between
surfaces and caustics, with no ambient-term hacks: the "light bounced around the room" that lesson 4
faked is computed. Its price is noise, which film renderers fight with thousands of samples and
modern games with a few samples plus neural **denoisers**.

## Making it fast

Our tracer tests every ray against every object: cost proportional to $\text{rays} \times \text{objects}$.
A film frame has millions of pixels, hundreds of rays each and hundreds of millions of triangles,
so that is hopeless. The fix is the same as for searching sorted data: a tree.

A **bounding volume hierarchy** (BVH) wraps groups of nearby triangles in **axis-aligned bounding
boxes** (AABBs), groups of boxes in bigger boxes, and so on up to one box around the whole scene. A
ray that misses a box skips everything inside it. With a well-built tree the cost per ray drops from
$O(n)$ to about $O(\log n)$ in the number of triangles. The ray-box test (the **slab method**) is a few
multiplications and comparisons: intersect the ray with the pairs of planes bounding x, y and z, and
check that the three intervals of $t$ overlap. Building good trees (for example by the **surface area
heuristic**, which splits where the expected cost of traversal is lowest) is an art of its own. Since
2018, consumer GPUs include hardware units that traverse BVHs and intersect triangles, exposed through
APIs such as DirectX Raytracing and Vulkan's ray-tracing extensions, which is why real-time games can
now afford reflections and shadows by ray tracing.

:::warning Common mistakes
1. **Shadow acne.** Secondary rays that start exactly on the surface hit it again. Offset the
   origin by $\varepsilon\mathbf{N}$ (inwards for refracted rays) and ignore hits with $t < \varepsilon$.
2. **Accepting negative t.** Intersections behind the ray's origin are not hits. Take the smallest
   *positive* root, and remember the far root when the origin is inside a sphere.
3. **Unnormalised directions.** The sphere formula above assumes $\lVert\mathbf{d}\rVert = 1$; reflected
   and refracted vectors drift from unit length through rounding. Normalise.
4. **Forgetting to flip the normal inside glass.** A ray leaving a ball meets the surface from inside;
   flip $\mathbf{N}$ and invert $\eta$, or refraction goes the wrong way.
5. **No recursion limit.** Two parallel mirrors recurse forever. Cap the depth (and in a path tracer,
   use **Russian roulette**: stop paths at random, reweighting the survivors).
6. **Expecting noise to vanish quickly.** Monte Carlo noise falls only as $1/\sqrt{n}$. Use stratified
   samples, and judge quality at equal render time, not equal sample counts.
:::

:::quiz Quick check
- q: "A unit-direction ray has b = oc·d = −3 and c′ = |oc|² − r² = 5 for a sphere. What is the nearest hit distance?"
  options: ["t = 1", "t = 5", "t = 3", "The ray misses"]
  answer: A
  solution: |
    1. The discriminant is b² − c′ = 9 − 5 = 4, so √Δ = 2.
    2. The roots are t = −b ± √Δ = 3 ± 2, that is 1 and 5.
    3. Both are positive, so the nearest hit is **t = 1**. B is the exit point. C is −b, the point of closest approach to the centre. D would need a negative discriminant.
- q: "Why are secondary rays started from p + εN instead of p?"
  options: ["To prevent the ray from hitting the surface it starts on because of rounding error", "To make shadows softer", "To make reflections slightly blurred", "Because the normal must be added to every ray origin by definition"]
  answer: A
  solution: |
    1. The computed hit point can lie a hair below the surface because of floating-point rounding.
    2. A ray starting there would immediately hit the same surface, causing **shadow acne**: speckles of false shadow.
    3. Offsetting by a tiny εN moves the origin safely to the correct side, which is **A**. B and C are produced by Monte Carlo sampling, not by an offset; D is not a rule.
- q: "Which effects does a basic Whitted ray tracer (one shadow ray per light, mirror and refraction rays) produce? Select all that apply."
  type: multi
  options: ["Sharp shadows", "Reflections of other objects in mirrors", "Soft shadows from a large lamp", "Refraction through glass"]
  answer: [A, B, D]
  solution: |
    1. One shadow ray to a point light gives a yes-or-no answer per point: sharp shadows (A).
    2. Recursive mirror rays show other objects (B), and refraction rays bend through glass (D).
    3. Soft shadows need many shadow rays to points spread over an area light, which is Monte Carlo sampling, not part of Whitted's method, so C is not produced.
- q: "A Monte Carlo render with 16 samples per pixel is too noisy. Roughly how many samples are needed to halve the noise?"
  options: ["32", "64", "24", "256"]
  answer: B
  solution: |
    1. The noise (standard error) falls as 1/√n.
    2. Halving it needs √n to double, so n must grow by a factor of 4: 16 × 4 = **64**.
    3. A assumes noise falls as 1/n. C and D have no basis; 256 would quarter the noise.
:::

## Exercises

:::exercise [easy] Rays through pixels
Write `camera_ray(i, j, W, H, fov_deg)` returning the **unit** direction of the primary ray through
the centre of pixel row `i`, column `j`, for a camera at the origin looking down $-z$ with vertical
field of view `fov_deg`, using the formulas in the lesson.

```python starter
import numpy as np

def camera_ray(i, j, W, H, fov_deg):
    pass
```

```python tests
import numpy as np
d = camera_ray(1, 1, 3, 3, 90)
assert np.allclose(d, [0, 0, -1]), "the centre pixel of an odd image looks straight ahead"
assert np.isclose(np.linalg.norm(camera_ray(0, 0, 640, 480, 60)), 1), "unit length"
d = camera_ray(0, 0, 2, 2, 90)
assert np.allclose(d, np.array([-0.5, 0.5, -1]) / np.linalg.norm([-0.5, 0.5, -1])), "top-left pixel points up and left"
d = camera_ray(0, 3, 4, 2, 90)
assert d[0] > 0 and d[1] > 0, "top-right pixel points up and right"
assert np.isclose(camera_ray(0, 3, 4, 2, 90)[0] / -camera_ray(0, 3, 4, 2, 90)[2], 1.5), "aspect 2 widens x"
```

:::solution
```python
import numpy as np

def camera_ray(i, j, W, H, fov_deg):
    h = np.tan(np.radians(fov_deg) / 2)
    px = (2 * (j + 0.5) / W - 1) * h * W / H
    py = (1 - 2 * (i + 0.5) / H) * h
    d = np.array([px, py, -1.0])
    return d / np.linalg.norm(d)
```
$2(j + 0.5)/W - 1$ maps pixel centres to $(-1, 1)$, left to right; for rows the sign is flipped
because image rows go down while camera y goes up. Multiplying by $\tan(\varphi/2)$ sets the field of
view on the plane $z = -1$, and the aspect ratio widens the horizontal range so pixels stay square.
:::
:::

:::exercise [easy] Reflecting a ray
Write `reflect_ray(d, n)` returning the mirror direction of a ray **arriving** with unit direction
`d` at a surface with unit normal `n`.

```python starter
import numpy as np

def reflect_ray(d, n):
    pass
```

```python tests
import numpy as np
s = 1 / np.sqrt(2)
assert np.allclose(reflect_ray(np.array([s, -s, 0]), np.array([0, 1.0, 0])), [s, s, 0]), "bounce off a floor"
assert np.allclose(reflect_ray(np.array([0, 0, -1.0]), np.array([0, 0, 1.0])), [0, 0, 1]), "straight back"
d = np.array([0.6, 0.0, -0.8]); n = np.array([0, 0, 1.0])
r = reflect_ray(d, n)
assert np.isclose(np.linalg.norm(r), 1) and np.isclose(r @ n, -(d @ n)), "keeps length, flips the normal component"
```

:::solution
```python
import numpy as np

def reflect_ray(d, n):
    d = np.asarray(d, dtype=float); n = np.asarray(n, dtype=float)
    return d - 2 * (d @ n) * n
```
The component of $\mathbf{d}$ along the normal, $(\mathbf{d}\cdot\mathbf{n})\mathbf{n}$, is reversed and the
tangential part kept, which subtracts it twice. This is lesson 4's formula with $\mathbf{d} = -\mathbf{L}$,
and the same as GLSL's built-in `reflect`.
:::
:::

:::exercise [medium] Ray-sphere intersection
Write `intersect_sphere(o, d, c, r, eps=1e-4)` returning the nearest $t > \varepsilon$ where the ray
$\mathbf{o} + t\mathbf{d}$ meets the sphere, or `None`. Do **not** assume `d` has unit length: use the
full quadratic $a t^2 + 2b t + c' = 0$ with $a = \mathbf{d}\cdot\mathbf{d}$.

```python starter
import numpy as np

def intersect_sphere(o, d, c, r, eps=1e-4):
    pass
```

```python tests
import numpy as np
c = np.array([0, 0, -5.0])
assert np.isclose(intersect_sphere([0, 0, 0], [0, 0, -1], c, 1), 4)
assert np.isclose(intersect_sphere([0, 0, 0], [0, 0, -2], c, 1), 2), "t is measured in units of |d|"
assert intersect_sphere([0, 0, 0], [0, 0, 1], c, 1) is None, "the sphere is behind the ray"
assert intersect_sphere([0, 0, 0], [0, 1, -3], c, 1) is None, "a clear miss"
assert np.isclose(intersect_sphere([0, 0, -5], [1, 0, 0], c, 1), 1), "from inside, the exit point"
assert intersect_sphere([0, 0, -4], [0, 0, 1], c, 1) is None, "starting on the surface going away: no hit"
assert np.isclose(intersect_sphere([0, 1, 0], [0, 0, -1], c, 1), 5), "a grazing ray touches once"
```

:::hint
With $\mathbf{oc} = \mathbf{o} - \mathbf{c}$: $a = \mathbf{d}\cdot\mathbf{d}$, $b = \mathbf{oc}\cdot\mathbf{d}$,
$c' = \mathbf{oc}\cdot\mathbf{oc} - r^2$; the roots are $(-b \pm \sqrt{b^2 - ac'})/a$. Try the smaller root
first, then the larger.
:::

:::solution
```python
import numpy as np

def intersect_sphere(o, d, c, r, eps=1e-4):
    o, d, c = (np.asarray(v, dtype=float) for v in (o, d, c))
    oc = o - c
    a, b, cc = d @ d, oc @ d, oc @ oc - r * r
    disc = b * b - a * cc
    if disc < 0:
        return None
    sq = np.sqrt(disc)
    for t in ((-b - sq) / a, (-b + sq) / a):
        if t > eps:
            return float(t)
    return None
```
Writing the middle coefficient as $2b$ ("half-b") cancels the 2s of the usual quadratic formula.
Checking the near root first returns the entry point; if it is behind the origin (or within
$\varepsilon$, which is the start point itself), the far root is the exit. For the ray starting on
the surface and heading away, the roots are $t = 0$ (rejected by $\varepsilon$) and a negative one,
so there is no hit: exactly the behaviour that prevents shadow acne. The grazing ray has a zero
discriminant and a double root.
:::
:::

:::exercise [medium] Ray-plane intersection
Write `intersect_plane(o, d, q, n, eps=1e-4)` for the plane through point `q` with normal `n`,
returning $t > \varepsilon$ or `None` (also `None` when the ray is parallel to the plane).

```python starter
import numpy as np

def intersect_plane(o, d, q, n, eps=1e-4):
    pass
```

```python tests
import numpy as np
floor_q, floor_n = [0, -1, 0], [0, 1, 0]
assert np.isclose(intersect_plane([0, 0, 0], [0, -1, 0], floor_q, floor_n), 1)
assert np.isclose(intersect_plane([0, 0, 0], [0, -0.5, -1], floor_q, floor_n), 2)
assert intersect_plane([0, 0, 0], [0, 1, 0], floor_q, floor_n) is None, "pointing away"
assert intersect_plane([0, 0, 0], [1, 0, 0], floor_q, floor_n) is None, "parallel"
assert np.isclose(intersect_plane([0, -3, 0], [0, 1, 0], floor_q, floor_n), 2), "hits from below too"
assert np.isclose(intersect_plane([1, 1, 1], [-1, -1, -1], [0, 0, 0], [1, 1, 1]), 1), "a tilted plane through the origin"
```

:::solution
```python
import numpy as np

def intersect_plane(o, d, q, n, eps=1e-4):
    o, d, q, n = (np.asarray(v, dtype=float) for v in (o, d, q, n))
    denom = d @ n
    if abs(denom) < 1e-12:
        return None
    t = ((q - o) @ n) / denom
    return float(t) if t > eps else None
```
Substituting $\mathbf{o} + t\mathbf{d}$ into $(\mathbf{p} - \mathbf{q})\cdot\mathbf{n} = 0$ gives a linear
equation in $t$. Its denominator is zero exactly when the ray runs parallel to the plane. The sign of
$\mathbf{d}\cdot\mathbf{n}$ tells you which side the ray arrives from, which matters if the plane is
one-sided (back-face culling in a ray tracer), but a plain plane is hit from both sides.
:::
:::

:::exercise [medium] Uniform points on a disc
Area lights are often discs. Write `sample_disc(u1, u2, radius)` that turns two arrays of uniform
random numbers in $[0, 1)$ into points `(x, y)` **uniformly distributed** over a disc, using
$r = R\sqrt{u_1}$ and $\theta = 2\pi u_2$. Return an array of shape `(n, 2)`.

```python starter
import numpy as np

def sample_disc(u1, u2, radius):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
pts = sample_disc(rng.random(200000), rng.random(200000), 2.0)
assert pts.shape == (200000, 2)
r = np.linalg.norm(pts, axis=1)
assert r.max() <= 2.0 + 1e-12, "all points inside the disc"
assert abs(np.mean(r < 1.0) - 0.25) < 0.01, "the inner disc of half the radius has a quarter of the area"
assert abs(r.mean() - 4 / 3) < 0.01, "mean distance from the centre is 2R/3 for a uniform disc"
assert np.allclose(sample_disc(np.array([1.0]), np.array([0.25]), 1.0), [[0, 1]])
```

:::hint
The fraction of a disc's area within radius $\rho$ is $(\rho/R)^2$. To make that fraction uniform, set
it equal to $u_1$ and solve for $\rho$.
:::

:::solution
```python
import numpy as np

def sample_disc(u1, u2, radius):
    r = radius * np.sqrt(np.asarray(u1, dtype=float))
    theta = 2 * np.pi * np.asarray(u2, dtype=float)
    return np.stack([r * np.cos(theta), r * np.sin(theta)], axis=1)
```
Choosing $r = R u_1$ (without the square root) would put as many points in each thin ring near the
centre as in the much larger rings near the edge, crowding the centre. The area within radius $\rho$
grows as $\rho^2$, so $u_1 = (\rho/R)^2$ gives $\rho = R\sqrt{u_1}$. This "invert the cumulative
distribution" trick is how Monte Carlo renderers turn uniform random numbers into samples over
lights, lenses and reflection lobes.
:::
:::

:::exercise [hard] Refraction with total internal reflection
Write `refract(d, n, eta)` for a unit incoming direction `d`, a unit normal `n` and $\eta = n_1/n_2$.
The normal may face either way: if $\mathbf{d}\cdot\mathbf{n} > 0$ (the ray is leaving through the
surface), flip `n` and use $1/\eta$. Return the unit refracted direction, or `None` for total
internal reflection.

```python starter
import numpy as np

def refract(d, n, eta):
    pass
```

```python tests
import numpy as np
s = 1 / np.sqrt(2)
t = refract(np.array([s, -s, 0]), np.array([0, 1.0, 0]), 1 / 1.5)
assert np.allclose(t, [s / 1.5, -np.sqrt(1 - (s / 1.5) ** 2), 0]), "the worked example"
assert np.allclose(refract(np.array([0, -1.0, 0]), np.array([0, 1.0, 0]), 1 / 1.5), [0, -1, 0]), "head on: no bending"
d_out = np.array([np.sin(np.radians(30)), np.cos(np.radians(30)), 0])
t = refract(d_out, np.array([0, 1.0, 0]), 1 / 1.5)
assert t is not None and np.isclose(t[0], 1.5 * 0.5), "leaving glass: normal flipped and eta inverted"
d_steep = np.array([np.sin(np.radians(50)), np.cos(np.radians(50)), 0])
assert refract(d_steep, np.array([0, 1.0, 0]), 1 / 1.5) is None, "beyond 41.8 degrees: total internal reflection"
t = refract(np.array([0.3, -0.9, 0.3]) / np.linalg.norm([0.3, -0.9, 0.3]), np.array([0, 1.0, 0]), 0.8)
assert np.isclose(np.linalg.norm(t), 1)
```

:::hint
Start with `cosi = -d @ n`. If `cosi < 0`, set `n = -n`, `eta = 1 / eta`, `cosi = -cosi`. Then
`k = 1 - eta**2 * (1 - cosi**2)`; return `None` if `k < 0`, else `eta * d + (eta * cosi - sqrt(k)) * n`.
:::

:::solution
```python
import numpy as np

def refract(d, n, eta):
    d = np.asarray(d, dtype=float); n = np.asarray(n, dtype=float)
    cosi = -(d @ n)
    if cosi < 0:                 # leaving the medium: flip the normal, invert the ratio
        n, eta, cosi = -n, 1 / eta, -cosi
    k = 1 - eta ** 2 * (1 - cosi ** 2)
    if k < 0:
        return None
    t = eta * d + (eta * cosi - np.sqrt(k)) * n
    return t / np.linalg.norm(t)
```
The formula decomposes $\mathbf{d}$ into parts along and across the normal. Snell's law scales the
tangential part by $\eta$ (so $\sin\theta_2 = \eta\sin\theta_1$); the normal part is then whatever
makes the result unit length, $\sqrt{k} = \cos\theta_2$. When $\eta\sin\theta_1 > 1$ no angle has that
sine, $k$ is negative, and the light cannot leave. Handling the flip inside the function means the
caller can always pass the object's outward normal and the material's $n_{\text{outside}}/n_{\text{inside}}$.
:::
:::

:::exercise [hard] Möller–Trumbore ray-triangle intersection
Write `ray_triangle(o, d, v0, v1, v2, eps=1e-9)` returning `(t, u, v)` for a hit with $t > 10^{-4}$,
where $(u, v)$ are the barycentric weights of `v1` and `v2`, or `None`. Algorithm: $\mathbf{e}_1 = \mathbf{v}_1 - \mathbf{v}_0$,
$\mathbf{e}_2 = \mathbf{v}_2 - \mathbf{v}_0$, $\mathbf{p} = \mathbf{d}\times\mathbf{e}_2$, $\det = \mathbf{e}_1\cdot\mathbf{p}$
(parallel if $|\det| < \varepsilon$), $\mathbf{s} = \mathbf{o} - \mathbf{v}_0$, $u = (\mathbf{s}\cdot\mathbf{p})/\det$,
$\mathbf{q} = \mathbf{s}\times\mathbf{e}_1$, $v = (\mathbf{d}\cdot\mathbf{q})/\det$, $t = (\mathbf{e}_2\cdot\mathbf{q})/\det$;
reject unless $u \ge 0$, $v \ge 0$, $u + v \le 1$.

```python starter
import numpy as np

def ray_triangle(o, d, v0, v1, v2, eps=1e-9):
    pass
```

```python tests
import numpy as np
v0, v1, v2 = np.array([0, 0, -2.0]), np.array([1, 0, -2.0]), np.array([0, 1, -2.0])
hit = ray_triangle([0.2, 0.3, 0], [0, 0, -1], v0, v1, v2)
assert hit is not None and np.allclose(hit, (2, 0.2, 0.3)), "t = 2, weights of v1 and v2 = (0.2, 0.3)"
assert ray_triangle([0.8, 0.8, 0], [0, 0, -1], v0, v1, v2) is None, "outside: u + v > 1"
assert ray_triangle([0.2, 0.3, 0], [0, 0, 1], v0, v1, v2) is None, "triangle behind the ray"
assert ray_triangle([0.2, 0.3, 0], [1, 0, 0], v0, v1, v2) is None, "parallel ray"
hit = ray_triangle([0.2, 0.3, -4], [0, 0, 1], v0, v1, v2)
assert hit is not None and np.isclose(hit[0], 2), "hits from the back as well"
o, d = np.array([0.1, 0.1, 1.0]), np.array([0.05, 0.1, -1.0])
t, u, v = ray_triangle(o, d, v0, v1, v2)
assert np.allclose(o + t * d, (1 - u - v) * v0 + u * v1 + v * v2), "the hit point matches the barycentrics"
```

:::hint
Use `np.cross` and `@`. Return early as soon as one test fails: after `det`, after `u`, after `v`,
and finally if `t <= 1e-4`. Compute `inv = 1 / det` once.
:::

:::solution
```python
import numpy as np

def ray_triangle(o, d, v0, v1, v2, eps=1e-9):
    o, d, v0, v1, v2 = (np.asarray(a, dtype=float) for a in (o, d, v0, v1, v2))
    e1, e2 = v1 - v0, v2 - v0
    p = np.cross(d, e2)
    det = e1 @ p
    if abs(det) < eps:
        return None                       # ray parallel to the triangle's plane
    inv = 1.0 / det
    s = o - v0
    u = (s @ p) * inv
    if u < 0 or u > 1:
        return None
    q = np.cross(s, e1)
    v = (d @ q) * inv
    if v < 0 or u + v > 1:
        return None
    t = (e2 @ q) * inv
    return (float(t), float(u), float(v)) if t > 1e-4 else None
```
The ray equation $\mathbf{o} + t\mathbf{d} = \mathbf{v}_0 + u\mathbf{e}_1 + v\mathbf{e}_2$ is three linear equations
in $(t, u, v)$: $[-\mathbf{d}\ \mathbf{e}_1\ \mathbf{e}_2](t, u, v)^\top = \mathbf{s}$. Cramer's rule solves it with
determinants, and each determinant of three vectors is a **scalar triple product**, which is why
only two cross products appear. Testing $u$ before computing $\mathbf{q}$ rejects most misses early.
The algorithm needs no precomputed plane equation, so it suits meshes that move every frame.
:::
:::

:::summary
- A **ray** is $\mathbf{o} + t\mathbf{d}$, $t > 0$. Ray tracing loops over pixels: one **primary ray** per pixel, find the nearest hit, shade it.
- Ray-sphere is a quadratic ($t = -b \pm \sqrt{b^2 - c'}$); ray-plane is linear; ray-triangle uses **Möller–Trumbore**, which also returns barycentrics.
- **Shadow rays** test whether a light is visible. Offset secondary rays by $\varepsilon\mathbf{N}$ to avoid **shadow acne**.
- Mirrors trace a **reflected** ray $\mathbf{d} - 2(\mathbf{d}\cdot\mathbf{N})\mathbf{N}$; glass also traces a **refracted** ray by Snell's law, mixes the two with the Fresnel factor, and reflects totally beyond the critical angle. Recursion needs a depth limit.
- **Monte Carlo** sampling (many random shadow rays to an area light, jittered primary rays) gives soft shadows and anti-aliasing; noise falls as $1/\sqrt{n}$. **Path tracing** solves the rendering equation this way.
- **BVHs** cut the cost per ray from $O(n)$ to about $O(\log n)$; modern GPUs traverse them in hardware.
:::
