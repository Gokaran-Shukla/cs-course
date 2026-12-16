---
title: "Speed-up laws and performance models"
minutes: 85
objectives:
  - "Define speed-up, efficiency, strong scaling and weak scaling, and compute them from measurements"
  - "Derive and apply Amdahl's law and Gustafson's law, and explain why they do not contradict each other"
  - "Use the Karp-Flatt metric and a latency-bandwidth cost model to diagnose poor scaling"
  - "Analyse a parallel computation by its work and span, and bound its running time with Brent's theorem"
  - "Use the roofline model to predict whether a kernel is limited by arithmetic or by memory bandwidth"
---

Your simulation takes 100 hours on one core. You profile it and find that 95% of the time is
spent in a loop that parallelises perfectly; the other 5% reads the input and writes the
results, one step at a time. Your group can rent 1,000 cores. How fast will the run be?
Not 6 minutes. Not even close: the answer is just over 5 hours, a speed-up of about 20, and
it would still be about 20 with a million cores. Before you spend a week parallelising a code,
or a grant on hardware, you want to know numbers like this in advance. This lesson gives you
the handful of simple models that predict them, and the measurements that tell you which
model your program is obeying.

## Speed-up, efficiency and two kinds of scaling

Let $T_1$ be the time of the best serial program and $T_p$ the time on $p$ processors. Then

$$ S(p) = \frac{T_1}{T_p} \qquad\text{(the **speed-up**)}, \qquad E(p) = \frac{S(p)}{p} \qquad\text{(the **efficiency**)}. $$

**Linear speed-up** means $S(p) = p$, that is $E = 1$: every processor is fully useful.
Usually $S(p) < p$. Occasionally $S(p) > p$, **super-linear speed-up**, typically because
$p$ processors have $p$ times as much cache, and the per-processor piece suddenly fits in it.

Use the *best serial program* for $T_1$, not the parallel program run on one processor. A
parallel code that is twice as slow as a good serial one on one core will show beautiful
speed-up curves that mean nothing.

There are two ways to run a scaling experiment:

* **Strong scaling**: keep the problem size fixed and add processors. The question is "how
  much faster can I solve *this* problem?" Ideal: $T_p = T_1/p$.
* **Weak scaling**: grow the problem with the processors, keeping the work per processor fixed.
  The question is "can I solve a $p$-times bigger problem in the same time?" Ideal: $T_p$
  stays constant, and the **weak-scaling efficiency** is $T_1(n) / T_p(pn)$.

Climate models, cosmology and molecular dynamics codes mostly care about weak scaling: when a
bigger machine arrives, scientists run a finer grid or more particles, not the old problem
faster.

## Amdahl's law

Gene Amdahl's 1967 argument is simple. Split the serial run time into a fraction $f$ that is
inherently serial and $1 - f$ that parallelises perfectly. On $p$ processors the serial part
still takes $f T_1$ and the parallel part takes $(1 - f) T_1 / p$, so

$$ S(p) = \frac{T_1}{f T_1 + (1-f)T_1/p} = \frac{1}{f + \dfrac{1-f}{p}} \;\xrightarrow{\;p\to\infty\;}\; \frac{1}{f}. $$

This is **Amdahl's law**. However many processors you add, the speed-up can never exceed
$1/f$. With 5% serial work, the ceiling is 20.

```python run
import numpy as np
import matplotlib.pyplot as plt

def amdahl(f, p):
    return 1.0 / (f + (1.0 - f) / p)

print("Speed-up with 5% serial work:")
for p in [1, 10, 100, 1000, 10**6]:
    print(f"  p = {p:>7}: S = {amdahl(0.05, p):6.2f},  E = {amdahl(0.05, p) / p:.4f}")

p = np.logspace(0, 4, 200)
for f in [0.001, 0.01, 0.05, 0.25]:
    plt.loglog(p, amdahl(f, p), label=f"f = {f}")
plt.loglog(p, p, "k:", label="linear")
plt.xlabel("processors p"); plt.ylabel("speed-up S(p)")
plt.title("Amdahl's law"); plt.legend(); plt.grid(True, which="both", alpha=0.3)
plt.show()
```

The curves flatten sharply. Even 1% serial work caps the speed-up at 100, and by
$p = 100$ you already get only half of that ideal: the efficiency is 0.5. The practical
message: **before adding processors, shrink the serial fraction**. Parallelise the input
reading, overlap output with computation, remove the one global step that everyone waits for.

## Gustafson's law

In 1988 John Gustafson, at Sandia National Laboratories, reported speed-ups above 1,000 on a
1,024-processor machine, which Amdahl's law seemed to forbid. His explanation was that
Amdahl fixes the *problem*, but scientists fix the *time*. Given a bigger machine, they run a
bigger problem in about the same time, and in most codes the serial part (setup, input) grows
much more slowly than the parallel part (the grid, the particles).

So measure the fractions on the *parallel* run instead. Let a fraction $s$ of the time on $p$
processors be serial and $1 - s$ parallel. Running that same, scaled-up job on one processor
would take $s + p(1 - s)$ (the parallel part done by one processor instead of $p$), so the
**scaled speed-up** is

$$ S_{\text{scaled}}(p) = s + p\,(1 - s) = p - s\,(p - 1). $$

This is **Gustafson's law**: the speed-up grows linearly in $p$, with slope $1 - s$.

```python run
def amdahl(f, p):
    return 1 / (f + (1 - f) / p)

def gustafson(s, p):
    return p - s * (p - 1)

print(f"{'p':>6} {'Amdahl f=0.05':>14} {'Gustafson s=0.05':>17}")
for p in [1, 16, 256, 1024, 4096]:
    print(f"{p:>6} {amdahl(0.05, p):>14.1f} {gustafson(0.05, p):>17.1f}")
```

The two laws do not contradict each other. They answer different questions with different
definitions of the serial fraction:

| | Amdahl | Gustafson |
|---|---|---|
| Problem size | fixed | grows with $p$ |
| Serial fraction measured on | the serial run ($f$) | the parallel run ($s$) |
| Scaling it describes | strong | weak |
| Message | the serial part limits you | bigger machines solve bigger problems |

A 5% serial fraction on a 1,024-processor run corresponds to a far smaller fraction of the
equivalent one-processor run, because that run would spend $p$ times longer on the parallel
part. Both laws are right; the question is which one matches what you want to do.

## Where the time goes: overheads and the Karp-Flatt metric

Real programs also pay **parallel overheads** that the serial program never had:
communication, synchronisation (waiting at barriers), load imbalance, and extra work such as
recomputing values instead of sending them. A useful model is

$$ T_p = \frac{T_1}{p} + T_{\text{serial}} + T_{\text{overhead}}(p). $$

Communication is usually modelled with the **latency-bandwidth model** (also called the
Hockney model): sending a message of $n$ bytes costs

$$ T_{\text{msg}}(n) = \alpha + \beta n, $$

where $\alpha$ is the **latency** (the fixed start-up cost, around a microsecond on a good
cluster network) and $\beta$ the inverse **bandwidth** (time per byte; 10 GB/s means
$\beta = 0.1$ ns/byte). Small messages are dominated by $\alpha$, large ones by $\beta n$. A
combining step across $p$ processes, such as a global sum, costs about $\alpha \log_2 p$ when
done in a tree (lesson 5). Overheads like these grow with $p$, so $T_p$ eventually *rises*:
there is a best number of processors, beyond which adding more makes the run slower.

How can you tell, from timings alone, whether poor scaling is due to a serial part or to
growing overhead? Alan Karp and Horace Flatt (1990) proposed solving Amdahl's law for $f$
using the *measured* speed-up. The **experimentally determined serial fraction** is

$$ e = \frac{1/S - 1/p}{1 - 1/p}. $$

If $e$ stays roughly constant as $p$ grows, a genuine serial fraction is limiting you. If $e$
*grows* with $p$, overhead (communication, synchronisation, imbalance) is the culprit.

:::example Diagnosing a scaling problem
**Problem.** A code takes $T_1 = 100$ s on one core. On 2, 4, 8, 16, 32 and 64 cores it
takes 51.4, 27.3, 15.5, 9.7, 7.1 and 5.9 s. What is limiting it, and is it worth going to 128
cores?

**Plan.** Compute $S$, $E$ and the Karp-Flatt $e$ for each $p$, and look at the trend in $e$.

**Solution.**

```python run
T1 = 100.0
data = {2: 51.4, 4: 27.3, 8: 15.5, 16: 9.7, 32: 7.1, 64: 5.9}
print(f"{'p':>4} {'Tp':>6} {'S':>6} {'E':>6} {'e':>7}")
for p, Tp in data.items():
    S = T1 / Tp
    E = S / p
    e = (1 / S - 1 / p) / (1 - 1 / p)
    print(f"{p:>4} {Tp:>6.1f} {S:>6.2f} {E:>6.2f} {e:>7.4f}")
```

1. The speed-up rises from 1.95 to about 17, but the efficiency falls from 0.97 to 0.26.
2. The Karp-Flatt value $e$ is not constant: it climbs steadily from about 0.028 to 0.044.
3. A pure serial fraction would give a flat $e$. A rising $e$ means an overhead that grows
   with $p$: here a cost of roughly $0.4 \log_2 p$ seconds, the signature of a tree-shaped
   global operation, plus a serial part of about 2%.
4. Going from 64 to 128 cores would halve the parallel work (about 0.8 s saved) but add one
   more level to the tree (0.4 s): a gain of maybe 0.4 s, at twice the cost. Not worth it.

**Check.** The data were generated from $T_p = 100\,(0.02 + 0.98/p) + 0.4 \log_2 p$, and
the diagnosis recovers both ingredients. On real measurements the fix would be to reduce how
often the global operation happens, or to overlap it with computation.
:::

## Work and span

Amdahl's law treats a program as two lumps, serial and parallel. A finer model looks at the
program's **dependence graph**: a directed acyclic graph (**DAG**) whose nodes are tasks and
whose edges say "this must finish before that can start". Two numbers summarise it:

* the **work** $T_1$: the total time of all tasks, which is the time on one processor;
* the **span** $T_\infty$ (also called the **critical path** or **depth**): the time of the
  longest chain of dependent tasks, which is the time on infinitely many processors.

Their ratio $T_1 / T_\infty$ is the **parallelism**: the largest speed-up any number of
processors could give. Two simple laws bound the time $T_p$ on $p$ processors:

$$ T_p \ge \frac{T_1}{p} \quad\text{(work law)}, \qquad T_p \ge T_\infty \quad\text{(span law)}. $$

And a matching upper bound: a **greedy scheduler**, one that never leaves a processor idle
while some task is ready, achieves

$$ T_p \le \frac{T_1}{p} + T_\infty. $$

This is **Brent's theorem** (Richard Brent, 1974; Graham proved the scheduling version in
1969). It says that a greedy scheduler is always within a factor of 2 of optimal, and that it
gets almost linear speed-up whenever $p$ is well below the parallelism $T_1/T_\infty$. The
work-stealing runtimes of Cilk, Intel's TBB, OpenMP tasks and Rust's Rayon are built on
exactly this analysis.

Here is the sum of 16 numbers done as a tree: 8 additions of pairs, then 4, 2, 1. The code
builds the DAG with `networkx`, computes work and span, and simulates a greedy scheduler with
unit-time tasks.

```python run
import networkx as nx

def tree_sum_dag(n):
    """DAG of a tree reduction of n leaves (n a power of 2). Each addition is a unit task."""
    G = nx.DiGraph()
    level = [f"x{i}" for i in range(n)]      # inputs: no work, so they are not tasks
    k = 0
    while len(level) > 1:
        nxt = []
        for a, b in zip(level[::2], level[1::2]):
            node = f"+{k}"; k += 1
            G.add_node(node)
            for src in (a, b):
                if src in G:                  # an earlier addition feeds this one
                    G.add_edge(src, node)
            nxt.append(node)
        level = nxt
    return G

def greedy_steps(G, p):
    """Unit-time tasks; each step runs up to p ready tasks. Returns the number of steps."""
    remaining = {v: G.in_degree(v) for v in G}
    ready = sorted(v for v, d in remaining.items() if d == 0)
    steps = 0
    while ready:
        run, ready = ready[:p], ready[p:]
        steps += 1
        for v in run:
            for w in G.successors(v):
                remaining[w] -= 1
                if remaining[w] == 0:
                    ready.append(w)
    return steps

G = tree_sum_dag(16)
work = G.number_of_nodes()
span = nx.dag_longest_path_length(G) + 1     # path length counts edges; we want nodes
print(f"work T1 = {work}, span Tinf = {span}, parallelism = {work / span:.2f}")
for p in [1, 2, 4, 8, 16]:
    Tp = greedy_steps(G, p)
    lower = max(work / p, span)
    print(f"p = {p:>2}: greedy Tp = {Tp:>2}   lower bound {lower:5.2f}   Brent bound {work / p + span:5.2f}")
```

The tree sum of $n$ numbers has work $n - 1$ and span $\log_2 n$, so its parallelism is about
$n / \log_2 n$. Adding numbers one after another has the same work but span $n - 1$:
parallelism 1. *Same work, different span*: the shape of the algorithm, not just its operation
count, decides how parallel it is. Lesson 7 designs algorithms with this in mind.

## The roofline: arithmetic or memory?

The last model asks a different question: on *one* processor or GPU, what limits a kernel, the
arithmetic units or the memory? sys-340 lesson 6 introduced the **roofline model** (Samuel
Williams, Andrew Waterman and David Patterson, 2009). A kernel's **arithmetic intensity** $I$
is the number of floating-point operations it does per byte moved to or from main memory. A
machine with peak compute $P$ (FLOP/s) and memory bandwidth $B$ (bytes/s) can then run the
kernel at most at

$$ \text{attainable} = \min(P,\; I \times B). $$

The **ridge point** $I^* = P/B$ separates **memory-bound** kernels ($I < I^*$, limited by
bandwidth: more cores will not help once the memory is saturated) from **compute-bound** ones
($I > I^*$). This matters for parallel programming because memory bandwidth is shared: on a
node, a memory-bound loop often stops speeding up after 8 or 16 of its 64 cores.

:::example Is the N-body force loop memory-bound?
**Problem.** A CPU node has peak $P = 3$ TFLOP/s (double precision) and $B = 200$ GB/s.
Predict the attainable performance of (a) the **STREAM triad** `a[i] = b[i] + s * c[i]` and
(b) the all-pairs force calculation of an N-body code with 10,000 bodies, where each pair
interaction costs about 20 floating-point operations and the bodies' positions and masses (32
bytes each) are read once from memory and then reused from cache.

**Plan.** Compute $I$ for each kernel, compare with the ridge point $P/B$, and apply the
roofline formula.

**Solution.**

```python run
P = 3e12          # FLOP/s
B = 200e9         # bytes/s
ridge = P / B
print(f"ridge point: {ridge:.0f} FLOP/byte")

def attainable(I):
    return min(P, I * B)

# (a) triad: 2 flops (multiply, add); 3 doubles moved (read b, read c, write a) = 24 bytes
I_triad = 2 / 24
# (b) N-body: N^2 pairs * 20 flops, but only N * 32 bytes read from memory
N = 10_000
I_nbody = (N * N * 20) / (N * 32)

for name, I in [("triad", I_triad), ("N-body", I_nbody)]:
    kind = "memory-bound" if I < ridge else "compute-bound"
    print(f"{name:7}: I = {I:10.3f} FLOP/byte -> {attainable(I) / 1e9:7.1f} GFLOP/s ({kind})")
```

1. The ridge point is 15 FLOP/byte: a kernel needs 15 operations per byte to keep the
   arithmetic units busy.
2. The triad does 2 operations per 24 bytes, $I \approx 0.083$, so at most about 17 GFLOP/s,
   under 1% of peak. It is hopelessly memory-bound: parallelising it helps only until the
   memory bus is saturated.
3. The N-body loop does $20N^2$ operations on $32N$ bytes, $I = 20N/32 = 6{,}250$ FLOP/byte.
   It is firmly compute-bound and can approach peak, so it should scale with cores. That is
   why N-body is the module's project: it rewards parallelism.

**Check.** Real STREAM triad measurements on server nodes are indeed a few percent of peak,
and direct N-body codes are a classic showcase of GPU speed-ups. The roofline is an upper
bound; real kernels sit below it, and the gap tells you how much tuning is left.
:::

:::warning Common mistakes
1. **Measuring speed-up against the parallel code on one core.** $T_1$ must be the best
   serial program, or your speed-ups are inflated.
2. **Applying Amdahl to weak scaling (or Gustafson to strong scaling).** Say which experiment
   you ran, and measure the serial fraction on the matching run.
3. **Treating the serial fraction as fixed.** Overheads grow with $p$. Compute the Karp-Flatt
   $e$ for each $p$ and look at the trend.
4. **Confusing work with span.** An algorithm can do little work and still be serial (adding
   numbers left to right). Count both.
5. **Parallelising a memory-bound kernel across all cores and expecting linear speed-up.**
   Check the roofline: once the memory bandwidth is used up, extra cores only wait.
6. **Too few measurements.** Run each timing several times and report the minimum or median;
   a single run on a shared machine can be off by tens of percent.
:::

:::quiz Quick check
- q: "A program is 10% serial. What is the largest speed-up Amdahl's law allows on any number of processors?"
  options: ["9", "10", "90", "Unlimited"]
  answer: B
  solution: |
    1. Amdahl: $S(p) = 1/(f + (1-f)/p)$ with $f = 0.1$.
    2. As $p \to \infty$, $(1-f)/p \to 0$, so $S \to 1/f = 10$. So **B**.
    3. A comes from $1/f - 1$. C mixes up percentages. D would need $f = 0$.
- q: "On 100 processors, 4% of a run's time is serial (measured on the parallel run). What scaled speed-up does Gustafson's law give?"
  options: ["$25$", "$96.04$", "$100$", "$4$"]
  answer: B
  solution: |
    1. Gustafson: $S = p - s(p-1)$ with $p = 100$, $s = 0.04$.
    2. $S = 100 - 0.04 \times 99 = 100 - 3.96 = 96.04$. So **B**.
    3. A is Amdahl's ceiling $1/0.04$, the wrong law for a fraction measured on the parallel run. C ignores the serial part. D confuses the percentage with the speed-up.
- q: "A computation has work $T_1 = 1000$ and span $T_\\infty = 10$. Which statements are true? Select all that apply."
  type: multi
  options: ["Its parallelism is 100", "On 10 processors a greedy scheduler takes at most 110 time units", "On 1000 processors it can finish in 1 time unit", "On 4 processors no scheduler can finish in under 250 time units"]
  answer: [A, B, D]
  solution: |
    1. Parallelism $T_1/T_\infty = 1000/10 = 100$: A is true.
    2. Brent: $T_{10} \le 1000/10 + 10 = 110$: B is true.
    3. The span law says $T_p \ge T_\infty = 10$ whatever $p$ is, so 1 time unit is impossible: C is false.
    4. The work law says $T_4 \ge 1000/4 = 250$: D is true.
    5. So **A, B and D**.
- q: "Measured speed-ups give a Karp-Flatt serial fraction $e$ of 0.01, 0.02, 0.04 and 0.08 on 2, 4, 8 and 16 processors. What does this suggest?"
  options: ["A fixed serial fraction of about 1%", "An overhead that grows with the number of processors", "Super-linear speed-up", "Perfect scaling"]
  answer: B
  solution: |
    1. For a genuine serial fraction, $e$ would be roughly constant.
    2. Here $e$ doubles each time $p$ doubles, so the loss grows with $p$: communication, synchronisation or imbalance. So **B**.
    3. A would give a flat $e$. C would give $S > p$, which makes $e$ negative. D would give $e = 0$.
- q: "A kernel has arithmetic intensity 0.5 FLOP/byte on a machine with 2 TFLOP/s peak and 100 GB/s bandwidth. What limits it?"
  options: ["Compute; it can reach 2 TFLOP/s", "Memory bandwidth; it can reach at most 50 GFLOP/s", "Memory bandwidth; it can reach at most 100 GFLOP/s", "Latency; it can reach at most 0.5 GFLOP/s"]
  answer: B
  solution: |
    1. Ridge point $P/B = 2\times10^{12}/10^{11} = 20$ FLOP/byte; $0.5 < 20$, so the kernel is memory-bound.
    2. Attainable $= \min(2\times10^{12},\ 0.5 \times 10^{11}) = 5\times10^{10}$ = 50 GFLOP/s. So **B**.
    3. A ignores the bandwidth limit. C forgets to multiply by the intensity. D is not what the roofline computes.
:::

## Exercises

:::exercise [easy] Amdahl in code
Write `amdahl(f, p)` returning Amdahl's speed-up, and `processors_for(f, target)` returning the
smallest whole number of processors whose speed-up is at least `target`, or `None` if the
target is impossible (at or above $1/f$).

```python starter
def amdahl(f, p):
    pass

def processors_for(f, target):
    pass
```

```python tests
assert abs(amdahl(0.05, 1) - 1) < 1e-12
assert abs(amdahl(0.0, 8) - 8) < 1e-12
assert abs(amdahl(0.05, 1000) - 19.627) < 1e-3
assert processors_for(0.1, 5) == 9, "S(9) = 5.0 exactly"
assert processors_for(0.1, 10) is None, "the ceiling 1/f = 10 is never reached"
assert processors_for(0.05, 19) == 361
assert processors_for(0.2, 1) == 1
```

:::solution
```python
def amdahl(f, p):
    return 1 / (f + (1 - f) / p)

def processors_for(f, target):
    if f > 0 and target >= 1 / f:
        return None
    p = 1
    while amdahl(f, p) < target - 1e-12:
        p += 1
    return p
```
The loop could be replaced by solving $1/(f + (1-f)/p) = S$ for $p$, giving
$p = S(1-f)/(1 - fS)$, then rounding up. The small tolerance `1e-12` stops floating-point
rounding from rejecting an exact hit such as $S(9) = 5$ with $f = 0.1$. Notice how expensive
the last few units of speed-up are: 361 processors for 19 when the ceiling is 20.
:::
:::

:::exercise [easy] Strong and weak scaling efficiency
Write `strong_efficiency(T1, Tp, p)` returning $T_1/(p T_p)$, and `weak_efficiency(T_base, Tp)`
returning $T_{\text{base}} / T_p$, where `T_base` is the time of the base problem on one
processor and `Tp` the time of the $p$-times larger problem on $p$ processors.

```python starter
def strong_efficiency(T1, Tp, p):
    pass

def weak_efficiency(T_base, Tp):
    pass
```

```python tests
assert abs(strong_efficiency(100, 25, 4) - 1.0) < 1e-12
assert abs(strong_efficiency(100, 50, 4) - 0.5) < 1e-12
assert abs(weak_efficiency(10, 10) - 1.0) < 1e-12
assert abs(weak_efficiency(10, 12.5) - 0.8) < 1e-12
```

:::solution
```python
def strong_efficiency(T1, Tp, p):
    return T1 / (p * Tp)

def weak_efficiency(T_base, Tp):
    return T_base / Tp
```
Strong-scaling efficiency is speed-up per processor. In weak scaling, ideal behaviour is a
constant run time, so efficiency is just the ratio of the base time to the scaled time:
12.5 s instead of 10 s means 80%.
:::
:::

:::exercise [medium] Karp-Flatt from a table
Write `karp_flatt(T1, times)` where `times` maps processor counts to measured times. Return a
dictionary mapping each $p > 1$ to its experimentally determined serial fraction $e$, rounded
to 4 decimal places. Then write `diagnose(T1, times)` returning `"serial"` if the largest $e$ is
at most 1.25 times the smallest, and `"overhead"` otherwise.

```python starter
def karp_flatt(T1, times):
    pass

def diagnose(T1, times):
    pass
```

```python tests
t = {2: 52.5, 4: 28.75, 8: 16.875}
assert karp_flatt(100, t) == {2: 0.05, 4: 0.05, 8: 0.05}, karp_flatt(100, t)
assert diagnose(100, t) == "serial"
t2 = {2: 51.4, 4: 27.3, 8: 15.5, 16: 9.7, 32: 7.1, 64: 5.9}
kf = karp_flatt(100, t2)
assert abs(kf[2] - 0.028) < 1e-3 and kf[64] > kf[2]
assert diagnose(100, t2) == "overhead"
assert 1 not in karp_flatt(100, {1: 100, 2: 50})
```

:::hint
For each $p > 1$: $S = T_1/T_p$, then $e = (1/S - 1/p)/(1 - 1/p)$. Skip $p = 1$, where the
formula divides by zero.
:::

:::solution
```python
def karp_flatt(T1, times):
    out = {}
    for p, Tp in times.items():
        if p == 1:
            continue
        S = T1 / Tp
        out[p] = round((1 / S - 1 / p) / (1 - 1 / p), 4)
    return out

def diagnose(T1, times):
    e = karp_flatt(T1, times).values()
    return "serial" if max(e) <= 1.25 * min(e) else "overhead"
```
The first table was generated by Amdahl's law with $f = 0.05$, so $e$ recovers exactly 0.05 at
every $p$. The second is the worked example's data, where $e$ climbs from 0.028 to 0.044: a
rise of more than 25%, so the diagnosis is overhead. The 1.25 threshold is a judgment call;
with real, noisy timings you should look at the trend over many processor counts.
:::
:::

:::exercise [medium] The best number of processors
A code has a perfectly parallel part taking `T1` seconds serially and, on $p$ processors, a
global combining step costing `alpha * log2(p)` seconds. So
$T(p) = T_1/p + \alpha \log_2 p$. Write `best_p(T1, alpha, pmax)` that returns the pair
`(p, T)` with the smallest time over whole numbers $1 \le p \le$ `pmax` (smallest $p$ on ties).

```python starter
import math

def best_p(T1, alpha, pmax):
    pass
```

```python tests
p, T = best_p(100.0, 0.4, 1000)
assert p == 173, p
assert abs(T - (100 / 173 + 0.4 * math.log2(173))) < 1e-12
assert best_p(100.0, 0.4, 64)[0] == 64, "the optimum is beyond pmax, so use them all"
assert best_p(1.0, 10.0, 100) == (1, 1.0), "huge overhead: stay serial"
```

:::hint
Set the derivative to zero: $-T_1/p^2 + \alpha/(p \ln 2) = 0$ gives $p^* = T_1 \ln 2 / \alpha$.
You can check that, but a simple loop over all $p$ is fine and avoids rounding questions.
:::

:::solution
```python
import math

def best_p(T1, alpha, pmax):
    best = None
    for p in range(1, pmax + 1):
        T = T1 / p + alpha * math.log2(p)
        if best is None or T < best[1]:
            best = (p, T)
    return best
```
Calculus gives $p^* = T_1 \ln 2/\alpha = 100 \times 0.693/0.4 \approx 173.3$, and the loop finds
$p = 173$. Beyond it each extra processor saves less parallel time than it adds in
communication. Note how flat the curve is near the optimum: $T(128)$ and $T(256)$ differ from
$T(173)$ by only a few percent, while the cost in core-hours rises in proportion to $p$. In
practice people run below the time-optimal $p$, where efficiency is still high.
:::
:::

:::exercise [hard] A greedy scheduler and Brent's bound
A computation is given as a dictionary `deps` mapping each task to the list of tasks it depends
on; every task takes one time step. Write `work_span(deps)` returning `(work, span)`, and
`greedy(deps, p)` returning the number of steps a greedy scheduler takes when, at each step, it
runs up to $p$ ready tasks, choosing the ready tasks in sorted order of their names. Do not use
networkx.

```python starter
def work_span(deps):
    pass

def greedy(deps, p):
    pass
```

```python tests
chain = {"a": [], "b": ["a"], "c": ["b"], "d": ["c"]}
assert work_span(chain) == (4, 4)
assert greedy(chain, 4) == 4
fan = {"s": [], "x1": ["s"], "x2": ["s"], "x3": ["s"], "x4": ["s"], "t": ["x1", "x2", "x3", "x4"]}
assert work_span(fan) == (6, 3)
assert greedy(fan, 1) == 6
assert greedy(fan, 2) == 4
assert greedy(fan, 4) == 3
import random
rng = random.Random(3)
for trial in range(50):
    n = rng.randint(1, 25)
    names = [f"t{i:02d}" for i in range(n)]
    deps = {v: [u for u in names[:i] if rng.random() < 0.2] for i, v in enumerate(names)}
    W, D = work_span(deps)
    for p in [1, 2, 3, 8]:
        Tp = greedy(deps, p)
        assert max(W / p, D) <= Tp <= W / p + D, (deps, p, Tp)
```

:::hint
Span: the "level" of a task is 1 plus the largest level of its dependencies (0 if it has none);
compute it with memoised recursion, and the span is the largest level. Greedy: keep a count of
unfinished dependencies for each task and a list of dependants; a task becomes ready when its
count reaches 0. Tasks that become ready during a step may only run from the *next* step.
:::

:::solution
```python
def work_span(deps):
    level = {}
    def lv(v):
        if v not in level:
            level[v] = 1 + max((lv(u) for u in deps[v]), default=0)
        return level[v]
    return len(deps), max((lv(v) for v in deps), default=0)

def greedy(deps, p):
    waiting = {v: len(us) for v, us in deps.items()}
    children = {v: [] for v in deps}
    for v, us in deps.items():
        for u in us:
            children[u].append(v)
    ready = sorted(v for v, c in waiting.items() if c == 0)
    steps = 0
    while ready:
        run, ready = ready[:p], ready[p:]
        steps += 1
        newly = []
        for v in run:
            for w in children[v]:
                waiting[w] -= 1
                if waiting[w] == 0:
                    newly.append(w)
        ready = sorted(ready + newly)
    return steps
```
The random tests check the work law, the span law and Brent's bound on 200 random DAGs. Why
does any greedy scheduler meet Brent's bound? Call a step **complete** if it runs $p$ tasks and
**incomplete** otherwise. There are at most $T_1/p$ complete steps, because each does $p$ units
of the total work. In an incomplete step *every* ready task runs, including the first task of
every longest remaining chain, so the remaining span drops by one: there are at most $T_\infty$
incomplete steps. Adding the two counts gives $T_p \le T_1/p + T_\infty$.
:::
:::

:::exercise [hard] How big must a tile be?
Multiplying two $n \times n$ double-precision matrices with **tiles** of size $b \times b$ does
$2n^3$ operations and, if each pair of tiles is loaded from memory once per tile product, moves
about $16 n^3 / b$ bytes, so its arithmetic intensity is $I(b) = b/8$ FLOP/byte. Three tiles
(of A, B and C) must fit in cache together: $3 \times 8 b^2 \le$ `cache_bytes`. Write
`smallest_compute_bound_tile(P, B, cache_bytes)` returning the smallest whole $b$ that makes the
kernel compute-bound ($I(b) \ge P/B$) while fitting in cache, or `None` if no tile size does both.

```python starter
def smallest_compute_bound_tile(P, B, cache_bytes):
    pass
```

```python tests
assert smallest_compute_bound_tile(3e12, 200e9, 1024 * 1024) == 120, "ridge 15 FLOP/byte needs b >= 120"
assert smallest_compute_bound_tile(3e12, 200e9, 300_000) is None, "three 120x120 tiles need 345,600 bytes"
assert smallest_compute_bound_tile(1e12, 1e12, 32 * 1024) == 8
assert smallest_compute_bound_tile(20e12, 100e9, 1024 * 1024) is None, "ridge 200 needs b = 1600, far too big"
```

:::hint
The compute-bound condition $b/8 \ge P/B$ gives $b \ge 8P/B$; take the ceiling. Then check that
this $b$ fits: $24 b^2 \le$ `cache_bytes`. A larger $b$ only makes the cache condition worse, so if
the smallest compute-bound $b$ does not fit, none does.
:::

:::solution
```python
import math

def smallest_compute_bound_tile(P, B, cache_bytes):
    b = math.ceil(8 * P / B - 1e-9)
    b = max(b, 1)
    return b if 24 * b * b <= cache_bytes else None
```
With a ridge point of 15 FLOP/byte, the tile must be at least $8 \times 15 = 120$ wide, and three
$120 \times 120$ tiles take $24 \times 14{,}400 = 345{,}600$ bytes, which fits in a 1 MiB cache.
On a machine with a ridge point of 200 the tile would need to be 1,600 wide (61 MB of tiles),
far beyond any cache: such a machine needs a second level of tiling (in registers or shared
memory) to reach its peak. This is the reasoning behind the tiling in every fast matrix
library, and behind the shared-memory tiles of the CUDA lesson.
:::
:::

:::summary
- **Speed-up** $S = T_1/T_p$ (against the best serial code) and **efficiency** $E = S/p$. **Strong scaling** fixes the problem; **weak scaling** grows it with $p$.
- **Amdahl**: $S = 1/(f + (1-f)/p) \le 1/f$. A small serial fraction caps strong scaling hard.
- **Gustafson**: $S = p - s(p-1)$ with $s$ measured on the parallel run. Bigger machines solve bigger problems; the laws answer different questions.
- Overheads grow with $p$: messages cost $\alpha + \beta n$, global combines about $\alpha \log_2 p$, so there is a best $p$. A rising **Karp-Flatt** $e$ reveals overhead rather than serial work.
- **Work** $T_1$ and **span** $T_\infty$ bound any schedule: $\max(T_1/p, T_\infty) \le T_p$, and a greedy scheduler achieves $T_p \le T_1/p + T_\infty$ (**Brent**). Parallelism is $T_1/T_\infty$.
- The **roofline** $\min(P, I B)$ tells whether a kernel is memory- or compute-bound; memory-bound kernels stop scaling once the bandwidth is saturated.
:::
