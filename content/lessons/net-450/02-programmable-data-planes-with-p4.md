---
title: "Programmable data planes with P4"
minutes: 115
objectives:
  - "Describe the protocol-independent switch architecture: programmable parser, match-action stages, metadata and deparser, and the constraints that keep it at line rate"
  - "Read and write simple P4 programs, and model their behaviour (parsing, exact, longest-prefix and ternary matches, actions) in Python"
  - "Explain stateful data-plane processing with registers, and why each register can be touched only once per packet"
  - "Implement in-network load balancing with hashing and Maglev-style consistent lookup tables"
  - "Reason about how tables are mapped onto pipeline stages"
---

Around 2011 datacenter operators asked for a new tunnelling header, VXLAN, so that customers'
virtual networks could span many racks. The header took a page to describe. Getting switches that
could parse it took years: on a conventional switch, a new header means a new switch chip, and a
new chip means a multi-year design cycle at a vendor who must first be persuaded that enough
customers want it. OpenFlow did not help, because OpenFlow could match only on the fixed list of
fields the chip already understood. On a programmable switch the same change is an edit to a
program, recompiled and reloaded, with no loss of speed. The chips became *programmable*, and the
language used to program them is **P4**. This lesson shows what such a chip looks like inside, how a P4 program
maps onto it, what it can and cannot do at line rate, and how people use it to build things such
as load balancers that serve millions of connections from inside a switch.

## From fixed function to protocol independence

A traditional switch chip is a **fixed-function pipeline**: a parser that knows Ethernet, VLAN,
IPv4, IPv6, TCP and UDP, followed by a fixed sequence of tables (MAC learning, IP routing, ACLs),
each with a fixed size. It is fast and cheap because everything is hard-wired. It is also
inflexible: you cannot add a header, reorder tables, or trade routing-table space for ACL space.

The **RMT** design ("Forwarding Metamorphosis: Fast Programmable Match-Action Processing in
Hardware for SDN", Bosshart et al., SIGCOMM 2013) showed that a switch could be made programmable
with little loss of speed or area. Its abstract model, now usually called **PISA**
(protocol-independent switch architecture), has three parts:

```text
 packet bytes
     |
 [ programmable PARSER ]   state machine: extract headers into a "packet header vector"
     |
 [ stage 1 ] -> [ stage 2 ] -> ... -> [ stage N ]    match-action stages
     each stage:  match tables (SRAM for exact, TCAM for ternary)
                  + simple ALUs that execute the chosen action
                  + stateful memory (registers, counters, meters)
     |
 [ DEPARSER ]   write the (possibly modified) headers back in front of the payload
     |
 packet bytes out
```

* The **parser** is a finite state machine. Each state extracts a header and chooses the next
  state from a field (for example, the EtherType 0x0800 leads to IPv4). Its output is the
  **packet header vector (PHV)**: a fixed set of registers holding the parsed fields plus
  **metadata** (data that travels with the packet but is not part of it, such as the input port
  or a computed hash).
* Each **match-action stage** looks up one or more tables using fields of the PHV as the key, and
  runs the **action** of the matching entry: simple operations (add, subtract, bit operations,
  copy) on PHV fields, all in parallel, in a fixed number of clock cycles.
* The **deparser** serialises the valid headers back into bytes.

The pipeline is a production line: a new packet enters every clock cycle, and each stage works on a
different packet. That is how a chip with a clock near 1 GHz handles about a billion packets per
second per pipeline. The price is a set of hard constraints that every P4 programmer learns:

| Constraint | Why |
|---|---|
| A fixed number of stages (around a dozen to twenty) | each stage is physical hardware |
| No loops in the match-action pipeline | a packet visits each stage once, in order |
| A bounded amount of work per stage | the ALUs must finish within the stage's cycles |
| Each stateful memory belongs to one stage and is touched once per packet | the next packet arrives one cycle later |
| Tables have fixed sizes, split among a fixed pool of SRAM and TCAM | memory is on-chip |

Software data planes (the kernel's eBPF and XDP hooks, user-space packet processing with DPDK) and
programmable network cards relax some of these limits at lower throughput. The P4 model fits them
too, which is part of its appeal.

## A tour of P4

**P4** ("P4: Programming Protocol-Independent Packet Processors", Bosshart et al., ACM SIGCOMM
Computer Communication Review 2014; the current version of the language is P4-16) describes
exactly the three parts above. Here is a minimal IPv4 router for the widely used **v1model**
architecture, the one implemented by the open-source software switch **BMv2** (`simple_switch`):

```p4
#include <core.p4>
#include <v1model.p4>

header ethernet_t { bit<48> dstAddr; bit<48> srcAddr; bit<16> etherType; }
header ipv4_t {
    bit<4> version; bit<4> ihl; bit<8> diffserv; bit<16> totalLen;
    bit<16> identification; bit<3> flags; bit<13> fragOffset;
    bit<8> ttl; bit<8> protocol; bit<16> hdrChecksum;
    bit<32> srcAddr; bit<32> dstAddr;
}
struct headers_t  { ethernet_t ethernet; ipv4_t ipv4; }
struct metadata_t { }

parser MyParser(packet_in pkt, out headers_t hdr,
                inout metadata_t meta, inout standard_metadata_t std) {
    state start {
        pkt.extract(hdr.ethernet);
        transition select(hdr.ethernet.etherType) {
            0x0800: parse_ipv4;
            default: accept;
        }
    }
    state parse_ipv4 { pkt.extract(hdr.ipv4); transition accept; }
}

control MyIngress(inout headers_t hdr, inout metadata_t meta,
                  inout standard_metadata_t std) {
    action drop() { mark_to_drop(std); }
    action forward(bit<48> nextHopMac, bit<9> port) {
        hdr.ethernet.srcAddr = hdr.ethernet.dstAddr;   // our own MAC on that port, simplified
        hdr.ethernet.dstAddr = nextHopMac;
        std.egress_spec = port;
        hdr.ipv4.ttl = hdr.ipv4.ttl - 1;
    }
    table ipv4_lpm {
        key = { hdr.ipv4.dstAddr: lpm; }
        actions = { forward; drop; }
        size = 1024;
        default_action = drop();
    }
    apply {
        if (hdr.ipv4.isValid() && hdr.ipv4.ttl > 1) { ipv4_lpm.apply(); }
        else { drop(); }
    }
}

control MyDeparser(packet_out pkt, in headers_t hdr) {
    apply { pkt.emit(hdr.ethernet); pkt.emit(hdr.ipv4); }   // emits only valid headers
}
// The checksum controls, the egress control and the line that wires the
// blocks into V1Switch(...) main are omitted here.
```

Points to notice:

* **Headers** are typed bit fields; a header is **valid** only once extracted (or explicitly set
  valid), and the deparser emits only valid headers. Adding a tunnel header is `setValid()` plus
  filling its fields.
* A **table** declares its **key** (fields and a **match kind**: `exact`, `lpm` or `ternary`), the
  **actions** its entries may call, its size and a **default action** for a miss.
* The program declares tables but no entries. The **control plane** fills the tables at run time,
  through **P4Runtime**, a gRPC API that is the natural successor to OpenFlow's flow-mods. An entry
  names a key, an action, and the action's parameters (here `nextHopMac` and `port`).
* `apply` blocks contain straight-line code and `if`s, but no loops.

The compiler, **p4c**, maps the program onto a target: BMv2 for testing, a hardware chip, or a
network card. The same program can be tested on BMv2 with a packet-test framework (PTF) before it is
loaded on hardware.

## A PISA pipeline in Python

The fastest way to understand the model is to build it. The code below parses real Ethernet and
IPv4 bytes, runs a longest-prefix-match table and a ternary ACL table, applies the actions, and
deparses, recomputing the IPv4 header checksum.

```python run
import struct, ipaddress

def checksum16(data):
    """Internet checksum: one's-complement sum of 16-bit words, complemented."""
    s = sum(struct.unpack(f"!{len(data)//2}H", data))
    while s >> 16:
        s = (s & 0xFFFF) + (s >> 16)
    return ~s & 0xFFFF

def make_packet(dst_ip, dport, ttl=64):
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 40, 1, 0, ttl, 6, 0,
                     ipaddress.ip_address("192.168.1.10").packed,
                     ipaddress.ip_address(dst_ip).packed)
    ip = ip[:10] + struct.pack("!H", checksum16(ip)) + ip[12:]
    tcp = struct.pack("!HHIIBBHHH", 40000, dport, 0, 0, 0x50, 0x02, 65535, 0, 0)
    eth = bytes.fromhex("020000000001" "020000000002") + struct.pack("!H", 0x0800)
    return eth + ip + tcp

# ---- parser: bytes -> header dict (the PHV) ----
def parse(pkt):
    hdr = {"eth": dict(zip(("dst", "src", "type"), struct.unpack("!6s6sH", pkt[:14])))}
    rest = pkt[14:]
    if hdr["eth"]["type"] == 0x0800:
        f = struct.unpack("!BBHHHBBH4s4s", rest[:20])
        hdr["ipv4"] = dict(zip(("ver_ihl", "tos", "len", "id", "frag", "ttl", "proto",
                                "csum", "src", "dst"), f))
        rest = rest[20:]
        if hdr["ipv4"]["proto"] == 6:
            hdr["tcp"] = dict(zip(("sport", "dport"), struct.unpack("!HH", rest[:4])))
            hdr["tcp"]["raw"] = rest[:20]
            rest = rest[20:]
    return hdr, rest

# ---- tables ----
lpm_table = [  # (prefix, action, params)
    (ipaddress.ip_network("10.0.0.0/8"),  "forward", (bytes.fromhex("0a0000000001"), 1)),
    (ipaddress.ip_network("10.1.0.0/16"), "forward", (bytes.fromhex("0a0000000002"), 2)),
]
acl_table = [  # (priority, value, mask) on the TCP destination port
    (10, 22, 0xFFFF),          # exactly port 22: drop
    (5, 0x0000, 0xFC00),       # ports 0..1023 (top six bits zero): count as "privileged"
]

def ingress(hdr, meta):
    if "ipv4" not in hdr or hdr["ipv4"]["ttl"] <= 1:
        meta["drop"] = True; return
    dst = ipaddress.ip_address(hdr["ipv4"]["dst"])
    matches = [e for e in lpm_table if dst in e[0]]
    if not matches:
        meta["drop"] = True; return
    net, action, (mac, port) = max(matches, key=lambda e: e[0].prefixlen)  # longest prefix
    hdr["eth"]["src"], hdr["eth"]["dst"] = hdr["eth"]["dst"], mac
    hdr["ipv4"]["ttl"] -= 1
    meta["port"] = port
    if "tcp" in hdr:
        hits = [e for e in acl_table if hdr["tcp"]["dport"] & e[2] == e[1] & e[2]]
        if hits:
            prio, value, mask = max(hits)                    # highest priority
            meta["acl"] = "drop" if prio == 10 else "privileged"
            if prio == 10:
                meta["drop"] = True

def deparse(hdr, payload):
    out = struct.pack("!6s6sH", hdr["eth"]["dst"], hdr["eth"]["src"], hdr["eth"]["type"])
    if "ipv4" in hdr:
        i = hdr["ipv4"]
        ip = struct.pack("!BBHHHBBH4s4s", i["ver_ihl"], i["tos"], i["len"], i["id"], i["frag"],
                         i["ttl"], i["proto"], 0, i["src"], i["dst"])
        ip = ip[:10] + struct.pack("!H", checksum16(ip)) + ip[12:]  # recompute checksum
        out += ip
    if "tcp" in hdr:
        out += hdr["tcp"]["raw"]
    return out + payload

for dst, dport in [("10.1.2.3", 80), ("10.9.9.9", 443), ("10.1.2.3", 22), ("172.16.0.1", 80)]:
    hdr, payload = parse(make_packet(dst, dport))
    meta = {}
    ingress(hdr, meta)
    if meta.get("drop"):
        print(f"{dst}:{dport:<4} dropped   acl={meta.get('acl')}")
        continue
    out = deparse(hdr, payload)
    ok = checksum16(out[14:34]) == 0          # a correct header sums to 0xFFFF, so this is 0
    print(f"{dst}:{dport:<4} -> port {meta['port']}  ttl {hdr['ipv4']['ttl']}  "
          f"acl={meta.get('acl')}  checksum ok: {ok}")
```

The three **match kinds** correspond to different hardware:

| Match kind | Rule | Typical memory | Python model above |
|---|---|---|---|
| `exact` | key equals the entry's value | SRAM hash table (millions of entries possible) | a dict lookup |
| `lpm` | entry is a prefix; longest matching prefix wins | TCAM, or algorithmic tries in SRAM | `max` over matches by prefix length |
| `ternary` | `key & mask == value & mask`; highest priority wins | TCAM (thousands to tens of thousands of entries) | the ACL table |

A ternary entry can express ranges only as unions of aligned blocks: the "privileged ports"
entry above works because 0 to 1023 is exactly the block whose top six bits are zero. A range such
as 1000 to 2000 needs several entries (this "range expansion" can cost up to about $2w$ entries
for a $w$-bit field), one reason TCAM space disappears faster than expected.

:::example Tracing one packet through the pipeline
**Problem.** A packet to 10.1.2.3, TCP port 80, TTL 64 enters the pipeline above. Trace it and
predict the output line before running the code.

**Plan.** Follow the three blocks: parser, ingress tables in order, deparser.

**Solution.**

1. *Parser.* EtherType is 0x0800, so the parser goes to the IPv4 state; protocol 6 leads to TCP.
   The PHV now holds Ethernet, IPv4 and TCP headers.
2. *LPM table.* Both 10.0.0.0/8 and 10.1.0.0/16 contain 10.1.2.3. The /16 is longer, so its
   action runs: next-hop MAC `0a:00:00:00:00:02`, port 2.
3. *Action.* The Ethernet addresses are rewritten and the TTL becomes 63.
4. *ACL table.* Port 80 is 0x0050. The first entry needs exactly 22: no. The second needs the top
   six bits of the port to be zero: 0x0050 & 0xFC00 = 0, so it matches, and the packet is marked
   "privileged" but not dropped.
5. *Deparser.* The IPv4 header changed (TTL), so its checksum is recomputed; the check
   `checksum16(header) == 0` confirms it is valid.

**Check.** The program prints `10.1.2.3:80   -> port 2  ttl 63  acl=privileged  checksum ok: True`.
:::

## State in the data plane: registers and their limits

Tables are written by the control plane and only *read* by packets. For a data plane to remember
anything (a counter per flow, the last time a flow was seen, a queue estimate) it needs **stateful
memory** that packets read *and write*: in P4, **registers** (arrays of values indexed by a
number, often a hash of some fields), **counters** and **meters** (rate limiters).

Because a new packet arrives every cycle, a register array lives in one stage, and each packet may
perform one **read-modify-write** on it, executed atomically by a small ALU. You cannot read a
register in stage 3 and write it back in stage 7: the next packets would read stale values in
between. The paper "Packet Transactions: High-Level Programming for Line-Rate Switches"
(Sivaraman et al., SIGCOMM 2016) made this precise: it compiles a high-level "transaction" per
packet into the chip's atomic units, and rejects programs whose state updates do not fit.

**Flowlet switching** is a good example of what fits. Packets of a TCP flow come in bursts, called
**flowlets**, separated by gaps. If the gap is longer than the difference in delay between two
paths, the next burst can take a *different* path without arriving before the previous burst, so
there is no reordering. A switch can implement this with two register arrays indexed by a hash of
the five-tuple: the time the flow was last seen, and the path it is currently on.

```python run
import random, zlib

N = 1024
last_seen = [float("-inf")] * N   # register array 1
path_reg = [0] * N             # register array 2
GAP = 0.000_5                  # 500 microseconds
PATHS = 4

def on_packet(five_tuple, now, rng):
    idx = zlib.crc32(repr(five_tuple).encode()) % N   # hash unit
    # one atomic read-modify-write per register array:
    new_flowlet = now - last_seen[idx] > GAP
    last_seen[idx] = now
    if new_flowlet:
        path_reg[idx] = rng.randrange(PATHS)      # e.g. least-loaded path in CONGA
    return path_reg[idx], new_flowlet

rng = random.Random(7)
flow = ("10.0.0.1", "10.0.1.9", 6, 40000, 80)
t = 0.0
for burst in range(4):
    for i in range(3):                              # three back-to-back packets
        t += 0.000_01
        p, new = on_packet(flow, t, rng)
        print(f"t={t*1e3:7.3f} ms  path {p}  {'<- new flowlet' if new else ''}")
    t += 0.002                                      # a 2 ms pause between bursts
```

Each burst may switch path, but packets within a burst stay together. This is the mechanism behind
"CONGA: Distributed Congestion-Aware Load Balancing for Datacenters" (Alizadeh et al., SIGCOMM
2014) and "Let It Flow: Resilient Asymmetric Load Balancing with Flowlet Switching" (Vanini et al.,
NSDI 2017), which you will meet again in lesson 3. Notice the hash collisions: two flows that hash
to the same index share state. Data-plane designers accept small, quantified errors from
collisions in exchange for line-rate speed, and sketches (lesson 5) are built on the same
trade-off.

## In-network load balancing

A **layer-4 load balancer** gives a service one public **virtual IP (VIP)** and spreads its
connections over many servers with **direct IPs (DIPs)**. Every packet of a connection must reach
the same DIP, even when servers are added or removed, or the connection breaks. Software load
balancers do this on many servers ("Ananta: Cloud Scale Load Balancing", Patel et al., SIGCOMM
2013; "Maglev: A Fast and Reliable Software Network Load Balancer", Eisenbud et al., NSDI 2016).
"SilkRoad: Making Stateful Layer-4 Load Balancing Fast and Cheap Using Switching ASICs" (Miao et
al., SIGCOMM 2017) showed that a single programmable switch can hold the state for some ten million
connections and do the same job at terabits per second.

The core is a hash from the connection's five-tuple to a DIP. Plain `hash % N` is disastrous when
$N$ changes: almost every connection moves. You met consistent hashing in net-350; **Maglev
hashing** is a variant designed for a fixed-size *lookup table*, exactly what a switch can hold.
Each backend $i$ gets a pseudo-random permutation of the table slots, defined by an `offset` and a
`skip` (with the table size $M$ prime, every skip from 1 to $M-1$ visits every slot):

$$\text{permutation}_i[j] = (\text{offset}_i + j \cdot \text{skip}_i) \bmod M .$$

Backends take turns claiming their next preferred slot that is still empty until the table is
full. Turn-taking makes the table almost perfectly balanced, and because each backend's
preferences do not depend on the others, removing one backend mostly reassigns only *its* slots.

```python run
import hashlib
from collections import Counter

def h(s, salt):
    return int.from_bytes(hashlib.sha256((salt + s).encode()).digest()[:8], "big")

def maglev_table(backends, M=251):            # M prime, and much larger than len(backends)
    prefs = [(h(b, "offset") % M, h(b, "skip") % (M - 1) + 1) for b in backends]
    table, nxt, filled = [None] * M, [0] * len(backends), 0
    while True:
        for i, (off, skip) in enumerate(prefs):
            c = (off + nxt[i] * skip) % M
            while table[c] is not None:         # skip slots other backends already took
                nxt[i] += 1
                c = (off + nxt[i] * skip) % M
            table[c] = backends[i]
            nxt[i] += 1
            filled += 1
            if filled == M:
                return table

dips = [f"10.1.0.{i}" for i in range(1, 8)]
t1 = maglev_table(dips)
t2 = maglev_table([d for d in dips if d != "10.1.0.3"])      # one server fails
print("slots per backend:", sorted(Counter(t1).values()))

conns = [f"conn{i}" for i in range(20_000)]
maglev_moved = sum(t1[h(c, "flow") % 251] != t2[h(c, "flow") % 251] for c in conns)
modn_moved = sum(dips[h(c, "flow") % 7] != [d for d in dips if d != "10.1.0.3"][h(c, "flow") % 6]
                 for c in conns)
print(f"connections remapped, mod-N hashing: {modn_moved/len(conns):.1%}")
print(f"connections remapped, Maglev table:  {maglev_moved/len(conns):.1%}"
      f"  (the failed server held about {1/7:.1%})")
```

With mod-N about six connections in seven move; with the Maglev table, roughly the failed
server's seventh plus a few per cent of disruption elsewhere. Maglev accepts that small extra
disruption in exchange for near-perfect balance, and SilkRoad removes even that for existing
connections by keeping a **connection table**: an exact-match table from five-tuple to DIP that is
consulted first, so that only *new* connections use the hash. Learning new connections in the data
plane, at line rate, while the control plane installs entries more slowly, is the hard part of
that paper.

:::example Sizing a connection table
**Problem.** A switch-based load balancer must pin 10 million concurrent connections. An IPv6
five-tuple is 37 bytes, and a DIP is 16 bytes. How much exact-match memory does a naive connection
table need, and how can it be shrunk?

**Plan.** Multiply entries by entry size, then replace large fields by small ones.

**Solution.**

1. Naive entry: 37 + 16 = 53 bytes; $10^7 \times 53$ bytes $= 530$ MB. Switch chips have on the
   order of tens of megabytes of SRAM in total. It does not fit.
2. Store a short **digest** (a hash, say 16 bits) of the five-tuple instead of the full key, in
   a hash table indexed by another hash. Rare digest collisions send a connection to the wrong
   entry; they can be detected and handled in software.
3. Store a **version number** of the DIP pool (6 bits, say) instead of the DIP: the packet looks
   up the pool version its connection started under, then hashes into that version's table.
4. Now an entry is about 16 + 6 = 22 bits, 3 bytes: about 30 MB for $10^7$ connections, which is
   within reach.

**Check.** The two tricks (digests instead of keys, versions instead of values) are the ones
SilkRoad uses; both trade a small, controlled error rate for a factor of more than 15 in memory.
:::

Many other systems now run inside the network: caches for hot keys ("NetCache: Balancing Key-Value
Stores with Fast In-Network Caching", Jin et al., SOSP 2017), coordination ("NetChain: Scale-Free
Sub-RTT Coordination", Jin et al., NSDI 2018), aggregation of gradients for machine learning
("Scaling Distributed Machine Learning with In-Network Aggregation", Sapio et al., NSDI 2021) and
**in-band network telemetry**, where switches write queue lengths and timestamps into the packets
themselves (lesson 5).

## Fitting a program onto the pipeline

The P4 compiler must place each table in a stage. Two tables can share a stage only if neither
depends on the other. The main kinds of **dependency** are:

* **Match dependency**: table B's key reads a field that table A's action writes. B must be in a
  *later* stage, because A's result exists only after A's stage.
* **Action dependency**: A and B's actions write the same field, and only one should win. B goes
  later.
* **Control (successor) dependency**: whether B runs depends on A's result. Chips can often run B
  speculatively in the same stage and discard its result, so this costs less.

Ignoring capacity, the minimum number of stages is the length of the **longest chain of
dependencies**, the critical path of a directed acyclic graph, exactly the scheduling problem of
pl-490's instruction scheduling. With limited tables or memory per stage, placement becomes a
packing problem; compilers use greedy heuristics or integer linear programming, and a program
that does not fit is rejected at compile time rather than run slowly. This is the deal of PISA:
if it compiles, it runs at line rate.

:::warning Common mistakes
1. **Thinking in loops.** There are no loops in the match-action pipeline. Iteration over a header
   stack or a list must be unrolled to a fixed bound, and each copy uses stages.
2. **Touching a register twice.** One read-modify-write per register array per packet, in one
   stage. "Read here, decide later, write back" does not compile; compute the decision inside the
   same atomic operation.
3. **Forgetting to update checksums.** Changing the TTL or an address invalidates the IPv4
   checksum (and, for addresses, the TCP or UDP checksum, which covers a pseudo-header). P4
   targets provide checksum externs; use them.
4. **Assuming ternary matching does ranges.** A range must be expanded into aligned blocks, each
   an entry. Budget TCAM for it.
5. **Using `hash % N` for stateful load balancing.** Any change in $N$ moves most connections.
   Use a consistent lookup table plus a connection table.
6. **Confusing the program with its entries.** The P4 program defines table *shapes*; the control
   plane fills them. A correct program with wrong entries still misroutes.
:::

:::quiz Quick check
- q: "Why can a PISA pipeline process a new packet every clock cycle?"
  options: ["Each stage works on a different packet at the same time, like a production line", "The parser skips the payload", "Tables are always exact-match hash tables", "Packets are processed in batches by a CPU"]
  answer: A
  solution: |
    1. The pipeline is a chain of stages; each stage takes a fixed number of cycles, and as soon as a packet leaves a stage the next one enters it.
    2. So throughput is one packet per cycle regardless of the number of stages, which only add latency.
    3. B is true but not the reason; C is false (TCAM tables exist); D describes software switches, not PISA hardware.
- q: "A ternary entry has value `0x0000` and mask `0xFC00` on a 16-bit port field. Which ports match? Select all that apply."
  type: multi
  options: ["0", "1023", "1024", "22"]
  answer: [A, B, D]
  solution: |
    1. The entry matches when `port & 0xFC00 == 0`, that is when the top six bits are zero: ports 0 to 1023.
    2. 0 and 22 are in range, and 1023 = 0x03FF has top six bits zero, so all three match.
    3. 1024 = 0x0400 has bit 10 set, which the mask keeps: `0x0400 & 0xFC00 = 0x0400 ≠ 0`, so C does not match.
- q: "Table B's key includes a metadata field that table A's action sets. What does the compiler require?"
  options: ["B in a later stage than A", "A and B in the same stage", "B in an earlier stage than A", "Nothing: P4 tables are independent"]
  answer: A
  solution: |
    1. This is a match dependency: B cannot look up its key until A's action has written the field.
    2. A's result exists only after A's stage, so B must be placed in a strictly later stage.
    3. B and C would make B read the field before it is set; D ignores data flow.
- q: "A load balancer hashes connections onto 10 servers with `hash % N`. One server is removed. Roughly what fraction of connections to the *surviving* servers is remapped?"
  options: ["About 10%", "About 50%", "About 90%", "None"]
  answer: C
  solution: |
    1. A connection keeps its server only if `hash % 10` and `hash % 9` happen to pick the same server, which for a random hash happens with probability about 1/10.
    2. So roughly 90% of all connections move, including most of those on surviving servers.
    3. A is the share the removed server held, the minimum any scheme must move; D is impossible for the removed server's connections. That gap is why consistent tables such as Maglev's exist.
:::

## Exercises

:::exercise [easy] Ternary matching
Write `ternary_match(key, entries)` where `entries` is a list of `(priority, value, mask, action)`
tuples. Return the action of the highest-priority entry with `key & mask == value & mask`, or
`None` if none matches.

```python starter
def ternary_match(key, entries):
    pass
```

```python tests
acl = [(10, 22, 0xFFFF, "drop"), (5, 0, 0xFC00, "privileged"), (1, 0, 0, "allow")]
assert ternary_match(22, acl) == "drop"
assert ternary_match(80, acl) == "privileged"
assert ternary_match(1023, acl) == "privileged"
assert ternary_match(1024, acl) == "allow", "mask 0 matches everything"
assert ternary_match(5000, acl[:2]) is None
assert ternary_match(22, list(reversed(acl))) == "drop", "priority, not list order"
```

:::solution
```python
def ternary_match(key, entries):
    hits = [e for e in entries if key & e[2] == e[1] & e[2]]
    return max(hits, key=lambda e: e[0])[3] if hits else None
```
Bits where the mask is 0 are "don't care"; ANDing both the key and the value with the mask
compares only the bits that matter. A mask of 0 makes every key match, which is how a ternary
table expresses a default. As in a TCAM, priority, not position, picks the winner.
:::
:::

:::exercise [easy] Parse an Ethernet header
Write `parse_ethernet(frame)` that takes a `bytes` object and returns a tuple
`(dst, src, ethertype)`, where `dst` and `src` are MAC addresses as lower-case strings like
`"02:00:00:00:00:01"` and `ethertype` is an int. Raise `ValueError` if the frame is shorter than 14
bytes.

```python starter
import struct

def parse_ethernet(frame):
    pass
```

```python tests
f = bytes.fromhex("020000000001" "0a1b2c3d4e5f" "0800") + b"payload"
assert parse_ethernet(f) == ("02:00:00:00:00:01", "0a:1b:2c:3d:4e:5f", 0x0800)
assert parse_ethernet(bytes(12) + b"\x86\xdd")[2] == 0x86DD
try:
    parse_ethernet(b"\x00" * 13)
except ValueError:
    pass
else:
    raise AssertionError("short frames must raise ValueError")
```

:::solution
```python
import struct

def parse_ethernet(frame):
    if len(frame) < 14:
        raise ValueError("frame too short for an Ethernet header")
    dst, src, ethertype = struct.unpack("!6s6sH", frame[:14])
    fmt = lambda mac: ":".join(f"{b:02x}" for b in mac)
    return fmt(dst), fmt(src), ethertype
```
`"!6s6sH"` reads two 6-byte strings and one big-endian (network order, the `!`) unsigned 16-bit
integer. A P4 parser's `extract` does the same thing for a declared header: it copies a fixed
number of bits from the packet into typed fields, and a real parser also checks that enough
bytes remain.
:::
:::

:::exercise [medium] Longest-prefix match table
Write a class `LPMTable` with `add(prefix, action)` (prefix as a string like `"10.1.0.0/16"`) and
`lookup(addr)` (an address string) that returns the action of the longest matching prefix, or
`None`. Make `lookup` fast for large tables: do not scan every entry. Use only the standard
library.

```python starter
import ipaddress

class LPMTable:
    def __init__(self):
        pass
    def add(self, prefix, action):
        pass
    def lookup(self, addr):
        pass
```

```python tests
t = LPMTable()
t.add("0.0.0.0/0", "default")
t.add("10.0.0.0/8", "A")
t.add("10.1.0.0/16", "B")
t.add("10.1.2.0/24", "C")
t.add("10.1.2.3/32", "host")
assert t.lookup("10.1.2.3") == "host"
assert t.lookup("10.1.2.4") == "C"
assert t.lookup("10.1.9.9") == "B"
assert t.lookup("10.200.0.1") == "A"
assert t.lookup("192.0.2.1") == "default"
u = LPMTable(); u.add("10.0.0.0/8", "A")
assert u.lookup("11.0.0.1") is None
t.add("10.1.0.0/16", "B2")
assert t.lookup("10.1.9.9") == "B2", "adding an existing prefix replaces its action"
```

:::hint
Keep one dict per prefix length: `self.by_len[length][network_int] = action`. To look up an
address, try the lengths present from the longest to the shortest; for each, mask the address to
that length and check the dict. That is at most 33 dict lookups, independent of the table size.
:::

:::solution
```python
import ipaddress

class LPMTable:
    def __init__(self):
        self.by_len = {}

    def add(self, prefix, action):
        net = ipaddress.ip_network(prefix)
        self.by_len.setdefault(net.prefixlen, {})[int(net.network_address)] = action

    def lookup(self, addr):
        a = int(ipaddress.ip_address(addr))
        for length in sorted(self.by_len, reverse=True):
            mask = ((1 << 32) - 1) ^ ((1 << (32 - length)) - 1)
            action = self.by_len[length].get(a & mask)
            if action is not None:
                return action
        return None
```
Searching lengths from longest to shortest guarantees the first hit is the longest match. This is
one of the classic algorithmic LPM schemes; "Scalable High Speed IP Routing Lookups" (Waldvogel et
al., SIGCOMM 1997) goes further and binary-searches over the lengths with hash tables, using
"markers" to steer the search. Hardware uses TCAM or multi-bit tries; the point of all of them is
that cost depends on the address width, not on the number of prefixes.
:::
:::

:::exercise [medium] Incremental checksum update
When a router decrements the TTL it need not recompute the IPv4 checksum over the whole header.
RFC 1624 gives the update $HC' = \lnot(\lnot HC + \lnot m + m')$ in one's-complement arithmetic,
where $HC$ is the old checksum, $m$ the old 16-bit word that changed and $m'$ the new one. Write
`ones_add(a, b)` (16-bit one's-complement addition with end-around carry) and
`update_checksum(hc, old_word, new_word)`.

```python starter
def ones_add(a, b):
    pass

def update_checksum(hc, old_word, new_word):
    pass
```

```python tests
import struct, random

def checksum16(data):
    s = sum(struct.unpack(f"!{len(data)//2}H", data))
    while s >> 16:
        s = (s & 0xFFFF) + (s >> 16)
    return ~s & 0xFFFF

assert ones_add(0xFFFF, 0x0001) == 0x0001, "end-around carry"
assert ones_add(0x1234, 0x0001) == 0x1235
rng = random.Random(3)
for _ in range(500):
    hdr = bytearray(rng.randrange(256) for _ in range(20))
    hdr[8] = rng.randrange(2, 256)                  # TTL
    hdr[10:12] = b"\x00\x00"
    hc = checksum16(bytes(hdr))
    old_word = (hdr[8] << 8) | hdr[9]               # TTL and protocol share a 16-bit word
    hdr[8] -= 1
    new_word = (hdr[8] << 8) | hdr[9]
    hdr[10:12] = b"\x00\x00"
    expected = checksum16(bytes(hdr))
    got = update_checksum(hc, old_word, new_word)
    assert got == expected or {got, expected} == {0x0000, 0xFFFF}, (hex(got), hex(expected))
```

:::hint
`ones_add`: add, then fold the carry back in: `s = a + b; return (s & 0xFFFF) + (s >> 16)`
(one fold is enough for two 16-bit inputs). The complement of a 16-bit value is `~x & 0xFFFF`.
:::

:::solution
```python
def ones_add(a, b):
    s = a + b
    return (s & 0xFFFF) + (s >> 16)

def update_checksum(hc, old_word, new_word):
    s = ones_add(~hc & 0xFFFF, ~old_word & 0xFFFF)
    s = ones_add(s, new_word)
    return ~s & 0xFFFF
```
The checksum is the complement of the one's-complement sum of the header's words. Complementing it
recovers the sum; adding $\lnot m$ (which in one's complement is subtracting $m$) and adding $m'$
replaces the old word by the new one; complementing again gives the new checksum. Two
representations of zero exist in one's complement (0x0000 and 0xFFFF), which is why the test
accepts either. Hardware and P4 targets use exactly this trick, because it costs a few adds
instead of a pass over the header.
:::
:::

:::exercise [hard] Maglev lookup table
Implement `maglev_table(backends, M)` exactly as described in the lesson: backend `b` has
`offset = h(b, "offset") % M` and `skip = h(b, "skip") % (M - 1) + 1`; backends take turns, in list
order, claiming their next preferred empty slot, until all `M` slots are filled. `M` is prime and
at least `len(backends)`. Raise `ValueError` for an empty list of backends.

```python starter
import hashlib

def h(s, salt):
    return int.from_bytes(hashlib.sha256((salt + s).encode()).digest()[:8], "big")

def maglev_table(backends, M=251):
    pass
```

```python tests
from collections import Counter
dips = [f"10.1.0.{i}" for i in range(1, 8)]
t1 = maglev_table(dips, 251)
assert len(t1) == 251 and None not in t1
counts = Counter(t1)
assert max(counts.values()) - min(counts.values()) <= 1, f"turn-taking balances exactly: {counts}"
t2 = maglev_table(dips[:2] + dips[3:], 251)
moved_other = sum(1 for a, b in zip(t1, t2) if a != b and a != dips[2])
assert dips[2] not in t2, "the removed backend must own no slots"
assert moved_other < 0.15 * 251, f"too much disruption: {moved_other} slots"
big = maglev_table([f"s{i}" for i in range(50)], 1009)
assert max(Counter(big).values()) - min(Counter(big).values()) <= 1
assert maglev_table(["only"], 7) == ["only"] * 7
try:
    maglev_table([], 7)
except ValueError:
    pass
else:
    raise AssertionError("empty backend list")
```

:::hint
Keep `next_idx[i]`, the position in backend `i`'s permutation that it will try next. In each turn,
advance `next_idx[i]` past slots that are already taken, claim the first empty one, advance once
more, and stop as soon as the table is full (possibly in the middle of a round). Why does each
backend end up with $\lfloor M/n \rfloor$ or $\lceil M/n \rceil$ slots?
:::

:::solution
```python
import hashlib

def h(s, salt):
    return int.from_bytes(hashlib.sha256((salt + s).encode()).digest()[:8], "big")

def maglev_table(backends, M=251):
    if not backends:
        raise ValueError("need at least one backend")
    prefs = [(h(b, "offset") % M, h(b, "skip") % (M - 1) + 1) for b in backends]
    table = [None] * M
    next_idx = [0] * len(backends)
    filled = 0
    while True:
        for i, (off, skip) in enumerate(prefs):
            c = (off + next_idx[i] * skip) % M
            while table[c] is not None:
                next_idx[i] += 1
                c = (off + next_idx[i] * skip) % M
            table[c] = backends[i]
            next_idx[i] += 1
            filled += 1
            if filled == M:
                return table
```
Because $M$ is prime and $1 \le \text{skip} \le M-1$, the sequence $\text{offset} + j \cdot
\text{skip} \bmod M$ visits every slot exactly once, so a backend always finds an empty slot while
any remain, and the inner `while` terminates. Each round gives every backend exactly one slot, so
after the last (possibly partial) round the counts differ by at most one: perfect balance. When a
backend is removed, the others' preference lists are unchanged; most of their slots are claimed
the same way, and the removed backend's slots are shared out. A few slots change hands among the
survivors because the claiming order shifts, which is the small disruption the Maglev paper
measured and accepted. Choose $M$ much larger than the number of backends, so that each backend
owns many slots and the table is fine-grained.
:::
:::

:::exercise [hard] Placing tables in stages
A program has tables with dependencies `deps`, a list of pairs `(a, b)` meaning table `b` must be
in a strictly later stage than table `a`. Each stage can hold at most `per_stage` tables. Write
`place(tables, deps, per_stage)` that returns a dict from table to stage number (starting at 1),
using this greedy rule: repeatedly take, among the tables whose predecessors are all placed, the
one with the **longest remaining chain of dependents** (ties broken by name), and put it in the
earliest stage that is later than all its predecessors' stages and still has room. Also write
`min_stages(tables, deps)`, the stage count when capacity is unlimited.

```python starter
def min_stages(tables, deps):
    pass

def place(tables, deps, per_stage):
    pass
```

```python tests
tables = ["parse_tag", "ipv4_lpm", "acl", "ecmp_select", "nexthop", "rewrite", "count"]
deps = [("ipv4_lpm", "ecmp_select"), ("ecmp_select", "nexthop"), ("nexthop", "rewrite"),
        ("parse_tag", "acl"), ("acl", "rewrite")]
assert min_stages(tables, deps) == 4
p = place(tables, deps, per_stage=2)
for a, b in deps:
    assert p[a] < p[b], (a, b, p)
from collections import Counter
assert max(Counter(p.values()).values()) <= 2
assert max(p.values()) == 4, p
assert p["ipv4_lpm"] == 1, "the head of the longest chain goes first"
p1 = place(tables, deps, per_stage=1)
assert max(p1.values()) == 7 and len(set(p1.values())) == 7
assert min_stages(["x"], []) == 1 and place(["x"], [], 3) == {"x": 1}
```

:::hint
For `min_stages`, the stage of a table is 1 + the largest stage of its predecessors (process in
topological order). For the priority, compute `height[t]` = 1 + the largest height of its
successors (0 successors means height 1): the critical-path length from `t` to the end. In
`place`, keep `load[stage]`; a table's earliest stage is 1 + the maximum stage of its predecessors;
move later while that stage is full.
:::

:::solution
```python
from functools import lru_cache

def _graph(tables, deps):
    succ = {t: [] for t in tables}
    pred = {t: [] for t in tables}
    for a, b in deps:
        succ[a].append(b); pred[b].append(a)
    return succ, pred

def min_stages(tables, deps):
    succ, pred = _graph(tables, deps)
    @lru_cache(maxsize=None)
    def stage(t):
        return 1 + max((stage(p) for p in pred[t]), default=0)
    return max(stage(t) for t in tables)

def place(tables, deps, per_stage):
    succ, pred = _graph(tables, deps)
    @lru_cache(maxsize=None)
    def height(t):
        return 1 + max((height(s) for s in succ[t]), default=0)
    stage_of, load = {}, {}
    while len(stage_of) < len(tables):
        ready = [t for t in tables if t not in stage_of and all(p in stage_of for p in pred[t])]
        t = min(ready, key=lambda x: (-height(x), x))
        s = 1 + max((stage_of[p] for p in pred[t]), default=0)
        while load.get(s, 0) >= per_stage:
            s += 1
        stage_of[t] = s
        load[s] = load.get(s, 0) + 1
    return stage_of
```
Without capacity limits, each table's stage is one more than its latest predecessor's, and the
answer is the longest dependency chain: here ipv4_lpm, ecmp_select, nexthop, rewrite, 4 stages.
With two tables per stage the greedy scheduler still fits in 4, because it places the tables on
the critical path first and lets the short chains (parse_tag, acl, count) fill gaps. This is
**list scheduling**, the same heuristic compilers use for instruction scheduling; it is not always
optimal (the problem with capacities is NP-hard in general), which is why some P4 compilers use
integer linear programming instead. With one table per stage nothing can share, so 7 tables need
7 stages, and a chip with fewer stages would reject the program.
:::
:::

:::summary
- **PISA** switches have a programmable **parser**, a pipeline of **match-action stages** and a **deparser**; pipelining gives one packet per clock cycle at the price of hard limits: no loops, bounded work per stage, fixed table sizes.
- **P4** programs declare headers, a parser state machine, tables (keys with `exact`, `lpm` or `ternary` match kinds, actions, default actions) and control flow; the control plane fills tables at run time through **P4Runtime**.
- Exact matches use SRAM hash tables; LPM and ternary matches use TCAM or tries. Ranges expand into many ternary entries.
- **Registers** give the data plane memory, but each register array lives in one stage and allows one atomic read-modify-write per packet, as in flowlet switching.
- In-network **layer-4 load balancing** needs per-connection consistency: **Maglev** lookup tables balance nearly perfectly and move few connections when servers change; a **connection table** with digests and versions pins existing connections.
- The compiler maps tables to stages along **dependency** chains; if a program compiles, it runs at line rate.
:::
