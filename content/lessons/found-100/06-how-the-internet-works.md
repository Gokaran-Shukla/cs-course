---
title: "How the internet works"
minutes: 60
objectives:
  - "Describe the internet as a network of networks that carries data in packets"
  - "Explain IP addresses, ports and the job of routers"
  - "Explain how TCP makes delivery reliable, and when UDP is used instead"
  - "Describe the layers of the internet and what DNS does"
  - "Describe, step by step, what happens when you open a web page, and estimate the delays involved"
---

You type the name of a website and press <kbd>Enter</kbd>. Within about a second a page
appears, built from text, pictures and code that may have come from a computer thousands of
kilometres away, through undersea cables, past dozens of machines owned by different
companies in different countries, none of which was told in advance that you were coming.
And it works billions of times a day, for everyone, at once. How? This lesson follows your
request on that journey, and by the end you'll be able to explain every step of the second
between pressing <kbd>Enter</kbd> and seeing the page.

## A network of networks

A **network** is a group of computers connected so that they can exchange data. Your home
Wi-Fi is a small network: your phone, laptop and television connect to a **router**, a small
box that also connects your home to your **internet service provider** (**ISP**). Your ISP's
network connects to other ISPs, to big "backbone" networks, and through them to the rest of
the world. The **internet** is exactly that: a **network of networks**, tens of thousands of
independently run networks that have agreed to pass each other's data along.

```text
 your phone ─┐                                                       ┌─ web server
 laptop ─────┼─ home router ── your ISP ══ backbone ══ undersea ══ ... ┤  (a data centre)
 TV ─────────┘   (Wi-Fi)                   networks     cables       └─ other servers
```

Much of it is physical and surprisingly old-fashioned: copper wires, radio waves and, above
all, **optical fibre**, thin strands of glass carrying pulses of light. Over 500 undersea fibre
cables, together more than a million kilometres long, carry almost all traffic between
continents; satellites carry only a small share.

The genius of the design is that **no one is in charge of the whole thing**. Each network only
needs to know how to pass data to its neighbours, guided by shared rules. A set of rules for
how computers communicate is called a **protocol**. The internet runs on a family of
protocols, the most famous being **IP** (Internet Protocol) and **TCP** (Transmission Control
Protocol), designed by Vint Cerf and Bob Kahn in the 1970s.

## Addresses: IP addresses and ports

To deliver anything you need an address. Every device on the internet has an
**IP address**. The original version, **IPv4**, uses 32 bits, written as four bytes in decimal
separated by dots, for example `203.0.113.7`. Each of the four numbers is one byte (0 to 255).

```python run
import ipaddress

addr = ipaddress.ip_address("203.0.113.7")
print("As four bytes:", addr.packed[0], addr.packed[1], addr.packed[2], addr.packed[3])
print("In binary:    ", ".".join(format(b, "08b") for b in addr.packed))
print("As one number:", int(addr))
print("Possible IPv4 addresses:", 2 ** 32)
```

From lesson 1 you know 32 bits give about 4.3 billion patterns, which is fewer than the number
of people on Earth, let alone phones, laptops and smart light bulbs. IPv4 addresses ran out in
the 2010s. The fix is **IPv6**, with **128-bit** addresses written in hex, like
`2001:db8::8a2e:370:7334`. That's $2^{128} \approx 3.4 \times 10^{38}$ addresses, enough to give
every grain of sand on Earth trillions of its own. Both versions are in use today.

Meanwhile a trick stretches IPv4: your home router has one public address, and gives your
devices **private addresses** (such as `192.168.1.20`) that are only meaningful inside your
home. The router rewrites addresses on the way in and out, a job called **network address
translation** (**NAT**). That's why many devices can share one public address.

```python run
import ipaddress
for a in ["192.168.1.20", "10.0.0.5", "203.0.113.7", "8.8.8.8"]:
    print(f"{a:15} private? {ipaddress.ip_address(a).is_private}")
print("Possible IPv6 addresses:", 2 ** 128)
```

One computer runs many programs that talk on the network at once: a browser, an email app, a
game. An IP address gets data to the right *computer*; a **port number** (0 to 65,535) gets it
to the right *program* on that computer. Think of the IP address as a block of flats' street
address and the port as the flat number. Web servers listen on port 443 for secure web pages
(and port 80 for old, insecure ones).

## Packets: sending data in small pieces

Here's the key idea of the internet. Data is not sent as one long continuous stream along a
reserved line, as old telephone calls were. It's chopped into small pieces called **packets**,
typically up to about 1,500 bytes each, and every packet travels **independently**. This is
called **packet switching**.

Each packet is like a postcard: the data in the middle, with a **header** on the front holding
the source and destination addresses and other control information.

```text
 ┌──────────────────────── one packet (up to ~1,500 bytes) ─────────────────────────┐
 │ IP header (20 bytes):     │ TCP header (20 bytes):   │ data (up to ~1,460 bytes) │
 │ from 192.168.1.20         │ from port 51,000         │ "GET /news HTTP/1.1 ..."  │
 │ to   203.0.113.7          │ to   port 443            │                           │
 │ time to live: 64          │ sequence number: 1       │                           │
 └───────────────────────────┴──────────────────────────┴───────────────────────────┘
```

Why chop data up? Because then many people can share the same cables fairly, packets from
millions of conversations interleaved, and if a link breaks, packets simply take another route.
The internet's ancestor, ARPANET (1969), was designed so that the network keeps working when
parts of it fail.

### Routers pass packets hop by hop

A **router** is a computer whose job is to forward packets. When a packet arrives, the router
reads the destination address, looks it up in its **routing table**, and sends the packet out of
whichever connection leads closer to the destination. No router knows the whole path; each only
knows the best **next hop**. A packet typically crosses 10 to 30 routers on its way. Different
packets of the same message may even take different routes and arrive **out of order**.

Each packet carries a **time to live** counter that every router lowers by one; if it reaches
zero, the packet is thrown away. This stops a packet circling forever if routes get muddled.

Here's a simulation. A message is split into numbered packets, they arrive in a random order,
one is lost on the way, and the receiver puts the rest back in order and asks for the missing
one again:

```python run
import random
random.seed(7)                          # makes the "random" network repeatable

message = "Packets travel separately and meet again at the other end."
size = 8
packets = [(n + 1, message[i:i + size]) for n, i in enumerate(range(0, len(message), size))]
print("Sent", len(packets), "packets:")
for p in packets:
    print("  ", p)

arrived = packets[:]
random.shuffle(arrived)                 # different routes: out of order
lost = arrived.pop(2)                   # one packet is lost on the way
print("\nArrived (out of order, one missing):")
for p in arrived:
    print("  ", p)

got = {seq for seq, _ in arrived}
missing = [seq for seq in range(1, len(packets) + 1) if seq not in got]
print("\nReceiver: missing sequence numbers", missing, "-> please send again")
arrived.append(lost)                    # the sender retransmits it

arrived.sort()                          # put back in order by sequence number
print("Reassembled:", "".join(text for _, text in arrived))
```

The **sequence numbers** are what make this possible: they let the receiver spot gaps and put
the pieces back in the right order.

## Reliable delivery: TCP and UDP

IP alone makes a **best-effort** promise: it tries to deliver each packet but guarantees
nothing. Packets can be lost (a busy router drops them when its queue is full), duplicated or
reordered. Most applications need more, and that's the job of **TCP**:

* **Connection set-up.** Before sending data, the two computers exchange three short packets,
  the **three-way handshake**: "SYN" ("let's talk"), "SYN-ACK" ("OK, let's"), "ACK" ("great").
* **Sequence numbers** on every packet, so the receiver can reorder them.
* **Acknowledgements.** The receiver regularly replies "got everything up to here". If the
  sender doesn't hear back in time, it sends the missing data again (**retransmission**).
* **Flow and congestion control.** The sender speeds up while things go well and slows down
  when packets are being lost, so the network doesn't jam.

The result: whatever goes in one end comes out of the other complete and in order, or you get a
clear error. Web pages, email and file downloads use TCP.

Some applications would rather have speed than perfection. In a video call, a packet that
arrives a second late is useless: better to skip it and carry on. These use **UDP** (User
Datagram Protocol), which just sends packets with port numbers and no handshake, no
acknowledgements and no retransmission. Live video, online games and DNS lookups (below) use UDP.
(A newer protocol, QUIC, now used for much web traffic, builds TCP-like reliability on top of
UDP to start connections faster.)

| | TCP | UDP |
|---|---|---|
| Set-up before sending | three-way handshake | none |
| Lost packets | resent automatically | lost for good |
| Order | guaranteed | not guaranteed |
| Typical uses | web pages, email, downloads | video calls, games, DNS |
| Analogy | recorded delivery with signatures | shouting across a room |

## Layers: envelopes inside envelopes

The internet's design splits the work into **layers**, each with one job and each relying on the
layer below. Each layer wraps the data from the layer above in its own header, like a letter
put into an envelope, which goes into a bigger envelope, which goes into a postbag:

| Layer | Job | Examples |
|---|---|---|
| **Application** | what the programs are saying | HTTP (web), DNS (names), SMTP (email) |
| **Transport** | which program, and (for TCP) reliability | TCP, UDP (port numbers) |
| **Internet** | which computer, and the route there | IP (IP addresses, routers) |
| **Link** | getting bits across one physical connection | Wi-Fi, Ethernet, 4G/5G, fibre |

```text
 Application:                                  [ HTTP request: GET /news ]
 Transport:                       [ TCP header | HTTP request: GET /news ]
 Internet:            [ IP header | TCP header | HTTP request: GET /news ]
 Link:   [ Wi-Fi hdr | IP header | TCP header | HTTP request: GET /news | Wi-Fi trailer ]
                      └────────────── what crosses the air to your router ─────────────┘
```

The beauty of layering is independence. A web browser doesn't care whether you're on Wi-Fi or
5G; your Wi-Fi doesn't care whether it carries a web page or a video call. Each layer can be
improved separately, which is how the same internet design has survived from 1970s modems to
today's fibre.

## DNS: the internet's phone book

People remember names like `example.com`; IP needs numbers. The **Domain Name System** (**DNS**)
translates one into the other. It's a huge, distributed directory, organised as a tree read from
the right: the **root**, then **top-level domains** such as `.com`, `.org` or `.sa`, then names
inside them.

When your computer needs the address of `www.example.com`, it asks a **DNS resolver** (usually
run by your ISP or a public service). If the resolver doesn't already know, it asks around:

```text
 your computer ──1──▶ resolver ──2──▶ root server:  "ask the .com servers, here they are"
                         │      ──3──▶ .com server:  "ask example.com's own servers"
                         │      ──4──▶ example.com's server: "www.example.com is 203.0.113.7"
 your computer ◀──5──────┘  "203.0.113.7"  (and the resolver remembers it for a while)
```

Remembering answers is called **caching**, and it's why DNS is fast: popular names are almost
always already known, so the answer comes back in a few milliseconds. Here is a toy resolver,
with a cache, that makes the same three-step journey:

```python run
root = {"com": "com-server", "org": "org-server"}
tld_servers = {"com-server": {"example.com": "example-ns", "shop.com": "shop-ns"}}
name_servers = {"example-ns": {"www.example.com": "203.0.113.7",
                               "mail.example.com": "203.0.113.25"}}
cache = {}

def resolve(name):
    if name in cache:
        print(f"  {name}: found in cache -> {cache[name]}")
        return cache[name]
    tld = name.split(".")[-1]                          # 'com'
    domain = ".".join(name.split(".")[-2:])            # 'example.com'
    tld_server = root[tld]
    print(f"  ask root about .{tld}: go to {tld_server}")
    ns = tld_servers[tld_server][domain]
    print(f"  ask {tld_server} about {domain}: go to {ns}")
    ip = name_servers[ns][name]
    print(f"  ask {ns} about {name}: it is {ip}")
    cache[name] = ip
    return ip

print("First lookup:")
resolve("www.example.com")
print("Second lookup:")
resolve("www.example.com")
```

## What happens when you open a web page

Now you can follow the whole journey. You type `example.com/news` and press <kbd>Enter</kbd>.

**Step 1: DNS.** The browser asks for the IP address of `example.com` (from its own cache, the OS's
cache, or the resolver). Answer: `203.0.113.7`.

**Step 2: Connect (TCP).** The browser opens a TCP connection to `203.0.113.7`, port 443: the
three-way handshake. That's one **round trip** (there and back).

**Step 3: Secure it (TLS).** For addresses starting `https` (almost all today), the two sides set up
encryption with **TLS** (Transport Layer Security): they agree on secret keys, and the server
proves its identity with a digital **certificate**. Usually one more round trip. From now
on, anyone in between, such as the café's Wi-Fi, sees only scrambled bytes. This is what the
padlock in your browser means.

**Step 4: Ask (HTTP).** The browser sends an **HTTP request**, which is plain structured text
(before encryption) like this:

```text
GET /news HTTP/1.1
Host: example.com
User-Agent: (the browser's name and version)
Accept-Language: en-GB
```

**Step 5: Answer.** The server's program finds or builds the page and sends an **HTTP response**: a
**status code** and the content, typically HTML, the language that describes the page.

```text
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Length: 18342

<!DOCTYPE html><html><head><title>News</title> ...
```

Common status codes: **200** OK; **301** moved permanently (look elsewhere); **404** not
found; **500** the server itself went wrong.

**Step 6: More requests.** The HTML names other files it needs: images, style sheets, scripts. The
browser requests those too, many at once, often over the same connection. A typical news page
makes over a hundred requests, often to several different servers.

**Step 7: Draw.** The browser's rendering engine turns HTML into the page you see: laying out text,
decoding images (lesson 2), running scripts, and asking the OS and graphics hardware to draw
pixels on your screen.

Each of these steps travels down the layers on your machine, across the network as packets
through many routers, and up the layers on the server, and back again.

:::example Timing a page load
**Problem.** The server is far away, so one round trip takes 80 ms. The DNS answer takes 20 ms
(the resolver has it cached). The server needs 30 ms to build the page, which is small enough to
arrive in one round trip. Estimate how long until the HTML arrives.

**Plan.** Add up the steps in order: DNS, TCP handshake, TLS, then the request and response.

**Solution.**

1. DNS: 20 ms.
2. TCP handshake: one round trip, 80 ms.
3. TLS set-up: one round trip, 80 ms.
4. HTTP request and response: one round trip, 80 ms, plus 30 ms of server work.

```python run
rtt = 80
steps = [("DNS lookup", 20), ("TCP handshake", rtt), ("TLS set-up", rtt),
         ("HTTP request + response", rtt), ("server builds page", 30)]
total = 0
for name, ms in steps:
    total += ms
    print(f"{name:25} {ms:4} ms   (running total {total} ms)")
```

**Check.** About 290 ms before the first byte of HTML, and most of it is waiting for round trips,
not transferring data. This is why engineers fight to cut round trips: newer versions of TLS
need fewer, QUIC combines the connection and encryption set-up, and big websites put copies of
their content in data centres close to users (a **content delivery network**) so that each round
trip is short.
:::

## How fast can it be? Latency and bandwidth

Two different numbers describe a network's speed, and people constantly mix them up:

* **Bandwidth** is how much data per second the connection can carry, e.g. 100 Mbps. Think of
  the **number of lanes** on a motorway.
* **Latency** is how long one piece of data takes to get from one end to the other, usually
  quoted as **round-trip time** (RTT) in milliseconds. Think of the **length** of the motorway.

Adding lanes doesn't shorten the journey. Latency has a hard lower limit set by physics: light
in glass fibre travels at about 200,000 km per second, two-thirds of its speed in a vacuum. So
every 1,000 km of fibre adds at least 5 ms each way. Real routes are longer than straight lines
and every router adds a little delay, so real round-trip times are typically 1.5 to 2 times the
physical minimum.

| Route | Typical round-trip time (approximate) |
|---|---|
| your device to your home router (Wi-Fi) | 1 to 5 ms |
| to a server in the same city | 5 to 20 ms |
| across a continent | 40 to 100 ms |
| between continents | 100 to 300 ms |
| via a geostationary satellite | about 600 ms |

:::example The speed-of-light limit, London to Sydney
**Problem.** London and Sydney are about 17,000 km apart. What is the smallest possible
round-trip time through fibre?

**Plan.** Time = distance ÷ speed, doubled for there and back.

**Solution.**

1. One way: 17,000 km ÷ 200,000 km/s = 0.085 s = 85 ms.
2. Round trip: 2 × 85 = **170 ms**.

```python run
distance_km = 17_000
speed_km_s = 200_000          # light in optical fibre, approximately
one_way_ms = distance_km / speed_km_s * 1000
print("One way at least:", one_way_ms, "ms")
print("Round trip at least:", 2 * one_way_ms, "ms")
print("Page load needing 3 round trips: at least", 3 * 2 * one_way_ms, "ms")
```

**Check.** Measured round trips between London and Sydney are typically around 250 to 300 ms,
above our minimum, as expected, since cables don't follow the shortest path. No amount of money
can beat 170 ms with signals in fibre; that is why global companies build data centres on every
continent.
:::

:::warning Common mistakes
1. **"The internet" and "the web" are not the same.** The internet is the global network that
   carries packets; the **web** (web pages, HTTP) is one application that runs on it, alongside
   email, video calls, games and more.
2. **Confusing bandwidth with latency.** A faster plan (more Mbps) helps big downloads but does
   nothing for the delay before a game reacts; that's latency, mostly set by distance.
3. **Thinking data travels as one piece along a fixed wire.** It travels as many independent
   packets, possibly by different routes, reassembled at the far end.
4. **Thinking the padlock means a site is trustworthy.** HTTPS means the connection is encrypted
   and the server really owns that name. A scam site can have a padlock too; check the name.
5. **Thinking an IP address belongs to a person.** It belongs to a device's network connection,
   and many devices may share one public address through NAT.
:::

:::quiz Quick check
- q: "What does DNS do?"
  options: ["Encrypts web pages", "Turns names like `example.com` into IP addresses", "Splits data into packets", "Chooses the route for each packet"]
  answer: B
  solution: |
    1. DNS is the Domain Name System: a distributed directory of names.
    2. Its job is to translate a name into an IP address: **B**.
    3. A is TLS's job; C is done by the transport and internet layers; D is the routers' job.
- q: "Which statements about TCP are true? Select all that apply."
  type: multi
  options: ["It resends lost data", "It delivers data in the right order", "It is usually chosen for live video calls", "It starts with a three-way handshake"]
  answer: [A, B, D]
  solution: |
    1. A: TCP uses acknowledgements and retransmission: true.
    2. B: sequence numbers let it reorder data: true.
    3. C: false. Live calls usually use UDP, since late data is useless and waiting for resends would cause stutters.
    4. D: TCP connections start with SYN, SYN-ACK, ACK: true.
- q: "An IPv4 address is made of how many bits?"
  options: ["8", "32", "64", "128"]
  answer: B
  solution: |
    1. An IPv4 address is four bytes, written like `203.0.113.7`.
    2. 4 × 8 = **32 bits**, giving about 4.3 billion addresses.
    3. 8 is one byte; 128 is IPv6; 64 is neither.
- q: "A web server replies with status code 404. What does it mean?"
  options: ["Everything worked", "The page was not found", "The server crashed", "The page moved permanently"]
  answer: B
  solution: |
    1. Status codes in the 400s mean a problem with the request.
    2. **404** specifically means the requested page doesn't exist on that server: **B**.
    3. A is 200; C is a 500-series code; D is 301.
:::

## Exercises

:::exercise [easy] Counting addresses
How many different IPv4 addresses are possible? How many **bits** is an IPv6 address?

```python starter
ipv4_count = None
ipv6_bits = None
```
```python tests
assert None not in (ipv4_count, ipv6_bits), "Fill in both."
assert ipv4_count == 2 ** 32, "IPv4 addresses have 32 bits; how many patterns do 32 bits make?"
assert ipv6_bits == 128, "IPv6 addresses are four times as long as IPv4 ones."
print("Correct!")
```

:::solution
```python
ipv4_count = 2 ** 32      # 4,294,967,296
ipv6_bits = 128
```
32 bits make $2^{32} = 4{,}294{,}967{,}296$ patterns. IPv6 uses 128 bits: four times the bits,
but $2^{96}$ (about 79 billion billion billion) times as many addresses. You can write
`2 ** 32` in Python instead of typing the number.
:::
:::

:::exercise [easy] Put the steps in order
These are the steps of loading a web page, jumbled up. Put the letters in the right order, as a
list like `["A", "B", ...]`.

* A: the browser sends an HTTP request
* B: the browser looks up the server's IP address with DNS
* C: the browser draws the page on screen
* D: a TCP connection (and TLS encryption) is set up
* E: the server sends back an HTTP response with the HTML

```python starter
order = None
```
```python tests
assert order is not None, "Replace None with a list of letters."
order_clean = [str(x).strip().upper() for x in order]
assert sorted(order_clean) == ["A", "B", "C", "D", "E"], "Use each letter exactly once."
assert order_clean[0] == "B", "You can't connect to a server before you know its address."
assert order_clean == ["B", "D", "A", "E", "C"], "Close: you need a connection before you can send a request, and the page can only be drawn after the response arrives."
print("Correct!")
```

:::solution
```python
order = ["B", "D", "A", "E", "C"]
```
You need the address (B, DNS) before you can connect (D, TCP and TLS); you need a connection
before you can ask (A, HTTP request); the server answers (E); only then can the browser draw (C).
Each step depends on the one before it, which is why the round trips add up.
:::
:::

:::exercise [medium] How many packets?
A 1,000,000-byte photo is sent over TCP. Each packet can carry at most 1,460 bytes of data (the
rest of its 1,500 bytes being the 20-byte IP and 20-byte TCP headers). How many packets are
needed? How many bytes of **headers** are sent in total (40 per packet)?

```python starter
packets = None
header_bytes = None
```
```python tests
import math
assert None not in (packets, header_bytes), "Fill in both."
assert packets == math.ceil(1_000_000 / 1460), "Divide and round UP: a part-full last packet is still a packet."
assert header_bytes == packets * 40, "Each packet carries 40 bytes of headers."
print("Correct! Header overhead:", round(100 * header_bytes / 1_000_000, 1), "% extra")
```

:::hint
1,000,000 ÷ 1,460 = 684.9… You can't send 0.9 of a packet.
:::

:::solution
```python
packets = 685
header_bytes = 27400
```
1. 1,000,000 ÷ 1,460 ≈ 684.93, so 684 full packets aren't enough; we need **685** (the last
   one only partly full).
2. Headers: 685 × 40 = **27,400 bytes**, about 2.7% extra on top of the photo.

This overhead (plus the link layer's own) is one reason a "100 Mbps" connection never quite
delivers 12.5 MB of *file* per second, as promised in lesson 1.
:::
:::

:::exercise [medium] Which layer?
For each item, name its layer: `"application"`, `"transport"`, `"internet"` or `"link"`.

1. Wi-Fi radio signals between your laptop and router.
2. An IP address on a packet, read by a router.
3. TCP resending a lost packet.
4. The HTTP request `GET /news`.

```python starter
item1 = None
item2 = None
item3 = None
item4 = None
```
```python tests
assert None not in (item1, item2, item3, item4), "Fill in all four."
n = lambda s: str(s).strip().lower()
assert n(item1) == "link", "1: getting bits across one physical connection."
assert n(item2) == "internet", "2: addressing and routing between networks."
assert n(item3) == "transport", "3: reliability between two programs."
assert n(item4) == "application", "4: what the programs are actually saying."
print("Correct!")
```

:::solution
```python
item1 = "link"
item2 = "internet"
item3 = "transport"
item4 = "application"
```
Wi-Fi moves bits over one hop (**link**); IP addresses and routing get packets across many
networks (**internet**); TCP makes delivery reliable between programs (**transport**); HTTP is
the conversation between browser and server (**application**).
:::
:::

:::exercise [hard] Jeddah to New York
Jeddah and New York are about 10,300 km apart. Taking light in fibre as 200,000 km/s:

1. What is the minimum possible **round-trip time**, in milliseconds? Put it in `min_rtt_ms`.
2. Loading a page there takes DNS (from a nearby cache, ignore it), a TCP handshake, a TLS
   set-up and an HTTP request and response: three round trips. If the real round-trip time is
   1.5 times the minimum, how many milliseconds does that take? Put it in `page_ms`.

```python starter
min_rtt_ms = None
page_ms = None
```
```python tests
assert None not in (min_rtt_ms, page_ms), "Fill in both."
m = 2 * 10_300 / 200_000 * 1000
assert abs(min_rtt_ms - m) < 1, "Round trip = 2 × distance ÷ speed; convert seconds to milliseconds."
assert abs(page_ms - 3 * 1.5 * m) < 2, "Three round trips, each 1.5 times the minimum."
print("Correct!")
```

:::hint
One way: 10,300 ÷ 200,000 = 0.0515 s. Double it for the round trip and multiply by 1,000 for ms.
:::

:::solution
```python
min_rtt_ms = 103
page_ms = 463.5
```
1. One way: 10,300 ÷ 200,000 = 0.0515 s = 51.5 ms. Round trip: **103 ms**.
2. Realistic round trip: 1.5 × 103 = 154.5 ms. Three of them: **463.5 ms**, nearly half a second
   before the first byte of the page arrives, however fast the connection's bandwidth.

This is why a site hosted only in New York feels sluggish in Jeddah, and why big services keep
copies of their content in the Middle East: shorter distance is the only way to beat the speed of
light.
:::
:::

:::exercise [hard] Reassemble the message
These packets arrived, in this order. Each is `(sequence number, text)`:

```text
(5, "of ")   (1, "The ")   (7, "networks.")   (3, "is a ")   (2, "internet ")   (6, "many ")
```

1. Which sequence number is missing? Put it in `missing`.
2. The sender resends it as `(4, "network ")`. What is the full message? Put it in `message`.

```python starter
missing = None
message = None
```
```python tests
assert None not in (missing, message), "Fill in both."
assert missing == 4, "List the sequence numbers you have, 1 to 7, and look for the gap."
assert message.strip() == "The internet is a network of many networks.", "Put all seven pieces in order of sequence number and join them, spaces included."
print("Correct!")
```

:::hint
Sort the packets by their first number: 1, 2, 3, ?, 5, 6, 7.
:::

:::solution
```python
missing = 4
message = "The internet is a network of many networks."
```
1. Sequence numbers received: 5, 1, 7, 3, 2, 6. Sorted: 1, 2, 3, 5, 6, 7. The gap is **4**.
2. In order: 1 "The ", 2 "internet ", 3 "is a ", 4 "network ", 5 "of ", 6 "many ",
   7 "networks." Joined: **The internet is a network of many networks.**

This is exactly what TCP does for you on every download: it notices gaps from the sequence
numbers, asks for the missing pieces, and hands the program the data in order, so the program
never has to think about packets at all.
:::
:::

:::summary
- The **internet** is a **network of networks**, linked by routers and mostly by optical fibre, run by many organisations following shared **protocols**.
- Every device has an **IP address** (IPv4: 32 bits, nearly exhausted; IPv6: 128 bits); **ports** pick the program; **NAT** lets a home share one public address.
- Data travels in **packets** with headers; **routers** forward each packet one **hop** at a time, and packets may arrive out of order or not at all.
- **TCP** adds a handshake, sequence numbers, acknowledgements and retransmission for reliable, ordered delivery; **UDP** skips all that for speed.
- Work is split into **layers**: application (HTTP, DNS), transport (TCP, UDP), internet (IP), link (Wi-Fi, Ethernet), each wrapping the one above.
- **DNS** turns names into IP addresses, with heavy **caching**.
- Opening a page: DNS → TCP handshake → TLS → HTTP request → response → more requests → drawing. **Latency** (round trips, limited by the speed of light) often matters more than **bandwidth**.
:::
