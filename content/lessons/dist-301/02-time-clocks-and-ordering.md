---
title: "Time, clocks and ordering"
minutes: 85
objectives:
  - "Explain why physical clocks on different machines disagree, and estimate a clock offset the way NTP does"
  - "Define the happens-before relation and decide whether two events are causally related or concurrent"
  - "Implement Lamport clocks and use them to build a total order consistent with causality"
  - "Implement vector clocks and use them to detect concurrency exactly"
  - "Deliver messages in causal order using vector timestamps"
---

You are debugging an outage. You merge the logs of two servers and sort them by timestamp. Line
`10:00:00.120  db-2  replied OK to request 17` comes *before* line
`10:00:00.135  web-1  sent request 17 to db-2`. A reply before its request? Nothing is wrong with the
code; the two machines' clocks simply disagree by more than 15 milliseconds. On one computer, "which
happened first" has an obvious answer. Across many computers it does not, and getting it wrong
corrupts databases, breaks caches and makes logs lie. This lesson shows how distributed systems order
events without trusting clocks, using two ideas you will meet in every later lesson: **Lamport
clocks** and **vector clocks**.

## Physical clocks drift and disagree

Every computer keeps time with a quartz crystal oscillator. Crystals are cheap and good, but not
perfect: their frequency depends on manufacturing and temperature, so clocks run slightly fast or slow.
The error rate is called **drift** and is measured in parts per million (ppm). A drift of 50 ppm means
50 microseconds gained or lost every second, about 4.3 seconds a day.

```python run
for ppm in (1, 10, 50, 200):
    per_day = ppm * 1e-6 * 86400
    print(f"drift {ppm:3} ppm -> {per_day * 1000:8.1f} ms per day, "
          f"{per_day * 30:6.1f} s per month")

# Two servers set to the same time at midnight, one drifting +40 ppm, the other -30 ppm.
gap_ms = (40 - (-30)) * 1e-6 * 3600 * 1000
print(f"\nafter one hour the two clocks differ by {gap_ms:.0f} ms")
```

The difference between two clocks at a given moment is their **skew** (or offset). Even a tiny skew
breaks the log-sorting trick from the hook, and it breaks worse things. Suppose two replicas resolve
conflicting writes by "the later timestamp wins". If replica X's clock is 100 ms fast, X's writes beat
writes that really happened up to 100 ms *after* them, and those later writes are silently discarded.

To keep skew small, machines **synchronise** with a time server using the **Network Time Protocol
(NTP)**. The core idea goes back to **Cristian's algorithm** (1989). The client records four
timestamps:

```text
client   t1 ----request---->                    <----reply---- t4
server                  t2 (receive)   t3 (send)
```

$t_1$ and $t_4$ are read on the client's clock, $t_2$ and $t_3$ on the server's. If the network delay
were the same in both directions, the client's clock offset $\theta$ (how far the server is *ahead* of
the client) and the round-trip **delay** $\delta$ would be

$$\theta = \frac{(t_2 - t_1) + (t_3 - t_4)}{2}, \qquad \delta = (t_4 - t_1) - (t_3 - t_2).$$

The formula is exact when the two directions take equal time. When they do not, the error in
$\theta$ is at most $\delta/2$, so NTP clients take several samples and trust the one with the
**smallest delay**.

:::example Estimating a clock offset
**Problem.** A client sends a request at $t_1 = 1000.000$ s (client clock). The server receives it at
$t_2 = 1000.530$ s and replies at $t_3 = 1000.532$ s (server clock). The reply arrives at
$t_4 = 1000.042$ s (client clock). Estimate the offset and its uncertainty.

**Plan.** Apply the two formulas, then bound the error by half the delay.

**Solution.**

1. $t_2 - t_1 = 0.530$ s and $t_3 - t_4 = 0.490$ s.
2. $\theta = (0.530 + 0.490)/2 = 0.510$ s: the server is about 510 ms ahead.
3. $\delta = (t_4 - t_1) - (t_3 - t_2) = 0.042 - 0.002 = 0.040$ s.
4. The true offset lies within $\pm\delta/2 = \pm 20$ ms of the estimate: between 490 and 530 ms.

```python run
def ntp(t1, t2, t3, t4):
    offset = ((t2 - t1) + (t3 - t4)) / 2
    delay = (t4 - t1) - (t3 - t2)
    return offset, delay

offset, delay = ntp(1000.000, 1000.530, 1000.532, 1000.042)
print(f"offset {offset * 1000:.1f} ms, delay {delay * 1000:.1f} ms, "
      f"error at most +/- {delay / 2 * 1000:.1f} ms")

# Check against a known truth: server ahead by 500 ms, 30 ms out, 10 ms back.
true_offset, out, back = 0.500, 0.030, 0.010
t1 = 1000.0
t2 = t1 + out + true_offset          # server clock reading on arrival
t3 = t2 + 0.002
t4 = (t3 - true_offset) + back       # back on the client's clock
est, d = ntp(t1, t2, t3, t4)
print(f"true offset 500.0 ms, estimated {est * 1000:.1f} ms, bound {d / 2 * 1000:.1f} ms")
```

**Check.** In the second test the true offset was 500 ms, the asymmetric paths (30 ms out, 10 ms back)
made the estimate 510 ms, and the 10 ms error is within the 20 ms bound. The estimate is only as good
as the network is symmetric.
:::

NTP keeps servers on a good local network within about a millisecond of each other, and machines on
the open Internet within tens of milliseconds. Google's Spanner database goes further: atomic clocks
and GPS receivers in every data centre, and an API, **TrueTime**, that returns an *interval*
$[\text{earliest}, \text{latest}]$ guaranteed to contain the true time. Spanner then waits out the
uncertainty before committing. Most systems cannot afford that hardware, so they avoid needing
synchronised clocks for correctness at all.

:::warning Two clocks inside every computer
Operating systems offer a **time-of-day clock** (Python's `time.time()`), which NTP may step backwards
or forwards, and a **monotonic clock** (`time.monotonic()`), which only ever moves forwards but has no
meaning across machines. Measure durations and timeouts with the monotonic clock; a timeout computed
from `time.time()` can fire early or never when NTP adjusts the clock.
:::

## Happens-before: order without clocks

Leslie Lamport's 1978 paper *Time, Clocks, and the Ordering of Events in a Distributed System* changed
the question. Instead of asking *when* events happened, ask which events *could have influenced*
which. Within one process, events happen in a definite order. Between processes, the only way one
event can influence another is through a message.

:::definition Happens-before
The **happens-before** relation $\to$ on events is the smallest relation such that:

1. if $a$ and $b$ are events in the same process and $a$ comes before $b$, then $a \to b$;
2. if $a$ is the sending of a message and $b$ is the receipt of that same message, then $a \to b$;
3. if $a \to b$ and $b \to c$, then $a \to c$ (transitivity).

If neither $a \to b$ nor $b \to a$, the events are **concurrent**, written $a \parallel b$.
:::

"Concurrent" here does not mean "at the same instant". It means *neither could have known about the
other*: no chain of messages connects them. Happens-before is also called **causal order**, since
$a \to b$ exactly when $a$ could be a cause of $b$. A **space-time diagram** shows it: one horizontal
line per process, time running right, arrows for messages.

```text
A:  a1 ----- a2 ---------------------------- a3
               \
                \ m1
B:  b1 -------- b2 ----- b3
                           \ m2
C:  c1 ---------------------- c2
```

Here $a_1 \to a_2 \to b_2 \to b_3 \to c_2$ along the arrows, so $a_1 \to c_2$. But $a_3$ and $b_3$ are
concurrent: no path of process lines and messages leads from one to the other. So are $c_1$ and every
event of A. Notice that concurrency is not transitive: $c_1 \parallel a_1$ and $a_1 \to c_2$, yet
$c_1 \to c_2$.

## Lamport clocks

We want a number $L(e)$ for every event such that causality implies a smaller number:

$$a \to b \;\Longrightarrow\; L(a) < L(b). \qquad \text{(the clock condition)}$$

A **Lamport clock** achieves it with a counter per process and two rules:

1. **Tick**: before each event (local step, send or receive), a process adds 1 to its counter. The
   event's timestamp is the new value.
2. **Carry and jump**: every message carries the sender's timestamp $t$. On receipt the receiver sets
   its counter to $\max(\text{counter}, t)$ and then ticks, so the receive is stamped
   $\max(\text{counter}, t) + 1$.

Rule 1 handles the first case of happens-before, rule 2 the second, and transitivity follows because
$<$ is transitive. Here three processes exchange messages over our simulated network (a stripped-down
version of the simulator from lesson 1):

```python run
import heapq, random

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

LOG = []
class Proc:
    def __init__(self, name, peers):
        self.name, self.peers, self.clock, self.n = name, peers, 0, 0
    def record(self, what):
        LOG.append((self.clock, self.name, what, self.net.now))
    def on_timer(self, msg):
        self.n += 1
        self.clock += 1                                    # rule 1: tick
        if self.net.rng.random() < 0.5:
            dst = self.net.rng.choice(self.peers)
            self.record(f"send m{self.name}{self.n} to {dst}")
            self.net.send(self.name, dst, (f"m{self.name}{self.n}", self.clock))
        else:
            self.record("local step")
        if self.n < 3:
            self.net.set_timer(self.name, self.net.rng.randint(3, 8), None)
    def on_message(self, src, msg):
        mid, ts = msg
        self.clock = max(self.clock, ts) + 1               # rule 2: jump past the sender
        self.record(f"recv {mid} (carried {ts})")

net = Net(seed=7)
names = ["A", "B", "C"]
for n in names:
    net.add(Proc(n, [p for p in names if p != n]))
    net.set_timer(n, net.rng.randint(0, 3), None)
net.run(until=100)

print(" L  proc  sim-time  event")
for L, p, what, t in sorted(LOG, key=lambda e: (e[0], e[1])):
    print(f"{L:2}   {p}    {t:5}    {what}")
```

Two things to notice. First, every `recv` has a larger $L$ than the matching `send` (look at `mC1`:
sent with $L=1$, received with $L=7$). Second, sorting by the pair $(L, \text{process name})$ gives a
**total order**: every pair of events is ordered, ties broken by name. This total order is consistent
with causality, which is exactly what you need when every node must process the same requests in the
same order, for example to grant a lock fairly. Lamport's paper built a distributed mutual-exclusion
algorithm on precisely this idea.

:::important The converse is false
$a \to b$ implies $L(a) < L(b)$, but $L(a) < L(b)$ does **not** imply $a \to b$. In the trace above, B's
local step at $L=3$ and A's receive of `mC3` at $L=6$ are concurrent: B never sent anything that
reached A before that point. From Lamport timestamps alone you cannot tell "caused" from "happened to
get a smaller number". For that you need vector clocks.
:::

## Vector clocks

With $n$ processes, a **vector clock** gives every event a vector $V$ of $n$ counters. Entry $V[j]$
at an event of process $i$ counts how many events of process $j$ are known, through some chain of
messages, to have happened before (including the event itself, when $j = i$). The rules (Fidge and
Mattern, independently, 1988):

1. **Tick**: before each event, process $i$ adds 1 to its own entry $V_i[i]$.
2. **Merge on receive**: a message carries the sender's vector. The receiver takes the element-wise
   maximum of its vector and the message's, then ticks its own entry.

Vectors are compared element by element:

* $V \le W$ if $V[k] \le W[k]$ for every $k$;
* $V < W$ if $V \le W$ and $V \ne W$;
* $V \parallel W$ if neither $V \le W$ nor $W \le V$.

The payoff is an exact characterisation of causality:

$$a \to b \iff V(a) < V(b), \qquad a \parallel b \iff V(a) \parallel V(b).$$

```python run
class VProc:
    def __init__(self, i, n):
        self.i, self.v = i, [0] * n
    def local(self):
        self.v[self.i] += 1
        return tuple(self.v)
    send = local                              # a send is an event like any other
    def recv(self, carried):
        self.v = [max(a, b) for a, b in zip(self.v, carried)]
        self.v[self.i] += 1
        return tuple(self.v)

def compare(v, w):
    le = all(a <= b for a, b in zip(v, w))
    ge = all(a >= b for a, b in zip(v, w))
    if le and ge: return "equal"
    if le:        return "happened before"
    if ge:        return "happened after"
    return "concurrent with"

A, B, C = VProc(0, 3), VProc(1, 3), VProc(2, 3)
ev = {}
ev["a1"] = A.local()
ev["a2"] = m1 = A.send()          # A sends m1 to B
ev["b1"] = B.local()
ev["c1"] = C.local()
ev["b2"] = B.recv(m1)
ev["b3"] = m2 = B.send()          # B sends m2 to C
ev["c2"] = C.recv(m2)
ev["a3"] = A.local()

for name, v in ev.items():
    print(f"{name}: {v}")
print()
for x, y in [("a1", "c2"), ("a3", "b3"), ("c1", "a1"), ("c1", "c2"), ("b1", "b3")]:
    print(f"{x} {compare(ev[x], ev[y])} {y}")
```

These are exactly the relationships we read off the diagram. The cost is size: a vector clock has one
entry per process, so it grows with the system. Real systems use them where the number of writers is
small (Amazon's Dynamo attached them to each stored value, as you will see in lesson 7) or compress
them, for example into **version vectors** with one entry per replica rather than per client.

:::example Reading causality from vectors
**Problem.** Three replicas of a shopping cart hold versions stamped $X=(2,1,0)$, $Y=(2,0,1)$ and
$Z=(3,1,1)$. Which versions can be thrown away, and which must be shown to the user to merge?

**Plan.** A version can be discarded if it happened before another version we keep, because the later
one already incorporates it. Concurrent versions are genuine conflicts.

**Solution.**

1. Compare $X$ and $Y$: $X[1]=1 > 0 = Y[1]$ but $X[2]=0 < 1 = Y[2]$. Neither dominates: $X \parallel Y$.
2. Compare $X$ and $Z$: $2\le3$, $1\le1$, $0\le1$ and they differ, so $X < Z$.
3. Compare $Y$ and $Z$: $2\le3$, $0\le1$, $1\le1$, so $Y < Z$.
4. $Z$ dominates both, so $X$ and $Y$ can be discarded and $Z$ is the single current version.

**Check.** If $Z$ had been $(3,1,0)$ instead, $Y$'s third entry 1 would exceed it, making
$Y \parallel Z$, and the user's cart would have two concurrent versions to merge. Dynamo's cart
merged them by taking the union of items, which is why deleted items occasionally reappeared.
:::

:::aside Hybrid logical clocks
Lamport timestamps carry no information about real time, which is inconvenient for queries like
"read the database as it was at 10:00". A **hybrid logical clock** (Kulkarni and colleagues, 2014)
pairs the physical time with a small logical counter: it stays close to the wall clock, never goes
backwards, and still satisfies the clock condition. CockroachDB and several other databases use
hybrid logical clocks to timestamp transactions.
:::

## Causal delivery

Vector clocks let us enforce a useful guarantee on group messages. Suppose every process **broadcasts**
its updates to all others. **Causal delivery** means: if the broadcast of $m$ happened before the
broadcast of $m'$, then every process delivers $m$ before $m'$. Without it, a reader can see the
answer before the question: "Yes, I'll come" before "Who wants to come to dinner?".

The trick is to count only broadcasts in the vector: $V[j]$ = number of messages from process $j$
delivered so far. Process $i$ stamps its $k$-th broadcast with its vector after setting $V[i] = k$. A
receiver $i$ holding vector $D$ (what it has delivered) may deliver a message from $j$ stamped $V$ only
when

$$V[j] = D[j] + 1 \quad\text{and}\quad V[k] \le D[k] \text{ for every } k \ne j.$$

The first condition says it is the next message from $j$; the second says the receiver has already
delivered everything $j$ had seen when it sent. Messages that fail the test wait in a buffer. You will
implement this in the last exercise.

:::warning Common mistakes
1. **Ordering events across machines by wall-clock timestamps.** Clock skew makes such orders wrong
   whenever events are closer together than the skew. Use logical clocks for causality, and treat
   physical time as approximate.
2. **Forgetting to tick on a receive.** The rule is $\max(\text{local}, \text{received}) + 1$, not just
   the maximum. Without the $+1$ the receive can share a timestamp with the send, breaking the clock
   condition.
3. **Concluding causality from Lamport timestamps.** $L(a) < L(b)$ does not mean $a$ caused $b$. Only
   vector clocks (or explicit dependency tracking) detect concurrency.
4. **Comparing vectors by their sum or lexicographically.** $(2,0,1)$ and $(1,3,0)$ are concurrent;
   neither sums nor dictionary order can tell you that. Compare every entry.
5. **Measuring timeouts with the time-of-day clock.** NTP can step it backwards. Use a monotonic clock.
6. **Ignoring NTP's error bound.** An offset estimate is only good to within half the round-trip delay.
:::

:::quiz Quick check
- q: "Process P has Lamport clock 7 and receives a message stamped 4. What timestamp does the receive event get?"
  options: ["5", "7", "8", "12"]
  answer: C
  solution: |
    1. On receipt, the receiver takes the maximum of its own counter and the carried timestamp: max(7, 4) = 7.
    2. Then it ticks: 7 + 1 = **8**.
    3. A (4 + 1) ignores the receiver's own history; B forgets to tick, so the receive would share a value with P's previous event; D adds the two numbers, which is not a rule at all.
- q: "Which pairs of vector timestamps are concurrent? Select all that apply."
  type: multi
  options: ["(1,2,0) and (2,1,0)", "(1,1,0) and (2,1,0)", "(0,0,3) and (1,1,1)", "(2,2,2) and (2,2,2)"]
  answer: [A, C]
  solution: |
    1. A: first entry 1 < 2, second entry 2 > 1. Neither dominates: concurrent.
    2. B: every entry of (1,1,0) is at most the matching entry of (2,1,0) and they differ, so the first happened before the second.
    3. C: third entry 3 > 1 but first entry 0 < 1: concurrent.
    4. D: identical vectors are the same event, not concurrent events.
- q: "Lamport timestamps satisfy L(a) < L(b). What can you conclude?"
  options: ["a happened before b", "b did not happen before a", "a and b are concurrent", "a and b are in the same process"]
  answer: B
  solution: |
    1. The clock condition says: if b → a then L(b) < L(a).
    2. Its contrapositive: if L(b) is not less than L(a), then b did not happen before a. Here L(a) < L(b), so L(b) < L(a) is false, hence **b did not happen before a**.
    3. A is the classic mistake: a may be concurrent with b. C is too strong: a may also have happened before b. D has nothing to do with timestamps.
- q: "An NTP sample gives a round-trip delay of 60 ms. What is the largest possible error in the offset estimate from that sample?"
  options: ["15 ms", "30 ms", "60 ms", "120 ms"]
  answer: B
  solution: |
    1. The offset formula assumes the request and reply took equal time.
    2. In the worst case all 60 ms of delay was in one direction; the estimate is then off by half the delay.
    3. So the error is at most δ/2 = **30 ms**. That is why NTP prefers samples with small delays.
:::

## Exercises

:::exercise [easy] Lamport's two rules
Write `tick(clock)` returning the timestamp of a local or send event, and `on_receive(clock, carried)`
returning the timestamp of a receive event, for a process whose Lamport counter is currently `clock`.

```python starter
def tick(clock):
    pass

def on_receive(clock, carried):
    pass
```

```python tests
assert tick(0) == 1
assert tick(41) == 42
assert on_receive(7, 4) == 8, "max(7, 4) + 1"
assert on_receive(3, 10) == 11, "jump past the sender"
assert on_receive(5, 5) == 6
# The clock condition: a receive is always later than its send.
for c in range(10):
    for t in range(10):
        assert on_receive(c, t) > t and on_receive(c, t) > c
```

:::solution
```python
def tick(clock):
    return clock + 1

def on_receive(clock, carried):
    return max(clock, carried) + 1
```
A local event or a send just advances the counter. A receive must be later than everything the
process has done (`clock`) and later than the send (`carried`), so it takes the larger and adds one.
:::
:::

:::exercise [easy] Compare two vector timestamps
Write `vc_compare(v, w)` returning `"before"` if $v < w$, `"after"` if $v > w$, `"equal"` if they are
the same, and `"concurrent"` otherwise.

```python starter
def vc_compare(v, w):
    pass
```

```python tests
assert vc_compare((1, 0, 0), (1, 1, 0)) == "before"
assert vc_compare((2, 1, 3), (1, 1, 3)) == "after"
assert vc_compare((2, 2), (2, 2)) == "equal"
assert vc_compare((1, 2, 0), (2, 1, 0)) == "concurrent"
assert vc_compare((0, 0, 3), (1, 1, 1)) == "concurrent"
assert vc_compare([0, 0], [0, 1]) == "before", "lists work too"
```

:::solution
```python
def vc_compare(v, w):
    le = all(a <= b for a, b in zip(v, w))
    ge = all(a >= b for a, b in zip(v, w))
    if le and ge:
        return "equal"
    if le:
        return "before"
    if ge:
        return "after"
    return "concurrent"
```
$v \le w$ and $w \le v$ together mean every entry is equal. If only one direction holds, that
direction decides. If neither holds, some entry is bigger in $v$ and another is bigger in $w$: each
vector "knows" something the other does not, which is precisely concurrency.
:::
:::

:::exercise [medium] Pick the best NTP sample
Write `ntp(t1, t2, t3, t4)` returning `(offset, delay)` as in the lesson, and `best_offset(samples)`
that takes a list of `(t1, t2, t3, t4)` tuples and returns `(offset, error_bound)` from the sample
with the smallest delay, where `error_bound` is half that delay.

```python starter
def ntp(t1, t2, t3, t4):
    pass

def best_offset(samples):
    pass
```

```python tests
o, d = ntp(1000.000, 1000.530, 1000.532, 1000.042)
assert abs(o - 0.510) < 1e-9 and abs(d - 0.040) < 1e-9
samples = [
    (0.0, 5.10, 5.11, 0.30),   # delay 0.29
    (1.0, 6.06, 6.07, 1.08),   # delay 0.07
    (2.0, 7.20, 7.21, 2.41),   # delay 0.40
]
o, err = best_offset(samples)
assert abs(o - 5.025) < 1e-9, o
assert abs(err - 0.035) < 1e-9, err
assert best_offset([(0, 0, 0, 0)]) == (0, 0)
```

:::hint
Compute `ntp(*s)` for each sample and use `min` with a `key` on the delay.
:::

:::solution
```python
def ntp(t1, t2, t3, t4):
    offset = ((t2 - t1) + (t3 - t4)) / 2
    delay = (t4 - t1) - (t3 - t2)
    return offset, delay

def best_offset(samples):
    offset, delay = min((ntp(*s) for s in samples), key=lambda od: od[1])
    return offset, delay / 2
```
The offset estimate can be wrong by up to half the round trip, because we cannot know how the delay
split between the two directions. A sample that crossed the network quickly leaves little room for
asymmetry, so it is the most trustworthy. For the second sample, offset is
$((5.06) + (4.99))/2 = 5.025$ s with error at most $0.035$ s.
:::
:::

:::exercise [medium] Stamp a whole trace with Lamport clocks
A trace is a dict from process name to its list of events, in order. Each event is `("local",)`,
`("send", msg_id)` or `("recv", msg_id)`. Write `lamport(trace)` returning a dict mapping
`(process, index)` to the event's Lamport timestamp. A receive can only be processed after its send,
so you need to schedule: repeatedly process the next event of any process that is not blocked on a
message that has not been sent yet. Raise `ValueError` if the trace can never finish.

```python starter
def lamport(trace):
    pass
```

```python tests
trace = {
    "A": [("local",), ("send", "m1"), ("local",)],
    "B": [("local",), ("recv", "m1"), ("send", "m2")],
    "C": [("local",), ("recv", "m2")],
}
L = lamport(trace)
assert L[("A", 0)] == 1 and L[("A", 1)] == 2 and L[("A", 2)] == 3
assert L[("B", 0)] == 1 and L[("B", 1)] == 3 and L[("B", 2)] == 4
assert L[("C", 0)] == 1 and L[("C", 1)] == 5
assert len(L) == 8
bad = {"A": [("recv", "x")], "B": [("recv", "y")]}
try:
    lamport(bad)
except ValueError:
    pass
else:
    raise AssertionError("a trace waiting on unsent messages must raise ValueError")
```

:::hint
Keep, per process, the index of its next event and its current clock, plus a dict `sent` from message
id to the timestamp it carries. Loop: for each process, while its next event exists and is not a
`recv` of a message missing from `sent`, process it. If a full pass makes no progress and events
remain, raise.
:::

:::solution
```python
def lamport(trace):
    pos = {p: 0 for p in trace}
    clock = {p: 0 for p in trace}
    sent, out = {}, {}
    remaining = sum(len(evs) for evs in trace.values())
    while remaining:
        progress = False
        for p, evs in trace.items():
            while pos[p] < len(evs):
                ev = evs[pos[p]]
                if ev[0] == "recv":
                    if ev[1] not in sent:
                        break                              # blocked
                    clock[p] = max(clock[p], sent[ev[1]]) + 1
                else:
                    clock[p] += 1
                    if ev[0] == "send":
                        sent[ev[1]] = clock[p]
                out[(p, pos[p])] = clock[p]
                pos[p] += 1
                remaining -= 1
                progress = True
        if not progress:
            raise ValueError("trace is blocked: some receive has no matching send")
    return out
```
The result does not depend on the order in which we visit processes, because each event's timestamp
depends only on its own process's previous event and, for a receive, the matching send: exactly the
events that happen before it. That is a nice sanity check that Lamport clocks capture causality and
nothing else. In the example, $m_1$ carries 2, so B's receive is $\max(1, 2) + 1 = 3$.
:::
:::

:::exercise [hard] Find every concurrent pair
Using the same trace format, write `vector(trace)` returning a dict from `(process, index)` to a tuple
vector timestamp, with processes ordered by `sorted(trace)`. Then write `concurrent_pairs(trace)`
returning the sorted list of pairs `(e, f)` with `e < f` (comparing the `(process, index)` tuples) such
that the events are concurrent.

```python starter
def vector(trace):
    pass

def concurrent_pairs(trace):
    pass
```

```python tests
trace = {
    "A": [("local",), ("send", "m1"), ("local",)],
    "B": [("local",), ("recv", "m1"), ("send", "m2")],
    "C": [("local",), ("recv", "m2")],
}
V = vector(trace)
assert V[("A", 1)] == (2, 0, 0)
assert V[("B", 1)] == (2, 2, 0)
assert V[("C", 1)] == (2, 3, 2)
assert V[("A", 2)] == (3, 0, 0)
pairs = concurrent_pairs(trace)
assert (("A", 2), ("B", 2)) in pairs, "a3 and b3 are concurrent"
assert (("A", 0), ("C", 1)) not in pairs, "a1 happened before c2"
assert (("A", 0), ("C", 0)) in pairs
assert len(pairs) == 12, len(pairs)
```

:::hint
Copy the scheduling loop from the previous exercise but keep a list per process instead of an
integer. Then check every pair of events with a vector comparison. Two events of the same process are
never concurrent, and your comparison will confirm it.
:::

:::solution
```python
from itertools import combinations

def vector(trace):
    names = sorted(trace)
    idx = {p: k for k, p in enumerate(names)}
    pos = {p: 0 for p in trace}
    vc = {p: [0] * len(names) for p in trace}
    sent, out = {}, {}
    remaining = sum(len(evs) for evs in trace.values())
    while remaining:
        progress = False
        for p in names:
            evs = trace[p]
            while pos[p] < len(evs):
                ev = evs[pos[p]]
                if ev[0] == "recv":
                    if ev[1] not in sent:
                        break
                    vc[p] = [max(a, b) for a, b in zip(vc[p], sent[ev[1]])]
                vc[p][idx[p]] += 1
                if ev[0] == "send":
                    sent[ev[1]] = tuple(vc[p])
                out[(p, pos[p])] = tuple(vc[p])
                pos[p] += 1
                remaining -= 1
                progress = True
        if not progress:
            raise ValueError("blocked trace")
    return out

def concurrent_pairs(trace):
    V = vector(trace)
    pairs = []
    for e, f in combinations(sorted(V), 2):
        v, w = V[e], V[f]
        if not all(a <= b for a, b in zip(v, w)) and not all(a >= b for a, b in zip(v, w)):
            pairs.append((e, f))
    return pairs

print(concurrent_pairs({"A": [("local",), ("send", "m1"), ("local",)],
                        "B": [("local",), ("recv", "m1"), ("send", "m2")],
                        "C": [("local",), ("recv", "m2")]}))
```
Because $a \parallel b \iff V(a) \parallel V(b)$, comparing vectors finds exactly the concurrent pairs,
which Lamport clocks cannot do. Of the 28 pairs of the 8 events, 12 are concurrent: $c_1$ with all
three events of A and all three of B (C hears nothing until $c_2$), $b_1$ with $a_1$, $a_2$ and $a_3$,
and $a_3$ with $b_2$, $b_3$ and $c_2$ (A hears nothing after sending $m_1$).
:::
:::

:::exercise [hard] Causal broadcast delivery
Implement `CausalReceiver(i, n)` for process `i` of `n`. Its method `receive(sender, stamp, payload)`
is called when a broadcast arrives from the network (possibly out of causal order). It returns the
list of payloads that become deliverable, in delivery order, using the rule from the lesson: a message
from `j` with stamp `V` is deliverable when `V[j] == D[j] + 1` and `V[k] <= D[k]` for all `k != j`,
where `D` counts messages delivered from each process. Delivering a message increments `D[j]` and may
unblock buffered messages.

```python starter
class CausalReceiver:
    def __init__(self, i, n):
        pass

    def receive(self, sender, stamp, payload):
        pass
```

```python tests
r = CausalReceiver(2, 3)                  # process 2 of 0, 1, 2
# Process 0 asks a question; process 1 answers after seeing it.
q = (0, (1, 0, 0), "Who wants dinner?")
a = (1, (1, 1, 0), "Me!")
assert r.receive(*a) == [], "the answer depends on the question: buffer it"
assert r.receive(*q) == ["Who wants dinner?", "Me!"]
# Two messages from the same sender arriving in reverse order.
r2 = CausalReceiver(1, 2)
assert r2.receive(0, (2, 0), "second") == []
assert r2.receive(0, (1, 0), "first") == ["first", "second"]
# Concurrent messages are delivered as soon as they arrive.
r3 = CausalReceiver(2, 3)
assert r3.receive(1, (0, 1, 0), "x") == ["x"]
assert r3.receive(0, (1, 0, 0), "y") == ["y"]
```

:::hint
Store buffered messages in a list. After adding one, loop: find any buffered message that is
deliverable, deliver it (append its payload, increment `D[sender]`), remove it, and repeat until a full
scan finds nothing deliverable.
:::

:::solution
```python
class CausalReceiver:
    def __init__(self, i, n):
        self.i = i
        self.D = [0] * n
        self.buffer = []

    def deliverable(self, sender, stamp):
        if stamp[sender] != self.D[sender] + 1:
            return False
        return all(stamp[k] <= self.D[k] for k in range(len(self.D)) if k != sender)

    def receive(self, sender, stamp, payload):
        self.buffer.append((sender, stamp, payload))
        out = []
        found = True
        while found:
            found = False
            for m in self.buffer:
                if self.deliverable(m[0], m[1]):
                    self.buffer.remove(m)
                    self.D[m[0]] += 1
                    out.append(m[2])
                    found = True
                    break
        return out
```
The answer `(1, 1, 0)` says "when I sent this I had delivered one message from process 0". Our
receiver has delivered none, so it must wait. When the question arrives it is deliverable, and
delivering it makes the buffered answer deliverable in turn. Concurrent messages, like `x` and `y` at
the end, have no dependency on each other and go straight through. This is the basis of causally
consistent replication, which lesson 6 returns to.
:::
:::

:::summary
- Physical clocks **drift** (tens of ppm is typical), so clocks on different machines disagree by a
  **skew**. NTP estimates the offset as $((t_2-t_1)+(t_3-t_4))/2$ with error at most half the
  round-trip delay.
- Never order events on different machines by wall-clock time when correctness depends on it; use
  monotonic clocks for timeouts.
- **Happens-before** ($\to$) captures potential causality: process order, send before receive, and
  transitivity. Events with no causal path between them are **concurrent**.
- **Lamport clocks** (tick; on receive take max and tick) guarantee $a \to b \Rightarrow L(a) < L(b)$;
  with a tie-break by process they give a total order consistent with causality, but cannot detect
  concurrency.
- **Vector clocks** (tick own entry; on receive take element-wise max and tick) characterise causality
  exactly: $a \to b \iff V(a) < V(b)$. They cost one entry per process.
- Vector timestamps enable **causal delivery**: buffer a message until everything its sender had seen
  has been delivered.
:::
