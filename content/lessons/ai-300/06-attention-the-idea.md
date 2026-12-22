---
title: "Attention, the idea"
minutes: 95
objectives:
  - "Explain attention as a differentiable, soft dictionary lookup with queries, keys and values"
  - "Implement scaled dot-product attention and justify the $1/\\sqrt{d}$ scale"
  - "Build self-attention with causal masks, multiple heads and positional encodings"
  - "Describe the transformer block and compare its costs and strengths with recurrent networks"
  - "Derive the backward pass of attention and train a model that learns where to look"
---

Ask a translator to render a 40-word sentence and watch their eyes: while writing each word of the translation, they glance
back at the one or two source words it depends on. The encoder-decoder RNN of the last lesson cannot do that. It must squeeze
the entire source sentence into one fixed-size vector before writing a single word, and its translations collapsed on long
sentences. In 2014 Bahdanau, Cho and Bengio let the decoder look back at *every* encoder state and take a weighted average,
with weights computed from how relevant each state seems right now. That mechanism, **attention**, fixed long-sentence
translation. Three years later, Vaswani and colleagues showed in "Attention Is All You Need" that you can drop the recurrence
entirely and build a network out of attention alone: the **transformer**, the architecture behind today's language models.
This lesson builds the idea from a dictionary lookup up to a transformer block, and trains a tiny model that learns where to look.

## A soft dictionary lookup

A Python dictionary maps **keys** to **values**: given a **query**, it finds the key that equals the query and returns that
key's value. It is all-or-nothing and not differentiable: a query that is nearly equal to a key gets nothing, and there is no
gradient to say "you were close".

Attention is a soft version. Given a query vector $\mathbf{q}$, keys $\mathbf{k}_1, \dots, \mathbf{k}_n$ and values
$\mathbf{v}_1, \dots, \mathbf{v}_n$, it

1. scores every key by its similarity to the query, $s_i = \mathbf{q}^\top\mathbf{k}_i$;
2. turns the scores into **attention weights** with a softmax, $\alpha_i = e^{s_i}/\sum_j e^{s_j}$, which are positive and sum to 1;
3. returns the weighted average of the values, $\mathbf{o} = \sum_i\alpha_i\mathbf{v}_i$.

If one key matches much better than the rest, its weight is close to 1 and attention behaves like a lookup; if several match,
it blends them. Every step is differentiable, so gradients can teach the network what to put in queries, keys and values.

:::example Attention by hand
**Problem.** A query $\mathbf{q} = (1, 0)$ attends over three items with keys $(1, 0)$, $(0, 1)$, $(1, 1)$ and values $(1, 0)$,
$(0, 1)$, $(0.5, 0.5)$. Using the scaled scores $s_i = \mathbf{q}^\top\mathbf{k}_i/\sqrt{2}$ (the next section explains the
scale), compute the weights and the output.

**Plan.** Scores, then softmax, then the weighted sum of values.

**Solution.**

1. Dot products: $1, 0, 1$; scaled by $1/\sqrt2$: $s = (0.707, 0, 0.707)$.
2. Exponentials: $e^{0.707} = 2.028$, $e^{0} = 1$, $2.028$; their sum is $5.056$, so $\boldsymbol\alpha = (0.401, 0.198, 0.401)$.
3. Output: $0.401\,(1, 0) + 0.198\,(0, 1) + 0.401\,(0.5, 0.5) = (0.602, 0.398)$.

```python run
import numpy as np

q = np.array([1.0, 0.0])
K = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
V = np.array([[1.0, 0.0], [0.0, 1.0], [0.5, 0.5]])
s = K @ q / np.sqrt(2)
alpha = np.exp(s) / np.exp(s).sum()
print("scores :", s.round(3))
print("weights:", alpha.round(3), " sum =", alpha.sum())
print("output :", (alpha @ V).round(3))
print("with a 10x sharper query:", (np.exp(10 * s) / np.exp(10 * s).sum()).round(3))
```

**Check.** The two keys that agree with the query in their first coordinate get equal, larger weights; the orthogonal key gets
less but not zero. Scaling the query up by 10 makes the weights almost one-hot on the matching keys, which shows how a network
can make its attention sharper or softer just by changing the size of its queries.
:::

## Scaled dot-product attention

With many queries at once, stacked as rows of $Q \in \mathbb{R}^{m \times d}$, and keys and values as rows of
$K \in \mathbb{R}^{n \times d}$ and $V \in \mathbb{R}^{n \times d_v}$, the whole computation is two matrix products and a row-wise
softmax:

$$
\operatorname{Attention}(Q, K, V) = \operatorname{softmax}\!\left(\frac{QK^\top}{\sqrt{d}}\right)V .
$$

The $m \times n$ matrix $A = \operatorname{softmax}(QK^\top/\sqrt d)$ holds one row of attention weights per query. Why divide by
$\sqrt d$? If the entries of $\mathbf{q}$ and $\mathbf{k}$ are independent with mean 0 and variance 1, then
$\mathbf{q}^\top\mathbf{k} = \sum_{j=1}^d q_jk_j$ is a sum of $d$ terms of variance 1, so it has variance $d$. With $d = 512$ the
scores have standard deviation about 23, the softmax puts almost all its weight on one key, and its gradient (which is small
whenever the output is nearly one-hot, as for a saturated sigmoid) all but vanishes. Dividing by $\sqrt d$ brings the variance
back to 1 whatever the dimension.

```python run
import numpy as np

rng = np.random.default_rng(0)
print(" d    | score std | largest weight, unscaled | largest weight, scaled by 1/sqrt(d)")
for d in [4, 64, 512]:
    q, K = rng.normal(size=(2000, d)), rng.normal(size=(2000, 10, d))
    s = np.einsum("bd,bnd->bn", q, K)
    def top(s):
        a = np.exp(s - s.max(1, keepdims=True)); a /= a.sum(1, keepdims=True)
        return a.max(1).mean()
    print(f"{d:4d}  | {s.std():9.1f} | {top(s):24.3f} | {top(s / np.sqrt(d)):.3f}")
```

Without scaling, attention over 10 random keys in 512 dimensions is effectively a hard, untrainable lookup from the very first
step; with scaling it starts soft in every dimension.

## Self-attention and positions

In **self-attention** the queries, keys and values all come from the same sequence. Each position $t$ of an input
$X \in \mathbb{R}^{n \times d}$ produces all three through learned projections,

$$
Q = XW_Q,\qquad K = XW_K,\qquad V = XW_V,
$$

and every position attends to every position. In one layer, word 40 can draw information directly from word 1: the path
between any two positions has length 1, compared with 39 recurrent steps in an RNN, and all $n$ positions are computed
in parallel with matrix products. The price is the $n \times n$ attention matrix: time and memory grow like $n^2d$, which is why
long contexts are expensive.

Self-attention has a surprising property: it ignores order. Permute the rows of $X$ and the rows of the output are permuted the
same way, because nothing in the formula refers to positions. It is **permutation equivariant**, a model of *sets*. For
sequences we must add order back, usually by adding a **positional encoding** $P \in \mathbb{R}^{n \times d}$ to the input,
$X + P$. The original transformer used fixed sinusoids,

$$
P_{t, 2i} = \sin\!\big(t/10000^{2i/d}\big),\qquad P_{t, 2i+1} = \cos\!\big(t/10000^{2i/d}\big),
$$

a different frequency for each pair of dimensions, so that each position gets a unique pattern and a shift by $k$ positions is
a fixed rotation of each pair, which the network can learn to read as relative position. Many models instead learn $P$ as a
parameter, and recent ones rotate queries and keys by position-dependent angles (rotary embeddings).

```python run
import numpy as np

def softmax(S):
    E = np.exp(S - S.max(-1, keepdims=True)); return E / E.sum(-1, keepdims=True)

def self_attention(X, Wq, Wk, Wv):
    Q, K, V = X @ Wq, X @ Wk, X @ Wv
    return softmax(Q @ K.T / np.sqrt(Q.shape[1])) @ V

def sinusoids(n, d):
    t = np.arange(n)[:, None]; i = np.arange(0, d, 2)[None, :]
    P = np.zeros((n, d)); P[:, 0::2] = np.sin(t / 10000 ** (i / d)); P[:, 1::2] = np.cos(t / 10000 ** (i / d))
    return P

rng = np.random.default_rng(1)
n, d = 5, 8
X = rng.normal(size=(n, d)); Wq, Wk, Wv = (rng.normal(size=(d, d)) / np.sqrt(d) for _ in range(3))
perm = np.array([3, 0, 4, 1, 2])
out = self_attention(X, Wq, Wk, Wv)
print("no positions:   permuting the input permutes the output:",
      np.allclose(self_attention(X[perm], Wq, Wk, Wv), out[perm]))
P = sinusoids(n, d)
out_p = self_attention(X + P, Wq, Wk, Wv)
print("with positions: same check:", np.allclose(self_attention(X[perm] + P, Wq, Wk, Wv), out_p[perm]))
print("position encodings, first 4 dims:\n", P[:, :4].round(3))
```

## Masks and multiple heads

A language model predicts token $t + 1$ from tokens $1, \dots, t$, so position $t$ must not attend to later positions: that would
be reading the answer. A **causal mask** sets the scores above the diagonal to $-\infty$ before the softmax, so their weights are
exactly zero. With it, one forward pass over a sequence trains all $n$ next-token predictions at once, in parallel, with no
cheating. (A **padding mask** similarly hides the padding tokens used to make sequences in a batch the same length.)

```text
causal mask for n = 4       (1 = may attend)
            key: 1 2 3 4
 query 1:        1 0 0 0
 query 2:        1 1 0 0
 query 3:        1 1 1 0
 query 4:        1 1 1 1
```

One attention pattern per layer is limiting: a word may need to look at its verb for one purpose and at the previous word for
another. **Multi-head attention** runs $h$ attention operations in parallel, each in its own lower-dimensional subspace of size
$d/h$, then concatenates their outputs and mixes them with an output projection $W_O$:

$$
\operatorname{head}_j = \operatorname{Attention}(XW_Q^{(j)}, XW_K^{(j)}, XW_V^{(j)}),\qquad
\operatorname{MHA}(X) = [\operatorname{head}_1, \dots, \operatorname{head}_h]\,W_O .
$$

In code, the $h$ projections are one $d \times d$ matrix whose output columns are split into $h$ groups, so multi-head attention
costs the same as one head of full width. Trained transformers really do develop specialised heads: ones that attend to the
previous token, ones that match brackets, ones that copy a name seen earlier.

```python run
import numpy as np

def softmax(S):
    E = np.exp(S - S.max(-1, keepdims=True)); return E / E.sum(-1, keepdims=True)

def mha(X, Wq, Wk, Wv, Wo, h, causal=True):
    n, d = X.shape; dh = d // h
    split = lambda M: M.reshape(n, h, dh).transpose(1, 0, 2)              # (h, n, dh)
    Q, K, V = split(X @ Wq), split(X @ Wk), split(X @ Wv)
    S = Q @ K.transpose(0, 2, 1) / np.sqrt(dh)                            # (h, n, n)
    if causal:
        S = np.where(np.triu(np.ones((n, n), dtype=bool), k=1), -np.inf, S)
    A = softmax(S)
    heads = A @ V                                                         # (h, n, dh)
    return heads.transpose(1, 0, 2).reshape(n, d) @ Wo, A

rng = np.random.default_rng(2)
n, d, h = 6, 16, 4
X = rng.normal(size=(n, d))
Ws = [rng.normal(size=(d, d)) / np.sqrt(d) for _ in range(4)]
out, A = mha(X, *Ws, h=h)
print("output shape:", out.shape, "  attention shape (heads, queries, keys):", A.shape)
print("head 0 weights (rows sum to 1, zeros above the diagonal):\n", A[0].round(2))
X2 = X.copy(); X2[4:] += 10.0                                             # change the last two tokens
out2, _ = mha(X2, *Ws, h=h)
print("outputs at positions 0-3 unchanged by future tokens:", np.allclose(out[:4], out2[:4]))
```

## The transformer block

A transformer is a stack of identical blocks. Each block has two sub-layers, each wrapped in a residual connection (lesson 4)
and a layer norm (lesson 3). In the now-standard **pre-norm** arrangement:

$$
X \leftarrow X + \operatorname{MHA}\big(\operatorname{LN}(X)\big),\qquad X \leftarrow X + \operatorname{MLP}\big(\operatorname{LN}(X)\big),
$$

where the MLP is applied to each position separately: $d \to 4d \to d$ with a GELU or ReLU in between. Think of the residual
**stream** $X$ as a shared workspace that every layer reads from and adds to. Attention is the only place where positions
exchange information; the MLP then processes each position's gathered information on its own. Per block there are about
$4d^2$ attention parameters ($W_Q, W_K, W_V, W_O$) and $8d^2$ MLP parameters, so about $12d^2$ in all.

| | RNN | Transformer |
|---|---|---|
| Path between positions $i$ and $j$ | $\lvert i - j\rvert$ steps | 1 step |
| Parallel over the sequence in training | no | yes |
| Cost per layer | $O(nd^2)$ | $O(n^2d + nd^2)$ |
| Memory of the past when generating | fixed-size state | grows with $n$ (the "KV cache") |
| Order | built in | added by positional encodings |

Three families use the same block. **Encoder-only** models (BERT, 2018) use unmasked attention and are trained to fill in
hidden words, which suits classification and search. **Decoder-only** models (the GPT series from 2018) use causal attention and
next-token prediction, which suits generation; scaling them up gave today's large language models. **Encoder-decoder**
models (the original 2017 transformer, T5) add **cross-attention**, where the decoder's queries attend to the encoder's keys and
values: Bahdanau's idea, in its modern form. Vision transformers (2020) cut an image into patches and treat them as tokens.

## Learning where to look

:::example Training an attention head to retrieve
**Problem.** Each example holds 8 items, each with a random unit **key** in $\mathbb{R}^8$ and a **value**, a label from 0 to 9.
The query is a noisy copy of one item's key, and the target is that item's label. The model has one learnable $8 \times 8$ matrix
$W$: scores $s_i = \mathbf{q}^\top W\mathbf{k}_i/\sqrt 8$, weights $\boldsymbol\alpha = \operatorname{softmax}(\mathbf{s})$, and the
predicted probability of label $c$ is the total attention on items labelled $c$. Train it from a small random $W$ and inspect
what it learns.

**Plan.** The loss is $-\log p$ with $p = \sum_i\alpha_im_i$, where $m_i = 1$ if item $i$ has the target label. Through the softmax,
$\partial(-\log p)/\partial s_i = \alpha_i - \alpha_im_i/p$: weight should move from the wrong items onto the right ones, in proportion
to how much each already has. Then $\partial s_i/\partial W = \mathbf{q}\mathbf{k}_i^\top/\sqrt 8$. Train with Adam on fresh random
batches.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
d, n, C = 8, 8, 10

def batch(B):
    keys = rng.normal(size=(B, n, d)); keys /= np.linalg.norm(keys, axis=2, keepdims=True)
    vals = rng.integers(0, C, size=(B, n))
    j = rng.integers(0, n, size=B)                                   # which item is asked for
    q = keys[np.arange(B), j] + rng.normal(0, 0.2, size=(B, d))      # a noisy copy of its key
    return q, keys, vals, vals[np.arange(B), j]

def forward(W, q, keys, vals):
    s = np.einsum("bd,de,bne->bn", q, W, keys) / np.sqrt(d)
    a = np.exp(s - s.max(1, keepdims=True)); a /= a.sum(1, keepdims=True)
    P = np.zeros((len(q), C))
    np.add.at(P, (np.repeat(np.arange(len(q)), n), vals.ravel()), a.ravel())   # attention mass per label
    return a, P

W = rng.normal(0, 0.1, (d, d)); m, v = np.zeros_like(W), np.zeros_like(W)
qt, kt, vt, yt = batch(2000)                                         # a fixed test set
for step in range(1, 401):
    q, keys, vals, y = batch(64)
    a, P = forward(W, q, keys, vals)
    mask = (vals == y[:, None]).astype(float)
    p = (a * mask).sum(1)
    ds = (a - a * mask / p[:, None]) / len(y)                       # d(mean loss)/d(scores)
    g = np.einsum("bn,bd,bne->de", ds, q, keys) / np.sqrt(d)
    m = 0.9 * m + 0.1 * g; v = 0.999 * v + 0.001 * g ** 2
    W -= 0.1 * (m / (1 - 0.9 ** step)) / (np.sqrt(v / (1 - 0.999 ** step)) + 1e-8)
    if step in (1, 50, 100, 400):
        acc = np.mean(forward(W, qt, kt, vt)[1].argmax(1) == yt)
        print(f"step {step:3d}  loss {-np.log(p).mean():.3f}  test accuracy {acc:.3f}")

nearest = np.argmin(((kt - qt[:, None, :]) ** 2).sum(2), axis=1)
print("best possible (nearest key):", np.mean(vt[np.arange(2000), nearest] == yt))
off = W - np.diag(np.diag(W))
print(f"learned W: mean diagonal {np.diag(W).mean():.1f}, mean |off-diagonal| {np.abs(off).mean():.2f}")
```

1. At the start the attention is nearly uniform, and accuracy is about a third (the most common label among the 8 items is
   sometimes right).
2. Within a hundred steps the model retrieves the right item almost every time, matching the accuracy of an exact
   nearest-key search; the remaining errors are queries whose noise made another key look closer.

**Check.** Look at what was learned: $W$ is nearly a large multiple of the identity. The model discovered that it should compare
the query with each key by a plain dot product (the identity part) and that it should make the softmax sharp (the large
multiple), turning a soft average into an almost exact lookup. Nobody told it either fact; the gradient
$\alpha_i - \alpha_im_i/p$ pushed attention towards the items that helped.
:::

The backward pass of a whole attention layer follows the same pattern. With $S = QK^\top/\sqrt d$, $A = \operatorname{softmax}(S)$
row by row and $O = AV$:

$$
\bar V = A^\top\bar O,\qquad \bar A = \bar OV^\top,\qquad
\bar S = A\odot\Big(\bar A - \operatorname{rowsum}(\bar A\odot A)\Big),\qquad
\bar Q = \frac{\bar SK}{\sqrt d},\qquad \bar K = \frac{\bar S^\top Q}{\sqrt d}.
$$

The middle formula is the backward pass of a softmax: for each row, $\bar s_j = a_j(\bar a_j - \sum_k\bar a_ka_k)$. You will
implement and gradient-check it in an exercise; combined with lesson 3's layer norm and lesson 2's linear layers, it is
everything needed to train a transformer from scratch, which the module project invites you to do.

:::warning Common mistakes
1. **Forgetting the $1/\sqrt{d}$ scale** (or using the full model width instead of the head width $d/h$). Attention starts
   saturated and learns very slowly.
2. **Applying the mask after the softmax.** Zeroing weights after normalising leaves rows that no longer sum to 1, and the
   future still influenced the normaliser. Mask the *scores* with $-\infty$ (or a large negative number) before the softmax.
3. **Masking the wrong triangle.** Query $t$ may see keys $1..t$: hide entries with key index *greater* than query index,
   `np.triu(..., k=1)`. A test that changes future tokens and checks that earlier outputs do not move catches this.
4. **Forgetting positional information.** Without it a transformer sees a bag of tokens; "dog bites man" and "man bites dog"
   look the same.
5. **Mixing up the head reshapes.** Split the feature axis into `(h, d/h)` and move the head axis to the front; reshaping the
   sequence axis instead silently mixes positions across heads.
6. **Ignoring the quadratic cost.** Doubling the context quadruples the attention matrix; a sequence of 32,000 tokens has a
   billion attention weights per head per layer.
:::

:::quiz Quick check
- q: "Queries and keys have independent entries with mean 0 and variance 1 in $d = 64$ dimensions. What is the standard deviation of $\\mathbf{q}^\\top\\mathbf{k}$, and of the scaled score?"
  options: ["8 and 1", "64 and 8", "1 and 1/8", "8 and 1/8"]
  answer: A
  solution: |
    1. $\mathbf{q}^\top\mathbf{k}$ is a sum of 64 independent products, each with variance $1 \cdot 1 = 1$, so its variance is 64 and its standard deviation $\sqrt{64} = 8$.
    2. Dividing by $\sqrt{d} = 8$ gives standard deviation 1: **A**.
    3. B confuses variance and standard deviation; C and D divide one time too many.
- q: "Why does a decoder-only language model use a causal mask?"
  options: ["So that each position predicts the next token without seeing it or anything after it", "To make attention cost linear in the sequence length", "Because softmax is undefined for long sequences", "To give the model positional information"]
  answer: A
  solution: |
    1. Training predicts token $t + 1$ at every position $t$ in parallel; if position $t$ could attend to $t + 1$, it could copy the answer.
    2. The mask hides all later positions, so every prediction is honest: **A**.
    3. B is false: masking skips work only if the implementation exploits it, and the cost is still quadratic. C is false. D is a side effect at best; positional encodings are the standard way to give order.
- q: "Which statements about self-attention are true? Select all that apply."
  type: multi
  options: ["Without positional encodings it is permutation equivariant", "Any two positions are connected by a path of length 1 in one layer", "Its cost per layer grows quadratically with sequence length", "Multi-head attention with $h$ heads costs about $h$ times as much as one head of the full width"]
  answer: [A, B, C]
  solution: |
    1. A: nothing in $\operatorname{softmax}(QK^\top/\sqrt d)V$ refers to positions, so permuting rows of $X$ permutes the output rows. True.
    2. B: every query attends to every key directly. True.
    3. C: the attention matrix is $n \times n$. True.
    4. D is false: each head works in dimension $d/h$, so the total cost is about the same as one full-width head.
- q: "In the retrieval example, the trained matrix $W$ ended up close to $c\\,I$ with a large $c$. What does the large $c$ achieve?"
  options: ["It makes the softmax sharp, so attention nearly selects a single item", "It normalises the keys", "It makes the attention weights sum to $c$", "It adds positional information"]
  answer: A
  solution: |
    1. With $W = cI$ the scores are $c\,\mathbf{q}^\top\mathbf{k}_i/\sqrt d$: the dot products scaled up by $c$.
    2. Multiplying all scores by a large factor sharpens the softmax towards a one-hot distribution on the best match: **A**.
    3. B: the keys were already unit vectors. C: softmax weights always sum to 1. D: this task has no positions at all.
:::

## Exercises

:::exercise [easy] A causal mask
Write `causal_mask(n)` returning an `n x n` boolean array that is `True` where query $i$ may attend to key $j$ (that is,
$j \le i$) and `False` elsewhere.

```python starter
import numpy as np

def causal_mask(n):
    pass
```

```python tests
import numpy as np
M = causal_mask(4)
assert M.dtype == bool and M.shape == (4, 4)
assert np.array_equal(M, [[1, 0, 0, 0], [1, 1, 0, 0], [1, 1, 1, 0], [1, 1, 1, 1]])
assert causal_mask(1).tolist() == [[True]]
assert causal_mask(100).sum() == 100 * 101 // 2, "n(n+1)/2 allowed pairs"
```

:::solution
```python
import numpy as np

def causal_mask(n):
    return np.tril(np.ones((n, n), dtype=bool))
```
`np.tril` keeps the lower triangle including the diagonal: query $i$ sees keys $0, \dots, i$. Equivalently,
`np.arange(n)[:, None] >= np.arange(n)[None, :]`. The diagonal must be included: a position may attend to itself.
:::
:::

:::exercise [easy] A masked softmax
Write `masked_softmax(S, mask)` that returns the row-wise softmax of `S` over the entries where `mask` is `True`, with exactly
zero weight elsewhere. Every row has at least one `True`.

```python starter
import numpy as np

def masked_softmax(S, mask):
    pass
```

```python tests
import numpy as np
S = np.array([[1.0, 2.0, 3.0], [1.0, 1.0, 1000.0]])
mask = np.array([[True, True, False], [True, True, False]])
A = masked_softmax(S, mask)
assert np.allclose(A.sum(1), 1), "rows sum to 1"
assert np.all(A[~mask] == 0), "masked entries get exactly zero weight"
assert np.allclose(A[0, :2], np.exp([1, 2]) / np.exp([1, 2]).sum())
assert np.allclose(A[1, :2], 0.5), "a huge masked score must not affect the rest"
assert np.all(np.isfinite(A))
```

:::hint
Replace masked scores by `-np.inf` with `np.where`, then subtract the row maximum (taken after masking) and exponentiate:
`np.exp(-np.inf)` is exactly 0.
:::

:::solution
```python
import numpy as np

def masked_softmax(S, mask):
    S = np.where(mask, S, -np.inf)
    E = np.exp(S - S.max(axis=-1, keepdims=True))
    return E / E.sum(axis=-1, keepdims=True)
```
Masking before the softmax means the masked scores take part in neither the numerator nor the normaliser. Taking the maximum
after masking matters too: in the second row the masked score 1000 would otherwise be the maximum, and the real scores would
underflow to 0, giving 0/0. Since each row has at least one allowed entry, the row maximum is finite.
:::
:::

:::exercise [medium] Scaled dot-product attention
Write `attention(Q, K, V, mask=None)` returning `(O, A)` where `A = softmax(Q @ K.T / sqrt(d))` row by row (with masked entries
excluded when `mask` is given) and `O = A @ V`. `d` is the number of columns of `Q`.

```python starter
import numpy as np

def attention(Q, K, V, mask=None):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
Q, K, V = rng.normal(size=(3, 4)), rng.normal(size=(5, 4)), rng.normal(size=(5, 2))
O, A = attention(Q, K, V)
assert O.shape == (3, 2) and A.shape == (3, 5)
S = Q @ K.T / 2.0; E = np.exp(S - S.max(1, keepdims=True)); ref = E / E.sum(1, keepdims=True)
assert np.allclose(A, ref) and np.allclose(O, ref @ V)
q = np.array([[0.0, 0.0, 0.0, 0.0]])
assert np.allclose(attention(q, K, V)[0], V.mean(0)), "a zero query averages the values uniformly"
X = rng.normal(size=(4, 4)); M = np.tril(np.ones((4, 4), dtype=bool))
O2, A2 = attention(X, X, X, M)
assert np.allclose(O2[0], X[0]), "the first position can only attend to itself"
assert np.allclose(np.triu(A2, 1), 0)
```

:::solution
```python
import numpy as np

def attention(Q, K, V, mask=None):
    S = Q @ K.T / np.sqrt(Q.shape[1])
    if mask is not None:
        S = np.where(mask, S, -np.inf)
    E = np.exp(S - S.max(axis=1, keepdims=True))
    A = E / E.sum(axis=1, keepdims=True)
    return A @ V, A
```
Two of the tests describe attention's limiting cases: a query that matches nothing (all scores equal) gives a plain average of
the values, and a position that may only see itself returns its own value. Everything between is a learned blend.
:::
:::

:::exercise [medium] Sinusoidal positional encodings
Write `positional_encoding(n, d)` returning the $n \times d$ matrix of the lesson ($d$ even): column $2i$ is
$\sin(t/10000^{2i/d})$ and column $2i + 1$ is $\cos(t/10000^{2i/d})$ for position $t = 0, \dots, n - 1$.

```python starter
import numpy as np

def positional_encoding(n, d):
    pass
```

```python tests
import numpy as np
P = positional_encoding(50, 16)
assert P.shape == (50, 16)
assert np.allclose(P[0, 0::2], 0) and np.allclose(P[0, 1::2], 1), "position 0: sin 0 = 0, cos 0 = 1"
assert np.isclose(P[3, 0], np.sin(3)) and np.isclose(P[3, 1], np.cos(3)), "the first pair has frequency 1"
assert np.isclose(P[7, 6], np.sin(7 / 10000 ** (6 / 16)))
assert np.allclose((P[:, 0::2] ** 2 + P[:, 1::2] ** 2), 1), "each (sin, cos) pair lies on the unit circle"
dots = [P[t] @ P[t + 5] for t in range(40)]
assert np.allclose(dots, dots[0]), "the dot product of two encodings depends only on their distance"
```

:::hint
Build `t = np.arange(n)[:, None]` and `two_i = np.arange(0, d, 2)[None, :]`; the angles `t / 10000 ** (two_i / d)` have shape
`(n, d/2)`; assign their sines to `P[:, 0::2]` and cosines to `P[:, 1::2]`.
:::

:::solution
```python
import numpy as np

def positional_encoding(n, d):
    t = np.arange(n)[:, None]
    two_i = np.arange(0, d, 2)[None, :]
    angles = t / 10000 ** (two_i / d)
    P = np.zeros((n, d))
    P[:, 0::2] = np.sin(angles)
    P[:, 1::2] = np.cos(angles)
    return P
```
Each pair of columns is a point moving round the unit circle at its own speed, fast for the first pair and very slow for the
last, like the hands of a clock. The last test shows why this helps attention: $\sin a\sin b + \cos a\cos b = \cos(a - b)$, so the
dot product between two positions' encodings depends only on how far apart they are, a natural ingredient for learning
relative position.
:::
:::

:::exercise [medium] Multi-head self-attention
Write `multi_head(X, Wq, Wk, Wv, Wo, h, causal)` for a single sequence `X` of shape `(n, d)`: project to $Q, K, V$, split the
columns into `h` heads of width `d // h` (head $j$ uses columns $j \cdot d/h$ to $(j + 1)\,d/h - 1$), apply scaled dot-product
attention per head (scaled by the head width, causal if asked), concatenate the heads in order and multiply by `Wo`.

```python starter
import numpy as np

def multi_head(X, Wq, Wk, Wv, Wo, h, causal):
    pass
```

```python tests
import numpy as np
def one_head(Q, K, V, causal):
    S = Q @ K.T / np.sqrt(Q.shape[1])
    if causal: S = np.where(np.tril(np.ones(S.shape, dtype=bool)), S, -np.inf)
    E = np.exp(S - S.max(1, keepdims=True)); return (E / E.sum(1, keepdims=True)) @ V
rng = np.random.default_rng(5)
n, d, h = 7, 12, 3
X = rng.normal(size=(n, d)); Wq, Wk, Wv, Wo = (rng.normal(size=(d, d)) / np.sqrt(d) for _ in range(4))
for causal in [False, True]:
    Q, K, V = X @ Wq, X @ Wk, X @ Wv; w = d // h
    ref = np.concatenate([one_head(Q[:, j*w:(j+1)*w], K[:, j*w:(j+1)*w], V[:, j*w:(j+1)*w], causal) for j in range(h)], axis=1) @ Wo
    assert np.allclose(multi_head(X, Wq, Wk, Wv, Wo, h, causal), ref), f"causal={causal}"
assert np.allclose(multi_head(X, Wq, Wk, Wv, Wo, 1, False), one_head(X @ Wq, X @ Wk, X @ Wv, False) @ Wo), "h = 1 is ordinary attention"
```

:::hint
Reshape `X @ Wq` from `(n, d)` to `(n, h, d // h)` and transpose to `(h, n, d // h)`; then batched matrix products with `@`
work over the head axis. Undo the transpose and reshape before multiplying by `Wo`.
:::

:::solution
```python
import numpy as np

def multi_head(X, Wq, Wk, Wv, Wo, h, causal):
    n, d = X.shape
    w = d // h
    split = lambda M: M.reshape(n, h, w).transpose(1, 0, 2)
    Q, K, V = split(X @ Wq), split(X @ Wk), split(X @ Wv)
    S = Q @ K.transpose(0, 2, 1) / np.sqrt(w)
    if causal:
        S = np.where(np.tril(np.ones((n, n), dtype=bool)), S, -np.inf)
    E = np.exp(S - S.max(axis=-1, keepdims=True))
    A = E / E.sum(axis=-1, keepdims=True)
    return (A @ V).transpose(1, 0, 2).reshape(n, d) @ Wo
```
`reshape(n, h, w)` groups consecutive columns into heads, which is exactly the column ranges the specification gives, and the
transpose puts heads first so that one batched product computes every head's $n \times n$ scores. The mask broadcasts over
the head axis. No loop over heads is needed, which is how real implementations work.
:::
:::

:::exercise [hard] The backward pass of attention
Write `attention_backward(dO, Q, K, V)` returning `(dQ, dK, dV)` for unmasked scaled dot-product attention
$O = \operatorname{softmax}(QK^\top/\sqrt d)V$, using the formulas at the end of the lesson. The tests compare with finite
differences.

```python starter
import numpy as np

def attention_backward(dO, Q, K, V):
    pass
```

```python tests
import numpy as np
def fwd(Q, K, V):
    S = Q @ K.T / np.sqrt(Q.shape[1]); E = np.exp(S - S.max(1, keepdims=True))
    return (E / E.sum(1, keepdims=True)) @ V
rng = np.random.default_rng(6)
Q, K, V = rng.normal(size=(4, 3)), rng.normal(size=(5, 3)), rng.normal(size=(5, 2))
C = rng.normal(size=(4, 2))
dQ, dK, dV = attention_backward(C, Q, K, V)
for A, G in [(Q, dQ), (K, dK), (V, dV)]:
    assert G.shape == A.shape
    for idx in np.ndindex(A.shape):
        old = A[idx]; A[idx] = old + 1e-6; up = np.sum(C * fwd(Q, K, V))
        A[idx] = old - 1e-6; dn = np.sum(C * fwd(Q, K, V)); A[idx] = old
        assert abs((up - dn) / 2e-6 - G[idx]) < 1e-6, f"entry {idx}: numeric {(up - dn) / 2e-6}"
```

:::hint
Recompute `A`. Then `dV = A.T @ dO`, `dA = dO @ V.T`, `dS = A * (dA - (dA * A).sum(axis=1, keepdims=True))`,
`dQ = dS @ K / sqrt(d)`, `dK = dS.T @ Q / sqrt(d)`. Why the softmax formula? For one row, $\partial a_k/\partial s_j = a_k([k = j] - a_j)$,
so $\bar s_j = \sum_k\bar a_ka_k([k = j] - a_j) = a_j(\bar a_j - \sum_k\bar a_ka_k)$.
:::

:::solution
```python
import numpy as np

def attention_backward(dO, Q, K, V):
    d = Q.shape[1]
    S = Q @ K.T / np.sqrt(d)
    E = np.exp(S - S.max(axis=1, keepdims=True))
    A = E / E.sum(axis=1, keepdims=True)
    dV = A.T @ dO
    dA = dO @ V.T
    dS = A * (dA - (dA * A).sum(axis=1, keepdims=True))
    dQ = dS @ K / np.sqrt(d)
    dK = dS.T @ Q / np.sqrt(d)
    return dQ, dK, dV
```
$O = AV$ is a matrix product, so lesson 2 gives $\bar V$ and $\bar A$. The softmax backward subtracts, in each row, the
attention-weighted average of $\bar A$: raising one weight must lower the others, because they sum to 1. Finally
$S = QK^\top/\sqrt d$ is another matrix product. Notice that $\bar S$ has the same $n \times n$ shape as the attention matrix, so
the backward pass is quadratic in length too; memory-efficient implementations such as FlashAttention recompute $A$ block by
block instead of storing it.
:::
:::

:::exercise [hard] Generating with a KV cache
When a causal model generates one token at a time, recomputing attention over the whole prefix at every step wastes work:
the keys and values of earlier positions never change. Write a class `KVCache` with `__init__(self, Wq, Wk, Wv)` and
`step(self, x)`, which takes one new token's vector `x` (shape `(d,)`), appends its key and value to the cache, and returns
the attention output for that token over all cached positions (single head, scaled by $\sqrt d$). Feeding a sequence through
`step` one token at a time must give exactly the rows of full causal self-attention.

```python starter
import numpy as np

class KVCache:
    def __init__(self, Wq, Wk, Wv):
        pass

    def step(self, x):
        pass
```

```python tests
import numpy as np
rng = np.random.default_rng(9)
n, d = 10, 6
X = rng.normal(size=(n, d)); Wq, Wk, Wv = (rng.normal(size=(d, d)) / np.sqrt(d) for _ in range(3))
Q, K, V = X @ Wq, X @ Wk, X @ Wv
S = np.where(np.tril(np.ones((n, n), dtype=bool)), Q @ K.T / np.sqrt(d), -np.inf)
E = np.exp(S - S.max(1, keepdims=True)); full = (E / E.sum(1, keepdims=True)) @ V
cache = KVCache(Wq, Wk, Wv)
outs = np.array([cache.step(X[t]) for t in range(n)])
assert outs.shape == (n, d)
assert np.allclose(outs, full), "incremental decoding must equal full causal attention"
assert np.allclose(KVCache(Wq, Wk, Wv).step(X[0]), X[0] @ Wv), "the first token attends only to itself"
```

:::hint
Keep two Python lists (or growing arrays) of keys and values. In `step`, compute `q, k, v` from `x`, append `k` and `v`, stack
the lists into matrices `K` and `V`, then `softmax(K @ q / sqrt(d)) @ V`. No mask is needed: the cache only ever contains the
past and the present.
:::

:::solution
```python
import numpy as np

class KVCache:
    def __init__(self, Wq, Wk, Wv):
        self.Wq, self.Wk, self.Wv = Wq, Wk, Wv
        self.keys, self.values = [], []

    def step(self, x):
        q, k, v = x @ self.Wq, x @ self.Wk, x @ self.Wv
        self.keys.append(k)
        self.values.append(v)
        K, V = np.array(self.keys), np.array(self.values)
        s = K @ q / np.sqrt(len(q))
        a = np.exp(s - s.max())
        a /= a.sum()
        return a @ V
```
Each step now costs $O(td)$ for the attention at position $t$ instead of recomputing all $t$ keys and values ($O(td^2)$ for
the projections). The causal mask is unnecessary because future tokens do not exist yet when a step runs. The cache is also the
transformer's memory cost: unlike an RNN's fixed-size state, it grows by one key and one value per token, per head, per layer,
which is what limits the context length of deployed language models.
:::
:::

:::summary
- **Attention** is a soft, differentiable dictionary lookup: score keys against a query, softmax the scores, average the values.
- **Scaled dot-product attention** is $\operatorname{softmax}(QK^\top/\sqrt d)V$; the $\sqrt d$ keeps score variance near 1 so the
  softmax does not saturate.
- **Self-attention** derives $Q, K, V$ from the same sequence; any two positions are one step apart and all positions run in
  parallel, at $O(n^2)$ cost. It is order-blind, so **positional encodings** add order.
- **Causal masks** (set future scores to $-\infty$ before the softmax) let one pass train every next-token prediction honestly;
  **multi-head** attention runs several narrower attentions in parallel.
- A **transformer block** is pre-norm attention and a per-position MLP, each with a residual connection; encoder-only,
  decoder-only and encoder-decoder models stack such blocks.
- Attention is trained by ordinary backprop; the softmax backward is $a_j(\bar a_j - \sum_k\bar a_ka_k)$. A one-matrix model learns
  to retrieve by discovering a sharp dot-product comparison.
:::
