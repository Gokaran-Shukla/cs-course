---
title: "QUIC and modern transport"
minutes: 120
objectives:
  - "Explain why QUIC was built over UDP and in user space, and what ossification means for protocol design"
  - "Describe QUIC's packets, connection IDs, packet number spaces, frames and variable-length integers, and encode ACK ranges"
  - "Compare handshake latency for TCP with TLS, QUIC and 0-RTT, and explain address validation, amplification limits and connection migration"
  - "Implement QUIC's RTT estimation and loss detection rules"
  - "Explain model-based congestion control (BBR), simulate it against loss-based control, and survey L4S, Copa, PCC and learned controllers"
---

You are on a train, streaming a video over a phone. The train enters a station and your phone
switches from mobile data to the station's Wi-Fi. Your IP address changes, and every TCP
connection the phone had open dies with it: TCP names a connection by its four addresses and
ports, so a new address means a new connection, a new handshake and a stalled video. On a QUIC
connection, the same switch costs one round trip of checking and nothing else; the connection
carries on, because QUIC names connections by an identifier of its own. That is one of a dozen
changes QUIC makes to the transport layer. In net-350 you saw what QUIC gives HTTP/3 (streams
without head-of-line blocking and a faster handshake). This lesson opens the protocol itself:
its packets and acknowledgements, its handshake, the precise rules it uses to decide that a packet
is lost, and the congestion control that runs on top, in particular BBR, which models the network
instead of waiting for it to drop packets.

## Why a new transport, and why over UDP

By 2010 TCP had three problems that could not be fixed inside TCP.

* **Head-of-line blocking.** TCP delivers one ordered byte stream. HTTP/2 multiplexes many
  requests over it, so one lost packet stalls all of them (net-350).
* **Handshake latency.** A TCP handshake (1 RTT) followed by TLS (1 RTT for TLS 1.3, 2 for TLS
  1.2) delays the first request by two or three round trips, which on a 100 ms mobile path is most
  of the time a small page takes to load.
* **Ossification.** Middleboxes (firewalls, NATs, load balancers, "accelerators") inspect and
  rewrite TCP headers and drop packets with options they do not know. Extensions such as TCP Fast
  Open and Multipath TCP struggled to deploy because the network itself had frozen TCP's wire
  format. And TCP lives in operating-system kernels, which update slowly: a new congestion
  controller could take years to reach most phones.

QUIC answers all three. It runs over **UDP**, which middleboxes pass through with little
inspection; it implements streams, reliability and congestion control itself, in a **user-space
library** that an application can update with its next release; and it **encrypts almost
everything**, including most of the header, so that middleboxes cannot come to depend on (and
then freeze) any field. Encryption here is a deliberate defence against ossification, not only a
privacy feature. The design and its first years of deployment are described in "The QUIC
Transport Protocol: Design and Internet-Scale Deployment" (Langley et al., SIGCOMM 2017); the IETF
standard is RFC 9000 (transport), RFC 9001 (TLS) and RFC 9002 (loss detection and congestion
control), all from 2021.

## Inside a QUIC connection

A QUIC **connection** is identified not by addresses but by **connection IDs**: each endpoint
chooses the IDs that its peer must put in packets sent to it. Because the ID does not depend on
the address, a connection survives a change of address (**connection migration**) and a NAT that
silently changes the client's port (**NAT rebinding**). Load balancers can route on the ID, and an
endpoint can switch to a fresh ID when it changes networks, so that an observer cannot link the
old and new paths.

Each UDP datagram carries one or more **QUIC packets**. There are two header forms:

* **Long headers** during the handshake (packet types Initial, 0-RTT, Handshake and Retry), which
  carry the version and both connection IDs.
* **Short headers** afterwards, which carry only the destination connection ID and a packet number,
  to save bytes.

Every packet's payload is encrypted and authenticated, and the packet number and some header bits
are additionally masked by **header protection**. Inside the payload is a sequence of **frames**:

| Frame | Purpose |
|---|---|
| `STREAM` | bytes of one stream, with stream ID, offset and length |
| `ACK` | ranges of packet numbers received, plus the receiver's delay in sending the ACK |
| `CRYPTO` | TLS handshake messages |
| `MAX_DATA`, `MAX_STREAM_DATA`, `MAX_STREAMS` | flow-control credit |
| `PATH_CHALLENGE`, `PATH_RESPONSE` | check that a new path works and belongs to the peer |
| `NEW_CONNECTION_ID`, `RETIRE_CONNECTION_ID` | manage connection IDs for migration |
| `CONNECTION_CLOSE`, `PADDING`, `PING`, ... | the rest |

A crucial difference from TCP: **packet numbers are never reused**. TCP retransmits the same
sequence numbers, so when an acknowledgement arrives after a retransmission, the sender cannot tell
whether it acknowledges the original or the copy (the **retransmission ambiguity**, which
complicates RTT measurement). QUIC retransmits the lost *frames* in a *new* packet with a new
number, so every acknowledgement refers to exactly one transmission. Packet numbers live in three
separate **packet number spaces** (Initial, Handshake and application data), one per encryption
level.

QUIC encodes most integers as **variable-length integers**: the top two bits of the first byte
give the length (1, 2, 4 or 8 bytes), and the remaining 6, 14, 30 or 62 bits hold the value.

```python run
def encode_varint(v):
    for length, prefix in ((1, 0b00), (2, 0b01), (4, 0b10), (8, 0b11)):
        if v < 1 << (8 * length - 2):
            return ((prefix << (8 * length - 2)) | v).to_bytes(length, "big")
    raise ValueError("too large for a QUIC varint")

def decode_varint(data):
    length = 1 << (data[0] >> 6)                       # 1, 2, 4 or 8
    value = int.from_bytes(data[:length], "big") & ((1 << (8 * length - 2)) - 1)
    return value, length

for v in (37, 15293, 494878333, 151288809941952652):
    enc = encode_varint(v)
    print(f"{v:>20} -> {enc.hex():<16} -> {decode_varint(enc)}")
print("37 in two bytes also decodes:", decode_varint(bytes.fromhex("4025")))
```

The four values are the examples in RFC 9000's appendix. Small values (most stream IDs, lengths
and offsets early in a connection) cost one byte.

An **ACK frame** reports what has been received as ranges, from the largest packet number down:
the largest acknowledged, the length of the first range, and then alternating **gaps** (missing
packets) and range lengths, all as varints. Because QUIC never gives up on reporting a range until
it knows the peer has seen it, ACK frames can describe many holes at once, which TCP's SACK option
(at most three or four blocks) cannot.

```python run
def ack_ranges(received):
    """Encode a set of packet numbers as QUIC ACK ranges: (largest, first_range, [(gap, length), ...])."""
    pns = sorted(received, reverse=True)
    ranges, hi = [], pns[0]
    lo = hi
    for pn in pns[1:]:
        if pn == lo - 1:
            lo = pn
        else:
            ranges.append((hi, lo)); hi = lo = pn
    ranges.append((hi, lo))
    largest, first_lo = ranges[0]
    out, prev_lo = [], first_lo
    for hi, lo in ranges[1:]:
        out.append((prev_lo - hi - 2, hi - lo))   # gap = missing packets minus one; length = hi - lo
        prev_lo = lo
    return largest, largest - first_lo, out

got = {0, 1, 2, 3, 6, 7, 8, 10}
print(ack_ranges(got))        # missing: 4, 5 and 9
```

Read the output as: largest acknowledged 10, first range covers 0 packets below it (just 10);
then a gap of 0 (one missing packet, 9) and a range of length 2 (8, 7, 6); then a gap of 1 (two
missing, 5 and 4) and a range of length 3 (3 down to 0). The "minus one" and "minus two" offsets
squeeze out values that could never occur, which saves a byte now and then.

## The handshake: one round trip, sometimes zero

QUIC merges the transport and cryptographic handshakes. The client's first flight carries a TLS
1.3 ClientHello inside CRYPTO frames of an Initial packet (whose keys are derived from the
connection ID, so they protect against tampering by off-path parties but not against an
observer); the server answers with its handshake messages; after one round trip both have keys
and the client can send its request.

| Setup | Round trips before the request can go | Time to first response byte, 100 ms RTT |
|---|---|---|
| TCP + TLS 1.2 | 3 | 400 ms |
| TCP + TLS 1.3 | 2 | 300 ms |
| QUIC (new server) | 1 | 200 ms |
| QUIC 0-RTT (resumption) | 0 | 100 ms |

With **0-RTT**, a client that has talked to the server before reuses keys from that earlier
session and sends its request in the very first flight. The catch, as in TLS 1.3 (net-350): an
attacker can **replay** 0-RTT data, so servers accept only requests that are safe to repeat (such
as a GET), or keep anti-replay state.

A server must also avoid becoming a weapon. A UDP packet's source address can be forged, so an
attacker could send small Initials "from" a victim and have the server send large certificate
chains to the victim: an **amplification attack**. QUIC's rules:

* The client must pad its first Initial to at least 1,200 bytes (which also checks that the path
  carries datagrams that large).
* Until the server has **validated** the client's address (by receiving a packet that proves the
  client saw the server's reply), it may send at most **three times** the bytes it has received.
* A server under load can answer with a **Retry** packet carrying a token; the client must echo
  the token, which proves it owns its address, at the cost of one extra round trip.

When a client migrates, the same caution applies: the server sends a **PATH_CHALLENGE** with an
unpredictable payload to the new address, and treats the path as valid only when a matching
**PATH_RESPONSE** comes back.

:::example Budgeting the server's first flight
**Problem.** A client sends a 1,200-byte Initial. The server's handshake response (certificate
chain included) is 5,000 bytes. Can the server send it all at once? If not, how many round trips
does the handshake take?

**Plan.** Apply the 3× amplification limit before address validation.

**Solution.**

1. Before validation, the server may send $3 \times 1{,}200 = 3{,}600$ bytes.
2. 5,000 > 3,600, so the server sends 3,600 bytes and must wait.
3. The client acknowledges what it received. Its next packets raise the server's budget (three
   times their size), and a Handshake packet from the client validates its address outright, since
   it proves the client received the server's keys. The server can then send the remaining 1,400
   bytes.
4. So the handshake takes about **two** round trips instead of one.

**Check.** This is a real deployment issue: large certificate chains (and the larger signatures of
post-quantum cryptography) push servers over the limit. Remedies include certificate compression
(RFC 8879), smaller chains and elliptic-curve certificates, all of which keep the first flight
under 3,600 bytes.
:::

## Loss detection and RTT estimation

RFC 9002 specifies how QUIC decides that a packet is lost, more precisely than TCP's
specifications do. First, the sender estimates the round-trip time. For each ACK that newly
acknowledges the largest packet number, it takes a sample `latest_rtt` (now minus that packet's
send time) and the peer's reported `ack_delay` (how long the receiver deliberately held the ACK).
Then:

$$
\begin{aligned}
\text{min\_rtt} &= \min(\text{min\_rtt}, \text{latest\_rtt}) \\
\text{adjusted} &= \text{latest\_rtt} - \text{ack\_delay} \quad \text{if that is still} \ge \text{min\_rtt, else latest\_rtt} \\
\text{rttvar} &\leftarrow \tfrac34\, \text{rttvar} + \tfrac14\, |\text{smoothed\_rtt} - \text{adjusted}| \\
\text{smoothed\_rtt} &\leftarrow \tfrac78\, \text{smoothed\_rtt} + \tfrac18\, \text{adjusted}
\end{aligned}
$$

The first sample initialises `smoothed_rtt = latest_rtt` and `rttvar = latest_rtt / 2`.

A packet is declared **lost** if it is unacknowledged, was sent before a packet that *has* been
acknowledged, and either

* **packet threshold**: at least 3 later packets have been acknowledged (like TCP's three duplicate
  ACKs), or
* **time threshold**: it was sent more than $\tfrac98 \max(\text{smoothed\_rtt},
  \text{latest\_rtt})$ (and at least 1 ms) before now. The 9/8 leaves room for reordering.

If acknowledgements stop altogether (the tail of a transfer was lost, or the path died), no later
packet can be acknowledged and neither rule fires. Then the **probe timeout (PTO)** fires:

$$
\text{PTO} = \text{smoothed\_rtt} + \max(4 \cdot \text{rttvar}, 1\,\text{ms}) + \text{max\_ack\_delay},
$$

doubled after each consecutive expiry. A PTO does not declare anything lost; it sends one or two
**probe** packets (new data, or a retransmission of old frames) to elicit an ACK, which then lets
the normal rules decide. This replaces TCP's retransmission timeout, which collapses the congestion
window; QUIC changes congestion state only when loss is actually established.

```python run
class LossDetector:
    PKT_THRESHOLD, TIME_THRESHOLD, GRANULARITY = 3, 9 / 8, 0.001

    def __init__(self, max_ack_delay=0.025):
        self.sent = {}                 # packet number -> time sent (unacknowledged packets)
        self.smoothed = self.rttvar = self.min_rtt = self.latest = None
        self.largest_acked = -1
        self.max_ack_delay = max_ack_delay

    def on_sent(self, pn, t):
        self.sent[pn] = t

    def on_ack(self, acked, ack_delay, now):
        largest = max(acked)
        if largest > self.largest_acked and largest in self.sent:   # new RTT sample
            self.latest = now - self.sent[largest]
            if self.smoothed is None:
                self.min_rtt = self.smoothed = self.latest
                self.rttvar = self.latest / 2
            else:
                self.min_rtt = min(self.min_rtt, self.latest)
                adj = self.latest - ack_delay if self.latest - ack_delay >= self.min_rtt else self.latest
                self.rttvar = 0.75 * self.rttvar + 0.25 * abs(self.smoothed - adj)
                self.smoothed = 0.875 * self.smoothed + 0.125 * adj
        self.largest_acked = max(self.largest_acked, largest)
        for pn in acked:
            self.sent.pop(pn, None)
        delay = max(self.TIME_THRESHOLD * max(self.smoothed, self.latest), self.GRANULARITY)
        lost = sorted(pn for pn, t in self.sent.items() if pn < self.largest_acked and
                      (self.largest_acked - pn >= self.PKT_THRESHOLD or t <= now - delay))
        for pn in lost:
            del self.sent[pn]
        return lost

    def pto(self):
        return self.smoothed + max(4 * self.rttvar, self.GRANULARITY) + self.max_ack_delay

d = LossDetector()
for pn in range(10):
    d.on_sent(pn, pn * 0.001)                    # a burst: one packet every millisecond
print("lost:", d.on_ack({0, 1}, 0.0, 0.101))   # RTT 100 ms
print(f"smoothed_rtt {d.smoothed*1000:.1f} ms, rttvar {d.rttvar*1000:.1f} ms")
print("lost:", d.on_ack({3, 4}, 0.0, 0.104))   # 2 is missing, but only 2 later packets acked
print("lost:", d.on_ack({5, 6}, 0.0, 0.106))   # now 2 is 4 packets behind: packet threshold
print(f"PTO now {d.pto()*1000:.0f} ms")
```

:::example Why the time threshold matters
**Problem.** A sender transmits packets 0 to 4 and then has nothing more to send. Packet 2 is
lost. ACKs for 0, 1, 3 and 4 arrive. Which rule declares packet 2 lost, and when?

**Plan.** Check the packet threshold, then the time threshold.

**Solution.**

1. Largest acknowledged is 4; $4 - 2 = 2 < 3$, so the packet threshold never fires: there are
   not enough later packets. (TCP's three-duplicate-ACK rule fails the same way at the tail of a
   transfer.)
2. The time threshold fires once packet 2 has been outstanding for more than
   $\tfrac98$ of the RTT. With a 100 ms RTT, that is 112.5 ms after it was sent, about 12.5 ms
   after the ACK for packet 3 or 4 arrives. QUIC arms a timer for exactly that moment.
3. So packet 2 is declared lost roughly one-eighth of an RTT after the evidence arrives, instead of
   after a full timeout.

**Check.** Without the time threshold, packet 2 would be recovered only by the PTO, about
$100 + 4 \cdot \text{rttvar} + 25$ ms after the last ACK, which is several times slower. Tail
losses are common for short web transfers, which is exactly where QUIC's rules pay off.
:::

**Flow control** is separate from congestion control: it protects the *receiver's* memory. Each
stream has a credit (`MAX_STREAM_DATA`) and the connection has a total (`MAX_DATA`); the sender may
not send beyond the highest offset it has been granted, and the receiver raises the limits as the
application reads data. Limits on the number of streams (`MAX_STREAMS`) stop a peer from opening
millions of them.

## Modern congestion control: from loss to models

QUIC leaves the congestion controller pluggable; RFC 9002 describes a NewReno-like default, and
deployments use CUBIC (RFC 9438) or BBR. You met both briefly in net-250. Here is the core idea of
**BBR** ("BBR: Congestion-Based Congestion Control", Cardwell, Cheng, Gunn, Hassas Yeganeh and
Jacobson, ACM Queue 2016).

A path has two properties that matter: its **bottleneck bandwidth** (BtlBw), the rate of its
slowest link, and its **round-trip propagation time** (RTprop), the RTT with empty queues. Their
product is the **bandwidth-delay product** (BDP), the amount of data that fills the pipe. Sending
faster than BtlBw only builds a queue (more delay, no more throughput); keeping less than a BDP in
flight leaves the link idle. The ideal operating point, which Kleinrock described in 1979, is
exactly BtlBw with exactly one BDP in flight. Loss-based algorithms do not aim for it: they push
until a buffer overflows, so on a path with a large buffer they operate with the buffer full
(**bufferbloat**).

BBR estimates both quantities directly:

* **BtlBw** is the *maximum* delivery rate measured over the last ten or so round trips (queueing
  can make the delivery rate seem lower, never higher).
* **RTprop** is the *minimum* RTT over the last ten seconds (queueing can only add delay).

It then **paces** packets at `pacing_gain × BtlBw` and caps data in flight at `2 × BDP`. The gain
cycles to probe: in the steady state (`ProbeBW`) it spends one RTprop at 1.25 (to discover whether
more bandwidth has appeared), one at 0.75 (to drain the queue that probe created), and six at 1.
At start-up the gain is $2/\ln 2 \approx 2.885$, doubling the rate each round, until the measured
bandwidth stops growing by 25% for three rounds; then a `Drain` phase removes the queue start-up
built. Every ten seconds without a new minimum RTT, `ProbeRTT` cuts data in flight to four packets
for 200 ms to measure RTprop afresh.

The fluid model below puts a simplified BBR and a loss-based Reno-style AIMD (with slow start)
through one bottleneck of 1,000 packets per second with a 40 ms base RTT (BDP = 40 packets). The
queue is a fluid first-in-first-out buffer: when it is non-empty, each flow's share of the output
is proportional to its share of the input.

```python run
from collections import deque

C, RTPROP = 1000.0, 0.040          # bottleneck 1000 packets/s, base RTT 40 ms: BDP = 40 packets
DT = 0.002                          # time step 2 ms

class Reno:
    """Loss-based AIMD with slow start; halves on loss (at most once per RTT)."""
    def __init__(self):
        self.cwnd, self.last_loss, self.slow_start = 4.0, -1.0, True
    def rate(self, t, rtt):
        return self.cwnd / rtt
    def on_step(self, t, rtt, sample, lost):
        if lost and t - self.last_loss > rtt:
            self.cwnd, self.last_loss, self.slow_start = max(2.0, self.cwnd / 2), t, False
        elif self.slow_start:
            self.cwnd += self.cwnd * DT / rtt          # doubles every RTT
        else:
            self.cwnd += DT / rtt                      # +1 packet per RTT

class BBR:
    """Simplified BBR v1: pace at gain x BtlBw, cap inflight at 2 x BDP, ignore loss."""
    CYCLE = [1.25, 0.75, 1, 1, 1, 1, 1, 1]
    def __init__(self):
        self.mode, self.btlbw, self.rtprop, self.rtprop_stamp = "startup", 100.0, 1.0, 0.0
        self.samples = deque()                         # windowed max filter of delivery rates
        self.round_end, self.full_bw, self.full_rounds = 0.0, 0.0, 0
        self.phase, self.phase_end, self.probe_rtt_end = 0, 0.0, 0.0
    def rate(self, t, rtt):
        if self.mode == "probe_rtt":
            return 4 / rtt
        gain = {"startup": 2.885, "drain": 1 / 2.885}.get(self.mode, self.CYCLE[self.phase])
        r = gain * self.btlbw
        if self.mode != "startup":
            r = min(r, 2 * self.btlbw * self.rtprop / rtt)   # inflight cap: 2 x BDP
        return r
    def on_step(self, t, rtt, sample, lost):
        if sample is not None:
            while self.samples and self.samples[-1][1] <= sample:
                self.samples.pop()
            self.samples.append((t, sample))
        while self.samples and self.samples[0][0] < t - 10 * self.rtprop:
            self.samples.popleft()
        if self.samples:
            self.btlbw = self.samples[0][1]
        if rtt <= self.rtprop or t - self.rtprop_stamp > 10.0:
            self.rtprop, self.rtprop_stamp = rtt, t
        if t >= self.round_end:
            self.round_end = t + self.rtprop
            if self.mode == "startup":
                if self.btlbw >= 1.25 * self.full_bw:
                    self.full_bw, self.full_rounds = self.btlbw, 0
                else:
                    self.full_rounds += 1
                    if self.full_rounds >= 3:
                        self.mode = "drain"
        if self.mode == "drain" and self.rate(t, rtt) * rtt <= self.btlbw * self.rtprop:
            self.mode, self.phase, self.phase_end = "probe_bw", 1, t + self.rtprop
        if self.mode == "probe_bw":
            if t >= self.phase_end:
                self.phase, self.phase_end = (self.phase + 1) % 8, t + self.rtprop
            if t - self.rtprop_stamp > 10.0:
                self.mode, self.probe_rtt_end = "probe_rtt", t + 0.2
        elif self.mode == "probe_rtt" and t >= self.probe_rtt_end:
            self.mode, self.phase_end = "probe_bw", t + self.rtprop

def simulate(flows, buf, T=20.0):
    q, history, log = 0.0, deque(maxlen=1000), []
    delivered = [0.0] * len(flows)
    for k in range(int(T / DT)):
        t = k * DT
        rtt = RTPROP + q / C
        rates = [f.rate(t, rtt) for f in flows]
        A = sum(rates)
        out = rates if (q == 0 and A <= C) else [C * r / A for r in rates]   # fluid FIFO
        q = max(0.0, q + (A - sum(out)) * DT)
        lost = q > buf
        q = min(q, buf)
        history.append(out)
        lag = int(rtt / DT)                         # a delivery rate is measured one RTT later
        for i, f in enumerate(flows):
            sample = history[-lag - 1][i] if len(history) > lag else None
            f.on_step(t, rtt, sample, lost and rates[i] > 0)
            if t >= T / 2:
                delivered[i] += out[i] * DT
        log.append(q)
    tail = log[len(log) // 2:]
    return sum(tail) / len(tail), [d / (T / 2) / C for d in delivered]

for name, flows, buf in [("Reno alone", [Reno()], 200),
                         ("BBR alone", [BBR()], 200),
                         ("Reno + BBR, 20-packet buffer", [Reno(), BBR()], 20)]:
    mean_q, shares = simulate(flows, buf)
    extra = 1000 * mean_q / C
    print(f"{name:30s} mean queue {mean_q:6.1f} pkts (+{extra:5.1f} ms delay)  "
          f"link shares: {', '.join(f'{s:.2f}' for s in shares)}")
```

Alone, both fill the link, but Reno keeps well over a hundred packets queued (an extra 160 ms or
so of delay for everyone sharing the link) while BBR keeps about ten. That is the bufferbloat
problem and BBR's answer to it. The third line shows BBR's dark side: with a shallow buffer, the
Reno flow suffers constant losses and halves again and again, while BBR, which ignores loss, keeps
its rate, taking over 90% of the link. With deep buffers the outcome depends on how BBR's
in-flight cap and its (queue-inflated) RTprop estimate interact with the queue Reno keeps;
"Modeling BBR's Interactions with Loss-Based Congestion Control" (Ware et al., IMC 2019) showed
that BBR v1's share is set by its in-flight cap rather than by any notion of fairness, and
"Experimental Evaluation of BBR Congestion Control" (Hock, Bless and Zitterbart, ICNP 2017)
measured both unfairness and high loss rates in shallow buffers. Change `buf` and `T` in the cell
and watch the shares move. BBR v2 and v3 respond to loss and ECN as well, bounding the damage to
competing flows.

Other directions in modern congestion control:

* **L4S** (low latency, low loss, scalable throughput; RFC 9330, 9331, 9332) separates traffic into
  a classic queue and a low-latency queue in which switches mark packets with ECN at a very
  shallow threshold, and senders respond DCTCP-style (lesson 3). The goal is DCTCP's tiny queues
  on the open internet without starving classic flows.
* **Delay-based and objective-driven control**: "Copa: Practical Delay-Based Congestion Control
  for the Internet" (Arun and Balakrishnan, NSDI 2018) targets a rate inversely proportional to
  queueing delay; "PCC: Re-architecting Congestion Control for Consistent High Performance" (Dong
  et al., NSDI 2015) tries rates experimentally and moves towards higher measured utility.
* **Learned control**: "TCP ex Machina: Computer-Generated Congestion Control" (Winstein and
  Balakrishnan, SIGCOMM 2013) searched for a controller optimal for a stated model of networks;
  later work uses reinforcement learning. The open questions are robustness outside the training
  conditions and fairness to other algorithms.

Because QUIC lives in user space, such experiments can reach real users in months rather than
years, which is both QUIC's great strength and a reason for caution: a bad controller can now be
deployed quickly too. Measuring transports fairly is itself hard; "Taking a Long Look at QUIC: An
Approach for Rigorous Evaluation of Rapidly Evolving Transport Protocols" (Kakhki et al., IMC
2017) shows how easily comparisons mislead.

:::warning Common mistakes
1. **Thinking QUIC is "UDP, so unreliable".** QUIC provides reliable, ordered streams with
   congestion control. UDP is only the envelope that gets it through middleboxes.
2. **Retransmitting packets.** QUIC retransmits *frames* in new packets with new numbers; packet
   numbers are never reused. Code that keys state by packet number must not assume a retransmission
   keeps it.
3. **Forgetting the ack delay.** Using `latest_rtt` without subtracting the peer's reported
   `ack_delay` (when valid) inflates RTT estimates, and with them every timer.
4. **Treating a PTO as a loss.** A probe timeout sends probes; only acknowledgements, or their
   absence after probes, establish loss.
5. **Accepting 0-RTT requests blindly.** 0-RTT data can be replayed. Allow only idempotent
   requests, or keep anti-replay state.
6. **Judging a congestion controller alone.** An algorithm that looks excellent by itself may be
   unfair to, or starved by, the algorithms it shares a bottleneck with. Test mixtures and
   several buffer sizes.
:::

:::quiz Quick check
- q: "What does the QUIC varint `0x7bbd` decode to?"
  options: ["15293", "31677", "189", "7"]
  answer: A
  solution: |
    1. The first byte is 0x7b = 0b01111011. Its top two bits are `01`, so the integer is 2 bytes long.
    2. Clear those two bits: 0x7bbd & 0x3fff = 0x3bbd.
    3. 0x3bbd = 3·4096 + 11·256 + 11·16 + 13 = 12288 + 2816 + 176 + 13 = **15293**.
    4. B forgets to clear the length bits (0x7bbd = 31677); C reads only the second byte; D reads only the top bits of the first.
- q: "Why can QUIC measure RTT unambiguously after a retransmission while TCP cannot?"
  options: ["QUIC packets carry timestamps in every header", "QUIC never reuses a packet number, so each ACK identifies one transmission", "QUIC does not retransmit lost data", "QUIC uses a fixed RTT from the handshake"]
  answer: B
  solution: |
    1. TCP retransmits the same sequence numbers, so an ACK after a retransmission could be for either copy.
    2. QUIC sends retransmitted frames in a new packet with a new number; the ACK names exactly which packet arrived, and the sender knows when that packet left.
    3. A is false (no timestamp in the header); C is false; D is false (RTT is sampled continuously).
- q: "Before validating the client's address, a server has received 2,400 bytes from it. How many bytes may it send?"
  options: ["1,200", "2,400", "7,200", "Unlimited"]
  answer: C
  solution: |
    1. The anti-amplification limit is three times the bytes received from the unvalidated address.
    2. $3 \times 2{,}400 = 7{,}200$ bytes.
    3. A and B are too strict; D would let the server be used for amplification attacks.
- q: "Which statements about BBR (version 1) are true? Select all that apply."
  type: multi
  options: ["It estimates bottleneck bandwidth as a windowed maximum of delivery rate", "It estimates RTprop as a windowed minimum of RTT", "It halves its rate when a packet is lost", "Its steady-state pacing gain cycles through 1.25, 0.75 and six phases of 1"]
  answer: [A, B, D]
  solution: |
    1. A: queues can only lower measured delivery rate, so the maximum is the best estimate. True.
    2. B: queues can only add delay, so the minimum RTT estimates propagation delay. True.
    3. C is false: BBR v1 does not treat loss as a congestion signal, which is why it can starve loss-based flows in shallow buffers.
    4. D: that is the ProbeBW cycle. True.
:::

## Exercises

:::exercise [easy] QUIC variable-length integers
Write `encode_varint(v)` returning the shortest encoding as `bytes`, and `decode_varint(data)`
returning `(value, length_in_bytes)`. Raise `ValueError` for negative values or values of $2^{62}$
or more.

```python starter
def encode_varint(v):
    pass

def decode_varint(data):
    pass
```

```python tests
assert encode_varint(37) == bytes.fromhex("25")
assert encode_varint(15293) == bytes.fromhex("7bbd")
assert encode_varint(494878333) == bytes.fromhex("9d7f3e7d")
assert encode_varint(151288809941952652) == bytes.fromhex("c2197c5eff14e88c")
assert decode_varint(bytes.fromhex("4025")) == (37, 2), "non-minimal encodings are legal"
assert decode_varint(bytes.fromhex("9d7f3e7d") + b"rest") == (494878333, 4)
assert len(encode_varint(63)) == 1 and len(encode_varint(64)) == 2
assert len(encode_varint(16383)) == 2 and len(encode_varint(16384)) == 4
for bad in (-1, 2**62):
    try:
        encode_varint(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
```

:::solution
```python
def encode_varint(v):
    if v < 0:
        raise ValueError("negative")
    for length, prefix in ((1, 0), (2, 1), (4, 2), (8, 3)):
        if v < 1 << (8 * length - 2):
            return ((prefix << (8 * length - 2)) | v).to_bytes(length, "big")
    raise ValueError("needs more than 62 bits")

def decode_varint(data):
    length = 1 << (data[0] >> 6)
    value = int.from_bytes(data[:length], "big") & ((1 << (8 * length - 2)) - 1)
    return value, length
```
A $b$-byte varint has $8b - 2$ value bits, so the limits are $2^6$, $2^{14}$, $2^{30}$ and
$2^{62}$. Encoding picks the smallest length that fits and puts its code (0 to 3) in the top two
bits. Decoding reads the code from the first byte (the length is $2^{\text{code}}$), takes that
many bytes and masks off the two code bits. Decoders must accept longer-than-necessary encodings,
as the `0x4025` test shows.
:::
:::

:::exercise [easy] Time to the first byte
Write `first_byte_time(rtt, setup)` returning the time (same unit as `rtt`) from the moment the
client starts connecting until the first byte of the response arrives, assuming the server
answers instantly and the response fits in one packet. `setup` is one of `"tcp+tls12"`,
`"tcp+tls13"`, `"quic"` or `"quic-0rtt"`.

```python starter
def first_byte_time(rtt, setup):
    pass
```

```python tests
assert first_byte_time(100, "tcp+tls12") == 400
assert first_byte_time(100, "tcp+tls13") == 300
assert first_byte_time(100, "quic") == 200
assert first_byte_time(100, "quic-0rtt") == 100
assert first_byte_time(30, "quic") == 60
try:
    first_byte_time(100, "sctp")
except ValueError:
    pass
else:
    raise AssertionError("unknown setup")
```

:::solution
```python
def first_byte_time(rtt, setup):
    handshake_rtts = {"tcp+tls12": 3, "tcp+tls13": 2, "quic": 1, "quic-0rtt": 0}
    if setup not in handshake_rtts:
        raise ValueError(f"unknown setup {setup!r}")
    return (handshake_rtts[setup] + 1) * rtt
```
Each setup costs a number of round trips before the request may be sent (TCP's handshake is one;
TLS 1.2 adds two, TLS 1.3 one; QUIC combines transport and TLS 1.3 into one; 0-RTT sends the
request in the first flight), and then the request and response take one more round trip. On a
100 ms mobile path, going from TCP with TLS 1.2 to QUIC with 0-RTT cuts the wait from 400 ms to
100 ms, which is why handshake latency mattered so much in QUIC's design.
:::
:::

:::exercise [medium] Encoding and decoding ACK ranges
Write `encode_ack(received)` returning `(largest, first_range, ranges)` as in the lesson
(`ranges` is a list of `(gap, length)` pairs), and its inverse `decode_ack(largest, first_range,
ranges)` returning the set of packet numbers acknowledged.

```python starter
def encode_ack(received):
    pass

def decode_ack(largest, first_range, ranges):
    pass
```

```python tests
assert encode_ack({0, 1, 2, 3, 6, 7, 8, 10}) == (10, 0, [(0, 2), (1, 3)])
assert encode_ack({5}) == (5, 0, [])
assert encode_ack(set(range(100))) == (99, 99, [])
assert decode_ack(10, 0, [(0, 2), (1, 3)]) == {0, 1, 2, 3, 6, 7, 8, 10}
import random
rng = random.Random(9)
for _ in range(300):
    s = set(rng.sample(range(200), rng.randint(1, 60)))
    assert decode_ack(*encode_ack(s)) == s
```

:::hint
For encoding, sort descending and group consecutive numbers into `(hi, lo)` ranges. Between a
range with low end `prev_lo` and the next range with high end `hi`, the missing packets are
`hi + 1 ... prev_lo - 1`, which is `prev_lo - hi - 1` packets; QUIC sends one less than that. For
decoding, walk downwards: the next range's high end is `prev_lo - gap - 2`.
:::

:::solution
```python
def encode_ack(received):
    pns = sorted(received, reverse=True)
    ranges, hi = [], pns[0]
    lo = hi
    for pn in pns[1:]:
        if pn == lo - 1:
            lo = pn
        else:
            ranges.append((hi, lo))
            hi = lo = pn
    ranges.append((hi, lo))
    largest, first_lo = ranges[0]
    out, prev_lo = [], first_lo
    for hi, lo in ranges[1:]:
        out.append((prev_lo - hi - 2, hi - lo))
        prev_lo = lo
    return largest, largest - first_lo, out

def decode_ack(largest, first_range, ranges):
    acked = set(range(largest - first_range, largest + 1))
    lo = largest - first_range
    for gap, length in ranges:
        hi = lo - gap - 2
        lo = hi - length
        acked |= set(range(lo, hi + 1))
    return acked
```
Both directions follow the definition in RFC 9000: a range of length $L$ covers $L + 1$ packets,
and a gap value $G$ means $G + 1$ missing packets. The round-trip test over hundreds of random sets
is the right way to check a pair of inverse functions; it catches off-by-one errors that a few
hand-written cases miss. A real ACK frame also carries the ack delay (scaled by
`ack_delay_exponent`) and, optionally, ECN counts.
:::
:::

:::exercise [medium] RFC 9002 RTT estimation
Write a class `RttEstimator` with `on_sample(latest_rtt, ack_delay)` that applies RFC 9002's
rules (first sample initialises; later samples update `min_rtt`, subtract `ack_delay` only if the
result is still at least `min_rtt`, then update `rttvar` before `smoothed_rtt`), and
`pto(max_ack_delay)` returning the probe timeout with a 1 ms granularity floor on the variance
term. Times are in seconds.

```python starter
class RttEstimator:
    def __init__(self):
        self.smoothed_rtt = None
        self.rttvar = None
        self.min_rtt = None

    def on_sample(self, latest_rtt, ack_delay=0.0):
        pass

    def pto(self, max_ack_delay=0.025):
        pass
```

```python tests
e = RttEstimator()
e.on_sample(0.100)
assert e.smoothed_rtt == 0.100 and e.rttvar == 0.050 and e.min_rtt == 0.100
e.on_sample(0.120, ack_delay=0.010)
assert abs(e.smoothed_rtt - (0.875 * 0.100 + 0.125 * 0.110)) < 1e-12
assert abs(e.rttvar - (0.75 * 0.050 + 0.25 * 0.010)) < 1e-12
e2 = RttEstimator()
e2.on_sample(0.100)
e2.on_sample(0.105, ack_delay=0.020)          # 0.085 < min_rtt: do not subtract
assert abs(e2.smoothed_rtt - (0.875 * 0.100 + 0.125 * 0.105)) < 1e-12
assert e2.min_rtt == 0.100
e3 = RttEstimator()
for _ in range(200):
    e3.on_sample(0.050)
assert abs(e3.pto(0.025) - (0.050 + 0.001 + 0.025)) < 1e-6, e3.pto(0.025)
```

:::hint
Order matters: RFC 9002 updates `rttvar` using the *old* `smoothed_rtt`, then updates
`smoothed_rtt`. After many identical samples `rttvar` decays towards 0, so the `max(4 * rttvar,
0.001)` floor takes over.
:::

:::solution
```python
class RttEstimator:
    def __init__(self):
        self.smoothed_rtt = None
        self.rttvar = None
        self.min_rtt = None

    def on_sample(self, latest_rtt, ack_delay=0.0):
        if self.smoothed_rtt is None:
            self.min_rtt = self.smoothed_rtt = latest_rtt
            self.rttvar = latest_rtt / 2
            return
        self.min_rtt = min(self.min_rtt, latest_rtt)
        adjusted = latest_rtt
        if latest_rtt - ack_delay >= self.min_rtt:
            adjusted = latest_rtt - ack_delay
        self.rttvar = 0.75 * self.rttvar + 0.25 * abs(self.smoothed_rtt - adjusted)
        self.smoothed_rtt = 0.875 * self.smoothed_rtt + 0.125 * adjusted

    def pto(self, max_ack_delay=0.025):
        return self.smoothed_rtt + max(4 * self.rttvar, 0.001) + max_ack_delay
```
Subtracting the receiver's deliberate delay removes time that has nothing to do with the network,
but only when the result stays plausible: a reported delay that would push the sample below the
smallest RTT ever seen must be wrong (or the clock coarse), so it is ignored. The variance term
makes the PTO generous on jittery paths and tight on stable ones; the floor stops it from
collapsing to the bare RTT. In full RFC 9002, `ack_delay` is also capped at `max_ack_delay` once
the handshake is confirmed.
:::
:::

:::exercise [hard] Declaring packets lost
Write `detect_losses(sent, acked, now, smoothed_rtt, latest_rtt)`. `sent` maps each unacknowledged
packet number (before this ACK) to its send time; `acked` is the set of packet numbers newly
acknowledged by this ACK. Return `(lost, loss_time)`: the sorted list of packets that RFC 9002
declares lost now (packet threshold 3, time threshold 9/8 of the larger RTT, at least 1 ms), and
the earliest future time at which a still-outstanding packet sent before the largest acknowledged
packet would cross the time threshold (`None` if there is none). Assume the largest acknowledged
packet so far is `max(acked)`.

```python starter
def detect_losses(sent, acked, now, smoothed_rtt, latest_rtt):
    pass
```

```python tests
sent = {pn: pn * 0.010 for pn in range(10)}
lost, when = detect_losses(sent, {0, 1, 3, 4}, 0.120, 0.100, 0.100)
assert lost == [] and abs(when - (0.020 + 0.1125)) < 1e-12, (lost, when)
lost, when = detect_losses(sent, {0, 1, 3, 4}, 0.1330, 0.100, 0.100)
assert lost == [2] and when is None, (lost, when)
lost, when = detect_losses(sent, {0, 1, 3, 4, 5}, 0.120, 0.100, 0.100)
assert lost == [2] and when is None, "5 - 2 >= 3: packet threshold"
lost, when = detect_losses(sent, {0, 1, 2}, 0.150, 0.100, 0.100)
assert lost == [] and when is None, "nothing outstanding below the largest acked"
lost, _ = detect_losses({0: 0.0, 1: 0.0005, 2: 0.0006}, {2}, 0.0012, 0.0001, 0.0001)
assert lost == [0], "1 ms granularity floor: packet 1 is not yet lost"
```

:::hint
Compute `largest = max(acked)` and `loss_delay = max(9/8 * max(smoothed_rtt, latest_rtt), 0.001)`.
Consider each packet in `sent` that is not in `acked` and is below `largest`. It is lost if
`largest - pn >= 3` or `sent[pn] <= now - loss_delay`. Otherwise, it would become lost at
`sent[pn] + loss_delay`: keep the minimum of those as `loss_time`, the moment to arm a timer for.
:::

:::solution
```python
def detect_losses(sent, acked, now, smoothed_rtt, latest_rtt):
    largest = max(acked)
    loss_delay = max(9 / 8 * max(smoothed_rtt, latest_rtt), 0.001)
    lost, loss_time = [], None
    for pn, t in sent.items():
        if pn in acked or pn > largest:
            continue
        if largest - pn >= 3 or t <= now - loss_delay:
            lost.append(pn)
        else:
            deadline = t + loss_delay
            loss_time = deadline if loss_time is None else min(loss_time, deadline)
    return sorted(lost), loss_time
```
Only packets *older* than an acknowledged one can be judged: a packet newer than the largest
acknowledged may still be in flight. For those, either rule suffices: three later packets
acknowledged (reordering of that depth is rare), or more than 9/8 of an RTT elapsed since sending.
The second return value is what makes the time rule work without polling: QUIC arms a **loss
timer** for exactly that moment and runs detection again when it fires. Trace the first two tests:
with a 100 ms RTT, `loss_delay` is 112.5 ms, and packet 2 was sent at 20 ms. When the ACK arrives
at 120 ms, packet 2 has been outstanding only 100 ms and is just 2 packets behind the largest
acknowledged, so neither rule fires; the timer is armed for $20 + 112.5 = 132.5$ ms. At 133 ms the
time rule fires. The last test shows the 1 ms floor: on a very short path, 9/8 of the RTT would
be a fraction of a millisecond, finer than many timers can resolve, so the floor stops spurious
loss declarations.
:::
:::

:::exercise [hard] BBR's bandwidth filter and start-up exit
Write a class `MaxFilter(window)` with `update(t, sample)` that records a delivery-rate sample at
time `t` and returns the maximum over samples with time `> t - window` (samples arrive in time
order; use a monotonic deque so each update is amortised $O(1)$). Then write
`startup_exit_round(bw_per_round)`: given BBR's bandwidth estimate at the end of each round
(rounds numbered from 0), return the round at which BBR leaves start-up, which is the third
consecutive round whose estimate has not grown by at least 25% over the last estimate that did; return
`None` if it never leaves.

```python starter
from collections import deque

class MaxFilter:
    def __init__(self, window):
        pass
    def update(self, t, sample):
        pass

def startup_exit_round(bw_per_round):
    pass
```

```python tests
f = MaxFilter(10)
assert f.update(0, 5) == 5
assert f.update(1, 3) == 5
assert f.update(2, 8) == 8
assert f.update(11, 1) == 8, "the 8 from t=2 is still inside (11 - 10, 11]"
assert f.update(12.5, 2) == 2, "5, 3 and 8 have expired; the max of 1 and 2 is 2"
assert len(f.dq) <= 2, "dominated samples must be dropped"
assert startup_exit_round([10, 20, 40, 80, 90, 90, 90, 90]) == 6
assert startup_exit_round([10, 20, 40, 80, 100, 100, 100, 100]) == 7, "exactly 25% growth still counts"
assert startup_exit_round([10, 20, 40, 45, 48, 49]) == 5
assert startup_exit_round([10, 20, 40, 80, 160]) is None
assert startup_exit_round([10, 11, 12, 12]) == 3
```

:::hint
In `MaxFilter`, keep a deque `self.dq` of `(t, sample)` with samples in *decreasing* order: before
appending, pop from the right every sample that is not larger than the new one (it can never be the
maximum again, since the new one is larger and newer). Then pop from the left samples with
`t <= now - window`. The maximum is at the left. For the start-up rule, keep `full_bw` (the last
estimate that grew by 25%) and a counter of rounds without such growth. Round 0 always counts as
growth, because `full_bw` starts at 0.
:::

:::solution
```python
from collections import deque

class MaxFilter:
    def __init__(self, window):
        self.window = window
        self.dq = deque()

    def update(self, t, sample):
        while self.dq and self.dq[-1][1] <= sample:
            self.dq.pop()
        self.dq.append((t, sample))
        while self.dq[0][0] <= t - self.window:
            self.dq.popleft()
        return self.dq[0][1]

def startup_exit_round(bw_per_round):
    full_bw, stalled = 0.0, 0
    for r, bw in enumerate(bw_per_round):
        if bw >= 1.25 * full_bw:
            full_bw, stalled = bw, 0
        else:
            stalled += 1
            if stalled == 3:
                return r
    return None
```
The deque holds a decreasing sequence of candidates: each one is the largest sample among those
not older than it. A new sample removes every smaller one behind it, so each sample is pushed and
popped at most once. BBR needs a *windowed* maximum because the bottleneck bandwidth can fall (a
route change, a new competing flow); an all-time maximum would never forget. The start-up rule
says the pipe is full when three rounds in a row fail to grow the estimate by 25%. In the first
test, rounds 0 to 3 keep doubling; 90 is less than $1.25 \times 80 = 100$, so rounds 4, 5 and 6
are the three stalled rounds and BBR exits at round 6. In the second, 100 is *exactly* 25% more
than 80, which counts as growth (the comparison is `>=`), so the stalled rounds are 5, 6 and 7.
In the last, 11 and 12 both fall short of $1.25 \times 10 = 12.5$, so round 3 is the third stall.
Three rounds give the estimate time to catch up with the rate start-up actually sent, since a
delivery rate is only measured a round trip later.
:::
:::

:::summary
- QUIC runs over **UDP** in **user space** and encrypts nearly everything, to escape **ossification**, avoid TCP's **head-of-line blocking** and cut handshake latency.
- Connections are named by **connection IDs**, so they survive address changes (**migration**, NAT rebinding), validated with **PATH_CHALLENGE**/**PATH_RESPONSE**.
- Packets carry **frames** (STREAM, ACK, CRYPTO, flow-control frames); **packet numbers are never reused**, so acknowledgements are unambiguous; ACK frames encode many ranges compactly with **varints**.
- The handshake takes **1 RTT** (0 with **0-RTT**, whose data can be replayed); servers obey a **3× amplification limit** until the client's address is validated.
- RFC 9002 declares loss by **packet threshold** (3) or **time threshold** (9/8 RTT), estimates RTT with ack-delay correction, and uses a **probe timeout** that sends probes rather than declaring loss.
- **BBR** models the path (max delivery rate, min RTT) and paces at that rate, keeping queues small; it can be unfair to loss-based flows. **L4S**, Copa, PCC and learned controllers are other answers to bufferbloat and to fairness.
:::
