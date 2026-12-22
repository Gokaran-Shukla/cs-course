---
title: "Network measurement"
minutes: 115
objectives:
  - "Design sound measurements: choose active or passive methods and vantage points, summarise with percentiles, and put confidence intervals on loss rates"
  - "Explain how traceroute works, why load balancers make it lie, and how Paris traceroute and multipath detection fix it"
  - "Estimate path capacity from packet dispersion, and explain what cross traffic does to the estimate"
  - "Measure high-speed traffic with sampling and sketches, including the Count-Min sketch and its error bounds"
  - "Estimate traffic matrices from link loads with the gravity and tomogravity models"
---

"The network is slow." Every operator hears it, usually with nothing else to go on. Is it the
network at all, or a slow server? Which of the ten thousand links? Is it slow for everyone, or
for one request in a thousand? And the links run at 400 Gb/s, far too fast to record every
packet. Network measurement is the craft of answering such questions from the outside, with
probes you send, counters you read and samples you keep, while the thing you are measuring changes
under you. It underlies everything else in this module: traffic engineering (lesson 1) needs
demand estimates, load balancers (lessons 2 and 3) need to know where congestion is, and
congestion control (lesson 4) is measurement running in a loop. This lesson covers the core
techniques and their traps: how to measure soundly, how to discover paths, how to estimate
capacity, how to count at line rate with tiny memory, and how to infer what you cannot observe
directly.

## Measuring soundly

There are two basic approaches.

* **Active measurement** sends probe traffic and observes what happens to it: ping (round-trip
  time and loss), traceroute (the path), packet trains (capacity). It works from anywhere and
  measures exactly what you ask, but the probes are not real traffic and may be treated
  differently (routers deprioritise replies to probes), and probes add load.
* **Passive measurement** observes existing traffic: counters on switch ports, flow records,
  packet captures, the RTT a TCP or QUIC endpoint already computes. It sees what users really
  experience, but only where you have a **vantage point** (a place you can observe), and it
  raises privacy questions.

Vern Paxson's "Strategies for Sound Internet Measurement" (IMC 2004) is the classic guide to doing
either well. Its lessons, in brief: keep the raw data and the metadata about how you collected it;
calibrate your tools (a timestamp with millisecond resolution cannot measure microsecond
latencies); look for internal consistency (does the sum of the parts match the total?); and be
suspicious of results that are too clean.

Two statistical habits matter everywhere. First, latency is summarised with **percentiles**, not
means (net-350): a p99 latency is what one request in a hundred exceeds. Second, a rate measured
from a sample has uncertainty, and loss rates are small, so the uncertainty is large relative to
the value. The **Wilson score interval** gives a sensible confidence interval for a proportion,
even when you observed few or no events:

$$
\frac{\hat p + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat p (1-\hat p)}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}},
\qquad z = 1.96 \text{ for 95\%}.
$$

```python run
import math

def wilson(losses, n, z=1.96):
    p = losses / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)

for losses, n in [(0, 100), (1, 100), (10, 1000), (100, 10000), (0, 10000)]:
    lo, hi = wilson(losses, n)
    print(f"{losses:4d} lost of {n:6d} probes: estimate {losses/n:7.3%}, "
          f"95% interval [{lo:7.3%}, {hi:7.3%}]")
```

Zero losses in 100 probes is consistent with a loss rate of nearly 4%. To distinguish 0.1% loss
from 0.2%, you need tens of thousands of probes. Many "the network is losing packets" arguments
evaporate once someone computes the interval.

## Where do my packets go? Traceroute and its lies

**Traceroute** discovers the routers on a path by exploiting the IP **time-to-live (TTL)** field
(net-250). It sends probes with TTL 1, 2, 3 and so on; the router at which the TTL reaches zero
drops the probe and sends back an ICMP "time exceeded" message from its own address. The
responding address at TTL $h$ is the $h$-th hop.

Classic traceroute sends UDP probes and *changes the destination port for every probe*, to match
replies to probes. That interacts badly with **load balancers**: routers doing ECMP (lesson 3)
hash the five-tuple, so probes with different ports can take *different* paths. Hop 2 may come from
one branch and hop 3 from another, and the traceroute output joins them into a path that does not
exist.

```python run
import zlib

# Router -> possible next hops. A does per-flow load balancing over two branches of different length.
NEXT = {"S": ["A"], "A": ["B1", "B2"], "B1": ["C"], "B2": ["X"], "X": ["C"], "C": ["D"]}

def probe(ttl, flow, dst="D"):
    """Return the router whose TTL expires (or dst if reached). Load balancers hash the flow ID."""
    node = "S"
    for _ in range(ttl):
        if node == dst:
            return node
        choices = NEXT[node]
        node = choices[zlib.crc32(f"{node}|{flow}".encode()) % len(choices)]
    return node

def traceroute(paris, base_port):
    hops = []
    for ttl in range(1, 8):
        flow = base_port if paris else base_port + ttl     # classic: a new port per probe
        hops.append(probe(ttl, flow))
        if hops[-1] == "D":
            break
    return " -> ".join(hops)

print("true paths: A -> B1 -> C -> D   and   A -> B2 -> X -> C -> D\n")
for port in (33434, 33435, 33436, 33437):
    print(f"classic, ports from {port}: {traceroute(False, port)}")
for port in (33434, 33438):
    print(f"Paris,   flow ID {port}:   {traceroute(True, port)}")
```

The classic runs report links that do not exist (X to D, B2 to C, B1 to X) and even a loop
(C to C). "Avoiding traceroute anomalies with Paris traceroute" (Augustin et al., IMC 2006) fixed
this by keeping every header field that load balancers hash *constant* across a trace and matching
replies to probes using fields that load balancers ignore (such as the UDP checksum or the ICMP
sequence number). Each **Paris traceroute** shows one real path.

To see *all* the paths, vary the flow ID deliberately and keep probing each hop until new flow IDs
stop revealing new routers. The **multipath detection algorithm (MDA)** turns this into a
statistical stopping rule: to be 95% sure you have not missed a branch when you have seen $k$, you
need a certain number of probes that reveal nothing new (for two-way balancing, 6 probes after the
first branch; the numbers grow with $k$). You will build a simple version in an exercise.

:::example Reading a misleading traceroute
**Problem.** A classic traceroute reports `A -> B2 -> C -> D`, but `B2` is known to connect only
to `X`. What happened, and how would you confirm it?

**Plan.** Find a pair of real paths that, taken one hop each, produce this sequence.

**Solution.**

1. The TTL-2 probe went through B2 (the long branch) and expired there.
2. The TTL-3 probe used a different source or destination port, so the load balancer at A hashed it
   to B1; on the short branch, hop 3 is C.
3. The tool printed hop 2 from one path and hop 3 from another, inventing the link B2 to C.
4. To confirm: run Paris traceroute with several flow IDs. Each run shows a consistent path, and
   the union shows the diamond A, {B1, B2 to X}, C.

**Check.** The Paris outputs above are each real paths, and two different flow IDs show both
branches. Augustin et al. found such anomalies in a large fraction of the paths they measured,
so many published "internet maps" built from classic traceroute contained false links.
:::

Traceroute has other well-known traps: routers reply from the address of the interface the reply
leaves by (not the one the probe arrived on), so one router may appear under several addresses
(**alias resolution** combines them); MPLS tunnels can hide hops; ICMP replies are rate limited;
and the reverse path, which the replies take, may differ from the forward path entirely, so a
latency jump at hop $h$ may belong to the return journey.

## How fast is the path? Packet dispersion

The **capacity** of a path is the rate of its slowest link (the *narrow link*); its **available
bandwidth** is the unused part of the capacity of its tightest link. Both can be estimated by
sending packets and watching how far apart they arrive.

Send two packets of $L$ bits back to back (a **packet pair**). At the narrow link of capacity $C$,
the second packet must wait for the first to be transmitted, so they leave it $L/C$ seconds apart,
and faster links after it preserve that **dispersion**. The receiver measures the gap $\Delta$ and
estimates $C = L/\Delta$. The idea goes back to "A Control-Theoretic Approach to Flow Control"
(Keshav, SIGCOMM 1991).

Cross traffic spoils single measurements in two directions. A cross-traffic packet that slips
between the pair at the narrow link **expands** the gap (underestimating $C$). If the pair queues
behind cross traffic at a *later* link, the first packet waits and the second catches up, which
**compresses** the gap (overestimating $C$). "What do packet dispersion techniques measure?"
(Dovrolis, Ramanathan and Moore, INFOCOM 2001) showed that the right summary is the **mode** of
many measurements, not the mean.

```python run
import random

rng = random.Random(3)
L = 1500 * 8                 # bits per probe packet
C = 10e6                     # true narrow-link capacity: 10 Mb/s
true_gap = L / C             # 1.2 ms

gaps = []
for _ in range(2000):
    g = true_gap
    r = rng.random()
    if r < 0.30:             # cross traffic squeezed in between the pair: expansion
        g += rng.choice([64, 576, 1500]) * 8 / C
    elif r < 0.45:           # pair compressed at a faster later link (100 Mb/s)
        g = L / 100e6 + rng.uniform(0, true_gap)
    g += rng.gauss(0, 0.00002)                     # timestamp noise
    gaps.append(g)

mean_est = L / (sum(gaps) / len(gaps))
bin_w = 0.00005                                    # 50 microsecond bins
hist = {}
for g in gaps:
    hist[round(g / bin_w)] = hist.get(round(g / bin_w), 0) + 1
mode_gap = max(hist, key=hist.get) * bin_w
print(f"true capacity        {C/1e6:6.2f} Mb/s")
print(f"estimate from mean   {mean_est/1e6:6.2f} Mb/s")
print(f"estimate from mode   {L/mode_gap/1e6:6.2f} Mb/s")
```

Available bandwidth needs a different method: send **trains** of packets at increasing rates and
find the rate at which one-way delays start to *increase* (the queue at the tight link begins to
grow), as in "End-to-end available bandwidth: measurement methodology, dynamics, and relation with
TCP throughput" (Jain and Dovrolis, SIGCOMM 2002). BBR's start-up phase (lesson 4) is the same idea
used for control rather than measurement.

## Counting at line rate: sampling and sketches

A 400 Gb/s port carries tens of millions of packets per second. Questions like "which flows send
the most?" (**heavy hitters**), "how many distinct sources are there?" and "how big is each
flow?" cannot be answered by storing everything. Two families of techniques trade accuracy for
memory.

**Sampling.** Routers export **flow records** (NetFlow, or its standard successor IPFIX): one
summary per flow with its five-tuple, packet and byte counts, and start and end times. At high
speed they sample: with **1-in-$N$ packet sampling**, each packet is recorded with probability
$1/N$, and a flow seen $k$ times is estimated to have $kN$ packets. The estimate is unbiased for
large flows, but a flow of $s$ packets is missed entirely with probability $(1 - 1/N)^s$: with
$N = 1000$, nearly all flows of a few packets (most flows on the internet) are invisible. "New
Directions in Traffic Measurement and Accounting" (Estan and Varghese, SIGCOMM 2002) introduced
schemes such as *sample and hold* that find heavy hitters with far less error than uniform
sampling.

**Sketches.** A **sketch** is a small data structure that summarises a stream with provable error
bounds. The **Count-Min sketch** ("An Improved Data Stream Summary: The Count-Min Sketch and its
Applications", Cormode and Muthukrishnan, Journal of Algorithms 2005) keeps $d$ rows of $w$
counters and $d$ independent hash functions. To add $c$ to key $x$, add $c$ to counter
$h_i(x)$ in every row $i$; to estimate $x$'s count, take the *minimum* over the rows. Collisions
only ever add, so the estimate never undercounts, and with $w = \lceil e/\varepsilon \rceil$ and
$d = \lceil \ln(1/\delta) \rceil$ the overcount is at most $\varepsilon N$ (where $N$ is the
total count) with probability at least $1 - \delta$.

```python run
import random, zlib, math

class CountMin:
    def __init__(self, width, depth):
        self.w, self.d = width, depth
        self.rows = [[0] * width for _ in range(depth)]

    def _idx(self, key, i):
        return zlib.crc32(f"{i}:{key}".encode()) % self.w

    def add(self, key, count=1):
        for i in range(self.d):
            self.rows[i][self._idx(key, i)] += count

    def estimate(self, key):
        return min(self.rows[i][self._idx(key, i)] for i in range(self.d))

# Zipf-like traffic: a few flows send most of the packets
rng = random.Random(1)
flows = [f"10.0.{i // 256}.{i % 256}" for i in range(20_000)]
weights = [1 / (r + 1) ** 1.1 for r in range(len(flows))]
packets = rng.choices(flows, weights=weights, k=200_000)

eps, delta = 0.001, 0.01
cm = CountMin(math.ceil(math.e / eps), math.ceil(math.log(1 / delta)))
true = {}
for p in packets:
    cm.add(p)
    true[p] = true.get(p, 0) + 1

print(f"sketch: {cm.d} x {cm.w} = {cm.d * cm.w} counters for {len(true)} distinct flows")
top = sorted(true, key=true.get, reverse=True)[:5]
for f in top:
    print(f"{f:14s} true {true[f]:6d}  estimate {cm.estimate(f):6d}")
errs = [cm.estimate(f) - true[f] for f in true]
print("never undercounts:", min(errs) >= 0,
      f"| max overcount {max(errs)} vs bound eps*N = {eps * len(packets):.0f}")
```

About 14,000 counters summarise 200,000 packets from over 10,000 distinct flows, and every
estimate is within the guaranteed bound; the heavy hitters, which matter most, are nearly exact
because collisions add little relative to their size. Related sketches estimate the number of
distinct items in a few kilobytes ("HyperLogLog: the analysis of a near-optimal cardinality
estimation algorithm", Flajolet et al., Analysis of Algorithms 2007), and "universal" sketches
answer many queries from one structure ("One Sketch to Rule Them All: Rethinking Network Flow
Monitoring with UnivMon", Liu et al., SIGCOMM 2016). Because a Count-Min sketch is just register
arrays and hashes, it fits in a P4 pipeline (lesson 2): one row per stage, one read-modify-write
per packet. "Sonata: Query-Driven Streaming Network Telemetry" (Gupta et al., SIGCOMM 2018) splits
monitoring queries between switch sketches and stream processors.

:::example Sizing a Count-Min sketch
**Problem.** A switch must estimate per-source packet counts over one-second windows at 50 million
packets per second, with an overcount of at most 5,000 packets for any source with probability
99.9%. How many counters, and how much memory with 32-bit counters?

**Plan.** Convert the absolute error to $\varepsilon = 5000 / N$, then apply the formulas.

**Solution.**

1. $N = 5 \times 10^7$ packets per window, so $\varepsilon = 5000 / (5 \times 10^7) = 10^{-4}$.
2. Width $w = \lceil e / 10^{-4} \rceil = 27{,}183$ counters per row.
3. $\delta = 0.001$, so depth $d = \lceil \ln 1000 \rceil = \lceil 6.91 \rceil = 7$ rows.
4. Counters: $7 \times 27{,}183 = 190{,}281$; at 4 bytes each, about 760 kB.

**Check.** 760 kB of SRAM is affordable on a switch chip, while an exact table for millions of
sources is not. But 7 rows means 7 pipeline stages (or 7 register arrays in fewer stages if the
chip allows), which is the real cost on PISA hardware; designs often accept $d = 3$ or 4 and a
weaker $\delta$.
:::

## Inferring what you cannot see: traffic matrices

Traffic engineering needs the **traffic matrix**: for every ingress-egress pair of points of
presence $(i, j)$, how much traffic flows from $i$ to $j$. Operators can easily read the load on
every link (SNMP counters), but not who is talking to whom. With routing known, link loads are
linear in the matrix: stack the matrix entries into a vector $x$, and let $A$ be the **routing
matrix**, with $A_{\ell, k} = 1$ if pair $k$'s traffic crosses link $\ell$. Then

$$ y = A x , $$

where $y$ is the vector of link loads. Finding $x$ from $y$ is **network tomography** ("Network
Tomography: Estimating Source-Destination Traffic Intensities from Link Data", Vardi, Journal of
the American Statistical Association 1996). The problem is badly underdetermined: a network with
$n$ points of presence has $n(n-1)$ pairs but far fewer links, so infinitely many matrices fit the
measurements.

The fix is a **prior**. The **gravity model** assumes traffic from $i$ to $j$ is proportional to
the total leaving $i$ times the total entering $j$, both of which can be measured at the edges:
$x^{g}_{ij} = \text{out}_i \cdot \text{in}_j / T$. **Tomogravity** ("Fast Accurate Computation of
Large-Scale IP Traffic Matrices from Link Loads", Zhang, Roughan, Duffield and Greenberg,
SIGMETRICS 2003) takes the matrix closest to the gravity estimate that exactly matches the link
loads, using a weighted least-squares distance:

$$ \min_x \sum_k \frac{(x_k - x^g_k)^2}{x^g_k} \quad \text{subject to} \quad A x = y , $$

whose solution is $x = x^g + W A^\top (A W A^\top)^{+} (y - A x^g)$ with $W = \operatorname{diag}(x^g)$
and $^+$ the pseudo-inverse; negative entries are then clipped to zero.

```python run
import numpy as np
import networkx as nx

rng = np.random.default_rng(4)
G = nx.Graph([("P1", "P2"), ("P2", "P3"), ("P3", "P4"), ("P4", "P1"),
              ("P1", "P3"), ("P2", "P5"), ("P5", "P4")])
nodes = sorted(G)
pairs = [(a, b) for a in nodes for b in nodes if a != b]
links = [(u, v) for u, v in G.edges] + [(v, u) for u, v in G.edges]   # directed

A = np.zeros((len(links), len(pairs)))
for k, (s, d) in enumerate(pairs):
    path = nx.shortest_path(G, s, d)
    for e in zip(path, path[1:]):
        A[links.index(e), k] = 1

# A "true" matrix: gravity-like structure plus noise (unknown to the estimator)
size = {n: rng.lognormal(3, 0.8) for n in nodes}
x_true = np.array([size[s] * size[d] * rng.lognormal(0, 0.5) for s, d in pairs])
x_true *= 1000 / x_true.sum()

y = A @ x_true                                          # what SNMP link counters show
out = {n: sum(x_true[k] for k, (s, _) in enumerate(pairs) if s == n) for n in nodes}
inn = {n: sum(x_true[k] for k, (_, d) in enumerate(pairs) if d == n) for n in nodes}
T = sum(out.values())

x_grav = np.array([out[s] * inn[d] / T for s, d in pairs])
W = np.diag(x_grav)
x_tomo = x_grav + W @ A.T @ np.linalg.pinv(A @ W @ A.T) @ (y - A @ x_grav)
x_tomo = np.clip(x_tomo, 0, None)
x_ls = np.clip(np.linalg.pinv(A) @ y, 0, None)          # plain minimum-norm least squares

err = lambda x: np.abs(x - x_true).sum() / x_true.sum()
print(f"{len(pairs)} unknowns, {len(links)} link measurements (rank {np.linalg.matrix_rank(A)})")
print(f"relative error: least squares {err(x_ls):.2f}, gravity {err(x_grav):.2f}, "
      f"tomogravity {err(x_tomo):.2f}")
```

Least squares alone, with no prior, does worst; the gravity model, which ignores the link loads,
is better; combining them more than halves the gravity model's error. Real networks add direct
flow measurements at some routers, and modern operators often measure the matrix directly with
sampled flow records, using tomography to fill gaps and to cross-check.

## Telemetry in the datacenter

Inside a datacenter, the operator owns every device, which changes the game.

* **Ping everything.** "Pingmesh: A Large-Scale System for Data Center Network Latency Measurement
  and Analysis" (Guo et al., SIGCOMM 2015) has every server probe a chosen set of peers
  continuously, turning millions of probes into latency maps that localise problems to a rack, a
  switch or a link, and that answer "is it the network?" in seconds.
* **Trace on demand.** Everflow ("Packet-Level Telemetry in Large Datacenter Networks", Zhu et
  al., SIGCOMM 2015) mirrors chosen packets (by match rules in switches) to analysers, so that one
  bad flow can be followed hop by hop.
* **Let packets report.** With **in-band network telemetry (INT)**, a programmable switch appends
  its ID, queue length and timestamps to the packet itself; the last switch strips the record and
  exports it. Every packet can then say exactly where it waited. HPCC (lesson 3) uses this for
  congestion control.
* **Read the transport.** Endpoints already measure RTT and loss. QUIC even exposes one bit for
  passive observers, the **spin bit**, which flips once per round trip so that a network operator
  can measure RTT without decrypting anything.

Measurement studies of real traffic, such as "Network Traffic Characteristics of Data Centers in
the Wild" (Benson, Akella and Maltz, IMC 2010) and "Inside the Social Network's (Datacenter)
Network" (Roy et al., SIGCOMM 2015), showed how much datacenter traffic differs between
applications, and why designs tuned to one workload can fail on another.

:::warning Common mistakes
1. **Averaging latencies.** Means hide tails. Report percentiles, and the number of samples.
2. **Reporting rates without intervals.** "0 losses in 100 probes" does not mean 0% loss. Compute
   a confidence interval; it may be wider than the effect you are arguing about.
3. **Trusting classic traceroute through load balancers.** It can invent links and loops. Use
   Paris traceroute, and multipath probing to see all paths.
4. **Reading the reverse path into a traceroute.** The replies travel back by their own route, so
   a delay at one hop may belong to the return path. Look for delays that *persist* to later hops.
5. **Scaling sampled counts without thinking.** Multiplying by $N$ is unbiased for large flows, but
   small flows vanish and the variance of a single estimate is large.
6. **Forgetting that measurement perturbs.** Probes add load and may be treated specially; packet
   captures can drop packets under load and then report a "loss" the network never caused.
   Calibrate tools against known conditions first.
:::

:::quiz Quick check
- q: "Why does classic traceroute sometimes report links that do not exist?"
  options: ["Routers lie about their addresses", "It changes the probe's port for each TTL, so per-flow load balancers send probes down different paths", "ICMP replies are rate limited", "TTL values are decremented twice by some routers"]
  answer: B
  solution: |
    1. Load balancers hash the five-tuple; classic traceroute varies the destination port probe by probe.
    2. So hop $h$ and hop $h+1$ can come from different paths, and joining them invents a link.
    3. A is a different issue (interface addresses, solved by alias resolution); C causes missing hops (stars), not false links; D is not a common behaviour.
- q: "A Count-Min sketch's estimate for a key is never less than its true count. Why?"
  options: ["The hash functions are perfect", "Every counter for the key includes the key's own count, and collisions only add", "The sketch takes the maximum over rows", "Counts are rounded up"]
  answer: B
  solution: |
    1. Each time the key arrives, every one of its $d$ counters increases by the key's count.
    2. Other keys hashing to the same counters can only increase them further.
    3. So every row's counter is at least the true count, and the minimum over rows is too. A is unnecessary; C is wrong (it takes the minimum, to *reduce* overcount); D does not happen.
- q: "Which statements about packet-pair capacity estimation are true? Select all that apply."
  type: multi
  options: ["Dispersion after the narrow link is about $L/C$", "Cross traffic between the pair at the narrow link makes the estimate too low", "Compression at a later link makes the estimate too high", "The mean of many estimates is the most robust summary"]
  answer: [A, B, C]
  solution: |
    1. A: the second packet waits for the first to be serialised at rate $C$. True.
    2. B: extra bytes between the pair increase the gap, so $L/\Delta$ falls. True.
    3. C: queueing that delays the first packet lets the second catch up, shrinking the gap, so $L/\Delta$ rises. True.
    4. D is false: errors in both directions and heavy tails make the **mode** the robust choice, as the simulation showed.
- q: "Why is estimating a traffic matrix from link loads hard?"
  options: ["Link counters are inaccurate", "There are far more origin-destination pairs than links, so many matrices fit the same link loads", "Routing changes every second", "Traffic matrices are always symmetric"]
  answer: B
  solution: |
    1. $y = Ax$ with $A$ having fewer rows (links) than columns (pairs): the system is underdetermined.
    2. A prior such as the gravity model picks one plausible solution among infinitely many.
    3. A and C are practical nuisances, not the core difficulty; D is false.
:::

## Exercises

:::exercise [easy] Interarrival jitter
RTP (RFC 3550) estimates network jitter from packets' send timestamps $S$ and arrival times $R$.
For consecutive packets $i$ and $j$, $D = (R_j - R_i) - (S_j - S_i)$, and the running estimate is
updated as $J \leftarrow J + (|D| - J)/16$, starting from $J = 0$. Write
`jitter(send_times, recv_times)` returning the final $J$.

```python starter
def jitter(send_times, recv_times):
    pass
```

```python tests
assert jitter([0, 20, 40, 60], [100, 120, 140, 160]) == 0, "constant delay: no jitter"
J = jitter([0, 20], [100, 136])
assert abs(J - 1.0) < 1e-12, J
J = jitter([0, 20, 40], [100, 136, 140])
assert abs(J - (1.0 + (16 - 1.0) / 16)) < 1e-12, J
assert jitter([0], [5]) == 0
```

:::solution
```python
def jitter(send_times, recv_times):
    J = 0.0
    for i in range(1, len(send_times)):
        D = (recv_times[i] - recv_times[i - 1]) - (send_times[i] - send_times[i - 1])
        J += (abs(D) - J) / 16
    return J
```
$D$ compares how far apart two packets arrived with how far apart they were sent; a constant
one-way delay cancels, and so does any constant clock offset between sender and receiver, which is
why RTP can measure jitter without synchronised clocks. The $1/16$ gain makes $J$ a smoothed
average of $|D|$, the same exponentially weighted moving average idea as TCP's RTT variance and
DCTCP's $\alpha$.
:::
:::

:::exercise [easy] What sampling misses
With 1-in-`N` packet sampling, write `estimate(sampled_count, N)` (the unbiased estimate of a flow's
packets) and `p_missed(size, N)`, the probability that a flow of `size` packets is not sampled at
all. Then use them to find what fraction of 10-packet flows a 1-in-1000 sampler misses.

```python starter
def estimate(sampled_count, N):
    pass

def p_missed(size, N):
    pass
```

```python tests
assert estimate(3, 1000) == 3000
assert abs(p_missed(1, 1000) - 0.999) < 1e-12
assert abs(p_missed(10, 1000) - 0.999 ** 10) < 1e-12
assert p_missed(10, 1000) > 0.99, "almost all small flows are invisible"
assert p_missed(100_000, 1000) < 1e-40, "large flows are always seen"
assert p_missed(5, 1) == 0.0
```

:::solution
```python
def estimate(sampled_count, N):
    return sampled_count * N

def p_missed(size, N):
    return (1 - 1 / N) ** size
```
Each packet is kept independently with probability $1/N$, so the expected number of samples from
a flow of $s$ packets is $s/N$, and multiplying by $N$ gives an unbiased estimate. A flow vanishes
when all $s$ packets are skipped: $(1 - 1/N)^s$. For $s = 10$, $N = 1000$ that is about 0.990: 99%
of such flows are never seen. Sampled flow data is therefore good for traffic volumes and heavy
hitters, and poor for counting flows or studying small ones.
:::
:::

:::exercise [medium] A Count-Min sketch with a guarantee
Write `CountMin(eps, delta)` that sizes itself as $w = \lceil e/\varepsilon \rceil$,
$d = \lceil \ln(1/\delta) \rceil$, with `add(key, count=1)`, `estimate(key)` and `total` (the sum of
all counts added). Use `zlib.crc32(f"{i}:{key}".encode()) % w` as the hash for row `i`. Also add
`heavy_hitters(candidates, phi)` that returns the sorted list of candidate keys whose estimate is
at least `phi * total`.

```python starter
import math, zlib

class CountMin:
    def __init__(self, eps, delta):
        pass
    def add(self, key, count=1):
        pass
    def estimate(self, key):
        pass
    def heavy_hitters(self, candidates, phi):
        pass
```

```python tests
import random
cm = CountMin(0.01, 0.01)
assert (cm.w, cm.d) == (272, 5)
rng = random.Random(0)
keys = [f"k{i}" for i in range(3000)]
stream = rng.choices(keys, weights=[1 / (i + 1) for i in range(3000)], k=50_000)
true = {}
for k in stream:
    cm.add(k)
    true[k] = true.get(k, 0) + 1
assert cm.total == 50_000
assert all(cm.estimate(k) >= c for k, c in true.items()), "never undercounts"
bad = sum(cm.estimate(k) - c > 0.01 * cm.total for k, c in true.items())
assert bad <= 0.01 * len(true) + 1, bad
hh = cm.heavy_hitters(keys, 0.02)
assert "k0" in hh and "k1" in hh
assert all(true.get(k, 0) >= 0.01 * cm.total for k in hh), "a reported heavy hitter is at least (phi - eps) N"
cm.add("big", 7)
assert cm.estimate("big") >= 7 and cm.total == 50_007
```

:::hint
Keep `self.rows`, a list of `d` lists of `w` zeros. `estimate` takes the minimum of the key's `d`
counters. For heavy hitters, the guarantee says an estimate overcounts by at most $\varepsilon N$
with probability $1-\delta$, so any key reported at threshold $\varphi N$ truly has at least
$(\varphi - \varepsilon)N$, with that probability.
:::

:::solution
```python
import math, zlib

class CountMin:
    def __init__(self, eps, delta):
        self.w = math.ceil(math.e / eps)
        self.d = math.ceil(math.log(1 / delta))
        self.rows = [[0] * self.w for _ in range(self.d)]
        self.total = 0

    def _idx(self, key, i):
        return zlib.crc32(f"{i}:{key}".encode()) % self.w

    def add(self, key, count=1):
        self.total += count
        for i in range(self.d):
            self.rows[i][self._idx(key, i)] += count

    def estimate(self, key):
        return min(self.rows[i][self._idx(key, i)] for i in range(self.d))

    def heavy_hitters(self, candidates, phi):
        return sorted(k for k in candidates if self.estimate(k) >= phi * self.total)
```
**Why the bound holds.** In one row, the expected amount added to $x$'s counter by *other* keys is
at most $N/w \le \varepsilon N / e$ (each of the other $N$ units lands there with probability
$1/w$). By Markov's inequality, the chance that this excess exceeds $\varepsilon N$ is at most
$1/e$. The rows use independent hashes, so the chance that *all* $d$ rows exceed it is at most
$e^{-d} \le \delta$, and the minimum is within $\varepsilon N$ unless that happens. The sketch
needs a list of candidate keys to report heavy hitters, since it does not store keys; in practice a
small heap of the current top keys is kept alongside it.
:::
:::

:::exercise [medium] Capacity from dispersion
Write `capacity_estimate(gaps, packet_bits, bin_width)` that bins the measured gaps (seconds) into
bins of `bin_width` (bin index `round(g / bin_width)`), finds the most populated bin (the smallest
index on ties) and returns `packet_bits / (index * bin_width)`, the capacity estimate in bits per
second.

```python starter
def capacity_estimate(gaps, packet_bits, bin_width):
    pass
```

```python tests
L = 12000
gaps = [0.0012] * 50 + [0.0024] * 30 + [0.00012] * 20
assert abs(capacity_estimate(gaps, L, 0.00005) - 10e6) < 1, capacity_estimate(gaps, L, 0.00005)
mean_est = L / (sum(gaps) / len(gaps))
assert mean_est < 9e6, "the mean is biased by expansion"
import random
rng = random.Random(8)
noisy = [0.0012 + rng.gauss(0, 0.00001) for _ in range(300)] + [rng.uniform(0.0001, 0.004) for _ in range(200)]
est = capacity_estimate(noisy, L, 0.00005)
assert 9.5e6 < est < 10.5e6, est
assert capacity_estimate([0.001, 0.002], 8000, 0.001) == 8e6, "tie: smallest gap bin wins"
```

:::hint
Count with a dict: `counts[round(g / bin_width)] += 1`. Pick the key with the largest count, and on
equal counts the smallest key: `max(counts, key=lambda b: (counts[b], -b))`.
:::

:::solution
```python
def capacity_estimate(gaps, packet_bits, bin_width):
    counts = {}
    for g in gaps:
        b = round(g / bin_width)
        counts[b] = counts.get(b, 0) + 1
    best = max(counts, key=lambda b: (counts[b], -b))
    return packet_bits / (best * bin_width)
```
The mode is robust because expansion and compression scatter the bad measurements over many
different values, while undisturbed pairs pile up at $L/C$. The bin width is a real choice: too
narrow and timestamp noise splits the true peak over several bins; too wide and the estimate is
coarse. Choosing it adaptively, and choosing probe sizes to make the right peak stand out, is what
tools built on packet dispersion spend most of their effort on.
:::
:::

:::exercise [hard] Discovering all paths
Write `discover(probe, dst, stop, max_ttl=16)` in the spirit of the multipath detection algorithm.
`probe(ttl, flow)` returns the router at hop `ttl` for flow ID `flow` (as in the lesson). For each
TTL from 1, send probes with flow IDs 0, 1, 2, ... until `stop` consecutive probes reveal no new
router at that hop. Record the set of routers seen at each hop, and every link `(a, b)` such that
some flow saw `a` at hop `ttl - 1` and `b` at hop `ttl` (with `a != b`). Stop after the TTL at which
only `dst` is seen. Return `(hops, links)`: a dict from TTL to set, and a set of pairs.

```python starter
def discover(probe, dst, stop, max_ttl=16):
    pass
```

```python tests
import zlib
NEXT = {"S": ["A"], "A": ["B1", "B2", "B3", "B4"], "B1": ["C"], "B2": ["C"], "B3": ["E"],
        "B4": ["E"], "C": ["F"], "E": ["F"], "F": ["G1", "G2"], "G1": ["D"], "G2": ["D"]}
calls = 0
def probe(ttl, flow, dst="D"):
    global calls
    calls += 1
    node = "S"
    for _ in range(ttl):
        if node == dst:
            return node
        nxt = NEXT[node]
        node = nxt[zlib.crc32(f"{node}|{flow}".encode()) % len(nxt)]
    return node

hops, links = discover(probe, "D", stop=8)
assert hops == {1: {"A"}, 2: {"B1", "B2", "B3", "B4"}, 3: {"C", "E"}, 4: {"F"},
                5: {"G1", "G2"}, 6: {"D"}}, hops
true_links = {(a, b) for a, bs in NEXT.items() for b in bs if a != "S"}
assert links == true_links, links ^ true_links
few, _ = discover(probe, "D", stop=2)
assert any(len(few[t]) < len(hops[t]) for t in hops), "too few probes can miss branches"
```

:::hint
For each TTL keep `seen`, the flow counter and `quiet` (probes since the last new router), and
remember `per_flow[flow] = router`. After finishing a TTL, for each flow used, call
`probe(ttl - 1, flow)` to find its previous hop and add the link. Why is it safe to re-probe the
previous hop with the same flow ID? (Because per-flow load balancers are deterministic: the same
flow ID takes the same path, which is exactly the Paris traceroute insight.)
:::

:::solution
```python
def discover(probe, dst, stop, max_ttl=16):
    hops, links = {}, set()
    for ttl in range(1, max_ttl + 1):
        seen, per_flow = set(), {}
        flow, quiet = 0, 0
        while quiet < stop:
            router = probe(ttl, flow)
            per_flow[flow] = router
            if router in seen:
                quiet += 1
            else:
                seen.add(router)
                quiet = 0
            flow += 1
        hops[ttl] = seen
        if ttl > 1:
            for f, router in per_flow.items():
                prev = probe(ttl - 1, f)
                if prev != router:
                    links.add((prev, router))
        if seen == {dst}:
            break
    return hops, links
```
Because the same flow ID follows the same path, probing hop $h-1$ and hop $h$ with one flow ID
reveals a real link, never an invented one. The stopping rule trades probes for confidence: with
`stop=2`, a four-way balancer is easily cut short before all branches appear. The real MDA chooses
the number of quiet probes from the number of branches already seen, so that the probability of
missing a branch is bounded (for example, below 5% per hop). "Measuring Load-balanced Paths in the
Internet" (Augustin, Friedman and Teixeira, IMC 2007) used it to show how common multipath routing
is on the internet.
:::
:::

:::exercise [hard] Tomogravity
Write `tomogravity(A, y, out_tot, in_tot, pairs)`: `A` is the routing matrix (numpy array), `y` the
link loads, `out_tot` and `in_tot` dicts of total traffic leaving and entering each node, and
`pairs` the list of `(src, dst)` pairs in the column order of `A`. Return `(x_gravity, x_tomo)`, the
gravity estimate and the tomogravity estimate (negative entries clipped to 0).

```python starter
import numpy as np

def tomogravity(A, y, out_tot, in_tot, pairs):
    pass
```

```python tests
import numpy as np, networkx as nx
rng = np.random.default_rng(11)
G = nx.cycle_graph(["a", "b", "c", "d", "e"])
G.add_edge("a", "c")
nodes = sorted(G)
pairs = [(s, d) for s in nodes for d in nodes if s != d]
links = [(u, v) for u, v in G.edges] + [(v, u) for u, v in G.edges]
A = np.zeros((len(links), len(pairs)))
for k, (s, d) in enumerate(pairs):
    p = nx.shortest_path(G, s, d)
    for e in zip(p, p[1:]):
        A[links.index(e), k] = 1
def totals(x):
    o = {n: sum(x[k] for k, (s, _) in enumerate(pairs) if s == n) for n in nodes}
    i = {n: sum(x[k] for k, (_, d) in enumerate(pairs) if d == n) for n in nodes}
    return o, i
sz = {n: rng.lognormal(2, 1) for n in nodes}
x_true = np.array([sz[s] * sz[d] * rng.lognormal(0, 0.6) for s, d in pairs])
o, i = totals(x_true)
xg, xt = tomogravity(A, A @ x_true, o, i, pairs)
err = lambda x: np.abs(x - x_true).sum() / x_true.sum()
assert err(xt) < err(xg), (err(xt), err(xg))
assert (xt >= 0).all()
T = sum(o.values())
assert np.allclose(xg, [o[s] * i[d] / T for s, d in pairs])
_, xt2 = tomogravity(A, A @ xg, o, i, pairs)          # link loads the prior already explains
assert np.allclose(xt2, xg), "if the prior matches the link loads, tomogravity keeps it"
```

:::hint
Build `xg` from the totals. Then `W = np.diag(xg)` and
`xt = xg + W @ A.T @ np.linalg.pinv(A @ W @ A.T) @ (y - A @ xg)`, clipped with `np.clip`. Why does
the last test pass? (If `A @ xg == y`, the correction term is zero.)
:::

:::solution
```python
import numpy as np

def tomogravity(A, y, out_tot, in_tot, pairs):
    T = sum(out_tot.values())
    xg = np.array([out_tot[s] * in_tot[d] / T for s, d in pairs])
    W = np.diag(xg)
    correction = W @ A.T @ np.linalg.pinv(A @ W @ A.T) @ (y - A @ xg)
    return xg, np.clip(xg + correction, 0, None)
```
**Derivation.** Minimise $\sum_k (x_k - x^g_k)^2 / x^g_k = (x - x^g)^\top W^{-1} (x - x^g)$
subject to $Ax = y$. With a Lagrange multiplier $\lambda$, the optimum satisfies
$W^{-1}(x - x^g) = A^\top \lambda$, so $x = x^g + W A^\top \lambda$; substituting into $Ax = y$
gives $A W A^\top \lambda = y - A x^g$, solved with the pseudo-inverse because $AWA^\top$ may be
singular (some link loads are linear combinations of others). Weighting by $1/x^g_k$ lets large
entries move more than small ones, which matches how errors in real matrices behave. When the
gravity prior already explains the link loads, the correction vanishes, as the last test checks.
:::
:::

:::summary
- **Active** measurement probes the network; **passive** measurement observes real traffic from **vantage points**. Keep raw data, calibrate tools, check consistency, report **percentiles** and **confidence intervals** (Wilson for loss rates).
- **Traceroute** uses TTL expiry; classic traceroute invents links through per-flow load balancers. **Paris traceroute** keeps flow fields constant; **MDA** varies them deliberately to enumerate all paths.
- **Packet-pair dispersion** estimates narrow-link capacity $C = L/\Delta$; cross traffic expands or compresses gaps, so take the **mode**. Rising one-way delay in packet trains reveals available bandwidth.
- At line rate, use **sampling** (unbiased for big flows, blind to small ones) and **sketches**: the **Count-Min sketch** never undercounts and overcounts by at most $\varepsilon N$ with probability $1-\delta$ using $\lceil e/\varepsilon\rceil \times \lceil\ln(1/\delta)\rceil$ counters.
- **Traffic matrices** follow from link loads only with a prior: **gravity** from edge totals, refined by **tomogravity** to match the link loads exactly.
- Datacenters measure from every server (Pingmesh), trace chosen packets (Everflow) and let packets carry switch state (**INT**); QUIC's **spin bit** exposes RTT to passive observers.
:::
