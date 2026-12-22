---
title: "Convolutional networks"
minutes: 100
objectives:
  - "Explain how local connectivity, weight sharing and pooling give convolutional networks their efficiency and their behaviour under translation"
  - "Compute convolutions with padding, stride and many channels, and predict output shapes and parameter counts"
  - "Derive and implement the backward pass of a convolution and of max pooling"
  - "Compute receptive fields and describe the classic architectures, including residual connections"
  - "Train a small convolutional network in NumPy and show why it generalises where an MLP does not"
---

A colour photograph of $224 \times 224$ pixels is a vector of 150,528 numbers. Connect it to a hidden layer of only 1,000 units
and you already need 150 million weights, for one layer. Worse, the MLP has no idea that pixel $(10, 10)$ is next to pixel
$(10, 11)$, or that a cat in the top-left corner is the same cat when it appears in the bottom-right; it must learn every
position separately, from separate examples. **Convolutional neural networks** (**CNNs**) build those two facts about images
into the architecture: nearby pixels matter together, and a pattern means the same thing wherever it is. With them, a network
with a few million parameters recognises a thousand kinds of object. This lesson builds convolutions from the definition up to a
working network, and ends with a small experiment that shows, in under a second, what an MLP cannot do.

## Local patterns, shared weights

Three ideas, each a restriction of the fully connected layer:

* **Local connectivity.** Each output unit looks only at a small patch of the input, say $3 \times 3$ pixels, its
  **receptive field**. Edges, corners and textures are local, so little is lost.
* **Weight sharing.** Every patch is processed with the *same* small set of weights, called a **kernel** or **filter**. A
  filter that detects a vertical edge in one place detects it everywhere.
* **Many filters.** A layer applies many filters, each producing its own output image, called a **feature map** or
  **channel**.

Weight sharing gives **translation equivariance**: shift the input, and the feature maps shift by the same amount. Later,
**pooling** summarises a region of a feature map by its maximum or average, which makes the output change little under
small shifts, approximately **translation invariant**. Together they encode a strong, correct prior about images, and you saw
in ai-201 how much a good inductive bias is worth.

## Convolution, padding and stride

For a single-channel input $X$ and a $k \times k$ kernel $K$, the layer computes

$$
Y_{ij} = b + \sum_{u=0}^{k-1}\sum_{v=0}^{k-1} K_{uv}\,X_{i+u,\,j+v}.
$$

Slide the kernel over the image; at each position, multiply element by element and add. (Mathematicians call this
**cross-correlation**; a true **convolution** flips the kernel first. Deep-learning libraries compute cross-correlation and call
it convolution. Since the kernel is learned, the flip makes no difference.)

:::example Detecting edges by hand
**Problem.** An $8 \times 8$ image is dark except for a bright $4 \times 4$ square. Design a $3 \times 3$ kernel that responds
to vertical edges, apply it, and interpret the output.

**Plan.** A vertical edge is a change from left to right. The kernel $\begin{pmatrix}-1 & 0 & 1\\-1 & 0 & 1\\-1 & 0 & 1\end{pmatrix}$
computes "right column minus left column" of each patch: positive for dark-to-bright, negative for bright-to-dark, zero on
flat regions. Its transpose finds horizontal edges.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

def conv2d(X, K):
    k = K.shape[0]
    H, W = X.shape[0] - k + 1, X.shape[1] - k + 1
    Y = np.zeros((H, W))
    for i in range(H):
        for j in range(W):
            Y[i, j] = np.sum(K * X[i:i + k, j:j + k])
    return Y

X = np.zeros((8, 8)); X[2:6, 2:6] = 1.0
K_vert = np.array([[-1, 0, 1], [-1, 0, 1], [-1, 0, 1]], dtype=float)
print("vertical edges:\n", conv2d(X, K_vert).astype(int))
print("horizontal edges:\n", conv2d(X, K_vert.T).astype(int))

fig, ax = plt.subplots(1, 3, figsize=(9, 3))
for a, img, t in zip(ax, [X, conv2d(X, K_vert), conv2d(X, K_vert.T)], ["image", "vertical-edge map", "horizontal-edge map"]):
    a.imshow(img, cmap="RdBu_r", vmin=-3, vmax=3); a.set_title(t); a.axis("off")
plt.show()
```

1. Each output entry is the sum over a $3 \times 3$ window; with no padding the $8 \times 8$ input gives a $6 \times 6$ output.
2. The vertical-edge map is positive in the two columns of windows that straddle the square's left side, negative in the two
   that straddle its right side, and $0$ everywhere else.

**Check.** In a window that crosses the left edge with all three of its rows inside the square's height, the right-hand pixels
are bright and the left-hand ones dark, so the response is $3$; windows near a corner cover only two or one bright rows, giving
$2$ or $1$. The interior of the square and the
background are flat and give 0, as an edge detector should. Early CNN layers learn filters very much like these on their own.
:::

**Padding** adds a border of zeros of width $p$ around the input, so that edge pixels are seen by as many windows as central ones,
and so that the output can keep the input's size. **Stride** $s$ moves the window $s$ pixels at a time, downsampling the output.
For input size $n$, kernel $k$, padding $p$ and stride $s$, the output size is

$$
n_{\text{out}} = \left\lfloor\frac{n + 2p - k}{s}\right\rfloor + 1 .
$$

With $k = 3$, $p = 1$, $s = 1$ ("same" padding) the size is unchanged; with $s = 2$ it roughly halves. (**Dilation** spaces out
the kernel's taps to see a wider area with the same number of weights; it is common in segmentation and audio models.)

## Channels, filters and parameter counts

Real inputs have several channels (red, green and blue), and so do the feature maps inside the network. A convolutional layer
with $C_{\text{in}}$ input channels and $C_{\text{out}}$ output channels has a kernel of shape $C_{\text{out}} \times C_{\text{in}} \times k \times k$:
each output channel sums over *all* input channels,

$$
Y_{f,i,j} = b_f + \sum_{c=1}^{C_{\text{in}}}\sum_{u,v} K_{f,c,u,v}\,X_{c,\,i+u,\,j+v}.
$$

It has $C_{\text{out}}C_{\text{in}}k^2 + C_{\text{out}}$ parameters, independent of the image size. Data come in batches of shape
$N \times C \times H \times W$ (the "NCHW" layout used by PyTorch).

| Layer on a $3 \times 32 \times 32$ input | Output shape | Parameters |
|---|---|---|
| conv $3 \times 3$, 16 filters, padding 1 | $16 \times 32 \times 32$ | $16 \cdot 3 \cdot 9 + 16 = 448$ |
| fully connected to the same output size | $16{,}384$ units | $3072 \cdot 16384 + 16384 \approx 50$ million |
| conv $1 \times 1$, 16 to 4 channels | $4 \times 32 \times 32$ | $4 \cdot 16 + 4 = 68$ |

A **$1 \times 1$ convolution** mixes channels at each pixel without looking at neighbours; it is a cheap way to change the number
of channels and appears in almost every modern architecture.

Loops over pixels are far too slow in Python. The standard trick, **im2col**, gathers every window into a row of a matrix, so the
whole convolution becomes one matrix multiplication, which is how many libraries run convolutions on CPUs and GPUs. NumPy's
`sliding_window_view` builds the windows without copying, and `einsum` does the sums:

```python run
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

def conv_naive(X, K, b):                          # X: N,C,H,W   K: F,C,k,k
    N, C, H, W = X.shape; F, _, k, _ = K.shape
    Y = np.zeros((N, F, H - k + 1, W - k + 1))
    for n in range(N):
        for f in range(F):
            for i in range(H - k + 1):
                for j in range(W - k + 1):
                    Y[n, f, i, j] = np.sum(K[f] * X[n, :, i:i + k, j:j + k]) + b[f]
    return Y

def conv_fast(X, K, b):
    win = sliding_window_view(X, K.shape[2:], axis=(2, 3))       # N, C, Ho, Wo, k, k
    return np.einsum("nchwij,fcij->nfhw", win, K, optimize=True) + b[None, :, None, None]

rng = np.random.default_rng(0)
X, K, b = rng.normal(size=(2, 3, 10, 10)), rng.normal(size=(4, 3, 3, 3)), rng.normal(size=4)
print("output shape:", conv_fast(X, K, b).shape)
print("naive and fast agree:", np.allclose(conv_naive(X, K, b), conv_fast(X, K, b)))

shifted = np.roll(X, 2, axis=3)                   # move the image 2 pixels to the right
Y, Ys = conv_fast(X, K, b), conv_fast(shifted, K, b)
print("equivariance: shifted output == output shifted:", np.allclose(Ys[..., 2:], Y[..., :-2]))
```

The last line checks equivariance directly: away from the wrapped-around border, convolving the shifted image gives the shifted
feature maps.

## Backpropagation through a convolution

The backward pass follows from the same rule as before: every weight is used at many positions, so its gradient sums the
contributions from all of them. In one dimension, with $y_i = \sum_j w_jx_{i+j}$:

$$
\frac{\partial L}{\partial w_j} = \sum_i \bar y_i\,x_{i+j},\qquad
\frac{\partial L}{\partial x_m} = \sum_j \bar y_{m-j}\,w_j .
$$

The weight gradient is a cross-correlation of the input with the output gradient. The input gradient is a sum over the outputs
that $x_m$ fed into, which is a **full convolution**: pad $\bar{\mathbf{y}}$ with $k - 1$ zeros on each side and cross-correlate
it with the *flipped* kernel. Both are convolutions again, so the backward pass costs about the same as the forward pass. In
two dimensions with channels, the same reasoning gives

$$
\bar K_{f,c,u,v} = \sum_{n,i,j}\bar Y_{n,f,i,j}\,X_{n,c,i+u,j+v},\qquad \bar b_f = \sum_{n,i,j}\bar Y_{n,f,i,j},
$$

and $\bar X$ is the full convolution of $\bar Y$ with the kernel flipped in both spatial directions and transposed in its
channel axes. With `sliding_window_view` each is one `einsum`, which the next block checks against finite differences:

```python run
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

def conv_forward(X, K, b):
    win = sliding_window_view(X, K.shape[2:], axis=(2, 3))
    return np.einsum("nchwij,fcij->nfhw", win, K, optimize=True) + b[None, :, None, None]

def conv_backward(dY, X, K):
    k = K.shape[2]
    win = sliding_window_view(X, (k, k), axis=(2, 3))
    dK = np.einsum("nchwij,nfhw->fcij", win, dY, optimize=True)
    db = dY.sum(axis=(0, 2, 3))
    dYp = np.pad(dY, ((0, 0), (0, 0), (k - 1, k - 1), (k - 1, k - 1)))     # full convolution
    winY = sliding_window_view(dYp, (k, k), axis=(2, 3))
    dX = np.einsum("nfhwij,fcij->nchw", winY, K[:, :, ::-1, ::-1], optimize=True)
    return dX, dK, db

rng = np.random.default_rng(1)
X, K, b = rng.normal(size=(2, 3, 6, 6)), rng.normal(size=(4, 3, 3, 3)), rng.normal(size=4)
C = rng.normal(size=(2, 4, 4, 4))                 # L = sum(C * Y), so dY = C
L = lambda X, K, b: np.sum(C * conv_forward(X, K, b))
dX, dK, db = conv_backward(C, X, K)

def worst_error(A, G, f):
    worst = 0
    for idx in np.ndindex(A.shape):
        old = A[idx]; A[idx] = old + 1e-6; up = f(); A[idx] = old - 1e-6; dn = f(); A[idx] = old
        worst = max(worst, abs((up - dn) / 2e-6 - G[idx]))
    return worst
print("max error dX:", f"{worst_error(X, dX, lambda: L(X, K, b)):.1e}")
print("max error dK:", f"{worst_error(K, dK, lambda: L(X, K, b)):.1e}")
print("max error db:", f"{worst_error(b, db, lambda: L(X, K, b)):.1e}")
```

## Pooling, depth and the classic architectures

A **pooling** layer downsamples each channel separately. **Max pooling** with a $2 \times 2$ window and stride 2 keeps the largest of
each four values, halving height and width; **average pooling** keeps their mean. Pooling has no parameters. Its backward pass
is simple: average pooling spreads each gradient equally over its window; max pooling sends each gradient entirely to the
position that held the maximum (the "winner") and zero to the others. **Global average pooling** averages each whole channel
to one number, turning a $C \times H \times W$ map into a vector of length $C$ for the final classifier, whatever the image size.

Stacking layers grows the receptive field. A unit after $L$ layers with kernel sizes $k_\ell$ and strides $s_\ell$ sees

$$
r_L = 1 + \sum_{\ell=1}^{L}(k_\ell - 1)\prod_{j<\ell}s_j
$$

input pixels in each direction. Two stacked $3 \times 3$ convolutions see $5 \times 5$ with $2 \cdot 9 = 18$ weights per channel
pair instead of 25; three see $7 \times 7$. Strides and pooling multiply the growth, so a deep network's last layers see the
whole image. This is the hierarchy promised in lesson 1: edges, then textures, then parts, then objects.

The milestones (names you will meet everywhere):

| Network | Year | Idea it made standard |
|---|---|---|
| LeNet-5 (LeCun and colleagues) | 1998 | conv, pool, conv, pool, dense: read handwritten digits on cheques |
| AlexNet (Krizhevsky, Sutskever, Hinton) | 2012 | a big CNN on GPUs with ReLU and dropout won the ImageNet challenge by a wide margin |
| VGG (Simonyan, Zisserman) | 2014 | only $3 \times 3$ convolutions, deeper (16 to 19 layers) |
| ResNet (He and colleagues) | 2015 | **residual connections**; 50 to 152 layers |

A **residual block** computes $\mathbf{h} \mapsto \mathbf{h} + F(\mathbf{h})$, where $F$ is two or three conv layers with
normalisation. If $F$ starts near zero, the block starts near the identity, so a deep network starts as a shallow one and
grows into its depth. In the backward pass the derivative of $\mathbf{h} + F(\mathbf{h})$ is $I + J_F$: the identity gives the
gradient a direct path back through every block, so it does not vanish however many blocks are stacked. Residual connections
are now used in essentially every deep architecture, including the transformers of lesson 6.

## A small CNN that sees what an MLP cannot

:::example Train on the left, test on the right
**Problem.** Images are $12 \times 12$ and noisy, each containing one short stroke: horizontal (class 0), vertical (class 1) or
diagonal (class 2). In the **training** set the stroke always starts in the three leftmost columns; in the **test** set, only in
columns 5 to 8. Compare an MLP with a tiny CNN.

**Plan.** The CNN is one $3 \times 3$ convolution with 8 filters, ReLU, **global max pooling** (the strongest response of each
filter anywhere in the image) and a linear layer to 3 logits: $8 \cdot 9 + 8 + 8 \cdot 3 + 3 = 107$ parameters. The MLP has one hidden
layer of 32 units: $144 \cdot 32 + 32 + 32 \cdot 3 + 3 = 4{,}739$ parameters. Both are trained with Adam for 15 epochs. The
backward pass of global max pooling routes each gradient to the argmax position.

**Solution.**

```python run
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

def make_strokes(n, rng, cols):
    X = rng.normal(0, 0.3, size=(n, 1, 12, 12)); y = rng.integers(0, 3, size=n)
    for i in range(n):
        r, c = rng.integers(0, 8), rng.choice(cols)
        for t in range(4):
            rr, cc = [(r, c + t), (r + t, c), (r + t, c + t)][y[i]]
            X[i, 0, rr, cc] += 1.0
    return X, y

def adam(params, grads, state, lr=0.01):
    state["t"] += 1; t = state["t"]
    for p, g, m, v in zip(params, grads, state["m"], state["v"]):
        m *= 0.9; m += 0.1 * g; v *= 0.999; v += 0.001 * g * g
        p -= lr * (m / (1 - 0.9 ** t)) / (np.sqrt(v / (1 - 0.999 ** t)) + 1e-8)

def softmax_grad(logits, y):                       # (P - Y) / n
    E = np.exp(logits - logits.max(1, keepdims=True)); P = E / E.sum(1, keepdims=True)
    P[np.arange(len(y)), y] -= 1
    return P / len(y)

rng = np.random.default_rng(0)
Xtr, ytr = make_strokes(600, rng, cols=np.arange(0, 3))
Xte, yte = make_strokes(300, rng, cols=np.arange(5, 9))

# --- the CNN: conv 3x3 (8 filters) -> ReLU -> global max pool -> linear ---
F = 8
cnn = [rng.normal(0, np.sqrt(2 / 9), (F, 1, 3, 3)), np.zeros(F), rng.normal(0, np.sqrt(2 / F), (F, 3)), np.zeros(3)]
def cnn_forward(X, p):
    K, b, V, c = p
    win = sliding_window_view(X, (3, 3), axis=(2, 3))
    Z = np.einsum("nchwij,fcij->nfhw", win, K, optimize=True) + b[None, :, None, None]
    flat = np.maximum(Z, 0).reshape(len(X), F, -1)
    arg = flat.argmax(axis=2)                                   # winner position of each filter
    pooled = np.take_along_axis(flat, arg[..., None], 2)[..., 0]
    return pooled @ V + c, (win, Z, arg, pooled)
def cnn_grads(X, y, p):
    logits, (win, Z, arg, pooled) = cnn_forward(X, p)
    d = softmax_grad(logits, y)
    dpool = d @ p[2].T
    dflat = np.zeros((len(X), F, Z.shape[2] * Z.shape[3]))
    np.put_along_axis(dflat, arg[..., None], dpool[..., None], 2)   # gradient goes to the winner only
    dZ = dflat.reshape(Z.shape) * (Z > 0)
    return [np.einsum("nchwij,nfhw->fcij", win, dZ, optimize=True), dZ.sum((0, 2, 3)), pooled.T @ d, d.sum(0)]

# --- the MLP: 144 -> 32 -> 3 ---
mlp = [rng.normal(0, np.sqrt(2 / 144), (144, 32)), np.zeros(32), rng.normal(0, np.sqrt(2 / 32), (32, 3)), np.zeros(3)]
def mlp_forward(X, p):
    Z1 = X.reshape(len(X), -1) @ p[0] + p[1]
    return np.maximum(Z1, 0) @ p[2] + p[3], Z1
def mlp_grads(X, y, p):
    logits, Z1 = mlp_forward(X, p); H1 = np.maximum(Z1, 0)
    d = softmax_grad(logits, y); dZ1 = (d @ p[2].T) * (Z1 > 0)
    return [X.reshape(len(X), -1).T @ dZ1, dZ1.sum(0), H1.T @ d, d.sum(0)]

for name, p, fwd, grads in [("CNN", cnn, cnn_forward, cnn_grads), ("MLP", mlp, mlp_forward, mlp_grads)]:
    state = {"t": 0, "m": [np.zeros_like(a) for a in p], "v": [np.zeros_like(a) for a in p]}
    for epoch in range(15):
        perm = rng.permutation(len(ytr))
        for s in range(0, len(ytr), 32):
            idx = perm[s:s + 32]
            adam(p, grads(Xtr[idx], ytr[idx], p), state)
    acc = lambda X, y: np.mean(fwd(X, p)[0].argmax(1) == y)
    print(f"{name}: {sum(a.size for a in p):5d} parameters   train accuracy {acc(Xtr, ytr):.3f}   test accuracy {acc(Xte, yte):.3f}")
```

1. The convolution and its weight gradient are the `einsum`s from the previous sections; the input gradient is not needed
   because the input is the image.
2. `np.put_along_axis` writes each pooled gradient back to the winning position, the max-pooling backward rule.

**Check.** Both models fit the training set. The MLP's test accuracy is at chance level (about one third): it learned weights
for the left-hand pixels only, and the right-hand pixels it sees at test time never received any gradient. The CNN, with about
2% of the parameters, scores nearly perfectly on the test set, because the same filters scan every position and the max pool
does not care where the response occurred. The architecture, not the amount of data, supplied the generalisation. (Real
data sets would contain objects in all positions, but the MLP would still have to learn each position from its own
examples, wasting most of its data.)
:::

:::warning Common mistakes
1. **Getting output sizes wrong.** Use $\lfloor(n + 2p - k)/s\rfloor + 1$ and check it in code by printing shapes after each layer;
   a mismatch usually surfaces only at the first dense layer.
2. **Mixing up layouts.** PyTorch uses $N \times C \times H \times W$; many image libraries and TensorFlow use
   $N \times H \times W \times C$. Feeding one as the other silently treats rows as channels.
3. **Forgetting that every output channel sums over all input channels.** The kernel is four-dimensional,
   $C_{\text{out}} \times C_{\text{in}} \times k \times k$; a 2D kernel per output channel is only correct for one input channel.
4. **Sending the max-pool gradient to the whole window.** Only the winning position receives it; averaging is the rule for
   *average* pooling.
5. **Flipping, or not flipping, the kernel in the backward pass.** In the forward pass libraries do not flip; the input gradient
   needs a flipped kernel. A gradient check catches this at once.
6. **Assuming CNNs are fully invariant to shifts.** Equivariance is exact only away from the borders, and strided layers and
   pooling break it for shifts that are not multiples of the stride; small shifts can still change a CNN's prediction.
:::

:::quiz Quick check
- q: "A $3 \\times 64 \\times 64$ image goes through a convolution with 32 filters of size $5 \\times 5$, padding 2, stride 2. What is the output shape and how many parameters does the layer have?"
  options: ["$32 \\times 32 \\times 32$, 2,432 parameters", "$32 \\times 64 \\times 64$, 2,432 parameters", "$32 \\times 30 \\times 30$, 832 parameters", "$32 \\times 32 \\times 32$, 800 parameters"]
  answer: A
  solution: |
    1. Output size: $\lfloor(64 + 4 - 5)/2\rfloor + 1 = \lfloor 31.5\rfloor + 1 = 32$, so the output is $32 \times 32 \times 32$.
    2. Parameters: $32 \cdot 3 \cdot 25 = 2{,}400$ weights plus 32 biases, $2{,}432$: **A**.
    3. B ignores the stride. C forgets the padding and the input channels. D forgets the input channels ($32 \times 25$) and the biases.
- q: "What does max pooling do in the backward pass?"
  options: ["Sends each output gradient to the position that held the maximum and zero to the others", "Spreads each gradient equally over its window", "Multiplies the gradient by the maximum value", "Passes no gradient, because max is not differentiable"]
  answer: A
  solution: |
    1. Locally the maximum equals the winning input, so its derivative is 1 with respect to that input and 0 with respect to the others: **A**.
    2. B is average pooling. C confuses the value with the derivative. D is wrong: max is differentiable except at ties, which are rare and handled by picking one winner.
- q: "What is the receptive field of a unit after three $3 \\times 3$ convolutions with stride 1?"
  options: ["$7 \\times 7$", "$9 \\times 9$", "$3 \\times 3$", "$27 \\times 27$"]
  answer: A
  solution: |
    1. Each $3 \times 3$ layer with stride 1 adds $k - 1 = 2$ pixels: $r = 1 + 2 + 2 + 2 = 7$: **A**.
    2. B multiplies kernel sizes as if they added fully ($3 \cdot 3$); D multiplies three times. C ignores the stacking.
- q: "Which statements about convolutional networks are true? Select all that apply."
  type: multi
  options: ["A convolutional layer's parameter count does not depend on the image size", "Convolution is translation equivariant away from the borders", "A residual block $\\mathbf{h} + F(\\mathbf{h})$ gives gradients a direct identity path backwards", "A $1 \\times 1$ convolution has no effect because it sees only one pixel"]
  answer: [A, B, C]
  solution: |
    1. A: the kernel is $C_{\text{out}} \times C_{\text{in}} \times k \times k$, whatever $H$ and $W$ are. True.
    2. B: shifting the input shifts the feature maps, except where windows overlap the border. True.
    3. C: the Jacobian of the block is $I + J_F$, so the identity term carries the gradient unchanged. True.
    4. D is false: a $1 \times 1$ convolution mixes the channels at each pixel, a learned linear map from $C_{\text{in}}$ to $C_{\text{out}}$ channels.
:::

## Exercises

:::exercise [easy] Output size
Write `conv_output_size(n, k, p=0, s=1)` returning the output length of a convolution or pooling along one dimension.

```python starter
def conv_output_size(n, k, p=0, s=1):
    pass
```

```python tests
assert conv_output_size(8, 3) == 6
assert conv_output_size(32, 3, p=1) == 32, "same padding"
assert conv_output_size(64, 5, p=2, s=2) == 32
assert conv_output_size(224, 7, p=3, s=2) == 112, "the first layer of a ResNet"
assert conv_output_size(7, 2, s=2) == 3, "floor: the last odd row is dropped"
```

:::solution
```python
def conv_output_size(n, k, p=0, s=1):
    return (n + 2 * p - k) // s + 1
```
The padded input has $n + 2p$ positions; the first window starts at 0 and the last possible start is $n + 2p - k$; counting
starts $0, s, 2s, \dots$ up to that gives $\lfloor(n + 2p - k)/s\rfloor + 1$ windows. Integer division `//` does the floor.
:::
:::

:::exercise [easy] One-dimensional convolution
Write `conv1d(x, w)` computing the "valid" cross-correlation $y_i = \sum_j w_jx_{i+j}$ of a 1D array `x` with a kernel `w`,
using a loop over output positions.

```python starter
import numpy as np

def conv1d(x, w):
    pass
```

```python tests
import numpy as np
x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
assert np.allclose(conv1d(x, np.array([1.0, 1.0])), [3, 5, 7, 9]), "moving sum of pairs"
assert np.allclose(conv1d(x, np.array([-1.0, 1.0])), [1, 1, 1, 1]), "a difference filter"
assert np.allclose(conv1d(x, np.array([1.0, 0.0, -1.0])), [-2, -2, -2]), "no flip: this is cross-correlation"
rng = np.random.default_rng(0); a, k = rng.normal(size=20), rng.normal(size=4)
assert np.allclose(conv1d(a, k), np.correlate(a, k, mode="valid"))
```

:::solution
```python
import numpy as np

def conv1d(x, w):
    k = len(w)
    return np.array([np.dot(w, x[i:i + k]) for i in range(len(x) - k + 1)])
```
Each output is the dot product of the kernel with one window. The third test shows that the kernel is used as written,
without the flip of a mathematical convolution: `np.convolve` would give `[2, 2, 2]` instead.
:::
:::

:::exercise [medium] 2D convolution with padding and stride
Write `conv2d(X, K, p=0, s=1)` for a single-channel image `X` (2D array) and a square kernel `K`: pad with `p` zeros on every
side, then cross-correlate with stride `s`.

```python starter
import numpy as np

def conv2d(X, K, p=0, s=1):
    pass
```

```python tests
import numpy as np
X = np.arange(16, dtype=float).reshape(4, 4)
K = np.ones((2, 2))
assert np.allclose(conv2d(X, K), [[10, 14, 18], [26, 30, 34], [42, 46, 50]])
assert np.allclose(conv2d(X, K, s=2), [[10, 18], [42, 50]]), "stride 2"
Y = conv2d(X, np.ones((3, 3)), p=1)
assert Y.shape == (4, 4) and Y[0, 0] == 0 + 1 + 4 + 5, "same padding: corner sees 4 real pixels"
assert conv2d(np.ones((7, 7)), np.ones((3, 3)), p=1, s=2).shape == (4, 4)
```

:::hint
`np.pad(X, p)` pads every side. The output size along each axis is `(n + 2p - k) // s + 1`, and output `(i, j)` reads the
window starting at `(i * s, j * s)`.
:::

:::solution
```python
import numpy as np

def conv2d(X, K, p=0, s=1):
    Xp = np.pad(X, p)
    k = K.shape[0]
    Ho = (Xp.shape[0] - k) // s + 1
    Wo = (Xp.shape[1] - k) // s + 1
    Y = np.zeros((Ho, Wo))
    for i in range(Ho):
        for j in range(Wo):
            Y[i, j] = np.sum(K * Xp[i * s:i * s + k, j * s:j * s + k])
    return Y
```
Padding first and then running a plain strided correlation keeps the code simple. Since `Xp` already includes the padding,
the size formula uses `Xp.shape` without the `2p` term.
:::
:::

:::exercise [medium] Max pooling, forward and backward
Write `maxpool_forward(X)` for $2 \times 2$ max pooling with stride 2 on a 2D array with even height and width, returning
`(Y, mask)` where `mask` is a boolean array of `X`'s shape marking each window's maximum (the first one if there is a tie), and
`maxpool_backward(dY, mask)` returning `dX`.

```python starter
import numpy as np

def maxpool_forward(X):
    pass

def maxpool_backward(dY, mask):
    pass
```

```python tests
import numpy as np
X = np.array([[1., 3., 2., 0.], [4., 2., 1., 5.], [0., 1., 7., 7.], [2., 2., 3., 1.]])
Y, mask = maxpool_forward(X)
assert np.allclose(Y, [[4, 5], [2, 7]])
assert mask.sum() == 4, "exactly one winner per window, even with ties"
dX = maxpool_backward(np.array([[10., 20.], [30., 40.]]), mask)
assert dX[1, 0] == 10 and dX[1, 3] == 20 and dX[3, 0] + dX[3, 1] == 30 and dX[2, 2] + dX[2, 3] == 40
assert dX.sum() == 100 and np.count_nonzero(dX) == 4, "each gradient goes to one position only"
rng = np.random.default_rng(0); R = rng.normal(size=(6, 8)); C = rng.normal(size=(3, 4))
Yr, mr = maxpool_forward(R); dR = maxpool_backward(C, mr); e = 1e-6
for idx in [(0, 0), (2, 5), (5, 7), (3, 2)]:
    E = np.zeros_like(R); E[idx] = e
    num = (np.sum(C * maxpool_forward(R + E)[0]) - np.sum(C * maxpool_forward(R - E)[0])) / (2 * e)
    assert abs(num - dR[idx]) < 1e-6
```

:::hint
Reshape to windows: `W = X.reshape(H // 2, 2, Wd // 2, 2).transpose(0, 2, 1, 3).reshape(H // 2, Wd // 2, 4)`. Then
`W.max(-1)` is the output and `W.argmax(-1)` the winner (first on ties). Build the mask in window form with `np.eye(4)[arg]`
and undo the reshapes to get back to `X`'s layout.
:::

:::solution
```python
import numpy as np

def _to_windows(X):
    H, W = X.shape
    return X.reshape(H // 2, 2, W // 2, 2).transpose(0, 2, 1, 3).reshape(H // 2, W // 2, 4)

def _from_windows(Wn, H, W):
    return Wn.reshape(H // 2, W // 2, 2, 2).transpose(0, 2, 1, 3).reshape(H, W)

def maxpool_forward(X):
    Wn = _to_windows(X)
    arg = Wn.argmax(axis=-1)
    mask = _from_windows(np.eye(4, dtype=bool)[arg], *X.shape)
    return Wn.max(axis=-1), mask

def maxpool_backward(dY, mask):
    H, W = mask.shape
    spread = np.repeat(np.repeat(dY, 2, axis=0), 2, axis=1)     # copy each gradient over its window
    return spread * mask
```
The reshape and transpose put each $2 \times 2$ window's four values on the last axis, so `max` and `argmax` act per window.
In the backward pass, `np.repeat` copies each output gradient to its four inputs and the mask keeps only the winner's copy:
exactly "the gradient goes to the winner". Keeping the mask from the forward pass is the cached state this layer needs.
:::
:::

:::exercise [medium] Receptive fields
Write `receptive_field(layers)` where `layers` is a list of `(k, s)` pairs (kernel size and stride, for convolutions or
pooling, first layer first). Return the receptive field size in input pixels of one unit after all the layers, using
$r = 1 + \sum_\ell (k_\ell - 1)\prod_{j<\ell}s_j$.

```python starter
def receptive_field(layers):
    pass
```

```python tests
assert receptive_field([(3, 1)]) == 3
assert receptive_field([(3, 1), (3, 1), (3, 1)]) == 7, "three 3x3 convs see 7x7"
assert receptive_field([(3, 1), (2, 2), (3, 1)]) == 8, "pooling doubles the step of later layers"
assert receptive_field([(7, 2), (3, 2), (3, 1), (3, 1)]) == 27, "a ResNet-style stem plus two convs"
assert receptive_field([]) == 1, "no layers: a unit sees one pixel"
```

:::hint
Keep a running `jump`, the product of the strides so far (how many input pixels one step in the current layer's input
corresponds to). Each layer adds `(k - 1) * jump`, and then `jump *= s`.
:::

:::solution
```python
def receptive_field(layers):
    r, jump = 1, 1
    for k, s in layers:
        r += (k - 1) * jump
        jump *= s
    return r
```
Each extra kernel tap reaches one more position of the layer's input, which is `jump` input pixels away. For the stem of a
classic ResNet ($7 \times 7$ conv, stride 2; $3 \times 3$ max pool, stride 2) followed by two $3 \times 3$ convs, that gives
$1 + 6 \cdot 1 + 2 \cdot 2 + 2 \cdot 4 + 2 \cdot 4 = 27$ pixels, the fourth test. Notice how the strides make later
$3 \times 3$ layers add 8 pixels each instead of 2.
:::
:::

:::exercise [hard] Convolution by im2col
Write `im2col(X, k, p, s)` for a batch `X` of shape `(N, C, H, W)`, returning a matrix with one row per output position (rows
ordered by example, then output row, then output column) and $C k^2$ columns (ordered by channel, then kernel row, then kernel
column). Then write `conv_im2col(X, K, b, p, s)` that computes a multi-channel convolution with padding and stride as one
matrix product, returning shape `(N, F, Ho, Wo)`.

```python starter
import numpy as np

def im2col(X, k, p, s):
    pass

def conv_im2col(X, K, b, p, s):
    pass
```

```python tests
import numpy as np
def ref(X, K, b, p, s):
    Xp = np.pad(X, ((0, 0), (0, 0), (p, p), (p, p))); N, C, H, W = Xp.shape; F, _, k, _ = K.shape
    Ho, Wo = (H - k) // s + 1, (W - k) // s + 1; Y = np.zeros((N, F, Ho, Wo))
    for n in range(N):
        for f in range(F):
            for i in range(Ho):
                for j in range(Wo):
                    Y[n, f, i, j] = np.sum(K[f] * Xp[n, :, i*s:i*s+k, j*s:j*s+k]) + b[f]
    return Y
rng = np.random.default_rng(3)
X, K, b = rng.normal(size=(2, 3, 7, 7)), rng.normal(size=(5, 3, 3, 3)), rng.normal(size=5)
cols = im2col(X, 3, 0, 1)
assert cols.shape == (2 * 5 * 5, 27), f"expected (50, 27), got {cols.shape}"
assert np.allclose(cols[0], X[0, :, 0:3, 0:3].ravel()), "first row is the first window, channel-major"
assert np.allclose(cols[6], X[0, :, 1:4, 1:4].ravel()), "rows go along output columns first"
for p, s in [(0, 1), (1, 1), (1, 2), (2, 3)]:
    assert np.allclose(conv_im2col(X, K, b, p, s), ref(X, K, b, p, s)), f"p={p}, s={s}"
```

:::hint
Pad, then loop over the $k^2$ kernel offsets `(u, v)` rather than over output pixels: `Xp[:, :, u:u + s*Ho:s, v:v + s*Wo:s]`
has shape `(N, C, Ho, Wo)` and holds tap `(u, v)` of every window. Stack them into shape `(N, C, k, k, Ho, Wo)`, then
`transpose(0, 4, 5, 1, 2, 3).reshape(N * Ho * Wo, C * k * k)`. The convolution is `cols @ K.reshape(F, -1).T + b`, reshaped
to `(N, Ho, Wo, F)` and transposed to `(N, F, Ho, Wo)`.
:::

:::solution
```python
import numpy as np

def im2col(X, k, p, s):
    Xp = np.pad(X, ((0, 0), (0, 0), (p, p), (p, p)))
    N, C, H, W = Xp.shape
    Ho, Wo = (H - k) // s + 1, (W - k) // s + 1
    taps = np.empty((N, C, k, k, Ho, Wo))
    for u in range(k):
        for v in range(k):
            taps[:, :, u, v] = Xp[:, :, u:u + s * Ho:s, v:v + s * Wo:s]
    return taps.transpose(0, 4, 5, 1, 2, 3).reshape(N * Ho * Wo, C * k * k)

def conv_im2col(X, K, b, p, s):
    N = X.shape[0]
    F, C, k, _ = K.shape
    Ho = (X.shape[2] + 2 * p - k) // s + 1
    Wo = (X.shape[3] + 2 * p - k) // s + 1
    out = im2col(X, k, p, s) @ K.reshape(F, -1).T + b          # (N*Ho*Wo, F)
    return out.reshape(N, Ho, Wo, F).transpose(0, 3, 1, 2)
```
Only $k^2$ Python iterations are needed, each copying a strided slice of the whole batch, and the arithmetic is one large
matrix product, the operation hardware does best. The price is memory: every input pixel is copied into up to $k^2$ rows.
`K.reshape(F, -1)` flattens each filter in the same channel, row, column order as the columns, which is why the column order
had to be specified.
:::
:::

:::exercise [hard] The full convolution backward pass
Write `conv_backward(dY, X, K)` for the stride-1, no-padding multi-channel convolution
`Y[n, f, i, j] = sum_{c,u,v} K[f, c, u, v] * X[n, c, i+u, j+v] + b[f]`, returning `(dX, dK, db)`. You may use loops over the
kernel offsets, `einsum` or `sliding_window_view`; the tests check against finite differences.

```python starter
import numpy as np

def conv_backward(dY, X, K):
    pass
```

```python tests
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
def fwd(X, K, b):
    win = sliding_window_view(X, K.shape[2:], axis=(2, 3))
    return np.einsum("nchwij,fcij->nfhw", win, K) + b[None, :, None, None]
rng = np.random.default_rng(4)
X, K, b = rng.normal(size=(2, 2, 5, 6)), rng.normal(size=(3, 2, 2, 3)), rng.normal(size=3)
C = rng.normal(size=fwd(X, K, b).shape)
dX, dK, db = conv_backward(C, X, K)
assert dX.shape == X.shape and dK.shape == K.shape and db.shape == b.shape
for A, G in [(X, dX), (K, dK), (b, db)]:
    for idx in np.ndindex(A.shape):
        old = A[idx]; A[idx] = old + 1e-6; up = np.sum(C * fwd(X, K, b))
        A[idx] = old - 1e-6; dn = np.sum(C * fwd(X, K, b)); A[idx] = old
        assert abs((up - dn) / 2e-6 - G[idx]) < 1e-5, f"entry {idx}"
```

:::hint
Loop over kernel offsets `(u, v)`. The output window `Y[:, :, i, j]` used `X[:, :, i+u, j+v]` with weight `K[:, :, u, v]`, so
with `Ho, Wo = dY.shape[2:]` and the slice `Xs = X[:, :, u:u+Ho, v:v+Wo]`:
`dK[:, :, u, v] = einsum("nfhw,nchw->fc", dY, Xs)` and `dX[:, :, u:u+Ho, v:v+Wo] += einsum("nfhw,fc->nchw", dY, K[:, :, u, v])`.
Note the kernel here may be rectangular.
:::

:::solution
```python
import numpy as np

def conv_backward(dY, X, K):
    F, C, kh, kw = K.shape
    Ho, Wo = dY.shape[2], dY.shape[3]
    dX, dK = np.zeros_like(X), np.zeros_like(K)
    for u in range(kh):
        for v in range(kw):
            Xs = X[:, :, u:u + Ho, v:v + Wo]
            dK[:, :, u, v] = np.einsum("nfhw,nchw->fc", dY, Xs)
            dX[:, :, u:u + Ho, v:v + Wo] += np.einsum("nfhw,fc->nchw", dY, K[:, :, u, v])
    db = dY.sum(axis=(0, 2, 3))
    return dX, dK, db
```
For a fixed tap $(u, v)$ the convolution is just a $1 \times 1$ convolution (a matrix product over channels) applied to a
shifted slice of the input. Its backward pass is the matrix-product rule of lesson 2, and the shifted slice tells you where
in `dX` to add the result. Summing over taps adds the contributions of every window that used an input pixel, which is the
"full convolution with a flipped kernel" of the lesson written as a loop. The `+=` is essential: each input pixel lies in up
to $k_h k_w$ windows.
:::
:::

:::summary
- CNNs build in **local connectivity** and **weight sharing**: one small **kernel** scans the whole image, so parameters do not
  grow with image size and the layer is **translation equivariant**.
- Output size is $\lfloor(n + 2p - k)/s\rfloor + 1$; a layer has $C_{\text{out}}C_{\text{in}}k^2 + C_{\text{out}}$ parameters, and
  every output channel sums over all input channels.
- **im2col** turns a convolution into one matrix product. Backwards, the weight gradient correlates the input with the output
  gradient, and the input gradient is a full convolution with the flipped kernel.
- **Pooling** downsamples (max pooling sends gradients to the winner); stacked layers grow the **receptive field**
  $1 + \sum(k_\ell - 1)\prod_{j<\ell}s_j$, building a hierarchy of features.
- Milestones: LeNet, AlexNet, VGG, ResNet. **Residual connections** $\mathbf{h} + F(\mathbf{h})$ give gradients an identity path and
  make very deep networks trainable.
- The right architecture generalises where a bigger generic one cannot: a 107-parameter CNN recognises strokes in positions it
  never saw in training, while a 4,739-parameter MLP is at chance.
:::
