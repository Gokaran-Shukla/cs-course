---
title: "Datacenter networks"
minutes: 120
objectives:
  - "Explain the requirements of datacenter networks: east-west traffic, bisection bandwidth, oversubscription, failures and tail latency"
  - "Build and analyse Clos and fat-tree topologies, counting switches, hosts and equal-cost paths"
  - "Explain ECMP hashing, simulate its flow collisions with max-min fair sharing, and compare it with centralised and flowlet-based load balancing"
  - "Explain incast and why datacenters need their own transport, and model DCTCP's ECN-based control loop"
  - "Name the main research systems in datacenter networking and what each contributed"
---

A web search touches a thousand servers. A training job for a large neural network moves
terabytes between thousands of accelerators every few minutes, and the job runs only as fast as
its slowest exchange. A datacenter with 100,000 servers in which every server should be able to
talk to every other at its full 100 Gb/s needs a network with 10 petabits per second of internal
capacity. No single switch comes close: the largest switch chips have a few hundred ports. And
the network must keep working while, somewhere in it, a link or a switch fails every few minutes.
This lesson shows how such networks are built from thousands of identical cheap switches wired in
a mathematical pattern from the 1950s, how traffic is spread over the hundreds of paths between
any two servers, why that spreading goes wrong, and why the datacenter needed its own version of
TCP.

## What a datacenter network must do

Traffic in a datacenter is mostly **east-west** (server to server, inside the building) rather
than **north-south** (between the building and the internet), because one user request fans out
into many internal requests, storage is replicated across racks, and distributed computations
(dist-300's MPI jobs, dist-301's MapReduce) shuffle data among all their workers. The metrics
that matter follow from that.

* **Bisection bandwidth**: cut the servers into two equal halves in the worst possible way; the
  bisection bandwidth is the total capacity of the links crossing the cut. **Full bisection
  bandwidth** means any half can send to the other half at full line rate.
* **Oversubscription**: at a switch, the ratio of the capacity facing down (towards servers) to
  the capacity facing up. A rack switch with 48 servers at 25 Gb/s (1,200 Gb/s down) and 6
  uplinks of 100 Gb/s (600 Gb/s up) is **2:1 oversubscribed**: if every server sends out of the
  rack at once, each gets half its line rate. 1:1 is full bisection.
* **Failure tolerance**: with $10^5$ servers and $10^4$ switches, something is always broken.
  Many paths between servers, and fast rerouting, matter more than reliable individual parts.
* **Latency, especially tail latency**: net-350 showed how a request that fans out to 100 servers
  waits for the slowest. A few microseconds of queueing per switch hop add up across the tail.
* **Cost and power**: cabling, optics and switch chips dominate. Using many identical commodity
  switches is far cheaper than a few huge chassis.

Early datacenters used a tree: racks under aggregation switches under a pair of big core routers.
Bandwidth thinned out towards the top (oversubscription of 20:1 or worse was common), so
applications had to be careful about which racks they used. The **Clos network** fixed that.

## Clos networks and the fat-tree

In 1953 Charles Clos showed how to build a large non-blocking telephone switch from small ones,
arranged in stages so that every input reaches every output through many middle switches ("A
Study of Non-Blocking Switching Networks", Bell System Technical Journal, 1953). Datacenters
use the same idea, folded so that each switch's ports face both down and up.

The **k-ary fat-tree** ("A Scalable, Commodity Data Center Network Architecture", Al-Fares,
Loukissas and Vahdat, SIGCOMM 2008) builds a full-bisection network from switches that all have
$k$ ports:

* There are $k$ **pods**. Each pod has $k/2$ **edge** (top-of-rack) switches and $k/2$
  **aggregation** switches, fully connected to each other.
* Each edge switch uses $k/2$ ports for hosts and $k/2$ for aggregation switches.
* There are $(k/2)^2$ **core** switches. Aggregation switch $a$ of every pod connects to core
  switches $a \cdot k/2, \dots, a \cdot k/2 + k/2 - 1$ (one "column" of the core).

So the network has $k^3/4$ hosts, $5k^2/4$ switches, and $(k/2)^2$ shortest paths between two
hosts in different pods (choose any aggregation switch, then any core switch in its column).

```text
k = 4:            c0  c1        c2  c3          core: (k/2)^2 = 4
                  | \ /|        |\  /|
 pod 0:         a0_0  a0_1    ...                 aggregation: k/2 per pod
                  |  X  |
                e0_0  e0_1                         edge: k/2 per pod
                /  \  /  \
               h    h h    h                       hosts: k/2 per edge, 16 in all
```

```python run
import networkx as nx

def fat_tree(k):
    """Nodes: hosts ('h',p,e,i), edge ('e',p,e), aggregation ('a',p,a), core ('c',a,c)."""
    G, half = nx.Graph(), k // 2
    for p in range(k):
        for e in range(half):
            for i in range(half):
                G.add_edge(("h", p, e, i), ("e", p, e))
            for a in range(half):
                G.add_edge(("e", p, e), ("a", p, a))
        for a in range(half):
            for c in range(half):
                G.add_edge(("a", p, a), ("c", a, c))
    return G

for k in (4, 8, 16, 48):
    G = fat_tree(k)
    kinds = [n[0] for n in G]
    hosts, switches = kinds.count("h"), len(kinds) - kinds.count("h")
    print(f"k={k:3d}: {hosts:6d} hosts, {switches:5d} switches, every switch degree "
          f"{max(d for n, d in G.degree if n[0] != 'h')}")

G = fat_tree(4)
paths = list(nx.all_shortest_paths(G, ("h", 0, 0, 0), ("h", 1, 0, 0)))
print("shortest paths between pods for k=4:", len(paths))
print("one of them:", paths[0])
```

Every switch has exactly $k$ ports in use, every layer has the same total capacity, and the
network has full bisection bandwidth: any permutation of traffic *can* be carried at line rate, if
it is routed well. That "if" is the subject of the next section.

Production fabrics generalise the fat-tree: **leaf-spine** (two layers: every leaf, or rack,
switch connects to every spine switch) for smaller sites, and three or more layers for large
ones, often oversubscribed at the rack where traffic allows. "VL2: A Scalable and Flexible Data
Center Network" (Greenberg et al., SIGCOMM 2009) built a Clos with random traffic spreading and a
flat address space; "Jupiter Rising: A Decade of Clos Topologies and Centralized Control in
Google's Datacenter Network" (Singh et al., SIGCOMM 2015) tells how one operator's fabric grew
through five generations to more than a petabit per second of bisection. Others asked whether
the tree shape is needed at all: "Jellyfish: Networking Data Centers Randomly" (Singla et al.,
NSDI 2012) wires switches as a random regular graph, which supports more servers at full rate
for the same equipment, at the cost of irregular routing and cabling.

:::example Sizing a fat-tree
**Problem.** You have 64-port switches and need to connect 50,000 servers at full bisection
bandwidth. Does one 64-ary fat-tree suffice, how many switches does it need, and how many
servers per rack does it imply?

**Plan.** Use the formulas: $k^3/4$ hosts, $5k^2/4$ switches, $k/2$ hosts per edge switch.

**Solution.**

1. Hosts: $64^3/4 = 65{,}536 \ge 50{,}000$. One fat-tree suffices, with room to grow.
2. Switches: $5 \cdot 64^2 / 4 = 5{,}120$: 2,048 edge, 2,048 aggregation and 1,024 core.
3. Each edge switch has $64/2 = 32$ host ports, so racks hold 32 servers.
4. Links: each host has one; each edge switch has 32 up; each aggregation switch 32 up:
   $65{,}536 + 65{,}536 + 65{,}536 \approx 197{,}000$ cables, two-thirds of them between
   switches, many needing optics.

**Check.** A full fat-tree for 50,000 servers uses about one switch per 13 hosts, and its cables
cost as much as its switches. Real designs often oversubscribe the edge (say 3:1, with 48 host
ports and 16 uplinks per rack switch), which cuts the upper layers by a factor of three, accepting
contention for traffic leaving the rack.
:::

## ECMP: spreading traffic over many paths

Between two hosts in different pods of a $k$-ary fat-tree there are $(k/2)^2$ equal-cost paths.
Routers choose among equal-cost next hops with **ECMP** (equal-cost multipath): hash the
packet's **five-tuple** (source and destination address, protocol, source and destination port)
and use the hash to pick a next hop. Hashing the five-tuple keeps every packet of a **flow** on the
same path, which matters because TCP treats reordered packets as a sign of loss. Different flows
get different, random-looking paths. Routing protocols such as BGP (the usual choice inside large
datacenters, as described in RFC 7938) or a central controller install the sets of equal-cost
next hops; the hashing itself happens in the switch chip.

ECMP is stateless, simple and works well when there are many small flows. It fails when a few
large, long-lived flows (**elephants**) share the network, because hashing does not look at load:
two elephants can hash onto the same link while another sits idle. Each then gets half the rate,
and no amount of waiting fixes it, because the hash never changes.

To measure the damage we need a model of how flows share links. The standard one is
**max-min fairness**: rates are as equal as possible, in the sense that you cannot raise any
flow's rate without lowering the rate of a flow that is already no faster. TCP's long-run
behaviour is close to it. It is computed by **water-filling** (or **progressive filling**): raise
all flows' rates together until some link is full; freeze the flows on that link; continue with
the rest.

The experiment below puts one long flow from every host to a random other host (a random
**permutation**, which a full-bisection network could carry at full rate) on a $k=8$ fat-tree.
ECMP picks the aggregation and core switch at random for each flow; a centralised scheduler, the
idea of "Hedera: Dynamic Flow Scheduling for Data Center Networks" (Al-Fares et al., NSDI 2010),
places each flow on the path whose busiest link is least loaded.

```python run
import random

def waterfill(flows, cap):
    """Max-min fair rates. flows: list of lists of links; cap: dict link -> capacity."""
    rate, active, remaining = {}, set(range(len(flows))), dict(cap)
    users = {l: set() for l in cap}
    for i, f in enumerate(flows):
        for l in f:
            users[l].add(i)
    while active:
        share = min(remaining[l] / len(users[l] & active) for l in cap if users[l] & active)
        frozen = set()
        for l in cap:
            n = len(users[l] & active)
            if n and abs(remaining[l] / n - share) < 1e-12:   # a link that is now full
                frozen |= users[l] & active
        for i in frozen:
            rate[i] = share
            for l in flows[i]:
                remaining[l] -= share
        active -= frozen
    return rate

def candidate_paths(k, s, d):
    """Equal-cost paths as lists of directed links between hosts s=(p,e,i) and d."""
    (sp, se, _), (dp, de, _) = s, d
    up = [(("h",) + s, ("e", sp, se))]
    down = [(("e", dp, de), ("h",) + d)]
    if (sp, se) == (dp, de):
        return [up + down]
    if sp == dp:
        return [up + [(("e", sp, se), ("a", sp, a)), (("a", sp, a), ("e", dp, de))] + down
                for a in range(k // 2)]
    return [up + [(("e", sp, se), ("a", sp, a)), (("a", sp, a), ("c", a, c)),
                  (("c", a, c), ("a", dp, a)), (("a", dp, a), ("e", dp, de))] + down
            for a in range(k // 2) for c in range(k // 2)]

def experiment(k, seed, scheduler):
    rng = random.Random(seed)
    hosts = [(p, e, i) for p in range(k) for e in range(k // 2) for i in range(k // 2)]
    dsts = hosts[:]
    rng.shuffle(dsts)
    load, flows = {}, []
    for s, d in zip(hosts, dsts):
        if s == d:
            continue
        paths = candidate_paths(k, s, d)
        if scheduler == "ecmp":
            path = rng.choice(paths)                        # what a hash does, in effect
        else:                                               # least-loaded path (Hedera-like)
            path = min(paths, key=lambda p: max(load.get(l, 0) for l in p))
        for l in path:
            load[l] = load.get(l, 0) + 1
        flows.append(path)
    cap = {l: 1.0 for f in flows for l in f}               # every link: capacity 1 (directed)
    rates = waterfill(flows, cap)
    return sum(rates.values()) / len(rates), max(load.values())

for scheduler in ("ecmp", "central"):
    results = [experiment(8, seed, scheduler) for seed in range(5)]
    avg = sum(r[0] for r in results) / len(results)
    print(f"{scheduler:8s} mean flow rate {avg:.2f} of line rate; "
          f"busiest link carries {max(r[1] for r in results)} flows")
```

With ECMP the average flow gets only about half of its line rate, although the network could carry
every flow at full rate: collisions on the way up and on the way down compound. A scheduler that
sees all flows does much better, though greedy placement is not perfect either. The gap closes
when flows are many and small (hashing then averages out), which is why the elephants matter.

:::example How likely is an ECMP collision?
**Problem.** An edge switch has $n = 4$ uplinks, and $m = 4$ elephant flows leave it at once. ECMP
hashes each uniformly at random. What is the probability that no two flows share an uplink, and
the expected number of idle uplinks?

**Plan.** Count assignments with all flows on different uplinks; for idle uplinks use linearity of
expectation.

**Solution.**

1. Total assignments: $4^4 = 256$. Collision-free ones: $4! = 24$ (each flow a different
   uplink). Probability: $24/256 \approx 9.4\%$.
2. An uplink is idle when all 4 flows miss it: probability $(3/4)^4 \approx 0.316$.
3. Expected idle uplinks: $4 \times 0.316 \approx 1.27$. So on average more than a quarter of
   the uplink capacity is wasted while other uplinks carry two or more flows.

**Check.** Simulate it: `sum(len(set(random.choices(range(4), k=4))) < 4 for _ in range(10**5))`
counts collisions; about 90.6% of trials have at least one. In general the expected fraction of
idle links is $(1 - 1/n)^m$, about $e^{-1} \approx 37\%$ when $m = n$: the classic balls-in-bins
result behind ECMP's trouble with elephants.
:::

## Beyond ECMP

Several families of fixes followed, each trading information for complexity.

| Approach | Idea | Representative work |
|---|---|---|
| Central scheduling | detect elephants, compute placements centrally | Hedera (NSDI 2010) |
| Weighted ECMP | uneven weights when links fail or capacities differ | "WCMP: Weighted Cost Multipathing for Improved Fairness in Data Centers" (Zhou et al., EuroSys 2014) |
| Congestion-aware flowlets | switches track path congestion and send each new flowlet on the least congested path | CONGA (SIGCOMM 2014) |
| Oblivious flowlets | re-hash at random at every flowlet gap; congestion naturally shortens flowlets on bad paths | LetFlow (NSDI 2017) |
| Per-packet spraying | send each packet on a random or least-loaded port, tolerate reordering | "DRILL: Micro Load Balancing for Low-latency Data Center Networks" (Ghorbani et al., SIGCOMM 2017) |
| Multipath transport | the end host splits a connection over several paths | Multipath TCP |

Central scheduling reacts in seconds or slower, too slow for most flows, which last milliseconds.
**Flowlet switching** (you modelled it in P4 in lesson 2) works at the timescale of packet bursts:
a gap longer than the path delay difference lets a flow move without reordering. CONGA carries
congestion feedback in packet headers between leaf switches, so each leaf knows how loaded every
path to every other leaf is; it handles **asymmetry** (after a link failure, paths are no longer
equal) far better than ECMP, which keeps sending an equal share into the damaged part of the
network.

## Transport inside the datacenter

A datacenter is an unusual place for TCP. Round-trip times are tens of microseconds, not tens of
milliseconds. Switch buffers are **shallow** (a few megabytes shared among dozens of ports),
because fast on-chip memory is expensive. And traffic patterns are synchronised: in
**partition-aggregate** workloads, a front end asks 100 workers for a piece of the answer and they
all reply at the same instant. The replies converge on one switch port, overflow its buffer, and
some are lost. With TCP's minimum retransmission timeout of hundreds of milliseconds, a request
that should take 1 ms takes 200. This collapse of throughput is **incast**, and fixing the timeout
alone helps a lot ("Safe and Effective Fine-grained TCP Retransmissions for Datacenter
Communication", Vasudevan et al., SIGCOMM 2009).

The deeper problem is that loss-based TCP (Reno, CUBIC; net-250) increases its window until the
buffer overflows. So the queue is full most of the time: short flows queue behind long ones (high
latency), and a burst finds no room (loss). **DCTCP** ("Data Center TCP (DCTCP)", Alizadeh et al.,
SIGCOMM 2010) keeps queues short with three small changes:

1. The switch **marks** packets with ECN (the congestion-experienced bit from net-250) whenever its
   instantaneous queue exceeds a threshold $K$, much smaller than the buffer.
2. The receiver echoes each mark back exactly, so the sender learns the *fraction* $F$ of its
   packets that were marked in the last round trip.
3. The sender keeps a running estimate $\alpha \leftarrow (1-g)\alpha + gF$ (with $g = 1/16$) and,
   in each round trip with marks, cuts its window in proportion:
   $$ \text{cwnd} \leftarrow \text{cwnd} \cdot (1 - \alpha/2). $$

Mild congestion (few marks) gives a gentle cut; heavy congestion ($\alpha \to 1$) halves the
window as TCP would. The result is a queue that hovers around $K$ instead of the buffer size.
The model below runs Reno and DCTCP flows through one bottleneck, round trip by round trip. A
flow's window counts the packets it has in flight; whatever exceeds the bandwidth-delay product
(BDP) of the path waits in the queue.

```python run
def frac_above(q0, q1, level):
    """Fraction of a round in which a queue moving linearly from q0 to q1 is above level."""
    if q0 == q1:
        return 1.0 if q0 > level else 0.0
    t = (level - q0) / (q1 - q0)
    if q1 > q0:
        return 1.0 if t <= 0 else (0.0 if t >= 1 else 1 - t)
    return 0.0 if t <= 0 else (1.0 if t >= 1 else t)

def simulate(algo, n=2, bdp=100, buf=300, K=20, rounds=600, g=1/16):
    w = [1.0 + i for i in range(n)]               # windows in packets
    alpha, q_prev, queue, util = [0.0] * n, 0.0, [], []
    for r in range(rounds):
        W = sum(w)
        q = min(max(W - bdp, 0.0), buf)           # packets beyond the pipe wait in the queue
        drop = W - bdp > buf                       # buffer overflow: loss
        F = frac_above(q_prev, q, K)               # fraction of packets marked this round
        queue.append(q); util.append(min(1.0, W / bdp)); q_prev = q
        for i in range(n):
            if algo == "dctcp":
                alpha[i] = (1 - g) * alpha[i] + g * F
            if drop:
                w[i] = max(1.0, w[i] / 2)          # both react to loss by halving
            elif algo == "dctcp" and F > 0:
                w[i] = max(1.0, w[i] * (1 - alpha[i] / 2))
            else:
                w[i] += 1                          # additive increase
    h = rounds // 2                                # report the steady state
    return sum(queue[h:]) / (rounds - h), max(queue[h:]), sum(util[h:]) / (rounds - h)

for buf in (300, 30):
    for algo in ("reno", "dctcp"):
        avg_q, max_q, u = simulate(algo, buf=buf)
        print(f"buffer {buf:3d} pkts  {algo:5s}: mean queue {avg_q:6.1f} pkts, "
              f"max {max_q:5.1f}, link utilisation {u:.2f}")
```

With a deep buffer, Reno keeps an average of about 200 packets queued (the sawtooth runs between
half and all of the buffer) while DCTCP holds about 15, at the same full utilisation: every packet
of a short flow waits about 13 times less. With a shallow buffer Reno can no longer keep the link
busy after halving, while DCTCP still can. The paper shows that $K$ should exceed roughly
$\text{BDP}/7$ for full throughput; the queue then oscillates in a narrow band around $K$.

The ideas continued. **pFabric** ("pFabric: Minimal Near-Optimal Datacenter Transport",
Alizadeh et al., SIGCOMM 2013) has switches serve packets in order of their flow's remaining
size, approximating shortest-remaining-time-first scheduling. **Homa** ("Homa: A Receiver-Driven
Low-Latency Transport Protocol Using Network Priorities", Montazeri et al., SIGCOMM 2018) lets
receivers grant permission to send, using switch priority queues. With RDMA, which needs a nearly
lossless network, **DCQCN** ("Congestion Control for Large-Scale RDMA Deployments", Zhu et al.,
SIGCOMM 2015) adapts DCTCP's idea to network cards, and **HPCC** ("HPCC: High Precision
Congestion Control", Li et al., SIGCOMM 2019) uses in-band telemetry (lesson 5) to read exact queue
lengths and link loads from switches. **Swift** ("Swift: Delay is Simple and Effective for
Congestion Control in the Datacenter", Kumar et al., SIGCOMM 2020) uses precisely measured delay
instead of marks. Lesson 4 returns to congestion control on the wide-area internet.

:::warning Common mistakes
1. **Confusing total capacity with bisection bandwidth.** Many fast links do not help if the
   worst cut through the network is thin. Compute the cut.
2. **Assuming ECMP balances load.** It balances *flows* in expectation, not bytes. A few elephants
   can collide and halve their rates while other links idle.
3. **Using the same hash at every layer.** If two layers hash the same fields with the same
   function, flows that agree at the first layer also agree at the second (**hash
   polarisation**), and some links get no traffic. Salt the hash per switch.
4. **Spraying packets with an unmodified TCP stack.** Per-packet load balancing reorders packets,
   and TCP reads reordering as loss. It needs reordering-tolerant receivers or transport changes.
5. **Choosing the ECN threshold like a buffer size.** $K$ should be a small fraction of the
   buffer, but not below about BDP/7, or the link idles after each cut.
6. **Treating a single fat-tree formula as the design.** Real fabrics are oversubscribed where
   traffic allows, built in generations with mixed link speeds, and must survive failures that
   make the topology asymmetric.
:::

:::quiz Quick check
- q: "How many hosts and switches does a 24-ary fat-tree have?"
  options: ["3,456 hosts and 720 switches", "13,824 hosts and 720 switches", "3,456 hosts and 576 switches", "1,728 hosts and 720 switches"]
  answer: A
  solution: |
    1. Hosts: $k^3/4 = 24^3/4 = 13{,}824/4 = 3{,}456$.
    2. Switches: $5k^2/4 = 5 \cdot 576/4 = 720$ (288 edge, 288 aggregation, 144 core).
    3. B forgets to divide by 4; C counts $k^2$ switches; D halves the host count again.
- q: "A rack switch has 40 servers at 25 Gb/s and 4 uplinks at 100 Gb/s. What is its oversubscription ratio?"
  options: ["1:1", "2.5:1", "4:1", "10:1"]
  answer: B
  solution: |
    1. Down: $40 \times 25 = 1{,}000$ Gb/s. Up: $4 \times 100 = 400$ Gb/s.
    2. Ratio $1000/400 = 2.5$, so **2.5:1**: when all servers send out of the rack, each gets 40% of its rate.
    3. A would need 1,000 Gb/s of uplinks; C and D divide the wrong quantities (servers per uplink, servers per 4 uplinks).
- q: "Which statements about ECMP are true? Select all that apply."
  type: multi
  options: ["It hashes header fields so that all packets of a flow take the same path", "It looks at current link load when choosing a path", "Two large flows can collide on one link while another link idles", "Salting the hash differently at each switch avoids hash polarisation"]
  answer: [A, C, D]
  solution: |
    1. A: hashing the five-tuple pins a flow to a path, avoiding reordering. True.
    2. B is false: ECMP is oblivious to load; that is its main weakness.
    3. C: exactly the elephant-collision problem simulated in the lesson. True.
    4. D: with different salts, choices at successive layers are independent. True.
- q: "A DCTCP sender has $\\alpha = 0.2$ and a window of 50 packets. In the last round trip some packets were marked. What is its new window (ignoring the update of $\\alpha$ itself)?"
  options: ["25", "40", "45", "49"]
  answer: C
  solution: |
    1. DCTCP cuts by the factor $1 - \alpha/2 = 1 - 0.1 = 0.9$.
    2. $50 \times 0.9 = 45$.
    3. A is TCP's halving; B cuts by $\alpha$ instead of $\alpha/2$; D is a cut of one packet, as if marks were ignored.
:::

## Exercises

:::exercise [easy] Fat-tree arithmetic
Write `fat_tree_counts(k)` returning a dict with keys `hosts`, `edge`, `aggregation`, `core`,
`switches` and `paths` (the number of shortest paths between hosts in different pods). Raise
`ValueError` unless `k` is an even integer of at least 2.

```python starter
def fat_tree_counts(k):
    pass
```

```python tests
c = fat_tree_counts(4)
assert c == {"hosts": 16, "edge": 8, "aggregation": 8, "core": 4, "switches": 20, "paths": 4}, c
c = fat_tree_counts(64)
assert c["hosts"] == 65536 and c["switches"] == 5120 and c["paths"] == 1024
for bad in (3, 0, -2):
    try:
        fat_tree_counts(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"k={bad} should be rejected")
```

:::solution
```python
def fat_tree_counts(k):
    if not isinstance(k, int) or k < 2 or k % 2:
        raise ValueError("k must be an even integer >= 2")
    half = k // 2
    edge = aggregation = k * half
    core = half * half
    return {"hosts": k * half * half, "edge": edge, "aggregation": aggregation,
            "core": core, "switches": edge + aggregation + core, "paths": half * half}
```
$k$ pods with $k/2$ edge switches each give $k^2/2$ edge switches, and the same number of
aggregation switches; the core has $(k/2)^2$. Hosts are $k$ pods × $k/2$ edge switches × $k/2$
ports $= k^3/4$. A path between pods picks one of $k/2$ aggregation switches and one of $k/2$
core switches in its column, $(k/2)^2$ choices.
:::
:::

:::exercise [easy] Oversubscription
Write `oversubscription(down_ports, down_gbps, up_ports, up_gbps)` that returns the
oversubscription ratio as a float (for example `2.5` for 2.5:1), and
`per_server_gbps(down_ports, down_gbps, up_ports, up_gbps)`, the rate each server gets when all of
them send out of the rack at once (never more than its own link rate).

```python starter
def oversubscription(down_ports, down_gbps, up_ports, up_gbps):
    pass

def per_server_gbps(down_ports, down_gbps, up_ports, up_gbps):
    pass
```

```python tests
assert oversubscription(48, 25, 6, 100) == 2.0
assert oversubscription(40, 25, 4, 100) == 2.5
assert per_server_gbps(48, 25, 6, 100) == 12.5
assert per_server_gbps(32, 100, 32, 100) == 100, "1:1 gives line rate"
assert per_server_gbps(16, 25, 8, 100) == 25, "undersubscribed: limited by the server's own link"
```

:::solution
```python
def oversubscription(down_ports, down_gbps, up_ports, up_gbps):
    return (down_ports * down_gbps) / (up_ports * up_gbps)

def per_server_gbps(down_ports, down_gbps, up_ports, up_gbps):
    return min(down_gbps, up_ports * up_gbps / down_ports)
```
Oversubscription compares the total capacity facing the servers with the total facing the
network. When every server sends out of the rack, they share the uplink capacity equally, but no
server can exceed its own link, hence the `min`. A ratio below 1 (more capacity up than down)
happens at spine layers and gives no benefit to the servers in the rack.
:::
:::

:::exercise [medium] Hash polarisation
A two-layer network hashes flows at layer 1 and again at layer 2, each with $n$ choices. Write
`choose(five_tuple, n, salt)` returning `zlib.crc32((salt + repr(five_tuple)).encode()) % n`.
Then write `layer2_spread(flows, n, salt1, salt2)`: among the flows that chose uplink 0 at layer
1, return the number of *distinct* uplinks they choose at layer 2. Show that equal salts give
polarisation (only one uplink used) and different salts spread the flows.

```python starter
import zlib

def choose(five_tuple, n, salt):
    pass

def layer2_spread(flows, n, salt1, salt2):
    pass
```

```python tests
import random
rng = random.Random(5)
flows = [(f"10.0.{rng.randrange(256)}.{rng.randrange(256)}", "10.1.0.1", 6,
          rng.randrange(1024, 65536), 80) for _ in range(400)]
assert choose(flows[0], 4, "s") == zlib.crc32(("s" + repr(flows[0])).encode()) % 4
assert layer2_spread(flows, 4, "same", "same") == 1, "same hash at both layers: polarised"
assert layer2_spread(flows, 4, "edge7", "agg3") == 4, "independent salts use every uplink"
assert layer2_spread([], 4, "a", "b") == 0
```

:::hint
Filter the flows with `choose(f, n, salt1) == 0`, then put `choose(f, n, salt2)` for each of them
in a set.
:::

:::solution
```python
import zlib

def choose(five_tuple, n, salt):
    return zlib.crc32((salt + repr(five_tuple)).encode()) % n

def layer2_spread(flows, n, salt1, salt2):
    first = [f for f in flows if choose(f, n, salt1) == 0]
    return len({choose(f, n, salt2) for f in first})
```
With identical salts, layer 2 computes exactly the hash that layer 1 computed, so every flow that
went to uplink 0 at layer 1 also picks uplink 0 at layer 2, and the other three uplinks of that
layer-2 switch carry nothing from it. Switch chips avoid this with per-switch hash seeds or by
hashing different bit ranges at different layers. It is a real operational bug: it appears when
all switches ship with the same default seed.
:::
:::

:::exercise [medium] DCTCP's control law
Write `dctcp_round(alpha, cwnd, marked, sent, g=1/16)` for one round trip of a DCTCP sender:
update $\alpha \leftarrow (1-g)\alpha + gF$ with $F$ = `marked / sent`; then, if any packet was
marked, set the window to `cwnd * (1 - alpha / 2)` using the *new* $\alpha$, otherwise add one
packet. The window never goes below 1. Return `(alpha, cwnd)`. Then use it to find the steady
value of $\alpha$ when exactly a fraction 0.1 of packets is marked every round.

```python starter
def dctcp_round(alpha, cwnd, marked, sent, g=1/16):
    pass
```

```python tests
a, w = dctcp_round(0.0, 50, 0, 50)
assert a == 0.0 and w == 51
a, w = dctcp_round(0.0, 50, 50, 50)
assert abs(a - 1/16) < 1e-12 and abs(w - 50 * (1 - 1/32)) < 1e-12
a, w = dctcp_round(1.0, 50, 50, 50)
assert a == 1.0 and w == 25, "full marking halves like TCP"
a, w = dctcp_round(1.0, 1.5, 10, 10)
assert w == 1.0, "never below one packet"
alpha = 0.0
for _ in range(500):
    alpha, _ = dctcp_round(alpha, 100, 10, 100)
assert abs(alpha - 0.1) < 1e-6, alpha
```

:::hint
$\alpha$ is an exponentially weighted moving average of $F$; if $F$ is constant, what does it
converge to?
:::

:::solution
```python
def dctcp_round(alpha, cwnd, marked, sent, g=1/16):
    F = marked / sent if sent else 0.0
    alpha = (1 - g) * alpha + g * F
    if marked > 0:
        cwnd = cwnd * (1 - alpha / 2)
    else:
        cwnd = cwnd + 1
    return alpha, max(1.0, cwnd)
```
The update is an exponentially weighted moving average with weight $g$: with constant $F$ the
error $\alpha - F$ shrinks by a factor $(1-g)$ each round, so $\alpha \to F = 0.1$ (after 500
rounds the error is $0.1 \cdot (15/16)^{500} \approx 10^{-15}$). The cut $\alpha/2$ is therefore
proportional to the *extent* of congestion, which is the whole difference from TCP's fixed
halving. A small $g$ smooths out noise in $F$ but makes $\alpha$ slow to react to a sudden burst.
:::
:::

:::exercise [hard] Max-min fairness by water-filling
Write `waterfill(flows, cap)` from scratch: `flows` is a list of lists of link names, `cap` a dict
from link to capacity. Return a list of rates, one per flow, that is max-min fair. A flow whose
list is empty is unconstrained: give it rate `float("inf")`.

```python starter
def waterfill(flows, cap):
    pass
```

```python tests
r = waterfill([["L1", "L2"], ["L1"], ["L3"]], {"L1": 1.0, "L2": 1.0, "L3": 1.0})
assert r == [0.5, 0.5, 1.0], r
r = waterfill([["A"], ["A", "B"], ["B"], ["B"]], {"A": 10.0, "B": 3.0})
assert all(abs(x - y) < 1e-9 for x, y in zip(r, [9.0, 1.0, 1.0, 1.0])), r
r = waterfill([["A"], ["A"], ["A", "C"]], {"A": 9.0, "C": 1.0})
assert all(abs(x - y) < 1e-9 for x, y in zip(r, [4.0, 4.0, 1.0])), r
assert waterfill([[]], {}) == [float("inf")]
import random
rng = random.Random(2)
links = {f"l{i}": rng.uniform(1, 5) for i in range(8)}
fl = [rng.sample(sorted(links), rng.randint(1, 3)) for _ in range(12)]
r = waterfill(fl, links)
for l, c in links.items():
    assert sum(r[i] for i, f in enumerate(fl) if l in f) <= c + 1e-9, "capacity respected"
for i, f in enumerate(fl):   # each flow has a bottleneck: a full link where it is among the fastest
    assert any(abs(sum(r[j] for j, g in enumerate(fl) if l in g) - links[l]) < 1e-9 and
               r[i] >= max(r[j] for j, g in enumerate(fl) if l in g) - 1e-9 for l in f), i
```

:::hint
Keep the set of active (not yet frozen) flows and each link's remaining capacity. In each step,
the fair share of a link is its remaining capacity divided by its number of active flows; the
smallest share over all links is the next level. Freeze every active flow on a link whose share
equals that level, subtract the level from the remaining capacity of every link they use, and
repeat. The last test checks the textbook characterisation: a rate vector is max-min fair exactly
when every flow has a **bottleneck link** that is full and on which no flow is faster.
:::

:::solution
```python
def waterfill(flows, cap):
    rate = [None] * len(flows)
    remaining = dict(cap)
    active = set()
    for i, f in enumerate(flows):
        if f:
            active.add(i)
        else:
            rate[i] = float("inf")
    while active:
        share = {}
        for l in remaining:
            n = sum(1 for i in active if l in flows[i])
            if n:
                share[l] = remaining[l] / n
        level = min(share.values())
        frozen = {i for i in active
                  if any(abs(share.get(l, float("inf")) - level) < 1e-12 for l in flows[i])}
        for i in frozen:
            rate[i] = level
            for l in flows[i]:
                remaining[l] -= level
        active -= frozen
    return rate
```
Progressive filling raises all active rates together; the first link to fill is the one with the
smallest fair share, and its flows cannot grow any more without exceeding it, so they are frozen
at that level. The remaining flows keep growing, with the capacity those frozen flows used
subtracted. In the second test, link B (capacity 3, three flows) fills first at 1 each; the flow on
A alone then takes the remaining 9 of A's 10. Each round freezes at least one flow, so there are at
most as many rounds as flows. Max-min fairness is what the ECMP experiment used to turn link loads
into throughputs, and what B4-style traffic engineering allocates between applications.
:::
:::

:::exercise [hard] Hedera-style first fit
In a $k$-ary fat-tree, an inter-pod flow from host $(sp, se, i)$ to $(dp, de, j)$ is routed by
choosing an aggregation index $a$ and a core index $c$, which use four directed switch-to-switch
links: edge$(sp,se)\to$agg$(sp,a)$, agg$(sp,a)\to$core$(a,c)$, core$(a,c)\to$agg$(dp,a)$ and
agg$(dp,a)\to$edge$(dp,de)$. Write `first_fit(k, flows)`: process `flows` (a list of
`(src, dst)` pairs of host tuples in different pods) in order; give each the first $(a, c)$ in
lexicographic order whose four links are all unused; if none exists, the $(a, c)$ whose busiest
link is least loaded (first in order on ties). Return the list of $(a, c)$ choices and the maximum
number of flows on any link.

```python starter
def first_fit(k, flows):
    pass
```

```python tests
import random
k = 8
hosts = [(p, e, i) for p in range(k) for e in range(k // 2) for i in range(k // 2)]
N = len(hosts)
for stride in (16, 32, 64):
    flows = [(hosts[i], hosts[(i + stride) % N]) for i in range(N)]
    choice, worst = first_fit(k, flows)
    assert len(choice) == N and worst == 1, (stride, worst)
    assert all(0 <= a < k // 2 and 0 <= c < k // 2 for a, c in choice)
assert first_fit(4, [((0, 0, 0), (1, 0, 0))]) == ([(0, 0)], 1)
assert first_fit(4, [((0, 0, 0), (1, 0, 0)), ((0, 0, 1), (2, 1, 0))])[0] == [(0, 0), (1, 0)]
rng = random.Random(1)
dsts = hosts[:]; rng.shuffle(dsts)
flows = [(s, d) for s, d in zip(hosts, dsts) if s[0] != d[0]]
_, worst_ff = first_fit(k, flows)
load = {}
for s, d in flows:                                     # ECMP: random (a, c)
    a, c = rng.randrange(4), rng.randrange(4)
    for l in [(s[:2], a, "up"), (s[0], a, c, "up"), (d[0], a, c, "down"), (d[:2], a, "down")]:
        load[l] = load.get(l, 0) + 1
assert worst_ff < max(load.values()), (worst_ff, max(load.values()))
```

:::hint
Represent links as tuples such as `(("e", sp, se), ("a", sp, a))` in a `load` dict. Loop over
`a` and then `c`; stop at the first candidate whose four links all have load 0, and otherwise keep
the best by `max` load. Why does the second small test give `(1, 0)` for the second flow?
:::

:::solution
```python
def first_fit(k, flows):
    half = k // 2
    load = {}

    def links(s, d, a, c):
        (sp, se, _), (dp, de, _) = s, d
        return [(("e", sp, se), ("a", sp, a)), (("a", sp, a), ("c", a, c)),
                (("c", a, c), ("a", dp, a)), (("a", dp, a), ("e", dp, de))]

    choices = []
    for s, d in flows:
        best = None
        for a in range(half):
            for c in range(half):
                worst = max(load.get(l, 0) for l in links(s, d, a, c))
                if best is None or worst < best[0]:
                    best = (worst, a, c)
                if worst == 0:
                    break
            if best[0] == 0:
                break
        _, a, c = best
        for l in links(s, d, a, c):
            load[l] = load.get(l, 0) + 1
        choices.append((a, c))
    return choices, max(load.values()) if load else 0
```
In the second small test both flows leave edge switch (0, 0), so the second cannot use the link
up to aggregation switch 0 without sharing it; the first free choice is $a = 1$, $c = 0$. For the
stride patterns, first fit finds a collision-free placement for every flow, showing that the
fat-tree really can carry them at line rate; random ECMP on the same kind of traffic piles three
or more flows on some link. Hedera's contribution was making this practical: detecting elephants
from switch counters, and scheduling them centrally every few seconds while ECMP handles the
mice. Greedy first fit is not guaranteed to find a collision-free placement even when one exists,
which is why the paper also tried simulated annealing.
:::
:::

:::summary
- Datacenter traffic is mostly **east-west**; the key metrics are **bisection bandwidth**, **oversubscription**, failure tolerance and **tail latency**.
- **Clos** networks build huge non-blocking fabrics from small switches. A **$k$-ary fat-tree** has $k^3/4$ hosts, $5k^2/4$ switches and $(k/2)^2$ paths between pods, with full bisection bandwidth.
- **ECMP** hashes the five-tuple to keep flows on one path; it is simple and stateless but load-blind, so **elephant** flows collide. Under max-min fair sharing a random permutation on a fat-tree gets only about half the line rate.
- Fixes trade information for complexity: central scheduling (Hedera), weighted ECMP, congestion-aware **flowlets** (CONGA, LetFlow), packet spraying and multipath transport.
- Shallow buffers and synchronised replies cause **incast**. **DCTCP** marks packets above a small queue threshold $K$ and cuts the window by $\alpha/2$, keeping queues near $K$ at full throughput.
- Later datacenter transports schedule by flow size (pFabric, Homa), serve RDMA (DCQCN, HPCC) or use precise delay (Swift).
:::
