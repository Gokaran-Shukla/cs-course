---
title: "Network verification"
minutes: 120
objectives:
  - "State the properties operators verify (reachability, isolation, loop and blackhole freedom, waypointing) and distinguish data-plane from control-plane verification"
  - "Verify forwarding state over all packets at once using equivalence classes of headers, and find loops and blackholes with example packets"
  - "Represent sets of headers as ternary cubes and use them to analyse access-control lists"
  - "Implement the BGP decision process and Gao-Rexford routing policies, and explain configuration verification with simulation and SMT"
  - "Explain why BGP can oscillate, using the stable paths problem, and what guarantees convergence"
---

In October 2021 one of the world's largest social networks vanished from the internet for about
six hours. A command issued during routine maintenance, meant to assess the capacity of the
company's backbone, instead took the backbone down; an audit tool that should have stopped the
command had a bug. With the backbone gone, the company's DNS servers withdrew their BGP
announcements, so the rest of the internet could no longer even find its domain names, and the
engineers' own remote tools stopped working too. Most large outages look like this: not hardware
failures, but a correct-looking change to configuration whose consequences nobody computed. Testing
a network by sending some packets cannot rule such problems out, because there are $2^{32}$
destination addresses, thousands of devices and countless failure combinations. **Network
verification** checks a property for *every* packet, and in control-plane verification for every
combination of failures and external routes, by treating the network as the program it has become.
This lesson builds verifiers for forwarding tables and for BGP, and shows why BGP itself can fail to
converge.

## What to verify, and where

The properties operators care about are mostly about *where packets can go*:

| Property | Meaning |
|---|---|
| **Reachability** | packets from A with header set $H$ reach B |
| **Isolation** | packets from tenant X can never reach tenant Y |
| **Loop freedom** | no packet cycles forever (until its TTL expires) |
| **Blackhole freedom** | no packet is dropped for lack of a route, except where intended |
| **Waypointing** | all traffic from the internet to the database passes the firewall |
| **Bounded path length** | traffic stays on paths of at most $k$ hops, or avoids a region |
| **Fault tolerance** | the above still hold after any $k$ link failures |

They can be checked at two levels.

* **Data-plane verification** takes a snapshot of the forwarding state (every table in every
  device) and checks properties of *that* state. It sees exactly what the network does now,
  whatever produced it, but says nothing about tomorrow's state after a failure.
* **Control-plane verification** takes the *configurations* (routing protocols, policies, route
  maps) and reasons about the forwarding states they *can* produce, under different failures and
  external announcements. It catches problems before they occur, but must model how each vendor's
  software interprets configuration, which is hard to get exactly right.

Testing, by contrast, sends particular packets: it can show that a bug exists, never that none does.
Verification is to networks what pl-490's dataflow analysis is to programs: a reasoning
about all executions at once.

## Data-plane verification with equivalence classes

Forwarding tables match on prefixes. A network's tables contain a finite set of prefixes, and each
prefix covers an interval of addresses. Cut the address space at every prefix boundary in every
table: the result is a set of disjoint intervals such that every address within one interval is
treated *identically* by every table in the network. These intervals are **equivalence classes**
(ECs) of packets. There may be millions of addresses but only as many ECs as about twice the number
of distinct prefixes, and to verify a property for all packets it suffices to check one
representative per EC.

This is the idea behind "VeriFlow: Verifying Network-Wide Invariants in Real Time" (Khurshid et
al., NSDI 2013), which keeps ECs in a trie and, when a rule changes, re-checks only the ECs that
rule touches, fast enough to block a bad rule before it is installed. The verifier below builds the
ECs for a four-router network and, for each, follows the forwarding graph from every router.

```python run
import ipaddress

def span(prefix):
    net = ipaddress.ip_network(prefix)
    return int(net.network_address), int(net.broadcast_address)

def lpm(table, addr):
    best = None
    for prefix, nh in table:
        lo, hi = span(prefix)
        plen = ipaddress.ip_network(prefix).prefixlen
        if lo <= addr <= hi and (best is None or plen > best[0]):
            best = (plen, nh)
    return best[1] if best else None

def equivalence_classes(tables):
    cuts = {0, 2 ** 32}
    for table in tables.values():
        for prefix, _ in table:
            lo, hi = span(prefix)
            cuts |= {lo, hi + 1}
    cuts = sorted(cuts)
    return list(zip(cuts, cuts[1:]))            # half-open intervals [lo, hi)

def verify(tables):
    for lo, hi in equivalence_classes(tables):
        verdicts = set()
        for start in tables:
            node, path = start, []
            while True:
                nh = lpm(tables[node], lo)       # lo represents the whole class
                if nh == "deliver":
                    verdicts.add("ok"); break
                if nh is None:
                    verdicts.add(f"blackhole at {node}"); break
                if node in path:
                    cycle = path[path.index(node):] + [node]
                    verdicts.add("loop " + "->".join(cycle)); break
                path.append(node)
                node = nh
        size = hi - lo
        first = ipaddress.ip_address(lo)
        print(f"{str(first):>15} + {size:>10,} addrs: {', '.join(sorted(verdicts))}")

tables = {
    "R1": [("10.0.0.0/16", "R2"), ("10.1.0.0/16", "R3"), ("0.0.0.0/0", "R4")],
    "R2": [("10.0.0.0/16", "deliver"), ("10.1.0.0/16", "R1")],            # no default route
    "R3": [("10.1.0.0/16", "deliver"), ("10.1.128.0/17", "R1"), ("0.0.0.0/0", "R1")],
    "R4": [("0.0.0.0/0", "deliver"), ("10.0.0.0/8", "R1")],
}
print(len(equivalence_classes(tables)), "equivalence classes")
verify(tables)
```

:::example Reading the verifier's report
**Problem.** Explain each problem the verifier found, and propose a fix for each.

**Plan.** For each bad class, trace the tables by hand and find the rule responsible.

**Solution.**

1. *10.1.128.0/17, loop R1->R3->R1.* R1 sends 10.1.0.0/16 to R3. At R3 the more specific
   10.1.128.0/17 (longest prefix wins) points back to R1. Fix: delete R3's /17, or make it deliver.
2. *10.2.0.0 up to the end of 10.0.0.0/8, loop R1->R4->R1.* R4 sends 10.0.0.0/8 to R1, but R1 has
   routes only for 10.0/16 and 10.1/16; for other 10.x addresses it uses its default, which points
   to R4. Fix: R1 needs a route for the rest of 10/8 (or R4's /8 route should be removed).
3. *Everything outside 10.0.0.0/8, and the rest of 10/8 beyond the two /16s: blackhole at R2.* R2
   has no default route, so packets starting at R2 for any address it does not know are dropped. Fix: add
   `0.0.0.0/0 -> R1` to R2.

**Check.** Apply the fixes to `tables` and run the cell again: every class should report only
`ok`. Notice that the verifier found the loop for a /17 that a test with a few hand-picked
addresses might easily miss, because it checks *every* class.
:::

The approach scales because real tables have few distinct prefixes relative to the address space,
but it has limits. With many header fields (addresses, ports, protocols, VLANs) and wildcard rules,
the number of classes can explode. "Real-time verification of network properties using atomic
predicates" (Yang and Lam, ICNP 2013) computes the coarsest classes with binary decision diagrams,
and "Delta-net: Real-time Network Verification Using Atoms" (Horn, Kheradmand and Prasad, NSDI
2017) maintains them incrementally. Earlier, "Debugging the Data Plane with Anteater" (Mai et al.,
SIGCOMM 2011) encoded the forwarding state as a Boolean satisfiability problem and asked a SAT
solver for a packet that violates the property.

## Header spaces: reasoning about sets of packets

Prefixes are one-dimensional. Access-control lists, tunnels and rewrites need a more general way to
talk about sets of headers. "Header Space Analysis: Static Checking for Networks" (Kazemian,
Varghese and McKeown, NSDI 2012) treats a header as a string of $L$ bits and a set of headers as a
union of **ternary cubes**: strings over $\{0, 1, x\}$ where `x` matches either bit, exactly like
TCAM entries (lesson 2). Each device becomes a **transfer function** from (header, port) to the set
of (header, port) pairs it outputs, and reachability is computed by pushing cubes through the
transfer functions.

Two cube operations do most of the work. The **intersection** of two cubes is computed bit by bit
(`0` with `x` is `0`; `0` with `1` is empty). The **difference** $a - b$ is a union of at most $L$
cubes: for each position where $b$ has a fixed bit and $a$ has `x`, one cube takes the opposite bit
there. With these you can ask whether an ACL rule ever matches anything, a question that is easy to
get wrong by eye.

```python run
def intersect(a, b):
    out = []
    for x, y in zip(a, b):
        if x == "x":
            out.append(y)
        elif y == "x" or x == y:
            out.append(x)
        else:
            return None                         # 0 meets 1: empty
    return "".join(out)

def subtract(a, b):
    """a - b as a list of disjoint cubes."""
    if intersect(a, b) is None:
        return [a]
    pieces, cur = [], list(a)
    for i, (x, y) in enumerate(zip(a, b)):
        if y != "x" and x == "x":
            flipped = cur[:]
            flipped[i] = "1" if y == "0" else "0"
            pieces.append("".join(flipped))
            cur[i] = y                          # continue inside b's half
    return pieces

def shadowed(acl):
    """Indices of rules that can never match because earlier rules cover them."""
    result = []
    for i, (cube, action) in enumerate(acl):
        remaining = [cube]
        for earlier, _ in acl[:i]:
            remaining = [piece for r in remaining for piece in subtract(r, earlier)]
        if not remaining:
            result.append(i)
    return result

# 8-bit toy headers: first 4 bits = source group, last 4 bits = destination port class
acl = [("0xxxxxxx", "permit"),      # sources 0-7: anything
       ("1xxx0xxx", "deny"),        # sources 8-15 to port classes 0-7
       ("1xxx1xxx", "permit"),      # sources 8-15 to port classes 8-15
       ("10xx01xx", "permit")]      # intended exception... never reached
print("intersect 1xxx0xxx and 10xx01xx:", intersect("1xxx0xxx", "10xx01xx"))
print("0xxx minus 01x0:", subtract("0xxx", "01x0"))
print("shadowed rules:", shadowed(acl))
```

The last rule was meant as an exception to the deny, but the deny already covers all of it, so it
never fires: a **shadowed** rule. The third rule (index 2) is not shadowed: its packets are
disjoint from the deny's.
"Real Time Network Policy Checking Using Header Space Analysis" (Kazemian et al., NSDI 2013) built
NetPlumber on this algebra to check policies as rules change.

## Control-plane verification: BGP

Most forwarding state is produced by routing protocols, so the deeper question is what the
*configurations* will do. Inside large networks and between networks, that usually means BGP. In
net-250 you met BGP as a path-vector protocol driven by policy. A BGP router learns, for each
prefix, several candidate **routes** from its neighbours, each carrying attributes, and picks one
with the **decision process** (RFC 4271, section 9.1, plus common vendor steps). A simplified but
standard order is:

1. Highest **LOCAL_PREF** (set by the receiving network's own policy: "prefer customers").
2. Shortest **AS_PATH**.
3. Lowest **ORIGIN** (IGP < EGP < INCOMPLETE).
4. Lowest **MED** (multi-exit discriminator, a hint from a neighbour about which of several links
   to use), but compared **only among routes from the same neighbouring AS**.
5. Prefer routes learned over **eBGP** (from another AS) to those learned over **iBGP** (from a
   router in the same AS).
6. Lowest **IGP cost** to the route's next hop (**hot-potato routing**: hand traffic off to the
   other network as soon as possible).
7. Lowest **router ID** of the advertising router, as a final tie-breaker.

Vendors add steps (a local "weight" first, route age near the end), and the MED rule has a
famous subtlety: because MED is compared only within groups, "better than" is not transitive, and
an implementation that compares routes pairwise in arrival order can pick different winners from
the same set of routes. RFC 4271 avoids this by *eliminating* routes group by group, which the code
below does.

```python run
from dataclasses import dataclass

@dataclass
class Route:
    name: str
    local_pref: int
    as_path: tuple
    origin: int = 0          # 0 IGP, 1 EGP, 2 INCOMPLETE
    med: int = 0
    ebgp: bool = True
    igp_cost: int = 0
    router_id: int = 0

def best_route(routes, trace=False):
    cands = list(routes)
    def keep(label, key):
        nonlocal cands
        best = min(key(r) for r in cands)
        cands = [r for r in cands if key(r) == best]
        if trace:
            print(f"  after {label:12s}: {[r.name for r in cands]}")
    keep("LOCAL_PREF", lambda r: -r.local_pref)
    keep("AS_PATH", lambda r: len(r.as_path))
    keep("ORIGIN", lambda r: r.origin)
    # MED: within each neighbouring AS, drop routes with a higher MED than the group's best
    groups = {}
    for r in cands:
        groups.setdefault(r.as_path[0] if r.as_path else None, []).append(r)
    cands = [r for g in groups.values() for r in g if r.med == min(x.med for x in g)]
    if trace:
        print(f"  after {'MED':12s}: {[r.name for r in cands]}")
    keep("eBGP>iBGP", lambda r: not r.ebgp)
    keep("IGP cost", lambda r: r.igp_cost)
    keep("router ID", lambda r: r.router_id)
    return cands[0]

routes = [
    Route("via peer P",       local_pref=100, as_path=(65010, 65100), med=0,  igp_cost=5, router_id=3),
    Route("via customer C1",  local_pref=200, as_path=(65020, 65030, 65100), med=50, igp_cost=8, router_id=4),
    Route("via customer C2a", local_pref=200, as_path=(65040, 65100), med=20, igp_cost=12, router_id=1),
    Route("via customer C2b", local_pref=200, as_path=(65040, 65100), med=10, ebgp=False, igp_cost=3, router_id=2),
]
print("best:", best_route(routes, trace=True).name)
```

:::example Walking through the decision process
**Problem.** Explain, step by step, why the router above chooses "via customer C2b", and what
would change if C2b's MED were 30.

**Plan.** Apply each step to the surviving candidates, as the trace does.

**Solution.**

1. *LOCAL_PREF.* The three customer routes have 200, the peer route 100: the peer route is out.
   Preferring customers is the standard commercial policy, since customers pay.
2. *AS_PATH.* C1's path has 3 ASes; C2a and C2b have 2. C1 is out.
3. *ORIGIN.* Both are IGP: no change.
4. *MED.* C2a and C2b come from the same neighbour AS (65040), so their MEDs are comparable: 10 beats
   20, and C2a is out.
5. Only C2b remains, so it wins, even though it was learned over iBGP and C2a over eBGP: MED is
   applied *before* the eBGP preference.
6. With C2b's MED at 30, step 4 would remove C2b instead; C2a (eBGP) would win.

**Check.** Change `med=10` to `med=30` for C2b and run again: the trace shows C2a surviving the MED
step. A verifier must model exactly this order, because swapping two steps changes routing.
:::

Real verification tools do not stop at one router. **Batfish** ("A General Approach to Network
Configuration Analysis", Fogel et al., NSDI 2015) parses the configurations of every device in a
vendor-independent model, *simulates* the routing protocols to a fixed point to compute the
forwarding state they would produce, and then runs data-plane checks on it. It can be run in a
change pipeline: the proposed configuration is analysed before it touches the network.
**Minesweeper** ("A General Approach to Network Configuration Verification", Beckett et al.,
SIGCOMM 2017) goes further: it encodes the configurations, the protocols' selection rules and the
property as constraints for an **SMT solver**, with variables for link failures and for the routes
that external neighbours might announce, and asks for *any* environment that violates the property.
That covers all failure combinations at once, at a higher computational cost. "Detecting BGP
Configuration Faults with Static Analysis" (Feamster and Balakrishnan, NSDI 2005) was an early,
influential step in this direction. Large operators also validate continuously against a
specification of intended behaviour ("Validating Datacenters at Scale", Jayaraman et al., SIGCOMM
2019).

## When BGP does not converge: stable paths

Simulation to a fixed point assumes there *is* a fixed point. BGP's policies are arbitrary
preferences over paths, and Griffin, Shepherd and Wilfong showed that this freedom can make routing
oscillate forever ("The Stable Paths Problem and Interdomain Routing", IEEE/ACM Transactions on
Networking, 2002). In the **stable paths problem**, each node has a ranked list of permitted paths
to the destination; a solution assigns each node a path such that each node has its most preferred
permitted path consistent with its neighbours' choices. Deciding whether a solution exists is
NP-complete, some instances have none, and on those BGP never settles.

The smallest example is **BAD GADGET**: three ASes around a destination 0, each preferring to
reach 0 through its clockwise neighbour rather than directly.

```python run
# Node -> permitted paths to destination 0, most preferred first.
BAD = {1: [(1, 3, 0), (1, 0)], 2: [(2, 1, 0), (2, 0)], 3: [(3, 2, 0), (3, 0)]}
GOOD = {1: [(1, 3, 0), (1, 0)], 2: [(2, 1, 0), (2, 0)], 3: [(3, 0), (3, 2, 0)]}

def run(prefs, rounds=8):
    chosen = {n: None for n in prefs}
    chosen[0] = (0,)
    history = []
    for r in range(rounds):
        new = {0: (0,)}
        for n, ranked in prefs.items():
            # a path (n, m, ...) is available if neighbour m currently uses exactly (m, ...)
            avail = [p for p in ranked if chosen.get(p[1]) == p[1:]]
            new[n] = avail[0] if avail else None
        state = tuple(new[n] for n in sorted(prefs))
        history.append(state)
        print(f"round {r}: " + "  ".join(f"{n}:{'-'.join(map(str, new[n]))}" for n in sorted(prefs)))
        if new == chosen:
            print("stable"); return
        chosen = new
    print("still changing after", rounds, "rounds: oscillation")

print("BAD GADGET"); run(BAD)
print("\nGOOD GADGET (node 3 prefers the direct path)"); run(GOOD)
```

All three nodes switch to their preferred two-hop paths together, which makes those paths
unavailable (each relies on a neighbour's *direct* path), so they all fall back, and so on forever.
Real BGP activates routers asynchronously, which can hide or reveal such cycles depending on
timing, but BAD GADGET has no stable solution at all, so no timing can save it.

What keeps the real internet from doing this? Mostly commercial structure. Gao and Rexford ("Stable
Internet Routing Without Global Coordination", IEEE/ACM Transactions on Networking, 2001) showed
that if every AS (a) prefers routes through customers over routes through peers or providers, and
(b) exports routes learned from peers or providers only to its customers (the **valley-free** rule:
a path climbs through customer-to-provider links, crosses at most one peer link, then descends),
and the customer-provider graph has no cycles, then BGP always converges. Verifiers check exactly
these conditions on configurations, and a path that violates the valley-free rule in real routing
data is a strong hint of a **route leak**.

## Verifying programs, and verification in practice

Once the data plane is programmable (lesson 2), the program itself needs checking. "p4v: Practical
Verification for Programmable Data Planes" (Liu et al., SIGCOMM 2018) checks P4 programs against
assertions with a verification-condition generator and an SMT solver, catching bugs such as reading
a header that was never parsed. "Debugging P4 programs with Vera" (Stoenescu et al., SIGCOMM 2018)
uses symbolic execution. At the language level, "NetKAT: Semantic Foundations for Networks"
(Anderson et al., POPL 2014) gives network programs an algebra (Kleene algebra with tests) in which
equivalence of two whole-network configurations is decidable, so a compiler can prove that an
optimised configuration behaves like the original.

In practice, verification has three persistent difficulties.

* **Model fidelity.** A verifier is only as good as its model of each device. Vendors interpret
  configuration subtly differently; a missed default or quirk produces a confident wrong answer.
  Tools are tested against real devices and lab emulations.
* **Specification.** You can only verify what you can state. Writing down "intended behaviour"
  for a large network is itself a project, and much of its value comes from making intent explicit.
* **Scale and change.** Networks change constantly. Incremental verifiers (VeriFlow, Delta-net)
  check each change in milliseconds; control-plane verifiers run in change-management pipelines,
  so that a configuration change is analysed before it is deployed. The outage in the opening
  paragraph is exactly the kind of change such a pipeline exists to stop.

:::warning Common mistakes
1. **Testing a few addresses and calling it verified.** A loop for one /17 hides among millions of
   addresses. Check every equivalence class, or reason symbolically.
2. **Forgetting the default route.** Most blackholes and many loops involve the default route:
   either it is missing, or it points back towards where the packet came from.
3. **Treating longest-prefix match as "first match".** A more specific route deep in a table
   overrides everything less specific, wherever it appears.
4. **Comparing MED across neighbours.** MED is compared only among routes from the same
   neighbouring AS; comparing it globally (or pairwise in arrival order) changes the outcome.
5. **Assuming BGP always converges.** Arbitrary policies can oscillate. Check that policies follow
   Gao-Rexford-style rules, or verify convergence explicitly.
6. **Verifying the snapshot and ignoring failures.** A network that is correct today may lose
   reachability after one link failure. Control-plane verification explores those environments.
:::

:::quiz Quick check
- q: "A network's tables contain only the prefixes 10.0.0.0/8 and 10.1.0.0/16. Cutting the IPv4 space at every prefix boundary gives how many intervals?"
  options: ["3", "4", "5", "6"]
  answer: C
  solution: |
    1. The cut points are 0, 10.0.0.0, 10.1.0.0, 10.2.0.0, 11.0.0.0 and $2^{32}$: the start and the end-plus-one of each prefix, plus the ends of the space.
    2. Six cut points bound **five** intervals: below 10/8; the part of 10/8 before the /16; the /16; the part of 10/8 after it; and everything above 10/8.
    3. A counts distinct *behaviours* (no match, the /8 only, the /8 and the /16), a coarser partition that the atomic-predicates work computes; B forgets one side of the /16; D counts cut points instead of intervals.
- q: "Which header cube is the intersection of `1x0x` and `x10x`?"
  options: ["`110x`", "`1x0x`", "`x10x`", "empty"]
  answer: A
  solution: |
    1. Bit 1: `1` and `x` give `1`. Bit 2: `x` and `1` give `1`. Bit 3: `0` and `0` give `0`. Bit 4: `x` and `x` give `x`.
    2. So the intersection is `110x`.
    3. B and C are the inputs themselves; D would need a position with `0` against `1`, and there is none.
- q: "A router has two routes to a prefix with equal LOCAL_PREF, AS_PATH length and ORIGIN, from *different* neighbouring ASes, with MEDs 5 and 50. Which statement is right?"
  options: ["The MED 5 route wins at the MED step", "MED is not compared; later steps (eBGP over iBGP, IGP cost, router ID) decide", "The MED 50 route wins because higher is better", "The router installs both and load-balances"]
  answer: B
  solution: |
    1. MED is compared only among routes from the same neighbouring AS.
    2. Here the neighbours differ, so both routes survive the MED step and later steps decide.
    3. A compares MED across neighbours, a classic mistake; C reverses the rule (lower is better); D happens only if multipath is explicitly enabled, and then only for routes equal on all earlier steps.
- q: "Which conditions together guarantee that BGP converges, according to Gao and Rexford? Select all that apply."
  type: multi
  options: ["Each AS prefers routes through customers over routes through peers and providers", "Routes from peers and providers are exported only to customers", "There are no cycles of customer-provider relationships", "Every AS uses the same LOCAL_PREF values"]
  answer: [A, B, C]
  solution: |
    1. A and B are the preference and export rules; C rules out an AS being (indirectly) its own provider.
    2. Together they guarantee a stable outcome, reached without global coordination.
    3. D is unnecessary: each AS chooses its own numbers, as long as the *ordering* respects A.
:::

## Exercises

:::exercise [easy] Prefixes as intervals
Write `prefix_range(prefix)` returning `(lo, hi)`, the first and last addresses (as ints) of an
IPv4 prefix written like `"10.1.0.0/16"`, without using the `ipaddress` module. Raise `ValueError`
if host bits are set (as in `"10.1.0.1/16"`).

```python starter
def prefix_range(prefix):
    pass
```

```python tests
assert prefix_range("10.1.0.0/16") == (167837696, 167903231)
assert prefix_range("0.0.0.0/0") == (0, 2**32 - 1)
assert prefix_range("192.0.2.7/32") == (3221225991, 3221225991)
assert prefix_range("10.1.128.0/17") == (167870464, 167903231)
try:
    prefix_range("10.1.0.1/16")
except ValueError:
    pass
else:
    raise AssertionError("host bits set")
```

:::solution
```python
def prefix_range(prefix):
    addr, length = prefix.split("/")
    length = int(length)
    a = 0
    for part in addr.split("."):
        a = (a << 8) | int(part)
    host_bits = 32 - length
    if a & ((1 << host_bits) - 1):
        raise ValueError("host bits set in prefix")
    return a, a | ((1 << host_bits) - 1)
```
An address is four bytes, so we shift each byte in. A prefix of length $\ell$ fixes the top $\ell$
bits; the remaining $32 - \ell$ host bits range over all values, so the last address sets them all
to 1. Requiring the host bits of the given address to be zero catches a common configuration typo
that some devices silently "fix" and others reject, a small example of the model-fidelity problem.
:::
:::

:::exercise [easy] Valley-free paths
Each AS-level path can be described by the relationships of its successive links, traversed from
the origin of the traffic: `"up"` (customer to provider), `"peer"` and `"down"` (provider to
customer). Write `valley_free(links)` returning `True` if the path climbs zero or more times, then
crosses at most one peer link, then descends zero or more times.

```python starter
def valley_free(links):
    pass
```

```python tests
assert valley_free(["up", "up", "peer", "down", "down"])
assert valley_free(["up", "down"])
assert valley_free(["down", "down"])
assert valley_free([])
assert not valley_free(["down", "up"]), "a valley: down then up"
assert not valley_free(["peer", "peer"]), "two peer links"
assert not valley_free(["up", "peer", "up"])
assert not valley_free(["down", "peer"])
```

:::solution
```python
def valley_free(links):
    phase = 0                      # 0 climbing, 1 after the peer link, 2 descending
    for kind in links:
        if kind == "up":
            if phase != 0:
                return False
        elif kind == "peer":
            if phase != 0:
                return False
            phase = 1
        elif kind == "down":
            phase = 2
        else:
            raise ValueError(kind)
    return True
```
The path is a small finite automaton: climb, optionally one peer step, then only descend. A
"valley" (down then up) means some AS carried traffic between two of its providers for free, which
no AS does on purpose; seeing such a path in routing data usually means a route leak, such as a
customer re-announcing one provider's routes to another.
:::
:::

:::exercise [medium] Equivalence classes from prefixes
Write `classes(prefixes)` that returns the list of half-open intervals `(lo, hi)` obtained by
cutting the IPv4 space $[0, 2^{32})$ at every prefix boundary, in increasing order. Then write
`behaviour_classes(prefixes)` that merges intervals matched by exactly the same set of prefixes,
returning the number of distinct sets.

```python starter
import ipaddress

def classes(prefixes):
    pass

def behaviour_classes(prefixes):
    pass
```

```python tests
c = classes(["10.0.0.0/8", "10.1.0.0/16"])
assert len(c) == 5 and c[0] == (0, 167772160) and c[-1][1] == 2**32
assert all(a[1] == b[0] for a, b in zip(c, c[1:])), "intervals must be contiguous"
assert behaviour_classes(["10.0.0.0/8", "10.1.0.0/16"]) == 3
assert classes([]) == [(0, 2**32)] and behaviour_classes([]) == 1
assert len(classes(["0.0.0.0/0"])) == 1
assert behaviour_classes(["10.0.0.0/8", "11.0.0.0/8"]) == 3
```

:::hint
For `classes`, collect cut points `{0, 2**32}` plus each prefix's first address and last address
plus one, then sort and pair neighbours. For `behaviour_classes`, compute for each interval the
`frozenset` of prefixes containing its first address and count distinct sets.
:::

:::solution
```python
import ipaddress

def _span(p):
    n = ipaddress.ip_network(p)
    return int(n.network_address), int(n.broadcast_address)

def classes(prefixes):
    cuts = {0, 2 ** 32}
    for p in prefixes:
        lo, hi = _span(p)
        cuts |= {lo, hi + 1}
    cuts = sorted(cuts)
    return list(zip(cuts, cuts[1:]))

def behaviour_classes(prefixes):
    sigs = set()
    for lo, hi in classes(prefixes):
        sigs.add(frozenset(p for p in prefixes if _span(p)[0] <= lo <= _span(p)[1]))
    return len(sigs)
```
Prefixes are nested or disjoint, never partially overlapping, so within one interval no prefix
starts or ends, and membership is the same for every address: the first address represents the
interval. Intervals are what a simple verifier checks; behaviour classes (here 3: no match, the /8
alone, the /8 and the /16) are the coarsest partition, the "atoms" of the atomic-predicates
approach. With $n$ prefixes there are at most $2n+1$ intervals.
:::
:::

:::exercise [medium] Shadowed by a single rule
Ternary cubes are strings over `0`, `1` and `x`. Write `covers(a, b)` returning `True` if cube `a`
contains every header in cube `b`, and `shadowed_by_one(acl)` returning the indices of rules in the
list `acl` (of cubes, highest priority first) that are entirely covered by *one* earlier rule.

```python starter
def covers(a, b):
    pass

def shadowed_by_one(acl):
    pass
```

```python tests
assert covers("1xxx", "10x1")
assert covers("xxxx", "0000")
assert not covers("10x1", "1xxx")
assert not covers("1x0x", "1x1x")
assert covers("1010", "1010")
acl = ["0xxxxxxx", "1xxx0xxx", "1xxx1xxx", "10xx01xx", "0101xxxx"]
assert shadowed_by_one(acl) == [3, 4]
assert shadowed_by_one(["1xxx0xxx", "1xxx1xxx", "1xxxxxxx"]) == [], "covered by two rules together, not by one"
```

:::hint
`a` covers `b` when, at every position, `a` has `x` or the two bits are equal. In particular, if
`b` has `x` where `a` has a fixed bit, `b` contains headers outside `a`.
:::

:::solution
```python
def covers(a, b):
    return all(x == "x" or x == y for x, y in zip(a, b))

def shadowed_by_one(acl):
    return [i for i, rule in enumerate(acl) if any(covers(prev, rule) for prev in acl[:i])]
```
A cube is a product of per-bit sets, so containment is checked bit by bit: each position of `a`
must allow everything that position of `b` allows. The last test shows the limitation: `1xxxxxxx`
is covered by the *union* of the first two rules but by neither alone. Detecting that needs the
subtraction from the lesson (subtract each earlier rule and see whether anything remains), which is
what header space analysis does, and what real ACL linting tools do.
:::
:::

:::exercise [hard] The BGP decision process
Implement `best_route(routes)` for routes given as dicts with keys `name`, `local_pref`, `as_path`
(a tuple, first element the neighbouring AS), `origin` (0, 1 or 2), `med`, `ebgp` (bool),
`igp_cost` and `router_id`, applying the seven steps in the lesson's order, with MED handled by
elimination within groups of the same neighbouring AS. Return the winning route's name. Missing keys
take the defaults `origin=0`, `med=0`, `ebgp=True`, `igp_cost=0`.

```python starter
def best_route(routes):
    pass
```

```python tests
def R(name, lp, path, **kw):
    d = {"name": name, "local_pref": lp, "as_path": path, "router_id": kw.pop("rid", 0)}
    d.update(kw)
    return d

routes = [R("peer", 100, (10, 99), rid=3),
          R("c1", 200, (20, 30, 99), med=50, rid=4),
          R("c2a", 200, (40, 99), med=20, igp_cost=12, rid=1),
          R("c2b", 200, (40, 99), med=10, ebgp=False, igp_cost=3, rid=2)]
assert best_route(routes) == "c2b"
routes[3]["med"] = 30
assert best_route(routes) == "c2a"
# MED is not compared across neighbours: IGP cost decides here
assert best_route([R("x", 100, (1, 9), med=100, igp_cost=1, rid=9),
                   R("y", 100, (2, 9), med=1, igp_cost=5, rid=1)]) == "x"
# eBGP beats iBGP after MED
assert best_route([R("i", 100, (1, 9), ebgp=False, rid=1), R("e", 100, (2, 9), rid=2)]) == "e"
# origin
assert best_route([R("inc", 100, (1, 9), origin=2), R("igp", 100, (2, 9), origin=0, rid=5)]) == "igp"
# the classic MED non-transitivity set: elimination gives one answer whatever the input order
a = R("A", 100, (1, 9), med=10, igp_cost=10, rid=1)
b = R("B", 100, (1, 9), med=20, igp_cost=5, rid=2)
c = R("C", 100, (2, 9), med=5, igp_cost=7, rid=3)
import itertools
winners = {best_route(list(p)) for p in itertools.permutations([a, b, c])}
assert winners == {"C"}, winners
```

:::hint
Use a list of candidates and a helper that keeps only those minimising a key. For MED, group the
survivors by `as_path[0]` and, in each group, keep the routes whose MED equals the group's minimum.
In the last test, MED removes B (same neighbour as A, higher MED); then IGP cost compares A (10)
and C (7), and C wins. A pairwise comparison in the order B, C, A would pick differently: B beats
C on IGP cost, then A beats B on MED.
:::

:::solution
```python
def best_route(routes):
    def get(r, k, default):
        return r.get(k, default)
    cands = list(routes)

    def keep(key):
        nonlocal cands
        m = min(key(r) for r in cands)
        cands = [r for r in cands if key(r) == m]

    keep(lambda r: -r["local_pref"])
    keep(lambda r: len(r["as_path"]))
    keep(lambda r: get(r, "origin", 0))
    groups = {}
    for r in cands:
        groups.setdefault(r["as_path"][0] if r["as_path"] else None, []).append(r)
    cands = [r for g in groups.values() for r in g
             if get(r, "med", 0) == min(get(x, "med", 0) for x in g)]
    keep(lambda r: 0 if get(r, "ebgp", True) else 1)
    keep(lambda r: get(r, "igp_cost", 0))
    keep(lambda r: r["router_id"])
    return cands[0]["name"]
```
Each step keeps the candidates that are best on one attribute, so the process is a lexicographic
choice, except at MED, where "best" is defined per neighbouring AS. Elimination by groups makes the
result independent of the order in which routes arrived, which the permutation test checks. A
pairwise "compare the new route with the current best" implementation can cycle: B beats C (IGP
cost, since their MEDs are incomparable), A beats B (MED), C beats A (IGP cost). This is why RFC
4271 specifies elimination, and why some vendors offer a "deterministic MED" option. A verifier
that models the wrong variant will predict the wrong routes.
:::
:::

:::exercise [hard] A data-plane verifier
Write `find_violations(tables)` where `tables` maps each router to a list of `(prefix, next_hop)`
rules (`next_hop` is a router name or `"deliver"`). For every equivalence class (interval) and every
starting router, follow longest-prefix matches. Return a sorted list of tuples
`(kind, start_router, example_address)` where `kind` is `"loop"` or `"blackhole"` and
`example_address` is the first address of the class as a dotted string. Report each
(kind, start router) pair once per class.

```python starter
import ipaddress

def find_violations(tables):
    pass
```

```python tests
tables = {
    "R1": [("10.0.0.0/16", "R2"), ("10.1.0.0/16", "R3"), ("0.0.0.0/0", "R4")],
    "R2": [("10.0.0.0/16", "deliver"), ("0.0.0.0/0", "R1")],
    "R3": [("10.1.0.0/16", "deliver"), ("10.1.128.0/17", "R1"), ("0.0.0.0/0", "R1")],
    "R4": [("0.0.0.0/0", "deliver"), ("10.0.0.0/8", "R1")],
}
v = find_violations(tables)
assert ("loop", "R3", "10.1.128.0") in v
assert ("loop", "R2", "10.2.0.0") in v
assert all(kind == "loop" for kind, _, _ in v)
assert len(v) == 8, len(v)                    # 2 looping classes, from each of 4 routers
fixed = {r: list(t) for r, t in tables.items()}
fixed["R3"] = [("10.1.0.0/16", "deliver"), ("0.0.0.0/0", "R1")]
fixed["R1"] = fixed["R1"] + [("10.0.0.0/8", "R4")]
fixed["R4"] = [("0.0.0.0/0", "deliver")]
assert find_violations(fixed) == [], find_violations(fixed)
bh = {"A": [("10.0.0.0/8", "B")], "B": [("10.0.0.0/16", "deliver")]}
v = find_violations(bh)
assert ("blackhole", "A", "10.1.0.0") in v and ("blackhole", "B", "0.0.0.0") in v
```

:::hint
Reuse the structure of the lesson's verifier: compute the cut points, and for each interval's
first address walk from each router, keeping the list of routers visited. Use a set of result
tuples to avoid duplicates, then sort it. Before trusting the length assertion in the tests, count
by hand how many (class, start router) pairs loop.
:::

:::solution
```python
import ipaddress

def _span(p):
    n = ipaddress.ip_network(p)
    return int(n.network_address), int(n.broadcast_address), n.prefixlen

def _lpm(table, a):
    best = None
    for p, nh in table:
        lo, hi, plen = _span(p)
        if lo <= a <= hi and (best is None or plen > best[0]):
            best = (plen, nh)
    return best[1] if best else None

def find_violations(tables):
    cuts = {0, 2 ** 32}
    for t in tables.values():
        for p, _ in t:
            lo, hi, _ = _span(p)
            cuts |= {lo, hi + 1}
    cuts = sorted(cuts)
    found = set()
    for lo in cuts[:-1]:
        example = str(ipaddress.ip_address(lo))
        for start in tables:
            node, seen = start, set()
            while True:
                nh = _lpm(tables.get(node, []), lo)
                if nh == "deliver":
                    break
                if nh is None:
                    found.add(("blackhole", start, example)); break
                if node in seen:
                    found.add(("loop", start, example)); break
                seen.add(node)
                node = nh
    return sorted(found)
```
The tables cut the space into six intervals: below 10/8, 10.0.0.0/16, the lower half of
10.1.0.0/16, 10.1.128.0/17, the rest of 10/8 from 10.2.0.0, and everything above 10/8. Two of them
loop from every one of the four routers: the /17, which R3 sends back to R1, and the rest of 10/8,
which R1 and R4 hand to each other through their default and /8 routes. That is $2 \times 4 = 8$
violations, all loops, because R2 here has a default route. The fixed tables give R1 a /8 towards
R4, let R4 deliver everything, and drop R3's /17, and every class then reaches a `deliver`. The
cost is one walk per (class, router) pair, each at most as long as the number of routers;
incremental verifiers avoid even that by re-checking only the classes a changed rule touches.
:::
:::

:::summary
- Verification checks a property for **every** packet (and, in the control plane, every failure and external input), where testing checks a few. Key properties: **reachability**, **isolation**, **loop** and **blackhole freedom**, **waypointing**, and their **fault tolerance**.
- **Data-plane verification** analyses a snapshot of forwarding state. Cutting the header space at every prefix boundary gives **equivalence classes**; one representative per class covers all packets (VeriFlow, atomic predicates, Delta-net).
- **Header space analysis** represents packet sets as **ternary cubes** with intersection and subtraction, enough to find shadowed ACL rules and compute reachability through rewrites.
- **Control-plane verification** reasons about configurations: the **BGP decision process** (LOCAL_PREF, AS_PATH, ORIGIN, MED within a neighbour AS, eBGP over iBGP, IGP cost, router ID) must be modelled exactly; **Batfish** simulates, **Minesweeper** uses SMT over all environments.
- BGP can **oscillate**: the **stable paths problem** may have no solution (BAD GADGET). **Gao-Rexford** preferences and **valley-free** export guarantee convergence.
- P4 programs and network languages can be verified too (p4v, Vera, NetKAT); in practice, model fidelity, specification and continuous change are the hard parts.
:::
