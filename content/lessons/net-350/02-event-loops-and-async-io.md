---
title: "Event loops and async I/O"
minutes: 90
objectives:
  - "Explain how an event loop runs callbacks, timers and I/O readiness on one thread"
  - "Explain how generators and coroutines let a function pause and resume, and what `await` really does"
  - "Build a small working event loop with futures, tasks, sleep and streams"
  - "Write concurrent network code with Python's asyncio, including gather, timeouts and backpressure"
  - "Recognise and fix the classic async bugs: blocking the loop, forgetting await, unbounded concurrency"
---

Node.js serves web traffic for some of the busiest sites on the internet, and for most of its life
it ran your JavaScript on a single thread. Redis answers millions of requests per second on one
thread. How can one thread serve thousands of connections when, in the last lesson, a single slow
client froze the iterative server? The answer is the **event loop**: a small, tireless piece of
code that never waits for any one thing, but keeps asking "what is ready now?" In this lesson you
will build one from scratch, about fifty lines long, then use it to run real `async`/`await`
code, and finally meet Python's own `asyncio`, which works the same way at full scale.

:::note Why we build our own loop
The browser that runs this page already has an event loop of its own, so the runnable examples
here use a small loop that you will write, with a **virtual clock**: when nothing is ready, the
clock jumps straight to the next timer. A program that "sleeps" for ten seconds therefore finishes
instantly and prints the same times on every run. Real `asyncio` programs are shown in plain boxes
with their output, to run on your own computer.
:::

## The loop at the heart

An **event loop** is a loop that repeatedly takes the next piece of work that is ready and runs
it. The pieces of work are small functions called **callbacks**. The loop keeps:

* a **ready queue** of callbacks to run as soon as possible (first in, first out);
* a **timer heap** of callbacks to run at a given time, ordered by that time;
* in a real loop, a **selector** (epoll, kqueue) that turns "socket 7 is readable" into a callback
  on the ready queue.

Each turn of the loop runs the ready callbacks. When there are none, a real loop sleeps in
`epoll_wait` until the next timer is due or a socket becomes ready; ours simply moves its virtual
clock to the next timer. A callback must return quickly, because while it runs, nothing else can.

```python run
import heapq
from collections import deque

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1                              # breaks ties: same time -> registration order
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:                     # nothing to do now: jump to the next timer
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()
log = lambda msg: print(f"t={loop.now:4.1f}  {msg}")
loop.call_later(2.0, lambda: log("timer A (2 s)"))
loop.call_later(0.5, lambda: log("timer B (0.5 s)"))
loop.call_soon(lambda: log("soon 1"))
loop.call_soon(lambda: log("soon 2"))
loop.call_later(0.5, lambda: log("timer C (0.5 s, registered after B)"))
loop.run()
print("loop finished at t =", loop.now)
```

The ready callbacks run first, in order; then the timers fire in time order, with ties broken by
the order of registration. The whole program "took" two seconds of virtual time and no real time.

### Callbacks get tangled

Callbacks are enough to write any server, and early Node.js code was written this way. But a
sequence of steps that each wait turns into callbacks nested inside callbacks. Here is a client that
connects, sends a request and waits for a reply, with each step modelled as a timer:

```python run
import heapq
from collections import deque

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

def connect(host, on_done):      loop.call_later(0.1, lambda: on_done(f"conn:{host}"))
def send(conn, data, on_done):   loop.call_later(0.05, lambda: on_done(len(data)))
def receive(conn, on_done):      loop.call_later(0.1, lambda: on_done(b"200 OK"))

def fetch(host):
    def after_connect(conn):
        def after_send(n):
            def after_receive(reply):
                print(f"t={loop.now:.2f} {host}: {reply!r} ({n} bytes sent)")
            receive(conn, after_receive)
        send(conn, b"GET / HTTP/1.1\r\n\r\n", after_send)
    connect(host, after_connect)

fetch("alpha.example")
fetch("beta.example")             # runs concurrently with the first fetch
loop.run()
```

It works, and the two fetches overlap (both finish at 0.25 s, not 0.5 s), but the code reads inside
out, local variables must be threaded through closures, and handling an error at any step means
another callback at every level. Programmers call this **callback hell**. What we want is to write
the steps one after another, as in blocking code, but have the function *pause* at each wait and
give the thread back to the loop. Python has had pausable functions since 2001.

## Pausable functions: generators

A function that contains `yield` is a **generator function**. Calling it does not run its body; it
returns a **generator** object. Each call to `next(g)` runs the body until the next `yield`, hands
the yielded value out, and *freezes* the function, local variables and all, until the next `next`.

```python run
def counter(name, n):
    print(f"  {name} starting")
    for i in range(n):
        yield f"{name}{i}"          # pause here and hand a value out
    print(f"  {name} finished")

g = counter("x", 2)
print("created:", g)
print("next ->", next(g))
print("next ->", next(g))
try:
    next(g)
except StopIteration:
    print("StopIteration: the generator has returned")
```

A function that can pause is exactly what an event loop needs. If each task yields whenever it would
have to wait, a scheduler can switch to another task. This scheduler runs generators round-robin,
one step each:

```python run
from collections import deque

def task(name, steps):
    for i in range(steps):
        print(f"{name} step {i}")
        yield                       # "I would block here: run someone else"

def run_all(tasks):
    queue = deque(tasks)
    while queue:
        t = queue.popleft()
        try:
            next(t)                 # run t until its next yield
            queue.append(t)         # not finished: back of the queue
        except StopIteration:
            pass                    # finished: drop it

run_all([task("A", 3), task("B", 1), task("C", 2)])
```

This is **cooperative multitasking**: tasks switch only where they choose to yield. Compare it with
threads, which the operating system can interrupt anywhere (**preemptive multitasking**). Cooperation
is why event-loop code has so few race conditions, and also why one task that never yields freezes
everything.

## async and await

Python 3.5 made pausable functions a language feature. A function defined with **`async def`** is a
**coroutine function**; calling it returns a **coroutine** object, which, like a generator, does
nothing until something drives it. Inside it, **`await x`** pauses the coroutine until `x` is
finished and gives back `x`'s result.

What does `await` actually do? It asks `x` for its `__await__` method, which is a generator, and
runs it inside the coroutine. If that generator yields a value, the value travels all the way up
and out of the coroutine's `send` call, to whoever is driving it: the event loop. So a whole stack
of coroutines awaiting each other pauses as one, and the loop sees only the object yielded at the
very bottom. Let's drive a coroutine by hand to see this:

```python run
class Waiter:
    def __await__(self):
        reply = yield "please wake me when the data arrives"   # goes out to the driver
        return reply                                          # becomes the value of await

async def inner():
    data = await Waiter()
    return data.upper()

async def outer():
    result = await inner()
    return f"outer got {result!r}"

coro = outer()
print("calling outer() gave:", coro)
request = coro.send(None)            # start it; it runs until the bottom-most yield
print("the coroutine is paused and asked:", request)
try:
    coro.send(b"hello")              # resume it with a value
except StopIteration as stop:
    print("finished with:", stop.value)
```

Three facts to take away:

1. Calling an `async def` function does **not** run it. It only makes a coroutine.
2. `await` can only be used inside an `async def` function, and it passes "pause" requests up to the
   driver and results back down.
3. The driver, the event loop, decides when each paused coroutine resumes.

### Futures and tasks

Two objects connect coroutines to the loop.

* A **future** is a box for a result that is not ready yet. Something will later call
  `set_result(value)` on it. Awaiting an unfinished future pauses the coroutine until then.
* A **task** wraps a coroutine and drives it: it calls `send`, and when the coroutine yields a
  future, the task asks to be resumed (put back on the ready queue) when that future is done. A task
  is itself a future, completed with the coroutine's return value, so one task can await another.

With these, `sleep(d)` is three lines: make a future, set a timer that completes it, await it.
Here is the complete mini event loop. Read it carefully; the rest of the lesson uses it.

```python run
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self                     # park the task until this future is done
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)     # run until the coroutine awaits a future
        except StopIteration as stop:
            self.set_result(stop.value)    # the coroutine returned: the task is done
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

def spawn(coro):
    return Task(coro)

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

# ---- using it ----
async def download(name, seconds):
    print(f"t={loop.now:.1f}  start {name}")
    await sleep(seconds)                  # pretend to wait for the network
    print(f"t={loop.now:.1f}  done  {name}")
    return f"{name}: {seconds} s"

async def main():
    tasks = [spawn(download(n, s)) for n, s in [("page", 2), ("logo", 1), ("video", 3)]]
    results = [await t for t in tasks]    # wait for each task in turn
    print(f"t={loop.now:.1f}  all done:", results)

spawn(main())
loop.run()
```

The three downloads overlap, so the total is 3 s (the longest), not 6 s (the sum). Read the output
against the code: `main` spawns three tasks, which each run until their `sleep`, then `main` awaits
the first task, and the loop jumps from timer to timer. This is the whole of `asyncio`'s core idea.
The real thing adds sockets (readiness callbacks from a selector), error handling, cancellation and
a great deal of optimisation, but no new magic.

## Streams: an async server in the browser

To serve clients we need something to `await` on: a stream that a coroutine can read a line from,
pausing if the line has not arrived. Our `Stream` below is one direction of a connection. Writing at
one end delivers the bytes to the other end after a network latency (a timer); a reader waiting for
a line parks on a future that the delivery completes. This is how `asyncio.StreamReader` works too,
except that its bytes come from a real socket when the selector says it is readable.

:::example An echo server with concurrent clients
**Problem.** Write an async upper-casing echo server on the mini loop, with a separate coroutine for
each client, and show that three clients with 0.1 s of one-way network latency are served
concurrently.

**Plan.** (1) A `Stream` class with `write`, `close` and `async readline`. (2) A helper that makes a
connection, two streams, and starts the server's handler for it. (3) A handler that loops: read a
line, write it back in capitals, until end of stream. (4) Clients that each send two lines and read
two replies, then measure the finishing times.

**Solution.**

```python run
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

def spawn(coro):
    return Task(coro)

class Stream:
    """One direction of a connection, with a one-way network latency."""
    def __init__(self, latency):
        self.buf, self.eof, self.waiter, self.latency = b"", False, None, latency
    def _arrive(self, data):
        if data is None:
            self.eof = True
        else:
            self.buf += data
        if self.waiter:                      # wake a reader that is waiting
            w, self.waiter = self.waiter, None
            w.set_result(None)
    def write(self, data):
        loop.call_later(self.latency, lambda: self._arrive(data))
    def close(self):
        loop.call_later(self.latency, lambda: self._arrive(None))
    async def readline(self):
        while b"\n" not in self.buf and not self.eof:
            self.waiter = Future()
            await self.waiter                # pause until more bytes arrive
        if b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            return line + b"\n"
        line, self.buf = self.buf, b""       # end of stream: whatever is left (maybe b"")
        return line

def connect(handler, latency):
    """Open a connection; the server side runs handler(reader, writer) as its own task."""
    up, down = Stream(latency), Stream(latency)
    spawn(handler(up, down))                 # server reads 'up', writes 'down'
    return down, up                          # client reads 'down', writes 'up'

# ---- the server: written exactly like blocking code ----
async def handle(reader, writer):
    while line := await reader.readline():
        writer.write(line.upper())
    writer.close()

# ---- clients ----
async def client(name):
    reader, writer = connect(handle, latency=0.1)
    replies = []
    for word in ("hello", "bye"):
        writer.write(f"{word} from {name}\n".encode())
        replies.append(await reader.readline())
    writer.close()
    print(f"t={loop.now:.1f}  {name} got {replies}")

for name in ("ana", "ben", "cai"):
    spawn(client(name))
loop.run()
```

**Check.** Each request-reply exchange is one round trip, 0.2 s, and each client does two, so each
finishes at 0.4 s. An iterative server would have finished the third client at 1.2 s. The handler
contains no callbacks and no explicit state machine: the coroutine *is* the state machine, and
Python keeps its local variables while it is paused.
:::

## Real asyncio

Python's standard **asyncio** library provides a production event loop with the same structure:
`asyncio.run(main())` creates a loop and runs `main` as the first task, `asyncio.create_task`
spawns a task, `asyncio.sleep` is our `sleep`, and `asyncio.start_server` accepts connections and
runs a handler coroutine for each one with a `StreamReader` and a `StreamWriter`. The echo server
above becomes:

```python
# async_echo_server.py
import asyncio

async def handle(reader, writer):
    peer = writer.get_extra_info("peername")
    while line := await reader.readline():
        writer.write(line.upper())
        await writer.drain()                 # backpressure: wait if the client reads slowly
    writer.close()
    await writer.wait_closed()

async def main():
    server = await asyncio.start_server(handle, "127.0.0.1", 8888)
    print("serving on", server.sockets[0].getsockname())
    async with server:
        await server.serve_forever()

asyncio.run(main())
```

And a client that opens 500 connections at once and waits for all the replies, using
`asyncio.gather`, which runs several awaitables concurrently and returns their results in order:

```python
# async_load.py
import asyncio, time

async def one_client(i):
    reader, writer = await asyncio.open_connection("127.0.0.1", 8888)
    writer.write(f"hello {i}\n".encode())
    await writer.drain()
    reply = await reader.readline()
    writer.close()
    await writer.wait_closed()
    return reply

async def main():
    start = time.perf_counter()
    replies = await asyncio.gather(*(one_client(i) for i in range(500)))
    print(len(replies), "replies in", round(time.perf_counter() - start, 2), "s")
    print(replies[0], replies[-1])

asyncio.run(main())
```

```text
$ python async_echo_server.py              $ python async_load.py
serving on ('127.0.0.1', 8888)             500 replies in 0.21 s
                                           b'HELLO 0\n' b'HELLO 499\n'
```

(The time is from one laptop; yours will differ.) One thread on each side handled 500 simultaneous
connections. The table maps our model to the real library:

| Mini loop | asyncio | Notes |
|---|---|---|
| `Loop.run` | `asyncio.run(main())` | real loop also waits on a selector for socket readiness |
| `spawn(coro)` | `asyncio.create_task(coro)` | keep a reference to the task, or it may be garbage-collected |
| `sleep(d)` | `await asyncio.sleep(d)` | |
| `Future` | `asyncio.Future` | rarely created by hand |
| `[await t for t in tasks]` | `await asyncio.gather(*aws)` | results in order; first error is raised |
| `Stream.readline` | `await reader.readline()`, `readexactly(n)` | |
| `Stream.write` | `writer.write(b)` then `await writer.drain()` | `drain` waits while the send buffer is too full |

Four more tools are used constantly in network code:

* **Timeouts.** `await asyncio.wait_for(reader.readline(), timeout=30)` raises `TimeoutError` if
  no line arrives in 30 s, and **cancels** the inner operation. Since Python 3.11,
  `async with asyncio.timeout(30):` does the same for a whole block. Every network wait in a server
  should have one.
* **Cancellation.** `task.cancel()` makes the task's current `await` raise `asyncio.CancelledError`
  inside the coroutine, so `try`/`finally` blocks run and can close connections. Do not swallow
  `CancelledError` with a bare `except`.
* **Bounded concurrency.** `asyncio.Semaphore(100)` used as `async with sem:` lets at most 100
  tasks into a section at once, for example to limit simultaneous requests to a database.
* **Structured concurrency.** `async with asyncio.TaskGroup() as tg:` (Python 3.11) starts tasks
  with `tg.create_task(...)` and does not leave the block until all have finished; if one fails, the
  others are cancelled. Tasks can no longer be forgotten and leak.

## Pitfalls: blocking, forgetting await, and backpressure

Async code fails in characteristic ways. All of them come from the cooperative design.

**Blocking the loop.** A coroutine that does slow work without awaiting holds the only thread.
`time.sleep(1)` instead of `await asyncio.sleep(1)`, a blocking HTTP library such as `requests`, a
synchronous database driver, or a long computation: each one stops *every* connection. In asyncio,
hand blocking work to a thread or process with `await asyncio.to_thread(fn, ...)` or
`loop.run_in_executor(...)`, and use async libraries for network calls. Running with
`asyncio.run(main(), debug=True)` logs any callback that takes longer than 100 ms.

:::example Measuring the damage of one blocking call
**Problem.** A server has a heartbeat task that should run every 0.1 s (think of it as any client
being served). Another request handler performs 0.5 s of work. Measure how late the heartbeats are
when the work blocks the loop, and when it is moved off the loop.

**Plan.** Model "blocking work" as advancing the loop's clock *without yielding*: time passes, but
no other task can run. Model "offloaded work" as awaiting a 0.5 s sleep, which is what awaiting a
thread pool looks like from the loop's point of view. Record each heartbeat's lateness.

**Solution.**

```python run
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

async def heartbeat(lateness):
    for i in range(10):
        due = (i + 1) * 0.1
        await sleep(due - loop.now)            # aim for 0.1, 0.2, 0.3, ...
        lateness.append(round(loop.now - due, 3))

async def handler(blocking):
    await sleep(0.25)                          # a request arrives at 0.25 s
    if blocking:
        loop.now += 0.5                        # like time.sleep(0.5) or a big computation
    else:
        await sleep(0.5)                       # like await asyncio.to_thread(work)

for blocking in (True, False):
    loop = Loop()
    lateness = []
    Task(heartbeat(lateness))
    Task(handler(blocking))
    loop.run()
    print("blocking " if blocking else "offloaded", "lateness of each beat (s):", lateness)
```

**Check.** With the blocking handler, the heartbeat due at 0.3 s cannot run until the work ends at
0.75 s: 0.45 s late. Worse, the beats due at 0.4 and up to 0.7 are all late too, because they were
waiting behind the same blocked thread; then it recovers. With the work offloaded, every beat is
exactly on time. One blocking call of half a second added up to 0.45 s of latency to *every other
connection* on the server.
:::

**Forgetting `await`.** Calling a coroutine function without awaiting it creates a coroutine and
throws it away: nothing runs. Python warns `RuntimeWarning: coroutine '...' was never awaited`, but
only when the object is garbage-collected, and the bug is easy to miss:

```python run
import warnings
warnings.simplefilter("ignore")      # hide the RuntimeWarning so we can look at the object

async def save(record):
    print("saving", record)          # never printed below
    return True

result = save("alice")               # BUG: missing await
print("result is", result)
print("is it True?", result is True)
result.close()                       # tidy up the never-run coroutine
```

A coroutine object is truthy, so `if save(x):` silently "succeeds". Linters and type checkers catch
most of these; read the warning when you see it.

**Unbounded concurrency.** Because tasks are cheap, it is tempting to `gather` a million of them.
Each one that opens a connection uses a file descriptor and a socket buffer, and the server at the
other end sees a flood. Bound concurrency with a semaphore or a fixed set of worker tasks reading
from an `asyncio.Queue`.

**Ignoring backpressure.** `writer.write` never blocks: it appends to a buffer. A server that
writes to a client who does not read will buffer without limit. `await writer.drain()` pauses the
writing coroutine while the buffer is above a **high-water mark** (64 KiB by default) and resumes
it when the buffer has drained below the low-water mark. Always `drain` after writing in a loop.

**Races across awaits.** Between two `await`s a task runs alone, but *at* an `await` anything can
happen. Code like `if room not in rooms: await load(room); rooms[room] = ...` can run twice for
the same room if two tasks interleave at the `await`. Check again after awaiting, or use an
`asyncio.Lock`.

:::warning Common mistakes
1. **Blocking calls in async code**: `time.sleep`, `requests.get`, synchronous file or database
   access, or heavy CPU work. Use the async version or `asyncio.to_thread`.
2. **Forgetting `await`**: the coroutine never runs, and a coroutine object is truthy.
3. **Calling `asyncio.run` inside a running loop** (for example in a Jupyter notebook, which already
   runs one): use `await main()` directly there.
4. **Not keeping a reference to a task** created with `create_task`: the loop holds only a weak
   reference, so an unreferenced task can disappear mid-flight. Keep it, or use a `TaskGroup`.
5. **Swallowing `CancelledError`** with a bare `except:` or `except BaseException:`, which makes
   timeouts and shutdown hang.
6. **Writing without `drain`**, so memory grows with every slow client.
7. **Thinking async makes code faster.** It makes *waiting* cheap. CPU-bound work is no faster on
   an event loop, and it blocks everyone else.
:::

:::quiz Quick check
- q: "What does `x = fetch()` do if `fetch` is defined with `async def`?"
  options: ["Runs `fetch` to completion and stores its result", "Runs `fetch` until its first `await`", "Creates a coroutine object without running any of `fetch`'s body", "Raises a `SyntaxError`"]
  answer: C
  solution: |
    1. Calling a coroutine function only creates a coroutine object, just as calling a generator function creates a generator.
    2. None of the body runs until something drives it: `await fetch()`, `create_task(fetch())` or `asyncio.run(fetch())`.
    3. So A and B are wrong, and D is wrong because the call is legal anywhere; it is `await` that is only allowed inside `async def`.
- q: "Three tasks each `await asyncio.sleep(2)` and are started together with `asyncio.gather`. Roughly how long does the gather take?"
  options: ["2 s", "6 s", "0 s", "It depends on the number of CPU cores"]
  answer: A
  solution: |
    1. `gather` runs the three coroutines concurrently on the event loop.
    2. Each one pauses in `sleep`, so all three sleeps overlap in time.
    3. The gather finishes when the last finishes: about 2 s. B would be sequential awaits; C ignores the sleeps; D is wrong because waiting uses no CPU and one thread suffices.
- q: "Which of these block the whole asyncio event loop when called inside a coroutine? Select all that apply."
  type: multi
  options: ["`time.sleep(1)`", "`await asyncio.sleep(1)`", "A loop computing a million SHA-256 hashes", "`requests.get(url)` (a synchronous HTTP library)"]
  answer: [A, C, D]
  solution: |
    1. `time.sleep` blocks the thread, and the loop has only one thread (A blocks).
    2. `await asyncio.sleep(1)` pauses only this coroutine and returns control to the loop (B does not block).
    3. A long computation never yields to the loop (C blocks).
    4. `requests.get` performs blocking socket calls (D blocks). Use an async HTTP client or `asyncio.to_thread`.
- q: "What does `await writer.drain()` do?"
  options: ["Closes the connection", "Waits until the peer has read every byte", "Pauses the coroutine while the outgoing buffer is above its high-water mark", "Discards unsent data"]
  answer: C
  solution: |
    1. `writer.write` only appends to an in-memory buffer and never blocks.
    2. `drain` provides **backpressure**: if the buffer has grown past the high-water mark, the coroutine waits until it drains below the low-water mark.
    3. It does not wait for the peer to read everything (B) and does not close (A) or discard (D) anything.
:::

## Exercises

:::exercise [easy] Timer order
Callbacks are registered at time 0 with `call_later(delay, name)` in the order given. Write
`firing_order(calls)`, where `calls` is a list of `(delay, name)` pairs, returning the names in the
order the timers fire: by time, with ties in registration order. Use a heap, as the loop does.

```python starter
import heapq

def firing_order(calls):
    pass
```

```python tests
assert firing_order([(2, "a"), (1, "b"), (3, "c")]) == ["b", "a", "c"]
assert firing_order([(1, "x"), (1, "y"), (0.5, "z"), (1, "w")]) == ["z", "x", "y", "w"]
assert firing_order([]) == []
assert firing_order([(0, "now"), (0, "also now")]) == ["now", "also now"]
```

:::solution
```python
import heapq

def firing_order(calls):
    heap = []
    for seq, (delay, name) in enumerate(calls):
        heapq.heappush(heap, (delay, seq, name))
    return [heapq.heappop(heap)[2] for _ in range(len(heap))]
```
The heap orders tuples by their first element, then the second. Putting the registration number
`seq` second makes ties come out in registration order, and it also means Python never has to
compare two names (or, in the real loop, two functions, which cannot be compared at all).
:::
:::

:::exercise [easy] A round-robin scheduler
Write `round_robin(gens)` that runs a list of generators cooperatively: take the first generator,
get its next value, record it, and put the generator at the back of the queue; drop generators that
are finished. Return the list of all values in the order they were produced.

```python starter
from collections import deque

def round_robin(gens):
    pass
```

```python tests
def count(name, n):
    for i in range(n):
        yield f"{name}{i}"

assert round_robin([count("a", 3), count("b", 1), count("c", 2)]) == \
    ["a0", "b0", "c0", "a1", "c1", "a2"]
assert round_robin([]) == []
assert round_robin([count("x", 0), count("y", 2)]) == ["y0", "y1"]
```

:::solution
```python
from collections import deque

def round_robin(gens):
    queue, out = deque(gens), []
    while queue:
        g = queue.popleft()
        try:
            out.append(next(g))
        except StopIteration:
            continue                 # finished: do not put it back
        queue.append(g)
    return out
```
This is cooperative multitasking in a dozen lines. The generator `count("x", 0)` raises
`StopIteration` on its very first `next` and simply disappears. A real event loop differs only in
*when* it puts a task back: not immediately, but when the thing it is waiting for is ready.
:::
:::

:::exercise [medium] The first to finish
Sometimes you start the same request on two servers and use whichever answers first (a **hedged
request**). Using the mini loop given in the starter, write `async def first(*coros)` that runs all
the coroutines as tasks and returns `(index, result)` for the one that finishes first (the lowest
index wins a tie). The others may keep running in the background.

```python starter
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

async def first(*coros):
    pass
```

```python tests
async def server(name, delay):
    await sleep(delay)
    return name

out = {}
async def main():
    out["r"] = await first(server("slow", 0.3), server("fast", 0.1), server("mid", 0.2))
    out["t"] = loop.now
Task(main()); loop.run()
assert out["r"] == (1, "fast"), out
assert abs(out["t"] - 0.1) < 1e-9, "should return as soon as the first finishes"

loop = Loop()
async def main2():
    out["r2"] = await first(server("a", 0.2), server("b", 0.2))
Task(main2()); loop.run()
assert out["r2"] == (0, "a")
```

:::hint
Create one `Future` called `winner`. Make a task for each coroutine and add a callback to each
task's `callbacks` list. Each callback checks `if not winner.done:` and sets the winner's result to
`(index, task.result)`. Watch out for the classic closure bug: a `lambda` in a loop sees the loop
variable's *final* value unless you bind it, for example with a default argument `i=i`.
:::

:::solution
```python
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

async def first(*coros):
    winner = Future()
    for i, coro in enumerate(coros):
        task = Task(coro)
        def on_done(i=i, task=task):
            if not winner.done:
                winner.set_result((i, task.result))
        task.callbacks.append(on_done)
    return await winner
```
The key idea is that a future can be completed
by whoever gets there first, and later attempts are ignored. Tasks are created in index order and
timers with equal times fire in registration order, so the lowest index wins a tie. asyncio offers
this as `asyncio.wait(tasks, return_when=FIRST_COMPLETED)`; production code would also *cancel* the
losers so that they stop using resources.
:::
:::

:::exercise [medium] A line server on streams
Using the mini loop and `Stream`/`connect` from the worked example (given in the starter), write the
server coroutine `async def handle(reader, writer)` for a tiny calculator protocol: each request is a
line `ADD a b` or `MUL a b` with integers, and the reply is the result followed by `\n`; any other
line gets `ERR\n`. When the client closes, close the writer.

```python starter
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

class Stream:
    def __init__(self, latency):
        self.buf, self.eof, self.waiter, self.latency = b"", False, None, latency
    def _arrive(self, data):
        if data is None:
            self.eof = True
        else:
            self.buf += data
        if self.waiter:
            w, self.waiter = self.waiter, None
            w.set_result(None)
    def write(self, data):
        loop.call_later(self.latency, lambda: self._arrive(data))
    def close(self):
        loop.call_later(self.latency, lambda: self._arrive(None))
    async def readline(self):
        while b"\n" not in self.buf and not self.eof:
            self.waiter = Future()
            await self.waiter
        if b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            return line + b"\n"
        line, self.buf = self.buf, b""
        return line

def connect(handler, latency):
    up, down = Stream(latency), Stream(latency)
    Task(handler(up, down))
    return down, up

async def handle(reader, writer):
    pass
```

```python tests
results = {}
async def client(name, lines):
    reader, writer = connect(handle, latency=0.05)
    got = []
    for line in lines:
        writer.write(line)
        got.append(await reader.readline())
    writer.close()
    results[name] = (got, round(loop.now, 3))

Task(client("p", [b"ADD 2 3\n", b"MUL 4 5\n"]))
Task(client("q", [b"MUL -3 7\n", b"SUB 1 1\n", b"ADD x 1\n"]))
loop.run()
assert results["p"] == ([b"5\n", b"20\n"], 0.2), results
assert results["q"] == ([b"-21\n", b"ERR\n", b"ERR\n"], 0.3), results
```

:::hint
Loop `while line := await reader.readline():`. Split the decoded, stripped line into parts; check
that there are three parts and the operation is known; convert with `int(...)` inside a `try` so
that `x` gives `ERR` instead of crashing the server.
:::

:::solution
```python
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

class Stream:
    def __init__(self, latency):
        self.buf, self.eof, self.waiter, self.latency = b"", False, None, latency
    def _arrive(self, data):
        if data is None:
            self.eof = True
        else:
            self.buf += data
        if self.waiter:
            w, self.waiter = self.waiter, None
            w.set_result(None)
    def write(self, data):
        loop.call_later(self.latency, lambda: self._arrive(data))
    def close(self):
        loop.call_later(self.latency, lambda: self._arrive(None))
    async def readline(self):
        while b"\n" not in self.buf and not self.eof:
            self.waiter = Future()
            await self.waiter
        if b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            return line + b"\n"
        line, self.buf = self.buf, b""
        return line

def connect(handler, latency):
    up, down = Stream(latency), Stream(latency)
    Task(handler(up, down))
    return down, up

async def handle(reader, writer):
    while line := await reader.readline():
        parts = line.decode().split()
        reply = b"ERR\n"
        if len(parts) == 3 and parts[0] in ("ADD", "MUL"):
            try:
                a, b = int(parts[1]), int(parts[2])
            except ValueError:
                pass
            else:
                value = a + b if parts[0] == "ADD" else a * b
                reply = f"{value}\n".encode()
        writer.write(reply)
    writer.close()
```
Only `handle` is new; the rest is the starter. Two habits from real servers
appear here: never let bad input raise an exception that kills the handler (a crashing handler in
asyncio just drops that connection, but a crash in shared code can take more down), and keep the
handler free of any knowledge of other clients. The timings in the tests confirm concurrency:
client `p` finishes at 0.2 s (two round trips of 0.1 s) while `q`'s three round trips end at 0.3 s,
not 0.5 s.
:::
:::

:::exercise [hard] A semaphore for the mini loop
Write `class Semaphore` for the mini loop with `async acquire()` and `release()`. It starts with
`value` permits. `acquire` takes a permit if one is free; otherwise it waits (on a `Future`) until a
`release` hands it one. Waiters must be served first-come first-served. Then use it to limit how many
"downloads" run at once.

```python starter
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

class Semaphore:
    def __init__(self, value):
        pass
    async def acquire(self):
        pass
    def release(self):
        pass
```

```python tests
sem = Semaphore(3)
active, peak, order = [0], [0], []

async def download(i):
    await sem.acquire()
    active[0] += 1
    peak[0] = max(peak[0], active[0])
    order.append((i, loop.now))
    await sleep(1.0)
    active[0] -= 1
    sem.release()

for i in range(10):
    Task(download(i))
loop.run()
assert peak[0] == 3, f"at most 3 at once, saw {peak[0]}"
assert loop.now == 4.0, f"10 jobs, 3 at a time, 1 s each: 4 s, got {loop.now}"
assert [i for i, t in order] == list(range(10)), "first come, first served"
assert [t for i, t in order] == [0, 0, 0, 1, 1, 1, 2, 2, 2, 3]
```

:::hint
Keep a counter `value` and a `deque` of waiting futures. In `acquire`: if `value > 0`, decrement and
return; otherwise append a new future and await it. In `release`: if someone is waiting, pop the
*first* waiter and complete its future (handing the permit straight to it, so the counter does not
change); otherwise increment the counter. Handing the permit over directly is what stops a newcomer
from overtaking a waiter.
:::

:::solution
```python
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

class Semaphore:
    def __init__(self, value):
        self.value = value
        self.waiters = deque()

    async def acquire(self):
        if self.value > 0:
            self.value -= 1
            return
        fut = Future()
        self.waiters.append(fut)
        await fut                      # release() hands us a permit directly

    def release(self):
        if self.waiters:
            self.waiters.popleft().set_result(None)
        else:
            self.value += 1
```
Only `Semaphore` is new. Ten one-second jobs with three permits run in
waves at 0, 1, 2 and 3 s, finishing at 4 s. If `release` instead incremented the counter and woke a
waiter to *try* again, a task arriving at just the wrong moment could take the permit first, and an
unlucky waiter could starve. asyncio's `Semaphore` is used as `async with sem:`, which calls
`release` in a `finally` so that a permit is returned even when the body raises an exception; with
bare `acquire`/`release`, an error between them leaks a permit for ever.
:::
:::

:::exercise [hard] A bounded queue with backpressure
Write `class Queue` for the mini loop with a `maxsize`. `await q.put(item)` adds an item, but waits
while the queue is full; `await q.get()` removes the oldest item, waiting while it is empty. Then a
fast producer and a slow consumer show backpressure: the producer is slowed down to the consumer's
pace instead of filling memory.

```python starter
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

class Queue:
    def __init__(self, maxsize):
        pass
    async def put(self, item):
        pass
    async def get(self):
        pass
```

```python tests
q = Queue(maxsize=2)
put_times, got, sizes = [], [], []

async def producer():
    for i in range(6):
        await q.put(i)
        put_times.append(loop.now)
        sizes.append(len(q.items))
    await q.put(None)                      # end marker

async def consumer():
    while (item := await q.get()) is not None:
        got.append(item)
        await sleep(1.0)                   # slow work per item

Task(producer()); Task(consumer())
loop.run()
assert got == [0, 1, 2, 3, 4, 5]
assert max(sizes) <= 2, "the queue must never exceed maxsize"
assert put_times == [0, 0, 0, 1, 2, 3], put_times
assert loop.now == 6.0
```

:::hint
Keep `self.items` (a deque) and two deques of waiting futures, `getters` and `putters`. `put`:
while the queue is full, wait on a new future in `putters`; then append the item and, if a getter
is waiting, wake the first one. `get`: while empty, wait on a new future in `getters`; then pop the
item and wake the first putter, if any. Use `while`, not `if`, because by the time a woken task
runs, the state may have changed again.
:::

:::solution
```python
import heapq
from collections import deque

class Future:
    def __init__(self):
        self.done, self.result, self.callbacks = False, None, []
    def set_result(self, value):
        self.done, self.result = True, value
        for cb in self.callbacks:
            cb()
    def __await__(self):
        if not self.done:
            yield self
        return self.result

class Loop:
    def __init__(self):
        self.now, self.ready, self.timers, self.seq = 0.0, deque(), [], 0
    def call_soon(self, fn):
        self.ready.append(fn)
    def call_later(self, delay, fn):
        self.seq += 1
        heapq.heappush(self.timers, (self.now + delay, self.seq, fn))
    def run(self):
        while self.ready or self.timers:
            if not self.ready:
                when, _, fn = heapq.heappop(self.timers)
                self.now = max(self.now, when)
                self.ready.append(fn)
            self.ready.popleft()()

loop = Loop()

class Task(Future):
    def __init__(self, coro):
        super().__init__()
        self.coro = coro
        loop.call_soon(self.step)
    def step(self):
        try:
            fut = self.coro.send(None)
        except StopIteration as stop:
            self.set_result(stop.value)
        else:
            fut.callbacks.append(lambda: loop.call_soon(self.step))

async def sleep(delay):
    fut = Future()
    loop.call_later(delay, lambda: fut.set_result(None))
    await fut

class Queue:
    def __init__(self, maxsize):
        self.maxsize = maxsize
        self.items = deque()
        self.getters, self.putters = deque(), deque()

    async def put(self, item):
        while len(self.items) >= self.maxsize:
            fut = Future()
            self.putters.append(fut)
            await fut                       # wait for a get() to make room
        self.items.append(item)
        if self.getters:
            self.getters.popleft().set_result(None)

    async def get(self):
        while not self.items:
            fut = Future()
            self.getters.append(fut)
            await fut                       # wait for a put()
        item = self.items.popleft()
        if self.putters:
            self.putters.popleft().set_result(None)
        return item
```
Only `Queue` is new. Trace it: at time 0 the producer puts 0 and 1;
the consumer takes 0, which makes room, so 2 goes in at time 0 too; 3 must wait until the
consumer takes 1 at time 1, and so on. The producer runs at exactly the consumer's pace and the
queue never holds more than two items. That is backpressure: the fast side is slowed down instead of
the slow side being buried. `asyncio.Queue(maxsize=...)` behaves the same way, and a pipeline of
bounded queues between stages is a standard way to structure an async server.
:::
:::

:::summary
- An **event loop** runs short **callbacks** from a ready queue, fires **timers** from a heap, and (in a real loop) turns socket readiness from epoll or kqueue into callbacks. Nothing it runs may block.
- **Generators** and **coroutines** are pausable functions. `async def` makes a coroutine function; calling it creates a coroutine that does nothing until driven. `await` passes "pause" requests up to the loop and results back down.
- A **future** holds a result that is not ready yet; a **task** drives a coroutine, resuming it whenever the future it awaits completes. With these, `sleep`, streams and servers are a few lines each.
- `asyncio` provides the production version: `asyncio.run`, `create_task`, `gather`, `start_server`, `StreamReader`/`StreamWriter`, `wait_for`/`timeout`, `Semaphore`, `Queue` and `TaskGroup`.
- The classic bugs: blocking the loop, forgetting `await`, unbounded concurrency, writing without `drain`, swallowing `CancelledError`, and races across an `await`.
- Async I/O makes *waiting* cheap, which is what network servers mostly do. It does not make computation faster.
:::
