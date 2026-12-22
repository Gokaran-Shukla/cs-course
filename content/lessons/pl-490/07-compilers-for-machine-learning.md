---
title: "Compilers for machine learning"
minutes: 110
objectives:
  - "Capture a model as a computation graph by tracing, infer shapes, and explain why graphs are the right IR for tensor programs"
  - "Apply graph optimisations, above all operator fusion, and quantify their benefit with a memory-traffic model"
  - "Separate an algorithm from its schedule, as in Halide and TVM, and reason about the trade-off between recomputation, locality and parallelism"
  - "Search a schedule space with a cost model, and explain how autotuners and learned cost models work"
  - "Implement reverse-mode automatic differentiation as a graph transformation, and quantise a matrix multiplication to int8"
---

A single layer of a transformer, written in PyTorch, is a dozen lines: a matrix multiplication, a
bias, an activation function, a scaling, a residual connection. Run it the obvious way, and each
line launches a separate GPU **kernel**, which reads its inputs from the GPU's main memory and writes
its output back. For everything except the matrix multiplication, the arithmetic is trivial and the
time goes into moving data: a modern GPU can do on the order of a hundred floating-point operations
in the time it takes to load one number from memory. Combine those kernels into one, so that
intermediate results never leave the chip, and the layer runs several times faster, with the same
arithmetic. Doing this automatically, for every model anyone writes, for GPUs, CPUs and custom
accelerators, is the job of machine-learning compilers such as XLA, TVM, TorchInductor and the
MLIR-based IREE. Their techniques are the ones you have studied in this module, applied to a new kind
of program.

## Programs as graphs of tensor operations

A neural network is a **dataflow graph**: nodes are **operators** on tensors (matrix multiplication,
convolution, elementwise functions, reductions, reshapes), and edges carry tensors. There is almost
no control flow, every tensor has a **shape** that is usually known in advance, and side effects are
rare. That makes the graph an ideal IR: it is already in SSA form, dependences are explicit, and
shapes let the compiler compute memory sizes and loop bounds before running anything.

How do you get the graph from a Python program? The most common answer is **tracing**: run the
model's Python code once on symbolic stand-ins for tensors, which record each operation applied to
them instead of computing it. JAX's `jit` traces this way; PyTorch's `torch.fx` does symbolic
tracing; and `torch.compile` goes further, capturing graphs from the Python bytecode itself
(TorchDynamo), so that it can stop at code it cannot trace and fall back to ordinary Python there.
Tracing records one path, just like the tracing JIT of lesson 5: a Python `if` on a tensor's value
is decided at trace time, which is why such frameworks provide special control-flow operators
(`jax.lax.cond`, `torch.cond`) or insert **guards** that re-trace when an assumption, such as an
input shape, changes.

While recording, the tracer performs **shape inference**. Elementwise operators follow NumPy's
**broadcasting** rule: align the shapes on the right; each pair of sizes must be equal or one of them
must be 1, and the result takes the larger. A matrix multiplication of $(m, k)$ by $(k, n)$ gives
$(m, n)$.

```python run
import numpy as np

class Graph:
    def __init__(self): self.nodes = []
GRAPH = Graph()

def broadcast(a, b):
    """NumPy's broadcasting rule: align shapes on the right; sizes must match or be 1."""
    out = []
    for x, y in zip(((1,) * (len(b) - len(a)) + a), ((1,) * (len(a) - len(b)) + b)):
        if x != y and 1 not in (x, y): raise ValueError(f"cannot broadcast {a} and {b}")
        out.append(max(x, y))
    return tuple(out)

class T:
    """A symbolic tensor: running Python code on T objects records a graph (tracing)."""
    def __init__(self, op, inputs, shape, value=None):
        self.op, self.inputs, self.shape, self.value = op, inputs, shape, value
        self.name = f"%{len(GRAPH.nodes)}"; GRAPH.nodes.append(self)
    def _bin(self, other, op):
        other = other if isinstance(other, T) else const(other)
        return T(op, [self, other], broadcast(self.shape, other.shape))
    __add__ = lambda s, o: s._bin(o, "add")
    __mul__ = lambda s, o: s._bin(o, "mul")
    def __matmul__(self, o):
        assert self.shape[-1] == o.shape[0], "inner dimensions must agree"
        return T("matmul", [self, o], self.shape[:-1] + o.shape[1:])
def const(v): return T("const", [], np.shape(v), np.asarray(v, dtype=np.float32))
def param(name, shape): t = T("param", [], shape); t.pname = name; return t
def tanh(x): return T("tanh", [x], x.shape)

ELEMENTWISE = {"add", "mul", "tanh"}
def gelu(x):          # the tanh approximation of GELU: several elementwise operations
    return x * 0.5 * (tanh((x + x * x * x * 0.044715) * 0.7978845608) + 1.0)

# trace one transformer-style block: y = gelu(x @ W + b) * scale + x
B, D = 64, 256
x, W, b, scale = param("x", (B, D)), param("W", (D, D)), param("b", (D,)), param("scale", (D,))
y = gelu(x @ W + b) * scale + x
ops = [n for n in GRAPH.nodes if n.op not in ("param", "const")]
print(f"traced {len(ops)} operations; output shape {y.shape}")
print("  ", " ".join(n.op for n in ops))

def evaluate(out, feeds):
    vals = {}
    for n in GRAPH.nodes:
        if n.op == "param": vals[n] = feeds[n.pname]
        elif n.op == "const": vals[n] = n.value
        else:
            a = [vals[i] for i in n.inputs]
            vals[n] = {"add": np.add, "mul": np.multiply, "matmul": np.matmul}.get(
                n.op, np.tanh)(*a)
    return vals[out]

# memory traffic: an unfused kernel reads every input and writes its output to main memory
size = lambda n: int(np.prod(n.shape)) * 4                  # float32 bytes
unfused = sum(size(n) + sum(size(i) for i in n.inputs) for n in ops)
# fused: the matmul kernel, then ONE elementwise kernel that reads its true inputs
# (the matmul result, b, scale, x and the constants) and writes only y
inside = {n for n in ops if n.op in ELEMENTWISE}
mm = next(n for n in ops if n.op == "matmul")
ext_inputs = {i for n in inside for i in n.inputs if i not in inside}
fused = size(mm) + sum(size(i) for i in mm.inputs) + sum(size(i) for i in ext_inputs) + size(y)
print(f"memory traffic unfused: {unfused / 1e6:.2f} MB in {len(ops)} kernels")
print(f"memory traffic fused:   {fused / 1e6:.2f} MB in 2 kernels  ({unfused / fused:.1f}x less)")

rng = np.random.default_rng(0)
feeds = {"x": rng.standard_normal((B, D), dtype=np.float32),
         "W": rng.standard_normal((D, D), dtype=np.float32) / 16,
         "b": rng.standard_normal(D, dtype=np.float32), "scale": np.ones(D, np.float32)}
h = feeds["x"] @ feeds["W"] + feeds["b"]
ref = 0.5 * h * (1 + np.tanh(0.7978845608 * (h + 0.044715 * h ** 3))) * feeds["scale"] + feeds["x"]
print("graph evaluation matches NumPy:", np.allclose(evaluate(y, feeds), ref, atol=1e-4))
```

Twelve of the thirteen operations are elementwise. Each, as a separate kernel, reads its inputs from
memory and writes its result. The GELU activation alone, written in its tanh approximation, is
eight operations.

## Operator fusion and the memory wall

The key performance model for ML kernels is the **roofline** (Williams, Waterman and Patterson,
2009). A kernel's **arithmetic intensity** $I$ is its floating-point operations per byte moved to or
from main memory. A machine with peak compute $P$ (FLOP/s) and memory bandwidth $\beta$ (bytes/s)
runs the kernel at most at

$$\text{attainable FLOP/s} = \min(P,\; \beta \cdot I).$$

On current accelerators the ratio $P / \beta$ is in the hundreds of FLOP per byte. A large matrix
multiplication does $2mnk$ operations on $O(mk + kn + mn)$ data, an intensity that grows with the
size: it is **compute-bound**. An elementwise addition of float32 tensors does 1 operation per 12
bytes (two reads, one write): it is **memory-bound** by a factor of a thousand, and the only way to
speed it up is to move less data.

**Operator fusion** does exactly that: it merges operators into one kernel so that intermediate
tensors stay in registers or on-chip memory. The output above measures the effect for our layer:
the unfused version moves about four times as much data as the version with two kernels (the matrix
multiplication, and one fused kernel for the twelve elementwise operations). Compilers recognise
several kinds of fusion:

| Kind | Example | Condition |
|---|---|---|
| **Elementwise chains** | `tanh(a * b + c)` | same iteration space; intermediate used only inside the chain |
| **Epilogue fusion** | bias, activation and residual folded into the matmul's output loop | the consumer is elementwise over the producer's output |
| **Reduction fusion** | softmax: max, subtract, exp, sum and divide in one or two passes | compatible reduction axes |
| **Producer-consumer with tiling** | attention computed block by block (FlashAttention) | requires restructuring the algorithm |

Fusion is not always profitable. If an intermediate tensor is used by several consumers, fusing it
into each means **recomputing** it; fusing too much exceeds the registers or on-chip memory of the
target and causes spills. XLA, for instance, has explicit heuristics for when to duplicate a cheap
producer into several fused consumers. The other graph optimisations of a classical compiler apply
here too: constant folding (of weights that are fixed at inference time), common-subexpression
elimination, dead-code elimination, algebraic simplification (`transpose(transpose(x)) = x`, as in
lesson 6), and **layout** selection (storing image tensors as NCHW or NHWC, or in the tiled formats
that hardware matrix units prefer), with transposes inserted only where layouts disagree.

:::example How much does fusion save?
**Problem.** A float32 tensor of $10^6$ elements goes through `y = relu(x * s + b)`, where `s` and
`b` are scalars. Compare the memory traffic of three separate kernels with one fused kernel.

**Plan.** Count the bytes each kernel reads and writes; scalars are negligible.

**Solution.**

1. Unfused: `t1 = x * s` reads 4 MB and writes 4 MB; `t2 = t1 + b` reads 4 MB and writes 4 MB;
   `y = relu(t2)` reads 4 MB and writes 4 MB. Total 24 MB.
2. Fused: one kernel reads `x` (4 MB) and writes `y` (4 MB). Total 8 MB.
3. The ratio is 3: in general, a chain of $k$ unary elementwise operations moves $2k$ tensors unfused
   and 2 fused.

**Check.** Each operation does about one floating-point operation per element, so the arithmetic is
the same 3 million operations in both versions. At a memory bandwidth of 1 TB/s the unfused version
needs at least 24 microseconds and the fused one 8, while the arithmetic would take well under a
microsecond on any modern GPU: the time is all memory, as the roofline model predicts.
:::

:::example Compute-bound or memory-bound?
**Problem.** An accelerator does $10^{14}$ 16-bit floating-point operations per second and moves
$2 \times 10^{12}$ bytes per second to and from memory. Is a product of two $4096 \times 4096$
matrices in 16-bit floats compute-bound? And a product of a $4096 \times 4096$ matrix with a vector,
the core operation when a language model generates one token at a time?

**Plan.** Compute each kernel's arithmetic intensity and compare it with the machine's **ridge
point** $P / \beta$, where the two parts of the roofline meet.

**Solution.**

1. Ridge point: $10^{14} / (2 \times 10^{12}) = 50$ FLOP per byte.
2. Matrix-matrix: $2n^3 = 2 \cdot 4096^3 \approx 1.37 \times 10^{11}$ FLOP; at least three
   matrices of $n^2$ two-byte values are moved, $6n^2 \approx 1.0 \times 10^{8}$ bytes. Intensity
   about 1365 FLOP per byte, far above 50: **compute-bound**, if the kernel is tiled well enough to
   move each element only a few times.
3. Matrix-vector: $2n^2 \approx 3.4 \times 10^7$ FLOP; the matrix alone is $2n^2$ bytes, so the
   intensity is about 1 FLOP per byte: **memory-bound** by a factor of 50.
4. Processing a batch of $b$ vectors at once (a matrix-matrix product with $b$ columns) reuses each
   loaded matrix element $b$ times, raising the intensity to about $b$ FLOP per byte.

**Check.** At 1 FLOP per byte, the matrix-vector product can use at most $2 \times 10^{12}$ FLOP/s,
2% of the machine's peak. That is why serving systems batch requests together, and why
quantising weights to fewer bytes (later in this lesson) speeds up token generation almost in
proportion.
:::

## Algorithms and schedules

Fusion decides which operations share a kernel. The next question is how each kernel's loops are
arranged: the order, tiling, vectorisation and parallelisation of lesson 3. **Halide** (Ragan-Kelley,
Barnes, Adams, Paris, Durand and Amarasinghe, 2013), a language for image processing, made a
decisive observation: separate the **algorithm** (what each output value is, as a pure function of
other values) from the **schedule** (in what order, where and when the values are computed and
stored). The programmer, or a search, changes the schedule without any risk of changing the
result.

A two-stage blur shows the trade-offs. The first stage `bx` averages three horizontal neighbours;
the second averages three vertical values of `bx`. Halide's scheduling primitives decide *where*
`bx` is computed relative to its consumer.

* **Inline** (`compute_inline`): compute `bx` inside the consumer's loop, wherever a value is
  needed. No intermediate storage, perfect locality, but each `bx` value is computed three times.
* **Root** (`compute_root`): compute all of `bx` before the consumer starts. No recomputation, but
  a full-size intermediate buffer, written entirely before it is read, which falls out of cache on
  large images.
* **Tiled** (`tile` plus `compute_at`): split the output into tiles, and compute the part of `bx`
  each tile needs (plus a halo of one row above and below) just before the tile. A small buffer that
  stays in cache, a little recomputation at tile edges, and independent tiles that can run in
  parallel.

```python run
import numpy as np
# The ALGORITHM (what to compute), as in Halide:
#   bx(x, y)  = (inp(x-1, y) + inp(x, y) + inp(x+1, y)) / 3
#   out(x, y) = (bx(x, y-1) + bx(x, y) + bx(x, y+1)) / 3
# Each SCHEDULE below computes exactly this, in a different order, with different costs.
H, W, TILE = 64, 64, 8
rng = np.random.default_rng(1)
inp = rng.random((H + 2, W + 2))             # one pixel of border on each side

def bx_at(x, y, stats):                      # one value of the first stage
    stats["bx_evals"] += 1
    return (inp[y, x - 1] + inp[y, x] + inp[y, x + 1]) / 3

def schedule_inline():
    """bx is computed where it is used: no buffer, but each bx value is computed 3 times."""
    stats, out = {"bx_evals": 0, "buffer": 0}, np.zeros((H, W))
    for y in range(1, H + 1):
        for x in range(1, W + 1):
            out[y - 1, x - 1] = sum(bx_at(x, yy, stats) for yy in (y - 1, y, y + 1)) / 3
    return out, stats

def schedule_root():
    """bx is computed for the whole image first: no recomputation, but a full-size buffer
    that is written completely before it is read (poor locality on big images)."""
    stats = {"bx_evals": 0, "buffer": (H + 2) * W}
    bx = np.zeros((H + 2, W + 2))
    for y in range(0, H + 2):
        for x in range(1, W + 1):
            bx[y, x] = bx_at(x, y, stats)
    out = (bx[:-2, 1:-1] + bx[1:-1, 1:-1] + bx[2:, 1:-1]) / 3
    return out, stats

def schedule_tiled():
    """out is split into TILE x TILE tiles; bx is computed per tile ("compute_at"), with a
    halo of one row above and below: a small buffer that stays in cache, a little recomputation."""
    stats = {"bx_evals": 0, "buffer": (TILE + 2) * TILE}
    out = np.zeros((H, W))
    for ty in range(1, H + 1, TILE):
        for tx in range(1, W + 1, TILE):
            buf = np.zeros((TILE + 2, TILE))
            for yy in range(TILE + 2):
                for xx in range(TILE):
                    buf[yy, xx] = bx_at(tx + xx, ty - 1 + yy, stats)
            out[ty - 1:ty - 1 + TILE, tx - 1:tx - 1 + TILE] = (buf[:-2] + buf[1:-1] + buf[2:]) / 3
    return out, stats

ref = None
for name, sched in [("inline", schedule_inline), ("root", schedule_root), ("tiled", schedule_tiled)]:
    out, stats = sched()
    ref = out if ref is None else ref
    print(f"{name:7s} same result: {np.allclose(out, ref)}   bx evaluations: {stats['bx_evals']:6d}"
          f"   ({stats['bx_evals'] / (H * W):.2f} per output pixel)   intermediate buffer: {stats['buffer']:5d}")
```

All three schedules give the same image, as they must. Inline does three times the work of the first
stage; root does almost none extra but needs a buffer as large as the image; the tiled schedule
recomputes 25% (two halo rows per eight-row tile) with a buffer of 80 values. Halide's authors
describe this as a three-way tension between **parallelism**, **locality** and **redundant work**:
no schedule is best on all three, and the best compromise depends on the image size, the target's
caches and its core count. In real Halide the tiled schedule is two lines:

```cpp
Func bx, out; Var x, y, xo, yo, xi, yi;
bx(x, y)  = (inp(x - 1, y) + inp(x, y) + inp(x + 1, y)) / 3;      // the algorithm
out(x, y) = (bx(x, y - 1) + bx(x, y) + bx(x, y + 1)) / 3;
out.tile(x, y, xo, yo, xi, yi, 256, 32).vectorize(xi, 8).parallel(yo);   // the schedule
bx.compute_at(out, xo).vectorize(x, 8);
```

**TVM** (Chen and others, 2018) brought the same separation to deep learning, with schedules for
tensor operators on CPUs, GPUs and accelerators, and many ML compilers have adopted it since.
**Triton** (Tillet, Kung and Cox, 2019) takes a middle road for GPUs: the programmer writes a kernel
at the level of *blocks* of a tensor (load a tile, multiply tiles, store a tile), and the compiler
handles the details within a block, such as memory coalescing, shared memory and tensor-core
instructions. TorchInductor, the back end of `torch.compile`, generates Triton kernels for fused
groups of operators.

## Searching for schedules: autotuning and cost models

Given a space of legal schedules, which one is fastest? The space is huge (tile sizes, loop orders,
vector widths, unroll factors, for every kernel), and machine performance is hard to predict. ML
compilers therefore **search**, and judge candidates either by running them (**autotuning**) or by a
**cost model**.

```python run
import random, time
from collections import OrderedDict

def misses(N, ti, tj, tk, lines=64, line=8):
    """Cache misses of a tiled matrix multiplication C += A @ B (row-major N x N) in an LRU
    cache of `lines` lines: our 'hardware'. Real autotuners time real runs instead."""
    cache, count = OrderedDict(), 0
    def touch(key):
        nonlocal count
        if key in cache: cache.move_to_end(key)
        else:
            count += 1; cache[key] = 1
            if len(cache) > lines: cache.popitem(last=False)
    for ii in range(0, N, ti):
        for kk in range(0, N, tk):
            for jj in range(0, N, tj):
                for i in range(ii, ii + ti):
                    for k in range(kk, kk + tk):
                        a = ("A", (i * N + k) // line)
                        for j in range(jj, jj + tj):
                            touch(a); touch(("B", (k * N + j) // line)); touch(("C", (i * N + j) // line))
    return count

N = 32
space = [(ti, tj, tk) for ti in (4, 8, 16, 32) for tj in (8, 16, 32) for tk in (4, 8, 16, 32)]
t0 = time.perf_counter()
cost = {cfg: misses(N, *cfg) for cfg in space}          # exhaustive search: try everything
best = min(cost, key=cost.get)
print(f"{len(space)} configurations, exhaustive search in {time.perf_counter() - t0:.1f} s")
print("untiled (32, 32, 32):", cost[(32, 32, 32)], "misses;  best", best, ":", cost[best], "misses")
for budget in (4, 8, 16):                               # random search with a budget
    random.seed(budget)
    sample = random.sample(space, budget)
    pick = min(sample, key=cost.get)
    print(f"random search, {budget:2d} trials: {pick} -> {cost[pick]} misses"
          f" ({cost[pick] / cost[best]:.2f}x the best)")
```

Here the "machine" is lesson 3's cache model, and exhaustive search over 48 tilings takes a second
or two. Real spaces have billions of points, and each measurement on real hardware takes
milliseconds to seconds, so practical systems combine three ideas.

* **Search strategies** better than random: simulated annealing, evolutionary search, and
  Bayesian optimisation. **AutoTVM** (Chen and others, 2018) searches programmer-written schedule
  templates; **Ansor** (Zheng and others, 2020) generates the templates automatically from the
  computation and then searches.
* **Learned cost models**: a model, from gradient-boosted trees to neural networks, trained on
  measured runs predicts the speed of an unmeasured schedule, so only promising candidates are
  measured. Halide's autoscheduler (Adams and others, 2019) and TVM use this; once trained, the model
  transfers to new programs on the same hardware.
* **Analytical models** for the parts that are well understood, such as cache footprints of tiles,
  to prune the space before searching.

Autotuning is also used directly by kernel libraries: Triton kernels declare a list of configurations
(block sizes, number of warps) and benchmark them on first use for each input shape.

## Differentiation, precision and the shape of the stack

Two more transformations are specific to machine learning, and both are compiler passes.

**Automatic differentiation.** Training needs the gradient of a scalar loss with respect to every
parameter. **Reverse-mode** automatic differentiation computes all of them in time proportional to
one evaluation of the loss. As a compiler pass, it transforms the forward graph into a gradient
graph: walk the nodes in reverse order, and for each node apply its **vector-Jacobian product**
rule, accumulating contributions to each input's gradient. A value used twice receives the sum of
both contributions; a broadcast in the forward pass becomes a sum over the broadcast axes in the
backward pass.

```python run
import numpy as np
# A tiny graph IR: each node is (name, op, inputs). Reverse-mode AD is a program transformation:
# walk the graph backwards and, for each node, add its contribution to its inputs' gradients.
graph = [("x", "input", []), ("W", "input", []), ("b", "input", []),
         ("h", "matmul", ["x", "W"]), ("z", "add", ["h", "b"]), ("a", "relu", ["z"]),
         ("sq", "mul", ["a", "a"]), ("loss", "sum", ["sq"])]

def forward(graph, env):
    env = dict(env)
    for name, op, ins in graph:
        v = [env[i] for i in ins]
        if op == "matmul": env[name] = v[0] @ v[1]
        elif op == "add":  env[name] = v[0] + v[1]
        elif op == "mul":  env[name] = v[0] * v[1]
        elif op == "relu": env[name] = np.maximum(v[0], 0)
        elif op == "sum":  env[name] = v[0].sum()
    return env

def unbroadcast(g, shape):          # the gradient of a broadcast is a sum over broadcast axes
    while g.ndim > len(shape): g = g.sum(axis=0)
    for ax, n in enumerate(shape):
        if n == 1: g = g.sum(axis=ax, keepdims=True)
    return g

def backward(graph, env, out):
    grad = {out: np.ones_like(env[out])}
    for name, op, ins in reversed(graph):
        if name not in grad or op == "input": continue
        g, v = grad[name], [env[i] for i in ins]
        if op == "matmul": contrib = [g @ v[1].T, v[0].T @ g]
        elif op == "add":  contrib = [g, g]
        elif op == "mul":  contrib = [g * v[1], g * v[0]]
        elif op == "relu": contrib = [g * (v[0] > 0)]
        elif op == "sum":  contrib = [g * np.ones_like(v[0])]
        for i, c in zip(ins, contrib):
            c = unbroadcast(c, env[i].shape)
            grad[i] = grad[i] + c if i in grad else c      # a value used twice gets both parts
    return grad

rng = np.random.default_rng(0)
env = {"x": rng.standard_normal((4, 3)), "W": rng.standard_normal((3, 5)), "b": rng.standard_normal(5)}
vals = forward(graph, env)
grads = backward(graph, vals, "loss")
for p in ("W", "b"):                         # check against finite differences
    num = np.zeros_like(env[p]); eps = 1e-6
    for idx in np.ndindex(env[p].shape):
        e2 = {k: v.copy() for k, v in env.items()}; e2[p][idx] += eps
        num[idx] = (forward(graph, e2)["loss"] - vals["loss"]) / eps
    print(f"d loss / d {p}: max error vs finite differences {np.abs(num - grads[p]).max():.1e}")
```

The backward pass needs forward values (here, `x`, `W` and `z`), so they must be kept in memory
until it runs. For large models this **activation memory** dominates, and compilers trade it
against compute by **rematerialisation** (also called checkpointing): discard some activations and
recompute them during the backward pass, the same recomputation-versus-storage trade-off as Halide's
schedules. JAX exposes differentiation as composable function transformations (`grad`, `vjp`,
`jvp`) that produce new traced programs, which are then compiled like any other.

**Lower precision.** Smaller numbers mean less memory traffic, more values per vector register, and
access to faster hardware units. Training commonly uses 16-bit formats (bfloat16 keeps float32's
exponent range with fewer mantissa bits), and inference often uses 8-bit integers or 8-bit floats.
**Quantisation** represents a tensor as $t \approx s \cdot q$, with a float **scale** $s$ and integers
$q$; a matrix multiplication of two quantised tensors is an integer matrix multiplication with wide
accumulators, followed by one rescaling per output.

```python run
import numpy as np
rng = np.random.default_rng(3)
x = rng.standard_normal((32, 128)).astype(np.float32)        # activations
w = (rng.standard_normal((128, 64)) * 0.05).astype(np.float32)  # weights

def quantise(t):
    """Symmetric per-tensor int8 quantisation: t is approximately scale * q, q in [-127, 127]."""
    scale = np.abs(t).max() / 127
    q = np.clip(np.round(t / scale), -127, 127).astype(np.int8)
    return q, scale

qx, sx = quantise(x)
qw, sw = quantise(w)
acc = qx.astype(np.int32) @ qw.astype(np.int32)       # integer matmul, 32-bit accumulators
y_int8 = acc * (sx * sw)                               # one rescale per output: dequantise
y_ref = x @ w
rel = np.abs(y_int8 - y_ref).max() / np.abs(y_ref).max()
print(f"largest accumulator {np.abs(acc).max()} (fits easily in int32, not in int16)")
print(f"relative error of the int8 matmul: {rel:.4f}")
print(f"weight memory: float32 {w.nbytes} bytes, int8 {qw.nbytes} bytes")
```

A compiler handles quantisation by inserting **quantise** and **dequantise** operators and then
**folding** them: a dequantise followed by a quantise with the same scale cancels; a dequantise
before a matrix multiplication is pushed after it, turning the multiplication into an integer one;
scales of consecutive operations combine into one. One percent relative error is typical for
per-tensor int8, and per-channel scales (one per output column of the weights) reduce it.

**The shape of the stack.** Put together, a modern ML compiler is a stack of IRs, lowered
progressively in the MLIR style of lesson 6:

```text
framework program (PyTorch, JAX, TensorFlow)
   │ capture: tracing, bytecode analysis
graph IR (FX graph, StableHLO / HLO, Relay)   ← fusion, layout, CSE, autodiff, quantisation
   │ lower each fused group
loop / tensor IR (linalg, TensorIR, Triton)   ← tiling, vectorisation, schedules, autotuning
   │
target IR (LLVM IR, NVVM, SPIR-V, an accelerator's ISA)  ← lessons 1-6
```

XLA (used by JAX and TensorFlow) works on its **HLO** graph IR, whose portable form **StableHLO** is
an MLIR dialect; IREE lowers StableHLO and other inputs through `linalg` and MLIR down to CPUs, GPUs
and accelerators; TVM lowers Relay graphs to TensorIR. Dynamic shapes (a sequence length that varies
per request) are the main open difficulty: they defeat specialisation by shape, so compilers use
symbolic shapes, padding to a few bucket sizes, or re-compilation guarded by shape checks, exactly
the speculation-and-guard idea of lesson 5.

:::warning Common mistakes
- **Optimising a memory-bound kernel's arithmetic.** If the roofline says a kernel is memory-bound,
  fewer operations will not help; fewer bytes will. Compute the arithmetic intensity first.
- **Fusing an operator with many consumers without counting recomputation.** Fusing a shared
  intermediate into each consumer repeats its computation once per consumer, which can cost more than
  the traffic saved.
- **Trusting a trace for every input.** A traced graph is specialised to the control flow and often
  the shapes seen while tracing; a data-dependent `if` or a new shape needs a guard and re-tracing.
- **Forgetting to un-broadcast gradients.** If `b` of shape `(5,)` was broadcast to `(4, 5)` in the
  forward pass, its gradient must be summed back to `(5,)`.
- **Accumulating quantised products in narrow integers.** Products of int8 values summed over a
  long inner dimension overflow 16 bits quickly; hardware and kernels accumulate in int32.
- **Tuning on one shape and deploying on another.** The best tiling for a 1024-wide matrix may be
  poor for a 1000-wide one (edge tiles, alignment); tune for the shapes you will run.
:::

:::quiz Quick check
- q: "A kernel adds two float32 tensors of n elements each (reading both, writing the sum). What is its arithmetic intensity?"
  options: ["1 FLOP per byte", "1/12 FLOP per byte", "1/4 FLOP per byte", "n FLOP per byte"]
  answer: B
  solution: |
    1. It performs n additions: n FLOP.
    2. It moves 3n float32 values (two inputs, one output) of 4 bytes each: 12n bytes.
    3. Intensity = n / 12n = 1/12 FLOP per byte: **B**. That is far below the hundreds of FLOP per byte accelerators can sustain, so the kernel is memory-bound.
- q: "Which statements about Halide-style schedules are true? Select all that apply."
  type: multi
  options: ["Changing the schedule cannot change the computed values", "Inlining a producer avoids an intermediate buffer but may recompute values", "Computing a producer at root always gives the best performance", "Tiling with compute_at recomputes some halo values in exchange for locality"]
  answer: [A, B, D]
  solution: |
    1. A: the algorithm defines the values; schedules only change order and placement (for exact arithmetic; floating-point reductions reordered by a schedule are the one caveat).
    2. B: inline computes the producer at each use; the blur example computed each value three times.
    3. D: each tile computes the producer for its own region plus a halo, duplicating the halo rows across neighbouring tiles.
    4. C is false: root needs a full-size buffer with poor locality; the best schedule depends on sizes and hardware.
- q: "In reverse-mode differentiation, the forward graph computes `y = a * a`. What is the gradient contribution to `a`, given the incoming gradient g of y?"
  options: ["g * a", "2 * g * a", "g", "a * a"]
  answer: B
  solution: |
    1. The multiplication node has two inputs, both `a`, and contributes `g * (other input)` to each.
    2. That is `g * a` for the first input and `g * a` for the second.
    3. Both go to the same variable `a`, so they are **summed**: `2 * g * a`, option B, matching d(a^2)/da = 2a.
    4. A forgets the second use, which is the classic bug of overwriting instead of accumulating gradients.
- q: "Why do ML compilers search for schedules instead of deriving the best one analytically? Select all that apply."
  type: multi
  options: ["The space of tile sizes, orders and vector widths is enormous", "Real hardware performance depends on caches, memory systems and instruction details that are hard to model exactly", "Schedules can change the results, so they must be tested", "A learned or analytical cost model can rank candidates cheaply, so only a few need to be measured"]
  answer: [A, B, D]
  solution: |
    1. A and B are why analytical derivation fails: too many choices and too complex a machine.
    2. D is how search becomes affordable: cost models filter candidates before measurement.
    3. C is false: legal schedules preserve the algorithm's values by construction; search is about speed, not correctness.
:::

## Exercises

:::exercise [easy] Broadcasting shapes
Write `broadcast_shape(a, b)` for two shapes given as tuples, following NumPy's rule: align on the
right, missing leading dimensions count as 1, each pair must be equal or contain a 1, and the result
takes the larger. Raise `ValueError` when the shapes are incompatible.

```python starter
def broadcast_shape(a, b):
    # your code here
    pass
```

```python tests
import numpy as np
assert broadcast_shape((4, 5), (5,)) == (4, 5)
assert broadcast_shape((8, 1, 6), (7, 1)) == (8, 7, 6)
assert broadcast_shape((), (3, 2)) == (3, 2)
assert broadcast_shape((1,), (1,)) == (1,)
try:
    broadcast_shape((4, 5), (4,)); assert False, "should raise"
except ValueError:
    pass
for a, b in [((2, 1, 3), (5, 1)), ((1, 4), (3, 1)), ((6,), (2, 6))]:
    assert broadcast_shape(a, b) == np.broadcast_shapes(a, b)
```

:::solution
```python
def broadcast_shape(a, b):
    n = max(len(a), len(b))
    a = (1,) * (n - len(a)) + tuple(a)
    b = (1,) * (n - len(b)) + tuple(b)
    out = []
    for x, y in zip(a, b):
        if x != y and x != 1 and y != 1:
            raise ValueError(f"cannot broadcast {a} with {b}")
        out.append(max(x, y))
    return tuple(out)
```
Padding the shorter shape with leading ones is the whole trick: a vector of shape `(5,)` acts like a
`(1, 5)` row. `max` works because when the sizes differ one of them is 1. Shape inference of this
kind runs at trace time, so a shape error appears before any kernel is launched, and the compiler
knows the size of every buffer in advance.
:::
:::

:::exercise [easy] Traffic of an elementwise chain
Write `traffic(n, k, fused, bytes_per=4)`: the bytes moved by a chain of `k` unary elementwise
operations on a tensor of `n` elements, where each unfused operation reads its input and writes its
output, and the fused version reads the input once and writes the final output once.

```python starter
def traffic(n, k, fused, bytes_per=4):
    # your code here
    pass
```

```python tests
assert traffic(10**6, 3, fused=False) == 24 * 10**6
assert traffic(10**6, 3, fused=True) == 8 * 10**6
assert traffic(1000, 1, fused=False) == traffic(1000, 1, fused=True), "one op: nothing to fuse"
assert traffic(1000, 5, fused=False, bytes_per=2) == 20000
```

:::solution
```python
def traffic(n, k, fused, bytes_per=4):
    tensors = 2 if fused else 2 * k
    return tensors * n * bytes_per
```
Unfused, each of the `k` kernels moves two tensors; fused, the chain moves two tensors in total, so
fusion divides traffic by `k`. Since such kernels are memory-bound, the run time falls by nearly the
same factor. This is the simplest version of the model the lesson's tracing example computed for a
whole layer.
:::
:::

:::exercise [medium] Grouping elementwise operators
A graph is a list of nodes `(name, op, inputs)` in topological order. Write
`fusion_groups(graph, elementwise)` that groups nodes into kernels: walk the nodes in order; an
elementwise node joins the group of an input when that input is elementwise, belongs to a group
that is still open, and is used by exactly one node (this one, counted once even if it uses the input twice); otherwise it starts a new group.
Every non-elementwise node forms a group of its own. Return the list of groups (lists of names) in
the order they were started.

```python starter
def fusion_groups(graph, elementwise):
    # your code here
    pass
```

```python tests
EW = {"add", "mul", "relu", "exp"}
g = [("x", "input", []), ("w", "input", []), ("h", "matmul", ["x", "w"]),
     ("a", "add", ["h", "x"]), ("b", "relu", ["a"]), ("c", "mul", ["b", "b"]),
     ("d", "exp", ["c"])]
assert fusion_groups(g, EW) == [["x"], ["w"], ["h"], ["a", "b", "c", "d"]]
shared = [("x", "input", []), ("a", "exp", ["x"]), ("b", "relu", ["a"]), ("c", "add", ["a", "b"])]
assert fusion_groups(shared, EW) == [["x"], ["a"], ["b", "c"]], \
    "a has two users, so it is not fused into them (no recomputation)"
assert fusion_groups([("x", "input", []), ("s", "sum", ["x"]), ("e", "exp", ["s"])], EW) == \
    [["x"], ["s"], ["e"]]
```

:::hint
Count the users of each node first (a node that uses the same input twice, like `b * b`, is one
user). Keep `group_of[name]` (an index into the list of groups). For an
elementwise node, look through its inputs for one that is elementwise and has exactly one user; if
found, append to that input's group, else start a new one. Here "still open" is automatic, because
an input with a single user can only be continued by that user.
:::

:::solution
```python
def fusion_groups(graph, elementwise):
    users = {name: 0 for name, _, _ in graph}
    kind = {name: op for name, op, _ in graph}
    for _, _, ins in graph:
        for i in set(ins):                 # count each using node once
            users[i] += 1
    groups, group_of = [], {}
    for name, op, ins in graph:
        target = None
        if op in elementwise:
            for i in ins:
                if kind[i] in elementwise and users[i] == 1:
                    target = group_of[i]
                    break
        if target is None:
            groups.append([name])
            group_of[name] = len(groups) - 1
        else:
            groups[target].append(name)
            group_of[name] = target
    return groups
```
The single-user condition is the conservative rule that never recomputes anything: if `a` were fused
into both `b` and `c`, its value would be computed twice. Real compilers relax it when the producer
is cheap (an exponential may be worth recomputing to avoid writing a whole tensor to memory), and
they also fuse elementwise consumers into a preceding matmul as an epilogue, which this simple rule
leaves as separate groups.
:::
:::

:::exercise [medium] Quantised dot products
Write `quantise(t)` returning `(q, scale)` for symmetric per-tensor int8 quantisation as in the
lesson (`scale = max |t| / 127`, `q = round(t / scale)` clipped to [-127, 127], as `np.int8`; if `t`
is all zeros, use `scale = 1.0`), and `qmatmul(x, w)` that quantises both, multiplies the integer
matrices with `int32` accumulation, and returns the dequantised float result.

```python starter
import numpy as np

def quantise(t):
    # your code here
    pass

def qmatmul(x, w):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
x = rng.standard_normal((16, 64)).astype(np.float32)
w = rng.standard_normal((64, 8)).astype(np.float32)
q, s = quantise(x)
assert q.dtype == np.int8 and np.abs(q).max() == 127
assert np.abs(q * s - x).max() <= s / 2 + 1e-6, "rounding error is at most half a step"
y = qmatmul(x, w)
ref = x @ w
assert np.abs(y - ref).max() / np.abs(ref).max() < 0.03
z, sz = quantise(np.zeros(4))
assert sz == 1.0 and not z.any()
```

:::hint
For the matmul, convert both integer arrays with `.astype(np.int32)` before multiplying; the product
of int8 arrays would overflow. The scale of the result is the product of the two scales.
:::

:::solution
```python
import numpy as np

def quantise(t):
    m = np.abs(t).max()
    scale = float(m) / 127 if m > 0 else 1.0
    q = np.clip(np.round(t / scale), -127, 127).astype(np.int8)
    return q, scale

def qmatmul(x, w):
    qx, sx = quantise(x)
    qw, sw = quantise(w)
    acc = qx.astype(np.int32) @ qw.astype(np.int32)
    return acc * (sx * sw)
```
Since $x \approx s_x q_x$ and $w \approx s_w q_w$, their product is $x w \approx s_x s_w (q_x q_w)$: all
the inner-loop arithmetic is on small integers, and the floats appear only in one multiplication per
output. Each quantised value is off by at most half a step (`scale / 2`), and the errors of many
products partly cancel in the sum, which is why the relative error stays near one percent. Using
-127 rather than -128 keeps the range symmetric, so negating a value never overflows.
:::
:::

:::exercise [hard] Reverse-mode differentiation
Write `backward(graph, env, out)` for a graph of nodes `(name, op, inputs)` with ops `"input"`,
`"add"`, `"mul"` (elementwise, same shapes), `"matmul"`, `"relu"` and `"sum"` (of all elements). `env`
holds the forward value of every node. Return a dict of gradients of `out` (a scalar) with respect to
every node that `out` depends on. Values used several times must accumulate.

```python starter
import numpy as np

def backward(graph, env, out):
    grad = {out: np.ones_like(env[out])}
    # your code here
    return grad
```

```python tests
import numpy as np
def forward(graph, env):
    env = dict(env)
    for name, op, ins in graph:
        v = [env[i] for i in ins]
        if op == "matmul": env[name] = v[0] @ v[1]
        elif op == "add": env[name] = v[0] + v[1]
        elif op == "mul": env[name] = v[0] * v[1]
        elif op == "relu": env[name] = np.maximum(v[0], 0)
        elif op == "sum": env[name] = v[0].sum()
    return env
g = [("x", "input", []), ("W", "input", []), ("h", "matmul", ["x", "W"]),
     ("r", "relu", ["h"]), ("p", "mul", ["r", "h"]), ("q", "add", ["p", "h"]), ("L", "sum", ["q"])]
rng = np.random.default_rng(2)
env0 = {"x": rng.standard_normal((3, 4)), "W": rng.standard_normal((4, 2))}
vals = forward(g, env0)
gr = backward(g, vals, "L")
for p in ("x", "W"):
    num = np.zeros_like(env0[p])
    for idx in np.ndindex(env0[p].shape):
        e = {k: v.copy() for k, v in env0.items()}; e[p][idx] += 1e-6
        num[idx] = (forward(g, e)["L"] - vals["L"]) / 1e-6
    assert np.allclose(num, gr[p], atol=1e-4), p
sq = [("a", "input", []), ("y", "mul", ["a", "a"]), ("L", "sum", ["y"])]
v = forward(sq, {"a": np.array([3.0, -2.0])})
assert np.allclose(backward(sq, v, "L")["a"], [6.0, -4.0]), "a used twice: contributions add"
```

:::hint
Walk `reversed(graph)`. Skip nodes with no gradient yet (they do not affect `out`) and inputs. For
each node, compute the contribution to each input: matmul `g @ B.T` and `A.T @ g`; add `g` and `g`;
mul `g * other`; relu `g * (input > 0)`; sum `g * ones`. Add each into `grad[input]`, creating it if
absent.
:::

:::solution
```python
import numpy as np

def backward(graph, env, out):
    grad = {out: np.ones_like(env[out])}
    for name, op, ins in reversed(graph):
        if name not in grad or op == "input":
            continue
        g = grad[name]
        v = [env[i] for i in ins]
        if op == "matmul":
            contrib = [g @ v[1].T, v[0].T @ g]
        elif op == "add":
            contrib = [g, g]
        elif op == "mul":
            contrib = [g * v[1], g * v[0]]
        elif op == "relu":
            contrib = [g * (v[0] > 0)]
        elif op == "sum":
            contrib = [g * np.ones_like(v[0])]
        for i, c in zip(ins, contrib):
            grad[i] = grad[i] + c if i in grad else c
    return grad
```
Processing in reverse topological order guarantees that when a node is reached, every use of it has
already contributed, so its gradient is complete. That is the whole correctness argument of reverse
mode. In the test graph, `h` is used three times (by `relu`, `mul` and `add`), and the finite-difference
check only passes if all three contributions are summed. Each rule is a vector-Jacobian product that
never forms a Jacobian: for `matmul`, the Jacobian would have $(3 \cdot 2) \times (4 \cdot 2)$
entries, but `v[0].T @ g` computes its product with `g` directly.
:::
:::

:::exercise [hard] A tiled schedule for the blur
Implement the tiled schedule of the two-stage blur for an image `inp` of shape `(H + 2, W + 2)`
(one border pixel on each side), with square tiles of size `T` that divide `H` and `W`. For each
output tile, compute the needed values of `bx` into a buffer of shape `(T + 2, T)` and then the
tile of `out`. Return `(out, evaluations)` where `evaluations` counts computed `bx` values.

```python starter
import numpy as np

def blur_tiled(inp, T):
    H, W = inp.shape[0] - 2, inp.shape[1] - 2
    out, evaluations = np.zeros((H, W)), 0
    # your code here
    return out, evaluations
```

```python tests
import numpy as np
def blur_reference(inp):
    bx = (inp[:, :-2] + inp[:, 1:-1] + inp[:, 2:]) / 3
    return (bx[:-2] + bx[1:-1] + bx[2:]) / 3
rng = np.random.default_rng(4)
for H, W, T in [(8, 8, 4), (12, 6, 3), (16, 16, 16), (6, 6, 1)]:
    inp = rng.random((H + 2, W + 2))
    out, ev = blur_tiled(inp, T)
    assert out.shape == (H, W) and np.allclose(out, blur_reference(inp)), (H, W, T)
    assert ev == (H // T) * (W // T) * (T + 2) * T, "each tile computes T + 2 rows of T values"
```

:::hint
Loop over tile corners `ty in range(0, H, T)` and `tx in range(0, W, T)` in output coordinates.
Output pixel `(y, x)` uses `bx` at input rows `y`, `y + 1`, `y + 2` (thanks to the border) and input
column `x + 1`. So for a tile, the buffer row `r` corresponds to input row `ty + r` for
`r in range(T + 2)`, and buffer column `c` to input column `tx + c + 1`.
:::

:::solution
```python
import numpy as np

def blur_tiled(inp, T):
    H, W = inp.shape[0] - 2, inp.shape[1] - 2
    out, evaluations = np.zeros((H, W)), 0
    for ty in range(0, H, T):
        for tx in range(0, W, T):
            buf = np.zeros((T + 2, T))
            for r in range(T + 2):
                y = ty + r
                for c in range(T):
                    x = tx + c + 1
                    buf[r, c] = (inp[y, x - 1] + inp[y, x] + inp[y, x + 1]) / 3
                    evaluations += 1
            out[ty:ty + T, tx:tx + T] = (buf[:-2] + buf[1:-1] + buf[2:]) / 3
    return out, evaluations
```
Each tile needs `bx` for its `T` rows plus one row above and one below: `(T + 2) * T` values, so the
recomputation factor is $(T + 2)/T$: 3 for `T = 1` (the inline schedule in disguise) and close to 1
for large tiles, which in turn need bigger buffers. The test with `T = 16` on a 16 by 16 image is the
root schedule's work count with a tile-sized buffer. Choosing `T` is exactly the kind of decision
the lesson's autotuner makes, by trying candidates against a model of the machine.
:::
:::

:::summary
- ML models are **dataflow graphs** of tensor operators; frameworks capture them by **tracing**
  (with guards for shapes and control flow), and **shape inference** with **broadcasting** sizes
  every buffer in advance.
- Most operators are **memory-bound** (the **roofline** model); **operator fusion** keeps
  intermediates on chip and cuts memory traffic, limited by recomputation and on-chip capacity.
- **Halide** and **TVM** separate the **algorithm** from the **schedule**; schedules trade
  **parallelism**, **locality** and **redundant work** (inline, root, tiled with `compute_at`), and
  **Triton** programs GPUs at the level of tiles.
- Schedules are found by **autotuning** and search guided by **cost models**, analytical or learned
  (AutoTVM, Ansor, Halide's autoscheduler).
- **Reverse-mode automatic differentiation** is a graph transformation applying vector-Jacobian
  products in reverse order, with gradient accumulation and rematerialisation to save memory.
- **Quantisation** and low-precision formats cut traffic further; compilers insert and fold
  quantise/dequantise operators. The whole stack lowers progressively from graph IRs (HLO/StableHLO,
  FX, Relay) through loop IRs to LLVM and accelerator code.
:::
