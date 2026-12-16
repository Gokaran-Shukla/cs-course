---
title: "GPUs"
minutes: 120
objectives:
  - "Contrast SIMD vector units with the GPU's SIMT model of grids, blocks, warps and streaming multiprocessors"
  - "Explain how GPUs hide memory latency with massive multithreading, and compute the parallelism needed"
  - "Measure the cost of branch divergence with a masked SIMT executor"
  - "Count memory transactions for coalesced and uncoalesced accesses, and shared-memory bank conflicts"
  - "Use the roofline model to decide whether a kernel is compute-bound or memory-bound, and how to improve it"
---

A large language model answers a question by doing, for every word it writes, tens of billions of
multiply-adds. A fast laptop core, with its out-of-order window, its branch predictor and its eight-wide
issue from lessons 1 to 3, does a few dozen floating-point operations per cycle. A data-centre GPU does
tens of thousands. It gets there by throwing away almost everything this module has praised so far: no
big out-of-order window, simple branch handling, small caches per thread. Instead it spends its
transistors on arithmetic units and on keeping tens of thousands of threads ready to run. This lesson
explains how that machine works, why it is fast on some programs and hopeless on others, and how to tell
which is which before you write a line of code.

## Data-level parallelism: SIMD and vectors

Lessons 1 to 4 found parallelism between instructions and between threads. Many programs have a third
kind: the *same* operation applied to many data elements, as in `y[i] = a * x[i] + y[i]` for a million
values of `i`. This is **data-level parallelism** (**DLP**).

CPUs exploit it with **SIMD** (single instruction, multiple data) instructions, which operate on short
vectors packed into wide registers:

| Extension | Register width | 32-bit floats per instruction |
|---|---|---|
| x86 SSE | 128 bits | 4 |
| x86 AVX2 | 256 bits | 8 |
| x86 AVX-512 | 512 bits | 16 |
| Arm Neon | 128 bits | 4 |
| Arm SVE, RISC-V V | implementation chooses (128 to 2048 bits) | 4 to 64 |

One SIMD instruction does the work of 8 or 16 scalar ones, with one fetch, one decode and one entry in
the ROB. The cost is programmability: someone (the compiler's **auto-vectoriser**, or you, with
intrinsics) must arrange the data in packed vectors and handle the leftover elements and the `if`
statements, typically with **mask registers** that switch individual lanes on and off. Arm's SVE and
RISC-V's V extension are **vector-length agnostic**: the same binary runs on hardware with any vector
width, an idea inherited from the Cray vector supercomputers of the 1970s.

## The GPU execution model

A GPU takes data parallelism much further and exposes it differently. In CUDA (NVIDIA) and its
relatives (AMD's HIP, the cross-vendor OpenCL and SYCL), you write a **kernel**: a function that one
thread runs, using its thread index to decide which element to work on.

```c
__global__ void saxpy(int n, float a, const float *x, float *y) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;   // this thread's element
    if (i < n) y[i] = a * x[i] + y[i];
}
// launch: enough blocks of 256 threads to cover n elements
saxpy<<<(n + 255) / 256, 256>>>(n, 2.0f, x, y);
```

The launch creates a **grid** of **thread blocks**, each of up to 1,024 threads. The hardware maps them
like this:

* The GPU consists of many **streaming multiprocessors** (**SMs**; AMD calls them compute units),
  each with its own arithmetic units, a large **register file**, a scratchpad called **shared memory**
  and an L1 cache. A big data-centre GPU has over a hundred SMs.
* Each block runs entirely on one SM; an SM can hold several blocks at once. Threads in a block can
  synchronise (`__syncthreads()`) and communicate through the SM's shared memory.
* Inside an SM, threads are grouped into **warps** of 32 consecutive threads (AMD's **wavefronts** are
  64 or 32). A warp is the unit of scheduling: each cycle a **warp scheduler** picks a warp that is
  ready and issues *one instruction for all 32 of its threads* at once.

This is **SIMT** (single instruction, multiple threads): you program individual threads with their own
control flow, and the hardware executes them 32 at a time in lockstep, like a 32-wide SIMD unit whose
lanes are threads. When all 32 threads of a warp agree on the path through the program, SIMT is as
efficient as SIMD. When they disagree, the next sections show the price.

| | Multicore CPU | GPU |
|---|---|---|
| Goal | low latency for a few threads | high throughput for very many threads |
| Cores | a few to a few dozen, each out of order | about a hundred SMs, each running many warps in order |
| Threads in flight | 1-2 per core | up to a couple of thousand per SM |
| Latency tolerance | big caches, prefetching, out-of-order windows | switch to another warp |
| Branches | predicted and speculated | executed in lockstep under masks |
| Memory | DDR, about 100 GB/s, large caches | HBM, several TB/s, small caches per thread |

## Hiding latency with threads

A GPU's main memory is high-bandwidth memory (**HBM**) stacked next to the chip, and a load still
takes several hundred cycles. A GPU core does not try to avoid that wait with a deep out-of-order
window. It simply **switches warps**: when a warp issues a load, it stops until the data arrives, and
the scheduler issues from another warp that is ready. Each warp keeps its registers in the SM's huge
register file (256 KB per SM on recent NVIDIA designs, more than a CPU core's L1 cache), so switching
costs nothing: there is no state to save.

How many warps are needed? Little's law again. If each warp can issue $k$ instructions of independent
work before it needs the result of a load of latency $L$ cycles, then one warp keeps the scheduler busy
for $k$ cycles out of every $k + L$, and you need about

$$ \text{warps per scheduler} \approx \frac{L + k}{k} $$

to always have one ready. With $L = 400$ and $k = 10$, that is about 41 warps per scheduler; an SM with
four schedulers wants over 160 warps, more than the hardware maximum (64 warps per SM on recent NVIDIA
GPUs). So programmers also increase $k$, giving each thread several independent loads (ILP inside each
thread, as in lesson 1). The fraction of the maximum warps that are actually resident is called
**occupancy**; it is limited by the registers and shared memory each block uses.

The same law applies to the whole memory system: to keep 3 TB/s flowing with 500 ns latency, about
$3 \times 10^{12} \times 500 \times 10^{-9} = 1.5$ MB of loads must be in flight at once. No CPU core
can have that many outstanding misses; a GPU with a hundred thousand resident threads can.

## Branch divergence

Because a warp issues one instruction for all its threads, an `if` whose condition differs between
threads of the same warp cannot be executed as a jump. Instead the warp executes **both** sides, one
after the other, with an **active mask** that disables the threads not on that side; then the threads
**reconverge** and continue together. This is **branch divergence**. Hardware tracks the masks with a
**SIMT stack** (or, on recent NVIDIA GPUs, per-thread program counters with a convergence optimiser),
but the cost model is the same: a warp pays for every path any of its threads takes.

The executor below runs a tiny structured program for one warp. A program is a list of nodes:
`("op", name)` is one instruction; `("if", cond, then_part, else_part)` runs each side only if some
active thread wants it, with the mask narrowed. It counts **issue slots** (warp instructions) and
**active lanes**, and reports the **SIMD efficiency**: the fraction of lane-slots doing useful work.

```python run
WARP = 32

def run_warp(program, mask, stats):
    """Execute a structured program for one warp; mask is the set of active lane ids."""
    for node in program:
        if node[0] == "op":
            stats["issued"] += 1
            stats["active"] += len(mask)
        elif node[0] == "if":
            _, cond, then_part, else_part = node
            taken = {t for t in mask if cond(t)}
            if taken:                                  # some lanes go this way
                run_warp(then_part, taken, stats)
            if mask - taken:                           # some lanes go the other way
                run_warp(else_part, mask - taken, stats)
            # reconvergence: all lanes in `mask` continue together after the if

def efficiency(program, n_threads=WARP * 4):
    stats = {"issued": 0, "active": 0}
    for w in range(0, n_threads, WARP):
        run_warp(program, set(range(w, w + WARP)), stats)
    return stats["issued"], stats["active"] / (stats["issued"] * WARP)

body = [("op", f"work{k}") for k in range(10)]      # 10 instructions
other = [("op", f"alt{k}") for k in range(10)]
kernels = {
    "no branch":             [("op", "load")] + body + [("op", "store")],
    "if (tid % 2 == 0)":     [("op", "load"), ("if", lambda t: t % 2 == 0, body, other), ("op", "store")],
    "if (tid < 16 in warp)": [("op", "load"), ("if", lambda t: t % 32 < 16, body, other), ("op", "store")],
    "if (warp id even)":     [("op", "load"), ("if", lambda t: (t // 32) % 2 == 0, body, other), ("op", "store")],
    "if (tid % 32 == 0)":    [("op", "load"), ("if", lambda t: t % 32 == 0, body, []), ("op", "store")],
}
for name, prog in kernels.items():
    issued, eff = efficiency(prog)
    print(f"{name:24} {issued:4} warp instructions for 4 warps, SIMD efficiency {eff:6.1%}")
```

* With a divergent `if`/`else` of equal length, each warp issues both sides: 22 instructions instead of
  12, and half the lanes idle during each side. It does not matter *how* the threads split (odd and even,
  or first and second half): any split inside a warp costs the same.
* When the condition is **warp-uniform** (all threads in a warp agree, like `warp id even`), there is no
  divergence at all: different warps take different paths at no cost.
* A branch that only one thread in 32 takes is cheap in issue slots, but while it runs, 31 lanes idle.

The design lesson: arrange data and work so that threads in the same warp take the same path, for
example by sorting work items by type before launching, or by assigning a whole warp to each work item.

:::example Divergence in a particle simulation
**Problem.** A kernel updates particles: "fast" particles need a 40-instruction update, "slow" ones a
10-instruction update, and 25% of particles are fast, scattered at random through the array. What is the
SIMD efficiency, and what happens if the particles are first sorted so that fast ones are contiguous?

**Plan.** Model each warp's branch with the executor: if any lane in the warp is fast, the warp pays 40
instructions; if any is slow, it pays 10. Compare a random layout with a sorted one.

**Solve.**

```python run
import random

WARP = 32

def run_warp(program, mask, stats):
    for node in program:
        if node[0] == "op":
            stats["issued"] += 1
            stats["active"] += len(mask)
        elif node[0] == "if":
            _, cond, then_part, else_part = node
            taken = {t for t in mask if cond(t)}
            if taken:
                run_warp(then_part, taken, stats)
            if mask - taken:
                run_warp(else_part, mask - taken, stats)

def run_kernel(program, n_threads):
    stats = {"issued": 0, "active": 0}
    for w in range(0, n_threads, WARP):
        run_warp(program, set(range(w, w + WARP)), stats)
    return stats["issued"], stats["active"] / (stats["issued"] * WARP)

rng = random.Random(0)
n = 32 * 256
fast = [rng.random() < 0.25 for _ in range(n)]
fast_update = [("op", "f")] * 40
slow_update = [("op", "s")] * 10

for name, flags in (("random order", fast), ("sorted, fast first", sorted(fast, reverse=True))):
    prog = [("if", lambda t, f=flags: f[t], fast_update, slow_update)]
    issued, eff = run_kernel(prog, n)
    print(f"{name:20}: {issued:6} warp instructions, SIMD efficiency {eff:.1%}")

n_fast = sum(fast)
print("ideal if every warp were uniform:", round((n_fast * 40 + (n - n_fast) * 10) / WARP))
```

1. Random order: with 25% fast particles, the chance that a warp of 32 has no fast particle at all is
   $0.75^{32} \approx 0.01\%$, so essentially every warp pays $40 + 10 = 50$ instructions. Useful work per
   lane averages $0.25 \times 40 + 0.75 \times 10 = 17.5$, so efficiency is $17.5 / 50 = 35\%$.
2. Sorted: almost every warp is uniform, paying 40 or 10. Only the one warp straddling the boundary
   diverges. Efficiency is close to 100% and the instruction count drops by almost a factor of 3.

**Check.** The sorted count is within one warp's worth (50 instructions) of the ideal. Sorting costs time too, so
in practice it pays when the update is expensive or the sort is reused for several steps, as in
molecular dynamics codes that periodically reorder particles by cell.
:::

## Memory coalescing and shared memory

When a warp executes a load, its 32 threads present 32 addresses at once. The memory system serves them
in units of 32-byte **sectors** (grouped into 128-byte cache lines). If the 32 addresses fall in a few
consecutive sectors, the request is **coalesced** into a few transactions; if they are scattered, the
warp needs up to 32 separate transactions, each fetching 32 bytes to use only 4.

```python run
def sectors(addresses, sector=32):
    """Number of distinct sectors a warp's addresses touch."""
    return len({a // sector for a in addresses})

def report(name, addrs, size=4):
    s = sectors(addrs)
    useful = len(set(addrs)) * size            # distinct words actually needed
    print(f"{name:28} {s:3} sectors, {s * 32:5} bytes moved for {useful} useful: "
          f"efficiency {useful / (s * 32):6.1%}")

import random
rng = random.Random(1)
warp = range(32)
report("x[i] (unit stride)", [4 * t for t in warp])
report("x[i + 1] (misaligned)", [4 * (t + 1) for t in warp])
report("x[2*i] (stride 2)", [8 * t for t in warp])
report("x[32*i] (stride 32, columns)", [128 * t for t in warp])
report("x[idx[i]] (random gather)", [4 * rng.randrange(1 << 20) for t in warp])
report("x[0] (all the same)", [0 for t in warp])
```

Consecutive threads reading consecutive 4-byte words is the ideal: 4 sectors for 128 useful bytes. A
stride of 32 floats (reading a column of a row-major matrix) uses one word in every sector it fetches:
12.5% efficiency, and an eighth of the memory bandwidth. Structure your data so that **thread $i$
accesses element $i$**: for an array of structures, this often means switching to a **structure of
arrays**.

When a kernel must access data in a non-coalesced pattern, it can stage it through **shared memory**, a
software-managed scratchpad of up to a couple of hundred kilobytes per SM, with latency close to a
register. Shared memory is split into 32 **banks**, each 4 bytes wide; successive 4-byte words go to
successive banks. A warp's access completes in one cycle if all 32 threads hit different banks (or the
same word, which is broadcast). If $k$ threads hit *different words* in the same bank, the access is
serialised into $k$ steps: a **$k$-way bank conflict**. The classic case is reading a column of a
32 × 32 tile of floats: all 32 elements lie in the same bank. **Padding** each row to 33 floats shifts
each row by one bank and removes the conflict; an exercise asks you to verify it.

## The roofline model

Is a kernel limited by arithmetic or by memory? The **roofline model** (Samuel Williams, Andrew
Waterman and David Patterson, 2009) answers with one number per kernel, its **arithmetic intensity**:

$$ I = \frac{\text{floating-point operations}}{\text{bytes moved to and from main memory}}
   \quad [\text{FLOP/byte}]. $$

A machine with peak compute $P$ (FLOP/s) and memory bandwidth $B$ (bytes/s) can then run the kernel at
best at

$$ \text{attainable} = \min(P,\; I \times B). $$

Plotted on log-log axes, this is a sloped "roof" (memory-bound region) meeting a flat one
(compute-bound) at the **ridge point** $I^* = P / B$. Kernels left of the ridge are **memory-bound**:
only reducing traffic (reusing data in caches or shared memory, using smaller data types) helps. Kernels
right of it are **compute-bound**: only better use of the arithmetic units helps.

```python run
import matplotlib.pyplot as plt
import numpy as np

machines = {"CPU (2 TFLOP/s, 100 GB/s)": (2e12, 100e9),
            "GPU (50 TFLOP/s, 2 TB/s)": (50e12, 2e12)}
kernels = {"SAXPY y=ax+y": 2 / 12,                 # 2 FLOPs, read x and y, write y: 12 bytes
           "dot product": 2 / 8,
           "naive matmul": 2 / 8,                  # 2 FLOPs per 2 floats loaded
           "stencil 7-point": 8 / 8,
           "tiled matmul (T=32)": 2 * 32 / 8,
           "large dense matmul": 100}

I = np.logspace(-2, 3, 200)
fig, ax = plt.subplots(figsize=(7, 4.5))
for name, (P, B) in machines.items():
    ax.loglog(I, np.minimum(P, I * B) / 1e12, label=f"{name}, ridge {P / B:.0f} FLOP/B")
for k, (name, ai) in enumerate(kernels.items()):
    ax.axvline(ai, color="grey", lw=0.6, ls=":")
    ax.text(ai * 1.05, 0.02 * 2.2 ** k, name, fontsize=8, rotation=0)
ax.set_xlabel("arithmetic intensity (FLOP/byte)")
ax.set_ylabel("attainable TFLOP/s")
ax.set_title("Roofline model")
ax.legend(fontsize=8, loc="lower right")
plt.tight_layout()
plt.show()

P, B = machines["GPU (50 TFLOP/s, 2 TB/s)"]
for name, ai in kernels.items():
    att = min(P, ai * B)
    bound = "memory-bound" if ai * B < P else "compute-bound"
    print(f"{name:20} I = {ai:7.2f} FLOP/B -> {att / 1e12:6.2f} TFLOP/s on the GPU ({bound})")
```

SAXPY reaches only 0.33 TFLOP/s of a 50 TFLOP/s GPU: it is completely memory-bound, and the GPU's
advantage over the CPU is its 20× bandwidth, not its 25× compute. Dense matrix multiplication, which
can reuse each loaded value many times, is the opposite: compute-bound and able to use all the
arithmetic. This is why GPUs (and the accelerators of the next lesson) are so good at neural networks,
whose core is matrix multiplication.

:::example Why tiling turns matrix multiplication compute-bound
**Problem.** Multiply two $N \times N$ single-precision matrices ($N = 4096$) on the GPU above. A naive
kernel gives each thread one element of $C$ and has it read a row of $A$ and a column of $B$ from main
memory. A tiled kernel has each block load $T \times T$ tiles of $A$ and $B$ into shared memory, and every
thread of the block reuses them. Compare the arithmetic intensities and attainable performance.

**Plan.** Count FLOPs ($2N^3$: a multiply and an add per term) and bytes from main memory, assuming no
help from caches in the naive kernel.

**Solve.**

1. Naive: each of the $N^2$ outputs reads $2N$ floats: $8N^3$ bytes. $I = 2N^3 / 8N^3 = 0.25$ FLOP/byte.
   Attainable: $0.25 \times 2\,\text{TB/s} = 0.5$ TFLOP/s, 1% of peak.
2. Tiled: each block computes a $T \times T$ tile of $C$, loading $N/T$ pairs of $T \times T$ tiles:
   $2TN$ floats per block, $(N/T)^2$ blocks, so $2N^3/T$ floats $= 8N^3/T$ bytes. $I = T/4$.
3. With $T = 32$: $I = 8$ FLOP/byte, attainable 16 TFLOP/s. With register tiling on top (each thread
   computing a small block of outputs, as libraries like cuBLAS and CUTLASS do), the effective $T$ grows
   further and the kernel crosses the ridge point of 25 FLOP/byte.

**Check.** Tiling does not change the number of FLOPs at all, only the traffic, by a factor of $T$. This
is the same blocking idea that sys-240 used to improve cache hit rates, applied to a software-managed
memory. The limit on $T$ is the shared memory per block: two $T \times T$ float tiles need $8T^2$ bytes,
8 KB for $T = 32$. One of the exercises chooses the tile size automatically.
:::

:::warning Common mistakes
1. **Thinking GPU threads are like CPU threads.** A GPU thread is a SIMD lane with its own registers.
   32 of them execute in lockstep; divergence inside a warp serialises the paths.
2. **Counting divergence per thread instead of per warp.** A condition that splits warps costs both
   paths; one that is uniform within each warp costs nothing, however much different warps differ.
3. **Using too few threads.** A GPU hides latency only with many resident warps. A kernel launched
   with a few hundred threads leaves most of the machine idle and every load exposed.
4. **Ignoring the memory access pattern.** Strided and random accesses waste most of each sector
   fetched. Make consecutive threads access consecutive addresses.
5. **Forgetting shared-memory bank conflicts.** Column access to a 32-wide tile is a 32-way conflict;
   pad the rows.
6. **Optimising the arithmetic of a memory-bound kernel.** Check the roofline first: if intensity is
   below the ridge, faster arithmetic changes nothing; reduce traffic instead.
:::

:::quiz Quick check
- q: "A kernel does `if (threadIdx.x % 2 == 0) A(); else B();` where `A` and `B` each take 20 instructions. Relative to a branch-free kernel doing 20 instructions, roughly how many warp instructions does each warp issue for this part?"
  options: ["The same (20)", "Twice as many (40)", "32 times as many", "Half as many (10)"]
  answer: B
  solution: |
    1. Every warp contains both even and odd threads, so every warp diverges.
    2. The warp executes A with the odd lanes masked off, then B with the even lanes masked off: 20 + 20 = 40 instructions.
    3. Divergence serialises paths, not threads, so C is wrong; D would need fewer instructions than the work itself.
- q: "Which access patterns by a warp's 32 threads (thread `t`, 4-byte floats) are fully coalesced into 4 sectors of 32 bytes? Select all that apply."
  type: multi
  options: ["`x[t]` with `x` aligned to 128 bytes", "`x[2 * t]`", "`x[31 - t]` with `x` aligned to 128 bytes", "`x[32 * t]`"]
  answer: [A, C]
  solution: |
    1. A: 32 consecutive floats are 128 bytes, exactly 4 aligned sectors.
    2. C: the same 32 addresses in reverse order; coalescing depends on which sectors are touched, not on the order of threads: 4 sectors.
    3. B touches 256 bytes, 8 sectors (half of each is wasted); D touches 32 different sectors.
- q: "A kernel has arithmetic intensity 2 FLOP/byte. It runs on a GPU with 40 TFLOP/s peak and 2 TB/s bandwidth. What is its attainable performance?"
  options: ["2 TFLOP/s", "4 TFLOP/s", "20 TFLOP/s", "40 TFLOP/s"]
  answer: B
  solution: |
    1. The ridge point is $40 / 2 = 20$ FLOP/byte, so a kernel at 2 FLOP/byte is memory-bound.
    2. Attainable $= \min(40, 2 \times 2) = 4$ TFLOP/s.
    3. A forgets the bandwidth factor, C misreads the ridge point, D ignores memory.
- q: "Why does a GPU need so many more threads than a CPU to run well?"
  options: ["Its arithmetic units are slower", "It hides memory latency by switching between ready warps instead of using large out-of-order windows and caches", "Each thread can only execute one instruction", "Threads cannot share memory"]
  answer: B
  solution: |
    1. A GPU core issues in order and has small caches per thread, so a load that goes to memory stalls its warp for hundreds of cycles.
    2. Other ready warps fill those cycles; by Little's law, enough warps must be resident to cover the latency.
    3. A, C and D are false: GPU arithmetic units are fast, threads run long programs, and blocks share on-chip memory.
:::

## Exercises

:::exercise [easy] The roofline
Write `intensity(flops, bytes_moved)`, `attainable(ai, peak, bandwidth)` and `ridge(peak, bandwidth)`,
and `bound(ai, peak, bandwidth)` returning `"memory"` if the kernel is strictly left of the ridge point
and `"compute"` otherwise.

```python starter
def intensity(flops, bytes_moved):
    pass

def attainable(ai, peak, bandwidth):
    pass

def ridge(peak, bandwidth):
    pass

def bound(ai, peak, bandwidth):
    pass
```

```python tests
assert abs(intensity(2, 12) - 1 / 6) < 1e-12
assert attainable(0.25, 50e12, 2e12) == 0.5e12
assert attainable(100, 50e12, 2e12) == 50e12
assert ridge(50e12, 2e12) == 25
assert bound(1, 50e12, 2e12) == "memory"
assert bound(25, 50e12, 2e12) == "compute"
assert bound(8, 2e12, 100e9) == "memory"
```

:::solution
```python
def intensity(flops, bytes_moved):
    return flops / bytes_moved

def attainable(ai, peak, bandwidth):
    return min(peak, ai * bandwidth)

def ridge(peak, bandwidth):
    return peak / bandwidth

def bound(ai, peak, bandwidth):
    return "memory" if ai < ridge(peak, bandwidth) else "compute"
```
The ridge point is the intensity at which the two limits meet. It has grown over the years, because peak
compute has grown faster than bandwidth: more and more kernels fall on the memory-bound side, which is
why so much modern optimisation is about data movement rather than arithmetic.
:::
:::

:::exercise [easy] Sizing a launch
Write `launch(n, block)` returning a dictionary with the number of blocks needed to give every one of
`n` elements its own thread (`"blocks"`), the number of warps per block (`"warps_per_block"`, rounding
up), the total threads launched (`"threads"`), and the number of threads that do nothing because
`i >= n` (`"idle"`).

```python starter
def launch(n, block):
    pass
```

```python tests
assert launch(1000, 256) == {"blocks": 4, "warps_per_block": 8, "threads": 1024, "idle": 24}
assert launch(1024, 256)["idle"] == 0
assert launch(1, 1024) == {"blocks": 1, "warps_per_block": 32, "threads": 1024, "idle": 1023}
assert launch(10**6, 100)["warps_per_block"] == 4, "a block of 100 threads still occupies 4 warps"
```

:::solution
```python
def launch(n, block):
    blocks = -(-n // block)                 # ceiling division
    threads = blocks * block
    return {"blocks": blocks,
            "warps_per_block": -(-block // 32),
            "threads": threads,
            "idle": threads - n}
```
`-(-n // block)` is integer ceiling division in Python, the equivalent of `(n + block - 1) / block` in
CUDA. A block size that is not a multiple of 32 wastes lanes in its last warp in *every* block (100
threads use 4 warps, 128 lanes), which is why block sizes are almost always multiples of 32, typically
128 or 256.
:::
:::

:::exercise [medium] Coalescing
Write `transactions(addresses, sector=32)` returning the number of distinct sectors touched by a warp's
byte addresses, and `efficiency(addresses, size=4, sector=32)` returning useful bytes (distinct
addresses × `size`) divided by bytes transferred. Then write `matrix_access(rows, cols, by_column)`
returning the 32 byte addresses read by threads `t = 0..31` from a row-major float matrix with `cols`
columns at address 0: thread `t` reads element `(0, t)` if `by_column` is false and `(t, 0)` if it is
true (assume `rows >= 32`).

```python starter
def transactions(addresses, sector=32):
    pass

def efficiency(addresses, size=4, sector=32):
    pass

def matrix_access(rows, cols, by_column):
    pass
```

```python tests
row = matrix_access(64, 64, False)
col = matrix_access(64, 64, True)
assert row[:3] == [0, 4, 8] and col[:3] == [0, 256, 512]
assert transactions(row) == 4 and transactions(col) == 32
assert efficiency(row) == 1.0
assert efficiency(col) == 0.125
assert transactions([0] * 32) == 1 and efficiency([0] * 32) == 0.125
assert transactions([4 * t + 4 for t in range(32)]) == 5, "misaligned by one element"
```

:::solution
```python
def transactions(addresses, sector=32):
    return len({a // sector for a in addresses})

def efficiency(addresses, size=4, sector=32):
    useful = len(set(addresses)) * size
    return useful / (transactions(addresses, sector) * sector)

def matrix_access(rows, cols, by_column):
    if by_column:
        return [4 * (t * cols) for t in range(32)]     # (t, 0): one per row
    return [4 * t for t in range(32)]                   # (0, t): consecutive
```
Walking along a row is perfectly coalesced; walking down a column touches one sector per thread and uses
4 of every 32 bytes. When an algorithm needs both directions (matrix transpose is the classic case), the
standard fix is to read a tile with coalesced row accesses into shared memory and write it out with
coalesced accesses in the other direction, which is where the next exercise's bank conflicts appear.
:::
:::

:::exercise [medium] Bank conflicts
Shared memory has 32 banks of 4-byte words; the bank of byte address `a` is `(a // 4) % 32`. A warp's
access costs as many steps as the largest number of *distinct words* requested in any single bank
(threads reading the same word share one broadcast). Write `conflict_degree(addresses)` and
`column_read(width)` returning the 32 byte addresses read when thread `t` reads element `(t, 0)` of a
float tile stored row-major with `width` floats per row. Show that padding a 32-wide tile to width 33
removes the conflict.

```python starter
def conflict_degree(addresses):
    pass

def column_read(width):
    pass
```

```python tests
assert conflict_degree([4 * t for t in range(32)]) == 1
assert conflict_degree([0] * 32) == 1, "one word, broadcast"
assert conflict_degree(column_read(32)) == 32
assert conflict_degree(column_read(33)) == 1
assert conflict_degree(column_read(34)) == 2
assert conflict_degree([8 * t for t in range(32)]) == 2, "stride-2 words: 2-way"
assert conflict_degree(column_read(64)) == 32
```

:::solution
```python
def conflict_degree(addresses):
    words_per_bank = {}
    for a in addresses:
        word = a // 4
        words_per_bank.setdefault(word % 32, set()).add(word)
    return max(len(w) for w in words_per_bank.values())

def column_read(width):
    return [4 * t * width for t in range(32)]
```
With width 32, element `(t, 0)` is word `32t`, always in bank 0: a 32-way conflict, so the read takes 32
steps instead of one. With width 33, it is word `33t`, in bank `t % 32`: all different. Any odd width
works, because an odd stride is coprime with 32 and so visits every bank once; an even width such as 34
makes pairs of threads collide. One float of padding per row costs 3% of the tile's memory and makes the
column read 32 times faster.
:::
:::

:::exercise [hard] Choosing a tile size
Using the traffic model of the worked example, write `matmul_bytes(n, tile=None)` (naive: $8n^3$ bytes
read plus $4n^2$ written; tiled: $8n^3/T$ read plus $4n^2$ written), `matmul_ai(n, tile=None)` (FLOPs
$2n^3$ divided by bytes), and `best_tile(n, peak, bandwidth, smem_per_block, candidates=(4, 8, 16, 32))`
returning the candidate tile size with the highest attainable performance among those whose two
$T \times T$ float tiles fit in `smem_per_block` bytes and that divide `n`; on a tie, return the smallest
such tile. Return `None` if no candidate fits.

```python starter
def matmul_bytes(n, tile=None):
    pass

def matmul_ai(n, tile=None):
    pass

def best_tile(n, peak, bandwidth, smem_per_block, candidates=(4, 8, 16, 32)):
    pass
```

```python tests
assert matmul_bytes(4, None) == 8 * 64 + 4 * 16
assert matmul_bytes(4096, 32) == 8 * 4096**3 // 32 + 4 * 4096**2
assert abs(matmul_ai(4096) - 0.25) < 0.001
assert abs(matmul_ai(4096, 32) - 8) < 0.05
assert best_tile(4096, 50e12, 2e12, 48 * 1024) == 32
assert best_tile(4096, 50e12, 2e12, 4 * 1024) == 16, "two 32x32 tiles need 8 KB"
assert best_tile(4096, 0.5e12, 1e12, 48 * 1024) == 4, "compute-bound already at T=4: smallest wins the tie"
assert best_tile(4096, 50e12, 2e12, 100) is None
assert best_tile(48, 50e12, 2e12, 48 * 1024) == 16, "32 does not divide 48"
```

:::hint
Attainable performance is `min(peak, matmul_ai(n, T) * bandwidth)`. Loop over the candidates in
increasing order, skip those that do not fit (`8 * T * T > smem_per_block`) or do not divide `n`, and
keep the first one that achieves a strictly larger value than the best so far.
:::

:::solution
```python
def matmul_bytes(n, tile=None):
    reads = 8 * n**3 if tile is None else 8 * n**3 // tile
    return reads + 4 * n**2

def matmul_ai(n, tile=None):
    return 2 * n**3 / matmul_bytes(n, tile)

def best_tile(n, peak, bandwidth, smem_per_block, candidates=(4, 8, 16, 32)):
    best, best_perf = None, -1.0
    for t in sorted(candidates):
        if 8 * t * t > smem_per_block or n % t:
            continue
        perf = min(peak, matmul_ai(n, t) * bandwidth)
        if perf > best_perf:                 # strict: ties keep the smaller tile
            best, best_perf = t, perf
    return best
```
Intensity grows linearly with the tile size, so on a memory-bound machine the biggest tile that fits
wins. Once the kernel is past the ridge point, a bigger tile gains nothing and only costs shared memory,
which lowers occupancy (fewer blocks fit per SM), so the smallest tile that reaches the compute roof is
the better choice. Real libraries search a space of tile shapes, warp layouts and pipeline depths
automatically ("autotuning") for every matrix size and GPU model.
:::
:::

:::exercise [hard] Divergent loops
Extend the lesson's warp executor with a loop node `("loop", trips, body)`, where `trips(t)` gives the
number of iterations thread `t` wants: the warp keeps executing the body while *any* active thread still
has iterations left, with only those threads active, and each iteration also issues one loop-control
instruction (counted like an `op`, with the same active threads). Write `run_warp(program, mask, stats)`
supporting `op`, `if` and `loop` (nested in any way), and `simd_efficiency(program, n_threads)` running
all warps of 32 threads and returning `(issued, efficiency)` as in the lesson.

```python starter
WARP = 32

def run_warp(program, mask, stats):
    pass

def simd_efficiency(program, n_threads):
    pass
```

```python tests
body = [("op", "a"), ("op", "b")]
uniform = [("loop", lambda t: 4, body)]
assert simd_efficiency(uniform, 32) == (12, 1.0)
tri = [("loop", lambda t: t % 32, body)]
issued, eff = simd_efficiency(tri, 32)
assert issued == 31 * 3, issued
assert abs(eff - sum(range(32)) * 3 / (93 * 32)) < 1e-12
nested = [("if", lambda t: t < 16, [("loop", lambda t: 2, [("op", "x")])], [("op", "y")])]
assert simd_efficiency(nested, 32)[0] == 2 * 2 + 1
mixed = [("loop", lambda t: 1 + (t % 2), [("if", lambda t: t % 4 == 0, [("op", "p")], [])])]
issued, eff = simd_efficiency(mixed, 64)
assert issued == 2 * 3, "per warp: 2 loop controls, 1 op (no lane with t % 4 == 0 runs a second trip)"
```

:::hint
Recursion handles nesting: `op` adds 1 to `issued` and `len(mask)` to `active`; `if` recurses into each
side with the narrowed mask; `loop` runs `k = 0, 1, 2, ...` with `live = {t in mask if trips(t) > k}`
until `live` is empty, counting one control instruction with `live` active and then recursing into the
body with `live`.
:::

:::solution
```python
WARP = 32

def run_warp(program, mask, stats):
    for node in program:
        kind = node[0]
        if kind == "op":
            stats["issued"] += 1
            stats["active"] += len(mask)
        elif kind == "if":
            _, cond, then_part, else_part = node
            taken = {t for t in mask if cond(t)}
            if taken:
                run_warp(then_part, taken, stats)
            if mask - taken:
                run_warp(else_part, mask - taken, stats)
        elif kind == "loop":
            _, trips, body = node
            k = 0
            while True:
                live = {t for t in mask if trips(t) > k}
                if not live:
                    break
                stats["issued"] += 1                 # loop control (compare and branch)
                stats["active"] += len(live)
                run_warp(body, live, stats)
                k += 1

def simd_efficiency(program, n_threads):
    stats = {"issued": 0, "active": 0}
    for w in range(0, n_threads, WARP):
        run_warp(program, set(range(w, w + WARP)), stats)
    return stats["issued"], stats["active"] / (stats["issued"] * WARP)
```
A loop whose trip count varies across the warp runs for the *longest* thread, with lanes dropping out as
they finish: the triangular example wastes about half the lanes. This is the GPU version of load
imbalance, and it hits irregular workloads such as graph algorithms (vertex degrees vary wildly) and ray
tracing. The usual remedies are to sort or bin work by size, to split long items into chunks, or to give
a whole warp to each heavy item and let its 32 threads share the inner loop.
:::
:::

:::summary
- **Data-level parallelism** applies one operation to many elements: CPUs use **SIMD** vector registers (AVX, Neon, SVE, RISC-V V); GPUs use **SIMT**, executing **warps** of 32 threads in lockstep on **streaming multiprocessors**.
- A kernel launches a **grid** of **blocks**; blocks run on one SM and share **shared memory**; GPUs trade large caches and out-of-order execution for thousands of resident threads.
- GPUs **hide latency** by switching warps every cycle; by Little's law they need many warps (high **occupancy**) and ILP per thread.
- **Branch divergence** within a warp serialises the paths under an active mask; warp-uniform branches are free. Sort or regroup work so that warps agree.
- Loads should be **coalesced** (thread $i$ reads element $i$); scattered accesses waste most of each 32-byte sector. Shared memory has 32 **banks**; pad tiles to avoid **bank conflicts**.
- The **roofline** $\min(P, I \times B)$ tells whether a kernel is memory- or compute-bound; raise **arithmetic intensity** by reuse (tiling) to climb towards the compute roof.
:::
