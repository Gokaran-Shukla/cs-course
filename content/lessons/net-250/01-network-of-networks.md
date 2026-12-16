---
title: "The internet as a network of networks"
minutes: 75
objectives:
  - "Describe the internet's edge and core, and explain packet switching and store-and-forward"
  - "Compare packet switching with circuit switching, and explain statistical multiplexing"
  - "Calculate the four kinds of delay a packet meets, and find the throughput of a path"
  - "Explain protocol layering and encapsulation in the five-layer model"
  - "Describe how access networks, ISPs, exchange points and autonomous systems join into one internet"
---

A student in Turaif sends a 3 MB photo to a friend in Dublin. The photo leaves a laptop over
Wi-Fi, crosses the campus network, enters a Saudi carrier, travels through undersea cables past
Egypt and the Mediterranean, changes hands between several companies that have never heard of
either student, and its first packet reaches a phone in Ireland about a twentieth of a second later.
Nobody planned that route in advance, and no single organisation owns it. How can thousands of
independent networks, built by different companies with different hardware, behave like one
network? And why does that first packet take a twentieth of a second rather than a millionth, while
the whole photo takes ten times longer? This lesson builds
the mental model and the arithmetic that the rest of the module rests on.

In found-100 you met IP addresses, packets, TCP, DNS and the four layers. This module goes a level
deeper: you will calculate delays, parse real packet formats byte by byte, simulate protocols, and
finally write your own HTTP server and DNS resolver.

## The edge and the core

Every device that runs applications, such as a laptop, a phone, a web server or a smart meter, is
called a **host** or **end system**. Hosts live at the **network edge**. They connect to the rest
of the world through an **access network**: home Wi-Fi and a fibre or DSL line, a 4G or 5G cell, or
a campus Ethernet. Inside, the **network core** is a mesh of **packet switches** (mostly
**routers**) joined by **links** of copper, fibre or radio.

```text
   edge                    core                         edge
 [laptop]--Wi-Fi--[home router]==fibre==(R1)====(R2)====(R3)==[data centre]--[server]
 [phone ]--5G-----[cell tower ]=========(R4)===//         \\===(R5)
```

A link is described by its **transmission rate** $R$ (also called its **bandwidth**), in bits per
second, and by its length. A home fibre line might run at 1 Gb/s; a long-haul fibre carries
hundreds of gigabits per second on each wavelength of light.

Hosts send data in chunks called **packets**. A typical packet carries up to about 1,500 bytes.
A router receives a packet on one link, looks at the destination address in its header, and sends
it out on another link. Crucially, a router must normally receive the **whole** packet before it
starts sending it on, because it must check the packet for errors and read its header. This is
called **store-and-forward** transmission.

Pushing a packet of $L$ bits onto a link of rate $R$ takes

$$ d_{\text{trans}} = \frac{L}{R}. $$

A 1,500-byte packet is 12,000 bits, so on a 100 Mb/s link it takes 120 microseconds to transmit.
If a packet crosses $N$ links of rate $R$ with store-and-forward at each router, and nothing else
is in the way, it reaches the far end after $N \cdot L/R$ (ignoring the travel time of the signal,
which we add next). When you send many packets in a row, they move through the routers like a
bucket chain: while router 2 forwards packet 1, router 1 is already receiving packet 2. So $P$
packets need

$$ N \frac{L}{R} + (P - 1)\frac{L}{R}, $$

the first packet's journey plus one transmission time for each packet behind it.

:::example Why the internet cuts messages into packets
**Problem.** You send a 1 MB (8,000,000-bit) file from host A to host B through two routers, so
three links, each 10 Mb/s. Compare sending it as one giant message with sending it as 1,000
packets of 8,000 bits. Ignore propagation and headers.

**Plan.** Use $N L/R$ for the single message and $N L/R + (P-1) L/R$ for the packets.

**Solution.**

1. One message: each link takes $8{,}000{,}000 / 10{,}000{,}000 = 0.8$ s, and store-and-forward
   means the three links happen one after another: $3 \times 0.8 = 2.4$ s.
2. Packets: each takes $8{,}000/10^7 = 0.8$ ms per link. The first arrives after
   $3 \times 0.8 = 2.4$ ms, and the other 999 follow at 0.8 ms intervals:
   $2.4 + 999 \times 0.8 = 801.6$ ms.

```python run
R = 10e6           # bits per second
N = 3              # links
message = 8_000_000

def time_to_send(total_bits, packet_bits):
    P = total_bits // packet_bits
    return N * packet_bits / R + (P - 1) * packet_bits / R

print(f"one message     : {time_to_send(message, message):.4f} s")
print(f"1000 packets    : {time_to_send(message, 8000):.4f} s")
print(f"8000 packets    : {time_to_send(message, 1000):.4f} s")
```

**Check.** Splitting into packets is three times faster here because the three links work in
parallel instead of in turn. Smaller packets help further, but each packet also needs a header
of 40 or more bytes, so very small packets waste capacity. Real networks settle on packets of
hundreds to about 1,500 bytes.
:::

## Packet switching versus circuit switching

The telephone network was built differently. Before a call, it reserved a **circuit**: a fixed
share of every link along the path (one time slot or one frequency band), held for the whole call
whether anybody was speaking or not. This is **circuit switching**. It gives a guaranteed rate and
no waiting, but reserved capacity sits idle during silences.

The internet uses **packet switching**: no reservations. Packets from everybody share each link,
first come, first served. When packets arrive faster than a link can send them, they wait in the
router's **queue** (its **buffer**); if the buffer is full, a packet is **dropped**.

Why accept queues and losses? Because most data traffic is **bursty**: a user reads a page for a
minute, then downloads for a second. Packet switching lets the link's full capacity go to whoever
is active right now. This sharing based on actual demand is called **statistical multiplexing**.

Here is the classic calculation. A 1 Mb/s link is shared by users who each need 100 kb/s while
active, and each is active 10% of the time, independently.

* With circuit switching, each user needs a reserved 100 kb/s, so only **10 users** fit.
* With packet switching, suppose 35 users share the link. Trouble only starts if more than 10 are
  active at once. How likely is that?

The number of active users follows the **binomial distribution**: the chance that exactly $k$ of
$n$ users are active is $\binom{n}{k} p^k (1-p)^{n-k}$.

```python run
from math import comb

def prob_more_than(limit, n, p):
    """Probability that more than `limit` of n independent users are active."""
    return sum(comb(n, k) * p**k * (1 - p)**(n - k) for k in range(limit + 1, n + 1))

for n in (10, 20, 35, 50):
    print(f"{n:3d} users: P(more than 10 active) = {prob_more_than(10, n, 0.1):.6f}")
```

With 35 users the probability is about 0.0004: the link is overloaded less than 0.05% of the
time. Packet switching serves three and a half times as many users for nearly the same quality.
That is why the internet is built this way. The price is that delays and losses are now random,
and protocols must cope with them. Much of this module is about how they do.

## Four kinds of delay

A packet's trip through one router and onto the next link meets four delays:

| Delay | Cause | Typical size |
|---|---|---|
| **Processing** $d_{\text{proc}}$ | check for errors, look up the output link | microseconds |
| **Queueing** $d_{\text{queue}}$ | wait behind other packets for the link | 0 to many milliseconds |
| **Transmission** $d_{\text{trans}} = L/R$ | push all $L$ bits onto the link | 12 µs at 1 Gb/s for 1,500 bytes |
| **Propagation** $d_{\text{prop}} = d/s$ | the signal travels the link's length $d$ at speed $s$ | 5 ms per 1,000 km of fibre |

In fibre and copper, signals travel at roughly $s = 2 \times 10^8$ m/s, about two thirds of the
speed of light in vacuum. So the total delay at one hop is

$$ d_{\text{nodal}} = d_{\text{proc}} + d_{\text{queue}} + d_{\text{trans}} + d_{\text{prop}}. $$

Do not confuse transmission with propagation. Transmission depends on the packet's size and the
link's rate, not its length; propagation depends on the length, not the packet or the rate. A
motorway analogy helps: transmission is the time for a convoy of cars to pass through a toll
booth one by one; propagation is the time to drive to the next booth.

```python run
def nodal_delay(L_bytes, R_bps, dist_m, proc_s=2e-6, queue_s=0.0, speed=2e8):
    trans = L_bytes * 8 / R_bps
    prop = dist_m / speed
    return proc_s + queue_s + trans + prop, trans, prop

cases = [("campus Ethernet, 100 m", 1500, 1e9, 100),
         ("home DSL uplink, 3 km", 1500, 1e6, 3_000),
         ("undersea cable, 6,000 km", 1500, 100e9, 6_000_000)]
for name, L, R, d in cases:
    total, trans, prop = nodal_delay(L, R, d)
    print(f"{name:26s} trans {trans*1e3:9.4f} ms  prop {prop*1e3:8.4f} ms  total {total*1e3:8.4f} ms")
```

On the slow uplink transmission dominates; across the ocean propagation dominates. Upgrading the
undersea link to a faster rate would barely change its delay: you cannot beat the speed of light.

### Queueing delay and traffic intensity

Queueing delay is the interesting one, because it changes from packet to packet. Suppose packets
of $L$ bits arrive at a router at an average rate of $a$ packets per second, to be sent on a link
of rate $R$. The ratio

$$ \rho = \frac{L a}{R} $$

is the **traffic intensity**: the fraction of the link's capacity that the arriving traffic needs.
If $\rho > 1$, bits arrive faster than they can leave, and the queue grows without limit (in
practice, packets get dropped). The surprise is what happens *below* 1. Run this simulation of a
router that can send one packet per time step, with random arrivals:

```python run
import random

def average_queue(rho, steps=100_000, seed=1):
    rng = random.Random(seed)
    queue = 0
    total = 0
    for _ in range(steps):
        # arrivals this step: on average rho packets (two chances of rho/2 each)
        queue += (rng.random() < rho / 2) + (rng.random() < rho / 2)
        if queue > 0:
            queue -= 1                # the link sends one packet
        total += queue
    return total / steps

for rho in (0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98):
    print(f"traffic intensity {rho:4.2f}: average queue {average_queue(rho):7.2f} packets")
```

The average queue stays tiny up to about half load, then shoots up as $\rho$ approaches 1. This
curve, flat and then nearly vertical, is the reason network engineers keep links well below full
load and the reason a network can feel fine at 70% utilisation and unusable at 95%. You will meet
it again in the congestion control lesson.

### Throughput and the bottleneck

**Throughput** is the rate at which the receiver actually gets data, in bits per second. When data
flows along a path of links in series, the throughput is limited by the slowest one, the
**bottleneck link**:

$$ \text{throughput} = \min(R_1, R_2, \ldots, R_N). $$

If a server's link is 1 Gb/s, the core links are 100 Gb/s, and your home line is 50 Mb/s, you get
at most 50 Mb/s. If a core link of 100 Gb/s is shared fairly by 10,000 flows, each gets 10 Mb/s,
and that link becomes the bottleneck instead. Today the bottleneck is usually at the edge: your
access link or your Wi-Fi.

:::example From Turaif to Dublin
**Problem.** Model the photo's path as seven links. Estimate how long the first 1,500-byte packet
takes to cross them, ignoring processing and queueing, and how long the whole 3 MB photo takes.

| Link | Rate | Length |
|---|---|---|
| laptop to Wi-Fi access point | 100 Mb/s | 10 m |
| campus network | 1 Gb/s | 500 m |
| Saudi carrier backbone | 10 Gb/s | 1,200 km |
| undersea cable to Europe | 100 Gb/s | 5,500 km |
| European backbone to Ireland | 100 Gb/s | 2,500 km |
| Irish ISP to the cell tower | 10 Gb/s | 300 km |
| cell tower to phone (radio) | 50 Mb/s | 1 km |

**Plan.** With store-and-forward, the first packet pays every link's transmission delay $L/R$ and
every propagation delay $d/s$. The whole photo then streams behind it at the rate of the
bottleneck.

**Solution.**

1. Sum $L/R$ over the links, with $L = 12{,}000$ bits.
2. Sum $d/s$ with $s = 2 \times 10^8$ m/s.
3. Add the time for the rest of the photo to pass the bottleneck: $(8 \times 3{,}000{,}000 - L)/R_{\min}$.

```python run
links = [("Wi-Fi", 100e6, 10), ("campus", 1e9, 500), ("Saudi backbone", 10e9, 1_200_000),
         ("undersea cable", 100e9, 5_500_000), ("European backbone", 100e9, 2_500_000),
         ("Irish ISP", 10e9, 300_000), ("radio to phone", 50e6, 1_000)]
L = 1500 * 8
trans = sum(L / R for _, R, _ in links)
prop = sum(d / 2e8 for _, _, d in links)
print(f"transmission, all links: {trans * 1e3:7.3f} ms")
print(f"propagation, all links : {prop * 1e3:7.3f} ms")
print(f"first packet arrives   : {(trans + prop) * 1e3:7.3f} ms")

photo = 3_000_000 * 8
bottleneck = min(R for _, R, _ in links)
print(f"bottleneck             : {bottleneck / 1e6:.0f} Mb/s")
print(f"whole photo arrives    : {(trans + prop + (photo - L) / bottleneck):7.3f} s")
```

**Check.** The first packet needs about 48 ms, almost all of it propagation: the 9,500 km of cable
dominate, and the fast core links add only fractions of a microsecond of transmission each. The whole
photo takes about half a second, and that is set by a single number, the 50 Mb/s radio link at the
far end. Two lessons follow: to make the first byte arrive sooner, move the data closer; to make the
whole transfer faster, speed up the bottleneck. (Real transfers take longer still, because TCP
first sets up the connection and then ramps its sending rate up gradually, as you will see in
lessons 4 and 5.)
:::

## Layers and encapsulation

Getting a photo from Turaif to Dublin involves radios, lasers, routing decisions, retransmissions
and file formats. No one program could handle all of it. Networks therefore split the work into
**layers**. Each layer offers a **service** to the layer above, using only the service of the
layer below. The rules that two peers at the same layer follow when they talk are a **protocol**:
the format of their messages, the order in which they are sent, and what to do on receiving each
one.

The model used in this module (and in most textbooks) has five layers. It is the four-layer model
from found-100 with the bottom layer split in two:

| Layer | Service it provides | Unit of data | Examples |
|---|---|---|---|
| 5 Application | what the programs exchange | **message** | HTTP, DNS, SMTP |
| 4 Transport | process-to-process delivery, maybe reliable | **segment** (TCP), **datagram** (UDP) | TCP, UDP, QUIC |
| 3 Network | host-to-host delivery across many networks | **datagram** (or packet) | IP, plus routing protocols |
| 2 Link | delivery across one link to the next node | **frame** | Ethernet, Wi-Fi, 5G |
| 1 Physical | moving individual bits as signals | bits | copper, fibre, radio |

You may also meet the seven-layer **OSI model**, which adds a presentation layer and a session
layer between transport and application. The internet never built those as separate layers;
applications do that work themselves.

On the way down, each layer takes the data handed to it, called its **payload**, and adds its own
**header** (and the link layer often a **trailer** too). This wrapping is **encapsulation**. On the
way up at the receiver, each layer reads and removes its own header and passes the payload up.
Routers in the middle only look as far up as layer 3; link-layer **switches** only as far as
layer 2.

Real headers are fixed binary layouts, and Python's `struct` module packs and unpacks them. The
format string `"!HH"` means "network byte order (big-endian), then two unsigned 16-bit numbers".
Here is a toy stack with simplified headers, so you can see encapsulation and decapsulation happen:

```python run
import struct

message = b"GET /photo.jpg"                              # application layer

# transport: source port, destination port, length
segment = struct.pack("!HHH", 50123, 80, 6 + len(message)) + message
# network: source and destination addresses as 4 bytes each, protocol number 6 (TCP)
datagram = bytes([192, 0, 2, 10]) + bytes([203, 0, 113, 7]) + bytes([6]) + segment
# link: destination and source MAC addresses (6 bytes each) and a type code
frame = bytes.fromhex("aabbccddeeff") + bytes.fromhex("112233445566") + struct.pack("!H", 0x0800) + datagram

print("frame on the wire:", len(frame), "bytes")
print(frame.hex(" "))

# the receiver peels the layers off in reverse order
dst_mac, src_mac, etype = frame[:6], frame[6:12], struct.unpack("!H", frame[12:14])[0]
datagram = frame[14:]
src_ip = ".".join(str(b) for b in datagram[0:4])
dst_ip = ".".join(str(b) for b in datagram[4:8])
proto = datagram[8]
segment = datagram[9:]
sport, dport, length = struct.unpack("!HHH", segment[:6])
print(f"link: type 0x{etype:04x}  network: {src_ip} -> {dst_ip} proto {proto}  "
      f"transport: port {sport} -> {dport}")
print("application gets:", segment[6:length])
```

Real headers have more fields (you will parse genuine IP, UDP, TCP, DNS and Ethernet headers later
in this module), but the principle is exactly this. Notice the cost: 14 bytes of message needed
29 bytes of headers. With real headers, a TCP/IP packet carries at least 40 bytes of headers and
an Ethernet frame 18 more, which is one reason tiny packets are inefficient.

:::aside Why layering works, and where it leaks
Layering lets each part change independently: Wi-Fi went from 2 Mb/s to gigabits without a single
web browser changing, and HTTP/3 replaced TCP with QUIC without routers noticing. The price is
some duplication (both the link and transport layers may check for errors) and some leaks between
layers. Wireless links lose packets for reasons that have nothing to do with congestion, yet TCP
treats every loss as congestion and slows down. Middleboxes such as firewalls and NAT boxes peek at
transport headers even though they are "network" devices, which is why a new transport protocol
is so hard to deploy that QUIC runs on top of UDP.
:::

## A network of networks

So far a "network" has been links and routers. The internet is a network *of* networks. Your home
network connects to an **Internet Service Provider (ISP)**. A small regional ISP pays a larger ISP
for **transit**, the right to reach the rest of the internet through it. A handful of global
**tier-1** ISPs carry traffic across continents and reach every network without paying anyone;
they **peer** with each other, exchanging traffic free of charge because both sides benefit. Many
networks also meet at **Internet Exchange Points (IXPs)**, buildings full of switches where dozens
or hundreds of networks connect and peer directly. Large content providers, such as video
platforms and search engines, run their own global networks and data centres and connect directly
to access ISPs, so much of today's traffic never touches a tier-1 network at all.

Each independently run network is an **autonomous system (AS)**, identified by an AS number.
There are over 70,000 of them. Inside an AS, the operator chooses its own routing. Between ASes, a
single protocol, **BGP**, lets each one announce which addresses it can reach; you will meet it in
the routing lesson. No central authority plans the whole map: the internet's global structure
emerges from tens of thousands of business agreements.

We can model the AS-level internet as a graph with `networkx` and ask how a packet gets from a
campus to a hosting company abroad:

```python run
import networkx as nx

G = nx.Graph()
links = [
    ("Campus", "RegionalISP-SA"), ("RegionalISP-SA", "Tier1-A"), ("RegionalISP-SA", "IXP-Gulf"),
    ("Tier1-A", "Tier1-B"), ("Tier1-A", "Tier1-C"), ("Tier1-B", "Tier1-C"),
    ("Tier1-B", "RegionalISP-IE"), ("RegionalISP-IE", "HomeISP-Dublin"),
    ("IXP-Gulf", "ContentNet"), ("ContentNet", "IXP-Dublin"), ("IXP-Dublin", "HomeISP-Dublin"),
    ("Tier1-C", "Hosting-DE"),
]
G.add_edges_from(links)

print("networks:", G.number_of_nodes(), " interconnections:", G.number_of_edges())
print("fewest AS hops, campus -> Dublin:", nx.shortest_path(G, "Campus", "HomeISP-Dublin"))
print("all simple paths of length <= 5:")
for path in nx.all_simple_paths(G, "Campus", "HomeISP-Dublin", cutoff=5):
    print("   ", " -> ".join(path))
G.remove_edge("Tier1-A", "Tier1-B")          # a cable cut
print("after a cut:", nx.shortest_path(G, "Campus", "HomeISP-Dublin"))
```

There are several routes, so traffic survives a cut. In reality the route chosen is not simply
the one with fewest hops: each AS picks routes according to its business relationships, preferring
routes through its customers (which pay it) over peers, and peers over providers (which it pays).

:::warning Common mistakes
1. **Mixing bits and bytes.** Link rates are in bits per second, file sizes in bytes. Multiply
   bytes by 8 before dividing by a rate. "100 Mb/s" moves 12.5 MB per second, not 100.
2. **Mixing up transmission and propagation delay.** A faster link shortens transmission, never
   propagation. A longer cable lengthens propagation, never transmission.
3. **Forgetting store-and-forward.** A packet crossing $N$ links pays the transmission delay $N$
   times, not once.
4. **Thinking queueing only matters at full load.** Queues grow steeply well before $\rho = 1$.
5. **Prefixes.** In networking, k, M and G on rates mean powers of ten ($10^3$, $10^6$, $10^9$),
   so 1 Mb/s is 1,000,000 bit/s, not $2^{20}$.
6. **Adding throughputs along a path.** Links in series give the *minimum* of their rates, not the
   sum or the average.
:::

:::quiz Quick check
- q: "A 1,000-byte packet is sent over a 2 Mb/s link that is 400 km long. What is the transmission delay?"
  options: ["2 ms", "4 ms", "0.5 ms", "4 µs"]
  answer: B
  solution: |
    1. Convert to bits: 1,000 bytes is 8,000 bits.
    2. Transmission delay is $L/R = 8{,}000 / 2{,}000{,}000 = 0.004$ s = **4 ms**.
    3. The 400 km affects only propagation ($400{,}000 / 2 \times 10^8 = 2$ ms, option A, which is the wrong delay). Option C forgets to multiply by 8 and option D confuses the units.
- q: "Which statements about packet switching are true? Select all that apply."
  type: multi
  options: ["It lets more bursty users share a link than reserving a fixed rate for each would", "It guarantees each user a fixed rate", "Packets may wait in queues and may be dropped", "Every router reserves capacity before a transfer starts"]
  answer: [A, C]
  solution: |
    1. A is true: statistical multiplexing gives capacity to whoever is active, so more bursty users fit (35 instead of 10 in the lesson's example).
    2. B is false: guarantees are what circuit switching gives; packet switching gives none.
    3. C is true: with no reservations, packets queue when links are busy and are dropped when buffers are full.
    4. D is false: reserving capacity in advance is circuit switching.
- q: "A path has links of 100 Mb/s, 1 Gb/s and 20 Mb/s. With no other traffic, what is the throughput of a long transfer?"
  options: ["20 Mb/s", "100 Mb/s", "1.12 Gb/s", "about 373 Mb/s"]
  answer: A
  solution: |
    1. Links in series pass data at the rate of the slowest link, the bottleneck.
    2. The minimum of 100, 1,000 and 20 Mb/s is **20 Mb/s**.
    3. C adds the rates and D averages them; neither describes links in series. B picks the first link, which is not the slowest.
- q: "In which layer does a router mainly work, and what is the unit of data there?"
  options: ["Transport layer, segments", "Network layer, datagrams", "Link layer, frames", "Application layer, messages"]
  answer: B
  solution: |
    1. A router's job is to move packets between networks using IP addresses: the network layer.
    2. The network-layer unit is the **datagram** (packet).
    3. A router receives frames (link layer) on each port, but it removes the link header and decides by the IP header. It does not look at segments (transport) or messages (application).
:::

## Exercises

:::exercise [easy] Transmission delay
Write `transmission_delay(size_bytes, rate_bps)` that returns the time in seconds to push a
packet of `size_bytes` bytes onto a link of rate `rate_bps` bits per second.

```python starter
def transmission_delay(size_bytes, rate_bps):
    pass
```

```python tests
assert abs(transmission_delay(1500, 1e6) - 0.012) < 1e-12, "1500 bytes at 1 Mb/s is 12 ms"
assert abs(transmission_delay(1000, 2e6) - 0.004) < 1e-12
assert transmission_delay(0, 1e9) == 0
assert abs(transmission_delay(125, 1000) - 1.0) < 1e-12, "125 bytes = 1000 bits at 1000 bit/s is 1 s"
```

:::solution
```python
def transmission_delay(size_bytes, rate_bps):
    return size_bytes * 8 / rate_bps
```
Bytes become bits (multiply by 8), and $d = L/R$. The most common slip is forgetting the 8,
which makes the answer eight times too small.
:::
:::

:::exercise [easy] Light in a fibre
Write `propagation_delay(distance_km, speed=2e8)` that returns the propagation delay in
**milliseconds** for a link `distance_km` kilometres long, with signal speed `speed` in metres
per second. Then use it to find the round-trip propagation time from Jeddah to New York, about
11,000 km of cable each way.

```python starter
def propagation_delay(distance_km, speed=2e8):
    pass

print(2 * propagation_delay(11_000))
```

```python tests
assert abs(propagation_delay(1000) - 5.0) < 1e-9, "1000 km at 2e8 m/s is 5 ms"
assert abs(propagation_delay(300, speed=3e8) - 1.0) < 1e-9
assert abs(2 * propagation_delay(11_000) - 110.0) < 1e-9
```

:::solution
```python
def propagation_delay(distance_km, speed=2e8):
    return distance_km * 1000 / speed * 1000

print(2 * propagation_delay(11_000))   # 110.0 ms
```
Convert kilometres to metres, divide by the speed to get seconds, and multiply by 1,000 for
milliseconds. A round trip of 110 ms is a hard floor: no faster equipment can reduce it, which is
why big services put copies of their data in data centres close to their users.
:::
:::

:::exercise [medium] How many bytes on the wire?
An application sends a message of `message_bytes` bytes. Each packet can carry at most
`mtu` bytes **including** the 40 bytes of TCP and IP headers, and every packet is then wrapped in
an Ethernet frame that adds 18 more bytes. Write `wire_bytes(message_bytes, mtu=1500)` that
returns a pair `(packets, total_bytes)`: how many packets are needed and how many bytes cross the
link in total. A message of 0 bytes needs 0 packets.

```python starter
def wire_bytes(message_bytes, mtu=1500):
    pass
```

```python tests
assert wire_bytes(1460) == (1, 1518), "1460 bytes of data fill exactly one full packet"
assert wire_bytes(1461) == (2, 1461 + 2 * 58)
assert wire_bytes(10_000) == (7, 10_000 + 7 * 58)
assert wire_bytes(0) == (0, 0)
assert wire_bytes(100, mtu=576) == (1, 158)
```

:::hint
Each packet carries at most `mtu - 40` bytes of data. Use ceiling division: `-(-a // b)` or
`(a + b - 1) // b`. Each packet then costs 40 + 18 bytes of headers.
:::

:::solution
```python
def wire_bytes(message_bytes, mtu=1500):
    per_packet = mtu - 40                          # room for data in each packet
    packets = (message_bytes + per_packet - 1) // per_packet
    return packets, message_bytes + packets * (40 + 18)
```
With the usual 1,500-byte MTU each packet carries 1,460 bytes of data, so 10,000 bytes need
$\lceil 10000/1460 \rceil = 7$ packets and $7 \times 58 = 406$ bytes of headers, about 4% overhead.
Ceiling division is needed because a partly full last packet is still a packet.
:::
:::

:::exercise [medium] Many packets through many links
`P` packets of `L` bits each are sent back to back through links in series. Link `i` has rate
`rates[i]` (bit/s) and propagation delay `props[i]` (seconds). Routers use store-and-forward and
there is no other traffic. Write `last_arrival(P, L, rates, props)` returning when the last bit of
the last packet reaches the destination.

The general rule: the first packet needs the sum of all transmission and propagation delays; each
further packet arrives one *slowest-link* transmission time later. Your function should agree with
that rule (the tests check it against a packet-by-packet simulation).

```python starter
def last_arrival(P, L, rates, props):
    pass
```

```python tests
def simulate(P, L, rates, props):
    # finish[k] = time packet k has fully arrived at the current node
    finish = [0.0] * P
    for R, d in zip(rates, props):
        link_free = 0.0
        new = []
        for k in range(P):
            start = max(finish[k], link_free)
            link_free = start + L / R
            new.append(link_free + d)
        finish = new
    return finish[-1]

cases = [(1, 8000, [1e6], [0.0]), (10, 8000, [1e6, 1e6, 1e6], [0.001, 0.002, 0.0]),
         (5, 12000, [1e7, 1e6, 1e8], [0.0, 0.01, 0.0]), (100, 1000, [5e5, 2e6], [0.003, 0.004])]
for c in cases:
    assert abs(last_arrival(*c) - simulate(*c)) < 1e-9, f"wrong for {c}"
assert abs(last_arrival(1000, 8000, [1e7] * 3, [0, 0, 0]) - 0.8016) < 1e-9, "the lesson's example"
```

:::hint
Compute `sum(L / R for R in rates)`, add `sum(props)`, and add `(P - 1) * L / min(rates)`.
Why the minimum? After the first packet, packets come out of the slowest link spaced by its
transmission time, and faster links downstream cannot close the gaps.
:::

:::solution
```python
def last_arrival(P, L, rates, props):
    first = sum(L / R for R in rates) + sum(props)
    return first + (P - 1) * L / min(rates)
```
The first packet pays every link's transmission delay and every propagation delay. The packets
behind it are a pipeline whose speed is set by the bottleneck: packets leave the slowest link
every $L/R_{\min}$ seconds, so the last of the $P$ packets arrives $(P-1)L/R_{\min}$ after the
first. This is the throughput idea again: in the long run, data moves at the rate of the slowest
link.
:::
:::

:::exercise [hard] A router with a finite buffer
A router's output link can send exactly one packet per time step. `arrivals[t]` packets arrive at
the start of step `t`. The queue can hold at most `buffer` packets;
any arriving packet that does not fit is dropped. In each step the router first adds the
arrivals (dropping the overflow), then sends one packet if the queue is non-empty. After the
arrivals list ends, the router keeps sending until the queue is empty.

Write `simulate_router(arrivals, buffer)` returning a dict with keys `"sent"`, `"dropped"` and
`"max_queue"` (the largest queue length seen just after arrivals were added).

```python starter
def simulate_router(arrivals, buffer):
    pass
```

```python tests
assert simulate_router([1, 1, 1], 5) == {"sent": 3, "dropped": 0, "max_queue": 1}
assert simulate_router([3, 0, 0], 5) == {"sent": 3, "dropped": 0, "max_queue": 3}
assert simulate_router([4, 4], 3) == {"sent": 4, "dropped": 4, "max_queue": 3}, \
    "step 0: keep 3, drop 1, send 1; step 1: room for 1, drop 3, send 1; then drain 2"
assert simulate_router([10], 4) == {"sent": 4, "dropped": 6, "max_queue": 4}
assert simulate_router([], 4) == {"sent": 0, "dropped": 0, "max_queue": 0}
r = simulate_router([2] * 100, 10)
assert r["sent"] + r["dropped"] == 200 and r["max_queue"] == 10
```

:::hint
Keep a counter `queue`. For each step: `space = buffer - queue`, keep `min(space, arrivals)`,
drop the rest, update the maximum, then send one if `queue > 0`. After the loop, every packet
still in the queue will eventually be sent.
:::

:::solution
```python
def simulate_router(arrivals, buffer):
    queue = sent = dropped = max_queue = 0
    for a in arrivals:
        kept = min(a, buffer - queue)
        dropped += a - kept
        queue += kept
        max_queue = max(max_queue, queue)
        if queue > 0:
            queue -= 1
            sent += 1
    sent += queue                  # drain what is left
    return {"sent": sent, "dropped": dropped, "max_queue": max_queue}
```
Trace `[4, 4]` with a buffer of 3. Step 0: the queue is empty, so 3 packets are kept and 1 is
dropped; one is sent, leaving 2. Step 1: there is room for only 1 of the 4 arrivals, so 3 are
dropped; one is sent, leaving 2. The drain sends the last 2. In total 4 are sent and 4 dropped,
and the 8 arrivals are all accounted for. The point of the exercise is that a burst larger than
the buffer loses packets **even when the average load is low**: `[10]` is one burst of 10,
but `[10, 0, 0, 0, 0, 0, 0, 0, 0, 0]` averages one per step and still loses 6.
:::
:::

:::exercise [hard] Sharing a network fairly
Several flows share a network. `capacity` maps each link name to its rate, and `paths` maps each
flow name to the list of links it uses. Compute the **max-min fair** rates: no flow can get more
without taking rate from a flow that has the same rate or less. Use **progressive filling**:
raise all unfrozen flows' rates together; when a link becomes full, freeze every flow crossing it
at its current rate; repeat until all flows are frozen.

Write `max_min_fair(capacity, paths)` returning a dict from flow name to rate.

```python starter
def max_min_fair(capacity, paths):
    pass
```

```python tests
def close(a, b):
    return all(abs(a[k] - b[k]) < 1e-9 for k in b) and set(a) == set(b)

cap = {"L1": 10, "L2": 4}
paths = {"A": ["L1"], "B": ["L1", "L2"], "C": ["L2"]}
assert close(max_min_fair(cap, paths), {"A": 8, "B": 2, "C": 2}), "L2 fills first at 2 each; A then gets the rest of L1"
assert close(max_min_fair({"L": 9}, {"x": ["L"], "y": ["L"], "z": ["L"]}), {"x": 3, "y": 3, "z": 3})
assert close(max_min_fair({"L": 5}, {"x": ["L"]}), {"x": 5})
cap = {"a": 1, "b": 2, "c": 3}
paths = {"f1": ["a", "b", "c"], "f2": ["b"], "f3": ["c"], "f4": ["c"]}
assert close(max_min_fair(cap, paths), {"f1": 1, "f2": 1, "f3": 1, "f4": 1})
```

:::hint
Keep each link's remaining capacity and the set of unfrozen flows on it. In each round, every
link with unfrozen flows can give each of them `remaining / count` more. The smallest such share
over all links is how much every unfrozen flow can grow this round. Add it, subtract the used
capacity from every link, then freeze the flows on links that are now (nearly) full.
:::

:::solution
```python
def max_min_fair(capacity, paths):
    rate = {f: 0.0 for f in paths}
    remaining = dict(capacity)
    active = set(paths)
    while active:
        # how much each active flow could still grow, link by link
        shares = []
        for link, cap in remaining.items():
            users = [f for f in active if link in paths[f]]
            if users:
                shares.append(cap / len(users))
        inc = min(shares)
        for f in active:
            rate[f] += inc
            for link in paths[f]:
                remaining[link] -= inc
        full = {link for link, cap in remaining.items() if cap <= 1e-12}
        active = {f for f in active if not any(link in full for link in paths[f])}
    return rate
```
In the first test, L2 has two flows and 4 units, so the fair increment is 2; L1 has three flows
and 10 units, allowing 3.33. The smaller, 2, wins: B and C freeze at 2 because L2 is full. Now only
A is active, and L1 has $10 - 3 \times 2 = 4$ units left, so A grows by 4 to 8. Max-min fairness
is the ideal that TCP's congestion control roughly approximates without any central calculation,
as you will see in lesson 5.
:::
:::

:::summary
- Hosts at the **edge** connect through **access networks** to a **core** of routers and links; data travels in **packets** that routers **store and forward**.
- **Packet switching** shares links on demand (**statistical multiplexing**), serving far more bursty users than **circuit switching**, at the cost of queues and losses.
- Each hop adds **processing**, **queueing**, **transmission** ($L/R$) and **propagation** ($d/s$) delay. Queueing delay rises steeply as the **traffic intensity** $La/R$ approaches 1.
- The **throughput** of a path is the rate of its **bottleneck** link.
- The five layers are application, transport, network, link and physical; each **encapsulates** the payload from above in its own header.
- The internet is a **network of networks**: tens of thousands of **autonomous systems**, joined by paid **transit**, free **peering** and **IXPs**, with routes chosen by BGP and business policy.
:::
