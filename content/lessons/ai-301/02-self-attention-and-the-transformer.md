---
title: "Self-attention and the transformer"
minutes: 100
objectives:
  - "Write the decoder block of a GPT-style transformer precisely, with the shape of every tensor"
  - "Explain layer normalisation, the GELU MLP, pre-norm residual streams and rotary position embeddings"
  - "Count the parameters and floating-point operations of a transformer from its configuration"
  - "Derive and implement the backward pass of a complete transformer block and check it numerically"
---

GPT-2 small, the model that in 2019 first made machine-written paragraphs hard to tell from human ones, has exactly
124,439,808 parameters. Where do they sit? About 85 million live in twelve identical copies of one building block, 39 million in
a table of token embeddings, and a few hundred thousand elsewhere. If you understand that block, its parameters, its
computation and its gradients, you understand the architecture of every GPT-style language model, from that one to today's
models with hundreds of billions of parameters, which differ mostly in size and a handful of refinements. In the deep learning
module you met attention as an idea. This lesson turns it into a complete, trainable transformer block, built and
gradient-checked from scratch, ready for the GPT you will write in the next lesson.

## The decoder block, precisely

A decoder-only transformer reads a batch of $B$ sequences of $T$ token ids. An embedding lookup turns each id into a vector of
width $d$ (the **model dimension**), and a position embedding is added, giving a tensor $X \in \mathbb{R}^{B \times T \times d}$.
The tensor then passes through $L$ identical **blocks**. In the **pre-norm** arrangement used by GPT-2 and nearly every model
since, a block computes

$$
\begin{aligned}
X_1 &= X + \operatorname{MHA}\big(\operatorname{LN}_1(X)\big),\\
Y &= X_1 + \operatorname{MLP}\big(\operatorname{LN}_2(X_1)\big),\qquad
\operatorname{MLP}(M) = \operatorname{GELU}(MW_1 + \mathbf{c}_1)\,W_2 + \mathbf{c}_2 .
\end{aligned}
$$

**Multi-head attention** (MHA) with $h$ heads of width $d_h = d/h$ projects to queries, keys and values with one matrix
$W_{QKV} \in \mathbb{R}^{d \times 3d}$, splits each into heads, applies causal scaled dot-product attention per head, concatenates
the heads and mixes them with $W_O \in \mathbb{R}^{d \times d}$. After the last block a final layer norm and the **unembedding**
matrix produce **logits**, one score per vocabulary entry, at every position.

| Tensor | Shape | Meaning |
|---|---|---|
| token ids | $B \times T$ | integers in $0, \dots, V - 1$ |
| $X$, $X_1$, $Y$ | $B \times T \times d$ | the residual stream |
| $Q, K, V$ (after the head split) | $B \times h \times T \times d_h$ | one set per head |
| scores $S$, weights $A$ | $B \times h \times T \times T$ | quadratic in $T$ |
| MLP hidden layer | $B \times T \times 4d$ | per position |
| logits | $B \times T \times V$ | one next-token distribution per position |

Two facts about this computation matter for everything that follows. First, **positions talk only inside attention**: the
layer norms and the MLP act on each position separately, so all mixing of information across the sequence happens in the
$T \times T$ attention weights. Second, because of the causal mask, the output at position $t$ depends only on inputs
$1, \dots, t$, so a single forward pass computes $T$ next-token predictions at once.

```python run
import numpy as np

def layer_norm(x, g, b, eps=1e-5):
    mu, var = x.mean(-1, keepdims=True), x.var(-1, keepdims=True)
    return (x - mu) / np.sqrt(var + eps) * g + b

def gelu(x):
    return 0.5 * x * (1 + np.tanh(np.sqrt(2 / np.pi) * (x + 0.044715 * x ** 3)))

def attention(x, Wqkv, Wo, h):
    B, T, d = x.shape; dh = d // h
    qkv = x @ Wqkv                                                    # (B, T, 3d)
    q, k, v = (qkv[..., i * d:(i + 1) * d].reshape(B, T, h, dh).transpose(0, 2, 1, 3) for i in range(3))
    s = q @ k.transpose(0, 1, 3, 2) / np.sqrt(dh)                     # (B, h, T, T)
    s = np.where(np.tril(np.ones((T, T), bool)), s, -np.inf)         # causal mask
    a = np.exp(s - s.max(-1, keepdims=True)); a /= a.sum(-1, keepdims=True)
    return (a @ v).transpose(0, 2, 1, 3).reshape(B, T, d) @ Wo        # concatenate heads, mix

def block(x, p, h):
    x = x + attention(layer_norm(x, p["g1"], p["b1"]), p["Wqkv"], p["Wo"], h)
    return x + gelu(layer_norm(x, p["g2"], p["b2"]) @ p["W1"] + p["c1"]) @ p["W2"] + p["c2"]

rng = np.random.default_rng(0)
B, T, d, h = 2, 6, 16, 4
p = {"g1": np.ones(d), "b1": np.zeros(d), "g2": np.ones(d), "b2": np.zeros(d),
     "Wqkv": rng.normal(0, d ** -0.5, (d, 3 * d)), "Wo": rng.normal(0, d ** -0.5, (d, d)),
     "W1": rng.normal(0, d ** -0.5, (d, 4 * d)), "c1": np.zeros(4 * d),
     "W2": rng.normal(0, (4 * d) ** -0.5, (4 * d, d)), "c2": np.zeros(d)}
x = rng.normal(size=(B, T, d))
y = block(x, p, h)
print("input", x.shape, "-> output", y.shape)
x2 = x.copy(); x2[:, 3:] = rng.normal(size=(B, T - 3, d))           # change positions 3, 4, 5
print("outputs at positions 0-2 unchanged:", np.allclose(block(x2, p, h)[:, :3], y[:, :3]))
print("outputs at positions 3-5 changed:  ", not np.allclose(block(x2, p, h)[:, 3:], y[:, 3:]))
print("parameters in this block:", sum(v.size for v in p.values()), "= 12 d^2 + 9 d =", 12 * d * d + 9 * d)
print("(GPT-2 also gives W_qkv and W_o biases, 4d more: 12 d^2 + 13 d =", 12 * d * d + 13 * d, ")")
```

Three variants of the same block are worth naming. An **encoder** block (BERT) is identical without the causal mask, so every
position sees the whole input. An **encoder-decoder** model (the original 2017 transformer, T5) adds a third sub-layer to each
decoder block, **cross-attention**, whose queries come from the decoder and whose keys and values come from the encoder's
output. And many recent models replace the dense MLP with a **mixture of experts**: several MLPs per block, with a small router
sending each token to only one or two of them, so the parameter count grows without the per-token computation growing.

## Layer normalisation and the MLP

**Layer normalisation** (Ba, Kiros and Hinton, 2016) rescales each token's vector to mean 0 and variance 1 across its $d$
features, then applies a learned gain $\mathbf{g}$ and bias $\mathbf{b}$:
$$
\mu = \frac1d\sum_{j}x_j,\qquad \sigma = \sqrt{\frac1d\sum_j(x_j - \mu)^2 + \epsilon},\qquad
\hat x_j = \frac{x_j - \mu}{\sigma},\qquad y_j = g_j\hat x_j + b_j .
$$
Unlike batch normalisation, it uses no statistics from other examples or positions, so it behaves identically in training and
generation, for any batch size and any sequence length. Many recent models use **RMSNorm**, which skips the mean and divides by
$\sqrt{\frac1d\sum_jx_j^2 + \epsilon}$: slightly cheaper, and just as good in practice.

The **MLP** expands each token to width $4d$, applies a nonlinearity and projects back. GPT-2 uses the **GELU** (Gaussian error
linear unit, Hendrycks and Gimpel, 2016), $\operatorname{GELU}(x) = x\,\Phi(x)$ where $\Phi$ is the standard normal cumulative
distribution, usually computed with the approximation
$$
\operatorname{GELU}(x) \approx \tfrac12x\Big(1 + \tanh\big(\sqrt{2/\pi}\,(x + 0.044715\,x^3)\big)\Big).
$$
It is a smooth ReLU: near 0 for large negative inputs, near $x$ for large positive ones, and slightly negative just below zero.
Many recent models use a gated variant, **SwiGLU** (Shazeer, 2020): $\big(\operatorname{SiLU}(MW_1)\odot MW_3\big)W_2$, with hidden
width about $\tfrac83d$ so that its three matrices cost the same as the classic two.

What does the MLP do? Attention moves information between positions; the MLP then transforms each position's vector on its own.
One useful reading (Geva and colleagues, 2021) treats the rows of $W_1$ as **keys** that detect patterns in the residual stream
and the rows of $W_2$ as **values** written back when a key fires: a large, soft key-value memory. Two-thirds of a block's
parameters are here, and probing studies find much of a model's factual knowledge stored in these layers.

```python run
import numpy as np
from math import erf, sqrt

xs = np.array([-3.0, -1.0, -0.5, 0.0, 0.5, 1.0, 3.0])
exact = np.array([x * 0.5 * (1 + erf(x / sqrt(2))) for x in xs])
approx = 0.5 * xs * (1 + np.tanh(np.sqrt(2 / np.pi) * (xs + 0.044715 * xs ** 3)))
print("x      :", xs)
print("ReLU   :", np.maximum(xs, 0))
print("GELU   :", exact.round(4))
print("approx :", approx.round(4), "  max error", float(np.abs(exact - approx).max().round(6)))

rng = np.random.default_rng(1)
x = rng.normal(5.0, 30.0, size=(3, 8))                              # badly scaled token vectors
mu, sd = x.mean(-1, keepdims=True), np.sqrt(x.var(-1, keepdims=True) + 1e-5)
y = (x - mu) / sd
print("after layer norm, per-token means:", y.mean(-1).round(6), " variances:", y.var(-1).round(4))
```

## The residual stream

Read the block equations again: each sub-layer *adds* its output to $X$ and never overwrites it. The running sum is called the
**residual stream**. Each layer reads the stream (through a layer norm), computes something, and writes a correction back. The
final prediction is read from the stream after the last block. This view explains two design choices.

**Why pre-norm.** The 2017 transformer used **post-norm**, $X \leftarrow \operatorname{LN}(X + \operatorname{Sublayer}(X))$, which
puts a layer norm *on* the residual path. Deep post-norm models were hard to train: gradients reaching early layers pass through
every layer norm, and without a careful learning-rate warm-up training diverged. **Pre-norm** keeps the residual path an identity
from input to output, so $\partial Y/\partial X = I + (\text{sub-layer terms})$, and every layer receives a clean gradient signal
straight from the loss. That identity term is the same trick that made very deep residual CNNs trainable.

**Why scale the output projections.** In a pre-norm model each of the $2L$ sub-layers adds a roughly independent vector to the
stream, so its variance grows in proportion to the number of sub-layers. GPT-2 therefore initialises the last matrix of every
sub-layer ($W_O$ and $W_2$) with standard deviation scaled by $1/\sqrt{2L}$, so that the sum of $2L$ contributions has about the
same size as one.

```python run
import numpy as np

rng = np.random.default_rng(0)
d, T = 64, 16

def run(L, scale_outputs):
    x = rng.normal(size=(T, d))
    sizes = [np.sqrt((x ** 2).mean())]
    for _ in range(2 * L):                      # 2L sub-layers, each a small random MLP on the normalised stream
        z = (x - x.mean(-1, keepdims=True)) / x.std(-1, keepdims=True)
        W1 = rng.normal(0, d ** -0.5, (d, 4 * d))
        s = (4 * d) ** -0.5 / (np.sqrt(2 * L) if scale_outputs else 1)
        W2 = rng.normal(0, s, (4 * d, d))
        x = x + np.maximum(z @ W1, 0) @ W2
        sizes.append(np.sqrt((x ** 2).mean()))
    return sizes

for L in [4, 16, 48]:
    plain, scaled = run(L, False), run(L, True)
    print(f"L = {L:2d}: rms of the stream at the end {plain[-1]:5.2f} unscaled, {scaled[-1]:4.2f} with 1/sqrt(2L)")
```

The stream's size grows like $\sqrt{L}$ without the scaling and stays near its starting size with it. (With pre-norm the growth
does not break the forward pass, because every sub-layer normalises its input, but it shrinks the relative effect of each later
layer and distorts the early training dynamics.)

## Where position comes from

Attention by itself is blind to order (the deep learning module showed that it is permutation equivariant), so position must be
injected. Three schemes dominate.

1. **Learned absolute embeddings** (GPT-2): a table $W_{\text{pos}} \in \mathbb{R}^{T_{\max} \times d}$ added to the token
   embeddings. Simple, but the model knows nothing about positions beyond $T_{\max}$.
2. **Sinusoidal embeddings** (the 2017 transformer): fixed sines and cosines of geometrically spaced frequencies, added once.
3. **Rotary position embeddings**, or **RoPE** (Su and colleagues, 2021), used by most current open models: instead of adding
   anything to the stream, rotate each query and key just before the dot product, by an angle proportional to its position.

RoPE pairs up the dimensions of a query or key, $(x_0, x_1), (x_2, x_3), \dots$, and rotates pair $i$ at position $m$ by the
angle $m\theta_i$, with $\theta_i = 10000^{-2i/d_h}$. Writing pair $i$ as a complex number $z = x_{2i} + \mathrm{i}\,x_{2i+1}$,
the rotation is multiplication by $e^{\mathrm{i}m\theta_i}$. The attention score between a query at position $m$ and a key at
position $n$ is a sum over pairs of the real part of one times the conjugate of the other:
$$
\operatorname{Re}\Big[q\,e^{\mathrm{i}m\theta}\ \overline{k\,e^{\mathrm{i}n\theta}}\Big]
= \operatorname{Re}\Big[q\,\bar k\ e^{\mathrm{i}(m - n)\theta}\Big].
$$
The absolute positions cancel: the score depends only on the content of $q$ and $k$ and their **relative** distance $m - n$,
which is what language mostly cares about ("the word two to the left"). A fourth scheme, **ALiBi** (Press and colleagues,
2022), adds no embedding at all and simply subtracts $\lambda_h\,(m - n)$ from each score, a distance penalty with a different
slope $\lambda_h$ per head.

```python run
import numpy as np

def rope(x, pos, base=10000.0):
    """Rotate pairs (x[2i], x[2i+1]) of each row of x (shape (T, d)) by pos * base**(-2i/d)."""
    T, d = x.shape
    theta = base ** (-np.arange(0, d, 2) / d)                    # (d/2,)
    ang = np.asarray(pos)[:, None] * theta[None, :]              # (T, d/2)
    c, s = np.cos(ang), np.sin(ang)
    out = np.empty_like(x)
    out[:, 0::2] = x[:, 0::2] * c - x[:, 1::2] * s
    out[:, 1::2] = x[:, 0::2] * s + x[:, 1::2] * c
    return out

rng = np.random.default_rng(0)
q, k = rng.normal(size=(1, 8)), rng.normal(size=(1, 8))
for m, n in [(5, 2), (105, 102), (1005, 1002), (5, 4)]:
    score = (rope(q, [m]) @ rope(k, [n]).T).item()
    print(f"query at {m:4d}, key at {n:4d} (distance {m - n}): score {score:+.6f}")
print("rotation keeps lengths:", np.isclose(np.linalg.norm(rope(q, [37])), np.linalg.norm(q)))
```

The first three scores are identical, because the distance is 3 in each case; only the last, at distance 1, differs.

## Counting parameters and computation

With the configuration in hand you can count everything. Per block (with biases, as in GPT-2):

| Part | Parameters |
|---|---|
| $\operatorname{LN}_1$, $\operatorname{LN}_2$ | $2 \times 2d$ |
| $W_{QKV}$ and its bias | $3d^2 + 3d$ |
| $W_O$ and its bias | $d^2 + d$ |
| $W_1$, $\mathbf{c}_1$ | $4d^2 + 4d$ |
| $W_2$, $\mathbf{c}_2$ | $4d^2 + d$ |
| **block total** | $12d^2 + 13d$ |

Add the token embedding table ($Vd$), the position table ($T_{\max}d$) and the final layer norm ($2d$). GPT-2 **ties** the
unembedding to the token embedding (the output layer reuses the same $V \times d$ matrix), so the output layer costs nothing extra.

:::example The 124 million parameters of GPT-2 small
**Problem.** GPT-2 small has $V = 50{,}257$, $T_{\max} = 1024$, $d = 768$ and $L = 12$, with tied embeddings. Count its parameters
and say where they are.

**Plan.** Apply the table: $L(12d^2 + 13d) + Vd + T_{\max}d + 2d$.

**Solution.**

1. One block: $12 \times 768^2 + 13 \times 768 = 7{,}077{,}888 + 9{,}984 = 7{,}087{,}872$.
2. Twelve blocks: $85{,}054{,}464$.
3. Token embeddings: $50{,}257 \times 768 = 38{,}597{,}376$. Positions: $1024 \times 768 = 786{,}432$. Final layer norm: $1{,}536$.
4. Total: $85{,}054{,}464 + 38{,}597{,}376 + 786{,}432 + 1{,}536 = 124{,}439{,}808$.

```python run
def gpt2_params(V, T, d, L):
    block = 12 * d * d + 13 * d
    return {"blocks": L * block, "token embeddings": V * d, "positions": T * d, "final norm": 2 * d}

for name, (V, T, d, L) in {"GPT-2 small": (50257, 1024, 768, 12), "GPT-2 medium": (50257, 1024, 1024, 24),
                           "GPT-2 XL": (50257, 1024, 1600, 48)}.items():
    parts = gpt2_params(V, T, d, L)
    total = sum(parts.values())
    print(f"{name:12s}: {total:>13,d} parameters, {parts['blocks'] / total:5.1%} in the blocks")
```

**Check.** The total matches the published 124M exactly. The embedding table is almost a third of the small model, but as the
model grows, the blocks ($\propto Ld^2$) dominate the table ($\propto Vd$): in GPT-2 XL (1.56 billion parameters) the blocks hold
95%. That is why scaling-law papers count **non-embedding** parameters.
:::

Computation follows the parameters. A matrix product of a vector with a $d_{\text{in}} \times d_{\text{out}}$ matrix costs
$2d_{\text{in}}d_{\text{out}}$ floating-point operations (one multiply and one add per weight), so a forward pass costs about
$2N$ FLOPs per token, where $N$ counts the weights used in matrix products. Attention adds the products $QK^\top$ and $AV$, about
$4Td$ per token per layer for a context of $T$. The backward pass costs about twice the forward (one product for the gradient
with respect to the input and one for the weights), so

$$
\text{training FLOPs per token} \approx 6N + 12LTd .
$$

For GPT-2 small at $T = 1024$ (with $N \approx 124$ million weights in matrix products, counting the tied output layer once)
the attention term is about 13% of the total; for large models with $d$ in the thousands it is well under 10% at ordinary context
lengths, which is why the rule of thumb **$C \approx 6ND$** for training on $D$ tokens works so well. You will use it in lesson 4.

## The backward pass of a block

To train a transformer without a framework we need the gradient of the loss with respect to every parameter and to the block's
input. Write $\bar Z = \partial\mathcal{L}/\partial Z$ for any tensor $Z$. Three new pieces are needed beyond the attention
backward pass from the deep learning module.

**Residual connections** copy gradients: from $X_1 = X + F(X)$, $\bar X = \bar X_1 + \bar X_1\,\partial F/\partial X$. The identity
term is the clean path from the loss to every layer.

**The GELU** acts elementwise, so $\bar u = \bar y\,\operatorname{GELU}'(u)$. For the tanh form, with
$t = \tanh\big(c\,(u + 0.044715u^3)\big)$ and $c = \sqrt{2/\pi}$,
$$
\operatorname{GELU}'(u) = \tfrac12(1 + t) + \tfrac12u\,(1 - t^2)\,c\,(1 + 3 \times 0.044715\,u^2).
$$

**Layer norm** couples all $d$ features of a token through $\mu$ and $\sigma$. With $\hat{\mathbf{g}} = \bar{\mathbf{y}} \odot \mathbf{g}$
(the gradient arriving at $\hat{\mathbf{x}}$), differentiate $\hat x_j = (x_j - \mu)/\sigma$, using $\partial\mu/\partial x_i = 1/d$ and
$\partial\sigma/\partial x_i = \hat x_i/d$:
$$
\frac{\partial\hat x_j}{\partial x_i} = \frac1\sigma\Big(\delta_{ij} - \frac1d - \frac{\hat x_i\hat x_j}{d}\Big)
\quad\Longrightarrow\quad
\bar x_i = \frac1\sigma\Big(\hat g_i - \operatorname{mean}_j(\hat g_j) - \hat x_i\operatorname{mean}_j(\hat g_j\hat x_j)\Big).
$$
In words: remove the part of the incoming gradient that would only shift the mean, remove the part that would only change the
scale, and divide by $\sigma$. The parameter gradients are $\bar g_j = \sum\bar y_j\hat x_j$ and $\bar b_j = \sum\bar y_j$, summed over all
tokens in the batch.

Everything else is matrix products ($Y = XW$ gives $\bar X = \bar YW^\top$ and $\bar W = X^\top\bar Y$, with the batch and time axes
flattened together) and reshapes, whose backward pass is the inverse reshape.

:::example Gradient-checking a transformer block
**Problem.** Implement the forward and backward pass of the pre-norm block, and verify every gradient against centred finite
differences.

**Plan.** Each forward function returns its output and a cache of what its backward pass needs; the backward functions consume
the caches in reverse order. Use the scalar loss $\mathcal{L} = \sum Y \odot R$ for a fixed random $R$, so that $\bar Y = R$. Compare
analytic and numerical gradients in float64, with the relative error $\max\lvert a - n\rvert/\max\lvert n\rvert$.

**Solution.**

```python run
import numpy as np

def layer_norm(x, g, b, eps=1e-5):
    mu = x.mean(-1, keepdims=True); std = np.sqrt(x.var(-1, keepdims=True) + eps)
    xhat = (x - mu) / std
    return xhat * g + b, (xhat, std, g)

def layer_norm_back(dy, c):
    xhat, std, g = c
    dxh = dy * g
    dx = (dxh - dxh.mean(-1, keepdims=True) - xhat * (dxh * xhat).mean(-1, keepdims=True)) / std
    return dx, (dy * xhat).reshape(-1, len(g)).sum(0), dy.reshape(-1, len(g)).sum(0)

K = np.sqrt(2 / np.pi)
def gelu(x):
    t = np.tanh(K * (x + 0.044715 * x * x * x))
    return 0.5 * x * (1 + t), t

def gelu_back(dy, x, t):
    return dy * (0.5 * (1 + t) + 0.5 * x * (1 - t * t) * K * (1 + 3 * 0.044715 * x * x))

def attention(x, Wqkv, Wo, h):
    B, T, d = x.shape; dh = d // h
    q, k, v = ((x @ Wqkv)[..., i*d:(i+1)*d].reshape(B, T, h, dh).transpose(0, 2, 1, 3) for i in range(3))
    s = q @ k.transpose(0, 1, 3, 2) / np.sqrt(dh)
    s = np.where(np.tril(np.ones((T, T), bool)), s, -np.inf)
    A = np.exp(s - s.max(-1, keepdims=True)); A /= A.sum(-1, keepdims=True)
    o = (A @ v).transpose(0, 2, 1, 3).reshape(B, T, d)
    return o @ Wo, (x, q, k, v, A, o)

def attention_back(dy, c, Wqkv, Wo, h):
    x, q, k, v, A, o = c
    B, T, d = x.shape; dh = d // h
    dWo = o.reshape(-1, d).T @ dy.reshape(-1, d)
    do = (dy @ Wo.T).reshape(B, T, h, dh).transpose(0, 2, 1, 3)
    dv = A.transpose(0, 1, 3, 2) @ do                       # O = AV
    dA = do @ v.transpose(0, 1, 3, 2)
    ds = A * (dA - (dA * A).sum(-1, keepdims=True)) / np.sqrt(dh)   # softmax backward, then the 1/sqrt(dh)
    dq, dk = ds @ k, ds.transpose(0, 1, 3, 2) @ q
    dqkv = np.concatenate([t.transpose(0, 2, 1, 3).reshape(B, T, d) for t in (dq, dk, dv)], -1)
    return dqkv @ Wqkv.T, x.reshape(-1, d).T @ dqkv.reshape(-1, 3 * d), dWo

def block(x, p, h):
    a, c1 = layer_norm(x, p["g1"], p["b1"])
    att, c2 = attention(a, p["Wqkv"], p["Wo"], h)
    x1 = x + att
    m, c3 = layer_norm(x1, p["g2"], p["b2"])
    u = m @ p["W1"] + p["c1"]
    gu, t = gelu(u)
    return x1 + gu @ p["W2"] + p["c2"], (c1, c2, c3, m, u, gu, t)

def block_back(dy, c, p, h):
    c1, c2, c3, m, u, gu, t = c
    d, f = m.shape[-1], u.shape[-1]
    g = {"c2": dy.reshape(-1, d).sum(0), "W2": gu.reshape(-1, f).T @ dy.reshape(-1, d)}
    du = gelu_back(dy @ p["W2"].T, u, t)
    g["c1"], g["W1"] = du.reshape(-1, f).sum(0), m.reshape(-1, d).T @ du.reshape(-1, f)
    dx1, g["g2"], g["b2"] = layer_norm_back(du @ p["W1"].T, c3)
    dx1 = dx1 + dy                                          # the residual path around the MLP
    da, g["Wqkv"], g["Wo"] = attention_back(dx1, c2, p["Wqkv"], p["Wo"], h)
    dx, g["g1"], g["b1"] = layer_norm_back(da, c1)
    return dx + dx1, g                                      # the residual path around attention

rng = np.random.default_rng(0)
B, T, d, h = 2, 5, 8, 2
p = {"g1": 1 + 0.1 * rng.normal(size=d), "b1": 0.1 * rng.normal(size=d),
     "Wqkv": rng.normal(size=(d, 3 * d)) / np.sqrt(d), "Wo": rng.normal(size=(d, d)) / np.sqrt(d),
     "g2": 1 + 0.1 * rng.normal(size=d), "b2": 0.1 * rng.normal(size=d),
     "W1": rng.normal(size=(d, 4 * d)) / np.sqrt(d), "c1": 0.1 * rng.normal(size=4 * d),
     "W2": rng.normal(size=(4 * d, d)) / np.sqrt(4 * d), "c2": 0.1 * rng.normal(size=d)}
x, R = rng.normal(size=(B, T, d)), rng.normal(size=(B, T, d))
y, cache = block(x, p, h)
dx, grads = block_back(R, cache, p, h)

def numgrad(f, a, eps=1e-6):
    g = np.zeros_like(a)
    for i in np.ndindex(a.shape):
        old = a[i]
        a[i] = old + eps; fp = f()
        a[i] = old - eps; fm = f()
        a[i] = old
        g[i] = (fp - fm) / (2 * eps)
    return g

loss = lambda: (block(x, p, h)[0] * R).sum()
for name in ["x"] + list(p):
    analytic = dx if name == "x" else grads[name]
    numeric = numgrad(loss, x if name == "x" else p[name])
    print(f"{name:5s} relative error {np.abs(analytic - numeric).max() / np.abs(numeric).max():.1e}")
```

1. The forward pass stores, for each sub-layer, exactly what its backward pass reads: normalised inputs and standard deviations,
   the per-head $Q$, $K$, $V$ and attention weights, the MLP's pre-activation and its tanh.
2. The backward pass runs in reverse: MLP, second layer norm, residual, attention, first layer norm, residual.
3. Every relative error is around $10^{-9}$ or smaller, which is what float64 finite differences can resolve.

**Check.** A single wrong transpose or a forgotten residual term would show up as an error near 1 for the affected parameters,
so this test pins down every line. Note the two places where the incoming gradient is *added* (`dx1 + dy` and `dx + dx1`): those
are the residual connections, and forgetting either is the most common bug in hand-written transformer backward passes.
:::

:::warning Common mistakes
1. **Normalising over the wrong axis.** Layer norm averages over the feature axis (the last one), per token; averaging over the
   batch or time axis turns it into a different, leaky normalisation.
2. **Splitting heads along the wrong axis.** Reshape the *feature* axis $d$ into $(h, d_h)$; reshaping $(T, d)$ as if it were
   $(h, T, d_h)$ mixes positions between heads with no error message.
3. **Scaling by $\sqrt d$ instead of $\sqrt{d_h}$.** Each head's dot products are over $d_h$ dimensions; using the model width makes
   attention too soft by a factor of $\sqrt h$.
4. **Forgetting a residual gradient.** The gradient that reaches $X$ is the sum of the path through the sub-layer and the identity
   path; dropping the identity path silently breaks deep models.
5. **Counting parameters with untied embeddings by accident.** GPT-2's 124M assumes the output layer reuses the token embeddings;
   an untied output layer adds another $Vd$, 38.6M parameters.
6. **Applying RoPE to values or to the residual stream.** Rotary embeddings rotate queries and keys only, after projection and
   before the dot product.
:::

:::quiz Quick check
- q: "A transformer block has $d = 1024$. Using the $12d^2 + 13d$ formula, about how many parameters does it have?"
  options: ["About 12.6 million", "About 1 million", "About 4.2 million", "About 50 million"]
  answer: A
  solution: |
    1. $12 \times 1024^2 = 12 \times 1{,}048{,}576 = 12{,}582{,}912$.
    2. The $13d$ bias and norm terms add only $13{,}312$, so the block has about **12.6 million**: **A**.
    3. B is $d^2$ alone (one projection), C counts only attention ($4d^2$), and D is far too large.
- q: "In a pre-norm block, where does information move between positions of the sequence?"
  options: ["Only in the attention sub-layer", "Only in the MLP", "In both the attention and the MLP", "In the layer norms"]
  answer: A
  solution: |
    1. Layer norm normalises each token's vector on its own, and the MLP is applied to each position separately.
    2. Only the attention weights combine values from different positions: **A**.
    3. B, C and D are wrong because those operations act per position.
- q: "With rotary embeddings, the score between a query at position 50 and a key at position 47 equals the score between the same query and key vectors at which positions?"
  options: ["Positions 10 and 7", "Positions 47 and 50", "Positions 100 and 94", "Only positions 50 and 47"]
  answer: A
  solution: |
    1. RoPE scores depend on the content and the relative distance $m - n$ only.
    2. $50 - 47 = 3$, and $10 - 7 = 3$: **A**.
    3. B reverses the distance to $-3$, which gives a different score (the rotation runs the other way). C doubles the distance. D ignores the relative property.
- q: "Which statements about the transformer block are true? Select all that apply."
  type: multi
  options: ["Pre-norm keeps an identity path from the block's input to its output", "Layer norm uses statistics computed across the batch", "Training costs about 6 FLOPs per parameter per token, plus attention", "The MLP holds about two thirds of a block's parameters"]
  answer: [A, C, D]
  solution: |
    1. A is true: $Y = X + \dots + \dots$, so $\partial Y/\partial X$ contains the identity.
    2. B is false: layer norm uses only the features of one token, which is why it needs no running statistics.
    3. C is true: forward $2N$, backward $4N$, so $6N$, plus the attention products.
    4. D is true: the MLP has $8d^2$ of the $12d^2$ weights.
:::

## Exercises

:::exercise [easy] Layer normalisation
Write `layer_norm(x, g, b, eps=1e-5)` that normalises each row (last axis) of `x` to mean 0 and variance 1 (using the
population variance plus `eps` under the square root), then multiplies by `g` and adds `b`. It must work for any number of
leading axes.

```python starter
import numpy as np

def layer_norm(x, g, b, eps=1e-5):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
x = rng.normal(3, 5, size=(4, 6))
y = layer_norm(x, np.ones(6), np.zeros(6))
assert np.allclose(y.mean(-1), 0) and np.allclose(y.var(-1), 1, atol=1e-4)
y2 = layer_norm(x, 2 * np.ones(6), np.full(6, 0.5))
assert np.allclose(y2, 2 * y + 0.5)
z = rng.normal(size=(2, 3, 5))
assert layer_norm(z, np.ones(5), np.zeros(5)).shape == (2, 3, 5)
assert np.allclose(layer_norm(z, np.ones(5), np.zeros(5))[1, 2], layer_norm(z[1, 2][None], np.ones(5), np.zeros(5))[0]), "each token on its own"
assert np.allclose(layer_norm(np.full((1, 4), 7.0), np.ones(4), np.zeros(4)), 0), "a constant vector normalises to 0 thanks to eps"
```

:::solution
```python
import numpy as np

def layer_norm(x, g, b, eps=1e-5):
    mu = x.mean(axis=-1, keepdims=True)
    var = x.var(axis=-1, keepdims=True)
    return (x - mu) / np.sqrt(var + eps) * g + b
```
`keepdims=True` keeps the reduced axis with length 1, so `x - mu` broadcasts correctly for any leading shape. The `eps` keeps
the division safe for a constant vector, whose variance is 0.
:::
:::

:::exercise [easy] The GELU
Write `gelu(x)` using the tanh approximation of the lesson. Test it against the exact form $x\,\Phi(x)$.

```python starter
import numpy as np

def gelu(x):
    pass
```

```python tests
import numpy as np
from math import erf, sqrt
xs = np.linspace(-5, 5, 101)
exact = np.array([x * 0.5 * (1 + erf(x / sqrt(2))) for x in xs])
assert np.abs(gelu(xs) - exact).max() < 1e-3, "the approximation is within 0.001 of the exact GELU"
assert gelu(np.array([0.0]))[0] == 0
assert gelu(np.array([-0.5]))[0] < 0, "GELU dips below zero for small negative inputs"
assert abs(gelu(np.array([10.0]))[0] - 10) < 1e-6 and abs(gelu(np.array([-10.0]))[0]) < 1e-6
```

:::solution
```python
import numpy as np

def gelu(x):
    return 0.5 * x * (1 + np.tanh(np.sqrt(2 / np.pi) * (x + 0.044715 * x ** 3)))
```
For large positive $x$ the tanh is 1 and GELU is $x$; for large negative $x$ it is $-1$ and GELU is 0, like a ReLU. Between, it
is smooth, with a minimum of about $-0.17$ near $x = -0.75$. Its derivative is continuous, which helps optimisation a little.
:::
:::

:::exercise [medium] Counting a model
Write `count_params(V, T, d, L, tied=True)` for a GPT-2-style model: $L$ blocks of $12d^2 + 13d$, a $V \times d$ token embedding,
a $T \times d$ position table, a final layer norm of $2d$, and, if `tied` is `False`, a separate $V \times d$ output matrix (no
bias). Also write `train_flops(N, D)` returning the $6ND$ estimate.

```python starter
def count_params(V, T, d, L, tied=True):
    pass

def train_flops(N, D):
    pass
```

```python tests
assert count_params(50257, 1024, 768, 12) == 124439808, "GPT-2 small"
assert count_params(50257, 1024, 1600, 48) == 1557611200, "GPT-2 XL"
assert count_params(50257, 1024, 768, 12, tied=False) == 124439808 + 50257 * 768
assert count_params(10, 4, 2, 0) == 10 * 2 + 4 * 2 + 4
assert train_flops(124439808, 10 ** 9) == 6 * 124439808 * 10 ** 9
```

:::solution
```python
def count_params(V, T, d, L, tied=True):
    n = L * (12 * d * d + 13 * d) + V * d + T * d + 2 * d
    if not tied:
        n += V * d
    return n

def train_flops(N, D):
    return 6 * N * D
```
GPT-2 XL comes to 1,557,611,200, the published "1.5 billion". Training GPT-2 small on a billion tokens costs about
$7.5 \times 10^{17}$ FLOPs, a few minutes on one modern accelerator at good utilisation.
:::
:::

:::exercise [medium] Rotary embeddings
Write `apply_rope(x, positions, base=10000.0)` for `x` of shape `(T, d)` (`d` even) that rotates each pair of columns
`(2i, 2i+1)` of row `t` by the angle `positions[t] * base ** (-2i / d)`, counter-clockwise: $(a, b) \mapsto (a\cos\phi - b\sin\phi,\ a\sin\phi + b\cos\phi)$.

```python starter
import numpy as np

def apply_rope(x, positions, base=10000.0):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
x = rng.normal(size=(4, 6))
assert np.allclose(apply_rope(x, [0, 0, 0, 0]), x), "position 0 is no rotation"
assert np.allclose(np.linalg.norm(apply_rope(x, [1, 5, 9, 200]), axis=1), np.linalg.norm(x, axis=1)), "rotations keep lengths"
y = apply_rope(np.array([[1.0, 0.0, 1.0, 0.0]]), [1])
assert np.allclose(y, [[np.cos(1), np.sin(1), np.cos(0.01), np.sin(0.01)]]), "pair 0 turns by 1 radian, pair 1 by 1/100"
q, k = rng.normal(size=(1, 8)), rng.normal(size=(1, 8))
s1 = apply_rope(q, [12]) @ apply_rope(k, [4]).T
s2 = apply_rope(q, [40]) @ apply_rope(k, [32]).T
assert np.allclose(s1, s2), "scores depend only on the distance"
```

:::hint
Build `theta = base ** (-np.arange(0, d, 2) / d)` (length `d/2`) and the angle table `np.asarray(positions)[:, None] * theta`.
Then fill the even and odd columns of the output from `x[:, 0::2]` and `x[:, 1::2]` with cosines and sines of the angles.
:::

:::solution
```python
import numpy as np

def apply_rope(x, positions, base=10000.0):
    T, d = x.shape
    theta = base ** (-np.arange(0, d, 2) / d)
    ang = np.asarray(positions, dtype=float)[:, None] * theta[None, :]
    c, s = np.cos(ang), np.sin(ang)
    out = np.empty_like(x, dtype=float)
    out[:, 0::2] = x[:, 0::2] * c - x[:, 1::2] * s
    out[:, 1::2] = x[:, 0::2] * s + x[:, 1::2] * c
    return out
```
Each pair is a 2D rotation, so lengths are preserved and a rotation by $m\theta$ followed by the inverse of a rotation by
$n\theta$ is a rotation by $(m - n)\theta$; that is the relative-position property the last test checks. Real implementations
precompute the cosine and sine tables once for all positions.
:::
:::

:::exercise [medium] Cross-attention
Write `cross_attention(Xd, Xe, Wq, Wk, Wv)` for one head: queries from the decoder states `Xd` (shape `(m, d)`), keys and values
from the encoder states `Xe` (shape `(n, d)`), scaled by the square root of the query width, with no mask. Return the `(m, d_v)`
output.

```python starter
import numpy as np

def cross_attention(Xd, Xe, Wq, Wk, Wv):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
Xd, Xe = rng.normal(size=(3, 8)), rng.normal(size=(5, 8))
Wq, Wk, Wv = rng.normal(size=(8, 4)), rng.normal(size=(8, 4)), rng.normal(size=(8, 6))
out = cross_attention(Xd, Xe, Wq, Wk, Wv)
assert out.shape == (3, 6), "one output per decoder position, with the value width"
Q, K, V = Xd @ Wq, Xe @ Wk, Xe @ Wv
S = Q @ K.T / 2.0; A = np.exp(S - S.max(1, keepdims=True)); A /= A.sum(1, keepdims=True)
assert np.allclose(out, A @ V)
perm = [2, 0, 4, 1, 3]
assert np.allclose(cross_attention(Xd, Xe[perm], Wq, Wk, Wv), out), "the encoder states act as an unordered memory"
```

:::solution
```python
import numpy as np

def cross_attention(Xd, Xe, Wq, Wk, Wv):
    Q, K, V = Xd @ Wq, Xe @ Wk, Xe @ Wv
    S = Q @ K.T / np.sqrt(Q.shape[1])
    A = np.exp(S - S.max(axis=1, keepdims=True))
    A /= A.sum(axis=1, keepdims=True)
    return A @ V
```
The attention matrix is $m \times n$: each decoder position reads from all encoder positions, and no causal mask is needed because
the whole source is known. Permuting the encoder states permutes keys and values together, which leaves the weighted sums
unchanged; any order information must already be inside the encoder states.
:::
:::

:::exercise [hard] Layer norm backward
Write `layer_norm_backward(dy, x, g, eps=1e-5)` for `x` of shape `(N, d)` returning `(dx, dg, db)`, the gradients of a scalar
loss with respect to `x`, `g` and `b`, given `dy`, its gradient with respect to the layer norm's output.

```python starter
import numpy as np

def layer_norm_backward(dy, x, g, eps=1e-5):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
N, d = 5, 7
x, g, b, R = rng.normal(size=(N, d)), rng.normal(size=d), rng.normal(size=d), rng.normal(size=(N, d))
def f(x, g, b):
    mu = x.mean(1, keepdims=True); s = np.sqrt(x.var(1, keepdims=True) + 1e-5)
    return (((x - mu) / s * g + b) * R).sum()
def num(fun, a, eps=1e-6):
    out = np.zeros_like(a)
    for i in np.ndindex(a.shape):
        old = a[i]; a[i] = old + eps; fp = fun(); a[i] = old - eps; fm = fun(); a[i] = old
        out[i] = (fp - fm) / (2 * eps)
    return out
dx, dg, db = layer_norm_backward(R, x, g)
assert np.allclose(dx, num(lambda: f(x, g, b), x), atol=1e-6), "dx"
assert np.allclose(dg, num(lambda: f(x, g, b), g), atol=1e-6), "dg"
assert np.allclose(db, num(lambda: f(x, g, b), b), atol=1e-6), "db"
assert np.allclose(dx.sum(1), 0, atol=1e-9), "shifting a token's features equally cannot change the output"
```

:::hint
Recompute `xhat` and `std` from `x`. With `gh = dy * g`, the input gradient is
`(gh - gh.mean(1, keepdims=True) - xhat * (gh * xhat).mean(1, keepdims=True)) / std`. The parameter gradients sum over the
rows.
:::

:::solution
```python
import numpy as np

def layer_norm_backward(dy, x, g, eps=1e-5):
    mu = x.mean(axis=1, keepdims=True)
    std = np.sqrt(x.var(axis=1, keepdims=True) + eps)
    xhat = (x - mu) / std
    gh = dy * g
    dx = (gh - gh.mean(axis=1, keepdims=True) - xhat * (gh * xhat).mean(axis=1, keepdims=True)) / std
    dg = (dy * xhat).sum(axis=0)
    db = dy.sum(axis=0)
    return dx, dg, db
```
The formula follows from the Jacobian $\partial\hat x_j/\partial x_i = (\delta_{ij} - 1/d - \hat x_i\hat x_j/d)/\sigma$. The last test is a
neat consequence: adding the same constant to every feature of a token changes nothing after normalisation, so the gradient's
components must sum to zero. Projecting out the mean is exactly what the `- gh.mean(...)` term does.
:::
:::

:::exercise [hard] The MLP backward pass
Write `mlp_backward(dy, x, W1, c1, W2)` for the GELU MLP $y = \operatorname{GELU}(xW_1 + \mathbf{c}_1)W_2 + \mathbf{c}_2$ on
`x` of shape `(N, d)`, returning a dictionary with the gradients `"x"`, `"W1"`, `"c1"`, `"W2"` and `"c2"`. Use the tanh form of
the GELU.

```python starter
import numpy as np

def mlp_backward(dy, x, W1, c1, W2):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(8)
N, d, f = 4, 3, 6
x, W1, c1 = rng.normal(size=(N, d)), rng.normal(size=(d, f)), rng.normal(size=f)
W2, c2, R = rng.normal(size=(f, d)), rng.normal(size=d), rng.normal(size=(N, d))
K = np.sqrt(2 / np.pi)
gelu = lambda u: 0.5 * u * (1 + np.tanh(K * (u + 0.044715 * u ** 3)))
loss = lambda: ((gelu(x @ W1 + c1) @ W2 + c2) * R).sum()
def num(a, eps=1e-6):
    out = np.zeros_like(a)
    for i in np.ndindex(a.shape):
        old = a[i]; a[i] = old + eps; fp = loss(); a[i] = old - eps; fm = loss(); a[i] = old
        out[i] = (fp - fm) / (2 * eps)
    return out
g = mlp_backward(R, x, W1, c1, W2)
for name, arr in [("x", x), ("W1", W1), ("c1", c1), ("W2", W2), ("c2", c2)]:
    assert np.allclose(g[name], num(arr), atol=1e-5), name
```

:::hint
Forward first: `u = x @ W1 + c1`, `t = tanh(K (u + 0.044715 u^3))`, `a = 0.5 u (1 + t)`. Then backward: `dW2 = a.T @ dy`,
`dc2 = dy.sum(0)`, `da = dy @ W2.T`, `du = da * GELU'(u)` using the derivative from the lesson, and finally `dW1`, `dc1` and `dx`.
:::

:::solution
```python
import numpy as np

def mlp_backward(dy, x, W1, c1, W2):
    K = np.sqrt(2 / np.pi)
    u = x @ W1 + c1
    t = np.tanh(K * (u + 0.044715 * u ** 3))
    a = 0.5 * u * (1 + t)
    da = dy @ W2.T
    du = da * (0.5 * (1 + t) + 0.5 * u * (1 - t ** 2) * K * (1 + 3 * 0.044715 * u ** 2))
    return {"x": du @ W1.T, "W1": x.T @ du, "c1": du.sum(axis=0), "W2": a.T @ dy, "c2": dy.sum(axis=0)}
```
Each line is the backward rule of one forward operation, in reverse order. The GELU derivative uses the product rule on
$\tfrac12u(1 + t)$, with $t' = (1 - t^2)\,K(1 + 3 \times 0.044715u^2)$. Storing `u` and `t` from the forward pass (as the lesson's block
does) avoids recomputing the tanh.
:::
:::

:::summary
- A GPT block is pre-norm attention plus a per-position GELU MLP, each added to the **residual stream**:
  $X_1 = X + \operatorname{MHA}(\operatorname{LN}(X))$, $Y = X_1 + \operatorname{MLP}(\operatorname{LN}(X_1))$.
- Only attention moves information between positions; the causal mask makes position $t$ depend only on positions $\le t$.
- **Layer norm** normalises each token's features; the MLP (two thirds of the weights) acts like a large key-value memory.
- **Pre-norm** keeps an identity gradient path; scaling output projections by $1/\sqrt{2L}$ keeps the stream's size stable.
- **RoPE** rotates queries and keys by position-dependent angles so that scores depend only on relative distance.
- A block has $12d^2 + 13d$ parameters; GPT-2 small totals 124,439,808. Training costs about $6N$ FLOPs per token plus attention.
- The backward pass adds residual gradients, uses the layer-norm rule
  $\bar x = (\hat g - \operatorname{mean}\hat g - \hat x\operatorname{mean}(\hat g\hat x))/\sigma$, and passes a finite-difference check.
:::
