---
title: "The network layer: IP and routing"
minutes: 90
objectives:
  - "Distinguish forwarding from routing, and the data plane from the control plane"
  - "Parse an IPv4 header and explain TTL, the header checksum and fragmentation"
  - "Work with CIDR prefixes, subnets, private addresses, DHCP and NAT, and compare IPv4 with IPv6"
  - "Forward packets by longest-prefix match"
  - "Compute routes with link-state (Dijkstra) and distance-vector (Bellman-Ford) algorithms, and describe OSPF and BGP"
---

A large backbone router handles hundreds of millions of packets per second. For each one it has a
few nanoseconds to choose an output port, using a table of around a million address prefixes that
describes how to reach every network on Earth. Nobody typed that table in. It was computed, and is
being recomputed as you read this, by routers exchanging messages with their neighbours, each
knowing only a small part of the picture. This lesson covers both halves of the network layer: the
fast, simple **forwarding** each router does per packet, and the slow, clever **routing** that
fills in the tables.

## Forwarding and routing

The network layer moves datagrams from the source host to the destination host, across many
networks. Two functions make that happen:

* **Forwarding**: when a datagram arrives on an input link, move it to the right output link. It
  happens per packet, in nanoseconds, usually in specialised hardware. This is the **data plane**.
* **Routing**: decide the paths that datagrams take from source to destination, and so fill in each
  router's **forwarding table**. It happens on a timescale of seconds, in software. This is the
  **control plane**.

The analogy is a road trip: forwarding is choosing the exit at each junction; routing is planning
the route from the map. Traditionally each router runs a routing protocol and computes its own
table. In **software-defined networking (SDN)**, used in many data centres, a central controller
computes the tables and installs them in simple switches.

## The IPv4 datagram

The **Internet Protocol (IP)** is the internet's one network-layer protocol: every packet carries an
IP header, and every router understands it. The IPv4 header is usually 20 bytes:

```text
 0       4       8              16                              32
 +-------+-------+---------------+-------------------------------+
 |version|  IHL  |  DSCP / ECN   |         total length          |
 +-------+-------+---------------+-------+-----------------------+
 |        identification         | flags |    fragment offset    |
 +---------------+---------------+-------+-----------------------+
 | time to live  |   protocol    |        header checksum        |
 +---------------+---------------+-------------------------------+
 |                       source address                          |
 +---------------------------------------------------------------+
 |                     destination address                       |
 +---------------------------------------------------------------+
```

The important fields:

* **Version** 4, and **IHL**, the header length in 32-bit words (5 means 20 bytes).
* **DSCP/ECN**: a priority class, and the two ECN bits from the last lesson.
* **Total length** of header plus data, at most 65,535 bytes.
* **Identification, flags, fragment offset**: used for **fragmentation**. A datagram too big for the
  next link's **MTU** (maximum transmission unit, 1,500 bytes on Ethernet) can be split by a router
  into fragments, reassembled only at the destination. Fragmentation causes so many problems that
  hosts now discover the smallest MTU on the path and avoid it, and IPv6 routers never fragment.
* **Time to live (TTL)**: decremented by every router; at 0 the packet is discarded and an error
  message is sent back. This kills packets caught in a routing loop.
* **Protocol**: which transport protocol the payload is for: 6 for TCP, 17 for UDP, 1 for ICMP.
  This is how the receiving host demultiplexes up the stack.
* **Header checksum**: the Internet checksum of the header only. Because the TTL changes at every
  hop, **every router must recompute it**.

```python run
import struct

def checksum(data):
    total = 0
    for i in range(0, len(data), 2):
        total += (data[i] << 8) | data[i + 1]
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF

def make_header(src, dst, payload_len, ttl=64, proto=6, ident=0x1C46):
    hdr = struct.pack("!BBHHHBBH4s4s", (4 << 4) | 5, 0, 20 + payload_len, ident, 0x4000,
                      ttl, proto, 0, bytes(src), bytes(dst))
    return hdr[:10] + struct.pack("!H", checksum(hdr)) + hdr[12:]   # fill in the checksum

hdr = make_header([192, 0, 2, 10], [203, 0, 113, 7], payload_len=32)
print(hdr.hex(" "))

ver_ihl, tos, total, ident, frag, ttl, proto, csum, src, dst = struct.unpack("!BBHHHBBH4s4s", hdr)
print("version", ver_ihl >> 4, " header", (ver_ihl & 0xF) * 4, "bytes  total", total)
print("don't-fragment flag:", bool(frag & 0x4000), " TTL", ttl, " protocol", proto,
      {6: "(TCP)", 17: "(UDP)", 1: "(ICMP)"}.get(proto))
print("from", ".".join(map(str, src)), "to", ".".join(map(str, dst)))
print("checksum of the whole header:", hex(checksum(hdr)), "(0 means it is intact)")
```

The **ICMP** protocol (Internet Control Message Protocol) carries the network layer's error and
diagnostic messages: "destination unreachable", "time exceeded" (TTL reached 0), and the echo
request and reply used by `ping`. The `traceroute` tool exploits TTL cleverly: it sends packets with
TTL 1, 2, 3 and so on; the router where each one expires sends back a "time exceeded" message,
revealing itself and the round-trip time to it.

```text
$ traceroute example.com          (illustrative output; the routers depend on where you are)
 1  192.168.1.1      1.2 ms       <- home router
 2  10.20.0.1        6.8 ms       <- the ISP's access network
 3  198.51.100.17    9.1 ms
 4  198.51.100.94   48.0 ms       <- a long jump: an undersea cable
 5  203.0.113.1     52.3 ms
 6  203.0.113.7     52.9 ms       <- the destination
```

## Addresses, prefixes and subnets

An IPv4 address is 32 bits, written as four bytes in decimal: `192.0.2.10`. Strictly, an address
belongs not to a host but to an **interface**, a host's or router's connection to a link: a router
with four links has four addresses.

Addresses are handed out in blocks that share a common beginning, a **prefix**. The notation
`a.b.c.d/x`, called **CIDR** (Classless Inter-Domain Routing), means "the addresses whose first
$x$ bits match `a.b.c.d`". A `/24` such as `192.0.2.0/24` covers the $2^{32-24} = 256$ addresses
from `192.0.2.0` to `192.0.2.255`. The prefix length can also be written as a **netmask**: `/24` is
`255.255.255.0`, 24 one-bits then zeros.

A **subnet** is a set of interfaces that can reach each other directly, without a router: the
devices on one home Wi-Fi network, for instance. All share one prefix. In a subnet, the lowest
address (all host bits zero) names the network itself and the highest (all host bits one) is the
**broadcast** address, so a `/24` has 254 usable host addresses.

Python's standard `ipaddress` module does this arithmetic:

```python run
import ipaddress

net = ipaddress.ip_network("192.0.2.0/24")
print("network  :", net.network_address, "  netmask:", net.netmask)
print("broadcast:", net.broadcast_address, "  addresses:", net.num_addresses)
print("is 192.0.2.77 inside?", ipaddress.ip_address("192.0.2.77") in net)
print("is 192.0.3.1 inside? ", ipaddress.ip_address("192.0.3.1") in net)

print("\nsplit into four subnets:")
for sub in net.subnets(new_prefix=26):
    hosts = list(sub.hosts())
    print(f"  {str(sub):18s} hosts {hosts[0]} .. {hosts[-1]}  ({len(hosts)} usable)")

# the same membership test by hand, with integers and a mask
def to_int(ip):
    a, b, c, d = map(int, ip.split("."))
    return (a << 24) | (b << 16) | (c << 8) | d

mask = (0xFFFFFFFF << (32 - 24)) & 0xFFFFFFFF
print("\nby hand:", to_int("192.0.2.77") & mask == to_int("192.0.2.0"))
```

Prefixes make routing scale. An ISP that holds `198.51.0.0/16` can give `/24`s to its customers
but announce just the one `/16` to the rest of the internet: **route aggregation**. One forwarding
table entry then covers 256 customer networks.

:::example Planning subnets
**Problem.** A research institute owns `192.0.2.0/24` and needs four subnets: a lab with 100
machines, offices with 50, a server room with 20 and a management network with 10. Give each a
prefix, without overlaps, and say how much space is left.

**Plan.** Each subnet needs room for its hosts plus the network and broadcast addresses, rounded up
to a power of two. Allocate the largest first, so that every block starts on a boundary that is a
multiple of its own size, which CIDR requires.

**Solution.**

1. Lab: $100 + 2 = 102 \le 128 = 2^7$, so 7 host bits: a `/25`.
2. Offices: $52 \le 64 = 2^6$: a `/26`. Server room: $22 \le 32$: a `/27`. Management:
   $12 \le 16$: a `/28`.
3. Hand out the blocks in order of size from the start of the `/24`.

```python run
import ipaddress

need = [("lab", 100), ("offices", 50), ("server room", 20), ("management", 10)]
block = ipaddress.ip_network("192.0.2.0/24")
free = [block]
plan = []
for name, hosts in sorted(need, key=lambda x: -x[1]):
    host_bits = (hosts + 2 - 1).bit_length()           # smallest b with 2**b >= hosts + 2
    prefix = 32 - host_bits
    for i, f in enumerate(free):                       # first free block big enough
        if f.prefixlen <= prefix:
            sub = next(f.subnets(new_prefix=prefix))
            free[i:i + 1] = list(f.address_exclude(sub))
            free.sort()
            plan.append((name, hosts, sub))
            break

for name, hosts, sub in plan:
    print(f"{name:12s} {hosts:4d} hosts -> {str(sub):18s} ({sub.num_addresses - 2} usable)")
print("left over:", [str(f) for f in free])
```

**Check.** The lab gets `192.0.2.0/25`, the offices `192.0.2.128/26`, the server room
`192.0.2.192/27` and management `192.0.2.224/28`, leaving `192.0.2.240/28` (14 usable addresses)
for later. None overlap, and every block starts at a multiple of its size. Allocating smallest
first instead can leave the free space in fragments too small or badly aligned for a large subnet,
much like fragmentation in a memory allocator.
:::

### Getting an address: DHCP

A laptop joining a network gets its address automatically with **DHCP** (Dynamic Host Configuration
Protocol), in four messages often remembered as **DORA**: the new host broadcasts a *Discover*; a
DHCP server replies with an *Offer* of an address; the host sends a *Request* for it; the server
confirms with an *Acknowledge*. Along with the address, DHCP tells the host its netmask, the
**default gateway** (the first-hop router, where packets for anywhere outside the subnet go) and
the DNS resolver to use. Addresses are **leased** for a limited time and must be renewed.

### Running out: private addresses and NAT

32 bits give about 4.3 billion addresses, far fewer than the devices that want one; the last free
blocks were handed out in the 2010s. The main stopgap is **network address translation (NAT)**.
Three blocks are reserved as **private** addresses, usable by anyone inside their own network but
never routed on the public internet: `10.0.0.0/8`, `172.16.0.0/12` and `192.168.0.0/16`. Your home
router gives devices private addresses and has a single public address of its own. For every
outgoing connection, it rewrites the source address and port to its public address and a fresh
port, and remembers the mapping in a **NAT table** so it can translate replies back:

```python run
import itertools

PUBLIC_IP = "203.0.113.50"
nat_table = {}                         # public port -> (private ip, private port)
reverse = {}                           # (private ip, private port) -> public port
ports = itertools.count(40000)

def outgoing(src_ip, src_port, dst):
    key = (src_ip, src_port)
    if key not in reverse:
        p = next(ports)
        reverse[key], nat_table[p] = p, key
    print(f"  out: {src_ip}:{src_port} -> {dst}   becomes   {PUBLIC_IP}:{reverse[key]} -> {dst}")

def incoming(dst_port, src):
    if dst_port not in nat_table:
        print(f"  in : {src} -> {PUBLIC_IP}:{dst_port}   DROPPED (no mapping)")
        return
    ip, port = nat_table[dst_port]
    print(f"  in : {src} -> {PUBLIC_IP}:{dst_port}   becomes   {src} -> {ip}:{port}")

outgoing("192.168.1.20", 51000, "198.51.100.9:443")    # laptop
outgoing("192.168.1.31", 51000, "198.51.100.9:443")    # phone, same private port!
incoming(40001, "198.51.100.9:443")                    # reply to the phone
incoming(45555, "198.51.100.66:22")                    # unsolicited: no entry
```

Two devices used the same private port, yet the replies are told apart by the public port. The
price of NAT: devices behind it cannot easily accept incoming connections, which complicates
peer-to-peer applications, and the router must look inside the transport header, breaking the clean
layering.

### IPv6

The long-term fix is **IPv6**, with **128-bit** addresses, written as eight groups of four hex
digits, with leading zeros dropped and one run of zero groups shortened to `::`. For example
`2001:db8:0:0:0:0:0:7` is written `2001:db8::7`. Its fixed 40-byte header is simpler than IPv4's:
no header checksum (the link and transport layers check errors anyway), no fragmentation by
routers, and a **flow label** for packets that belong together. Since the two versions cannot talk
directly, the internet has been running both side by side (**dual stack**) for years, sending IPv6
inside IPv4 (**tunnelling**) where needed. A large and growing share of traffic, often around half
in countries with strong mobile networks, now uses IPv6.

## Longest-prefix match

A router's forwarding table maps prefixes to output links. Prefixes can overlap: a table may have a
route for `198.51.0.0/16` and a more specific one for `198.51.100.0/24`. The rule is **longest-prefix
match**: among all entries that match the destination, use the one with the longest prefix, because
it is the most specific. A **default route** `0.0.0.0/0` matches everything and is used when nothing
else does.

:::example Forwarding by longest-prefix match
**Problem.** A router has the table below. Which interface does each of the destinations
`198.51.100.25`, `198.51.7.1`, `198.51.100.200` and `8.8.4.4` go to?

| Prefix | Interface |
|---|---|
| `198.51.0.0/16` | eth1 |
| `198.51.100.0/24` | eth2 |
| `198.51.100.128/25` | eth3 |
| `0.0.0.0/0` | eth0 (default, towards the ISP) |

**Plan.** For each destination, list the matching prefixes and take the longest.

**Solution.**

1. `198.51.100.25` matches the `/16` and the `/24`, but not the `/25` (its last byte is below 128):
   **eth2**.
2. `198.51.7.1` matches only the `/16` (and the default): **eth1**.
3. `198.51.100.200` matches the `/16`, `/24` and `/25`: **eth3**.
4. `8.8.4.4` matches only the default: **eth0**.

```python run
import ipaddress

table = [("198.51.0.0/16", "eth1"), ("198.51.100.0/24", "eth2"),
         ("198.51.100.128/25", "eth3"), ("0.0.0.0/0", "eth0")]
table = [(ipaddress.ip_network(p), iface) for p, iface in table]

def lookup(dst):
    addr = ipaddress.ip_address(dst)
    matches = [(net.prefixlen, iface, net) for net, iface in table if addr in net]
    length, iface, net = max(matches)          # the longest prefix wins
    return iface, net

for dst in ["198.51.100.25", "198.51.7.1", "198.51.100.200", "8.8.4.4"]:
    iface, net = lookup(dst)
    print(f"{dst:16s} -> {iface}  (matched {net})")
```

**Check.** The answers agree with the hand analysis. This linear scan is fine for four entries but
hopeless for a million at hundreds of millions of lookups a second. Real routers store prefixes in
a **trie** (a tree that branches on each bit, so a lookup takes at most 32 steps) or in special
memory called **TCAM**, which compares the address with every entry at once in a single clock cycle.
:::

## Routing algorithms

Routing is a graph problem. Routers are **nodes**, links are **edges**, and each edge has a
**cost**: perhaps 1 per hop, or inversely related to the link's speed, or set by the operator. The
goal is a **least-cost path** from each router to every destination. Two families of algorithms
compute it.

### Link state: everyone knows the whole map

In a **link-state** algorithm, every router floods a description of its own links and their costs
to every other router. Each router thus builds the same complete map, then runs **Dijkstra's
algorithm** to compute least-cost paths from itself to everyone. Dijkstra's algorithm grows a set of
nodes whose least cost is known, always adding the closest node not yet in the set and then
updating its neighbours' tentative costs. With a priority queue, it takes $O(E \log V)$ time.

The router only needs the **first hop** of each path to fill its forwarding table:

```python run
import heapq
import networkx as nx

edges = [("u", "v", 2), ("u", "x", 1), ("u", "w", 5), ("v", "x", 2), ("v", "w", 3),
         ("x", "w", 3), ("x", "y", 1), ("w", "y", 1), ("w", "z", 5), ("y", "z", 2)]
graph = {}
for a, b, c in edges:
    graph.setdefault(a, {})[b] = c
    graph.setdefault(b, {})[a] = c

def dijkstra(graph, source):
    dist = {source: 0}
    first_hop = {source: None}
    heap = [(0, source)]
    done = set()
    while heap:
        d, node = heapq.heappop(heap)
        if node in done:
            continue
        done.add(node)
        for nbr, cost in sorted(graph[node].items()):
            nd = d + cost
            if nd < dist.get(nbr, float("inf")):
                dist[nbr] = nd
                first_hop[nbr] = nbr if node == source else first_hop[node]
                heapq.heappush(heap, (nd, nbr))
    return dist, first_hop

dist, hop = dijkstra(graph, "u")
print("forwarding table of router u:")
for dest in sorted(dist):
    if dest != "u":
        print(f"  to {dest}: cost {dist[dest]}, send via {hop[dest]}")

G = nx.Graph()
G.add_weighted_edges_from(edges)
print("networkx agrees on costs:", dict(sorted(nx.single_source_dijkstra_path_length(G, "u").items())))
```

**OSPF** (Open Shortest Path First) and **IS-IS** are the link-state protocols used inside most
large networks. Their strengths: fast convergence after a change, and each router computing its
own table. Their weakness: every router must store and process the whole map, so large networks are
divided into **areas**.

### Distance vector: tell your neighbours what you know

In a **distance-vector** algorithm, no router sees the whole map. Each keeps a vector of its
current best-known cost to every destination, and periodically sends it to its neighbours. On
receiving its neighbours' vectors, a router updates its own with the **Bellman-Ford equation**:

$$ D_u(d) = \min_{v \in \text{neighbours}(u)} \big( c(u, v) + D_v(d) \big). $$

In words: my cost to $d$ is the best, over my neighbours, of the cost to reach that neighbour plus
the neighbour's own cost to $d$. The algorithm is distributed, iterative and asynchronous, and it
converges to the correct least costs. **RIP** is a simple distance-vector protocol.

Distance vector has a famous flaw. Good news travels fast, but bad news travels slowly:

```python run
INF = float("inf")

def dv_round(nodes, cost, D):
    """One synchronous round of Bellman-Ford: every node recomputes from its neighbours' old vectors."""
    return {u: {d: 0 if d == u else min(cost[u][v] + D[v][d] for v in cost[u]) for d in nodes}
            for u in nodes}

nodes = ["x", "y", "z"]
cost = {"x": {"y": 4, "z": 50}, "y": {"x": 4, "z": 1}, "z": {"x": 50, "y": 1}}
D = {u: {d: 0 if u == d else INF for d in nodes} for u in nodes}
while (new := dv_round(nodes, cost, D)) != D:
    D = new
print("converged: y->x =", D["y"]["x"], " z->x =", D["z"]["x"])

cost["x"]["y"] = cost["y"]["x"] = 60          # the x-y link gets much worse
rounds = 0
while (new := dv_round(nodes, cost, D)) != D:
    D, rounds = new, rounds + 1
    if rounds <= 5 or D["z"]["x"] >= 50:
        print(f"round {rounds:2d}: y->x = {D['y']['x']:3}, z->x = {D['z']['x']:3}")
    if rounds == 6:
        print("   ...")
print("rounds needed:", rounds)
```

When the link from y to x gets expensive, y still believes z can reach x for 5 (z's old route, which
actually went through y!), so y routes through z, and z through y: a **routing loop**. Each round
one of them raises its estimate by 2, so the costs creep up by about one per round, and it takes 47
rounds of this model to discover that z's direct link of cost 50 is best. If the link had failed entirely, they would count up for ever: the **count-to-infinity
problem**. Fixes such as **poisoned reverse** (tell a neighbour your cost is infinite if you route
through it) help in this case but not in general; RIP simply caps "infinity" at 16 hops.

| | Link state | Distance vector |
|---|---|---|
| What a router knows | the whole map | only its neighbours' vectors |
| Messages | flooded to all routers | sent to neighbours only |
| Computation | Dijkstra, at each router | Bellman-Ford, distributed |
| After a change | converges quickly | may loop, count to infinity |
| Examples | OSPF, IS-IS | RIP; BGP is a relative |

### Routing between networks: BGP

Neither algorithm can run across the whole internet: tens of thousands of autonomous systems will
not share their internal maps, and they choose routes by business policy, not by cost. Between
ASes, the internet uses **BGP** (Border Gateway Protocol), a **path-vector** protocol. Each AS
announces the prefixes it can reach together with the full list of ASes the route passes through,
the **AS path**. A router rejects any route whose AS path already contains its own AS, which avoids
loops without counting to infinity, and chooses among routes using local **policy** first (prefer
routes through paying customers over free peers, and peers over paid providers), then shorter AS
paths, then other tie-breakers. Inside an AS, a router picks between several exits with
**hot-potato routing**: hand the packet to another network at the nearest exit.

Because BGP trusts announcements, mistakes and attacks can redirect traffic: an AS that wrongly
announces someone else's prefix, especially a more specific one that wins by longest-prefix match,
can capture that traffic (a **BGP hijack**). Cryptographic origin validation (**RPKI**) is gradually
being deployed against this.

:::warning Common mistakes
1. **Confusing forwarding with routing.** Forwarding is the per-packet lookup in the data plane;
   routing computes the tables in the control plane.
2. **Picking the first matching prefix.** The rule is the **longest** matching prefix, whatever its
   position in the table.
3. **Counting usable hosts as $2^{32-x}$.** Subtract 2 for the network and broadcast addresses
   (except in special cases such as point-to-point `/31` links).
4. **Forgetting that every router recomputes the IPv4 checksum**, because the TTL changes.
5. **Thinking an address belongs to a host.** It belongs to an interface; routers have many.
6. **Assuming private addresses are reachable from outside.** `10.x`, `172.16-31.x` and `192.168.x`
   are not routed on the internet; NAT is what lets them reach it.
7. **Expecting BGP to find shortest paths.** It finds *policy-compliant* paths; the shortest is only
   one tie-breaker.
:::

:::quiz Quick check
- q: "How many addresses does `10.8.0.0/14` contain?"
  options: ["$2^{14}$ = 16,384", "$2^{18}$ = 262,144", "$2^{24}$", "14 × 256"]
  answer: B
  solution: |
    1. A /14 fixes the first 14 of the 32 bits.
    2. The remaining $32 - 14 = 18$ bits are free, giving $2^{18} = 262{,}144$ addresses.
    3. A uses the prefix length instead of the host bits. C is a /8. D has no meaning in CIDR.
- q: "A router's table has `10.0.0.0/8 → A`, `10.1.0.0/16 → B`, `10.1.2.0/24 → C`, and a default route to D. Where does `10.1.3.4` go?"
  options: ["A", "B", "C", "D"]
  answer: B
  solution: |
    1. `10.1.3.4` matches `10.0.0.0/8` (first byte 10) and `10.1.0.0/16` (first two bytes 10.1).
    2. It does not match `10.1.2.0/24`: its third byte is 3, not 2.
    3. The longest matching prefix is the /16, so it goes to **B**. The default (D) is only used when nothing else matches.
- q: "Which statements about distance-vector routing are true? Select all that apply."
  type: multi
  options: ["Each router knows the whole network map", "A router updates its costs from its neighbours' vectors with the Bellman-Ford equation", "Bad news, such as a link failure, can lead to count-to-infinity", "It is what OSPF uses"]
  answer: [B, C]
  solution: |
    1. A is false: that describes link state. A distance-vector router only knows its neighbours' vectors.
    2. B is true: $D_u(d) = \min_v (c(u,v) + D_v(d))$.
    3. C is true: routers can keep routing through each other, raising costs slowly.
    4. D is false: OSPF is a link-state protocol.
- q: "Why does a router have to recompute the IPv4 header checksum on every packet?"
  options: ["Because the destination address changes", "Because it decrements the TTL, which is part of the header", "Because the payload changes", "It does not; only the destination checks it"]
  answer: B
  solution: |
    1. The IPv4 checksum covers only the header.
    2. Every router decrements the TTL field, so the header changes, and so must its checksum.
    3. The destination address does not change (A), except at NAT boxes. The payload (C) is not covered by the IP checksum. D is false: routers check and recompute it. (IPv6 dropped the header checksum partly to avoid this work.)
:::

## Exercises

:::exercise [easy] Addresses as integers
Write `ip_to_int(ip)` that turns a dotted-quad IPv4 address into a 32-bit integer, and
`int_to_ip(n)` that does the reverse, without using the `ipaddress` module.

```python starter
def ip_to_int(ip):
    pass

def int_to_ip(n):
    pass
```

```python tests
assert ip_to_int("0.0.0.1") == 1
assert ip_to_int("192.0.2.10") == 0xC000020A
assert ip_to_int("255.255.255.255") == 2**32 - 1
assert int_to_ip(0xC000020A) == "192.0.2.10"
assert int_to_ip(0) == "0.0.0.0"
for ip in ["10.1.2.3", "172.16.0.1", "203.0.113.255"]:
    assert int_to_ip(ip_to_int(ip)) == ip
```

:::solution
```python
def ip_to_int(ip):
    n = 0
    for part in ip.split("."):
        n = (n << 8) | int(part)
    return n

def int_to_ip(n):
    return ".".join(str((n >> shift) & 0xFF) for shift in (24, 16, 8, 0))
```
Each byte shifts the number left by 8 bits and fills in the new low byte, exactly like reading a
base-256 number. Going back, shift right and mask with `0xFF` to pick out each byte. Treating
addresses as integers is what makes prefix tests a single AND operation.
:::
:::

:::exercise [easy] Inside a prefix?
Write `in_prefix(ip, cidr)` that returns `True` if `ip` lies in the block `cidr` (such as
`"192.0.2.0/24"`), using integer masks rather than the `ipaddress` module. The prefix length can be
anything from 0 to 32.

```python starter
def ip_to_int(ip):
    n = 0
    for part in ip.split("."):
        n = (n << 8) | int(part)
    return n

def in_prefix(ip, cidr):
    pass
```

```python tests
assert in_prefix("192.0.2.77", "192.0.2.0/24")
assert not in_prefix("192.0.3.1", "192.0.2.0/24")
assert in_prefix("198.51.100.200", "198.51.100.128/25")
assert not in_prefix("198.51.100.25", "198.51.100.128/25")
assert in_prefix("8.8.8.8", "0.0.0.0/0"), "/0 matches everything"
assert in_prefix("10.0.0.5", "10.0.0.5/32") and not in_prefix("10.0.0.6", "10.0.0.5/32")
```

:::hint
The mask for length `x` is `x` one-bits followed by `32 - x` zero-bits:
`(0xFFFFFFFF << (32 - x)) & 0xFFFFFFFF`. Compare `ip & mask` with `network & mask`.
:::

:::solution
```python
def ip_to_int(ip):
    n = 0
    for part in ip.split("."):
        n = (n << 8) | int(part)
    return n

def in_prefix(ip, cidr):
    net, length = cidr.split("/")
    length = int(length)
    mask = (0xFFFFFFFF << (32 - length)) & 0xFFFFFFFF
    return ip_to_int(ip) & mask == ip_to_int(net) & mask
```
For `/0` the shift is 32, giving a mask of 0, so every address matches, which is exactly the
default route. Masking the network side too makes the function forgiving of a prefix written with
host bits set, such as `192.0.2.5/24`.
:::
:::

:::exercise [medium] A longest-prefix-match table
Write a class `ForwardingTable` with `add(cidr, interface)` and `lookup(ip)`, which returns the
interface of the longest matching prefix, or `None` if nothing matches. Do it without the
`ipaddress` module. (A faster structure is a stretch goal; a correct one is the goal.)

```python starter
class ForwardingTable:
    def __init__(self):
        pass

    def add(self, cidr, interface):
        pass

    def lookup(self, ip):
        pass
```

```python tests
t = ForwardingTable()
t.add("198.51.0.0/16", "eth1")
t.add("198.51.100.128/25", "eth3")
t.add("198.51.100.0/24", "eth2")
assert t.lookup("198.51.100.25") == "eth2"
assert t.lookup("198.51.7.1") == "eth1"
assert t.lookup("198.51.100.200") == "eth3", "order of insertion must not matter"
assert t.lookup("8.8.4.4") is None
t.add("0.0.0.0/0", "eth0")
assert t.lookup("8.8.4.4") == "eth0"
t.add("198.51.100.0/24", "eth9")
assert t.lookup("198.51.100.25") == "eth9", "adding the same prefix again replaces it"
```

:::hint
Store entries in a dict keyed by `(network_int, length)`. To look up, try lengths from 32 down to 0:
mask the address and see whether `(masked, length)` is in the dict. The first hit is the longest
match. This needs at most 33 dictionary lookups whatever the table size.
:::

:::solution
```python
class ForwardingTable:
    def __init__(self):
        self.routes = {}

    @staticmethod
    def to_int(ip):
        n = 0
        for part in ip.split("."):
            n = (n << 8) | int(part)
        return n

    @staticmethod
    def mask(length):
        return (0xFFFFFFFF << (32 - length)) & 0xFFFFFFFF

    def add(self, cidr, interface):
        net, length = cidr.split("/")
        length = int(length)
        self.routes[(self.to_int(net) & self.mask(length), length)] = interface

    def lookup(self, ip):
        addr = self.to_int(ip)
        for length in range(32, -1, -1):
            key = (addr & self.mask(length), length)
            if key in self.routes:
                return self.routes[key]
        return None
```
Searching from the longest length downwards means the first match is automatically the most
specific, and each step is a hash lookup, so the cost is at most 33 steps regardless of the number
of routes. Real routers refine this idea: they skip lengths that have no prefixes, or use a trie or
TCAM, but the principle is the same.
:::
:::

:::exercise [medium] What a router does to a header
Write `forward(header)` that takes a 20-byte IPv4 header (bytes), checks its checksum, decrements
the TTL and returns the new header with a correct checksum. Raise `ValueError("bad checksum")` if
the checksum is wrong, and `ValueError("ttl expired")` if the TTL is 1 or 0 (the packet must be
dropped instead of forwarded).

```python starter
import struct

def checksum(data):
    total = 0
    for i in range(0, len(data), 2):
        total += (data[i] << 8) | data[i + 1]
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF

def forward(header):
    pass
```

```python tests
import struct
def make(ttl):
    h = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 52, 7, 0x4000, ttl, 6, 0,
                    bytes([192, 0, 2, 10]), bytes([203, 0, 113, 7]))
    return h[:10] + struct.pack("!H", checksum(h)) + h[12:]

h = make(64)
f = forward(h)
assert f[8] == 63, "TTL must go down by one"
assert checksum(f) == 0, "the new checksum must be valid"
assert f[:8] == h[:8] and f[9:10] == h[9:10] and f[12:] == h[12:], "nothing else changes"
assert forward(forward(f))[8] == 61
for ttl in (1, 0):
    try:
        forward(make(ttl))
    except ValueError as e:
        assert "ttl" in str(e)
    else:
        raise AssertionError("TTL 1 must not be forwarded")
broken = h[:15] + bytes([h[15] ^ 1]) + h[16:]
try:
    forward(broken)
except ValueError as e:
    assert "checksum" in str(e)
else:
    raise AssertionError("a corrupted header must be rejected")
```

:::hint
A valid header has `checksum(header) == 0`. To update, set the checksum field (bytes 10 and 11) to
zero, change byte 8, recompute, and put the result back.
:::

:::solution
```python
import struct

def checksum(data):
    total = 0
    for i in range(0, len(data), 2):
        total += (data[i] << 8) | data[i + 1]
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF

def forward(header):
    if checksum(header) != 0:
        raise ValueError("bad checksum")
    ttl = header[8]
    if ttl <= 1:
        raise ValueError("ttl expired")
    h = bytearray(header)
    h[8] = ttl - 1
    h[10:12] = b"\x00\x00"
    h[10:12] = struct.pack("!H", checksum(bytes(h)))
    return bytes(h)
```
A router whose packet's TTL would reach zero drops it and sends an ICMP "time exceeded" message
back to the source; that is the reply `traceroute` listens for. Real routers do not recompute the
whole sum: because only one 16-bit word changed, they adjust the old checksum **incrementally** in a
couple of operations (a technique described in the standards), which matters at a hundred million
packets per second.
:::
:::

:::exercise [hard] Distance vector to convergence
Write `distance_vector(cost)` where `cost` maps each node to a dict of its neighbours and link
costs (symmetric). Start with every node knowing only itself (distance 0, everything else infinite),
then run **synchronous** rounds: in each round every node recomputes its whole vector from its
neighbours' vectors of the previous round, using the Bellman-Ford equation. Stop when a round
changes nothing. Return `(D, rounds)`, where `D[u][d]` is the final cost and `rounds` is the number
of rounds that changed something.

```python starter
INF = float("inf")

def distance_vector(cost):
    pass
```

```python tests
cost = {"x": {"y": 4, "z": 50}, "y": {"x": 4, "z": 1}, "z": {"x": 50, "y": 1}}
D, rounds = distance_vector(cost)
assert D["x"] == {"x": 0, "y": 4, "z": 5} and D["z"]["x"] == 5
assert rounds == 2, rounds
line = {"a": {"b": 1}, "b": {"a": 1, "c": 1}, "c": {"b": 1, "d": 1}, "d": {"c": 1}}
D, rounds = distance_vector(line)
assert D["a"]["d"] == 3 and D["d"]["a"] == 3
assert rounds == 3, "information travels one hop per round along a line of 4 nodes"
D, rounds = distance_vector({"solo": {}})
assert D == {"solo": {"solo": 0}} and rounds == 0
```

:::hint
Collect all node names once. In each round build a completely new dict from the *old* `D`, so
that every node uses the previous round's vectors (that is what "synchronous" means). The `min` over
an empty set of neighbours should be infinity: `min(..., default=INF)`.
:::

:::solution
```python
INF = float("inf")

def distance_vector(cost):
    nodes = list(cost)
    D = {u: {d: 0 if u == d else INF for d in nodes} for u in nodes}
    rounds = 0
    while True:
        new = {u: {d: 0 if u == d else min((c + D[v][d] for v, c in cost[u].items()), default=INF)
                   for d in nodes}
               for u in nodes}
        if new == D:
            return D, rounds
        D, rounds = new, rounds + 1
```
In the line of four routers, round 1 teaches each node its neighbours, round 2 the nodes two hops
away and round 3 the far end: distance vector converges in as many rounds as the longest least-cost
path has hops, when costs only go down. Try changing a cost **up** after convergence (as in the
lesson) to see how much slower bad news is.
:::
:::

:::exercise [hard] A forwarding table from Dijkstra
Write `forwarding_table(graph, source)` that runs Dijkstra's algorithm from `source` on a graph
given as `{node: {neighbour: cost}}` and returns a dict mapping each **other reachable** node to a
pair `(cost, next_hop)`, where `next_hop` is the neighbour of `source` that starts the least-cost
path. You may assume least-cost paths are unique. Use `heapq`.

```python starter
import heapq

def forwarding_table(graph, source):
    pass
```

```python tests
edges = [("u", "v", 2), ("u", "x", 1), ("u", "w", 5), ("v", "x", 2), ("v", "w", 3),
         ("x", "w", 3), ("x", "y", 1), ("w", "y", 1), ("w", "z", 5), ("y", "z", 2)]
g = {}
for a, b, c in edges:
    g.setdefault(a, {})[b] = c
    g.setdefault(b, {})[a] = c
t = forwarding_table(g, "u")
assert t == {"v": (2, "v"), "x": (1, "x"), "y": (2, "x"), "w": (3, "x"), "z": (4, "x")}, t
t = forwarding_table(g, "z")
assert t["u"] == (4, "y") and t["w"] == (3, "y")
g2 = {"a": {"b": 1}, "b": {"a": 1}, "c": {}}
assert forwarding_table(g2, "a") == {"b": (1, "b")}, "unreachable nodes are left out"
```

:::hint
Keep `dist` and `hop` dicts. When you relax an edge from `node` to `nbr`, the next hop of `nbr` is
`nbr` itself if `node` is the source, and otherwise `hop[node]`, inherited from the node you came
through.
:::

:::solution
```python
import heapq

def forwarding_table(graph, source):
    dist = {source: 0}
    hop = {}
    heap = [(0, source)]
    done = set()
    while heap:
        d, node = heapq.heappop(heap)
        if node in done:
            continue
        done.add(node)
        for nbr, c in graph.get(node, {}).items():
            nd = d + c
            if nd < dist.get(nbr, float("inf")):
                dist[nbr] = nd
                hop[nbr] = nbr if node == source else hop[node]
                heapq.heappush(heap, (nd, nbr))
    return {n: (dist[n], hop[n]) for n in done if n != source}
```
Every node on a least-cost path inherits the first hop of its predecessor, so one pass of Dijkstra
gives the whole forwarding table. Entries that become stale in the heap are skipped with the `done`
set (the "lazy deletion" trick), which is simpler than decreasing keys. This is, in essence, what an
OSPF router does each time its map changes.
:::
:::

:::summary
- The network layer **forwards** (per packet, data plane) and **routes** (computes tables, control plane); SDN moves routing to a central controller.
- The **IPv4 header** carries addresses, a **TTL** that every router decrements, a **protocol** number, fragmentation fields and a header **checksum** that every router recomputes. **ICMP** reports errors; `traceroute` uses TTL expiry.
- Addresses belong to interfaces and are allocated in **CIDR** prefixes `a.b.c.d/x`; a subnet's lowest and highest addresses are reserved. **DHCP** hands out addresses; **NAT** shares one public address among many private ones; **IPv6** has 128-bit addresses and a simpler header.
- Routers forward by **longest-prefix match**, with a default route `0.0.0.0/0`.
- **Link-state** routing (OSPF, IS-IS) floods the map and runs **Dijkstra** at each router; **distance-vector** routing (RIP) iterates **Bellman-Ford** among neighbours and can suffer **count-to-infinity**.
- Between autonomous systems, **BGP** is a **path-vector** protocol driven by business **policy**; trusting announcements makes **hijacks** possible.
:::
