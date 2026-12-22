---
title: "Open problems seminar"
minutes: 180
objectives:
  - "Turn a trend or an anomaly into a precise, testable systems research question"
  - "Reproduce a metastable failure and evaluate mitigations with a small simulation"
  - "Design a prototype evaluation with baselines, ablations, repeated runs and confidence intervals"
  - "Survey cross-cutting open problems (metastability, gray and fail-slow failures, learned systems) and label them by maturity"
  - "Run a reading seminar and plan a workshop-style paper"
---

You have now read the frontier in five areas. Every lesson ended with a table of open problems, each with
a lead. The hardest step in research is not solving a problem but choosing one: small enough to make
progress in a term, important enough that the answer matters, and sharp enough that an experiment can
tell you whether you are right. This final lesson is a seminar. It gives you a method for turning a trend
or an anomaly into a research question, works through one cross-cutting problem from first symptom to
reproduced result (metastable failures, in which a system stays broken after the cause has gone), shows
how to evaluate a prototype so that your numbers survive a sceptical reviewer, and closes with a set of
open problems to present and argue about, each labelled by maturity and with a concrete first step.

## Where systems problems come from

Systems research problems usually come from one of three places.

1. **A changed assumption.** A design was right for the hardware or workload of its time, and something
   changed. Disks became flash, so log-structured ideas returned as SSD garbage collection. Networks became
   faster than memory buses, so disaggregation became plausible (lesson 2). Workloads became large models,
   so the KV cache became a storage object (lesson 1). Ask: *which assumption behind a classic design no
   longer holds?*
2. **An anomaly in production.** A system behaves in a way nobody designed: a cluster that stays overloaded
   after the load drops, a disk that is slow but never fails, a core that computes wrong answers. The best
   papers in this category start with a careful description of the anomaly, then a model that explains it.
3. **A new capability.** A new tool makes something possible: a proof assistant that scales to kernels
   (lesson 3), microVMs that start in a fraction of a second (lesson 4), accelerators whose power can be
   capped (lesson 5). Ask: *what was impossible or too expensive before, and is now cheap?*

Two old papers remain the best guides to what makes a good systems contribution. Butler W. Lampson's
*Hints for Computer System Design* (SOSP 1983) collects design rules (handle normal and worst cases
separately, use a good idea again instead of generalising it, keep secrets) that still predict which
designs survive. Roy Levin and David D. Redell's *An Evaluation of the Ninth SOSP Submissions; or, How (and
How Not) to Write a Good Systems Paper* (ACM SIGOPS Operating Systems Review, 1983) lists the questions
reviewers ask: what is the problem, what is new, does it work, how does it compare, what are the lessons.
Write your project so that each has a one-sentence answer.

A useful discipline is the **problem card**, one page written before any code:

| Field | Question | Example (lesson 4) |
|---|---|---|
| Trend or anomaly | What changed or what is strange? | Most serverless apps are invoked rarely, many on timers |
| Assumption broken | What did the old design assume? | Fixed keep-alive assumes idle times are short and similar across apps |
| Hypothesis | What do you believe, precisely? | Per-app idle-time histograms cut cold starts at equal memory |
| Measurable claim | Which number, against which baseline? | Cold-start rate and idle memory against fixed windows of 10 to 240 minutes |
| Cheapest test | What is the smallest experiment that could refute it? | Trace-driven simulation on a public trace |
| What would change your mind | Which result kills the idea? | No point below the fixed-window trade-off curve |

The last row matters most. A hypothesis that no result could refute is not a research question.

## A worked frontier problem: metastable failures

Nathan Bronson, Abutalib Aghayev, Aleksey Charapko and Timothy Zhu's *Metastable Failures in Distributed
Systems* (HotOS 2021) named a pattern that operators of large services knew well. A system runs happily in
a **stable** state. A **trigger** (a load spike, a cache flush, a brief network fault) pushes it into a
**vulnerable** state where a **sustaining effect** (usually retries, sometimes cache misses or garbage
collection) keeps it overloaded. When the trigger goes away, the system does *not* recover: it stays in the
bad state until an operator intervenes, for example by shedding load. Lexiang Huang and colleagues'
*Metastable Failures in the Wild* (OSDI 2022) studied public incident reports from many organisations, found
the pattern repeatedly, often behind major outages, and reproduced it in controlled experiments (**Emerging**:
the phenomenon is well documented; general methods to predict or prevent it are not).

The miniature reproduces the mechanism. A server handles 100 requests per tick in arrival order. Clients
send 80 per tick, and a client whose request has waited more than 5 ticks gives up and retries (the
abandoned request stays in the queue: the server does not know the client left). A spike raises the load
to 160 per tick for a while.

```python run
import numpy as np
from collections import deque

def simulate(policy, rate=80, capacity=100, timeout=5, spike=(200, 230, 160), ticks=600, seed=0):
    """Return useful completions per tick (served within the client's timeout)."""
    rng = np.random.default_rng(seed)
    queue, retries_due, useful = deque(), {}, []   # queue holds [arrival tick, count], oldest first
    for t in range(ticks):
        lam = spike[2] if spike[0] <= t < spike[1] else rate
        new = rng.poisson(lam)
        due = retries_due.pop(t, 0)
        if policy == "retry budget 10%":
            due = min(due, int(0.1 * new))           # retries limited to 10% of new requests
        if new + due:
            queue.append([t, new + due])
        served = good = 0
        while queue and served < capacity:
            arrived, n = queue[0]
            if policy == "drop expired" and t - arrived > timeout:
                queue.popleft()                       # skip work whose client has already given up
                continue
            take = min(n, capacity - served)
            served += take
            good += take if t - arrived <= timeout else 0
            queue[0][1] -= take
            if queue[0][1] == 0:
                queue.popleft()
        if policy != "no retries":                    # clients whose request just timed out retry
            expiring = sum(n for a, n in queue if a == t - timeout)
            retries_due[t + 1] = retries_due.get(t + 1, 0) + expiring
        useful.append(good)
    return np.array(useful)

print("useful completions per tick, averaged over 50-tick windows (spike at ticks 200-229)")
for policy in ["retry on timeout", "no retries", "retry budget 10%", "drop expired"]:
    g = simulate(policy)
    print(f"{policy:17}", " ".join(f"{int(g[i:i + 50].mean()):3d}" for i in range(0, 600, 50)))

print("\nretry on timeout, varying the trigger:")
for spike in [(200, 203, 160), (200, 210, 160), (200, 230, 120)]:
    g = simulate("retry on timeout", spike=spike)
    print(f"  {spike[1] - spike[0]:2d} ticks at {spike[2]}: useful per tick at the end {g[450:].mean():5.1f}")
```

Read the first row carefully. Before the spike the server completes all 80 requests per tick with spare
capacity. During the spike the queue grows, waits exceed the timeout, and clients retry. After the spike,
load returns to 80 per tick, *but useful work stays at zero for the rest of the run*. The queue is full of
requests whose clients have already given up; the server spends all its capacity on them; every new request
waits behind them, times out and retries, adding more useless work. That is the sustaining effect, and the
system is **metastable**: stable in the bad state.

The other rows show three mitigations. Without retries the backlog drains and the system recovers; but
retries exist for good reasons (transient faults). A **retry budget**, as used in production RPC libraries,
caps retries at a fraction of normal traffic, so the extra load can never exceed the spare capacity; the
system recovers after the backlog drains. **Dropping expired work** at the server (by propagating the client's
deadline with the request) stops the server wasting capacity on abandoned requests and keeps useful
throughput at capacity even during the spike. The trigger experiments show the defining property: a short
spike is absorbed, a longer one tips the system over, and a modest but sustained excess does too. The size
of the trigger that tips the system depends on how much spare capacity there is, which is why systems that
run "efficiently" close to capacity are the most vulnerable.

:::example From the miniature to a research question
**Problem.** Turn the miniature into a problem card for a term project.

**Plan.** Fill each field of the card, keeping the claim measurable and refutable.

**Solution.**

1. **Anomaly**: services stay overloaded after the trigger is removed, and operators recover them by hand.
2. **Assumption broken**: retry and timeout settings are tuned per service, assuming the rest of the system is
   healthy; nobody checks the combined dynamics.
3. **Hypothesis**: for a service with known capacity and client timeout, the minimal trigger that causes a
   metastable failure can be predicted from a simple fluid model of queue length and retry rate, without
   running the system.
4. **Measurable claim**: the predicted tipping duration (for a given spike height) is within 20% of the one
   found by simulation across 50 random configurations of capacity, load and timeout.
5. **Cheapest test**: write the fluid model (a difference equation for queue length), and compare its
   prediction with the miniature over a grid of configurations.
6. **What would change my mind**: if the tipping point depends strongly on the arrival distribution (Poisson
   versus bursty) in a way the fluid model cannot capture, the hypothesis is wrong, and that is itself a
   finding worth reporting.

**Check.** Every field is concrete and the experiment fits in a week. The card also points to the next
step if it succeeds: apply the model to a multi-tier service, where retries at each tier multiply.
:::

## More cross-cutting open problems

Metastability is one of several failure modes that become visible only at scale.

* **Gray failure.** Peng Huang and colleagues' *Gray Failure: The Achilles' Heel of Cloud-Scale Systems*
  (HotOS 2017) described components that are partly broken (dropping some packets, slow for some requests)
  while their own health checks report success. The key idea is **differential observability**: the
  failure detector and the application see different things. Detecting gray failure means comparing what
  clients observe across components (**Emerging**).
* **Fail-slow hardware.** Haryadi S. Gunawi and colleagues' *Fail-Slow at Scale: Evidence of Hardware
  Performance Faults in Large Production Systems* (FAST 2018) collected cases from many large deployments in
  which disks, SSDs, network cards and processors kept working but ran far slower than specified, with
  effects that cascaded through systems designed only for fail-stop faults (**Established** that it happens;
  **Emerging** how to handle it).
* **Silent data corruption.** Mercurial cores (lesson 1) compute wrong results without crashing; detecting
  them cheaply in production is open (**Emerging**).
* **Learned systems components.** Tim Kraska, Alex Beutel, Ed H. Chi, Jeffrey Dean and Neoklis Polyzotis's
  *The Case for Learned Index Structures* (SIGMOD 2018) replaced B-tree lookups with models of the key
  distribution; Hongzi Mao and colleagues' *Learning Scheduling Algorithms for Data Processing Clusters*
  (SIGCOMM 2019) learned cluster schedulers with reinforcement learning. Where learned components beat
  carefully tuned classic ones, and how to make them robust when the workload shifts, is debated
  (**Emerging**). Using language models as operators or designers of systems (diagnosing incidents, tuning
  configurations, writing kernels or proofs) is newer still (**Speculative**: many demonstrations, few
  careful evaluations).

## Evaluating an idea with a prototype

A prototype exists to test a hypothesis, so its evaluation must be designed to *refute* the hypothesis if
it is wrong. Five rules cover most of what reviewers check. Torsten Hoefler and Roberto Belli's *Scientific
Benchmarking of Parallel Computing Systems: Twelve Ways to Tell the Masses when Reporting Performance
Results* (SC 2015) and Erik van der Kouwe and colleagues' *SoK: Benchmarking Flaws in Systems Security*
(IEEE EuroS&P 2019) catalogue how published evaluations go wrong; both are worth reading before you run your
first experiment.

1. **Strong baselines.** Compare with the best existing approach, tuned as carefully as yours. A new
   scheduler that beats an untuned default proves little.
2. **Ablations.** If your design has three ideas, turn each off in turn and measure what each contributes;
   readers need to know which idea matters.
3. **Repetitions and intervals.** Run each configuration several times with different seeds, report the
   variation, and give confidence intervals for differences. Performance on real machines varies from run to
   run by several per cent.
4. **The right metric at the right percentile.** Throughput at a latency target (goodput), time to
   accuracy, tail latency, energy per unit of useful work: lessons 1 to 5 each showed a metric that a naive
   evaluation gets wrong.
5. **Sensitivity.** Vary the parameters you guessed (load, sizes, distributions) and show where your idea
   stops winning. A paper that shows its limits is more convincing than one that hides them.

The **bootstrap** gives confidence intervals without distributional assumptions: resample each set of runs
with replacement many times, recompute the statistic, and take percentiles of the results.

```python run
import numpy as np

def bootstrap_ratio_ci(a, b, n_boot=4000, seed=1):
    """95% interval for mean(b) / mean(a), resampling each set of runs with replacement."""
    r = np.random.default_rng(seed)
    ratios = r.choice(b, (n_boot, len(b))).mean(axis=1) / r.choice(a, (n_boot, len(a))).mean(axis=1)
    return np.percentile(ratios, [2.5, 97.5])

rng = np.random.default_rng(4)
baseline = rng.normal(100.0, 6.0, size=5)           # five runs, e.g. requests per second
prototype = rng.normal(106.0, 6.0, size=5)          # true improvement 6%, noise 6%
lo, hi = bootstrap_ratio_ci(baseline, prototype)
print("baseline runs :", np.round(baseline, 1))
print("prototype runs:", np.round(prototype, 1))
print(f"speed-up {prototype.mean() / baseline.mean():.3f}x, 95% interval [{lo:.3f}, {hi:.3f}]\n")

print("repeating the whole experiment 40 times:")
for n in [5, 20, 80]:
    shown, widths = 0, []
    for _ in range(40):
        lo, hi = bootstrap_ratio_ci(rng.normal(100, 6, n), rng.normal(106, 6, n))
        shown += lo > 1
        widths.append(hi - lo)
    print(f"{n:3d} runs each: speed-up demonstrated in {shown:2d}/40 experiments, mean interval width {np.mean(widths):.3f}")
```

With a true 6% improvement and 6% run-to-run noise, the first experiment's five runs cannot rule out no
improvement at all, and repeating the experiment shows that five runs demonstrate the real speed-up only about
a third of the time. More runs narrow the interval roughly as one over the square root of their number: with
80 runs per configuration the effect shows every time. Decide the number
of runs before looking at the results, and report the interval, not just the mean. When runs are expensive,
reduce noise instead (pin processes to cores, fix clock frequencies, warm caches identically) and say what
you did.

:::example Planning the evaluation of a keep-alive prototype
**Problem.** You built the hybrid keep-alive policy of lesson 4 into a small serverless platform on a few
machines. Plan its evaluation.

**Plan.** Apply the five rules to this design.

**Solution.**

1. **Hypothesis and metrics**: the policy lowers the cold-start rate and the p99 latency at equal or lower
   idle memory. Report all three, per application and overall.
2. **Baselines**: fixed keep-alive at 10, 20, 60 and 240 minutes (a whole trade-off curve, so that "better"
   means *below the curve*, not just better than one point), plus an oracle that knows each next arrival
   (an upper bound).
3. **Workload**: a replay of a public trace (the Azure Functions Trace 2019 dataset), sampled to fit the
   testbed, plus a synthetic workload where idle times change abruptly halfway through.
4. **Ablations**: histogram only (no pre-warming); pre-warming only with a fixed window; full policy;
   with and without the fallback for apps with few samples.
5. **Repetitions**: five replays per configuration with different trace samples; bootstrap intervals for
   differences in cold-start rate and idle memory.
6. **Sensitivity**: the percentile parameters (5th and 99th), the margin, the minimum number of samples, and
   memory pressure on the hosts.

**Check.** Each item answers a question a reviewer would ask: compared with what, which part matters, how
sure, and where does it stop working. The oracle tells you how much room is left for future work, which is a
natural "lessons" paragraph for the paper.
:::

## Running the seminar and writing the paper

A research seminar at this level has a simple rhythm. Each week one person presents a paper in 20 minutes
using the three-pass method from sys-440 lesson 1: the problem and why it matters, the key idea, the
evidence, and, most importantly, the weaknesses and what the authors could not show. The group then spends
the rest of the session on one question: *what would you do next?* Each presenter brings one problem card
derived from the paper. Over a term the cards accumulate into a menu of projects.

The output of a project at this level is a **workshop-style paper**: about five to six pages in the style of
HotOS, HotNets or a conference workshop, presenting one idea, a prototype or model that tests it, and a
clear account of what was learned and what is open. A workshop paper may present a negative result or an
early idea with preliminary evidence; it must be precise about which is which. Its sections usually are:
introduction (the problem card, in prose), background, design, evaluation, related work, discussion and
open questions. The module project asks you to write one.

:::warning Common mistakes
1. **Starting with a solution.** "Let's use reinforcement learning for X" is a technique looking for a
   problem; start from a changed assumption or an anomaly.
2. **A hypothesis nothing could refute.** "Our system is more efficient" without a metric, a baseline and a
   threshold is not testable.
3. **Weak baselines.** Untuned defaults and old systems make any idea look good; reviewers notice.
4. **One run per point.** Report variation and intervals; decide the number of runs in advance.
5. **Hiding the limits.** Show where the idea stops winning; it is the most useful figure in the paper.
6. **Blurring established and speculative.** Say which claims are measured, which are modelled and which are
   conjecture, as this module has done throughout.
:::

## Open problems to present

Choose one of these for your seminar presentation and project, or derive your own from the tables in
lessons 1 to 5.

| Problem | Status | First step |
|---|---|---|
| Predicting metastable failures from a model rather than by experiment | **Emerging** | Build the fluid model in the problem card above; compare against the miniature over a grid of configurations |
| Detecting gray failure from client observations | **Emerging** | Simulate replicas behind a load balancer, make one slow for 2% of requests, and design a detector from client-side latencies (exercise 6) |
| Handling fail-slow hardware in replicated storage | **Emerging** | Read Fail-Slow at Scale; simulate quorum reads with one slow replica, and compare waiting for the fastest majority with hedged requests |
| Goodput-optimal LLM serving under shifting workloads | **Emerging** | Lesson 1's open problems; start from its simulator |
| Fault-tolerant far memory at low overhead | **Emerging** | Lesson 2's open problems; start from Carbink |
| CTI-guided invariant inference for small protocols | **Emerging** | Lesson 3's open problems; start from its brute-force checker |
| Keep-alive under host memory pressure | **Emerging** | Lesson 4's open problems; start from its trace simulator |
| Carbon-aware scheduling with marginal intensity | **Emerging** | Lesson 5's open problems; start from its shifting miniature |
| Language models as systems operators | **Speculative** | Build a small benchmark of incident descriptions with known root causes from your own simulations (metastable, gray, fail-slow), and measure diagnosis accuracy against a simple rule-based baseline |
| Learned components that stay robust under workload shift | **Speculative** | Train a learned index on one key distribution, shift the distribution, and measure how fast lookups degrade compared with a B-tree; then design a fallback |

:::quiz Quick check
- q: "Which three ingredients define a metastable failure?"
  options: ["A trigger, a vulnerable state and a sustaining effect", "A bug, a crash and a restart", "High load, low memory and slow disks", "A timeout, a retry and a success"]
  answer: A
  solution: |
    1. Bronson and colleagues describe a system in a vulnerable state that a trigger pushes into overload, which a sustaining effect (such as retries) keeps going after the trigger is removed: **A**.
    2. B describes an ordinary crash; C lists resources, not dynamics; D describes normal retry behaviour.
- q: "In the miniature, why does useful work stay at zero after the spike ends when clients retry on timeout?"
  options: ["The server crashes", "The queue is full of abandoned requests that use all the capacity, so new requests time out and retry too", "The arrival rate stays at 160", "The timeout grows after the spike"]
  answer: B
  solution: |
    1. After the spike, the server serves requests in arrival order, but those at the head have already timed out; serving them is useless work.
    2. New requests wait behind them, time out and retry, adding still more queued work: **B**.
    3. A, C and D are not in the model: the server never stops, the load returns to 80, and the timeout is fixed.
- q: "Which practices make a prototype evaluation more convincing? Select all that apply."
  type: multi
  options: ["Comparing with a tuned state-of-the-art baseline", "Turning off each design idea in turn (ablation)", "Running each configuration once to save time", "Showing where the idea stops winning"]
  answer: [A, B, D]
  solution: |
    1. A, B and D are the baseline, ablation and sensitivity rules of this lesson.
    2. C hides run-to-run variation; differences of a few per cent may be noise.
- q: "Five runs each of a baseline and a prototype give a 95% bootstrap interval of [0.98, 1.12] for the speed-up. What should you conclude?"
  options: ["The prototype is 5% faster", "The data do not rule out no improvement; more runs or less noise are needed", "The prototype is slower", "The baseline is broken"]
  answer: B
  solution: |
    1. The interval contains 1.0, so a speed-up of zero is consistent with the data.
    2. You may report the point estimate with its interval, but you cannot claim an improvement: **B**.
:::

## Exercises

:::exercise [easy] A bootstrap interval
Write `bootstrap_ratio_ci(a, b, n_boot=5000, seed=0)` returning `(lo, hi)`, the 2.5th and 97.5th
percentiles of `mean(resample of b) / mean(resample of a)`, where each resample draws `len(x)` values with
replacement using `numpy.random.default_rng(seed)`. Then write `demonstrated(a, b)` returning `True` if the
interval lies entirely above 1.

```python starter
import numpy as np

def bootstrap_ratio_ci(a, b, n_boot=5000, seed=0):
    pass

def demonstrated(a, b):
    pass
```

```python tests
import numpy as np
a = [100.0] * 10
b = [110.0] * 10
lo, hi = bootstrap_ratio_ci(a, b)
assert abs(lo - 1.1) < 1e-9 and abs(hi - 1.1) < 1e-9, "no noise: a point"
assert demonstrated(a, b)
rng = np.random.default_rng(3)
x = rng.normal(100, 10, 5); y = rng.normal(101, 10, 5)
assert not demonstrated(x, y), "a 1% effect in 10% noise with 5 runs is not demonstrated"
x = rng.normal(100, 2, 50); y = rng.normal(110, 2, 50)
assert demonstrated(x, y)
```

:::solution
```python
import numpy as np

def bootstrap_ratio_ci(a, b, n_boot=5000, seed=0):
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a, float), np.asarray(b, float)
    ratios = [rng.choice(b, len(b)).mean() / rng.choice(a, len(a)).mean() for _ in range(n_boot)]
    lo, hi = np.percentile(ratios, [2.5, 97.5])
    return lo, hi

def demonstrated(a, b):
    lo, _ = bootstrap_ratio_ci(a, b)
    return lo > 1
```
Resampling imitates running the experiment again, so the spread of the resampled ratios estimates the
uncertainty in the measured ratio. With constant runs every resample gives the same ratio. With few, noisy
runs the interval is wide and a small true effect cannot be distinguished from none. The bootstrap is
approximate for very small samples; with five runs, treat its interval as a rough guide.
:::
:::

:::exercise [easy] How many runs?
For a measurement with run-to-run standard deviation `sigma`, the 95% confidence half-width of a mean of
`n` runs is about `1.96 * sigma / sqrt(n)`. Write `half_width(sigma, n)` and `runs_needed(sigma, target)`
returning the smallest integer `n` whose half-width is at most `target`.

```python starter
import math

def half_width(sigma, n):
    pass

def runs_needed(sigma, target):
    pass
```

```python tests
assert abs(half_width(6, 4) - 1.96 * 3) < 1e-12
assert runs_needed(6, 6) == 4
assert runs_needed(6, 3) == 16
assert runs_needed(6, 1) == 139
assert half_width(6, runs_needed(6, 2)) <= 2
assert half_width(6, runs_needed(6, 2) - 1) > 2
```

:::solution
```python
import math

def half_width(sigma, n):
    return 1.96 * sigma / math.sqrt(n)

def runs_needed(sigma, target):
    n = math.ceil((1.96 * sigma / target) ** 2)
    while half_width(sigma, n) > target:      # guard against rounding
        n += 1
    return n
```
Halving the interval needs four times the runs. To resolve a 1% difference in a system whose runs vary by
6%, you need well over a hundred runs per configuration, which is why reducing noise (fixed frequencies,
pinned cores, quiet machines) is often cheaper than adding runs.
:::
:::

:::exercise [medium] A retry budget
Using the lesson's model, write `simulate(retry_fraction, rate=80, capacity=100, timeout=5,
spike=(200, 230, 160), ticks=600, seed=0)` where `retry_fraction` is `None` (unlimited retries) or a number:
the retries admitted each tick are at most `int(retry_fraction * new)`, with `new` the number of new
requests that tick (excess retries are dropped). Return the array of useful completions per tick. Then write
`recovered(g, rate=80)` returning `True` if the mean useful completions over the last 150 ticks is at least
`0.9 * rate`.

```python starter
import numpy as np
from collections import deque

def simulate(retry_fraction, rate=80, capacity=100, timeout=5, spike=(200, 230, 160), ticks=600, seed=0):
    pass

def recovered(g, rate=80):
    pass
```

```python tests
assert not recovered(simulate(None)), "unlimited retries: metastable"
assert recovered(simulate(0.1)), "a 10% budget fits in the spare capacity"
assert recovered(simulate(0.0))
assert not recovered(simulate(0.5)), "a 50% budget exceeds the 20% spare capacity"
g = simulate(None, spike=(200, 203, 160))
assert recovered(g), "a short trigger is absorbed"
```

:::hint
Start from the lesson's code, which stores the queue as `[arrival tick, count]` pairs so that it stays fast
even when millions of requests pile up. Each tick: add new requests and `min(due, int(retry_fraction * new))`
retries (or all `due` when the fraction is `None`), serve up to `capacity` from the head of the queue
counting those served within the timeout, then schedule a retry for the next tick for each queued request
whose wait equals the timeout exactly.
:::

:::solution
```python
import numpy as np
from collections import deque

def simulate(retry_fraction, rate=80, capacity=100, timeout=5, spike=(200, 230, 160), ticks=600, seed=0):
    rng = np.random.default_rng(seed)
    queue, retries_due, useful = deque(), {}, []   # [arrival tick, count], oldest first
    for t in range(ticks):
        lam = spike[2] if spike[0] <= t < spike[1] else rate
        new = rng.poisson(lam)
        due = retries_due.pop(t, 0)
        if retry_fraction is not None:
            due = min(due, int(retry_fraction * new))
        if new + due:
            queue.append([t, new + due])
        served = good = 0
        while queue and served < capacity:
            arrived, n = queue[0]
            take = min(n, capacity - served)
            served += take
            good += take if t - arrived <= timeout else 0
            queue[0][1] -= take
            if queue[0][1] == 0:
                queue.popleft()
        expiring = sum(n for a, n in queue if a == t - timeout)
        retries_due[t + 1] = retries_due.get(t + 1, 0) + expiring
        useful.append(good)
    return np.array(useful)

def recovered(g, rate=80):
    return g[-150:].mean() >= 0.9 * rate
```
The budget works when new load plus the largest possible retry load fits under capacity: with 80 new
requests and 100 capacity there is 25% headroom relative to new load, so a 10% budget lets the backlog drain
while a 50% budget can sustain overload indefinitely once triggered. This gives a design rule (keep the retry
budget below the spare capacity) and a research question: real systems have many tiers, each retrying, so the
budgets multiply.
:::
:::

:::exercise [medium] Ablation table
A design has features `{"a", "b", "c"}`. You are given `perf(features)` taking a frozenset of enabled
features and returning a performance score. Write `leave_one_out(perf, features)` returning a dict mapping
each feature to `perf(all) - perf(all without it)`, and `add_one(perf, features)` mapping each feature to
`perf({feature}) - perf(empty set)`.

```python starter
def leave_one_out(perf, features):
    pass

def add_one(perf, features):
    pass
```

```python tests
def perf(f):
    score = 100
    if "a" in f: score += 10
    if "b" in f: score += 5
    if "b" in f and "c" in f: score += 20      # b and c only help together
    return score
feats = {"a", "b", "c"}
assert leave_one_out(perf, feats) == {"a": 10, "b": 25, "c": 20}
assert add_one(perf, feats) == {"a": 10, "b": 5, "c": 0}
```

:::hint
Use `frozenset(features)` for the full set and `frozenset(features - {x})` for the set without `x`.
:::

:::solution
```python
def leave_one_out(perf, features):
    full = frozenset(features)
    return {x: perf(full) - perf(frozenset(features - {x})) for x in features}

def add_one(perf, features):
    empty = frozenset()
    return {x: perf(frozenset({x})) - perf(empty) for x in features}
```
The two tables disagree because features interact: `c` adds nothing alone but 20 points when `b` is present.
Leave-one-out measures each feature's contribution in the full design; add-one measures it in isolation.
Reporting only one can mislead, so good papers report both, or the full table of combinations when there
are few features (here eight), and say which interactions matter.
:::
:::

:::exercise [hard] Detecting a gray failure
Replicas behind a load balancer all pass their health checks, but one may be partly broken. You get
client-observed latencies per replica: a dict mapping replica name to a list of latencies in milliseconds.
Write `gray_suspects(latencies, k=3.0)` returning the sorted list of replicas whose 99th-percentile latency
exceeds the median of all replicas' 99th percentiles by more than `k` times the **median absolute deviation**
(MAD) of those 99th percentiles. If the MAD is zero, use 1 ms instead.

```python starter
import numpy as np

def gray_suspects(latencies, k=3.0):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
def replica(slow_fraction=0.0):
    lat = rng.lognormal(np.log(20), 0.3, 5000)
    slow = rng.random(5000) < slow_fraction
    lat[slow] += 500
    return list(lat)
lat = {f"r{i}": replica() for i in range(10)}
assert gray_suspects(lat) == [], "healthy replicas: no suspects"
lat["r7"] = replica(0.02)                     # 2% of requests are 500 ms slower
assert gray_suspects(lat) == ["r7"], gray_suspects(lat)
assert np.median(lat["r7"]) < 25, "the median hides the failure"
lat["r3"] = replica(0.03)
assert gray_suspects(lat) == ["r3", "r7"]
```

:::hint
Compute `p99 = {name: np.percentile(v, 99)}`, then `m = np.median(list(p99.values()))` and
`mad = np.median([abs(x - m) for x in p99.values()])`. The median and MAD are robust: one or two broken
replicas barely move them, whereas a mean and standard deviation would be dragged towards the outliers.
:::

:::solution
```python
import numpy as np

def gray_suspects(latencies, k=3.0):
    p99 = {name: np.percentile(v, 99) for name, v in latencies.items()}
    values = list(p99.values())
    m = np.median(values)
    mad = np.median([abs(x - m) for x in values]) or 1.0
    return sorted(name for name, x in p99.items() if x - m > k * mad)
```
The broken replica's median latency is normal, so averages and health checks miss it; its tail is not,
because 2% of its requests are 500 ms slower. Comparing replicas *with each other* from the client's view is
differential observability in miniature: the detector sees what the application sees. Using robust
statistics keeps the threshold stable when more than one replica is broken. Open questions remain: how to
choose `k` to balance false alarms against missed failures, how to tell a slow replica from a replica that
happens to receive harder requests, and how to do this across thousands of components.
:::
:::

:::exercise [hard] Write a problem card
Choose one open problem from this module (any lesson). Write its problem card: trend or anomaly, assumption
broken, hypothesis, measurable claim with metric and baseline, cheapest test, and what result would change
your mind. Then list three related papers you would read first, by title, and the first milestone you would
reach in two weeks (about 300 words).

:::hint
Keep the hypothesis narrow enough to test in a term. If your cheapest test needs a cluster, find a smaller one
(a trace-driven simulation, a model, a single machine). Make sure some plausible result would refute you.
:::

:::solution
A model answer, for lesson 2's tiering problem.

**Anomaly.** Page-granularity tiering for CXL memory performs well on skewed key-value stores but poorly on
workloads with small, scattered hot objects.

**Assumption broken.** Tiering policies assume hotness is a property of pages; with small objects, hotness is
a property of objects and is diluted across pages.

**Hypothesis.** A runtime that periodically compacts hot objects onto dedicated pages lets an unmodified
page-level tiering policy keep the same fast-tier hit rate with substantially less fast memory.

**Measurable claim.** On a trace of object accesses with 64-byte objects and Zipf popularity, compaction
every N accesses reduces the fast memory needed for a 95% fast-tier hit rate by at least 2x against no
compaction, counting the cost of copying objects.

**Cheapest test.** A Python simulator: objects placed randomly in pages; an access trace; a TPP-like
promotion policy (lesson 2, exercise 5); a compaction step that moves the top objects by recent access count
into contiguous pages.

**What would change my mind.** If the hot set changes so quickly that compaction never catches up (the
benefit vanishes at realistic churn rates), or if copy costs exceed the savings.

**Reading.** *AIFM: High-Performance, Application-Integrated Far Memory*; *TPP: Transparent Page Placement for
CXL-Enabled Tiered-Memory*; *Software-Defined Far Memory in Warehouse-Scale Computers*.

**Two-week milestone.** The simulator reproducing hotness dilution (lesson 2's worked example) and the
TPP-like policy's fast-memory-versus-hit-rate curve without compaction, with five seeds per point.
:::
:::

## Reading list

* Butler W. Lampson, *Hints for Computer System Design*, SOSP 1983.
* Roy Levin and David D. Redell, *An Evaluation of the Ninth SOSP Submissions; or, How (and How Not) to
  Write a Good Systems Paper*, ACM SIGOPS Operating Systems Review, 1983.
* Torsten Hoefler and Roberto Belli, *Scientific Benchmarking of Parallel Computing Systems: Twelve Ways to
  Tell the Masses when Reporting Performance Results*, SC 2015.
* Peng Huang and colleagues, *Gray Failure: The Achilles' Heel of Cloud-Scale Systems*, HotOS 2017.
* Haryadi S. Gunawi and colleagues, *Fail-Slow at Scale: Evidence of Hardware Performance Faults in Large
  Production Systems*, FAST 2018.
* Tim Kraska, Alex Beutel, Ed H. Chi, Jeffrey Dean and Neoklis Polyzotis, *The Case for Learned Index
  Structures*, SIGMOD 2018.
* Erik van der Kouwe and colleagues, *SoK: Benchmarking Flaws in Systems Security*, IEEE EuroS&P 2019.
* Hongzi Mao and colleagues, *Learning Scheduling Algorithms for Data Processing Clusters*, SIGCOMM 2019.
* Nathan Bronson, Abutalib Aghayev, Aleksey Charapko and Timothy Zhu, *Metastable Failures in Distributed
  Systems*, HotOS 2021.
* Lexiang Huang and colleagues, *Metastable Failures in the Wild*, OSDI 2022.

:::summary
- Systems problems come from **changed assumptions**, **production anomalies** and **new capabilities**;
  write a **problem card** with a refutable hypothesis before writing code.
- **Metastable failures** need a trigger, a vulnerable state and a sustaining effect such as retries; retry
  budgets and dropping expired work restore recovery, and systems run close to capacity are the most
  vulnerable.
- **Gray failure**, **fail-slow hardware** and **silent corruption** are failures that health checks miss;
  detecting them needs comparisons from the client's view and robust statistics.
- A prototype evaluation needs strong **baselines**, **ablations**, **repetitions with intervals**, the right
  **metric** and a **sensitivity** study that shows where the idea stops winning.
- The output of a term project is a **workshop-style paper** that states clearly what is measured, modelled
  and speculative.
:::
