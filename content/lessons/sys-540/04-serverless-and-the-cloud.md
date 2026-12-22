---
title: "Serverless and the cloud"
minutes: 150
objectives:
  - "Explain the serverless model, its cost structure, and when it is cheaper than provisioned machines"
  - "Analyse cold starts: where their latency comes from and how microVMs, snapshots and keep-alive policies reduce them"
  - "Reproduce the keep-alive trade-off between cold starts and idle memory with a trace-driven simulation"
  - "Explain why state and communication are hard in serverless, and the designs that address them"
  - "Identify open problems in serverless and cloud systems, labelled by how settled they are"
---

Upload a function, and the cloud runs it whenever an event arrives: one invocation a day, or ten thousand
a second, with no servers to choose, patch or pay for while idle. That is the promise of **serverless**
computing, and for a large class of applications it has been kept. But anyone who has used it knows the
catch: sometimes a request that normally takes 20 ms takes two seconds, because no copy of the function
was running and one had to be started, a **cold start**. Keeping copies warm costs memory that someone
pays for. A characterisation study of a large production platform found that most applications are
invoked rarely, so the obvious fix, keeping everything warm, is enormously wasteful. This lesson reads
the papers that measured serverless in production, rebuilt its isolation layer, and attacked its weakest
points (cold starts, state and communication), reproduces the key keep-alive result in miniature, and
lists what is still open.

## The serverless model and its economics

In **Function-as-a-Service** (**FaaS**), the unit of deployment is a **function**: a piece of code with a
handler that the platform invokes on an **event** (an HTTP request, a file upload, a message, a timer).
The platform creates **instances** (sandboxes holding the function's code and runtime) on demand, routes
invocations to them, scales them from zero to thousands, and bills per invocation and per unit of
memory-time actually used (often in GB-seconds), not per provisioned machine. Instances are
**ephemeral**: they may be destroyed at any moment between invocations, so a function must keep any lasting
state in an external service.

Serverless is older than the name suggests as an idea (time-sharing billed by use), but its modern systems
literature begins with measurements and early uses. Eric Jonas, Qifan Pu, Shivaram Venkataraman, Ion Stoica
and Benjamin Recht's *Occupy the Cloud: Distributed Computing for the 99%* (SoCC 2017) introduced PyWren,
which ran data-parallel Python over thousands of functions; Sadjad Fouladi and colleagues' *Encoding, Fast
and Slow: Low-Latency Video Processing Using Thousands of Tiny Threads* (NSDI 2017) encoded video with
thousands of parallel functions. Both showed that functions give **burst parallelism**: thousands of cores
for a few seconds, without a cluster. Joseph M. Hellerstein and colleagues' *Serverless Computing: One Step
Forward, Two Steps Back* (CIDR 2019) then listed what the model got wrong for data-intensive work: functions
cannot address each other directly, so all communication goes through slow storage; they have limited
lifetimes; and they cannot use specialised hardware well. That critique set much of the research agenda
that followed (**Established** as the agenda; several of its complaints have since been partly addressed).

The economics are simple to model. A provisioned virtual machine costs the same whether busy or idle. A
function costs per request and per GB-second of execution. Serverless therefore wins at low or bursty
utilisation and loses at high, steady load.

:::example When is serverless cheaper?
**Problem.** A service handles requests of 100 ms at 1 GB memory. Illustrative prices: functions cost
0.20 dollars per million requests plus 0.0000167 dollars per GB-second; a small VM costs 0.04 dollars per
hour and can serve 20 requests per second. At what average request rate do the two cost the same per
month (730 hours)?

**Plan.** Compute serverless cost per request, VM cost per month, and solve for the rate.

**Solution.**

1. Cost per request: $0.2\times10^{-6} + 0.1 \times 1 \times 1.67\times10^{-5} = 1.87\times10^{-6}$ dollars.
2. VM per month: $0.04 \times 730 = 29.2$ dollars, for up to 20 requests per second.
3. Seconds per month: $730 \times 3600 = 2.628\times10^6$. Serverless cost at rate $r$:
   $r \times 2.628\times10^6 \times 1.87\times10^{-6} \approx 4.91\,r$ dollars.
4. Break-even: $4.91\,r = 29.2$, so $r \approx 5.9$ requests per second, about 30% of the VM's capacity.

```python run
per_request = 0.20e-6 + 0.1 * 1.0 * 0.0000167
seconds = 730 * 3600
vm_month, vm_capacity = 0.04 * 730, 20
for rate in [0.1, 1, 5, 5.95, 10, 20]:
    faas = rate * seconds * per_request
    vms = -(-rate // vm_capacity) * vm_month if rate > 0 else 0     # whole VMs needed
    print(f"{rate:6.2f} req/s: serverless {faas:7.2f} $/month, VMs {vms:6.2f} $/month")
print(f"break-even utilisation of one VM: {vm_month / (seconds * per_request) / vm_capacity:.0%}")
```

**Check.** Below about 30% average utilisation the function is cheaper; above it the VM is. Two
real-world corrections push in opposite directions: real VM fleets run well below full utilisation to
absorb peaks (favouring serverless), while a steady high-volume service can buy discounted reserved
capacity (favouring VMs). The prices here are illustrative; the shape of the comparison is the point.
:::

## Inside the sandbox: isolation and cold starts

A serverless platform runs code from many customers on the same machines, so each instance needs strong
isolation, and it must start in milliseconds. Containers start fast but share the host kernel, a large
attack surface; virtual machines isolate well but traditionally boot slowly and use much memory. Liang
Wang, Mengyuan Li, Yinqian Zhang, Thomas Ristenpart and Michael Swift's *Peeking Behind the Curtains of
Serverless Platforms* (USENIX ATC 2018) measured production platforms from the outside and documented cold
starts of hundreds of milliseconds to seconds, and instance placement that sometimes co-located
customers in ways that raised performance and security concerns.

Alexandru Agache and colleagues' *Firecracker: Lightweight Virtualization for Serverless Applications*
(NSDI 2020) resolved the isolation dilemma with a **microVM**: a minimal virtual machine monitor, written
in Rust, that emulates only a handful of devices, boots a guest kernel in around 125 ms, and costs only a
few megabytes of memory per instance, so thousands of microVMs fit on one host (**Established**: it runs a
major production serverless platform). You saw the virtualisation ideas behind it in sys-440 lesson 4; the
new idea is to strip the monitor down to what a function needs.

Boot is only part of a cold start. A full cold start, roughly in order:

| Stage | What happens | Typical attack |
|---|---|---|
| Placement | choose a host with free capacity | keep warm pools of empty sandboxes |
| Sandbox creation | start a microVM or container | minimal monitors (Firecracker), pre-created sandboxes |
| Runtime start | boot the language runtime (a Python or Java virtual machine) | **snapshots**: restore an initialised image |
| Code and library loading | fetch the code package, import libraries | caching, lazy loading |
| Application initialisation | the function's own setup (connections, models) | snapshots after initialisation |

Edward Oakes and colleagues' *SOCK: Rapid Task Provisioning with Serverless-Optimized Containers* (USENIX
ATC 2018) found that importing Python libraries dominated many cold starts, and cached pre-imported
runtimes to fork from. Dong Du and colleagues' *Catalyzer: Sub-millisecond Startup for Serverless Computing
with Initialization-less Booting* (ASPLOS 2020) restored instances from checkpoints of already-initialised
sandboxes. Dmitrii Ustiugov, Plamen Petrov, Marios Kogias, Edouard Bugnion and Boris Grot's *Benchmarking,
Analysis, and Optimization of Serverless Function Snapshots* (ASPLOS 2021) found that restoring a snapshot
is slowed by page faults that load memory one page at a time, and that functions touch a small, stable set
of pages on each invocation; their system, REAP, records that working set and prefetches it in one read.
Snapshots are now widely deployed (**Established**); their subtle cost is that every instance restored from
one snapshot starts with identical memory, including any random-number state, which must be refreshed
after restore (**Established** as a known pitfall).

## Keep-alive: the cold-start versus memory trade-off

The cheapest cold start is the one that never happens. After an invocation, the platform can keep the
instance **warm** for a while, so that the next invocation reuses it. Keeping it costs memory that cannot
be sold to anyone else. Most platforms used a **fixed keep-alive** window, commonly about 10 minutes.

Mohammad Shahrad and colleagues' *Serverless in the Wild: Characterizing and Optimizing the Serverless
Workload at a Large Cloud Provider* (USENIX ATC 2020) analysed two weeks of invocations of a production
FaaS platform and released the data as the Azure Functions Trace 2019 dataset. They found invocation rates
spanning about eight orders of magnitude across applications, with most applications invoked rarely, and a
large share triggered by **timers**, so highly periodic. A fixed window is wrong for both: rarely invoked
applications are always cold, and an application invoked every 30 minutes is kept warm for 10 minutes
for nothing and then starts cold anyway.

Their **hybrid histogram policy** learns each application's distribution of **idle times** (gaps between
invocations). After an invocation it unloads the instance, **pre-warms** it shortly before the 5th
percentile of the idle-time distribution, and keeps it until about the 99th percentile. A periodic
application is then loaded just before it is needed and not otherwise. When the histogram is not yet
representative it falls back to a fixed window (the paper also uses a time-series forecast for very long
idle times). The miniature reproduces the comparison on a synthetic week of applications, half of them
timer-triggered and half triggered by random events, with mean idle times from 3 minutes to 2 days.

```python run
import numpy as np

rng = np.random.default_rng(0)
DAY = 24 * 60.0                                   # minutes
HORIZON = 7 * DAY

def make_apps(n=200):
    apps = []
    for _ in range(n):
        mean_gap = 10 ** rng.uniform(0.5, 3.5)    # about 3 minutes to 2 days
        if rng.random() < 0.5:                    # timer-triggered: periodic with small jitter
            k = int(HORIZON / mean_gap)
            t = np.arange(1, k + 1) * mean_gap + rng.normal(0, 0.02 * mean_gap, k)
        else:                                     # event-triggered: Poisson arrivals
            t = np.cumsum(rng.exponential(mean_gap, int(2 * HORIZON / mean_gap) + 5))
        t = np.sort(t[(t > 0) & (t < HORIZON)])
        if len(t) >= 2:
            apps.append(t)
    return apps

def fixed(gaps, keep):
    """Keep the instance for `keep` minutes after each invocation."""
    return gaps <= keep, np.minimum(gaps, keep).sum()

def hybrid(gaps, fallback=10.0, min_samples=5, margin=0.1):
    """Pre-warm at the 5th percentile of past idle times, keep until the 99th (with margins)."""
    warm, idle_memory = np.zeros(len(gaps), bool), 0.0
    lo, hi = 0.0, fallback
    for k, g in enumerate(gaps):
        if k == min_samples or (k > min_samples and k % 25 == 0):
            lo = np.percentile(gaps[:k], 5) * (1 - margin)
            hi = np.percentile(gaps[:k], 99) * (1 + margin)
        warm[k] = lo <= g <= hi
        idle_memory += max(0.0, min(g, hi) - lo)  # minutes loaded but idle
    return warm, idle_memory

apps = make_apps()
print(f"{len(apps)} apps, {sum(len(a) for a in apps):,} invocations in a week\n")
policies = [(f"fixed {k} min", (lambda k: lambda g: fixed(g, k))(k)) for k in [10, 20, 60, 240]]
policies.append(("hybrid histogram", hybrid))
print(f"{'policy':17} {'cold starts':>11} {'p75 app cold %':>15} {'idle instances':>15}")
for name, policy in policies:
    per_app, cold, total, idle = [], 0, 0, 0.0
    for t in apps:
        warm, wasted = policy(np.diff(t))
        c = 1 + (~warm).sum()                     # the first invocation is always cold
        per_app.append(100 * c / len(t)); cold += c; total += len(t); idle += wasted
    print(f"{name:17} {cold / total:11.1%} {np.percentile(per_app, 75):15.1f} {idle / HORIZON:15.1f}")
```

The "idle instances" column is the average number of instances held in memory doing nothing, the cost of
the policy. Fixed windows trace out a trade-off: longer windows mean fewer cold starts and more idle
memory. The hybrid policy lands below that curve, with fewer cold starts than a 60-minute window at about
two-thirds of its idle memory, and it cuts the cold-start rate of the typical (75th-percentile)
application, which every fixed window under four hours leaves at 100%. This is the shape of the paper's
main result, which reported fewer cold starts than a fixed 10-minute policy with less memory wasted
(**Established** for the trace studied; how well it generalises to other platforms is less clear).

:::example Reading the cold-start tail
**Problem.** A function runs in 20 ms warm. A cold start adds 800 ms. Under a fixed 10-minute window, 5% of
invocations are cold. What are the mean and the 99th-percentile latency? What changes if snapshots cut the
cold-start penalty to 80 ms?

**Plan.** Latency is a mixture: 95% at 20 ms and 5% at 820 ms. The mean is the weighted average; the 99th
percentile falls inside the cold group whenever more than 1% of requests are cold.

**Solution.**

1. Mean: $0.95 \times 20 + 0.05 \times 820 = 60$ ms, three times the warm latency.
2. p99: since 5% of requests are cold, the slowest 1% are all cold, so p99 = 820 ms.
3. With snapshots: mean $0.95 \times 20 + 0.05 \times 100 = 24$ ms, p99 = 100 ms.

```python run
import numpy as np
rng = np.random.default_rng(0)
for penalty in [800, 80]:
    cold = rng.random(200000) < 0.05
    latency = 20 + penalty * cold
    print(f"cold penalty {penalty:3d} ms: mean {latency.mean():5.1f} ms, p50 {np.percentile(latency, 50):5.0f} ms, "
          f"p99 {np.percentile(latency, 99):5.0f} ms")
```

**Check.** The median never sees cold starts, while the p99 is entirely cold starts. That is why serverless
latency claims must report tails, and why both lines of attack matter: keep-alive policies reduce *how
often* cold starts happen, and snapshots reduce *how much* each one costs. When cold starts are more frequent
than the percentile you care about, only the second helps that percentile.
:::

## State and communication: the hard part

Functions are stateless and cannot be addressed directly, so state lives elsewhere and communication goes
through storage. For a web request that reads a database, that is fine. For data analytics, where
workers exchange intermediate data, it is the central problem. In a **shuffle** with $N$ workers, each
writes $N$ partitions and reads $N$, so $N^2$ objects pass through storage. Qifan Pu, Shivaram Venkataraman
and Ion Stoica's *Shuffling, Fast and Slow: Scalable Analytics on Serverless Infrastructure* (NSDI 2019)
showed the resulting trade-off: cheap object storage has high per-request latency and request-rate limits,
fast in-memory storage is expensive, and the best design mixes them. You will model this trade-off in an
exercise.

Several systems now give functions better state:

* **Ephemeral storage** sized for serverless jobs: Ana Klimovic and colleagues' *Pocket: Elastic Ephemeral
  Storage for Serverless Analytics* (OSDI 2018) right-sizes a storage cluster for each job's throughput and
  capacity needs.
* **Stateful functions with caches**: Vikram Sreekanti and colleagues' *Cloudburst: Stateful
  Functions-as-a-Service* (Proceedings of the VLDB Endowment, 2020) puts a cache next to each function
  executor, kept consistent with an autoscaling key-value store.
* **Shared logs**: Zhipeng Jia and Emmett Witchel's *Boki: Stateful Serverless Computing with Shared Logs*
  (SOSP 2021) gives functions a fast shared log as the basis for durable workflows, transactions and
  message queues.
* **Exactly-once workflows**: Haoran Zhang and colleagues' *Fault-tolerant and Transactional Stateful
  Serverless Workflows* (OSDI 2020) (the Beldi system) logs each step's effects so that a workflow of
  functions survives crashes and retries without repeating side effects.
* **Lighter isolation for shared state**: Simon Shillaker and Peter Pietzuch's *Faasm: Lightweight Isolation
  for Efficient Stateful Serverless Computing* (USENIX ATC 2020) runs functions as WebAssembly modules that
  can share memory regions safely within one process.

These are **Emerging**: each shows large gains in its setting, and pieces have entered products (durable
function workflows are now common), but there is no consensus design for state in serverless.

## Beyond functions: the cloud as a computer

Serverless is one point in a broader shift: from renting machines to buying outcomes. Two directions are
active. **Sky computing** (Ion Stoica and Scott Shenker, *From Cloud Computing to Sky Computing*, HotOS 2021)
argues for a layer above individual clouds that places each job wherever it is cheapest or fastest; Zongheng
Yang and colleagues' *SkyPilot: An Intercloud Broker for Sky Computing* (NSDI 2023) built one for batch and ML
jobs, chasing scarce accelerators and cheap **spot** capacity (spare capacity sold cheaply but revocable at
short notice) across regions and providers (**Emerging**). And providers increasingly sell **harvested**
resources: Pradeep Ambati and colleagues' *Providing SLOs for Resource-Harvesting VMs in Cloud Platforms*
(OSDI 2020) offered virtual machines that grow and shrink with a server's idle cores, which is
serverless-style elasticity applied to whole VMs. Serverless for GPUs and model inference is a frontier of
its own: model weights make cold starts of tens of seconds, so the snapshot, keep-alive and placement ideas
above must be rethought for gigabyte-scale state (**Speculative** as a settled design).

:::warning Common mistakes
1. **Reporting median latency for serverless.** Cold starts live in the tail; report p99 and the cold-start
   rate.
2. **Comparing costs at the wrong utilisation.** Serverless versus VMs depends on average utilisation and
   burstiness; one operating point proves nothing.
3. **Treating keep-alive as free.** Every warm idle instance holds memory; a keep-alive policy must be
   judged on both axes, cold starts and idle memory.
4. **Assuming instances persist.** Local files and in-memory caches may vanish between invocations;
   correctness must not depend on them.
5. **Forgetting duplicate execution.** Platforms retry failed invocations, so functions with side effects
   need idempotence or exactly-once machinery.
6. **Ignoring snapshot uniqueness.** Instances restored from one snapshot share random seeds and
   identifiers unless they are refreshed after restore.
:::

## Open problems

| Open problem | Status | Lead |
|---|---|---|
| Keep-alive and pre-warming under memory pressure, across many applications at once | **Emerging** | Extend the miniature with a host memory limit and an eviction policy; replay the Azure Functions Trace 2019 dataset; compare the hybrid policy with a policy that treats keep-alive as caching with variable object costs (read about the Greedy-Dual family of cache algorithms) |
| Cold starts for large models | **Speculative** | Model loading time from storage bandwidth and model size; design and simulate a placement policy that routes requests to hosts already holding the weights, and measure the cold-start rate against GPU memory held idle |
| Efficient data exchange between functions | **Emerging** | Reproduce the shuffle trade-off from the NSDI 2019 paper with the exercise model below, then add a direct function-to-function transfer path and find when it wins |
| Exactly-once semantics at low cost | **Emerging** | Read Beldi and Boki; implement a toy workflow engine in Python with a log, inject crashes at every step, and check that side effects happen exactly once |
| Carbon- and cost-aware placement across regions and clouds | **Speculative** | Combine SkyPilot's broker idea with the carbon-aware scheduling of the next lesson; simulate batch jobs choosing among regions with different prices and carbon intensity |
| Security of dense multi-tenancy | **Emerging** | Read the Firecracker paper's threat model; survey which side channels remain between microVMs on one host, and measure cache-timing interference between two co-located processes in a simple experiment |

:::quiz Quick check
- q: "A function is billed per request and per GB-second; a VM has a fixed monthly price up to its capacity. Which statement is right?"
  options: ["Serverless is always cheaper because there are no idle costs", "There is a break-even utilisation below which serverless is cheaper and above which the VM is cheaper", "The VM is always cheaper because it is billed monthly", "The two cost the same at every load"]
  answer: B
  solution: |
    1. Serverless cost grows linearly with the request rate; the VM costs a fixed amount up to its capacity.
    2. The lines cross at a break-even rate, so serverless wins at low utilisation and the VM at high: **B**.
    3. A and C each describe only one side of the crossing; D is false because one cost depends on load and the other does not.
- q: "5% of invocations are cold starts adding 800 ms to a 20 ms function. What is the 99th-percentile latency?"
  options: ["20 ms", "60 ms", "820 ms", "800 ms"]
  answer: C
  solution: |
    1. The slowest 5% of requests are cold, at $20 + 800 = 820$ ms.
    2. The 99th percentile lies inside that slowest 5%, so it is **820 ms**, C.
    3. B is the mean; A is the median; D forgets the 20 ms of execution.
- q: "Why does a fixed 10-minute keep-alive handle a timer-triggered function that runs every 30 minutes badly?"
  options: ["It keeps the instance warm for 10 minutes for nothing and the next invocation is still cold", "It evicts the instance during execution", "It starts the instance too early", "It causes duplicate invocations"]
  answer: A
  solution: |
    1. After each run the instance idles for 10 minutes, then is evicted; the next run comes 20 minutes later and starts cold.
    2. So the policy pays the memory cost and still gets every cold start: **A**.
    3. A histogram policy would unload immediately and pre-warm just before the 30-minute mark.
- q: "Which techniques reduce the latency of each cold start, rather than how often cold starts happen? Select all that apply."
  type: multi
  options: ["Restoring from a snapshot of an initialised instance", "Prefetching a recorded working set when restoring (REAP)", "A longer keep-alive window", "Minimal virtual machine monitors such as Firecracker"]
  answer: [A, B, D]
  solution: |
    1. A, B and D all make starting an instance faster.
    2. C keeps instances warm longer, which reduces the *number* of cold starts, not their cost.
:::

## Exercises

:::exercise [easy] Serverless or VM?
Write `faas_monthly(rate, duration_s, memory_gb, per_million=0.20, per_gb_s=0.0000167)` returning the
monthly cost (730 hours) at an average `rate` of requests per second, and `break_even_rate(vm_monthly,
duration_s, memory_gb)` returning the rate at which `faas_monthly` equals `vm_monthly` (with the default
prices).

```python starter
def faas_monthly(rate, duration_s, memory_gb, per_million=0.20, per_gb_s=0.0000167):
    pass

def break_even_rate(vm_monthly, duration_s, memory_gb):
    pass
```

```python tests
per_req = 0.2e-6 + 0.1 * 1.67e-5
assert abs(faas_monthly(1, 0.1, 1.0) - 730 * 3600 * per_req) < 1e-9
assert faas_monthly(0, 0.1, 1.0) == 0
r = break_even_rate(29.2, 0.1, 1.0)
assert abs(r - 29.2 / (730 * 3600 * per_req)) < 1e-9
assert 5.8 < r < 6.0
assert break_even_rate(29.2, 0.2, 1.0) < r, "longer functions break even sooner"
```

:::solution
```python
def faas_monthly(rate, duration_s, memory_gb, per_million=0.20, per_gb_s=0.0000167):
    per_request = per_million / 1e6 + duration_s * memory_gb * per_gb_s
    return rate * 730 * 3600 * per_request

def break_even_rate(vm_monthly, duration_s, memory_gb):
    return vm_monthly / faas_monthly(1, duration_s, memory_gb)
```
Serverless cost is linear in the rate, so the break-even rate is the VM's monthly cost divided by the
serverless cost of one request per second for a month. Doubling the duration doubles the compute part of
each request's price and roughly halves the break-even rate.
:::
:::

:::exercise [easy] Mixture latency
Write `mean_latency(p_cold, warm_ms, penalty_ms)` and `percentile_latency(p_cold, warm_ms, penalty_ms, q)`
returning the `q`-th percentile (0 to 100) of a latency that is `warm_ms` with probability `1 - p_cold` and
`warm_ms + penalty_ms` otherwise. Take the percentile as cold when the fraction of requests faster than it,
`q / 100`, exceeds `1 - p_cold`.

```python starter
def mean_latency(p_cold, warm_ms, penalty_ms):
    pass

def percentile_latency(p_cold, warm_ms, penalty_ms, q):
    pass
```

```python tests
assert abs(mean_latency(0.05, 20, 800) - 60) < 1e-9
assert percentile_latency(0.05, 20, 800, 99) == 820
assert percentile_latency(0.05, 20, 800, 50) == 20
assert percentile_latency(0.005, 20, 800, 99) == 20, "fewer than 1% cold: p99 is warm"
assert percentile_latency(0.02, 20, 80, 99) == 100
```

:::solution
```python
def mean_latency(p_cold, warm_ms, penalty_ms):
    return warm_ms + p_cold * penalty_ms

def percentile_latency(p_cold, warm_ms, penalty_ms, q):
    if q / 100 > 1 - p_cold:
        return warm_ms + penalty_ms
    return warm_ms
```
A two-point mixture has a step-shaped distribution: every percentile below $1 - p_{\text{cold}}$ is the
warm latency and every percentile above it is the cold one. That is why a small change in the cold-start
rate, from 0.5% to 2%, can move p99 from 20 ms to the full cold latency while barely moving the mean.
:::
:::

:::exercise [medium] Simulating a fixed keep-alive
Write `fixed_keepalive(times, keep)` that takes a sorted list of invocation times (minutes) of one
application and a keep-alive window, and returns `(cold_starts, idle_minutes)`. The first invocation is
always cold. An invocation is warm if the gap since the previous one is at most `keep`. After each
invocation except the last, the instance idles for `min(gap, keep)` minutes. Ignore execution time.

```python starter
def fixed_keepalive(times, keep):
    pass
```

```python tests
assert fixed_keepalive([0, 5, 30, 35], 10) == (2, 5 + 10 + 5)
assert fixed_keepalive([0], 10) == (1, 0)
assert fixed_keepalive([0, 30, 60, 90], 10) == (4, 30), "periodic every 30 min: always cold"
assert fixed_keepalive([0, 30, 60, 90], 30) == (1, 90)
c1, i1 = fixed_keepalive(list(range(0, 600, 7)), 5)
c2, i2 = fixed_keepalive(list(range(0, 600, 7)), 10)
assert c2 < c1 and i2 > i1
```

:::hint
Loop over consecutive pairs with `zip(times, times[1:])`. Count a cold start when the gap exceeds `keep`,
and add `min(gap, keep)` to the idle time either way.
:::

:::solution
```python
def fixed_keepalive(times, keep):
    cold, idle = 1, 0.0
    for a, b in zip(times, times[1:]):
        gap = b - a
        if gap > keep:
            cold += 1
        idle += min(gap, keep)
    return cold, idle
```
In the periodic test the 10-minute window idles 10 minutes after each of the first three runs, 30 minutes
of memory wasted, and every run is still cold. A 30-minute window makes every run after the first warm but
idles for the whole gap each time. A policy that knew the period would pre-warm just before each run and
idle almost not at all, which is the hybrid policy's idea.
:::
:::

:::exercise [medium] The histogram policy
Write `windows(history, lo_pct=5, hi_pct=99, margin=0.1)` returning `(prewarm, keep_until)`: the `lo_pct`
percentile of the idle-time history times `1 - margin`, and the `hi_pct` percentile times `1 + margin`
(use `numpy.percentile`). Then write `evaluate(gaps, prewarm, keep_until)` returning
`(warm_count, idle_minutes)`: a gap is warm if `prewarm <= gap <= keep_until`, and the instance is idle in
memory from `prewarm` until `min(gap, keep_until)` (zero if the gap is shorter than `prewarm`).

```python starter
import numpy as np

def windows(history, lo_pct=5, hi_pct=99, margin=0.1):
    pass

def evaluate(gaps, prewarm, keep_until):
    pass
```

```python tests
import numpy as np
lo, hi = windows([30] * 20)
assert abs(lo - 27) < 1e-9 and abs(hi - 33) < 1e-9
w, idle = evaluate([30, 30, 30], lo, hi)
assert w == 3 and abs(idle - 9) < 1e-9, "periodic: always warm, 3 minutes idle each"
w, idle = evaluate([10, 50], 27, 33)
assert w == 0 and abs(idle - 6) < 1e-9, "early arrival is cold with no idle time; late one idles the full window"
rng = np.random.default_rng(0)
h = rng.exponential(20, 500)
lo, hi = windows(h)
assert lo < 2 and hi > 80, "a Poisson app gets a wide window"
```

:::hint
For `evaluate`, the idle time for one gap is `max(0, min(gap, keep_until) - prewarm)`.
:::

:::solution
```python
import numpy as np

def windows(history, lo_pct=5, hi_pct=99, margin=0.1):
    prewarm = np.percentile(history, lo_pct) * (1 - margin)
    keep_until = np.percentile(history, hi_pct) * (1 + margin)
    return prewarm, keep_until

def evaluate(gaps, prewarm, keep_until):
    warm = sum(1 for g in gaps if prewarm <= g <= keep_until)
    idle = sum(max(0.0, min(g, keep_until) - prewarm) for g in gaps)
    return warm, idle
```
For a periodic application the window is narrow, from 27 to 33 minutes, so the instance is loaded for only
a few minutes per period and is always warm. For a Poisson application with mean gap 20 minutes, idle
times are spread from near zero to about 90 minutes, so the window is wide and the policy behaves like a
long fixed keep-alive. The policy adapts to how predictable each application is, which a single fixed
window cannot.
:::
:::

:::exercise [hard] Shuffling through storage
A serverless sort uses `n` workers to shuffle `data_gb` gigabytes through object storage. Each worker writes
`n` partitions and reads `n` partitions, so there are `2 * n * n` requests in total. Model the shuffle time
as the larger of two limits: per-worker bandwidth, `2 * data_gb / n / worker_gbps` seconds (each worker
writes and reads its share), and the storage's request-rate limit, `2 * n * n / max_rps` seconds. The
request cost is `2 * n * n * price_per_request`. Write `shuffle_time(n, data_gb, worker_gbps, max_rps)`,
`shuffle_cost(n, price_per_request)` and `best_workers(data_gb, worker_gbps, max_rps, candidates)`
returning the candidate with the smallest time (smallest `n` on ties).

```python starter
def shuffle_time(n, data_gb, worker_gbps, max_rps):
    pass

def shuffle_cost(n, price_per_request):
    pass

def best_workers(data_gb, worker_gbps, max_rps, candidates):
    pass
```

```python tests
assert abs(shuffle_time(10, 100, 0.1, 3500) - max(2 * 100 / 10 / 0.1, 200 / 3500)) < 1e-9
assert abs(shuffle_cost(100, 5e-6) - 0.1) < 1e-12
cands = [10, 50, 100, 200, 400, 800, 1600]
b = best_workers(100, 0.1, 3500, cands)
assert b == 100, b
assert shuffle_time(400, 100, 0.1, 3500) > shuffle_time(100, 100, 0.1, 3500), "too many workers hit the request limit"
assert best_workers(100, 0.1, 1e9, cands) == 1600, "with unlimited request rate, more workers always help"
```

:::hint
Bandwidth time falls like $1/n$ and request time grows like $n^2$, so the best $n$ is near where they are
equal: $2D/(n b) = 2n^2/R$, giving $n = (DR/b)^{1/3}$. Use `min` with a key of `(time, n)`.
:::

:::solution
```python
def shuffle_time(n, data_gb, worker_gbps, max_rps):
    bandwidth = 2 * data_gb / n / worker_gbps
    requests = 2 * n * n / max_rps
    return max(bandwidth, requests)

def shuffle_cost(n, price_per_request):
    return 2 * n * n * price_per_request

def best_workers(data_gb, worker_gbps, max_rps, candidates):
    return min(candidates, key=lambda n: (shuffle_time(n, data_gb, worker_gbps, max_rps), n))
```
With 100 GB, 0.1 GB/s per worker and 3,500 requests per second, the two limits are equal at
$n = (100 \times 3500 / 0.1)^{1/3} \approx 152$. Below that, bandwidth dominates: 100 workers take
$\max(20, 5.7) = 20$ s. Above it, the request limit dominates and grows quadratically: 200 workers take
$\max(10, 22.9) = 22.9$ s and 400 take about 91 s. So the best candidate is 100, the one just below the
crossover. Requests also cost money in proportion to $n^2$, so the cost-optimal choice is even smaller.
This is the core of the NSDI 2019 shuffle analysis: object storage's per-request limits make serverless
shuffles stop scaling, and a small amount of fast (more expensive) storage for the many small requests
moves the crossover.
:::
:::

:::exercise [hard] When to leave serverless
A start-up runs its API on functions. Traffic has grown to a steady 300 requests per second during the day
and 50 at night, with p99 latency complaints during deploys. The team proposes moving everything to a
fleet of provisioned VMs. Write the analysis you would do before deciding: what you would measure, what
you would model, which hybrid designs you would consider, and what would make you choose each option
(about 250 words).

:::hint
Separate cost (utilisation and burstiness), latency (cold starts, especially after deploys, which
invalidate warm instances), and operations (who scales and patches). Hybrids are common: provisioned
concurrency, or VMs for the base load and functions for bursts.
:::

:::solution
A model answer.

**Measure.** The request rate over several weeks at one-minute resolution (base load, peaks, burstiness);
the distribution of function durations and memory; the cold-start rate and its latency contribution,
separately for normal operation and for the minutes after each deploy (a deploy replaces every warm
instance, so it causes a burst of cold starts); and the current monthly bill broken into request and
compute charges.

**Model.** Cost against utilisation as in this lesson: price the base load (50 req/s) and the daytime level
(300 req/s) on VMs sized for the peak plus headroom, and compare with the serverless bill. Model p99 latency
under each design with the mixture model, using the measured cold-start rate.

**Hybrids.** (1) Keep functions but buy provisioned (pre-warmed) concurrency for the base load, and roll
deploys gradually so that new instances warm before old ones retire. (2) VMs or containers for the steady
base load, functions for bursts above it. (3) Full migration to an autoscaled VM or container fleet.

**Decision.** If the p99 problem is deploy-time cold starts, fix deploys first; it is cheaper than a
migration. Choose the base-load hybrid if steady traffic dominates the bill (utilisation of the base would
be well above the break-even point). Choose full migration only if the cost gap is large and the team can
absorb the operational load of capacity planning and patching, which is the cost serverless was hiding.
:::
:::

## Reading list

* Eric Jonas, Qifan Pu, Shivaram Venkataraman, Ion Stoica and Benjamin Recht, *Occupy the Cloud:
  Distributed Computing for the 99%*, SoCC 2017.
* Sadjad Fouladi and colleagues, *Encoding, Fast and Slow: Low-Latency Video Processing Using Thousands of
  Tiny Threads*, NSDI 2017.
* Liang Wang and colleagues, *Peeking Behind the Curtains of Serverless Platforms*, USENIX ATC 2018.
* Edward Oakes and colleagues, *SOCK: Rapid Task Provisioning with Serverless-Optimized Containers*, USENIX
  ATC 2018.
* Joseph M. Hellerstein and colleagues, *Serverless Computing: One Step Forward, Two Steps Back*, CIDR 2019.
* Qifan Pu, Shivaram Venkataraman and Ion Stoica, *Shuffling, Fast and Slow: Scalable Analytics on
  Serverless Infrastructure*, NSDI 2019.
* Alexandru Agache and colleagues, *Firecracker: Lightweight Virtualization for Serverless Applications*,
  NSDI 2020.
* Mohammad Shahrad and colleagues, *Serverless in the Wild: Characterizing and Optimizing the Serverless
  Workload at a Large Cloud Provider*, USENIX ATC 2020.
* Haoran Zhang and colleagues, *Fault-tolerant and Transactional Stateful Serverless Workflows*, OSDI 2020.
* Dmitrii Ustiugov and colleagues, *Benchmarking, Analysis, and Optimization of Serverless Function
  Snapshots*, ASPLOS 2021.
* Zhipeng Jia and Emmett Witchel, *Boki: Stateful Serverless Computing with Shared Logs*, SOSP 2021.
* Ion Stoica and Scott Shenker, *From Cloud Computing to Sky Computing*, HotOS 2021; Zongheng Yang and
  colleagues, *SkyPilot*, NSDI 2023.

:::summary
- **Serverless** (FaaS) bills per use and scales from zero; it is cheaper than provisioned machines below
  a **break-even utilisation**, and it offers burst parallelism.
- **Cold starts** combine sandbox creation, runtime start, loading and initialisation; **microVMs**
  (Firecracker) and **snapshots** (Catalyzer, REAP) cut their cost.
- **Keep-alive** trades cold starts against idle memory; learning each application's idle-time
  distribution (the hybrid histogram policy) beats any fixed window on both axes.
- Cold starts live in the **tail**: the median hides them, p99 is made of them.
- **State and communication** remain the hard part: shuffles through storage cost $O(N^2)$ requests, and
  ephemeral stores, caches, shared logs and logged workflows each fix part of the problem.
- Open: memory-aware keep-alive at scale, cold starts for large models, efficient data exchange, cheap
  exactly-once semantics and carbon-aware placement.
:::
