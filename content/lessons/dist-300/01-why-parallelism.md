---
title: "Why parallelism?"
minutes: 75
objectives:
  - "Explain why processors stopped getting faster and started getting wider, using the power equation"
  - "Distinguish concurrency from parallelism, and task parallelism from data parallelism"
  - "Classify parallel machines (shared memory, distributed memory, GPUs) and match each to OpenMP, MPI or CUDA"
  - "Decompose a problem into parallel pieces, and judge a decomposition by its load balance and communication"
---

A simulation of 100,000 interacting atoms takes 30 days on your laptop. The cluster down
the corridor has 200 nodes, each with 128 cores and four GPUs: more than 25,000 CPU cores and
800 accelerators. If you could use all of them perfectly, 30 days would become a couple of
minutes. You cannot simply press "run" on the cluster, though: a program written the
ordinary way uses exactly **one** core, however many the machine has. This module is about
closing that gap. This first lesson asks the questions you must answer before writing any
parallel code: why the hardware went parallel, what kinds of parallelism exist, and how to
split a problem so that many workers can share it without tripping over each other.

## The free lunch is over

For thirty years programmers got faster code for free. Every eighteen months or so a new
processor arrived with a higher **clock frequency** (the number of cycles per second), and
the same program simply ran faster. That stopped in the mid-2000s. Desktop clock speeds
reached about 3 to 4 GHz around 2005 and have hardly moved since. Herb Sutter's famous 2005
article called this "The Free Lunch Is Over".

The reason is power. A chip's **dynamic power**, the power spent switching transistors, is
roughly

$$ P \approx a\, C\, V^2 f, $$

where $C$ is the capacitance being switched, $V$ the supply voltage, $f$ the clock frequency
and $a$ the fraction of transistors switching each cycle. For decades, shrinking transistors
let engineers lower $V$ as they raised $f$, so power per chip stayed roughly constant. This
was **Dennard scaling** (after Robert Dennard's 1974 paper). Around 2005 voltages could not
fall any further without transistors leaking badly, and since a faster clock also needs a
higher voltage, raising $f$ made power, and heat, grow faster than $f$ itself. Chips hit a
**power wall**: about 100 W is all you can remove from a few square centimetres of silicon
with a fan.

**Moore's law**, the observation that the number of transistors on a chip doubles about every
two years, carried on for another fifteen years. So manufacturers spent the extra transistors
on **more cores** instead of faster ones. The power equation shows why that is a good deal:

```python run
# Relative dynamic power P = C * V^2 * f (C = 1, activity folded in).
def power(V, f, cores=1):
    return cores * V**2 * f

base = power(V=1.0, f=1.0)
# Option 1: one core clocked twice as fast. A higher clock needs a higher voltage;
# assume voltage must rise roughly in proportion to frequency.
fast = power(V=2.0, f=2.0)
# Option 2: two cores at the original speed.
two = power(V=1.0, f=1.0, cores=2)
# Option 3: two cores, each slowed to 0.8x so the voltage can drop to 0.8x.
two_slow = power(V=0.8, f=0.8, cores=2)

print("peak throughput and power, relative to one core:")
print(f"  1 core at 2x clock : throughput 2.0, power {fast/base:.2f}")
print(f"  2 cores at 1x clock: throughput 2.0, power {two/base:.2f}")
print(f"  2 cores at 0.8x    : throughput 1.6, power {two_slow/base:.2f}")
```

Doubling the clock costs about eight times the power; doubling the cores costs about twice
the power, and two slightly slower cores give 60% more throughput than one core for about
the same power. That is the whole economic argument for parallel hardware: your laptop
has several cores, a server has a hundred or more, a GPU has thousands of simple arithmetic
units, and the largest supercomputers have millions of cores. The catch is in the word
*throughput*: two cores only help if the program gives them two things to do.

## Concurrency, parallelism and their kinds

Two words are often confused.

* **Concurrency** is about *structure*: a program is concurrent when it is organised as
  several activities whose lifetimes overlap, such as a web server handling many clients.
  Concurrency is useful even on one core (sys-241 showed the operating system interleaving
  threads on a single CPU).
* **Parallelism** is about *execution*: two or more computations actually running at the
  same instant on different hardware, with the aim of finishing sooner.

A parallel program is always concurrent, but a concurrent program need not run in parallel.
This module is about parallelism for speed.

There are two broad ways to find parallel work:

* **Data parallelism**: do the *same* operation on many pieces of data at once. Adding two
  vectors, updating every cell of a grid, computing the force on every body in a simulation.
  This is by far the most common source of large-scale parallelism in science.
* **Task parallelism**: do *different* operations at the same time, such as one task reading
  input while another compresses and a third writes output (a **pipeline**), or the two
  recursive calls of a divide-and-conquer algorithm running side by side.

Michael Flynn's 1966 **taxonomy** classifies machines by how many instruction streams and
data streams they have:

| Class | Meaning | Example |
|---|---|---|
| SISD | single instruction, single data | one simple core |
| SIMD | single instruction, multiple data | vector units (AVX), the lanes of a GPU warp |
| MISD | multiple instruction, single data | rare; some fault-tolerant systems |
| MIMD | multiple instruction, multiple data | multicore CPUs, clusters |

Almost every parallel program you will write is **SPMD**, "single program, multiple data":
every worker runs the same program, but each works on its own part of the data and may take
different branches. OpenMP, MPI and CUDA programs are all SPMD.

You have already used data parallelism without noticing. A NumPy expression like `a * x + y`
applies one operation to a whole array; NumPy runs a tight compiled loop that the CPU's
SIMD units can speed up. In browser Python we cannot start real threads, so throughout this
module **vectorised NumPy is our stand-in for data-parallel hardware**: one statement, many
elements.

```python run
import time
import numpy as np

n = 200_000
a = 2.5
x = np.random.default_rng(0).random(n)
y = np.random.default_rng(1).random(n)

t0 = time.perf_counter()
z_loop = [a * x[i] + y[i] for i in range(n)]      # one element at a time
t1 = time.perf_counter()
z_vec = a * x + y                                   # the whole array at once
t2 = time.perf_counter()

print("same answer:", np.allclose(z_loop, z_vec))
print(f"element loop: {t1 - t0:.4f} s")
print(f"vectorised  : {t2 - t1:.4f} s  ({(t1 - t0) / (t2 - t1):.0f}x faster)")
```

Most of that speed-up comes from avoiding the Python interpreter, not from SIMD alone, but
the programming idea is the one that matters: *express the computation as one operation over
many independent elements*, and the hardware is free to do the elements in parallel.

## Three kinds of parallel machine

Parallel hardware comes in three families, and each has its own programming model. This
module teaches one tool for each.

```text
 Shared memory (one node)        Distributed memory (a cluster)      Accelerator (GPU)
 ┌───────────────────────┐       ┌──────┐   ┌──────┐   ┌──────┐     ┌─────┐  PCIe  ┌─────────────┐
 │ core core core core   │       │ node │   │ node │   │ node │     │ CPU │◄──────►│ thousands   │
 │   \    |    |    /    │       │ +mem │   │ +mem │   │ +mem │     │ +RAM│        │ of simple   │
 │     one shared RAM    │       └──┬───┘   └──┬───┘   └──┬───┘     └─────┘        │ cores + HBM │
 └───────────────────────┘          └──── network ───────┘                         └─────────────┘
 threads read and write the       each process sees only its own     the host copies data to the
 same variables: OpenMP,          memory; data moves only in         device and launches kernels
 pthreads                         messages: MPI                      over many threads: CUDA
```

* **Shared memory.** All cores see one address space. Workers are threads (sys-241 lesson 4)
  and communicate by reading and writing the same variables. That is easy to start with and
  easy to get wrong: data races, locks and false sharing are the topics of lesson 3, and
  **OpenMP** (lesson 4) is the standard way to parallelise loops on such a machine.
* **Distributed memory.** Many separate computers (**nodes**) joined by a network. A process
  on one node cannot see another node's memory at all; data moves only when one process
  sends a **message** and another receives it. **MPI** (lesson 5) is the standard here, and
  it is how programs scale to thousands of nodes.
* **Accelerators.** A **GPU** has thousands of simple cores grouped to run the same
  instruction on many data items (sys-340 lesson 6 described the hardware). The CPU (the
  **host**) copies data to the GPU (the **device**) and launches **kernels**, functions run by
  many thousands of threads. **CUDA** (lesson 6) is NVIDIA's model for programming them.

Real supercomputers combine all three: MPI between nodes, OpenMP among the cores of a node,
and CUDA on each node's GPUs. The module's project does the same N-body simulation in all
three styles so that you can compare them.

## Decomposition: splitting the work

Before choosing a tool, you must decide how to split the problem. Ian Foster's book
*Designing and Building Parallel Programs* (1995) gives a four-step method, often called
**PCAM**:

1. **Partition**: break the computation and data into the smallest sensible pieces
   (**tasks**), ignoring how many processors you have. For a grid, one task per cell.
2. **Communicate**: work out which tasks need data from which others. A cell update in a
   heat simulation needs its four neighbours.
3. **Agglomerate**: group tasks into bigger chunks, to cut communication and overhead. One
   chunk of many cells per processor, rather than one message per cell.
4. **Map**: assign chunks to processors so that each has about the same amount of work.

The most common partition for grids and particles is **domain decomposition**: cut the data
into contiguous pieces, one per worker. Each worker updates its own piece and needs only a
thin layer of its neighbours' cells, called **ghost cells** or the **halo**, to update the
cells at its edges.

```text
 1-D heat equation on 12 cells, 3 workers. Each worker stores its 4 cells plus one
 ghost cell (g) on each side, copied from the neighbour before every step.

 worker 0:      [g | 0 1 2 3 | g]
 worker 1:              [g | 4 5 6 7 | g]
 worker 2:                      [g | 8 9 10 11 | g]
```

Two properties decide whether a decomposition is good:

* **Load balance.** The parallel run finishes only when the *slowest* worker does. The time
  of the most loaded worker is called the **makespan**, and the **imbalance** is the ratio of
  the largest load to the average load (1.0 is perfect).
* **Communication.** Work grows with the *volume* of a worker's piece, communication with its
  *surface*. Bigger, chunkier pieces have a better **surface-to-volume ratio**.

The **granularity** of a decomposition is how much computation happens between
communications. **Fine-grained** decompositions (small tasks) balance well but pay a lot of
overhead; **coarse-grained** ones pay little overhead but risk imbalance. Every parallel
program has to find a point between the two.

:::example Strips or blocks for a 2-D grid?
**Problem.** A heat simulation updates an $N \times N$ grid, $N = 4096$, on $p$ processes. Each
cell update needs its four neighbours. Compare two decompositions: horizontal **strips**
($p$ slabs of $N/p$ rows) and square **blocks** (a $\sqrt{p} \times \sqrt{p}$ grid of blocks).
How many ghost cells must an interior process receive per step?

**Plan.** Work is the same in both (each process owns $N^2/p$ cells). Count the cells along the
edges a process shares with its neighbours.

**Solution.**

1. A strip has two long edges (top and bottom), each $N$ cells: it receives $2N$ values.
2. A block has four edges, each $N/\sqrt{p}$ cells: it receives $4N/\sqrt{p}$ values.
3. Blocks win when $4N/\sqrt{p} < 2N$, that is when $\sqrt{p} > 2$, so for $p > 4$.

```python run
import math

N = 4096
print(f"{'p':>5} {'cells each':>11} {'strip halo':>11} {'block halo':>11}")
for p in [4, 16, 64, 256, 1024]:
    cells = N * N // p
    strip = 2 * N
    block = 4 * N // math.isqrt(p)
    print(f"{p:>5} {cells:>11} {strip:>11} {block:>11}")
```

**Check.** With strips the halo stays at 8,192 values per step however many processes you
add, while each process's work shrinks: at $p = 1024$ a strip is only 4 rows thick and every
row it owns is sent or received. With blocks the halo shrinks as $1/\sqrt{p}$ (512 values at
$p = 1024$), so the communication-to-computation ratio grows much more slowly. That is why
large codes use blocks (or cubes in 3-D).
:::

## Load balance in practice

Equal *amounts of data* do not always mean equal *amounts of work*. Here is the classic
example: drawing the **Mandelbrot set**, where each pixel is iterated until it escapes or a
limit is reached. Pixels inside the set take the full 200 iterations; pixels far outside escape
after one or two. The code below measures the cost of each row (total iterations), then
compares two ways of giving 240 rows to 8 workers:

* **block** assignment: worker 0 gets rows 0 to 29, worker 1 rows 30 to 59, and so on;
* **cyclic** assignment: row $i$ goes to worker $i \bmod 8$, so rows are dealt out like cards.

```python run
import numpy as np

H, W, MAXIT = 240, 360, 200
y = np.linspace(-1.2, 1.2, H)[:, None]
x = np.linspace(-2.1, 0.9, W)[None, :]
c = x + 1j * y
z = np.zeros_like(c)
its = np.zeros(c.shape, dtype=int)
alive = np.ones(c.shape, dtype=bool)
for k in range(MAXIT):                       # data parallel: every live pixel at once
    z[alive] = z[alive] ** 2 + c[alive]
    escaped = alive & (np.abs(z) > 2)
    its[escaped] = k
    alive &= ~escaped
its[alive] = MAXIT
cost = its.sum(axis=1)                       # work per row

p = 8
rows = np.arange(H)
for name, owner in [("block", rows * p // H), ("cyclic", rows % p)]:
    loads = np.bincount(owner, weights=cost, minlength=p)
    print(f"{name:6} loads:", loads.astype(int))
    print(f"        imbalance {loads.max() / loads.mean():.2f},"
          f" speed-up {cost.sum() / loads.max():.2f} on {p} workers")
```

Block assignment gives the middle workers, whose rows cross the body of the set, almost 50
times the work of the outer ones: the imbalance is 2.2 and 8 workers give a speed-up of
only 3.6. Cyclic assignment spreads the expensive rows evenly and reaches 7.9. The lesson
generalises: when costs vary smoothly across the data, **interleave**; when costs are
unpredictable, assign work **dynamically**, letting idle workers grab the next piece. OpenMP
calls these `schedule(static, 1)` and `schedule(dynamic)`, as you will see in lesson 4.

:::example Can these loop iterations run in parallel?
**Problem.** Which of these loops can have their iterations split among workers?

```text
(a) for i in 0..n-1:   b[i] = 2 * a[i]
(b) for i in 1..n-1:   a[i] = a[i-1] + x[i]
(c) for i in 0..n-1:   total = total + a[i]
```

**Plan.** Parallel workers run iterations in an unpredictable order. A quick test: if running
the iterations in a different order can change the result, the loop has a **dependence**
between iterations. We can try that in Python.

**Solution.**

```python run
import random

def run(body, n, order, x):
    state = {"a": list(x), "b": [0] * n, "total": 0}
    for i in order:
        body(state, i)
    return state

def loop_a(s, i): s["b"][i] = 2 * s["a"][i]
def loop_b(s, i):
    if i > 0:
        s["a"][i] = s["a"][i - 1] + s["a"][i]
def loop_c(s, i): s["total"] = s["total"] + s["a"][i]

n = 8
x = [3, 1, 4, 1, 5, 9, 2, 6]
orders = [list(range(n)), list(reversed(range(n))), random.Random(1).sample(range(n), n)]
for name, body in [("a", loop_a), ("b", loop_b), ("c", loop_c)]:
    results = [run(body, n, o, x) for o in orders]
    same = all(r == results[0] for r in results)
    print(f"loop ({name}): same result in every order? {same}")
```

1. Loop (a) gives the same answer in every order: each iteration reads only `a[i]` and writes
   only `b[i]`. The iterations are **independent**, and the loop is **embarrassingly
   parallel**.
2. Loop (b) changes: iteration $i$ reads `a[i-1]`, which iteration $i - 1$ writes. This is a
   **loop-carried dependence**: a prefix sum. It cannot be split as it stands, though lesson
   7 shows a different algorithm (the parallel scan) that computes the same thing in parallel.
3. Loop (c) gives the same answer in every order *here*, because addition of integers is
   associative and commutative. But every iteration writes the same variable `total`, so
   real parallel workers would race on it (lesson 3). The fix is a **reduction**: each worker
   sums its own part, then the partial sums are combined.

**Check.** The order test can prove a loop is *not* parallel (a different result), but passing
it does not prove the loop *is* safe: loop (c) passed, yet needs a reduction. You still have
to reason about which iterations read and write which locations.
:::

:::warning Common mistakes
1. **Expecting $p$ cores to give $p$ times the speed.** Serial parts, communication and
   imbalance all eat into the gain. Lesson 2 makes this quantitative.
2. **Balancing data instead of work.** Equal numbers of rows, particles or files do not mean
   equal work, as the Mandelbrot example showed. Measure the cost per piece.
3. **Parallelising a loop with a hidden dependence.** If iteration $i$ reads something that
   another iteration writes (`a[i-1]`, a running total, a shared counter), splitting it gives
   wrong answers, often only sometimes.
4. **Too fine a granularity.** Starting a thread or sending a message costs microseconds.
   Giving each worker a task worth a few nanoseconds of arithmetic makes the parallel version
   slower than the serial one.
5. **Confusing concurrency with parallelism.** Many threads on one core interleave, but they
   do not finish compute-bound work any sooner.
:::

:::quiz Quick check
- q: "Why did processor clock frequencies stop rising in the mid-2000s?"
  options: ["Transistors stopped getting smaller", "Voltage could no longer be lowered, so higher clocks made power and heat grow too fast", "Programs could not use faster clocks", "Memory became faster than processors"]
  answer: B
  solution: |
    1. Dynamic power is about $C V^2 f$. Dennard scaling kept it constant by lowering $V$ as $f$ rose.
    2. Around 2005 $V$ could not fall further without heavy leakage, so raising $f$ (which also needs a higher $V$) sent power, and heat, up steeply: the power wall. So **B**.
    3. A is wrong: transistors kept shrinking (Moore's law continued), which is why there were transistors to spare for extra cores. C is wrong: faster clocks speed up almost all programs. D is wrong: memory has always been slower than processors.
- q: "Which of these are examples of data parallelism? Select all that apply."
  type: multi
  options: ["Updating every cell of a grid with the same formula", "Reading a file in one thread while another compresses the previous block", "Computing the force on each of a million bodies", "Running the two recursive calls of quicksort at once"]
  answer: [A, C]
  solution: |
    1. Data parallelism applies the same operation to many data items.
    2. A applies one formula to every cell: data parallel.
    3. C computes the same force formula for each body: data parallel.
    4. B runs different stages (read, compress) at the same time: a pipeline, which is task parallelism.
    5. D runs two different calls of a divide-and-conquer algorithm: task parallelism (each call works on its own sub-array with its own control flow).
    6. So **A and C**.
- q: "An $N \\times N$ grid is split into $p = 64$ square blocks. How many ghost values does an interior block receive per step (one layer, four neighbours)?"
  options: ["$2N$", "$4N/8$", "$4N/64$", "$N^2/64$"]
  answer: B
  solution: |
    1. 64 blocks arranged $8 \times 8$, so each block is $N/8$ cells on a side.
    2. Four edges, each $N/8$ long: $4N/8 = N/2$ ghost values. So **B**.
    3. A is the strip decomposition's halo. C divides by $p$ instead of $\sqrt{p}$. D is the number of cells each block *owns*, its work, not its communication.
- q: "Rows of an image have costs that rise smoothly from the top to the middle and fall again. With static assignment of rows to 8 workers, which is best?"
  options: ["Block: contiguous rows per worker", "Cyclic: row $i$ to worker $i \\bmod 8$", "Give all rows to one worker", "It makes no difference"]
  answer: B
  solution: |
    1. Block assignment gives the middle workers the expensive rows and the outer workers cheap ones: high imbalance.
    2. Cyclic assignment deals rows out like cards, so every worker gets a mix of cheap and expensive rows from all parts of the image, and the loads come out nearly equal. So **B**.
    3. C uses one worker (no parallelism). D is wrong: the Mandelbrot example gave speed-ups of 3.6 (block) and 7.9 (cyclic).
:::

## Exercises

:::exercise [easy] Balanced blocks
Split `n` items among `p` workers as evenly as possible, in contiguous blocks. When `p` does
not divide `n`, the first `n % p` workers get one extra item. Write `block_range(n, p, r)`
that returns the half-open range `(start, stop)` of worker `r`.

```python starter
def block_range(n, p, r):
    # return (start, stop) for worker r
    pass
```

```python tests
assert block_range(12, 3, 0) == (0, 4)
assert block_range(12, 3, 2) == (8, 12)
assert block_range(10, 4, 0) == (0, 3), "10 = 3 + 3 + 2 + 2"
assert block_range(10, 4, 1) == (3, 6)
assert block_range(10, 4, 2) == (6, 8)
assert block_range(10, 4, 3) == (8, 10)
assert block_range(2, 4, 3) == (2, 2), "workers may get nothing when n < p"
for n in range(0, 30):
    for p in range(1, 7):
        sizes = [block_range(n, p, r)[1] - block_range(n, p, r)[0] for r in range(p)]
        assert sum(sizes) == n and max(sizes) - min(sizes) <= 1, (n, p, sizes)
```

:::solution
```python
def block_range(n, p, r):
    q, extra = divmod(n, p)
    start = r * q + min(r, extra)
    stop = start + q + (1 if r < extra else 0)
    return (start, stop)
```
Each worker gets `q = n // p` items, and the first `extra = n % p` workers get one more.
Worker `r` starts after `r` full blocks of `q` items plus one extra item for each of the
`min(r, extra)` workers before it that got an extra one. Sizes differ by at most 1, the best
possible balance. This exact formula appears in countless MPI codes.
:::
:::

:::exercise [easy] The makespan
`costs[i]` is the time task `i` takes and `owner[i]` is the worker it is assigned to. Write
`makespan(costs, owner, p)` that returns the finishing time of the parallel run (the largest
total load of any of the `p` workers), and `imbalance(costs, owner, p)` that returns the
largest load divided by the mean load.

```python starter
def makespan(costs, owner, p):
    pass

def imbalance(costs, owner, p):
    pass
```

```python tests
assert makespan([1, 2, 3, 4], [0, 0, 1, 1], 2) == 7
assert makespan([1, 2, 3, 4], [0, 1, 1, 0], 2) == 5
assert makespan([5], [0], 3) == 5
assert abs(imbalance([1, 2, 3, 4], [0, 0, 1, 1], 2) - 7 / 5) < 1e-12
assert abs(imbalance([1, 1, 1, 1], [0, 1, 2, 3], 4) - 1.0) < 1e-12
assert abs(imbalance([4], [0], 2) - 2.0) < 1e-12, "one busy and one idle worker: max 4, mean 2"
```

:::solution
```python
def makespan(costs, owner, p):
    loads = [0] * p
    for c, w in zip(costs, owner):
        loads[w] += c
    return max(loads)

def imbalance(costs, owner, p):
    mean = sum(costs) / p
    return makespan(costs, owner, p) / mean
```
Add each task's cost to its worker's load; the run ends when the most loaded worker finishes.
Note that the mean is over **all** `p` workers, including idle ones: an idle worker is wasted
hardware, and the imbalance should show it.
:::
:::

:::exercise [medium] Dynamic scheduling
In **dynamic scheduling** workers do not get a fixed list: whenever a worker becomes idle, it
takes the next task from a shared queue (ties: the lowest-numbered idle worker goes first).
Write `dynamic_makespan(costs, p)` that simulates this for tasks taken in the given order and
returns the makespan.

```python starter
import heapq

def dynamic_makespan(costs, p):
    pass
```

```python tests
assert dynamic_makespan([1, 1, 1, 1], 2) == 2
assert dynamic_makespan([5, 1, 1, 1, 1, 1], 2) == 5, "worker 1 does all five small tasks while worker 0 does the big one"
assert dynamic_makespan([1, 1, 1, 1, 1, 5], 2) == 7, "the big task comes last: one worker is busy until 7 while the other idles from 3"
assert dynamic_makespan([3, 3, 3], 5) == 3
assert dynamic_makespan([], 3) == 0
assert dynamic_makespan([2, 7, 1, 8, 2, 8], 3) == 12
```

:::hint
Keep a heap of `(time_when_free, worker)` pairs, starting with `(0, w)` for every worker.
For each task, pop the earliest-free worker, and push it back with its new finishing time.
The makespan is the largest finishing time.
:::

:::solution
```python
import heapq

def dynamic_makespan(costs, p):
    free = [(0, w) for w in range(p)]        # (time the worker becomes free, worker id)
    heapq.heapify(free)
    end = 0
    for c in costs:
        t, w = heapq.heappop(free)           # the first idle worker takes the next task
        heapq.heappush(free, (t + c, w))
        end = max(end, t + c)
    return end
```
A min-heap always yields the worker that becomes idle first; the tuple ordering breaks ties
by worker number. This is a tiny **discrete-event simulation**: we jump from event to event
instead of ticking a clock. The third test shows dynamic scheduling's weakness: a big task at
the end of the queue still leaves everyone else idle while it runs.
:::
:::

:::exercise [medium] Halo cost of a decomposition
An $N \times N$ grid is split among $p$ processes either into `"strips"` ($p$ horizontal
strips) or `"blocks"` (a $\sqrt{p} \times \sqrt{p}$ grid; $p$ is a perfect square and $\sqrt{p}$
divides $N$). Write `comm_to_comp(N, p, layout)` that returns, for an **interior** process,
the ratio (ghost values received per step) / (cells owned), with one ghost layer and four
neighbours per cell.

```python starter
import math

def comm_to_comp(N, p, layout):
    pass
```

```python tests
assert abs(comm_to_comp(1024, 16, "strips") - (2 * 1024) / (1024 * 1024 / 16)) < 1e-12
assert abs(comm_to_comp(1024, 16, "blocks") - (4 * 256) / (256 * 256)) < 1e-12
assert comm_to_comp(4096, 256, "blocks") < comm_to_comp(4096, 256, "strips")
assert abs(comm_to_comp(1024, 4, "strips") - comm_to_comp(1024, 4, "blocks")) < 1e-12, "equal at p = 4"
```

:::hint
For strips, a process owns $N^2/p$ cells and receives $2N$ values. For blocks, the side is
$b = N/\sqrt{p}$; the process owns $b^2$ cells and receives $4b$.
:::

:::solution
```python
import math

def comm_to_comp(N, p, layout):
    if layout == "strips":
        return (2 * N) / (N * N / p)
    b = N // math.isqrt(p)
    return (4 * b) / (b * b)
```
For strips the ratio is $2p/N$, growing linearly in $p$; for blocks it is $4/b = 4\sqrt{p}/N$,
growing only as $\sqrt{p}$. At $p = 4$ both are $8/N$, matching the worked example's
break-even point. When the ratio approaches 1, processes spend as much time talking as
computing, and adding more of them stops helping.
:::
:::

:::exercise [hard] Longest task first
Dynamic scheduling suffers when a large task comes last. The **LPT** rule (longest processing
time first) sorts the tasks by decreasing cost and then schedules them dynamically. Ronald
Graham proved in 1969 that LPT's makespan is never more than $\tfrac{4}{3}$ of the best
possible. Write `lpt_makespan(costs, p)`, and `lower_bound(costs, p)` returning
$\max(\max_i c_i,\ \sum_i c_i / p)$, a bound that no schedule can beat.

```python starter
import heapq

def lpt_makespan(costs, p):
    pass

def lower_bound(costs, p):
    pass
```

```python tests
assert lpt_makespan([1, 1, 1, 1, 1, 5], 2) == 5
assert lpt_makespan([3, 3, 2, 2, 2], 2) == 7, "LPT is not always optimal: 3+3 | 2+2+2 = 6 is better"
assert lower_bound([3, 3, 2, 2, 2], 2) == 6
assert lower_bound([10, 1, 1], 3) == 10
import random
rng = random.Random(0)
for _ in range(200):
    costs = [rng.randint(1, 20) for _ in range(rng.randint(1, 15))]
    p = rng.randint(1, 5)
    assert lower_bound(costs, p) <= lpt_makespan(costs, p) <= sum(costs)
```

:::hint
Reuse the heap simulation from the dynamic-scheduling exercise on `sorted(costs, reverse=True)`.
For the bound: the longest task must run somewhere, and the total work divided by $p$ is the
time if the work were spread perfectly.
:::

:::solution
```python
import heapq

def lpt_makespan(costs, p):
    free = [(0, w) for w in range(p)]
    heapq.heapify(free)
    end = 0
    for c in sorted(costs, reverse=True):
        t, w = heapq.heappop(free)
        heapq.heappush(free, (t + c, w))
        end = max(end, t + c)
    return end

def lower_bound(costs, p):
    if not costs:
        return 0
    return max(max(costs), sum(costs) / p)
```
Scheduling big tasks first leaves the small ones to fill the gaps at the end, so no worker
starts a long task late. The second test shows LPT can still miss the optimum: with costs
3, 3, 2, 2, 2 it puts the two 3s on different workers and ends at 7, while 3 + 3 against
2 + 2 + 2 ends at 6. Finding the optimum is NP-hard (it is the multiprocessor scheduling
problem), which is why practical runtimes use simple rules like LPT and dynamic scheduling.
:::
:::

:::exercise [hard] An order-independence checker
Write `order_independent(body, init, n, trials=20)`. `init()` returns a fresh state (a dict),
and `body(state, i)` runs iteration `i`. Run the iterations `0..n-1` in order, in reverse, and
in `trials` random orders (use `random.Random(seed)` with seeds `0..trials-1` so the check is
repeatable), and return `True` if every run ends in the same state. Then use it to classify
the three loops in the tests.

```python starter
import random

def order_independent(body, init, n, trials=20):
    pass
```

```python tests
def init():
    return {"a": [5, 3, 8, 1, 9, 2], "b": [0] * 6, "m": 0}

def scale(s, i): s["b"][i] = 3 * s["a"][i]
def shift(s, i):
    if i + 1 < 6:
        s["a"][i] = s["a"][i + 1]
def running_max(s, i): s["m"] = max(s["m"], s["a"][i])

assert order_independent(scale, init, 6) is True
assert order_independent(shift, init, 6) is False, "a[i] = a[i+1] reads what another iteration writes"
assert order_independent(running_max, init, 6) is True, "max is associative and commutative"
```

:::hint
Build the list of orders first: `list(range(n))`, the reverse, and `random.Random(s).sample(range(n), n)`
for each seed. Run each on a *fresh* state from `init()` and compare the dictionaries with `==`.
:::

:::solution
```python
import random

def order_independent(body, init, n, trials=20):
    orders = [list(range(n)), list(range(n - 1, -1, -1))]
    orders += [random.Random(s).sample(range(n), n) for s in range(trials)]
    results = []
    for order in orders:
        state = init()
        for i in order:
            body(state, i)
        results.append(state)
    return all(r == results[0] for r in results)
```
`shift` copies each element from its right neighbour. Run left to right, every iteration reads
the old value; run right to left, the values ripple along and the whole array fills with the
last element. That is an **anti-dependence**: iteration $i$ must read `a[i+1]` before iteration
$i+1$ overwrites it. `running_max` passes because `max` is associative and commutative, so it
can be parallelised as a **max-reduction** (each worker finds its own maximum, then the maxima
are combined), but like the sum it still needs a reduction rather than a shared variable. And
remember: passing a random test is evidence, not proof.
:::
:::

:::summary
- Clock speeds stalled around 2005 because dynamic power $\approx C V^2 f$ and voltage could no longer fall (the end of **Dennard scaling**); extra transistors became extra **cores**.
- **Concurrency** is structure (overlapping activities); **parallelism** is simultaneous execution for speed. **Data parallelism** applies one operation to many items; **task parallelism** runs different operations at once.
- Three machine families: **shared memory** (threads, OpenMP), **distributed memory** (messages, MPI) and **accelerators** (GPUs, CUDA). Nearly all parallel programs are **SPMD**.
- Design with **PCAM**: partition, communicate, agglomerate, map. **Domain decomposition** with **ghost cells** is the workhorse; blocks beat strips because surface grows more slowly than volume.
- A parallel run ends with its slowest worker (the **makespan**). Balance *work*, not data: interleave (cyclic) when costs vary smoothly, schedule dynamically when they are unpredictable.
- Iterations can run in parallel only if they are **independent**; loop-carried dependences need a different algorithm, and shared accumulators need a **reduction**.
:::
