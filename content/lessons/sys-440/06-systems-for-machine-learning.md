---
title: "Systems for machine learning"
minutes: 120
objectives:
  - "Use the roofline model and the 6ND rule to estimate whether an ML workload is compute- or memory-bound and how long it will take"
  - "Implement ring all-reduce and compare it with a parameter server, and compute pipeline bubbles and ZeRO memory savings"
  - "Explain how LLM serving systems (Orca, vLLM) batch and manage KV-cache memory, and reproduce PagedAttention's memory result in miniature"
  - "Critique ML-systems papers by separating hardware efficiency from statistical efficiency and insisting on time-to-accuracy"
---

Training a large language model takes thousands of accelerators for weeks, and a single run can cost
as much as a building. Serving it to millions of users costs more. Whether a run finishes in three
weeks or six, and whether one server answers ten users at once or forty, is decided less by the model
than by the *systems* around it: how work is split across devices, how gradients are summed, how
memory is spent, how requests are batched. These are classic systems problems (communication,
scheduling, memory management, caching) in a new setting, and since about 2014 they have filled a
growing share of every OSDI and SOSP. This lesson reads the papers that defined the area, from the
parameter server to PagedAttention, and reproduces the key quantitative result of each in a few lines
of NumPy. It closes with the trap that catches many ML-systems papers: a system can make each step
faster and still make training slower.

## Is it compute or memory? The roofline model

Every ML-systems paper starts, explicitly or not, from two numbers. The first is the **work**. Training
a dense transformer with $N$ parameters on $D$ tokens takes about $6ND$ floating-point operations (two
for each multiply-add in the forward pass, four in the backward pass), a rule of thumb from Jared Kaplan
and colleagues' *Scaling Laws for Neural Language Models* (arXiv, 2020). Serving one token costs about
$2N$.

The second is whether the hardware can be kept busy. Samuel Williams, Andrew Waterman and David
Patterson's *Roofline: An Insightful Visual Performance Model for Multicore Architectures* (Communications
of the ACM, 2009) gives the answer as a picture. A kernel's **arithmetic intensity** $I$ is the number of
operations it does per byte it moves to or from memory. A machine with peak compute $P$ (FLOP/s) and
memory bandwidth $B$ (bytes/s) can attain at most

$$
\text{attainable} = \min(P,\; I \cdot B).
$$

Below the **ridge point** $I = P/B$ a kernel is **memory-bound**: faster arithmetic would not help. Above
it, it is **compute-bound**. Norman Jouppi and colleagues' *In-Datacenter Performance Analysis of a Tensor
Processing Unit* (ISCA 2017) used rooflines to show that several of the production inference workloads
they studied sat on the memory-bound slope, not under the compute roof, a lesson for anyone designing an
accelerator by counting multipliers.

```python run
PEAK, BW = 300e12, 2e12            # an illustrative accelerator: 300 TFLOP/s, 2 TB/s
ridge = PEAK / BW
print(f"ridge point: {ridge:.0f} FLOP/byte\n")

def attainable(intensity):
    return min(PEAK, intensity * BW)

kernels = {
    # (FLOPs, bytes moved) with 2-byte (16-bit) numbers
    "matrix multiply 4096^3":          (2 * 4096**3, 2 * 3 * 4096**2),
    "matrix multiply 256^3":           (2 * 256**3, 2 * 3 * 256**2),
    "elementwise add, 1M values":      (1e6, 2 * 3 * 1e6),
    "LLM decode, batch 1 (mat-vec)":   (2 * 4096 * 4096, 2 * 4096 * 4096),
    "LLM decode, batch 64":            (2 * 64 * 4096 * 4096, 2 * 4096 * 4096),
}
for name, (flops, bytes_) in kernels.items():
    I = flops / bytes_
    a = attainable(I)
    kind = "compute-bound" if I >= ridge else "memory-bound"
    print(f"{name:32} I = {I:8.1f}  attainable {a / 1e12:6.1f} TFLOP/s  ({100 * a / PEAK:5.1f}% of peak, {kind})")
```

Two facts drive much of what follows. Large matrix multiplications, the bulk of training, are
compute-bound, so training is about keeping arithmetic units fed across many devices. Generating text
one token at a time with a batch of one is a matrix-*vector* product with an intensity of about 1: the
accelerator spends almost all its time reading weights. The only way to use it well is to **batch** many
requests so each weight read serves many of them, and batching is limited by memory. Hold those two
facts and the designs below make sense.

:::example How long will training take?
**Problem.** You plan to train a 7-billion-parameter model on 1 trillion tokens using 1,024 accelerators
like the one above. Papers report **model FLOPs utilisation** (**MFU**, the fraction of peak spent on
the model's own arithmetic) between about 30% and 55% for large runs. Estimate the training time.

**Plan.** Total work from $6ND$; divide by delivered throughput (devices x peak x MFU).

**Solution.**

1. Work: $6 \times 7\times10^{9} \times 10^{12} = 4.2 \times 10^{22}$ FLOPs.
2. Delivered throughput at 40% MFU: $1024 \times 3\times10^{14} \times 0.4 = 1.23 \times 10^{17}$ FLOP/s.
3. Time: $4.2\times10^{22} / 1.23\times10^{17} \approx 3.4 \times 10^5$ s, about 4 days.

```python run
N, D, devices, peak = 7e9, 1e12, 1024, 300e12
for mfu in [0.3, 0.4, 0.55]:
    seconds = 6 * N * D / (devices * peak * mfu)
    print(f"MFU {mfu:.0%}: {seconds / 86400:5.1f} days")
```

**Check.** Going from 30% to 55% MFU saves more than two days of a thousand accelerators. That
difference is what the systems in this lesson compete for, and it is why MFU (rather than raw step time
or "samples per second") is the honest headline number for a training system.
:::

## Data parallelism: parameter servers and all-reduce

In **data parallelism** every worker holds a full copy of the model, processes a different slice of each
batch, and the workers combine their gradients before updating. The question is how to combine them.

Jeffrey Dean and colleagues' *Large Scale Distributed Deep Networks* (NIPS 2012), describing a system
called DistBelief, and Mu Li and colleagues' *Scaling Distributed Machine Learning with the Parameter
Server* (OSDI 2014) used a **parameter server**: the parameters are sharded across server machines;
workers **push** gradients to the servers and **pull** fresh parameters. The OSDI paper treats it as a
distributed key-value store (you will recognise consistent hashing and chain replication from dist-301)
with a choice of consistency models: workers can wait for everyone (**synchronous**), proceed without
waiting (**asynchronous**), or run ahead by at most a few steps (**bounded staleness**).

For dense models on a fast cluster, the alternative that won is **all-reduce**: the workers sum their
gradients among themselves, and every worker ends up with the total. The **ring all-reduce** of Pitch
Patarasuk and Xin Yuan's *Bandwidth Optimal All-reduce Algorithms for Clusters of Workstations* (Journal
of Parallel and Distributed Computing, 2009) arranges $n$ workers in a ring and splits each gradient into
$n$ chunks. In a **reduce-scatter** phase of $n-1$ steps, each worker sends one chunk to its neighbour,
which adds it to its own; afterwards each worker holds the complete sum of one chunk. In an **all-gather**
phase of $n-1$ more steps, the finished chunks travel round the ring. Each worker sends
$2(n-1)/n$ times the gradient size in total, which is almost independent of $n$ and is the minimum
possible. The technique was popularised in deep learning around 2017 and packaged in libraries such as
Horovod (Alexander Sergeev and Mike Del Balso, *Horovod: fast and easy distributed deep learning in
TensorFlow*, arXiv 2018) and vendors' collective-communication libraries.

```python run
import numpy as np

def ring_allreduce(arrays):
    n = len(arrays)
    chunks = [np.array_split(a.astype(float).copy(), n) for a in arrays]
    sent = 0
    for step in range(n - 1):                  # reduce-scatter
        msgs = [((i + 1) % n, (i - step) % n, chunks[i][(i - step) % n].copy()) for i in range(n)]
        for dst, c, data in msgs:
            chunks[dst][c] += data
            sent += data.size
    for step in range(n - 1):                  # all-gather
        msgs = [((i + 1) % n, (i + 1 - step) % n, chunks[i][(i + 1 - step) % n].copy()) for i in range(n)]
        for dst, c, data in msgs:
            chunks[dst][c] = data
            sent += data.size
    return [np.concatenate(ch) for ch in chunks], sent

rng = np.random.default_rng(0)
S = 1200                                       # gradient size (numbers)
print(f"{'workers':>7} {'correct':>8} {'sent per worker':>16} {'2(n-1)/n * S':>13} {'PS server traffic':>18}")
for n in [2, 4, 8, 16]:
    grads = [rng.normal(size=S) for _ in range(n)]
    out, sent = ring_allreduce(grads)
    ok = all(np.allclose(o, sum(grads)) for o in out)
    print(f"{n:>7} {str(ok):>8} {sent / n:16.0f} {2 * (n - 1) / n * S:13.0f} {2 * n * S:18}")
```

Each worker sends at most twice the gradient size however many workers there are, while a single
parameter server must receive and send $n$ gradients per step, so its link becomes the bottleneck as
$n$ grows (sharding the server across machines fixes this, at the cost of more machines). The ring has
its own weakness: $2(n-1)$ sequential steps, each with a fixed latency, which hurts for small messages
and very large $n$; tree and hierarchical algorithms trade bandwidth for fewer steps.

## When the model does not fit: pipelines, tensors and ZeRO

When a model is too large for one device's memory, it must be split.

**Pipeline parallelism** puts consecutive layers on different devices. Run naively, only one device
works at a time. Yanping Huang and colleagues' *GPipe: Efficient Training of Giant Neural Networks using
Pipeline Parallelism* (NeurIPS 2019) splits each batch into $m$ **micro-batches** that flow through $p$
stages one after another, like the UNIX pipelines of lesson 2. Devices still sit idle while the pipeline
fills and drains, the **bubble**, a fraction

$$
\text{bubble} = \frac{p - 1}{m + p - 1}
$$

of the time. The GPipe authors recommended at least $m \ge 4p$ micro-batches, where the formula
gives a bubble below 20%; more micro-batches shrink it further but make each one smaller and less
efficient. Deepak Narayanan and colleagues'
*PipeDream: Generalized Pipeline Parallelism for DNN Training* (SOSP 2019) interleaves one forward and
one backward micro-batch per stage (**1F1B** scheduling) to bound memory, and examined the staleness
introduced by overlapping weight updates.

**Tensor parallelism** splits each layer's matrices across devices, so every device works on every
layer: Mohammad Shoeybi and colleagues' *Megatron-LM: Training Multi-Billion Parameter Language Models
Using Model Parallelism* (arXiv, 2019) splits a transformer's attention heads and MLP columns so that
each layer needs only two all-reduces. It needs very fast links and is used within a server; Narayanan
and colleagues' *Efficient Large-Scale Language Model Training on GPU Clusters Using Megatron-LM* (SC
2021) combined tensor, pipeline and data parallelism (**3D parallelism**) to train at the scale of
thousands of devices.

**Memory sharding.** Data parallelism wastes memory: every worker stores the same optimiser state. With
mixed-precision training and the Adam optimiser, each parameter costs 16 bytes: 2 for the 16-bit weight,
2 for its gradient, and 12 for the 32-bit master weight and Adam's two moments. Samyam Rajbhandari, Jeff
Rasley, Olatunji Ruwase and Yuxiong He's *ZeRO: Memory Optimizations Toward Training Trillion Parameter
Models* (SC 2020) shards that state across the $N_d$ data-parallel workers in three stages: optimiser
state (**ZeRO-1**), plus gradients (**ZeRO-2**), plus the parameters themselves (**ZeRO-3**), fetching
shards just in time with collective operations. For $\Psi$ parameters:

| Stage | Bytes per device |
|---|---|
| plain data parallelism | $16\Psi$ |
| ZeRO-1 | $4\Psi + 12\Psi/N_d$ |
| ZeRO-2 | $2\Psi + 14\Psi/N_d$ |
| ZeRO-3 | $16\Psi/N_d$ |

```python run
def zero_gb(params, nd):
    return {"baseline": 16 * params / 1e9,
            "ZeRO-1": (4 * params + 12 * params / nd) / 1e9,
            "ZeRO-2": (2 * params + 14 * params / nd) / 1e9,
            "ZeRO-3": 16 * params / nd / 1e9}

for params, nd in [(7.5e9, 64), (175e9, 1024)]:
    print(f"{params / 1e9:.1f}B parameters on {nd} devices:",
          ", ".join(f"{k} {v:.1f} GB" for k, v in zero_gb(params, nd).items()))

for p, m in [(4, 4), (4, 16), (8, 32), (8, 8)]:
    print(f"pipeline with {p} stages and {m} micro-batches: bubble {(p - 1) / (m + p - 1):.1%}")
```

The first line reproduces the example in the ZeRO paper: 120 GB per device falls to 31.4, 16.6 and about
1.9 GB, so a model that fitted nowhere fits comfortably. Activations, the values saved during the forward
pass for the backward pass, are a separate cost; **activation checkpointing** (Tianqi Chen and colleagues,
*Training Deep Nets with Sublinear Memory Cost*, arXiv 2016) stores only some of them and recomputes the
rest, trading about one extra forward pass for memory that grows like the square root of the depth.

## Serving: batching and the KV cache

Serving a language model has a different shape. Generation produces one token per step for each
request; at each step the model reads all its weights. As the roofline showed, batching many requests
per step is the only way to use the hardware. Two papers reshaped how that is done.

Gyeong-In Yu and colleagues' *Orca: A Distributed Serving System for Transformer-Based Generative
Models* (OSDI 2022) noticed that classic **request-level batching**, which runs a batch until *every*
request in it finishes, wastes the slots of requests that finish early and makes new requests wait for
the whole batch. Orca schedules at **iteration level**: after every step, finished requests leave and
waiting ones join. This is now called **continuous batching**.

Larger batches need memory for the **KV cache**: for each request, the attention keys and values of every
earlier token in every layer, so that they are not recomputed at each step. Its size per token is
$2 \times \text{layers} \times \text{hidden size} \times \text{bytes per number}$: for a 13-billion-
parameter model with 40 layers and a hidden size of 5,120, about 800 KB per token, so a single 2,000-token
conversation needs 1.6 GB. Woosuk Kwon and colleagues' *Efficient Memory Management for Large Language
Model Serving with PagedAttention* (SOSP 2023), the paper behind the vLLM system, measured that existing
systems used well under half of their KV-cache memory to hold actual tokens. The cause is a memory
management problem straight out of sys-341: each request's cache was a **contiguous** buffer allocated
for the maximum possible length, because the output length is not known in advance. That is
**internal fragmentation** (space reserved but unused) plus **external fragmentation** (gaps between
buffers of different sizes).

The fix is **virtual memory for the KV cache**. PagedAttention stores the cache in fixed-size **blocks**
(for example 16 tokens), allocated on demand, with a per-request **block table** mapping logical blocks to
physical ones, exactly like a page table. Waste is at most one partly filled block per request. Blocks can
also be **shared** copy-on-write between requests with a common prefix, such as the same system prompt or
several samples from one prompt, the transparent page sharing of lesson 4 reappearing a quarter of a
century later.

:::example Reproducing the KV-cache utilisation result
**Problem.** A server has 40 GB of accelerator memory for the KV cache of a model needing 819,200 bytes
per token. Requests have prompts of 16 to 512 tokens and outputs of 16 to 1,024 tokens, uniformly
distributed, and the maximum sequence length is 2,048. Compare how many requests fit at once, and what
fraction of reserved memory holds real tokens, with contiguous maximum-length allocation and with
16-token blocks.

**Plan.** Contiguous allocation reserves 2,048 tokens per request. Paged allocation reserves the
request's tokens rounded up to a whole block. Sample many requests and compare at their final length
(the worst moment for paging).

**Solution.**

```python run
import math, random

rng = random.Random(0)
KV_BYTES = 2 * 40 * 5120 * 2                  # layers 40, hidden 5120, 16-bit numbers
MEMORY, MAX_LEN, BLOCK = 40e9, 2048, 16
tokens_fit = MEMORY / KV_BYTES
reqs = [rng.randint(16, 512) + rng.randint(16, 1024) for _ in range(5000)]   # final lengths
avg = sum(reqs) / len(reqs)
paged = sum(math.ceil(r / BLOCK) * BLOCK for r in reqs) / len(reqs)
print(f"KV cache: {KV_BYTES / 1e3:.0f} KB per token, room for {tokens_fit:,.0f} tokens")
print(f"average final request length: {avg:.0f} tokens")
print(f"contiguous: {MAX_LEN} tokens reserved per request -> {int(tokens_fit // MAX_LEN)} requests at once, "
      f"{avg / MAX_LEN:.0%} of reserved memory used")
print(f"paged:      {paged:.0f} tokens reserved per request -> {int(tokens_fit // paged)} requests at once, "
      f"{avg / paged:.0%} of reserved memory used")
```

**Check.** Contiguous allocation fills under 40% of its memory with tokens, matching the kind of waste
the vLLM paper measured; paging uses about 99%, and the batch grows from 23 to over 60 requests. Since
decoding is memory-bound, a larger batch means proportionally more tokens per second from the same
hardware, which is where vLLM's throughput gains came from. The miniature is generous to contiguous
allocation (it ignores external fragmentation) and to paging (it ignores the cost of the extra
indirection in the attention kernel), so it is a bound on the effect, not a prediction.
:::

Other serving work follows the same pattern of borrowing classic ideas: splitting the compute-bound
prompt phase from the memory-bound generation phase onto different machines, caching shared prefixes,
and speculative decoding, where a small model guesses several tokens that the large model verifies in one
batched step. Tri Dao and colleagues' *FlashAttention: Fast and Memory-Efficient Exact Attention with
IO-Awareness* (NeurIPS 2022) applied the roofline directly: by tiling attention so that intermediate
results stay in fast on-chip memory, it cut memory traffic and made a memory-bound kernel much faster
without changing what it computes.

## Reading ML-systems papers critically

The frameworks themselves were systems papers with a design debate. Martín Abadi and colleagues'
*TensorFlow: A System for Large-Scale Machine Learning* (OSDI 2016) represented computation as a
dataflow graph built first and executed later, which allows whole-program optimisation and distribution;
Adam Paszke and colleagues' *PyTorch: An Imperative Style, High-Performance Deep Learning Library*
(NeurIPS 2019) executed operations eagerly as Python ran, trading some optimisation for ease of
debugging, and won most researchers. Compilers such as TVM (Tianqi Chen and colleagues, *TVM: An Automated
End-to-End Optimizing Compiler for Deep Learning*, OSDI 2018) and later graph capture in the eager
frameworks tried to get both. Read such papers as you read the UNIX paper: the claim is about which
abstraction makes the most work easy.

The trap specific to this area is that ML training has two kinds of efficiency. **Hardware efficiency**
is how fast each step runs. **Statistical efficiency** is how many steps are needed to reach a target
accuracy. A system change can improve the first and damage the second: asynchronous updates (as in
DistBelief and *Hogwild!: A Lock-Free Approach to Parallelizing Stochastic Gradient Descent* by Feng Niu,
Benjamin Recht, Christopher Ré and Stephen Wright, NIPS 2011) remove waiting, but each worker computes
its gradient on parameters that are already **stale**; very large batches make steps cheaper per sample
but may need more samples. The honest metric is **time to accuracy**: wall-clock time to reach a fixed
quality target, which is what the MLPerf benchmarks measure (Peter Mattson and colleagues, *MLPerf
Training Benchmark*, MLSys 2020).

Here is a miniature of the staleness effect: gradient descent on a simple quadratic loss, where each
update uses the gradient computed $\tau$ steps ago, as an asynchronous worker would. For each staleness we
search for the best learning rate and count the steps to reduce the loss a million-fold.

```python run
import numpy as np

def steps_to_converge(tau, eta, d=20, tol=1e-6, max_steps=5000):
    h = np.linspace(0.1, 1.0, d)              # curvatures of the quadratic loss
    x = np.ones(d)
    history = [x.copy()]
    f0 = 0.5 * np.sum(h * x * x)
    for t in range(max_steps):
        stale = history[max(0, len(history) - 1 - tau)]
        x = x - eta * h * stale               # gradient of 0.5*h*x^2 is h*x, but evaluated tau steps ago
        history.append(x.copy())
        f = 0.5 * np.sum(h * x * x)
        if f < tol * f0:
            return t + 1
        if not np.isfinite(f) or f > 1e6 * f0:
            return None                       # diverged
    return None

etas = [1.0, 0.7, 0.5, 0.35, 0.25, 0.18, 0.12, 0.09, 0.06, 0.045]
print(f"{'staleness':>9} {'best rate':>10} {'steps':>6}")
for tau in [0, 1, 2, 4, 8, 16]:
    results = [(steps_to_converge(tau, e), e) for e in etas]
    steps, eta = min((s, e) for s, e in results if s is not None)
    print(f"{tau:>9} {eta:>10} {steps:>6}")
```

As staleness grows, the largest stable learning rate shrinks, and the best achievable number of steps
grows roughly in proportion to the staleness. If asynchrony made each step 3 times faster (no waiting
for stragglers) but needed 10 times more steps, it would be a 3x speed-up in a paper that reports step
time and a 3x slow-down in one that reports time to accuracy. Real training is noisier and more forgiving
than this quadratic, which is exactly why the experiment must be run on the real model, but the shape
explains why large-scale training today is almost always synchronous.

:::warning Common mistakes
1. **Reporting throughput instead of time to accuracy.** Samples per second can rise while training
   gets slower, through staleness, larger batches or lower precision. Ask for both, at the same final
   quality.
2. **Ignoring the roofline.** Speeding up arithmetic does nothing for a memory-bound kernel such as
   batch-1 decoding or an elementwise operation; compute the intensity first.
3. **Forgetting optimiser state.** A model's weights are a small part of training memory: with Adam and
   mixed precision, 16 bytes per parameter before activations.
4. **Quoting peak FLOP/s as achieved.** Report MFU; 40% is good for large training runs.
5. **Assuming all-reduce cost grows with the number of workers.** Ring all-reduce bandwidth per worker is
   almost constant; it is the number of sequential steps, and so latency, that grows.
6. **Benchmarking serving at one batch size or one request mix.** Throughput, latency per token and time
   to first token trade off against each other; a serving claim needs a latency target and a realistic
   distribution of prompt and output lengths.
:::

:::quiz Quick check
- q: "An accelerator has 300 TFLOP/s peak and 2 TB/s memory bandwidth. A kernel performs 10 FLOPs per byte moved. What is the most it can attain?"
  options: ["300 TFLOP/s", "20 TFLOP/s", "150 TFLOP/s", "2 TFLOP/s"]
  answer: B
  solution: |
    1. Attainable = $\min(P, I \cdot B) = \min(300, 10 \times 2)$ TFLOP/s.
    2. $10 \times 2 = 20$ TFLOP/s, below the peak, so the kernel is memory-bound: **B**.
    3. A ignores bandwidth. C is the ridge point (150 FLOP/byte) misread as a rate. D forgets to multiply by the intensity.
- q: "In ring all-reduce with n workers and a gradient of S bytes, how much does each worker send in total?"
  options: ["S", "nS", "2(n-1)S/n", "S/n"]
  answer: C
  solution: |
    1. Reduce-scatter: $n-1$ steps, each sending one chunk of size $S/n$.
    2. All-gather: another $n-1$ steps of $S/n$.
    3. Total $2(n-1)S/n$, just under $2S$ for large $n$: **C**.
- q: "Which problems does PagedAttention address? Select all that apply."
  type: multi
  options: ["Reserving KV-cache memory for the maximum sequence length when most requests are shorter", "Fragmentation between variable-sized contiguous buffers", "The cost of matrix multiplications in the prompt phase", "Duplicate KV-cache contents for requests that share a prefix"]
  answer: [A, B, D]
  solution: |
    1. A and B: allocating fixed-size blocks on demand removes over-reservation (internal fragmentation) and gaps between buffers (external fragmentation).
    2. D: block tables let requests share physical blocks copy-on-write.
    3. C is a compute problem that paging does not change.
- q: "A paper shows its asynchronous training system processes 2.5x more samples per second than synchronous training. What is the most important missing measurement?"
  options: ["Peak FLOP/s of the hardware", "Time to reach the same target accuracy", "The number of parameters", "Memory used by activations"]
  answer: B
  solution: |
    1. Asynchrony improves hardware efficiency (no waiting) but stale gradients can lower statistical efficiency (more steps to converge).
    2. Only time to a fixed accuracy captures both: **B**.
    3. A, C and D may be useful context but cannot tell you whether training actually finished sooner.
:::

## Exercises

:::exercise [easy] Roofline
Write `attainable(peak, bandwidth, intensity)` returning attainable FLOP/s, `ridge(peak, bandwidth)`
returning the ridge-point intensity, and `matmul_intensity(m, n, k, bytes_per=2)` returning the
arithmetic intensity of multiplying an `m x k` matrix by a `k x n` matrix, counting `2*m*n*k` FLOPs and
reading both inputs and writing the output once.

```python starter
def attainable(peak, bandwidth, intensity):
    pass

def ridge(peak, bandwidth):
    pass

def matmul_intensity(m, n, k, bytes_per=2):
    pass
```

```python tests
assert attainable(300e12, 2e12, 10) == 20e12
assert attainable(300e12, 2e12, 1000) == 300e12
assert ridge(300e12, 2e12) == 150
assert abs(matmul_intensity(4096, 4096, 4096) - 4096 / 3) < 1e-9
assert abs(matmul_intensity(1, 4096, 4096) - 2 * 4096 * 4096 / (2 * (4096 + 4096 * 4096 + 4096))) < 1e-12
assert matmul_intensity(1, 4096, 4096) < 1.0, "batch-1 decoding is memory-bound"
assert matmul_intensity(64, 4096, 4096) > 50
```

:::solution
```python
def attainable(peak, bandwidth, intensity):
    return min(peak, intensity * bandwidth)

def ridge(peak, bandwidth):
    return peak / bandwidth

def matmul_intensity(m, n, k, bytes_per=2):
    flops = 2 * m * n * k
    moved = bytes_per * (m * k + k * n + m * n)
    return flops / moved
```
For square matrices the intensity is $2n^3 / (6n^2) = n/3$, so large multiplications are compute-bound
on any accelerator. With `m = 1` (one token) the weight matrix `k x n` dominates the bytes and the
intensity is just under 1: one multiply-add per weight read. Batching 64 requests multiplies the FLOPs by
64 while the weight traffic stays the same, which is the whole case for batching in LLM serving.
:::
:::

:::exercise [easy] Bubbles and shards
Write `bubble(p, m)` returning the pipeline bubble fraction for `p` stages and `m` micro-batches, and
`zero_bytes(params, nd, stage)` returning the bytes per device for `stage` 0 (plain data parallelism), 1,
2 or 3, with mixed-precision Adam (16 bytes per parameter).

```python starter
def bubble(p, m):
    pass

def zero_bytes(params, nd, stage):
    pass
```

```python tests
assert bubble(1, 8) == 0
assert abs(bubble(4, 4) - 3 / 7) < 1e-12
assert bubble(4, 16) < 0.16
assert zero_bytes(7.5e9, 64, 0) == 120e9
assert abs(zero_bytes(7.5e9, 64, 1) / 1e9 - 31.40625) < 1e-9
assert abs(zero_bytes(7.5e9, 64, 2) / 1e9 - 16.640625) < 1e-9
assert abs(zero_bytes(7.5e9, 64, 3) / 1e9 - 1.875) < 1e-9
assert zero_bytes(1e9, 1, 3) == zero_bytes(1e9, 1, 0), "with one device, sharding saves nothing"
```

:::solution
```python
def bubble(p, m):
    return (p - 1) / (m + p - 1)

def zero_bytes(params, nd, stage):
    if stage == 0:
        return 16 * params
    if stage == 1:
        return 4 * params + 12 * params / nd
    if stage == 2:
        return 2 * params + 14 * params / nd
    return 16 * params / nd
```
A pipeline of `p` stages processing `m` micro-batches takes `m + p - 1` time slots, of which each
device is busy for `m`, giving the bubble formula. ZeRO's stages shard progressively more of the 16
bytes: first the 12 bytes of optimiser state, then the 2 of gradients, then the 2 of weights; only the
unsharded part stays at full size on every device. The price, not in this formula, is communication:
ZeRO-3 must gather each layer's parameters before using them, adding about 50% to the data-parallel
communication volume according to its authors.
:::
:::

:::exercise [medium] Ring all-reduce
Write `ring_allreduce(arrays)` taking a list of `n` equal-length NumPy arrays (one per worker) and
returning `(results, steps)`, where `results` is a list of `n` arrays each equal to the elementwise sum,
and `steps` is the number of communication rounds performed. In each round every worker may send one
chunk to its right-hand neighbour `(i + 1) % n`; use the reduce-scatter then all-gather scheme from the
lesson. Do not modify the input arrays.

```python starter
import numpy as np

def ring_allreduce(arrays):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
for n in [1, 2, 3, 5, 8]:
    xs = [rng.normal(size=17) for _ in range(n)]
    copies = [x.copy() for x in xs]
    res, steps = ring_allreduce(xs)
    assert len(res) == n
    assert all(np.allclose(r, sum(xs)) for r in res), f"wrong sum for n={n}"
    assert steps == 2 * (n - 1), f"n={n}: expected {2 * (n - 1)} rounds, got {steps}"
    assert all(np.array_equal(a, b) for a, b in zip(xs, copies)), "inputs must not change"
```

:::hint
Split each worker's copy into `n` chunks with `np.array_split`. In reduce-scatter round `s`, worker `i`
sends chunk `(i - s) % n`; the receiver adds it to its own copy of that chunk. After `n - 1` rounds worker
`i` owns the full sum of chunk `(i + 1) % n`. In all-gather round `s`, worker `i` sends chunk
`(i + 1 - s) % n` and the receiver overwrites its copy. Collect all of a round's messages before applying
any, so every worker sends what it held at the start of the round.
:::

:::solution
```python
import numpy as np

def ring_allreduce(arrays):
    n = len(arrays)
    chunks = [np.array_split(a.astype(float).copy(), n) for a in arrays]
    steps = 0
    for s in range(n - 1):
        msgs = [((i + 1) % n, (i - s) % n, chunks[i][(i - s) % n].copy()) for i in range(n)]
        for dst, c, data in msgs:
            chunks[dst][c] = chunks[dst][c] + data
        steps += 1
    for s in range(n - 1):
        msgs = [((i + 1) % n, (i + 1 - s) % n, chunks[i][(i + 1 - s) % n].copy()) for i in range(n)]
        for dst, c, data in msgs:
            chunks[dst][c] = data
        steps += 1
    return [np.concatenate(ch) for ch in chunks], steps
```
In reduce-scatter, chunk `c` starts at worker `c` and travels round the ring, gaining one worker's
contribution per hop; after `n - 1` hops it has visited everyone and rests, complete, at worker
`c - 1` (that is, worker `i` holds chunk `i + 1`). All-gather then forwards the complete chunks round the
ring. Gathering a round's messages before delivering them models simultaneous sends; applying them one by
one would let a chunk travel several hops in one round and give wrong sums. With `n = 1` both loops are
empty and the "sum" is the input, as it should be.
:::
:::

:::exercise [medium] KV-cache capacity
Write `kv_bytes_per_token(layers, hidden, bytes_per=2)`, then `max_batch(lengths, memory, per_token,
policy, max_len=2048, block=16)` returning how many of the requests in `lengths` (final lengths in
tokens, taken in order) can be held at once: under `"contiguous"` each reserves `max_len` tokens; under
`"paged"` each reserves its length rounded up to a multiple of `block`. Requests are admitted in order
until the next one does not fit.

```python starter
import math

def kv_bytes_per_token(layers, hidden, bytes_per=2):
    pass

def max_batch(lengths, memory, per_token, policy, max_len=2048, block=16):
    pass
```

```python tests
assert kv_bytes_per_token(40, 5120) == 819200
assert kv_bytes_per_token(32, 4096) == 524288
lengths = [100, 1000, 17, 2048, 300]
per = 1000
assert max_batch(lengths, 2048 * per * 3, per, "contiguous") == 3
assert max_batch(lengths, 2048 * per * 3, per, "paged") == 5
assert max_batch(lengths, 1120 * per, per, "paged") == 2, "112 + 1008 = 1120 tokens"
assert max_batch(lengths, 1119 * per, per, "paged") == 1
assert max_batch([], 10**9, per, "paged") == 0
```

:::solution
```python
import math

def kv_bytes_per_token(layers, hidden, bytes_per=2):
    return 2 * layers * hidden * bytes_per

def max_batch(lengths, memory, per_token, policy, max_len=2048, block=16):
    used = 0
    count = 0
    for n in lengths:
        tokens = max_len if policy == "contiguous" else math.ceil(n / block) * block
        need = tokens * per_token
        if used + need > memory:
            break
        used += need
        count += 1
    return count
```
The factor 2 is one key vector and one value vector per token per layer, each `hidden` numbers long.
Contiguous allocation charges every request the maximum length, so short requests waste most of their
reservation; paging charges each request its real length plus less than one block. In the third test,
100 tokens round up to 112 and 1,000 to 1,008. A real system must also handle growth: a paged request
that needs a new block when none is free must be paused (vLLM preempts the most recently admitted
request and later recomputes or swaps its cache), which this capacity model leaves out.
:::
:::

:::exercise [medium] Critique a serving paper
A paper claims: *"Our LLM serving system achieves 4x the throughput of the baseline."* The evaluation
uses one model, a synthetic workload in which every request has a 512-token prompt and a 512-token output,
measures tokens per second at the largest batch that fits, and compares against a baseline using
request-level batching and contiguous KV-cache allocation. Write the weaknesses and the experiments you
would request (about 200 words).

:::solution
A model answer.

**Weaknesses.** (1) Throughput at the largest batch says nothing about latency: users experience time
to first token and time per output token, and a system can raise throughput by making both worse. A
serving claim needs a latency target (for example, p99 time per token under 100 ms) and the throughput
achieved *within* it. (2) Fixed-length requests hide exactly the problems that matter: with identical
lengths, request-level batching wastes nothing on early finishers and contiguous allocation wastes only
the gap to the maximum length; real traces have long-tailed prompt and output lengths. (3) The baseline
combines two old techniques; the 4x cannot be attributed. Is it continuous batching, paged memory or
something else? (4) One model and one hardware configuration: the memory-to-compute balance changes with
model size, attention variant and accelerator.

**Experiments.** Throughput against request rate with p50 and p99 time to first token and time per output
token, using open-loop arrivals and length distributions from a published conversation trace; an ablation
that adds the paper's techniques one at a time to the baseline, and a comparison against a current system
that already uses continuous batching and paging; results on at least two model sizes; and a test with
shared prompt prefixes, where prefix caching would change the picture.
:::
:::

:::exercise [hard] Staleness and convergence
Write `steps_to_converge(tau, eta, d=20, tol=1e-6, max_steps=5000)` exactly as in the lesson (gradient
descent on $f(x) = \tfrac12\sum_i h_i x_i^2$ with $h$ = `np.linspace(0.1, 1.0, d)`, starting at all ones,
each update using the iterate from `tau` steps earlier, returning the number of steps until $f$ falls
below `tol` times its initial value, or `None` if it diverges or does not converge within `max_steps`).
Then write `best(tau, etas)` returning `(steps, eta)` for the learning rate in `etas` that converges in the
fewest steps (smallest `eta` on ties), or `None` if none converges.

```python starter
import numpy as np

def steps_to_converge(tau, eta, d=20, tol=1e-6, max_steps=5000):
    pass

def best(tau, etas):
    pass
```

```python tests
etas = [1.0, 0.7, 0.5, 0.35, 0.25, 0.18, 0.12, 0.09, 0.06, 0.045]
assert steps_to_converge(0, 1.0) == 44, steps_to_converge(0, 1.0)
assert steps_to_converge(4, 1.0) is None, "a large rate diverges when gradients are stale"
s0, _ = best(0, etas)
s4, e4 = best(4, etas)
s16, e16 = best(16, etas)
assert s0 < s4 < s16, (s0, s4, s16)
assert e16 < e4 <= 1.0, "staleness forces a smaller learning rate"
assert best(50, [1.0, 0.5]) is None
```

:::hint
Keep a list of past iterates; the stale one is `history[max(0, len(history) - 1 - tau)]`. Stop with
`None` when the loss is not finite or exceeds a million times its starting value. For `best`, collect the
`(steps, eta)` pairs that converged and take the minimum with a key that prefers fewer steps and then a
smaller rate.
:::

:::solution
```python
import numpy as np

def steps_to_converge(tau, eta, d=20, tol=1e-6, max_steps=5000):
    h = np.linspace(0.1, 1.0, d)
    x = np.ones(d)
    history = [x.copy()]
    f0 = 0.5 * np.sum(h * x * x)
    for t in range(max_steps):
        stale = history[max(0, len(history) - 1 - tau)]
        x = x - eta * h * stale
        history.append(x.copy())
        f = 0.5 * np.sum(h * x * x)
        if f < tol * f0:
            return t + 1
        if not np.isfinite(f) or f > 1e6 * f0:
            return None
    return None

def best(tau, etas):
    runs = [(steps_to_converge(tau, e), e) for e in etas]
    ok = [(s, e) for s, e in runs if s is not None]
    if not ok:
        return None
    return min(ok, key=lambda se: (se[0], se[1]))
```
Each coordinate follows $x_{t+1} = x_t - \eta h x_{t-\tau}$, a linear recurrence that is stable only when
$\eta h$ is small enough relative to the delay (roughly $\eta h \lesssim 1/\tau$ for large $\tau$). So
staleness caps the usable learning rate, and with it the speed of convergence of the slowest coordinates.
That is the mechanism behind asynchronous training's loss of statistical efficiency, and why bounded
staleness (the parameter server's middle consistency model) was proposed. Keeping only `tau + 1` past
iterates would save memory; the list is kept whole here for clarity.
:::
:::

:::exercise [hard] Design an experiment: synchronous or asynchronous?
Your team must choose between synchronous data-parallel training with all-reduce and asynchronous training
with a parameter server for a 1-billion-parameter model on 64 accelerators, where some machines are
occasionally slow (stragglers). Design the experiment that decides. Say what you would run, what you
would vary, what you would measure, how you would make the comparison fair, and what result would make
you choose each option.

:::hint
The answer depends on how often stragglers occur and how much staleness costs this model. Measure both
factors separately, and only then compare end to end. Tune each configuration's learning rate on its own.
:::

:::solution
A model answer.

**Runs.** The same model, data order and target: validation loss reaching a fixed value (or accuracy on a
fixed benchmark). Configurations: synchronous all-reduce; synchronous with backup workers (wait for the
fastest 60 of 64 and drop the rest); asynchronous parameter server; bounded staleness with bounds 2, 4 and
8.

**Fairness.** Tune the learning rate and warm-up separately for each configuration with the same budget
of tuning runs (for example 6 learning rates each), because staleness changes the best rate. Use the same
global batch size, or report results for two batch sizes. Use at least three random seeds per point.

**Vary.** Straggler behaviour: none; natural (real cluster); and injected (one random worker slowed by
2x for 10% of steps). Number of workers: 16, 32, 64.

**Measure.** Time to target (the headline), and to explain it: step time and its distribution (how much
time synchronous workers spend waiting), steps to target (statistical efficiency), measured gradient
staleness, MFU, and network traffic per step.

**Decision.** Choose asynchronous (or bounded staleness) only if its time to target is lower beyond the
seed-to-seed variation with the realistic straggler setting; expect this only when stragglers are frequent
and severe and the model tolerates staleness. Otherwise choose synchronous, preferably with backup workers,
which keeps gradients fresh while bounding the cost of stragglers. Report the full table, so the choice can
be revisited if the cluster's straggler behaviour changes.
:::
:::

## Reading list

* Jeffrey Dean and colleagues, *Large Scale Distributed Deep Networks*, NIPS 2012.
* Mu Li, David G. Andersen, Jun Woo Park, Alexander J. Smola, Amr Ahmed, Vanja Josifovski, James Long,
  Eugene J. Shekita and Bor-Yiing Su, *Scaling Distributed Machine Learning with the Parameter Server*,
  OSDI 2014.
* Martín Abadi and colleagues, *TensorFlow: A System for Large-Scale Machine Learning*, OSDI 2016.
* Norman P. Jouppi and colleagues, *In-Datacenter Performance Analysis of a Tensor Processing Unit*, ISCA
  2017.
* Tianqi Chen and colleagues, *TVM: An Automated End-to-End Optimizing Compiler for Deep Learning*, OSDI
  2018.
* Deepak Narayanan and colleagues, *PipeDream: Generalized Pipeline Parallelism for DNN Training*, SOSP
  2019; Yanping Huang and colleagues, *GPipe*, NeurIPS 2019.
* Samyam Rajbhandari, Jeff Rasley, Olatunji Ruwase and Yuxiong He, *ZeRO: Memory Optimizations Toward
  Training Trillion Parameter Models*, SC 2020.
* Gyeong-In Yu and colleagues, *Orca: A Distributed Serving System for Transformer-Based Generative
  Models*, OSDI 2022.
* Woosuk Kwon and colleagues, *Efficient Memory Management for Large Language Model Serving with
  PagedAttention*, SOSP 2023.
* Samuel Williams, Andrew Waterman and David Patterson, *Roofline: An Insightful Visual Performance Model
  for Multicore Architectures*, Communications of the ACM, 2009.

:::summary
- Estimate before you read: training costs about $6ND$ FLOPs, and the **roofline**
  $\min(P, I \cdot B)$ tells you whether a kernel is compute- or memory-bound; report **MFU**.
- **Data parallelism** combines gradients with a **parameter server** or **all-reduce**; ring all-reduce
  sends $2(n-1)/n$ of the gradient per worker, nearly independent of $n$.
- Models too big for one device are split by **pipelines** (bubble $(p-1)/(m+p-1)$), **tensor
  parallelism**, and **ZeRO** sharding of optimiser state, gradients and parameters.
- LLM serving is memory-bound and lives on batching: **continuous batching** (Orca) and **paged KV-cache**
  management (PagedAttention) reuse classic scheduling and virtual-memory ideas.
- ML-systems papers must separate **hardware efficiency** from **statistical efficiency**: stale or
  asynchronous updates can make steps faster and training slower. Insist on **time to accuracy**.
:::
