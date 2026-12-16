---
title: "Congestion control"
minutes: 80
objectives:
  - "Explain what congestion is, what it costs, and why it can collapse a network"
  - "Trace TCP's congestion window through slow start, congestion avoidance, fast recovery and timeouts"
  - "Estimate TCP throughput from the window, the RTT and the loss rate"
  - "Explain why AIMD converges to a fair share, and simulate it"
  - "Describe modern algorithms such as CUBIC and BBR, ECN and the bufferbloat problem"
---

In October 1986 the early internet suffered its first **congestion collapse**. The link between
the Lawrence Berkeley Laboratory and the University of California at Berkeley, two sites about
400 metres apart, saw its useful throughput fall from 32 kilobits per second to 40 bits per second,
a drop of almost a thousand times. Nothing was broken. Every computer was doing exactly what it
was programmed to do: when a packet seemed lost, send it again. The network was full of
retransmissions of retransmissions, and almost nothing useful got through. The fix, published by
Van Jacobson in 1988, is a few lines of code in every TCP sender that decide how fast to send,
using nothing but the arrival of acknowledgements. Those few lines are why the internet still works
with billions of users who never coordinate. This lesson takes them apart.

## What congestion is and what it costs

**Congestion** happens when sources together send more than some link in the network can carry.
Lesson 1 showed what happens at that link: queues grow, delays climb steeply as the traffic
intensity approaches 1, and when buffers fill, packets are dropped. Congestion has several costs,
and they compound:

1. **Queueing delay.** Even before any loss, every packet waits longer.
2. **Wasted retransmissions.** A sender whose timer expires resends a packet that may only have
   been delayed, so the link carries two copies of the same data.
3. **Wasted upstream capacity.** A packet dropped at the fifth router has already used capacity on
   the first four links, capacity that other flows could have used.

Put these together and you get collapse: as senders push harder, more of each link carries
duplicates and doomed packets, so the **goodput**, the rate of useful data delivered to
applications, *falls* as the offered load rises. Here is a small model of how dropped packets
waste upstream work. Picture a ring of routers where every flow crosses two links. At each
link, a flow on its **first** hop (fresh traffic, sending at the offered rate) competes with a flow
on its **second** hop (whatever survived the previous link). When the link is overloaded, it drops
packets in proportion to their arrival rates:

```python run
C = 100.0          # capacity of every link, packets per second

def ring(offered):
    """Fixed point of the two-hop model: y = rate surviving the first hop, g = delivered rate."""
    y = min(offered, C)
    for _ in range(200):                      # iterate until y settles
        load = offered + y
        y_new = offered if load <= C else C * offered / load
        y = (y + y_new) / 2
    load = offered + y
    g = y if load <= C else C * y / load      # share of the second link won by transit packets
    return g, y

print(" offered | survive hop 1 | delivered (goodput)")
for offered in (20, 40, 50, 60, 80, 100, 200, 400, 1000):
    g, y = ring(offered)
    print(f" {offered:7d} | {y:13.1f} | {g:8.1f}")
```

Up to an offered load of 50 packets per second per flow, everything is delivered. Beyond that,
fresh traffic crowds out the packets on their second hop, so more and more of the first link's
capacity is spent on packets that will be dropped later. At 1,000 packets per second, over 90% of
each link carries doomed packets and the goodput is under a tenth of its peak.

The exact numbers belong to the toy model, but the shape is real: past the knee, sending more
delivers less. The network cannot fix this alone, because routers do not control how fast hosts
send. So the hosts must hold back, and they must decide how much without being told the capacity
of any link, the number of other users, or what those users are doing.

There are two broad approaches:

* **End-to-end** congestion control: the network gives no explicit help; senders infer congestion
  from what they observe, such as **losses** (timeouts and duplicate ACKs) or **rising delay**.
  Classic TCP works this way.
* **Network-assisted** congestion control: routers signal congestion explicitly. In the internet
  this is **ECN** (Explicit Congestion Notification): a router whose queue is building sets two
  bits in the IP header instead of dropping the packet; the receiver echoes the mark back in the
  TCP header (the ECE flag), and the sender slows down as if a packet had been lost, but without
  losing anything.

## The congestion window

A TCP sender keeps a variable called the **congestion window**, `cwnd`, measured in bytes (we will
count it in segments of one **maximum segment size**, MSS, to keep numbers small). The amount of
unacknowledged data in flight is limited by both windows:

$$ \text{bytes in flight} \le \min(\text{cwnd}, \text{rwnd}), $$

where `rwnd` is the receiver's advertised window from the last lesson. In one round-trip time the
sender sends about one window and then waits for the ACKs, so its rate is roughly

$$ \text{rate} \approx \frac{\text{cwnd}}{RTT} \ \text{bytes per second}. $$

Adjusting `cwnd` adjusts the rate. TCP's rule of thumb is: **a lost segment means congestion, so
slow down; an arriving ACK means the network is coping, so speed up a little.** ACKs also pace the
sender: new data is released as old data is acknowledged, a property called **self-clocking**.

The algorithm has three parts.

**Slow start.** A new connection has no idea of the available capacity. It starts with a small
window (historically 1 MSS, today usually 10) and increases `cwnd` by 1 MSS for every ACK received.
Since a window's worth of segments produces a window's worth of ACKs, **`cwnd` doubles every RTT**:
exponential growth, despite the name. Slow start ends when `cwnd` reaches a threshold called
**`ssthresh`**, or when a loss occurs.

**Congestion avoidance.** Above `ssthresh`, TCP grows cautiously: **`cwnd` increases by 1 MSS per
RTT** (in practice, by MSS·MSS/cwnd for each ACK). This is **additive increase**.

**Reacting to loss.** TCP distinguishes two signals:

* **Three duplicate ACKs**: one segment was lost but later ones are arriving, so the network is
  still delivering. TCP does a fast retransmit, sets `ssthresh = cwnd / 2`, and continues from
  `cwnd = ssthresh`: **multiplicative decrease**, halving the rate. This is **fast recovery**,
  introduced in the version of TCP called **Reno**.
* **A timeout**: nothing has come back for a long time, a sign of severe congestion. TCP sets
  `ssthresh = cwnd / 2` and drops `cwnd` back to 1 MSS, then slow-starts again.

The older version, **Tahoe**, treated both signals like a timeout. Together, the linear growth and
the halving are called **AIMD**: additive increase, multiplicative decrease.

```python run
import matplotlib.pyplot as plt

def reno(rounds, events, ssthresh=16, cwnd=1, tahoe=False):
    """cwnd (in MSS) at the start of each RTT. events maps a round to 'dupack' or 'timeout'."""
    trace = []
    for r in range(rounds):
        trace.append(cwnd)
        ev = events.get(r)
        if ev is not None:
            ssthresh = max(cwnd / 2, 2)
            cwnd = 1 if (ev == "timeout" or tahoe) else ssthresh
        elif cwnd < ssthresh:
            cwnd = min(cwnd * 2, ssthresh)       # slow start: double per RTT
        else:
            cwnd += 1                            # congestion avoidance: +1 MSS per RTT
    return trace

events = {8: "dupack", 16: "dupack", 24: "timeout", 34: "dupack"}
r = reno(40, events)
t = reno(40, events, tahoe=True)
print("Reno :", r[:20])
print("Tahoe:", t[:20])

plt.figure(figsize=(8, 3.5))
plt.plot(r, marker="o", ms=3, label="Reno")
plt.plot(t, marker="s", ms=3, alpha=0.6, label="Tahoe")
for k, ev in events.items():
    plt.axvline(k, color="grey", ls=":", lw=1)
    plt.text(k + 0.2, max(r) - 1, ev, fontsize=8, rotation=90, va="top")
plt.xlabel("round-trip times")
plt.ylabel("cwnd (segments)")
plt.title("TCP congestion window: slow start, AIMD sawtooth, timeout")
plt.legend()
plt.tight_layout()
plt.show()
```

The plot shows the shapes every network engineer knows: the steep exponential rise of slow start,
the linear ramps of congestion avoidance, the halvings at each triple duplicate ACK (Reno's
**sawtooth**), and the fall to 1 after the timeout. Tahoe's repeated restarts from 1 waste capacity
that Reno keeps.

:::example Tracing the window by hand
**Problem.** A connection starts with `cwnd = 1` and `ssthresh = 8`. Triple duplicate ACKs are
detected at the end of the round in which `cwnd` is 12. Using Reno, list `cwnd` for the first 12
rounds. What would Tahoe do instead?

**Plan.** Double in slow start until reaching `ssthresh`, then add 1 per round; at the loss, halve.

**Solution.**

1. Slow start: 1, 2, 4, 8. Now `cwnd = ssthresh = 8`, so slow start ends.
2. Congestion avoidance: 9, 10, 11, 12.
3. Loss at 12: `ssthresh = 6`; Reno continues at `cwnd = 6`, then 7, 8, 9.
4. Tahoe instead sets `cwnd = 1` and slow-starts: 1, 2, 4, 6 (capped at the new `ssthresh`), then 7.

```python run
def reno(rounds, events, ssthresh=16, cwnd=1, tahoe=False):
    trace = []
    for r in range(rounds):
        trace.append(cwnd)
        ev = events.get(r)
        if ev is not None:
            ssthresh = max(cwnd / 2, 2)
            cwnd = 1 if (ev == "timeout" or tahoe) else ssthresh
        elif cwnd < ssthresh:
            cwnd = min(cwnd * 2, ssthresh)
        else:
            cwnd += 1
    return trace

print("Reno :", [int(c) for c in reno(12, {7: "dupack"}, ssthresh=8)])
print("Tahoe:", [int(c) for c in reno(12, {7: "dupack"}, ssthresh=8, tahoe=True)])
```

**Check.** The window 12 is reached in round 7 (counting from 0), so the event is in round 7. Reno
loses about half its rate for one round; Tahoe spends three more rounds climbing back. Real Reno also
briefly "inflates" the window by 3 MSS during fast recovery to keep the ACK clock running; our
per-RTT model skips that detail.
:::

## How fast does TCP go?

In steady state, a long-running Reno flow's window climbs from $W/2$ to $W$, where $W$ is the window
at which losses occur, then halves, again and again. Its average window is $\frac{3}{4}W$, so its
average throughput is

$$ \text{throughput} \approx \frac{0.75\, W \cdot \text{MSS}}{RTT}. $$

We can also express it using the **loss rate** $p$, the fraction of segments lost. In one sawtooth
cycle the window grows by $W/2$, one segment per RTT, so a cycle lasts $W/2$ RTTs and carries about
$\frac{3}{8}W^2$ segments, exactly one of which is lost. So $p \approx \frac{8}{3W^2}$; solving for
$W$ and substituting gives the **Mathis formula**:

$$ \text{throughput} \approx \frac{1.22 \cdot \text{MSS}}{RTT \sqrt{p}}. $$

Two consequences stand out. Throughput is **inversely proportional to RTT**: a flow to a distant
server gets less than a flow to a near one through the same bottleneck. And high speeds need
astonishingly low loss rates.

:::example A 10 Gb/s transfer across an ocean
**Problem.** A research group wants to move data at 10 Gb/s over a path with RTT 100 ms and
1,500-byte segments. What window is needed, and what loss rate can Reno tolerate?

**Plan.** Window: rate × RTT / MSS. Loss rate: solve the Mathis formula for $p$:
$p = \left(\frac{1.22 \cdot \text{MSS}}{RTT \cdot \text{throughput}}\right)^2$.

**Solution.**

```python run
from math import sqrt

rate = 10e9            # bits per second
rtt = 0.100            # seconds
mss = 1500 * 8         # bits

window = rate * rtt / mss
p = (1.22 * mss / (rtt * rate)) ** 2
print(f"window needed : {window:,.0f} segments in flight")
print(f"loss rate     : {p:.2e}  (one loss every {1/p:,.0f} segments)")

# how long does Reno take to recover from ONE loss at this window?
print(f"recovery after one halving: {window / 2 * rtt / 60:.0f} minutes of +1 MSS per RTT")

# the Mathis formula the other way round: what does a realistic loss rate give?
for loss in (1e-4, 1e-6, 1e-8):
    print(f"p = {loss:.0e}: throughput {1.22 * mss / (rtt * sqrt(loss)) / 1e6:9.1f} Mb/s")
```

**Check.** The window is about 83,000 segments, and Reno can tolerate a loss rate of only about
$2 \times 10^{-10}$, one lost segment in five billion. That is far below the error rate of many
real links, and after a single loss Reno needs over an hour of linear growth to climb back. This is
why high-speed and long-distance networks pushed TCP beyond Reno.
:::

## Fairness: why AIMD shares a link evenly

Suppose $K$ TCP flows share a bottleneck of rate $R$. A congestion control algorithm is **fair** if
each ends up with about $R/K$. Remarkably, AIMD achieves this without any flow knowing about the
others, as shown by Chiu and Jain in 1989. Picture two flows with rates $x$ and $y$:

* **Additive increase** moves the point $(x, y)$ along a line of slope 1: both gain the same amount,
  so the *difference* between them stays the same.
* **Multiplicative decrease** moves the point toward the origin: both are halved, so the difference
  is halved too.

Each cycle keeps the difference during the climb and halves it at the loss, so the two rates
converge to equal shares. Let's watch it:

```python run
import matplotlib.pyplot as plt

def two_flows(x, y, capacity, steps, increase=1.0, decrease=0.5):
    path = [(x, y)]
    for _ in range(steps):
        if x + y > capacity:                       # the link overflows: both see a loss
            x, y = x * decrease, y * decrease
        else:
            x, y = x + increase, y + increase
        path.append((x, y))
    return path

path = two_flows(70, 5, capacity=100, steps=300)
for step in (0, 50, 100, 200, 300):
    x, y = path[step]
    print(f"step {step:3d}: flow 1 = {x:6.2f}, flow 2 = {y:6.2f}, difference {abs(x - y):6.2f}")

xs, ys = zip(*path)
plt.figure(figsize=(4.5, 4.5))
plt.plot(xs, ys, lw=0.8)
plt.plot([0, 100], [100, 0], "k--", lw=1, label="full utilisation x + y = R")
plt.plot([0, 100], [0, 100], "g:", lw=1, label="fair share x = y")
plt.scatter([xs[0]], [ys[0]], color="red", zorder=3, label="start")
plt.xlabel("flow 1 rate"); plt.ylabel("flow 2 rate")
plt.legend(fontsize=8); plt.axis("equal"); plt.tight_layout(); plt.show()
```

The path zigzags toward the point where the fair-share line meets the full-utilisation line. In the
exercises you will check that the alternatives, such as additive decrease or multiplicative
increase, never converge.

Real fairness is messier. Because throughput falls with RTT, flows with long round trips get less.
An application that opens ten parallel TCP connections (as browsers and download managers do) gets
about ten shares. And applications that use UDP without any congestion control take whatever they
like, which is why protocols built on UDP, such as QUIC, implement TCP-like congestion control
themselves.

## Beyond Reno: CUBIC, BBR and bufferbloat

Reno grows by only one segment per RTT, too slowly for today's fast, long paths. Several newer
algorithms are in wide use:

* **CUBIC**, the default in Linux since around 2006 and now in most operating systems, grows the
  window as a cubic function of the **time since the last loss**, not of the number of RTTs:
  $W(t) = C(t - K)^3 + W_{\max}$, where $W_{\max}$ is the window at the last loss and $K$ is chosen
  so that the window starts at a reduced value. It climbs quickly back toward $W_{\max}$, flattens
  out near it (probing cautiously where the last loss happened), then accelerates again to look for
  new capacity. Because growth depends on time rather than RTT, flows with different RTTs share
  more fairly.
* **BBR**, introduced by Google in 2016, does not treat loss as the main signal at all. It
  continuously estimates the bottleneck bandwidth and the minimum RTT, and tries to send at exactly
  the bandwidth while keeping about one bandwidth-delay product in flight. It is **model-based**
  rather than loss-based.
* **Delay-based** algorithms, starting with TCP Vegas in 1994, slow down when the RTT rises above
  its minimum, reacting to queues *before* they overflow.
* In data centres, **DCTCP** uses ECN marks to measure *how much* congestion there is, and reduces
  the window in proportion, keeping queues very short.

Why does it matter whether TCP reacts to loss or to delay? Because a loss-based sender only slows
down when a buffer is *full*. Cheap memory has made router and modem buffers huge, so a single
upload can fill a home router's buffer with seconds of data, and every other packet, including your
video call, waits behind it. This is **bufferbloat**. Delay-based algorithms, BBR, ECN and smarter
router queue management (such as **CoDel**, which drops packets that have waited too long) are the
responses.

:::aside Is congestion control "solved"?
No. The interaction between many different algorithms sharing one bottleneck is an active research
area: early versions of BBR could take far more than a fair share from CUBIC flows, and newer
versions were designed partly to fix that. Researchers also use machine learning to design
congestion controllers (for example the Remy and PCC projects), and test them in network emulators
such as Mahimahi or simulators such as ns-3. If you enjoy this lesson, the exercise on AIMD fairness
is the seed of a real research question.
:::

:::warning Common mistakes
1. **Thinking "slow start" is slow.** It doubles the window every RTT: exponential growth. It is
   "slow" only compared with sending a whole window at once.
2. **Confusing `cwnd` and `rwnd`.** `rwnd` protects the receiver (flow control), `cwnd` protects
   the network (congestion control). The sender uses the **smaller**.
3. **Treating all losses alike.** Three duplicate ACKs mean "mild" congestion (Reno halves `cwnd`);
   a timeout means "severe" (back to 1 MSS).
4. **Forgetting that `ssthresh` is set to half the window at the loss**, not half of the old
   `ssthresh`.
5. **Assuming throughput is independent of distance.** Loss-based TCP throughput is inversely
   proportional to RTT.
6. **Using the formula $\text{cwnd}/RTT$ with `cwnd` in segments** and forgetting to multiply by
   the segment size (and by 8 for bits).
:::

:::quiz Quick check
- q: "A Reno sender has `cwnd = 20` MSS in congestion avoidance and receives three duplicate ACKs. What are `ssthresh` and `cwnd` afterwards (ignoring the brief inflation during fast recovery)?"
  options: ["ssthresh 10, cwnd 10", "ssthresh 10, cwnd 1", "ssthresh 20, cwnd 10", "ssthresh 19, cwnd 19"]
  answer: A
  solution: |
    1. On a loss signal, `ssthresh` becomes half the current window: 20 / 2 = 10.
    2. Triple duplicate ACKs trigger fast recovery in Reno, which continues from `cwnd = ssthresh = 10`.
    3. B is what happens after a **timeout** (or in Tahoe). C keeps the old threshold. D is additive decrease, which TCP does not use.
- q: "Starting from `cwnd = 1` with a large `ssthresh` and no losses, how many RTTs until `cwnd` first reaches at least 64 MSS?"
  options: ["6", "7", "32", "64"]
  answer: A
  solution: |
    1. Slow start doubles the window each RTT: 1, 2, 4, 8, 16, 32, 64.
    2. After 1 RTT it is 2; after $k$ RTTs it is $2^k$. $2^6 = 64$, so **6 RTTs**.
    3. 7 counts the starting value as a round; 32 and 64 assume linear growth, which only happens in congestion avoidance.
- q: "Which changes would increase the steady-state throughput of a Reno flow, according to the Mathis formula? Select all that apply."
  type: multi
  options: ["Halving the RTT", "Halving the loss rate", "Halving the MSS", "Doubling the number of routers on the path, keeping RTT and loss the same"]
  answer: [A, B]
  solution: |
    1. Throughput ≈ 1.22·MSS / (RTT·√p).
    2. Halving RTT (A) doubles throughput. Halving p (B) multiplies it by √2. Both increase it.
    3. Halving MSS (C) halves throughput.
    4. The formula does not depend on the number of routers (D) once RTT and loss are fixed, so nothing changes.
- q: "Why does AIMD converge to a fair share between two flows?"
  options: ["Routers tell each flow its share", "Additive increase keeps the difference between the rates constant, and each multiplicative decrease halves it", "Multiplicative increase helps the slower flow catch up", "Flows with larger windows increase more slowly"]
  answer: B
  solution: |
    1. During additive increase, both flows add the same amount, so $x - y$ does not change.
    2. At a shared loss, both rates are halved, so $x - y$ is halved.
    3. Repeated cycles shrink the difference toward zero: fairness. A is false: in plain TCP routers give no such information. C is the opposite of what TCP does, and multiplicative increase preserves the ratio, so it would not help. D does not describe Reno, where every flow adds 1 MSS per RTT.
:::

## Exercises

:::exercise [easy] Rounds of slow start
Write `slow_start_rounds(target, init=1)` returning how many RTTs of doubling it takes for `cwnd`
to go from `init` to **at least** `target` segments (0 if it already is).

```python starter
def slow_start_rounds(target, init=1):
    pass
```

```python tests
assert slow_start_rounds(64) == 6
assert slow_start_rounds(65) == 7
assert slow_start_rounds(1) == 0
assert slow_start_rounds(100, init=10) == 4, "10, 20, 40, 80, 160"
assert slow_start_rounds(5, init=10) == 0
```

:::solution
```python
def slow_start_rounds(target, init=1):
    rounds, cwnd = 0, init
    while cwnd < target:
        cwnd *= 2
        rounds += 1
    return rounds
```
In closed form this is $\lceil \log_2(\text{target}/\text{init}) \rceil$, but the loop avoids
floating-point surprises at exact powers of two. Starting from 10 segments instead of 1 saves about
three RTTs, which is why the initial window was raised to 10: most web objects are small enough to
finish during slow start, so its first few rounds decide how fast pages load.
:::
:::

:::exercise [easy] Sawtooth throughput
Write `reno_throughput(w_max, mss_bytes, rtt)` that returns the average throughput in **bits per
second** of a Reno flow whose window oscillates between `w_max / 2` and `w_max` segments.

```python starter
def reno_throughput(w_max, mss_bytes, rtt):
    pass
```

```python tests
assert abs(reno_throughput(100, 1500, 0.1) - 9e6) < 1e-6, "0.75 * 100 * 12000 / 0.1"
assert abs(reno_throughput(8, 1000, 0.02) - 2.4e6) < 1e-6
assert reno_throughput(0, 1500, 0.1) == 0
```

:::solution
```python
def reno_throughput(w_max, mss_bytes, rtt):
    return 0.75 * w_max * mss_bytes * 8 / rtt
```
The window ramps linearly from $W/2$ to $W$, so its average is $\frac{3}{4}W$ segments per RTT.
Multiply by the segment size in bits and divide by the RTT. A window of 100 segments over a 100 ms
path gives only 9 Mb/s: windows, not link speeds, are often what limits a single TCP flow.
:::
:::

:::exercise [medium] A Reno simulator
Write `reno_trace(rounds, events, ssthresh, cwnd=1)` returning the list of `cwnd` values at the
start of each of `rounds` RTTs. At the end of each round: if `events` has an entry for that round,
set `ssthresh = max(cwnd / 2, 2)` and then `cwnd = ssthresh` for `"dupack"` or `cwnd = 1` for
`"timeout"`; otherwise, if `cwnd < ssthresh` set `cwnd = min(2 * cwnd, ssthresh)`, else add 1.

```python starter
def reno_trace(rounds, events, ssthresh, cwnd=1):
    pass
```

```python tests
assert reno_trace(12, {7: "dupack"}, ssthresh=8) == [1, 2, 4, 8, 9, 10, 11, 12, 6, 7, 8, 9]
assert reno_trace(10, {4: "timeout"}, ssthresh=32) == [1, 2, 4, 8, 16, 1, 2, 4, 8, 9]
assert reno_trace(5, {}, ssthresh=3) == [1, 2, 3, 4, 5], "slow start is capped at ssthresh"
assert reno_trace(4, {0: "dupack", 1: "dupack"}, ssthresh=10, cwnd=3) == [3, 2, 2, 3], "ssthresh never below 2"
```

:::hint
Record `cwnd` **first**, then apply the end-of-round rule. Check the event before the growth rules.
:::

:::solution
```python
def reno_trace(rounds, events, ssthresh, cwnd=1):
    trace = []
    for r in range(rounds):
        trace.append(cwnd)
        ev = events.get(r)
        if ev in ("dupack", "timeout"):
            ssthresh = max(cwnd / 2, 2)
            cwnd = ssthresh if ev == "dupack" else 1
        elif cwnd < ssthresh:
            cwnd = min(2 * cwnd, ssthresh)
        else:
            cwnd += 1
    return trace
```
In the timeout test, the loss happens at `cwnd = 16`, so `ssthresh` becomes 8: slow start then runs
1, 2, 4, 8 and switches to linear growth at the new threshold. The threshold is TCP's memory: it
remembers roughly where trouble started last time, and approaches that point carefully.
:::
:::

:::exercise [medium] What loss rate can you afford?
Using the Mathis formula, write `mathis_throughput(mss_bytes, rtt, p)` (bits per second) and
`max_loss_rate(target_bps, mss_bytes, rtt)` (the largest loss rate that still allows the target).

```python starter
from math import sqrt

def mathis_throughput(mss_bytes, rtt, p):
    pass

def max_loss_rate(target_bps, mss_bytes, rtt):
    pass
```

```python tests
from math import isclose
assert isclose(mathis_throughput(1500, 0.1, 1e-4), 1.22 * 12000 / (0.1 * 0.01))
p = max_loss_rate(10e9, 1500, 0.1)
assert isclose(p, 2.14e-10, rel_tol=0.01), p
assert isclose(mathis_throughput(1500, 0.1, p), 10e9), "the two functions must be inverses"
assert max_loss_rate(1e6, 1500, 0.05) > max_loss_rate(1e6, 1500, 0.1), "a shorter RTT tolerates more loss"
```

:::solution
```python
from math import sqrt

def mathis_throughput(mss_bytes, rtt, p):
    return 1.22 * mss_bytes * 8 / (rtt * sqrt(p))

def max_loss_rate(target_bps, mss_bytes, rtt):
    return (1.22 * mss_bytes * 8 / (rtt * target_bps)) ** 2
```
Squaring both sides of $B = \frac{1.22\,\text{MSS}}{RTT\sqrt p}$ gives $p = \left(\frac{1.22\,\text{MSS}}{RTT\,B}\right)^2$.
Because $p$ goes with the square of $1/RTT$, halving the RTT lets you tolerate four times the loss
rate. That is one reason content providers put servers close to users: shorter RTTs mean faster
TCP, not just quicker first bytes.
:::
:::

:::exercise [hard] Which rules are fair?
Two flows share a link of capacity `capacity`. Each step, if `x + y > capacity` both rates are
**decreased**; otherwise both are **increased**. Write
`simulate(x, y, capacity, steps, inc, dec)` where `inc` and `dec` are each one of the strings
`"additive"` or `"multiplicative"`. Additive increase adds 1, multiplicative increase multiplies by
1.1, additive decrease subtracts 5 (but not below 0), multiplicative decrease multiplies by 0.5.
Return the final `(x, y)`. Then use it to see which of the four combinations makes two unequal
flows converge to equal rates.

```python starter
def simulate(x, y, capacity, steps, inc, dec):
    pass

for inc in ("additive", "multiplicative"):
    for dec in ("additive", "multiplicative"):
        x, y = simulate(60.0, 10.0, 100.0, 2000, inc, dec)
        print(f"{inc[0].upper()}I{dec[0].upper()}D: x={x:7.2f} y={y:7.2f} gap={abs(x - y):7.2f}")
```

```python tests
x, y = simulate(60.0, 10.0, 100.0, 2000, "additive", "multiplicative")
assert abs(x - y) < 0.5, "AIMD should converge to fairness"
x, y = simulate(60.0, 10.0, 100.0, 2000, "additive", "additive")
assert abs(abs(x - y) - 50) < 1e-9, "AIAD keeps the gap of 50 for ever"
x, y = simulate(60.0, 10.0, 100.0, 2000, "multiplicative", "multiplicative")
assert abs(x / y - 6) < 1e-6, "MIMD keeps the ratio 6:1 for ever"
assert simulate(1.0, 1.0, 10.0, 0, "additive", "additive") == (1.0, 1.0)
```

:::hint
Both flows always change together. Ask what each rule does to the **difference** $x - y$ and to the
**ratio** $x / y$: additive changes keep the difference, multiplicative ones keep the ratio. Only a
mix of the two can shrink the gap. (Be careful with additive decrease that clamps at 0: in these
tests the flows never get that low.)
:::

:::solution
```python
def simulate(x, y, capacity, steps, inc, dec):
    for _ in range(steps):
        if x + y > capacity:
            if dec == "additive":
                x, y = max(x - 5, 0.0), max(y - 5, 0.0)
            else:
                x, y = x * 0.5, y * 0.5
        else:
            if inc == "additive":
                x, y = x + 1, y + 1
            else:
                x, y = x * 1.1, y * 1.1
    return x, y

for inc in ("additive", "multiplicative"):
    for dec in ("additive", "multiplicative"):
        x, y = simulate(60.0, 10.0, 100.0, 2000, inc, dec)
        print(f"{inc[0].upper()}I{dec[0].upper()}D: x={x:7.2f} y={y:7.2f} gap={abs(x - y):7.2f}")
```
AIAD preserves the difference (both steps add or subtract the same amount); MIMD preserves the
ratio (both steps multiply). Only AIMD, where the increase keeps the difference and the decrease
shrinks it, converges. MIAD is worst: the increase stretches the gap and the decrease keeps it, so
the stronger flow ends up taking almost everything. This is the argument of Chiu and Jain's 1989
paper, and the reason TCP uses AIMD.
:::
:::

:::exercise [hard] The CUBIC window
CUBIC sets the window, $t$ seconds after a loss at window $W_{\max}$, to
$W(t) = C (t - K)^3 + W_{\max}$ with $C = 0.4$ and
$K = \sqrt[3]{W_{\max}(1 - \beta)/C}$, where $\beta = 0.7$ is the factor the window is cut to at a
loss. Write `cubic_window(t, w_max)` and `time_to_regain(w_max)`, the time $K$ at which the window is
back to $W_{\max}$. Then compare with Reno: write `reno_time_to_regain(w_max, rtt)`, the time for
Reno to grow from $W_{\max}/2$ back to $W_{\max}$ at one segment per RTT.

```python starter
def cubic_window(t, w_max, C=0.4, beta=0.7):
    pass

def time_to_regain(w_max, C=0.4, beta=0.7):
    pass

def reno_time_to_regain(w_max, rtt):
    pass

for w in (100, 1000, 10000):
    print(w, round(time_to_regain(w), 2), "s (CUBIC) vs", reno_time_to_regain(w, 0.1), "s (Reno, RTT 100 ms)")
```

```python tests
from math import isclose
assert isclose(cubic_window(0, 100), 70.0), "right after the loss the window is beta * w_max"
K = time_to_regain(100)
assert isclose(K, (100 * 0.3 / 0.4) ** (1 / 3))
assert isclose(cubic_window(K, 100), 100.0)
assert cubic_window(K + 1, 100) > 100 and cubic_window(K - 1, 100) < 100
assert isclose(cubic_window(K + 2, 100) - 100, 100 - cubic_window(K - 2, 100)), "symmetric about K"
assert isclose(reno_time_to_regain(1000, 0.1), 50.0)
assert time_to_regain(10000) < reno_time_to_regain(10000, 0.1)
```

:::hint
At $t = 0$: $C(0-K)^3 + W_{\max} = W_{\max} - CK^3 = W_{\max} - W_{\max}(1-\beta) = \beta W_{\max}$.
Use `** (1/3)` for the cube root (the argument is positive). Reno needs $W_{\max}/2$ RTTs.
:::

:::solution
```python
def cubic_window(t, w_max, C=0.4, beta=0.7):
    K = time_to_regain(w_max, C, beta)
    return C * (t - K) ** 3 + w_max

def time_to_regain(w_max, C=0.4, beta=0.7):
    return (w_max * (1 - beta) / C) ** (1 / 3)

def reno_time_to_regain(w_max, rtt):
    return w_max / 2 * rtt

for w in (100, 1000, 10000):
    print(w, round(time_to_regain(w), 2), "s (CUBIC) vs", reno_time_to_regain(w, 0.1), "s (Reno, RTT 100 ms)")
```
CUBIC's recovery time grows only as the cube root of the window: for a 10,000-segment window it
takes about 19 seconds, against Reno's 500 seconds. And it does not depend on the RTT at all, so
long and short flows recover in the same time, which makes sharing between them fairer. The
curve's flat part around $t = K$ is deliberate: the window lingers near the level where the last
loss happened, then probes beyond it ever faster.
:::
:::

:::summary
- **Congestion** occurs when senders exceed a link's capacity; its costs (queueing delay, wasted retransmissions, wasted upstream capacity) can cause **congestion collapse**, where goodput falls as load rises.
- TCP limits data in flight to $\min(\text{cwnd}, \text{rwnd})$; its rate is about $\text{cwnd}/RTT$, and ACKs **self-clock** the sender.
- **Slow start** doubles `cwnd` each RTT up to `ssthresh`; **congestion avoidance** adds 1 MSS per RTT; on three duplicate ACKs Reno halves the window (**fast recovery**); on a timeout `cwnd` returns to 1. Together: **AIMD**.
- Reno's average throughput is about $0.75W\cdot\text{MSS}/RTT$, or $1.22\,\text{MSS}/(RTT\sqrt p)$ (**Mathis**): it falls with RTT, and high speeds need tiny loss rates.
- AIMD converges to a **fair** share because additive increase keeps the gap between flows and multiplicative decrease halves it.
- Modern algorithms include **CUBIC** (cubic growth in time), **BBR** (model-based), delay-based schemes and **DCTCP**; **ECN** marks packets instead of dropping them; **bufferbloat** is the delay caused by huge, full buffers.
:::
