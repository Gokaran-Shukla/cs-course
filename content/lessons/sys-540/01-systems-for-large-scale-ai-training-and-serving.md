---
title: "Systems for large-scale AI training and serving"
minutes: 150
objectives:
  - "Explain why prefill and decode interfere, and evaluate chunked prefill and prefill/decode disaggregation by goodput under latency targets"
  - "Derive and simulate the speed-up of speculative decoding and choose its draft length"
  - "Size checkpoint intervals for training runs on tens of thousands of accelerators using cluster failure rates and Young's formula"
  - "Reason about mixture-of-experts routing, capacity and prefix caching as systems problems"
  - "Separate established results from emerging and speculative claims, and turn an open problem into a first experiment"
---

In sys-440 you met the systems that made modern machine learning possible: the roofline, ring
all-reduce, pipelines, ZeRO, continuous batching and PagedAttention. Those ideas are now
textbook material. The frontier has moved to questions they leave open. A chatbot user cares about
two different delays, how long until the first word appears and how fast the rest streams, and
one server cannot easily make both small at once. A training run on sixteen thousand accelerators
is interrupted every few hours, so how often should it save its state? A model can be made to
generate several tokens per expensive step by letting a small model guess, but how many guesses
pay? This lesson reads the 2023 to 2025 papers that answer these questions, reproduces each key
result in a runnable miniature, and ends with open problems you could start on next week.

:::note How this module labels claims
Frontier material mixes solid results with hopeful ones. Throughout sys-540 every claim that matters
is labelled. **Established**: replicated by several groups, deployed in production systems, or proved.
**Emerging**: strong published evidence from a few papers, not yet settled. **Speculative**: plausible
directions with little evidence yet; good places for research, bad places for confident statements.
:::

## Two phases, two bottlenecks: prefill versus decode

Serving a large language model request has two phases. In **prefill** the model reads the whole
prompt at once: every prompt token goes through every layer in one big batched computation, and the
step ends with the first output token. In **decode** the model produces the remaining tokens one at
a time, each step reading all the weights to do a little arithmetic per request. Recall the roofline
from sys-440: prefill is a large matrix-matrix product and is **compute-bound**; decode is closer to a
matrix-vector product and is **memory-bound**, efficient only when many requests are batched.

Users see two latencies. **Time to first token** (**TTFT**) is dominated by queueing plus prefill.
**Time per output token** (**TPOT**, also called inter-token latency) is the average gap between later
tokens, set by the decode step time. Services state a **service-level objective** (**SLO**) for each,
for example TTFT under 1 s and TPOT under 30 ms for 90% of requests. The metric that matters is then
**goodput**: the highest request rate a system sustains while meeting the SLO, usually divided by the
number of accelerators. Throughput at any latency is not goodput.

Continuous batching (Orca) mixes the two phases on one accelerator, and that creates **interference**.
When a long prompt arrives, either its prefill runs alone and every decoding request stalls for the
whole prefill (a TPOT spike), or the prefill is delayed until decodes finish (a TTFT spike). Two
answers appeared in 2024, and both are now in widely used open-source serving engines (**Established**
as techniques; which is better where is still debated).

* **Chunked prefill.** Amey Agrawal and colleagues' *Taming Throughput-Latency Tradeoff in LLM Inference
  with Sarathi-Serve* (OSDI 2024) splits a long prefill into chunks of a few hundred tokens and lets each
  chunk ride along with a decode step ("stall-free batching"). Decode steps get slightly longer but
  never stop.
* **Disaggregation.** Yinmin Zhong and colleagues' *DistServe: Disaggregating Prefill and Decoding for
  Goodput-optimized Large Language Model Serving* (OSDI 2024) and Pratyush Patel and colleagues'
  *Splitwise: Efficient Generative LLM Inference Using Phase Splitting* (ISCA 2024) run the two phases on
  *different* accelerators. After prefill, the KV cache is copied to a decode instance. Each pool can
  then be sized, batched and parallelised for its own bottleneck. DistServe reports large goodput gains
  under tight SLOs; the price is a KV-cache transfer and the need to choose the ratio of prefill to
  decode instances.

Ruoyu Qin and colleagues' *Mooncake: Trading More Storage for Less Computation: A KVCache-centric
Architecture for Serving LLM Chatbot* (FAST 2025) pushes the idea further in production: prefill and
decode pools plus a distributed KV-cache store across the cluster's spare DRAM and SSDs, so that a
cached prefix is fetched rather than recomputed. Notice the pattern: the KV cache has become a
first-class distributed data object, with placement, transfer and eviction policies, which is a storage
problem as much as a machine-learning one.

### Reproducing the goodput result in miniature

The miniature below models step time with the simplest roofline-flavoured cost: a fixed cost per step
(reading the weights), plus a cost per prompt token processed, plus a cost per decoding request in the
batch. It compares three designs, each with three accelerators: three colocated replicas with
prefill-first scheduling, three colocated replicas with 512-token chunked prefill, and a disaggregated
system with two prefill instances and one decode instance. For each design it searches for the highest
rate per accelerator at which 90% of requests meet both SLOs.

```python run
import numpy as np

T0, KP, KD = 0.010, 0.0001, 0.0002   # step time = T0 + KP*prompt tokens + KD*decode batch (seconds)

def workload(rate, n=400, seed=0):
    rng = np.random.default_rng(seed)
    arrive = np.cumsum(rng.exponential(1 / rate, n))
    return arrive, rng.integers(256, 2048, n), rng.integers(64, 256, n)   # arrivals, prompts, outputs

def colocated(arrive, prompt, output, chunk=None):
    """One accelerator, both phases. chunk=None: whole prefills run alone and stall decodes."""
    n = len(arrive); ttft = np.zeros(n); finish = np.zeros(n)
    t, nxt, waiting, running, done = 0.0, 0, [], [], 0
    while done < n:
        while nxt < n and arrive[nxt] <= t:
            waiting.append([nxt, int(prompt[nxt])]); nxt += 1
        if not waiting and not running:
            t = arrive[nxt]; continue
        if chunk is None and waiting:                 # prefill-only step
            ptok, ready, decoding, waiting = sum(w[1] for w in waiting), waiting, [], []
        else:                                         # decode step plus up to `chunk` prompt tokens
            budget, ptok, ready = (chunk or 0), 0, []
            for w in waiting:
                take = min(budget, w[1]); w[1] -= take; budget -= take; ptok += take
                if w[1] == 0: ready.append(w)
            waiting = [w for w in waiting if w[1] > 0]
            decoding = running
        t += T0 + KP * ptok + KD * len(decoding)
        for r in decoding:
            r[1] -= 1
            if r[1] == 0: finish[r[0]] = t; done += 1
        running = [r for r in running if r[1] > 0]
        for w in ready:                               # prefill finished: first token now
            ttft[w[0]] = t - arrive[w[0]]
            running.append([w[0], int(output[w[0]]) - 1])
    return ttft, (finish - arrive - ttft) / (output - 1)

def disaggregated(arrive, prompt, output, n_p, n_d, transfer=0.005):
    """n_p prefill-only instances feed n_d decode-only instances; KV copy takes `transfer` s."""
    n = len(arrive); ttft = np.zeros(n); ready = np.zeros(n); finish = np.zeros(n)
    for j in range(n_p):
        mine, t, k = np.arange(j, n, n_p), 0.0, 0
        while k < len(mine):
            t = max(t, arrive[mine[k]]); batch = []
            while k < len(mine) and arrive[mine[k]] <= t:
                batch.append(mine[k]); k += 1
            t += T0 + KP * sum(prompt[i] for i in batch)
            for i in batch:
                ttft[i] = t - arrive[i]; ready[i] = t + transfer
    order = np.argsort(ready)
    for j in range(n_d):
        mine, t, k, running, done = order[j::n_d], 0.0, 0, [], 0
        while done < len(mine):
            while k < len(mine) and ready[mine[k]] <= t:
                running.append([mine[k], int(output[mine[k]]) - 1]); k += 1
            if not running:
                t = ready[mine[k]]; continue
            t += T0 + KD * len(running)
            for r in running:
                r[1] -= 1
                if r[1] == 0: finish[r[0]] = t; done += 1
            running = [r for r in running if r[1] > 0]
    return ttft, (finish - ready) / (output - 1)

def replicas(a, p, o, k, chunk=None):
    parts = [colocated(a[j::k], p[j::k], o[j::k], chunk) for j in range(k)]
    return np.concatenate([x[0] for x in parts]), np.concatenate([x[1] for x in parts])

def goodput(system, accelerators, ttft_slo, tpot_slo):
    best = 0.0
    for rate in np.arange(0.5, 8.01, 0.5):            # requests per second per accelerator
        ttft, tpot = system(*workload(rate * accelerators))
        if np.mean((ttft <= ttft_slo) & (tpot <= tpot_slo)) < 0.9:
            break
        best = rate
    return best

designs = {"3 colocated, prefill-first": lambda a, p, o: replicas(a, p, o, 3),
           "3 colocated, chunked 512":   lambda a, p, o: replicas(a, p, o, 3, 512),
           "disaggregated 2P + 1D":      lambda a, p, o: disaggregated(a, p, o, 2, 1),
           "disaggregated 1P + 2D":      lambda a, p, o: disaggregated(a, p, o, 1, 2)}
for tpot_slo in [0.030, 0.020]:
    print(f"SLO: 90% of requests with TTFT <= 1 s and TPOT <= {tpot_slo * 1000:.0f} ms")
    for name, system in designs.items():
        print(f"  {name:28} goodput {goodput(system, 3, 1.0, tpot_slo):4.1f} req/s per accelerator")
```

With these parameters the disaggregated 2P + 1D design sustains roughly 1.4 times the colocated goodput
at a 30 ms TPOT target and about twice it at 20 ms, while chunked prefill sits in between. Three
observations carry over to the real papers. First, the gain grows as the TPOT target tightens, because
a dedicated decode pool never stalls behind a prefill. Second, the *wrong* ratio (1P + 2D) is worse than
colocation: the prefill pool saturates and TTFT explodes. Choosing the ratio, and the parallelism of each
pool, is the core of DistServe's placement algorithm. Third, the miniature ignores memory: a real decode
instance holds every request's KV cache, so its batch is capped, which is one reason production systems
add KV-cache offloading and tiered stores (Mooncake).

:::example Is the KV-cache transfer affordable?
**Problem.** A disaggregated system serves a 13-billion-parameter model (40 layers, hidden size 5,120,
16-bit numbers). Prompts average 1,000 tokens. The prefill instance runs at 300 TFLOP/s peak with 50%
utilisation during prefill. The link between instances carries 50 GB/s. How long does the KV-cache
transfer take compared with the prefill itself?

**Plan.** KV bytes per token are $2 \times \text{layers} \times \text{hidden} \times 2$ bytes (keys and
values). Prefill costs about $2N$ FLOPs per prompt token. Compare the two times.

**Solution.**

1. KV per token: $2 \times 40 \times 5120 \times 2 = 819{,}200$ bytes, so 1,000 tokens need about 0.82 GB.
2. Transfer: $0.82 / 50 \approx 0.016$ s.
3. Prefill: $2 \times 13\times10^9 \times 1000 = 2.6\times10^{13}$ FLOPs at $1.5\times10^{14}$ FLOP/s
   delivered, about 0.17 s.

```python run
layers, hidden, bytes_per, tokens = 40, 5120, 2, 1000
kv = 2 * layers * hidden * bytes_per * tokens
for link_gbs in [12.5, 50, 400]:
    transfer = kv / (link_gbs * 1e9)
    prefill = 2 * 13e9 * tokens / (300e12 * 0.5)
    print(f"link {link_gbs:6.1f} GB/s: transfer {1000 * transfer:6.1f} ms, prefill {1000 * prefill:6.1f} ms, "
          f"ratio {transfer / prefill:5.1%}")
```

**Check.** At 50 GB/s the copy adds under 10% to TTFT and can overlap with the next prefill, so
disaggregation is affordable. Over a 100 Gb/s Ethernet link (12.5 GB/s) it would add nearly 40%; this is
why DistServe places prefill and decode instances of the same model where fast links exist, and why
grouped-query attention, which shrinks the KV cache, makes disaggregation easier.
:::

## Prefix caching: the KV cache as shared data

Many requests share their first tokens: the same system prompt, the same few-shot examples, the same
document in a multi-turn conversation. PagedAttention already allows blocks to be shared copy-on-write.
Lianmin Zheng and colleagues' *SGLang: Efficient Execution of Structured Language Model Programs*
(NeurIPS 2024) made sharing automatic with **RadixAttention**: the KV caches of past requests are kept in
a **radix tree** (a trie whose edges are token sequences), a new request walks the tree to find its
longest cached prefix, and only the rest is prefilled. Least-recently-used leaves are evicted when
memory runs out. The same idea appears as "prefix caching" in other engines (**Established**).

The systems questions are classic caching questions in a new setting: which prefixes to keep, how to
schedule requests so that those sharing a prefix run close together (SGLang orders the queue by longest
shared prefix, a cache-aware scheduler), and where to keep a prefix that does not fit in accelerator
memory. Whether a prefix is worth caching depends on a trade-off you can compute: recomputing it costs
compute time proportional to its length, fetching it costs transfer time proportional to its KV size.
That trade-off is the "more storage for less computation" of Mooncake's title.

## Speculative decoding: buying parallelism with guesses

Decode is memory-bound, so a step that checks several tokens costs about the same as a step that
produces one. Yaniv Leviathan, Matan Kalman and Yossi Matias's *Fast Inference from Transformers via
Speculative Decoding* (ICML 2023), and independently Charlie Chen and colleagues' *Accelerating Large
Language Model Decoding with Speculative Sampling* (arXiv 2023), exploit this. A cheap **draft model**
proposes $\gamma$ tokens; the large **target model** scores all of them in one parallel step; a
modified rejection-sampling rule accepts a prefix of the guesses and, at the first rejection, samples a
corrected token. The rule is exact: the output has precisely the target model's distribution
(**Established**, proved in both papers).

If each guess is accepted independently with probability $\alpha$, the number of tokens produced per
target step is a truncated geometric variable with mean

$$
E[\text{tokens}] = \frac{1 - \alpha^{\gamma + 1}}{1 - \alpha}.
$$

If one draft step costs a fraction $c$ of a target step, each round costs $\gamma c + 1$ target-step
units, so the expected speed-up in wall-clock time is

$$
S(\alpha, \gamma, c) = \frac{1 - \alpha^{\gamma+1}}{(1-\alpha)(\gamma c + 1)}.
$$

```python run
import numpy as np

def expected_tokens(alpha, gamma):
    return (1 - alpha ** (gamma + 1)) / (1 - alpha)

def speedup(alpha, gamma, c):
    return expected_tokens(alpha, gamma) / (gamma * c + 1)

rng = np.random.default_rng(1)
def simulate(alpha, gamma, rounds=20000):
    produced = 0
    for _ in range(rounds):
        accepted = 0
        while accepted < gamma and rng.random() < alpha:
            accepted += 1
        produced += accepted + 1          # accepted guesses plus one corrected or bonus token
    return produced / rounds

print(f"{'alpha':>5} {'gamma':>5} {'formula':>8} {'simulated':>9} {'speed-up (c=0.05)':>18}")
for alpha in [0.6, 0.8, 0.9]:
    for gamma in [1, 2, 4, 8]:
        print(f"{alpha:5.1f} {gamma:5d} {expected_tokens(alpha, gamma):8.3f} {simulate(alpha, gamma):9.3f}"
              f" {speedup(alpha, gamma, 0.05):18.2f}")
```

Two lessons fall out. The useful number of guesses depends strongly on $\alpha$: with $\alpha = 0.6$ the
speed-up peaks near $\gamma = 4$ and then falls, because extra guesses are rarely accepted but always
paid for. And the formula assumes something systems people should distrust: that the target step costs
the same whatever the batch. At large batch sizes decode becomes compute-bound, verifying extra guesses
is no longer free, and the speed-up shrinks or vanishes (**Emerging**: several 2024 papers measure this
and propose adapting $\gamma$ to the load). Variants replace the draft model with extra prediction heads
on the target model (Tianle Cai and colleagues, *Medusa: Simple LLM Inference Acceleration Framework with
Multiple Decoding Heads*, ICML 2024) or with tree-shaped guesses verified at once.

## Training at the scale where failure is normal

Training runs now use tens of thousands of accelerators. Ziheng Jiang and colleagues' *MegaScale:
Scaling Large Language Model Training to More Than 10,000 GPUs* (NSDI 2024) reports 55% model FLOPs
utilisation on a 175-billion-parameter model across 12,288 accelerators, and devotes half the paper not
to speed but to **fault tolerance**: health checks, fast diagnosis of faulty machines, and quick
restart. The report *The Llama 3 Herd of Models* (Abhimanyu Dubey and colleagues, arXiv 2024) states that
a 54-day period of pre-training on up to 16,384 accelerators saw about 419 unexpected interruptions, most
of them hardware faults (accelerators and their memory foremost). That is one interruption every three
hours (**Established**: every large-run report since has said something similar).

A synchronous job fails when *any* device fails, so with $n$ devices each with mean time between failures
$m$, the job's mean time between failures is roughly $M = m / n$. The defence is **checkpointing**: save
the model and optimiser state every $\tau$ seconds of work, at a cost of $C$ seconds each, and after a
failure restart (cost $R$) from the last checkpoint. John W. Young's *A First Order Approximation to the
Optimum Checkpoint Interval* (Communications of the ACM, 1974) gives the classic answer: the fraction of
time wasted is about

$$
\text{waste}(\tau) \approx \frac{C}{\tau} + \frac{\tau}{2M} + \frac{R}{M},
$$

checkpoint costs plus, on average, half an interval of lost work per failure plus restarts, minimised at
$\tau^* = \sqrt{2CM}$. John T. Daly's *A Higher Order Estimate of the Optimum Checkpoint Interval for
Restart Dumps* (Future Generation Computer Systems, 2006) refines it when $\tau$ is not small compared
with $M$.

```python run
import numpy as np

def run_with_failures(work, tau, C, M, R, seed):
    """Wall-clock hours to finish `work` hours, checkpointing every tau hours of work."""
    rng = np.random.default_rng(seed)
    t, done, to_failure = 0.0, 0.0, rng.exponential(M)
    while done < work:
        piece = min(tau, work - done)
        if to_failure > piece + C:               # the piece and its checkpoint survive
            to_failure -= piece + C; t += piece + C; done += piece
        else:                                    # failure: lose the piece, restart
            t += to_failure + R; to_failure = rng.exponential(M)
    return t

M = 54 * 24 / 419                               # hours between interruptions (Llama 3 report)
C, R = 2 / 60, 10 / 60                           # a 2-minute checkpoint, a 10-minute restart
best = np.sqrt(2 * C * M)
print(f"job MTBF {M:.2f} h, Young's interval {60 * best:.0f} min\n")
print(f"{'interval':>9} {'simulated waste':>16} {'first-order formula':>20}")
for tau in [0.1, 0.25, best, 1.0, 2.0]:
    wall = np.mean([run_with_failures(500, tau, C, M, R, s) for s in range(20)])
    print(f"{60 * tau:7.0f} m {wall / 500 - 1:16.1%} {C / tau + tau / (2 * M) + R / M:20.1%}")
```

The simulation agrees with Young's formula near the optimum and drifts above it for long intervals, where
the first-order approximation breaks down (Daly's correction). The striking number is the waste itself:
around 20% of a very expensive machine, even at the best interval. Hence a burst of systems work to
shrink $C$ and $R$. Jayashree Mohan, Amar Phanishayee and Vijay Chidambaram's *CheckFreq: Frequent,
Fine-Grained DNN Checkpointing* (FAST 2021) snapshots state in memory and writes it out in the
background, overlapping the write with training. Zhuang Wang and colleagues' *GEMINI: Fast Failure
Recovery in Distributed Training with In-Memory Checkpoints* (SOSP 2023) keeps checkpoints in the CPU
memory of *other* machines, so that recovery reads them over the network instead of from remote storage,
enabling checkpoints at nearly every iteration. Both shrink $C$ so far that the $\tau/2M$ term almost
disappears.

:::example Planning checkpoints for a bigger run
**Problem.** You will train on 32,768 accelerators. From the report above, assume each device-hour
carries the same interruption risk as in the 16,384-device run. A checkpoint to remote storage takes 4
minutes; an in-memory checkpoint takes 10 seconds. Restart takes 10 minutes either way. Compare the best
achievable waste of the two designs.

**Plan.** Scale the job MTBF inversely with device count, compute $\tau^*$, and evaluate the waste
formula at $\tau^*$.

**Solution.**

1. Per-device MTBF from the report: $m \approx 3.09 \text{ h} \times 16384 \approx 50{,}700$ h (about 5.8
   years). With 32,768 devices, $M = m/32768 \approx 1.55$ h.
2. Remote checkpoints: $\tau^* = \sqrt{2 \times (4/60) \times 1.55} \approx 0.45$ h; waste
   $\approx 0.148 + 0.146 + 0.108 \approx 40\%$.
3. In-memory checkpoints: $\tau^* = \sqrt{2 \times (10/3600) \times 1.55} \approx 0.093$ h (5.6 minutes);
   waste $\approx 0.030 + 0.030 + 0.108 \approx 17\%$.

```python run
import math
m_device = (54 * 24 / 419) * 16384
M = m_device / 32768
R = 10 / 60
for name, C in [("remote storage", 4 / 60), ("in-memory", 10 / 3600)]:
    tau = math.sqrt(2 * C * M)
    waste = C / tau + tau / (2 * M) + R / M
    print(f"{name:15} tau* = {60 * tau:5.1f} min, waste = {waste:.0%}")
```

**Check.** Doubling the device count halves $M$, so the restart term $R/M$ doubles to 11% and now
dominates once checkpoints are cheap. The next bottleneck is restart time: rescheduling, reloading,
re-establishing collective communication, and finding the faulty machine. The first-order formula is
also strained at $\tau^* \approx 0.3M$, so treat 40% as optimistic. This is why MegaScale and similar
reports spend so much effort on fast diagnosis and restart.
:::

Two further failure modes are harder. **Stragglers**: one slow device slows every synchronous step.
**Silent data corruption**: a defective core computes wrong answers without crashing. Peter H. Hochschild
and colleagues' *Cores that Don't Count* (HotOS 2021) and Harish Dattatraya Dixit and colleagues' *Silent
Data Corruptions at Scale* (arXiv 2021) reported that such "mercurial" cores occur at a rate of a few per
several thousand machines in large fleets. In training, a corrupted gradient may surface only as a loss
spike hours later (**Emerging**: well documented to exist; how often it damages training runs is not
publicly measured).

## Mixture of experts: sparsity as a systems problem

A **mixture-of-experts** (**MoE**) layer replaces one large feed-forward block with $E$ smaller
**experts** and a **router** that sends each token to one or two of them. Parameters grow with $E$ while
the computation per token stays about constant. Dmitry Lepikhin and colleagues' *GShard: Scaling Giant
Models with Conditional Computation and Automatic Sharding* (ICLR 2021) and William Fedus, Barret Zoph and
Noam Shazeer's *Switch Transformers: Scaling to Trillion Parameter Models with Simple and Efficient
Sparsity* (Journal of Machine Learning Research, 2022) made this practical with **expert parallelism**:
experts live on different devices, and each MoE layer performs two **all-to-all** exchanges to send
tokens to their experts and back.

The router is a scheduler with no admission control: it may send many tokens to a popular expert. To keep
tensor shapes static, Switch Transformers gives each expert a **capacity** of
$\text{capacity factor} \times \text{tokens}/E$ slots and **drops** overflow tokens (they skip the layer
through the residual connection). A larger capacity factor drops fewer tokens but pads every expert's
batch and inflates the all-to-all. Trevor Gale, Deepak Narayanan, Cliff Young and Matei Zaharia's
*MegaBlocks: Efficient Sparse Training with Mixture-of-Experts* (MLSys 2023) removed dropping altogether by
expressing the expert computation as block-sparse matrix products that accept any number of tokens per
expert. The open questions are about the network: all-to-all traffic across thousands of devices, and
load imbalance that shifts during training (**Emerging**). You will measure the drop/padding trade-off in
the exercises.

## Common mistakes, and open problems

:::warning Common mistakes
1. **Reporting throughput when the claim is about latency.** A serving system must be judged by goodput
   under stated TTFT and TPOT targets, on realistic length distributions, with the number of
   accelerators fixed.
2. **Comparing designs with different hardware budgets.** "Disaggregated beats colocated" means nothing
   unless both use the same number of accelerators; normalise goodput per accelerator.
3. **Assuming speculative decoding is free.** Its speed-up formula assumes verifying $\gamma$ tokens
   costs the same as one; at large batch sizes that is false.
4. **Treating the job MTBF as a property of the hardware alone.** It scales as $1/n$ with device count,
   so a checkpoint interval tuned at one scale is wrong at another.
5. **Quoting the first-order checkpoint formula outside its range.** When $\tau$ is not small compared
   with $M$, simulate or use Daly's higher-order estimate.
6. **Ignoring dropped tokens.** An MoE system that is fast because it drops many tokens may train a worse
   model; report the drop rate alongside speed.
:::

Each open problem below is labelled, with a concrete lead.

| Open problem | Status | Lead |
|---|---|---|
| Goodput-optimal placement when prompt and output lengths shift over the day | **Emerging** | Extend the miniature above with a time-varying workload; read DistServe's placement section and Splitwise's pool-resizing policy; first milestone: show a fixed 2P + 1D ratio failing under a shifted mix |
| KV-cache tiering across accelerator memory, host DRAM and SSD | **Emerging** | Read Mooncake and SGLang; build a three-tier cache simulator with recompute-versus-fetch costs from the roofline; replay prompt lengths from a public conversation dataset such as ShareGPT |
| Speculative decoding under load | **Emerging** | Replace the constant-cost assumption with a roofline step cost that depends on batch size, and find the $\gamma$ that maximises goodput rather than single-request speed |
| Fault tolerance at 100,000 accelerators | **Speculative** | With $M$ under an hour, checkpoint–restart alone may not suffice; read GEMINI and Insu Jang and colleagues' *Oobleck: Resilient Distributed Training of Large Models Using Pipeline Templates* (SOSP 2023), and model a design that continues with a spare pipeline instead of restarting |
| Detecting silent data corruption during training | **Speculative** | Read *Cores that Don't Count*; design a cheap invariant check (for example, comparing gradient norms across data-parallel replicas that should agree) and measure its false-positive rate on injected faults in a small training loop |

:::quiz Quick check
- q: "A serving system meets its SLO for 90% of requests up to 12 requests per second on 4 accelerators. What is its goodput per accelerator?"
  options: ["12 req/s", "3 req/s", "48 req/s", "It cannot be computed without the throughput"]
  answer: B
  solution: |
    1. Goodput is the highest rate sustained while meeting the SLO: 12 req/s for the whole system.
    2. Per accelerator: $12 / 4 = 3$ req/s, **B**.
    3. A forgets to normalise; C multiplies instead of dividing; D confuses goodput with raw throughput, which goodput deliberately ignores.
- q: "Why does prefill-first scheduling on a colocated server hurt time per output token?"
  options: ["Prefill uses more memory bandwidth than decode", "While a long prefill runs alone, every decoding request waits", "Prefill evicts the KV cache", "Decoding is compute-bound"]
  answer: B
  solution: |
    1. In prefill-first scheduling, a newly arrived prompt is processed in a step of its own.
    2. Requests already decoding produce no token during that step, so their inter-token gap includes the whole prefill: **B**.
    3. A is backwards (prefill is compute-bound); C is not what happens; D is wrong, decode is memory-bound.
- q: "Speculative decoding with acceptance rate 0.8 and draft length 4: what is the expected number of tokens per target step?"
  options: ["3.20", "3.36", "4.00", "5.00"]
  answer: B
  solution: |
    1. $E = (1 - 0.8^5)/(1 - 0.8) = (1 - 0.32768)/0.2 = 3.3616$.
    2. So **B**. A is $4 \times 0.8$, which ignores that a rejection stops the run and that one corrected token is always produced; C and D assume every guess is accepted.
- q: "A run's devices fail independently. You double the number of devices. Which statements are true? Select all that apply."
  type: multi
  options: ["The job's mean time between failures halves", "Young's optimal interval shrinks by a factor of about 1.41", "The restart term R/M doubles", "The checkpoint cost C doubles"]
  answer: [A, B, C]
  solution: |
    1. A: any device failing stops a synchronous job, so $M = m/n$ halves.
    2. B: $\tau^* = \sqrt{2CM}$, so halving $M$ divides $\tau^*$ by $\sqrt 2 \approx 1.41$.
    3. C: $R/M$ doubles when $M$ halves.
    4. D is false: checkpoint cost depends on the state size and storage bandwidth per device, not directly on the failure rate.
:::

## Exercises

:::exercise [easy] The speculative decoding formula
Write `expected_tokens(alpha, gamma)` and `speedup(alpha, gamma, c)` as defined in the lesson. Handle
`alpha == 1` (every guess accepted) without dividing by zero.

```python starter
def expected_tokens(alpha, gamma):
    pass

def speedup(alpha, gamma, c):
    pass
```

```python tests
assert abs(expected_tokens(0.8, 4) - 3.3616) < 1e-9
assert expected_tokens(0.0, 5) == 1, "with no accepted guesses you still get one token"
assert expected_tokens(1.0, 4) == 5, "all guesses accepted: gamma + 1 tokens"
assert abs(speedup(0.8, 4, 0.05) - 3.3616 / 1.2) < 1e-9
assert speedup(0.6, 8, 0.05) < speedup(0.6, 4, 0.05), "too many guesses hurt at low acceptance"
```

:::solution
```python
def expected_tokens(alpha, gamma):
    if alpha == 1:
        return gamma + 1
    return (1 - alpha ** (gamma + 1)) / (1 - alpha)

def speedup(alpha, gamma, c):
    return expected_tokens(alpha, gamma) / (gamma * c + 1)
```
The expected number is $\sum_{k=0}^{\gamma} \alpha^k$: the first token always comes, the second needs one
acceptance, and so on. That geometric sum equals the closed form except at $\alpha = 1$, where every term
is 1 and the sum is $\gamma + 1$. The speed-up divides by the cost of a round, $\gamma$ draft steps at
cost $c$ each plus one target step.
:::
:::

:::exercise [easy] Cluster failures and checkpoint intervals
Write `job_mtbf(device_mtbf, n)`, `young_interval(C, M)` and `waste(tau, C, M, R)` (the first-order
fraction from the lesson). All times are in hours.

```python starter
import math

def job_mtbf(device_mtbf, n):
    pass

def young_interval(C, M):
    pass

def waste(tau, C, M, R):
    pass
```

```python tests
assert job_mtbf(50000, 10000) == 5
assert abs(young_interval(0.05, 4) - math.sqrt(0.4)) < 1e-12
assert abs(waste(1, 0.1, 5, 0.2) - (0.1 + 0.1 + 0.04)) < 1e-12
t = young_interval(0.05, 4)
assert waste(t, 0.05, 4, 0) <= waste(t * 1.2, 0.05, 4, 0)
assert waste(t, 0.05, 4, 0) <= waste(t / 1.2, 0.05, 4, 0), "Young's interval minimises the waste"
```

:::solution
```python
import math

def job_mtbf(device_mtbf, n):
    return device_mtbf / n

def young_interval(C, M):
    return math.sqrt(2 * C * M)

def waste(tau, C, M, R):
    return C / tau + tau / (2 * M) + R / M
```
Setting the derivative of $C/\tau + \tau/2M$ to zero gives $-C/\tau^2 + 1/2M = 0$, so
$\tau^* = \sqrt{2CM}$; at that point the two terms are equal, a handy check. The restart term does not
depend on $\tau$ and so does not move the optimum, only the total.
:::
:::

:::exercise [medium] How much does prefix sharing save?
A radix-tree cache stores each distinct prefix once. Write `stored_tokens(prompts)` that takes a list of
prompts (each a list of token ids) and returns the number of token positions a shared tree stores: the
number of distinct non-empty prefixes across all prompts. Then write `sharing_saving(prompts)` returning
`1 - stored / total`, where `total` is the sum of prompt lengths.

```python starter
def stored_tokens(prompts):
    pass

def sharing_saving(prompts):
    pass
```

```python tests
system = list(range(100))
prompts = [system + [1000 + i, 2000 + i] for i in range(10)]
assert stored_tokens(prompts) == 100 + 20
assert abs(sharing_saving(prompts) - (1 - 120 / 1020)) < 1e-12
assert stored_tokens([[1, 2, 3], [1, 2, 3]]) == 3, "identical prompts are stored once"
assert stored_tokens([[1, 2], [2, 1]]) == 4, "only common prefixes are shared, not common tokens"
assert sharing_saving([[5]]) == 0
```

:::hint
A prefix is identified by the tuple of its first $k$ tokens. Put every prefix of every prompt into a
set; the set's size is the answer. A real radix tree stores the same information more compactly.
:::

:::solution
```python
def stored_tokens(prompts):
    seen = set()
    for p in prompts:
        for k in range(1, len(p) + 1):
            seen.add(tuple(p[:k]))
    return len(seen)

def sharing_saving(prompts):
    total = sum(len(p) for p in prompts)
    return 1 - stored_tokens(prompts) / total
```
Each node of a token trie corresponds to exactly one distinct prefix, so counting distinct prefixes
counts the token positions a radix tree must keep KV entries for. With a 100-token system prompt shared by
ten short requests, sharing saves about 88% of the KV memory and, if the prefix is cached from earlier,
the same fraction of prefill compute. Building all prefixes as tuples costs $O(L^2)$ per prompt; a trie
walk costs $O(L)$, which matters for real prompt lengths.
:::
:::

:::exercise [medium] Capacity factor and dropped tokens
In a Switch-style MoE layer with `n_experts` experts, each expert accepts at most
`capacity = floor(capacity_factor * n_tokens / n_experts)` tokens; tokens beyond that, in arrival order,
are dropped. Write `dropped_fraction(assignment, n_experts, capacity_factor)` where `assignment` is a
list giving the chosen expert of each token. Then write `padding_fraction(assignment, n_experts,
capacity_factor)`: the fraction of the `n_experts * capacity` slots left empty.

```python starter
import math

def dropped_fraction(assignment, n_experts, capacity_factor):
    pass

def padding_fraction(assignment, n_experts, capacity_factor):
    pass
```

```python tests
a = [0, 0, 0, 1, 2, 3, 3, 3]           # 8 tokens, 4 experts: capacity 2 at factor 1.0
assert dropped_fraction(a, 4, 1.0) == 2 / 8
assert padding_fraction(a, 4, 1.0) == 2 / 8
assert dropped_fraction(a, 4, 1.5) == 0     # capacity 3
assert abs(padding_fraction(a, 4, 1.5) - 4 / 12) < 1e-12
import numpy as np
rng = np.random.default_rng(0)
skewed = list(rng.choice(8, size=4096, p=np.array([4, 2, 1, 1, 1, 1, 1, 1]) / 12))
assert dropped_fraction(skewed, 8, 1.0) > dropped_fraction(skewed, 8, 2.0) > dropped_fraction(skewed, 8, 3.0) - 1e-12
```

:::hint
Count tokens per expert with a list of zeros. The kept tokens of an expert are `min(count, capacity)`.
:::

:::solution
```python
import math

def _counts(assignment, n_experts):
    counts = [0] * n_experts
    for e in assignment:
        counts[e] += 1
    return counts

def dropped_fraction(assignment, n_experts, capacity_factor):
    cap = math.floor(capacity_factor * len(assignment) / n_experts)
    counts = _counts(assignment, n_experts)
    return sum(max(0, c - cap) for c in counts) / len(assignment)

def padding_fraction(assignment, n_experts, capacity_factor):
    cap = math.floor(capacity_factor * len(assignment) / n_experts)
    counts = _counts(assignment, n_experts)
    return sum(cap - min(c, cap) for c in counts) / (n_experts * cap)
```
Which tokens are dropped does not change *how many* are; only the counts matter. With a skewed router,
raising the capacity factor drops fewer tokens but leaves more empty slots in the unpopular experts, and
those slots still cost compute and all-to-all bandwidth. Training adds an auxiliary **load-balancing
loss** to push the router towards uniform use, which is the learning-side answer to a scheduling problem.
:::
:::

:::exercise [hard] Choosing the draft length
Write `best_gamma(alpha, c, max_gamma=16)` returning the integer `gamma` in `1..max_gamma` that maximises
`speedup(alpha, gamma, c)` (smallest on ties), and `simulate_tokens(alpha, gamma, rounds, seed)` that
simulates rounds of speculative decoding with independent acceptances and returns the mean tokens per
round. Use `numpy.random.default_rng(seed)`.

```python starter
import numpy as np

def speedup(alpha, gamma, c):
    pass

def best_gamma(alpha, c, max_gamma=16):
    pass

def simulate_tokens(alpha, gamma, rounds, seed):
    pass
```

```python tests
assert best_gamma(0.6, 0.05) in (3, 4, 5)
assert best_gamma(0.9, 0.05) > best_gamma(0.6, 0.05), "better drafts justify longer guesses"
assert best_gamma(0.9, 0.3) < best_gamma(0.9, 0.05), "expensive drafts justify shorter guesses"
assert best_gamma(0.1, 0.5) == 1
m = simulate_tokens(0.8, 4, 40000, 3)
assert abs(m - 3.3616) < 0.05, m
assert simulate_tokens(0.0, 4, 100, 0) == 1
```

:::hint
Evaluate every candidate and take the best with `max(range(1, max_gamma + 1), key=...)`; `max` returns the
first maximum, which is the smallest `gamma` on ties. For the simulation, count acceptances until the first
rejection or until `gamma` guesses are accepted, then add one.
:::

:::solution
```python
import numpy as np

def speedup(alpha, gamma, c):
    tokens = gamma + 1 if alpha == 1 else (1 - alpha ** (gamma + 1)) / (1 - alpha)
    return tokens / (gamma * c + 1)

def best_gamma(alpha, c, max_gamma=16):
    return max(range(1, max_gamma + 1), key=lambda g: speedup(alpha, g, c))

def simulate_tokens(alpha, gamma, rounds, seed):
    rng = np.random.default_rng(seed)
    total = 0
    for _ in range(rounds):
        accepted = 0
        while accepted < gamma and rng.random() < alpha:
            accepted += 1
        total += accepted + 1
    return total / rounds
```
The marginal gain of guess number $\gamma + 1$ is $\alpha^{\gamma+1}$ tokens, while its cost is $c$ of a
target step; guesses pay while $\alpha^{\gamma+1}$ is large relative to the total cost. High acceptance
and cheap drafts push the optimum up; low acceptance makes a single guess best. In a real system $\alpha$
varies by request and even by position in the text, which is why adaptive and tree-shaped speculation are
active research.
:::
:::

:::exercise [hard] Review a disaggregation claim
A paper claims: "Our disaggregated serving system achieves 3x higher throughput than a state-of-the-art
colocated system." The evaluation uses 8 accelerators for the disaggregated system (6 prefill, 2 decode)
and 4 for the baseline, synthetic requests with fixed 512-token prompts and 128-token outputs, and reports
mean latency. List the weaknesses and the experiments you would request (about 200 words).

:::hint
Check the hardware budget, the metric, the workload, the statistic and the baseline's configuration in
turn. What would the miniature in this lesson need to show to make the claim convincing?
:::

:::solution
A model answer.

**Weaknesses.** (1) Unequal budgets: 8 accelerators against 4 makes "3x throughput" mostly 2x hardware;
normalise per accelerator. (2) Throughput is the wrong metric: the claim must be goodput under explicit
TTFT and TPOT SLOs. (3) Means hide tails; serving SLOs are about p90 or p99. (4) Fixed lengths remove
exactly the variability that causes interference; with identical prompts, prefill cost is constant and
easy to schedule. (5) The baseline's configuration is unstated: was chunked prefill enabled? With what
chunk size? (6) The 6:2 ratio was presumably tuned for this workload; how sensitive is it?

**Experiments.** Goodput per accelerator against SLO tightness (several TPOT targets) for both systems
with equal accelerator counts; the colocated baseline with and without chunked prefill, tuned; length
distributions from a published conversation trace and a long-document workload; p90 and p99 TTFT and
TPOT curves against request rate; a sensitivity study of the prefill-to-decode ratio, including a
workload shift during a run; and the KV-transfer time and link utilisation, to show where the design
stops paying.
:::
:::

## Reading list

* Amey Agrawal and colleagues, *Taming Throughput-Latency Tradeoff in LLM Inference with Sarathi-Serve*,
  OSDI 2024.
* Yinmin Zhong and colleagues, *DistServe: Disaggregating Prefill and Decoding for Goodput-optimized
  Large Language Model Serving*, OSDI 2024.
* Pratyush Patel and colleagues, *Splitwise: Efficient Generative LLM Inference Using Phase Splitting*,
  ISCA 2024.
* Ruoyu Qin and colleagues, *Mooncake: Trading More Storage for Less Computation: A KVCache-centric
  Architecture for Serving LLM Chatbot*, FAST 2025.
* Lianmin Zheng and colleagues, *SGLang: Efficient Execution of Structured Language Model Programs*,
  NeurIPS 2024.
* Yaniv Leviathan, Matan Kalman and Yossi Matias, *Fast Inference from Transformers via Speculative
  Decoding*, ICML 2023.
* Ziheng Jiang and colleagues, *MegaScale: Scaling Large Language Model Training to More Than 10,000
  GPUs*, NSDI 2024.
* Zhuang Wang and colleagues, *GEMINI: Fast Failure Recovery in Distributed Training with In-Memory
  Checkpoints*, SOSP 2023; Jayashree Mohan, Amar Phanishayee and Vijay Chidambaram, *CheckFreq*, FAST
  2021.
* John W. Young, *A First Order Approximation to the Optimum Checkpoint Interval*, Communications of the
  ACM, 1974.
* William Fedus, Barret Zoph and Noam Shazeer, *Switch Transformers*, JMLR 2022; Trevor Gale and
  colleagues, *MegaBlocks*, MLSys 2023.
* Peter H. Hochschild and colleagues, *Cores that Don't Count*, HotOS 2021.

:::summary
- LLM serving has a compute-bound **prefill** and a memory-bound **decode**; judge systems by
  **goodput** per accelerator under **TTFT** and **TPOT** SLOs, not by throughput.
- **Chunked prefill** removes decode stalls on one server; **disaggregation** runs the phases on separate
  pools, wins under tight TPOT targets, and needs the right pool ratio and a fast KV-cache link.
- **Prefix caching** (RadixAttention, Mooncake) turns the KV cache into shared, tiered data with classic
  caching trade-offs between recompute and fetch.
- **Speculative decoding** yields $(1-\alpha^{\gamma+1})/((1-\alpha)(\gamma c + 1))$ speed-up, exactly
  preserving the target distribution; its benefit shrinks when batches make verification costly.
- At tens of thousands of devices, failures every few hours make **checkpoint interval** ($\sqrt{2CM}$),
  checkpoint cost and restart time first-order costs; in-memory checkpoints shift the bottleneck to
  restart and diagnosis.
- MoE routing is scheduling without admission control: capacity factors trade **dropped tokens** against
  padding and all-to-all traffic. Label claims as established, emerging or speculative.
:::
