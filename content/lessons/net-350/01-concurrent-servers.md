---
title: "Concurrent servers"
minutes: 85
objectives:
  - "Explain why an iterative server fails under real traffic, and quantify it with Little's law"
  - "Compare process-per-connection, thread-per-connection, thread pools and event-driven servers"
  - "Explain non-blocking sockets and readiness notification with select, poll and epoll"
  - "Size a worker pool and reason about queueing, backpressure and overload"
  - "Recognise race conditions on shared server state and prevent them"
---

The echo server you wrote in net-250 has a fatal flaw. Connect to it from a laptop, then connect a
second client from a phone that has just entered a train tunnel and gone quiet. The laptop's next
message gets no reply. Nobody else gets one either, until the phone's connection finally times out,
perhaps minutes later. A server that holds the whole world hostage to its slowest client is useless
on the internet, where the slowest client is always somewhere. In 1999 the engineer Dan Kegel asked
how one machine could serve ten thousand clients at once, and called it the **C10K problem**. Today
a single server routinely holds millions of connections. This lesson shows how: the four classic
designs for **concurrent servers**, what each costs, and the queueing arithmetic that tells you how
big to make them.

:::note Running network code
As in net-250, real socket programs on this page are shown in plain boxes with the output they print
on an ordinary computer. Everything that can be modelled without a network (scheduling, readiness,
queues, races) runs right here, using small simulations with a virtual clock, so the results are the
same every time you run them.
:::

## One client at a time: the iterative server

A server that finishes one client completely before calling `accept()` again is called an
**iterative server**. A server that makes progress on many clients during the same period of time
is a **concurrent server**. (Concurrency is about *structure*, dealing with many things at once;
**parallelism** is about *execution*, doing many things at the same instant on several processor
cores. A concurrent server on one core is still concurrent.)

Two numbers describe a server's performance:

* **Throughput**: completed requests per second.
* **Latency** (or **response time**): the time from a request's arrival to its reply.

The trouble with the iterative server is that a connection's *duration* is mostly waiting: for
the client to type, for packets to cross the ocean, for a database. During that wait the processor
is idle, yet the iterative server cannot serve anybody else. Let's simulate twenty clients arriving
over ten seconds. Most connections are short, but one in ten belongs to a slow client that holds
the connection for five seconds.

```python run
import random

rng = random.Random(7)
n = 20
arrivals = sorted(rng.uniform(0, 10) for _ in range(n))
durations = [5.0 if rng.random() < 0.1 else 0.05 for _ in range(n)]

# iterative: a client starts only when the previous one has finished
finish, free_at = [], 0.0
for a, d in zip(arrivals, durations):
    start = max(a, free_at)
    free_at = start + d
    finish.append(free_at)
iterative = [f - a for f, a in zip(finish, arrivals)]

# ideal concurrent server: every client is served the moment it arrives
concurrent = durations[:]

def show(name, times):
    print(f"{name:12s} mean {sum(times)/len(times):6.2f} s   worst {max(times):6.2f} s")

print("slow clients:", sum(d > 1 for d in durations), "of", n)
show("iterative", iterative)
show("concurrent", concurrent)
```

Three slow clients out of twenty make the *average* response time of the iterative server more than
six times worse, and every fast client who arrived behind a slow one waited seconds for a 50 ms job. The
concurrent server's numbers are just the clients' own durations: nobody waits for anybody else.

### Little's law

How many connections must a concurrent server hold at once? A beautiful and completely general
result answers this. **Little's law** (John Little, 1961) says that for any stable system,

$$ L = \lambda W, $$

where $\lambda$ is the arrival rate (requests per second), $W$ is the average time a request spends
in the system, and $L$ is the average number of requests in the system at once. It needs no
assumptions about how arrivals are distributed. If a chat server sees 2,000 new messages per second
and each request holds a connection for 50 ms, then on average $L = 2000 \times 0.05 = 100$ requests
are in progress at every moment. If each user keeps a connection open for 30 minutes and 10 users
arrive per second, the server holds $10 \times 1800 = 18{,}000$ connections. That is why chat
servers, which hold long-lived idle connections, hit the C10K problem first.

## Four ways to serve many clients

There are four classic designs. All of them start with the same listening socket; they differ in
what happens after `accept()`.

**1. A process per connection.** After `accept()`, the server calls `fork()`, which makes a copy of
the whole process. The child serves the client and exits; the parent goes back to `accept()`. This
is how the original Unix network daemons worked, and PostgreSQL still starts a process per client
connection. Processes are isolated: a crash in one child cannot corrupt another. But each process
costs megabytes of memory and creating one takes time.

**2. A thread per connection.** A **thread** is an independent flow of execution inside a process;
threads share the process's memory. The server starts a new thread for each accepted connection,
and the thread runs exactly the blocking code you wrote in net-250:

```python
# threaded_echo.py
import socket, threading

def serve(conn, addr):
    with conn:
        while data := conn.recv(4096):
            conn.sendall(data)
    print("closed", addr)

server = socket.create_server(("127.0.0.1", 8888), reuse_port=False)
print("listening on 8888")
while True:
    conn, addr = server.accept()
    print("connection from", addr, "- threads:", threading.active_count() + 1)
    threading.Thread(target=serve, args=(conn, addr), daemon=True).start()
```

```text
$ python threaded_echo.py
listening on 8888
connection from ('127.0.0.1', 50412) - threads: 2
connection from ('127.0.0.1', 50414) - threads: 3
connection from ('127.0.0.1', 50416) - threads: 4
closed ('127.0.0.1', 50414)
```

The code is simple, because each thread can block in `recv` without stopping the others: the
operating system's **scheduler** switches the processor between threads. The standard library even
packages this design as `socketserver.ThreadingTCPServer`. Its weaknesses appear at scale: every
thread has a stack, every switch between threads (a **context switch**) costs a few microseconds,
and an unlimited number of threads lets a flood of clients exhaust the machine.

**3. A thread pool.** Start a fixed number of **worker** threads once, and put accepted connections
(or individual requests) on a queue that the workers take from. The pool caps the resources the
server can use, and threads are not created and destroyed for every client. Java servlet containers
and many database drivers work this way, and Python offers `concurrent.futures.ThreadPoolExecutor`.
The price is that when all workers are busy, new work waits in the queue.

**4. Event-driven.** One thread handles every connection. It never blocks in `recv`; instead it
asks the operating system *which sockets are ready*, then does a small, quick piece of work for each
ready one, and asks again. This is the design of nginx, Node.js, Redis and Python's `asyncio`. It
needs very little memory per connection, so it is the standard answer to C10K, but the code must be
written so that no step ever blocks. The next lesson is devoted to it.

Real high-performance servers are usually **hybrids**: one event loop per processor core, each in
its own thread or process. nginx starts one worker process per core, each running an event loop. On
Linux, the socket option `SO_REUSEPORT` lets several processes bind the same port, and the kernel
spreads incoming connections among them.

| Design | Memory per connection | Uses many cores? | Isolation | Code style |
|---|---|---|---|---|
| Process per connection | megabytes | yes | strong | simple, blocking |
| Thread per connection | tens of KB to 1 MB | yes (not for Python code, see below) | none: shared memory | simple, blocking |
| Thread pool | per *worker*, not per connection | yes | none | blocking, bounded |
| Event-driven | a few KB | one core per loop | none | non-blocking, callbacks or `async` |

:::aside Python's global interpreter lock
CPython has a **global interpreter lock (GIL)**: only one thread runs Python bytecode at a time. A
thread that blocks in `recv` releases the GIL, so threads still give real concurrency for network
waiting, but CPU-heavy Python code in many threads does not run in parallel. Python servers use
several processes (for example a process per core, each with its own event loop or thread pool) to
use every core. Python 3.13 added an experimental build without the GIL ("free-threaded"); the
lessons here do not depend on it.
:::

## What a connection costs

Engineering is arithmetic. Here are typical figures for Linux on a 64-bit server; your machine will
differ, so treat them as orders of magnitude, and measure.

* **A thread** reserves 8 MiB of *virtual* address space for its stack by default, but only the
  pages it actually touches use physical memory: often 10 to 100 KiB for a simple handler.
* **A process** costs at least a few MiB of private memory once it has run some code.
* **A socket** in the kernel costs a few KiB of bookkeeping, plus send and receive buffers that grow
  with traffic (up to several MiB each for a fast long-distance connection).
* **A file descriptor**: every socket is one. The per-process limit (`ulimit -n`) often defaults
  to 1,024 and must be raised for a busy server.
* **An event-driven connection** in user space can be a few hundred bytes of state.

```python run
KiB, MiB = 1024, 1024 * 1024
ram = 16 * 1024 * MiB                      # a 16 GiB server
kernel_socket = 8 * KiB                    # bookkeeping plus small idle buffers

designs = {
    "process per connection": 4 * MiB,
    "thread per connection":  64 * KiB,
    "event loop":             2 * KiB,
}
print(f"{'design':24s} {'per conn':>10s} {'max connections in 16 GiB':>28s}")
for name, user_cost in designs.items():
    per_conn = user_cost + kernel_socket
    print(f"{name:24s} {per_conn/KiB:8.0f} KiB {ram // per_conn:>26,d}")
```

The estimate ignores the operating system itself and any data the application keeps, but the
lesson is clear: idle connections are cheap only when they do not each own a process or a thread.
A chat server, whose users sit idle most of the time, is exactly the case where the event-driven
design wins by a factor of ten or more.

## Readiness: non-blocking sockets and select

How does one thread serve many sockets? Two operating-system features make it possible.

A **non-blocking socket** (`sock.setblocking(False)`) never waits. If you call `recv` and no data
has arrived, it raises `BlockingIOError` immediately (in C, it returns $-1$ with the error code
`EAGAIN` or `EWOULDBLOCK`). The same holds for `send` when the kernel's send buffer is full, and for
`accept` when no connection is waiting.

**Readiness notification** tells you which sockets would *not* block. The oldest interface is
`select(readers, writers, errors, timeout)`: you give it lists of sockets, it sleeps until at least
one is ready (or the timeout passes) and returns the ready ones. A listening socket is "readable"
when a connection is waiting to be accepted; a connected socket is readable when data or an
end-of-stream has arrived.

`select` has two problems at scale: on most systems it can watch at most 1,024 descriptors
(`FD_SETSIZE`), and every call passes the whole list to the kernel and scans it, so the cost is
proportional to the number of connections, not to the number that are ready. `poll` removes the
size limit but still scans. Linux's **epoll** (and the BSDs' and macOS's **kqueue**, and Windows'
I/O completion ports) fix the scaling: you register interest once, and each wait returns only the
ready sockets, at a cost proportional to their number. Python's `selectors` module picks the best
one available.

```python
# selector_echo.py: one thread, many clients
import selectors, socket

sel = selectors.DefaultSelector()          # epoll on Linux, kqueue on macOS
server = socket.create_server(("127.0.0.1", 8888))
server.setblocking(False)
sel.register(server, selectors.EVENT_READ)

while True:
    for key, events in sel.select():       # sleep until something is ready
        sock = key.fileobj
        if sock is server:
            conn, addr = server.accept()   # will not block: a client is waiting
            conn.setblocking(False)
            sel.register(conn, selectors.EVENT_READ)
            print("accepted", addr, "- watching", len(sel.get_map()) - 1, "clients")
        else:
            data = sock.recv(4096)         # will not block: data is ready
            if data:
                sock.send(data)            # a real server must handle partial sends: see below
            else:
                sel.unregister(sock)
                sock.close()
```

```text
$ python selector_echo.py
accepted ('127.0.0.1', 50520) - watching 1 clients
accepted ('127.0.0.1', 50522) - watching 2 clients
accepted ('127.0.0.1', 50524) - watching 3 clients
```

Notice the comment on `send`. On a non-blocking socket, `send` may accept only part of the data
when the client reads slowly and the kernel buffer fills. A correct event-driven server keeps an
**output buffer** per connection, registers for `EVENT_WRITE` while the buffer is non-empty, and
sends more when the socket becomes writable. Real event-driven code is mostly this kind of
bookkeeping, which is why the next lesson hides it behind `async`/`await`.

We can model the whole mechanism in the browser. `FakeSocket` below plays a connected socket with
an incoming byte queue; `select` returns the sockets that have something to read. The server loop
is the same shape as the real one.

```python run
from collections import deque

class FakeSocket:
    """One end of a connection: the 'network' appends to inbox, the server reads it."""
    def __init__(self, name):
        self.name, self.inbox, self.sent, self.closed_by_peer = name, deque(), [], False
    def readable(self):
        return bool(self.inbox) or self.closed_by_peer
    def recv(self):
        if self.inbox:
            return self.inbox.popleft()
        if self.closed_by_peer:
            return b""
        raise BlockingIOError("no data yet")          # what a non-blocking socket does
    def send(self, data):
        self.sent.append(data)

def select(socks):
    return [s for s in socks if s.readable()]

# a script of what arrives from the network, tick by tick
a, b, c = FakeSocket("A"), FakeSocket("B"), FakeSocket("C")
script = {0: [(a, b"hi from A")], 1: [(b, b"B here"), (c, b"C!")],
          2: [(a, b"A again")], 3: [(b, None)], 4: [(a, None), (c, None)]}

open_socks = [a, b, c]
for tick in range(5):
    for sock, data in script.get(tick, []):          # the network delivers
        if data is None:
            sock.closed_by_peer = True
        else:
            sock.inbox.append(data)
    for sock in select(open_socks):                   # the event loop serves
        data = sock.recv()
        if data:
            sock.send(data.upper())
            print(f"tick {tick}: {sock.name} -> {data!r}, replied {data.upper()!r}")
        else:
            open_socks.remove(sock)
            print(f"tick {tick}: {sock.name} closed")
print("still open:", [s.name for s in open_socks])
```

One loop, no threads, three interleaved clients, and nobody waits for anybody else as long as each
step is short. The danger is just as visible: if one step took a long time (a slow computation, a
blocking call), every client would wait for it. In an event-driven server, **one blocking call
blocks everyone**.

:::example A select loop that serves clients fairly
**Problem.** Client A sends 1,000 messages in one burst; clients B and C send one message each
shortly after. A naive event loop serves each ready socket until its queue is empty. How long do B
and C wait, and how can the loop be fairer?

**Plan.** Model each message as taking one tick to process. Compare "drain each ready socket
completely" with "at most one message per socket per pass" (a **round-robin** policy).

**Solution.**

1. Put 1,000 messages in A's queue and one in each of B and C at tick 0.
2. In the draining policy, the loop handles A's 1,000 messages before it looks at B.
3. In the round-robin policy, each pass takes at most one message from each ready socket.

```python run
from collections import deque

def serve(queues, per_turn):
    """Return the tick at which each client's LAST message is processed."""
    queues = {k: deque(v) for k, v in queues.items()}
    tick, done = 0, {}
    while any(queues.values()):
        for name, q in queues.items():               # one pass over the ready sockets
            for _ in range(min(per_turn, len(q))):
                q.popleft()
                tick += 1
                if not q:
                    done[name] = tick
    return done

work = {"A": range(1000), "B": [1], "C": [1]}
print("drain each socket :", serve(work, per_turn=10**9))
print("one per turn      :", serve(work, per_turn=1))
print("16 per turn       :", serve(work, per_turn=16))
```

**Check.** Draining makes B and C wait 1,001 and 1,002 ticks; round-robin serves them at ticks 2
and 3, and A finishes at tick 1,002 either way, so fairness cost nothing in total time. Real
servers do the same: nginx and asyncio read a bounded amount from each ready connection per pass,
so a fast sender cannot starve the rest. A small batch (16 here) keeps most of the fairness while
reducing per-pass overhead.
:::

## Pools, queues and overload

A thread pool or a fixed number of event loops caps the server's resources, which is exactly what
you want. But a cap means a queue, and queues have a property that surprises everyone the first
time: **waiting time explodes as the load approaches capacity**.

Let $S$ be the average **service time** of one request and $c$ the number of workers. The server
can complete at most $c/S$ requests per second. The **utilisation** is

$$ \rho = \frac{\lambda S}{c}, $$

the fraction of the time the workers are busy. For the simplest queueing model (random arrivals,
random service times, one worker, called M/M/1), the average time in the system is

$$ W = \frac{S}{1-\rho}. $$

At 50% load a request takes twice its service time; at 90%, ten times; at 99%, a hundred times.
Real systems are not exactly M/M/1, but the shape (a hockey stick) is universal. Here is a
simulation of a pool of 4 workers with random arrivals; we raise the arrival rate and watch the
mean and the 99th-percentile latency.

```python run
import heapq, random

def simulate(rate, service, workers, n=20000, seed=1):
    rng = random.Random(seed)
    t, free = 0.0, [0.0] * workers            # when each worker becomes free (a min-heap)
    latencies = []
    for _ in range(n):
        t += rng.expovariate(rate)            # next arrival
        start = max(t, heapq.heappop(free))   # first-come first-served: earliest free worker
        end = start + rng.expovariate(1 / service)
        heapq.heappush(free, end)
        latencies.append(end - t)
    latencies.sort()
    return sum(latencies) / n, latencies[int(0.99 * n)]

S, c = 0.010, 4                                # 10 ms per request, 4 workers: capacity 400/s
print(" load   rate/s   mean ms    p99 ms")
for rho in (0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98):
    mean, p99 = simulate(rho * c / S, S, c)
    print(f"{rho:5.2f} {rho*c/S:8.0f} {mean*1000:9.1f} {p99*1000:9.1f}")
```

At 30% load the mean is the 10 ms service time; at 90% it is two and a half times that, at 98%
seven times, and the 99th percentile climbs from 45 ms to nearly 300 ms. Two practical rules follow:

1. **Run with headroom.** Plan for peak load well below capacity, often 60 to 70%.
2. **Bound every queue and refuse work you cannot do.** An unbounded queue under overload only
   grows: every request waits so long that its client has given up, and the server does useless
   work. It is better to reject early with `503 Service Unavailable` (**load shedding**) or to slow
   the sender down. Pushing back on a producer that is faster than its consumer is called
   **backpressure**.

The kernel applies these rules too. The `backlog` argument of `listen()` bounds the queue of
connections that have completed the handshake but not yet been accepted; when it is full, new
connection attempts are dropped and the client retries. And every server needs **timeouts**: an
attacker can open thousands of connections and send one header byte every few seconds, tying up a
thread per connection forever (the **Slowloris** attack, 2009). Thread-per-connection servers are
especially vulnerable; event-driven ones survive longer but still need idle timeouts.

:::example Sizing a thread pool with Little's law
**Problem.** A web service receives 2,000 requests per second at peak. Each request uses about
2 ms of CPU and then waits 48 ms for a database. The machine has 8 cores. How many threads does the
pool need, and is the CPU enough?

**Plan.** Each request occupies a thread for its whole time in service, CPU and waiting together:
$W = 50$ ms. Little's law gives the average number of busy threads. Separately, check the CPU
demand.

**Solution.**

1. Busy threads on average: $L = \lambda W = 2000 \times 0.050 = 100$.
2. Bursts push the number above the average, and we want utilisation well below 1, so allow about
   50% headroom: a pool of about 150 threads.
3. CPU demand: $2000 \times 0.002 = 4$ core-seconds per second, so 4 of the 8 cores are busy:
   $\rho_{\text{CPU}} = 0.5$. That is fine.

```python run
rate, cpu, wait, cores = 2000, 0.002, 0.048, 8
busy_threads = rate * (cpu + wait)
print("average busy threads  :", busy_threads)
print("pool with 50% headroom:", round(busy_threads * 1.5))
print("CPU utilisation       :", rate * cpu / cores)
print("if the database slows to 200 ms:", rate * (cpu + 0.2), "threads needed")
```

**Check.** The last line shows the classic failure: when the database slows down, the same request
rate needs 404 busy threads, the pool of 150 is exhausted, the queue grows without limit, and the
whole service stalls even though its CPU is idle. A slow dependency fills your pool, which is why
calls to other services need timeouts and why event-driven servers, where a waiting request costs
only a few KB, cope better.
:::

## Shared state and race conditions

A chat server must keep a shared table of connected clients so that a message from one can be
broadcast to all. With threads, several threads read and change that table at once, and the result
can depend on the exact timing: a **race condition**.

The classic example is a counter. `count += 1` looks like one step, but it is really three:
**load** the value, **add** one, **store** it back. If two threads interleave those steps, one
update can be lost. Rather than hope to catch this by luck with real threads, we can enumerate every
possible interleaving of the two threads' steps and see all the outcomes at once:

```python run
from itertools import combinations

def run(schedule):
    """schedule: a sequence of thread ids; each thread does load, add, store in order."""
    count, reg, pc = 0, {0: None, 1: None}, {0: 0, 1: 0}
    for tid in schedule:
        step = ("load", "add", "store")[pc[tid]]
        if step == "load":
            reg[tid] = count
        elif step == "add":
            reg[tid] += 1
        else:
            count = reg[tid]
        pc[tid] += 1
    return count

outcomes = {}
for positions in combinations(range(6), 3):          # where thread 0's three steps go
    schedule = [0 if i in positions else 1 for i in range(6)]
    final = run(schedule)
    outcomes.setdefault(final, []).append("".join(map(str, schedule)))

for final, schedules in sorted(outcomes.items()):
    print(f"final count {final}: {len(schedules)} of 20 interleavings, e.g. {schedules[:3]}")
```

Only the interleavings where one thread finishes all three steps before the other starts give the
right answer, 2. The cure is **mutual exclusion**: make the three steps a **critical section** that
only one thread can be inside at a time, using a **lock** (`threading.Lock`). In the model, a lock
simply forbids the interleaved schedules, leaving only `000111` and `111000`.

```python
# the broadcast table in a threaded chat server
clients = set()
clients_lock = threading.Lock()

def broadcast(line, sender):
    with clients_lock:                      # take a snapshot under the lock
        targets = list(clients - {sender})
    for conn in targets:                    # do the slow network sends outside the lock
        try:
            conn.sendall(line)
        except OSError:
            pass                            # a dead client: its own thread will clean up
```

Two habits in that snippet matter. Hold a lock for as short a time as possible, and never do slow
I/O while holding it, or every other thread queues behind one slow client. And take the snapshot
under the lock, because iterating over a set while another thread adds to it raises
`RuntimeError: Set changed size during iteration` (or, in other languages, crashes).

The event-driven design avoids most of this: with one thread, code between two waits runs without
interruption, so `count += 1` needs no lock. But the problem returns at every point where a task
waits. If a task reads shared state, waits for the network, and then writes based on what it read,
another task may have changed the state in between. The next lesson returns to this.

:::warning Common mistakes
1. **Blocking in an event loop.** A `time.sleep`, a blocking `recv`, a slow database driver or a
   big computation inside an event-driven server stalls every connection, not just one.
2. **Unbounded concurrency.** A new thread for every connection with no limit, or an unbounded work
   queue, turns overload into a crash. Bound pools and queues, and shed load early.
3. **No timeouts.** Without idle and request timeouts, slow or malicious clients hold resources for
   ever.
4. **Ignoring partial sends on non-blocking sockets.** `send` may write only part of the data; keep
   an output buffer and wait for writability.
5. **Locking too much or too little.** Forgetting the lock loses updates; holding it during network
   I/O serialises the whole server behind its slowest client.
6. **Trusting the average.** A healthy mean latency can hide a terrible 99th percentile. Measure
   percentiles, and expect them to explode near full utilisation.
7. **Forgetting `ulimit -n`.** The default limit of 1,024 file descriptors makes a server fail at
   about a thousand clients with "Too many open files", however well it is designed.
:::

:::quiz Quick check
- q: "A service handles 500 requests per second and each request spends 0.2 s in the system on average. How many requests are in progress at once, on average?"
  options: ["2.5", "100", "500", "2,500"]
  answer: B
  solution: |
    1. Little's law: $L = \lambda W$.
    2. $\lambda = 500$ per second and $W = 0.2$ s, so $L = 500 \times 0.2 = 100$.
    3. A divides instead of multiplying; C is the rate itself; D multiplies by 5 instead of 0.2.
- q: "Which statements about an event-driven server with one thread are true? Select all that apply."
  type: multi
  options: ["One blocking call inside it delays every client", "It needs a thread stack for each connection", "It uses readiness notification such as epoll or kqueue", "Code between two waits cannot be interrupted by another of its tasks"]
  answer: [A, C, D]
  solution: |
    1. A is true: there is only one thread, so while it is blocked no other connection is served.
    2. B is false: avoiding a stack per connection is the whole point; a connection is a small object.
    3. C is true: the loop asks the kernel which sockets are ready, through select, poll, epoll or kqueue.
    4. D is true: with one thread, a task runs until it waits, so no other task can interleave inside that stretch.
- q: "A pool of 4 workers serves requests that take 10 ms each. At what arrival rate is utilisation 90%?"
  options: ["36 per second", "90 per second", "360 per second", "400 per second"]
  answer: C
  solution: |
    1. Capacity is $c/S = 4 / 0.010 = 400$ requests per second.
    2. Utilisation $\rho = \lambda S / c$, so $\lambda = 0.9 \times 400 = 360$ per second.
    3. D is full capacity, at which the queue grows without bound; A and B forget to scale by the number of workers or by the service time.
- q: "Why does `select` scale badly to 100,000 connections?"
  options: ["It cannot watch listening sockets", "Every call passes and scans the whole set of sockets, and most systems limit it to 1,024 descriptors", "It only works with UDP", "It makes sockets blocking"]
  answer: B
  solution: |
    1. `select` takes the full set of descriptors on every call, and the kernel scans all of them, so each call costs time proportional to the number of connections, even if only one is ready.
    2. `FD_SETSIZE` is usually 1,024, so it cannot even represent 100,000 descriptors.
    3. It does watch listening sockets (A) and works with TCP (C); it does not change blocking mode (D). epoll and kqueue avoid the scan.
:::

## Exercises

:::exercise [easy] Little's law in both directions
Write `in_flight(rate, latency)` that returns the average number of requests in the system, and
`max_rate(workers, latency)` that returns the highest request rate that `workers` busy-at-a-time
slots can sustain if each request occupies a slot for `latency` seconds.

```python starter
def in_flight(rate, latency):
    pass

def max_rate(workers, latency):
    pass
```

```python tests
assert in_flight(2000, 0.05) == 100
assert abs(in_flight(10, 1800) - 18000) < 1e-9
assert max_rate(100, 0.05) == 2000
assert abs(max_rate(4, 0.010) - 400) < 1e-9
assert abs(max_rate(150, 0.25) - 600) < 1e-9, "150 threads at 250 ms each"
```

:::solution
```python
def in_flight(rate, latency):
    return rate * latency

def max_rate(workers, latency):
    return workers / latency
```
Little's law $L = \lambda W$ gives `in_flight` directly. Rearranged, $\lambda = L / W$: with at
most `workers` requests in progress, each lasting `latency`, the rate cannot exceed
`workers / latency`. So 150 threads that are each held for 250 ms (perhaps by a slow database)
cap the service at 600 requests per second, however many cores it has.
:::
:::

:::exercise [easy] The iterative server's timetable
Write `iterative_finish(arrivals, durations)` for an iterative server: clients arrive at the given
sorted times, and each needs the server for its duration. A client starts when it has arrived
*and* the previous client has finished. Return the list of finish times.

```python starter
def iterative_finish(arrivals, durations):
    pass
```

```python tests
assert iterative_finish([0, 1, 2], [1, 1, 1]) == [1, 2, 3]
assert iterative_finish([0, 0, 0], [2, 1, 1]) == [2, 3, 4]
assert iterative_finish([0, 5], [1, 1]) == [1, 6], "the server is idle between 1 and 5"
assert iterative_finish([0, 0.1, 0.2], [5, 0.05, 0.05]) == [5, 5.05, 5.1]
assert iterative_finish([], []) == []
```

:::solution
```python
def iterative_finish(arrivals, durations):
    finish, free_at = [], 0
    for a, d in zip(arrivals, durations):
        start = max(a, free_at)      # wait for the client AND for the server
        free_at = start + d
        finish.append(free_at)
    return finish
```
The `max` is the whole story: if the server is still busy, the client waits; if the server is
idle, it waits for the client. The last test is the slow-client disaster in miniature: two 50 ms
jobs finish after 5 seconds.
:::
:::

:::exercise [medium] A worker pool's response times
Generalise to a pool of `workers` identical workers serving clients first-come first-served: each
arriving client goes to the worker that becomes free earliest. Write
`pool_response_times(arrivals, durations, workers)` returning each client's response time
(finish minus arrival), in arrival order.

```python starter
import heapq

def pool_response_times(arrivals, durations, workers):
    pass
```

```python tests
assert pool_response_times([0, 0, 0], [1, 1, 1], 1) == [1, 2, 3]
assert pool_response_times([0, 0, 0], [1, 1, 1], 3) == [1, 1, 1]
assert pool_response_times([0, 0, 0, 0], [4, 1, 1, 1], 2) == [4, 1, 2, 3]
assert pool_response_times([0, 1, 2], [10, 1, 1], 2) == [10, 1, 1], "the slow job blocks only one worker"
r = pool_response_times([0.0] * 10, [1.0] * 10, 4)
assert r == [1, 1, 1, 1, 2, 2, 2, 2, 3, 3]
```

:::hint
Keep a min-heap of the times at which each worker becomes free, starting with `[0] * workers`.
For each client, pop the earliest free time, compute the start and finish, and push the finish
time back.
:::

:::solution
```python
import heapq

def pool_response_times(arrivals, durations, workers):
    free = [0] * workers                 # min-heap of times each worker becomes free
    result = []
    for a, d in zip(arrivals, durations):
        start = max(a, heapq.heappop(free))
        finish = start + d
        heapq.heappush(free, finish)
        result.append(finish - a)
    return result
```
A heap gives the earliest-free worker in $O(\log c)$ time. With one worker this is exactly the
iterative server. The fourth test shows why pools help: the 10-unit job occupies one worker while
the other serves the short jobs as they arrive. With 2 workers and *two* slow jobs, the short
jobs would wait again, which is why a pool must be sized for the slow requests, not the average.
:::
:::

:::exercise [medium] An upper-casing event loop
`FakeSocket` (given) models a non-blocking connected socket: `recv()` returns the next chunk of
bytes, `b""` once the peer has closed and the chunks are used up, or raises `BlockingIOError` when
nothing is available yet. Write `event_loop(socks, network)` where `network` maps a tick number to a
list of `(socket, data)` deliveries (`data` is `None` for "peer closed"). Each tick, first deliver,
then serve **every** readable open socket once (in the order of `socks`): reply with the upper-case
data, or remove the socket if it is closed. Stop when no sockets are open. Return the list of
`(tick, name, reply)` for every reply sent.

```python starter
from collections import deque

class FakeSocket:
    def __init__(self, name):
        self.name, self.inbox, self.closed_by_peer = name, deque(), False
    def readable(self):
        return bool(self.inbox) or self.closed_by_peer
    def recv(self):
        if self.inbox:
            return self.inbox.popleft()
        if self.closed_by_peer:
            return b""
        raise BlockingIOError

def event_loop(socks, network):
    pass
```

```python tests
a, b = FakeSocket("a"), FakeSocket("b")
net = {0: [(a, b"x"), (b, b"y")], 1: [(a, b"zz")], 2: [(a, None), (b, None)]}
assert event_loop([a, b], net) == [(0, "a", b"X"), (0, "b", b"Y"), (1, "a", b"ZZ")]

a, b = FakeSocket("a"), FakeSocket("b")
net = {0: [(a, b"one"), (a, b"two")], 1: [(b, None)], 3: [(a, None)]}
assert event_loop([a, b], net) == [(0, "a", b"ONE"), (1, "a", b"TWO")], \
    "one chunk per socket per tick"
```

:::hint
Loop `tick = 0, 1, 2, ...` while the open list is non-empty. After delivering, build the list of
readable sockets *first*, then serve them; do not remove from a list while iterating over it.
:::

:::solution
```python
from collections import deque

class FakeSocket:
    def __init__(self, name):
        self.name, self.inbox, self.closed_by_peer = name, deque(), False
    def readable(self):
        return bool(self.inbox) or self.closed_by_peer
    def recv(self):
        if self.inbox:
            return self.inbox.popleft()
        if self.closed_by_peer:
            return b""
        raise BlockingIOError

def event_loop(socks, network):
    open_socks = list(socks)
    replies, tick = [], 0
    while open_socks:
        for sock, data in network.get(tick, []):
            if data is None:
                sock.closed_by_peer = True
            else:
                sock.inbox.append(data)
        ready = [s for s in open_socks if s.readable()]   # select()
        for sock in ready:
            data = sock.recv()                            # cannot block: it is ready
            if data:
                replies.append((tick, sock.name, data.upper()))
            else:
                open_socks.remove(sock)
        tick += 1
    return replies
```
Taking the readiness snapshot first mirrors `select`, which returns a list you then work through.
Serving one chunk per socket per tick is the round-robin fairness from the worked example, so in
the second test `TWO` waits until tick 1. Because we only call `recv` on ready sockets,
`BlockingIOError` never happens, exactly as in a correct real event loop.
:::
:::

:::exercise [hard] A chat hub with slow-consumer protection
Write a sans-I/O class `ChatHub` (no sockets, as in net-250's sans-I/O style). Clients are
identified by names.

* `connect(name)` adds a client with an empty input buffer and an empty pending-output count.
* `feed(name, data)` takes bytes from that client. Complete lines end in `\n`; each complete line
  `text` is broadcast as `name: text\n` to every **other** connected client. Partial lines are
  buffered. It returns a dict mapping each recipient to the bytes to send it (omit clients with
  nothing to send).
* Each recipient's unsent bytes are counted in `pending[name]`. `sent(name, n)` reports that `n`
  bytes were delivered, reducing the count.
* If adding a message would make a client's pending count exceed `max_pending`, that client is a
  **slow consumer**: disconnect it (remove it, add its name to the list `dropped`) instead of
  queueing more.

```python starter
class ChatHub:
    def __init__(self, max_pending=100):
        self.max_pending = max_pending
        self.buffers = {}
        self.pending = {}
        self.dropped = []

    def connect(self, name):
        pass

    def feed(self, name, data):
        pass

    def sent(self, name, n):
        pass
```

```python tests
hub = ChatHub(max_pending=40)
for n in ("ann", "bob", "cy"):
    hub.connect(n)
assert hub.feed("ann", b"hel") == {}
out = hub.feed("ann", b"lo\nhow")
assert out == {"bob": b"ann: hello\n", "cy": b"ann: hello\n"}, out
assert hub.pending["bob"] == 11
out = hub.feed("bob", b"hi ann\n")
assert out == {"ann": b"bob: hi ann\n", "cy": b"bob: hi ann\n"}
hub.sent("bob", 11)
assert hub.pending["bob"] == 0
# cy never reads: 11 + 12 pending; this 20-byte message would exceed 40
out = hub.feed("ann", b" are you\n")
assert out == {"bob": b"ann: how are you\n", "cy": b"ann: how are you\n"}
out = hub.feed("bob", b"fine, thanks\n")
assert "cy" not in out and hub.dropped == ["cy"], (out, hub.dropped)
assert "cy" not in hub.pending
assert hub.feed("ann", b"bye\n") == {"bob": b"ann: bye\n"}
```

:::hint
In `feed`, append to the sender's buffer, then loop while `b"\n"` is in it, splitting off one line
at a time. For each line, build the message once, then for each *other* client check
`pending + len(message) > max_pending`. Collect slow consumers in a list and remove them after the
loop over recipients, so you never change a dict while iterating over it.
:::

:::solution
```python
class ChatHub:
    def __init__(self, max_pending=100):
        self.max_pending = max_pending
        self.buffers = {}
        self.pending = {}
        self.dropped = []

    def connect(self, name):
        self.buffers[name] = b""
        self.pending[name] = 0

    def disconnect(self, name):
        self.buffers.pop(name, None)
        self.pending.pop(name, None)

    def feed(self, name, data):
        out = {}
        self.buffers[name] += data
        while b"\n" in self.buffers[name]:
            line, self.buffers[name] = self.buffers[name].split(b"\n", 1)
            message = name.encode() + b": " + line + b"\n"
            slow = []
            for other in self.pending:
                if other == name:
                    continue
                if self.pending[other] + len(message) > self.max_pending:
                    slow.append(other)
                    continue
                self.pending[other] += len(message)
                out[other] = out.get(other, b"") + message
            for other in slow:
                self.disconnect(other)
                self.dropped.append(other)
                out.pop(other, None)
        return out

    def sent(self, name, n):
        if name in self.pending:
            self.pending[name] -= n
```
Why this matters: a broadcast server is only as fast as its slowest reader. If one client stops
reading, its unsent messages pile up in the server's memory, and with thousands of clients that
eventually kills the server. Bounding each client's pending output and disconnecting those who fall
too far behind is the standard policy (IRC servers call it "SendQ exceeded"). The other choice,
blocking the sender until the slow reader catches up, would let one stalled phone freeze the whole
room. Note that the slow client's undelivered output is discarded with it.
:::
:::

:::exercise [hard] Counting lost updates
Generalise the race-condition model. Each of `k` threads runs the steps `load`, `add`, `store` on a
shared counter that starts at 0. Write `final_values(k)` that tries **every** interleaving (keeping
each thread's own steps in order) and returns a dict mapping each possible final value to the number
of interleavings producing it. Then write `final_values_locked(k)` for the case where each thread's
three steps form a critical section (no other thread may run between a thread's `load` and its
`store`).

```python starter
def final_values(k):
    pass

def final_values_locked(k):
    pass
```

```python tests
assert final_values(1) == {1: 1}
assert final_values(2) == {1: 18, 2: 2}
r3 = final_values(3)
assert sum(r3.values()) == 1680, "9! / (3! 3! 3!) interleavings"
assert set(r3) == {1, 2, 3}
assert r3[3] == 6, "only the 3! fully serial orders are correct"
assert final_values_locked(3) == {3: 6}
```

:::hint
Write a recursive function `explore(pcs, count, regs)` where `pcs[t]` is how many steps thread `t`
has done. At each call, try every thread that has steps left: perform its next step on copies of
the state and recurse. When every thread has done 3 steps, record `count`. For the locked version,
treat a thread's three steps as one indivisible step.
:::

:::solution
```python
def final_values(k):
    results = {}

    def explore(pcs, count, regs):
        if all(pc == 3 for pc in pcs):
            results[count] = results.get(count, 0) + 1
            return
        for t in range(k):
            if pcs[t] == 3:
                continue
            new_pcs, new_regs, new_count = list(pcs), list(regs), count
            step = pcs[t]
            if step == 0:
                new_regs[t] = count          # load
            elif step == 1:
                new_regs[t] += 1             # add
            else:
                new_count = new_regs[t]      # store
            new_pcs[t] += 1
            explore(new_pcs, new_count, new_regs)

    explore([0] * k, 0, [0] * k)
    return results

def final_values_locked(k):
    results = {}

    def explore(done, count):
        if all(done):
            results[count] = results.get(count, 0) + 1
            return
        for t in range(k):
            if not done[t]:
                new_done = list(done)
                new_done[t] = True
                explore(new_done, count + 1)   # load, add, store with no interruption

    explore([False] * k, 0)
    return results
```
Exhaustive exploration is how **model checkers** find concurrency bugs: rather than hoping a test
hits the bad timing, they try every schedule. With two threads, 18 of the 20 interleavings lose an
update. With three, only the 6 serial orders out of 1,680 give the right answer. The locked version
has only $k!$ schedules and every one of them gives $k$. Real thread schedulers pick interleavings
unpredictably, so a race that appears in one run in a million is still a bug.
:::
:::

:::summary
- An **iterative** server makes every client wait for the slowest one; a **concurrent** server makes progress on many connections at once. **Little's law**, $L = \lambda W$, says how many requests or connections are in flight.
- The four designs are a **process per connection**, a **thread per connection**, a bounded **thread pool**, and **event-driven** (one thread, readiness notification); production servers are often hybrids, one event loop per core.
- **Non-blocking sockets** never wait; **select**, **poll**, **epoll** and **kqueue** report which sockets are ready. epoll and kqueue scale with the number of *ready* sockets, which solved the C10K problem.
- In an event loop, one blocking call stalls every client; serve ready sockets in bounded slices for fairness, and buffer partial sends.
- Waiting time grows like $S/(1-\rho)$ as utilisation $\rho$ nears 1. Leave headroom, bound every queue, use timeouts, and shed load rather than queue it forever.
- Shared state under threads needs **locks** around short **critical sections**; never do slow I/O while holding a lock. Event loops remove most races, but not across waits.
:::
