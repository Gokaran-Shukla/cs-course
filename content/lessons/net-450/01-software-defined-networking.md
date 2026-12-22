---
title: "Software-defined networking"
minutes: 110
objectives:
  - "Explain the split between control plane and data plane, and what software-defined networking changes about it"
  - "Model OpenFlow-style flow tables with priorities, wildcards, counters, timeouts and table-miss behaviour"
  - "Write controller applications that install forwarding rules reactively and proactively"
  - "Formulate centralised traffic engineering as a linear program and compare it with shortest-path routing"
  - "Explain why network updates must be consistent, and how ordered and two-phase updates achieve it"
---

A wide-area network that links a company's datacenters on several continents costs a fortune in
leased fibre. Classic networks run such links at 30 to 40 per cent average utilisation, because
each router picks paths on its own, with a distributed protocol that knows nothing about how much
traffic is coming, and the operator must keep headroom for the moment a link fails and everything
lands on the next-shortest path. In 2013 a team described a private WAN that drove many of its
links at close to 100 per cent utilisation while still protecting its high-priority traffic. They
did not buy smarter routers. They took the routing decisions *out* of the routers, gave them to a program that sees
the whole network and the whole demand, and turned the routers into simple, fast tables that the
program fills in. That idea is **software-defined networking**, and this lesson takes it apart:
what moves where, how the tables work, how a controller programs them, how it can route better
than any shortest-path protocol, and why changing a running network safely is harder than it looks.

## Control plane and data plane

Every router or switch does two jobs at very different speeds.

* The **data plane** (or **forwarding plane**) handles each packet: look at the headers, find a
  matching entry in a table, and send the packet out of a port, perhaps after rewriting a header.
  It must do this in nanoseconds, for billions of packets per second, so it lives in hardware.
* The **control plane** decides what goes in those tables. In a traditional router it is software
  on the router's own CPU, running distributed protocols such as OSPF and BGP (from net-250), which
  exchange messages with neighbours and compute routes. It works on the timescale of milliseconds
  to seconds.

A third, slower layer, the **management plane**, is how humans configure devices: command lines,
configuration files and the monitoring that watches them.

In a traditional network each box contains all three, and the network's behaviour *emerges* from
hundreds of independent control planes, each running vendor code, each configured by hand. That
has three costs. It is hard to reason about (the forwarding state is the fixed point of a
distributed computation, and you met in dist-301 how hard distributed computations are to get
right). It is hard to change (a new routing idea needs every vendor to implement it). And it is
hard to optimise globally (no single place sees all the demand).

**Software-defined networking (SDN)** separates the planes physically. The switches keep only the
data plane plus a small agent. The control plane becomes a **controller**: a program running on
ordinary servers, which learns the topology, computes the forwarding state for the whole network,
and writes it into the switches over a standard protocol. The interface between controller and
switches is the **southbound API**; the interface the controller offers to applications (routing,
access control, load balancing, traffic engineering) is the **northbound API**.

```text
        applications:  routing   firewall   traffic engineering
                  \        |         /
                   northbound API (function calls, intents)
                            |
                 +---------------------+
                 |  network OS /       |    replicated for fault tolerance
                 |  controller         |    (consensus, as in dist-301)
                 +---------------------+
                            |
                   southbound API (OpenFlow, P4Runtime, ...)
             /              |                \
     [switch: tables]  [switch: tables]  [switch: tables]   <- data plane only
```

The intellectual history is longer than the name. The "4D" project argued in 2005 for a
centralised decision plane ("A Clean Slate 4D Approach to Network Control and Management",
Greenberg et al., ACM SIGCOMM Computer Communication Review 2005). Ethane applied the idea to
enterprise access control ("Ethane: Taking Control of the Enterprise", Casado et al., SIGCOMM
2007), and OpenFlow turned it into a protocol that switch vendors could implement ("OpenFlow:
Enabling Innovation in Campus Networks", McKeown et al., ACM SIGCOMM Computer Communication Review
2008). For the whole story, read "The Road to SDN: An Intellectual History of Programmable
Networks" by Feamster, Rexford and Zegura (ACM Queue, 2013).

:::note Centralised does not mean a single machine
"Logically centralised" means applications see *one* consistent view of the network. Physically
the controller is a replicated service, using the replication and consensus techniques of
dist-301, so that one server failing does not take down the network's brain. Onix ("Onix: A
Distributed Control Platform for Large-scale Production Networks", Koponen et al., OSDI 2010) and
ONOS are examples.
:::

## Flow tables: the switch as a programmable lookup

An OpenFlow switch holds one or more **flow tables**. Each **flow entry** has:

| Part | Meaning |
|---|---|
| **match** | values for some header fields (in port, MAC addresses, VLAN, IP addresses, protocol, ports); a field left out is a **wildcard** that matches anything |
| **priority** | when several entries match, the highest priority wins |
| **actions** | what to do: output to a port, drop, rewrite a field, push a tag, send to the controller, go to another table |
| **counters** | packets and bytes that matched, which the controller can read |
| **timeouts** | an **idle timeout** removes the entry after a quiet period; a **hard timeout** removes it after a fixed time |

If no entry matches, a **table-miss** entry (priority 0, match everything) decides: usually it
sends the packet to the controller in a **packet-in** message. The controller answers with a
**flow-mod** (add, change or delete entries) and often a **packet-out** (send this particular
packet out of a port). Here is a flow table in a few lines of Python:

```python run
class FlowTable:
    def __init__(self):
        self.entries = []                      # each: dict(priority, match, actions, packets)

    def add(self, priority, match, actions):
        self.entries.append({"priority": priority, "match": match,
                             "actions": actions, "packets": 0})
        self.entries.sort(key=lambda e: -e["priority"])   # highest priority first

    def lookup(self, pkt):
        for e in self.entries:
            if all(pkt.get(f) == v for f, v in e["match"].items()):   # missing field = wildcard
                e["packets"] += 1
                return e["actions"]
        return ["controller"]                  # table miss

t = FlowTable()
t.add(10, {"ip_dst": "10.0.0.2"}, ["output:2"])
t.add(20, {"ip_dst": "10.0.0.2", "tcp_dst": 22}, ["drop"])      # block ssh to that host
t.add(1, {}, ["output:1"])                                      # default route

for pkt in [{"ip_dst": "10.0.0.2", "tcp_dst": 80},
            {"ip_dst": "10.0.0.2", "tcp_dst": 22},
            {"ip_dst": "10.9.9.9", "tcp_dst": 443}]:
    print(pkt, "->", t.lookup(pkt))
print("counters:", [(e["match"], e["packets"]) for e in t.entries])
```

Notice that the *combination* of priorities and wildcards expresses policy: the more specific
"drop ssh" rule overrides the general "forward to port 2" rule because its priority is higher, not
because it is more specific. Unlike IP's longest-prefix match, OpenFlow trusts priorities
completely, so a controller that installs overlapping rules with careless priorities gets exactly
what it asked for, which may not be what it meant.

Real switches implement wildcard matching in **TCAM** (ternary content-addressable memory), which
compares a key against every entry in parallel in one clock cycle. TCAM is fast but expensive and
power-hungry, so switches hold only thousands to tens of thousands of wildcard entries. Rule-table
space is one of the scarcest resources in SDN, and it shapes controller design.

## Controllers: reactive and proactive

A controller application can fill the tables in two styles.

* **Reactive**: install nothing in advance. The first packet of each new flow misses, goes to the
  controller, and the controller installs a rule for that flow. Rules are fine-grained and only
  exist for traffic that actually occurs, but every new flow pays a round trip to the controller
  (often milliseconds), and a burst of new flows can overload it.
* **Proactive**: compute all the rules from the topology and policy, and install them before any
  traffic arrives. No first-packet delay and no controller in the fast path, but rules must cover
  all traffic that *might* occur, which costs table space.

Most production deployments are proactive, with coarse rules (per destination prefix rather than
per flow). The classic reactive application is the **learning switch**, which you will write in an
exercise. Here is a proactive shortest-path controller. It learns the topology (in a real network
by sending discovery packets out of every port, the **LLDP** trick), computes shortest paths, and
installs one rule per (switch, destination host).

```python run
import networkx as nx

# Switch topology: edges carry the output port numbers on each side.
G = nx.Graph()
for u, v, pu, pv in [("s1", "s2", 1, 1), ("s2", "s3", 2, 1), ("s1", "s4", 2, 1),
                     ("s4", "s3", 2, 2), ("s2", "s4", 3, 3)]:
    G.add_edge(u, v, port={u: pu, v: pv})
hosts = {"h1": ("s1", 9), "h2": ("s3", 9), "h3": ("s4", 9)}   # host -> (switch, port)

def proactive_rules(G, hosts):
    rules = {s: {} for s in G}                       # switch -> {dst host: out port}
    for h, (attach, hport) in hosts.items():
        # shortest-path tree towards the switch the host hangs off
        paths = nx.shortest_path(G, target=attach)
        for s, path in paths.items():
            if s == attach:
                rules[s][h] = hport
            else:
                nxt = path[1]
                rules[s][h] = G.edges[s, nxt]["port"][s]
    return rules

rules = proactive_rules(G, hosts)
for s in sorted(rules):
    print(s, rules[s])
print("total rules:", sum(len(r) for r in rules.values()))
```

Every switch gets one entry per host: $|S| \times |H|$ rules in all. With 1,000 switches and 100,000
hosts that is far too many, which is why real designs route on *prefixes* (one rule per rack or
subnet) and why datacenter addressing is hierarchical, a point you will meet again in lesson 3.

:::example Packet-ins under a reactive controller
**Problem.** A reactive controller installs an exact-match rule (idle timeout 10 s) for each new
flow, on every switch along its path. A network has 20 switches; on average a flow crosses 4 of
them. The network sees 50,000 new flows per second, each lasting 2 s. How many packet-ins does the
controller handle per second, and how many rules sit in the tables on average?

**Plan.** Count misses at the first switch only (the controller installs the whole path at once),
then use Little's law, $L = \lambda W$ (number in system = arrival rate × time in system), for the
rules.

**Solution.**

1. Each new flow misses once, at its ingress switch, so the controller sees **50,000 packet-ins
   per second**. (A naive controller that installs one switch at a time sees 4 per flow: 200,000.)
2. Each flow installs 4 rules. A rule lives for the flow's 2 s plus the 10 s idle timeout: 12 s.
3. Little's law: rules present $= 50{,}000 \times 4 \times 12 = 2{,}400{,}000$ in total, or
   120,000 per switch on average.

**Check.** 120,000 exact-match entries per switch is well above typical TCAM sizes (a few thousand
to tens of thousands of entries), though exact-match tables in SRAM can be larger. The numbers
explain why per-flow reactive control did not survive in large networks, and why the timeout
matters: with a 1 s idle timeout the table holds a quarter as many rules.
:::

## Traffic engineering: what a global view buys

Shortest-path routing ignores load. Every packet from A to C takes the same path even if it is
congested while a slightly longer path sits idle. **Traffic engineering (TE)** chooses paths
(and how to split traffic over them) to meet demand without overloading links. With a global view
of topology and demand, the controller can pose TE as an optimisation. The standard
**path-based** formulation is:

* For each demand $k$ (a source, a destination and a rate $d_k$) choose a set of candidate paths
  $P_k$, and a variable $x_{k,p} \ge 0$ for the rate sent on path $p \in P_k$.
* Every demand is met: $\sum_{p \in P_k} x_{k,p} = d_k$.
* The load on link $e$ is $\sum_{k} \sum_{p \ni e} x_{k,p}$, and we require it to be at most
  $U \cdot c_e$, where $c_e$ is the capacity.
* Minimise $U$, the **maximum link utilisation**.

Every constraint is linear, so this is a **linear program**, which scipy solves exactly. If the
optimum $U$ is below 1, all demand fits; the gap to 1 is headroom.

```python run
import networkx as nx
import numpy as np
from scipy.optimize import linprog

G = nx.Graph()
for u, v in [("A", "B"), ("B", "C"), ("A", "D"), ("D", "E"),
             ("E", "C"), ("B", "E"), ("D", "F"), ("F", "C")]:
    G.add_edge(u, v, cap=10.0)                         # Gb/s
demands = {("A", "C"): 12.0, ("B", "C"): 6.0, ("D", "C"): 6.0}

def edges_of(path):
    return [frozenset(e) for e in zip(path, path[1:])]

# 1. Shortest-path routing: each demand on one hop-count shortest path
load = {frozenset(e): 0.0 for e in G.edges}
for (s, t), d in demands.items():
    for e in edges_of(nx.shortest_path(G, s, t)):
        load[e] += d
worst = max(load, key=load.get)
print(f"shortest paths: max utilisation {load[worst]/10:.2f} on link {'-'.join(sorted(worst))}")

# 2. Path-based TE linear program
cands = {k: list(nx.all_simple_paths(G, *k, cutoff=4)) for k in demands}
var = [(k, p) for k in demands for p in cands[k]]
n = len(var) + 1                                     # last variable is U
c = np.zeros(n); c[-1] = 1.0                          # minimise U
A_eq = [[1.0 if vk == k else 0.0 for vk, _ in var] + [0.0] for k in demands]
b_eq = list(demands.values())
A_ub, b_ub = [], []
for e in G.edges:
    fe = frozenset(e)
    A_ub.append([1.0 if fe in edges_of(p) else 0.0 for _, p in var] + [-G.edges[e]["cap"]])
    b_ub.append(0.0)
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=[(0, None)] * n)
print(f"TE optimum:     max utilisation {res.x[-1]:.2f}")
for (k, p), x in zip(var, res.x):
    if x > 1e-6:
        print(f"  {k[0]}->{k[1]} via {'-'.join(p)}: {x:.1f} Gb/s")
```

Shortest paths pile 18 Gb/s onto the 10 Gb/s link B-C (utilisation 1.8: nearly half of that
traffic is dropped), while the LP spreads demand so that no link exceeds 80 per cent. The 0.8 is optimal
for a simple reason you can check by hand: all 24 Gb/s must enter C over three 10 Gb/s links, so
some link carries at least $24/30 = 0.8$ of its capacity. This is the heart of the WAN in the hook
("B4: Experience with a Globally-Deployed Software Defined WAN", Jain et al., SIGCOMM 2013), which
adds priorities between traffic classes, max-min fairness between competing applications, and
splitting of traffic over tunnels in hardware. A sister system for another large WAN is described
in "Achieving High Utilization with Software-Driven WAN" (SWAN, Hong et al., SIGCOMM 2013).

:::example Reading the LP's answer
**Problem.** Interpret the TE solution above. Which demands were split, and why is splitting
necessary to reach 0.8?

**Plan.** Look at each demand's path rates and at which links are saturated at the optimum.

**Solution.**

1. A→C (12 Gb/s) is split over two paths (in our run, A-B-C and A-D-F-C). It must be: a single
   path would put 12 Gb/s on one of C's 10 Gb/s links, utilisation 1.2. B→C and D→C are split too.
2. The three links into C (B-C, E-C, F-C) each carry exactly 8 Gb/s at the optimum: the bound
   $24/30$ is tight, so every one of them is equally full.
3. Several equally good solutions exist (an LP often has many optima); the solver returned one
   vertex of the feasible region. A real TE system adds a second objective, such as preferring
   short paths, to choose among them.

**Check.** Add up the rates the program printed: A→C's paths sum to 12, B→C's to 6, D→C's to 6.
The link loads it implies never exceed $0.8 \times 10 = 8$ Gb/s.
:::

Switches cannot split a flow by arbitrary real numbers, of course. They split traffic by hashing
flows onto paths with weights (**weighted ECMP**, lesson 3), which approximates the fractional
solution when there are many flows. And demand changes, so TE runs periodically (every few minutes)
on measured demand, keeping headroom for the next interval and for failures.

## Changing the network safely: consistent updates

Computing a new configuration is half the job; installing it is the other half, and it happens
while packets are in flight. Switches apply flow-mods asynchronously, in some order, at some speed.
In between, the network runs a *mixture* of old and new rules that nobody designed.

Consider traffic to destination D, currently routed along a chain, and a new configuration that
reverses the middle of it:

```text
old:  A -> B -> C -> D            new:  A -> C -> B -> D
```

If the controller updates C before B, then for a moment C forwards to B (new rule) while B still
forwards to C (old rule): packets bounce between them until their TTL expires. That is a
**transient loop**. Updating in the wrong order can also create a **blackhole** (a switch whose
rule was deleted before its replacement arrived) or a policy violation (a packet that skips the
firewall because it saw half of each configuration).

```python run
def trace(nexthop, src, dst, limit=10):
    path, node = [src], src
    while node != dst and len(path) <= limit:
        node = nexthop.get(node)
        if node is None:
            return path + ["BLACKHOLE"]
        path.append(node)
    return path if node == dst else path + ["...LOOP"]

old = {"A": "B", "B": "C", "C": "D"}
new = {"A": "C", "C": "B", "B": "D"}

for order in (["C", "B", "A"], ["B", "C", "A"], ["B", "A", "C"]):
    state = dict(old)
    print("update order", order)
    for sw in order:
        state[sw] = new[sw]
        print(f"  after {sw}: A's packets go {' -> '.join(trace(state, 'A', 'D'))}")
```

Updating B first is safe: B's new next hop (D) is the destination, so anything reaching B is
delivered, and the other switches can then move one by one. The general rule for a single
destination is to update in an order where each switch's *new* next hop has already been updated
(start next to the destination and work backwards along the new tree). You will prove and code
that in an exercise.

Ordering cannot fix every update. Swapping two flows through a firewall, or changing many
destinations at once, can have no safe order at all. The general answer is the **two-phase
update** with version tags ("Abstractions for Network Update", Reitblatt, Foster, Rexford,
Schlesinger and Walker, SIGCOMM 2012):

1. Install the new rules everywhere, but make them match only packets carrying version tag 2 (in
   a VLAN field, say). Old rules match tag 1. Nothing changes yet, because no packet carries tag 2.
2. Wait for every switch to confirm. Then flip the **ingress** switches to stamp new packets with
   tag 2.
3. Wait until packets stamped 1 have drained (a few maximum path delays), then delete the old rules.

Every packet is stamped exactly once, at ingress, and is then forwarded entirely by one
configuration. The paper calls this **per-packet consistency**: each packet sees the old
configuration or the new one, never a mixture, so any property that holds of both (loop freedom,
waypointing through the firewall) holds during the update. The price is table space: for a while
each switch holds both rule sets.

:::aside Consistency in the control plane too
The controller itself is a distributed system. If two controller replicas disagree about the
topology, they compute different rules and the switches receive a blend. Production controllers
keep the network state in a replicated, strongly consistent store (Raft-based in several open
systems) and treat the switches as caches of that state, reconciling them after failures. Read
the update problem as an instance of dist-301's consistency models: the switches are replicas of
a configuration, and per-packet consistency is a strong consistency guarantee about which
"version" each packet reads.
:::

## What SDN changed, and what it did not

SDN's lasting impact is less about OpenFlow the protocol (whose fixed set of match fields proved
too rigid, which is the subject of the next lesson) than about three ideas:

* **Central computation of distributed state.** Datacenter fabrics, WANs and cloud virtual networks
  are now routinely configured by controllers that compute the forwarding state from a model of
  intent.
* **Network virtualisation.** In a cloud, each customer's virtual network (its own addresses,
  firewall rules and routes) is implemented by software switches in each server's hypervisor,
  programmed by a controller. "Network Virtualization in Multi-tenant Datacenters" (Koponen et al.,
  NSDI 2014) describes one such system.
* **Networks as programs.** Once forwarding state is computed by software, it can be tested,
  verified and written in high-level languages (NetKAT and Frenetic; lesson 6).

And some old problems remain. The controller must scale and survive failures; the switch tables
are small; the control channel can be partitioned from the switches it controls, so switches
need sensible fallback behaviour; and much of the internet between organisations still runs BGP,
because no single controller can own it.

:::warning Common mistakes
1. **Assuming the most specific rule wins.** In OpenFlow the *highest priority* wins. Two
   overlapping rules with equal priority give undefined behaviour. Give specific rules higher
   priorities on purpose.
2. **Putting the controller in the fast path.** A reactive design that sends every new flow to the
   controller will fall over at scale. Install coarse rules proactively and use packet-ins for
   exceptions.
3. **Forgetting the table-miss entry.** Without one, a switch drops unmatched packets silently in
   newer OpenFlow versions. Decide explicitly what a miss means.
4. **Assuming updates are atomic.** Flow-mods to different switches take effect at different times.
   Check every intermediate state, or use a two-phase update.
5. **Treating the LP optimum as deployable as is.** Fractional splits must be approximated by
   hashing; demand estimates are noisy; and a configuration with no headroom fails badly when a
   link goes down. Optimise for the failure cases too.
6. **Calling a single controller process "centralised" and stopping there.** The controller is a
   replicated service with its own consistency and availability trade-offs.
:::

:::quiz Quick check
- q: "A flow table holds `priority 5: ip_dst=10.0.0.0/8 -> output:1` and `priority 3: ip_dst=10.1.2.3 -> output:2`. Where does a packet to 10.1.2.3 go?"
  options: ["Port 2, because its rule is more specific", "Port 1, because its rule has the higher priority", "To the controller, because two rules match", "It is dropped"]
  answer: B
  solution: |
    1. Both rules match 10.1.2.3: the /8 covers it, and the exact rule matches it.
    2. OpenFlow picks the matching entry with the **highest priority**, which is 5, so the packet goes out of port 1.
    3. A describes longest-prefix match, which OpenFlow does not apply between entries. C is wrong: overlapping matches are normal; only a *miss* goes to the controller. D has no basis.
- q: "Which statements about reactive and proactive rule installation are true? Select all that apply."
  type: multi
  options: ["Reactive installation adds controller round-trip delay to the first packet of each new flow", "Proactive installation needs rules for traffic that may never arrive", "Reactive installation always uses less TCAM than proactive", "Proactive installation keeps the controller out of the per-flow fast path"]
  answer: [A, B, D]
  solution: |
    1. A: the first packet misses, waits for the packet-in and the flow-mod. True.
    2. B: proactive rules are computed in advance from topology and policy, so they cover possible traffic. True.
    3. C is false: per-flow reactive rules can need *far* more entries than a few proactive per-prefix rules (the worked example needed 120,000 per switch).
    4. D: with proactive rules no new flow needs the controller. True.
- q: "Three demands of 10 Gb/s each must all reach node T, which has four links of 10 Gb/s. What is the lowest possible maximum link utilisation?"
  options: ["0.25", "0.75", "1.0", "3.0"]
  answer: B
  solution: |
    1. All 30 Gb/s must cross the four links into T, whose total capacity is 40 Gb/s.
    2. So at least one link carries at least $30/40$ of its capacity: utilisation 0.75. Splitting traffic evenly over all four reaches that bound if the rest of the network allows.
    3. A divides one demand by four links but forgets the other two; C would be one demand per link with one link unused; D puts everything on one link.
- q: "Why does a two-phase update with version tags guarantee per-packet consistency?"
  options: ["Because switches apply flow-mods atomically", "Because each packet is stamped once at ingress and every switch matches on that stamp", "Because the controller pauses all traffic during the update", "Because new rules have higher priority than old ones"]
  answer: B
  solution: |
    1. New rules match only tag 2 and old rules only tag 1, and both sets are installed before any packet carries tag 2.
    2. A packet's tag is set once, at the ingress switch, and not changed in the network, so every switch it visits forwards it by the same configuration.
    3. A is false (updates to different switches are not atomic, which is the whole problem); C does not happen; D alone would give the mixture the scheme avoids.
:::

## Exercises

:::exercise [easy] Priority lookup
Write `lookup(table, pkt)`. `table` is a list of rules, each a dict with keys `priority` (an int,
all different), `match` (a dict of field to value; a field not mentioned is a wildcard) and
`actions` (a list). `pkt` is a dict of header fields. Return the `actions` of the matching rule
with the highest priority, or `["controller"]` if none matches. A rule that mentions a field the
packet does not have does not match.

```python starter
def lookup(table, pkt):
    pass
```

```python tests
table = [
    {"priority": 10, "match": {"ip_dst": "10.0.0.2"}, "actions": ["output:2"]},
    {"priority": 20, "match": {"ip_dst": "10.0.0.2", "tcp_dst": 22}, "actions": ["drop"]},
    {"priority": 1, "match": {}, "actions": ["output:1"]},
]
assert lookup(table, {"ip_dst": "10.0.0.2", "tcp_dst": 80}) == ["output:2"]
assert lookup(table, {"ip_dst": "10.0.0.2", "tcp_dst": 22}) == ["drop"]
assert lookup(table, {"ip_dst": "1.2.3.4"}) == ["output:1"]
assert lookup(table[:2], {"ip_dst": "1.2.3.4"}) == ["controller"], "no match means table miss"
assert lookup(table[:2], {"tcp_dst": 22}) == ["controller"], "a missing packet field does not match"
assert lookup(list(reversed(table)), {"ip_dst": "10.0.0.2", "tcp_dst": 22}) == ["drop"], "order in the list must not matter"
```

:::solution
```python
def lookup(table, pkt):
    best = None
    for rule in table:
        if all(f in pkt and pkt[f] == v for f, v in rule["match"].items()):
            if best is None or rule["priority"] > best["priority"]:
                best = rule
    return best["actions"] if best else ["controller"]
```
A rule matches when every field it names is present in the packet with the same value; fields it
does not name are wildcards, which is why the empty match `{}` matches everything (`all` of an
empty sequence is `True`). We keep the highest-priority match rather than the first, so the order
of the list does not matter, exactly as in a switch, where priority and not position decides.
:::
:::

:::exercise [easy] Counting rules: per pair or per destination
Given routes as a dict `paths[(src, dst)] = [switch1, switch2, ...]`, write
`rules_per_pair(paths)`, the number of rules if each switch on a path holds one rule per
(source, destination) pair, and `rules_per_destination(paths)`, the number if each switch holds
one rule per destination (shared by all sources). Assume the paths to each destination are
consistent: two paths through the same switch to the same destination continue the same way.

```python starter
def rules_per_pair(paths):
    pass

def rules_per_destination(paths):
    pass
```

```python tests
paths = {
    ("h1", "h4"): ["s1", "s2", "s3"],
    ("h2", "h4"): ["s4", "s2", "s3"],
    ("h3", "h4"): ["s5", "s2", "s3"],
    ("h1", "h2"): ["s1", "s2", "s4"],
}
assert rules_per_pair(paths) == 12
assert rules_per_destination(paths) == 8, "s2 and s3 share the rule for h4"
assert rules_per_pair({}) == 0 and rules_per_destination({}) == 0
```

:::solution
```python
def rules_per_pair(paths):
    return sum(len(p) for p in paths.values())

def rules_per_destination(paths):
    return len({(sw, dst) for (src, dst), p in paths.items() for sw in p})
```
Per-pair rules cost one entry per switch per path: 3 + 3 + 3 + 3 = 12. Per-destination rules
count distinct (switch, destination) pairs: for h4 the switches s1, s4, s5, s2, s3 (5 rules,
because the three paths merge at s2), and for h2 the switches s1, s2, s4 (3 rules), 8 in all. The
saving grows with the number of sources, which is why destination-based (and better still,
prefix-based) forwarding is the norm, and why per-pair state is reserved for the few flows that
need special treatment.
:::
:::

:::exercise [medium] A learning-switch controller
Write a class `LearningController` that controls one switch reactively. Its method
`packet_in(in_port, src, dst)` is called for each packet that misses the table. It must:

* learn that `src` is reachable through `in_port`;
* if it already knows `dst`'s port, install a rule `dst -> port` (store it in `self.rules`, a dict
  from MAC to port) and return `("output", port)`;
* otherwise return `("flood", in_port)`, meaning send out of every port except `in_port`.

A packet whose destination is known to be on its *own* in-port should be dropped: return
`("drop", None)`. Also write `switch_receive(ctrl, in_port, src, dst)`, which models the switch:
if `dst` is in `ctrl.rules` it forwards by the rule *without* calling the controller (return
`("output", port)`); otherwise it calls `packet_in`. Count packet-ins in `ctrl.packet_ins`.

```python starter
class LearningController:
    def __init__(self):
        self.mac_to_port = {}
        self.rules = {}
        self.packet_ins = 0

    def packet_in(self, in_port, src, dst):
        pass

def switch_receive(ctrl, in_port, src, dst):
    pass
```

```python tests
c = LearningController()
assert switch_receive(c, 1, "A", "B") == ("flood", 1)       # B unknown
assert switch_receive(c, 2, "B", "A") == ("output", 1)      # A learnt on port 1
assert c.rules == {"A": 1}
assert switch_receive(c, 1, "A", "B") == ("output", 2)      # B learnt on port 2: still a miss, rule installed now
assert c.rules == {"A": 1, "B": 2}
before = c.packet_ins
assert switch_receive(c, 3, "C", "A") == ("output", 1)       # rule hit: no packet-in
assert c.packet_ins == before, "a rule hit must not reach the controller"
assert "C" not in c.mac_to_port, "the switch learnt nothing because the controller never saw C"
assert switch_receive(c, 4, "E", "F") == ("flood", 4)       # F unknown; E learnt on port 4
assert switch_receive(c, 4, "G", "E") == ("drop", None)      # E sits on the in-port itself
assert c.packet_ins == before + 2
```

:::hint
Learn first (`self.mac_to_port[src] = in_port`), then decide. The test with host C shows a real
weakness of this design: once a rule for `A` exists, packets *from* new hosts towards A never reach
the controller, so the controller cannot learn them. Real learning-switch apps install rules that
match on both source and destination, or rely on the flood of the reply to learn.
:::

:::solution
```python
class LearningController:
    def __init__(self):
        self.mac_to_port = {}
        self.rules = {}
        self.packet_ins = 0

    def packet_in(self, in_port, src, dst):
        self.packet_ins += 1
        self.mac_to_port[src] = in_port
        if dst in self.mac_to_port:
            port = self.mac_to_port[dst]
            if port == in_port:
                return ("drop", None)
            self.rules[dst] = port
            return ("output", port)
        return ("flood", in_port)

def switch_receive(ctrl, in_port, src, dst):
    if dst in ctrl.rules:
        return ("output", ctrl.rules[dst])
    return ctrl.packet_in(in_port, src, dst)
```
The controller learns from every packet-in and installs a rule as soon as it knows where a
destination lives, after which the switch forwards that destination by itself. Dropping a packet
whose destination sits on its in-port mirrors what a hardware learning switch does: sending it back
where it came from would duplicate it. The exercise also shows the classic trap noted in the hint:
destination-only rules hide new sources from the controller.
:::
:::

:::exercise [medium] Loops and blackholes
For one destination `dst`, the forwarding state is a dict `nexthop[switch] = next switch`
(a switch absent from the dict has no rule). Write `classify(nexthop, dst)` that returns a dict
mapping every switch that appears anywhere in `nexthop` (as a key or a value), except `dst`, to
`"delivered"`, `"loop"` or `"blackhole"`, according to what happens to a packet that starts there.

```python starter
def classify(nexthop, dst):
    pass
```

```python tests
state = {"A": "B", "B": "C", "C": "B", "E": "F", "G": "D"}
r = classify(state, "D")
assert r == {"A": "loop", "B": "loop", "C": "loop", "E": "blackhole",
             "F": "blackhole", "G": "delivered"}, r
assert classify({"A": "B", "B": "D"}, "D") == {"A": "delivered", "B": "delivered"}
assert classify({}, "D") == {}
```

:::hint
Walk from each switch, remembering the switches you have visited on *this* walk. Stop when you
reach `dst` (delivered), a switch with no rule (blackhole), or a switch already on this walk (loop).
For a large network, memoise results so each switch is walked once.
:::

:::solution
```python
def classify(nexthop, dst):
    nodes = (set(nexthop) | set(nexthop.values())) - {dst}
    result = {}
    for start in nodes:
        seen, node = set(), start
        while True:
            if node == dst:
                verdict = "delivered"; break
            if node in result:
                verdict = result[node]; break
            if node in seen:
                verdict = "loop"; break
            if node not in nexthop:
                verdict = "blackhole"; break
            seen.add(node)
            node = nexthop[node]
        for n in seen:
            result.setdefault(n, verdict)
        result.setdefault(start, verdict)
    return result
```
Each walk ends in one of four ways: at the destination, at a switch without a rule, back at a
switch it already visited (a cycle), or at a switch already classified, whose verdict it inherits.
Every switch on the walk gets the same verdict, because they all lead to the same end. F appears
only as a value, so it has no rule: a blackhole, and E, which leads to it, is too. This is the
core of the data-plane checkers of lesson 6, run there over every class of destination address.
:::
:::

:::exercise [hard] A safe update order
`old` and `new` are loop-free forwarding trees towards destination `dst`: dicts
`switch -> next switch` in which every switch reaches `dst`. Both have the same set of switches.
Write `safe_order(old, new, dst)` that returns a list of the switches whose next hop changes, in an
order such that applying the new rules one at a time in that order never creates a loop or a
blackhole for any switch at any step.

```python starter
def safe_order(old, new, dst):
    pass
```

```python tests
def all_delivered(state, dst):
    for s in state:
        node, seen = s, set()
        while node != dst:
            if node in seen or node not in state:
                return False
            seen.add(node)
            node = state[node]
    return True

def check(old, new, dst):
    order = safe_order(old, new, dst)
    changed = {s for s in new if new[s] != old[s]}
    assert sorted(order) == sorted(changed), "update exactly the switches that change"
    state = dict(old)
    for s in order:
        state[s] = new[s]
        assert all_delivered(state, dst), f"unsafe state after updating {s}: {state}"
    assert state == new

check({"A": "B", "B": "C", "C": "D"}, {"A": "C", "C": "B", "B": "D"}, "D")
old = {"a": "b", "b": "c", "c": "d", "d": "e", "e": "T", "f": "a"}
new = {"a": "T", "b": "a", "c": "b", "d": "c", "e": "d", "f": "e"}
check(old, new, "T")
import random
rng = random.Random(1)
for trial in range(200):
    nodes = [f"n{i}" for i in range(8)]
    def random_tree():
        order = nodes[:]; rng.shuffle(order)
        tree = {}
        for i, n in enumerate(order):
            tree[n] = "T" if i == 0 else rng.choice(order[:i] + ["T"])
        return tree
    check(random_tree(), random_tree(), "T")
```

:::hint
Look at the new tree from the destination's side. If a switch's new next hop has already been
updated (or is the destination), then once the switch is updated every packet reaching it follows
new rules all the way to `dst`. A breadth-first search over the *reversed* new tree, starting at
`dst`, visits switches in exactly such an order. Then argue that switches not yet updated cannot
form a loop either: what would their old pointers have to do?
:::

:::solution
```python
from collections import deque

def safe_order(old, new, dst):
    children = {}
    for s, nh in new.items():
        children.setdefault(nh, []).append(s)
    order, queue = [], deque([dst])
    while queue:
        node = queue.popleft()
        for child in children.get(node, []):
            if new[child] != old[child]:
                order.append(child)
            queue.append(child)
    return order
```
**Why it is safe.** Number every switch by its position in the BFS, which visits a switch only
after its new next hop. Suppose the update has reached the switch at position $i$. Every switch
at position $\le i$ now uses its new rule (the changed ones have been updated, and the unchanged
ones never differed), and following new pointers from such a switch always moves to an earlier
position, so it ends at `dst`. Every switch at a later position uses a rule equal to its *old*
rule (the changed ones are not updated yet; the unchanged ones are the same either way). A packet
starting there follows the old tree, which is loop-free, until it reaches `dst` or a switch in the
early set, and is then delivered along the new tree. No intermediate state has a loop or a
blackhole. The cost is one BFS: $O(n)$. With several destinations at once, or with policies such as waypoints, a safe order may
not exist, which is when the two-phase update earns its extra table space.
:::
:::

:::exercise [hard] Greedy traffic engineering
LP solvers are not always available inside a controller's time budget, so many systems use
heuristics. Write `greedy_te(G, demands, chunks, cutoff)`. `G` is a networkx graph whose edges
have a `cap` attribute; `demands` maps `(src, dst)` to a rate. Process demands from the largest to
the smallest. Split each into `chunks` equal pieces and place each piece on the candidate path
(any simple path with at most `cutoff` edges) that gives the smallest maximum utilisation *over
that path's links after adding the piece*; break ties by preferring fewer hops. Return the maximum
link utilisation over the whole network at the end, and a dict from each link (as a `frozenset` of
its two ends) to its load.

```python starter
import networkx as nx

def greedy_te(G, demands, chunks=4, cutoff=4):
    pass
```

```python tests
import networkx as nx
G = nx.Graph()
for u, v in [("A", "B"), ("B", "C"), ("A", "D"), ("D", "E"),
             ("E", "C"), ("B", "E"), ("D", "F"), ("F", "C")]:
    G.add_edge(u, v, cap=10.0)
demands = {("A", "C"): 12.0, ("B", "C"): 6.0, ("D", "C"): 6.0}
u1, load1 = greedy_te(G, demands, chunks=1)
u4, load4 = greedy_te(G, demands, chunks=4)
u8, _ = greedy_te(G, demands, chunks=8)
assert abs(u1 - 1.2) < 1e-9, u1        # unsplittable 12 Gb/s demand must overload some link
assert abs(u4 - 0.9) < 1e-9, u4
assert abs(u8 - 0.825) < 1e-9, u8
assert u8 >= 0.8 - 1e-9, "can never beat the LP optimum"
into_c = sum(l for e, l in load4.items() if "C" in e)
assert abs(into_c - 24.0) < 1e-9, "all demand must arrive at C"
```

:::hint
Keep `load = {frozenset(e): 0.0 for e in G.edges}`. For each piece, compute for every candidate
path the value `max((load[e] + piece) / cap(e) for e in path_edges)` and choose the path with the
smallest `(value, number of hops)`. `G.edges[u, v]["cap"]` gives a capacity; with a frozenset
`e`, use `G.edges[tuple(e)]`.
:::

:::solution
```python
import networkx as nx

def greedy_te(G, demands, chunks=4, cutoff=4):
    load = {frozenset(e): 0.0 for e in G.edges}
    cap = lambda e: G.edges[tuple(e)]["cap"]
    for (s, t), d in sorted(demands.items(), key=lambda kv: -kv[1]):
        paths = list(nx.all_simple_paths(G, s, t, cutoff=cutoff))
        piece = d / chunks
        for _ in range(chunks):
            best = None
            for p in paths:
                es = [frozenset(x) for x in zip(p, p[1:])]
                worst = max((load[e] + piece) / cap(e) for e in es)
                key = (worst, len(p))
                if best is None or key < best[0]:
                    best = (key, es)
            for e in best[1]:
                load[e] += piece
    return max(load[e] / cap(e) for e in load), load
```
With one chunk the 12 Gb/s demand cannot be split, so some 10 Gb/s link must reach 1.2. Finer
chunks let the heuristic approach the LP's 0.8 (0.9 with 4 chunks, 0.825 with 8) but greedy
placement is myopic: early pieces take the best paths without knowing what later demands need.
Placing large demands first limits the damage, the same intuition as first-fit-decreasing bin
packing. Production systems use such heuristics, or solve the LP with a time limit, and fall back
to precomputed backup routes when a link fails between runs.
:::
:::

:::summary
- The **data plane** forwards packets at line rate; the **control plane** computes forwarding state. **SDN** moves the control plane into a logically centralised, physically replicated **controller** that programs switches over a **southbound API**.
- OpenFlow switches hold **flow tables**: entries with a **match** (wildcards allowed), **priority**, **actions**, **counters** and **timeouts**; misses go to the controller as **packet-ins**. The highest priority wins, not the most specific match.
- Controllers install rules **reactively** (per new flow, with first-packet delay and controller load) or **proactively** (in advance, using table space); large networks are proactive and coarse.
- A global view enables **traffic engineering**: the path-based LP minimising maximum link utilisation can beat shortest-path routing dramatically, as SDN WANs showed.
- Updates are not atomic. Order single-destination updates along the new tree from the destination outwards, or use **two-phase updates** with version tags for **per-packet consistency**.
- The controller is itself a distributed system whose consistency and availability matter as much as the algorithms it runs.
:::
