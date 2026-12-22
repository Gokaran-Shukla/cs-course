---
title: "How to read a systems paper"
minutes: 110
objectives:
  - "Read a systems paper in three passes and extract its problem, insight, mechanism and evidence"
  - "Judge an evaluation: baselines, workloads, summary statistics, tail latency and measurement pitfalls"
  - "Write a structured critique in the style of a programme-committee review"
  - "Plan a reproduction in miniature that keeps the mechanism behind a paper's key result"
---

A paper at a top systems conference says: *"Our scheduler cuts 99th-percentile latency by 5x
over Linux, with no loss of throughput."* There is a graph with two lines, one far below the
other. Should you believe it? Should your team spend six months adopting the idea? The authors
are clever, the reviewers were careful, and the graph is real; and yet many published speed-ups
shrink or vanish when someone else tries them on a different machine, workload or load level.
Reading a systems paper well means finding the one idea that makes the system work, the
assumptions that idea rests on, and the exact experiment that would break it. This lesson gives
you a method for doing that, and shows you how to check a claim yourself by rebuilding its key
result in miniature, in a few dozen lines of Python. The rest of this seminar applies the method
to the papers that shaped operating systems, storage, virtualisation, I/O and machine-learning
systems.

## What a systems paper is

A **systems paper** argues that a way of building a computer system is better than the
alternatives, and it argues mostly by *building* the system and *measuring* it. The main venues
are the **Symposium on Operating Systems Principles** (**SOSP**, held in odd years) and the
**Symposium on Operating Systems Design and Implementation** (**OSDI**), together with EuroSys,
USENIX ATC, NSDI (networked systems), FAST (storage) and ASPLOS (architecture and systems). Most
papers there run to 12 to 14 pages, and almost every one has the same skeleton:

| Part | What it must establish | The question you ask |
|---|---|---|
| Problem and motivation | something matters and current systems handle it badly | Is the problem real, and how big is it? |
| Insight | the one idea that makes a better design possible | What do the authors know that others missed? |
| Design | the mechanisms that turn the insight into a system | Which mechanism does the work, and which are plumbing? |
| Implementation | it was actually built, on real hardware and software | What was left out or simplified? |
| Evaluation | measurements supporting each claim | Does each graph test a claim, against a fair baseline? |
| Related work | how it differs from prior systems | Is the closest prior work here, and treated fairly? |

Not every paper is a new system. **Measurement studies** characterise real workloads or failures;
**experience papers** report what happened when a system met real users; **position** and
**hints** papers distil lessons. Two classics of the last kind are worth reading before any
other: Butler Lampson's *Hints for Computer System Design* (SOSP 1983), a catalogue of design
rules such as "handle normal and worst cases separately" and "use hints to speed up normal
execution", and Roy Levin and David Redell's *An Evaluation of the Ninth SOSP Submissions; or, How
(and How Not) to Write a Good Systems Paper* (ACM SIGOPS Operating Systems Review, 1983), written
by the programme committee chairs after reading the submissions. Its questions are still the ones
reviewers ask: *Are the ideas original? Is the problem real? Is it clear what was done? Does it
work, and how do you know? What are the lessons, and do they generalise?*

The **contribution** of a paper is what the field knows after reading it that it did not know
before. It is usually not "a system called X" but a claim such as "a file system that writes
only sequentially can use most of the disk's bandwidth for small writes". Your first job as a
reader is to find that claim in one sentence.

## Reading in three passes

S. Keshav's short note *How to Read a Paper* (ACM SIGCOMM Computer Communication Review, 2007)
describes a method that most researchers end up using in some form: read the paper three times,
each time more deeply, and stop as soon as you have what you need.

1. **First pass (5 to 10 minutes).** Read the title, abstract and introduction, the section and
   subsection headings, the conclusion, and glance at the figures. Skim the references to see
   which ones you know. At the end you should be able to state the five Cs: the **category**
   (new system? measurement?), the **context** (which earlier work it builds on), whether the
   assumptions look **correct**, the main **contributions**, and how **clear** the writing is.
2. **Second pass (about an hour).** Read the whole paper but skip proofs and implementation
   detail. Study every figure: what are the axes and units, what is the baseline, are there
   error bars, does the text claim more than the graph shows? Mark references you will need.
   At the end you can summarise the paper's argument, with its evidence, to someone else.
3. **Third pass (several hours).** **Virtually re-implement** the paper: assume what the authors
   assume, and rebuild the design in your head or in code. You will find the hidden assumptions,
   the missing experiments and the decisions that are not justified. For this seminar the third
   pass is literal: you write a small simulation of the key mechanism.

During the second pass, fill in a **claim card**, a fixed set of short answers that makes papers
comparable and makes gaps obvious:

```text
Claim      : one sentence a reader should believe after the paper
Insight    : what makes the claim possible (often a change in technology or workload)
Mechanism  : the part of the design that does the work
Assumptions: workload, hardware, failure model, scale
Evidence   : which figure or table supports the claim, against which baseline
Weakest link: the assumption or experiment that, if it failed, would sink the claim
Miniature  : the smallest simulation that would show the same effect
```

The last two lines are the ones that turn reading into research. The **weakest link** is what
you would attack as a reviewer; the **miniature** is how you would check it.

:::example A claim card for the end-to-end argument
**Problem.** J. H. Saltzer, D. P. Reed and D. D. Clark's *End-to-End Arguments in System Design*
(ACM Transactions on Computer Systems, 1984) is one of the most cited systems papers. Fill in its
claim card after a second pass.

**Plan.** The paper has no graphs, so the evidence is an argument built on examples; the main
one is "careful file transfer", copying a file from one computer's disk to another's across a
network.

**Solution.**

1. *Claim:* a function such as reliable delivery can be implemented completely and correctly only
   with the knowledge of the application at the end points; providing it in a lower layer is at
   best a performance optimisation.
2. *Insight:* errors can happen anywhere along the path, including in places no lower layer can
   see: in a host's memory, in a buggy file-system buffer, in a disk controller. Only a check made
   by the end points covers every one of them.
3. *Mechanism:* an end-to-end checksum of the file, compared after it is written at the far end,
   with a retry of the whole transfer on mismatch.
4. *Assumptions:* errors are rare; the end points can compute and compare the check; retries are
   affordable.
5. *Evidence:* worked examples (file transfer, delivery acknowledgement, encryption, duplicate
   suppression, transaction management) and the authors' experience of a network gateway that
   corrupted data in memory, missed by every link-level check.
6. *Weakest link:* the performance half of the argument. If errors are not rare, or files are
   large, retrying the *whole* file end to end becomes ruinously expensive, which is exactly why
   the paper says lower layers should still try to be reliable *for performance*.
7. *Miniature:* compute the expected number of packet transmissions for a file of $n$ packets
   with packet loss probability $p$, with and without link-level retransmission.

**Check.** The miniature below shows both halves of the argument at once.
:::

Here is that miniature. With only an end-to-end retry, the whole file of $n$ packets must arrive
intact in one attempt, which happens with probability $(1-p)^n$; the expected number of attempts
is its reciprocal. With link-level retransmission each packet is retried on its own, costing
$1/(1-p)$ transmissions per packet. A second simulation adds a corruption that happens *inside*
the receiving host, after the link checks have passed.

```python run
import random

def sends_end_to_end_only(n, p):
    """Expected packet transmissions if only the whole file is retried."""
    return n / (1 - p) ** n

def sends_with_link_retry(n, p):
    """Expected packet transmissions if each link retries lost packets."""
    return n / (1 - p)

p = 0.001
print(f"packet loss probability p = {p}")
print(f"{'packets':>8} {'end-to-end only':>18} {'link retry':>12}")
for n in [10, 100, 1_000, 10_000]:
    print(f"{n:>8} {sends_end_to_end_only(n, p):>18,.0f} {sends_with_link_retry(n, p):>12,.0f}")

# Correctness half: errors that happen inside a host, after the link check.
random.seed(1)
transfers, q_host = 100_000, 0.0005      # chance a buffer is corrupted in host memory
bad_link_only = bad_end_to_end = 0
for _ in range(transfers):
    corrupted_in_host = random.random() < q_host
    # link checks cannot see host-memory corruption, so it slips through
    bad_link_only += corrupted_in_host
    # the end-to-end checksum compares the file on disk with the original: caught, retried
    bad_end_to_end += 0
print(f"\nundetected bad files, link checks only : {bad_link_only} of {transfers}")
print(f"undetected bad files, end-to-end check : {bad_end_to_end} of {transfers}")
```

The table reproduces the *performance* argument: for 10,000 packets, retrying only end to end
costs over 200 million transmissions instead of about ten thousand. The second part reproduces the
*correctness* argument: no amount of link-level checking catches an error that happens where the
links cannot see. The paper's conclusion needs both: put the complete check at the ends, and put
cheap, partial reliability lower down when it pays for itself.

## Reading the evaluation

The evaluation is where most weak papers fail, and where your second pass should slow down.
For every graph, ask five questions.

**Is the baseline fair?** A **baseline** is the system the new one is compared with. It should be
the strongest reasonable alternative, configured and tuned as carefully as the new system. A
"10x faster than Linux" claim often means "faster than Linux with default settings on a workload
Linux was not tuned for". Look for a baseline that is a straw man, an old version, or the authors'
own reimplementation of a competitor.

**Is the workload representative?** A **microbenchmark** isolates one operation (a null system
call, a 4 KiB read); a **macrobenchmark** runs a whole application. Microbenchmarks explain *why*;
macrobenchmarks show whether it *matters*. A paper with only microbenchmarks has not shown that its
improvement survives contact with a real application, where the improved operation may be 2% of
the time.

**Which statistic, and how variable?** Systems measurements are noisy: caches, frequency scaling,
interrupts and background daemons all move the numbers. A single run, or a mean with no measure of
spread, tells you little. Look for the number of repetitions, error bars or confidence intervals,
and warm-up runs discarded. Torsten Hoefler and Roberto Belli's *Scientific Benchmarking of
Parallel Computing Systems* (SC 2015) lists twelve rules, among them: report the spread, use
confidence intervals, and say exactly how summaries were computed.

**How are ratios summarised?** When results are normalised to a reference machine, the
**arithmetic mean** of the ratios can make *either* machine look faster depending on which one is
the reference. The **geometric mean** $\left(\prod_i r_i\right)^{1/n}$ does not have this problem,
as Philip Fleming and John Wallace showed in *How Not to Lie with Statistics: The Correct Way to
Summarize Benchmark Results* (Communications of the ACM, 1986):

```python run
import math

# Run times (seconds) of two machines on two benchmarks
times = {"A": [1, 1000], "B": [10, 100]}

def amean(xs): return sum(xs) / len(xs)
def gmean(xs): return math.exp(sum(math.log(x) for x in xs) / len(xs))

for ref, other in [("A", "B"), ("B", "A")]:
    ratios = [o / r for o, r in zip(times[other], times[ref])]   # time relative to ref
    print(f"normalised to {ref}: {other}'s time ratios {ratios}")
    print(f"   arithmetic mean {amean(ratios):.2f}  -> '{other} is {amean(ratios):.2f}x slower'")
    print(f"   geometric mean  {gmean(ratios):.2f}")
```

Each machine is "5.05 times slower" than the other according to the arithmetic mean. The
geometric mean says what is true: on these two benchmarks they are equally fast overall.

**Means or tails?** For interactive services, users feel the slow requests, so papers report
**percentiles**: the **99th percentile** (**p99**) latency is the value that 99% of requests beat.
Jeffrey Dean and Luiz André Barroso's *The Tail at Scale* (Communications of the ACM, 2013) shows
why tails matter more as systems grow: if a user request fans out to $n$ servers and each server
is slow with probability $p$, the request is slow with probability $1 - (1-p)^n$.

```python run
for n in [1, 10, 100, 1000]:
    print(f"fan-out {n:>4}: P(request hits a 1-in-100 slow server) = {1 - 0.99 ** n:.3f}")
```

At a fan-out of 100, nearly two requests in three meet a slow server. A paper that improves the
mean but not the tail may not help such a service at all; one that improves p99 at one load level
may not at another. Always look for **latency-versus-load curves**: latency on the vertical axis,
offered load on the horizontal, up to and past saturation.

To decide whether a difference between two noisy systems is real, compute a **confidence
interval** for it. The **bootstrap** is a simple, general way: resample each set of measurements
with replacement many times, recompute the statistic each time, and take the middle 95% of the
results as the interval.

```python run
import numpy as np

rng = np.random.default_rng(0)
# Simulated request latencies (ms): a heavy-tailed log-normal for each system
old = rng.lognormal(mean=1.0, sigma=0.6, size=400)
new = rng.lognormal(mean=0.8, sigma=0.6, size=400)

def p99(x): return np.percentile(x, 99)

def bootstrap_ratio(a, b, stat, n_boot=2000):
    vals = []
    for _ in range(n_boot):
        ra = rng.choice(a, size=len(a), replace=True)
        rb = rng.choice(b, size=len(b), replace=True)
        vals.append(stat(ra) / stat(rb))
    return np.percentile(vals, [2.5, 97.5])

for name, stat in [("median", np.median), ("p99", p99)]:
    lo, hi = bootstrap_ratio(old, new, stat)
    print(f"{name:>6}: old/new = {stat(old) / stat(new):.2f}, 95% CI [{lo:.2f}, {hi:.2f}]")
```

With 400 samples per system, the interval for the median excludes 1: the new system really is
faster in the typical case. The p99 ratio looks even better, but its interval is about three times
wider and includes 1, so the data cannot tell whether the tail improved at all. Only four samples
lie beyond the 99th percentile. A tail claim needs many more
measurements than a median claim. When a paper reports p99.9 from a thousand requests, it is
reporting one or two samples.

:::example Coordinated omission: a load generator that hides the tail
**Problem.** A paper measures a key-value server with a load generator that sends a request every
10 ms and records each response time. The server stalls completely for 2 seconds during a
100-second run (a garbage-collection pause, say). The paper reports p99 latency of about 1 ms.
Is that right?

**Plan.** The pitfall, named **coordinated omission** by Gil Tene in his talk *How NOT to Measure
Latency*, happens with a **closed-loop** load generator: one that waits for each response before
sending the next request. During the stall it sends one request and then waits, so it *omits* the
hundreds of requests that real users would have sent during those 2 seconds and that would all
have waited. An **open-loop** generator sends on schedule regardless of responses, like
independent users. Simulate both against the same server.

**Solution.**

1. Model the server as one queue with a fixed 1 ms service time, unavailable during the stall.
2. Closed loop: the next request is sent at its scheduled time *or* when the previous response
   arrives, whichever is later, and latency is measured from the actual send time.
3. Open loop: every request is sent at its scheduled time; latency is measured from then.
4. Compare the percentiles.

```python run
import numpy as np

SERVICE, PERIOD, RUN = 0.001, 0.010, 100.0
STALL = (50.0, 52.0)

def serve(start):
    """Earliest start, pushed past the stall if it falls inside it; returns finish time."""
    if STALL[0] <= start < STALL[1]:
        start = STALL[1]
    return start + SERVICE

def closed_loop():
    lat, free = [], 0.0
    for i in range(int(RUN / PERIOD)):
        send = max(i * PERIOD, free)          # waits for the previous response
        start = max(send, free)
        free = serve(start)
        lat.append(free - send)
    return np.array(lat)

def open_loop():
    lat, free = [], 0.0
    for i in range(int(RUN / PERIOD)):
        send = i * PERIOD                     # sends on schedule, like real users
        start = max(send, free)
        free = serve(start)
        lat.append(free - send)
    return np.array(lat)

for name, lat in [("closed loop", closed_loop()), ("open loop", open_loop())]:
    p50, p99, p999 = np.percentile(lat, [50, 99, 99.9]) * 1000
    print(f"{name:>11}: n={len(lat)}  p50={p50:7.1f} ms  p99={p99:7.1f} ms  "
          f"p99.9={p999:7.1f} ms  max={lat.max() * 1000:7.1f} ms")
```

**Check.** The closed-loop numbers say p99 is about 1 ms: only one request in 10,000 saw the stall.
The open loop shows that 200 requests (2% of them) arrived during the stall and waited up to two
seconds, so the true p99 is around a second, roughly a thousand times worse. The server did not
change; only the measurement did. When you read a latency graph, find out how the load was
generated. Tools that avoid the problem include wrk2 and the HdrHistogram library's correction.
:::

## Reproducing a result in miniature

**Reproducing** a result means obtaining it again independently. Many systems conferences now
run **artifact evaluation**: a separate committee tries to run the authors' code and awards badges
when artifacts are available, functional, and when their main results were reproduced. Even with
the original code, a full reproduction may need hardware you lack: a 100-node cluster, a 1997
multiprocessor, a disk that no longer exists. A **reproduction in miniature** keeps the
*mechanism* that causes the result and shrinks everything else.

To design one, work backwards from the figure:

1. **Name the effect**, as a *shape*: a crossover point, a collapse past saturation, a curve that
   grows like $1/(1-u)$, a gap that widens with scale. Absolute numbers will not match; shapes
   should.
2. **Find the mechanism**: the few interacting parts that produce the shape. For the
   coordinated-omission example, the mechanism is "requests that wait for responses stop
   arriving during a stall"; the network, the key-value store and the operating system are
   irrelevant to it.
3. **Keep the dimensionless ratios**: utilisation, the ratio of cache size to working set, the
   ratio of stall length to request period, the fraction of hot data. These decide the shape;
   absolute sizes mostly do not.
4. **Sweep the parameter** that the paper's x-axis sweeps, and plot the same y-axis.
5. **Predict before you run.** Write down the shape you expect. A miniature that surprises you is
   either a bug or a finding; both are worth knowing.
6. **Vary what the paper held fixed.** This is where reproductions become research: does the
   effect survive a different workload mix, more cores, a faster device?

A miniature cannot prove a paper right: it shows the mechanism *can* cause the effect, not that it
*did* in the authors' system. It can, however, show that a claim is fragile, by finding a nearby
setting where the effect disappears. This module's project asks you to reproduce one figure this
way and write it up.

## Writing a critique

A **critique** is a short, structured judgement of a paper. Programme committees at systems
conferences use roughly this format, and it is the one we use for every exercise in this module:

1. **Summary** (3 to 5 sentences, in your own words): the problem, the insight, the result. If you
   cannot write it, you have not finished the second pass.
2. **Contributions**: the claims, numbered, each with the evidence offered for it.
3. **Strengths**: what is genuinely new or well done. Be specific: "the evaluation includes the
   failure case where the cache is cold" beats "good evaluation".
4. **Weaknesses**: missing baselines, unrepresentative workloads, claims the data do not support,
   assumptions that will not hold, unfair related work. Separate *errors* ("Figure 7's baseline
   has its cache disabled") from *disagreements* ("I would have designed this differently").
5. **Questions and experiments**: what you would ask the authors, and the one or two experiments
   that would most change your mind. This is the most useful part of a review.
6. **Verdict and confidence**: would the field be better off with this paper published, and how
   sure are you?

Be fair: every system makes trade-offs, and a weakness the authors discuss honestly is less
serious than one they hide. Read the paper's own "limitations" section first. Be concrete: a
weakness without a test that would expose it is an opinion.

:::warning Common mistakes when reading systems papers
1. **Reading the abstract as the result.** Abstracts state the best case. Find the graph behind
   each number and check its conditions (load, data size, hardware).
2. **Ignoring the baseline.** A 5x speed-up over an untuned or outdated baseline may be 1.1x over a
   good one.
3. **Trusting means of heavy-tailed data**, or tail percentiles computed from too few samples, or
   averages of ratios computed with the arithmetic mean.
4. **Missing how load was generated.** Closed-loop generators hide queueing; ask how requests
   were issued before trusting any latency number.
5. **Judging old papers by today's hardware.** Read a 1984 paper with 1984 disks in mind. The
   useful question is which of its assumptions still hold, not whether its numbers are modern.
6. **Reproducing numbers instead of mechanisms.** Your miniature will not hit the paper's
   absolute values; aim for the same shape and the same causes.
7. **Writing a summary of the paper instead of a critique.** A review that only restates the
   paper adds nothing; spend most of your words on weaknesses and experiments.
:::

:::quiz Quick check
- q: "During Keshav's second pass you should mainly:"
  options: ["Check every proof line by line", "Read the whole paper carefully except detailed proofs and implementation, and study every figure", "Read only the abstract and conclusion", "Re-implement the system from scratch"]
  answer: B
  solution: |
    1. The first pass is the quick skim (title, abstract, headings, conclusion): that rules out C.
    2. The second pass reads everything except the deepest detail and focuses on figures, axes and evidence: **B**.
    3. Checking proofs (A) and virtually re-implementing the work (D) belong to the third pass.
- q: "Two systems are compared on three benchmarks, with times normalised to system A. Which summary cannot be flipped simply by normalising to B instead?"
  options: ["The arithmetic mean of the ratios", "The geometric mean of the ratios", "The largest ratio", "The ratio on the first benchmark alone"]
  answer: B
  solution: |
    1. Normalising to B replaces every ratio $r_i$ by $1/r_i$.
    2. The geometric mean of $1/r_i$ is exactly $1/\text{(geometric mean of } r_i)$, so the conclusion is consistent whichever machine is the reference: **B**.
    3. The arithmetic mean (A) of $r_i$ and of $1/r_i$ can both exceed 1, so each machine can look slower than the other.
    4. C and D are not summaries of all the benchmarks; the single ratio in D is consistent but ignores the others.
- q: "A closed-loop load generator reports p99 latency of 2 ms, but the server is known to pause for 1 s every minute. What is the most likely explanation?"
  options: ["The pauses never happened during the test", "Coordinated omission: the generator stopped sending during each pause, so few requests recorded it", "The p99 is computed wrongly by the tool", "Closed-loop generators always overestimate latency"]
  answer: B
  solution: |
    1. A closed-loop generator waits for each response before sending the next request.
    2. During a 1 s pause it records one slow request and omits all the requests real users would have sent: **B**.
    3. A is possible but unlikely for a pause every minute. C is not needed to explain it. D is the wrong direction: closed loops *under*estimate tail latency.
- q: "Which of these belong in the 'questions and experiments' part of a critique? Select all that apply."
  type: multi
  options: ["Run the baseline with the same tuning as the new system", "Show latency against offered load up to saturation", "Praise the clarity of Figure 3", "Report results on a workload where the cache does not fit the working set"]
  answer: [A, B, D]
  solution: |
    1. A asks for a fair baseline, B for the latency-versus-load curve that shows behaviour past saturation, D for the case most likely to break a caching design. All three are experiments that could change the verdict.
    2. C is a comment on strengths or clarity, not an experiment.
:::

## Exercises

:::exercise [easy] The tail at scale
Write `p_slow(p, n)` returning the probability that a request which fans out to `n` servers, each
independently slow with probability `p`, waits for at least one slow server. Then write
`max_fanout(p, target)` returning the largest `n` for which `p_slow(p, n) <= target`.

```python starter
def p_slow(p, n):
    pass

def max_fanout(p, target):
    pass
```

```python tests
assert abs(p_slow(0.01, 1) - 0.01) < 1e-12
assert abs(p_slow(0.01, 100) - (1 - 0.99 ** 100)) < 1e-12
assert p_slow(0.0, 1000) == 0
assert max_fanout(0.01, 0.10) == 10, max_fanout(0.01, 0.10)
assert max_fanout(0.001, 0.5) == 692, max_fanout(0.001, 0.5)
assert max_fanout(0.5, 0.4) == 0
```

:::solution
```python
def p_slow(p, n):
    return 1 - (1 - p) ** n

def max_fanout(p, target):
    n = 0
    while p_slow(p, n + 1) <= target:
        n += 1
    return n
```
A request is fast only if *every* server is fast, which has probability $(1-p)^n$ by independence;
subtract from 1 for "at least one slow". `p_slow` grows with `n`, so counting up until it passes the
target finds the largest allowed fan-out. With 1% slow servers, keeping slow requests under 10%
allows a fan-out of only 10, which is why large services hedge requests or cut tails at the server.
:::
:::

:::exercise [easy] Summarising speed-ups
Write `summarise(speedups)` that returns a pair `(arithmetic_mean, geometric_mean)` of a list of
positive speed-up ratios. Then write `consistent(speedups)` that returns `True` if the geometric
mean of the reciprocals is the reciprocal of the geometric mean (within `1e-9`), showing that the
summary does not depend on which system is the reference.

```python starter
import math

def summarise(speedups):
    pass

def consistent(speedups):
    pass
```

```python tests
a, g = summarise([2, 8])
assert abs(a - 5) < 1e-12 and abs(g - 4) < 1e-12
a, g = summarise([10, 0.1])
assert abs(a - 5.05) < 1e-12 and abs(g - 1) < 1e-12
assert consistent([10, 0.1, 3.7, 1.2])
a2, _ = summarise([0.1, 10])
assert a2 > 1, "the arithmetic mean says each system is slower than the other"
```

:::solution
```python
import math

def summarise(speedups):
    a = sum(speedups) / len(speedups)
    g = math.exp(sum(math.log(s) for s in speedups) / len(speedups))
    return a, g

def consistent(speedups):
    g = summarise(speedups)[1]
    g_inv = summarise([1 / s for s in speedups])[1]
    return abs(g_inv - 1 / g) < 1e-9
```
Computing the geometric mean through logarithms avoids overflow when multiplying many ratios. The
identity $\left(\prod 1/r_i\right)^{1/n} = 1 / \left(\prod r_i\right)^{1/n}$ is why the geometric mean
is the right summary of normalised results. The arithmetic mean of `[10, 0.1]` and of its
reciprocals is 5.05 both times, the contradiction from the lesson.
:::
:::

:::exercise [medium] A bootstrap confidence interval
Write `bootstrap_ci(a, b, stat, n_boot=2000, seed=0)` that returns the 95% bootstrap confidence
interval `(lo, hi)` for `stat(a) / stat(b)`, where `a` and `b` are NumPy arrays of measurements.
Use `np.random.default_rng(seed)`, resample `a` and `b` independently with replacement on each of
the `n_boot` rounds, and take the 2.5th and 97.5th percentiles of the ratios.

```python starter
import numpy as np

def bootstrap_ci(a, b, stat, n_boot=2000, seed=0):
    pass
```

```python tests
import numpy as np
g = np.random.default_rng(42)
x = g.normal(10, 1, 300)
y = g.normal(8, 1, 300)
lo, hi = bootstrap_ci(x, y, np.mean)
assert lo <= hi
assert 1.20 < lo < 1.25 < hi < 1.30, (lo, hi)
same1, same2 = g.normal(5, 1, 300), g.normal(5, 1, 300)
lo2, hi2 = bootstrap_ci(same1, same2, np.median)
assert lo2 < 1 < hi2, "no real difference: the interval must contain 1"
assert bootstrap_ci(x, y, np.mean, seed=3) == bootstrap_ci(x, y, np.mean, seed=3), "seeded runs repeat"
```

:::hint
Inside a loop, `rng.choice(a, size=len(a), replace=True)` gives one resample. Collect the
ratios in a list and call `np.percentile(ratios, [2.5, 97.5])`; return two plain floats.
:::

:::solution
```python
import numpy as np

def bootstrap_ci(a, b, stat, n_boot=2000, seed=0):
    rng = np.random.default_rng(seed)
    ratios = []
    for _ in range(n_boot):
        ra = rng.choice(a, size=len(a), replace=True)
        rb = rng.choice(b, size=len(b), replace=True)
        ratios.append(stat(ra) / stat(rb))
    lo, hi = np.percentile(ratios, [2.5, 97.5])
    return float(lo), float(hi)
```
Each resample is a plausible alternative data set of the same size, so the spread of the statistic
across resamples estimates how much it would vary if you repeated the experiment. Resampling the two
systems independently is right when their runs are independent; if runs are *paired* (the same
input files, the same machine slot), resample the pairs together instead, which gives a narrower,
more honest interval. Fixing the seed makes the analysis itself reproducible.
:::
:::

:::exercise [medium] Critique an abstract
Here is the abstract of an imaginary paper. Write the *weaknesses* and *questions and experiments*
parts of a critique (about 150 words), naming at least four specific concerns and the experiment
that would settle each.

> *FastPath is a new storage stack that bypasses the kernel page cache. On a 4 KiB random-read
> microbenchmark, FastPath achieves 3.1x the throughput of ext4. FastPath reduces average latency by
> 68%. We implemented FastPath in 4,000 lines of C and evaluated it on a single NVMe SSD.*

:::solution
A model answer; yours may differ in wording.

**Weaknesses.** (1) Only one microbenchmark: random 4 KiB reads are FastPath's best case, and
nothing shows that applications benefit. (2) The baseline is unclear: was ext4 used with the page
cache warm or cold, with `O_DIRECT`, with the same queue depth? A page cache with a cold cache on a
random workload is a weak opponent. (3) Only average latency is reported; for storage, tail latency
under load matters more, and bypassing the cache may hurt it when data is reused. (4) One SSD, one
machine: results may not hold on devices with different internal parallelism, or with several
devices. (5) Bypassing the kernel usually gives up sharing, protection or caching; what is lost is
not stated.

**Questions and experiments.** Run a macrobenchmark (a key-value store such as RocksDB under YCSB
workloads) with ext4 tuned fairly. Show throughput and p99 latency against queue depth up to
saturation. Add a workload with a skewed (Zipfian) key distribution, where ext4's page cache should
help. Report CPU usage per I/O and run on at least two device models. Ask what happens when two
processes share files.
:::
:::

:::exercise [hard] Correcting coordinated omission
A closed-loop tool records one latency per request but knows the *intended* interval between
requests, `interval`. When a recorded latency `L` exceeds the interval, the requests that should have
been sent during that wait are missing. Write `correct(latencies, interval)` returning a new sorted
list that contains every original value plus, for each value `L > interval`, the synthetic values
`L - interval`, `L - 2*interval`, ... down to (and including) the last one that is still at least
`interval`. Then write `percentile(values, q)` using the nearest-rank method: the value at index
`ceil(q/100 * n) - 1` of the sorted list.

```python starter
import math

def correct(latencies, interval):
    pass

def percentile(values, q):
    pass
```

```python tests
assert correct([1, 2, 3], 10) == [1, 2, 3]
assert correct([35], 10) == [15, 25, 35], correct([35], 10)
assert correct([30], 10) == [10, 20, 30], correct([30], 10)
assert percentile([5, 1, 3], 50) == 3
assert percentile(list(range(1, 101)), 99) == 99
raw = [1] * 9999 + [2000]          # 10 ms period, one 2 s stall (in ms)
fixed = correct(raw, 10)
assert len(fixed) == 9999 + 200, len(fixed)
assert percentile(raw, 99) == 1
assert percentile(fixed, 99) > 900, percentile(fixed, 99)
```

:::hint
For each `L`, start at `m = L - interval` and keep appending while `m >= interval`, subtracting
`interval` each time. For the percentile, sort first, then guard against an index of `-1` when
`q` is tiny by taking `max(0, ...)`.
:::

:::solution
```python
import math

def correct(latencies, interval):
    out = []
    for L in latencies:
        out.append(L)
        m = L - interval
        while m >= interval:
            out.append(m)
            m -= interval
    return sorted(out)

def percentile(values, q):
    s = sorted(values)
    k = max(0, math.ceil(q / 100 * len(s)) - 1)
    return s[k]
```
This is the correction that the HdrHistogram library applies when it records a value with an
expected interval. A request that waited `L` stands in for the requests that would have been
issued `interval`, `2*interval`, ... later and would have waited correspondingly less. With one
2-second stall in a 10 ms schedule, 199 synthetic values appear, the corrected p99 jumps from 1 ms to
about a second, and the result agrees with the open-loop simulation in the lesson. The correction is
an estimate: it assumes requests would have arrived at the intended rate, which an open-loop
generator guarantees directly.
:::
:::

:::exercise [hard] Design an experiment
A paper claims: *"Our scheduler reduces p99 latency of a memcached-style key-value server by 5x
compared with Linux's default scheduler, with no loss of throughput."* Design the evaluation you
would want to see before believing it. Specify the hardware and configuration, the load generator,
the workloads, the parameters to sweep, the metrics and statistics, the baselines, and one
experiment designed to *break* the claim. State what result would make you believe it and what
would make you reject it.

:::hint
Think about where the 5x could come from: a lucky load level, a weak baseline, a measurement
artefact, or a workload where the scheduler shines. Each needs its own experiment.
:::

:::solution
A model answer.

**Set-up.** Two or more machine types (different core counts), same kernel version for both
systems, frequency scaling and turbo fixed or reported, the server pinned to the same cores in
every run. Client machines separate from the server, connected by the same network.

**Load generator.** Open loop, with Poisson arrivals at a set rate (as in the Mutilate or Lancet
tools), so coordinated omission cannot hide queueing. Enough client threads that the client is
never the bottleneck, checked by monitoring client CPU.

**Workloads.** A standard key-value mix (for example a published distribution of key and value sizes
measured on a large production memcached deployment), plus two stress cases: (a) bimodal service times (99.5% short, 0.5% 100x longer),
which tests head-of-line blocking, and (b) a co-located batch job competing for cores.

**Sweep.** Offered load from 10% to past saturation in steps of 10%, giving latency-versus-load
curves. Each point repeated at least 10 times, with confidence intervals for p50, p99 and p99.9
(and enough requests per run that p99.9 is based on at least 100 samples, so at least 100,000
requests).

**Baselines.** Linux with its default scheduler and *also* Linux tuned fairly: interrupt affinity
set, busy polling enabled, threads pinned. If the gain disappears against tuned Linux, the
contribution is the tuning, not the scheduler.

**Metrics.** Tail latencies; throughput at a fixed latency target ("the highest load at which p99
stays below 500 microseconds"), which is the number operators care about; CPU efficiency (cores
used); and behaviour past saturation.

**Breaking experiment.** The bimodal workload at high load, and a load level just below saturation
for both systems. If the scheduler helps only at one load level, the 5x is a point, not a property.

**Verdict rule.** Believe the claim if the tuned-Linux comparison still shows a large gap in p99 at
the same throughput across most of the load range, with non-overlapping intervals. Reject it if the
gap appears only at one load level, only against untuned Linux, or only with a closed-loop
generator.
:::
:::

## Reading list

* S. Keshav, *How to Read a Paper*, ACM SIGCOMM Computer Communication Review, 2007.
* Roy Levin and David D. Redell, *An Evaluation of the Ninth SOSP Submissions; or, How (and How
  Not) to Write a Good Systems Paper*, ACM SIGOPS Operating Systems Review, 1983.
* Butler W. Lampson, *Hints for Computer System Design*, SOSP 1983.
* J. H. Saltzer, D. P. Reed and D. D. Clark, *End-to-End Arguments in System Design*, ACM
  Transactions on Computer Systems, 1984.
* Philip J. Fleming and John J. Wallace, *How Not to Lie with Statistics: The Correct Way to
  Summarize Benchmark Results*, Communications of the ACM, 1986.
* Jeffrey Dean and Luiz André Barroso, *The Tail at Scale*, Communications of the ACM, 2013.
* Torsten Hoefler and Roberto Belli, *Scientific Benchmarking of Parallel Computing Systems*,
  SC 2015.
* Raj Jain, *The Art of Computer Systems Performance Analysis* (book, 1991), for experimental
  design and statistics in depth.

:::summary
- A systems paper argues for a design by building and measuring it; find its **contribution** as one
  sentence a reader should believe afterwards.
- Read in **three passes**: a quick skim for the five Cs, a careful read of every figure, and a third
  pass in which you virtually (or actually) re-implement the key mechanism.
- Fill in a **claim card**: claim, insight, mechanism, assumptions, evidence, weakest link and the
  miniature that would test it.
- Judge evaluations by their **baselines**, **workloads**, **statistics** (spread, confidence intervals,
  geometric means of ratios) and **tails**, measured with an **open-loop** load generator across load.
- A **reproduction in miniature** keeps the mechanism and the dimensionless ratios, sweeps the same
  parameter, aims for the same *shape* and then varies what the paper held fixed.
- A **critique** summarises, lists contributions, strengths and weaknesses, and above all proposes the
  experiments that would change your mind.
:::
