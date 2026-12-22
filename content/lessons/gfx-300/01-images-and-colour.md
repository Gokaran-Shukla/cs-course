---
title: "Images and colour"
minutes: 75
objectives:
  - "Store and address a raster image as a NumPy array, with a clear convention for pixel centres"
  - "Explain the RGB colour model, luminance and why colours are 3-vectors"
  - "Convert between sRGB and linear light, and say which one to compute in"
  - "Composite images with alpha using the over operator"
  - "Draw shapes from implicit functions and anti-alias them by supersampling"
---

Take a pure black pixel and a pure white pixel and average them. The answer is obviously
`(0 + 255) / 2 = 127.5`, a mid grey. Now put a fine black-and-white stripe pattern on your screen
next to a patch filled with grey 128 and step back until the stripes blur together. On almost every
screen the stripes look clearly *lighter* than the "average" patch. Something in that innocent
average is wrong, and the same mistake darkens blurred photos, muddies resized images and makes
lighting calculations look plasticky. This lesson builds the foundations the rest of the module
stands on: what an image *is* in memory, what the numbers in a pixel mean, and how to compute with
them correctly.

## A raster image is an array

A **raster image** is a rectangular grid of **pixels** (picture elements), each holding a colour.
Its **resolution** is the number of pixels, written width × height: a 4K frame is
$3840 \times 2160 \approx 8.3$ million pixels. A colour image stores one number per **channel**
per pixel, usually three channels: red, green and blue.

In NumPy, an image is simply an array of shape `(height, width, 3)`. Note the order: **rows first**.
`img[i, j]` is the pixel in row `i` (counting down from the top) and column `j` (counting right
from the left). Two numeric conventions are common:

| Storage | Type | Range | Used for |
|---|---|---|---|
| 8 bits per channel | `uint8` | 0 to 255 | files (PNG, JPEG), screens |
| floating point | `float32`/`float64` | 0.0 to 1.0 (or more) | all computation |

Throughout this module we compute in floats from 0 to 1 and convert to bytes only at the end.
Integers overflow silently (`np.uint8(200) + np.uint8(100)` is 44) and they cannot hold the
intermediate values a calculation needs.

```python run
import numpy as np
import matplotlib.pyplot as plt

H, W = 4, 6
img = np.zeros((H, W, 3))          # black, shape (rows, columns, channels)
img[0, :] = [1, 0, 0]              # top row red
img[:, 0] = [0, 0, 1]              # left column blue
img[2, 3] = [1, 1, 0]              # one yellow pixel at row 2, column 3
print("shape:", img.shape, " pixels:", H * W, " numbers stored:", img.size)
print("pixel at row 2, column 3:", img[2, 3])

as_bytes = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
print("as bytes:", as_bytes[2, 3], as_bytes.dtype)

plt.imshow(img, interpolation="nearest")
plt.title("img[i, j]: row i down, column j across")
```

### Pixel centres and continuous coordinates

Geometry happens in continuous coordinates, but pixels are discrete. We need a rule linking
them, and getting it wrong shifts every picture by half a pixel. The convention used in this
module (and by OpenGL, Direct3D and most renderers) is:

* The continuous **x** axis points right and **y** points down, both measured in pixels from the
  top-left corner of the image.
* Pixel `(i, j)` covers the unit square $j \le x < j + 1$, $i \le y < i + 1$.
* Its **centre** is at $(x, y) = (j + 0.5,\ i + 0.5)$.

```text
   x=0     x=1     x=2
y=0 +-------+-------+
    |   .   |   .   |    the dots are pixel centres:
    | (0,0) | (0,1) |    pixel (0,0) has centre (0.5, 0.5)
y=1 +-------+-------+    pixel (0,1) has centre (1.5, 0.5)
    |   .   |   .   |
    | (1,0) | (1,1) |
y=2 +-------+-------+
```

So "the image is 6 pixels wide" means the continuous x range is $[0, 6]$, and the pixel
centres are at $0.5, 1.5, \dots, 5.5$. `np.meshgrid` builds the centre coordinates of every pixel
at once, which is the key to fast image code in NumPy: compute a formula on whole arrays, never
loop over pixels in Python.

```python run
import numpy as np

H, W = 3, 4
ys, xs = np.mgrid[0:H, 0:W] + 0.5      # ys[i, j] = i + 0.5, xs[i, j] = j + 0.5
print("x of each pixel centre:\n", xs)
print("y of each pixel centre:\n", ys)
```

## Colour as a vector

Light is a mixture of wavelengths, but the human eye has only three kinds of colour receptor
(cones), sensitive to long, medium and short wavelengths. That is why three numbers are enough to
reproduce almost any colour we can see: a screen emits a mixture of three **primaries**, red,
green and blue, and the **RGB colour model** records how much of each. Mixing light is **additive**:
red plus green light gives yellow, all three at full strength give white.

Because colours add like light, it is natural to treat a colour as a **3-vector** and do linear
algebra with it. Two operations appear everywhere:

* **Scaling** by a number: $0.5\,(1, 0.8, 0.2)$ is the same hue, half as bright.
* **Component-wise multiplication** (the **Hadamard product**, written $\odot$): a white light
  $(1,1,1)$ hitting a red paint that reflects $(0.8, 0.1, 0.1)$ gives reflected light
  $(1,1,1)\odot(0.8, 0.1, 0.1)$. A green light on the same paint gives
  $(0,1,0)\odot(0.8,0.1,0.1) = (0, 0.1, 0)$: almost black. NumPy's `*` does exactly this.

The eye is not equally sensitive to the three primaries. The **luminance** $Y$, the perceived
brightness of a colour, is a weighted sum that is dominated by green. For the primaries used by
sRGB screens (the Rec. 709 primaries) it is

$$
Y = 0.2126\,R + 0.7152\,G + 0.0722\,B,
$$

where $R, G, B$ must be **linear** light values (the next section explains what that means).
This is how a correct colour-to-greyscale conversion works; averaging the three channels equally
makes blues far too bright.

Other colour models exist for other jobs. **HSV** (hue, saturation, value) describes colour the way
a painter thinks: hue is the angle around a colour wheel. It is handy for colour pickers and for
generating palettes, but it is not good for computing with light. Python's standard library has
`colorsys` for conversions:

```python run
import colorsys
for name, rgb in [("red", (1, 0, 0)), ("yellow", (1, 1, 0)), ("teal", (0, 0.5, 0.5))]:
    h, s, v = colorsys.rgb_to_hsv(*rgb)
    print(f"{name:7s} RGB={rgb}  ->  hue={h*360:5.1f} deg, sat={s:.2f}, value={v:.2f}")
```

## Gamma and sRGB: the numbers are not brightness

Here is the answer to the opening puzzle. The byte stored in an image file is **not** proportional
to the amount of light the screen emits. Human vision is roughly logarithmic: we are much better
at telling dark shades apart than bright ones. If bytes were spread evenly in light, most of the
256 levels would be wasted on bright shades we cannot distinguish and the darks would show visible
steps (**banding**). So images are stored with a non-linear **transfer function** that spends more
codes on the darks. The standard one for screens and the web is **sRGB**.

Write $c$ for a stored sRGB value scaled to $[0, 1]$ and $\ell$ for **linear** light (proportional
to the number of photons). Then

$$
\ell = \begin{cases} c / 12.92 & c \le 0.04045 \\ \left(\dfrac{c + 0.055}{1.055}\right)^{2.4} & c > 0.04045 \end{cases}
\qquad
c = \begin{cases} 12.92\,\ell & \ell \le 0.0031308 \\ 1.055\,\ell^{1/2.4} - 0.055 & \ell > 0.0031308. \end{cases}
$$

Overall the curve is close to $\ell \approx c^{2.2}$, which is why people call this **gamma**
encoding and $2.2$ the gamma. Decoding from stored values to light is sometimes called
"linearising".

```python run
import numpy as np
import matplotlib.pyplot as plt

def srgb_to_linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

def linear_to_srgb(l):
    l = np.asarray(l, dtype=float)
    return np.where(l <= 0.0031308, 12.92 * l, 1.055 * np.maximum(l, 0) ** (1 / 2.4) - 0.055)

print("stored byte 128 is", round(float(srgb_to_linear(128 / 255)), 4), "of full light")
print("half the light (0.5) is stored as byte", round(float(linear_to_srgb(0.5)) * 255, 1))

c = np.linspace(0, 1, 200)
plt.plot(c, srgb_to_linear(c), label="sRGB value -> linear light")
plt.plot(c, c, "--", label="straight line")
plt.xlabel("stored value c"); plt.ylabel("light emitted")
plt.legend(); plt.title("The sRGB curve spends more codes on the darks")
```

Byte 128 emits only about **22%** of full light, not 50%. Half the light is byte **188**. That is
the opening puzzle solved: fine stripes of black and white emit, on average, half of full light,
which our eye sees as the same grey as byte 188, not byte 128.

The rule that follows is the most important rule in this lesson:

:::important Compute in linear light, store in sRGB
Light adds linearly, so **every physical calculation (blending, blurring, resizing, lighting,
anti-aliasing) must be done on linear values**. Decode sRGB inputs (images, colour pickers) to
linear first, do the maths, then encode back to sRGB once, at the very end, for display or saving.
Values that are already data rather than colour (normals, depths, masks) are never gamma-encoded.
:::

:::example Halving an image the right way
**Problem.** An image is made of alternating one-pixel black and white columns. Shrink it to half
its width by averaging each pair of columns. What grey should each output pixel be?

**Plan.** Do the average twice, once naively on stored sRGB values and once in linear light, and
compare both with what the eye sees.

**Solution.**

1. Naive: $(0 + 1)/2 = 0.5$ in sRGB, byte 128, which emits 22% light. Too dark.
2. Correct: decode both pixels to linear ($0$ and $1$; the curve fixes the end points), average to
   $0.5$, encode: $1.055 \cdot 0.5^{1/2.4} - 0.055 = 0.735$, byte 188.

```python run
import numpy as np
import matplotlib.pyplot as plt

def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def linear_to_srgb(l):
    return np.where(l <= 0.0031308, 12.92 * l, 1.055 * np.maximum(l, 0) ** (1 / 2.4) - 0.055)

stripes = np.tile([0.0, 1.0], (60, 40))            # 60 x 80, alternating columns
naive = stripes.reshape(60, 40, 2).mean(axis=2)     # average pairs in sRGB
lin = srgb_to_linear(stripes).reshape(60, 40, 2).mean(axis=2)
correct = linear_to_srgb(lin)
print("naive value:", naive[0, 0], " correct value:", round(float(correct[0, 0]), 3))

fig, ax = plt.subplots(1, 3, figsize=(9, 3))
for a, im, t in zip(ax, [stripes, np.repeat(naive, 2, axis=1), np.repeat(correct, 2, axis=1)],
                    ["original stripes", "naive average (128)", "linear average (188)"]):
    a.imshow(im, cmap="gray", vmin=0, vmax=1, interpolation="nearest"); a.set_title(t); a.axis("off")
```

**Check.** Squint at the three panels (or step back from your screen). The stripes blend into a
grey that matches the right-hand panel, not the middle one. (If the stripes shimmer, your browser
is rescaling the figure: zoom so that each stripe is one screen pixel.)
:::

## Transparency and compositing

Images are often layered: a sprite over a background, text over a video, a window over a desktop.
Each pixel of the top layer carries a fourth channel, **alpha** ($\alpha$), the fraction of the
pixel it covers: 1 is opaque, 0 is fully transparent, 0.5 is half covered. An image with alpha is
called **RGBA**.

The rule for putting a **source** pixel $(C_s, \alpha_s)$ over a **destination** pixel
$(C_d, \alpha_d)$ is the **over operator**, from Porter and Duff's 1984 paper *Compositing Digital
Images*. It is easiest with **premultiplied alpha**, where the stored colour has already been
multiplied by its alpha ($C' = \alpha C$):

$$
C'_{\text{out}} = C'_s + (1 - \alpha_s)\, C'_d, \qquad \alpha_{\text{out}} = \alpha_s + (1 - \alpha_s)\,\alpha_d.
$$

Read it as: "the source shows through its own coverage, and the destination shows through
whatever the source leaves uncovered". Premultiplied alpha is what GPUs and compositors use
internally, because the formula is the same for colour and alpha, and because filtering
(blurring, resizing) a premultiplied image does not create dark fringes around edges: a fully
transparent pixel is $(0,0,0,0)$ whatever colour it nominally had. As with blending, alpha
compositing is a linear-light operation.

```python run
import numpy as np

def over(src, dst):
    """Premultiplied RGBA 'src over dst'. Arrays of shape (..., 4)."""
    a = src[..., 3:4]
    return src + (1 - a) * dst

red_half = np.array([0.5, 0, 0, 0.5])    # red at 50% coverage, premultiplied: (0.5*1, 0, 0, 0.5)
blue = np.array([0, 0, 1, 1.0])          # opaque blue
print("half red over blue:", over(red_half, blue))
print("blue over half red:", over(blue, red_half))
print("half red over nothing:", over(red_half, np.zeros(4)))
```

Note that `over` is not commutative: the order of layers matters, as it does with paper.

## Drawing shapes with implicit functions

How do you draw a disc of radius $r$ centred at $(c_x, c_y)$? Write an **implicit function** whose
sign says inside or outside:

$$
f(x, y) = (x - c_x)^2 + (y - c_y)^2 - r^2, \qquad \text{inside} \iff f < 0.
$$

Evaluate $f$ at every pixel centre with NumPy and the result is a Boolean **mask**. This idea,
"test every sample point against the shape", is the seed of rasterisation in lesson 3.

```python run
import numpy as np
import matplotlib.pyplot as plt

H, W = 24, 24
ys, xs = np.mgrid[0:H, 0:W] + 0.5
mask = (xs - 12) ** 2 + (ys - 12) ** 2 < 8 ** 2
print("pixels inside:", mask.sum(), "  exact area pi r^2 =", round(np.pi * 64, 1))
plt.imshow(mask, cmap="gray", interpolation="nearest")
plt.title("One sample per pixel: jagged edges")
```

The count is close to the true area, but the edge is a staircase of **jaggies**. Each pixel is
either fully in or fully out, although many edge pixels are only partly covered. This is
**aliasing**: we have represented a shape with infinitely sharp edges using too few samples, and
the lost detail reappears as a false pattern. The fix is to estimate the fraction of each pixel
the shape covers and use that fraction as the pixel's intensity (or alpha).

:::example Anti-aliasing by supersampling
**Problem.** Draw the same disc with smooth edges by estimating each pixel's coverage.

**Plan.** Take $n \times n$ sample points evenly spread inside each pixel (**supersampling**), test
each against the disc, and average. With $n = 4$ each pixel gets 16 samples and coverage values
$0, \tfrac{1}{16}, \dots, 1$.

**Solution.**

1. Sub-sample offsets inside a unit pixel are $(k + 0.5)/n$ for $k = 0, \dots, n-1$.
2. For each of the $n^2$ offsets, build the mask for the whole image at once and add it up.
3. Divide by $n^2$ to get coverage in $[0, 1]$.

```python run
import numpy as np
import matplotlib.pyplot as plt

def disc_coverage(cx, cy, r, W, H, n=4):
    rows, cols = np.mgrid[0:H, 0:W]
    cov = np.zeros((H, W))
    for a in range(n):
        for b in range(n):
            x = cols + (b + 0.5) / n
            y = rows + (a + 0.5) / n
            cov += (x - cx) ** 2 + (y - cy) ** 2 < r * r
    return cov / n ** 2

cov = disc_coverage(12, 12, 8, 24, 24)
print("sum of coverage:", round(cov.sum(), 2), "  exact area:", round(np.pi * 64, 2))
print("edge pixel values:", np.unique(cov.round(3))[:6], "...")
plt.imshow(cov, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
plt.title("16 samples per pixel: smooth edges")
```

**Check.** The summed coverage is now very close to $\pi r^2 \approx 201.06$, and the edge pixels
take in-between values. When you use coverage as an intensity, remember it is a fraction of
*light*: treat it as linear and encode to sRGB for display.
:::

Supersampling costs $n^2$ times the work. Lesson 3 shows how GPUs reduce that cost, and lesson 6
how ray tracers spread their samples randomly instead of on a grid.

## Bit depth and banding

With 8 bits per channel there are only 256 levels. In a slow gradient, such as a sky, each level
covers a wide band of pixels and the steps become visible as **banding**. Two remedies exist:
store more bits (high-dynamic-range formats use 16-bit or 32-bit floats per channel), or add a
little structured noise before rounding, called **dithering**, which trades visible steps for
fine grain the eye averages away. Error-diffusion dithering, such as the Floyd–Steinberg
algorithm, passes each pixel's rounding error on to its unprocessed neighbours so that local
averages are preserved. You will implement it in the last exercise.

:::warning Common mistakes
1. **Swapping x and y.** `img[y, x]` is right, `img[x, y]` is wrong (and only crashes when the
   image is not square, so the bug hides in square test images).
2. **Doing maths on `uint8`.** `img_uint8 * 2` wraps around past 255 without any warning. Convert
   with `img.astype(float) / 255` first.
3. **Blending, blurring or lighting in sRGB.** The results come out too dark at the edges and in
   the mid-tones. Decode to linear first, encode once at the end.
4. **Applying gamma twice, or to data.** Encoding an already-encoded image washes it out. Normal
   maps, depth maps and alpha are data, not colours: never gamma-encode them.
5. **Forgetting the half-pixel.** Pixel centres are at $j + 0.5$, not $j$. Sampling at integer
   corners shifts every image by half a pixel, which shows when you scale images up and down.
6. **Mixing straight and premultiplied alpha.** Feeding a straight-alpha image to the
   premultiplied `over` makes edges too bright; the opposite makes dark halos. Know which you have.
:::

:::quiz Quick check
- q: "A NumPy image `img` has shape `(480, 640, 3)`. Which statements are true? Select all that apply."
  type: multi
  options: ["It is 640 pixels wide and 480 pixels high", "`img[10, 20]` is the pixel 10 columns from the left and 20 rows from the top", "It stores 921,600 numbers", "Pixel `img[0, 0]` has its centre at continuous coordinates (0.5, 0.5)"]
  answer: [A, C, D]
  solution: |
    1. The shape is (rows, columns, channels): 480 rows high, 640 columns wide, so A is true.
    2. Indexing is `img[row, column]`, so `img[10, 20]` is row 10 (down) and column 20 (across). B swaps them, so B is false.
    3. 480 × 640 × 3 = 921,600 numbers, so C is true.
    4. Pixel (0, 0) covers the unit square from (0, 0) to (1, 1); its centre is (0.5, 0.5), so D is true.
- q: "An sRGB image stores the value 128 out of 255 in every channel. Roughly what fraction of full light does the screen emit?"
  options: ["50%", "22%", "73%", "8%"]
  answer: B
  solution: |
    1. Scale to [0, 1]: c = 128/255 = 0.502.
    2. Decode: ((0.502 + 0.055)/1.055)^2.4 = 0.528^2.4 ≈ 0.216.
    3. So about **22%**. 50% would be true only if the encoding were linear, which is the opening mistake. 73% is the sRGB value of 50% light, the inverse question. 8% is too small.
- q: "In which of these operations should the pixel values be linear light rather than sRGB? Select all that apply."
  type: multi
  options: ["Averaging pixels to shrink an image", "Adding the light from two lamps", "Saving the final image as a PNG for the web", "Blending a semi-transparent sprite over a background"]
  answer: [A, B, D]
  solution: |
    1. Shrinking averages light, so it must be linear (A).
    2. Light from two lamps adds physically, so it is linear (B).
    3. A PNG for the web is expected to hold sRGB values, so you **encode** to sRGB just before saving; C is the one place sRGB is right.
    4. Alpha blending mixes light from two layers, so it is linear (D).
- q: "Premultiplied source (0.3, 0.3, 0, 0.6) is composited over opaque destination (0, 0, 1, 1). What is the result?"
  options: ["(0.3, 0.3, 0.4, 1)", "(0.3, 0.3, 1, 1.6)", "(0.18, 0.18, 0.4, 1)", "(0.3, 0.3, 0.6, 1)"]
  answer: A
  solution: |
    1. Use C_out = C_s + (1 - α_s) C_d with α_s = 0.6, so 1 - α_s = 0.4.
    2. Red: 0.3 + 0.4·0 = 0.3. Green: 0.3 + 0.4·0 = 0.3. Blue: 0 + 0.4·1 = 0.4.
    3. Alpha: 0.6 + 0.4·1 = 1.
    4. Result **(0.3, 0.3, 0.4, 1)**. B adds without the (1 - α) factor; C multiplies the already-premultiplied colour by alpha a second time; D uses α instead of 1 - α.
:::

## Exercises

:::exercise [easy] Correct greyscale
Write `to_grey(img)` that takes a **linear** RGB image of shape `(H, W, 3)` and returns its
luminance, an array of shape `(H, W)`, using the Rec. 709 weights $0.2126, 0.7152, 0.0722$.

```python starter
import numpy as np

def to_grey(img):
    # your code here
    pass
```

```python tests
import numpy as np
img = np.zeros((2, 3, 3)); img[0, 0] = [1, 0, 0]; img[0, 1] = [0, 1, 0]; img[0, 2] = [0, 0, 1]; img[1] = 1
g = to_grey(img)
assert g.shape == (2, 3), "the result should have one value per pixel"
assert np.allclose(g[0], [0.2126, 0.7152, 0.0722]), "pure primaries give their own weights"
assert np.allclose(g[1], 1.0), "white must have luminance 1"
```

:::solution
```python
import numpy as np

def to_grey(img):
    return img @ np.array([0.2126, 0.7152, 0.0722])
```
`img @ w` contracts the last axis (the channels) with the weight vector, giving a weighted sum
per pixel in one vectorised step. `(img * w).sum(axis=-1)` is equivalent. The weights add up to 1,
so white stays white. Green dominates because the eye is most sensitive to it.
:::
:::

:::exercise [easy] The sRGB transfer functions
Write `srgb_to_linear(c)` and `linear_to_srgb(l)` that work element-wise on NumPy arrays (or plain
numbers) using the exact piecewise formulas from the lesson. They must be inverses of each other.

```python starter
import numpy as np

def srgb_to_linear(c):
    pass

def linear_to_srgb(l):
    pass
```

```python tests
import numpy as np
x = np.linspace(0, 1, 101)
assert np.allclose(linear_to_srgb(srgb_to_linear(x)), x), "the two functions must be inverses"
assert abs(float(srgb_to_linear(128 / 255)) - 0.2158605) < 1e-5, "byte 128 is about 21.6% light"
assert abs(float(linear_to_srgb(0.5)) - 0.7353570) < 1e-5, "half light is about 0.735 in sRGB"
assert abs(float(srgb_to_linear(0.02)) - 0.02 / 12.92) < 1e-12, "small values use the linear segment"
```

:::solution
```python
import numpy as np

def srgb_to_linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

def linear_to_srgb(l):
    l = np.asarray(l, dtype=float)
    return np.where(l <= 0.0031308, 12.92 * l, 1.055 * np.maximum(l, 0) ** (1 / 2.4) - 0.055)
```
`np.where(cond, a, b)` picks `a` where the condition holds and `b` elsewhere, so the piecewise
definition becomes one vectorised line. The short linear segment near black avoids the infinite
slope a pure power curve has at zero. `np.maximum(l, 0)` guards against tiny negative values,
which would give `nan` under a fractional power (NumPy evaluates both branches of `np.where`).
:::
:::

:::exercise [medium] Layers with the over operator
Write `over(src, dst)` for **premultiplied** RGBA arrays of any shape ending in 4, and
`flatten(layers)` that composites a list of layers, given **bottom first**, onto a transparent
background and returns the result.

```python starter
import numpy as np

def over(src, dst):
    pass

def flatten(layers):
    pass
```

```python tests
import numpy as np
blue = np.array([0, 0, 1, 1.0]); half_red = np.array([0.5, 0, 0, 0.5]); clear = np.zeros(4)
assert np.allclose(over(half_red, blue), [0.5, 0, 0.5, 1]), "half red over blue"
assert np.allclose(over(clear, blue), blue), "a transparent source changes nothing"
assert np.allclose(over(blue, half_red), blue), "an opaque source hides everything below"
assert np.allclose(flatten([blue, half_red]), [0.5, 0, 0.5, 1]), "layers are given bottom first"
img = np.zeros((2, 2, 4)); img[..., :] = half_red
assert np.allclose(flatten([img, img])[0, 0], [0.75, 0, 0, 0.75]), "two half layers cover 75%"
```

:::hint
Use `src[..., 3:4]` (not `src[..., 3]`) for the alpha, so it keeps a trailing axis of length 1
and broadcasts over the four channels. For `flatten`, start from `np.zeros_like(layers[0])` and put
each layer over the running result.
:::

:::solution
```python
import numpy as np

def over(src, dst):
    a = src[..., 3:4]
    return src + (1 - a) * dst

def flatten(layers):
    out = np.zeros_like(np.asarray(layers[0], dtype=float))
    for layer in layers:           # bottom first, so each new layer goes on top
        out = over(layer, out)
    return out
```
With premultiplied alpha the same formula handles the colour channels and the alpha channel, so
`over` is one line. Two half-covering layers leave $0.5 \times 0.5 = 0.25$ uncovered, so the
result covers 75%, and since both are red the premultiplied red is 0.75. Because `over` is
associative, you could also combine the top layers first, which compositors use to cache groups.
:::
:::

:::exercise [medium] A mask from pixel centres
Write `ring_mask(W, H, cx, cy, r_in, r_out)` returning a Boolean array of shape `(H, W)` that is
`True` for every pixel whose **centre** lies in the ring $r_{in}^2 \le (x-c_x)^2 + (y-c_y)^2 < r_{out}^2$.
Use no Python loops.

```python starter
import numpy as np

def ring_mask(W, H, cx, cy, r_in, r_out):
    pass
```

```python tests
import numpy as np
m = ring_mask(10, 6, 5, 3, 1, 2)
assert m.shape == (6, 10), "shape must be (H, W)"
assert m.dtype == bool
assert not m[2, 4] and not m[2, 5], "centres (4.5, 2.5) and (5.5, 2.5) are inside the hole"
assert m[2, 6], "centre (6.5, 2.5) is at distance about 1.58: in the ring"
assert not m[0, 0], "far corner is outside"
assert m.sum() == 8, f"expected 8 pixels in the ring, got {m.sum()}"
```

:::hint
`ys, xs = np.mgrid[0:H, 0:W] + 0.5` gives the centre coordinates. Compute the squared distance once
and combine two comparisons with `&`.
:::

:::solution
```python
import numpy as np

def ring_mask(W, H, cx, cy, r_in, r_out):
    ys, xs = np.mgrid[0:H, 0:W] + 0.5
    d2 = (xs - cx) ** 2 + (ys - cy) ** 2
    return (d2 >= r_in ** 2) & (d2 < r_out ** 2)
```
A ring is the intersection of "outside the small disc" and "inside the big disc", so its implicit
test is two comparisons joined with `&` (element-wise and; Python's `and` does not work on
arrays). Comparing squared distances avoids a square root per pixel. The centre $(5, 3)$ lies on
a pixel corner, so the four pixels around it have centres at distance $\sqrt{0.5} \approx 0.71$
and fall in the hole.
:::
:::

:::exercise [hard] Coverage of any shape
Generalise supersampling. Write `coverage(inside, W, H, n)` where `inside(x, y)` is a function
that takes two arrays of continuous coordinates and returns a Boolean array. Return the
`(H, W)` array of coverage fractions using an $n \times n$ grid of samples per pixel, placed at
$(j + (b + 0.5)/n,\ i + (a + 0.5)/n)$.

```python starter
import numpy as np

def coverage(inside, W, H, n):
    pass
```

```python tests
import numpy as np
disc = lambda x, y: (x - 8) ** 2 + (y - 8) ** 2 < 25
c = coverage(disc, 16, 16, 8)
assert c.shape == (16, 16)
assert abs(c.sum() - np.pi * 25) < 0.5, f"total coverage {c.sum():.2f} should be close to 25 pi"
assert c[8, 8] == 1.0 and c[0, 0] == 0.0, "interior pixels are 1, far pixels 0"
half = coverage(lambda x, y: x < 2.5, 4, 2, 4)
assert np.allclose(half[:, 2], 0.5), "a vertical edge through a pixel's middle covers half of it"
assert np.allclose(half[:, :2], 1) and np.allclose(half[:, 3], 0)
```

:::hint
Loop over the $n^2$ sub-sample offsets (that loop is short) but never over pixels: for each
offset build `x` and `y` arrays for the whole image from `np.mgrid` and call `inside` once.
:::

:::solution
```python
import numpy as np

def coverage(inside, W, H, n):
    rows, cols = np.mgrid[0:H, 0:W].astype(float)
    total = np.zeros((H, W))
    for a in range(n):
        for b in range(n):
            total += inside(cols + (b + 0.5) / n, rows + (a + 0.5) / n)
    return total / (n * n)
```
Passing the shape as a function separates *what* to draw from *how* to sample it, which is the
design every renderer uses. The error in the total area shrinks as $n$ grows because only the
pixels along the edge are uncertain, each by at most a few sub-samples, and the errors of
neighbouring edge pixels partly cancel. The vertical edge at $x = 2.5$ splits pixel column 2 exactly in half,
and with 4 samples across, exactly 2 lie on each side.
:::
:::

:::exercise [hard] Floyd–Steinberg dithering
Write `dither(img)` that turns a greyscale image with values in $[0, 1]$ into an image of only 0s
and 1s by **error diffusion**. Visit pixels row by row, left to right. Round each pixel to 0 or 1
(threshold 0.5), compute the error `old - new`, and add it to the not-yet-visited neighbours with
the Floyd–Steinberg weights: right $\tfrac{7}{16}$, below-left $\tfrac{3}{16}$, below
$\tfrac{5}{16}$, below-right $\tfrac{1}{16}$ (skip neighbours outside the image). Do not change the
input array.

```python starter
import numpy as np

def dither(img):
    pass
```

```python tests
import numpy as np
flat = np.full((40, 40), 0.3)
d = dither(flat)
assert set(np.unique(d)) <= {0.0, 1.0}, "output must be only 0s and 1s"
assert abs(d.mean() - 0.3) < 0.02, f"mean {d.mean():.3f} should stay close to 0.3"
assert np.all(flat == 0.3), "the input must not be modified"
ramp = np.tile(np.linspace(0, 1, 64), (32, 1))
dr = dither(ramp)
assert abs(dr[:, :16].mean() - ramp[:, :16].mean()) < 0.05, "local averages are preserved"
assert np.all(dither(np.ones((3, 3))) == 1) and np.all(dither(np.zeros((3, 3))) == 0)
```

:::hint
Copy the image to a float array first (`img.astype(float).copy()`). This algorithm is
inherently sequential, because each pixel depends on errors from the ones before it, so a double
Python loop is the right tool here. Check `j + 1 < W`, `j - 1 >= 0` and `i + 1 < H` before each
update.
:::

:::solution
```python
import numpy as np

def dither(img):
    a = np.asarray(img, dtype=float).copy()
    H, W = a.shape
    for i in range(H):
        for j in range(W):
            old = a[i, j]
            new = 1.0 if old >= 0.5 else 0.0
            a[i, j] = new
            err = old - new
            if j + 1 < W:
                a[i, j + 1] += err * 7 / 16
            if i + 1 < H:
                if j - 1 >= 0:
                    a[i + 1, j - 1] += err * 3 / 16
                a[i + 1, j] += err * 5 / 16
                if j + 1 < W:
                    a[i + 1, j + 1] += err * 1 / 16
    return a
```
Every bit of rounding error is passed forward (the four weights sum to 1), so the total
brightness of the output matches the input except for error pushed off the bottom and right
edges. That is why the mean stays close to 0.3 even though every pixel is 0 or 1. For a correct
appearance on screen you would dither the *linear* values and display the binary result, which
needs no encoding because 0 and 1 are the same in both spaces.
:::
:::

:::summary
- A raster image is an array of shape `(height, width, channels)`; index it `img[row, column]`. Compute in floats in $[0, 1]$, convert to bytes only at the end.
- Pixel `(i, j)` covers $[j, j+1) \times [i, i+1)$ with its **centre** at $(j + 0.5, i + 0.5)$; `np.mgrid` gives every centre at once.
- Colours are 3-vectors: scale them, add them, and multiply them component-wise (light times reflectance). Luminance is $0.2126R + 0.7152G + 0.0722B$ in linear light.
- Stored images use the non-linear **sRGB** curve; byte 128 emits only about 22% light. **Compute in linear light, encode to sRGB once at the end.**
- **Alpha** is coverage. With **premultiplied** alpha, "over" is $C_s + (1-\alpha_s)C_d$ for colour and alpha alike, and order matters.
- Shapes can be drawn by testing every pixel against an **implicit function**; one sample per pixel causes **aliasing**, and **supersampling** estimates coverage to anti-alias.
- Limited bit depth causes **banding**; dithering trades steps for fine noise.
:::
