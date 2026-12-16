---
title: "HTTP in depth"
minutes: 100
objectives:
  - "Frame HTTP/1.1 messages correctly with Content-Length and chunked encoding, and explain request smuggling"
  - "Use HTTP's semantics precisely: safe and idempotent methods, status codes, negotiation and ranges"
  - "Explain head-of-line blocking and how HTTP/2's binary framing, streams and HPACK address it"
  - "Encode and decode HTTP/2 frames, HPACK headers and WebSocket frames at the byte level"
  - "Explain what HTTP/3 and QUIC change, and why"
---

Load a news site and watch the network panel of your browser's developer tools: a hundred or more
requests, for HTML, scripts, fonts, images and adverts, most of them to the same few servers. In
net-250 you parsed a single HTTP/1.1 request and estimated page-load times from round trips. Here is
a puzzle that estimate left open. Since 1999, HTTP/1.1 has let a browser keep a connection open and
send many requests over it. So why did the web need HTTP/2 in 2015, and then HTTP/3 in 2022, when the
methods, headers and status codes barely changed? Each new version removed one kind of waiting called
**head-of-line blocking**, at a lower layer each time. To see why, you need to know how HTTP messages
are framed on the wire, byte by byte. That is what this lesson is about.

## HTTP/1.1 framing, properly

The hardest question for an HTTP/1.1 receiver is the simplest to state: **where does this message
end?** The header always ends at the first empty line (`\r\n\r\n`). For the body, RFC 9112 (the
current HTTP/1.1 specification, 2022) gives the receiver these rules, in this order:

1. Responses to `HEAD`, and responses with status 1xx, 204 or 304, have **no body**, whatever the
   headers say.
2. If there is a `Transfer-Encoding: chunked` header, the body is **chunked** (below).
3. Otherwise, if there is a `Content-Length`, the body is exactly that many bytes.
4. Otherwise a request has no body, and a response's body runs until the server **closes the
   connection**, which makes the connection impossible to reuse.

A `Content-Length` requires the sender to know the size before sending the first byte. A server
that generates a page as it goes, or streams the result of a long database query, does not. For
this HTTP/1.1 introduced **chunked transfer encoding**: the body is a series of **chunks**, each
preceded by its size in hexadecimal and a CRLF, and followed by a CRLF. A chunk of size zero marks
the end, optionally followed by **trailer** header fields, and a final CRLF.

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Transfer-Encoding: chunked\r\n
\r\n
7\r\n                 <- 7 bytes follow
Network\r\n
13\r\n                <- 0x13 = 19 bytes follow
 programming is fun\r\n
0\r\n                 <- last chunk
\r\n                  <- end of trailers (none here)
```

```python run
def encode_chunked(pieces, trailers=None):
    out = b""
    for piece in pieces:
        if piece:                                   # an empty chunk would mean "the end"
            out += f"{len(piece):x}\r\n".encode() + piece + b"\r\n"
    out += b"0\r\n"
    for name, value in (trailers or {}).items():
        out += f"{name}: {value}\r\n".encode()
    return out + b"\r\n"

def decode_chunked(data):
    """Decode a complete chunked body; return (body, trailers)."""
    body, pos = b"", 0
    while True:
        end = data.index(b"\r\n", pos)
        size_text = data[pos:end].split(b";")[0]    # ignore chunk extensions after ';'
        size = int(size_text, 16)
        pos = end + 2
        if size == 0:
            break
        body += data[pos:pos + size]
        if data[pos + size:pos + size + 2] != b"\r\n":
            raise ValueError("chunk not followed by CRLF")
        pos += size + 2
    trailers = {}
    while not data.startswith(b"\r\n", pos):
        end = data.index(b"\r\n", pos)
        name, _, value = data[pos:end].decode().partition(":")
        trailers[name.strip().lower()] = value.strip()
        pos = end + 2
    return body, trailers

wire = encode_chunked([b"Network", b" programming is fun"], {"Server-Timing": "db;dur=53"})
print(wire)
print(decode_chunked(wire))
```

Trailers let a server send something it only knows at the end, such as a checksum of the body or
how long the work took. gRPC, which you will meet in lesson 5, puts its status code in a trailer for
exactly this reason.

### When framing goes wrong: request smuggling

A request travelling to a web application often passes through a chain of HTTP processors: a
load balancer, a cache, a reverse proxy, then the application server. Each one parses the request
again. If two of them disagree about where a request ends, an attacker can hide a second request
inside the body of the first. This is **HTTP request smuggling**, rediscovered and widely exploited
from 2019 onwards. The classic trigger is a request with *both* headers:

```text
POST / HTTP/1.1\r\n
Host: shop.example\r\n
Content-Length: 44\r\n
Transfer-Encoding: chunked\r\n
\r\n
0\r\n
\r\n
GET /admin/delete-user HTTP/1.1\r\n
X: x
```

A front end that uses `Content-Length` forwards all 44 body bytes as one request. A back end that
uses `Transfer-Encoding` sees the chunked body end at `0\r\n\r\n`, and treats the rest as the start
of the *next* request on the connection, which is then completed by whatever the next user sends. The
standard says chunked wins and a server must not forward both; a robust parser rejects such messages
outright, along with duplicated or malformed lengths. The lesson for anyone writing a parser: be
strict, because every lenient guess is a disagreement waiting to happen.

:::example Reading keep-alive responses from a stream
**Problem.** A client sends two requests on one persistent connection and receives the two
responses back to back on a TCP stream that delivers bytes in arbitrary pieces. The first has a
`Content-Length`; the second is chunked. Split the stream into the two responses.

**Plan.** Write a **sans-I/O** parser (net-250, lesson 3): an object whose `feed(data)` appends to
a buffer and returns any complete responses. For each response: wait for `\r\n\r\n`, parse the
headers, then, depending on the framing, wait for `Content-Length` bytes or for the chunked body's
terminating `0\r\n\r\n`. For brevity, we assume chunked bodies have no trailers.

**Solution.**

```python run
import random

class ResponseParser:
    def __init__(self):
        self.buf = b""

    def feed(self, data):
        self.buf += data
        done = []
        while (msg := self._try_one()) is not None:
            done.append(msg)
        return done

    def _try_one(self):
        head_end = self.buf.find(b"\r\n\r\n")
        if head_end < 0:
            return None                                   # header not complete yet
        lines = self.buf[:head_end].decode("iso-8859-1").split("\r\n")
        status = int(lines[0].split(" ")[1])
        headers = {}
        for line in lines[1:]:
            name, _, value = line.partition(":")
            headers[name.strip().lower()] = value.strip()
        rest = self.buf[head_end + 4:]
        if headers.get("transfer-encoding", "").lower() == "chunked":
            body, pos = b"", 0
            while True:                                   # walk the chunks present so far
                end = rest.find(b"\r\n", pos)
                if end < 0:
                    return None
                size = int(rest[pos:end], 16)
                if len(rest) < end + 2 + size + 2:
                    return None                           # this chunk is not complete yet
                body += rest[end + 2:end + 2 + size]
                pos = end + 2 + size + 2
                if size == 0:
                    break
            used = pos
        else:
            length = int(headers.get("content-length", "0"))
            if len(rest) < length:
                return None
            body, used = rest[:length], length
        self.buf = rest[used:]                            # keep the next message's bytes
        return status, body

stream = (b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello"
          b"HTTP/1.1 404 Not Found\r\nTransfer-Encoding: chunked\r\n\r\n"
          b"4\r\nnot \r\n5\r\nfound\r\n0\r\n\r\n")

rng = random.Random(3)
parser, pos, pieces = ResponseParser(), 0, 0
while pos < len(stream):
    n = rng.randint(1, 20)
    for msg in parser.feed(stream[pos:pos + n]):
        print(f"after byte {min(pos + n, len(stream)):3d}: complete response {msg}")
    pos, pieces = pos + n, pieces + 1
print(pieces, "pieces fed; leftover bytes:", parser.buf)
```

**Check.** Both responses come out whole, whatever the random piece sizes (try other seeds), and
the parser keeps the bytes after the first response for the second. Note the one thing this parser
must *not* do: guess. A chunk size that is not valid hexadecimal raises an error rather than being
skipped. That strictness is what protects against smuggling.
:::

## Semantics: what the messages mean

Framing tells you where messages are; **semantics** tells you what they mean. RFC 9110 (2022)
defines semantics shared by every HTTP version, so everything in this section is the same over
HTTP/1.1, HTTP/2 and HTTP/3.

A method is **safe** if it is read-only: the client does not request any change on the server.
A method is **idempotent** if sending the same request twice has the same effect on the server as
sending it once. These two properties decide what clients, caches and proxies may do automatically.
A browser may prefetch a safe request; a client library may retry an idempotent request after a
timeout, because it cannot know whether the first attempt reached the server.

| Method | Safe | Idempotent | Typical use |
|---|---|---|---|
| `GET`, `HEAD`, `OPTIONS` | yes | yes | read a resource, its headers, or what is allowed |
| `PUT` | no | yes | replace the resource with this body |
| `DELETE` | no | yes | remove the resource |
| `POST` | no | no | create something, or run an action |
| `PATCH` | no | not in general | partially modify the resource |

`DELETE` is idempotent even though the second attempt may return 404: what matters is the *state*
of the server, which is the same after one deletion or two. `POST` is not, which is why your browser
warns before it resubmits a form, and why payment APIs add **idempotency keys** (lesson 5).

Beyond the classes you know (2xx success, 3xx redirection, 4xx client error, 5xx server error), a
few status codes come up constantly when building services:

| Code | Meaning | Notes |
|---|---|---|
| 201 Created | a new resource was made | with a `Location` header giving its address |
| 204 No Content | success, no body | typical for `DELETE` |
| 206 Partial Content | part of the resource | the reply to a `Range` request |
| 301 / 308 | moved permanently | 308 promises to keep the method and body |
| 302 / 307 | moved temporarily | 307 promises to keep the method and body |
| 304 Not Modified | your cached copy is still good | reply to a conditional request |
| 401 / 403 | not authenticated / not allowed | 401 means "who are you?", 403 "I know, and no" |
| 409 Conflict | conflicts with the resource's current state | |
| 412 Precondition Failed | an `If-Match` (or similar) condition failed | used for safe concurrent updates |
| 429 Too Many Requests | rate limited | often with `Retry-After` |
| 503 Service Unavailable | overloaded or down for maintenance | often with `Retry-After` |

Three more mechanisms complete the picture. In **content negotiation**, the client says what it can
accept (`Accept: application/json`, `Accept-Encoding: gzip, br`, `Accept-Language: ar, en;q=0.8`,
where `q` is a preference weight between 0 and 1) and the server picks a representation, saying
what it chose in `Content-Type`, `Content-Encoding` and `Content-Language`. **Range requests**
(`Range: bytes=1000-1999`) fetch part of a resource, which is how video players seek and how
download managers resume. And **conditional requests** (`If-None-Match`, `If-Modified-Since`,
`If-Match`) make requests depend on the resource's current version; lesson 6 builds caches on them.

## The limits of HTTP/1.1

A persistent HTTP/1.1 connection carries one request-response exchange at a time. A client may
**pipeline** (send several requests without waiting), but the server must send the responses in the
same order. So a slow first response holds up every response behind it, even ones that are ready:
this is **head-of-line blocking** at the HTTP layer. Pipelining also broke on many buggy proxies, so
browsers switched it off. Instead they open up to **six connections per host** and spread requests
over them. Six TCP handshakes, six TLS handshakes, six congestion windows each starting small: a lot
of machinery to work around one rule.

A second cost is **header redundancy**. Every request repeats nearly the same headers (`Host`,
`User-Agent`, `Accept`, cookies), often 500 to 800 bytes, and on a page with 100 objects that can
fill several round trips of a new connection's congestion window before any content arrives.

```python run
import math

rtt, bandwidth = 0.100, 10e6 / 8             # 100 ms round trip, 10 Mbit/s in bytes per second
objects, size = 60, 20_000                   # 60 objects of 20 kB each on one host

# HTTP/1.1: 6 connections share the bandwidth; each fetches its objects one after another,
# paying a round trip per object. Total: the sequential round trips plus the time for all the bytes.
per_conn = math.ceil(objects / 6)
http11 = per_conn * rtt + objects * size / bandwidth

# HTTP/2: every request sent at once on one connection; one RTT, then the bytes flow
http2 = rtt + objects * size / bandwidth

print(f"bytes alone take {objects * size / bandwidth:.2f} s")
print(f"HTTP/1.1 with 6 connections: {http11:.2f} s ({per_conn} round trips per connection)")
print(f"HTTP/2 multiplexed:          {http2:.2f} s (1 round trip)")
```

The model is crude (it ignores handshakes and congestion control, which favour HTTP/2 further), but
it shows where the time goes: at 100 ms per round trip, ten sequential round trips cost a full
second, more than the transfer itself.

## HTTP/2: binary frames and streams

HTTP/2 (RFC 7540, 2015; revised as RFC 9113, 2022) keeps HTTP's semantics but replaces the text
framing with a binary one. A single TCP connection carries many concurrent **streams**; each
request-response exchange is one stream, identified by a 31-bit **stream identifier**. Client-started
streams have odd numbers (1, 3, 5, ...), and stream 0 is the connection itself. Everything is sent in
**frames**, each with a fixed 9-byte header:

```text
+-----------------------------------------------+
|                 Length (24 bits)              |   payload length, max 16,384 by default
+---------------+---------------+---------------+
|   Type (8)    |   Flags (8)   |
+-+-------------+---------------+-------------------------------+
|R|                 Stream Identifier (31 bits)                 |
+=+=============================================================+
|                   Frame Payload (Length bytes)                |
+---------------------------------------------------------------+
```

| Type | Name | Purpose |
|---|---|---|
| 0x0 | DATA | body bytes for a stream |
| 0x1 | HEADERS | a header block (compressed with HPACK) that opens a stream |
| 0x3 | RST_STREAM | cancel one stream without closing the connection |
| 0x4 | SETTINGS | connection parameters, such as maximum frame size |
| 0x6 | PING | measure the round trip, keep the connection alive |
| 0x7 | GOAWAY | "I am shutting down; streams after number N were not processed" |
| 0x8 | WINDOW_UPDATE | flow control credit |
| 0x9 | CONTINUATION | the rest of a header block too large for one frame |

The most important flags are **END_STREAM** (0x1: this is the last frame the sender will send on
this stream) and **END_HEADERS** (0x4: this frame ends the header block). A connection begins with
a fixed 24-byte **preface** from the client, `PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n`, chosen so that an
HTTP/1.1 server will reject it at once, followed by a SETTINGS frame from each side. (Over TLS, the
two sides agree on HTTP/2 during the TLS handshake itself, using an extension called ALPN.)

Request headers become **pseudo-headers** starting with a colon: `:method`, `:scheme`,
`:authority` (which replaces `Host`) and `:path`; a response has `:status`. All header names are
lower case. Because frames from different streams can be **interleaved**, a large image no longer
holds up a small script: the sender can send a few frames of each in turn.

```python run
import struct

TYPES = {0: "DATA", 1: "HEADERS", 3: "RST_STREAM", 4: "SETTINGS", 6: "PING", 7: "GOAWAY", 8: "WINDOW_UPDATE"}
END_STREAM, END_HEADERS = 0x1, 0x4

def frame(ftype, flags, stream_id, payload):
    header = struct.pack("!I", len(payload))[1:]            # 24-bit length: drop the top byte
    header += struct.pack("!BBI", ftype, flags, stream_id & 0x7FFFFFFF)
    return header + payload

def parse_frames(data):
    pos = 0
    while pos + 9 <= len(data):
        length = int.from_bytes(data[pos:pos + 3], "big")
        ftype, flags, sid = struct.unpack("!BBI", data[pos + 3:pos + 9])
        payload = data[pos + 9:pos + 9 + length]
        yield TYPES.get(ftype, hex(ftype)), flags, sid & 0x7FFFFFFF, payload
        pos += 9 + length

# a server answering two requests (streams 1 and 3) with interleaved DATA frames
wire = (frame(1, END_HEADERS, 1, b"<:status 200>") + frame(1, END_HEADERS, 3, b"<:status 200>")
        + frame(0, 0, 1, b"big image part 1 ") + frame(0, END_STREAM, 3, b"tiny script")
        + frame(0, END_STREAM, 1, b"big image part 2"))
print("first frame header bytes:", wire[:9].hex(" "))
bodies = {}
for name, flags, sid, payload in parse_frames(wire):
    print(f"stream {sid}: {name:8s} flags={flags:#04x} {payload!r}")
    if name == "DATA":
        bodies[sid] = bodies.get(sid, b"") + payload
        if flags & END_STREAM:
            print(f"   -> stream {sid} complete: {bodies[sid]!r}")
```

(Real HEADERS payloads are HPACK-compressed bytes, not text; the next section shows them.) The
small script on stream 3 completes before the image on stream 1, even though the image was requested
first.

Multiplexing needs one more mechanism. If one stream's receiver is slow (say, a video the user has
paused), its data must not fill the shared connection. HTTP/2 therefore has its own **flow control**:
each stream and the connection as a whole have a **window**, initially 65,535 bytes, which DATA
frames use up and WINDOW_UPDATE frames from the receiver replenish. A sender may not send DATA beyond
the window.

## HPACK: compressing headers

HTTP/2 compresses header blocks with **HPACK** (RFC 7541), designed specifically for headers.
(General-purpose compression of headers had been tried, and was shown to leak secrets such as
cookies through the compressed size: the 2012 CRIME attack.) HPACK has three ideas:

1. A **static table** of 61 common header fields, such as entry 2, `:method: GET`, and entry 8,
   `:status: 200`. A field in the table is sent as its index, often in a single byte.
2. A **dynamic table**, built up during the connection, holding fields that were recently sent.
   Both ends maintain identical copies. New entries go at the front, numbered from 62 upwards, and
   old ones are evicted when the table exceeds its size limit (4,096 bytes by default, where each
   entry counts as its name length plus value length plus 32).
3. Literal strings can be **Huffman-coded** with a fixed code tuned for header text (we skip this
   below: a literal may always be sent plain).

Integers use a clever **prefix encoding**: an integer starts in the low $N$ bits of a byte whose top
bits carry flags. If it fits (is less than $2^N - 1$), that is all. Otherwise the $N$ bits are all
set to one, and the remainder follows in groups of 7 bits, lowest group first, with the top bit of
each byte meaning "more follows".

Each header field is encoded in one of a few ways; the two we use are:

* **Indexed field**: a 1 bit, then the index as a 7-bit-prefix integer. `0x82` means "entry 2".
* **Literal with incremental indexing**: the bits `01`, then the name's index as a 6-bit-prefix
  integer (or 0 followed by the name as a string), then the value as a string; and add the field
  to the dynamic table. A string is a Huffman flag bit (0 for plain) and a 7-bit-prefix length,
  then the bytes.

:::example Compressing three requests
**Problem.** Encode three successive requests with HPACK, without Huffman coding, and check the
result against the worked examples in Appendix C.3 of RFC 7541.

**Plan.** Build the static table; keep a dynamic table as a list, newest first. For each field:
if the exact (name, value) pair is in either table, send it indexed; otherwise send a literal with
incremental indexing, using the name's index if the name alone is in a table, and insert the field
into the dynamic table.

**Solution.**

```python run
STATIC = [None,
    (":authority", ""), (":method", "GET"), (":method", "POST"), (":path", "/"),
    (":path", "/index.html"), (":scheme", "http"), (":scheme", "https"), (":status", "200"),
    (":status", "204"), (":status", "206"), (":status", "304"), (":status", "400"),
    (":status", "404"), (":status", "500"), ("accept-charset", ""),
    ("accept-encoding", "gzip, deflate"), ("accept-language", ""), ("accept-ranges", ""),
    ("accept", ""), ("access-control-allow-origin", ""), ("age", ""), ("allow", ""),
    ("authorization", ""), ("cache-control", ""), ("content-disposition", ""),
    ("content-encoding", ""), ("content-language", ""), ("content-length", ""),
    ("content-location", ""), ("content-range", ""), ("content-type", ""), ("cookie", ""),
    ("date", ""), ("etag", ""), ("expect", ""), ("expires", ""), ("from", ""), ("host", ""),
    ("if-match", ""), ("if-modified-since", ""), ("if-none-match", ""), ("if-range", ""),
    ("if-unmodified-since", ""), ("last-modified", ""), ("link", ""), ("location", ""),
    ("max-forwards", ""), ("proxy-authenticate", ""), ("proxy-authorization", ""),
    ("range", ""), ("referer", ""), ("refresh", ""), ("retry-after", ""), ("server", ""),
    ("set-cookie", ""), ("strict-transport-security", ""), ("transfer-encoding", ""),
    ("user-agent", ""), ("vary", ""), ("via", ""), ("www-authenticate", "")]
assert len(STATIC) == 62           # 61 entries, numbered from 1

def encode_int(value, prefix_bits, flags):
    limit = (1 << prefix_bits) - 1
    if value < limit:
        return bytes([flags | value])
    out, value = [flags | limit], value - limit
    while value >= 128:
        out.append(0x80 | (value & 0x7F))      # 7 bits, "more follows"
        value >>= 7
    out.append(value)
    return bytes(out)

def encode_str(s):
    raw = s.encode()
    return encode_int(len(raw), 7, 0x00) + raw  # Huffman bit 0: plain text

class Encoder:
    def __init__(self):
        self.dynamic = []                       # newest first; index 62 is dynamic[0]

    def table(self):
        return STATIC[1:] + self.dynamic        # position i holds index i + 1

    def encode(self, headers):
        out = b""
        for name, value in headers:
            entries = self.table()
            if (name, value) in entries:
                out += encode_int(entries.index((name, value)) + 1, 7, 0x80)   # indexed
                continue
            names = [n for n, _ in entries]
            if name in names:
                out += encode_int(names.index(name) + 1, 6, 0x40)          # indexed name
            else:
                out += b"\x40" + encode_str(name)                          # new name
            out += encode_str(value)
            self.dynamic.insert(0, (name, value))
        return out

enc = Encoder()
req1 = [(":method", "GET"), (":scheme", "http"), (":path", "/"), (":authority", "www.example.com")]
req2 = req1 + [("cache-control", "no-cache")]
req3 = [(":method", "GET"), (":scheme", "https"), (":path", "/index.html"),
        (":authority", "www.example.com"), ("custom-key", "custom-value")]
expected = ["828684410f7777772e6578616d706c652e636f6d",
            "828684be58086e6f2d6361636865",
            "828785bf400a637573746f6d2d6b65790c637573746f6d2d76616c7565"]
for req, exp in zip((req1, req2, req3), expected):
    block = enc.encode(req)
    plain = sum(len(f"{n}: {v}\r\n") for n, v in req)
    print(f"{len(block):2d} bytes (vs {plain} as plain text)  {block.hex()}  matches RFC: {block.hex() == exp}")
print("dynamic table now:", enc.dynamic)
```

**Check.** All three match the RFC byte for byte. The first request costs 20 bytes, mostly for the
host name. The second repeats the same four fields in **4 bytes**, because `:authority:
www.example.com` is now dynamic entry 62 (`0xbe` = `0x80 | 62`), and adds `cache-control: no-cache`
using the static name index 24 (`0x58` = `0x40 | 24`). In the third, the host is entry 63, because
`cache-control` pushed it down one place. On a real page with long cookies and user-agent strings,
the hundredth request's headers cost a handful of bytes.
:::

## Upgrading to WebSockets

HTTP is request-response: the server cannot speak until asked. A chat application needs the server
to push messages whenever they happen. The **WebSocket** protocol (RFC 6455, 2011) starts as an
HTTP/1.1 request asking to switch protocols on the same TCP connection:

```text
GET /chat HTTP/1.1
Host: server.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
```

```text
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

The server proves it understood the WebSocket request (and is not a confused HTTP cache replaying an
old answer) by appending a fixed identifier to the client's random key, hashing with SHA-1 and
encoding in Base64. After the 101 response, both sides send **frames** in both directions at any
time. A frame has a 2-byte header: the FIN bit (last fragment of a message), an **opcode** (1 text,
2 binary, 8 close, 9 ping, 10 pong), a MASK bit and a 7-bit length; lengths 126 and 127 mean that
a 16-bit or 64-bit length follows. Frames from client to server must be **masked**: XORed with a
random 4-byte key sent in the header. Masking stops a malicious web page from making the browser
send bytes that a broken proxy in between might misread as an HTTP request (a cache-poisoning
attack found in 2010).

```python run
import base64, hashlib, struct

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"   # fixed by RFC 6455

def accept_key(client_key):
    return base64.b64encode(hashlib.sha1((client_key + GUID).encode()).digest()).decode()

def ws_frame(payload, opcode=1, mask_key=None):
    first = 0x80 | opcode                        # FIN = 1
    mask_bit = 0x80 if mask_key else 0
    n = len(payload)
    if n < 126:
        header = bytes([first, mask_bit | n])
    elif n < 65536:
        header = bytes([first, mask_bit | 126]) + struct.pack("!H", n)
    else:
        header = bytes([first, mask_bit | 127]) + struct.pack("!Q", n)
    if mask_key:
        payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
        header += mask_key
    return header + payload

print("accept:", accept_key("dGhlIHNhbXBsZSBub25jZQ=="))
print("server -> client 'Hello':", ws_frame(b"Hello").hex(" "))
print("client -> server 'Hello':", ws_frame(b"Hello", mask_key=bytes.fromhex("37fa213d")).hex(" "))
print("a 300-byte binary frame header:", ws_frame(b"x" * 300, opcode=2)[:4].hex(" "))
```

The accept key and both "Hello" frames are the examples printed in RFC 6455 itself. WebSockets carry
most real-time traffic on the web today, from chat to multiplayer games and live dashboards; the
module project builds a chat server that could speak them.

## HTTP/3 and QUIC

HTTP/2 solved head-of-line blocking at the HTTP layer, but it runs over a single TCP connection, and
TCP delivers bytes strictly in order. If one TCP segment is lost, every byte after it waits in the
receiver's buffer until the retransmission arrives, even bytes belonging to *other* streams whose
data arrived intact. On a lossy mobile network, HTTP/2's one connection can do worse than HTTP/1.1's
six. The blocking had moved down a layer, into TCP.

**QUIC** (RFC 9000, 2021), designed at Google from 2012 and standardised by the IETF, is a new
transport protocol that runs over UDP and builds in what HTTP needs:

* **Independent streams in the transport.** A lost packet delays only the streams whose data it
  carried.
* **Built-in TLS 1.3.** The transport and encryption handshakes are combined, so a new connection
  needs 1 round trip instead of TCP's 1 plus TLS's 1; a resumed one can send data immediately
  (0-RTT). Nearly all of the header is encrypted too, so middleboxes cannot ossify the protocol by
  depending on its details.
* **Connection IDs.** A connection is identified by an ID rather than the five-tuple, so it survives
  a phone moving from Wi-Fi to mobile data and changing its IP address (**connection migration**).
* **User-space implementation.** Running over UDP means QUIC lives in applications and libraries,
  not the operating system kernel, so it can be improved without waiting for every OS to update.

**HTTP/3** (RFC 9114, 2022) is HTTP over QUIC. Its frames are simpler than HTTP/2's because QUIC
handles streams and flow control, and it replaces HPACK with **QPACK** (RFC 9204), a variant that
copes with header blocks arriving out of order. A browser learns that a server offers HTTP/3 from an
`Alt-Svc` header or a DNS record, and tries it alongside TCP.

The difference is easy to simulate. Three streams send four packets each, interleaved over one
connection; packet 2 (the first packet of stream 2) is lost and arrives one round trip late:

```python run
rtt, gap = 0.100, 0.005                     # 5 ms between packets
packets = [(i, i % 3) for i in range(12)]   # (sequence number, stream): streams 0,1,2,0,1,2,...
lost = {2}

arrive = {}
for seq, stream in packets:
    t = seq * gap + rtt / 2
    arrive[seq] = t + rtt if seq in lost else t   # retransmitted one RTT later

def delivered(in_order_group):
    """Time each packet reaches the application, if delivery is in order within a group."""
    out, latest = {}, {}
    for seq, stream in packets:
        g = in_order_group(stream)
        latest[g] = max(latest.get(g, 0), arrive[seq])
        out[seq] = latest[g]
    return out

tcp = delivered(lambda stream: "whole connection")   # TCP: one byte stream for everything
quic = delivered(lambda stream: stream)               # QUIC: in order per stream only

for s in range(3):
    done_tcp = max(tcp[q] for q, st in packets if st == s)
    done_quic = max(quic[q] for q, st in packets if st == s)
    print(f"stream {s} complete: HTTP/2 over TCP {done_tcp*1000:5.0f} ms   HTTP/3 over QUIC {done_quic*1000:5.0f} ms")
```

Over TCP, the single loss delays *every* stream to about 160 ms; over QUIC, streams 0 and 1 finish
on time and only stream 2 waits. That is the whole argument for HTTP/3, in twelve packets.

:::warning Common mistakes
1. **Trusting `Content-Length` when `Transfer-Encoding: chunked` is present**, or accepting a
   message with both. Chunked wins, and a careful server rejects the ambiguity.
2. **Forgetting the no-body rules**: a response to `HEAD`, or with status 204 or 304, has no body
   even if it carries a `Content-Length`. A client that tries to read one hangs.
3. **Treating chunk sizes as decimal.** They are hexadecimal: `13` means 19 bytes.
4. **Retrying a `POST` automatically.** It is not idempotent; a retry after a timeout may charge a
   customer twice.
5. **Thinking HTTP/2 removed all head-of-line blocking.** It removed it at the HTTP layer; TCP still
   imposes it on packet loss. HTTP/3 over QUIC removes that too.
6. **Getting the HTTP/2 length field wrong.** It is 24 bits, and the 9-byte header's length does not
   include itself.
7. **Forgetting to mask client WebSocket frames**, or masking server frames: servers must close
   the connection on an unmasked client frame, and clients on a masked server frame.
:::

:::quiz Quick check
- q: "A chunked body contains `a\\r\\n0123456789\\r\\n0\\r\\n\\r\\n`. How many bytes of body does it carry?"
  options: ["0", "1", "10", "16"]
  answer: C
  solution: |
    1. Chunk sizes are hexadecimal: `a` is 10.
    2. So the first chunk carries the 10 bytes `0123456789`.
    3. The chunk of size `0` ends the body. Total: **10** bytes. D would read `10` as hexadecimal; there is no chunk of that size here.
- q: "Which methods are idempotent? Select all that apply."
  type: multi
  options: ["`GET`", "`PUT`", "`DELETE`", "`POST`"]
  answer: [A, B, C]
  solution: |
    1. `GET` is safe, and every safe method is idempotent (A).
    2. `PUT` replaces the resource with the body; doing it twice leaves the same state as once (B).
    3. `DELETE` leaves the resource deleted however many times it is sent, even if later responses are 404 (C).
    4. `POST` may create a new resource each time, so it is not idempotent (D).
- q: "An HTTP/2 frame header is `00 00 0b 00 01 00 00 00 03`. What is it?"
  options: ["A HEADERS frame on stream 1 with 11 bytes of payload", "A DATA frame on stream 3 with 11 bytes of payload and END_STREAM set", "A DATA frame on stream 11", "A SETTINGS frame with 3 bytes of payload"]
  answer: B
  solution: |
    1. The first 3 bytes are the length: `00 00 0b` = 11.
    2. The type byte is `00`: DATA.
    3. The flags byte is `01`: for DATA that is END_STREAM.
    4. The last 4 bytes are the stream identifier: 3. So it is **B**.
- q: "Why can a single lost packet delay every stream in HTTP/2 but only one stream in HTTP/3?"
  options: ["HTTP/3 retransmits faster", "HTTP/2 sends all streams over one TCP byte stream, which is delivered strictly in order; QUIC orders data only within each stream", "HTTP/3 does not use encryption", "HTTP/2 limits a connection to one stream"]
  answer: B
  solution: |
    1. TCP has no idea there are streams: it delivers one ordered byte stream, so bytes after a gap wait for the retransmission, whatever stream they belong to.
    2. QUIC knows about streams and delivers each in order independently, so a gap in one stream does not hold up the others.
    3. A is not the reason; C is false (QUIC always encrypts); D is false (multiplexing many streams is HTTP/2's main feature).
:::

## Exercises

:::exercise [easy] Safe and idempotent
Write `is_safe(method)` and `is_idempotent(method)` following the table in this lesson, for the
methods GET, HEAD, OPTIONS, PUT, DELETE, POST and PATCH. Method names are case-sensitive in HTTP,
so `"get"` is an unknown method; return `False` for anything unknown.

```python starter
def is_safe(method):
    pass

def is_idempotent(method):
    pass
```

```python tests
assert is_safe("GET") and is_safe("HEAD") and is_safe("OPTIONS")
assert not is_safe("PUT") and not is_safe("POST") and not is_safe("DELETE")
assert is_idempotent("PUT") and is_idempotent("DELETE") and is_idempotent("GET")
assert not is_idempotent("POST") and not is_idempotent("PATCH")
assert not is_safe("get") and not is_idempotent("BREW")
for m in ("GET", "HEAD", "OPTIONS", "PUT", "DELETE", "POST", "PATCH"):
    assert not is_safe(m) or is_idempotent(m), "every safe method is idempotent"
```

:::solution
```python
SAFE = {"GET", "HEAD", "OPTIONS"}
IDEMPOTENT = SAFE | {"PUT", "DELETE"}

def is_safe(method):
    return method in SAFE

def is_idempotent(method):
    return method in IDEMPOTENT
```
Building `IDEMPOTENT` from `SAFE` encodes the rule that safe implies idempotent (doing nothing
twice is the same as doing nothing once), which the last test checks. A retry policy in an HTTP
client library is essentially `if is_idempotent(request.method): retry()`.
:::
:::

:::exercise [easy] Chunked encoding
Write `encode_chunked(pieces)` that returns the chunked encoding of a list of byte strings, with no
trailers. Skip empty pieces (an empty chunk would end the body early).

```python starter
def encode_chunked(pieces):
    pass
```

```python tests
assert encode_chunked([b"hello"]) == b"5\r\nhello\r\n0\r\n\r\n"
assert encode_chunked([]) == b"0\r\n\r\n"
assert encode_chunked([b"a", b"", b"bc"]) == b"1\r\na\r\n2\r\nbc\r\n0\r\n\r\n"
assert encode_chunked([b"x" * 26]).startswith(b"1a\r\n"), "sizes are hexadecimal"
assert encode_chunked([b"x" * 255]).startswith(b"ff\r\n")
```

:::solution
```python
def encode_chunked(pieces):
    out = b""
    for piece in pieces:
        if piece:
            out += f"{len(piece):x}\r\n".encode() + piece + b"\r\n"
    return out + b"0\r\n\r\n"
```
The format specifier `x` writes the length in lower-case hexadecimal, so 26 bytes become `1a`.
The final `0\r\n` is the last chunk, and the extra `\r\n` ends the (empty) trailer section;
forgetting it leaves a careful client waiting for trailers that never come.
:::
:::

:::exercise [medium] HTTP/2 frame headers
Write `pack_header(length, ftype, flags, stream_id)` that returns the 9-byte HTTP/2 frame header,
and `unpack_header(data)` that returns the tuple `(length, ftype, flags, stream_id)` from the first 9
bytes. The reserved bit must be sent as 0 and ignored on receipt. Raise `ValueError` if the length
does not fit in 24 bits.

```python starter
def pack_header(length, ftype, flags, stream_id):
    pass

def unpack_header(data):
    pass
```

```python tests
assert pack_header(11, 0, 1, 3).hex() == "00000b000100000003"
assert unpack_header(bytes.fromhex("00000b000100000003")) == (11, 0, 1, 3)
assert pack_header(0, 4, 0, 0) == b"\x00\x00\x00\x04\x00\x00\x00\x00\x00", "an empty SETTINGS frame"
assert unpack_header(bytes.fromhex("ffffff0105ffffffff")) == (16777215, 1, 5, 2**31 - 1), \
    "the reserved bit is ignored"
assert unpack_header(pack_header(16384, 0, 0, 2**31 - 1) + b"extra") == (16384, 0, 0, 2**31 - 1)
try:
    pack_header(2**24, 0, 0, 1)
except ValueError:
    pass
else:
    raise AssertionError("length must fit in 24 bits")
```

:::hint
`length.to_bytes(3, "big")` gives the 24-bit length; `struct.pack("!BBI", ...)` packs the rest.
When unpacking, mask the stream identifier with `0x7FFFFFFF` to drop the reserved bit.
:::

:::solution
```python
import struct

def pack_header(length, ftype, flags, stream_id):
    if not 0 <= length < 2**24:
        raise ValueError("length does not fit in 24 bits")
    return length.to_bytes(3, "big") + struct.pack("!BBI", ftype, flags, stream_id & 0x7FFFFFFF)

def unpack_header(data):
    length = int.from_bytes(data[:3], "big")
    ftype, flags, sid = struct.unpack("!BBI", data[3:9])
    return length, ftype, flags, sid & 0x7FFFFFFF
```
There is no 3-byte code in `struct`, so the length is converted separately. Masking with
`0x7FFFFFFF` both clears the reserved bit when sending and ignores it when receiving, as the
specification requires. Note that the largest length expressible, $2^{24}-1$, is far above the
default maximum frame size of 16,384; a receiver must also check the length against its
`SETTINGS_MAX_FRAME_SIZE` before reading the payload.
:::
:::

:::exercise [medium] HPACK integers
Write `encode_int(value, n)` and `decode_int(data, n)` for HPACK's $n$-bit prefix integers, with the
flag bits above the prefix set to 0. `decode_int` returns `(value, bytes_used)` and must ignore any
flag bits above the prefix in the first byte. Use the examples from RFC 7541: 10 with a 5-bit prefix
is one byte, `0a`; 1337 with a 5-bit prefix is `1f 9a 0a`; 42 with an 8-bit prefix is `2a`.

```python starter
def encode_int(value, n):
    pass

def decode_int(data, n):
    pass
```

```python tests
assert encode_int(10, 5) == bytes([10])
assert encode_int(1337, 5) == bytes([31, 154, 10])
assert encode_int(42, 8) == bytes([42])
assert encode_int(31, 5) == bytes([31, 0]), "exactly 2^n - 1 needs a continuation byte"
assert decode_int(bytes([31, 154, 10]), 5) == (1337, 3)
assert decode_int(bytes([0b11101010]), 5) == (10, 1), "flag bits above the prefix are ignored"
assert decode_int(bytes([0x82, 0xff]), 7) == (2, 1)
for v in (0, 1, 30, 31, 126, 127, 128, 300, 16383, 2**20 + 7):
    for n in range(1, 9):
        assert decode_int(encode_int(v, n), n) == (v, len(encode_int(v, n))), (v, n)
```

:::hint
Encoding: if `value < 2**n - 1`, one byte. Otherwise emit `2**n - 1`, subtract it, then emit 7-bit
groups from the lowest up, setting `0x80` on every group except the last. Decoding reverses this:
mask the first byte with `2**n - 1`; if the result is the maximum, keep reading bytes, adding
`(byte & 0x7F) << shift` and increasing `shift` by 7, until a byte without the `0x80` bit.
:::

:::solution
```python
def encode_int(value, n):
    limit = (1 << n) - 1
    if value < limit:
        return bytes([value])
    out, value = [limit], value - limit
    while value >= 128:
        out.append(0x80 | (value & 0x7F))
        value >>= 7
    out.append(value)
    return bytes(out)

def decode_int(data, n):
    limit = (1 << n) - 1
    value = data[0] & limit
    if value < limit:
        return value, 1
    shift, i = 0, 1
    while True:
        byte = data[i]
        value += (byte & 0x7F) << shift
        shift += 7
        i += 1
        if not byte & 0x80:
            return value, i
```
Trace 1337 with $n = 5$: the limit is 31, so emit 31 and continue with $1337 - 31 = 1306$. In
binary 1306 is `10100 0011010`; the low 7 bits are 26, sent as $128 + 26 = 154$ with the
continuation bit, then $1306 \gg 7 = 10$ is sent last. The encoding is compact for small numbers,
which are the common case (table indices, short lengths), yet has no upper limit. (A real decoder
also caps the number of continuation bytes, so that a malicious peer cannot send an endless
integer.)
:::
:::

:::exercise [hard] An incremental body reader
Write a sans-I/O class `BodyReader` for the body of one HTTP/1.1 message. It is created with the
lower-case header dict. `feed(data)` takes more bytes and returns the body bytes that are now
decoded (possibly `b""`). The attribute `done` becomes `True` when the body is complete, and
`leftover` then holds any bytes after the body (the start of the next message). Support
`Content-Length` and chunked bodies (no chunk extensions or trailers needed); raise `ValueError` if
both headers are present, or if a chunk size is not valid hexadecimal.

```python starter
class BodyReader:
    def __init__(self, headers):
        self.done = False
        self.leftover = b""

    def feed(self, data):
        pass
```

```python tests
r = BodyReader({"content-length": "5"})
assert r.feed(b"hel") == b"hel" and not r.done
assert r.feed(b"loNEXT") == b"lo" and r.done and r.leftover == b"NEXT"

r = BodyReader({"content-length": "0"})
assert r.done, "a zero-length body is complete at once"

wire = b"4\r\nWiki\r\n5\r\npedia\r\nE\r\n in\r\n\r\nchunks.\r\n0\r\n\r\nGET /"
expected = b"Wikipedia in\r\n\r\nchunks."
for size in (1, 2, 3, 7, len(wire)):
    r, got = BodyReader({"transfer-encoding": "chunked"}), b""
    for i in range(0, len(wire), size):
        got += r.feed(wire[i:i + size])
    assert got == expected, (size, got)
    assert r.done and r.leftover == b"GET /", (size, r.leftover)

for bad in ({"content-length": "3", "transfer-encoding": "chunked"},):
    try:
        BodyReader(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("both framing headers: reject")
r = BodyReader({"transfer-encoding": "chunked"})
try:
    r.feed(b"zz\r\n")
except ValueError:
    pass
else:
    raise AssertionError("bad chunk size must raise")
```

:::hint
Keep a buffer and a state. For chunked, the states are "reading a size line", "reading chunk data
(with `remaining` bytes left)", "reading the CRLF after the data" and "reading the final CRLF after
the 0 chunk". In `feed`, append to the buffer and loop, making as much progress as the buffer
allows; return when a state needs more bytes than are present. Pass partial chunk data to the
caller straight away rather than waiting for the whole chunk.
:::

:::solution
```python
class BodyReader:
    def __init__(self, headers):
        self.done = False
        self.leftover = b""
        self.buf = b""
        chunked = headers.get("transfer-encoding", "").lower() == "chunked"
        if chunked and "content-length" in headers:
            raise ValueError("both Content-Length and Transfer-Encoding")
        if chunked:
            self.mode, self.state = "chunked", "size"
        else:
            self.mode = "length"
            self.remaining = int(headers.get("content-length", "0"))
            self.done = self.remaining == 0

    def feed(self, data):
        if self.done:
            self.leftover += data
            return b""
        self.buf += data
        out = b""
        if self.mode == "length":
            take = self.buf[:self.remaining]
            out, self.buf = take, self.buf[len(take):]
            self.remaining -= len(take)
            if self.remaining == 0:
                self.done, self.leftover, self.buf = True, self.buf, b""
            return out
        while True:
            if self.state == "size":
                end = self.buf.find(b"\r\n")
                if end < 0:
                    if len(self.buf) > 16:
                        raise ValueError("chunk size line too long")
                    return out
                try:
                    size = int(self.buf[:end], 16)
                except ValueError:
                    raise ValueError(f"bad chunk size {self.buf[:end]!r}")
                self.buf = self.buf[end + 2:]
                if size == 0:
                    self.state = "final"
                else:
                    self.state, self.remaining = "data", size
            elif self.state == "data":
                if not self.buf:
                    return out
                take = self.buf[:self.remaining]
                out += take
                self.buf = self.buf[len(take):]
                self.remaining -= len(take)
                if self.remaining == 0:
                    self.state = "crlf"
            elif self.state == "crlf":
                if len(self.buf) < 2:
                    return out
                if self.buf[:2] != b"\r\n":
                    raise ValueError("chunk data not followed by CRLF")
                self.buf, self.state = self.buf[2:], "size"
            else:  # "final": expect the empty line that ends the (empty) trailers
                if len(self.buf) < 2:
                    return out
                if self.buf[:2] != b"\r\n":
                    raise ValueError("trailers are not supported here")
                self.done, self.leftover, self.buf = True, self.buf[2:], b""
                return out
```
The reader is an explicit **state machine**: each state knows exactly what it is waiting for, so
any split of the input works, which the tests check with pieces of 1, 2, 3 and 7 bytes. Passing
chunk data on as soon as it arrives lets a proxy stream a large body without holding it all in
memory. Note how strict it is: both framing headers, a non-hexadecimal size or a missing CRLF are
errors, never guesses; that is the defence against request smuggling. The `int(..., 16)` call
alone would accept a few odd forms such as `0x1a` or `+5`; a production parser checks that the
size contains only hexadecimal digits.
:::
:::

:::exercise [hard] Decoding WebSocket frames
Write `decode_frames(buf)` that decodes as many **complete** WebSocket frames as `buf` holds and
returns `(frames, rest)`, where `frames` is a list of `(fin, opcode, payload)` with the payload
unmasked, and `rest` is the unused bytes (an incomplete frame). Support 7-bit, 16-bit and 64-bit
lengths and masked and unmasked frames.

```python starter
import struct

def decode_frames(buf):
    pass
```

```python tests
frames, rest = decode_frames(bytes.fromhex("810548656c6c6f"))
assert frames == [(True, 1, b"Hello")] and rest == b""
masked = bytes.fromhex("818537fa213d7f9f4d5158")
assert decode_frames(masked) == ([(True, 1, b"Hello")], b"")
assert decode_frames(masked[:6]) == ([], masked[:6]), "incomplete: keep everything"
two = bytes.fromhex("010348656c") + bytes.fromhex("80026c6f") + b"\x89"
frames, rest = decode_frames(two)
assert frames == [(False, 1, b"Hel"), (True, 0, b"lo")] and rest == b"\x89", (frames, rest)
big = bytes([0x82, 126]) + struct.pack("!H", 300) + bytes(range(256)) + bytes(44)
assert decode_frames(big) == ([(True, 2, bytes(range(256)) + bytes(44))], b"")
huge = bytes([0x82, 127]) + struct.pack("!Q", 70000) + b"z" * 70000
assert decode_frames(huge)[0][0][2] == b"z" * 70000
assert decode_frames(b"") == ([], b"")
```

:::hint
Loop with a position `pos`. Read the two header bytes (need at least 2); FIN is `b0 & 0x80`, the
opcode `b0 & 0x0F`, the mask bit `b1 & 0x80`, the length `b1 & 0x7F`. If the length is 126 or 127,
read 2 or 8 more bytes. Then 4 mask bytes if masked. At every step, if the buffer is too short,
stop and return `buf[pos:]` as the rest, where `pos` is the start of the incomplete frame.
:::

:::solution
```python
import struct

def decode_frames(buf):
    frames, pos = [], 0
    while True:
        start = pos
        if len(buf) - pos < 2:
            return frames, buf[start:]
        b0, b1 = buf[pos], buf[pos + 1]
        fin, opcode = bool(b0 & 0x80), b0 & 0x0F
        masked, length = b1 & 0x80, b1 & 0x7F
        pos += 2
        if length == 126:
            if len(buf) - pos < 2:
                return frames, buf[start:]
            (length,) = struct.unpack("!H", buf[pos:pos + 2])
            pos += 2
        elif length == 127:
            if len(buf) - pos < 8:
                return frames, buf[start:]
            (length,) = struct.unpack("!Q", buf[pos:pos + 8])
            pos += 8
        key = b""
        if masked:
            if len(buf) - pos < 4:
                return frames, buf[start:]
            key = buf[pos:pos + 4]
            pos += 4
        if len(buf) - pos < length:
            return frames, buf[start:]
        payload = buf[pos:pos + length]
        if masked:
            payload = bytes(b ^ key[i % 4] for i, b in enumerate(payload))
        frames.append((fin, opcode, payload))
        pos += length
```
The pattern is the same as every framing problem since net-250: parse a header that may itself be
incomplete, then wait for the whole payload, and never consume bytes from a frame you cannot finish.
The second test shows **fragmentation**: a text message split into a first frame (FIN 0, opcode 1)
and a continuation frame (FIN 1, opcode 0); a full implementation joins them into one message. A
production decoder would also cap the 64-bit length (a peer may claim $2^{63}$ bytes), check that
the masking matches the direction, and require control frames (opcode 8 and above) to be short and
unfragmented.
:::
:::

:::summary
- HTTP/1.1 bodies are framed by **Content-Length**, **chunked encoding** (hexadecimal sizes, a 0 chunk, optional trailers), or connection close; some responses have no body at all. Ambiguous framing enables **request smuggling**, so parsers must be strict.
- HTTP semantics (RFC 9110) are shared by every version: **safe** and **idempotent** methods decide what may be retried or prefetched; status codes, content negotiation, ranges and conditional requests complete the picture.
- HTTP/1.1 suffers **head-of-line blocking** at the HTTP layer and repeats its headers; browsers worked around it with six connections per host.
- **HTTP/2** multiplexes **streams** over one connection in binary **frames** with a 9-byte header (24-bit length, type, flags, 31-bit stream id), adds per-stream flow control, and compresses headers with **HPACK** (static table, dynamic table, prefix integers, optional Huffman).
- **WebSockets** upgrade an HTTP/1.1 connection to two-way framed messaging; the accept key proves the handshake, and client frames are masked.
- **HTTP/3** runs over **QUIC**, a UDP-based transport with independent streams, built-in TLS 1.3, faster handshakes and connection migration, removing TCP's head-of-line blocking.
:::
