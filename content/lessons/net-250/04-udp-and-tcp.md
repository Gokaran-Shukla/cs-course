---
title: "The transport layer: UDP and TCP"
minutes: 90
objectives:
  - "Explain how ports multiplex many conversations over one host, and parse a UDP header"
  - "Compute and check the Internet checksum"
  - "Build reliable delivery over a lossy channel from checksums, acknowledgements, timeouts and sequence numbers"
  - "Compare stop-and-wait, Go-Back-N and Selective Repeat, and calculate link utilisation"
  - "Explain TCP's segments, cumulative ACKs, timeout estimation, flow control and connection life cycle"
---

The network layer promises nothing. Packets can be lost when a router's queue overflows, corrupted
by a noisy link, delivered twice, or overtaken by later packets that took a different route. Yet
when you download a 4 GB file, every single byte arrives correct and in order, and if the
connection fails you get a clear error rather than a silently damaged file. How do you build
something perfect on top of something unreliable? The answer, worked out in the 1970s and refined
ever since, is one of the most elegant ideas in computer science, and you can rebuild it from
scratch in an afternoon. That is what this lesson does.

## Multiplexing, ports and UDP

The network layer delivers datagrams from host to host. The transport layer extends this to
**process-to-process** delivery. Many processes on a host share one network connection: gathering
their data, adding headers and handing it down is **multiplexing**; reading the port numbers on
arriving data and handing each piece to the right socket is **demultiplexing**.

**UDP** (User Datagram Protocol) does just that and almost nothing else. Its header is 8 bytes:

```text
 0                16               32
 +----------------+----------------+
 |  source port   |   dest port    |
 +----------------+----------------+
 |     length     |    checksum    |   length counts header + data, in bytes
 +----------------+----------------+
 |          data (payload)         |
```

No connection set-up, no acknowledgements, no retransmission, no ordering, no rate control. Why
would anyone want that? Because some applications are better off without TCP's machinery: DNS
queries fit in one packet and can simply be retried; a video call would rather skip a lost frame
than wait for it; and protocols such as QUIC build their own reliability on top of UDP so they can
evolve without waiting for operating systems to change.

```python run
import struct

payload = b"(a DNS query would be here)"
datagram = struct.pack("!HHHH", 54513, 53, 8 + len(payload), 0x6B2A) + payload

src, dst, length, checksum = struct.unpack("!HHHH", datagram[:8])
payload = datagram[8:length]
print("source port     :", src)
print("destination port:", dst, "(53 = DNS)")
print("length          :", length, "bytes, header included")
print("checksum        :", hex(checksum))
print("payload         :", payload)
```

## The Internet checksum

Bits get flipped on the way: electrical noise, a faulty memory chip in a router, a bug. To detect
this, UDP, TCP and IPv4 carry a 16-bit **checksum**. The sender treats the data as a sequence of
16-bit numbers, adds them using **one's complement arithmetic** (any carry out of the top bit is
added back in at the bottom, called **end-around carry**), and sends the bitwise complement of the
sum. The receiver adds everything, checksum included; if nothing was damaged the result is all ones,
`0xFFFF`.

```python run
def internet_checksum(data):
    if len(data) % 2:
        data += b"\x00"                      # pad odd-length data with a zero byte
    total = 0
    for i in range(0, len(data), 2):
        total += (data[i] << 8) | data[i + 1]
        total = (total & 0xFFFF) + (total >> 16)   # end-around carry
    return ~total & 0xFFFF

words = [0b0110011001100000, 0b0101010101010101, 0b1000111100001100]
data = b"".join(w.to_bytes(2, "big") for w in words)
c = internet_checksum(data)
print("checksum:", format(c, "016b"))

# receiver: add the data and the checksum; all ones means no error detected
print("check   :", format(~internet_checksum(data + c.to_bytes(2, "big")) & 0xFFFF, "016b"))

damaged = bytes([data[0] ^ 0b00000100]) + data[1:]          # flip one bit
print("damaged :", format(~internet_checksum(damaged + c.to_bytes(2, "big")) & 0xFFFF, "016b"))
```

For UDP and TCP the checksum also covers a **pseudo-header** holding the source and destination IP
addresses and the protocol number, so that a datagram delivered to the wrong host is caught too.
The Internet checksum is cheap but weak: swapping two 16-bit words leaves the sum unchanged, and
two errors can cancel out. The link layer adds a much stronger check, the CRC, which you will meet
in lesson 7.

## Building reliable transfer, one problem at a time

Suppose a sender wants to deliver a sequence of packets to a receiver over a channel that may
corrupt or lose them. Let's add mechanisms one at a time, each fixing one problem.

1. **Corruption.** Add a checksum. The receiver replies with an **acknowledgement (ACK)** when a
   packet arrives intact. If a packet arrives damaged, the receiver just discards it.
2. **Loss.** If a packet (or its ACK) is lost, the sender would wait forever. So the sender starts
   a **timer** when it sends; if no ACK arrives before a **timeout**, it **retransmits**.
3. **Duplicates.** If the *ACK* was lost, the receiver got the packet but the sender resends it.
   The receiver must recognise the copy. So each packet carries a **sequence number**; the receiver
   delivers each number once, and re-ACKs duplicates without delivering them. For one packet at a
   time, a single bit is enough: packets alternate 0, 1, 0, 1.

This protocol, sending one packet and waiting for its ACK, is called **stop-and-wait**. Here it is
over a channel that loses packets and ACKs at random:

```python run
import random

def stop_and_wait(messages, loss=0.3, seed=14):
    rng = random.Random(seed)
    expected = 0                    # receiver: the sequence bit it is waiting for
    delivered = []
    sends = 0
    for i, msg in enumerate(messages):
        seq = i % 2                 # alternating bit
        while True:
            sends += 1
            if rng.random() < loss:
                print(f"  send {msg!r:8} seq={seq}  -> LOST; timeout, resend")
                continue
            # the packet arrived
            if seq == expected:
                delivered.append(msg)
                expected = 1 - expected
                note = "delivered"
            else:
                note = "duplicate, not delivered"
            if rng.random() < loss:
                print(f"  send {msg!r:8} seq={seq}  -> arrives ({note}); its ACK is LOST; timeout, resend")
                continue
            print(f"  send {msg!r:8} seq={seq}  -> arrives ({note}); ACK {seq} received")
            break
    return delivered, sends

got, sends = stop_and_wait(["alpha", "beta", "gamma", "delta"])
print("receiver's application got:", got)
print("transmissions:", sends)
```

Even with 30% of packets and ACKs lost, the application receives each message exactly once and in
order. Look at `beta`: its ACK was lost, so the sender resent it, and the receiver recognised the
copy by its sequence bit, acknowledged it again and did not deliver it twice.

### The trouble with stop-and-wait

Stop-and-wait is correct but slow. The sender is busy for $L/R$ seconds putting the packet on the
link and then idle for a whole round trip waiting for the ACK. Its **utilisation**, the fraction
of time the sender is actually sending, is

$$ U = \frac{L/R}{RTT + L/R}. $$

:::example How slow is stop-and-wait?
**Problem.** A link from Turaif to Dublin runs at 1 Gb/s with an RTT of 70 ms. Packets are 1,500
bytes. What throughput does stop-and-wait achieve, and how many packets must be in flight to fill
the link?

**Plan.** Compute $L/R$, then $U$; throughput is $U \cdot R$. To fill the link, the sender must
keep sending for a whole RTT, so the number of packets in flight is $(RTT + L/R) / (L/R)$.

**Solution.**

1. $L/R = 12{,}000 / 10^9 = 12$ µs.
2. $U = 0.012 / (70 + 0.012) \approx 0.00017$.
3. Throughput $= U \cdot R \approx 171$ kb/s, on a gigabit link.

```python run
L, R, rtt = 1500 * 8, 1e9, 0.070
t = L / R
U = t / (rtt + t)
print(f"transmission time : {t*1e6:.0f} us")
print(f"utilisation       : {U:.6f}")
print(f"throughput        : {U * R / 1e3:.0f} kb/s out of {R/1e6:.0f} Mb/s")
print(f"packets in flight needed to fill the link: {(rtt + t) / t:.0f}")
print(f"that is {(rtt + t) / t * 1500 / 1e6:.1f} MB unacknowledged at any moment")
```

**Check.** About 5,800 packets, roughly 8.75 MB, must be "in the pipe" at once. The product of rate
and round-trip time, $R \cdot RTT$, is called the **bandwidth-delay product**: it is how much data
fits in the network between sender and receiver. Any protocol that keeps less than that in flight
leaves the link partly idle.
:::

## Pipelining: Go-Back-N and Selective Repeat

The fix is **pipelining**: let the sender have up to $W$ unacknowledged packets in flight at once,
where $W$ is the **window size**. Sequence numbers now need a bigger range, and both sides need
buffers. The window slides forward as ACKs arrive:

```text
 sequence numbers:  0  1  2  3 [ 4  5  6  7  8  9 ] 10 11 12 ...
                    acked      base       next     not yet allowed
                               |<----- window W = 6 ---->|
                               sent, unacked | usable, not yet sent
```

When a packet is lost, there are two classic ways to recover:

* **Go-Back-N (GBN).** The receiver accepts only the next in-order packet and discards anything
  after a gap; its ACKs are **cumulative** ("I have everything up to $n$"). On a timeout, the
  sender resends **every** unacknowledged packet. Simple receivers, but one loss can cost a whole
  window of retransmissions.
* **Selective Repeat (SR).** The receiver buffers out-of-order packets and ACKs each one
  individually; the sender keeps a timer per packet and resends **only** the lost ones. Less
  waste, more bookkeeping. One subtle rule: the window must be at most half the sequence-number
  space, or the receiver cannot tell a new packet from a retransmitted old one with the same number.

To compare them we can use a simple round-based model: in each round the sender transmits the
packets it is allowed to; some are lost (the set `lost` lists which *transmissions*, counted from
0, are lost); then the window moves on. Here is Go-Back-N:

```python run
def go_back_n(n, W, lost):
    """Round model of Go-Back-N. Returns (transmissions, rounds)."""
    base, count, rounds = 0, 0, 0
    while base < n:
        rounds += 1
        expected = base
        line = []
        for seq in range(base, min(base + W, n)):
            ok = count not in lost
            count += 1
            if ok and seq == expected:
                expected += 1                    # in order: accept
                line.append(f"{seq}")
            else:
                line.append(f"{seq}{'x' if not ok else '-'}")   # x lost, - discarded
        print(f"  round {rounds}: sent {' '.join(line):30} -> receiver has 0..{expected - 1}")
        base = expected                          # cumulative ACK moves the window
    return count, rounds

print("Go-Back-N, 10 packets, window 4, transmission #1 lost:")
print("  result:", go_back_n(10, 4, lost={1}))
```

Losing transmission 1 (packet 1) meant packets 2 and 3 were thrown away even though they arrived
safely, so they had to be sent again. In the exercises you will write Selective Repeat in the same
model and see the difference.

## TCP: reliable transfer in practice

**TCP** (Transmission Control Protocol) is a pipelined reliable protocol with a few twists. Its
unit is the **segment**, with a header of at least 20 bytes:

```text
 0                 16                32
 +-----------------+-----------------+
 |   source port   |    dest port    |
 +-----------------+-----------------+
 |          sequence number          |   number of the first data byte in this segment
 +-----------------------------------+
 |      acknowledgement number       |   next byte expected from the other side
 +-------+-------+-----------------+
 |offset | flags |   receive window  |   offset: header length in 32-bit words
 +-------+-------+-----------------+
 |    checksum     | urgent pointer  |
 +-----------------+-----------------+
 |   options (if offset > 5), data   |
```

The flags are single bits: **SYN** (synchronise: open a connection), **ACK** (the acknowledgement
number is valid), **FIN** (finished sending), **RST** (reset: abort), **PSH** (push data to the
application now), plus URG, ECE and CWR.

```python run
import struct

segment = bytes.fromhex("c35a 01bb 0000 03e8 0000 07d0 5018 ffff 0000 0000") + b"GET / HTTP/1.1\r\n"

sport, dport, seq, ack, off_byte, flags, window, csum, urg = struct.unpack("!HHIIBBHHH", segment[:20])
header_len = (off_byte >> 4) * 4
names = [n for bit, n in [(0x01, "FIN"), (0x02, "SYN"), (0x04, "RST"), (0x08, "PSH"),
                          (0x10, "ACK"), (0x20, "URG"), (0x40, "ECE"), (0x80, "CWR")] if flags & bit]
data = segment[header_len:]
print(f"ports {sport} -> {dport}, seq {seq}, ack {ack}, header {header_len} bytes")
print("flags:", names, " receive window:", window)
print("data:", data, f"({len(data)} bytes)")
print("next segment from this side will start at seq", seq + len(data))
```

Things to notice about TCP:

* **Sequence numbers count bytes, not segments.** A segment with sequence number 1000 carrying 16
  bytes holds bytes 1000 to 1015; the next starts at 1016. Each side picks a random **initial
  sequence number (ISN)** when the connection opens, which makes it hard for an attacker to inject
  fake segments.
* **ACKs are cumulative** and carry the number of the **next byte expected**. ACK 1016 means "I
  have everything before byte 1016". ACKs usually ride on data segments going the other way
  (**piggybacking**).
* **Retransmission** is a hybrid of GBN and SR. The receiver buffers out-of-order segments (like
  SR); the sender keeps one timer, for the oldest unacknowledged segment, and on a timeout resends
  only that segment. **Fast retransmit**: if the sender receives three **duplicate ACKs** (the same
  ACK number again, which the receiver sends for each out-of-order arrival), a segment was almost
  certainly lost, so it resends it at once without waiting for the timer.

### How long to wait: estimating the round-trip time

Set the timeout too short and TCP resends packets that were merely slow; too long and it reacts
slowly to real losses. RTTs vary from microseconds in a data centre to seconds over a satellite
link, and they change during a connection. So TCP measures them. Each new sample $R'$ (the time
from sending a segment to receiving its ACK, never measured on retransmitted segments) updates a
smoothed average and a measure of variation, both **exponentially weighted moving averages**
(the standard values are $\alpha = 1/8$, $\beta = 1/4$):

$$ \text{RTTVAR} \leftarrow (1-\beta)\,\text{RTTVAR} + \beta\,|\text{SRTT} - R'| $$
$$ \text{SRTT} \leftarrow (1-\alpha)\,\text{SRTT} + \alpha R' $$
$$ \text{RTO} = \text{SRTT} + 4\,\text{RTTVAR}. $$

The very first sample sets $\text{SRTT} = R'$ and $\text{RTTVAR} = R'/2$. The **retransmission
timeout (RTO)** is the average plus a safety margin of four times the variation, so a jittery path
gets a generous timeout and a steady one a tight timeout. After each timeout TCP also doubles the
RTO (**exponential backoff**), so a collapsed network is not flooded with retransmissions.

### Flow control

The receiver's application may read slowly, and the receiving socket has a limited buffer. To stop
a fast sender from overflowing it, every segment advertises the **receive window**: how many more
bytes the receiver can buffer. The sender keeps the amount of unacknowledged data in flight at most
the receive window. This is **flow control**: protecting the receiver. Protecting the *network* is
a different problem, congestion control, and has the next lesson to itself.

### Opening and closing a connection

A TCP connection starts with the **three-way handshake**, which lets each side tell the other its
initial sequence number and confirm that the other heard it:

```text
 client                                          server (LISTEN)
   | --- SYN, seq=x ------------------------------> |
   | <------------------ SYN+ACK, seq=y, ack=x+1 -- |   SYN_RECEIVED
   | --- ACK, seq=x+1, ack=y+1 -------------------> |   ESTABLISHED
 ESTABLISHED (data can flow in both directions)
```

A SYN counts as one byte of sequence space, which is why the ACK is $x + 1$. Closing is done in
each direction separately, with FIN segments, each acknowledged. The side that closes first waits
in **TIME_WAIT** for twice the maximum segment lifetime (often a minute or more in total) before
forgetting the connection, so that a delayed final ACK can be repeated and stray old segments die
out. That waiting state is why a server restarted too quickly finds its port "already in use".

Each endpoint follows a state machine. Here are the main transitions, encoded as a dictionary:

```python run
TRANSITIONS = {
    ("CLOSED", "passive_open"):     ("LISTEN", None),
    ("CLOSED", "active_open"):      ("SYN_SENT", "SYN"),
    ("LISTEN", "rcv_SYN"):          ("SYN_RECEIVED", "SYN+ACK"),
    ("SYN_SENT", "rcv_SYN+ACK"):    ("ESTABLISHED", "ACK"),
    ("SYN_RECEIVED", "rcv_ACK"):    ("ESTABLISHED", None),
    ("ESTABLISHED", "close"):       ("FIN_WAIT_1", "FIN"),
    ("ESTABLISHED", "rcv_FIN"):     ("CLOSE_WAIT", "ACK"),
    ("FIN_WAIT_1", "rcv_ACK"):      ("FIN_WAIT_2", None),
    ("FIN_WAIT_1", "rcv_FIN"):      ("CLOSING", "ACK"),
    ("FIN_WAIT_2", "rcv_FIN"):      ("TIME_WAIT", "ACK"),
    ("CLOSING", "rcv_ACK"):         ("TIME_WAIT", None),
    ("CLOSE_WAIT", "close"):        ("LAST_ACK", "FIN"),
    ("LAST_ACK", "rcv_ACK"):        ("CLOSED", None),
    ("TIME_WAIT", "timeout"):       ("CLOSED", None),
}

def run(events, state="CLOSED"):
    for ev in events:
        if (state, ev) not in TRANSITIONS:
            print(f"  {state:13s} --{ev}--> not allowed!")
            return
        new, send = TRANSITIONS[(state, ev)]
        print(f"  {state:13s} --{ev:12s}--> {new:13s}" + (f" send {send}" if send else ""))
        state = new

print("client:")
run(["active_open", "rcv_SYN+ACK", "close", "rcv_ACK", "rcv_FIN", "timeout"])
print("server:")
run(["passive_open", "rcv_SYN", "rcv_ACK", "rcv_FIN", "close", "rcv_ACK"])
```

:::example Following sequence and acknowledgement numbers
**Problem.** A client with ISN 1000 connects to a server with ISN 5000. The client sends 100 bytes
and then 200 bytes; the server replies with 50 bytes, acknowledging both. List each segment's
sequence and acknowledgement numbers.

**Plan.** The SYN uses one sequence number. Each data segment's `seq` is the number of its first
byte; each `ack` is the next byte expected from the other side.

**Solution.**

```python run
c_seq, s_seq = 1000, 5000
log = []
log.append(("C->S", "SYN", c_seq, None, 0)); c_seq += 1          # SYN uses one number
log.append(("S->C", "SYN+ACK", s_seq, c_seq, 0)); s_seq += 1
log.append(("C->S", "ACK", c_seq, s_seq, 0))
for size in (100, 200):
    log.append(("C->S", "ACK (data)", c_seq, s_seq, size)); c_seq += size
log.append(("S->C", "ACK (data)", s_seq, c_seq, 50)); s_seq += 50
log.append(("C->S", "ACK", c_seq, s_seq, 0))
print(f"{'dir':5} {'flags':11} {'seq':>5} {'ack':>5} {'bytes':>5}")
for d, f, s, a, n in log:
    print(f"{d:5} {f:11} {s:5} {str(a or '-'):>5} {n:5}")
```

**Check.** The client's data bytes are numbered 1001 to 1300, so the server's ACK is 1301, "send me
byte 1301 next". The server's 50 bytes are 5001 to 5050, so the client acknowledges with 5051. The
handshake's final ACK and the first data segment share sequence number 1001 because a bare ACK
carries no data and uses no sequence space.
:::

:::warning Common mistakes
1. **Counting segments instead of bytes.** TCP numbers bytes. The next sequence number is the
   current one plus the number of data bytes (plus one for a SYN or FIN).
2. **Reading the ACK number as "the last byte received".** It is the **next byte expected**.
3. **Thinking UDP is unreliable "by accident".** It is deliberately minimal; reliability, if
   needed, is added by the application (as DNS and QUIC do).
4. **Confusing flow control with congestion control.** Flow control protects the receiver's buffer
   (the receive window); congestion control protects the network (next lesson).
5. **Forgetting the end-around carry** in the Internet checksum, or forgetting to pad odd-length
   data with a zero byte.
6. **Measuring RTT on retransmitted segments.** You cannot tell which copy the ACK belongs to, so
   TCP ignores those samples (Karn's algorithm).
7. **Making the Selective Repeat window too big.** It must be at most half the sequence-number space.
:::

:::quiz Quick check
- q: "A TCP segment has sequence number 2000 and carries 500 bytes. What acknowledgement number does the receiver send if this segment and all earlier data arrived?"
  options: ["2000", "2499", "2500", "2501"]
  answer: C
  solution: |
    1. The segment holds bytes 2000 to 2499.
    2. The ACK number is the **next byte expected**, so it is 2500.
    3. 2499 (B) is the last byte received, a common mix-up. 2501 (D) adds one too many. 2000 (A) would mean the segment was not received.
- q: "Why does stop-and-wait need sequence numbers at all?"
  options: ["To detect corrupted packets", "So the receiver can recognise a retransmitted duplicate after a lost ACK", "To measure the round-trip time", "To tell the sender the receive window"]
  answer: B
  solution: |
    1. If an ACK is lost, the sender times out and resends a packet the receiver already has.
    2. Without a sequence number the receiver would deliver it twice. The (alternating) sequence bit lets it see that this is a duplicate, re-ACK it and discard it.
    3. Corruption (A) is detected by the checksum. RTT (C) is measured with timestamps. The receive window (D) is a separate header field.
- q: "Which statements are true of Go-Back-N compared with Selective Repeat? Select all that apply."
  type: multi
  options: ["GBN receivers discard packets that arrive after a gap", "GBN may retransmit packets that had arrived safely", "SR sends cumulative ACKs only", "SR needs buffers at the receiver for out-of-order packets"]
  answer: [A, B, D]
  solution: |
    1. A is true: a GBN receiver only accepts the next in-order packet.
    2. B is true: because the later packets were discarded, the sender resends the whole window, including packets that arrived safely.
    3. C is false: SR acknowledges each packet individually; cumulative ACKs are GBN's (and TCP's) style.
    4. D is true: SR keeps out-of-order packets until the gap is filled.
- q: "On a 100 Mb/s link with RTT 20 ms, what is the bandwidth-delay product?"
  options: ["2 Mb (250 kB)", "5 Mb", "2,000 Mb", "200 kb"]
  answer: A
  solution: |
    1. Bandwidth-delay product is $R \times RTT = 10^8 \times 0.02 = 2 \times 10^6$ bits.
    2. That is 2 Mb, or 250 kB: the amount of data that must be in flight to keep the link busy.
    3. B divides instead of multiplying; C forgets to convert milliseconds to seconds; D is ten times too small.
:::

## Exercises

:::exercise [easy] Parse a UDP datagram
Write `parse_udp(data)` that returns a dict with keys `"src"`, `"dst"`, `"length"`, `"checksum"`
and `"payload"` (exactly `length - 8` bytes of data after the header). Raise `ValueError` if the
data is shorter than 8 bytes or shorter than the length field says.

```python starter
import struct

def parse_udp(data):
    pass
```

```python tests
d = parse_udp(bytes.fromhex("1f90 0035 000d 0000") + b"hello" + b"junk")
assert d == {"src": 8080, "dst": 53, "length": 13, "checksum": 0, "payload": b"hello"}, d
assert parse_udp(bytes.fromhex("0001 0002 0008 abcd"))["payload"] == b""
for bad in [b"\x00" * 7, bytes.fromhex("0001 0002 0010 0000") + b"abc"]:
    try:
        parse_udp(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("truncated datagrams must be rejected")
```

:::solution
```python
import struct

def parse_udp(data):
    if len(data) < 8:
        raise ValueError("shorter than a UDP header")
    src, dst, length, checksum = struct.unpack("!HHHH", data[:8])
    if length < 8 or len(data) < length:
        raise ValueError("length field does not match the data")
    return {"src": src, "dst": dst, "length": length,
            "checksum": checksum, "payload": data[8:length]}
```
The length field, not the size of the buffer, says where the datagram ends: the lower layer may hand
over extra bytes (Ethernet pads short frames to a minimum size, for example). A checksum of 0 in
IPv4 UDP means "not computed".
:::
:::

:::exercise [easy] TCP flags
Write `decode_flags(byte)` returning the list of flag names set in a TCP flags byte, in the order
`FIN, SYN, RST, PSH, ACK, URG, ECE, CWR` (bit 0 to bit 7), and `encode_flags(names)` doing the
reverse.

```python starter
FLAG_NAMES = ["FIN", "SYN", "RST", "PSH", "ACK", "URG", "ECE", "CWR"]

def decode_flags(byte):
    pass

def encode_flags(names):
    pass
```

```python tests
assert decode_flags(0x02) == ["SYN"]
assert decode_flags(0x12) == ["SYN", "ACK"]
assert decode_flags(0x18) == ["PSH", "ACK"]
assert decode_flags(0) == []
assert encode_flags(["ACK", "FIN"]) == 0x11
assert encode_flags([]) == 0
for b in range(256):
    assert encode_flags(decode_flags(b)) == b
```

:::solution
```python
FLAG_NAMES = ["FIN", "SYN", "RST", "PSH", "ACK", "URG", "ECE", "CWR"]

def decode_flags(byte):
    return [name for i, name in enumerate(FLAG_NAMES) if byte & (1 << i)]

def encode_flags(names):
    value = 0
    for name in names:
        value |= 1 << FLAG_NAMES.index(name)
    return value
```
Bit $i$ has value $2^i$, so `1 << i` builds a mask and `&` tests it. `0x12` is `0b00010010`: bits 1
and 4, SYN and ACK, the second step of the handshake. Testing that encoding undoes decoding for all
256 values is a cheap way to be sure both directions are right.
:::
:::

:::exercise [medium] Compute and check the checksum
Write `internet_checksum(data)` (pad odd-length data with a zero byte, use end-around carry, return
the complement) and `is_valid(data_with_checksum)` that returns `True` when the data followed by its
2-byte checksum sums to `0xFFFF`.

```python starter
def internet_checksum(data):
    pass

def is_valid(data_with_checksum):
    pass
```

```python tests
words = [0b0110011001100000, 0b0101010101010101, 0b1000111100001100]
data = b"".join(w.to_bytes(2, "big") for w in words)
assert internet_checksum(data) == 0b1011010100111101
assert internet_checksum(b"") == 0xFFFF
assert internet_checksum(b"\xff\xff\x00\x01") == 0xFFFE, "0xFFFF + 1 wraps round to 0x0001"
assert internet_checksum(b"\x01") == internet_checksum(b"\x01\x00"), "odd lengths are padded"
for msg in [data, b"hello world!", b"\x00" * 10, bytes(range(200))]:
    c = internet_checksum(msg if len(msg) % 2 == 0 else msg + b"\x00")
    framed = (msg if len(msg) % 2 == 0 else msg + b"\x00") + c.to_bytes(2, "big")
    assert is_valid(framed)
    broken = bytes([framed[0] ^ 1]) + framed[1:]
    assert not is_valid(broken), "a single flipped bit must be detected"
```

:::hint
Validity check: the one's complement sum of everything (data plus checksum) is `0xFFFF`, which is
the same as saying the checksum of everything is `0`.
:::

:::solution
```python
def ones_sum(data):
    if len(data) % 2:
        data += b"\x00"
    total = 0
    for i in range(0, len(data), 2):
        total += (data[i] << 8) | data[i + 1]
        total = (total & 0xFFFF) + (total >> 16)
    return total

def internet_checksum(data):
    return ~ones_sum(data) & 0xFFFF

def is_valid(data_with_checksum):
    return ones_sum(data_with_checksum) == 0xFFFF
```
If $S$ is the sum of the data, the checksum is $\bar S = \text{0xFFFF} - S$, and adding it gives
exactly `0xFFFF`. The end-around carry is what makes this one's complement arithmetic: a carry out of
the top is worth $2^{16} \equiv 1$, so it is added back at the bottom. One property worth noticing:
the sum does not depend on byte order of the 16-bit words as long as both ends use the same one, so
the checksum can be computed fast on any processor.
:::
:::

:::exercise [medium] A TCP round-trip estimator
Write a class `RttEstimator` following the rules in the lesson: the first sample sets
`srtt = r` and `rttvar = r / 2`; later samples update `rttvar` (using the **old** `srtt`) then
`srtt`, with $\alpha = 1/8$ and $\beta = 1/4$. `rto()` returns `srtt + 4 * rttvar`, but never less
than `min_rto` (default 1.0 second). `backoff()` doubles the current timeout (it is reset by the
next sample).

```python starter
class RttEstimator:
    def __init__(self, min_rto=1.0):
        pass

    def sample(self, r):
        pass

    def rto(self):
        pass

    def backoff(self):
        pass
```

```python tests
e = RttEstimator(min_rto=0.0)
e.sample(0.100)
assert abs(e.srtt - 0.100) < 1e-12 and abs(e.rttvar - 0.050) < 1e-12
assert abs(e.rto() - 0.300) < 1e-12
e.sample(0.200)
assert abs(e.rttvar - (0.75 * 0.050 + 0.25 * 0.100)) < 1e-12, "rttvar uses the OLD srtt"
assert abs(e.srtt - (0.875 * 0.100 + 0.125 * 0.200)) < 1e-12
assert abs(e.rto() - (e.srtt + 4 * e.rttvar)) < 1e-12
e.backoff(); e.backoff()
assert abs(e.rto() - 4 * (e.srtt + 4 * e.rttvar)) < 1e-12, "two backoffs multiply by 4"
e.sample(0.125)
assert abs(e.rto() - (e.srtt + 4 * e.rttvar)) < 1e-12, "a new sample resets the backoff"
f = RttEstimator()
f.sample(0.010)
assert f.rto() == 1.0, "never below min_rto"
```

:::solution
```python
class RttEstimator:
    def __init__(self, min_rto=1.0):
        self.min_rto = min_rto
        self.srtt = None
        self.rttvar = None
        self.factor = 1

    def sample(self, r):
        if self.srtt is None:
            self.srtt, self.rttvar = r, r / 2
        else:
            self.rttvar = 0.75 * self.rttvar + 0.25 * abs(self.srtt - r)
            self.srtt = 0.875 * self.srtt + 0.125 * r
        self.factor = 1

    def rto(self):
        return max(self.min_rto, self.srtt + 4 * self.rttvar) * self.factor

    def backoff(self):
        self.factor *= 2
```
Updating `rttvar` before `srtt` matters: the variation measures how far the new sample is from what
we *expected*, which is the old average. The 1-second minimum, from the standard, guards against
spurious retransmissions when a path is briefly very steady; data-centre TCP stacks lower it because
their RTTs are microseconds.
:::
:::

:::exercise [hard] Selective Repeat in the round model
Write `selective_repeat(n, W, lost)` in the same round model as the lesson's `go_back_n`: in each
round the sender transmits every **not-yet-acknowledged** packet with a sequence number in
`[base, base + W)`, in increasing order, counting transmissions from 0 across all rounds; a
transmission whose count is in `lost` is lost; every other packet is received, buffered and
acknowledged individually. After the round, `base` moves to the lowest unacknowledged sequence
number. Return `(transmissions, rounds)`.

```python starter
def selective_repeat(n, W, lost):
    pass
```

```python tests
assert selective_repeat(10, 4, set()) == (10, 3)
assert selective_repeat(10, 4, {1}) == (11, 4), "only packet 1 is resent"
assert selective_repeat(1, 5, {0, 1, 2}) == (4, 4)
# compare with Go-Back-N on the same losses
def go_back_n(n, W, lost):
    base, count, rounds = 0, 0, 0
    while base < n:
        rounds += 1
        expected = base
        for seq in range(base, min(base + W, n)):
            ok = count not in lost
            count += 1
            if ok and seq == expected:
                expected += 1
        base = expected
    return count, rounds
import random
rng = random.Random(5)
lost = {i for i in range(400) if rng.random() < 0.1}
sr, gbn = selective_repeat(100, 8, lost), go_back_n(100, 8, lost)
assert sr[0] < gbn[0], f"SR should need fewer transmissions: {sr} vs {gbn}"
assert sr[0] >= 100
```

:::hint
Keep a set `acked`. In each round loop over `range(base, min(base + W, n))`, skip sequence numbers
already in `acked`, and add the received ones. Then advance `base` while `base in acked`.
:::

:::solution
```python
def selective_repeat(n, W, lost):
    acked = set()
    base = count = rounds = 0
    while base < n:
        rounds += 1
        for seq in range(base, min(base + W, n)):
            if seq in acked:
                continue
            if count not in lost:
                acked.add(seq)
            count += 1
        while base in acked:
            base += 1
    return count, rounds
```
With one loss in ten packets, SR sends 11 packets in total, GBN 13 (it resends 1, 2 and 3). The
gap widens with the window: GBN wastes up to $W - 1$ transmissions per loss, SR none. That is why
TCP receivers buffer out-of-order data, and why modern TCP adds **selective acknowledgements
(SACK)**, an option that tells the sender exactly which blocks arrived.
:::
:::

:::exercise [hard] Two TCP endpoints talking
Using the `TRANSITIONS` table from the lesson (in the starter), write a class `Endpoint` with
`state` (starting `"CLOSED"`) and `handle(event)`, which applies a transition and returns the
segment to send (`"SYN"`, `"SYN+ACK"`, `"ACK"`, `"FIN"` or `None`). Raise `ValueError` for an event
not allowed in the current state. Then write `connect_and_close()` that creates a client and a
server, delivers every segment one side sends to the other as the event `"rcv_" + segment`, and
drives a full connection: server passive open, client active open, then the client closes, then the
server closes, and finally the client's TIME_WAIT times out. Return the list of
`(sender, segment)` pairs in the order sent.

```python starter
TRANSITIONS = {
    ("CLOSED", "passive_open"):     ("LISTEN", None),
    ("CLOSED", "active_open"):      ("SYN_SENT", "SYN"),
    ("LISTEN", "rcv_SYN"):          ("SYN_RECEIVED", "SYN+ACK"),
    ("SYN_SENT", "rcv_SYN+ACK"):    ("ESTABLISHED", "ACK"),
    ("SYN_RECEIVED", "rcv_ACK"):    ("ESTABLISHED", None),
    ("ESTABLISHED", "close"):       ("FIN_WAIT_1", "FIN"),
    ("ESTABLISHED", "rcv_FIN"):     ("CLOSE_WAIT", "ACK"),
    ("FIN_WAIT_1", "rcv_ACK"):      ("FIN_WAIT_2", None),
    ("FIN_WAIT_1", "rcv_FIN"):      ("CLOSING", "ACK"),
    ("FIN_WAIT_2", "rcv_FIN"):      ("TIME_WAIT", "ACK"),
    ("CLOSING", "rcv_ACK"):         ("TIME_WAIT", None),
    ("CLOSE_WAIT", "close"):        ("LAST_ACK", "FIN"),
    ("LAST_ACK", "rcv_ACK"):        ("CLOSED", None),
    ("TIME_WAIT", "timeout"):       ("CLOSED", None),
}

class Endpoint:
    def __init__(self, name):
        pass

    def handle(self, event):
        pass

def connect_and_close():
    pass
```

```python tests
TRANSITIONS = {
    ("CLOSED", "passive_open"):     ("LISTEN", None),
    ("CLOSED", "active_open"):      ("SYN_SENT", "SYN"),
    ("LISTEN", "rcv_SYN"):          ("SYN_RECEIVED", "SYN+ACK"),
    ("SYN_SENT", "rcv_SYN+ACK"):    ("ESTABLISHED", "ACK"),
    ("SYN_RECEIVED", "rcv_ACK"):    ("ESTABLISHED", None),
    ("ESTABLISHED", "close"):       ("FIN_WAIT_1", "FIN"),
    ("ESTABLISHED", "rcv_FIN"):     ("CLOSE_WAIT", "ACK"),
    ("FIN_WAIT_1", "rcv_ACK"):      ("FIN_WAIT_2", None),
    ("FIN_WAIT_1", "rcv_FIN"):      ("CLOSING", "ACK"),
    ("FIN_WAIT_2", "rcv_FIN"):      ("TIME_WAIT", "ACK"),
    ("CLOSING", "rcv_ACK"):         ("TIME_WAIT", None),
    ("CLOSE_WAIT", "close"):        ("LAST_ACK", "FIN"),
    ("LAST_ACK", "rcv_ACK"):        ("CLOSED", None),
    ("TIME_WAIT", "timeout"):       ("CLOSED", None),
}

e = Endpoint("c")
assert e.state == "CLOSED"
assert e.handle("active_open") == "SYN" and e.state == "SYN_SENT"
try:
    e.handle("close")
except ValueError:
    pass
else:
    raise AssertionError("close is not allowed in SYN_SENT in this table")
trace = connect_and_close()
assert trace == [("client", "SYN"), ("server", "SYN+ACK"), ("client", "ACK"),
                 ("client", "FIN"), ("server", "ACK"), ("server", "FIN"), ("client", "ACK")], trace
```

:::hint
Write a helper `send(sender, receiver, segment)` that, if `segment` is not `None`, appends
`(sender.name, segment)` to the trace and calls `receiver.handle("rcv_" + segment)`, then
recursively sends whatever that returns back the other way. Then `connect_and_close` is just the
four application events in order, each followed by delivering its segment.
:::

:::solution
```python
class Endpoint:
    def __init__(self, name):
        self.name = name
        self.state = "CLOSED"

    def handle(self, event):
        key = (self.state, event)
        if key not in TRANSITIONS:
            raise ValueError(f"{self.name}: {event} not allowed in {self.state}")
        self.state, segment = TRANSITIONS[key]
        return segment

def connect_and_close():
    client, server = Endpoint("client"), Endpoint("server")
    trace = []

    def send(sender, receiver, segment):
        while segment is not None:
            trace.append((sender.name, segment))
            segment = receiver.handle("rcv_" + segment)
            sender, receiver = receiver, sender      # any reply goes back the other way

    server.handle("passive_open")
    send(client, server, client.handle("active_open"))
    send(client, server, client.handle("close"))
    send(server, client, server.handle("close"))
    client.handle("timeout")
    assert client.state == server.state == "CLOSED"
    return trace
```
The handshake is three segments and the close four, because each direction is closed separately:
after the client's FIN the connection is **half-closed**, and the server could keep sending data
before it closes too. Structuring a protocol as an explicit table of (state, event) transitions,
as real TCP implementations do, makes illegal sequences impossible to miss: anything not in the
table is an error.
:::
:::

:::summary
- The transport layer gives **process-to-process** delivery by **multiplexing** with port numbers. **UDP** adds only ports, a length and a checksum: 8 bytes of header.
- The **Internet checksum** is the complement of the one's complement sum of 16-bit words (with **end-around carry**); it detects most, not all, corruption.
- Reliable transfer is built from **checksums**, **ACKs**, **timeouts with retransmission** and **sequence numbers** (to discard duplicates).
- **Stop-and-wait** has utilisation $\frac{L/R}{RTT + L/R}$; filling a link needs a **bandwidth-delay product** of data in flight, hence **pipelining** with a **window**: **Go-Back-N** (cumulative ACKs, resend the window) or **Selective Repeat** (individual ACKs, resend only losses).
- **TCP** numbers **bytes**; its ACKs are **cumulative** and name the **next byte expected**; it uses **fast retransmit** on three duplicate ACKs and a timeout of **SRTT + 4·RTTVAR** with exponential backoff.
- **Flow control** (the receive window) protects the receiver; the **three-way handshake** opens a connection, FINs close each direction, and **TIME_WAIT** lingers after the close.
:::
