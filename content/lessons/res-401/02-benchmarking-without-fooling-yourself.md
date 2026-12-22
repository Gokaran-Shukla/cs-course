---
title: "Benchmarking without fooling yourself"
minutes: 110
objectives:
  - "Choose what to time and how, accounting for timer resolution, warm-up and the difference between latency and throughput"
  - "Summarise skewed timing data with medians, percentiles and non-parametric confidence intervals"
  - "Aggregate results across benchmarks correctly, and explain why the arithmetic mean of ratios misleads"
  - "Report speedup and scaling against an honest baseline, using Amdahl's and Gustafson's laws"
  - "Recognise unfair comparisons, including untuned baselines and coordinated omission in load tests"
---

"Our system is 2.3 times faster." Faster than what, on which inputs, measured how, and how sure
are you? Torsten Hoefler and Roberto Belli asked these questions of papers published at leading
parallel-computing conferences, in their paper *Scientific Benchmarking of Parallel Computing
Systems* (SC 2015), and found that a large share of them could not be interpreted: speedups
without saying what the base case was, single measurements with no indication of variation, means
of quantities that should not be averaged. These were not frauds. They were careful engineers who
had never been taught that a benchmark is an experiment, with all the design problems of lesson 1
plus a set of traps peculiar to computers. This lesson is about those traps. The first person a
careless benchmark fools is the person who ran it.

## What exactly are you measuring?

Before timing anything, decide what the number means.

* **Latency** is the time to complete one operation: the delay a single user experiences.
  **Throughput** is the number of operations completed per unit time under load. They are not
  reciprocals of each other once there is any concurrency or queueing: a system can raise
  throughput by batching while making every request wait longer.
* **Wall-clock time** (elapsed real time) includes waiting for disks, networks and other
  processes. **CPU time** counts only the time the processor spent on your process, possibly
  summed over several cores. A parallel program can use 64 seconds of CPU time in 1 second of
  wall-clock time. Users care about wall-clock time; CPU time is useful for cost and for
  diagnosing where time goes.
* A **timer** has a **resolution**, the smallest interval it can distinguish, and an overhead.
  If you time something that takes about as long as the resolution, you are measuring the clock.
  Time a batch of many operations and divide, or make each measured interval at least a few
  thousand times the resolution.

In Python, `time.perf_counter()` is the high-resolution wall-clock timer and `time.process_time()`
is CPU time for the current process. Measure the resolution before you trust either:

```python run
import time
import numpy as np

def timer_resolution(clock, tries=20000):
    """Smallest non-zero difference between consecutive readings."""
    best = float("inf")
    last = clock()
    for _ in range(tries):
        now = clock()
        if now != last:
            best = min(best, now - last)
            last = now
    return best

print(f"perf_counter resolution about {timer_resolution(time.perf_counter) * 1e9:,.0f} ns")
print(f"process_time resolution about {timer_resolution(time.process_time) * 1e9:,.0f} ns")

x = np.random.default_rng(0).random(200_000)
t0, c0 = time.perf_counter(), time.process_time()
for _ in range(20):
    np.sort(x)
t1, c1 = time.perf_counter(), time.process_time()
print(f"20 sorts: wall {1e3 * (t1 - t0):.1f} ms, CPU {1e3 * (c1 - c0):.1f} ms")
```

(If you run this in the browser, the resolution may look coarse: browsers deliberately blur their
high-resolution clocks to defend against timing side-channel attacks. Your native interpreter
will show far finer numbers. That is itself a lesson: the same code, measured in two environments,
gives different answers, so always report the environment.)

**Warm-up** is the other first-order effect. The first execution of almost anything is slower than
later ones: code and data are not yet in the caches, memory pages are touched for the first time
(each first touch is a page fault handled by the operating system), lazily initialised tables are
built, and just-in-time compilers (in Java, JavaScript, PyPy, Julia, or a GPU driver) compile the
hot code. Whether you should include warm-up depends on the question. For "how fast is a
long-running server in steady state", discard warm-up iterations. For "how long does a command-line
tool take when a user types it", the cold start *is* the answer. State which one you measured.

```python run
import time
import numpy as np

a = np.empty(20_000_000)           # 160 MB, allocated but not yet touched
times = []
for i in range(5):
    t0 = time.perf_counter()
    a[:] = i                        # write every element
    times.append(time.perf_counter() - t0)
for i, t in enumerate(times):
    print(f"pass {i}: {1e3 * t:7.2f} ms")
print("first pass / median of the rest:", round(times[0] / np.median(times[1:]), 2))
```

On most operating systems the first pass is clearly slower, because it pays for the page faults
that map fresh memory; later passes reuse the pages. A benchmark that allocates its buffers inside
the timed region measures the operating system's memory manager as much as your code.

## Timings are not normally distributed

Run the same operation a thousand times and plot the timings. You will rarely see a bell curve.
Typical timing distributions have a hard floor (nothing runs faster than the hardware allows), a
long right tail (interrupts, other processes, cache misses, garbage-collection pauses), and often
several modes (a request that hits a cache and one that misses). The mean is dragged around by the
tail; "mean ± standard deviation" can even produce a negative lower bound, which is absurd for a
time.

For such data, report the **median** (the 50th percentile) as the typical case, and **tail
percentiles** (the 99th, **p99**, or 99.9th) when tail latency matters, as it does for any service
whose users each make many requests. The mean is still the right summary when what you care about
is total time (total cost is $n$ times the mean), so the choice follows from the question.

A confidence interval for the median does not need any distributional assumption. Let $m$ be the
true median. Each observation independently falls below $m$ with probability $1/2$, so the number
$K$ of observations below $m$ is $\operatorname{Bin}(n, 1/2)$. Sort the sample:
$x_{(1)} \le x_{(2)} \le \dots \le x_{(n)}$. The true median lies between the $l$-th and $u$-th order
statistics exactly when at least $l$ and fewer than $u$ observations fall below it:

$$
P\big(x_{(l)} \le m < x_{(u)}\big) = P(l \le K \le u - 1)
= \sum_{k=l}^{u-1}\binom{n}{k}2^{-n}.
$$

Choose $l$ and $u$ so that this is at least $1 - \alpha$. The same argument works for any quantile
$q$ with $K \sim \operatorname{Bin}(n, q)$, which gives a confidence interval for p99 too. This is the
interval Hoefler and Belli recommend for timing data: it is exact (conservative) for any
continuous distribution.

```python run
import numpy as np
from scipy import stats

def quantile_ci(x, q=0.5, conf=0.95):
    """Distribution-free confidence interval for the q-quantile, from order statistics."""
    x = np.sort(np.asarray(x))
    n = len(x)
    a = 1 - conf
    l = int(stats.binom.ppf(a / 2, n, q))          # 1-based rank of the lower bound
    u = int(stats.binom.ppf(1 - a / 2, n, q)) + 1  # 1-based rank of the upper bound
    l, u = max(l, 1), min(u, n)
    return x[l - 1], x[u - 1]

rng = np.random.default_rng(42)
n = 300
fast = rng.lognormal(np.log(2.0), 0.15, n)                  # ms, the usual case
slow = rng.random(n) < 0.04                                  # 4% hit a 20 ms pause
t = np.where(slow, fast + rng.normal(20, 3, n), fast)

print(f"mean {t.mean():.2f} ms,  sd {t.std(ddof=1):.2f} ms  -> mean - 2 sd = {t.mean() - 2*t.std(ddof=1):.2f} ms (!)")
print(f"median {np.median(t):.2f} ms, 95% CI [{quantile_ci(t)[0]:.2f}, {quantile_ci(t)[1]:.2f}]")
print(f"p99    {np.quantile(t, 0.99):.2f} ms, 95% CI [{quantile_ci(t, 0.99)[0]:.2f}, {quantile_ci(t, 0.99)[1]:.2f}]")

# Does the median interval really cover 95% of the time? Simulate with a known median.
true_median = 2.0                    # the median of lognormal(log 2, 0.15) is exactly 2
hits = 0
for _ in range(2000):
    s = rng.lognormal(np.log(2.0), 0.15, 50)
    lo, hi = quantile_ci(s)
    hits += lo <= true_median <= hi
print("coverage of the median interval with n = 50:", hits / 2000)
```

The mean is pulled up by the 4% of slow runs, and mean minus two standard deviations is negative.
The median is stable and its interval is narrow. The p99 interval is wide, because only about
$0.01 n = 3$ observations lie beyond it: **tail percentiles need many more samples than medians.**
To estimate p99.9 with any precision you need tens of thousands of observations.

:::example How much faster, at the median?
**Problem.** You measured 200 request latencies for the old and the new version of a service
(interleaved, lesson 1). Report the change in median latency with a confidence interval.

**Plan.** The difference of two medians has no simple order-statistic interval, so use the
**bootstrap** (math-222 lesson 6): resample each group independently, recompute the ratio of
medians, repeat. A ratio is the natural scale for a speedup.

**Solution.**

1. Compute the observed ratio of medians, new over old.
2. Resample each group with replacement 10,000 times (vectorised), recompute the ratio each time.
3. Take the 2.5th and 97.5th percentiles of the bootstrap ratios.

```python run
import numpy as np

rng = np.random.default_rng(4)
old = rng.lognormal(np.log(10.0), 0.3, 200)
new = rng.lognormal(np.log(9.0), 0.3, 200)          # truly 10% faster at the median

ratio = np.median(new) / np.median(old)
B = 10_000
bo = np.median(rng.choice(old, (B, old.size)), axis=1)
bn = np.median(rng.choice(new, (B, new.size)), axis=1)
lo, hi = np.percentile(bn / bo, [2.5, 97.5])
print(f"median ratio new/old = {ratio:.3f}, 95% bootstrap CI [{lo:.3f}, {hi:.3f}]")
print(f"i.e. the new version's median latency is {100*(1-ratio):.1f}% lower "
      f"(CI {100*(1-hi):.1f}% to {100*(1-lo):.1f}%)")
```

**Check.** The true ratio is $0.9$; the interval should contain it in about 95% of such experiments,
and here it does ($0.898$, interval about $[0.84, 0.95]$). Report it as "median latency fell by
about 10% (95% CI roughly 5% to 16%)",
which says both the size of the improvement and how sure you are. Lesson 3 explains better
bootstrap intervals than this percentile one.
:::

## Summarising across benchmarks: which mean?

A benchmark **suite** has many programs. You have, for each program $i$, a time $T_i^X$ on system
$X$ and $T_i^Y$ on system $Y$, and you want one number. There are three classic mistakes and one
safe default.

Suppose $X$ is twice as fast as $Y$ on program 1 and twice as slow on program 2. Normalise to $Y$:
the ratios $T^Y/T^X$ (speedups of $X$) are $2$ and $0.5$, with arithmetic mean $1.25$, so "$X$ is 25%
faster". Normalise to $X$ instead: the speedups of $Y$ are $0.5$ and $2$, mean $1.25$, so "$Y$ is 25%
faster". Both cannot be true. **The arithmetic mean of ratios depends on which system you chose as
the reference.** The **geometric mean**

$$
G = \Big(\prod_{i=1}^{k} r_i\Big)^{1/k} = \exp\Big(\frac1k\sum_{i=1}^{k}\log r_i\Big)
$$

has the property that $G(1/r) = 1/G(r)$, so it gives consistent answers whatever the reference.
Philip Fleming and John Wallace made this argument in *How Not to Lie with Statistics: The Correct
Way to Summarize Benchmark Results* (1986), and suites such as SPEC report geometric means of
ratios for this reason. A useful way to read it: the geometric mean is the arithmetic mean on the
log scale, so averaging speedups is averaging log-speedups, which treats "twice as fast" and
"twice as slow" as equal and opposite.

The geometric mean has a weakness that James Smith pointed out in *Characterizing Computer
Performance with a Single Number* (1988): it does not correspond to any real workload. If your
users actually run a fixed mix of programs, the honest summary is the **total time** of that mix
(an arithmetic mean of *times*, weighted by how often each program runs). And when you average
**rates** (operations per second) over a fixed amount of work per benchmark, the right mean is the
**harmonic mean**, because time is work divided by rate.

| You have | You want | Use |
|---|---|---|
| times for a fixed workload | total cost | sum (or weighted arithmetic mean) of times |
| rates for equal work per benchmark | overall rate | harmonic mean of rates |
| normalised ratios across unrelated benchmarks | typical relative speed | geometric mean of ratios |
| any of these | an honest picture | the per-benchmark values too, not only the summary |

```python run
import numpy as np
from scipy import stats

tX = np.array([1.0, 4.0, 1.0, 6.0, 10.0])     # seconds on system X for 5 programs
tY = np.array([2.0, 2.0, 3.0, 2.0, 11.0])     # seconds on system Y

sx = tY / tX                                   # speedup of X relative to Y
sy = tX / tY                                   # speedup of Y relative to X
print("arithmetic mean of X's speedups:", sx.mean().round(3), " of Y's speedups:", sy.mean().round(3))
print("geometric mean of X's speedups: ", stats.gmean(sx).round(3), " of Y's speedups:", stats.gmean(sy).round(3))
print("product of the two geometric means:", (stats.gmean(sx) * stats.gmean(sy)).round(6))
print("total time X:", tX.sum(), " total time Y:", tY.sum())
rates_X = 1.0 / tX                             # one unit of work per program
print("harmonic mean rate of X:", stats.hmean(rates_X).round(4), "= programs / total time =", (5 / tX.sum()).round(4))
```

The arithmetic means claim that $X$ is 39% faster than $Y$ *and* that $Y$ is 35% faster than $X$. The
geometric means are exact reciprocals and say the two are within 2% of each other. Total time
favours $Y$ (20 s against 22 s), because $X$'s wins are on short programs and its losses cost more
seconds: a reminder that "typical relative speed" and "total time saved" answer different questions.

## Speedup, scaling and the honest baseline

**Speedup** on $p$ processors is $S(p) = T_{\text{base}} / T(p)$ and **parallel efficiency** is
$E(p) = S(p)/p$. Everything depends on $T_{\text{base}}$. The honest choice is the time of the **best
available sequential program** on one core. The flattering choice is your own parallel program run
on one core, which carries all the overhead of parallelism (locks, communication, extra
bookkeeping) and is often several times slower. Speedup against it is called **relative speedup**;
it is a legitimate measure of scalability, but it must be labelled as such, together with the
absolute time of the base case.

**Amdahl's law** (Gene Amdahl, 1967) bounds speedup for a fixed problem size (**strong scaling**).
If a fraction $f$ of the single-core time can be parallelised perfectly and $1 - f$ cannot,

$$
T(p) = T(1)\Big[(1 - f) + \frac{f}{p}\Big]
\quad\Longrightarrow\quad
S(p) = \frac{1}{(1 - f) + f/p} \;\xrightarrow{\;p\to\infty\;}\; \frac{1}{1 - f}.
$$

With $f = 0.95$, no number of processors gives more than a 20-fold speedup. **Gustafson's law**
(John Gustafson, 1988) answers a different question, **weak scaling**: grow the problem with the
machine so that each processor keeps the same amount of work. If the parallel part takes a fraction
$f$ of the run time on $p$ processors, the same job would take $(1 - f) + f p$ times as long on one,
so the scaled speedup is $S(p) = (1 - f) + f p$, which grows without bound. Neither law is wrong;
they measure different things, and a paper must say which one it reports.

Because $T(p) = a + b/p$ is linear in $1/p$, you can estimate $f$ from measurements by least squares
and then see whether the measured times follow Amdahl's curve or fall off it (communication costs
that *grow* with $p$ make the curve turn upwards).

:::example A 60-fold speedup, or a 20-fold one?
**Problem.** A paper reports "60× speedup on 64 cores". Its artifact shows the parallel code takes
300 s on 1 core and 5 s on 64 cores, and that a well-optimised sequential program solves the same
problem in 100 s. What is the honest speedup, and what serial fraction explains the scaling?

**Plan.** Compute absolute speedup against the best sequential code, then fit Amdahl's law to the
parallel code's scaling curve.

**Solution.**

1. Relative speedup: $300/5 = 60$. Absolute speedup: $100/5 = 20$, efficiency $20/64 \approx 0.31$.
2. The parallel code on one core is 3 times slower than the sequential code: that overhead is
   hidden by the relative number.
3. Fit $T(p) = a + b/p$ to the measured times to estimate $f = b/(a + b)$.

```python run
import numpy as np

p = np.array([1, 2, 4, 8, 16, 32, 64])
T = np.array([300.0, 151.8, 77.6, 40.2, 21.6, 12.4, 7.6])   # seconds, the paper's parallel code
T[-1] = 5.0                                                  # the headline measurement
X = np.column_stack([np.ones_like(p, dtype=float), 1.0 / p])
(a, b), *_ = np.linalg.lstsq(X[:-1], T[:-1], rcond=None)     # fit on p <= 32
f = b / (a + b)
print(f"fitted serial part a = {a:.2f} s, parallel part b = {b:.1f} s, f = {f:.4f}")
print(f"Amdahl predicts T(64) = {a + b/64:.2f} s, max speedup 1/(1-f) = {1/(1-f):.0f}")
print("relative speedup at 64:", 300 / 5, "  absolute speedup:", 100 / 5)
```

**Check.** Fitting the first six points gives $f \approx 0.99$, a serial part of about 3 s, and predicts
$T(64) \approx 7.8$ s. The headline 5 s is *faster* than the paper's own scaling curve predicts. That
is a red flag worth a question, not an accusation: it could be a genuine superlinear effect (on 64
cores the data may fit in the combined caches), or the 64-core run may have used a different
configuration from the others. Either way, the useful claim for a reader is "20 times faster than
the best sequential code on 64 cores", with both base times and all the scaling points reported. A
reviewer (res-400 lesson 6) would ask for exactly that.
:::

## Fair comparisons

A comparison is only as fair as its weakest side. Most unfair benchmarks are not dishonest; they
reflect the natural asymmetry that the author spent months on their own system and an afternoon on
the competitor's. Checklist:

* **Same environment.** Same hardware, operating system, compiler and flags, library versions,
  power settings (frequency scaling and turbo modes change results by tens of percent), and the same
  state (warm or cold caches) for both. Report all of it.
* **Equal tuning effort.** If your system's parameters were tuned, tune the baseline's with the same
  budget, or use the settings its authors recommend for this workload. In machine learning, a new
  model tuned over 100 configurations against a baseline run with defaults proves nothing about the
  model (lesson 4 quantifies this).
* **Representative inputs.** Choose the benchmark inputs before you see results, include the cases
  where you expect to lose, and report all of them. Picking the inputs where you win is the
  benchmarking version of the garden of forking paths.
* **Measure what users experience.** End-to-end time including data loading, not just the kernel you
  optimised, unless the claim is explicitly about the kernel.
* **Compare like with like.** Same accuracy target for numerical solvers, same quality for lossy
  compression, same correctness guarantees for databases. A faster answer that is less accurate is a
  different trade-off, and must be plotted as one (a Pareto front, not a single number).

One trap deserves its own name. In load testing, a **closed-loop** generator sends a request, waits
for the response, then sends the next. If the server stalls for a second, the generator also stops,
and records *one* slow request, although in reality users keep arriving during the stall and *all*
of them wait. Gil Tene called this **coordinated omission**: the load generator coordinates with
the system under test and omits exactly the measurements that matter. An **open-loop** generator
sends requests on a fixed schedule regardless of responses and measures latency from the intended
send time.

```python run
import numpy as np

rng = np.random.default_rng(0)
n, interval = 10_000, 10.0                    # one request every 10 ms is intended
service = rng.exponential(1.0, n)             # usually about 1 ms of work...
service[5000] = 2000.0                        # ...but one 2-second stall

# Closed loop: each request is sent when the previous one finishes, so we record
# the service times only (the generator simply waits during the stall).
closed = service

# Open loop: request i arrives at i * interval and queues behind earlier ones.
arrive = np.arange(n) * interval
finish = np.empty(n)
prev = 0.0
for i in range(n):
    prev = max(arrive[i], prev) + service[i]
    finish[i] = prev
open_ = finish - arrive

for name, lat in [("closed loop", closed), ("open loop", open_)]:
    print(f"{name:11s}: p50 {np.percentile(lat, 50):7.2f} ms   p99 {np.percentile(lat, 99):7.2f} ms   "
          f"p99.9 {np.percentile(lat, 99.9):8.2f} ms   max {lat.max():7.1f} ms")
```

The closed-loop test sees one slow request in ten thousand and reports a p99 of a few milliseconds.
The open-loop test sees the 200 requests that queued behind the stall, and its p99 is over a second.
Same server, same stall; only the measurement method differs.

## How many repetitions?

Repeat until the quantity you report is known precisely enough, and say what "enough" was. A
simple, defensible rule from Hoefler and Belli: keep measuring until the 95% confidence interval of
the median is within, say, ±2% of the median, with a minimum number of runs and a maximum budget.
This **stopping rule** depends only on the *precision* of one measurement, not on whether a
comparison looks favourable, so it does not create the peeking problem of math-222 lesson 7.
(Stopping when "B beats A" would.)

```python run
import numpy as np
from scipy import stats

def quantile_ci(x, q=0.5, conf=0.95):
    x = np.sort(np.asarray(x)); n = len(x); a = 1 - conf
    l = max(int(stats.binom.ppf(a / 2, n, q)), 1)
    u = min(int(stats.binom.ppf(1 - a / 2, n, q)) + 1, n)
    return x[l - 1], x[u - 1]

rng = np.random.default_rng(3)
def one_run():                      # a noisy benchmark: 50 ms median, skewed
    return 50 * rng.lognormal(0, 0.08) + (rng.random() < 0.05) * rng.exponential(30)

samples = [one_run() for _ in range(10)]
while True:
    m = np.median(samples)
    lo, hi = quantile_ci(samples)
    if (hi - lo) / 2 <= 0.02 * m or len(samples) >= 2000:
        break
    samples.append(one_run())
print(f"stopped after {len(samples)} runs: median {m:.2f} ms, 95% CI [{lo:.2f}, {hi:.2f}] "
      f"(half-width {100*(hi-lo)/2/m:.2f}% of the median)")
```

Do not forget the other level of replication from lesson 1. Many timings of one compiled binary on
one machine replicate the *measurement*; they say nothing about variation between builds (code
layout changes from one link to the next can shift performance by several percent), between
machines of the same model, or between reboots. If your claim is about the software and not about
one binary on one machine, replicate at those levels too.

:::warning Common mistakes
1. **Timing below the clock's resolution**, or including timer overhead. Time batches.
2. **Ignoring warm-up**, or including it silently. Decide whether the question is steady state or
   cold start, and say so.
3. **Mean ± sd for skewed timings.** Use median and percentiles with non-parametric intervals.
4. **Arithmetic mean of normalised ratios.** It depends on the reference; use the geometric mean, or
   total time for a real workload.
5. **Speedup against a slow base.** Report absolute times and speedup against the best sequential
   code; label relative speedup as such.
6. **An untuned or misconfigured baseline**, different flags, or different hardware states for the
   two systems.
7. **Closed-loop load tests for tail latency.** They suffer coordinated omission; use open-loop
   arrivals and measure from the intended send time.
8. **Reporting p99 from 100 samples.** One or two observations decide it; get more data or report a
   lower percentile.
:::

:::quiz Quick check
- q: "System X is 3 times faster than Y on one benchmark and 3 times slower on another. What is the geometric mean speedup of X over Y?"
  options: ["0.33", "1", "1.67", "3"]
  answer: B
  solution: |
    1. X's speedups relative to Y are 3 and 1/3.
    2. Geometric mean $= \sqrt{3 \times 1/3} = 1$.
    3. The arithmetic mean would be $(3 + 1/3)/2 \approx 1.67$ (option C), and the same calculation from Y's side would also give 1.67, which is why the arithmetic mean of ratios is inconsistent.
- q: "A program's parallelisable fraction is $f = 0.9$. What is the largest strong-scaling speedup Amdahl's law allows with unlimited processors?"
  options: ["9", "10", "90", "Unlimited"]
  answer: B
  solution: |
    1. $S(p) = 1/((1-f) + f/p) \to 1/(1-f)$ as $p \to \infty$.
    2. $1/(1 - 0.9) = 10$.
    3. "Unlimited" describes Gustafson's weak scaling, where the problem grows with the machine; it does not apply to a fixed problem size.
- q: "Which choices make a load test underestimate tail latency? Select all that apply."
  type: multi
  options: ["A closed-loop generator that waits for each response before sending the next", "Measuring latency from the time a request was actually sent, after a delayed send", "An open-loop generator with arrivals on a fixed schedule", "Reporting p99 from 100 requests"]
  answer: [A, B, D]
  solution: |
    1. A: closed loop stops sending during a stall, so it omits the requests that would have queued: coordinated omission.
    2. B: measuring from the delayed send time hides the time the request should already have been waiting, the same omission in another form.
    3. C is the cure, not the problem: requests keep arriving during stalls and their full latency is counted.
    4. D: with 100 samples, p99 is essentially the largest or second-largest value; it is too noisy and with a skewed tail it usually misses the rare events entirely.
- q: "Why is it acceptable to keep adding runs until the median's confidence interval is narrow, but not until A is significantly faster than B?"
  options: ["Medians are robust to stopping rules", "The first rule depends only on precision, not on the comparison's outcome; the second chooses when to stop based on the answer", "Confidence intervals are not affected by sample size", "Both are unacceptable"]
  answer: B
  solution: |
    1. Stopping on precision does not depend on which way the result points, so it does not bias the comparison.
    2. Stopping when the comparison becomes significant is peeking: noise gets many chances to cross the threshold, inflating false positives (math-222 lesson 7).
    3. A is not the reason, C is false (intervals shrink with $n$), and D is too strict.
:::

## Exercises

:::exercise [easy] The geometric mean speedup
Write `geomean_speedup(t_base, t_new)` that takes two equal-length lists of times and returns the
geometric mean of the speedups `t_base[i] / t_new[i]`. Compute it through logarithms.

```python starter
import numpy as np

def geomean_speedup(t_base, t_new):
    pass
```

```python tests
import math
assert math.isclose(geomean_speedup([2, 1], [1, 2]), 1.0)
assert math.isclose(geomean_speedup([4, 9], [1, 1]), 6.0)
a, b = [1.0, 4.0, 2.0, 10.0, 0.5], [2.0, 2.0, 2.0, 12.0, 1.0]
assert math.isclose(geomean_speedup(a, b) * geomean_speedup(b, a), 1.0), "swapping the reference must invert the result"
assert math.isclose(geomean_speedup([3.0] * 5, [1.5] * 5), 2.0)
```

:::solution
```python
import numpy as np

def geomean_speedup(t_base, t_new):
    r = np.asarray(t_base, dtype=float) / np.asarray(t_new, dtype=float)
    return float(np.exp(np.mean(np.log(r))))
```
Working on the log scale avoids overflow when multiplying many ratios, and it shows what the
geometric mean is: the ordinary mean of log-speedups, mapped back. Swapping the reference negates
every log-speedup, so the result is inverted exactly.
:::
:::

:::exercise [easy] Amdahl's law
Write `amdahl(f, p)` returning the strong-scaling speedup on `p` processors when a fraction `f` of
the single-core time is perfectly parallel, and `gustafson(f, p)` returning the weak-scaling
speedup $(1 - f) + f p$.

```python starter
def amdahl(f, p):
    pass

def gustafson(f, p):
    pass
```

```python tests
import math
assert math.isclose(amdahl(1.0, 8), 8)
assert math.isclose(amdahl(0.0, 8), 1)
assert math.isclose(amdahl(0.95, 1_000_000), 20, rel_tol=1e-3)
assert math.isclose(amdahl(0.5, 2), 4 / 3)
assert math.isclose(gustafson(0.95, 100), 95.05)
assert math.isclose(gustafson(0.0, 100), 1)
```

:::solution
```python
def amdahl(f, p):
    return 1.0 / ((1.0 - f) + f / p)

def gustafson(f, p):
    return (1.0 - f) + f * p
```
Amdahl: the serial part $1 - f$ never shrinks, so it eventually dominates. Gustafson: when the
problem grows with $p$, the parallel work grows too and the serial part becomes an ever smaller
share. Same $f$, very different numbers; the difference is the question asked.
:::
:::

:::exercise [medium] Fitting Amdahl's law
Write `fit_amdahl(p, t)` that fits $T(p) = a + b/p$ by least squares to measured times `t` at
processor counts `p` and returns `(f, t1)`, where $f = b/(a + b)$ is the estimated parallel fraction
and $t_1 = a + b$ is the fitted single-processor time.

```python starter
import numpy as np

def fit_amdahl(p, t):
    pass
```

```python tests
import numpy as np, math
p = np.array([1, 2, 4, 8, 16])
t = 100 * (0.1 + 0.9 / p)
f, t1 = fit_amdahl(p, t)
assert math.isclose(f, 0.9, rel_tol=1e-9) and math.isclose(t1, 100, rel_tol=1e-9), (f, t1)
rng = np.random.default_rng(1)
p = np.array([1, 2, 4, 8, 16, 32, 64])
t = 50 * (0.02 + 0.98 / p) * (1 + rng.normal(0, 0.005, p.size))
f, t1 = fit_amdahl(p, t)
assert abs(f - 0.98) < 0.005 and abs(t1 - 50) < 1, (f, t1)
```

:::hint
The model is linear in the unknowns $a$ and $b$ if you use $1/p$ as the regressor. Build a
matrix with a column of ones and a column `1/p`, and call `np.linalg.lstsq`.
:::

:::solution
```python
import numpy as np

def fit_amdahl(p, t):
    p = np.asarray(p, dtype=float)
    X = np.column_stack([np.ones_like(p), 1.0 / p])
    (a, b), *_ = np.linalg.lstsq(X, np.asarray(t, dtype=float), rcond=None)
    return float(b / (a + b)), float(a + b)
```
Amdahl's model says $T(p) = T_1(1 - f) + T_1 f/p$, so the intercept is $a = T_1(1 - f)$ and the slope on
$1/p$ is $b = T_1 f$. Then $T_1 = a + b$ and $f = b/T_1$. Plotting the residuals against $p$ is the
useful next step: residuals that grow with $p$ reveal costs, such as communication, that Amdahl's
model leaves out.
:::
:::

:::exercise [medium] An open-loop latency model
Write `open_loop_latencies(service, interval)` for a single first-in-first-out server. Request `i`
arrives at time `i * interval`, waits until the server is free, and is served for `service[i]`. Return
a numpy array of latencies (finish time minus arrival time).

```python starter
import numpy as np

def open_loop_latencies(service, interval):
    pass
```

```python tests
import numpy as np
assert np.allclose(open_loop_latencies([1, 1, 1], 10), [1, 1, 1]), "no queueing when the server keeps up"
assert np.allclose(open_loop_latencies([25, 1, 1, 1], 10), [25, 16, 7, 1])
assert np.allclose(open_loop_latencies([5, 5, 5], 2), [5, 8, 11]), "an overloaded server: latency grows"
s = np.ones(1000); s[100] = 500
lat = open_loop_latencies(s, 10)
assert (lat > 100).sum() >= 40, "a long stall delays many later requests"
```

:::hint
Keep the time at which the server becomes free. Request `i` starts at
`max(arrival_i, server_free)` and the server is then free again at `start + service[i]`.
:::

:::solution
```python
import numpy as np

def open_loop_latencies(service, interval):
    free = 0.0
    out = np.empty(len(service))
    for i, s in enumerate(service):
        arrive = i * interval
        start = max(arrive, free)
        free = start + s
        out[i] = free - arrive
    return out
```
This is the Lindley recursion for a single queue. With a 500 ms stall and a request every 10 ms,
about 49 later requests find the server busy and inherit part of the stall. A closed-loop
generator records only the one slow request, which is exactly coordinated omission.
:::
:::

:::exercise [hard] Confidence intervals for any quantile
Write `quantile_ci(x, q=0.5, conf=0.95)` that returns a distribution-free confidence interval
`(lo, hi)` for the `q`-quantile, using order statistics: with $K \sim \operatorname{Bin}(n, q)$, take
the lower rank $l$ as the `alpha/2` quantile of $K$ and the upper rank $u$ as one more than its
`1 - alpha/2` quantile (ranks are 1-based), clipped to $[1, n]$.

```python starter
import numpy as np
from scipy import stats

def quantile_ci(x, q=0.5, conf=0.95):
    pass
```

```python tests
import numpy as np
x = np.arange(1, 21)                       # n = 20, so ranks are the values themselves
assert quantile_ci(x) == (6, 15), quantile_ci(x)
rng = np.random.default_rng(0)
y = rng.exponential(1, 500)
lo, hi = quantile_ci(y, 0.9)
assert lo <= np.quantile(y, 0.9) <= hi
true_q90 = -np.log(0.1)
hits = sum(lo <= true_q90 <= hi for lo, hi in (quantile_ci(rng.exponential(1, 200), 0.9) for _ in range(1000)))
assert 930 <= hits <= 990, f"coverage should be at least about 95%, got {hits/1000}"
z = rng.random(100)
assert quantile_ci(z, 0.5, 0.99)[0] <= quantile_ci(z, 0.5, 0.5)[0], "higher confidence, wider interval"
assert quantile_ci(z, 0.5, 0.99)[1] >= quantile_ci(z, 0.5, 0.5)[1]
```

:::hint
`stats.binom.ppf(a / 2, n, q)` is the smallest $k$ with $P(K \le k) \ge a/2$. Convert the 1-based
ranks to 0-based indices into the sorted array.
:::

:::solution
```python
import numpy as np
from scipy import stats

def quantile_ci(x, q=0.5, conf=0.95):
    x = np.sort(np.asarray(x))
    n = len(x)
    a = 1 - conf
    l = int(stats.binom.ppf(a / 2, n, q))
    u = int(stats.binom.ppf(1 - a / 2, n, q)) + 1
    l, u = max(l, 1), min(u, n)
    return x[l - 1], x[u - 1]
```
The interval $[x_{(l)}, x_{(u)}]$ covers the true quantile exactly when $l \le K \le u - 1$. The choice of
$l$ makes $P(K \le l - 1) < a/2$ and the choice of $u$ makes $P(K \le u - 1) \ge 1 - a/2$, so the
coverage is at least $1 - a$. Because $K$ is discrete the coverage is usually a bit higher than
asked: for $n = 20$ the median interval $[x_{(6)}, x_{(15)}]$ has coverage 95.9%. No assumption about the
shape of the distribution was needed.
:::
:::

:::exercise [hard] Measure until precise
Write `measure(run, rel=0.02, conf=0.95, min_runs=10, max_runs=5000)` that calls the zero-argument
function `run()` repeatedly, collecting timings, until the half-width of the confidence interval of
the median (from `quantile_ci`, defined for you in the starter) is at most `rel` times the median,
or `max_runs` is reached. Never stop before `min_runs`. Return `(median, lo, hi, n)`.

```python starter
import numpy as np
from scipy import stats

def quantile_ci(x, q=0.5, conf=0.95):
    x = np.sort(np.asarray(x)); n = len(x); a = 1 - conf
    l = max(int(stats.binom.ppf(a / 2, n, q)), 1)
    u = min(int(stats.binom.ppf(1 - a / 2, n, q)) + 1, n)
    return x[l - 1], x[u - 1]

def measure(run, rel=0.02, conf=0.95, min_runs=10, max_runs=5000):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
m, lo, hi, n = measure(lambda: 100 * rng.lognormal(0, 0.1))
assert (hi - lo) / 2 <= 0.02 * m and lo <= m <= hi, (m, lo, hi)
assert 10 <= n < 5000
m2, lo2, hi2, n2 = measure(lambda: 100 * rng.lognormal(0, 0.1), rel=0.005)
assert n2 > n, "a tighter target needs more runs"
m3, lo3, hi3, n3 = measure(lambda: 100.0)
assert n3 == 10 and m3 == lo3 == hi3 == 100.0, "a constant timing stops at the minimum"
m4, lo4, hi4, n4 = measure(lambda: rng.exponential(1), rel=1e-6, max_runs=300)
assert n4 == 300, "the budget caps the number of runs"
```

:::hint
Collect `min_runs` timings first. Then loop: compute the median and its interval, stop if the
precision target is met or the budget is used up, otherwise take one more timing.
:::

:::solution
```python
import numpy as np
from scipy import stats

def quantile_ci(x, q=0.5, conf=0.95):
    x = np.sort(np.asarray(x)); n = len(x); a = 1 - conf
    l = max(int(stats.binom.ppf(a / 2, n, q)), 1)
    u = min(int(stats.binom.ppf(1 - a / 2, n, q)) + 1, n)
    return x[l - 1], x[u - 1]

def measure(run, rel=0.02, conf=0.95, min_runs=10, max_runs=5000):
    xs = [run() for _ in range(min_runs)]
    while True:
        m = float(np.median(xs))
        lo, hi = quantile_ci(xs, 0.5, conf)
        if (hi - lo) / 2 <= rel * m or len(xs) >= max_runs:
            return m, lo, hi, len(xs)
        xs.append(run())
```
The target is relative precision of the reported statistic, which is what a reader needs to judge
whether a 3% difference could be noise. Because the rule never looks at a comparison, it is safe to
use for both systems independently. The `max_runs` budget matters for heavy-tailed timings, whose
median interval may shrink slowly, and should be reported along with the target. Recomputing the
interval after every run costs $O(n \log n)$ each time; for long runs, check every 10 or 100 runs
instead.
:::
:::

:::summary
- Decide what the number means: **latency** or **throughput**, **wall-clock** or **CPU time**, **warm** (steady state) or **cold** start. Check the timer's **resolution** and time batches well above it.
- Timing data are skewed and multimodal: report the **median** and **tail percentiles** with distribution-free **order-statistic confidence intervals**; tails need far more samples.
- Across benchmarks, the arithmetic mean of ratios depends on the reference. Use the **geometric mean** of ratios, **total time** for a real workload, or the **harmonic mean** of rates, and always show per-benchmark results.
- Report **absolute** times and speedup against the **best sequential code**; label relative speedup. **Amdahl** ($S \to 1/(1 - f)$) bounds strong scaling; **Gustafson** ($S = 1 - f + fp$) describes weak scaling.
- Fair comparisons need the same environment, equal tuning effort, representative inputs chosen in advance, and like-for-like quality. Open-loop load tests avoid **coordinated omission**.
- Repeat until the reported statistic is precise enough, with a stopping rule based on precision, not on the outcome; replicate at the level of the claim (builds, machines), not just the measurement.
:::
