---
title: "The GPU pipeline"
minutes: 95
objectives:
  - "Name the stages of the graphics pipeline, which are programmable, and what flows between them"
  - "Read and write simple GLSL vertex and fragment shaders, and follow a minimal WebGL program"
  - "Think in data-parallel terms by emulating a fragment shader with NumPy"
  - "Explain how GPU hardware runs shaders: SIMT warps, divergence, 2 × 2 quads and memory bandwidth"
  - "Clip triangles in homogeneous clip space and configure depth testing and blending"
---

At 60 frames per second a game has 16.7 milliseconds to draw everything: a few million triangles,
eight million pixels, each pixel lit by several lights and textured several times. A modern CPU core
running the NumPy rasteriser of lesson 3 would not finish one frame in a minute. The graphics card
does it with time to spare, not because each of its cores is fast (they are slower than a CPU
core) but because it has thousands of them, and because the problem has been cut into stages whose
work is almost perfectly independent. Every vertex can be transformed on its own; every pixel can be
shaded on its own. This lesson puts together everything in the module as the hardware sees it: the
pipeline, the small programs called **shaders** that you write for it, and the reasons some shaders
run fast and others crawl.

## The pipeline

A **graphics processing unit** (GPU) implements the rasterisation pipeline of lessons 2 to 5 as a
chain of stages. Some are fixed hardware you configure with switches; the **programmable** ones run
your shaders.

```text
 CPU: application       buffers of vertices, textures, uniforms; "draw 3000 triangles"
        |
 [1] vertex fetch       read each vertex's attributes (position, normal, uv) from buffers
 [2] VERTEX SHADER      programmable: once per vertex -> clip-space position + outputs
 [3] primitive assembly group vertices into triangles
 [4] clipping           cut triangles against the view frustum, in clip space
 [5] divide + viewport  x/w, y/w, z/w -> NDC -> pixel coordinates; back-face culling
 [6] rasteriser         which pixels each triangle covers; interpolate outputs (perspective-correct)
 [7] FRAGMENT SHADER    programmable: once per covered pixel -> colour (texture lookups, lighting)
 [8] per-fragment ops   depth test, stencil test, blending with what is already there
        |
     framebuffer        the colour and depth images; shown on screen
```

Each stage hands the next a stream of independent items: vertices, then triangles, then
**fragments** (a candidate pixel, with interpolated values, that may still be rejected by the depth
test). Stages run simultaneously on different items, like a factory assembly line, and within a
stage thousands of items are processed at once.

Before about 2001, stages 2 and 7 were fixed too: you could pick from a menu of lighting models
(Blinn-Phong with up to eight lights) and texture blends. Making them programmable turned GPUs from
fixed drawing machines into general parallel computers, and later stages were added (geometry and
**tessellation** shaders that create triangles, **mesh shaders** that replace the front of the
pipeline, and **compute shaders** that skip the pipeline entirely). GPUs are now the workhorses of
machine learning for exactly this reason.

## Shaders in GLSL

Shaders are written in C-like **shading languages**: GLSL for OpenGL and WebGL, HLSL for Direct3D,
MSL for Metal, WGSL for WebGPU. They look like C (prog-211) with built-in vector and matrix types.
Here is a complete pair implementing per-pixel Blinn-Phong with a texture: Phong *shading* from
lesson 4, with the texture lookup of lesson 5.

```glsl
#version 300 es
// ---------- vertex shader: runs once per vertex ----------
in vec3 aPosition;          // attributes: per-vertex data from buffers
in vec3 aNormal;
in vec2 aUV;

uniform mat4 uModel;        // uniforms: the same for every vertex in a draw call
uniform mat4 uViewProj;
uniform mat3 uNormalMatrix; // inverse transpose of the model's 3x3 part (lesson 2)

out vec3 vWorldPos;         // outputs, interpolated across the triangle for the fragment shader
out vec3 vNormal;
out vec2 vUV;

void main() {
    vec4 world = uModel * vec4(aPosition, 1.0);   // w = 1: a point
    vWorldPos = world.xyz;
    vNormal = uNormalMatrix * aNormal;
    vUV = aUV;
    gl_Position = uViewProj * world;              // clip-space position: the one required output
}
```

```glsl
#version 300 es
// ---------- fragment shader: runs once per covered pixel ----------
precision highp float;
in vec3 vWorldPos;          // interpolated (perspective-correctly) by the rasteriser
in vec3 vNormal;
in vec2 vUV;

uniform sampler2D uAlbedo;  // a texture, sampled with the filtering set on the CPU side
uniform vec3 uLightPos;
uniform vec3 uEye;

out vec4 fragColour;

void main() {
    vec3 N = normalize(vNormal);                  // interpolated normals are not unit length
    vec3 L = normalize(uLightPos - vWorldPos);
    vec3 V = normalize(uEye - vWorldPos);
    vec3 H = normalize(L + V);
    vec3 kd = texture(uAlbedo, vUV).rgb;          // mipmapped, trilinear lookup in hardware
    float diff = max(dot(N, L), 0.0);
    float spec = diff > 0.0 ? pow(max(dot(N, H), 0.0), 64.0) : 0.0;
    vec3 colour = kd * (0.05 + diff) + vec3(0.3) * spec;
    fragColour = vec4(pow(colour, vec3(1.0 / 2.2)), 1.0);   // approximate sRGB encode
}
```

The three kinds of input are the core vocabulary. **Attributes** vary per vertex. **Uniforms** are
constant for a whole draw call (matrices, light positions, textures). **Varyings** (`out` in the vertex
shader, `in` in the fragment shader) carry values from vertices to fragments, interpolated by the
fixed-function rasteriser. GLSL writes `M * v` with column vectors, as we have, but stores matrices
**column by column** in memory; uploading a NumPy matrix needs a transpose (or the `transpose`
flag of `uniformMatrix4fv`, which WebGL requires to be false, so you transpose yourself).

The CPU side, in WebGL, sets everything up and asks for the draw. Stripped to its bones (no error
handling):

```javascript
const gl = canvas.getContext("webgl2");
const prog = gl.createProgram();
for (const [type, src] of [[gl.VERTEX_SHADER, vsSource], [gl.FRAGMENT_SHADER, fsSource]]) {
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);                 // compiled by the driver, at run time, for this GPU
  gl.attachShader(prog, s);
}
gl.linkProgram(prog);
gl.useProgram(prog);

const buf = gl.createBuffer();         // upload vertex data once; it then lives in GPU memory
gl.bindBuffer(gl.ARRAY_BUFFER, buf);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(interleavedVertices), gl.STATIC_DRAW);
const loc = gl.getAttribLocation(prog, "aPosition");
gl.enableVertexAttribArray(loc);
gl.vertexAttribPointer(loc, 3, gl.FLOAT, false, 32, 0);   // 3 floats, stride 32 bytes, offset 0
// ... the same for aNormal (offset 12) and aUV (offset 24)

gl.uniformMatrix4fv(gl.getUniformLocation(prog, "uViewProj"), false, viewProjColumnMajor);
gl.enable(gl.DEPTH_TEST);              // the z-buffer of lesson 3
gl.enable(gl.CULL_FACE);               // back-face culling
gl.clearColor(0.1, 0.1, 0.1, 1.0);
gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
gl.drawArrays(gl.TRIANGLES, 0, vertexCount);   // one draw call: the whole pipeline runs
```

Every call that changes state or issues a draw costs CPU time in the driver, so renderers group
objects that share a shader and textures and draw them together (**batching**), or draw many copies
of one mesh in a single call (**instancing**).

:::example Following one vertex through the pipeline
**Problem.** A vertex at object position $(1, 1, 1)$ has model matrix "translate by $(0, 0, -4)$", the
camera sits at the origin looking down $-z$ (view matrix = identity), and the projection is
$90°$, aspect 1, near 1, far 10. The window is $800 \times 800$ with the default depth range $[0, 1]$.
Find `gl_Position`, the NDC coordinates and the window coordinates.

**Plan.** Multiply by $P\,V\,M$, divide by $w$, then apply the viewport map (lesson 3) and map NDC
depth $[-1, 1]$ to window depth $[0, 1]$ by $(z_n + 1)/2$.

**Solution.**

1. World (and camera) position: $(1, 1, -3)$.
2. With $c = 1/\tan 45° = 1$: $x_c = 1$, $y_c = 1$, $w_c = 3$, and
   $z_c = \tfrac{11}{-9}(-3) + \tfrac{20}{-9} = 1.444$.
3. NDC: $(1/3, 1/3, 0.481)$.
4. Window: $x = \tfrac{1/3 + 1}{2} \cdot 800 = 533.3$, $y = \tfrac{1 - 1/3}{2} \cdot 800 = 266.7$,
   depth $= (0.481 + 1)/2 = 0.741$.

```python run
import numpy as np

def perspective(fovy_deg, aspect, near, far):
    c = 1 / np.tan(np.radians(fovy_deg) / 2)
    return np.array([[c / aspect, 0, 0, 0], [0, c, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]])

M = np.eye(4); M[2, 3] = -4                 # translate by (0, 0, -4)
V = np.eye(4)
P = perspective(90, 1, 1, 10)
gl_Position = P @ V @ M @ np.array([1, 1, 1, 1.0])
ndc = gl_Position[:3] / gl_Position[3]
W = H = 800
window = ((ndc[0] + 1) / 2 * W, (1 - ndc[1]) / 2 * H, (ndc[2] + 1) / 2)
print("gl_Position:", np.round(gl_Position, 3))
print("NDC:        ", np.round(ndc, 3))
print("window:     ", np.round(window, 3))
```

**Check.** The point is up and to the right of the view axis, and it lands in the upper-right
quarter of the window (small y means near the top). Its depth $0.741$ is well past the middle even
though the point is only 3 units into a 1-to-10 frustum: the non-linear depth of lesson 3. (OpenGL
itself puts the window origin at the bottom left; we keep the image convention of this module, with
y down.)
:::

## Thinking like a GPU: a fragment shader in NumPy

A fragment shader is a function from one pixel's inputs to one colour, run for every pixel
independently. NumPy expresses exactly the same idea: write the formula once, on whole arrays. That
makes NumPy a good laboratory for shader ideas. Shader programmers commonly draw shapes with
**signed distance functions** (SDFs): a function that gives the distance to the shape's surface,
negative inside. The SDF of a circle is $\lVert\mathbf{p} - \mathbf{c}\rVert - r$. GLSL's `smoothstep`
turns it into an anti-aliased edge about one pixel wide, a cheap alternative to the supersampling
of lesson 1.

```python run
import numpy as np
import matplotlib.pyplot as plt

# GLSL built-ins, element-wise like the real ones
def clamp(x, a, b): return np.minimum(np.maximum(x, a), b)
def mix(a, b, t): return a * (1 - t) + b * t
def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)

def fragment_shader(frag_x, frag_y, W, H):
    """Called 'once per pixel' -- here on all pixels at once."""
    uv = np.stack([frag_x / H, frag_y / H], -1)                # aspect-correct coordinates
    px = 1.0 / H                                               # one pixel in uv units
    background = mix(np.array([0.1, 0.1, 0.2]), np.array([0.3, 0.2, 0.4]), (frag_y / H)[..., None])
    d1 = np.linalg.norm(uv - [0.45, 0.5], axis=-1) - 0.3       # SDF of a circle
    d2 = np.abs(np.linalg.norm(uv - [1.05, 0.5], axis=-1) - 0.25) - 0.03   # SDF of a ring
    a1 = 1 - smoothstep(-px, px, d1)                           # coverage, anti-aliased
    a2 = 1 - smoothstep(-px, px, d2)
    col = mix(background, np.array([1.0, 0.6, 0.1]), a1[..., None])
    col = mix(col, np.array([0.2, 0.9, 0.7]), a2[..., None])
    return col

W, H = 240, 160
fy, fx = np.mgrid[0:H, 0:W] + 0.5                              # gl_FragCoord: pixel centres
img = fragment_shader(fx, fy, W, H)
print("pixels shaded:", W * H)
print("circle centre:", img[80, 72].round(3), " on its edge:", img[80, 119].round(3), " just outside:", img[80, 122].round(3))
plt.imshow(img); plt.axis("off"); plt.title("A fragment shader, emulated with NumPy")
```

Two things to notice. First, the function has no loops over pixels and no pixel reads another
pixel's result: that independence is what lets a GPU run millions of copies at once. Second, the
same rule constrains real shaders: a fragment shader cannot read the colour its neighbour is about to
write. Effects that need neighbours (blur, edge detection, bloom) render to a texture first and read
it in a second **pass**.

## How the hardware runs shaders

**SIMT.** A GPU is built from many **streaming multiprocessors** (NVIDIA's name; others say compute
units). Each runs threads in groups of 32 (NVIDIA's **warps**) or 32 to 64 (AMD's **wavefronts**)
that execute the **same instruction at the same time** on different data, a style called **SIMT**
(single instruction, multiple threads). One warp might be 32 neighbouring fragments, all running the
fragment shader in lock step.

**Divergence.** What happens at an `if` when some threads of a warp take one branch and the rest the
other? The warp cannot be in two places at once, so it runs **both** branches one after the other,
with the threads that did not take a branch masked off (doing nothing) while it runs. This is
**branch divergence**: a warp pays for every branch that *any* of its threads takes. Coherent
branches, where neighbouring pixels agree (a branch on a uniform, or on which object was hit), are
cheap; branches that flip from pixel to pixel can double the cost or worse.

**Latency hiding.** A texture read from GPU memory takes hundreds of cycles. Instead of caching
everything like a CPU, a GPU keeps many warps resident and switches to another warp whenever one is
waiting, at no cost. That needs registers for all those warps, so a shader that uses many registers
reduces how many warps fit (**occupancy**) and can run slower than its instruction count suggests.

**Quads and derivatives.** Fragments are shaded in $2\times 2$ blocks called **quads**, even at a
triangle's edge where some of the four lie outside it (those "helper" fragments are computed and
thrown away). The reason is derivatives: GLSL's `dFdx(v)` and `dFdy(v)` return the difference of any
value between horizontal and vertical neighbours in the quad. The texture unit uses exactly these
differences of the texture coordinates to choose the mip level, the $\partial u/\partial x$ of
lesson 5. A side effect: tiny triangles that cover one pixel still cost a whole quad, which is why
very dense meshes shade inefficiently.

**Bandwidth and overdraw.** Each fragment may read several texels and read and write the depth
and colour buffers. Moving bytes, not arithmetic, is often the limit. Two counter-measures: **early
depth testing** runs the depth test *before* the fragment shader when the shader does not change
depth, so hidden fragments are never shaded (sorting opaque objects front to back helps it).
**Deferred shading** renders surface properties (normal, albedo, roughness, depth) to several
textures in a first pass, the **G-buffer**, then lights each screen pixel once, so expensive
lighting is never spent on fragments that end up hidden.

:::example The price of divergence
**Problem.** A fragment shader has an `if`: one branch (an expensive reflection) costs 100 cycles, the
other (plain diffuse) costs 20. Warps have 32 threads. What does a warp cost when (a) all its pixels
take the cheap branch, (b) all take the expensive one, (c) they are mixed? A floor uses the expensive
branch on alternate tiles of a checkerboard; compare tiles 8 pixels wide with tiles 1 pixel wide,
when each warp covers an $8 \times 4$ block of pixels.

**Plan.** A warp pays for each branch that at least one of its threads takes. Model it in NumPy.

**Solution.**

```python run
import numpy as np

def warp_cost(takes_expensive, cheap=20, expensive=100):
    """Cycles for one warp: it runs every branch that any of its threads takes."""
    return cheap * (~takes_expensive).any() + expensive * takes_expensive.any()

print("(a) all cheap:    ", warp_cost(np.zeros(32, bool)))
print("(b) all expensive:", warp_cost(np.ones(32, bool)))
print("(c) mixed:        ", warp_cost(np.arange(32) % 2 == 0))

H, W = 64, 64
ys, xs = np.mgrid[0:H, 0:W]
for tile in [8, 1]:
    expensive = ((xs // tile + ys // tile) % 2).astype(bool)
    total = 0
    for wy in range(0, H, 4):
        for wx in range(0, W, 8):                 # each warp shades an 8 x 4 block of pixels
            total += warp_cost(expensive[wy:wy + 4, wx:wx + 8].ravel())
    ideal = (20 * (~expensive).sum() + 100 * expensive.sum()) / 32
    print(f"tiles {tile} px wide: {total} cycles, vs {ideal:.0f} if there were no divergence")
```

**Check.** (a) 20 and (b) 100 cycles; (c) 120, more than either, because the warp runs both branches.
With 8-pixel tiles, every $8\times 4$ warp block lies inside one tile, so no warp diverges and the total
matches the ideal. With 1-pixel tiles every warp is mixed and pays 120 instead of an average of 60:
twice as slow, for the same picture content. Data layout, not just arithmetic, decides GPU speed.
:::

## Clipping, depth and blending: the fixed-function stages

**Clipping.** Triangles that cross the edge of the view frustum must be cut, and this happens in
**clip space**, before the divide by $w$. Why not after? A vertex behind the camera has $w < 0$;
dividing by it flips its x and y to the opposite side of the screen, so a triangle with one vertex
behind you would be drawn as a huge garbage triangle across the screen. In clip space the frustum is
the region $-w \le x, y, z \le w$, six half-spaces with linear boundaries such as $z + w \ge 0$ (the
near plane), so a triangle can be clipped against each plane in turn with straight-line
interpolation. The classic algorithm is **Sutherland–Hodgman** (1974): walk round the polygon's
edges, keep vertices on the inside, and insert the intersection point wherever an edge crosses the
plane. A triangle clipped by one plane becomes a quadrilateral, which is split back into
triangles. In practice GPUs clip only against the near plane (and planes at a generous **guard band**
far off-screen), because the rasteriser's bounding box already ignores pixels outside the screen.

**Depth test.** After the fragment shader (or before it, with early-z), the fragment's depth is compared
with the depth buffer using a configurable comparison (`gl.depthFunc(gl.LESS)` is lesson 3's z-buffer).

**Blending.** The fragment's colour is then combined with the colour already in the framebuffer by

$$
C_{\text{out}} = f_s \cdot C_{\text{src}} + f_d \cdot C_{\text{dst}},
$$

with **blend factors** chosen from a menu: `ONE`, `ZERO`, `SRC_ALPHA`, `ONE_MINUS_SRC_ALPHA` and
others. `(ONE, ZERO)` replaces (the default); `(SRC_ALPHA, ONE_MINUS_SRC_ALPHA)` is lesson 1's over
operator for straight alpha; `(ONE, ONE_MINUS_SRC_ALPHA)` is "over" for premultiplied alpha;
`(ONE, ONE)` adds, which suits glowing particles and fire. Because "over" depends on order,
transparent objects are drawn *after* all opaque ones, sorted back to front, with depth writes
turned off: the painter's algorithm survives exactly where the z-buffer cannot help.

## Beyond the classic pipeline

The pipeline in this lesson is the model behind OpenGL and WebGL. Newer APIs (Vulkan, Direct3D 12,
Metal and WebGPU) expose the same stages but make the programmer manage memory, synchronisation and
command buffers explicitly, which cuts driver overhead and lets many CPU threads record work in
parallel. **Compute shaders** run arbitrary data-parallel kernels on the same hardware, which is how
games do physics, particles, culling and post-processing, and how CUDA and similar platforms do
machine learning. And since 2018 the pipeline has had a ray-tracing sibling: a **ray-generation
shader** launches rays, fixed-function hardware traverses the BVH of lesson 6, and **hit shaders**
shade the results. Modern games mix both: rasterise what the camera sees directly, ray trace the
reflections, shadows and bounced light.

:::warning Common mistakes
1. **Uploading row-major matrices.** GLSL expects columns first. A transposed view-projection matrix
   usually shows up as nothing on screen at all, or a stretched sliver.
2. **Not normalising interpolated vectors** in the fragment shader. Varyings are interpolated
   linearly; a normal halfway between two unit normals is shorter than 1.
3. **Divergent branches in hot shaders.** A branch that differs between neighbouring pixels costs
   both sides. Prefer arithmetic selects (`mix`, `step`) for cheap alternatives, and arrange work so
   that neighbours agree.
4. **Clipping after the divide.** Vertices behind the camera have $w < 0$ and flip across the screen.
   Clip in clip space.
5. **Drawing transparent objects in the wrong order**, or with depth writes on. Draw opaque first,
   then transparent back to front with depth testing on and depth writing off.
6. **Forgetting that shaders cannot see neighbours' outputs.** Anything that reads other pixels needs
   a separate pass through a texture.
:::

:::quiz Quick check
- q: "Which pipeline stages run code that the programmer writes in the classic OpenGL/WebGL pipeline? Select all that apply."
  type: multi
  options: ["The vertex shader", "The rasteriser", "The fragment shader", "The depth test"]
  answer: [A, C]
  solution: |
    1. The vertex shader (A) and the fragment shader (C) are the programmable stages: you supply GLSL for them.
    2. The rasteriser (B) is fixed-function hardware: you configure culling and the like, but you do not write its code.
    3. The depth test (D) is also fixed-function, configured with calls such as `gl.depthFunc`.
- q: "In GLSL, which kind of variable has the same value for every vertex of a draw call?"
  options: ["An attribute (`in` in the vertex shader)", "A uniform", "A varying (`out` in the vertex shader)", "`gl_Position`"]
  answer: B
  solution: |
    1. **Uniforms** are set from the CPU and stay constant for the draw call: matrices, lights, textures.
    2. Attributes (A) come from buffers and differ per vertex.
    3. Varyings (C) are per-vertex outputs that the rasteriser interpolates per fragment.
    4. `gl_Position` (D) is the per-vertex clip-space output.
- q: "A warp of 32 threads reaches an if/else. 31 threads take the `if` branch (40 cycles) and one takes the `else` branch (200 cycles). How many cycles does the warp spend on the two branches?"
  options: ["40", "200", "240", "45"]
  answer: C
  solution: |
    1. Threads in a warp execute in lock step, so the warp runs each branch that any thread takes.
    2. Both branches are taken, so it runs 40 + 200 = **240** cycles, with the idle threads masked off.
    3. A and B pretend only one branch runs. D averages per thread, which is not how SIMT hardware executes.
- q: "Why is clipping done in clip space, before the perspective divide?"
  options: ["Because dividing by a negative w (a vertex behind the camera) flips it to the wrong side of the screen", "Because clip space has fewer dimensions than NDC", "Because the divide is too expensive to do for vertices that will be clipped", "Because the fragment shader needs clip-space coordinates"]
  answer: A
  solution: |
    1. A vertex behind the camera has w < 0. Dividing by it reverses the signs of x and y, sending the vertex to the opposite side of the screen.
    2. A triangle with such a vertex would be drawn as a large wrong triangle. In clip space the frustum's planes are linear, so edges can be cut correctly before any division: **A**.
    3. B is false: clip space has four coordinates, NDC three. C is a minor saving, not the reason. D is false: fragment shaders receive window-space `gl_FragCoord` and interpolated varyings.
:::

## Exercises

:::exercise [easy] GLSL built-ins in Python
Write NumPy versions of four GLSL built-ins, element-wise: `step(edge, x)` (0 where `x < edge`, else
1), `clamp(x, lo, hi)`, `mix(a, b, t)` and `smoothstep(e0, e1, x)` (0 below `e0`, 1 above `e1`,
$3t^2 - 2t^3$ in between with $t = (x - e_0)/(e_1 - e_0)$).

```python starter
import numpy as np

def step(edge, x):
    pass

def clamp(x, lo, hi):
    pass

def mix(a, b, t):
    pass

def smoothstep(e0, e1, x):
    pass
```

```python tests
import numpy as np
x = np.array([-1.0, 0.0, 0.25, 0.5, 1.0, 2.0])
assert np.allclose(step(0.5, x), [0, 0, 0, 1, 1, 1]), "step is 1 at x == edge"
assert np.allclose(clamp(x, 0, 1), [0, 0, 0.25, 0.5, 1, 1])
assert np.allclose(mix(10.0, 20.0, x[1:5]), [10, 12.5, 15, 20])
assert np.allclose(mix(np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), 0.25), [0.75, 0, 0.25]), "mix works on vectors"
assert np.allclose(smoothstep(0, 1, x), [0, 0, 0.15625, 0.5, 1, 1])
assert np.allclose(smoothstep(2.0, 4.0, np.array([3.0])), [0.5])
```

:::solution
```python
import numpy as np

def step(edge, x):
    return np.where(np.asarray(x) < edge, 0.0, 1.0)

def clamp(x, lo, hi):
    return np.minimum(np.maximum(x, lo), hi)

def mix(a, b, t):
    return np.asarray(a) * (1 - np.asarray(t)) + np.asarray(b) * np.asarray(t)

def smoothstep(e0, e1, x):
    t = clamp((np.asarray(x, dtype=float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)
```
These four functions do most of the work in real shaders, because they replace branches with
arithmetic: `mix(a, b, step(e, x))` chooses between `a` and `b` without an `if`, so a warp never
diverges. `smoothstep` is the same curve as lesson 5's value noise; with edges one pixel apart it
anti-aliases an SDF edge.
:::
:::

:::exercise [easy] Inside the frustum?
Write `inside_clip(v)` for a clip-space vertex `v = (x, y, z, w)` returning `True` when it lies in
the view frustum $-w \le x, y, z \le w$ (boundary included). A vertex with $w \le 0$ is never inside.

```python starter
import numpy as np

def inside_clip(v):
    pass
```

```python tests
assert inside_clip((0, 0, 0, 1))
assert inside_clip((2, -2, 2, 2)), "on the boundary counts"
assert not inside_clip((2.1, 0, 0, 2)), "too far right"
assert not inside_clip((0, 0, -3, 2)), "in front of the near plane"
assert not inside_clip((0, 0, 0, -1)), "behind the camera"
assert not inside_clip((-1, -1, -1, -1)), "w < 0 must not sneak through"
assert not inside_clip((0, 0, 0, 0)), "w = 0 is never inside"
```

:::solution
```python
import numpy as np

def inside_clip(v):
    x, y, z, w = v
    return bool(w > 0 and -w <= x <= w and -w <= y <= w and -w <= z <= w)
```
After dividing by a positive $w$ these inequalities become $-1 \le x_n, y_n, z_n \le 1$, the NDC cube;
testing before the divide avoids dividing at all. When $w < 0$ the interval $[-w, w]$ is empty, so
the chained comparisons already fail; the explicit $w > 0$ check also rejects the degenerate vertex
$(0, 0, 0, 0)$, which would otherwise pass every comparison and then cause a division by zero.
:::
:::

:::exercise [medium] From object space to the window
Write `to_window(p, MVP, W, H)` that takes an object-space 3-point and the combined $4\times 4$
matrix $P\,V\,M$, and returns `(x, y, depth)`: pixel coordinates with y down, and depth mapped from
NDC $[-1, 1]$ to $[0, 1]$.

```python starter
import numpy as np

def to_window(p, MVP, W, H):
    pass
```

```python tests
import numpy as np
def perspective(fovy_deg, aspect, near, far):
    c = 1 / np.tan(np.radians(fovy_deg) / 2)
    return np.array([[c / aspect, 0, 0, 0], [0, c, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]])
M = np.eye(4); M[2, 3] = -4
x, y, d = to_window([1, 1, 1], perspective(90, 1, 1, 10) @ M, 800, 800)
assert np.allclose([x, y, d], [533.333, 266.667, 0.740741], atol=1e-3), "the worked example"
x, y, d = to_window([0, 0, -1], perspective(60, 2, 1, 100), 200, 100)
assert np.allclose([x, y, d], [100, 50, 0]), "a point on the near plane, dead ahead: centre, depth 0"
x, y, d = to_window([0, 0, -100], perspective(60, 2, 1, 100), 200, 100)
assert np.isclose(d, 1), "the far plane has depth 1"
```

:::solution
```python
import numpy as np

def to_window(p, MVP, W, H):
    clip = MVP @ np.append(np.asarray(p, dtype=float), 1.0)
    ndc = clip[:3] / clip[3]
    return ((ndc[0] + 1) / 2 * W, (1 - ndc[1]) / 2 * H, (ndc[2] + 1) / 2)
```
This is the vertex shader (`MVP @ p`) followed by the three fixed-function steps after it: the
divide, the viewport map and the depth-range map. The depth buffer stores the last value, so near
plane $= 0$ and far plane $= 1$, with most of the range spent close to the camera.
:::
:::

:::exercise [medium] Blend factors
Write `blend(src, dst, sfactor, dfactor)` for RGBA colours (NumPy arrays of 4 values, straight
alpha) that computes $f_s \cdot \text{src} + f_d \cdot \text{dst}$ for all four channels, where each
factor is one of the strings `"ONE"`, `"ZERO"`, `"SRC_ALPHA"`, `"ONE_MINUS_SRC_ALPHA"`, `"DST_ALPHA"`.

```python starter
import numpy as np

def blend(src, dst, sfactor, dfactor):
    pass
```

```python tests
import numpy as np
red_half = np.array([1, 0, 0, 0.5]); blue = np.array([0, 0, 1, 1.0])
assert np.allclose(blend(red_half, blue, "ONE", "ZERO"), red_half), "the default replaces"
assert np.allclose(blend(red_half, blue, "SRC_ALPHA", "ONE_MINUS_SRC_ALPHA"), [0.5, 0, 0.5, 0.75])
assert np.allclose(blend(red_half, blue, "ONE", "ONE"), [1, 0, 1, 1.5]), "additive blending can exceed 1 before clamping"
assert np.allclose(blend(red_half, np.array([0, 1, 0, 0.2]), "DST_ALPHA", "ZERO"), [0.2, 0, 0, 0.1])
```

:::hint
Build a small dictionary inside the function mapping each name to its number, computed from
`src[3]` and `dst[3]`, then return `f[sfactor] * src + f[dfactor] * dst`.
:::

:::solution
```python
import numpy as np

def blend(src, dst, sfactor, dfactor):
    src = np.asarray(src, dtype=float); dst = np.asarray(dst, dtype=float)
    f = {"ONE": 1.0, "ZERO": 0.0, "SRC_ALPHA": src[3],
         "ONE_MINUS_SRC_ALPHA": 1 - src[3], "DST_ALPHA": dst[3]}
    return f[sfactor] * src + f[dfactor] * dst
```
`(SRC_ALPHA, ONE_MINUS_SRC_ALPHA)` is lesson 1's "over" for straight alpha in the colour channels.
Notice its alpha channel: $0.5 \cdot 0.5 + 0.5 \cdot 1 = 0.75$, not the correct coverage of 1 that
"over" should give, because the same factors are applied to alpha. Real APIs let you set separate
factors for alpha (`blendFuncSeparate`) for exactly this reason, or you use premultiplied alpha with
`(ONE, ONE_MINUS_SRC_ALPHA)`, which gets both right.
:::
:::

:::exercise [hard] Clipping against the near plane
Write `clip_near(poly)` implementing Sutherland–Hodgman for one plane. `poly` is a list of clip-space
vertices `(x, y, z, w)` (NumPy arrays) forming a convex polygon in order. Keep the part where
$d(\mathbf{v}) = z + w \ge 0$ and return the clipped polygon as a list of arrays (empty if nothing
is left). For each edge from $\mathbf{a}$ to $\mathbf{b}$: if $\mathbf{a}$ is inside, output it; if
the edge crosses the plane, also output the crossing $\mathbf{a} + s(\mathbf{b} - \mathbf{a})$ with
$s = d(\mathbf{a}) / (d(\mathbf{a}) - d(\mathbf{b}))$.

```python starter
import numpy as np

def clip_near(poly):
    pass
```

```python tests
import numpy as np
A = np.array([0, 0, 0, 1.0]); B = np.array([1, 0, 0, 1.0]); C = np.array([0, 1, 0, 1.0])
out = clip_near([A, B, C])
assert len(out) == 3 and all(np.allclose(p, q) for p, q in zip(out, [A, B, C])), "fully inside: unchanged"
behind = [np.array([0, 0, -3, 1.0]), np.array([1, 0, -3, 1.0]), np.array([0, 1, -3, 1.0])]
assert clip_near(behind) == [], "fully outside: nothing left"
P = np.array([0, 0, -3, 1.0])                           # d = -2: outside
out = clip_near([A, B, P])
assert len(out) == 4, "cutting one corner off a triangle leaves a quadrilateral"
for v in out:
    assert v[2] + v[3] >= -1e-12, "every output vertex must be inside or on the plane"
assert any(np.allclose(v, [0, 0, -1, 1]) for v in out), "the edge from A to P crosses the plane at s = 1/2"
out = clip_near([np.array([0, 0, 1.0, 1]), np.array([0, 0, -3.0, 1]), np.array([1, 0, -3.0, 1])])
assert len(out) == 3, "keeping one corner of a triangle leaves a smaller triangle"
```

:::hint
Loop `for i in range(n)` with `a = poly[i]` and `b = poly[(i + 1) % n]` so the last edge wraps round
to the first vertex. Compute `da = a[2] + a[3]` and `db = b[2] + b[3]`. Output `a` when `da >= 0`.
The edge crosses when one of `da`, `db` is negative and the other is not: `(da >= 0) != (db >= 0)`.
:::

:::solution
```python
import numpy as np

def clip_near(poly):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = np.asarray(poly[i], float), np.asarray(poly[(i + 1) % n], float)
        da, db = a[2] + a[3], b[2] + b[3]
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):                   # the edge crosses the plane
            s = da / (da - db)
            out.append(a + s * (b - a))
    return out
```
Every vertex attribute is linear along an edge *in clip space* (that is why we clip before the
divide), so the crossing is a plain linear interpolation, and $d$ itself is linear, which makes
$s = d_a/(d_a - d_b)$ the exact point where $d = 0$. Each edge contributes zero, one or two vertices,
so a triangle can become a quadrilateral; a convex polygon stays convex. Running the same function
for each of the six planes $w \pm x$, $w \pm y$, $w \pm z \ge 0$ clips to the whole frustum. The
output polygon is then split into a fan of triangles for the rasteriser.
:::
:::

:::exercise [hard] Measuring divergence
Write `simt_cost(takes_a, cost_a, cost_b, warp=32)` where `takes_a` is a 1D Boolean array saying, for
each thread in launch order, whether it takes branch A (cost `cost_a`) or branch B (cost `cost_b`).
Threads are grouped into consecutive warps of size `warp` (the last may be partial). Return a tuple
`(cycles, efficiency)`: the total cycles over all warps, where each warp pays for each branch any of
its threads takes, and the **efficiency**, defined as the ideal cost $\sum_{\text{threads}} \text{cost}/\text{warp}$
(as if no thread ever idled) divided by `cycles`.

```python starter
import numpy as np

def simt_cost(takes_a, cost_a, cost_b, warp=32):
    pass
```

```python tests
import numpy as np
c, e = simt_cost(np.ones(64, bool), 10, 50)
assert c == 20 and np.isclose(e, 1.0), "two uniform warps on branch A"
c, e = simt_cost(np.arange(64) % 2 == 0, 10, 50)
assert c == 120 and np.isclose(e, 0.5), "every warp diverges: 60 per warp, half of it wasted"
c, e = simt_cost(np.r_[np.ones(32, bool), np.zeros(32, bool)], 10, 50)
assert c == 60 and np.isclose(e, 1.0), "sorted work does not diverge"
c, e = simt_cost(np.ones(40, bool), 10, 50)
assert c == 20, "a partial last warp still costs a full pass"
assert np.isclose(e, (40 * 10 / 32) / 20)
```

:::hint
Loop `for start in range(0, len(takes_a), warp)` over slices. A slice's cost is
`cost_a * chunk.any() + cost_b * (~chunk).any()`. The ideal is
`(cost_a * takes_a.sum() + cost_b * (~takes_a).sum()) / warp`.
:::

:::solution
```python
import numpy as np

def simt_cost(takes_a, cost_a, cost_b, warp=32):
    takes_a = np.asarray(takes_a, dtype=bool)
    cycles = 0
    for start in range(0, len(takes_a), warp):
        chunk = takes_a[start:start + warp]
        cycles += cost_a * chunk.any() + cost_b * (~chunk).any()
    ideal = (cost_a * takes_a.sum() + cost_b * (~takes_a).sum()) / warp
    return int(cycles), float(ideal / cycles)
```
The third test is the lesson in miniature: the *same* 32 threads on each branch cost 120 cycles when
interleaved and 60 when sorted so each warp is uniform. Real renderers exploit this: ray tracers sort
rays by the material they hit before shading, and particle systems bin particles by type. The
partial warp shows another waste: hardware schedules whole warps, so 40 threads cost as much as 64,
which is why GPU workloads are sized in multiples of 32 or 64.
:::
:::

:::summary
- The **graphics pipeline**: vertex fetch → **vertex shader** → primitive assembly → clipping → divide and viewport → rasteriser → **fragment shader** → depth test and blending → framebuffer. The two shaders are programmable; the rest is configurable fixed function.
- GLSL shaders take **attributes** (per vertex), **uniforms** (per draw call) and **varyings** (interpolated from vertex to fragment). The vertex shader must write `gl_Position` in clip space. GLSL stores matrices column-major.
- Shaders are pure per-item functions, the same pattern as vectorised NumPy; reading neighbours needs another pass.
- GPUs run threads in **SIMT warps**: divergent branches cost both sides; memory latency is hidden by switching warps; fragments are shaded in $2\times 2$ **quads** to provide derivatives (mip selection). Bandwidth and overdraw often dominate; early-z and deferred shading reduce wasted work.
- **Clipping** happens in clip space (Sutherland–Hodgman), because $w < 0$ flips vertices after the divide. **Blending** computes $f_s C_s + f_d C_d$; transparent objects are drawn last, back to front.
- Modern APIs (Vulkan, Direct3D 12, Metal, WebGPU) expose the same stages more explicitly, plus compute shaders and hardware ray tracing.
:::
