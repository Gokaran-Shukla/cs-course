---
title: "The application layer: HTTP and DNS"
minutes: 80
objectives:
  - "Describe the client-server and peer-to-peer architectures and what applications need from transport"
  - "Read, parse and build HTTP/1.1 requests and responses, including headers, status codes and bodies"
  - "Explain persistent connections, cookies and conditional requests, and estimate page-load times"
  - "Explain the DNS hierarchy, resource records, iterative and recursive resolution and caching"
  - "Encode and decode DNS messages and names at the byte level"
---

Open the developer tools in your browser, reload a news site, and count the requests: often more
than a hundred, to a dozen different servers, each preceded by a question to DNS. All of it is two
simple protocols repeated over and over. HTTP is so simple that you can type a request by hand,
and DNS is a distributed database that answers billions of questions a day without any central
server holding all the answers. By the end of this lesson you will parse HTTP messages byte by
byte, write a tiny web application, and build a DNS resolver that walks from the root of the
naming tree to an answer, the same journey your laptop's resolver makes many times a minute.

## Applications and their architectures

Network applications are programs on hosts at the edge that talk to each other by exchanging
**messages**. The network core never runs application code, which is why a new application, such
as a video-call service, can spread worldwide without anybody changing a router.

Two architectures dominate:

* **Client-server.** A **server** is an always-on host with a fixed, well-known address. **Clients**
  contact it; clients do not talk to each other directly. The web, email and DNS work this way.
  Big services spread one logical server over data centres with many thousands of machines.
* **Peer-to-peer (P2P).** Hosts, called **peers**, talk directly to each other, each acting as both
  client and server. BitTorrent file sharing is the classic example: every peer that downloads part
  of a file also uploads it to others, so capacity grows with the number of users.

In any conversation, the process that starts it is the **client** and the one that waits to be
contacted is the **server**, even in P2P. A process is found by an **IP address** (which host) and
a **port number** (which process on that host). Well-known services have standard ports: 80 for
HTTP, 443 for HTTPS, 53 for DNS, 25 for SMTP.

Applications choose a transport protocol according to what they need:

| Application | Data loss acceptable? | Timing sensitive? | Transport |
|---|---|---|---|
| Web pages, file transfer, email | no | no | TCP |
| Video calls, games | a little | yes, tens of ms | UDP (or QUIC) |
| Streaming video | no (buffered) | a few seconds | TCP or QUIC |
| DNS | retried by the application | yes | UDP, falling back to TCP |

## HTTP: the protocol of the web

A web page is made of **objects**: an HTML file, images, style sheets, scripts. Each has an
address written in the pattern `scheme://host:port/path?query`, for example the scheme `https`, the
host `example.com`, the default port 443 and the path `/news/today.html`. The **HyperText Transfer
Protocol (HTTP)** fetches objects: the client sends a **request**, the server replies with a
**response**. HTTP itself is **stateless**: the server keeps no memory of earlier requests.

HTTP/1.1 messages are plain text lines ended by a carriage return and line feed, written `\r\n`
(**CRLF**). A request looks like this:

```text
GET /news/today.html HTTP/1.1\r\n          <- request line: method, path, version
Host: example.com\r\n                      <- header lines: "Name: value"
User-Agent: TinyBrowser/0.1\r\n
Accept-Language: en-GB\r\n
\r\n                                       <- empty line ends the header
(optional body)
```

The **request line** has a **method**, the **path** of the object, and the version. The main methods:

| Method | Meaning | Body? |
|---|---|---|
| `GET` | fetch the object | no |
| `HEAD` | like GET, but only the headers | no |
| `POST` | send data to the server, such as a form | yes |
| `PUT` | store the body at this path | yes |
| `DELETE` | remove the object at this path | no |

The response has a **status line** with a three-digit **status code**, then headers, then the body:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/html; charset=utf-8\r\n
Content-Length: 47\r\n
\r\n
<html><body><h1>Today's news</h1></body></html>
```

The first digit of the status code gives its class: 1xx informational, **2xx success** (200 OK,
201 Created, 204 No Content), **3xx redirection** (301 Moved Permanently, 304 Not Modified),
**4xx client error** (400 Bad Request, 403 Forbidden, 404 Not Found) and **5xx server error**
(500 Internal Server Error, 503 Service Unavailable).

How does the receiver know where the body ends? The header ends at the first empty line
(`\r\n\r\n`), and the **`Content-Length`** header says how many bytes of body follow. Parsing is
just careful string handling:

```python run
raw = (b"POST /comments HTTP/1.1\r\n"
       b"Host: example.com\r\n"
       b"Content-Type: text/plain\r\n"
       b"Content-Length: 11\r\n"
       b"\r\n"
       b"Great post!")

def parse_request(data):
    head, sep, rest = data.partition(b"\r\n\r\n")
    if not sep:
        raise ValueError("incomplete header")
    lines = head.decode("iso-8859-1").split("\r\n")
    method, path, version = lines[0].split(" ")
    headers = {}
    for line in lines[1:]:
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()   # header names ignore case
    length = int(headers.get("content-length", "0"))
    body = rest[:length]
    return method, path, version, headers, body

method, path, version, headers, body = parse_request(raw)
print("method :", method)
print("path   :", path)
print("version:", version)
print("headers:", headers)
print("body   :", body)
```

Three details matter. Header **names** are case-insensitive (`Content-Length` and
`content-length` are the same header), so we store them in lower case. Headers are bytes on the
wire; we decode them as ISO-8859-1, which maps every byte to a character and never fails. And the
body is raw bytes: it may be an image, not text.

:::example A tiny web application
**Problem.** Write `handle(request_bytes)` that serves two pages from an in-memory dictionary,
answers `404` for unknown paths and `405 Method Not Allowed` for methods other than GET and HEAD,
and returns the complete response as bytes.

**Plan.** Parse the request with `parse_request` from above. Look up the path. Build a status line,
`Content-Type` and `Content-Length` headers, an empty line and the body. For HEAD, send the
headers but not the body.

**Solution.**

1. Keep the site as a dict from path to `(content type, bytes)`.
2. Choose the status and body.
3. Assemble the response, computing `Content-Length` from the body's length **in bytes**.

```python run
SITE = {
    "/": ("text/html; charset=utf-8", "<h1>Welcome</h1>".encode()),
    "/hello.txt": ("text/plain; charset=utf-8", "Hello, Thuwal! مرحبا".encode()),
}
REASONS = {200: "OK", 404: "Not Found", 405: "Method Not Allowed"}

def parse_request(data):
    head, _, rest = data.partition(b"\r\n\r\n")
    lines = head.decode("iso-8859-1").split("\r\n")
    method, path, version = lines[0].split(" ")
    headers = {}
    for line in lines[1:]:
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()
    return method, path, version, headers, rest[:int(headers.get("content-length", "0"))]

def handle(data):
    method, path, version, headers, body = parse_request(data)
    if method not in ("GET", "HEAD"):
        status, ctype, content = 405, "text/plain", b"only GET and HEAD\n"
    elif path in SITE:
        status, (ctype, content) = 200, SITE[path]
    else:
        status, ctype, content = 404, "text/plain", b"no such page\n"
    head = (f"HTTP/1.1 {status} {REASONS[status]}\r\n"
            f"Content-Type: {ctype}\r\n"
            f"Content-Length: {len(content)}\r\n"
            "\r\n").encode("iso-8859-1")
    return head + (b"" if method == "HEAD" else content)

for req in [b"GET /hello.txt HTTP/1.1\r\nHost: x\r\n\r\n",
            b"HEAD /hello.txt HTTP/1.1\r\nHost: x\r\n\r\n",
            b"GET /missing HTTP/1.1\r\nHost: x\r\n\r\n",
            b"DELETE / HTTP/1.1\r\nHost: x\r\n\r\n"]:
    print(handle(req))
    print()
```

**Check.** The text `Hello, Thuwal! مرحبا` has 20 characters but the Arabic letters take two bytes
each in UTF-8, so `Content-Length` is 25, correctly counted from the encoded bytes. The HEAD
response has the same headers as the GET but no body. In the project at the end of this module you
will put a function just like this behind a real socket and point a real browser at it.
:::

### Connections and page-load time

HTTP runs over TCP, and opening a TCP connection costs one **round-trip time (RTT)**, the time for
a small packet to go to the server and back, before any request can be sent. Then each request
and response costs another RTT plus the transmission time of the object.

* **Non-persistent connections** (the HTTP/1.0 default): a new TCP connection for every object, so
  each object costs about **2 RTT**.
* **Persistent connections** (the HTTP/1.1 default): the connection stays open, so after the first
  handshake each object costs about **1 RTT**.
* **HTTP/2** (2015) multiplexes many requests at once over one connection, so all the images on a
  page can be requested together in roughly **one RTT**. **HTTP/3** (2022) does the same over QUIC,
  which runs on UDP and combines the connection and encryption handshakes.

```python run
rtt = 0.080          # 80 ms round trip
objects = 1 + 10     # the HTML page plus 10 images, all small

non_persistent = objects * 2 * rtt
persistent = rtt + objects * rtt                  # one handshake, then one RTT per object
multiplexed = rtt + rtt + rtt                     # handshake, the HTML, then all images at once
for name, t in [("non-persistent, one at a time", non_persistent),
                ("persistent, one at a time", persistent),
                ("persistent, multiplexed (HTTP/2)", multiplexed)]:
    print(f"{name:34s} {t*1000:6.0f} ms")
```

On a long-distance connection, round trips, not bandwidth, decide how fast a page loads. That is
why so much of web engineering is about removing round trips. (TLS encryption adds one more round
trip per connection in TLS 1.3; it is the subject of a later module.)

### Cookies and caching

Because HTTP is stateless, websites that need to remember you, such as a shopping basket or a
login, use **cookies**. The server's response includes a header like `Set-Cookie: session=8f2a1c`;
the browser stores it and sends `Cookie: session=8f2a1c` with every later request to that site.
The server uses the value as a key into its own database. Cookies are also how advertising
networks track people across sites, which is why browsers increasingly restrict third-party
cookies.

To avoid downloading the same object again, browsers and proxy servers keep **caches**. A cached
copy can be checked with a **conditional GET**: the client sends `If-Modified-Since: <date>` or
`If-None-Match: <tag>` (the tag, called an **ETag**, is a fingerprint of the object that the
server sent earlier). If the object has not changed, the server replies `304 Not Modified` with no
body, saving the transfer. Headers such as `Cache-Control: max-age=3600` let the client reuse the
copy for an hour without asking at all.

## DNS: names to addresses

People use names; IP routes by addresses. The **Domain Name System (DNS)** maps one to the other.
It is three things at once: a hierarchical **name space**, a **distributed database** of records
held by many servers, and a **protocol** for querying them, normally over UDP port 53.

Names form a tree read from right to left. The **root** is at the top, then **top-level domains
(TLDs)** such as `com`, `org`, `sa` and `ie`, then names inside them such as `example.com`, then
`www.example.com`. Each piece between dots is a **label**. Responsibility is delegated down the
tree: the root servers know which servers handle each TLD; the TLD servers know which servers are
**authoritative** for each domain below them; and the authoritative servers hold the actual
records.

```text
                          . (root)
            ┌─────────────┼──────────────┐
           com           org            sa
        ┌───┴────┐        │              │
   example.com  shop.com  wikipedia.org  kaust.edu.sa ...
        │
  www.example.com
```

There are 13 named root server identities, `a` to `m`, but each is served by many machines spread
around the world, well over a thousand in total, all answering at the same address; a query goes to
the nearest one. This trick of announcing one address from many places is called **anycast**.

### Resource records

The database holds **resource records (RRs)**, each a tuple of name, type, value and **TTL** (time
to live: how many seconds others may cache it). The common types:

| Type | Value | Example |
|---|---|---|
| `A` | an IPv4 address | `www.example.com A 203.0.113.7` |
| `AAAA` | an IPv6 address | `www.example.com AAAA 2001:db8::7` |
| `NS` | the name of an authoritative server for a zone | `example.com NS ns1.example.com` |
| `CNAME` | the canonical name this name is an alias for | `shop.example.com CNAME stores.cdn.net` |
| `MX` | a mail server for the domain, with a preference | `example.com MX 10 mail.example.com` |

A **referral** is an answer that says "I don't know, but these servers do": a set of NS records,
usually with the A records of those servers attached as **glue** so the asker can contact them.

### Resolving a name

Your laptop does not walk the tree itself. It sends one **recursive query** to a **recursive
resolver** (run by your ISP, your campus or a public service): "find me the answer, whatever it
takes". The resolver then makes **iterative queries**: it asks a root server, which replies with a
referral to the TLD servers; it asks a TLD server, which refers it to the domain's authoritative
servers; it asks one of those and gets the answer. Then it caches everything it learned for as
long as each record's TTL allows.

:::example An iterative resolver over an in-memory internet
**Problem.** Model three levels of DNS servers as Python dicts and write a resolver that starts at
the root, follows referrals, follows CNAME aliases, and prints every query it makes.

**Plan.** Each server holds a list of records `(name, type, value)`. Asking a server for a name
returns the matching `A` or `CNAME` records if it has them; otherwise the `NS` records for the
longest suffix of the name that it knows about (a referral), plus glue `A` records for those
servers.

**Solution.**

1. Write `ask(server, name)` that returns `(answers, referral_servers)`.
2. Loop: ask the current server; if it gives an `A`, done; if it gives a `CNAME`, restart from the
   root with the new name; if it refers, pick the first referred server and repeat.
3. Count the queries and guard against loops.

```python run
SERVERS = {
    "root": [("com", "NS", "tld-com"), ("net", "NS", "tld-net"),
             ("tld-com", "A", "192.0.2.1"), ("tld-net", "A", "192.0.2.2")],
    "tld-com": [("example.com", "NS", "ns1.example.com"), ("ns1.example.com", "A", "198.51.100.53")],
    "tld-net": [("cdn.net", "NS", "ns.cdn.net"), ("ns.cdn.net", "A", "198.51.100.99")],
    "ns1.example.com": [("www.example.com", "A", "203.0.113.7"),
                        ("shop.example.com", "CNAME", "stores.cdn.net")],
    "ns.cdn.net": [("stores.cdn.net", "A", "203.0.113.200")],
}

def ask(server, name):
    records = SERVERS[server]
    answers = [r for r in records if r[0] == name and r[1] in ("A", "CNAME")]
    if answers:
        return answers, []
    # referral: NS records for the longest zone that the name ends with
    zones = [r for r in records if r[1] == "NS" and (name == r[0] or name.endswith("." + r[0]))]
    if not zones:
        return [], []
    best = max(len(r[0]) for r in zones)
    return [], [r[2] for r in zones if len(r[0]) == best]

def resolve(name, max_queries=20):
    server, queries = "root", 0
    while queries < max_queries:
        answers, referral = ask(server, name)
        queries += 1
        print(f"  ask {server:16s} about {name:18s} ->", answers or referral or "nothing")
        if answers:
            name_, rtype, value = answers[0]
            if rtype == "A":
                return value, queries
            name, server = value, "root"         # CNAME: start again with the new name
        elif referral:
            server = referral[0]
        else:
            raise LookupError(f"no such name: {name}")
    raise RuntimeError("too many queries: probably a loop")

for n in ["www.example.com", "shop.example.com"]:
    print(n)
    print("  answer:", resolve(n))
```

**Check.** `www.example.com` needs three queries: root, `.com`, then the authoritative server, as
expected. `shop.example.com` takes six, because the alias sends the resolver back to the root for
`stores.cdn.net`. A real resolver would have cached the root's referral for `.net` and skipped
straight to the `.net` servers; you will add that cache in the exercises.
:::

Caching is what makes DNS fast. Referrals for TLDs have TTLs of a day or two, so a busy resolver
almost never asks a root server. Records for popular names stay cached for minutes to hours.
The cost is staleness: if a site moves to a new address, resolvers keep giving out the old one
until the TTL expires, which is why operators lower TTLs a day before a planned move.

## DNS messages at the byte level

DNS queries and replies share one binary format: a 12-byte **header**, then a **question**
section, then **answer**, **authority** and **additional** sections of resource records.

```text
 0               16              32
 +---------------+---------------+
 |      ID       |     flags     |   ID matches a reply to its query
 +---------------+---------------+   flags: QR (reply?), opcode, AA, TC, RD (recursion desired),
 |   QDCOUNT     |   ANCOUNT     |          RA, response code (0 = no error, 3 = no such name)
 +---------------+---------------+
 |   NSCOUNT     |   ARCOUNT     |   counts of records in each section
 +---------------+---------------+
 | question: QNAME (labels), QTYPE (16 bits), QCLASS (16 bits) |
```

A name is written as a sequence of labels, each preceded by its length in one byte, ending with a
zero byte: `www.example.com` becomes `3 w w w 7 e x a m p l e 3 c o m 0`. Each label can be at most
63 bytes. The query type is a number: 1 for A, 2 for NS, 5 for CNAME, 15 for MX, 28 for AAAA; the
class is 1 for "internet".

```python run
import struct

def encode_name(name):
    out = b""
    for label in name.rstrip(".").split("."):
        out += bytes([len(label)]) + label.encode("ascii")
    return out + b"\x00"

def build_query(qid, name, qtype=1, recursion_desired=True):
    flags = 0x0100 if recursion_desired else 0       # the RD bit
    header = struct.pack("!HHHHHH", qid, flags, 1, 0, 0, 0)   # one question
    question = encode_name(name) + struct.pack("!HH", qtype, 1)
    return header + question

q = build_query(0x1A2B, "www.example.com")
print(len(q), "bytes:", q.hex(" "))

qid, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", q[:12])
print(f"id=0x{qid:04x} flags=0x{flags:04x} questions={qd} answers={an}")
print("RD bit set:", bool(flags & 0x0100), "  is a reply:", bool(flags & 0x8000))
```

These 33 bytes are exactly what your computer sends to a resolver when it looks up the name; a
packet capture tool such as Wireshark would show the same hex. Replies use the same layout, with
the QR bit set and records in the answer section. To keep replies small, a name that already
appeared in the message is replaced by a two-byte **pointer** whose top two bits are `11`, followed
by the 14-bit offset of the earlier copy. You will decode those pointers in the module project.

:::warning Common mistakes
1. **Using `\n` instead of `\r\n`.** HTTP/1.1 lines end with CRLF. Many servers accept a bare
   `\n`, but your parser should not rely on it, and your server must send `\r\n`.
2. **Counting characters instead of bytes.** `Content-Length` is in bytes. `len("مرحبا")` is 5
   but its UTF-8 encoding is 10 bytes. Encode first, then measure.
3. **Treating header names as case-sensitive.** `Host`, `host` and `HOST` are the same header.
   (Header *values*, and paths, generally are case-sensitive.)
4. **Assuming the body is text.** It may be an image or compressed data. Keep it as bytes.
5. **Confusing recursive and iterative queries.** Your laptop asks its resolver recursively; the
   resolver asks root, TLD and authoritative servers iteratively.
6. **Forgetting the final zero byte** when encoding a DNS name, or forgetting that each label's
   length byte limits labels to 63 characters.
7. **Thinking DNS changes are instant.** Old answers live in caches until their TTL runs out.
:::

:::quiz Quick check
- q: "Which line correctly ends the header section of an HTTP/1.1 message?"
  options: ["A line containing only `END`", "An empty line, so the bytes `\\r\\n\\r\\n` appear", "The `Content-Length` header", "A zero byte"]
  answer: B
  solution: |
    1. Each header line ends with CRLF (`\r\n`).
    2. The header section ends with an empty line, so the last header's CRLF is followed directly by another CRLF: `\r\n\r\n`.
    3. `Content-Length` (C) tells you how long the **body** is, not where the header ends. A zero byte (D) ends a DNS name, not an HTTP header. HTTP has no `END` line (A).
- q: "A page has an HTML file and 4 small images on a server 50 ms away (one RTT is 50 ms). Roughly how long do non-persistent HTTP connections take, fetching one object at a time?"
  options: ["250 ms", "300 ms", "500 ms", "100 ms"]
  answer: C
  solution: |
    1. Non-persistent HTTP opens a new TCP connection for every object: one RTT for the handshake and one for the request and response, so 2 RTT per object.
    2. There are 5 objects: $5 \times 2 \times 50 = 500$ ms.
    3. 300 ms (B) is the persistent case: $50 + 5 \times 50$. 250 ms (A) forgets the handshake entirely. 100 ms (D) is one object's cost.
- q: "Which statements about DNS are true? Select all that apply."
  type: multi
  options: ["An NS record names an authoritative server for a zone", "Root servers store the A record of every website", "A CNAME record says a name is an alias for another name", "A record's TTL limits how long others may cache it"]
  answer: [A, C, D]
  solution: |
    1. A is true: NS records point to the servers responsible for a zone, which is how delegation works.
    2. B is false: root servers only know the servers for each TLD and refer you there. No server holds every record; that is the point of a distributed database.
    3. C is true: a CNAME maps an alias to its canonical name, and resolution continues with that name.
    4. D is true: the TTL, in seconds, says how long the record may be cached.
- q: "How many bytes does `example.com` take when encoded as a DNS name?"
  options: ["11", "12", "13", "14"]
  answer: C
  solution: |
    1. The labels are `example` (7 bytes) and `com` (3 bytes).
    2. Each label is preceded by a length byte: $1 + 7 + 1 + 3 = 12$.
    3. A zero byte ends the name: $12 + 1 = 13$.
    4. 11 (A) is just the text with its dot; 12 (B) forgets the final zero byte.
:::

## Exercises

:::exercise [easy] The request line
Write `parse_request_line(line)` that splits an HTTP request line such as
`"GET /index.html HTTP/1.1"` into a tuple `(method, path, version)`. If the line does not have
exactly three parts separated by single spaces, or the version does not start with `HTTP/`, raise
`ValueError`.

```python starter
def parse_request_line(line):
    pass
```

```python tests
assert parse_request_line("GET /index.html HTTP/1.1") == ("GET", "/index.html", "HTTP/1.1")
assert parse_request_line("POST /api/items?id=3 HTTP/1.0") == ("POST", "/api/items?id=3", "HTTP/1.0")
for bad in ["GET /index.html", "GET  /x HTTP/1.1", "GET /x FTP/1.0", "", "GET /a b HTTP/1.1"]:
    try:
        parse_request_line(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"should reject {bad!r}")
```

:::solution
```python
def parse_request_line(line):
    parts = line.split(" ")
    if len(parts) != 3 or not all(parts) or not parts[2].startswith("HTTP/"):
        raise ValueError(f"bad request line: {line!r}")
    return tuple(parts)
```
`split(" ")` (with an explicit separator) keeps empty strings, so a double space produces an empty
part that `all(parts)` rejects. A server must reject malformed input with `400 Bad Request` rather
than guess, because guessing is how request-smuggling security bugs begin.
:::
:::

:::exercise [easy] Status classes
Write `status_class(code)` returning `"informational"`, `"success"`, `"redirection"`,
`"client error"` or `"server error"` for codes 100 to 599, and raising `ValueError` otherwise.

```python starter
def status_class(code):
    pass
```

```python tests
assert status_class(200) == "success"
assert status_class(204) == "success"
assert status_class(304) == "redirection"
assert status_class(404) == "client error"
assert status_class(503) == "server error"
assert status_class(101) == "informational"
for bad in (99, 600, 0, -200):
    try:
        status_class(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad} is not a status code")
```

:::solution
```python
def status_class(code):
    names = {1: "informational", 2: "success", 3: "redirection",
             4: "client error", 5: "server error"}
    if not 100 <= code <= 599:
        raise ValueError(f"not an HTTP status code: {code}")
    return names[code // 100]
```
The first digit is `code // 100`. A client that does not know a particular code, say 418, must
treat it like the `x00` code of its class, which is exactly why the classes exist.
:::
:::

:::exercise [medium] Headers, properly
Write `parse_headers(lines)` that takes a list of header lines (without CRLF) and returns a dict
with **lower-case** names and values with surrounding spaces removed. If a header appears more than
once, join the values with `", "` in order. Ignore empty lines. A line with no colon raises
`ValueError`.

```python starter
def parse_headers(lines):
    pass
```

```python tests
h = parse_headers(["Host: example.com", "Accept:  text/html ", "accept: image/png", "X-Empty:"])
assert h == {"host": "example.com", "accept": "text/html, image/png", "x-empty": ""}, h
assert parse_headers([]) == {}
assert parse_headers(["", "A: 1"]) == {"a": "1"}
assert parse_headers(["Time: 12:30:00"]) == {"time": "12:30:00"}, "split only at the first colon"
try:
    parse_headers(["this line has no colon"])
except ValueError:
    pass
else:
    raise AssertionError("a line without a colon is malformed")
```

:::hint
`line.partition(":")` splits at the **first** colon only, which matters for values like times.
:::

:::solution
```python
def parse_headers(lines):
    headers = {}
    for line in lines:
        if not line:
            continue
        name, sep, value = line.partition(":")
        if not sep:
            raise ValueError(f"malformed header: {line!r}")
        name, value = name.strip().lower(), value.strip()
        headers[name] = headers[name] + ", " + value if name in headers else value
    return headers
```
Joining repeated headers with a comma is what the HTTP standard says is equivalent for most
headers. (`Set-Cookie` is the famous exception, because cookie values may contain commas; real
libraries keep it as a list.)
:::
:::

:::exercise [medium] DNS names in and out
Write `encode_name(name)` returning the DNS wire form of a name (length-prefixed labels and a final
zero byte), raising `ValueError` for an empty label or one longer than 63 bytes; the name `"."`
or `""` means the root and encodes as `b"\x00"`. Also write `decode_name(data, offset)` that reads
a name (without compression pointers) starting at `offset` and returns `(name, next_offset)`.

```python starter
def encode_name(name):
    pass

def decode_name(data, offset):
    pass
```

```python tests
assert encode_name("www.example.com") == b"\x03www\x07example\x03com\x00"
assert encode_name("example.com.") == b"\x07example\x03com\x00", "a trailing dot is allowed"
assert encode_name(".") == b"\x00" and encode_name("") == b"\x00"
for bad in ["a..b", "x" * 64 + ".com"]:
    try:
        encode_name(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"should reject {bad!r}")
data = b"\xff\xff" + encode_name("mail.example.org") + b"\x00\x01"
assert decode_name(data, 2) == ("mail.example.org", 2 + 18)
assert decode_name(b"\x00", 0) == ("", 1)
```

:::solution
```python
def encode_name(name):
    name = name.rstrip(".")
    if not name:
        return b"\x00"
    out = b""
    for label in name.split("."):
        raw = label.encode("ascii")
        if not 1 <= len(raw) <= 63:
            raise ValueError(f"bad label {label!r}")
        out += bytes([len(raw)]) + raw
    return out + b"\x00"

def decode_name(data, offset):
    labels = []
    while True:
        n = data[offset]
        offset += 1
        if n == 0:
            return ".".join(labels), offset
        labels.append(data[offset:offset + n].decode("ascii"))
        offset += n
```
Returning the next offset is the key design decision: a DNS message is parsed by walking a single
offset through the bytes, and each parsing function tells the caller where the next field starts.
The 63-byte limit is not arbitrary: the top two bits of a length byte are reserved, and `11`
marks a compression pointer.
:::
:::

:::exercise [hard] A resolver with CNAMEs and a referral cache
Using the `SERVERS` table and `ask` function from the worked example (copied into the starter),
write `resolve(name, cache)` that returns `(address, queries)`. `cache` is a dict from zone name
(such as `"net"` or `"example.com"`) to a server name. Before asking the root, find the **longest**
cached zone that the name falls in and start there instead. Every time you follow a referral for
zone *Z*, store it in the cache. Raise `LookupError` for a name that does not exist and
`RuntimeError` after 20 queries.

```python starter
SERVERS = {
    "root": [("com", "NS", "tld-com"), ("net", "NS", "tld-net"),
             ("tld-com", "A", "192.0.2.1"), ("tld-net", "A", "192.0.2.2")],
    "tld-com": [("example.com", "NS", "ns1.example.com"), ("ns1.example.com", "A", "198.51.100.53")],
    "tld-net": [("cdn.net", "NS", "ns.cdn.net"), ("ns.cdn.net", "A", "198.51.100.99")],
    "ns1.example.com": [("www.example.com", "A", "203.0.113.7"),
                        ("shop.example.com", "CNAME", "stores.cdn.net"),
                        ("loop.example.com", "CNAME", "loop.example.com")],
    "ns.cdn.net": [("stores.cdn.net", "A", "203.0.113.200")],
}

def ask(server, name):
    """Returns (answers, (zone, servers)) - zone is the referred zone or None."""
    records = SERVERS[server]
    answers = [r for r in records if r[0] == name and r[1] in ("A", "CNAME")]
    if answers:
        return answers, (None, [])
    zones = [r for r in records if r[1] == "NS" and (name == r[0] or name.endswith("." + r[0]))]
    if not zones:
        return [], (None, [])
    best = max(zones, key=lambda r: len(r[0]))[0]
    return [], (best, [r[2] for r in zones if r[0] == best])

def resolve(name, cache):
    pass
```

```python tests
SERVERS = {
    "root": [("com", "NS", "tld-com"), ("net", "NS", "tld-net"),
             ("tld-com", "A", "192.0.2.1"), ("tld-net", "A", "192.0.2.2")],
    "tld-com": [("example.com", "NS", "ns1.example.com"), ("ns1.example.com", "A", "198.51.100.53")],
    "tld-net": [("cdn.net", "NS", "ns.cdn.net"), ("ns.cdn.net", "A", "198.51.100.99")],
    "ns1.example.com": [("www.example.com", "A", "203.0.113.7"),
                        ("shop.example.com", "CNAME", "stores.cdn.net"),
                        ("loop.example.com", "CNAME", "loop.example.com")],
    "ns.cdn.net": [("stores.cdn.net", "A", "203.0.113.200")],
}

def ask(server, name):
    """Returns (answers, (zone, servers)) - zone is the referred zone or None."""
    records = SERVERS[server]
    answers = [r for r in records if r[0] == name and r[1] in ("A", "CNAME")]
    if answers:
        return answers, (None, [])
    zones = [r for r in records if r[1] == "NS" and (name == r[0] or name.endswith("." + r[0]))]
    if not zones:
        return [], (None, [])
    best = max(zones, key=lambda r: len(r[0]))[0]
    return [], (best, [r[2] for r in zones if r[0] == best])

cache = {}
assert resolve("www.example.com", cache) == ("203.0.113.7", 3)
assert cache == {"com": "tld-com", "example.com": "ns1.example.com"}, cache
assert resolve("www.example.com", cache) == ("203.0.113.7", 1), "start at the cached example.com server"
assert resolve("shop.example.com", cache) == ("203.0.113.200", 4), "1 at ns1, then root, .net, ns.cdn.net"
assert resolve("stores.cdn.net", cache) == ("203.0.113.200", 1)
try:
    resolve("nope.example.com", cache)
except LookupError:
    pass
else:
    raise AssertionError("missing names raise LookupError")
try:
    resolve("loop.example.com", {})
except RuntimeError:
    pass
else:
    raise AssertionError("CNAME loops must be stopped")
```

:::hint
Write a helper `start_server(name, cache)` that checks each cached zone `z` for
`name == z or name.endswith("." + z)` and returns the server of the longest match, or `"root"`.
Call it at the start and again after each CNAME.
:::

:::solution
```python
def start_server(name, cache):
    matches = [z for z in cache if name == z or name.endswith("." + z)]
    return cache[max(matches, key=len)] if matches else "root"

def resolve(name, cache):
    server = start_server(name, cache)
    queries = 0
    while queries < 20:
        answers, (zone, servers) = ask(server, name)
        queries += 1
        if answers:
            _, rtype, value = answers[0]
            if rtype == "A":
                return value, queries
            name = value                          # follow the alias
            server = start_server(name, cache)
        elif servers:
            cache[zone] = servers[0]
            server = servers[0]
        else:
            raise LookupError(name)
    raise RuntimeError("too many queries")
```
After the first lookup the cache knows `com` and `example.com`, so the second lookup goes straight
to the authoritative server: one query instead of three. For `shop.example.com`, the CNAME points
into `.net`, which is not cached yet, so the resolver goes back to the root once. This is exactly
why real resolvers rarely touch the root: TLD referrals are cached for days. The loop guard matters
too: a CNAME chain that points back to itself is a real misconfiguration, and resolvers cap the
chain length.
:::
:::

:::exercise [hard] A TTL cache with a clock
Write a class `DnsCache` with methods `put(name, value, ttl, now)` and `get(name, now)`. `get`
returns the value if it was stored at time `t` with TTL `ttl` and `now < t + ttl`; otherwise it
returns `None` and removes the expired entry. Also keep counters `hits` and `misses` (a `get` that
returns a value is a hit). Finally, `ttl_left(name, now)` returns the whole seconds of life left
(rounded down), which a resolver uses as the TTL when it passes a cached answer on, or 0 if absent.

```python starter
class DnsCache:
    def __init__(self):
        pass

    def put(self, name, value, ttl, now):
        pass

    def get(self, name, now):
        pass

    def ttl_left(self, name, now):
        pass
```

```python tests
c = DnsCache()
assert c.get("a.com", 0) is None
c.put("a.com", "192.0.2.1", 300, now=1000)
assert c.get("a.com", 1000) == "192.0.2.1"
assert c.get("a.com", 1299.5) == "192.0.2.1"
assert c.ttl_left("a.com", 1100.2) == 199
assert c.get("a.com", 1300) is None, "expired exactly at t + ttl"
assert c.ttl_left("a.com", 1300) == 0
assert (c.hits, c.misses) == (2, 2), (c.hits, c.misses)
c.put("b.com", "192.0.2.2", 0, now=5)
assert c.get("b.com", 5) is None, "a TTL of 0 means: do not cache"
c.put("a.com", "192.0.2.9", 60, now=2000)
assert c.get("a.com", 2001) == "192.0.2.9", "a new put replaces the old entry"
```

:::solution
```python
class DnsCache:
    def __init__(self):
        self.entries = {}            # name -> (value, expiry time)
        self.hits = 0
        self.misses = 0

    def put(self, name, value, ttl, now):
        self.entries[name] = (value, now + ttl)

    def get(self, name, now):
        entry = self.entries.get(name)
        if entry is not None and now < entry[1]:
            self.hits += 1
            return entry[0]
        self.entries.pop(name, None)  # drop expired entries
        self.misses += 1
        return None

    def ttl_left(self, name, now):
        entry = self.entries.get(name)
        if entry is None or now >= entry[1]:
            return 0
        return int(entry[1] - now)
```
Storing the **expiry time** instead of the TTL makes every check a single comparison. Passing a
reduced TTL on to clients is important: if the resolver handed out the original 300 seconds every
time, a record could live far longer than its owner intended, in caches of caches. The clock is a
parameter (instead of calling `time.time()`), so the class can be tested exactly, a habit worth
keeping for any code that depends on time.
:::
:::

:::summary
- Applications run only at the edge; they follow **client-server** or **peer-to-peer** architectures and pick TCP or UDP according to their needs for reliability and timing.
- **HTTP/1.1** messages are CRLF-terminated text: a request line (method, path, version) or status line (code and reason), headers, an empty line, and a body whose length is given by **`Content-Length`** in bytes.
- Status codes come in classes: 2xx success, 3xx redirection, 4xx client error, 5xx server error.
- Page-load time is dominated by **round trips**: persistent connections and HTTP/2 multiplexing remove them. **Cookies** add state; **conditional GETs** and `Cache-Control` save transfers.
- **DNS** is a hierarchical, distributed database of **resource records** (A, AAAA, NS, CNAME, MX) with **TTLs**; delegation runs from the root through TLDs to **authoritative** servers.
- A stub asks a **recursive resolver**, which queries iteratively, follows **referrals** and **CNAMEs**, and **caches** answers until their TTLs expire.
- DNS messages are binary: a 12-byte header, then questions and records; names are length-prefixed labels ending in a zero byte.
:::
