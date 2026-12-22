---
title: "Efficient training and inference"
minutes: 110
objectives:
  - "Account for the memory of training (weights, gradients, optimiser states, activations) and reduce it with mixed precision, sharding and recomputation"
  - "Explain data, tensor and pipeline parallelism, and verify a tensor-parallel MLP"
  - "Derive the online softmax and implement tiled attention that never stores the full attention matrix"
  - "Estimate KV-cache size and decoding speed, and reduce them with grouped-query attention and quantisation"
  - "Implement the acceptance rule of speculative decoding and prove that it samples from the target model exactly"
---

A 70-billion-parameter model stored in 16-bit numbers occupies 140 GB, more than the memory of any single accelerator. Training it
needs about eight times that, before counting a single activation. Serving it is no easier: to produce each token the chip must
read all 140 GB from memory, so even a device with several terabytes per second of memory bandwidth manages only a few dozen tokens
per second for one user. Every large model in use today exists because of a stack of engineering ideas that cut memory,
spread work across thousands of devices and squeeze more tokens out of every byte moved. None of them changes what the model
computes; all of them change whether it can be computed at all. This lesson goes through the most important ones, with NumPy
models of each so you can check that they really compute the same thing.

## Where the memory goes

Training with Adam in **mixed precision** keeps, for each parameter:

| What | Format | Bytes per parameter |
|---|---|---|
| weights used in forward and backward passes | bf16 | 2 |
| gradients | bf16 | 2 |
| master copy of the weights | fp32 | 4 |
| Adam's first and second moments | fp32 | 4 + 4 |
| **total** | | **16** |

So a 7-billion-parameter model needs 112 GB for its **model states** alone. On top come the **activations** saved for the backward
pass, which grow with batch size, sequence length and depth: for one transformer layer in 16-bit precision, about
$BTd\,(34 + 5hT/d)$ bytes (Korthikanti and colleagues, 2022), where the $5hT/d$ term is the attention matrices. For a 7B-sized layer
with $B = 1$, $T = 4096$, $d = 4096$ and 32 heads that is 0.6 GB per sequence for the linear-in-$T$ part and 2.7 GB for the
attention matrices, per layer, times 32 layers.

Three ideas tame this.

**Mixed precision.** The 16-bit **bfloat16** format keeps float32's 8 exponent bits (so the same range, up to about $3 \times 10^{38}$)
but only 7 mantissa bits (about 3 significant decimal digits). The older **float16** has 5 exponent bits and 10 mantissa bits: more
precise, but it overflows above 65,504 and underflows below about $6 \times 10^{-8}$, so float16 training needs **loss scaling** to keep
small gradients from vanishing. Matrix products run in 16 bits (on hardware with several times the throughput of float32) and
accumulate in float32. The master weights stay in float32 because tiny updates vanish when added to a 16-bit weight, as the code
shows.

**Activation recomputation** (checkpointing). Save only each block's input during the forward pass; during the backward pass, rerun
the block's forward to regenerate what it needs. This costs one extra forward pass (about a third more compute) and cuts activation
memory to a small fraction.

**Sharding the states** across devices, the subject of the next section.

```python run
import numpy as np

def to_bf16(x):
    """Round float32 values to the nearest bfloat16 (round half to even) and return them as float32."""
    b = np.asarray(x, dtype=np.float32).view(np.uint32).astype(np.uint64)
    b = (b + 0x7FFF + ((b >> 16) & 1)) & 0xFFFF0000
    return b.astype(np.uint32).view(np.float32)

vals = np.array([1 / 3, 1000.1, 70000.0, 1e-8, 3e38], dtype=np.float32)
print("float32 :", vals)
print("bfloat16:", to_bf16(vals))
with np.errstate(over="ignore"):
    print("float16 :", vals.astype(np.float16))

w16, w32 = to_bf16(np.float32(1.0)), np.float32(1.0)
for _ in range(1000):                          # 1000 updates of +0.0001
    w16 = to_bf16(w16 + np.float32(1e-4))
    w32 = w32 + np.float32(1e-4)
print(f"after 1000 updates of 1e-4: bf16 weight {w16}, fp32 master weight {w32:.4f}")
print("bf16 spacing just above 1.0:", to_bf16(np.float32(1.0 + 2 ** -7)) - 1.0)
```

The float16 row shows the range problem (70,000 overflows to infinity and $10^{-8}$ flushes to zero); the bfloat16 row keeps every
magnitude but only three digits. And the update experiment shows why master weights exist: the gap between 1 and the next bfloat16
number is $2^{-7} \approx 0.0078$, so adding $10^{-4}$ rounds straight back to 1, a thousand times over.

## Spreading the work: parallelism

**Data parallelism** gives each of $n$ devices a full copy of the model and a different slice of the batch. After the backward pass
the devices average their gradients with an **all-reduce**; the efficient **ring all-reduce** sends about $2\frac{n-1}{n}$ times the
gradient size per device, independent of $n$. Every device then applies the same update. Data parallelism scales throughput but not
model size: each device still holds all 16 bytes per parameter.

**ZeRO** (Rajbhandari and colleagues, 2020), and its PyTorch implementation **FSDP**, removes that redundancy. Stage 1 shards the
optimiser states across the $n$ data-parallel devices, stage 2 also the gradients, stage 3 also the weights, which are gathered
layer by layer just before use and freed afterwards. With stage 3 the model states cost $16N/n$ bytes per device, at the price of
more communication.

**Tensor parallelism** (Megatron, Shoeybi and colleagues, 2019) splits individual matrix products. In the MLP, split $W_1$ by
columns and $W_2$ by rows across $n$ devices: device $i$ computes $\operatorname{GELU}(XW_1^{(i)})W_2^{(i)}$ from its own slices, which is
possible because the GELU acts elementwise, and one all-reduce sums the $n$ partial outputs. Attention splits the same way, by heads.
Two all-reduces per block in the forward pass is a lot of traffic, so tensor parallelism is used within a server, over the fastest
links.

**Pipeline parallelism** places consecutive layers on different devices and streams **micro-batches** through them like an
assembly line. With $p$ stages and $m$ micro-batches, the start-up and drain leave devices idle for a **bubble** fraction of about
$(p - 1)/(m + p - 1)$, so many micro-batches are needed.

Large runs combine all three (**3D parallelism**): tensor parallelism inside a server, pipeline stages across servers, and data
parallelism (with sharding) across replicas of the whole pipeline. Very long contexts add **sequence (context) parallelism**, which
splits the sequence itself.

```python run
import numpy as np

def gelu(x):
    return 0.5 * x * (1 + np.tanh(np.sqrt(2 / np.pi) * (x + 0.044715 * x ** 3)))

rng = np.random.default_rng(0)
T, d, n_dev = 8, 16, 4
X = rng.normal(size=(T, d))
W1, W2 = rng.normal(size=(d, 4 * d)) / 4, rng.normal(size=(4 * d, d)) / 8

full = gelu(X @ W1) @ W2                                       # one device

cols = np.split(np.arange(4 * d), n_dev)                       # device i owns hidden units cols[i]
partials = [gelu(X @ W1[:, c]) @ W2[c, :] for c in cols]       # no communication needed until here
tp = sum(partials)                                             # the all-reduce
print("tensor-parallel output equals the single-device output:", np.allclose(tp, full))
print("weights per device:", W1[:, cols[0]].size + W2[cols[0], :].size, "of", W1.size + W2.size)

for p, m in [(4, 4), (4, 16), (8, 64)]:
    print(f"pipeline with {p} stages and {m} micro-batches: bubble {(p - 1) / (m + p - 1):.1%}")
```

## Attention without the quadratic memory

Standard attention materialises the $T \times T$ score matrix for every head. At $T = 32{,}000$ that is a billion entries per head per
layer, far too many to keep in fast on-chip memory, so the matrix is written to and read back from the slower main memory several
times (scores, softmax, product with $V$). On modern accelerators that memory traffic, not the arithmetic, dominates the time.
**FlashAttention** (Dao and colleagues, 2022) never stores the matrix. It processes keys and values in blocks small enough for
on-chip memory and combines the blocks with the **online softmax**.

The difficulty is that a softmax needs the maximum and the sum over *all* scores before any weight is known. The trick is to keep,
for each query, three running quantities after seeing blocks $1, \dots, j$: the running maximum $m$, the running normaliser
$\ell = \sum e^{s_i - m}$ and the unnormalised output $\mathbf{a} = \sum e^{s_i - m}\mathbf{v}_i$. When a new block arrives with scores
$s^{\text{new}}$ and values $V^{\text{new}}$:
$$
m' = \max\big(m, \max s^{\text{new}}\big),\quad
\ell' = e^{m - m'}\,\ell + \sum e^{s^{\text{new}} - m'},\quad
\mathbf{a}' = e^{m - m'}\,\mathbf{a} + \sum e^{s^{\text{new}} - m'}\,\mathbf{v}^{\text{new}} .
$$
The factor $e^{m - m'}$ rescales the old sums whenever the maximum grows, so after the last block $\mathbf{a}/\ell$ is exactly the
softmax-weighted average, as if all scores had been seen at once. Memory is $O(T)$ instead of $O(T^2)$, the arithmetic is the
same (slightly more, in fact), and the run time falls several-fold because main memory is touched only once. The backward pass
recomputes the blocks rather than storing them: recomputation again trades cheap arithmetic for expensive memory.

:::example Tiled attention with the online softmax
**Problem.** Implement causal attention that processes keys and values in blocks of 16 with the online softmax, and check it
against ordinary attention for 100 positions.

**Plan.** Loop over key blocks; for each, compute the scores of all queries against the block, mask future positions, and update
$m$, $\ell$ and the accumulator. A whole block that a query cannot see contributes nothing (its masked scores are $-\infty$).

**Solution.**

```python run
import numpy as np

def attention(Q, K, V):
    T, d = Q.shape
    S = Q @ K.T / np.sqrt(d)
    S = np.where(np.tril(np.ones((T, T), bool)), S, -np.inf)
    A = np.exp(S - S.max(1, keepdims=True)); A /= A.sum(1, keepdims=True)
    return A @ V

def tiled_attention(Q, K, V, block=16):
    T, d = Q.shape
    m = np.full(T, -np.inf); l = np.zeros(T); acc = np.zeros((T, V.shape[1]))
    for start in range(0, T, block):
        idx = np.arange(start, min(start + block, T))
        s = Q @ K[idx].T / np.sqrt(d)                              # (T, block): one tile of scores
        s = np.where(idx[None, :] <= np.arange(T)[:, None], s, -np.inf)
        m_new = np.maximum(m, s.max(1))
        safe = np.where(np.isfinite(m_new), m_new, 0.0)            # rows that have seen nothing yet
        scale = np.exp(np.where(np.isfinite(m), m - safe, -np.inf))
        p = np.exp(s - safe[:, None])
        l = scale * l + p.sum(1)
        acc = scale[:, None] * acc + p @ V[idx]
        m = m_new
    return acc / l[:, None]

rng = np.random.default_rng(0)
T, d = 100, 32
Q, K, V = (rng.normal(size=(T, d)) for _ in range(3))
print("tiled equals standard:", np.allclose(tiled_attention(Q, K, V), attention(Q, K, V)))
print("largest score matrix held at once:", (T, 16), "instead of", (T, T))
```

1. Each tile holds $T \times 16$ scores, never $T \times T$.
2. The running maximum may increase from tile to tile; the `scale` factor corrects the earlier sums.
3. Queries whose first tile is entirely in the future have $m = -\infty$; the `safe` and `scale` lines keep them from producing
   $0/0$ until they see their first real key.

**Check.** The outputs agree to floating-point precision. A real FlashAttention kernel also tiles the queries, so that one tile of
queries, one of keys and one of values fit in on-chip memory together, and it skips tiles that are entirely masked.
:::

## Inference: the KV cache and memory bandwidth

Generation has two phases. **Prefill** runs the prompt through the model in one parallel pass, like training. **Decode** then
produces one token per forward pass. As the deep learning module's KV-cache exercise showed, the keys and values of earlier tokens
never change, so they are cached and each decode step computes only the new token's query, key and value. The cache holds, per
sequence,
$$
2 \times L \times h_{kv} \times d_h \times T \times (\text{bytes per number}),
$$
the 2 for keys and values. For a 7B-like model ($L = 32$, $h_{kv} = 32$ heads of $d_h = 128$, 16-bit) at $T = 4096$ that is 2.1 GB
per sequence: a batch of 32 long conversations needs more memory for the cache than for the weights.

Decoding is **memory-bandwidth bound**. Each step does about $2N$ FLOPs per sequence but must read all $2N$ bytes of 16-bit weights
(plus the cache) from memory. A device with 2 TB/s of bandwidth serving a 14 GB model therefore manages at most about 140 decode steps
per second, however much arithmetic it could do. **Batching** helps because one read of the weights serves every sequence in the
batch; serving systems use **continuous batching** (adding and removing sequences between steps) and allocate the cache in pages
(**paged attention**, Kwon and colleagues, 2023) to avoid fragmentation.

The cache itself is cut by sharing keys and values between heads. **Multi-query attention** (MQA, Shazeer, 2019) gives all query heads
one shared key and value head; **grouped-query attention** (GQA, Ainslie and colleagues, 2023) is the compromise most current models
use, with, say, 8 key-value heads each shared by 4 query heads, which shrinks the cache fourfold at almost no loss in quality.

```python run
import numpy as np

def kv_bytes(L, h_kv, d_head, T, batch=1, bytes_per=2):
    return 2 * L * h_kv * d_head * T * batch * bytes_per

for name, h_kv in [("multi-head (32 kv heads)", 32), ("grouped-query (8)", 8), ("multi-query (1)", 1)]:
    gb = kv_bytes(L=32, h_kv=h_kv, d_head=128, T=4096) / 1e9
    print(f"{name:26s}: {gb:5.2f} GB per 4096-token sequence, {32 * gb:6.1f} GB for a batch of 32")

weights_gb, bandwidth = 14.0, 2.0e12
print(f"decode bound for one sequence: {bandwidth / (weights_gb * 1e9):.0f} tokens per second")

# grouped-query attention: 8 query heads share 2 key/value heads
rng = np.random.default_rng(0)
T, dh, hq, hkv = 6, 4, 8, 2
q = rng.normal(size=(hq, T, dh)); k = rng.normal(size=(hkv, T, dh)); v = rng.normal(size=(hkv, T, dh))
group = hq // hkv
k_rep, v_rep = np.repeat(k, group, axis=0), np.repeat(v, group, axis=0)    # query head j uses kv head j // group
s = q @ k_rep.transpose(0, 2, 1) / np.sqrt(dh)
a = np.exp(s - s.max(-1, keepdims=True)); a /= a.sum(-1, keepdims=True)
out = a @ v_rep
print("GQA output shape:", out.shape, "  cached numbers:", k.size + v.size, "instead of", 2 * hq * T * dh)
```

## Quantisation

**Quantisation** stores weights (and sometimes activations) in fewer bits. The simplest scheme, **absmax** int8, scales a group of
numbers so that the largest magnitude maps to 127:
$$
s = \frac{\max_i |w_i|}{127},\qquad q_i = \operatorname{round}(w_i/s) \in \{-127, \dots, 127\},\qquad \hat w_i = s\,q_i .
$$
The rounding error of each weight is at most $s/2$, so the scale (and hence the group it covers) matters: one large **outlier** in a
group makes $s$ large and crushes all the small weights onto a few levels. Hence per-tensor scales are crude, per-row (per output
channel) scales are better, and 4-bit schemes use small **groups** of 32 to 128 weights, each with its own scale. Methods such as
GPTQ (Frantar and colleagues, 2023) go further and choose roundings that minimise the error of each layer's *output* on sample data.
Large language models have notorious activation outliers in a few feature dimensions (Dettmers and colleagues, 2022), which is why
quantising activations is harder than quantising weights.

For decoding, weight-only quantisation is a direct speed-up: the step time is set by bytes read, so 4-bit weights move a quarter of
the bytes of 16-bit ones. Training can also be made cheaper this way: **QLoRA** (lesson 6) fine-tunes adapters on top of a 4-bit frozen model.

```python run
import numpy as np

def quantise(W, bits, group=None, axis_rows=False):
    qmax = 2 ** (bits - 1) - 1
    if group:                                            # scales per group of `group` consecutive weights in a row
        G = W.reshape(W.shape[0], -1, group)
        s = np.abs(G).max(-1, keepdims=True) / qmax
        return (np.round(G / s) * s).reshape(W.shape)
    s = np.abs(W).max(1, keepdims=True) / qmax if axis_rows else np.abs(W).max() / qmax
    return np.round(W / s) * s

rng = np.random.default_rng(0)
W = rng.normal(0, 0.02, size=(256, 256))
W[:, 7] *= 50                                            # one outlier input feature, as in real models
X = rng.normal(size=(64, 256))
ref = X @ W.T
for name, Wq, bits in [("int8, one scale", quantise(W, 8), 8), ("int8, per row", quantise(W, 8, axis_rows=True), 8),
                       ("int4, per row", quantise(W, 4, axis_rows=True), 4), ("int4, groups of 32", quantise(W, 4, group=32), 4)]:
    err = np.linalg.norm(X @ Wq.T - ref) / np.linalg.norm(ref)
    print(f"{name:18s}: {bits} bits per weight, relative output error {err:.4f}")
```

Here the outlier is an input feature, so it appears in every row: per-row scales help only partly, because every row's scale is
still set by its outlier weight. Groups of 32 confine the large scale to the one group in each row that contains feature 7, and the
other seven groups keep fine resolution. That is why 4-bit schemes are group-wise, and why outlier features get special treatment
in methods for quantising activations.

## Speculative decoding

Decoding one token at a time leaves a large model memory-bound and its arithmetic units mostly idle. **Speculative decoding**
(Leviathan and colleagues, 2023; Chen and colleagues, 2023) uses that idle capacity. A small, fast **draft** model $q$ proposes $k$
tokens; the large **target** model $p$ scores all $k$ positions in one forward pass (about as fast as a single step, because the pass is
memory-bound anyway); then the proposals are accepted or rejected left to right by a rule that makes the output distribution
*exactly* $p$:

1. A proposed token $x \sim q$ is accepted with probability $\min\big(1, p(x)/q(x)\big)$.
2. On the first rejection, a replacement is sampled from the **residual** distribution
   $r(x) = \max\big(0, p(x) - q(x)\big)\big/\sum_y\max\big(0, p(y) - q(y)\big)$, and the remaining proposals are discarded.
3. If all $k$ are accepted, the target's distribution at the next position is sampled for free.

Why is this exact? The probability of emitting $x$ is the probability of proposing and accepting it, plus the probability of
rejecting whatever was proposed and then drawing $x$ from the residual:
$$
q(x)\min\Big(1, \frac{p(x)}{q(x)}\Big) + \Big(1 - \sum_y\min\big(p(y), q(y)\big)\Big)\,r(x)
= \min\big(p(x), q(x)\big) + \max\big(0, p(x) - q(x)\big) = p(x),
$$
because the total rejection probability $1 - \sum_y\min(p, q)$ equals $\sum_y\max(0, p - q)$, the residual's normaliser. The **acceptance
rate** $\beta = \sum_y\min(p(y), q(y))$ measures how well the draft imitates the target; with $k$ drafts per target pass, the expected
number of tokens produced per pass is $(1 - \beta^{k+1})/(1 - \beta)$ (treating acceptances as independent). Speed-ups of two to three
times are common, with output identical in distribution to the target model's.

:::example Checking the acceptance rule
**Problem.** For a target $p$ and a draft $q$ over five tokens, compute the acceptance rate, verify the exactness identity, simulate
100,000 speculative steps, and compute the expected tokens per target pass for $k = 4$.

**Plan.** Implement the rule directly; compare the empirical frequencies of emitted tokens with $p$.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
p = np.array([0.40, 0.25, 0.20, 0.10, 0.05])           # target model
q = np.array([0.30, 0.35, 0.10, 0.15, 0.10])           # draft model

accept = np.minimum(1, p / q)
beta = np.minimum(p, q).sum()
resid = np.maximum(0, p - q); resid /= resid.sum()
emitted = q * accept + (1 - beta) * resid
print("acceptance rate beta =", beta)
print("probability of emitting each token:", emitted, " equals p:", np.allclose(emitted, p))

n = 100_000
x = np.searchsorted(np.cumsum(q), rng.random(n))        # draft proposals
ok = rng.random(n) < accept[x]
x[~ok] = np.searchsorted(np.cumsum(resid), rng.random((~ok).sum()))
print("empirical frequencies:", (np.bincount(x, minlength=5) / n).round(3))
for k in [1, 2, 4, 8]:
    print(f"k = {k}: expected tokens per target pass {(1 - beta ** (k + 1)) / (1 - beta):.2f}")
```

1. The draft agrees with the target on 80% of the probability mass, so $\beta = 0.8$.
2. The analytic emission probabilities equal $p$ exactly, and the simulated frequencies match $p$ to sampling error.
3. With $k = 4$ drafts, each expensive target pass yields about 3.4 tokens on average.

**Check.** Making the draft worse lowers $\beta$ and the speed-up, but never changes the output distribution: correctness does not
depend on the draft's quality, only efficiency does.
:::

:::warning Common mistakes
1. **Budgeting only for the weights.** Adam training needs about 16 bytes per parameter before activations; inference needs the
   KV cache too, which can exceed the weights for long contexts and large batches.
2. **Training in float16 without loss scaling**, or **without float32 master weights.** Small gradients underflow and small updates
   vanish; bfloat16 avoids the first problem but not the second.
3. **Applying the online-softmax update without rescaling.** When the running maximum grows, the old sum and accumulator must be
   multiplied by $e^{m - m'}$; forgetting it gives wrong results only on some inputs, which makes it hard to spot.
4. **Assuming more FLOP/s means faster decoding.** Single-sequence decoding is bound by memory bandwidth; batching, quantised weights
   and speculative decoding help, raw compute does not.
5. **Quantising with one scale per tensor.** A single outlier ruins the resolution of every other weight; use per-channel or
   group-wise scales.
6. **Speculative decoding with a greedy acceptance shortcut.** Accepting a draft token whenever it is the target's most likely token
   changes the distribution unless you are decoding greedily anyway; use the $\min(1, p/q)$ rule and the residual.
7. **Ignoring the pipeline bubble.** Pipeline parallelism with few micro-batches leaves most devices idle.
:::

:::quiz Quick check
- q: "Training a 13-billion-parameter model with Adam in mixed precision needs about how much memory for model states (weights, gradients, master weights and optimiser moments), before activations?"
  options: ["About 208 GB", "About 26 GB", "About 52 GB", "About 104 GB"]
  answer: A
  solution: |
    1. Mixed-precision Adam uses 2 + 2 + 4 + 4 + 4 = 16 bytes per parameter.
    2. $16 \times 13 \times 10^9 = 208 \times 10^9$ bytes: **A**.
    3. B counts only 16-bit weights; C counts weights and gradients; D omits the Adam moments or the master copy.
- q: "In the online softmax, the running maximum rises from $m = 2$ to $m' = 5$. By what factor must the running normaliser be multiplied before the new block's terms are added?"
  options: ["$e^{-3}$", "$e^{3}$", "$5/2$", "It is left unchanged"]
  answer: A
  solution: |
    1. The old terms were $e^{s_i - 2}$; they must become $e^{s_i - 5} = e^{s_i - 2}\,e^{-3}$.
    2. So multiply by $e^{m - m'} = e^{-3}$: **A**.
    3. B scales the wrong way; C is not how exponentials rescale; D is the classic bug.
- q: "A draft model's distribution is $q = (0.5, 0.5)$ and the target's is $p = (0.9, 0.1)$. What is the acceptance rate of speculative sampling?"
  options: ["0.6", "0.5", "0.9", "0.1"]
  answer: A
  solution: |
    1. $\beta = \sum_x\min(p(x), q(x)) = \min(0.9, 0.5) + \min(0.1, 0.5) = 0.5 + 0.1 = 0.6$: **A**.
    2. B is $q$ of one token; C is $p$ of one token; D is the second minimum alone.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["A tensor-parallel MLP can split W1 by columns and W2 by rows and sum the partial outputs", "Grouped-query attention reduces the size of the KV cache", "FlashAttention reduces the number of floating-point operations of attention to linear in T", "Weight-only 4-bit quantisation speeds up memory-bound decoding"]
  answer: [A, B, D]
  solution: |
    1. A is true because the GELU acts elementwise on each hidden unit, so the hidden units can be divided among devices.
    2. B is true: several query heads share each key-value head.
    3. C is false: FlashAttention does the same quadratic arithmetic; it saves memory and memory traffic, not FLOPs.
    4. D is true: decoding time is dominated by reading the weights, and 4-bit weights are a quarter the size of 16-bit ones.
:::

## Exercises

:::exercise [easy] A memory budget
Write `train_state_bytes(N, shards=1)` returning the bytes of model states for mixed-precision Adam (16 bytes per parameter) when the
states are fully sharded (ZeRO stage 3) across `shards` devices, and `fits(N, shards, device_bytes, activation_bytes)` returning
whether the per-device states plus `activation_bytes` fit in `device_bytes`.

```python starter
def train_state_bytes(N, shards=1):
    pass

def fits(N, shards, device_bytes, activation_bytes):
    pass
```

```python tests
assert train_state_bytes(7e9) == 112e9
assert train_state_bytes(70e9, 64) == 70e9 * 16 / 64
assert not fits(7e9, 1, 80e9, 10e9), "a 7B model does not fit on one 80 GB device"
assert fits(7e9, 8, 80e9, 10e9), "sharded over 8 devices it does"
assert not fits(70e9, 8, 80e9, 0), "70B needs more than 8 devices"
```

:::solution
```python
def train_state_bytes(N, shards=1):
    return 16 * N / shards

def fits(N, shards, device_bytes, activation_bytes):
    return train_state_bytes(N, shards) + activation_bytes <= device_bytes
```
Sharding divides the 16 bytes per parameter by the number of devices, which is why a 70B model needs at least $70 \times 16/80 = 14$
80 GB devices just for its states, and in practice more, for activations and communication buffers.
:::
:::

:::exercise [easy] The size of a KV cache
Write `kv_cache_bytes(L, h_kv, d_head, T, batch, bytes_per=2)`.

```python starter
def kv_cache_bytes(L, h_kv, d_head, T, batch, bytes_per=2):
    pass
```

```python tests
assert kv_cache_bytes(32, 32, 128, 4096, 1) == 2 * 32 * 32 * 128 * 4096 * 2
assert kv_cache_bytes(32, 8, 128, 4096, 1) * 4 == kv_cache_bytes(32, 32, 128, 4096, 1), "GQA with 8 heads is 4x smaller"
assert kv_cache_bytes(80, 8, 128, 8192, 16, 1) == 2 * 80 * 8 * 128 * 8192 * 16
```

:::solution
```python
def kv_cache_bytes(L, h_kv, d_head, T, batch, bytes_per=2):
    return 2 * L * h_kv * d_head * T * batch * bytes_per
```
Keys and values (the 2), for every layer, key-value head, head dimension, position and sequence. The cache grows linearly with
context length and batch size, which is why long-context serving is limited by memory, and why GQA, cache quantisation and paging
are standard.
:::
:::

:::exercise [medium] Per-row int8 quantisation
Write `quantise_rows(W)` returning `(q, s)`: an `int8` array `q` and a float array `s` of shape `(rows, 1)` with
`s = max|row| / 127` (use 1.0 for an all-zero row), and `q = round(W / s)`. Write `dequantise(q, s)` returning `q * s`.

```python starter
import numpy as np

def quantise_rows(W):
    pass

def dequantise(q, s):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
W = rng.normal(size=(5, 40))
W[0] *= 100
q, s = quantise_rows(W)
assert q.dtype == np.int8 and s.shape == (5, 1)
assert np.abs(q).max() == 127 and np.all(np.abs(q).max(1) == 127), "each row uses the full range"
Wh = dequantise(q, s)
assert np.all(np.abs(Wh - W) <= s / 2 + 1e-12), "error at most half a step"
assert np.abs(Wh - W)[1:].max() < np.abs(Wh - W)[0].max() / 10, "the outlier row does not hurt the others"
z, sz = quantise_rows(np.zeros((1, 4)))
assert np.all(z == 0) and np.all(dequantise(z, sz) == 0)
```

:::hint
`s = np.abs(W).max(axis=1, keepdims=True) / 127`, replace zeros with `np.where(s == 0, 1.0, s)`, and convert
`np.round(W / s)` with `.astype(np.int8)`.
:::

:::solution
```python
import numpy as np

def quantise_rows(W):
    s = np.abs(W).max(axis=1, keepdims=True) / 127
    s = np.where(s == 0, 1.0, s)
    q = np.round(W / s).astype(np.int8)
    return q, s

def dequantise(q, s):
    return q.astype(np.float64) * s
```
Each row's largest weight maps to $\pm 127$, so no value overflows the int8 range, and rounding moves each weight by at most half a
step $s/2$. With a separate scale per row, the hundredfold row only coarsens itself.
:::
:::

:::exercise [medium] A tensor-parallel MLP
Write `tp_mlp(X, W1, W2, n)` that computes $\operatorname{GELU}(XW_1)W_2$ (tanh GELU) as `n` "devices" would: split the hidden units into `n`
equal contiguous groups, compute each device's partial output from its slice of `W1`'s columns and `W2`'s rows, and return the
list of `n` partial outputs (their sum is the full result).

```python starter
import numpy as np

def tp_mlp(X, W1, W2, n):
    pass
```

```python tests
import numpy as np
gelu = lambda x: 0.5 * x * (1 + np.tanh(np.sqrt(2 / np.pi) * (x + 0.044715 * x ** 3)))
rng = np.random.default_rng(3)
X, W1, W2 = rng.normal(size=(5, 8)), rng.normal(size=(8, 32)), rng.normal(size=(32, 8))
parts = tp_mlp(X, W1, W2, 4)
assert len(parts) == 4 and all(p.shape == (5, 8) for p in parts)
assert np.allclose(sum(parts), gelu(X @ W1) @ W2)
assert np.allclose(parts[0], gelu(X @ W1[:, :8]) @ W2[:8]), "device 0 owns hidden units 0-7"
assert np.allclose(sum(tp_mlp(X, W1, W2, 1)), gelu(X @ W1) @ W2)
```

:::solution
```python
import numpy as np

def tp_mlp(X, W1, W2, n):
    gelu = lambda x: 0.5 * x * (1 + np.tanh(np.sqrt(2 / np.pi) * (x + 0.044715 * x ** 3)))
    groups = np.split(np.arange(W1.shape[1]), n)
    return [gelu(X @ W1[:, g]) @ W2[g, :] for g in groups]
```
$\operatorname{GELU}(XW_1)W_2 = \sum_j \operatorname{GELU}(X\mathbf{w}^{(1)}_{:,j})\,\mathbf{w}^{(2)}_{j,:}$ is a sum over hidden units, and each hidden unit
needs only its own column of $W_1$ and row of $W_2$. Splitting the units among devices therefore needs no communication until the
final sum (the all-reduce). Splitting $W_1$ by *rows* instead would force a sum before the GELU, a second all-reduce.
:::
:::

:::exercise [medium] Streaming softmax for one query
Write `streaming_attend(scores, values, block)` for one query: `scores` has shape `(T,)` and `values` shape `(T, dv)`. Process them
in consecutive blocks of `block` entries with the online-softmax update (running max, normaliser and accumulator) and return the
attention output $\sum_i\operatorname{softmax}(s)_i\mathbf{v}_i$, without ever exponentiating the whole score vector at once.

```python starter
import numpy as np

def streaming_attend(scores, values, block):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
s, v = rng.normal(size=50) * 5, rng.normal(size=(50, 3))
w = np.exp(s - s.max()); w /= w.sum()
for b in [1, 7, 50, 64]:
    assert np.allclose(streaming_attend(s, v, b), w @ v), f"block {b}"
s2 = np.array([1000.0, 1001.0, -1000.0]); v2 = np.eye(3)
w2 = np.exp(s2 - s2.max()); w2 /= w2.sum()
assert np.allclose(streaming_attend(s2, v2, 1), w2 @ v2), "stable with huge scores"
```

:::hint
Start with `m = -inf`, `l = 0`, `acc = zeros(dv)`. For each block: `m_new = max(m, block_scores.max())`, `scale = exp(m - m_new)`
(which is 0 when `m` is `-inf`), `p = exp(block_scores - m_new)`, then update `l` and `acc` and set `m = m_new`.
:::

:::solution
```python
import numpy as np

def streaming_attend(scores, values, block):
    m, l = -np.inf, 0.0
    acc = np.zeros(values.shape[1])
    for start in range(0, len(scores), block):
        s = scores[start:start + block]
        m_new = max(m, s.max())
        scale = np.exp(m - m_new)                  # exp(-inf) = 0 on the first block
        p = np.exp(s - m_new)
        l = scale * l + p.sum()
        acc = scale * acc + p @ values[start:start + block]
        m = m_new
    return acc / l
```
All exponents are taken relative to the running maximum, so nothing overflows even with scores of 1000, and the rescaling keeps
earlier blocks consistent with later ones. This one-query loop is the inner loop of FlashAttention; the real kernel runs it for a
tile of queries at once.
:::
:::

:::exercise [hard] Tiled causal attention
Write `flash_attention(Q, K, V, block)` for one head: causal scaled dot-product attention computed tile by tile over the keys (blocks
of `block` positions) with the online softmax, for `Q`, `K`, `V` of shape `(T, d)`. It must equal ordinary causal attention, and it
must not form a `(T, T)` array.

```python starter
import numpy as np

def flash_attention(Q, K, V, block):
    pass
```

```python tests
import numpy as np
def reference(Q, K, V):
    T, d = Q.shape
    S = np.where(np.tril(np.ones((T, T), bool)), Q @ K.T / np.sqrt(d), -np.inf)
    A = np.exp(S - S.max(1, keepdims=True)); A /= A.sum(1, keepdims=True)
    return A @ V
rng = np.random.default_rng(5)
for T, blk in [(10, 3), (33, 8), (16, 16), (5, 1)]:
    Q, K, V = (rng.normal(size=(T, 4)) for _ in range(3))
    assert np.allclose(flash_attention(Q, K, V, blk), reference(Q, K, V)), (T, blk)
Q, K, V = (rng.normal(size=(12, 4)) * 30 for _ in range(3))
assert np.allclose(flash_attention(Q, K, V, 5), reference(Q, K, V)), "large scores"
```

:::hint
Keep arrays `m` (initialised to `-inf`), `l` and `acc` with one row per query. In each tile, mask scores where the key index exceeds
the query index. Rows that have seen no allowed key yet keep `m = -inf`; compute the rescaling factor only where `m` is finite (use
`np.where`), and use a finite stand-in for `m_new` in the exponent so that you never compute `-inf - (-inf)`.
:::

:::solution
```python
import numpy as np

def flash_attention(Q, K, V, block):
    T, d = Q.shape
    m = np.full(T, -np.inf)
    l = np.zeros(T)
    acc = np.zeros((T, V.shape[1]))
    rows = np.arange(T)[:, None]
    for start in range(0, T, block):
        idx = np.arange(start, min(start + block, T))
        s = Q @ K[idx].T / np.sqrt(d)
        s = np.where(idx[None, :] <= rows, s, -np.inf)
        m_new = np.maximum(m, s.max(axis=1))
        safe = np.where(np.isfinite(m_new), m_new, 0.0)
        scale = np.where(np.isfinite(m), np.exp(m - safe), 0.0)
        p = np.exp(s - safe[:, None])                 # exp(-inf) = 0 for masked entries
        l = scale * l + p.sum(axis=1)
        acc = scale[:, None] * acc + p @ V[idx]
        m = m_new
    return acc / l[:, None]
```
Every query sees at least its own key, so by the end every `l` is positive. Queries whose current tile lies entirely in their future
get `m_new = -inf`; the `safe` stand-in and the `np.where` on `scale` keep their state at zero rather than producing `nan`. The
largest temporary is `(T, block)`. A production kernel would also skip the fully masked tiles, saving almost half the work.
:::
:::

:::exercise [hard] Speculative sampling
Write `accept_rate(p, q)` returning $\beta = \sum\min(p, q)$, `residual(p, q)` returning the normalised $\max(0, p - q)$, and
`speculative_sample(p, q, rng)` that draws a token from `q`, accepts it with probability $\min(1, p/q)$, and otherwise draws from
the residual; it returns the emitted token. (Assume `q > 0` wherever `p > 0`, and `p != q`.)

```python starter
import numpy as np

def accept_rate(p, q):
    pass

def residual(p, q):
    pass

def speculative_sample(p, q, rng):
    pass
```

```python tests
import numpy as np
p = np.array([0.5, 0.3, 0.15, 0.05]); q = np.array([0.25, 0.25, 0.25, 0.25])
assert np.isclose(accept_rate(p, q), 0.25 + 0.25 + 0.15 + 0.05)
r = residual(p, q)
assert np.allclose(r, [0.25 / 0.3, 0.05 / 0.3, 0, 0])
emit = q * np.minimum(1, p / q) + (1 - accept_rate(p, q)) * r
assert np.allclose(emit, p), "the scheme emits exactly p"
rng = np.random.default_rng(0)
draws = np.array([speculative_sample(p, q, rng) for _ in range(20000)])
freq = np.bincount(draws, minlength=4) / len(draws)
assert np.abs(freq - p).max() < 0.015, f"empirical {freq} should match {p}"
```

:::hint
`rng.choice(len(q), p=q)` draws from the draft; accept if `rng.random() < min(1, p[x] / q[x])`; otherwise return
`rng.choice(len(p), p=residual(p, q))`.
:::

:::solution
```python
import numpy as np

def accept_rate(p, q):
    return float(np.minimum(p, q).sum())

def residual(p, q):
    r = np.maximum(0.0, p - q)
    return r / r.sum()

def speculative_sample(p, q, rng):
    x = rng.choice(len(q), p=q)
    if rng.random() < min(1.0, p[x] / q[x]):
        return x
    return rng.choice(len(p), p=residual(p, q))
```
Tokens the draft over-proposes ($q > p$) are accepted only part of the time, and the missing probability of under-proposed tokens
($p > q$) is supplied exactly by the residual, as the identity in the lesson shows. In a real system the target computes $p$ for all
$k$ draft positions in one pass and this check runs left to right, stopping at the first rejection.
:::
:::

:::summary
- Mixed-precision Adam training costs about **16 bytes per parameter** plus activations; bfloat16 keeps float32's range, and
  float32 **master weights** keep small updates from vanishing.
- **Activation recomputation** trades a third more compute for much less memory; **ZeRO/FSDP** shard states across data-parallel
  devices; **tensor** parallelism splits matrices (exactly, as the split MLP shows); **pipeline** parallelism splits layers and
  pays a bubble.
- **FlashAttention** uses the **online softmax** (running max, rescaled sums) to compute exact attention tile by tile, with $O(T)$
  memory and far less memory traffic.
- Decoding is **memory-bandwidth bound**; the **KV cache** ($2Lh_{kv}d_hT$ numbers per sequence) dominates long-context serving and
  is shrunk by **GQA/MQA**, batching and paging.
- **Quantisation** with per-channel or group-wise scales stores weights in 8 or 4 bits with small error, speeding up decoding.
- **Speculative decoding** drafts tokens cheaply and accepts each with probability $\min(1, p/q)$, resampling from the residual,
  which reproduces the target distribution exactly.
:::
