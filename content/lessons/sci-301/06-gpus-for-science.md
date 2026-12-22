---
title: "GPUs for science"
minutes: 95
objectives:
  - "Place a scientific kernel on a GPU roofline and predict whether offloading it pays, including data transfers and launch overheads"
  - "Choose a route to the GPU: libraries, CuPy, Numba, JAX or PyTorch, directives (OpenMP target, OpenACC), or CUDA and HIP kernels"
  - "Keep data resident on the device, fuse small kernels, and time asynchronous GPU work correctly"
  - "Use lower precision safely, including mixed-precision iterative refinement that recovers double-precision accuracy"
  - "Organise multi-GPU and GPU-cluster runs: one rank per GPU, GPU-aware MPI, and memory capacity limits"
---

A postdoc ports a molecular-dynamics analysis script to a GPU by replacing `import numpy as np`
with `import cupy as np`. The force calculation becomes 40 times faster. The script as a whole
becomes *slower*. The reason is in the profile: every time step the positions are copied from
the CPU to the GPU, a few small kernels run for microseconds each, and the results are copied back
to be written out. The GPU spends most of its time waiting for data to cross the bus that connects
it to the CPU. GPUs are the source of most of the floating-point power in today's largest
computers and of the recent revolution in machine learning, but they reward a particular way of
working. dist-300 lesson 6 taught you how a CUDA kernel runs. This lesson is about using GPUs
well in real scientific work: when to offload, how to get there with the least effort, and how to
keep the device busy.

## When does a GPU pay? The offload model

A data-centre GPU of the mid-2020s has thousands of simple cores organised in streaming
multiprocessors, tens of gigabytes of **high-bandwidth memory** (**HBM**), and is connected to
the CPU by **PCIe** or by a faster proprietary link. Representative numbers:

| | Server CPU (one socket) | Data-centre GPU |
|---|---|---|
| Double-precision peak | 2-5 TFLOP/s | 10-60 TFLOP/s |
| Single-precision peak | 4-10 TFLOP/s | 20-80 TFLOP/s (much more with tensor cores) |
| Memory bandwidth | 200-400 GB/s | 1.5-5 TB/s |
| Memory capacity | 256 GB - 2 TB | 40-192 GB |
| Link to the other | | PCIe Gen4/Gen5: 25-50 GB/s in practice; faster links up to several hundred GB/s |

The GPU's advantage is about 10 times in both compute and bandwidth, so the roofline of lesson 1
applies with both roofs raised: memory-bound kernels gain about the bandwidth ratio, compute-bound
ones about the FLOP ratio. But the data has to get there. A complete model of an offloaded
computation is

$$ T_{\text{GPU}} = \underbrace{\frac{Q_{\text{link}}}{B_{\text{link}}}}_{\text{transfers}} + \underbrace{k\, t_{\text{launch}}}_{\text{launches}} + \underbrace{\max\!\left(\frac{W}{P_{\text{GPU}}}, \frac{Q}{B_{\text{GPU}}}\right)}_{\text{kernels}}, $$

where $Q_{\text{link}}$ is the number of bytes copied between host and device, $k$ the number of
kernel launches, each costing a few microseconds, and $W$ and $Q$ the work and device-memory
traffic of the kernels. The link is the weak point: PCIe delivers about 25 GB/s, *ten times
less* than the CPU's own memory. So a kernel whose data must cross the link once and is then used
once (adding two vectors, say) is faster on the CPU, whatever the GPU's speed. The GPU pays when
the data is **reused** many times on the device: many FLOP per byte transferred, or many time
steps between transfers.

```python run
def cpu_time(W, Q, P=3e12, B=300e9):
    return max(W / P, Q / B)

def gpu_time(W, Q, Q_link, launches, P=30e12, B=3e12, B_link=25e9, t_launch=5e-6):
    return Q_link / B_link + launches * t_launch + max(W / P, Q / B)

n = 100_000_000                                    # vector add, done once
print("vector add, once:")
print(f"  CPU {cpu_time(n, 24 * n) * 1e3:7.2f} ms   GPU {gpu_time(n, 24 * n, 24 * n, 1) * 1e3:7.2f} ms (with transfers)")

m = 8192                                           # one large matrix product
W, Q = 2 * m**3, 3 * 8 * m * m
print(f"matrix product {m} x {m}:")
print(f"  CPU {cpu_time(W, Q):7.3f} s    GPU {gpu_time(W, Q, Q, 1):7.3f} s (with transfers)")

N, steps = 4096, 1000                              # stencil: 1000 steps, data stays on the GPU
W1, Q1 = 4 * N * N, 16 * N * N
print(f"stencil {N}^2, {steps} steps:")
print(f"  CPU {steps * cpu_time(W1, Q1):7.3f} s    GPU {gpu_time(steps * W1, steps * Q1, 2 * 8 * N * N, steps):7.3f} s "
      f"(one copy each way)")
print(f"  GPU copying every step: {steps * gpu_time(W1, Q1, 2 * 8 * N * N, 1):7.3f} s")
```

Three verdicts. The vector add, with its data crossing the link, is ten times *slower* on the
GPU. The large matrix product does $2n^3 / 24n^2 = n/12 \approx 680$ FLOP per byte transferred and
wins by a factor of about 3.6; the transfers are still two thirds of its GPU time, and with the
matrices already on the device it would gain the full compute ratio of 10. The stencil gains about
the bandwidth ratio, *if* the grid stays on the GPU for all 1,000 steps; copying it back and forth
every step makes it ten times slower than the CPU, which is the postdoc's story from the opening.

:::example Should we offload this analysis?
**Problem.** A trajectory analysis computes, for each of 20,000 frames, all pairwise distances
between 100,000 atoms (in double precision, about 10 FLOP per pair) and a histogram of them. Each
frame's coordinates (100,000 x 3 doubles) are read from disk. Estimate CPU and GPU times per frame
and decide.

**Plan.** Work out $W$, the transferred bytes and the device traffic per frame; apply the two
models; check what dominates.

**Solution.**

```python run
atoms, frames = 100_000, 20_000
pairs = atoms * (atoms - 1) // 2
W = 10 * pairs                         # flops per frame
Q_link = atoms * 3 * 8                 # coordinates in, per frame (histogram out is tiny)
Q_dev = Q_link                         # positions stay in cache / shared memory: compute-bound

cpu = W / 3e12                         # assume the CPU code reaches its peak (it will not)
gpu = Q_link / 25e9 + 2 * 5e-6 + W / 30e12
print(f"pairs per frame: {pairs:.2e}, arithmetic intensity on the link: {W / Q_link:,.0f} FLOP/byte")
print(f"per frame: CPU {cpu * 1e3:.2f} ms, GPU {gpu * 1e3:.3f} ms (of which transfer {Q_link / 25e9 * 1e6:.0f} us)")
print(f"all frames: CPU {frames * cpu / 60:.1f} min, GPU {frames * gpu / 60:.1f} min")
```

1. Each frame has $5 \times 10^9$ pairs, $5 \times 10^{10}$ FLOP, but only 2.4 MB of coordinates
   to transfer: over 20,000 FLOP per byte crossing the link.
2. The transfer takes about 0.1 ms; the kernel about 1.7 ms. The GPU is compute-bound and gains
   nearly the full factor of 10 over an *ideal* CPU code, and much more over a realistic one, which
   would not reach its peak on this loop.
3. Reading 20,000 frames from disk must also be fast; double-buffer, so the next frame is read
   and copied (asynchronously, with a second **stream**) while the current one is processed.

**Check.** The decision rests on the ratio of work to transferred bytes, here enormous. If the
analysis were a simple per-atom quantity (10 FLOP per atom, 24 bytes transferred per atom), it
would not be worth moving at all. The habit to form is to compute FLOP per byte *crossing the
link* before porting anything.
:::

## Routes to the GPU

From least to most effort:

1. **Libraries** that already run on GPUs: cuBLAS, cuFFT, cuSPARSE and cuSOLVER for NVIDIA GPUs
   and the rocBLAS and rocFFT families for AMD; MAGMA for dense linear algebra; AmgX and the GPU
   back ends of PETSc and hypre for sparse solvers; and many application codes (molecular dynamics,
   electronic structure, lattice QCD) with GPU versions.
2. **Array libraries** with the NumPy interface: **CuPy** is close to a drop-in replacement for
   NumPy and SciPy, and **JAX** and **PyTorch** add compilation and automatic differentiation.
3. **Python kernels**: Numba's `@cuda.jit` compiles a Python function into a CUDA kernel, and
   CuPy's `RawKernel` and `ElementwiseKernel` compile CUDA C strings at run time.
4. **Directives** in C, C++ and Fortran: **OpenMP target** offload and **OpenACC** mark loops to
   run on the GPU and say which data to move, in the spirit of `#pragma omp parallel for`.
5. **Kernels** in CUDA (NVIDIA), HIP (AMD, and portable to NVIDIA), or SYCL (Intel and others), or
   portability layers such as Kokkos and RAJA that compile one source for any of them.

Here is the heat equation in CuPy: the NumPy code with a different import, plus what you must add
to measure it correctly.

```python
import cupy as cp
import cupyx.profiler

N, steps = 4096, 1000
u = cp.zeros((N, N)); u[0, :] = 1.0          # allocated on the GPU: no copy needed
v = u.copy()

def run():
    global u, v
    for _ in range(steps):
        v[1:-1, 1:-1] = 0.25 * (u[:-2, 1:-1] + u[2:, 1:-1] + u[1:-1, :-2] + u[1:-1, 2:])
        u, v = v, u

cp.cuda.Device().synchronize()                # kernels are asynchronous: wait before timing
print(cupyx.profiler.benchmark(run, n_repeat=3))   # reports CPU and GPU times, synchronised
result = cp.asnumpy(u)                         # one copy back to the host, at the end
```

The same steps in C with OpenMP target offload. The `target data` region copies the arrays to
the device **once** and keeps them there for all time steps:

```c
/* heat_offload.c: an OpenMP target version of the Jacobi step
   e.g. nvc -mp=gpu heat_offload.c, clang -fopenmp --offload-arch=..., or gcc with offloading */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const int n = 4096, steps = 1000;
    double *u = calloc((size_t)n * n, sizeof *u), *v = calloc((size_t)n * n, sizeof *v);
    for (int j = 0; j < n; j++) u[j] = v[j] = 1.0;            /* hot top row */

    /* copy both arrays to the GPU once, keep them there for all steps, copy u back at the end */
    #pragma omp target data map(tofrom: u[0:n*n]) map(to: v[0:n*n])
    {
        for (int s = 0; s < steps; s++) {
            #pragma omp target teams distribute parallel for collapse(2)
            for (int i = 1; i < n - 1; i++)
                for (int j = 1; j < n - 1; j++)
                    v[i * n + j] = 0.25 * (u[(i - 1) * n + j] + u[(i + 1) * n + j]
                                         + u[i * n + j - 1] + u[i * n + j + 1]);
            double *t = u; u = v; v = t;   /* both are mapped, so the swap works on the GPU too;
                                              steps is even, so u ends as the original array */
        }
    }
    printf("u[1][n/2] = %f\n", u[n + n / 2]);
    free(u); free(v);
    return 0;
}
```

And with Numba, where you write the kernel per thread, exactly as in dist-300's CUDA lesson:

```python
from numba import cuda
import numpy as np

@cuda.jit
def jacobi_kernel(u, v):
    i, j = cuda.grid(2)                        # this thread's global 2D index
    if 1 <= i < u.shape[0] - 1 and 1 <= j < u.shape[1] - 1:
        v[i, j] = 0.25 * (u[i - 1, j] + u[i + 1, j] + u[i, j - 1] + u[i, j + 1])

u = cuda.to_device(np.zeros((4096, 4096)))     # explicit copy to the device
v = cuda.device_array_like(u)
threads = (16, 16)
blocks = ((4096 + 15) // 16, (4096 + 15) // 16)
for _ in range(1000):
    jacobi_kernel[blocks, threads](u, v)
    u, v = v, u
cuda.synchronize()
result = u.copy_to_host()
```

:::warning Timing GPU code
Kernel launches are **asynchronous**: the call returns as soon as the launch is queued, long
before the kernel finishes. Reading a CPU clock around a launch measures only the launch. Always
synchronise (`cp.cuda.Device().synchronize()`, `cuda.synchronize()`, `cudaDeviceSynchronize()`) before
reading the clock, or use GPU **events**, or a profiler: Nsight Systems shows the timeline of
transfers and kernels, Nsight Compute analyses one kernel against the roofline (AMD's equivalents
are rocprof and Omniperf). Exclude the first call too: it includes initialising the GPU context
and compiling kernels.
:::

## Keeping the GPU busy: residency, fusion and batching

Three rules cover most of the practical work of GPU porting.

**Keep data resident.** Allocate data on the device, do all the steps there, and copy back only
what you must (output every hundredth step, a few diagnostics). Move the *whole* time loop to the
GPU, including the "cheap" parts such as boundary conditions: a cheap step left on the CPU forces
two transfers per time step. Unified or managed memory lets the hardware move pages on demand,
which is convenient for porting, but you still pay for every page that moves.

**Fuse kernels.** An expression like `0.25 * (a + b + c + d)` in CuPy runs several kernels, each
reading and writing whole arrays in device memory: the temporaries problem of lesson 1 again, now
with a launch overhead added for each. Fusing them into one kernel (by writing a kernel, with
`cupy.fuse` or `ElementwiseKernel`, or by letting JAX's or PyTorch's compiler do it) reads each
input once and writes the output once.

**Batch small problems.** A GPU needs tens of thousands of threads in flight to hide its memory
latency. A kernel that works on a 100-element array, or a $3 \times 3$ solve, leaves it almost idle
and pays the full launch overhead. Instead, solve thousands of small problems in one **batched**
call (cuBLAS and CuPy have batched matrix products and solvers; `cp.linalg.solve` accepts a stack
of matrices). **CUDA graphs** record a fixed sequence of launches once and replay it with a single
launch, which removes most of the per-kernel overhead in time-stepping loops.

```python run
def separate(n, k, B=3e12, t_launch=5e-6):
    """k element-wise operations on n doubles, one kernel each (each reads 2 arrays, writes 1)."""
    return k * (t_launch + 24 * n / B)

def fused(n, k, B=3e12, t_launch=5e-6):
    """the same k operations in one kernel: read the k+1 inputs once, write once."""
    return t_launch + 8 * n * (k + 2) / B

for n in [1_000, 100_000, 10_000_000]:
    a, b = separate(n, 4), fused(n, 4)
    print(f"n = {n:>10,}: 4 separate kernels {a * 1e6:9.1f} us, fused {b * 1e6:9.1f} us, gain {a / b:4.1f}x")
```

For small arrays the launches dominate and fusion gains the number of kernels; for large arrays
it gains the ratio of memory traffic. Either way, fewer, bigger kernels win.

## Precision: a free factor of two, or of sixty-four

GPUs execute lower-precision arithmetic much faster. On data-centre GPUs, single precision
(FP32) runs at about twice the rate of double (FP64), and specialised **tensor cores** perform
matrix multiply-accumulates in FP16, BF16, TF32 or FP8 at ten or more times the FP64 rate. On
consumer and workstation GPUs, FP64 often runs at only $1/64$ of the FP32 rate. Lower precision
also halves the bytes per number, doubling the effective bandwidth for memory-bound kernels.

| Format | Bits | Significant decimal digits | Unit roundoff |
|---|---|---|---|
| FP64 (double) | 64 | about 16 | $1.1 \times 10^{-16}$ |
| FP32 (single) | 32 | about 7 | $6.0 \times 10^{-8}$ |
| TF32 (tensor cores) | 19 used | about 3-4 | $4.9 \times 10^{-4}$ |
| BF16 | 16 | about 2-3 | $3.9 \times 10^{-3}$ |
| FP16 (half) | 16 | about 3 | $4.9 \times 10^{-4}$ |

Whether a computation tolerates lower precision is a question about its **conditioning** and
**error accumulation** (sci-200 lesson 6, sci-300 lesson 1), not about the hardware. Long sums,
ill-conditioned linear systems and small differences of large numbers are dangerous; many
simulations with noisy inputs, and most machine learning, are fine. The most useful technique is
**mixed precision**: do the expensive part in low precision, and a cheap correction in high
precision.

:::example Mixed-precision iterative refinement
**Problem.** Solve $Ax = b$ to full double-precision accuracy while doing the $O(n^3)$ LU
factorisation in single precision, which on a GPU runs at least twice, and on some GPUs 64 times,
as fast.

**Plan.** Factorise $A$ once in FP32. Solve, then repeat: compute the residual $r = b - Ax$ in
FP64 ($O(n^2)$ work), solve $A\,d = r$ with the *same* FP32 factors, and update $x \leftarrow x +
d$. Each step gains roughly as many digits as FP32 provides, as long as $\kappa(A)\, u_{32} \ll 1$.

**Solution.**

```python run
import numpy as np
import scipy.linalg as sl

rng = np.random.default_rng(0)
n = 400
A = rng.standard_normal((n, n)) + 2 * np.sqrt(n) * np.eye(n)    # a well-conditioned matrix
x_true = rng.standard_normal(n)
b = A @ x_true
print(f"condition number: {np.linalg.cond(A):.1f}")

lu32 = sl.lu_factor(A.astype(np.float32))                     # the O(n^3) work, in single precision
x = sl.lu_solve(lu32, b.astype(np.float32)).astype(np.float64)
for k in range(5):
    err = np.linalg.norm(x - x_true) / np.linalg.norm(x_true)
    print(f"iteration {k}: relative error {err:.2e}")
    r = b - A @ x                                             # residual in double precision: O(n^2)
    d = sl.lu_solve(lu32, r.astype(np.float32))                # correction from the cheap factors
    x = x + d.astype(np.float64)

x64 = np.linalg.solve(A, b)
print(f"plain double-precision solve: {np.linalg.norm(x64 - x_true) / np.linalg.norm(x_true):.2e}")
```

1. The single-precision solve alone is accurate to about $10^{-7}$, as expected from FP32.
2. Each refinement step multiplies the error by about $\kappa(A) \cdot u_{32}$; after two steps
   the error is at the double-precision level, as good as a full FP64 solve.
3. The refinement costs $O(n^2)$ per step, negligible next to the $O(n^3)$ factorisation done in
   the fast precision.

**Check.** Compare with the FP64 solve: both reach about $10^{-16}$. For an ill-conditioned matrix
with $\kappa \approx 10^8$, $\kappa u_{32} > 1$ and the iteration would not converge; production
codes (in MAGMA, cuSOLVER and LAPACK's `dsgesv`) detect that and fall back to FP64. Variants using
FP16 tensor cores with GMRES-based refinement reach FP64 accuracy at several times the FP64 speed;
several of the fastest results on the HPL-MxP benchmark of mixed-precision supercomputer
performance use exactly this idea.
:::

## GPUs on a cluster

A GPU node typically has 4 to 8 GPUs and one or two CPUs. The standard arrangement is **one MPI
rank per GPU**, each rank owning a subdomain and its GPU, with the CPU cores mostly idle or
handling input and output. Three points matter:

* **Memory capacity** is the first limit. A GPU with 80 GB holds a $2000^3$ grid of one double
  variable but not several variables of it; the problem size sets the *minimum* number of GPUs.
  Strong scaling across GPUs then quickly runs into the surface-to-volume limits of lesson 5,
  because each GPU computes so fast that halo exchanges become relatively expensive.
* **GPU-aware MPI** lets you pass device pointers straight to `MPI_Send` and `MPI_Isend`; the
  library moves the data over the fastest path (a direct GPU-to-GPU link inside the node, RDMA from
  GPU memory over the network between nodes) instead of copying through host memory.
* **Affinity**: bind each rank to the CPU cores and network adapter closest to its GPU; SLURM's
  `--gpus-per-task` and `--gpu-bind` options do this (lesson 7).

GPUs pay most for codes whose hot loops are data-parallel, regular and run many times on data that
stays resident: dense linear algebra, FFTs, stencils, particle interactions, Monte Carlo with many
independent samples, and neural networks. They pay least for code dominated by branches, pointer
chasing, small problems or input and output.

:::warning Common mistakes
1. **Porting one kernel and copying data back and forth every step.** Move the whole loop, keep
   data resident, and copy only output.
2. **Timing without synchronisation.** GPU launches are asynchronous; you will measure only the
   launch. Synchronise, use events, or use a profiler.
3. **Many tiny kernels.** Each costs microseconds to launch and leaves the GPU mostly idle. Fuse,
   batch, or use graphs.
4. **Assuming FP64 is fast everywhere.** Check the FP64 rate of your GPU; on many it is 1/64 of
   FP32. Conversely, do not switch to FP32 without checking that the problem's conditioning allows
   it.
5. **Forgetting device memory limits.** Out-of-memory errors appear only at full problem size;
   estimate memory before porting, including temporaries, which CuPy and PyTorch create just as
   NumPy does.
6. **Divergence and uncoalesced access** (dist-300 lesson 6). SoA layouts and branch-free code
   (lesson 3) matter even more on GPUs, with 32 or 64 lanes per warp or wavefront.
:::

:::quiz Quick check
- q: "A kernel adds two vectors of $10^8$ doubles once. The inputs start in CPU memory and the result is needed there. Why is the GPU slower?"
  options: ["GPUs cannot add doubles", "The 2.4 GB that must cross a 25 GB/s link take longer than the CPU needs to do the whole operation in its own memory", "The kernel has warp divergence", "GPU memory bandwidth is lower than CPU memory bandwidth"]
  answer: B
  solution: |
    1. Two inputs and one output of $8 \times 10^8$ bytes each: 2.4 GB must cross the link.
    2. At 25 GB/s that is about 0.1 s; the CPU streams the same bytes from its own memory at about 300 GB/s in 8 ms.
    3. A is false; C does not apply (no branches); D is false: GPU memory is about 10 times faster. The link is the bottleneck.
- q: "Which practices make a GPU port efficient? Select all that apply."
  type: multi
  options: ["Keep arrays on the device for the whole time loop", "Fuse several element-wise operations into one kernel", "Launch one kernel per small 3 x 3 problem", "Synchronise before reading the timer"]
  answer: [A, B, D]
  solution: |
    1. A avoids link transfers every step.
    2. B cuts launches and memory traffic.
    3. C is the opposite of good practice: tiny kernels are dominated by launch overhead; batch them.
    4. D is needed for correct timing, because launches are asynchronous.
- q: "Mixed-precision iterative refinement with an FP32 factorisation reaches FP64 accuracy only if:"
  options: ["The matrix is symmetric", "$\\kappa(A)$ times the FP32 unit roundoff is well below 1", "The residual is also computed in FP32", "The matrix is smaller than 1000 x 1000"]
  answer: B
  solution: |
    1. Each refinement step reduces the error by a factor of about $\kappa(A)\, u_{32}$.
    2. If that factor is below 1 (in practice, well below), the error shrinks geometrically down to the FP64 level.
    3. Symmetry (A) and size (D) are irrelevant. The residual must be computed in FP64 (C is wrong): that is where the extra accuracy comes from.
- q: "A memory-bound stencil runs at 90% of the CPU's 300 GB/s. Roughly what speed-up can a GPU with 3 TB/s give, with data resident on the GPU?"
  options: ["About 2", "About 10", "About 100", "About 1000"]
  answer: B
  solution: |
    1. A memory-bound kernel runs at a speed proportional to bandwidth.
    2. The bandwidth ratio is $3000/300 = 10$; at similar efficiency, about 10 times faster.
    3. Factors of 100 or more reported in papers usually compare against unoptimised CPU code.
:::

## Exercises

:::exercise [easy] Will it fit, and how long to copy?
Write `gpu_memory_gb(n_cells, variables, bytes_per_value=8, temporaries=0)` returning the memory
in GB (1 GB = $10^9$ bytes) needed to store `variables` arrays of `n_cells` values plus
`temporaries` more arrays of the same size, and `copy_time(nbytes, bandwidth=25e9,
latency=10e-6)` returning the time to copy `nbytes` across the link.

```python starter
def gpu_memory_gb(n_cells, variables, bytes_per_value=8, temporaries=0):
    # your code here
    pass

def copy_time(nbytes, bandwidth=25e9, latency=10e-6):
    # your code here
    pass
```

```python tests
assert abs(gpu_memory_gb(1000**3, 1) - 8.0) < 1e-12
assert abs(gpu_memory_gb(2000**3, 5, temporaries=3) - 512.0) < 1e-9, "5 variables + 3 temporaries of 64 GB"
assert abs(gpu_memory_gb(1024**3, 2, bytes_per_value=4) - 8.589934592) < 1e-9
assert abs(copy_time(25e9) - (1.0 + 10e-6)) < 1e-12
assert abs(copy_time(0) - 10e-6) < 1e-15
```

:::solution
```python
def gpu_memory_gb(n_cells, variables, bytes_per_value=8, temporaries=0):
    return n_cells * (variables + temporaries) * bytes_per_value / 1e9

def copy_time(nbytes, bandwidth=25e9, latency=10e-6):
    return latency + nbytes / bandwidth
```
A $2000^3$ grid of five doubles with three temporaries needs 512 GB: at least seven 80 GB GPUs
before any halos, which is why memory capacity, not speed, often fixes how many GPUs a run needs.
Copying 25 GB over PCIe takes a full second, enough for a GPU to do thousands of stencil sweeps on
resident data.
:::
:::

:::exercise [easy] The GPU roofline
Write `attainable(I, P, B)` (the roofline bound in FLOP/s), and `speedup_bound(I, cpu, gpu)` that
returns the ratio of GPU to CPU attainable rates for a kernel of intensity `I`, where `cpu` and
`gpu` are `(P, B)` pairs.

```python starter
def attainable(I, P, B):
    # your code here
    pass

def speedup_bound(I, cpu, gpu):
    # your code here
    pass
```

```python tests
cpu, gpu = (3e12, 300e9), (30e12, 3e12)
assert attainable(0.25, *gpu) == 0.75e12
assert attainable(100, *gpu) == 30e12
assert abs(speedup_bound(0.25, cpu, gpu) - 10) < 1e-12
assert abs(speedup_bound(1000, cpu, gpu) - 10) < 1e-12
cpu2 = (3e12, 400e9)
assert abs(speedup_bound(0.1, cpu2, gpu) - 7.5) < 1e-12
assert abs(speedup_bound(8, cpu2, gpu) - 24e12 / 3e12) < 1e-12, "between the two ridge points"
```

:::solution
```python
def attainable(I, P, B):
    return min(P, I * B)

def speedup_bound(I, cpu, gpu):
    return attainable(I, *gpu) / attainable(I, *cpu)
```
For memory-bound kernels the bound is the bandwidth ratio; for compute-bound ones the peak ratio;
between the two ridge points (here 7.5 FLOP/byte on the CPU and 10 on the GPU) it can be larger
than either, because the kernel is compute-bound on the CPU but still memory-bound on the GPU.
These bounds assume data already in device memory: add the transfers separately.
:::
:::

:::exercise [medium] Break-even size for offloading a matrix product
A matrix product of two `n x n` double matrices is computed on the CPU at `P_cpu` FLOP/s, or on
the GPU, which needs to copy `A` and `B` in and `C` out (`24 n^2` bytes) at `B_link`, plus a launch
overhead `t_launch`, and then computes at `P_gpu`. Write `offload_wins(n, P_cpu, P_gpu, B_link,
t_launch)` returning `True` if the GPU is faster, and `break_even_n(...)` returning the smallest `n`
(searching `n = 1, 2, 3, ...` up to 100,000) for which it wins, or `None`.

```python starter
def offload_wins(n, P_cpu, P_gpu, B_link, t_launch):
    # your code here
    pass

def break_even_n(P_cpu, P_gpu, B_link, t_launch):
    # your code here
    pass
```

```python tests
args = (1e12, 20e12, 25e9, 10e-6)
assert not offload_wins(100, *args)
assert offload_wins(2000, *args)
n = break_even_n(*args)
assert offload_wins(n, *args) and not offload_wins(n - 1, *args)
assert 400 < n < 700, n
assert break_even_n(1e12, 0.5e12, 25e9, 10e-6) is None, "a slower GPU never wins"
assert break_even_n(1e12, 20e12, 100e9, 10e-6) < n, "a faster link lowers the break-even size"
```

:::hint
CPU time `2 n^3 / P_cpu`; GPU time `24 n^2 / B_link + t_launch + 2 n^3 / P_gpu`. A simple loop
over `n` is fine. If the GPU's FLOP rate is not higher, return `None` straight away.
:::

:::solution
```python
def offload_wins(n, P_cpu, P_gpu, B_link, t_launch):
    t_cpu = 2 * n**3 / P_cpu
    t_gpu = 24 * n * n / B_link + t_launch + 2 * n**3 / P_gpu
    return t_gpu < t_cpu

def break_even_n(P_cpu, P_gpu, B_link, t_launch):
    if P_gpu <= P_cpu:
        return None
    for n in range(1, 100_001):
        if offload_wins(n, P_cpu, P_gpu, B_link, t_launch):
            return n
    return None
```
The work grows like $n^3$ and the transfer like $n^2$, so beyond some size the GPU always wins,
here around $n \approx 500$. Libraries that pick automatically between CPU and GPU (some BLAS
wrappers do) use exactly such a threshold. With data already on the device, the break-even is far
lower, limited only by the launch overhead.
:::
:::

:::exercise [medium] Fusing a chain of kernels
A chain of `k` element-wise operations on arrays of `n` doubles is run either as `k` separate
kernels, each reading two arrays and writing one (`24 n` bytes) and paying `t_launch`, or as one
fused kernel that reads `k + 1` input arrays once and writes one output (`8 n (k + 2)` bytes),
paying `t_launch` once. Write `separate(n, k, B, t_launch)`, `fused(n, k, B, t_launch)` and
`fusion_gain(n, k, B, t_launch)` (the ratio separate/fused). Then write `gain_limits(k)` returning
the pair `(small_n_limit, large_n_limit)` of the gain as `n -> 0` and `n -> infinity`.

```python starter
def separate(n, k, B, t_launch):
    # your code here
    pass

def fused(n, k, B, t_launch):
    # your code here
    pass

def fusion_gain(n, k, B, t_launch):
    # your code here
    pass

def gain_limits(k):
    # your code here
    pass
```

```python tests
B, tl = 3e12, 5e-6
assert abs(separate(1e6, 4, B, tl) - 4 * (tl + 24e6 / B)) < 1e-15
assert abs(fused(1e6, 4, B, tl) - (tl + 8e6 * 6 / B)) < 1e-15
assert abs(fusion_gain(10, 4, B, tl) - 4) < 0.01, "tiny arrays: the gain is the number of launches saved"
assert abs(fusion_gain(1e12, 4, B, tl) - 2) < 0.01, "huge arrays: 96 n bytes against 48 n"
assert gain_limits(4) == (4, 2.0)
assert gain_limits(1) == (1, 1.0)
```

:::solution
```python
def separate(n, k, B, t_launch):
    return k * (t_launch + 24 * n / B)

def fused(n, k, B, t_launch):
    return t_launch + 8 * n * (k + 2) / B

def fusion_gain(n, k, B, t_launch):
    return separate(n, k, B, t_launch) / fused(n, k, B, t_launch)

def gain_limits(k):
    return k, 3 * k / (k + 2)
```
For tiny arrays only launches matter, and fusing `k` kernels into one saves a factor `k`. For huge
arrays only bytes matter: `24 k n` against `8 (k + 2) n`, a ratio `3k / (k + 2)` that approaches 3
for long chains (each intermediate is no longer written and re-read). Either way fusion never
loses in this model, which is why array compilers (JAX's XLA, PyTorch's `torch.compile`, CuPy's
`fuse`) do it automatically, and why hand-written kernels for hot loops still pay.
:::
:::

:::exercise [hard] Mixed-precision iterative refinement
Write `refine(A, b, iters)` that factorises `A` once in single precision with
`scipy.linalg.lu_factor`, then performs `iters` steps of refinement with residuals computed in
double precision, and returns `(x, history)` where `history` lists the norm of the residual
`b - A x` (in double precision) before each refinement step and once more at the end, so it has
`iters + 1` entries.

```python starter
import numpy as np
import scipy.linalg as sl

def refine(A, b, iters):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
n = 200
A = rng.standard_normal((n, n)) + 2 * np.sqrt(n) * np.eye(n)
x_true = rng.standard_normal(n)
b = A @ x_true
x, hist = refine(A, b, 4)
assert x.dtype == np.float64 and len(hist) == 5
rel = np.linalg.norm(x - x_true) / np.linalg.norm(x_true)
assert rel < 1e-14, f"should reach double-precision accuracy, got {rel:.1e}"
assert hist[0] / np.linalg.norm(b) > 1e-9, "the first, single-precision solution is only FP32-accurate"
assert hist[2] < hist[0] * 1e-5, "each step should gain several digits"
x0, h0 = refine(A, b, 0)
assert len(h0) == 1 and np.linalg.norm(x0 - x_true) / np.linalg.norm(x_true) > 1e-9
```

:::hint
`lu = sl.lu_factor(A.astype(np.float32))`; `x = sl.lu_solve(lu, b.astype(np.float32)).astype(np.float64)`.
In the loop: `r = b - A @ x` (all float64), append `np.linalg.norm(r)`, then
`x = x + sl.lu_solve(lu, r.astype(np.float32)).astype(np.float64)`. After the loop append the final
residual norm.
:::

:::solution
```python
import numpy as np
import scipy.linalg as sl

def refine(A, b, iters):
    lu = sl.lu_factor(A.astype(np.float32))
    x = sl.lu_solve(lu, b.astype(np.float32)).astype(np.float64)
    history = []
    for _ in range(iters):
        r = b - A @ x
        history.append(np.linalg.norm(r))
        d = sl.lu_solve(lu, r.astype(np.float32)).astype(np.float64)
        x = x + d
    history.append(np.linalg.norm(b - A @ x))
    return x, history
```
The key is *where* each precision is used. The residual `b - A x` involves cancellation between
nearly equal quantities, so it must be computed in double precision; the correction `d` only
needs to be roughly right, because the next residual measures and fixes its error. Each step
multiplies the error by about $\kappa(A) u_{32}$, here about $10^{-6}$, so two or three steps reach
double precision. On hardware where FP32 (or FP16 with tensor cores) is much faster than FP64,
this gives FP64 answers at close to low-precision speed.
:::
:::

:::exercise [hard] A data-parallel Ising sweep
On a GPU, the sequential Metropolis sweep of lesson 4 is replaced by a **checkerboard** update:
colour site `(i, j)` black if `(i + j)` is even and white otherwise. No two sites of the same colour
are neighbours, so all black sites can be updated at once, then all white sites. Write
`checkerboard_sweep(s, beta, rand)` using only whole-array NumPy operations (no Python loops over
sites): for each colour, compute every site's neighbour sum with `np.roll`, `dE = 2 * s * nb`,
accept where the site has that colour and (`dE <= 0` or `rand < exp(-beta * dE)`), and flip the
accepted spins. `rand` has the shape of `s` (one number per site per sweep). Modify `s` in place
and return `(accepted, dE_total)`. Assume `L` is even.

```python starter
import numpy as np

def checkerboard_sweep(s, beta, rand):
    # your code here
    pass
```

```python tests
import numpy as np

def energy(s):
    return -int((s * np.roll(s, 1, 0)).sum() + (s * np.roll(s, 1, 1)).sum())

rng = np.random.default_rng(9)
s0 = rng.choice([-1, 1], size=(8, 8)).astype(np.int64)
s = s0.copy()
acc, dE = checkerboard_sweep(s, 0.0, rng.random((8, 8)))
assert acc == 64 and np.array_equal(s, -s0), "beta = 0: every site flips once"
s = np.ones((6, 6), dtype=np.int64)
assert checkerboard_sweep(s, 5.0, np.full((6, 6), 0.5)) == (0, 0.0)
for beta in (0.3, 0.44, 0.8):
    s = rng.choice([-1, 1], size=(16, 16)).astype(np.int64)
    e0 = energy(s)
    acc, dE = checkerboard_sweep(s, beta, rng.random((16, 16)))
    assert energy(s) - e0 == dE, "the accepted energy changes must add up exactly"
s = rng.choice([-1, 1], size=(32, 32)).astype(np.int64)
for _ in range(300):
    checkerboard_sweep(s, 1.0, rng.random((32, 32)))
assert abs(s.mean()) > 0.9, "at low temperature (T = 1) the lattice orders"
```

:::hint
`colour = (np.add.outer(np.arange(L), np.arange(L)) % 2)`. For `c` in `(0, 1)`: `nb =
np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)`, `dE = 2 * s * nb`,
`flip = (colour == c) & ((dE <= 0) | (rand < np.exp(-beta * dE)))`. Then `s[flip] *= -1`, and add
`flip.sum()` and `dE[flip].sum()` to the totals. Recompute `nb` for the second colour, because the
first colour's flips changed it.
:::

:::solution
```python
import numpy as np

def checkerboard_sweep(s, beta, rand):
    L = s.shape[0]
    colour = np.add.outer(np.arange(L), np.arange(L)) % 2
    accepted, dE_total = 0, 0.0
    for c in (0, 1):
        nb = np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)
        dE = 2.0 * s * nb
        with np.errstate(over="ignore"):
            prob = np.exp(-beta * dE)
        flip = (colour == c) & ((dE <= 0) | (rand < prob))
        s[flip] *= -1
        accepted += int(flip.sum())
        dE_total += float(dE[flip].sum())
    return accepted, dE_total
```
Within one colour every site's neighbours have the other colour and do not change during the
half-sweep, so all the `dE` values are exact simultaneously and the energy bookkeeping balances,
just as in the sequential sweep. The update is now two big data-parallel operations, ideal for
SIMD units and GPUs, where each thread handles one site; it is how Ising and lattice models run on
GPUs. `L` must be even, or the periodic boundary would make two sites of the same colour
neighbours. The Markov chain differs from the sequential sweep's, but it satisfies the same
balance condition, so it samples the same equilibrium distribution, as the ordering test shows.
:::
:::

:::summary
- GPUs offer about 10 times a CPU's compute and memory bandwidth, behind a **link** about 10 times slower than CPU memory. Model offload as transfers + launches + kernel roofline time.
- Offload pays when data is **reused** on the device: many FLOP per byte crossing the link, or many steps between transfers. Compute FLOP per transferred byte before porting.
- Routes, from least effort: GPU **libraries**, NumPy-like array libraries (**CuPy**, JAX, PyTorch), Numba kernels, **directives** (OpenMP target, OpenACC), and CUDA, HIP or SYCL kernels (or Kokkos for portability).
- Keep data **resident**, **fuse** kernels, **batch** small problems; time with synchronisation, events or Nsight.
- Lower precision is faster (2x for FP32 on data-centre GPUs, up to 64x on consumer ones, far more with tensor cores). **Mixed-precision iterative refinement** gets FP64 accuracy from an FP32 factorisation when $\kappa(A) u_{32} \ll 1$.
- On clusters: one rank per GPU, **GPU-aware MPI**, correct affinity; memory capacity sets the minimum GPU count, and fast GPUs make halo exchanges relatively costly.
- Data-parallel reformulations, such as the **checkerboard** update, turn sequential algorithms into GPU-friendly ones.
:::
