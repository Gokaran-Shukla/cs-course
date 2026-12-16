---
title: "Domain-specific accelerators"
minutes: 120
objectives:
  - "Explain why the end of Dennard scaling pushed architects towards domain-specific accelerators"
  - "Estimate energy from operation and data-movement costs, and explain why data movement dominates"
  - "Simulate a systolic array performing matrix multiplication cycle by cycle, and compute its utilisation"
  - "Quantise tensors to 8-bit integers and reason about the accuracy, energy and overflow trade-offs"
  - "Compare CPUs, GPUs, FPGAs and ASICs, and apply Hennessy and Patterson's guidelines for accelerator design"
---

Around 2013, Google's engineers did a back-of-the-envelope calculation: if every Android user spoke
to voice search for three minutes a day, the speech-recognition neural networks would need roughly
twice as many data centres as the company then had. Building them with CPUs was out of the question,
and GPUs of the day were not efficient enough. Fifteen months later Google had the first **Tensor
Processing Unit** in production: a chip that could do almost nothing except multiply matrices of
8-bit integers, and did that 15 to 30 times faster than contemporary CPUs and GPUs, with 30 to 80 times
better performance per watt (as reported by Norman Jouppi and colleagues in *In-Datacenter Performance
Analysis of a Tensor Processing Unit*, 2017). This lesson is about why giving up generality buys so
much, how the TPU's core, a **systolic array**, works, and how to think about designing hardware for a
domain.

## Why specialise?

For forty years, general-purpose processors got faster "for free": Moore's law doubled transistors
every two years, and Dennard scaling kept the power per chip constant. Lessons 1 to 4 traced what
happened next: Dennard scaling ended around 2005, so power became the limit; ILP ran into diminishing
returns; multicore ran into Amdahl's law and into power again (not all cores can run at full speed at
once, the so-called **dark silicon** problem). Moore's law itself has slowed. If transistors are no
longer getting much cheaper or more efficient, the remaining way to get more performance per watt is to
use them better for the work that matters most.

A general-purpose core spends most of its energy *not computing*. For each add or multiply it must
fetch an instruction, decode it, rename its registers, place it in a reservation station, wake it up,
bypass the result, and commit it through the ROB, and the data travels through several levels of cache.
Mark Horowitz's widely cited estimates for a 45 nm process (ISSCC 2014) show the scale of the problem:

| Operation | Energy (pJ) |
|---|---|
| 8-bit integer add | 0.03 |
| 32-bit integer add | 0.1 |
| 8-bit integer multiply | 0.2 |
| 32-bit integer multiply | 3.1 |
| 16-bit floating-point multiply | 1.1 |
| 32-bit floating-point add | 0.9 |
| 32-bit floating-point multiply | 3.7 |
| 32-bit read from an 8 KB SRAM | 10 |
| 32-bit read from a 1 MB SRAM | 100 |
| 32-bit read from DRAM | about 1,300 to 2,600 |

```python run
E = {"add8": 0.03, "add32": 0.1, "mul8": 0.2, "mul32": 3.1, "fmul16": 1.1,
     "fadd32": 0.9, "fmul32": 3.7, "sram8k": 10, "sram1m": 100, "dram": 2000}   # pJ

mac_fp32 = E["fmul32"] + E["fadd32"]
mac_int8 = E["mul8"] + E["add32"]          # 8-bit multiply, 32-bit accumulate
print(f"fp32 multiply-add: {mac_fp32:.1f} pJ;  int8 multiply-add: {mac_int8:.2f} pJ "
      f"({mac_fp32 / mac_int8:.0f}x less)")
for where in ("sram8k", "sram1m", "dram"):
    operands = 2 * E[where]
    print(f"fetching both fp32 operands from {where:6}: {operands:7.0f} pJ = "
          f"{operands / mac_fp32:6.0f} times the arithmetic")
```

Two conclusions drive every accelerator design:

1. **Data movement dominates.** Reading the operands of a multiply-add from DRAM costs about a
   thousand times more than the arithmetic. Even a large on-chip SRAM costs fifty times more. Energy is
   saved by keeping data close to the arithmetic and reusing each value many times once it is there.
2. **Small data types are much cheaper.** An 8-bit multiply-add costs about 15 times less energy than a
   32-bit floating-point one, and its circuit is many times smaller, so far more of them fit on a chip.

:::example The energy of a neural-network layer
**Problem.** A fully connected layer computes $y = Wx$ with a $4096 \times 4096$ weight matrix. Estimate
the energy per input with the 45 nm table for (a) fp32 on a design that fetches every weight from DRAM
for every input; (b) fp32 with a batch of 64 inputs, each weight fetched from DRAM once per batch and then
reused from registers for all 64 inputs; (c) the same with int8 weights and int8 multiply, int32 add.

**Plan.** Count multiply-adds ($4096^2$ per input) and DRAM traffic (the weights; the inputs and outputs
are tiny in comparison), then divide the per-batch energy by the batch size.

**Solve.**

```python run
E = {"mul8": 0.2, "add32": 0.1, "fadd32": 0.9, "fmul32": 3.7, "dram32": 2000}   # pJ

n = 4096
macs = n * n                                  # per input
def per_input_mj(mac_pj, dram_words_per_batch, batch):
    total = macs * batch * mac_pj + dram_words_per_batch * E["dram32"]
    return total / batch / 1e9                # pJ -> mJ

fp32_mac = E["fmul32"] + E["fadd32"]
int8_mac = E["mul8"] + E["add32"]
cases = {"(a) fp32, batch 1": per_input_mj(fp32_mac, macs, 1),
         "(b) fp32, batch 64": per_input_mj(fp32_mac, macs, 64),
         "(c) int8, batch 64": per_input_mj(int8_mac, macs / 4, 64)}   # 4 int8 weights per 32-bit word
for name, mj in cases.items():
    print(f"{name:20}: {mj:8.3f} mJ per input")
print(f"arithmetic alone, fp32: {macs * fp32_mac / 1e9:.3f} mJ per input")
```

1. (a) 16.8 million multiply-adds cost 0.077 mJ, but reading 16.8 million weights from DRAM costs about
   34 mJ: 99.8% of the energy is moving weights.
2. (b) Batching divides the DRAM energy by 64: about 0.6 mJ per input, a 56-fold saving with the same
   arithmetic.
3. (c) Int8 weights quarter the DRAM traffic and cut the arithmetic energy by 15: about 0.14 mJ per
   input, over 200 times less than (a).

**Check.** Neither batching nor quantisation makes the arithmetic itself much faster; both attack data
movement. That is guideline 1 and guideline 4 of the next section, and the reason the TPU's designers
chose a large on-chip memory, weight reuse in a systolic array, and 8-bit integers.
:::

## Guidelines for domain-specific architectures

A **domain-specific architecture** (**DSA**), or **accelerator**, is a processor tailored to one class
of problems: neural networks, video encoding, cryptography, genomics, graphics, network packet
processing. Unlike a fixed-function circuit, it is still programmable within its domain. In *Computer
Architecture: A Quantitative Approach* (6th edition, chapter 7), Hennessy and Patterson distil five
guidelines from successful DSAs:

1. **Use dedicated memories to minimise the distance data moves.** Replace hardware-managed caches with
   software-controlled scratchpads and buffers sized for the domain, so that the compiler or programmer
   decides exactly what lives on chip.
2. **Invest the resources saved by dropping advanced microarchitecture into more arithmetic units or
   bigger memories.** No branch predictors, no out-of-order windows, no speculation: the domain's
   programs do not need them.
3. **Use the easiest form of parallelism that matches the domain.** Neural networks are dense linear
   algebra, so SIMD-style and systolic parallelism suffice; there is no need for the flexibility of
   multithreading.
4. **Reduce data size and type to the simplest needed for the domain.** 8-bit integers or 16-bit
   floating point (and now formats as small as 4 bits) instead of 32 or 64 bits.
5. **Use a domain-specific programming language to port code to the DSA.** Programs are written in
   TensorFlow, PyTorch or JAX, and compilers such as XLA map them onto the accelerator; programmers never
   see its instruction set.

The original TPU follows all five: a 256 × 256 array of 8-bit multiply-accumulate units (65,536 of them),
28 MiB of software-managed on-chip memory for activations and accumulators, a handful of CISC-style
instructions issued by the host over PCIe, no caches, no branch prediction, and TensorFlow on top.
At 700 MHz its peak is $65{,}536 \times 2 \times 0.7 \times 10^9 \approx 92$ tera-operations per second.

## The systolic array

How do you feed 65,536 multipliers every cycle without 65,536 memory ports? H. T. Kung's answer
(*Why Systolic Architectures?*, 1982) is the **systolic array**: a grid of simple **processing elements**
(**PEs**) that pass data to their neighbours in a regular rhythm, like blood pumped through the body.
Each value read from memory is used by an entire row or column of PEs as it flows past, so memory
bandwidth grows with the *edge* of the array while the computation grows with its *area*.

The **output-stationary** variant computes $C = AB$ for $n \times n$ matrices on an $n \times n$ grid.
PE $(i, j)$ holds the accumulator for $C_{ij}$:

* rows of $A$ enter from the left, one row per PE row, and move one PE to the right each cycle;
* columns of $B$ enter from the top and move one PE down each cycle;
* each cycle, every PE multiplies the $a$ and $b$ values it holds and adds the product to its accumulator.

To make $a_{ik}$ and $b_{kj}$ meet at PE $(i, j)$ in the same cycle, the inputs are **skewed**: row $i$ of
$A$ is delayed by $i$ cycles and column $j$ of $B$ by $j$ cycles. Then $a_{ik}$ and $b_{kj}$ both arrive at
PE $(i, j)$ in cycle $t = i + j + k$. The last product, at PE $(n-1, n-1)$ with $k = K - 1$, happens in
cycle $K + 2n - 3$, so the whole product takes $K + 2(n - 1)$ cycles.

```text
              b00 b01 b02           column j of B delayed by j cycles
                  b10 b11 b12
                      b20 b21 b22
                 |   |   |
  a02 a01 a00 -> PE00 PE01 PE02     row i of A delayed by i cycles
  a12 a11 a10 ->   PE10 PE11 PE12
  a22 a21 a20 ->     PE20 PE21 PE22
```

The simulation below models every register of every PE, cycle by cycle, and checks the result against
NumPy.

```python run
import numpy as np

def systolic_matmul(A, B, show=False):
    """Output-stationary n x n systolic array computing A @ B (A is n x K, B is K x n)."""
    n, K = A.shape
    a_reg = np.zeros((n, n), dtype=np.int64)      # value of A held in each PE
    b_reg = np.zeros((n, n), dtype=np.int64)      # value of B held in each PE
    acc = np.zeros((n, n), dtype=np.int64)        # C accumulates in place
    cycles = K + 2 * (n - 1)
    for t in range(cycles):
        new_a = np.zeros_like(a_reg)
        new_b = np.zeros_like(b_reg)
        new_a[:, 1:] = a_reg[:, :-1]              # A moves one PE to the right
        new_b[1:, :] = b_reg[:-1, :]              # B moves one PE down
        for i in range(n):                        # skewed inputs at the edges
            k = t - i
            new_a[i, 0] = A[i, k] if 0 <= k < K else 0
            new_b[0, i] = B[k, i] if 0 <= k < K else 0
        a_reg, b_reg = new_a, new_b
        acc += a_reg * b_reg                      # every PE does one multiply-add
        if show:                                  # PE (i, j) works when 0 <= t - i - j < K
            busy = sum(1 for i in range(n) for j in range(n) if 0 <= t - i - j < K)
            print(f"cycle {t}: {busy} of {n * n} PEs doing useful work")
    return acc, cycles

A = np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]])
B = np.array([[1, 0, 2], [0, 1, 0], [3, 0, 1]])
C, cycles = systolic_matmul(A, B, show=True)
print(C)
print("matches numpy:", np.array_equal(C, A @ B), "| cycles:", cycles)

rng = np.random.default_rng(0)
A = rng.integers(-128, 128, (16, 64))
B = rng.integers(-128, 128, (64, 16))
C, cycles = systolic_matmul(A, B)
macs = 16 * 64 * 16
print(f"16x16 array, K = 64: correct = {np.array_equal(C, A @ B)}, {cycles} cycles, "
      f"utilisation {macs / (cycles * 16 * 16):.0%}")
```

The small example shows the wave of activity: the array **fills** (one PE busy, then three, then six),
peaks at seven of nine (full occupancy needs $K \ge 2n - 1$), then **drains**. With $K = 64$ on a $16 \times 16$
array, utilisation is $64 / (64 + 30) = 68\%$; for long $K$ it approaches 100%.

The TPU uses the **weight-stationary** variant: each PE holds one weight of the neural network layer
while activations flow through from the left and partial sums flow down and out of the bottom. Weights
are loaded once and reused for every input in a batch, which is exactly guideline 1: the most-reused
data never moves. Which operand stays still (outputs, weights or inputs) is the central design choice
of every neural-network accelerator; the **Eyeriss** project (Yu-Hsin Chen, Joel Emer and Vivienne Sze,
2016) studied these **dataflows** systematically and proposed a "row-stationary" one for convolutions.

:::example Is a 256 × 256 array a good idea for every layer?
**Problem.** A $256 \times 256$ output-stationary array (like the TPU's size) processes matrix products
tile by tile: each $256 \times 256$ tile of the output takes $K + 2 \times 255$ cycles, tiles run one after
another, and partial tiles waste the unused PEs. What is the utilisation for (a) a large layer with
$M = N = 2048$, $K = 2048$; (b) a layer with $M = 8$ (a batch of 8 inputs), $N = 2048$, $K = 2048$; (c)
a layer with $K = 64$?

**Plan.** Count output tiles $\lceil M/256 \rceil \lceil N/256 \rceil$, total cycles, useful
multiply-accumulates $MKN$, and divide by the PE-cycles available.

**Solve.**

```python run
import math

def utilisation(m, k, n, size=256):
    tiles = math.ceil(m / size) * math.ceil(n / size)
    cycles = tiles * (k + 2 * (size - 1))
    return m * k * n / (cycles * size * size), cycles

for name, (m, k, n) in {"large layer": (2048, 2048, 2048),
                        "batch of 8": (8, 2048, 2048),
                        "short K = 64": (2048, 64, 2048)}.items():
    u, cycles = utilisation(m, k, n)
    print(f"{name:13} M={m:5} K={k:5} N={n:5}: {cycles:8,} cycles, utilisation {u:6.1%}")
```

1. Large layer: 64 tiles of $2048 + 510 = 2558$ cycles; utilisation $2048 / 2558 \approx 80\%$.
2. Batch of 8: still 8 tiles in $N$, but each uses only 8 of 256 rows: about 2.5%. Small batches waste a
   big array.
3. Short $K$: fill and drain (510 cycles) dwarf the 64 useful cycles per tile: about 11%.

**Check.** The answers explain real design decisions. Inference services batch requests together to keep
the array busy, trading a little latency for a lot of throughput. Later TPUs moved to several smaller
($128 \times 128$) arrays per chip, and they and other accelerators overlap the drain of one tile with the
fill of the next to hide the $2(n-1)$ overhead. Bigger is only better when the workload is big enough to
fill it.
:::

## Smaller numbers: quantisation

Guideline 4 says use the simplest data type that works. Neural networks tolerate low precision
remarkably well, because they are trained to be robust to noise. **Quantisation** maps real values to
small integers. In the simplest scheme, **symmetric per-tensor quantisation** to int8:

$$ s = \frac{\max |x|}{127}, \qquad q = \text{clip}\left(\text{round}(x / s), -127, 127\right),
   \qquad \hat x = s \cdot q. $$

A matrix product $Y = XW$ becomes an integer product of $q_X$ and $q_W$, accumulated in 32-bit integers
(products of two int8 values need 16 bits, and sums of many of them need more), and then rescaled once by
$s_X s_W$. The integer multiply-accumulates are the cheap ones from the energy table.

```python run
import numpy as np

def quantise(x):
    s = np.abs(x).max() / 127
    q = np.clip(np.round(x / s), -127, 127).astype(np.int8)
    return q, s

rng = np.random.default_rng(1)
X = rng.normal(size=(64, 512)).astype(np.float32)
W = rng.normal(scale=0.05, size=(512, 256)).astype(np.float32)

qX, sX = quantise(X)
qW, sW = quantise(W)
acc = qX.astype(np.int32) @ qW.astype(np.int32)        # int8 x int8, int32 accumulate
Y_int8 = acc * (sX * sW)                               # rescale once at the end
Y = X @ W

rel_err = np.abs(Y_int8 - Y).max() / np.abs(Y).max()
print(f"largest error relative to the largest output: {rel_err:.2%}")
print(f"largest |int32 accumulator|: {np.abs(acc).max():,} (int32 limit {2**31 - 1:,})")
print(f"memory for W: fp32 {W.nbytes:,} bytes, int8 {qW.nbytes:,} bytes")
```

An error of about 1% of the output range, for a quarter of the memory and traffic and roughly a tenth of
the arithmetic energy. In practice, accelerators and libraries refine the idea: separate scales per
output channel, zero points for asymmetric ranges, calibration on real data, and **quantisation-aware
training**, which simulates rounding during training so the network learns to tolerate it. Recent
accelerators also support 16-bit **bfloat16** (Google's "brain floating point", with the exponent range
of fp32 and 8 bits of precision) for training, and 8-bit and even 4-bit floating-point formats.

## The accelerator landscape

| | CPU | GPU | FPGA | ASIC (DSA) |
|---|---|---|---|---|
| Programmability | anything | data-parallel code | anything you can describe as a circuit | its domain only |
| Energy per operation | highest | lower | lower still for fixed tasks | lowest |
| Peak throughput per chip | lowest | very high | moderate | very high in its domain |
| Design cost and time | (bought) | (bought) | hours to rebuild a design | tens of millions of dollars, years |
| Examples | servers, laptops | NVIDIA, AMD data-centre GPUs | Microsoft's Catapult in Bing and Azure | TPU, Apple Neural Engine, video codecs, AES-NI, Anton |

Some landmarks worth knowing by name:

* **GPU tensor cores** (NVIDIA, from 2017): small matrix-multiply-accumulate units inside each SM,
  a DSA embedded in a GPU. Most of a modern data-centre GPU's peak FLOP/s comes from them.
* **Anton** (D. E. Shaw Research): ASICs for molecular dynamics, running protein simulations a hundred
  times faster than general-purpose supercomputers of their time.
* **Video encoders and decoders**: in every phone and GPU, so that playing a video uses a tiny fraction
  of the energy a CPU would need.
* **Microsoft Catapult**: FPGAs in every server of a data centre, accelerating search ranking and
  network functions, reconfigurable as needs change.
* **Wafer-scale and dataflow chips** (Cerebras, Graphcore, SambaNova and others): radically different
  memory hierarchies for neural network training.

Accelerators are not free. Every one needs a compiler, libraries, drivers and a programming model; the
workload must be large and stable enough to justify the design cost; and Amdahl's law applies to the
whole system: accelerate the matrix multiplies 100 times and the rest of the program soon dominates. The
architect's job is now to choose *which* work deserves specialised silicon, and to keep the data moving
as little as possible.

:::warning Common mistakes
1. **Counting only arithmetic energy.** Moving operands from DRAM costs about a thousand times more than
   using them; an accelerator that does not improve reuse saves little.
2. **Assuming a bigger array is always faster.** Fill and drain overhead and small dimensions (batch, $K$)
   can leave most PEs idle; compute utilisation for the real workload.
3. **Accumulating int8 products in int8 or int16.** Products need 16 bits and sums of thousands of them
   need about 32; accelerators accumulate in int32 (or fp32).
4. **Quantising with a single scale when ranges differ widely.** One large outlier forces a big scale and
   crushes small values to zero; use per-channel scales or clip outliers.
5. **Forgetting the skew in a systolic array.** Without delaying row $i$ and column $j$, $a_{ik}$ and $b_{kj}$
   never meet in the same PE at the same time.
6. **Ignoring Amdahl's law at the system level.** Data transfer to the accelerator and the unaccelerated
   parts of the program set a ceiling on the speedup.
:::

:::quiz Quick check
- q: "Using the 45 nm energy table, roughly how many 32-bit floating-point multiply-adds cost the same energy as reading one 32-bit word from DRAM?"
  options: ["About 5", "About 50", "About 400", "About 100,000"]
  answer: C
  solution: |
    1. A fp32 multiply-add costs about $3.7 + 0.9 = 4.6$ pJ.
    2. A DRAM read of 32 bits costs about 1,300 to 2,600 pJ.
    3. $2000 / 4.6 \approx 430$: a few hundred multiply-adds.
    4. A compares with on-chip SRAM-like costs; B and D are off by orders of magnitude.
- q: "In an output-stationary $n \\times n$ systolic array computing an $n \\times K$ by $K \\times n$ product, how many cycles does the computation take?"
  options: ["$K$", "$K + n - 1$", "$K + 2(n - 1)$", "$nK$"]
  answer: C
  solution: |
    1. Row $i$ is delayed by $i$ and column $j$ by $j$, so $a_{ik}$ and $b_{kj}$ meet at PE $(i,j)$ in cycle $i + j + k$.
    2. The last meeting is at $i = j = n - 1$, $k = K - 1$: cycle $K + 2n - 3$, counting from 0.
    3. So $K + 2(n-1)$ cycles in total. A ignores fill and drain; B counts only one skew; D is the unpipelined count.
- q: "Which of these follow Hennessy and Patterson's guidelines for domain-specific architectures? Select all that apply."
  type: multi
  options: ["Replacing caches with software-managed scratchpad buffers", "Adding a larger branch predictor to handle neural-network code", "Using 8-bit integers instead of 32-bit floats where accuracy allows", "Programming the accelerator through a domain-specific framework such as TensorFlow or PyTorch"]
  answer: [A, C, D]
  solution: |
    1. A: dedicated memories that minimise data movement (guideline 1).
    2. B goes the wrong way: guideline 2 says drop advanced microarchitecture such as predictors and spend the area on arithmetic and memory.
    3. C: reduce data size and type (guideline 4).
    4. D: use a domain-specific language (guideline 5).
- q: "Why do inference servers batch several user requests together before running them on an accelerator?"
  options: ["To reduce the precision needed", "To make the matrices large enough to fill the array and reuse each loaded weight many times", "Because accelerators cannot run a single request", "To avoid quantisation errors"]
  answer: B
  solution: |
    1. With one request, one dimension of the matrix product is tiny, so most PEs of a large array sit idle and each weight fetched is used once.
    2. Batching makes that dimension larger: higher utilisation and more reuse per weight (higher arithmetic intensity).
    3. It does not change precision (A, D), and single requests do run, just inefficiently (C).
:::

## Exercises

:::exercise [easy] An energy budget
Using the energy table `E` (in picojoules, given in the starter), write `energy(counts)` returning the
total energy in picojoules of a dictionary of operation counts, and `movement_fraction(counts)` returning
the fraction of that energy spent in the memory operations (`"sram8k"`, `"sram1m"`, `"dram"`).

```python starter
E = {"add8": 0.03, "add32": 0.1, "mul8": 0.2, "mul32": 3.1, "fmul16": 1.1,
     "fadd32": 0.9, "fmul32": 3.7, "sram8k": 10, "sram1m": 100, "dram": 2000}

def energy(counts):
    pass

def movement_fraction(counts):
    pass
```

```python tests
assert abs(energy({"fmul32": 10, "fadd32": 10}) - 46) < 1e-9
assert energy({}) == 0
n = 1000
naive = {"fmul32": n, "fadd32": n, "dram": 2 * n}
assert abs(movement_fraction(naive) - 4000 / 4004.6) < 1e-9
reuse = {"fmul32": n, "fadd32": n, "sram8k": 2 * n, "dram": 20}
assert movement_fraction(reuse) < movement_fraction(naive)
assert energy(reuse) < energy(naive) / 50
```

:::solution
```python
E = {"add8": 0.03, "add32": 0.1, "mul8": 0.2, "mul32": 3.1, "fmul16": 1.1,
     "fadd32": 0.9, "fmul32": 3.7, "sram8k": 10, "sram1m": 100, "dram": 2000}

def energy(counts):
    return sum(E[op] * k for op, k in counts.items())

def movement_fraction(counts):
    total = energy(counts)
    moving = sum(E[op] * k for op, k in counts.items() if op in ("sram8k", "sram1m", "dram"))
    return moving / total if total else 0.0
```
When every operand comes from DRAM, 99.9% of the energy is data movement. Keeping operands in a small
on-chip buffer and touching DRAM only once per hundred uses cuts the total by a factor of about 80, with
the same arithmetic. That ratio, not the speed of the multipliers, is what an accelerator's memory
hierarchy is designed around.
:::
:::

:::exercise [easy] Int8 quantisation
Write `quantise(values)` returning `(q, scale)` for symmetric per-tensor int8 quantisation of a list of
floats ($s = \max|x| / 127$, $q = \text{clip}(\text{round}(x/s), -127, 127)$ as Python ints; if all
values are 0, use scale 1.0), and `dequantise(q, scale)` returning the list of floats $s \cdot q$.

```python starter
def quantise(values):
    pass

def dequantise(q, scale):
    pass
```

```python tests
q, s = quantise([1.0, -0.5, 0.25, 0.0])
assert q == [127, -64, 32, 0] and abs(s - 1 / 127) < 1e-12, (q, s)
x = [0.3, -2.54, 1.7, 0.01]
q, s = quantise(x)
back = dequantise(q, s)
assert all(abs(a - b) <= s / 2 + 1e-12 for a, b in zip(x, back)), "error at most half a step"
assert max(abs(v) for v in q) == 127
assert quantise([0.0, 0.0]) == ([0, 0], 1.0)
```

:::solution
```python
def quantise(values):
    m = max((abs(v) for v in values), default=0.0)
    scale = m / 127 if m > 0 else 1.0
    q = [max(-127, min(127, round(v / scale))) for v in values]
    return q, scale

def dequantise(q, scale):
    return [scale * v for v in q]
```
Rounding to the nearest step makes the error at most half a step, $s/2$. The step is set by the
*largest* value, so one outlier makes the step large for everyone, which is why real schemes use
per-channel scales, clip rare outliers, or keep a few outlier channels in higher precision. Python's
`round` rounds halves to even (`round(-63.5)` is `-64`); hardware usually rounds to nearest even as well.
:::
:::

:::exercise [medium] Integer matrix multiply with overflow checks
Write `int8_matmul(X, W)` for NumPy float matrices: quantise each matrix with its own symmetric scale,
multiply the int8 matrices with int32 accumulation, and return the rescaled float result. Also write
`max_safe_k()` returning the largest inner dimension $K$ for which a sum of $K$ products of int8 values in
$[-127, 127]$ can never overflow a signed 32-bit accumulator.

```python starter
import numpy as np

def int8_matmul(X, W):
    pass

def max_safe_k():
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
X = rng.normal(size=(32, 256))
W = rng.normal(size=(256, 64))
Y = int8_matmul(X, W)
assert Y.shape == (32, 64)
assert np.abs(Y - X @ W).max() / np.abs(X @ W).max() < 0.03
k = max_safe_k()
assert k * 127 * 127 <= 2**31 - 1 < (k + 1) * 127 * 127
assert k == 133144
```

:::hint
Reuse the `quantise` idea with NumPy: `s = np.abs(X).max() / 127`, then
`np.clip(np.round(X / s), -127, 127).astype(np.int8)`. Convert to `np.int32` *before* multiplying so that
the products and sums are computed in 32 bits.
:::

:::solution
```python
import numpy as np

def _quant(A):
    s = np.abs(A).max() / 127
    if s == 0:
        s = 1.0
    return np.clip(np.round(A / s), -127, 127).astype(np.int8), s

def int8_matmul(X, W):
    qX, sX = _quant(X)
    qW, sW = _quant(W)
    acc = qX.astype(np.int32) @ qW.astype(np.int32)
    return acc.astype(np.float64) * (sX * sW)

def max_safe_k():
    return (2**31 - 1) // (127 * 127)
```
Each product is at most $127^2 = 16{,}129$ in magnitude, so a worst-case sum of $K$ of them fits in int32
while $K \le 133{,}144$. Real layers have $K$ in the thousands, so int32 accumulators are safe with room to
spare, while int16 accumulators would overflow after just two worst-case products. Converting to int32
before the multiply matters: NumPy would otherwise compute the product in int8 and silently wrap around.
:::
:::

:::exercise [medium] Utilisation of a tiled systolic array
A `size` × `size` output-stationary array computes an $M \times K$ by $K \times N$ product one output tile
at a time; each tile takes $K + 2(\text{size} - 1)$ cycles and tiles do not overlap. Write
`systolic_cycles(m, k, n, size)` and `systolic_utilisation(m, k, n, size)` (useful multiply-adds $MKN$
divided by PE-cycles). Then write `best_size(m, k, n, sizes)` returning the array size from `sizes` with
the *fewest cycles*, and on a tie the smallest size.

```python starter
def systolic_cycles(m, k, n, size):
    pass

def systolic_utilisation(m, k, n, size):
    pass

def best_size(m, k, n, sizes):
    pass
```

```python tests
assert systolic_cycles(256, 1000, 256, 256) == 1000 + 510
assert systolic_cycles(300, 10, 256, 256) == 2 * (10 + 510)
assert abs(systolic_utilisation(256, 2048, 256, 256) - 2048 / 2558) < 1e-12
assert systolic_utilisation(8, 2048, 2048, 256) < 0.03
assert best_size(4096, 4096, 4096, [64, 128, 256]) == 256
assert best_size(8, 64, 300, [32, 64, 128, 256]) == 64
```

:::solution
```python
import math

def systolic_cycles(m, k, n, size):
    tiles = math.ceil(m / size) * math.ceil(n / size)
    return tiles * (k + 2 * (size - 1))

def systolic_utilisation(m, k, n, size):
    return m * k * n / (systolic_cycles(m, k, n, size) * size * size)

def best_size(m, k, n, sizes):
    return min(sorted(sizes), key=lambda s: systolic_cycles(m, k, n, s))
```
`min` returns the first minimum it meets, so sorting the sizes first makes ties go to the smallest array.
For large matrices the biggest array wins because it needs the fewest tiles. For a batch of 8 rows with
short $K$ and $N = 300$, the picture changes: every array uses only 8 of its rows, the 256-wide array
needs two tiles (the second almost empty) with 510 cycles of fill and drain each, and a 64-wide array,
at a sixteenth of the silicon, is slightly faster (950 cycles against 1,148). This is the kind of
trade-off architects explore with exactly such models before committing to a design.
:::
:::

:::exercise [hard] A rectangular systolic array
Generalise the lesson's simulator to an $M \times N$ output-stationary array computing an $M \times K$ by
$K \times N$ product (each PE $(i, j)$ accumulates $C_{ij}$). Row $i$ of $A$ enters column 0 delayed by $i$
cycles; column $j$ of $B$ enters row 0 delayed by $j$ cycles; values move one PE right (for $A$) or down
(for $B$) per cycle. Write `systolic(A, B)` returning `(C, cycles, busy)` where `cycles` is the number of
cycles until the last multiply-add, and `busy` is a list with, for each cycle, the number of PEs that
received a valid pair $(a_{ik}, b_{kj})$ with $0 \le k < K$ (count validity, not non-zero values).

```python starter
import numpy as np

def systolic(A, B):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
A = rng.integers(-9, 10, (3, 5))
B = rng.integers(-9, 10, (5, 4))
C, cycles, busy = systolic(A, B)
assert np.array_equal(C, A @ B)
assert cycles == 3 + 5 + 4 - 2
assert len(busy) == cycles and sum(busy) == 3 * 5 * 4
assert busy[0] == 1 and max(busy) <= 12
A0 = np.zeros((2, 3), dtype=int)
B0 = np.ones((3, 2), dtype=int)
C0, c0, b0 = systolic(A0, B0)
assert sum(b0) == 12, "zeros are still valid data"
C1, c1, b1 = systolic(np.ones((1, 1), dtype=int), np.ones((1, 1), dtype=int))
assert C1[0, 0] == 1 and c1 == 1 and b1 == [1]
```

:::hint
Keep, next to each data register, a validity flag (or store the index $k$ and use $-1$ for "no data").
Each cycle, shift both the values and the flags, insert at the edges using $k = t - i$ (rows) and
$k = t - j$ (columns), then multiply-accumulate wherever both flags are valid. The last product is at
$t = (M - 1) + (N - 1) + (K - 1)$.
:::

:::solution
```python
import numpy as np

def systolic(A, B):
    M, K = A.shape
    K2, N = B.shape
    assert K == K2
    a_val = np.zeros((M, N), dtype=np.int64)
    b_val = np.zeros((M, N), dtype=np.int64)
    a_k = np.full((M, N), -1)                 # which k each register holds; -1 = empty
    b_k = np.full((M, N), -1)
    acc = np.zeros((M, N), dtype=np.int64)
    cycles = M + N + K - 2
    busy = []
    for t in range(cycles):
        a_val[:, 1:], a_k[:, 1:] = a_val[:, :-1].copy(), a_k[:, :-1].copy()
        b_val[1:, :], b_k[1:, :] = b_val[:-1, :].copy(), b_k[:-1, :].copy()
        for i in range(M):
            k = t - i
            a_val[i, 0], a_k[i, 0] = (A[i, k], k) if 0 <= k < K else (0, -1)
        for j in range(N):
            k = t - j
            b_val[0, j], b_k[0, j] = (B[k, j], k) if 0 <= k < K else (0, -1)
        valid = (a_k >= 0) & (a_k == b_k)
        acc += np.where(valid, a_val * b_val, 0)
        busy.append(int(valid.sum()))
    return acc, cycles, busy
```
Tracking $k$ alongside each value makes the timing argument checkable: a product is only ever added when
$a_{ik}$ and $b_{kj}$ with the *same* $k$ meet, which is exactly what the skew guarantees. The `busy` list
shows the fill (1, 2, 3, ... PEs), the steady state and the drain; its sum is always $MKN$, every useful
multiply-add exactly once. The `.copy()` calls matter: NumPy slices are views, and shifting a view into
itself without copying would smear one value across the whole row.
:::
:::

:::exercise [hard] Tiling for an on-chip buffer
An accelerator computes $C = AB$ ($A$ is $M \times K$, $B$ is $K \times N$, int8 inputs of 1 byte, int32
outputs of 4 bytes) by keeping a $T_m \times T_n$ tile of $C$ in on-chip accumulators and streaming the
matching panels of $A$ and $B$ through, one column of $A$ and one row of $B$ at a time. The on-chip memory
needed is $4 T_m T_n + T_m + T_n$ bytes. DRAM traffic in bytes is
$MK \lceil N / T_n \rceil + KN \lceil M / T_m \rceil + 4MN$ ($A$ is re-read once per column of tiles, $B$
once per row of tiles, and $C$ is written once). Write `traffic(m, k, n, tm, tn)` and
`best_tiles(m, k, n, buffer_bytes)` returning the `(tm, tn)` pair, with each a power of two from 1 up to
`m` and `n` respectively, that fits the buffer and minimises traffic; on a tie, prefer the larger
`tm * tn`, then the larger `tm`.

```python starter
def traffic(m, k, n, tm, tn):
    pass

def best_tiles(m, k, n, buffer_bytes):
    pass
```

```python tests
assert traffic(4, 4, 4, 1, 1) == 16 * 4 + 16 * 4 + 64
assert traffic(1024, 1024, 1024, 1024, 1024) == 1024**2 * 2 + 4 * 1024**2
assert best_tiles(1024, 1024, 1024, 4 * 1024 * 1024 + 2048) == (1024, 1024)
tm, tn = best_tiles(1024, 1024, 1024, 64 * 1024)
assert 4 * tm * tn + tm + tn <= 64 * 1024
assert (tm, tn) == (128, 64), (tm, tn)
assert best_tiles(8, 4096, 4096, 64 * 1024) == (8, 1024)
assert best_tiles(16, 16, 16, 10) == (1, 1)
```

:::hint
Generate candidates with `tm = 1, 2, 4, ...` while `tm <= m`, and the same for `tn`. For each pair that fits,
compute the traffic and compare with the key `(traffic, -tm * tn, -tm)`: the smallest key wins.
:::

:::solution
```python
import math

def traffic(m, k, n, tm, tn):
    return m * k * math.ceil(n / tn) + k * n * math.ceil(m / tm) + 4 * m * n

def best_tiles(m, k, n, buffer_bytes):
    def powers(limit):
        p = 1
        while p <= limit:
            yield p
            p *= 2
    best = None
    for tm in powers(m):
        for tn in powers(n):
            if 4 * tm * tn + tm + tn > buffer_bytes:
                continue
            key = (traffic(m, k, n, tm, tn), -tm * tn, -tm)
            if best is None or key < best[0]:
                best = (key, (tm, tn))
    return best[1] if best else None
```
With a 64 KB buffer and a square problem, the best tile is as large and as square as the buffer allows,
because $A$ is re-read $N/T_n$ times and $B$ $M/T_m$ times; with a batch of only 8 rows, all of $M$ fits in
one tile and the buffer goes to making $T_n$ large, so that $A$ is streamed as few times as possible. This
reuse-versus-capacity search, over many more loop orders and tile shapes, is what accelerator compilers
and tools such as **Timeloop** (from NVIDIA and MIT) perform for every layer of a network.
:::
:::

:::summary
- With Dennard scaling over and Moore's law slowing, **domain-specific accelerators** buy performance per watt by removing the overheads of general-purpose cores and specialising for a domain.
- **Data movement dominates energy**: a DRAM access costs hundreds to thousands of times more than an arithmetic operation, so accelerators maximise **reuse** in on-chip memories.
- Hennessy and Patterson's guidelines: dedicated memories, more arithmetic instead of speculation, the simplest matching parallelism, smaller data types, and a domain-specific language.
- A **systolic array** passes operands between neighbouring PEs; an output-stationary $n \times n$ array multiplies in $K + 2(n-1)$ cycles, and its **utilisation** depends on filling all dimensions (batching, long $K$).
- **Quantisation** to int8 (with int32 accumulation and rescaling) cuts memory, bandwidth and energy with small accuracy loss; bfloat16 and smaller floating-point formats serve training.
- CPUs, GPUs, FPGAs and ASICs trade flexibility against efficiency; Amdahl's law and software ecosystems decide when specialisation pays.
:::
