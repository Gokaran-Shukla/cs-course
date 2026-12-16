---
title: "GPU programming with CUDA"
minutes: 95
objectives:
  - "Write and launch a CUDA kernel, computing each thread's index from its block and thread numbers"
  - "Manage device memory and host-device transfers, and include their cost in a performance estimate"
  - "Explain warps and SIMT execution, and predict the cost of branch divergence"
  - "Arrange memory accesses to coalesce, and use shared memory to reuse data within a block"
  - "Write block-level parallel reductions and tiled matrix multiplication"
---

A recent data-centre GPU has over a hundred streaming multiprocessors running more than a
hundred thousand threads at once, with memory bandwidth of several terabytes per second, many
times what a server CPU has. sys-340 lesson 6 explained how the hardware achieves that. This
lesson is about using it: how do you write a program that runs on a hundred thousand threads at
once, when each thread is a little slower than a CPU thread and they all execute in lockstep
groups of 32? The answer is a programming model, CUDA, that is surprisingly small: a few
keywords, a launch syntax, and a handful of rules about memory. The rules are where the speed
comes from, so most of this lesson is about them.

## Kernels, threads, blocks and grids

**CUDA** is NVIDIA's platform for general-purpose GPU programming (first released in 2007). A
CUDA program is a C++ program compiled with `nvcc`, in which some functions run on the GPU. The
CPU and its memory are the **host**; the GPU and its memory are the **device**. A function marked
`__global__` is a **kernel**: it is called from the host and runs on the device, once per thread,
in many thousands of threads.

The threads of a launch are organised in two levels:

* threads are grouped into **blocks** of up to 1,024 threads. The threads of a block run on the
  same **streaming multiprocessor** (**SM**), can share a fast on-chip memory and can
  synchronise with each other;
* blocks form a **grid**. Blocks are independent: they may run in any order, on any SM, and
  cannot synchronise with each other during the kernel.

Inside a kernel, built-in variables tell each thread who it is: `threadIdx` (its position in its
block), `blockIdx` (its block's position in the grid), `blockDim` (threads per block) and
`gridDim` (blocks in the grid). Each has `.x`, `.y` and `.z` parts, for problems that are
naturally 2-D or 3-D. The universal first line of a 1-D kernel computes the thread's
**global index**:

$$ i = \texttt{blockIdx.x} \times \texttt{blockDim.x} + \texttt{threadIdx.x}. $$

Here is a complete CUDA program for **SAXPY** ($y \leftarrow a x + y$, single precision), the
"hello world" of GPU computing:

```c
// saxpy.cu:  nvcc -O2 saxpy.cu -o saxpy && ./saxpy
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <cuda_runtime.h>

#define CHECK(call) do { cudaError_t e = (call); if (e != cudaSuccess) {          \
    fprintf(stderr, "CUDA error: %s (%s:%d)\n", cudaGetErrorString(e),           \
            __FILE__, __LINE__); exit(1); } } while (0)

__global__ void saxpy(int n, float a, const float *x, float *y) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;    // my global index
    if (i < n)                                        // the grid may be bigger than n
        y[i] = a * x[i] + y[i];
}

int main(void) {
    int n = 1 << 20;                                  // about a million elements
    size_t bytes = n * sizeof(float);
    float *x = (float *)malloc(bytes), *y = (float *)malloc(bytes);
    for (int i = 0; i < n; i++) { x[i] = 1.0f; y[i] = 2.0f; }

    float *d_x, *d_y;                                 // device pointers
    CHECK(cudaMalloc(&d_x, bytes));
    CHECK(cudaMalloc(&d_y, bytes));
    CHECK(cudaMemcpy(d_x, x, bytes, cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(d_y, y, bytes, cudaMemcpyHostToDevice));

    int threads = 256;
    int blocks = (n + threads - 1) / threads;         // round up
    saxpy<<<blocks, threads>>>(n, 3.0f, d_x, d_y);    // launch: grid of blocks x threads
    CHECK(cudaGetLastError());                        // did the launch fail?
    CHECK(cudaMemcpy(y, d_y, bytes, cudaMemcpyDeviceToHost));   // waits for the kernel

    float maxerr = 0.0f;
    for (int i = 0; i < n; i++) maxerr = fmaxf(maxerr, fabsf(y[i] - 5.0f));
    printf("blocks = %d, threads per block = %d, max error = %f\n", blocks, threads, maxerr);
    cudaFree(d_x); cudaFree(d_y); free(x); free(y);
    return 0;
}
```

```text
blocks = 4096, threads per block = 256, max error = 0.000000
```

The structure is the same in almost every CUDA program: allocate device memory
(`cudaMalloc`), copy inputs to the device (`cudaMemcpy` with `cudaMemcpyHostToDevice`), launch the
kernel with the **execution configuration** `<<<blocks, threadsPerBlock>>>`, copy results back,
free. A kernel launch is **asynchronous**: control returns to the host at once, and the next
`cudaMemcpy` (or an explicit `cudaDeviceSynchronize()`) waits for it to finish. Kernel launches do
not return error codes directly, which is why the program calls `cudaGetLastError()`; always check
errors, or a failed launch silently leaves your output unchanged.

Browser Python has no GPU, but we can **emulate** a launch: loop over every block and every
thread, and call the kernel body with that thread's indices. The emulation is slow, but it shows
exactly what the indices are and why the bounds check matters.

```python run
import numpy as np

class Dim3:
    def __init__(self, x):
        self.x = x

def launch(kernel, blocks, threads, *args):
    """Emulate kernel<<<blocks, threads>>>(*args): run the body once per thread."""
    for b in range(blocks):
        for t in range(threads):
            kernel(Dim3(b), Dim3(threads), Dim3(t), *args)

def saxpy(blockIdx, blockDim, threadIdx, n, a, x, y):
    i = blockIdx.x * blockDim.x + threadIdx.x
    if i < n:
        y[i] = a * x[i] + y[i]

n = 1000
x = np.ones(n, dtype=np.float32)
y = np.full(n, 2.0, dtype=np.float32)
threads = 256
blocks = (n + threads - 1) // threads
launch(saxpy, blocks, threads, n, 3.0, x, y)
print(f"{blocks} blocks x {threads} threads = {blocks * threads} threads for {n} elements")
print("all equal to 5:", bool(np.all(y == 5.0)))

def saxpy_no_check(blockIdx, blockDim, threadIdx, n, a, x, y):
    i = blockIdx.x * blockDim.x + threadIdx.x
    y[i] = a * x[i] + y[i]                     # no bounds check!

try:
    launch(saxpy_no_check, blocks, threads, n, 3.0, x, y)
except IndexError as e:
    print("without the bounds check:", e)
```

Python raises an `IndexError` for thread 1000; a real GPU raises nothing. The extra threads
read and write past the end of the arrays, which is undefined behaviour exactly as in C, and
may silently corrupt a neighbouring allocation. (NVIDIA's `compute-sanitizer` tool finds such
out-of-bounds accesses.)

The emulation above runs threads one at a time. A better mental model of the GPU is
**data parallel**: all threads execute the same statement at the same time on their own data.
NumPy can express that directly, computing every thread's index as an array and applying the
statement to all of them at once:

```python run
import numpy as np

n, threads = 1000, 256
blocks = (n + threads - 1) // threads
blockIdx = np.repeat(np.arange(blocks), threads)   # one entry per thread in the grid
threadIdx = np.tile(np.arange(threads), blocks)
i = blockIdx * threads + threadIdx                 # every thread's global index at once
active = i < n                                     # the bounds check, as a mask

x = np.ones(n, dtype=np.float32)
y = np.full(n, 2.0, dtype=np.float32)
idx = i[active]
y[idx] = 3.0 * x[idx] + y[idx]                     # the kernel body, for all threads
print("threads launched:", i.size, " active:", int(active.sum()), " correct:", bool(np.all(y == 5)))
```

This vectorised style is how the rest of the lesson models kernels.

:::example Choosing a launch configuration
**Problem.** You must process $n = 1{,}000{,}000$ elements with 256 threads per block. How many
blocks do you launch, how many threads are idle, and why are block sizes usually multiples of 32?

**Plan.** Round $n / 256$ up; count the surplus threads; recall how the hardware groups threads.

**Solution.**

1. $1{,}000{,}000 / 256 = 3906.25$, so 3,907 blocks (the formula `(n + 255) / 256` rounds up).
2. $3907 \times 256 = 1{,}000{,}192$ threads, so 192 threads have `i >= n` and do nothing: they
   are all in the last block.
3. The hardware runs threads in groups of 32 called **warps** (next section). A block of 256
   threads is exactly 8 warps; a block of 100 threads would be 3 full warps and one warp with only
   4 active threads, wasting 28 lanes of every instruction that warp executes.

**Check.** Common choices are 128 or 256 threads per block: enough warps per block to hide
latency, and small enough that several blocks fit on each SM at once. For very large $n$, a
**grid-stride loop** (`for (int i = idx; i < n; i += blockDim.x * gridDim.x)`) lets a fixed-size
grid cover any $n$.
:::

## Warps, SIMT and divergence

An SM does not run each thread independently. It groups consecutive threads of a block (threads
0 to 31, 32 to 63, and so on) into **warps** of 32, and issues one instruction at a time for a
whole warp; the 32 **lanes** execute it together on their own data. NVIDIA calls this
**SIMT**, single instruction, multiple threads: SIMD hardware programmed as if each lane were a
thread.

What happens at an `if`? If all 32 threads of a warp take the same branch, nothing special. If
they disagree, the warp has **diverged**: the hardware runs the `if` path with the lanes that took
it switched on and the others masked off, then runs the `else` path with the roles reversed. Both
paths cost time, and during each, part of the warp idles.

```python run
import numpy as np

def warp_passes(cond, n_threads, warp=32):
    """Each warp runs one pass per distinct branch outcome among its threads.
    Returns (total passes, useful lane-passes / (32 * passes))."""
    tid = np.arange(n_threads)
    c = cond(tid)
    passes = 0
    for w in range(0, n_threads, warp):
        passes += len(np.unique(c[w:w + warp]))     # 1 if uniform, 2 if diverged
    return passes, n_threads / (warp * passes)

for name, cond in [("tid % 2 == 0      (odd/even lanes)", lambda t: t % 2 == 0),
                   ("(tid // 32) % 2 == 0 (whole warps)", lambda t: (t // 32) % 2 == 0),
                   ("tid < 40", lambda t: t < 40)]:
    passes, eff = warp_passes(cond, 256)
    print(f"{name:36}: {passes:2} warp-passes for 8 warps, lane efficiency {eff:.2f}")
```

Branching on whether a thread number is even splits every warp: 16 passes instead of 8, half the
lanes idle on each. Branching on the *warp* number gives the same amount of work with no
divergence at all. The rule: **make branch decisions uniform across a warp where you can**, for
instance by giving whole warps the same kind of work. Divergence only matters *within* a warp;
different warps may take different paths freely.

## The memory hierarchy: coalescing and shared memory

Most kernels are limited by memory, not arithmetic (lesson 2's roofline). A GPU has several kinds
of memory, and choosing the right one is most of the art:

| Memory | Where | Scope | Speed |
|---|---|---|---|
| registers | on the SM | one thread | fastest |
| **shared memory** (`__shared__`) | on the SM, tens of kB per block | one block | close to registers |
| L1 / L2 caches | on chip | automatic | fast |
| **global memory** (`cudaMalloc`) | off-chip DRAM or HBM | all threads, and the host via copies | hundreds of cycles latency, high bandwidth |

Global memory is read in **sectors** of 32 bytes. When the 32 threads of a warp load, the
hardware works out which sectors the 32 addresses fall in and fetches each sector once. If
consecutive threads read consecutive 4-byte words, the warp's 128 bytes come in 4 sectors: the
access is **coalesced**, and every byte fetched is used. If the threads read addresses far apart,
each needs its own sector, and only 4 of every 32 bytes fetched are used.

:::example Row or column?
**Problem.** A $1024 \times 1024$ `float` matrix is stored row-major. A warp of 32 threads reads
32 elements: (a) thread $t$ reads `A[r][c0 + t]` (along a row); (b) thread $t$ reads
`A[r0 + t][c]` (down a column). How many 32-byte sectors does each access need, and what fraction
of the fetched bytes is useful?

**Plan.** Compute the byte address of each thread's element, divide by 32, and count the distinct
sectors.

**Solution.**

```python run
import numpy as np

W, size = 1024, 4                           # row length, bytes per float
t = np.arange(32)

def sectors(addresses, sector=32):
    return len(np.unique(addresses // sector))

row_addr = (5 * W + (64 + t)) * size        # A[5][64 + t]
col_addr = ((64 + t) * W + 5) * size        # A[64 + t][5]
for name, addr in [("along a row", row_addr), ("down a column", col_addr)]:
    s = sectors(addr)
    print(f"{name:14}: {s:2} sectors, {32 * size} useful bytes of {s * 32} fetched"
          f" ({32 * size / (s * 32):.1%})")
```

1. Along a row, the addresses are consecutive: 128 bytes in exactly 4 sectors, 100% useful.
2. Down a column, consecutive threads are 4,096 bytes apart: 32 separate sectors, 1,024 bytes
   fetched for 128 used, 12.5% efficiency. The kernel will run up to 8 times slower.

**Check.** The fix is to arrange the work so that `threadIdx.x` varies along the contiguous
dimension: in a 2-D launch, map `threadIdx.x` to the column, `threadIdx.y` to the row. When an
algorithm really needs both orders (a matrix transpose), read coalesced into shared memory and
write coalesced out of it.
:::

**Shared memory** is a small, fast, programmer-managed scratchpad on each SM, declared with
`__shared__` inside a kernel and visible to all the threads of one block. Its main use is
**reuse**: if many threads of a block need the same data from global memory, load it once into
shared memory and let every thread read it from there. Because threads of a block run at
different speeds (different warps), they must synchronise between writing shared memory and
reading it: `__syncthreads()` is a **barrier** for the threads of one block. It must be reached by
*all* threads of the block, so never put it inside a branch that some threads skip.

The classic example is **tiled matrix multiplication**. Computing $C = AB$ for $n \times n$
matrices naively, each thread computes one element of $C$ and reads a row of $A$ and a column of
$B$ from global memory: $2n$ loads per output, $2n^3$ in total. With $T \times T$ tiles, a block
computes a $T \times T$ tile of $C$; in each phase its threads cooperatively load one tile of $A$
and one of $B$ into shared memory (one element each), synchronise, and each thread does $T$
multiply-adds from shared memory. Each element loaded from global memory is now used $T$ times:

```c
#define T 16
__global__ void matmul_tiled(int n, const float *A, const float *B, float *C) {
    __shared__ float As[T][T], Bs[T][T];
    int row = blockIdx.y * T + threadIdx.y;
    int col = blockIdx.x * T + threadIdx.x;          // threadIdx.x along the row: coalesced
    float sum = 0.0f;
    for (int ph = 0; ph < n / T; ph++) {             // assume T divides n
        As[threadIdx.y][threadIdx.x] = A[row * n + ph * T + threadIdx.x];
        Bs[threadIdx.y][threadIdx.x] = B[(ph * T + threadIdx.y) * n + col];
        __syncthreads();                             // tiles fully loaded
        for (int k = 0; k < T; k++)
            sum += As[threadIdx.y][k] * Bs[k][threadIdx.x];
        __syncthreads();                             // finished with these tiles
    }
    C[row * n + col] = sum;
}
// launch: dim3 block(T, T), grid(n / T, n / T);  matmul_tiled<<<grid, block>>>(n, dA, dB, dC);
```

The second `__syncthreads()` is easy to forget and essential: without it, a fast warp could start
loading the next phase's tiles while a slow warp is still reading the current ones. The global
traffic falls from $2n^3$ to $2n^3/T$ loads, raising the arithmetic intensity by a factor of $T$,
exactly the tiling argument of lesson 2's last exercise, one level down the memory hierarchy.
Production libraries such as cuBLAS add more levels of tiling (in registers) and reach a large
fraction of the GPU's peak.

## Getting data there, and keeping the GPU busy

Every byte a kernel uses must first cross from host to device. A **PCIe** 4.0 x16 link moves
roughly 25 GB/s in practice, while the GPU's own memory moves terabytes per second, so the
transfer is often the slowest part of a GPU computation. This is Amdahl's law again: if copying
the data takes longer than the CPU would take to do the whole job, no kernel can win.

```python run
pcie = 25e9          # bytes/s, host <-> device
gpu_bw = 2e12        # bytes/s, device memory
cpu_bw = 100e9       # bytes/s, host memory

n = 100_000_000      # elements of float32
bytes_in, bytes_out = 2 * 4 * n, 4 * n       # SAXPY: read x and y, write y

cpu = (bytes_in + bytes_out) / cpu_bw
gpu_kernel = (bytes_in + bytes_out) / gpu_bw
transfers = (bytes_in + bytes_out) / pcie
print(f"CPU SAXPY (memory-bound):      {cpu * 1e3:7.1f} ms")
print(f"GPU kernel alone:              {gpu_kernel * 1e3:7.1f} ms")
print(f"GPU kernel + copies over PCIe: {(gpu_kernel + transfers) * 1e3:7.1f} ms")
print("one SAXPY is not worth offloading; 100 SAXPYs on data that stays on the GPU are:")
print(f"  CPU {100 * cpu * 1e3:.0f} ms   GPU {(100 * gpu_kernel + transfers) * 1e3:.0f} ms")
```

The figures are typical round numbers, not measurements, but the conclusion is robust: **keep data
on the GPU** across many kernels, copy in once and copy out once. Three more tools help.
**Pinned** (page-locked) host memory, from `cudaMallocHost`, makes copies faster. **Streams**
(`cudaStream_t`) are queues of work; copies and kernels in different streams can overlap, so the
GPU computes on one chunk while the next is in transit. And **unified memory**
(`cudaMallocManaged`) gives one pointer valid on both sides, with pages migrated on demand: easy
to start with, though you still pay for the migrations.

Inside the GPU, performance depends on **occupancy**: the number of warps resident on each SM
compared with the maximum. A warp waiting hundreds of cycles for global memory is simply set
aside while others run, so many resident warps hide memory latency. Occupancy is limited by the
registers per thread, the shared memory per block and the threads per block. NVIDIA's profilers
(Nsight Compute, Nsight Systems) report all of these.

:::aside Beyond CUDA
CUDA runs only on NVIDIA GPUs. AMD's **HIP** (part of ROCm) is nearly identical in syntax (the
`hipify` tools translate CUDA source), **SYCL** (Intel's oneAPI implements it) is a portable C++
model, and **OpenCL** is an older vendor-neutral standard. OpenMP's `target` directives and
OpenACC offload loops with pragmas. From Python, **CuPy** offers NumPy-like arrays on the GPU and
**Numba** compiles Python functions to CUDA kernels. The ideas of this lesson (grids of blocks,
warps, coalescing, shared-memory tiling, keeping data resident) carry over to all of them. Kirk and
Hwu's *Programming Massively Parallel Processors* is the standard textbook.
:::

## A block-level reduction

Summing an array on a GPU combines everything above. Each block sums its own chunk in shared
memory with a tree, then one thread per block writes the block's partial sum; a second kernel (or
`atomicAdd`, or the host) adds the partial sums. Mark Harris's NVIDIA presentation *Optimizing
Parallel Reduction in CUDA* walks through seven increasingly fast versions; the key one is:

```c
__global__ void block_sum(const float *x, float *partial, int n) {
    extern __shared__ float s[];                     // blockDim.x floats, size set at launch
    int tid = threadIdx.x;
    int i = blockIdx.x * blockDim.x + tid;
    s[tid] = (i < n) ? x[i] : 0.0f;                  // load one element per thread
    __syncthreads();
    for (int stride = blockDim.x / 2; stride > 0; stride >>= 1) {
        if (tid < stride)                            // first half adds in the second half
            s[tid] += s[tid + stride];
        __syncthreads();
    }
    if (tid == 0) partial[blockIdx.x] = s[0];        // one result per block
}
// launch: block_sum<<<blocks, 256, 256 * sizeof(float)>>>(d_x, d_partial, n);
```

With 256 threads per block, the loop takes $\log_2 256 = 8$ steps. The condition `tid < stride`
keeps the active threads *contiguous*, so whole warps are either all active or all idle until the
stride drops below 32; an earlier version that used `tid % (2 * stride) == 0` scattered the active
threads across every warp and diverged at every step. The hard exercises ask you to emulate and
compare both.

:::warning Common mistakes
1. **No bounds check.** The grid is rounded up to whole blocks, so the last block has threads
   past the end of the data. Always test `if (i < n)`.
2. **Using a host pointer on the device (or the reverse).** A pointer from `malloc` is
   meaningless in a kernel, and a `cudaMalloc` pointer cannot be dereferenced on the host. Name
   device pointers `d_...` to keep them apart.
3. **Not checking errors.** Kernel launches fail silently. Check `cudaGetLastError()` after a
   launch and the return value of every CUDA call.
4. **Timing without synchronising.** A launch returns immediately; measure with CUDA events or
   after `cudaDeviceSynchronize()`, or you time only the launch.
5. **`__syncthreads()` inside a divergent branch.** If some threads of a block skip the barrier,
   the block hangs or behaves unpredictably.
6. **Uncoalesced access.** Let `threadIdx.x` index the contiguous dimension of your arrays.
7. **Copying data back and forth for every kernel.** PCIe is far slower than device memory; keep
   data on the GPU.
8. **Assuming blocks run in order or can wait for each other.** Blocks are independent; global
   synchronisation needs a new kernel launch (or atomics designed with care).
:::

:::quiz Quick check
- q: "A kernel is launched with `<<<40, 128>>>`. Which global index does the thread with `blockIdx.x = 3`, `threadIdx.x = 5` compute with `blockIdx.x * blockDim.x + threadIdx.x`?"
  options: ["`8`", "`389`", "`125`", "`5125`"]
  answer: B
  solution: |
    1. `blockDim.x` is the number of threads per block, 128.
    2. $3 \times 128 + 5 = 384 + 5 = 389$. So **B**.
    3. A adds the two indices. C multiplies by the number of blocks instead of the block size (wrong formula: $3 \times 40 + 5$). D is not produced by any of these formulas.
- q: "Within one warp, which branches cause divergence? Select all that apply."
  type: multi
  options: ["`if (threadIdx.x % 2 == 0)`", "`if (blockIdx.x % 2 == 0)`", "`if (threadIdx.x / 32 == 3)`", "`if (x[i] > 0)` where the data's signs are random"]
  answer: [A, D]
  solution: |
    1. Divergence happens when threads of the same warp take different paths.
    2. A: even and odd threads alternate within every warp, so every warp diverges.
    3. B: all threads of a block share `blockIdx.x`, so the whole warp agrees.
    4. C: `threadIdx.x / 32` is the warp number, the same for all 32 threads of a warp: no divergence.
    5. D: random data gives different outcomes within a warp: divergence.
    6. So **A and D**.
- q: "A warp reads 32 consecutive 4-byte floats starting at an address that is a multiple of 128. How many 32-byte sectors are fetched?"
  options: ["1", "4", "32", "128"]
  answer: B
  solution: |
    1. 32 floats of 4 bytes are 128 contiguous bytes.
    2. Starting at a multiple of 128, they fill exactly 4 sectors of 32 bytes. So **B**.
    3. A would hold only 8 floats. C is the strided (uncoalesced) case, one sector per thread. D counts bytes, not sectors.
- q: "Why does the tiled matrix-multiplication kernel need a second `__syncthreads()` at the end of each phase?"
  options: ["To write the result to C", "So that no thread overwrites the shared tiles with the next phase's data while other threads are still reading the current tiles", "Because shared memory is cleared at each barrier", "To synchronise all blocks of the grid"]
  answer: B
  solution: |
    1. Warps of a block run at different speeds.
    2. Without the barrier, a fast warp could go round the loop and store new values into `As` and `Bs` while a slow warp is still multiplying with the old ones. So **B**.
    3. A: C is written after the loop. C: barriers do not clear memory. D: `__syncthreads()` synchronises only the threads of one block.
:::

## Exercises

:::exercise [easy] Launch configuration
Write `launch_config(n, threads)` returning `(blocks, idle)`: the number of blocks needed to give
every one of `n` elements a thread, and the number of launched threads with nothing to do. Then
write `warps_per_block(threads)` returning the number of warps the hardware uses for a block of
that size (a partial warp still counts).

```python starter
def launch_config(n, threads):
    pass

def warps_per_block(threads):
    pass
```

```python tests
assert launch_config(1_000_000, 256) == (3907, 192)
assert launch_config(1 << 20, 256) == (4096, 0)
assert launch_config(1, 128) == (1, 127)
assert launch_config(0, 128) == (0, 0)
assert warps_per_block(256) == 8
assert warps_per_block(100) == 4
assert warps_per_block(32) == 1
```

:::solution
```python
def launch_config(n, threads):
    blocks = (n + threads - 1) // threads
    return blocks, blocks * threads - n

def warps_per_block(threads):
    return (threads + 31) // 32
```
`(n + threads - 1) // threads` is integer division rounded up, the same expression as in the C
host code. A block of 100 threads occupies 4 warps, the last with only 4 of its 32 lanes active,
which is why block sizes are chosen as multiples of 32.
:::
:::

:::exercise [easy] Two-dimensional indices
A 2-D launch processes a matrix with `height` rows and `width` columns stored row-major. Each
thread handles one element: column `blockIdx.x * blockDim.x + threadIdx.x`, row
`blockIdx.y * blockDim.y + threadIdx.y`. Write `element(block, dim, thread, width, height)`,
where the first three arguments are `(x, y)` pairs, returning the flat index `row * width + col`
of the thread's element, or `None` if the thread is outside the matrix.

```python starter
def element(block, dim, thread, width, height):
    pass
```

```python tests
assert element((0, 0), (16, 16), (0, 0), 100, 50) == 0
assert element((1, 0), (16, 16), (3, 0), 100, 50) == 19
assert element((0, 1), (16, 16), (0, 2), 100, 50) == 1800, "row 18, column 0"
assert element((6, 0), (16, 16), (4, 0), 100, 50) is None, "column 100 does not exist"
assert element((6, 0), (16, 16), (3, 0), 100, 50) == 99
assert element((0, 3), (16, 16), (0, 2), 100, 50) is None, "row 50 does not exist"
```

:::solution
```python
def element(block, dim, thread, width, height):
    col = block[0] * dim[0] + thread[0]
    row = block[1] * dim[1] + thread[1]
    if col >= width or row >= height:
        return None
    return row * width + col
```
Both coordinates need a bounds check, because the grid is rounded up in both directions: a
$100 \times 50$ matrix with $16 \times 16$ blocks needs a $7 \times 4$ grid covering
$112 \times 64$ threads. Putting `x` on the column means consecutive threads of a warp touch
consecutive addresses in a row, so the access is coalesced.
:::
:::

:::exercise [medium] Lane efficiency of a branch
For a block of `n_threads` threads and a branch condition `cond(tid)` (a function taking a NumPy
array of thread numbers and returning booleans), where both sides of the branch cost one pass of
equal length, write `lane_efficiency(cond, n_threads)` returning the fraction of lane-passes doing
useful work: (number of threads) / (32 × total passes), where a warp needs 1 pass if all its
threads agree and 2 otherwise. A partial last warp still occupies 32 lanes.

```python starter
import numpy as np

def lane_efficiency(cond, n_threads):
    pass
```

```python tests
import numpy as np
assert lane_efficiency(lambda t: t % 2 == 0, 256) == 0.5
assert lane_efficiency(lambda t: (t // 32) % 2 == 0, 256) == 1.0
assert lane_efficiency(lambda t: t < 40, 256) == 256 / (32 * 9)
assert lane_efficiency(lambda t: t >= 0, 100) == 100 / (32 * 4), "partial warp wastes lanes"
assert lane_efficiency(lambda t: t % 64 < 32, 64) == 1.0
```

:::hint
Loop over warps with `range(0, n_threads, 32)`, take the slice of `cond(np.arange(n_threads))`
for that warp, and count `len(np.unique(slice))` passes.
:::

:::solution
```python
import numpy as np

def lane_efficiency(cond, n_threads):
    c = np.asarray(cond(np.arange(n_threads)))
    passes = 0
    for w in range(0, n_threads, 32):
        passes += len(np.unique(c[w:w + 32]))
    return n_threads / (32 * passes)
```
`t < 40` diverges in only one warp (threads 32 to 63), so the cost is 9 passes instead of 8. Even
a single divergent thread costs a whole extra pass for its warp; that is why data-dependent
branches (such as Mandelbrot's escape test) are expensive on GPUs, and why sorting or grouping
work so that neighbouring threads behave alike can speed kernels up.
:::
:::

:::exercise [medium] Strided access
A warp's 32 threads read `float` (4-byte) elements `x[offset + stride * t]` for `t = 0..31`.
Write `sectors_for_stride(stride, offset=0)` returning the number of distinct 32-byte sectors
touched (array `x` starts at address 0), and `useful_fraction(stride, offset=0)` returning useful
bytes / fetched bytes.

```python starter
import numpy as np

def sectors_for_stride(stride, offset=0):
    pass

def useful_fraction(stride, offset=0):
    pass
```

```python tests
assert sectors_for_stride(1) == 4
assert sectors_for_stride(2) == 8
assert sectors_for_stride(8) == 32
assert sectors_for_stride(1000) == 32
assert sectors_for_stride(1, offset=1) == 5, "misaligned: the 128 bytes straddle 5 sectors"
assert useful_fraction(1) == 1.0
assert useful_fraction(2) == 0.5
assert useful_fraction(32) == 0.125
```

:::solution
```python
import numpy as np

def sectors_for_stride(stride, offset=0):
    addr = (offset + stride * np.arange(32)) * 4
    return len(np.unique(addr // 32))

def useful_fraction(stride, offset=0):
    return (32 * 4) / (32 * sectors_for_stride(stride, offset))
```
Stride 2 touches twice as many sectors and uses half of each; from stride 8 on, every thread gets
its own sector and only 4 of its 32 bytes are used, so efficiency bottoms out at 12.5%. This is
why **structure of arrays** layouts (`x[i]`, `y[i]`, `z[i]` in three arrays) usually beat **arrays
of structures** (`p[i].x`, `p[i].y`, `p[i].z`) on GPUs: in an array of 3-float structures, reading
just `p[i].x` is a stride-3 access.
:::
:::

:::exercise [hard] Two shared-memory reductions
Emulate the block reduction on a NumPy array `s` of `B` values (`B` a power of 2, at least 32)
in two versions. **Interleaved**: for `stride = 1, 2, 4, ...` while `stride < B`, every thread
`tid` with `tid % (2 * stride) == 0` does `s[tid] += s[tid + stride]`. **Sequential**: for
`stride = B/2, B/4, ..., 1`, every thread with `tid < stride` does `s[tid] += s[tid + stride]`.
Write `reduce_block(values, version)` returning `(total, steps, divergent_warp_steps)`, where the
last counts, over all steps, the warps in which some but not all threads are active.

```python starter
import numpy as np

def reduce_block(values, version):
    pass
```

```python tests
import numpy as np
x = np.arange(256, dtype=np.int64)
assert reduce_block(x, "interleaved")[:2] == (32640, 8)
assert reduce_block(x, "sequential")[:2] == (32640, 8)
assert reduce_block(x, "interleaved")[2] == 47
assert reduce_block(x, "sequential")[2] == 5
y = np.ones(1024, dtype=np.int64)
assert reduce_block(y, "sequential") == (1024, 10, 5)
```

:::hint
In each step build the boolean mask of active threads with NumPy, e.g. `tid < stride` or
`tid % (2 * stride) == 0`. Apply the update to all active threads at once:
`s[idx] = s[idx] + s[idx + stride]` with `idx = tid[mask]` (all reads happen before the writes,
as they would between two `__syncthreads()`). Then reshape the mask into warps of 32 and count the
warps whose number of active threads is strictly between 0 and 32.
:::

:::solution
```python
import numpy as np

def reduce_block(values, version):
    s = np.array(values).copy()
    B = len(s)
    tid = np.arange(B)
    if version == "interleaved":
        strides = []
        st = 1
        while st < B:
            strides.append(st)
            st *= 2
    else:
        strides = []
        st = B // 2
        while st > 0:
            strides.append(st)
            st //= 2
    divergent = 0
    for st in strides:
        if version == "interleaved":
            mask = tid % (2 * st) == 0
        else:
            mask = tid < st
        idx = tid[mask]
        s[idx] = s[idx] + s[idx + st]
        per_warp = mask.reshape(-1, 32).sum(axis=1)
        divergent += int(np.sum((per_warp > 0) & (per_warp < 32)))
    return s[0].item(), len(strides), divergent
```
Both versions take $\log_2 B$ steps and compute the same sum. In the interleaved version the
active threads are spread out (every 2nd, then every 4th thread...), so in the first five steps
*every* warp is divergent, 40 warp-steps; the last three steps (strides 32, 64, 128) leave
one active thread in 4, then 2, then 1 warps, adding 7 more: 47 divergent warp-steps for 256
threads. The sequential version keeps the active threads packed at the start:
whole warps are fully active or fully idle until the stride falls below 32, and only the last
five steps (stride 16, 8, 4, 2, 1, all inside warp 0) diverge. Sequential addressing also avoids
shared-memory **bank conflicts** (several threads of a warp hitting the same memory bank), which
the strided variants suffer from; in Harris's measurements, removing the divergence and then the
bank conflicts each roughly doubled the kernel's speed.
:::
:::

:::exercise [hard] Tiled matrix multiplication, emulated
Emulate the tiled kernel with NumPy. Write `tiled_matmul(A, B, T)` for square `n × n` matrices
with `T` dividing `n`. For each output tile `(bi, bj)` and each phase `ph`, "load" the tiles
`A[bi*T:(bi+1)*T, ph*T:(ph+1)*T]` and `B[ph*T:(ph+1)*T, bj*T:(bj+1)*T]` into shared-memory
copies (counting `2 * T * T` global loads) and accumulate their product into the output tile.
Return `(C, loads)`. Then write `naive_loads(n)` returning the global loads of the untiled kernel
($2n$ per output element).

```python starter
import numpy as np

def tiled_matmul(A, B, T):
    pass

def naive_loads(n):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
for n, T in [(8, 2), (16, 4), (32, 8), (32, 32)]:
    A = rng.random((n, n)); B = rng.random((n, n))
    C, loads = tiled_matmul(A, B, T)
    assert np.allclose(C, A @ B)
    assert loads == 2 * n ** 3 // T, (n, T, loads)
assert naive_loads(32) == 2 * 32 ** 3
assert naive_loads(32) // tiled_matmul(np.eye(32), np.eye(32), 16)[1] == 16
```

:::hint
Three nested loops: `bi`, `bj` over `n // T` tile rows and columns, `ph` over `n // T` phases.
Inside, copy the two tiles (`.copy()` stands for the load into shared memory), add `2 * T * T` to
the counter, and do `acc += As @ Bs` on a `T × T` accumulator. Write `acc` into
`C[bi*T:(bi+1)*T, bj*T:(bj+1)*T]` at the end.
:::

:::solution
```python
import numpy as np

def tiled_matmul(A, B, T):
    n = A.shape[0]
    nt = n // T
    C = np.zeros((n, n))
    loads = 0
    for bi in range(nt):                          # one thread block per output tile
        for bj in range(nt):
            acc = np.zeros((T, T))                # each thread's `sum`, all at once
            for ph in range(nt):
                As = A[bi*T:(bi+1)*T, ph*T:(ph+1)*T].copy()   # cooperative load
                Bs = B[ph*T:(ph+1)*T, bj*T:(bj+1)*T].copy()
                loads += 2 * T * T
                acc += As @ Bs                    # T multiply-adds per thread, from shared memory
            C[bi*T:(bi+1)*T, bj*T:(bj+1)*T] = acc
    return C, loads

def naive_loads(n):
    return 2 * n * n * n
```
There are $(n/T)^2$ blocks, each running $n/T$ phases that load $2T^2$ elements, so the total is
$(n/T)^3 \cdot 2T^2 = 2n^3/T$ loads, a factor of $T$ fewer than the naive kernel's $2n^3$. With
$T = 16$ that is 16 times less global-memory traffic. Larger tiles reuse more but need more shared
memory per block (two $32 \times 32$ float tiles are 8 kB), which lowers occupancy, and a block of
$T \times T$ threads cannot exceed 1,024 threads; tile size is a tuning trade-off, which is why
libraries pick it per GPU.
:::
:::

:::summary
- A CUDA **kernel** (`__global__`) runs once per thread. Threads form **blocks** (up to 1,024, sharing memory and `__syncthreads()`), blocks form a **grid**; the global index is `blockIdx.x * blockDim.x + threadIdx.x`, with a bounds check because grids are rounded up.
- The host allocates with `cudaMalloc`, copies with `cudaMemcpy`, launches with `<<<blocks, threads>>>` (asynchronously) and must check errors. PCIe is slow compared with device memory: keep data on the GPU.
- Threads run in **warps** of 32 (**SIMT**); a branch that splits a warp makes it run both paths (**divergence**). Keep decisions uniform per warp.
- Global memory is fetched in 32-byte sectors: let consecutive threads touch consecutive addresses (**coalescing**). **Shared memory** lets a block load data once and reuse it, as in **tiled matrix multiplication** ($2n^3 \to 2n^3/T$ loads).
- Reductions run as a tree in shared memory per block, with contiguous active threads (`tid < stride`) to avoid divergence, then combine the per-block results.
- **Occupancy** (many resident warps) hides memory latency; streams and pinned memory overlap and speed up transfers.
:::
