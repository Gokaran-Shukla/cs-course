---
title: "Remote procedure calls"
minutes: 85
objectives:
  - "Explain how an RPC system turns a function call into messages using stubs, marshalling and an interface definition"
  - "List the ways a remote call differs from a local one, and why the differences cannot be hidden"
  - "Define maybe, at-least-once, at-most-once and exactly-once semantics and measure each in simulation"
  - "Make operations safe to retry with idempotency and request identifiers, and manage the server's duplicate table"
  - "Design timeouts, retries and exponential backoff with jitter that do not overload a struggling service"
---

In lesson 1 a banking app timed out while asking a server to transfer money, and the client could not
tell whether the money had moved. The obvious fix is "just retry". Payment companies learnt the hard
way what that does: a customer on a flaky mobile connection taps **Pay**, the request reaches the
server, the reply is lost, the app retries, and the customer is charged twice. This is why payment
interfaces such as Stripe's ask every client to send an **idempotency key** with each request. This
lesson explains what that key is for, by building a remote procedure call system on our simulated
network and watching each design choice fail or succeed.

## Making a remote call look local

Most programs that talk to other machines do not think in messages; they think in function calls:
`balance = bank.get_balance(account)`. A **remote procedure call (RPC)** system lets you write exactly
that, even though `bank` lives on another machine. The idea was made practical by Andrew Birrell and
Bruce Nelson in their 1984 paper *Implementing Remote Procedure Calls*, and it underlies gRPC,
Apache Thrift, Java RMI and, in spirit, every JSON-over-HTTP web API.

The pieces:

* An **interface definition** lists the remote functions with their argument and result types, written
  in an **interface definition language (IDL)** such as Protocol Buffers' `.proto` files.
* A **client stub** is a generated local function with the same signature. It **marshals** (serialises)
  the arguments into bytes, sends a request message, waits for the reply, unmarshals the result and
  returns it, so the caller thinks it made an ordinary call.
* A **server stub** (or dispatcher) receives requests, unmarshals the arguments, calls the real
  function, marshals the result and sends the reply.
* **Binding** is how the client finds the server: a fixed address, DNS (net-250, lesson 2) or a
  service registry.

```text
 caller            client stub                network                server stub         real function
 get_balance(7) -> marshal {"f":"get_balance","args":[7],"id":1}  --->  unmarshal  ->  get_balance(7)
 result <-------- unmarshal {"id":1,"result":250}            <---  marshal   <-  return 250
```

Here is a working miniature over our simulated network. Because our nodes are event handlers that may
not block (lesson 1), the stub delivers the result to a **callback** instead of returning it; real
systems offer both styles, the asynchronous one usually as a **future** or `async` function.

```python run
import heapq, json, random

class Net:
    def __init__(self, seed=1, delay=(1, 10)):
        self.rng = random.Random(seed); self.delay = delay
        self.now, self.queue, self.seq, self.nodes = 0, [], 0, {}
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)
    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, kind, dst, src, msg = heapq.heappop(self.queue)
            self.now = t
            self.nodes[dst].on_message(src, msg)
        self.now = until

class RPCServer:
    def __init__(self, name, functions):
        self.name, self.functions = name, functions
    def on_message(self, src, data):
        req = json.loads(data)                              # unmarshal
        result = self.functions[req["f"]](*req["args"])     # call the real function
        reply = json.dumps({"id": req["id"], "result": result})
        shown = ", ".join(map(str, req["args"]))
        print(f"  t={self.net.now:2} server ran {req['f']}({shown})")
        self.net.send(self.name, src, reply)                # marshal and reply

class RPCClient:
    def __init__(self, name):
        self.name, self.next_id, self.waiting = name, 1, {}
    def call(self, server, f, *args, callback):
        data = json.dumps({"id": self.next_id, "f": f, "args": list(args)})   # marshal
        print(f"  t={self.net.now:2} client sends {data}  ({len(data)} bytes)")
        self.waiting[self.next_id] = callback
        self.next_id += 1
        self.net.send(self.name, server, data)
    def on_message(self, src, data):
        rep = json.loads(data)
        self.waiting.pop(rep["id"])(rep["result"])          # match reply to request by id

accounts = {7: 250, 8: 90}
net = Net(seed=3)
server = RPCServer("bank", {"get_balance": lambda acct: accounts[acct],
                            "add": lambda a, b: a + b})
client = RPCClient("app")
net.add(server); net.add(client)
client.call("bank", "get_balance", 7, callback=lambda r: print(f"  balance of 7 is {r}"))
client.call("bank", "add", 2, 3, callback=lambda r: print(f"  2 + 3 = {r}"))
net.run(until=50)
```

Notice the request **identifier** `id`. Replies can arrive in any order (try other seeds: sometimes
the second call is answered first), so the client matches each reply to its request by id rather than by arrival order.
That small number will become very important.

:::note Marshalling formats
JSON is readable but verbose and slow to parse. Production RPC systems use compact binary formats
generated from the IDL: Protocol Buffers (used by gRPC), Apache Thrift, Apache Avro, Cap'n Proto.
They also handle **schema evolution**: an old client and a new server must still understand each
other, which is why Protocol Buffers fields carry numeric tags and new fields must be optional.
:::

## Why a remote call is not a local call

The whole appeal of RPC is that it hides the network. The danger is that it hides it too well. In
their 1994 note *A Note on Distributed Computing*, Jim Waldo and colleagues at Sun argued that
pretending remote and local calls are the same is a mistake, because they differ in ways no library
can paper over.

| | Local call | Remote call |
|---|---|---|
| Latency | about a nanosecond | roughly 0.1 to 1 ms in a data centre, 10 to 200 ms across continents |
| Failure | the call returns or the whole program crashes | the call may fail, time out or succeed without you knowing |
| Arguments | pointers and references work | only values travel; a pointer means nothing on another machine |
| Concurrency | the callee runs while you wait | the callee may run while you have given up, or twice |
| Versioning | caller and callee compiled together | caller and callee upgraded at different times |
| Security | same process, same trust | messages can be read, forged or replayed |

The latency difference alone changes program design: a loop that makes one remote call per item,
fine locally, becomes a thousand round trips. But the deepest difference is failure. A local call
never returns "maybe". A remote call can, and the next two sections are about what to do then.

## Failure semantics: maybe, at-least-once, at-most-once

When the client's timeout fires, it must choose: give up or retry. When a request arrives, the server
must choose: execute it, or check first whether it already has. These choices define the call's
**failure semantics**, the guarantee about how many times the remote procedure runs.

| Semantics | Client | Server | Guarantee |
|---|---|---|---|
| **Maybe** | sends once, never retries | executes every request | runs 0 or 1 times (unless the network duplicates) |
| **At-least-once** | retries until it gets a reply | executes every request | if a reply comes back, it ran 1 or more times |
| **At-most-once** | retries with the *same* request id | remembers ids it has executed and replays the saved reply | runs 0 or 1 times, never twice |
| **Exactly-once** | | | runs exactly 1 time: needs at-most-once *plus* retrying until success *plus* surviving crashes |

Let us measure the first three. The network below drops 20% of messages and duplicates 5%. The client
sends `("req-42", "transfer", 100)`; with retries it resends the **same** request id every 30 time
units. The server with deduplication keeps a table `done` from request id to the reply it sent.

```python run
import heapq, random
from collections import Counter

class Net:
    def __init__(self, seed=1, delay=(1, 10), drop=0.0, dup=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop, self.dup = delay, drop, dup
        self.now, self.queue, self.seq, self.nodes = 0, [], 0, {}
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if self.rng.random() < self.drop:
            return
        copies = 2 if self.rng.random() < self.dup else 1
        for _ in range(copies):
            self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)
    def set_timer(self, name, after, msg):
        self._push(self.now + after, "timer", name, name, msg)
    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, kind, dst, src, msg = heapq.heappop(self.queue)
            self.now = t
            if kind == "msg":
                self.nodes[dst].on_message(src, msg)
            else:
                self.nodes[dst].on_timer(msg)
        self.now = until

class Client:
    def __init__(self, name, retries):
        self.name, self.retries = name, retries
        self.attempts, self.reply = 0, None
    def on_timer(self, msg):
        if self.reply is None and self.attempts <= self.retries:
            self.attempts += 1
            self.net.send(self.name, "S", ("req-42", "transfer", 100))   # same id every time
            self.net.set_timer(self.name, 30, "retry")
    def on_message(self, src, msg):
        self.reply = msg

class Server:
    def __init__(self, name, dedup):
        self.name, self.dedup = name, dedup
        self.executions, self.done = 0, {}      # done: request id -> saved reply
    def on_message(self, src, msg):
        rid, op, amount = msg
        if self.dedup and rid in self.done:
            reply = self.done[rid]               # answer again, do NOT execute again
        else:
            self.executions += 1
            reply = f"transferred {amount}"
            self.done[rid] = reply
        self.net.send(self.name, src, reply)

def experiment(retries, dedup, seeds=range(1000)):
    got, execs = 0, Counter()
    for seed in seeds:
        net = Net(seed=seed, delay=(1, 20), drop=0.2, dup=0.05)
        c, s = Client("C", retries), Server("S", dedup)
        net.add(c); net.add(s)
        net.set_timer("C", 0, "go")
        net.run(until=1000)
        got += c.reply is not None
        execs[min(s.executions, 2)] += 1
    n = len(seeds)
    print(f"{got / n:6.1%} {execs[0] / n:9.1%} {execs[1] / n:9.1%} {execs[2] / n:9.1%}")

print("semantics                    client   executed  executed  executed")
print("                             got ok   0 times   once      2+ times")
for label, retries, dedup in [("maybe (no retries)", 0, False),
                              ("at-least-once (retry 5x)", 5, False),
                              ("at-most-once (retry+dedup)", 5, True)]:
    print(f"{label:28}", end=" ")
    experiment(retries, dedup)
```

The table tells the whole story:

* **Maybe**: the client gets an answer only about 63% of the time, roughly $(1-0.2)^2 = 0.64$, the
  chance that both the request and the reply survive. And even with no retries, the network's own
  duplication made 3% of transfers run twice.
* **At-least-once**: retries push success to 99.8%, but over a third of transfers now run twice or
  more. Fine for reading a balance; disastrous for moving money.
* **At-most-once**: the same retries, the same success rate, and every transfer runs exactly once in
  these runs. The duplicate table turned retries from dangerous into harmless.

:::example How many retries do you need?
**Problem.** Each message is lost independently with probability $p = 0.2$. The client tries at most
$k$ times. For which $k$ does it get a reply with probability at least 99.9%? Under at-least-once
semantics, how many times does the server expect to execute the request with that $k$?

**Plan.** One attempt succeeds when the request and its reply both arrive: probability
$s = (1-p)^2$. Attempts are independent, so $P(\text{reply within } k) = 1 - (1-s)^k$. For the
expected executions, attempt $i$ is made only if attempts $1..i-1$ all failed, and it executes if
its request arrives.

**Solution.**

1. $s = 0.8^2 = 0.64$, so one attempt fails with probability $0.36$.
2. $P(\text{reply within } k) = 1 - 0.36^k$. We need $0.36^k \le 0.001$, i.e.
   $k \ge \ln 0.001 / \ln 0.36 \approx 6.76$, so $k = 7$.
3. Expected executions $= \sum_{i=1}^{k} 0.36^{\,i-1}\times(1-p)$.

```python run
import math
p = 0.2
s = (1 - p) ** 2
for k in range(1, 9):
    print(f"k={k}: P(reply) = {1 - (1 - s) ** k:.5f}")
k = math.ceil(math.log(0.001) / math.log(1 - s))
print("\nsmallest k for 99.9%:", k)
expected = sum((1 - s) ** (i - 1) * (1 - p) for i in range(1, k + 1))
print(f"expected executions under at-least-once with k={k}: {expected:.3f}")
```

**Check.** Seven tries give $1 - 0.36^7 \approx 0.99922$, just over the target, while six give
$0.9978$. Under at-least-once the server runs the request about 1.25 times on average: every
"request arrived but reply lost" case adds an extra execution. With deduplication the expected
number of *executions* drops to the probability that at least one request arrives, which is below 1.
:::

## Idempotency and request identifiers

An operation is **idempotent** if doing it twice has the same effect as doing it once. Retrying an
idempotent operation is always safe, so at-least-once semantics is enough for it.

| Operation | Idempotent? |
|---|---|
| `set x = 5` | yes |
| `x = x + 1` | no |
| `read x` | yes (no effect at all) |
| `delete file f` | yes in effect (the second call may report "not found") |
| `append "hi" to log` | no |
| `set x = 5 if version == 7, then bump version` | yes: the second attempt fails the check |
| `send an email` | no |

The last-but-one row shows a general trick: a **conditional write** (also called compare-and-set)
can turn an update into an idempotent one. The more general trick is the one from the simulation:
make every *request* unique and remember which requests have been done.

1. The client generates a unique **request id** for each logical operation (for example a random
   128-bit value, or the pair *(client id, sequence number)*) and reuses it on every retry.
2. The server keeps a **duplicate table** (also called a reply cache) from request id to the reply it
   sent. On a request it has seen, it sends the saved reply without executing again.

This is exactly what an **idempotency key** in a payments API is. Three questions make it practical.

**When can the server forget an entry?** The table cannot grow forever. If each client has at most one
request outstanding and numbers them $1, 2, 3, \ldots$, then a request with sequence number $n$ proves
the client has received the reply to $n-1$, so the server needs to keep only the **latest** sequence
number and reply per client. With several outstanding requests, the client can piggyback "I have
replies for everything below $L$" so the server can discard those (you will build this in the last
exercise). Systems with anonymous clients instead expire entries after a time, such as 24 hours, and
reject retries older than that.

**What if the server crashes?** If the table lives only in memory, a server that crashes after
executing but before the client hears back will, after restarting, execute the retry again. For
at-most-once across crashes, the server must write the table entry to stable storage in the *same*
atomic step as the effect of the operation, for example in the same database transaction, or the
same journal record (sys-241, lesson 8).

**What if the request is still running when the retry arrives?** The server should notice the id is
in progress and wait, rather than starting a second execution.

:::example Designing an idempotent transfer
**Problem.** Design the request format and server logic for `transfer(from, to, amount)` so that a
client on a lossy network can retry freely, and trace the scenario "request arrives, server executes,
reply lost, client retries".

**Plan.** Use *(client id, sequence number)* as the request id, keep the latest per client, and store
the dedup entry and the balance change together.

**Solution.**

1. Request: `{"client": "app-9", "seq": 41, "op": "transfer", "from": 7, "to": 8, "amount": 100}`.
2. Server state: `balances` and `last[client] = (seq, reply)`, both updated in one atomic step.
3. On a request: if `seq == last[client].seq`, resend `last[client].reply`; if `seq < last[client].seq`,
   it is an old delayed duplicate, so ignore it; otherwise execute, then set `last[client]`.

```python run
balances = {7: 250, 8: 90}
last = {}                                 # client -> (seq, reply)
executions = 0

def handle(req):
    global executions
    c, seq = req["client"], req["seq"]
    if c in last and seq == last[c][0]:
        return last[c][1]                 # duplicate: replay the saved reply
    if c in last and seq < last[c][0]:
        return None                       # ancient duplicate: client already moved on
    executions += 1
    balances[req["from"]] -= req["amount"]
    balances[req["to"]] += req["amount"]
    reply = {"ok": True, "balance": balances[req["from"]]}
    last[c] = (seq, reply)                # in a real system: same transaction as the balances
    return reply

req = {"client": "app-9", "seq": 41, "from": 7, "to": 8, "amount": 100}
r1 = handle(req)          # executes; imagine this reply is lost
r2 = handle(req)          # the client's retry
print("first reply :", r1)
print("retry reply :", r2)
print("balances    :", balances, " executions:", executions)
```

**Check.** The retry got the same reply as the lost original, the balances moved by 100 once, and the
server executed once. The client never needs to know which of its attempts actually did the work.
:::

:::aside Why "exactly-once" is mostly marketing
Truly exactly-once *delivery* is impossible over a lossy network (the Two Generals argument again).
What systems such as Apache Kafka call exactly-once is *effectively-once processing*: at-least-once
delivery with retries, plus deduplication by id, plus making the effect and the dedup record atomic.
When you see the phrase, ask which of those three the system really provides, and what happens when
the deduplication state is lost.
:::

## Timeouts, retries and backoff

Every remote call needs a **timeout**; without one, a crashed server freezes its callers too. But
retrying carelessly can turn a small problem into an outage:

* **Retry storms.** If a server slows down because it is overloaded, every client times out and
  retries, doubling the load on a server that was already struggling. This positive feedback loop is
  how a brief hiccup becomes a long outage.
* **Retry amplification.** If a web server retries a call to an application server 3 times, which
  retries a database 3 times, which retries a disk 3 times, one user request can become
  $4\times4\times4 = 64$ disk requests when the disk is failing. Retry at one layer only, or give
  each request a **retry budget**.
* **Deadlines.** Instead of a fixed timeout per hop, the original caller sets a deadline ("answer by
  10:00:00.250") that is passed along with every downstream call; a server that receives a request
  whose deadline has passed drops it instead of doing useless work. gRPC propagates deadlines this way.

The standard cure for storms is **exponential backoff**: wait $b$ before the first retry, $2b$ before
the second, $4b$ before the third, up to a cap. On its own this still has a problem: clients that
failed together retry together, in synchronised waves. Adding **jitter**, randomness in the wait,
spreads them out. A popular rule, called **full jitter**, waits a uniformly random time in
$[0, \min(\text{cap}, b \cdot 2^{i})]$ before retry $i$.

```python run
import random
from collections import Counter

def backoff(attempt, base=10, cap=320, rng=None):
    limit = min(cap, base * 2 ** attempt)
    return limit if rng is None else rng.uniform(0, limit)

print("no jitter :", [backoff(i) for i in range(7)])
rng = random.Random(1)
print("full jitter:", [round(backoff(i, rng=rng)) for i in range(7)])

# 200 clients fail at time 0 and retry. How bunched are their retries?
def retry_times(jitter, clients=200, attempts=4, seed=2):
    rng = random.Random(seed)
    times = []
    for _ in range(clients):
        t = 0
        for i in range(attempts):
            t += backoff(i, rng=rng if jitter else None)
            times.append(int(t))                   # group into 1-unit windows
    return Counter(times)

for jitter in (False, True):
    busiest = max(retry_times(jitter).values())
    print(f"jitter={jitter!s:5}: the busiest 1-unit window has {busiest} retries")
```

Without jitter all 200 clients retry in the same instants, so the server sees spikes of 200 requests;
with full jitter the busiest window holds a small fraction of that. The total number of retries is
the same; only their timing changed.

:::warning Common mistakes
1. **Retrying non-idempotent operations without request ids.** This is the double-charge bug. Either
   make the operation idempotent, or give it an id and deduplicate on the server.
2. **Generating a new request id on each retry.** Then every retry looks new and deduplication does
   nothing. The id belongs to the logical operation, created once, before the first attempt.
3. **Keeping the duplicate table only in memory** while claiming at-most-once. A crash and restart
   forgets it, and the next retry executes again.
4. **No timeout, or the same timeout at every layer.** A missing timeout lets one dead server freeze
   everything; equal timeouts at every layer mean the outer layer gives up just as the inner one
   succeeds.
5. **Retrying immediately and in lock-step.** Use exponential backoff with jitter and a cap on the
   number of retries.
6. **Matching replies to requests by arrival order.** Replies can be reordered. Match by request id.
:::

:::quiz Quick check
- q: "Which operations are idempotent? Select all that apply."
  type: multi
  options: ["`balance = 100`", "`balance = balance - 10`", "`DELETE FROM carts WHERE id = 7`", "`INSERT INTO orders VALUES (...)` with an auto-increment key", "`UPDATE users SET email = 'a@b.c' WHERE id = 3`"]
  answer: [A, C, E]
  solution: |
    1. A sets an absolute value: doing it twice leaves balance at 100. Idempotent.
    2. B subtracts each time: twice removes 20. Not idempotent.
    3. C deletes a row: the second time there is nothing to delete, and the database ends in the same state. Idempotent in effect.
    4. D inserts a new row with a fresh key each time: twice gives two orders. Not idempotent.
    5. E sets a column to a fixed value: idempotent.
- q: "A client retries with the same request id. The server executed the first copy and saved the reply. What should it do with the retry?"
  options: ["Execute it again and send the new reply", "Send the saved reply without executing", "Ignore it silently", "Return an error saying the request is a duplicate"]
  answer: B
  solution: |
    1. The retry exists because the client did not receive the first reply; the client still needs an answer.
    2. Executing again (A) would break at-most-once. Ignoring it (C) leaves the client retrying forever. An error (D) makes the client think the operation failed, although it succeeded.
    3. Resending the saved reply (**B**) gives the client the answer it missed with no second execution.
- q: "Each message is lost with probability 0.1. What is the probability that one attempt of a call gets a reply?"
  options: ["0.9", "0.81", "0.8", "0.99"]
  answer: B
  solution: |
    1. A reply needs two messages to survive: the request and the reply.
    2. Independently, each survives with probability 0.9, so both survive with 0.9 × 0.9 = **0.81**.
    3. A counts only one message; C wrongly subtracts the loss probabilities; D is the chance that at least one of the two survives.
- q: "Why add jitter to exponential backoff?"
  options: ["To make the average wait shorter", "To stop clients that failed together from retrying together", "To guarantee that every retry succeeds", "To make the operation idempotent"]
  answer: B
  solution: |
    1. Backoff alone gives every client the same schedule (10, 20, 40, ...), so clients that failed at the same moment retry at the same moments, in waves.
    2. Random jitter spreads their retries over time, smoothing the load: **B**.
    3. It does not guarantee success (C) or change idempotency (D). Full jitter actually halves the average wait compared with plain backoff, but that is a side effect, not the purpose.
:::

## Exercises

:::exercise [easy] Probability of an answer
Write `p_reply(p, k)` returning the probability that a client gets a reply within `k` attempts when
each message (request or reply) is lost independently with probability `p`. Then write
`attempts_needed(p, target)` returning the smallest `k` with `p_reply(p, k) >= target`.

```python starter
def p_reply(p, k):
    pass

def attempts_needed(p, target):
    pass
```

```python tests
assert abs(p_reply(0.2, 1) - 0.64) < 1e-12
assert abs(p_reply(0.2, 2) - (1 - 0.36 ** 2)) < 1e-12
assert p_reply(0.0, 1) == 1
assert p_reply(0.3, 0) == 0
assert attempts_needed(0.2, 0.999) == 7
assert attempts_needed(0.0, 0.999) == 1
assert attempts_needed(0.5, 0.9) == 9, attempts_needed(0.5, 0.9)
```

:::solution
```python
def p_reply(p, k):
    s = (1 - p) ** 2                  # request and reply both arrive
    return 1 - (1 - s) ** k

def attempts_needed(p, target):
    k = 1
    while p_reply(p, k) < target:
        k += 1
    return k
```
An attempt fails unless both messages survive, so it fails with probability $1-(1-p)^2$, and all $k$
independent attempts fail with that probability to the power $k$. With $p = 0.5$ one attempt
succeeds only a quarter of the time, so reaching 90% takes nine attempts: $1 - 0.75^9 \approx 0.925$
while $1 - 0.75^8 \approx 0.900$ falls just short.
:::
:::

:::exercise [easy] Safe to retry?
Mark each operation `True` if it is idempotent (safe to retry blindly) and `False` otherwise.

```python starter
safe = {
    "set_temperature(21)": None,
    "increment_counter()": None,
    "get_profile(user=5)": None,
    "append_to_log('x')": None,
    "cancel_order(order=88)": None,
    "charge_card(amount=50)": None,
}
```

```python tests
assert all(isinstance(v, bool) for v in safe.values()), "use True or False"
assert safe["set_temperature(21)"] is True
assert safe["increment_counter()"] is False
assert safe["get_profile(user=5)"] is True
assert safe["append_to_log('x')"] is False
assert safe["cancel_order(order=88)"] is True, "cancelling a cancelled order changes nothing"
assert safe["charge_card(amount=50)"] is False
```

:::solution
```python
safe = {
    "set_temperature(21)": True,
    "increment_counter()": False,
    "get_profile(user=5)": True,
    "append_to_log('x')": False,
    "cancel_order(order=88)": True,
    "charge_card(amount=50)": False,
}
```
Setting an absolute value, reading, and moving something to a final state ("cancelled") are
idempotent: the second attempt finds the work already done. Incrementing, appending and charging
each add something new every time. To retry those safely you need a request id and a duplicate
table, which is exactly why payment APIs ask for an idempotency key on charges.
:::
:::

:::exercise [medium] An at-most-once server
Write a class `DedupCounter` holding an integer `value` (starting at 0) and a count `executions`. Its
method `handle(client, seq, amount)` adds `amount` to `value` at most once per `(client, seq)` and
returns the new value. Assume each client numbers its requests 1, 2, 3, ... and has one outstanding
request at a time, so you store only the latest `(seq, reply)` per client. A repeat of the latest
`seq` returns the saved reply; an older `seq` returns `None`.

```python starter
class DedupCounter:
    def __init__(self):
        pass

    def handle(self, client, seq, amount):
        pass
```

```python tests
s = DedupCounter()
assert s.handle("a", 1, 5) == 5
assert s.handle("a", 1, 5) == 5, "retry: same reply, no new execution"
assert s.executions == 1
assert s.handle("b", 1, 10) == 15, "a different client's seq 1 is a new request"
assert s.handle("a", 2, 1) == 16
assert s.handle("a", 1, 5) is None, "ancient duplicate"
assert s.value == 16 and s.executions == 3
assert len(s.last) == 2, "only one entry per client"
```

:::hint
Keep `self.last = {}` mapping client to `(seq, reply)`. Check the three cases in order: same seq,
older seq, new seq.
:::

:::solution
```python
class DedupCounter:
    def __init__(self):
        self.value = 0
        self.executions = 0
        self.last = {}            # client -> (seq, reply)

    def handle(self, client, seq, amount):
        if client in self.last:
            last_seq, reply = self.last[client]
            if seq == last_seq:
                return reply
            if seq < last_seq:
                return None
        self.value += amount
        self.executions += 1
        self.last[client] = (seq, self.value)
        return self.value
```
Because a client sends request $n$ only after receiving the reply to $n-1$, a new sequence number
tells the server that the previous reply has been delivered, so it can be overwritten. The table
therefore has one entry per client, however long the server runs. This is exactly the duplicate
detection that the MIT 6.5840 key-value labs ask you to add on top of Raft, and that you will need in
this module's project.
:::
:::

:::exercise [medium] Backoff with full jitter
Write `backoff_schedule(base, cap, attempts, rng)` returning a list of `attempts` waiting times, where
wait `i` (counting from 0) is `rng.uniform(0, min(cap, base * 2 ** i))`. Then write
`total_wait_bound(base, cap, attempts)` returning the largest total waiting time the schedule could
possibly produce.

```python starter
import random

def backoff_schedule(base, cap, attempts, rng):
    pass

def total_wait_bound(base, cap, attempts):
    pass
```

```python tests
import random
s1 = backoff_schedule(10, 100, 6, random.Random(7))
s2 = backoff_schedule(10, 100, 6, random.Random(7))
assert s1 == s2, "same seed, same schedule"
assert len(s1) == 6
limits = [10, 20, 40, 80, 100, 100]
assert all(0 <= w <= lim for w, lim in zip(s1, limits)), s1
assert total_wait_bound(10, 100, 6) == 350
assert total_wait_bound(1, 1000, 3) == 7
# averaged over many schedules, later waits are longer than earlier ones
rng = random.Random(1)
runs = [backoff_schedule(10, 100, 4, rng) for _ in range(2000)]
means = [sum(r[i] for r in runs) / len(runs) for i in range(4)]
assert means[0] < means[1] < means[2] < means[3], means
```

:::solution
```python
import random

def backoff_schedule(base, cap, attempts, rng):
    return [rng.uniform(0, min(cap, base * 2 ** i)) for i in range(attempts)]

def total_wait_bound(base, cap, attempts):
    return sum(min(cap, base * 2 ** i) for i in range(attempts))
```
The limit doubles each time until it hits the cap, then stays there; the cap stops waits growing
without bound. Taking the wait uniformly from $[0, \text{limit}]$ means two clients that failed
together almost never retry together. The expected wait is half the limit, so full jitter is also
*faster* on average than plain backoff, at the price of an occasional very short wait. Passing the
`rng` in, rather than using the global `random`, keeps the schedule reproducible in tests.
:::
:::

:::exercise [hard] At-most-once over a hostile network
Build the full system on the simulated network. The client must perform **three** transfers of 10,
one after another, each with request id `(client, seq)` for `seq = 1, 2, 3`. It resends the current
request every 25 time units until it receives a reply for that seq, then moves to the next. The server
keeps `balance` (starting at 100), deducts 10 per executed transfer, deduplicates by keeping only the
latest `(seq, reply)` per client, and replies `(seq, balance)`. Write `trial(seed)` that runs on
`Net(seed=seed, delay=(1, 20), drop=0.3, dup=0.1)` until time 2000 and returns
`(replies_received, server_executions, final_balance)`.

```python starter
import heapq, random

class Net:
    def __init__(self, seed=1, delay=(1, 10), drop=0.0, dup=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop, self.dup = delay, drop, dup
        self.now, self.queue, self.seq, self.nodes = 0, [], 0, {}
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if self.rng.random() < self.drop:
            return
        copies = 2 if self.rng.random() < self.dup else 1
        for _ in range(copies):
            self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)
    def set_timer(self, name, after, msg):
        self._push(self.now + after, "timer", name, name, msg)
    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, kind, dst, src, msg = heapq.heappop(self.queue)
            self.now = t
            if kind == "msg":
                self.nodes[dst].on_message(src, msg)
            else:
                self.nodes[dst].on_timer(msg)
        self.now = until

class Client:
    pass

class Server:
    pass

def trial(seed):
    pass
```

```python tests
for seed in range(150):
    replies, execs, bal = trial(seed)
    assert execs <= 3, f"seed {seed}: a transfer ran twice ({execs} executions)"
    assert bal == 100 - 10 * execs, "balance must match executions"
    assert replies <= 3
    if replies == 3:
        assert execs == 3 and bal == 70, "all three acknowledged means all three ran once"
assert sum(trial(s)[0] == 3 for s in range(150)) >= 140, "retries should finish almost always"
assert trial(11) == trial(11)
```

:::hint
Client state: `seq` (current request, starting at 1), `done` (number of replies). On a timer for the
current seq, resend; when a reply `(seq, balance)` arrives with `seq == self.seq`, count it, advance
`self.seq`, send the next request immediately and set its timer. Ignore replies for older seqs: they
are network duplicates. Put the seq in the timer message so that stale timers can be ignored.
:::

:::solution
```python
import heapq, random

class Net:
    def __init__(self, seed=1, delay=(1, 10), drop=0.0, dup=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop, self.dup = delay, drop, dup
        self.now, self.queue, self.seq, self.nodes = 0, [], 0, {}
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if self.rng.random() < self.drop:
            return
        copies = 2 if self.rng.random() < self.dup else 1
        for _ in range(copies):
            self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)
    def set_timer(self, name, after, msg):
        self._push(self.now + after, "timer", name, name, msg)
    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, kind, dst, src, msg = heapq.heappop(self.queue)
            self.now = t
            if kind == "msg":
                self.nodes[dst].on_message(src, msg)
            else:
                self.nodes[dst].on_timer(msg)
        self.now = until

class Client:
    def __init__(self, name):
        self.name, self.seq, self.done = name, 1, 0
    def attempt(self):
        if self.seq <= 3:
            self.net.send(self.name, "S", (self.name, self.seq, 10))
            self.net.set_timer(self.name, 25, self.seq)
    def on_timer(self, seq):
        if seq == self.seq:                 # still waiting for this request
            self.attempt()
    def on_message(self, src, msg):
        seq, balance = msg
        if seq == self.seq:                 # reply to the current request
            self.done += 1
            self.seq += 1
            self.attempt()

class Server:
    def __init__(self, name):
        self.name, self.balance, self.executions, self.last = name, 100, 0, {}
    def on_message(self, src, msg):
        client, seq, amount = msg
        if client in self.last and seq <= self.last[client][0]:
            if seq == self.last[client][0]:
                self.net.send(self.name, src, self.last[client][1])
            return                          # older: drop it
        self.balance -= amount
        self.executions += 1
        reply = (seq, self.balance)
        self.last[client] = (seq, reply)
        self.net.send(self.name, src, reply)

def trial(seed):
    net = Net(seed=seed, delay=(1, 20), drop=0.3, dup=0.1)
    c, s = Client("C"), Server("S")
    net.add(c); net.add(s)
    net.set_timer("C", 0, 1)
    net.run(until=2000)
    return c.done, s.executions, s.balance

print([trial(s) for s in range(5)])
```
Every danger from the lesson is present: lost requests, lost replies, duplicated requests, and
delayed copies of old requests arriving after newer ones. The duplicate table makes each copy of a
request after the first harmless, so no transfer runs twice, and the retries make all three
complete in nearly every run. Tagging timers with the seq they belong to is a small but important
detail: an old timer firing after the reply has arrived must not trigger a resend of a request that
is already finished.
:::
:::

:::exercise [hard] A duplicate table for pipelined clients
Now clients may have **many** requests outstanding at once, so "keep only the latest" no longer works.
Each request carries `low`: the client promises it has already received replies for every sequence
number below `low`. Write `WindowedDedup` with `handle(client, seq, low, amount)` that:

1. discards all saved replies of that client with sequence number below `low` (and remembers the
   largest `low` seen from that client);
2. returns `None` for a request with `seq` below that largest `low` (the client already has its reply);
3. returns the saved reply for a `seq` already executed;
4. otherwise adds `amount` to a shared `value`, saves and returns the new value.

Also give it a method `table_size()` returning the total number of saved replies.

```python starter
class WindowedDedup:
    def __init__(self):
        pass

    def handle(self, client, seq, low, amount):
        pass

    def table_size(self):
        pass
```

```python tests
s = WindowedDedup()
assert s.handle("a", 1, 1, 5) == 5
assert s.handle("a", 2, 1, 5) == 10
assert s.handle("a", 3, 1, 5) == 15, "three outstanding requests"
assert s.handle("a", 2, 1, 5) == 10, "retry of seq 2 replays its own reply"
assert s.table_size() == 3
assert s.handle("a", 4, 3, 1) == 16, "low=3: replies for 1 and 2 were received"
assert s.table_size() == 2, "entries 1 and 2 were discarded"
assert s.handle("a", 1, 1, 5) is None, "a very late duplicate of seq 1"
assert s.handle("a", 3, 3, 5) == 15
assert s.value == 16
# many requests with a sliding low keep the table small
t = WindowedDedup()
for seq in range(1, 1001):
    t.handle("c", seq, max(1, seq - 4), 1)
assert t.value == 1000 and t.table_size() <= 5, t.table_size()
```

:::hint
Store `self.saved = {}` mapping client to a dict `{seq: reply}` and `self.low = {}` mapping client to
the largest `low` seen. Update `low` first (with `max`), prune with a dict comprehension, then apply
the rules in order.
:::

:::solution
```python
class WindowedDedup:
    def __init__(self):
        self.value = 0
        self.saved = {}          # client -> {seq: reply}
        self.low = {}            # client -> largest low seen

    def handle(self, client, seq, low, amount):
        table = self.saved.setdefault(client, {})
        self.low[client] = max(self.low.get(client, 0), low)
        lo = self.low[client]
        for old in [s for s in table if s < lo]:
            del table[old]
        if seq < lo:
            return None
        if seq in table:
            return table[seq]
        self.value += amount
        table[seq] = self.value
        return self.value

    def table_size(self):
        return sum(len(t) for t in self.saved.values())
```
The client's `low` is a promise that lets the server forget safely: the server never needs a reply the
client already holds. Using the *largest* `low` seen matters, because requests can arrive out of
order and an old request may carry an old, smaller `low`. With a window of five outstanding requests
the table never holds more than five entries per client, however many requests flow through. TCP's
acknowledgement number plays exactly the same role for its retransmission buffer.
:::
:::

:::summary
- **RPC** makes a remote function look local: an interface definition generates client and server
  **stubs** that **marshal** arguments into request messages and results into replies, matched by
  request id.
- Remote calls differ from local ones in latency, failure, argument passing, versioning and security.
  The failure difference cannot be hidden: a remote call can end in "maybe".
- **Maybe** semantics never retries; **at-least-once** retries and may execute twice; **at-most-once**
  retries with the same id and deduplicates on the server; **exactly-once** additionally needs
  persistent deduplication and retrying until success.
- **Idempotent** operations are safe to retry. Others become safe with a unique **request id** (an
  idempotency key) reused on every retry and a server-side **duplicate table** that replays saved
  replies.
- The duplicate table must be garbage-collected (latest seq per client, or a client-supplied low
  watermark) and stored durably together with the operation's effect to survive crashes.
- Every call needs a timeout. Retry with **exponential backoff and jitter**, cap retries, avoid
  retrying at every layer, and propagate **deadlines**.
:::
