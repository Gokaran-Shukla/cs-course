---
title: "Reliability and observability"
minutes: 95
objectives:
  - "Define availability, SLIs, SLOs and SLAs, and compute error budgets and burn rates"
  - "Design alerts that page on real user impact, using multiwindow burn-rate rules"
  - "Instrument a system with metrics, structured logs and traces, and compute percentiles from histograms"
  - "Use timeouts, retries with backoff and jitter, and circuit breakers to contain failures"
  - "Run an incident and analyse its timeline in a blameless postmortem"
---

It is three in the morning and your phone wakes you: *checkout error rate 2%*. Is that a
disaster or a blip? Should you wake your team, roll back last night's release, or go back to
sleep? Which of the thirty services involved is to blame, and how would you even find out? Every
system that people depend on eventually puts someone in this position. The teams that handle it
well decided in advance, in numbers, how reliable the system needs to be; they built the system
so that it can explain its own behaviour; and they practised what to do when it fails. This
lesson covers all three: **service level objectives** and error budgets, **observability**
through metrics, logs and traces, the patterns that stop one failure from becoming many, and
**incident response**. The main reference is the *Site Reliability Engineering* book and its
companion *The Site Reliability Workbook*, edited by Betsy Beyer and colleagues.

## Availability and the nines

**Availability** is the fraction of time (or of requests) for which a system does its job.
It is quoted in "nines": 99.9% is "three nines". Each extra nine divides the allowed downtime by
ten, and usually multiplies the cost of achieving it.

```python run
for nines, a in [(2, 0.99), (3, 0.999), (3.5, 0.9995), (4, 0.9999), (5, 0.99999)]:
    year_h = (1 - a) * 365.25 * 24
    month_min = (1 - a) * 30 * 24 * 60
    print(f"{a:.3%}  down {year_h:7.2f} h/year  = {month_min:7.1f} min per 30 days")
```

Two quantities describe failures over time. The **mean time between failures** (MTBF) is the
average time a system runs before it fails; the **mean time to repair** or recover (MTTR) is the
average time to restore it. In the long run,

$$ \text{availability} = \frac{\text{MTBF}}{\text{MTBF} + \text{MTTR}}. $$

A service that fails once a month (MTBF about 720 hours) and takes 4 hours to fix is up
$720/724 \approx 99.45\%$ of the time; cutting repair time to 20 minutes gives
$720/720.33 \approx 99.95\%$. Recovering faster is often far cheaper than failing less often,
which is why so much of this lesson is about detecting, diagnosing and mitigating quickly.

## SLIs, SLOs and error budgets

Reliability targets need precise definitions, in three layers:

* A **service level indicator** (SLI) is a measured quantity that reflects what users
  experience, usually a ratio: $\text{SLI} = \text{good events} / \text{valid events}$. For
  example, the fraction of checkout requests that succeed *and* respond within 500 ms, measured
  at the load balancer.
* A **service level objective** (SLO) is a target for an SLI over a time window: "99.9% of
  checkout requests are good, over each rolling 30 days".
* A **service level agreement** (SLA) is a contract with customers, with consequences
  (refunds, credits) if it is missed. SLAs are looser than SLOs, so the team is warned long before
  the contract is at risk.

Why not aim for 100%? Because users cannot tell 99.99% from 100% (their own phone network fails
more often than that), because every nine costs a great deal, and because 100% would forbid
change, and every release carries some risk. The SLO turns this into a number the whole
organisation can reason with: the **error budget** is $1 - \text{SLO}$, the amount of
unreliability you are *allowed*. With a 99.9% SLO and 10 million requests a month, the budget is
10,000 bad requests. While budget remains, the team ships features as fast as it likes; when it
runs out, an agreed **error budget policy** applies: freeze risky releases and spend the effort on
reliability until the budget recovers. Reliability and feature speed stop being an argument and
become a dial.

How fast the budget is being spent is the **burn rate**: the observed error rate divided by the
error rate the SLO allows. A burn rate of 1 uses the whole budget in exactly one window; a burn
rate of 10 uses a 30-day budget in 3 days.

### Alerts that mean something

Alerting on causes ("CPU above 90%") produces pages that do not matter and misses failures nobody
predicted. Alert instead on **symptoms**: SLO burn. But a simple threshold ("error rate above
0.1% over 5 minutes") pages for every short blip, while a long window detects real problems only
hours late. The SRE workbook's answer is **multiwindow, multi-burn-rate alerting**: page when the
burn rate is high over a long window (so the problem is significant) *and* over a short window (so
it is still happening). Its recommended starting point for a 30-day SLO:

| Severity | Long window | Short window | Burn rate | Budget used when it fires |
|---|---|---|---|---|
| page | 1 hour | 5 minutes | 14.4 | 2% |
| page | 6 hours | 30 minutes | 6 | 5% |
| ticket | 3 days | 6 hours | 1 | 10% |

(14.4 is the burn rate that spends 2% of a 30-day budget in one hour: $0.02 \times 720 / 1$.)

:::example An incident against the error budget
**Problem.** Checkout has a 99.9% SLO over 30 days and serves 1,000 requests a minute. Normally
0.02% of requests fail. On day 12 a bad configuration makes 10% fail for 70 minutes before it is
rolled back. How much of the month's budget did the incident use, when would the 1-hour/5-minute
page have fired, and would a naive "error rate above 0.1% for 1 minute" alert have been better?

**Plan.** Simulate the month minute by minute, compute burn rates over sliding windows with
cumulative sums, and find the first minute each alert condition holds.

**Solution.**

1. Build arrays of requests and errors per minute, with the incident from minute
   $12 \times 1440 + 600$ for 70 minutes.
2. Budget used = total errors / (allowed error rate × total requests).
3. Burn rate over a window = (errors in window / requests in window) / 0.001.

```python run
import numpy as np

rng = np.random.default_rng(1)
minutes = 30 * 24 * 60
requests = np.full(minutes, 1000)
rate = np.full(minutes, 0.0002)
start = 12 * 1440 + 600
rate[start:start + 70] = 0.10                              # the incident
errors = rng.binomial(requests, rate)

slo = 0.999
budget = (1 - slo) * requests.sum()
print(f"budget {budget:,.0f} bad requests; used {errors.sum():,} "
      f"= {errors.sum() / budget:.0%} (incident alone: {errors[start:start + 70].sum() / budget:.0%})")

def burn(window):
    ce, cr = np.cumsum(errors), np.cumsum(requests)
    e = ce[window:] - ce[:-window]
    r = cr[window:] - cr[:-window]
    out = np.zeros(minutes)
    out[window:] = (e / r) / (1 - slo)                     # burn rate ending at each minute
    return out

page = (burn(60) >= 14.4) & (burn(5) >= 14.4)
first = np.argmax(page)
print(f"multiwindow page fires {first - start} min after the incident starts")
print(f"and stops {np.where(page)[0][-1] - (start + 70)} min after it ends")

naive = errors / requests > 0.001
print(f"naive 1-minute alert fires on {naive.sum() - naive[start:start + 70].sum()} "
      f"minutes outside the incident (false pages)")
```

**Check.** The 70-minute incident alone used about a sixth (16%) of the month's budget, and the
background errors another fifth; four more incidents like it would exhaust the budget and trigger
the error budget policy, so it deserved a page. The multiwindow alert fired about 8 minutes in, as soon as the 1-hour window had
gathered 2% of the budget, and stopped a few minutes after the rollback because the 5-minute
window cleared. The naive alert also caught the incident, but random fluctuations of a 0.02%
error rate at 1,000 requests a minute sometimes produce two errors in one minute, so it would
also have paged on hundreds of quiet minutes: alert fatigue, the reason pages get ignored.
:::

## Observability: metrics, logs and traces

A system is **observable** if you can work out what is happening inside it from the data it
emits, including for failures nobody anticipated. **Monitoring** watches for known problems;
observability lets you ask new questions. The data comes in three main forms, often called the
three pillars.

**Metrics** are numbers aggregated over time, cheap to store and fast to query: requests per
second, error counts, queue length, latency distributions. Common types are **counters** (only go
up: requests served), **gauges** (go up and down: memory in use) and **histograms** (counts of
observations in buckets: how many requests took 0-50 ms, 50-100 ms, ...). Useful checklists for
what to measure are the **four golden signals** from the SRE book (latency, traffic, errors,
saturation), the **RED method** for request-driven services (rate, errors, duration), and Brendan
Gregg's **USE method** for resources (utilisation, saturation, errors).

**Logs** are records of individual events. In se-270, lesson 4 you used **structured logging**:
key-value records rather than free text, so that machines can filter and aggregate them. Logs give
detail but are expensive at volume.

**Traces** follow one request through every service it touches (next section).

A key rule for metrics is: **never alert or set objectives on averages of latency**. Latency
distributions are skewed, so the mean hides the slow tail that users notice, and averages cannot
be combined into percentiles. Metric systems such as Prometheus record histograms instead and
estimate percentiles from the bucket counts, interpolating linearly within a bucket:

```python run
import numpy as np

rng = np.random.default_rng(5)
latency = np.concatenate([rng.lognormal(np.log(40), 0.4, 9_700),     # most requests
                          rng.lognormal(np.log(900), 0.3, 300)])    # a slow 3%
bounds = [25, 50, 100, 250, 500, 1000, 2500, float("inf")]           # bucket upper limits
cumulative = [(b, int((latency <= b).sum())) for b in bounds]        # as a server exports them
print("bucket counts (le = 'less than or equal'):", cumulative)

def histogram_quantile(q, buckets):
    total = buckets[-1][1]
    rank = q * total
    prev_bound, prev_count = 0.0, 0
    for bound, count in buckets:
        if count >= rank:
            if bound == float("inf"):
                return prev_bound                   # cannot interpolate into +Inf
            return prev_bound + (bound - prev_bound) * (rank - prev_count) / (count - prev_count)
        prev_bound, prev_count = bound, count

print(f"mean {latency.mean():.0f} ms  <- looks healthy")
for q in (0.5, 0.9, 0.99):
    print(f"p{q * 100:g}: estimate {histogram_quantile(q, cumulative):6.0f} ms, "
          f"exact {np.quantile(latency, q):6.0f} ms")
```

The mean (about 70 ms) describes no actual user; the p99 shows that one request in a hundred
takes about a second. The histogram estimates are approximate (accuracy depends on where the
bucket boundaries fall, so put boundaries near your SLO threshold), but they can be added across
servers and time, which exact percentiles cannot.

:::note Cardinality
Every distinct combination of metric labels is a separate time series. Labelling a request
counter with `status` and `endpoint` is fine; labelling it with `user_id` creates millions of
series and can bring down the metrics system. Put high-cardinality detail in logs and traces.
:::

## Distributed tracing

When one user request crosses ten services, the logs of each service show only a fragment.
**Distributed tracing**, pioneered by systems such as Dapper (Benjamin Sigelman and colleagues,
2010) and now standardised by **OpenTelemetry**, stitches the fragments together. The first
service creates a **trace id** and passes it, in a request header, to every service it calls.
Each unit of work records a **span**: its trace id, its own span id, its **parent** span id, a
name, a start and end time, and attributes. The spans of one trace form a tree, usually drawn as
a waterfall:

```text
checkout            |=========================================|  420 ms
  auth              |====|                                       40 ms
  cart              |    |========|                              90 ms
  pricing           |             |=======================|     290 ms
    tax-service     |             |==|                           30 ms
    fx-rates        |                |==================|        240 ms   <- the slow part
  audit-log         |             |===|                          35 ms
```

Two questions are asked of almost every slow trace. **Where does the time go?** Each span's
**self time** is its duration minus the time covered by its children. **What decides the
end-to-end latency?** The **critical path**: starting at the root, follow the child that finished
last, repeatedly. Speeding up spans off the critical path (`audit-log` here runs in parallel)
does not help; the same insight as the pipeline critical path of lesson 4.

```python run
spans = [  # (id, parent, name, start_ms, end_ms)
    (1, None, "checkout", 0, 420), (2, 1, "auth", 0, 40), (3, 1, "cart", 40, 130),
    (4, 1, "pricing", 130, 420), (5, 4, "tax-service", 130, 160),
    (6, 4, "fx-rates", 160, 400), (7, 1, "audit-log", 130, 165),
]
children = {}
for s in spans:
    children.setdefault(s[1], []).append(s)

def self_time(span):
    covered, cur_end = 0, span[3]
    for c in sorted(children.get(span[0], []), key=lambda c: c[3]):
        start, end = max(c[3], cur_end), min(c[4], span[4])
        if end > start:
            covered += end - start
            cur_end = end
    return (span[4] - span[3]) - covered

path, s = [], children[None][0]
while True:
    path.append(s[2])
    kids = children.get(s[0], [])
    if not kids:
        break
    s = max(kids, key=lambda c: c[4])
for sp in spans:
    print(f"{sp[2]:12} duration {sp[4] - sp[3]:4} ms   self {self_time(sp):4} ms")
print("critical path:", " -> ".join(path))
```

`fx-rates` has by far the largest self time and is on the critical path: that is where to look.
Tracing also connects the pillars: a log line or an exemplar on a metric that carries the trace id
lets you jump from "p99 went up" to an actual slow request and its waterfall.

## Designing for failure

In a distributed system something is always failing. Good design limits how far each failure
spreads. Four tools do most of the work, and each has a trap.

**Timeouts.** Every network call needs one; a call without a timeout can wait forever, holding a
thread, a connection and memory, until the caller runs out and fails too. Set timeouts from the
callee's measured latency (a little above its p99.9) and make sure they shrink along a call chain:
a caller that gives up after 1 s gains nothing from a callee that keeps trying for 5 s.

**Retries** recover from transient failures, but they multiply load at the worst moment. If each
of three layers retries three times, one user request can become $3^3 = 27$ requests at the
bottom layer, against a service that is failing *because* it is overloaded: a **retry storm**.
Retry only idempotent operations (lesson 2), retry at one layer, cap the attempts, use a **retry
budget** (say, retries may add at most 10% to traffic), and wait between attempts with
**exponential backoff with jitter**: wait a random time between 0 and $\min(\text{cap},
\text{base} \cdot 2^{k})$ before attempt $k$, so that thousands of clients that failed together do
not all retry together.

**Circuit breakers** (popularised by Michael Nygard's *Release It!*) stop calling a dependency that
is clearly failing. A breaker is a state machine (lesson 1): **closed** (calls pass; count
failures), **open** after too many failures (calls fail immediately, without touching the
dependency, giving it room to recover), and **half-open** after a cool-down (let one trial call
through; success closes the breaker, failure opens it again). You will build one in the exercises.

**Load shedding and graceful degradation.** An overloaded service should reject some requests
quickly (with a "try later" status) rather than serve all of them slowly, and should drop optional
work first: show the product page without recommendations rather than not at all.

```python run
import random

def simulate(jitter, clients=1000, capacity=20, slot=0.1, base=0.1, cap=6.4, horizon=60.0):
    """All clients fail at t=0 and retry with exponential backoff. The server can serve
    `capacity` requests in each 0.1 s slot; any more requests in that slot fail."""
    random.seed(0)
    pending = [(0.0, 0) for _ in range(clients)]        # (time of next attempt, attempts so far)
    load, served_at, attempts = {}, [], 0
    while pending:
        pending.sort()
        t, k = pending.pop(0)
        if t > horizon:
            break
        attempts += 1
        s = int(t / slot)
        load[s] = load.get(s, 0) + 1
        if load[s] <= capacity:
            served_at.append(t)
            continue
        delay = min(cap, base * 2 ** k)
        pending.append((t + (random.uniform(0, delay) if jitter else delay), k + 1))
    done = sorted(served_at)
    t99 = f"{done[int(0.99 * clients) - 1]:.1f} s" if len(done) >= 0.99 * clients else "never"
    return attempts, len(done), t99

for jitter in (False, True):
    attempts, served, t99 = simulate(jitter)
    print(f"jitter={jitter!s:5}  attempts {attempts:6}  served in 60 s: {served:4} of 1000"
          f"   99% served after {t99}")
```

Without jitter, every client that failed together retries at exactly the same instant, so each
retry wave hits the server as one spike: twenty are served, the rest fail again together, and after
a minute most clients are still waiting, having sent twelve thousand requests. With **full
jitter** the same clients, with the same backoff, spread out across each delay interval; all of
them are served within about eight seconds, with half the attempts.

## Incident response and blameless postmortems

An **incident** is an unplanned event that degrades service enough to need a coordinated
response. Mature teams run incidents with a few explicit roles, borrowed from emergency services'
incident command systems:

* the **incident commander** coordinates and decides; they do not debug;
* the **operations lead** (and helpers) investigate and change the system;
* the **communications lead** keeps users and stakeholders updated on a regular schedule;
* a **scribe** keeps the timeline.

The first priority is to **mitigate**: stop the harm (roll back, fail over, turn off the feature
flag, shed load), *then* find the root cause. A rollback that restores service in five minutes
beats a perfect fix in two hours. This is why lesson 4's practices (small releases, flags,
fast rollbacks) are reliability practices too.

Afterwards the team writes a **postmortem** (or incident review): what happened, the impact, the
timeline, the contributing factors, what went well, and concrete actions with owners. It must be
**blameless**: it assumes people acted reasonably given what they knew at the time, and asks why
the *system* made the mistake easy and its consequences large. Richard Cook's short paper *How
Complex Systems Fail* and Sidney Dekker's *The Field Guide to Understanding 'Human Error'* explain
why: failures in complex systems have several contributing causes, and blaming the last person to
touch them only teaches people to hide information. "Engineer ran the wrong command" leads
nowhere; "the tool accepted a command that deleted production data with no confirmation, and
backups had not been restored in a test for a year" leads to fixes.

The timeline yields the numbers that tell you where to improve: **time to detect** (from start of
impact to the first alert or report), **time to mitigate** (to the end of user impact) and **time to
resolve** (to the permanent fix).

:::example Analyse an incident timeline
**Problem.** Here is the scribe's timeline (times in UTC) for an incident. Compute time to detect,
time to acknowledge, time to mitigate and time to resolve, and say where the biggest delay was.

**Plan.** Parse the events, find the timestamps of the key event kinds, and subtract.

**Solution.**

1. Store the timeline as (time, kind, text) records.
2. Look up the first event of each kind.
3. Report the intervals from the start of impact.

```python run
from datetime import datetime

timeline = [
    ("02:14", "deploy",      "release 4.12 rolled out to all regions"),
    ("02:15", "impact",      "checkout errors rise to 2%"),
    ("02:31", "alert",       "SLO burn-rate page fires"),
    ("02:38", "ack",         "on-call engineer acknowledges"),
    ("02:52", "diagnosis",   "errors correlate with release 4.12"),
    ("02:58", "mitigation",  "rollback to 4.11 started"),
    ("03:06", "recovered",   "error rate back to baseline"),
    ("09:40", "resolved",    "fix for config parsing merged and deployed"),
]
t = {kind: datetime.strptime(hhmm, "%H:%M") for hhmm, kind, _ in timeline}
mins = lambda a, b: int((t[b] - t[a]).total_seconds() // 60)
print("time to detect:     ", mins("impact", "alert"), "min")
print("time to acknowledge:", mins("alert", "ack"), "min")
print("time to diagnose:   ", mins("ack", "diagnosis"), "min")
print("time to mitigate:   ", mins("impact", "recovered"), "min (user impact)")
print("time to resolve:    ", mins("impact", "resolved"), "min")
```

**Check.** Users were affected for 51 minutes. The largest single delay was detection (16
minutes), followed by diagnosis (14 minutes) which only needed someone to notice the release one
minute before the impact. Good actions: a faster burn-rate alert window for checkout, a dashboard
annotation for every release, and automatic canary analysis (lesson 4) that would have stopped
4.12 in one region before it reached all of them. None of the actions is "be more careful".
:::

:::warning Common mistakes
1. **Aiming for 100%.** It is unachievable and forbids change. Pick an SLO users would notice
   missing, and spend the error budget deliberately.
2. **SLIs measured in the wrong place.** Server CPU or "process is up" does not show what users
   experience; measure success and latency of requests, as close to the user as practical.
3. **Alerting on causes or on short noisy windows.** Page on SLO burn with multiwindow rules;
   send everything else to dashboards or tickets.
4. **Averaging latency.** Use percentiles from histograms; put bucket boundaries near the threshold.
5. **High-cardinality metric labels** (user ids, request ids). Put them in logs and traces.
6. **Calls without timeouts, and retries at every layer.** Time out everything, retry at one layer
   with backoff, jitter and a budget, and only for idempotent operations.
7. **Debugging before mitigating.** Restore service first (roll back, flip the flag), investigate
   after.
8. **Postmortems that blame people.** They hide information next time. Find the system factors
   and fix those.
:::

:::quiz Quick check
- q: "A service has a 99.9% SLO over 30 days and receives 2 million requests in that period. What is its error budget?"
  options: ["200 bad requests", "2,000 bad requests", "20,000 bad requests", "0.1 bad requests"]
  answer: B
  solution: |
    1. The budget is $(1 - 0.999) \times 2{,}000{,}000 = 0.001 \times 2{,}000{,}000 = 2{,}000$: **B**.
    2. A uses 0.0001 (a 99.99% SLO); C uses 0.01 (99%); D confuses the fraction with a count.
- q: "Over the last hour 0.5% of requests failed. The SLO is 99.9%. What is the burn rate?"
  options: ["0.5", "2", "5", "50"]
  answer: C
  solution: |
    1. The SLO allows an error rate of $1 - 0.999 = 0.1\%$.
    2. Burn rate = observed rate / allowed rate = $0.5\% / 0.1\% = 5$: **C**.
    3. At that rate a 30-day budget would last 6 days. A, B and D come from dividing the wrong way or misplacing the decimal point.
- q: "Why do the recommended alerts require a high burn rate over both a long and a short window?"
  options: ["To use more memory", "The long window shows the problem is significant; the short window shows it is still happening, so the alert also stops soon after a fix", "Because Prometheus cannot compute one window", "To page twice for each incident"]
  answer: B
  solution: |
    1. A long window alone resets slowly: it keeps firing long after a fix. A short window alone fires on brief blips.
    2. Requiring both gives significance *and* timeliness: **B**.
    3. A, C and D are not reasons; the rule fires once per incident.
- q: "Which practices reduce the risk of a retry storm? Select all that apply."
  type: multi
  options: ["Exponential backoff with random jitter", "Retrying at every layer of the call chain", "A retry budget that caps retries as a fraction of traffic", "A circuit breaker that stops calling a failing dependency"]
  answer: [A, C, D]
  solution: |
    1. A spreads retries out in time, so clients do not retry in synchronised waves.
    2. C limits the extra load retries can add.
    3. D stops sending traffic to a dependency that is failing, giving it room to recover.
    4. B multiplies attempts ($3$ retries at $3$ layers gives up to $27$ calls), which *causes* storms.
    5. So **A, C and D**.
- q: "During an incident, what should the team do first?"
  options: ["Find the root cause", "Mitigate the user impact, for example by rolling back", "Write the postmortem", "Identify who made the mistake"]
  answer: B
  solution: |
    1. Users are harmed every minute the incident lasts, so stopping the harm comes first: **B**.
    2. A comes after mitigation; C after the incident; D is not part of a blameless process at all.
:::

## Exercises

:::exercise [easy] Budgets in time and requests
Write `allowed_downtime(slo, days)` returning the allowed downtime in **minutes** over `days` days,
and `error_budget(slo, requests)` returning the allowed number of bad requests rounded **down** to
an integer. Also write `availability(mtbf_h, mttr_h)` returning MTBF/(MTBF+MTTR).

```python starter
def allowed_downtime(slo, days):
    pass

def error_budget(slo, requests):
    pass

def availability(mtbf_h, mttr_h):
    pass
```

```python tests
assert abs(allowed_downtime(0.999, 30) - 43.2) < 1e-6
assert abs(allowed_downtime(0.9999, 365) - 52.56) < 1e-6
assert error_budget(0.999, 2_000_000) == 2000
assert error_budget(0.995, 1234) == 6
assert abs(availability(720, 4) - 720 / 724) < 1e-12
assert availability(100, 0) == 1.0
```

:::solution
```python
import math

def allowed_downtime(slo, days):
    return (1 - slo) * days * 24 * 60

def error_budget(slo, requests):
    return math.floor((1 - slo) * requests + 1e-9)

def availability(mtbf_h, mttr_h):
    return mtbf_h / (mtbf_h + mttr_h)
```
The budget is simply the complement of the objective applied to the window. Rounding *down* is
the conservative choice (you may not have a fraction of a bad request), and the tiny `1e-9`
protects against floating-point results such as `1999.9999999` for an exact 2,000. A 99.9% target
allows 43 minutes a month, about one short incident, which is why teams with that SLO need fast
rollbacks rather than heroics.
:::
:::

:::exercise [easy] Compute an SLI from request logs
Each request record is a dict with `"status"` (an HTTP status code) and `"ms"` (latency). Write
`sli(records, threshold_ms)` returning the fraction of **valid** requests that are **good**.
Requests with status 400-499 are *invalid* (the client's fault) and excluded from both counts; a
valid request is good if its status is below 500 and it took at most `threshold_ms`. Return
`1.0` if there are no valid requests.

```python starter
def sli(records, threshold_ms):
    pass
```

```python tests
logs = [{"status": 200, "ms": 120}, {"status": 200, "ms": 900}, {"status": 503, "ms": 5},
        {"status": 404, "ms": 3}, {"status": 201, "ms": 300}, {"status": 429, "ms": 1}]
assert sli(logs, 500) == 0.5, "4 valid requests, 2 good"
assert sli(logs, 1000) == 0.75
assert sli([{"status": 404, "ms": 1}], 100) == 1.0
assert sli([], 100) == 1.0
assert sli([{"status": 302, "ms": 50}], 100) == 1.0, "redirects are successes"
```

:::solution
```python
def sli(records, threshold_ms):
    valid = [r for r in records if not 400 <= r["status"] < 500]
    if not valid:
        return 1.0
    good = sum(1 for r in valid if r["status"] < 500 and r["ms"] <= threshold_ms)
    return good / len(valid)
```
An SLI is good events over valid events, and deciding what counts as each is the real work.
Excluding client errors stops a misbehaving client (or a scanner probing random URLs) from
burning your budget; some teams instead count 429 "too many requests" as bad, because it means
the service refused real users. Combining success and latency in one SLI matches what users feel:
a correct answer that arrives after ten seconds is still a failure.
:::
:::

:::exercise [medium] Should we page?
Write `burn_rate(errors, requests, slo)` and `should_page(windows, slo, rules)`. `windows` maps a
window name (like `"1h"`) to `(errors, requests)` observed in that window; `rules` is a list of
`(long, short, threshold)` triples. Page (return the first matching rule) if for some rule both the
long and the short window have a burn rate of at least `threshold`; otherwise return `None`. A
window with zero requests has burn rate 0.

```python starter
def burn_rate(errors, requests, slo):
    pass

def should_page(windows, slo, rules):
    pass
```

```python tests
RULES = [("1h", "5m", 14.4), ("6h", "30m", 6.0)]
assert abs(burn_rate(5, 1000, 0.999) - 5.0) < 1e-9
assert burn_rate(0, 0, 0.999) == 0
w = {"1h": (1000, 60000), "5m": (100, 5000), "6h": (1100, 360000), "30m": (300, 30000)}
assert should_page(w, 0.999, RULES) == ("1h", "5m", 14.4)
w["5m"] = (5, 5000)                    # already recovered: short window is clean
assert should_page(w, 0.999, RULES) is None
w2 = {"1h": (500, 60000), "5m": (60, 5000), "6h": (2400, 360000), "30m": (250, 30000)}
assert should_page(w2, 0.999, RULES) == ("6h", "30m", 6.0)
```

:::hint
The burn rate is (errors / requests) divided by (1 - slo). For each rule, compute the burn rate of
its long and short windows with `burn_rate(*windows[name], slo)` and compare both with the
threshold.
:::

:::solution
```python
def burn_rate(errors, requests, slo):
    if requests == 0:
        return 0.0
    return (errors / requests) / (1 - slo)

def should_page(windows, slo, rules):
    for long, short, threshold in rules:
        if (burn_rate(*windows[long], slo) >= threshold and
                burn_rate(*windows[short], slo) >= threshold):
            return (long, short, threshold)
    return None
```
In the first case the hour shows a burn rate of about 16.7 and the last five minutes 20: the
problem is big and ongoing. When the short window clears, the rule stops firing even though the
hour still looks bad, so the page resolves soon after a fix instead of an hour later. The second
case is a slower burn (about 6.7 over six hours) caught by the second rule.
:::
:::

:::exercise [medium] Percentiles from a histogram
Write `histogram_quantile(q, buckets)` where `buckets` is a list of `(upper_bound, cumulative_count)`
sorted by bound, the last bound being `float("inf")`. Follow the lesson's rules: the first bucket
starts at 0; interpolate linearly within the bucket where the cumulative count first reaches
`q * total`; if that is the `+inf` bucket, return the largest finite bound. Return `None` if the
total count is 0. Then write `merge(*histograms)` that adds histograms with identical bounds
(for example, from several servers).

```python starter
def histogram_quantile(q, buckets):
    pass

def merge(*histograms):
    pass
```

```python tests
h = [(100, 50), (200, 90), (400, 100), (float("inf"), 100)]
assert histogram_quantile(0.5, h) == 100
assert abs(histogram_quantile(0.7, h) - 150) < 1e-9
assert abs(histogram_quantile(0.95, h) - 300) < 1e-9
assert histogram_quantile(0.25, h) == 50
h2 = [(100, 0), (200, 0), (400, 10), (float("inf"), 20)]
assert histogram_quantile(0.99, h2) == 400, "falls in +Inf: return the largest finite bound"
assert histogram_quantile(0.5, [(1, 0), (float("inf"), 0)]) is None
m = merge(h, h2)
assert m == [(100, 50), (200, 90), (400, 110), (float("inf"), 120)]
```

:::hint
Walk the buckets keeping the previous bound and previous cumulative count (both start at 0). In
the bucket where `count >= rank`, the fraction of the way through the bucket is
`(rank - prev_count) / (count - prev_count)`. For `merge`, `zip` the histograms bucket by bucket
and check the bounds agree.
:::

:::solution
```python
def histogram_quantile(q, buckets):
    total = buckets[-1][1]
    if total == 0:
        return None
    rank = q * total
    prev_bound, prev_count = 0.0, 0
    for bound, count in buckets:
        if count >= rank:
            if bound == float("inf"):
                finite = [b for b, _ in buckets if b != float("inf")]
                return finite[-1] if finite else None
            if count == prev_count:
                return prev_bound
            return prev_bound + (bound - prev_bound) * (rank - prev_count) / (count - prev_count)
        prev_bound, prev_count = bound, count

def merge(*histograms):
    merged = []
    for column in zip(*histograms):
        bounds = {b for b, _ in column}
        if len(bounds) != 1:
            raise ValueError("histograms have different bucket bounds")
        merged.append((column[0][0], sum(c for _, c in column)))
    return merged
```
Interpolation assumes observations are spread evenly inside a bucket, so the estimate is only as
good as the bucket layout. The payoff is `merge`: cumulative counts from many servers simply add,
so a fleet-wide p99 can be computed exactly as well as one server's. Percentiles themselves cannot
be averaged across servers; histograms (or mergeable sketches such as t-digest) are the way to
aggregate latency.
:::
:::

:::exercise [hard] A circuit breaker
Write a class `CircuitBreaker(failure_threshold, cooldown, clock)` where `clock()` returns the
current time in seconds (injected so it can be tested). Method `call(func)`:

* **closed**: call `func()`; return its result. On an exception, count a consecutive failure and
  re-raise; after `failure_threshold` consecutive failures, switch to **open** and record the time.
  A success resets the count.
* **open**: if fewer than `cooldown` seconds have passed since opening, raise `RuntimeError("open")`
  *without* calling `func`. Otherwise switch to **half-open** and continue as below.
* **half-open**: call `func()` once. Success closes the breaker (count reset); failure opens it
  again with a new opening time, and re-raises.

Expose the current state as the attribute `state` (`"closed"`, `"open"` or `"half-open"`).

```python starter
class CircuitBreaker:
    def __init__(self, failure_threshold, cooldown, clock):
        pass
    def call(self, func):
        pass
```

```python tests
now = [0.0]
clock = lambda: now[0]
calls = []
def bad():
    calls.append("bad"); raise ConnectionError("down")
def good():
    calls.append("good"); return "ok"

cb = CircuitBreaker(3, 10, clock)
for _ in range(2):
    try: cb.call(bad)
    except ConnectionError: pass
assert cb.state == "closed"
assert cb.call(good) == "ok"                     # success resets the count
for _ in range(3):
    try: cb.call(bad)
    except ConnectionError: pass
assert cb.state == "open"
n = len(calls)
now[0] = 5
try:
    cb.call(good); assert False
except RuntimeError:
    pass
assert len(calls) == n, "an open breaker must not call the dependency"
now[0] = 10.5
try:
    cb.call(bad); assert False
except ConnectionError:
    pass
assert cb.state == "open", "a failed trial reopens the breaker"
now[0] = 15
try:
    cb.call(good); assert False
except RuntimeError:
    pass                                          # cool-down restarted at 10.5
now[0] = 21
assert cb.call(good) == "ok" and cb.state == "closed"
```

:::hint
Keep `state`, `failures` and `opened_at`. At the start of `call`, if the state is open, either
raise (too early) or move to half-open. Then call `func` inside `try`. In the `except` branch,
decide between "count another failure" (closed) and "reopen" (half-open, or the threshold was
reached), then `raise`.
:::

:::solution
```python
class CircuitBreaker:
    def __init__(self, failure_threshold, cooldown, clock):
        self.threshold, self.cooldown, self.clock = failure_threshold, cooldown, clock
        self.state, self.failures, self.opened_at = "closed", 0, None

    def _open(self):
        self.state, self.opened_at = "open", self.clock()

    def call(self, func):
        if self.state == "open":
            if self.clock() - self.opened_at < self.cooldown:
                raise RuntimeError("open")
            self.state = "half-open"
        try:
            result = func()
        except Exception:
            if self.state == "half-open":
                self._open()
            else:
                self.failures += 1
                if self.failures >= self.threshold:
                    self._open()
            raise
        self.state, self.failures = "closed", 0
        return result
```
The breaker turns a slow, failing dependency into a fast failure, which protects the caller's
threads and gives the dependency room to recover. The half-open state sends a single probe instead
of the full traffic, so a dependency that is still broken is not flattened again. Injecting the
clock is the test-double technique of se-270, lesson 2: without it, testing a ten-second
cool-down would need real sleeping and would be slow and flaky. Production breakers usually count
a failure *rate* over a sliding window rather than consecutive failures, and treat timeouts as
failures.
:::
:::

:::exercise [hard] Read a trace
Spans are tuples `(span_id, parent_id, name, start, end)`; the root has parent `None`. Write
`self_times(spans)` returning a dict `name -> self time` (duration minus the union of its
children's intervals, clipped to the span itself; children may overlap each other), and
`critical_path(spans)` returning the list of names from the root, at each step following the child
with the latest end time (ties: the one that started later).

```python starter
def self_times(spans):
    pass

def critical_path(spans):
    pass
```

```python tests
spans = [(1, None, "checkout", 0, 420), (2, 1, "auth", 0, 40), (3, 1, "cart", 40, 130),
         (4, 1, "pricing", 130, 420), (5, 4, "tax", 130, 160), (6, 4, "fx", 160, 400),
         (7, 1, "audit", 130, 165)]
st = self_times(spans)
assert st == {"checkout": 0, "auth": 40, "cart": 90, "pricing": 20, "tax": 30, "fx": 240, "audit": 35}, st
assert critical_path(spans) == ["checkout", "pricing", "fx"]
overlap = [(1, None, "root", 0, 100), (2, 1, "a", 10, 60), (3, 1, "b", 40, 120)]
assert self_times(overlap)["root"] == 10, "union of [10,60] and [40,100] is 90"
assert critical_path(overlap) == ["root", "b"]
assert critical_path([(9, None, "solo", 0, 5)]) == ["solo"]
```

:::hint
For the union, clip each child to `[span.start, span.end]`, sort the intervals by start, and merge
overlapping ones while summing lengths. For the critical path, group spans by parent id; from the
root, repeatedly choose `max(children, key=lambda c: (c.end, c.start))`.
:::

:::solution
```python
def self_times(spans):
    children = {}
    for s in spans:
        children.setdefault(s[1], []).append(s)
    result = {}
    for sid, _, name, start, end in spans:
        intervals = sorted((max(c[3], start), min(c[4], end)) for c in children.get(sid, []))
        covered, cur_s, cur_e = 0, None, None
        for a, b in intervals:
            if b <= a:
                continue
            if cur_e is None or a > cur_e:
                if cur_e is not None:
                    covered += cur_e - cur_s
                cur_s, cur_e = a, b
            else:
                cur_e = max(cur_e, b)
        if cur_e is not None:
            covered += cur_e - cur_s
        result[name] = (end - start) - covered
    return result

def critical_path(spans):
    children = {}
    for s in spans:
        children.setdefault(s[1], []).append(s)
    node = children[None][0]
    path = [node[2]]
    while children.get(node[0]):
        node = max(children[node[0]], key=lambda c: (c[4], c[3]))
        path.append(node[2])
    return path
```
Merging intervals before subtracting matters because parallel children overlap: subtracting their
durations one by one would count the overlap twice and could give negative self time. The
critical-path rule finds the chain that determined when the request finished: the last child to
end is what the parent was waiting for. Real trace analysers refine this (a parent may wait for a
child that ended earlier and then do its own work), but the greedy version already points at the
span worth optimising.
:::
:::

:::summary
- **Availability** is often quoted in nines; availability $= \text{MTBF}/(\text{MTBF}+\text{MTTR})$,
  so faster recovery is a powerful lever.
- An **SLI** measures user experience as good/valid events; an **SLO** sets a target over a
  window; an **SLA** is a looser contract. The **error budget** $1-\text{SLO}$ turns reliability
  versus feature speed into a shared, numeric policy.
- The **burn rate** compares the observed error rate with the allowed one; page with
  **multiwindow, multi-burn-rate** rules (for example 14.4 over 1 h and 5 min).
- **Observability** combines metrics (counters, gauges, histograms), structured logs and traces.
  Use percentiles from histograms, never mean latency; keep label cardinality low.
- **Distributed traces** are trees of spans; self time shows where time goes and the critical
  path shows what decides latency.
- Contain failures with **timeouts**, careful **retries** (one layer, backoff with jitter, budgets,
  idempotent only), **circuit breakers**, load shedding and graceful degradation.
- In an **incident**, assign roles and mitigate first; afterwards write a **blameless postmortem**
  with a timeline, contributing factors and owned actions.
:::
