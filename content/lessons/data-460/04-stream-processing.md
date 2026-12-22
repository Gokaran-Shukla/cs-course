---
title: "Stream processing"
minutes: 130
objectives:
  - "Distinguish event time from processing time, and assign events to tumbling, sliding and session windows"
  - "Use watermarks, triggers and allowed lateness to decide when a window's result is complete, and trade latency against completeness"
  - "Explain how stream processors give exactly-once state with consistent snapshots, and exactly-once output with transactional or idempotent sinks"
  - "Implement Count-Min sketches and HyperLogLog, and explain why mergeable sketches suit unbounded, distributed streams"
---

A bank wants to block a card the moment it is used in Oslo and then in Lagos ten minutes later. A
nightly batch job over yesterday's transactions finds the fraud fifteen hours too late. The bank needs
answers computed *continuously* over data that never ends, and that raises questions batch systems never
face. A phone on a train goes through a tunnel and uploads its events twenty minutes late: does the count
of payments for 12:00 to 12:05, which you already reported, now change? A machine crashes halfway
through the stream: when it restarts, which events were counted already, and which must not be counted
twice? This lesson answers both, with **windows** and **watermarks** for the first and **consistent
snapshots** for the second, and ends with **sketches**, the tiny data structures that make it possible to
count distinct users or frequent items over a stream without storing it.

## Streams, logs and event time

A **stream** is an unbounded sequence of **events**, each a small immutable record of something that
happened: a click, a payment, a sensor reading. Streams are almost always carried by a **log**: an
append-only, ordered, durable sequence of records, the same structure as the write-ahead log of data-360
and the replicated log of Raft in dist-301. Apache Kafka is the standard example. A **topic** is split into
**partitions**; each partition is a log in which every record has an **offset** (its position). Producers
append; consumers read sequentially and remember their offset, so a consumer can stop, restart, or
**replay** history from any retained offset. A log turns a stream into something you can re-read, which is
the foundation of fault tolerance in stream processing.

A **stream processor** (Apache Flink, Kafka Streams, Spark Structured Streaming, Google Cloud Dataflow
running Apache Beam pipelines) runs a dataflow graph of operators continuously over such logs: the same
map, filter, keyed aggregation and join operators as lessons 1 and 2, but operators keep **state** between
events, and results are emitted repeatedly instead of once.

Every event has two times:

* **Event time**: when the event actually happened, recorded in the event by its source.
* **Processing time**: when the stream processor sees it.

The difference is not constant. Network delays, batching on phones, retries, and a backlog after an outage
make it vary from milliseconds to hours, and events arrive **out of order** in event time. Analyses almost
always mean event time ("payments between 12:00 and 12:05"), while the processor only ever knows
processing time. Tyler Akidau and colleagues' *The Dataflow Model* (VLDB 2015) organised the whole field
around this gap with four questions: **what** is computed, **where** in event time (windows), **when** in
processing time results are emitted (watermarks and triggers), and **how** later refinements relate to
earlier ones.

```python run
import random
rng = random.Random(1)
# 20 events, one every 3 s of event time; each reaches us after a random network/buffer delay
events = []
for i in range(20):
    t_event = 3 * i
    delay = rng.choice([0.5, 1, 1, 2, 2, 3, 40])       # mostly small, occasionally a phone in a tunnel
    events.append((t_event + delay, t_event))
events.sort()                                           # the order in which they arrive
print("arrival (processing) time -> event time")
for t_proc, t_event in events:
    flag = "   <-- out of order" if any(e > t_event for _, e in events[:events.index((t_proc, t_event))]) else ""
    print(f"  {t_proc:6.1f} -> {t_event:3}{flag}")
```

## Windows

An unbounded stream has no "end" at which to compute a total, so aggregations are computed over
**windows**: finite slices of event time.

* **Tumbling windows** of size $s$: fixed, non-overlapping intervals $[ks, (k+1)s)$. Each event belongs to
  exactly one window. "Payments per minute."
* **Sliding** (or **hopping**) **windows** of size $s$ and slide $h < s$: windows start every $h$ and last
  $s$, so each event belongs to $\lceil s/h \rceil$ windows (when $h$ divides $s$). "Payments in the last
  10 minutes, updated every minute."
* **Session windows** with gap $g$: per key, a burst of activity separated from the next burst by at least
  $g$ of inactivity. Their boundaries depend on the data, and an event that arrives late can **merge** two
  sessions into one.

```text
event time  ->  0    5    10   15   20   25   30
events          x x     x   x            x x x
tumbling 10     [ 0-10 )[ 10-20 )[ 20-30 )[ 30-
sliding 10/5    [ 0-10 )
                     [ 5-15 )
                          [ 10-20 )  ...
session gap 7   [x x     x   x]          [x x x]
```

```python run
def tumbling(t, size):
    return [t - t % size]

def sliding(t, size, slide):
    last = t - t % slide                  # the latest window start at or before t
    return [s for s in range(last, t - size, -slide) if s <= t < s + size][::-1]

def sessions(times, gap):
    out = []
    for t in sorted(times):
        if out and t - out[-1][1] < gap:
            out[-1][1] = t                # extend the current session
        else:
            out.append([t, t])            # start a new one
    return [tuple(s) for s in out]

times = [1, 2, 6, 9, 21, 23, 25]
print("tumbling 10:      ", {t: tumbling(t, 10) for t in times})
print("sliding 10 every 5:", {t: sliding(t, 10, 5) for t in times})
print("sessions, gap 7:  ", sessions(times, 7))
print("a late event at 15 merges them:", sessions(times + [15], 7))
```

Each window is state: per key and per window, the processor keeps an accumulator (a count, a sum, a
sketch) until it decides the window is finished. Deciding *when* is the hard part.

## Watermarks, triggers and late data

A window $[12{:}00, 12{:}05)$ is complete when no more events with event time before 12:05 will arrive.
The processor can never know that for certain, so it tracks an estimate. A **watermark** is a
monotonically increasing event-time value $W$ that flows through the dataflow with the meaning "no more
events with event time earlier than $W$ are expected". When the watermark passes a window's end, the
window's result is emitted.

* A **perfect watermark** is possible only when the source knows its ordering exactly (say, a single log
  whose records are in event-time order).
* A **heuristic watermark** is an estimate, commonly *the largest event time seen, minus a bound on
  delay*, or a source-specific model of how late data can be. Operators with several inputs take the
  minimum of their inputs' watermarks.

The watermark delay is a trade-off between **latency** (how long after a window ends its result appears)
and **completeness** (how many events miss their window). An event whose window has already been emitted is
**late**. Systems offer three answers to late data:

* **drop** it (and count drops, so that you know how much you lose);
* **allowed lateness**: keep a window's state for some extra time after the watermark passes, and emit an
  updated result for each late event;
* send it to a **side output** for separate handling (a correction job, an alert).

A **trigger** decides when a window emits results: once when the watermark passes its end (**on time**),
but optionally also **early** (every minute, for a live dashboard) and **late** (once per late event).
When a window emits several times, its results are either **accumulating** (each result includes
everything so far; downstream overwrites the previous value) or **discarding** (each result covers only
the new events; downstream adds them up). Choose according to what the sink does with repeated results.

```python run
import random
rng = random.Random(7)

def make_stream(n=5000):
    evs = []
    for i in range(n):
        t = i * 0.72                                   # event time, seconds (one hour in total)
        delay = rng.lognormvariate(0, 1.2)             # usually ~1 s, occasionally a minute or more
        evs.append((t + delay, t))
    return sorted(evs)                                 # arrival order

def run(evs, size, wm_delay):
    counts, emitted, late, latencies = {}, set(), 0, []
    max_seen = float("-inf")
    for t_proc, t in evs:
        w = t - t % size
        if w in emitted:
            late += 1                                  # its window already fired: drop it
            continue
        counts[w] = counts.get(w, 0) + 1
        max_seen = max(max_seen, t)
        watermark = max_seen - wm_delay
        for w0 in sorted(counts):                      # fire every window the watermark has passed
            if w0 + size <= watermark and w0 not in emitted:
                emitted.add(w0)
                latencies.append(t_proc - (w0 + size))
    return late, sum(latencies) / len(latencies)

evs = make_stream()
print(" watermark delay | late (dropped) events | mean result latency")
for d in (0, 2, 5, 15, 60):
    late, lat = run(evs, 60, d)
    print(f" {d:13} s | {late:10} ({late / len(evs):6.2%}) | {lat:8.1f} s")
```

A watermark that trusts the newest event completely drops about 2% of the events here (far more when
delays are longer or bursty); one that waits a minute loses nothing but delays every result by a minute. Real deployments choose a moderate delay and add
allowed lateness, so that rare stragglers produce a correction instead of vanishing.

:::example Choosing a watermark for a fraud dashboard
**Problem.** A dashboard shows payments per card per minute and an alert fires if a card has more than 20
payments in a minute. Measured delays: 99% of events arrive within 4 s, 99.99% within 90 s, and a few
arrive hours late after phones reconnect. Design the windows, watermark and lateness handling.

**Plan.** Separate the two uses: the alert needs low latency and can tolerate a rare miss; the dashboard
must eventually be correct.

**Solution.**

1. **Window:** tumbling 1-minute windows in event time, keyed by card.
2. **Watermark:** maximum event time seen minus 5 s. About 1% of events will be late for their window's
   on-time result, which then fires about 5 s after the minute ends.
3. **Early trigger** for the alert: fire as soon as a window's count exceeds 20, without waiting for the
   watermark. A fraud alert should never wait for completeness.
4. **Allowed lateness** of 2 minutes with **accumulating** late firings: each late event updates the
   window's count, and the dashboard overwrites its value. After that, window state is discarded.
5. **Side output** for events later than 2 minutes, written to a table that an hourly batch job uses to
   correct the stored per-minute counts.

**Check.** On-time results arrive about 5 s after each minute, 99.99% of events are reflected within 2
minutes, and the rest are still counted by the correction job. State is bounded: each card keeps at most
about three windows open at once (the current minute and up to two minutes of allowed lateness).
:::

## State, failures and exactly-once

A stream operator's state (window accumulators, per-card counters, join tables) lives in memory or in an
embedded store such as RocksDB (an LSM tree, data-360's lesson 3), **partitioned by key** across the
operator's parallel instances, as reduce partitions are in MapReduce. What happens when a machine fails?

Three delivery guarantees are possible:

| Guarantee | After a failure | Typical cause |
|---|---|---|
| **at most once** | some events never affect the result | state lost, input not replayed |
| **at least once** | some events affect the result twice | input replayed into state that already counted it |
| **exactly once** (effectively once) | every event affects the state exactly once | state and input position restored *together* |

"Exactly once" does not mean each event is *processed* once (after a crash, some are processed again); it
means the *state* reflects each event once. The trick is to save, **atomically**, the operator state *and*
the input offsets that produced it. On recovery, restore both and replay the log from the saved offsets.

```python run
from collections import Counter
events = ["a", "b", "a", "c", "a", "b"] * 50               # 300 events from a log
truth = Counter(events)

def run(save_state_every, commit_offset_every, crash_at=170):
    state, saved_state, committed = Counter(), Counter(), 0
    pos = 0
    crashed = False
    while pos < len(events):
        if pos == crash_at and not crashed:                 # crash: memory is lost
            crashed = True
            state = Counter(saved_state)
            pos = committed                                 # resume from the committed offset
            continue
        state[events[pos]] += 1
        pos += 1
        if pos % save_state_every == 0:
            saved_state = Counter(state)
        if pos % commit_offset_every == 0:
            committed = pos
    return state

for name, s, c in [("state saved more often than offsets", 10, 100),
                   ("offsets committed more often than state", 100, 10),
                   ("state and offsets saved together", 50, 50)]:
    st = run(s, c)
    diff = {k: st[k] - truth[k] for k in truth}
    print(f"{name:42} error per key: {diff}")
```

Saving the two separately either counts events twice (replaying input already reflected in the saved
state) or loses them (skipping input not reflected in it). Saving them together is exact.

**Consistent snapshots of a running dataflow.** In a pipeline of many parallel operators, "save
everything at the same moment" is the distributed snapshot problem, solved by K. Mani Chandy and Leslie
Lamport's snapshot algorithm (1985). Apache Flink uses a variant, **asynchronous barrier snapshotting**
(Paris Carbone and colleagues, 2015). The coordinator injects a numbered **barrier** into every source
partition, recording the source offsets. Barriers flow through the dataflow with the records. An operator
with several inputs **aligns**: once a barrier arrives on one input, it buffers that input's later records
until the same barrier has arrived on all inputs. Then it snapshots its state (asynchronously, by
copy-on-write) and forwards the barrier. When every sink has acknowledged the barrier, checkpoint $n$ is
complete: a consistent cut in which the state reflects exactly the records before the barrier in every
partition.

```text
 source A:  r r r |n| r r r       |n| = barrier n
 source B:  r r r r r |n| r r
                     \     /
              operator: after |n| from A, buffer A's records until |n| from B,
                        then snapshot state, forward |n|, resume
```

**Exactly-once output.** Restoring state does not un-send results that a sink already wrote to an
external system. Two remedies:

* **Idempotent sinks**: writes keyed so that repeating them is harmless (an upsert of
  `count[window, key] = 17`, not an append of `+1`).
* **Transactional sinks**: write results inside a transaction that commits only when the checkpoint
  completes (two-phase commit across the checkpoint; Kafka's transactional producer works this way).
  Readers that read only committed data never see results of a run that crashed. The price is latency:
  results appear once per checkpoint interval.

## Approximate state: sketches

Some stream questions need state proportional to the number of distinct keys: "how many distinct users
visited each page today?", "which items are the 100 most frequent?". With a billion distinct users, exact
answers need gigabytes per counter. A **sketch** is a small data structure that answers such a question
approximately, with a provable error bound, in a few kilobytes. The best sketches are also **mergeable**:
two sketches built on different parts of the stream combine into the sketch of the whole, exactly what a
combiner (lesson 1) or a parallel stream operator needs.

**Count-Min sketch** (Graham Cormode and S. Muthukrishnan, 2005) estimates the frequency of any item. It
is a $d \times w$ array of counters with $d$ independent hash functions. Adding item $x$ increments
$C[i][h_i(x)]$ in each row $i$; the estimate is $\min_i C[i][h_i(x)]$. Collisions only *add*, so the
estimate never undercounts, and with $w = \lceil e/\varepsilon \rceil$ and $d = \lceil \ln(1/\delta) \rceil$
it overcounts by at most $\varepsilon N$ (where $N$ is the total count) with probability at least
$1-\delta$. Merging adds the arrays.

**HyperLogLog** (Philippe Flajolet, Éric Fusy, Olivier Gandouet and Frédéric Meunier, 2007) estimates the
number of *distinct* items. Hash each item to a uniform 64-bit value. If you see items whose hashes start
with $k$ zero bits, you have probably seen about $2^k$ distinct items. One such observation is very noisy,
so HyperLogLog uses the first $p$ bits of the hash to pick one of $m = 2^p$ **registers**, and keeps in
each register the maximum "position of the first 1 bit" seen in the remaining bits. The estimate combines
the registers with a harmonic mean:

$$E = \alpha_m\, m^2 \Big/ \sum_{j=1}^{m} 2^{-M_j}, \qquad \alpha_m \approx \frac{0.7213}{1 + 1.079/m},$$

with a correction (linear counting on the number of empty registers) for small cardinalities. Its
standard error is about $1.04/\sqrt{m}$: with $m = 4096$ registers of 6 bits each, about 3 KB, the error
is about 1.6% whether you count a thousand or a billion distinct items. Merging takes the maximum of each
register.

```python run
import hashlib, math

def h64(x):
    return int.from_bytes(hashlib.blake2b(str(x).encode(), digest_size=8).digest(), "big")

class HLL:
    def __init__(self, p=12):
        self.p, self.m = p, 1 << p
        self.reg = [0] * self.m
    def add(self, x):
        v = h64(x)
        j = v >> (64 - self.p)                          # first p bits choose the register
        w = v & ((1 << (64 - self.p)) - 1)              # the remaining 64 - p bits
        rank = (64 - self.p) - w.bit_length() + 1       # position of the first 1 bit
        self.reg[j] = max(self.reg[j], rank)
    def merge(self, other):
        out = HLL(self.p)
        out.reg = [max(a, b) for a, b in zip(self.reg, other.reg)]
        return out
    def count(self):
        m = self.m
        e = 0.7213 / (1 + 1.079 / m) * m * m / sum(2.0 ** -r for r in self.reg)
        zeros = self.reg.count(0)
        if e <= 2.5 * m and zeros:                     # small range: linear counting
            e = m * math.log(m / zeros)
        return e

monday, tuesday = HLL(), HLL()
for u in range(0, 60_000):
    monday.add(f"user{u}")
for u in range(40_000, 100_000):                        # 20,000 users visited on both days
    tuesday.add(f"user{u}")
both = monday.merge(tuesday)
for name, s, true in [("Monday", monday, 60_000), ("Tuesday", tuesday, 60_000), ("either day", both, 100_000)]:
    est = s.count()
    print(f"{name:10}: estimate {est:9,.0f}, true {true:,}, error {est / true - 1:+.2%}")
print(f"memory: {monday.m} registers of 6 bits = {monday.m * 6 // 8:,} bytes per sketch")
```

The merged sketch answers "distinct users over both days" without double-counting the 20,000 who came
twice, something no pair of plain counters can do. Other sketches cover other questions: **Bloom filters**
for set membership, **t-digest** and **KLL** for quantiles (the 99th-percentile latency over a stream).

:::example Sizing sketches for a page-analytics stream
**Problem.** A stream of 10 billion page views per day over 50 million pages. You want (a) any page's
view count to within 0.001% of the day's total views, with 99.9% confidence, and (b) distinct visitors per
page per day to within about 2%. How much memory?

**Plan.** Use the Count-Min formulas for (a) and HyperLogLog's error formula for (b).

**Solution.**

```python run
import math
N = 10_000_000_000
eps, delta = 0.00001, 0.001
w, d = math.ceil(math.e / eps), math.ceil(math.log(1 / delta))
print(f"Count-Min: w = {w:,}, d = {d}, {w * d * 8 / 1e6:.1f} MB of 64-bit counters,"
      f" error at most {eps * N:,.0f} views")
m = 2 ** math.ceil(math.log2((1.04 / 0.02) ** 2))
print(f"HyperLogLog: m = {m} registers -> error {1.04 / math.sqrt(m):.2%}, {m * 6 / 8:,.0f} B per page")
print(f"for 50 million pages: {50e6 * m * 6 / 8 / 1e9:.0f} GB (sparse encoding shrinks rare pages)")
```

1. Count-Min: $w = \lceil e / 10^{-5} \rceil = 271{,}829$ and $d = \lceil \ln 1000 \rceil = 7$: about 15 MB,
   for *all* pages together, overcounting any page by at most 100,000 views.
2. HyperLogLog: 2% needs $m \geq (1.04/0.02)^2 \approx 2{,}704$, so $m = 4096$: about 3 KB per page.
3. 50 million pages times 3 KB is about 150 GB, too much for one machine but fine partitioned by page
   across a cluster. Real implementations store small sketches sparsely (a list of the few registers in
   use), so the many rarely visited pages cost far less than 3 KB.

**Check.** The Count-Min guarantee is relative to the *total* ($\varepsilon N$), so it is precise for
popular pages and useless for a page with 50 views; that is the right tool for heavy hitters, not for the
long tail. Exact distinct counts for every page would need to store every (page, user) pair seen: hundreds
of gigabytes even with compact encodings.
:::

:::warning Common mistakes
- **Windowing by processing time when you mean event time.** Results then depend on network delays and
  on when the job happened to run; replaying the same log gives different answers.
- **A watermark that is too aggressive.** "Maximum event time seen" with no delay drops every out-of-order
  event. Measure the delay distribution and count dropped events.
- **Unbounded state.** Windows that are never closed (no watermark progress, for example because one idle
  source partition never advances), per-key state for keys that never return, or joins without time bounds
  grow until the job runs out of memory. Use timers, time-to-live and bounded join windows.
- **Calling a system exactly-once end to end when only its state is.** A sink that appends without
  transactions or idempotence still writes duplicates after recovery.
- **Committing input offsets separately from state.** It turns a crash into double counting or loss, as
  the simulation showed.
- **Adding HyperLogLog estimates.** Distinct counts are not additive; merge the sketches, then estimate.
:::

:::quiz Quick check
- q: "With sliding windows of size 10 minutes that start every 2 minutes, how many windows does each event belong to?"
  options: ["1", "2", "5", "10"]
  answer: C
  solution: |
    1. A window starts every 2 minutes and lasts 10.
    2. An event at time t lies in every window whose start s satisfies t - 10 < s <= t.
    3. Starts are 2 minutes apart, so 10 / 2 = **5** of them fall in that interval.
- q: "A watermark is set to the largest event time seen minus 30 s. Which statements are true? Select all that apply."
  type: multi
  options: ["Results for a window are emitted about 30 s of event-time progress after the window ends", "An event arriving more than 30 s behind the newest event may be late", "No event can ever be late with this watermark", "Increasing the delay to 5 minutes reduces late events but increases result latency"]
  answer: [A, B, D]
  solution: |
    1. A: the window fires once the watermark, which trails the newest event time by 30 s, passes its end.
    2. B: if an event's window has already fired because newer events pushed the watermark past it, the event is late.
    3. C is false: a heuristic watermark cannot rule out arbitrarily delayed events.
    4. D: a longer delay waits longer before firing, catching more stragglers at the cost of latency.
- q: "A job saves its state every 10 s but commits its input offsets to the log every 60 s. After a crash it restores the latest state and resumes from the committed offset. What goes wrong?"
  options: ["Some events are never counted", "Some events are counted twice", "Nothing: state is newer than the offset", "The watermark goes backwards"]
  answer: B
  solution: |
    1. The restored state may include events processed after the last offset commit.
    2. Resuming from that older offset replays those events into a state that already counted them.
    3. So events are counted twice: **B**. The fix is to save state and offsets atomically, as one checkpoint.
- q: "Why is HyperLogLog well suited to a distributed stream job counting distinct users?"
  options: ["It stores every user id compactly", "Sketches from different partitions merge into the sketch of the union by taking register-wise maxima", "Its estimate is exact below a million users", "It needs no hash function"]
  answer: B
  solution: |
    1. Each parallel instance sees a different part of the stream; their distinct sets overlap.
    2. Adding their estimates would double-count shared users, but merging registers by maximum gives exactly the sketch of the union.
    3. So **B**. A is false (it stores no ids); C is false (it is approximate at all sizes, though very accurate when small); D is false (hashing is its core).
:::

## Exercises

:::exercise [easy] Assigning sliding windows
Write `window_starts(t, size, slide)` returning the sorted list of start times of all windows
`[s, s + size)` that contain the event time `t`, where window starts are the multiples of `slide`
(including negative ones). With `slide == size` this gives tumbling windows. Assume `size` is a multiple of
`slide` and all values are integers.

```python starter
def window_starts(t, size, slide):
    pass
```

```python tests
assert window_starts(7, 10, 10) == [0]
assert window_starts(10, 10, 10) == [10], "windows include their start, exclude their end"
assert window_starts(7, 10, 5) == [0, 5]
assert window_starts(12, 10, 2) == [4, 6, 8, 10, 12]
assert window_starts(3, 10, 5) == [-5, 0]
assert all(len(window_starts(t, 60, 15)) == 4 for t in range(0, 300, 7))
```

:::solution
```python
def window_starts(t, size, slide):
    last = t - t % slide                     # latest start at or before t
    first = last - size + slide              # earliest start whose window still contains t
    return list(range(first, last + 1, slide))
```
A window starting at `s` contains `t` exactly when `t - size < s <= t`. The latest such start is `t`
rounded down to a multiple of `slide`; stepping back by `slide` until the window would end at or before
`t` gives `size / slide` starts. Python's `%` returns a non-negative result for a positive `slide`, so
this works for negative times too.
:::
:::

:::exercise [easy] Session windows
Write `sessions(times, gap)` that groups event times (in any order) into session windows: sorted, a new
session starts when the next event comes `gap` or more after the previous event. Return a list of
`(first_time, last_time, count)` tuples.

```python starter
def sessions(times, gap):
    pass
```

```python tests
assert sessions([1, 2, 6, 9, 21, 23, 25], 6) == [(1, 9, 4), (21, 25, 3)]
assert sessions([25, 1, 23, 9, 6, 2, 21], 6) == [(1, 9, 4), (21, 25, 3)], "input order does not matter"
assert sessions([1, 2, 6, 9, 21, 23, 25], 7) == [(1, 9, 4), (21, 25, 3)]
assert sessions([1, 2, 6, 9, 15, 21, 23, 25], 7) == [(1, 25, 8)], "a late event can merge sessions"
assert sessions([0, 5], 5) == [(0, 0, 1), (5, 5, 1)], "a gap of exactly `gap` splits"
assert sessions([], 3) == []
```

:::solution
```python
def sessions(times, gap):
    out = []
    for t in sorted(times):
        if out and t - out[-1][1] < gap:
            first, _, count = out[-1]
            out[-1] = (first, t, count + 1)
        else:
            out.append((t, t, 1))
    return out
```
After sorting, each event either continues the current session (it is less than `gap` after the previous
event) or starts a new one. The fourth test shows why session windows are awkward in streaming: the event
at 15, if it arrives late, merges two sessions that may already have been reported, so the processor must
retract or update both earlier results.
:::
:::

:::exercise [medium] Windowed counts with a watermark
Events arrive as a list of event times, in arrival order. Write `windowed_counts(events, size, delay)` for
tumbling windows of `size`. For each event: if its window has already been emitted, count it as dropped;
otherwise add it to its window's count, update the maximum event time seen, set the watermark to
`max_seen - delay`, and emit (in order of window start) every open window whose end `start + size` is at
most the watermark. At the end of the stream, emit all remaining open windows in order. Return
`(emitted, dropped)`, where `emitted` is the list of `(start, count)` pairs in emission order.

```python starter
def windowed_counts(events, size, delay):
    pass
```

```python tests
ev = [1, 3, 12, 4, 15, 25, 8, 31]
assert windowed_counts(ev, 10, 0) == ([(0, 2), (10, 2), (20, 1), (30, 1)], 2), "4 and 8 arrive after window 0 fired"
assert windowed_counts(ev, 10, 20) == ([(0, 4), (10, 2), (20, 1), (30, 1)], 0)
assert windowed_counts([], 10, 5) == ([], 0)
assert windowed_counts([5, 5, 5], 10, 0) == ([(0, 3)], 0), "flushed at the end of the stream"
emitted, dropped = windowed_counts(list(range(100)), 10, 0)
assert emitted == [(s, 10) for s in range(0, 100, 10)] and dropped == 0
```

:::hint
Keep a dict of open windows, a set of emitted window starts, and `max_seen`. After each accepted event,
loop over `sorted(open_windows)` and pop those whose end is `<= watermark`.
:::

:::solution
```python
def windowed_counts(events, size, delay):
    open_w, done, emitted, dropped = {}, set(), [], 0
    max_seen = float("-inf")
    for t in events:
        w = t - t % size
        if w in done:
            dropped += 1
            continue
        open_w[w] = open_w.get(w, 0) + 1
        max_seen = max(max_seen, t)
        watermark = max_seen - delay
        for s in sorted(open_w):
            if s + size <= watermark:
                emitted.append((s, open_w.pop(s)))
                done.add(s)
    for s in sorted(open_w):
        emitted.append((s, open_w[s]))
    return emitted, dropped
```
With no delay, event 12 pushes the watermark to 12, which closes window `[0, 10)` with two events (1 and
3); the events at 4 and 8 then arrive too late. With a 20-unit delay, window `[0, 10)` stays open until an event at 30 or
later arrives, so 8 is counted. Firing windows only when the watermark passes their *end* is what makes
the result "complete as far as we know"; the end-of-stream flush corresponds to the final watermark of
$+\infty$ that a bounded source sends when it finishes.
:::
:::

:::exercise [medium] A Count-Min sketch
Write a class `CountMin(w, d)` with `add(item, count=1)` and `estimate(item)`. Row `i` uses the hash
`h(i, item) % w`, with the given `h`. `add` increments one counter per row; `estimate` returns the
minimum of the item's counters. Also write `merge(other)`, returning a new sketch whose counters are the
element-wise sums (both sketches have the same `w` and `d`).

```python starter
import hashlib

def h(i, item):
    return int.from_bytes(hashlib.blake2b(f"{i}:{item}".encode(), digest_size=8).digest(), "big")

class CountMin:
    def __init__(self, w, d):
        self.w, self.d = w, d
        self.table = [[0] * w for _ in range(d)]

    def add(self, item, count=1):
        pass

    def estimate(self, item):
        pass

    def merge(self, other):
        pass
```

```python tests
import math, random
from collections import Counter
rng = random.Random(3)
stream = [f"p{int(rng.paretovariate(1.1))}" for _ in range(50_000)]
true = Counter(stream)
eps, delta = 0.002, 0.01
cm = CountMin(math.ceil(math.e / eps), math.ceil(math.log(1 / delta)))
for x in stream:
    cm.add(x)
assert all(cm.estimate(x) >= c for x, c in true.items()), "never undercounts"
bad = sum(cm.estimate(x) - c > eps * len(stream) for x, c in true.items())
assert bad <= delta * len(true) + 1, f"{bad} items exceed the error bound"
for x, c in true.most_common(5):
    assert cm.estimate(x) - c <= eps * len(stream)
a, b = CountMin(50, 4), CountMin(50, 4)
for x in stream[:1000]: a.add(x)
for x in stream[1000:2000]: b.add(x)
both = CountMin(50, 4)
for x in stream[:2000]: both.add(x)
assert a.merge(b).table == both.table, "merge = sketch of the concatenated stream"
assert cm.estimate("never-seen") <= eps * len(stream)
```

:::hint
`add` is one loop over the rows: `self.table[i][h(i, item) % self.w] += count`. `estimate` is a `min`
over the same positions.
:::

:::solution
```python
import hashlib

def h(i, item):
    return int.from_bytes(hashlib.blake2b(f"{i}:{item}".encode(), digest_size=8).digest(), "big")

class CountMin:
    def __init__(self, w, d):
        self.w, self.d = w, d
        self.table = [[0] * w for _ in range(d)]

    def add(self, item, count=1):
        for i in range(self.d):
            self.table[i][h(i, item) % self.w] += count

    def estimate(self, item):
        return min(self.table[i][h(i, item) % self.w] for i in range(self.d))

    def merge(self, other):
        out = CountMin(self.w, self.d)
        out.table = [[a + b for a, b in zip(r1, r2)] for r1, r2 in zip(self.table, other.table)]
        return out
```
Each counter holds the true count of the item plus the counts of other items that hash to the same cell,
so every row overestimates and the minimum is the tightest overestimate. In one row, the expected excess
is at most $N/w$; by Markov's inequality it exceeds $eN/w = \varepsilon N$ with probability at most $1/e$,
and the chance that *all* $d$ independent rows do is at most $e^{-d} \leq \delta$. Because the sketch is
linear (counts are added), sketches built on separate partitions merge by adding their tables.
:::
:::

:::exercise [hard] HyperLogLog
Write a class `HLL(p)` with `m = 2 ** p` registers, `add(x)`, `count()` and `merge(other)`, using the given
64-bit hash `h64`. For `add`: the first `p` bits of the hash pick register `j`; in the remaining `64 - p`
bits `w`, the rank is `(64 - p) - w.bit_length() + 1`; register `j` keeps the maximum rank seen. `count()`
returns $E = \alpha_m m^2 / \sum_j 2^{-M_j}$ with $\alpha_m = 0.7213/(1 + 1.079/m)$, except that if
$E \leq 2.5m$ and some registers are zero it returns $m \ln(m / \text{zeros})$. `merge` returns a new
sketch of register-wise maxima.

```python starter
import hashlib, math

def h64(x):
    return int.from_bytes(hashlib.blake2b(str(x).encode(), digest_size=8).digest(), "big")

class HLL:
    def __init__(self, p=12):
        pass

    def add(self, x):
        pass

    def count(self):
        pass

    def merge(self, other):
        pass
```

```python tests
s = HLL(12)
assert len(s.reg) == 4096 and s.count() == 0
for i in range(100_000):
    s.add(f"u{i}")
assert abs(s.count() / 100_000 - 1) < 0.05, s.count()
for i in range(50_000):
    s.add(f"u{i}")                        # duplicates change nothing
assert abs(s.count() / 100_000 - 1) < 0.05
small = HLL(10)
for i in range(300):
    small.add(i)
assert abs(small.count() / 300 - 1) < 0.05, "linear counting for small sets"
a, b, u = HLL(10), HLL(10), HLL(10)
for i in range(5000):
    a.add(i); u.add(i)
for i in range(3000, 9000):
    b.add(i); u.add(i)
assert a.merge(b).reg == u.reg, "merge is exactly the sketch of the union"
assert abs(a.merge(b).count() / 9000 - 1) < 0.1
```

:::hint
`j = v >> (64 - p)` and `w = v & ((1 << (64 - p)) - 1)`. If `w == 0` the rank is `64 - p + 1`, which the
formula gives automatically because `(0).bit_length() == 0`. An empty sketch has all registers zero, so the
linear-counting branch gives $m \ln(m/m) = 0$.
:::

:::solution
```python
import hashlib, math

def h64(x):
    return int.from_bytes(hashlib.blake2b(str(x).encode(), digest_size=8).digest(), "big")

class HLL:
    def __init__(self, p=12):
        self.p = p
        self.m = 1 << p
        self.reg = [0] * self.m

    def add(self, x):
        v = h64(x)
        j = v >> (64 - self.p)
        w = v & ((1 << (64 - self.p)) - 1)
        rank = (64 - self.p) - w.bit_length() + 1
        if rank > self.reg[j]:
            self.reg[j] = rank

    def count(self):
        m = self.m
        alpha = 0.7213 / (1 + 1.079 / m)
        e = alpha * m * m / sum(2.0 ** -r for r in self.reg)
        zeros = self.reg.count(0)
        if e <= 2.5 * m and zeros:
            return m * math.log(m / zeros)
        return e

    def merge(self, other):
        out = HLL(self.p)
        out.reg = [max(a, b) for a, b in zip(self.reg, other.reg)]
        return out
```
Each register estimates, from the longest run of leading zeros among the hashes routed to it, the
logarithm of how many distinct items it saw; the harmonic mean in the estimator damps the effect of a
single unlucky register, and $\alpha_m$ corrects the bias. Duplicates hash to the same value and so never
change a register, which is why the count ignores them. For small sets many registers stay empty and the
raw estimator is biased, so linear counting (how many of $m$ buckets a set of balls leaves empty) takes
over. A register's value depends only on the maximum over the items it saw, so the maximum of two sketches'
registers is exactly the sketch of the union of their inputs.
:::
:::

:::exercise [hard] Exactly-once with checkpoints and a transactional sink
A job reads `events` (a list of keys) from a log, keeps running counts per key, and for each event sends
`(key, new_count)` to a sink. It checkpoints after every `every` events: it saves a copy of the counts
together with the current offset. At position `crash_at` (before processing that event), it crashes once:
the counts are restored from the last checkpoint (empty counts and offset 0 if there is none) and
processing resumes from the checkpoint's offset. Write `run_job(events, every, crash_at, mode)` returning
`(counts, sink)`. In mode `"at_least_once"`, each output goes straight into `sink`. In mode
`"exactly_once"`, outputs go into a pending buffer that is appended to `sink` when a checkpoint is taken
and discarded at the crash; at the end of the stream, the remaining buffer is committed.

```python starter
def run_job(events, every, crash_at, mode):
    pass
```

```python tests
from collections import Counter
ev = ["a", "b", "a", "c", "a", "b", "b", "a"]
clean, sink_clean = run_job(ev, 3, None, "exactly_once")
assert clean == Counter(ev) and len(sink_clean) == len(ev)
c1, s1 = run_job(ev, 3, 5, "at_least_once")
assert c1 == Counter(ev), "state is exact either way"
assert len(s1) == len(ev) + 2, "events 3 and 4 were processed twice and their outputs sent twice"
c2, s2 = run_job(ev, 3, 5, "exactly_once")
assert c2 == Counter(ev) and s2 == sink_clean, "the sink sees exactly the outputs of a run with no crash"
c3, s3 = run_job(ev, 3, 2, "at_least_once")
assert c3 == Counter(ev) and len(s3) == len(ev) + 2, "no checkpoint yet: replay from offset 0"
big = [f"k{i % 7}" for i in range(1000)]
assert run_job(big, 50, 777, "exactly_once")[1] == run_job(big, 50, None, "exactly_once")[1]
```

:::hint
Keep `pos`, `counts`, a saved `(offset, counts copy)` pair, `pending` and a `crashed` flag in one loop
`while pos < len(events)`. Take the checkpoint *after* processing the event that makes `pos` a multiple of
`every`; in exactly-once mode, commit the pending outputs at that same moment.
:::

:::solution
```python
from collections import Counter

def run_job(events, every, crash_at, mode):
    counts, sink, pending = Counter(), [], []
    saved_offset, saved_counts = 0, Counter()
    pos, crashed = 0, False
    while pos < len(events):
        if pos == crash_at and not crashed:
            crashed = True
            counts = Counter(saved_counts)          # restore state...
            pos = saved_offset                      # ...and the input position, together
            pending = []                            # uncommitted outputs are aborted
            continue
        key = events[pos]
        counts[key] += 1
        out = (key, counts[key])
        if mode == "at_least_once":
            sink.append(out)
        else:
            pending.append(out)
        pos += 1
        if pos % every == 0:                        # checkpoint: state + offset (+ commit outputs)
            saved_offset, saved_counts = pos, Counter(counts)
            sink.extend(pending)
            pending = []
    sink.extend(pending)                            # final checkpoint at the end of the stream
    return counts, sink
```
Restoring counts and offset together makes the *state* exact in both modes: the replayed events were not
in the saved counts. But in at-least-once mode the outputs of the replayed events (positions 3 and 4 in
the second test) had already reached the sink, so it receives them twice. The transactional sink holds
outputs until the checkpoint that covers them completes, and a crash aborts the open transaction, so the
sink's contents are identical to a run without failures. This is the two-phase-commit sink of Flink and
Kafka transactions in miniature, and its cost is visible too: outputs reach the sink only at checkpoints.
:::
:::

:::summary
- A **stream** is an unbounded sequence of events, usually stored in a partitioned, replayable **log**
  with offsets; stream processors run stateful dataflows over it.
- **Event time** (when it happened) differs from **processing time** (when it is seen); events arrive late
  and out of order, so analyses use event-time **windows**: **tumbling**, **sliding** and **session**.
- A **watermark** estimates event-time progress and decides when windows fire; its delay trades
  **latency** against **completeness**. **Triggers**, **allowed lateness** and **side outputs** handle
  early results and late data.
- **Exactly-once state** comes from saving operator state and input offsets **atomically** in consistent
  snapshots (aligned **barriers**); **exactly-once output** needs **idempotent** or **transactional** sinks.
- **Sketches** keep bounded, mergeable approximate state: **Count-Min** for frequencies (error
  $\varepsilon N$), **HyperLogLog** for distinct counts (error about $1.04/\sqrt{m}$); merge sketches, never
  add their estimates.
:::
