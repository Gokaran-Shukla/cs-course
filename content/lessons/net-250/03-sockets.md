---
title: "Sockets: programming the network"
minutes: 75
objectives:
  - "Explain what a socket is, and how addresses, ports and the five-tuple identify a conversation"
  - "Write UDP and TCP clients and servers with Python's socket module"
  - "Explain why TCP is a byte stream and frame messages with delimiters or length prefixes"
  - "Convert numbers to and from network byte order with struct"
  - "Separate protocol logic from input and output so it can be tested without a network"
---

So far you have parsed HTTP requests and DNS messages that were handed to you as Python bytes.
But how does a program actually put bytes on the network and get the reply? The answer has hardly
changed since 1983, when the Berkeley version of Unix introduced the **socket** interface: about
eight function calls that every networked program in the world still uses, from web browsers to
game servers to the software in your car. In this lesson you will write real clients and servers
with them, and then meet the bug that catches almost every beginner: assuming that one `send`
arrives as one `recv`.

:::note Running network code
Your browser's Python cannot open network connections, so real socket programs on this page are
shown in plain boxes with the output they print when run on an ordinary computer. Copy them into
two terminal windows to try them yourself: start the server first, then the client. Everything
that can be modelled without a network, such as framing, buffering and protocol logic, is
runnable here, using a small simulated connection.
:::

## Sockets, addresses and ports

A **socket** is the program's end of a network conversation: an object the operating system gives
you, through which you send and receive bytes. To the program it looks a lot like an open file;
behind it, the operating system's TCP/IP code does the transport, network and link layers. The
socket is the door between the application layer, which you write, and everything below it, which
the operating system provides.

When you create a socket you choose:

* an **address family**: `AF_INET` for IPv4 or `AF_INET6` for IPv6;
* a **type**: `SOCK_STREAM` for TCP (a reliable stream of bytes) or `SOCK_DGRAM` for UDP
  (independent messages, called datagrams).

An endpoint is an IP address and a **port number**, a 16-bit number (0 to 65535) that picks out
one socket on a host. Servers **bind** to a fixed, well-known port so clients can find them.
Clients usually let the operating system choose a free **ephemeral port** for them, often in the
range 32768 to 60999 on Linux or 49152 to 65535 on other systems.

A TCP connection is identified by its **five-tuple**: protocol, source address, source port,
destination address, destination port. That is why one web server on port 443 can hold a hundred
thousand connections at once: each comes from a different client address or port, so every
five-tuple is different.

```text
 (TCP, 192.0.2.10, 51514, 203.0.113.7, 443)   <- your laptop, first browser tab
 (TCP, 192.0.2.10, 51515, 203.0.113.7, 443)   <- same laptop, second tab: new ephemeral port
 (TCP, 198.51.100.4, 51514, 203.0.113.7, 443) <- another user: same port number, different address
```

## UDP sockets: sending datagrams

UDP is the simpler of the two. There is no connection: you send each datagram to an address with
`sendto`, and `recvfrom` gives you the next datagram and who sent it. Each `sendto` produces
exactly one datagram, and each `recvfrom` returns exactly one: **message boundaries are kept**.
Here is a server that turns text into capitals:

```python
# udp_server.py
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", 9999))                 # listen on this host, port 9999
print("UDP server ready on port 9999")
while True:
    data, addr = sock.recvfrom(2048)           # wait for one datagram
    print("from", addr, ":", data)
    sock.sendto(data.upper(), addr)            # reply to whoever sent it
```

```python
# udp_client.py
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2.0)                           # UDP may lose packets: never wait forever
sock.sendto(b"hello over udp", ("127.0.0.1", 9999))
reply, server = sock.recvfrom(2048)
print("reply:", reply, "from", server)
```

```text
$ python udp_server.py                         $ python udp_client.py
UDP server ready on port 9999                  reply: b'HELLO OVER UDP' from ('127.0.0.1', 9999)
from ('127.0.0.1', 53817) : b'hello over udp'
```

The address `127.0.0.1` is the **loopback** address: "this computer". The client never chose a
port; the operating system picked 53817. Notice `settimeout`: if the datagram or its reply is
lost, `recvfrom` raises `socket.timeout` after two seconds, and the client can try again. With UDP,
**reliability is the application's job**. DNS clients do exactly this: send, wait a moment, resend.

## TCP sockets: connections and streams

TCP needs more steps because it sets up a connection first. The server side:

1. `socket()` creates a socket; `bind()` attaches it to a port.
2. `listen()` marks it as a **listening socket** that waits for connections.
3. `accept()` waits until a client connects, then returns a **new** socket for that one
   connection, plus the client's address. The listening socket goes on listening.
4. `recv()` and `sendall()` exchange bytes over the new socket; `close()` ends the connection.

The client side is shorter: `socket()`, then `connect()` (which performs TCP's three-way
handshake), then `sendall()`, `recv()` and `close()`.

```python
# tcp_echo_server.py
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # allow quick restarts
server.bind(("127.0.0.1", 8888))
server.listen()
print("listening on port 8888")
while True:
    conn, addr = server.accept()               # one connection at a time
    print("connection from", addr)
    with conn:
        while True:
            data = conn.recv(4096)             # up to 4096 bytes; b"" means closed
            if not data:
                break
            conn.sendall(data)                 # echo everything back
    print("closed", addr)
```

```python
# tcp_echo_client.py
import socket

with socket.create_connection(("127.0.0.1", 8888)) as s:
    s.sendall(b"hello over tcp")
    print("received:", s.recv(4096))
```

```text
$ python tcp_echo_server.py                    $ python tcp_echo_client.py
listening on port 8888                         received: b'hello over tcp'
connection from ('127.0.0.1', 51890)
closed ('127.0.0.1', 51890)
```

Three details are worth remembering:

* **`recv(n)` returns up to `n` bytes**, as soon as *any* data is available. It returns the empty
  bytes `b""` only when the other side has closed the connection.
* **`send` may send only part of your data** and returns how many bytes it sent. `sendall` loops
  until everything is sent; use it.
* **`SO_REUSEADDR`** lets you restart a server immediately. Without it, restarting often fails with
  "Address already in use", because the old connection lingers for a while in TCP's `TIME_WAIT`
  state (you will see why in the next lesson).

With the same calls you can talk to a real web server, since HTTP is just text over TCP:

```python
# fetch.py: HTTP by hand
import socket

with socket.create_connection(("example.com", 80)) as s:
    s.sendall(b"GET / HTTP/1.1\r\nHost: example.com\r\nConnection: close\r\n\r\n")
    response = b""
    while chunk := s.recv(4096):               # read until the server closes
        response += chunk
print(response.split(b"\r\n")[0])
print(len(response), "bytes")
```

```text
b'HTTP/1.1 200 OK'
1591 bytes
```

(The exact size depends on the server's current page and headers.) `create_connection` looked up
the name in DNS, opened the TCP connection and returned the socket. The header
`Connection: close` asks the server to close the connection after the response, so "read until
`b""`" finds the end.

## TCP is a stream: framing messages

Here is the trap. TCP delivers a **stream of bytes**, in order and without loss, but it does
**not** keep message boundaries. If the client calls `sendall(b"hello")` and then
`sendall(b"world")`, the server's `recv` may return `b"helloworld"` in one go, or `b"hel"`, then
`b"lowor"`, then `b"ld"`. How the bytes are split depends on packet sizes, timing and buffer
space, so code that works on your laptop over loopback can fail across the ocean.

We can simulate this in the browser. `ChoppyStream` below behaves like the receiving end of a TCP
socket: its `recv(n)` returns a random number of bytes, between 1 and `n`, of whatever has been
sent.

```python run
import random

class ChoppyStream:
    """Simulates the receiving side of a TCP connection: bytes arrive in random-sized pieces."""
    def __init__(self, data, seed=0):
        self.data = data
        self.pos = 0
        self.rng = random.Random(seed)

    def recv(self, n):
        if self.pos >= len(self.data):
            return b""                                  # the sender closed the connection
        k = self.rng.randint(1, min(n, len(self.data) - self.pos))
        chunk = self.data[self.pos:self.pos + k]
        self.pos += k
        return chunk

# the sender "sent" three messages, one after another
stream = ChoppyStream(b"hello" + b"world" + b"bye", seed=4)
print("naive receiver, one recv per message:")
for i in range(3):
    print("  message", i, "=", stream.recv(1024))
```

The naive receiver gets pieces that bear no relation to the messages that were sent. A protocol
over TCP must therefore mark where each message ends. This is called **framing**, and there are
two standard ways to do it:

1. **Delimiters.** End each message with a byte sequence that cannot appear inside it. HTTP
   headers, SMTP and many text protocols end lines with `\r\n`.
2. **Length prefixes.** Send the length first, in a fixed number of bytes, then exactly that many
   bytes. HTTP bodies (`Content-Length`), DNS over TCP (a 2-byte length) and most binary protocols
   do this.

Either way, the receiver must **buffer**: keep the bytes received so far, and only hand a message
to the application when a complete one is present.

```python run
import random

class ChoppyStream:
    def __init__(self, data, seed=0):
        self.data, self.pos, self.rng = data, 0, random.Random(seed)
    def recv(self, n):
        if self.pos >= len(self.data):
            return b""
        k = self.rng.randint(1, min(n, len(self.data) - self.pos))
        chunk = self.data[self.pos:self.pos + k]
        self.pos += k
        return chunk

def read_lines(stream):
    """Delimiter framing: yield complete lines, however the bytes are split."""
    buffer = b""
    while True:
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            yield line
        chunk = stream.recv(1024)
        if not chunk:
            if buffer:
                print("  (connection closed with an unfinished line:", buffer, ")")
            return
        buffer += chunk

for seed in (1, 2, 3):
    s = ChoppyStream(b"hello\nworld\nbye\n", seed)
    print(f"seed {seed}:", list(read_lines(s)))
```

Whatever the split, the three messages come out intact. The same logic sits inside every HTTP
server you will ever use.

:::example Length-prefixed messages
**Problem.** Design a framing scheme for binary messages of up to 4 GB, write `send_msg` to frame
a message and `recv_msg` to read one back from a stream, and test it on a choppy stream.

**Plan.** Prefix each message with its length as a 4-byte unsigned big-endian integer
(`struct` format `"!I"`). To read, first read exactly 4 bytes, decode the length, then read
exactly that many bytes. Reading "exactly $n$ bytes" needs a loop, because `recv` may return
fewer.

**Solution.**

1. `frame(payload) = struct.pack("!I", len(payload)) + payload`.
2. `recv_exact(stream, n)` loops on `recv(n - len(got))` until it has `n` bytes, and raises an
   error if the connection closes first.
3. `recv_msg` calls `recv_exact(stream, 4)`, unpacks the length and calls `recv_exact` again.

```python run
import random, struct

class ChoppyStream:
    def __init__(self, data, seed=0):
        self.data, self.pos, self.rng = data, 0, random.Random(seed)
    def recv(self, n):
        if self.pos >= len(self.data):
            return b""
        k = self.rng.randint(1, min(n, len(self.data) - self.pos))
        chunk = self.data[self.pos:self.pos + k]
        self.pos += k
        return chunk

def frame(payload):
    return struct.pack("!I", len(payload)) + payload

def recv_exact(stream, n):
    got = b""
    while len(got) < n:
        chunk = stream.recv(n - len(got))
        if not chunk:
            raise ConnectionError(f"closed after {len(got)} of {n} bytes")
        got += chunk
    return got

def recv_msg(stream):
    (length,) = struct.unpack("!I", recv_exact(stream, 4))
    return recv_exact(stream, length)

messages = [b"hi", b"", b"\x00\n binary is fine \n\x00", "سلام".encode()]
wire = b"".join(frame(m) for m in messages)
print("on the wire:", wire.hex(" "))
stream = ChoppyStream(wire, seed=7)
received = [recv_msg(stream) for _ in messages]
print("received:", received)
print("all intact:", received == messages)
```

**Check.** The empty message and the message containing newline and zero bytes both survive,
which delimiter framing could not manage without escaping. The cost is 4 bytes per message, and a
receiver must never trust the length blindly: a malicious 4 GB length would make a naive server try
to allocate 4 GB. Real protocols set a maximum message size.
:::

## Network byte order

The 4-byte length above was sent **big-endian**: most significant byte first. Different processors
store numbers in memory differently (x86 and most ARM systems are little-endian), so the internet's
protocols fix one order for everything on the wire: big-endian, called **network byte order**. In
C you convert with functions called `htons` and `htonl` (host to network, short and long); in
Python, `struct` does it when the format starts with `!`.

```python run
import struct

port = 8080
print("network order (!H):", struct.pack("!H", port).hex(" "))
print("little-endian (<H):", struct.pack("<H", port).hex(" "))

wire = struct.pack("!H", port)
print("decoded the right way :", struct.unpack("!H", wire)[0])
print("decoded the wrong way :", struct.unpack("<H", wire)[0], " <- a classic bug")

# the same conversion by hand, with shifts and masks
hi, lo = (port >> 8) & 0xFF, port & 0xFF
print("by hand:", bytes([hi, lo]).hex(" "), "->", (hi << 8) | lo)
```

The common `struct` codes are `B` (1-byte unsigned), `H` (2 bytes), `I` (4 bytes) and `Q`
(8 bytes); lower-case letters are signed. `struct.calcsize("!HHI")` tells you a format's size, 8
bytes here.

## Separating the protocol from the sockets

Real servers juggle many clients. The simple echo server above serves one client at a time: while
it waits in `recv` for a slow client, everybody else waits too. There are three classic fixes,
which a later module on network programming covers in depth:

* **One thread per connection**: simple, but thousands of threads cost a lot of memory.
* **An event loop**: one thread asks the operating system which sockets are ready (with `select`,
  `epoll` or `kqueue`, wrapped by Python's `selectors` module) and serves each one a little at a
  time. Python's `asyncio`, Node.js and nginx work this way.
* **Several processes**, each running an event loop, to use every processor core.

All three force the same design on you: the code that understands the protocol must cope with
data arriving in arbitrary pieces, and must not itself call `recv`. The cleanest way to achieve
this is to write the protocol as an object with a `feed(data)` method that takes whatever bytes
arrived and returns whatever bytes should be sent back. This style is called **sans-I/O** ("without
input/output"): the protocol object does no networking at all. A thin loop connects it to real
sockets, and the same object can be tested in a browser with plain bytes.

:::example A sans-I/O greeting protocol
**Problem.** A server receives lines like `NAME Gokaran\r\n` and replies `HELLO Gokaran\r\n`. A
line `QUIT\r\n` gets `BYE\r\n`; anything else gets `ERROR\r\n`. Write it so that it works whatever
the chunk sizes, and show the socket loop that would drive it.

**Plan.** Keep a buffer. In `feed`, append the data, then repeatedly cut complete lines off the
front and append each reply to an output buffer.

**Solution.**

```python run
class GreetingProtocol:
    def __init__(self):
        self.buffer = b""
        self.closed = False

    def feed(self, data):
        self.buffer += data
        out = b""
        while b"\r\n" in self.buffer and not self.closed:
            line, self.buffer = self.buffer.split(b"\r\n", 1)
            cmd, _, arg = line.decode("utf-8", "replace").partition(" ")
            if cmd == "NAME" and arg:
                out += f"HELLO {arg}\r\n".encode()
            elif cmd == "QUIT":
                out += b"BYE\r\n"
                self.closed = True
            else:
                out += b"ERROR\r\n"
        return out

p = GreetingProtocol()
for chunk in [b"NAME Gok", b"aran\r\nNAME Li", b"na\r\nDANCE\r\nQU", b"IT\r\nNAME late\r\n"]:
    print(f"fed {chunk!r:28} -> replies {p.feed(chunk)!r}")
print("closed:", p.closed)
```

The socket loop that drives it on a real computer is only a few lines, and contains no protocol
logic at all:

```python
conn, addr = server.accept()
protocol = GreetingProtocol()
while not protocol.closed:
    data = conn.recv(4096)
    if not data:
        break
    conn.sendall(protocol.feed(data))
conn.close()
```

**Check.** The first chunk holds half a line, so the reply is empty; the next chunk completes it.
`DANCE` gets `ERROR`, `QUIT` gets `BYE`, and the line after `QUIT` is ignored. Because the protocol
never touches a socket, every edge case can be tested with ordinary `assert`s, which is how you
will build the module project.
:::

:::warning Common mistakes
1. **Assuming one `send` equals one `recv`.** TCP is a byte stream. Always frame messages and
   buffer partial data. It may "work" on loopback and fail on a real network.
2. **Using `send` instead of `sendall`.** `send` can send only part of the data and tells you how
   much; ignoring its return value silently loses bytes.
3. **Treating `b""` as "no data yet".** For a blocking TCP socket, `recv` returning `b""` means the
   peer closed the connection. Looping on it spins forever.
4. **Forgetting byte order.** Pack numbers with `!` in `struct`. Using native order works between
   two x86 machines and breaks against anything else.
5. **Waiting forever on UDP.** A lost datagram never arrives. Set a timeout and retry.
6. **Trusting lengths from the network.** A length prefix comes from someone else: check it
   against a maximum before allocating or reading.
7. **Restarting a server and getting "Address already in use".** Set `SO_REUSEADDR` before `bind`.
:::

:::quiz Quick check
- q: "A client calls `sendall(b\"abc\")` then `sendall(b\"def\")` on a TCP socket. Which results of the server's first `recv(1024)` are possible? Select all that apply."
  type: multi
  options: ["`b'abc'`", "`b'abcdef'`", "`b'ab'`", "`b'def'`"]
  answer: [A, B, C]
  solution: |
    1. TCP delivers the bytes `abcdef` in order but keeps no message boundaries.
    2. The first `recv` returns some non-empty prefix of what has arrived: `b'abc'` (A), all of it (B) or just `b'ab'` (C) are all possible.
    3. `b'def'` (D) is impossible as the first result, because TCP delivers bytes in order: `abc` comes before `def`.
- q: "What does `struct.pack(\"!H\", 258)` return?"
  options: ["`b'\\x01\\x02'`", "`b'\\x02\\x01'`", "`b'\\x01\\x01'`", "`b'258'`"]
  answer: A
  solution: |
    1. 258 = 256 + 2, so in hexadecimal it is `0x0102`.
    2. `!` means network byte order, big-endian: the most significant byte `0x01` first, then `0x02`.
    3. So the result is `b'\x01\x02'`. B is the little-endian form. D is the text of the number, not its binary form.
- q: "What does `accept()` return on a listening TCP socket?"
  options: ["The next message from any client", "A new socket for one connection, and the client's address", "The server's own address", "Nothing; it only starts listening"]
  answer: B
  solution: |
    1. `accept()` waits for a client to complete the handshake.
    2. It returns a **new** socket dedicated to that connection, plus the client's (address, port).
    3. The listening socket stays open for further clients. Data is read with `recv` on the new socket, not returned by `accept` (A). `listen()`, not `accept()`, starts listening (D).
- q: "Why does a server's `recv` return `b\"\"`?"
  options: ["No data has arrived yet", "The peer closed its side of the connection", "The message was empty", "The buffer size was too small"]
  answer: B
  solution: |
    1. A blocking `recv` waits until at least one byte arrives, so it never returns empty just because nothing has arrived yet (A).
    2. TCP never delivers an "empty message": it has no messages, only bytes (C).
    3. The empty result is the signal that the other side has closed: end of stream, **B**. Buffer size (D) only limits how many bytes come back at once.
:::

## Exercises

:::exercise [easy] Frame a message
Write `frame(payload)` that returns `payload` prefixed by its length as a 2-byte unsigned
big-endian number (as DNS over TCP does), and `unframe(data)` that takes one complete framed
message and returns the payload. `frame` must raise `ValueError` for payloads longer than 65535
bytes.

```python starter
import struct

def frame(payload):
    pass

def unframe(data):
    pass
```

```python tests
assert frame(b"abc") == b"\x00\x03abc"
assert frame(b"") == b"\x00\x00"
assert frame(b"x" * 258)[:2] == b"\x01\x02"
assert unframe(frame(b"hello")) == b"hello"
assert unframe(b"\x00\x02hi") == b"hi"
try:
    frame(b"x" * 65536)
except ValueError:
    pass
else:
    raise AssertionError("2 bytes cannot hold a length of 65536")
```

:::solution
```python
import struct

def frame(payload):
    if len(payload) > 0xFFFF:
        raise ValueError("payload too long for a 2-byte length")
    return struct.pack("!H", len(payload)) + payload

def unframe(data):
    (length,) = struct.unpack("!H", data[:2])
    return data[2:2 + length]
```
Two bytes hold values up to $2^{16} - 1 = 65535$. Checking before packing matters: `struct` would
also raise an error, but with a message that says nothing about the protocol's limit.
:::
:::

:::exercise [easy] Addresses as bytes
Write `ip_to_bytes("192.0.2.10")`, returning the 4 bytes of an IPv4 address, and
`endpoint_bytes(ip, port)` returning the 6-byte form used in many protocols: the 4 address bytes
then the port in network byte order. Raise `ValueError` if the address does not have four parts
from 0 to 255.

```python starter
import struct

def ip_to_bytes(ip):
    pass

def endpoint_bytes(ip, port):
    pass
```

```python tests
assert ip_to_bytes("192.0.2.10") == bytes([192, 0, 2, 10])
assert ip_to_bytes("0.0.0.0") == b"\x00\x00\x00\x00"
assert endpoint_bytes("127.0.0.1", 8080) == b"\x7f\x00\x00\x01\x1f\x90"
for bad in ["1.2.3", "1.2.3.256", "a.b.c.d", "1.2.3.4.5"]:
    try:
        ip_to_bytes(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad} is not a valid IPv4 address")
```

:::solution
```python
import struct

def ip_to_bytes(ip):
    parts = ip.split(".")
    if len(parts) != 4:
        raise ValueError(f"not an IPv4 address: {ip}")
    nums = [int(p) for p in parts]          # int("a") raises ValueError itself
    if not all(0 <= n <= 255 for n in nums):
        raise ValueError(f"not an IPv4 address: {ip}")
    return bytes(nums)

def endpoint_bytes(ip, port):
    return ip_to_bytes(ip) + struct.pack("!H", port)
```
Port 8080 is `0x1F90`, so its network-order bytes are `1f 90`. An IPv4 address is already written
most significant byte first, so its four numbers go out in the order they are written.
:::
:::

:::exercise [medium] A line buffer
Write a class `LineBuffer` with a method `feed(data)` that accepts bytes in arbitrary pieces and
returns a list of the **complete** lines received so far that have not been returned before,
without their line endings. Lines end with `\r\n`. Also give it a property-like method
`pending()` returning the bytes of the unfinished line.

```python starter
class LineBuffer:
    def __init__(self):
        pass

    def feed(self, data):
        pass

    def pending(self):
        pass
```

```python tests
b = LineBuffer()
assert b.feed(b"GET / HT") == []
assert b.pending() == b"GET / HT"
assert b.feed(b"TP/1.1\r\nHost: x\r") == [b"GET / HTTP/1.1"]
assert b.feed(b"\n\r\n") == [b"Host: x", b""], "the \\r\\n can be split across chunks; an empty line is a line"
assert b.pending() == b""
b2 = LineBuffer()
assert b2.feed(b"a\r\nb\r\nc\r\n") == [b"a", b"b", b"c"]
assert b2.feed(b"") == []
```

:::hint
Keep everything in one buffer and search for `b"\r\n"` in the **whole** buffer each time, not just
in the new chunk, because the `\r` and the `\n` may arrive in different chunks.
:::

:::solution
```python
class LineBuffer:
    def __init__(self):
        self.buf = b""

    def feed(self, data):
        self.buf += data
        lines = []
        while True:
            i = self.buf.find(b"\r\n")
            if i < 0:
                return lines
            lines.append(self.buf[:i])
            self.buf = self.buf[i + 2:]

    def pending(self):
        return self.buf
```
The classic bug is to search only the new chunk: in the test, `\r` arrives at the end of one chunk
and `\n` at the start of the next, and only a search of the whole buffer finds the pair. (For very
long buffers you would remember where you last searched, so as not to rescan old bytes.)
:::
:::

:::exercise [medium] Read exactly n bytes
Write `recv_exact(stream, n)` that calls `stream.recv(k)` as often as needed to return exactly `n`
bytes, never asking for more than it still needs. If `recv` returns `b""` before `n` bytes have
arrived, raise `ConnectionError`. The tests use a choppy stream like the one in the lesson and
check that you never over-read.

```python starter
def recv_exact(stream, n):
    pass
```

```python tests
import random

class ChoppyStream:
    def __init__(self, data, seed=0):
        self.data, self.pos, self.rng = data, 0, random.Random(seed)
    def recv(self, n):
        assert n > 0, "never call recv(0)"
        if self.pos >= len(self.data):
            return b""
        k = self.rng.randint(1, min(n, len(self.data) - self.pos))
        chunk = self.data[self.pos:self.pos + k]
        self.pos += k
        return chunk

for seed in range(20):
    s = ChoppyStream(b"0123456789abcdef", seed)
    assert recv_exact(s, 10) == b"0123456789"
    assert recv_exact(s, 6) == b"abcdef", "the first call must not have consumed extra bytes"
assert recv_exact(ChoppyStream(b"xyz"), 0) == b""
try:
    recv_exact(ChoppyStream(b"short"), 10)
except ConnectionError:
    pass
else:
    raise AssertionError("closing early must raise ConnectionError")
```

:::solution
```python
def recv_exact(stream, n):
    parts = []
    remaining = n
    while remaining > 0:
        chunk = stream.recv(remaining)
        if not chunk:
            raise ConnectionError(f"connection closed with {remaining} of {n} bytes missing")
        parts.append(chunk)
        remaining -= len(chunk)
    return b"".join(parts)
```
Asking for `remaining` rather than a fixed 4096 is what stops you from swallowing the start of the
next message. Collecting the pieces in a list and joining once avoids copying the growing result
on every loop, which matters for large messages.
:::
:::

:::exercise [hard] A frame decoder
Write a sans-I/O class `FrameDecoder(max_size)` for messages with a **4-byte** big-endian length
prefix. `feed(data)` takes bytes in any pieces and returns the list of complete payloads now
available. If a length prefix announces more than `max_size` bytes, raise `ValueError` immediately,
before waiting for the body.

```python starter
import struct

class FrameDecoder:
    def __init__(self, max_size=1_000_000):
        pass

    def feed(self, data):
        pass
```

```python tests
import struct, random
def frame(p):
    return struct.pack("!I", len(p)) + p

msgs = [b"alpha", b"", b"\x00" * 300, b"omega"]
wire = b"".join(frame(m) for m in msgs)
for seed in range(10):
    rng = random.Random(seed)
    d = FrameDecoder()
    got, i = [], 0
    while i < len(wire):
        k = rng.randint(1, 7)
        got += d.feed(wire[i:i + k])
        i += k
    assert got == msgs, f"seed {seed}: {got}"
d = FrameDecoder()
assert d.feed(wire) == msgs, "all at once works too"
d = FrameDecoder(max_size=100)
try:
    d.feed(b"\x00\x00\x10\x00")        # announces 4096 bytes
except ValueError:
    pass
else:
    raise AssertionError("oversized frame must be rejected at once")
```

:::hint
Loop: if fewer than 4 bytes are buffered, stop. Otherwise read the length (without removing it);
check the maximum; if fewer than `4 + length` bytes are buffered, stop; otherwise cut off one
message and continue.
:::

:::solution
```python
import struct

class FrameDecoder:
    def __init__(self, max_size=1_000_000):
        self.max_size = max_size
        self.buf = b""

    def feed(self, data):
        self.buf += data
        out = []
        while len(self.buf) >= 4:
            (length,) = struct.unpack("!I", self.buf[:4])
            if length > self.max_size:
                raise ValueError(f"frame of {length} bytes exceeds {self.max_size}")
            if len(self.buf) < 4 + length:
                break
            out.append(self.buf[4:4 + length])
            self.buf = self.buf[4 + length:]
        return out
```
The decoder is a tiny state machine whose state is just the buffer. Checking the size as soon as
the 4-byte prefix is complete is a real security measure: without it, an attacker can open many
connections, each announcing a huge message, and make the server hold memory for them all while
it waits for bodies that never come.
:::
:::

:::exercise [hard] A key-value server, sans-I/O
Write `KVProtocol`, a sans-I/O server for a line protocol with `\r\n` line endings:

| Request | Reply |
|---|---|
| `SET key value` | `OK` (the value is everything after the second space, and may contain spaces) |
| `GET key` | `VALUE value`, or `NOT_FOUND` |
| `DEL key` | `DELETED`, or `NOT_FOUND` |
| `COUNT` | `COUNT n` with the number of keys |
| anything else | `ERROR` |

Every reply ends with `\r\n`. `feed(data)` returns the reply bytes for all complete lines. Several
protocol objects may share one `store` dict (passed to the constructor), as connections to one
server would.

```python starter
class KVProtocol:
    def __init__(self, store):
        pass

    def feed(self, data):
        pass
```

```python tests
store = {}
a, b = KVProtocol(store), KVProtocol(store)
assert a.feed(b"SET city Thu") == b""
assert a.feed(b"wal\r\nGET city\r\n") == b"OK\r\nVALUE Thuwal\r\n"
assert b.feed(b"GET city\r\n") == b"VALUE Thuwal\r\n", "connections share the store"
assert b.feed(b"SET motto learn by building\r\nGET motto\r\n") == b"OK\r\nVALUE learn by building\r\n"
assert a.feed(b"COUNT\r\n") == b"COUNT 2\r\n"
assert a.feed(b"DEL city\r\nDEL city\r\nGET city\r\n") == b"DELETED\r\nNOT_FOUND\r\nNOT_FOUND\r\n"
assert a.feed(b"FLY away\r\nSET onlykey\r\nGET\r\n\r\n") == b"ERROR\r\nERROR\r\nERROR\r\nERROR\r\n"
assert store == {"motto": "learn by building"}
```

:::hint
Split each line with `line.split(" ", 2)` so that a value with spaces stays in one piece. Then
check the command **and** the number of parts: `SET` needs 3, `GET` and `DEL` need 2, `COUNT`
needs 1.
:::

:::solution
```python
class KVProtocol:
    def __init__(self, store):
        self.store = store
        self.buf = b""

    def handle(self, line):
        parts = line.split(" ", 2)
        cmd = parts[0]
        if cmd == "SET" and len(parts) == 3:
            self.store[parts[1]] = parts[2]
            return "OK"
        if cmd == "GET" and len(parts) == 2:
            return f"VALUE {self.store[parts[1]]}" if parts[1] in self.store else "NOT_FOUND"
        if cmd == "DEL" and len(parts) == 2:
            if parts[1] in self.store:
                del self.store[parts[1]]
                return "DELETED"
            return "NOT_FOUND"
        if cmd == "COUNT" and len(parts) == 1:
            return f"COUNT {len(self.store)}"
        return "ERROR"

    def feed(self, data):
        self.buf += data
        out = []
        while b"\r\n" in self.buf:
            line, self.buf = self.buf.split(b"\r\n", 1)
            out.append(self.handle(line.decode("utf-8", "replace")))
        return "".join(r + "\r\n" for r in out).encode()
```
The design splits the work into framing (`feed`) and meaning (`handle`), so each can be tested on
its own. This is, in miniature, the architecture of real systems such as Redis and Memcached, whose
text protocols look much like this one. Put it behind the socket loop from the lesson and you have
a working network database that two terminal windows can share.
:::
:::

:::summary
- A **socket** is a program's endpoint for network communication; it is created with an address family (`AF_INET`, `AF_INET6`) and a type (`SOCK_STREAM` for TCP, `SOCK_DGRAM` for UDP).
- Endpoints are (address, **port**); servers bind well-known ports and clients get **ephemeral** ones; a TCP connection is identified by its **five-tuple**.
- UDP: `sendto`/`recvfrom`, no connection, message boundaries kept, no reliability: use timeouts and retries.
- TCP: the server calls `bind`, `listen`, `accept` (which returns a new socket per connection); the client calls `connect`. Use `sendall`; `recv(n)` returns *up to* n bytes, and `b""` means closed.
- TCP is a **byte stream**: protocols must **frame** messages with delimiters or length prefixes, and receivers must **buffer** partial data.
- Numbers go on the wire in **network byte order** (big-endian): `struct` formats starting with `!`.
- Writing protocols **sans-I/O**, as objects with a `feed(data)` method, makes them independent of sockets, easy to test and ready for any concurrency model.
:::
