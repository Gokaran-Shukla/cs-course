---
title: "The link layer and wireless"
minutes: 90
objectives:
  - "List the services of the link layer and explain where it is implemented"
  - "Detect errors with parity and cyclic redundancy checks, and compute a CRC"
  - "Analyse multiple-access protocols: channel partitioning, ALOHA, CSMA/CD and exponential backoff"
  - "Explain MAC addresses, Ethernet frames, ARP and self-learning switches"
  - "Explain what makes wireless links different and how Wi-Fi's CSMA/CA copes"
---

Your laptop knows the IP address of the next router, but IP addresses mean nothing to a Wi-Fi radio
or an Ethernet cable. Somewhere, a 32-bit IP address must become the hardware address of one
particular network card. And on Wi-Fi, a dozen devices in your home, plus your neighbours' networks,
share the same radio channel with no one in charge of who speaks when. If two transmit at once,
both messages are garbled. Yet video calls work, and the network feels like a private wire. This
final lesson goes down to the last hop, the **link layer**, and then puts the whole module together
by following one web request through every layer.

## What the link layer does

In the link layer, the devices are called **nodes** (hosts, routers, switches, access points) and the
communication channels between adjacent nodes are **links**. A datagram crosses several links on its
way, perhaps Wi-Fi, then Ethernet, then fibre, then Ethernet again, and each link may use a different
protocol. The link layer's unit is the **frame**: a datagram wrapped in a link-layer header and
usually a trailer. Its services:

* **Framing**: marking where each frame starts and ends, and adding addresses.
* **Link access**: deciding who may transmit when several nodes share one medium, the
  **multiple-access problem**.
* **Reliable delivery**: on error-prone links, notably wireless, the link layer itself acknowledges
  and retransmits frames, so that losses are repaired in microseconds over one hop rather than by
  TCP end to end over a whole RTT.
* **Error detection** (and sometimes correction): catching bits flipped by noise.

The link layer is implemented mostly in hardware, in a **network interface controller (NIC)**, the
chip behind your Ethernet port or Wi-Fi antenna, together with a driver in the operating system.

## Detecting errors: parity and CRC

The simplest check is a **parity bit**: add one bit so that the total number of 1s is even. Any
single flipped bit makes the count odd and is detected; but two flips cancel out. Real errors often
come in **bursts** (a crackle of interference hits many neighbouring bits), so parity is too weak.

**Two-dimensional parity** arranges the bits in a grid and adds a parity bit to every row and every
column. A single flipped bit then shows up as one bad row and one bad column, which identifies the
bit, so it can be **corrected**, not just detected. This is the simplest example of **forward error
correction**: the receiver fixes errors without asking for a retransmission.

Link layers almost always use a **cyclic redundancy check (CRC)**. Treat the $d$ data bits as the
coefficients of a polynomial, with arithmetic **modulo 2** (addition and subtraction are both XOR,
with no carries). Sender and receiver agree on a **generator** $G$ of $r + 1$ bits. The sender
appends $r$ check bits $R$ chosen so that the whole $d + r$ bit pattern is exactly divisible by $G$.
The receiver divides what it receives by $G$: a non-zero remainder means an error. To find $R$:
append $r$ zeros to the data, divide by $G$ using XOR long division, and take the remainder.

:::example Computing a CRC by hand
**Problem.** Data $D = 101110$, generator $G = 1001$ (so $r = 3$). Find the CRC bits $R$, and check
that the receiver accepts the frame.

**Plan.** Divide $D$ followed by three zeros, $101110000$, by $1001$ with XOR long division. The
remainder is $R$.

**Solution.**

Write the bits with three zeros appended. Scan the six data positions from the left; wherever the
leading bit is 1, XOR the generator in at that position:

```text
 data + 000 :  1 0 1 1 1 0 0 0 0
 XOR at 0   :  1 0 0 1
               0 0 1 0 1 0 0 0 0
 XOR at 2   :      1 0 0 1
               0 0 0 0 1 1 0 0 0
 XOR at 4   :          1 0 0 1
               0 0 0 0 0 1 0 1 0
 XOR at 5   :            1 0 0 1
               0 0 0 0 0 0 0 1 1    remainder (last 3 bits): R = 011
```

```python run
def crc_remainder(data_bits, generator):
    r = len(generator) - 1
    bits = list(data_bits + "0" * r)
    for i in range(len(data_bits)):
        if bits[i] == "1":                       # only divide where the leading bit is 1
            for j, g in enumerate(generator):
                bits[i + j] = "1" if bits[i + j] != g else "0"   # XOR
    return "".join(bits[-r:])

D, G = "101110", "1001"
R = crc_remainder(D, G)
print("CRC bits R:", R)
frame = D + R
print("sent:", frame)

def check(received, generator):
    r = len(generator) - 1
    return crc_remainder(received[:-r], generator) == received[-r:]

print("receiver accepts intact frame:", check(frame, G))
damaged = frame[:2] + ("0" if frame[2] == "1" else "1") + frame[3:]
print("receiver accepts damaged frame:", check(damaged, G))
```

**Check.** $R = 011$, so the frame is $101110011$. As a number in modulo-2 arithmetic, it is
divisible by $1001$, so the receiver's remainder is zero. Flipping one bit makes the remainder
non-zero.
:::

Why CRCs? With a well-chosen generator of $r + 1$ bits, a CRC detects every burst of errors up to
$r$ bits long, all odd numbers of errors (when $G$ is chosen with an even number of 1s),
and almost every longer burst. Ethernet and Wi-Fi use **CRC-32**, with a standard 33-bit generator;
hardware computes it with a few shift registers and XOR gates as the bits stream past. Python has
it built in:

```python run
import zlib

frame = b"Hello from the link layer"
crc = zlib.crc32(frame)
print(f"CRC-32 of the frame: {crc:08x}")
for i, bit in [(0, 0), (10, 3), (24, 7)]:
    damaged = bytearray(frame)
    damaged[i] ^= 1 << bit
    print(f"flip byte {i:2d} bit {bit}: crc {zlib.crc32(bytes(damaged)):08x}  detected: {zlib.crc32(bytes(damaged)) != crc}")
```

## Sharing a channel: multiple access

Some links are **point-to-point**: one sender at each end, like a fibre between two routers. Others
are **broadcast** links: many nodes share one medium, so a frame sent by one is heard by all. Wi-Fi,
cellular radio and old shared Ethernet cables are broadcast links. If two nodes transmit at
overlapping times, their signals **collide** and both frames are lost. A **multiple-access protocol**
decides who transmits when. There are three families.

**Channel partitioning.** Divide the channel up. **TDMA** (time-division) gives each of $N$ nodes a
fixed time slot in each cycle; **FDMA** (frequency-division) gives each a frequency band. No
collisions and perfect fairness, but a node may use only $1/N$ of the capacity even when it is the
only one with data, the same waste you saw with circuit switching.

**Random access.** A node sends at the full rate whenever it has data; on a collision it waits a
random time and tries again. The classic is **slotted ALOHA**, from the University of Hawaii's
ALOHAnet radio network around 1970. Time is divided into slots of one frame; in each slot, every node
with a frame transmits with probability $p$. A slot is useful only if exactly one node transmits, so
with $N$ busy nodes the **efficiency**, the long-run fraction of useful slots, is

$$ E(p) = N p (1 - p)^{N-1}. $$

Choosing $p = 1/N$ maximises it, and as $N$ grows the maximum tends to $1/e \approx 0.37$. Without
slots (**pure ALOHA**) a frame can collide with frames started up to one frame-time before or after
it, and the limit halves to $1/(2e) \approx 0.18$.

```python run
import random
from math import e

def slotted_aloha(N, p, slots=20_000, seed=1):
    rng = random.Random(seed)
    useful = 0
    for _ in range(slots):
        transmitters = sum(rng.random() < p for _ in range(N))
        useful += transmitters == 1
    return useful / slots

for N in (2, 5, 10, 25):
    p = 1 / N
    sim = slotted_aloha(N, p)
    formula = N * p * (1 - p) ** (N - 1)
    print(f"N={N:2d}, p=1/N: simulated {sim:.3f}, formula {formula:.3f}")
print(f"limit 1/e = {1/e:.3f}")
```

Even in the best case, nearly two thirds of the slots are wasted on collisions or silence. Two
improvements fix most of that:

* **Carrier sensing (CSMA).** Listen before you talk: don't transmit while you hear someone else.
  Collisions still happen, because a signal takes time to travel: two nodes may both hear silence
  and start at almost the same moment.
* **Collision detection (CSMA/CD).** Keep listening while you transmit; if you hear a collision,
  stop at once instead of wasting the rest of the frame. Then wait a random time chosen by **binary
  exponential backoff**: after the $n$-th collision of the same frame, choose $K$ at random from
  $\{0, 1, \ldots, 2^{n} - 1\}$ (with $n$ capped at 10) and wait $K$ times 512 bit-times. The more
  collisions, the wider the range, so the backoff adapts to the number of competing nodes without
  anyone counting them. Classic Ethernet gives up after 16 attempts.

**Taking turns.** In **polling**, a master node invites each node in turn to send; Bluetooth works
this way. In **token passing**, a special frame, the **token**, circulates, and only its holder may
transmit. Both avoid collisions and waste little capacity under heavy load, at the cost of a single
point of failure (the master or the token).

## Ethernet, MAC addresses and ARP

**Ethernet** is the dominant wired LAN technology, from 10 Mb/s in the 1980s to 400 Gb/s and more
today. Early Ethernet was a shared cable using CSMA/CD; modern Ethernet connects every host by its
own full-duplex cable to a **switch**, so there are no collisions at all, though the frame format
has stayed the same.

Every NIC has a **MAC address** (also called a LAN or physical address): 48 bits, written as six
hex bytes such as `3c:22:fb:0a:91:7e`. Manufacturers buy blocks of addresses, so every NIC's address
is unique, and it does not change when the device moves (unlike an IP address, which depends on the
subnet). The address `ff:ff:ff:ff:ff:ff` is the **broadcast** address: every node on the LAN
accepts a frame sent to it. (Phones now often use a random MAC address on each Wi-Fi network, so
that they cannot be tracked from place to place.)

An Ethernet frame looks like this:

```text
 +----------+-------------+-------------+------+--------------------+--------+
 | preamble | destination |   source    | type |       data         |  CRC   |
 | 8 bytes  |  MAC, 6     |   MAC, 6    |  2   |  46 to 1500 bytes  |   4    |
 +----------+-------------+-------------+------+--------------------+--------+
```

The **preamble** (7 bytes of `10101010` and one of `10101011`) lets the receiver's clock lock on to
the sender's. The **type** field says which network-layer protocol the data is for: `0x0800` for
IPv4, `0x86DD` for IPv6, `0x0806` for ARP. Data shorter than 46 bytes is padded. Ethernet provides
no acknowledgements: a frame that fails its CRC is simply dropped, and higher layers (TCP) recover.

### ARP: from IP address to MAC address

To send a datagram to `192.0.2.20` on the same subnet, a host needs that interface's MAC address.
The **Address Resolution Protocol (ARP)** finds it. The host broadcasts an ARP query, "who has
`192.0.2.20`? Tell `192.0.2.10`", in a frame to `ff:ff:ff:ff:ff:ff`. Every node receives it, and the
one with that IP replies directly with its MAC address. The sender stores the answer in its **ARP
table** for a few minutes.

What if the destination is on another subnet? Then the host does **not** ARP for the destination.
It ARPs for its **default gateway** (the router it learnt from DHCP) and sends the frame to the
router's MAC address, with the final destination's IP address inside. The router strips the frame,
looks up the IP destination in its forwarding table, and builds a new frame for the next link, with
new MAC addresses. **IP addresses stay the same end to end; MAC addresses change at every hop.**

```python run
import ipaddress

MY_IP, MY_MAC = "192.0.2.10", "3c:22:fb:0a:91:7e"
SUBNET = ipaddress.ip_network("192.0.2.0/24")
GATEWAY = "192.0.2.1"
LAN = {"192.0.2.1": "00:1b:21:aa:00:01", "192.0.2.20": "a4:83:e7:10:22:33"}   # who owns which IP
arp_table = {}

def arp(ip):
    if ip in arp_table:
        return arp_table[ip]
    print(f"   ARP broadcast: who has {ip}? tell {MY_IP}")
    mac = LAN[ip]
    print(f"   ARP reply    : {ip} is at {mac}")
    arp_table[ip] = mac
    return mac

def send(dst_ip):
    next_hop = dst_ip if ipaddress.ip_address(dst_ip) in SUBNET else GATEWAY
    mac = arp(next_hop)
    print(f"frame to {mac}, carrying IP datagram {MY_IP} -> {dst_ip} (via {next_hop})")

send("192.0.2.20")        # same subnet: ARP for the host itself
send("203.0.113.7")       # elsewhere: ARP for the gateway
send("198.51.100.9")      # elsewhere again: gateway's MAC is already cached
```

### Switches

An Ethernet **switch** forwards frames between its ports by MAC address. It is a layer-2 device: it
never looks at IP addresses, and hosts do not know it is there (it is **transparent**). Its trick
is that it needs no configuration. It is **self-learning**:

1. When a frame arrives on port $p$ from source MAC $s$, record "$s$ is reachable via $p$" in the
   **switch table**, with the time.
2. Look up the destination MAC. If it is in the table on a different port, send the frame out of
   that port only (**forwarding**). If it is on the same port it came from, drop it (**filtering**).
   If it is unknown, or the broadcast address, send it out of every other port (**flooding**).
3. Forget entries that have not been refreshed for a while (the **aging time**), so moved hosts are
   relearnt.

:::example A switch learns its network
**Problem.** A 4-port switch starts with an empty table. Hosts A (port 1), B (port 2) and C (port 3)
exchange the frames below. For each frame, what does the switch do, and what is in its table at the
end?

1. A sends to B. 2. B replies to A. 3. C broadcasts an ARP query. 4. A sends to C. 5. A sends to D
(a host that has never sent anything).

**Plan.** For each frame: learn the source's port, then forward, filter or flood by the
destination.

**Solution.**

```python run
table = {}
PORTS = [1, 2, 3, 4]

def frame(src, dst, port):
    table[src] = port                                    # learn the sender
    if dst == "broadcast" or dst not in table:
        out = [p for p in PORTS if p != port]
        action = "flood"
    elif table[dst] == port:
        out, action = [], "filter"
    else:
        out, action = [table[dst]], "forward"
    print(f"{src} -> {dst:9s} in on port {port}: {action:7s} out of {out}   table {table}")

frame("A", "B", 1)
frame("B", "A", 2)
frame("C", "broadcast", 3)
frame("A", "C", 1)
frame("A", "D", 1)
```

**Check.** Frame 1 is flooded because B is unknown, but the switch learns A. Frame 2 goes only to
port 1, and the switch learns B. The broadcast is always flooded, and teaches the switch where C is,
so frame 4 goes straight to port 3. Frame 5 is flooded because D has never sent a frame. After a few
frames, almost everything is forwarded to exactly one port, with no configuration at all.
:::

Switches versus routers: switches are plug-and-play and fast but flood broadcasts to everyone and
can only form loop-free topologies (the **spanning tree protocol** disables redundant links);
routers need configuration but separate networks, block broadcasts, and choose among many paths.
Large LANs are split into **VLANs**, virtual LANs that share switches but behave as separate
networks.

## Wireless links and Wi-Fi

Wireless links behave very differently from wires:

* **Path loss**: signal strength falls rapidly with distance and through walls.
* **Interference** from other transmitters in the same band, including microwave ovens and
  neighbouring networks.
* **Multipath**: reflections off walls and objects arrive at slightly different times and smear the
  signal.

The quality of a received signal is measured by the **signal-to-noise ratio (SNR)**, usually in
decibels. A higher SNR allows a denser **modulation** (more bits per symbol), hence a higher rate,
at the same **bit error rate (BER)**. So Wi-Fi adapts: as you walk away from the access point, the
SNR drops and the link steps down to a slower, more robust modulation.

```python run
from math import erfc, sqrt

def ber_bpsk(snr_db):
    """Bit error rate of the simplest modulation, BPSK, in random noise."""
    snr = 10 ** (snr_db / 10)
    return 0.5 * erfc(sqrt(snr))

for snr_db in (0, 3, 6, 8, 10, 12):
    ber = ber_bpsk(snr_db)
    frame_ok = (1 - ber) ** (1500 * 8)            # chance a 1,500-byte frame has no bit errors
    print(f"SNR {snr_db:2d} dB: BER {ber:.1e}   1500-byte frame survives with probability {frame_ok:.4f}")
```

A few decibels make the difference between a link where almost every frame is damaged and one where
almost none is. That is why wireless links acknowledge and retransmit frames themselves.

### Wi-Fi's medium access: CSMA/CA

Wi-Fi (the IEEE 802.11 family of standards) uses random access, but it cannot use collision
detection. A radio cannot hear a weak distant signal while its own powerful transmission drowns it
out, and there is the **hidden terminal problem**: two laptops on opposite sides of an access point
may both reach the access point but not hear each other, so carrier sensing fails and their frames
collide at the access point without either noticing.

```text
   laptop A  ))))))   access point   ((((((  laptop B
      |<-------- A and B cannot hear each other -------->|
```

So 802.11 uses **CSMA/CA** (collision *avoidance*):

1. A station with a frame senses the channel. If it has been idle for a short period called
   **DIFS**, it may send. Otherwise it picks a random **backoff** count and counts down only while
   the channel is idle, freezing the count while others transmit.
2. When the count reaches zero, it sends the **whole** frame (it cannot detect collisions, so it
   cannot stop early).
3. The receiver, if the CRC is good, replies after a very short gap, **SIFS**, with an **ACK**
   frame. SIFS is shorter than DIFS, so the ACK always gets in before anyone else.
4. No ACK means the frame was lost or collided: double the backoff range and retransmit.

Optionally, a station can reserve the channel with a short **RTS** (request to send) frame; the
access point answers with **CTS** (clear to send), which every station in its range hears, including
hidden ones, and they all keep quiet for the stated time. Because RTS and CTS are short, collisions
between them cost little.

An 802.11 frame carries up to four MAC addresses: the receiving radio, the transmitting radio, and
the router behind the access point (and a fourth for bridging between access points). The access
point acts as a bridge between the wireless and wired worlds. Cellular networks (4G, 5G) solve the
same problems differently, with a base station that schedules who transmits on which frequencies
and when, closer to channel partitioning than random access, plus elaborate machinery for moving
between cells while keeping your connections alive.

## The whole journey: one web request

You now know every layer. Here is what happens when a student plugs a laptop into the campus network
and opens a page, with the lesson that covered each step:

1. **DHCP** (lesson 6): the laptop broadcasts a DHCP Discover in an Ethernet frame to
   `ff:ff:ff:ff:ff:ff`, carried in UDP inside IP (lesson 4). The switch floods it (lesson 7); the
   DHCP server answers with an IP address, a netmask, the gateway's address and the DNS resolver's
   address.
2. **ARP** (lesson 7): to reach the resolver, which is on another subnet, the laptop ARPs for the
   gateway's MAC address.
3. **DNS** (lesson 2): the laptop sends a UDP query to the resolver, in a frame addressed to the
   gateway's MAC. Routers forward it by longest-prefix match (lesson 6) along routes computed by
   OSPF inside the campus and BGP outside it. The resolver walks root, TLD and authoritative
   servers, and replies with the web server's IP address.
4. **TCP** (lesson 4): the laptop opens a socket (lesson 3) and performs the three-way handshake
   with the server; slow start begins (lesson 5).
5. **HTTP** (lesson 2): the browser sends `GET / HTTP/1.1` and the server's response streams back
   in segments, acknowledged and paced by congestion control, each segment a datagram, each datagram
   a sequence of frames, one per link, each frame checked by its CRC.

Each step is a few kilobytes and a few milliseconds, repeated by billions of devices every second.

:::warning Common mistakes
1. **Thinking MAC addresses are used end to end.** They are used only on one link; routers replace
   them at every hop. IP addresses are end to end (NAT aside).
2. **ARPing for a host on another subnet.** You ARP for the **gateway**, and put the destination's
   IP in the datagram.
3. **Expecting parity to catch two errors.** Even numbers of flipped bits cancel; that is why links
   use CRCs.
4. **Doing CRC division with ordinary subtraction.** All arithmetic is modulo 2: XOR, no borrows.
   And remember to append $r$ zeros before dividing.
5. **Assuming collision detection works on Wi-Fi.** It cannot, because of the hidden terminal
   problem and because a radio cannot listen while it transmits; Wi-Fi avoids collisions and uses
   ACKs.
6. **Confusing switches and routers.** Switches work on MAC addresses, learn by themselves and flood
   unknowns; routers work on IP prefixes, run routing protocols and separate subnets.
:::

:::quiz Quick check
- q: "Data `1101` is protected with generator `101`. What are the CRC bits?"
  options: ["`11`", "`01`", "`10`", "`00`"]
  answer: C
  solution: |
    1. The generator has 3 bits, so $r = 2$: divide `110100` (the data with two zeros appended) by `101` with XOR.
    2. Position 0 is 1: XOR `101` into bits 0 to 2, `110` becomes `011`, giving `011100`.
    3. Position 1 is 1: XOR into bits 1 to 3, `111` becomes `010`, giving `001000`.
    4. Position 2 is 1: XOR into bits 2 to 4, `100` becomes `001`, giving `000010`.
    5. Position 3 is 0, and it is the last data position, so we stop. The remainder is the last two bits: **`10`**.
    6. A (`11`) and B (`01`) come from slips in the XOR; D (`00`) would mean the data was already divisible, which it is not.
- q: "A host at `192.0.2.10/24` sends a packet to `203.0.113.7`. Which MAC address does the frame carry as its destination?"
  options: ["The MAC address of 203.0.113.7", "The broadcast MAC address", "The MAC address of the default gateway", "The host's own MAC address"]
  answer: C
  solution: |
    1. `203.0.113.7` is not in `192.0.2.0/24`, so it is on another subnet.
    2. The host therefore sends the frame to its default gateway (router), whose MAC address it finds with ARP.
    3. The destination's MAC (A) is never known to the sender: it is on a different link. Broadcast (B) is for ARP queries and DHCP, not data. D would send it to itself.
- q: "Which statements about multiple access are true? Select all that apply."
  type: multi
  options: ["Slotted ALOHA's maximum efficiency approaches 1/e as the number of nodes grows", "TDMA lets a single active node use the whole channel", "Binary exponential backoff widens the random waiting range after each collision", "Wi-Fi uses collision detection like classic Ethernet"]
  answer: [A, C]
  solution: |
    1. A is true: $Np(1-p)^{N-1}$ with $p = 1/N$ tends to $1/e \approx 0.37$.
    2. B is false: TDMA gives each node only its own slot, $1/N$ of the capacity, even if the others are idle.
    3. C is true: after the $n$-th collision, $K$ is chosen from $0$ to $2^n - 1$.
    4. D is false: Wi-Fi uses collision avoidance (CSMA/CA) and link-layer ACKs, because collision detection does not work for radios.
- q: "A switch with an empty table receives a frame on port 1 from MAC A to MAC B. What does it do?"
  options: ["Drops it, because B is unknown", "Sends it only to port 1", "Records that A is on port 1 and floods the frame out of all other ports", "Sends an ARP query for B"]
  answer: C
  solution: |
    1. A self-learning switch first records the **source**: A is reachable through port 1.
    2. The destination B is not in the table, so the switch **floods** the frame out of every port except port 1.
    3. It does not drop unknown destinations (A), never sends a frame back out of its arrival port (B), and switches do not use ARP (D), which maps IP addresses to MAC addresses for hosts.
:::

## Exercises

:::exercise [easy] Even parity
Write `add_parity(bits)` that appends an even-parity bit to a string of `"0"`/`"1"` characters, and
`parity_ok(bits)` that checks a string with its parity bit. Then confirm in code that flipping any
two bits goes undetected.

```python starter
def add_parity(bits):
    pass

def parity_ok(bits):
    pass
```

```python tests
assert add_parity("1011") == "10111"
assert add_parity("1001") == "10010"
assert add_parity("") == "0"
assert parity_ok("10111") and not parity_ok("10110")
word = add_parity("1100101")
flip = lambda s, i: s[:i] + ("0" if s[i] == "1" else "1") + s[i + 1:]
for i in range(len(word)):
    assert not parity_ok(flip(word, i)), "every single flip is detected"
assert parity_ok(flip(flip(word, 0), 3)), "two flips cancel"
```

:::solution
```python
def add_parity(bits):
    return bits + ("1" if bits.count("1") % 2 else "0")

def parity_ok(bits):
    return bits.count("1") % 2 == 0
```
The parity bit makes the number of 1s even. A single flip changes that count by one and makes it odd;
two flips change it by 0 or 2 and leave it even, so they slip through. That weakness against
multiple errors is why links use CRCs instead.
:::
:::

:::exercise [easy] MAC addresses
Write `mac_to_bytes(text)` (accepting `:` or `-` separators, any case) returning 6 bytes,
`bytes_to_mac(b)` returning lower-case colon-separated text, and `kind(b)` returning `"broadcast"`
for `ff:ff:ff:ff:ff:ff`, `"multicast"` if the lowest bit of the first byte is 1, and `"unicast"`
otherwise.

```python starter
def mac_to_bytes(text):
    pass

def bytes_to_mac(b):
    pass

def kind(b):
    pass
```

```python tests
assert mac_to_bytes("3C:22:FB:0A:91:7E") == bytes([0x3c, 0x22, 0xfb, 0x0a, 0x91, 0x7e])
assert mac_to_bytes("3c-22-fb-0a-91-7e") == mac_to_bytes("3c:22:fb:0a:91:7e")
assert bytes_to_mac(b"\x00\x1b\x21\xaa\x00\x01") == "00:1b:21:aa:00:01"
assert kind(mac_to_bytes("ff:ff:ff:ff:ff:ff")) == "broadcast"
assert kind(mac_to_bytes("01:00:5e:00:00:fb")) == "multicast"
assert kind(mac_to_bytes("3c:22:fb:0a:91:7e")) == "unicast"
try:
    mac_to_bytes("3c:22:fb:0a:91")
except ValueError:
    pass
else:
    raise AssertionError("a MAC address has six bytes")
```

:::solution
```python
def mac_to_bytes(text):
    parts = text.replace("-", ":").split(":")
    if len(parts) != 6:
        raise ValueError(f"not a MAC address: {text}")
    return bytes(int(p, 16) for p in parts)

def bytes_to_mac(b):
    return ":".join(f"{x:02x}" for x in b)

def kind(b):
    if b == b"\xff" * 6:
        return "broadcast"
    return "multicast" if b[0] & 1 else "unicast"
```
The lowest bit of the first byte is the **group bit**: frames to addresses with it set are meant for
a group of NICs (multicast), and broadcast is the special group "everyone". The format `{x:02x}`
keeps the leading zero, so byte 10 prints as `0a`.
:::
:::

:::exercise [medium] CRC long division
Write `crc(data_bits, generator)` returning the CRC remainder (a string of `len(generator) - 1`
bits) using XOR long division, and `crc_check(frame_bits, generator)` returning `True` when the
whole frame (data followed by its CRC) leaves a zero remainder when divided by the generator.

```python starter
def crc(data_bits, generator):
    pass

def crc_check(frame_bits, generator):
    pass
```

```python tests
assert crc("101110", "1001") == "011"
assert crc("1101", "101") == "10"
assert crc("11010011101100", "1011") == "100"
f = "101110" + crc("101110", "1001")
assert crc_check(f, "1001")
assert not crc_check("101110010", "1001")
g = "100000111"                                    # CRC-8
data = "1101011011" * 3
frame = data + crc(data, g)
for i in range(len(frame) - 7):                    # every burst of up to 8 flipped bits
    for length in range(1, 9):
        if i + length > len(frame):
            continue
        burst = "".join("1" if b == "0" else "0" for b in frame[i:i + length])
        assert not crc_check(frame[:i] + burst + frame[i + length:], g), "bursts <= r bits must be caught"
```

:::hint
For `crc_check`, divide the whole frame (without appending zeros) and check that the last $r$ bits
of the working copy are all zero. You can share one helper that does the division in place.
:::

:::solution
```python
def divide(bits, generator):
    bits = list(bits)
    for i in range(len(bits) - len(generator) + 1):
        if bits[i] == "1":
            for j, g in enumerate(generator):
                bits[i + j] = "0" if bits[i + j] == g else "1"
    return "".join(bits[-(len(generator) - 1):])

def crc(data_bits, generator):
    return divide(data_bits + "0" * (len(generator) - 1), generator)

def crc_check(frame_bits, generator):
    return set(divide(frame_bits, generator)) == {"0"}
```
The sender divides the data with $r$ zeros appended; the receiver divides the frame as received. The
burst test shows the CRC's key property: every error burst no longer than $r = 8$ bits is caught,
something no simple checksum of that size can promise. The quiz above uses data `1101` and generator
`101`, whose remainder this function confirms is `10`.
:::
:::

:::exercise [medium] Parse an Ethernet frame
Write `parse_frame(frame)` for a frame given **without** its preamble: 6 bytes destination, 6 bytes
source, 2 bytes type, the payload, and a 4-byte frame check sequence (FCS) at the end, which here is
`zlib.crc32` of everything before it, stored **least significant byte first** (`struct` format
`"<I"`). Return a dict with `"dst"` and `"src"` (as colon-separated lower-case text), `"type"` (an
int), `"payload"` (bytes) and `"fcs_ok"` (bool).

```python starter
import struct, zlib

def parse_frame(frame):
    pass
```

```python tests
import struct, zlib
def make(dst, src, etype, payload):
    body = bytes.fromhex(dst.replace(":", "")) + bytes.fromhex(src.replace(":", "")) + struct.pack("!H", etype) + payload
    return body + struct.pack("<I", zlib.crc32(body))

f = make("ff:ff:ff:ff:ff:ff", "3c:22:fb:0a:91:7e", 0x0806, b"\x00" * 46)
d = parse_frame(f)
assert d["dst"] == "ff:ff:ff:ff:ff:ff" and d["src"] == "3c:22:fb:0a:91:7e"
assert d["type"] == 0x0806 and d["payload"] == b"\x00" * 46 and d["fcs_ok"] is True
g = make("00:1b:21:aa:00:01", "3c:22:fb:0a:91:7e", 0x0800, b"IP datagram here")
bad = g[:20] + bytes([g[20] ^ 0x10]) + g[21:]
assert parse_frame(g)["fcs_ok"] and not parse_frame(bad)["fcs_ok"]
assert parse_frame(g)["payload"] == b"IP datagram here"
```

:::solution
```python
import struct, zlib

def parse_frame(frame):
    dst, src = frame[0:6], frame[6:12]
    (etype,) = struct.unpack("!H", frame[12:14])
    payload, fcs = frame[14:-4], frame[-4:]
    mac = lambda b: ":".join(f"{x:02x}" for x in b)
    return {"dst": mac(dst), "src": mac(src), "type": etype, "payload": payload,
            "fcs_ok": struct.unpack("<I", fcs)[0] == zlib.crc32(frame[:-4])}
```
The type `0x0806` marks an ARP message, and a destination of all ones is the broadcast address, so
the first test frame is an ARP query. The header fields are big-endian like every other network
header, while the FCS is stored the other way round, a historical quirk of how Ethernet hardware
shifts out the CRC bits. In practice the NIC checks the FCS and strips it before the operating system
ever sees the frame.
:::
:::

:::exercise [hard] A self-learning switch
Write a class `Switch(ports, aging=300)` with a method `receive(src, dst, in_port, now)` that
returns the **sorted list** of ports the frame is sent out of. Follow the rules from the lesson:
learn (or refresh) `src` on `in_port` at time `now`; for the broadcast destination
`"ff:ff:ff:ff:ff:ff"` or an unknown destination, flood to all ports except `in_port`; for a known
destination on another port, forward to that port only; on the same port, filter (return `[]`).
Entries older than `aging` seconds (that is, learnt at time `t` with `now - t > aging`) count as
unknown.

```python starter
class Switch:
    def __init__(self, ports, aging=300):
        pass

    def receive(self, src, dst, in_port, now):
        pass
```

```python tests
s = Switch(ports=[1, 2, 3, 4])
A, B, C = "aa:aa:aa:aa:aa:aa", "bb:bb:bb:bb:bb:bb", "cc:cc:cc:cc:cc:cc"
BCAST = "ff:ff:ff:ff:ff:ff"
assert s.receive(A, B, 1, now=0) == [2, 3, 4], "B unknown: flood"
assert s.receive(B, A, 2, now=1) == [1], "A was learnt on port 1"
assert s.receive(A, B, 1, now=2) == [2], "B was learnt on port 2"
assert s.receive(C, BCAST, 3, now=3) == [1, 2, 4], "broadcasts are always flooded"
assert s.receive(A, C, 1, now=4) == [3]
assert s.receive(B, A, 1, now=5) == [], "B moved to port 1, same port as A: filter"
assert s.receive(C, B, 3, now=6) == [1], "B's entry was updated to port 1"
s2 = Switch(ports=[1, 2, 3], aging=10)
s2.receive(A, B, 1, now=0)
assert s2.receive(B, A, 2, now=10) == [1], "exactly 10 s old is still valid"
assert s2.receive(C, A, 3, now=11) == [1, 2], "A's entry is 11 s old: expired, flood"
```

:::hint
Store `table[mac] = (port, time_learnt)`. Learn the source **first** (a frame always teaches you
where its sender is), then look up the destination and check its age.
:::

:::solution
```python
class Switch:
    def __init__(self, ports, aging=300):
        self.ports = sorted(ports)
        self.aging = aging
        self.table = {}                       # mac -> (port, time learnt)

    def receive(self, src, dst, in_port, now):
        self.table[src] = (in_port, now)      # learn or refresh the sender
        entry = self.table.get(dst)
        if dst == "ff:ff:ff:ff:ff:ff" or entry is None or now - entry[1] > self.aging:
            return [p for p in self.ports if p != in_port]       # flood
        port = entry[0]
        return [] if port == in_port else [port]                  # filter or forward
```
Notice how the table fills itself: every frame teaches the switch where its sender is, and replies
usually come back quickly, so after a few frames flooding stops. Aging handles hosts that move or
disappear. In the test, B moves to port 1 and the very next frame from B updates the table, which
is why learning on every frame, not only on unknown sources, matters.
:::
:::

:::exercise [hard] Two-dimensional parity that corrects
Write `encode(rows)`, which takes a list of equal-length bit lists and returns a new grid with an
even-parity bit added to the end of each row and then a parity row added at the bottom (the parity
of each column, including the new last column). Then write `correct(grid)` that returns a pair
`(grid, status)`: if every row and column has even parity, return the grid unchanged with `"ok"`;
if exactly one row and one column are odd, flip that bit and return `"corrected"`; otherwise return
the grid unchanged with `"error"` (detected, cannot correct). Do not modify the argument.

```python starter
def encode(rows):
    pass

def correct(grid):
    pass
```

```python tests
data = [[1, 0, 1, 0, 1], [1, 1, 1, 1, 0], [0, 1, 1, 1, 0]]
g = encode(data)
assert g == [[1, 0, 1, 0, 1, 1], [1, 1, 1, 1, 0, 0], [0, 1, 1, 1, 0, 1], [0, 0, 1, 0, 1, 0]], g
assert correct(g) == (g, "ok")
import copy
for r in range(len(g)):
    for c in range(len(g[0])):
        bad = copy.deepcopy(g)
        bad[r][c] ^= 1
        saved = copy.deepcopy(bad)
        fixed, status = correct(bad)
        assert status == "corrected" and fixed == g, f"single error at {(r, c)} not corrected"
        assert bad == saved, "correct() must not modify its argument"
two = copy.deepcopy(g); two[0][0] ^= 1; two[1][2] ^= 1
assert correct(two)[1] == "error", "two errors are detected but not correctable"
same_row = copy.deepcopy(g); same_row[2][0] ^= 1; same_row[2][3] ^= 1
assert correct(same_row)[1] == "error"
```

:::hint
After encoding, every row **and** every column of the full grid has even parity (the corner bit
works out for both). So in `correct`, list the rows with odd sums and the columns with odd sums.
`copy.deepcopy` or a list comprehension `[row[:] for row in grid]` makes a safe copy.
:::

:::solution
```python
def encode(rows):
    grid = [row + [sum(row) % 2] for row in rows]
    grid.append([sum(col) % 2 for col in zip(*grid)])
    return grid

def correct(grid):
    bad_rows = [i for i, row in enumerate(grid) if sum(row) % 2]
    bad_cols = [j for j, col in enumerate(zip(*grid)) if sum(col) % 2]
    if not bad_rows and not bad_cols:
        return grid, "ok"
    if len(bad_rows) == 1 and len(bad_cols) == 1:
        fixed = [row[:] for row in grid]
        fixed[bad_rows[0]][bad_cols[0]] ^= 1
        return fixed, "corrected"
    return grid, "error"
```
A single flipped bit lies at the crossing of exactly one odd row and one odd column, so its position
is known and it can be flipped back: correction without retransmission. Two errors produce two odd
rows or two odd columns (or both), which is detectable but ambiguous. Four errors at the corners of a
rectangle leave every row and column even and go undetected, a reminder that every code has patterns
it misses. Real links use far stronger codes for **forward error correction**, such as the LDPC codes
in Wi-Fi and 5G, built on the same idea of overlapping parity checks.
:::
:::

:::summary
- The link layer moves **frames** across one link: framing, **link access**, sometimes **reliable delivery**, and **error detection**, mostly in the **NIC**.
- **Parity** catches single errors; **2-D parity** can correct one; **CRCs** use modulo-2 polynomial division and catch all bursts up to $r$ bits. Ethernet and Wi-Fi use CRC-32.
- **Multiple access** on broadcast links: partitioning (TDMA, FDMA), random access (slotted ALOHA, max efficiency $1/e$; **CSMA/CD** with **binary exponential backoff**), or taking turns (polling, tokens).
- Every NIC has a 48-bit **MAC address**; **ARP** maps IP addresses to MAC addresses on a subnet; frames for other subnets go to the **gateway's** MAC. MAC addresses change at every hop; IP addresses do not.
- **Switches** are self-learning layer-2 devices that forward, filter and flood by MAC address.
- Wireless links suffer **path loss**, **interference** and **multipath**; SNR trades against rate. Wi-Fi uses **CSMA/CA** with link-layer ACKs and optional **RTS/CTS** because collision detection fails, notably with **hidden terminals**.
- A single web request uses every layer: DHCP, ARP, DNS, routing, TCP and HTTP.
:::
