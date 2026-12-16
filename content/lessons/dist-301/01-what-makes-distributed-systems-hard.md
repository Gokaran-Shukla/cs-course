---
title: "What makes distributed systems hard"
minutes: 80
objectives:
  - "Explain what a distributed system is, why we build them, and why partial failure is their defining difficulty"
  - "Build and use a deterministic simulated network with delays, losses, duplicates, partitions and crashes"
  - "Classify node, network and timing failures, and state which assumptions a protocol makes"
  - "Explain why a timeout cannot distinguish a slow machine from a dead one, and tune a heartbeat failure detector"
  - "State the Two Generals and FLP impossibility results and what they mean for real systems"
---

You press **Pay** in a banking app. The app sends "transfer 100 riyals to Sara" to the bank's
server and waits. Two seconds pass, then five, then the app shows *Request timed out*. Did the
money move? Perhaps the request was lost on the way and nothing happened. Perhaps the server did the
transfer and the *reply* was lost. Perhaps the server is still working on it. Perhaps it crashed
halfway through. From where the app sits, all four look exactly the same: silence. If the app tries
again, Sara might be paid twice; if it gives up, she might not be paid at all. This one small
question, "what happened on the other machine?", is the heart of distributed systems, and this
module is about answering it carefully.

## What a distributed system is, and why we build them

A **distributed system** is a set of computers (**nodes**) that cooperate by sending each other
**messages** over a network, and that share no memory and no clock. Leslie Lamport's famous joke
captures the experience: *"A distributed system is one in which the failure of a computer you didn't
even know existed can render your own computer unusable."*

In sys-241 you met processes on one machine that cooperate through shared memory and locks. There,
if the machine dies, everything dies together, and a lock is either held or not. In net-250 you saw
that the network between machines loses, delays, duplicates and reorders packets, and that TCP hides
some of this inside one connection. A distributed system combines the two: many processes, each
with its own memory, talking over that unreliable network. We put up with the difficulty for four
reasons:

| Reason | Example |
|---|---|
| **Scale**: the work or data is too big for one machine | a web index of hundreds of billions of pages |
| **Fault tolerance**: keep working when a machine dies | a database with three copies of every record |
| **Latency**: put data close to users | serving Riyadh users from a nearby data centre |
| **Inherent distribution**: the parties are in different places | banks settling payments with each other |

The defining difficulty is **partial failure**. On one computer, a crash usually takes the whole
program down, which is simple to reason about. In a distributed system, some parts fail while others
carry on, and the parts that carry on often *cannot tell* which parts failed. Every hard problem in
this module (agreeing on time, retrying safely, keeping copies identical, electing a leader) is hard
because of partial failure plus uncertainty.

:::definition The eight fallacies of distributed computing
Peter Deutsch and colleagues at Sun Microsystems listed assumptions that newcomers make and that
are all false: (1) the network is reliable; (2) latency is zero; (3) bandwidth is infinite; (4) the
network is secure; (5) the topology does not change; (6) there is one administrator; (7) transport
cost is zero; (8) the network is homogeneous. Code written as if any of them held tends to work in
testing and fail in production.
:::

Partial failure is not rare at scale. If each machine fails independently with probability $p$ on a
given day, the chance that *at least one* of $n$ machines fails that day is

$$P(\text{some failure}) = 1 - (1 - p)^n .$$

```python run
p = 1 / 1000                     # one failure per machine every ~3 years
for n in (1, 10, 100, 1000, 10000):
    print(f"{n:6} machines: P(at least one fails today) = {1 - (1 - p) ** n:.3f}")
```

With ten thousand machines, a failure *today* is practically certain. Big systems therefore treat
failure as a normal event to be handled by software, not an emergency for a human.

:::example How many disks die each day?
**Problem.** A storage cluster has 20,000 hard disks. Each disk has an **annualised failure rate**
(AFR) of 2%: on average 2% of disks fail per year. How many disk failures should the operators
expect per day, and what is the chance of a day with no failure at all?

**Plan.** Expected failures per year is AFR times the number of disks; divide by 365. For "no
failure today", treat each disk as failing today with probability $p = 0.02/365$, independently.

**Solution.**

1. Failures per year: $0.02 \times 20000 = 400$.
2. Failures per day: $400 / 365 \approx 1.10$.
3. Per-disk daily probability: $p = 0.02/365 \approx 5.48\times10^{-5}$.
4. $P(\text{no failure today}) = (1-p)^{20000} \approx e^{-20000p} = e^{-1.10} \approx 0.33$.

```python run
afr, disks = 0.02, 20000
per_day = afr * disks / 365
p = afr / 365
print(f"expected failures per day: {per_day:.2f}")
print(f"P(no failure today)      : {(1 - p) ** disks:.3f}")
```

**Check.** The expected count (about 1.1) and the chance of a quiet day (about one in three) agree:
for rare independent events, the count is roughly Poisson with mean 1.1, and $e^{-1.1}\approx 0.33$.
So on two days out of three, *something* in the cluster breaks. Replacing disks is a daily job, and
the software must re-copy the lost data without anyone noticing.
:::

## A deterministic simulated network

To study distributed algorithms you need to *watch* them fail, again and again, in exactly the same
way until you understand what went wrong. Real networks are useless for this: a bug that appears
once in ten thousand runs will not appear when you look. So, throughout this module, we run our
nodes inside a **simulated network** driven by a seeded random number generator. It is a
**discrete-event simulation**, the same technique you used for queues in net-250: a priority queue
of future events ordered by time, processed one by one.

Our simulator can do everything a real network does to messages, and more:

* **delay**: each message takes a random time from a chosen range;
* **loss**: each message is dropped with a chosen probability;
* **duplication**: a message is occasionally delivered twice;
* **reordering**: follows automatically from random delays;
* **partitions**: groups of nodes that cannot reach each other;
* **crashes**: a crashed node sends and receives nothing.

Because the generator is seeded, the same seed replays the same run exactly: same delays, same
losses, same order. That is **determinism**, and it is the most valuable debugging tool in this
field.

```python run
import heapq, random

class Net:
    """A deterministic simulated network: the same seed always gives the same run."""
    def __init__(self, seed=1, delay=(1, 10), drop=0.0, dup=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop, self.dup = delay, drop, dup
        self.now, self.queue, self.seq = 0, [], 0
        self.nodes, self.crashed, self.blocked = {}, set(), set()

    def add(self, node):
        self.nodes[node.name] = node
        node.net = self

    def _push(self, t, kind, dst, src, msg):
        self.seq += 1                                   # tie-breaker keeps order stable
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))

    def send(self, src, dst, msg):
        if src in self.crashed:
            return
        if self.rng.random() < self.drop:               # the message is lost
            return
        copies = 2 if self.rng.random() < self.dup else 1
        for _ in range(copies):
            self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)

    def set_timer(self, name, after, msg):
        self._push(self.now + after, "timer", name, name, msg)

    def crash(self, name):
        self.crashed.add(name)

    def partition(self, *groups):
        self.blocked = {(a, b) for g in groups for h in groups if g is not h
                        for a in g for b in h}

    def heal(self):
        self.blocked = set()

    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, kind, dst, src, msg = heapq.heappop(self.queue)
            self.now = t
            if dst in self.crashed:
                continue                                # a crashed node hears nothing
            if kind == "msg":
                if (src, dst) not in self.blocked:      # partitions cut links on delivery
                    self.nodes[dst].on_message(src, msg)
            else:
                self.nodes[dst].on_timer(msg)
        self.now = until

class Node:
    def __init__(self, name):
        self.name = name
    def send(self, dst, msg):
        self.net.send(self.name, dst, msg)
    def on_message(self, src, msg):
        pass
    def on_timer(self, msg):
        pass

# --- a tiny experiment: A pings B five times over a lossy, slow network ---
class Pinger(Node):
    def on_timer(self, n):
        print(f"t={self.net.now:3}  A sends ping {n}")
        self.send("B", ("ping", n))
        if n < 5:
            self.net.set_timer(self.name, 5, n + 1)
    def on_message(self, src, msg):
        print(f"t={self.net.now:3}  A got {msg}")

class Ponger(Node):
    def on_message(self, src, msg):
        print(f"t={self.net.now:3}  B got {msg}, replies")
        self.send("A", ("pong", msg[1]))

for seed in (1, 2):
    print("seed", seed)
    net = Net(seed=seed, delay=(1, 20), drop=0.2)
    net.add(Pinger("A")); net.add(Ponger("B"))
    net.set_timer("A", 0, 1)
    net.run(until=100)
```

Read the two traces slowly. With seed 1, pings 1 and 3 vanish and A never learns why. With seed 2,
ping 3 overtakes ping 2, and the pong for ping 1 is lost even though B did its work. Run the block
again: the traces are identical, because the seed fixes every random choice. Change a seed and you
get a new, equally repeatable world.

A node in this style is an **event handler**: it reacts to a message (`on_message`) or to a timer it
set earlier (`on_timer`), may send messages and set timers, and then returns. It never blocks or
sleeps. This **event-driven** structure is how real servers built on `select`, `epoll` or
`asyncio` work (net-250, lesson 3), and it makes simulation easy, because the simulator decides
which event happens next.

:::note Why not threads?
In sys-241 you simulated concurrency with threads and saw that the interleaving changes from run to
run. That nondeterminism is exactly what we want to avoid here. A single-threaded event loop with a
seeded scheduler explores *one* interleaving per seed, and we can explore many interleavings simply by
trying many seeds. Industrial teams do the same: the FoundationDB database was famously developed
inside a deterministic simulator of this kind, and the MIT 6.5840 (formerly 6.824) labs test student
Raft implementations against a simulated network that drops, delays and partitions.
:::

## Failure models

A protocol is only correct *with respect to* the failures it assumes. Saying "my system tolerates
failures" means nothing until you say which. These are the standard **failure models**, from mild
to severe.

**Node failures.**

| Model | What a faulty node may do |
|---|---|
| **Crash-stop** (fail-stop) | halt at some moment and never act again |
| **Crash-recovery** | halt, then restart later, keeping what was on disk but losing memory |
| **Omission** | fail to send or receive some messages, but otherwise follow the protocol |
| **Byzantine** (arbitrary) | anything at all: send wrong or contradictory messages, lie, collude |

Byzantine faults cover bugs, corrupted memory and malicious attackers; tolerating $f$ of them needs
at least $3f+1$ nodes, against $2f+1$ for crash faults. Most data-centre systems assume
crash-recovery, which is why they write important state to disk before acting on it (as the
journaling of sys-241, lesson 8, does). Blockchains assume Byzantine faults.

**Network failures.** Messages may be lost, delayed, duplicated or reordered, and the network may
**partition**: split into groups that can talk within themselves but not with each other. A
partition is indistinguishable from "all the other nodes crashed" from inside one group. A
**reliable link** (what TCP gives one connection while it lasts) delivers each message exactly once
and in order, but TCP connections themselves break and time out, and a new connection knows nothing
about messages lost from the old one.

**Timing assumptions.** These matter just as much.

| Model | Assumption | Realistic? |
|---|---|---|
| **Synchronous** | known upper bounds on message delay and on processing speed | only in special hardware (for example, aircraft buses) |
| **Asynchronous** | no bounds at all: a message can take any finite time | safe but very pessimistic |
| **Partially synchronous** | bounds exist and hold *most* of the time, but are sometimes violated for a while | how real networks behave |

Most practical protocols, including Raft (lesson 5), are designed so that **safety** never depends on
timing (nothing bad happens even if the network is arbitrarily slow) while **liveness** (something
good eventually happens) needs the partially synchronous assumption that the network eventually
calms down.

:::definition Safety and liveness
A **safety** property says *nothing bad ever happens*: "two nodes never both believe they are
leader in the same term", "a committed write is never lost". A violation happens at a specific
moment you can point to. A **liveness** property says *something good eventually happens*: "every
request eventually gets a reply", "a leader is eventually elected". No finite observation proves a
liveness violation, because the good thing might still come later.
:::

## You cannot tell slow from dead

Suppose node M must take over when node W crashes. M cannot look inside W. All it can do is wait for
messages. A common design is a **heartbeat**: W sends "I'm alive" every 10 time units, and M
**suspects** W has failed if it hears nothing for longer than some **timeout** $T$. A component that
produces such suspicions is called a **failure detector**.

The trouble is choosing $T$. A short timeout notices crashes quickly but raises **false alarms**
whenever heartbeats are merely slow or lost. A long timeout rarely raises false alarms but leaves the
system broken for longer after a real crash. In an asynchronous network there is *no* value of $T$
that is always right, because a message can always be delayed longer than any $T$. Let us measure the
trade-off.

```python run
import heapq, random

class Net:
    def __init__(self, seed=1, delay=(1, 10), drop=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop = delay, drop
        self.now, self.queue, self.seq = 0, [], 0
        self.nodes, self.crashed = {}, set()
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if src in self.crashed or self.rng.random() < self.drop:
            return
        self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)
    def set_timer(self, name, after, msg):
        self._push(self.now + after, "timer", name, name, msg)
    def crash(self, name):
        self.crashed.add(name)
    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, kind, dst, src, msg = heapq.heappop(self.queue)
            self.now = t
            if dst in self.crashed:
                continue
            if kind == "msg":
                self.nodes[dst].on_message(src, msg)
            else:
                self.nodes[dst].on_timer(msg)
        self.now = until

class Worker:
    def __init__(self, name): self.name = name
    def on_timer(self, msg):
        self.net.send(self.name, "M", "heartbeat")
        self.net.set_timer(self.name, 10, "tick")      # every 10 time units

class Monitor:
    def __init__(self, name, timeout):
        self.name, self.timeout = name, timeout
        self.last, self.suspected = 0, False
        self.false_alarms, self.detected_at = 0, None
    def on_message(self, src, msg):
        self.last = self.net.now
        self.suspected = False                          # it was alive after all
    def on_timer(self, msg):
        if not self.suspected and self.net.now - self.last > self.timeout:
            self.suspected = True
            if self.net.now < CRASH_TIME:
                self.false_alarms += 1
            elif self.detected_at is None:
                self.detected_at = self.net.now
        self.net.set_timer(self.name, 1, "check")       # look again in 1 unit

CRASH_TIME = 2000
for timeout in (15, 25, 40, 80):
    net = Net(seed=4, delay=(1, 30), drop=0.05)
    w, m = Worker("W"), Monitor("M", timeout)
    net.add(w); net.add(m)
    net.set_timer("W", 0, "tick"); net.set_timer("M", 0, "check")
    net.run(until=CRASH_TIME)
    net.crash("W")                                       # the real crash
    net.run(until=CRASH_TIME + 500)
    print(f"timeout {timeout:3}: false alarms before the crash = {m.false_alarms:3}, "
          f"crash noticed {m.detected_at - CRASH_TIME} time units after it happened")
```

With a timeout of 15 the monitor cried wolf 50 times in 2,000 time units; at 40 it never did on this
run, but took 64 units to notice the real crash (heartbeats already in flight kept arriving for
a while after W died). There is no free lunch: **detection speed and accuracy trade off against each
other**, and the right balance depends on what a false alarm costs. If a false alarm triggers an
expensive failover, or worse, lets two nodes both act as leader, you want a long timeout and a
protocol that stays *safe* even when the detector is wrong.

:::example Choosing a heartbeat timeout from measurements
**Problem.** You log the gaps between consecutive heartbeats from a healthy server. Pick a timeout
that would have raised no false alarm on this data, with a safety margin, and say how long a real
crash would then take to notice.

**Plan.** A false alarm happens exactly when some gap exceeds the timeout. So the timeout must exceed
the largest gap seen. Real networks have heavier tails than any sample, so add a margin, for
example the mean plus a few standard deviations, whichever is larger.

**Solution.**

1. Compute the largest gap, the mean $\mu$ and standard deviation $\sigma$ of the gaps.
2. Take $T = \max(\text{largest gap},\ \mu + 4\sigma)$ and round up.
3. A crash is noticed at most $T$ after the last heartbeat, so the worst-case detection time is
   about $T$ (plus the checking interval).

```python run
import statistics
gaps = [10, 11, 9, 10, 14, 10, 9, 22, 10, 11, 10, 9, 10, 31, 10, 12, 9, 10, 10, 11]
mu, sigma, worst = statistics.mean(gaps), statistics.pstdev(gaps), max(gaps)
T = max(worst, mu + 4 * sigma)
print(f"mean {mu:.1f}, std {sigma:.1f}, largest gap {worst}")
print(f"chosen timeout T = {T:.1f}  (round up to {int(T) + 1})")
print("false alarms on this data:", sum(g > T for g in gaps))
```

**Check.** The largest gap, 31, came from a single slow heartbeat, and $\mu + 4\sigma \approx 32.7$
is slightly larger, so $T = 33$ covers it and no gap in the sample exceeds it. The cost is that a real
crash takes up to about 33 units to notice, more than three heartbeat periods. If you think the
sample has not yet seen the worst delays, take a larger multiple of $\sigma$.
Systems such as Cassandra and Akka use a refinement of this idea, the **phi accrual failure
detector** (Hayashibara and colleagues, 2004), which turns the observed gap distribution into a
continuous "suspicion level" rather than a yes/no answer.
:::

## Two impossibility results

Two famous theorems put hard limits on what any protocol can achieve. You will use them to recognise
impossible requirements before wasting time on them.

### The Two Generals problem

Two armies, led by generals A and B, are camped on hills either side of a valley. They win only if
both attack at the same time. Their only means of communication is a messenger who must cross the
valley and may be captured. A sends "attack at dawn"; but A does not know whether it arrived, so B
sends back an acknowledgement; but B does not know whether *that* arrived, so A acknowledges the
acknowledgement, and so on.

**Claim**: no protocol with a finite number of messages guarantees that both generals make the same
decision. **Proof sketch**: take a protocol that always works and consider a run in which every
message arrives. Remove the last message. Its sender cannot tell whether it arrived, so it must act
the same either way; the receiver might act differently without it, but if the protocol still
works, the last message was unnecessary. Repeating this removes every message, leaving a protocol
that works with no communication at all, which is absurd.

The simulation below plays the obvious "ack the ack" protocol with $k$ messages: each general
attacks only if every message addressed to it arrived. Losing the final message always leaves one
general attacking alone.

```python run
import random

def play(k, p, rng):
    """k messages alternate A->B, B->A, ...; each is lost with probability p.
    Return (A attacks?, B attacks?)."""
    received = {"A": set(), "B": set()}
    for i in range(1, k + 1):
        if rng.random() < p:
            break                         # captured: the protocol stalls here
        received["B" if i % 2 == 1 else "A"].add(i)
    need_a = {i for i in range(1, k + 1) if i % 2 == 0}
    need_b = {i for i in range(1, k + 1) if i % 2 == 1}
    return need_a <= received["A"], need_b <= received["B"]

rng = random.Random(3)
p = 0.1
for k in (1, 2, 4, 8, 16):
    runs = 100_000
    disagree = sum(a != b for a, b in (play(k, p, rng) for _ in range(runs)))
    exact = (1 - p) ** (k - 1) * p      # first loss is exactly the last message
    print(f"k={k:2}: disagreement in {disagree / runs:.4f} of runs (formula {exact:.4f})")
```

More messages make disagreement rarer but never impossible. Real systems live with this: TCP's
connection close, for example, uses a timed wait rather than a perfect handshake. The practical
lesson is about the payment in the opening hook: **over a lossy network the sender of the last
message can never be sure it arrived**, so protocols must be designed so that uncertainty is
harmless, typically by making operations safe to retry (lesson 3).

### The FLP result

In 1985 Fischer, Lynch and Paterson proved a deeper result, known as **FLP**: in an *asynchronous*
system where even *one* node may crash, no deterministic protocol can guarantee that the nodes always
reach **consensus** (agree on one value) in bounded time, even if no message is ever lost. The
intuition is the slow-or-dead problem: a node waiting for a vote cannot tell a crashed voter from a
slow one, and an adversarial scheduler can always delay exactly the message that would have decided
the outcome.

FLP does not say consensus is useless; Raft and Paxos (lesson 5) run in production everywhere. It
says something must give. They give up *guaranteed termination*: they are always **safe** (never
decide two different values) but only **live** when the network behaves well enough for long
enough, which in practice it usually does. Randomised timeouts make the bad schedules vanishingly
unlikely.

:::aside CAP in one paragraph
You will meet the **CAP theorem** (Brewer, 2000; proved by Gilbert and Lynch, 2002) properly in
lesson 6. In brief: when a network partition happens, a replicated system must choose between
**consistency** (every read sees the latest write, so some requests must be refused) and
**availability** (every request gets an answer, which may be stale). Because partitions cannot be
prevented, the real choice is what to do *during* one.
:::

:::warning Common mistakes
1. **Treating a timeout as proof of failure.** A timeout means "I have not heard back yet", nothing
   more. Code like `except Timeout: mark_dead(node)` that then takes irreversible action (deleting
   the node's data, promoting a second leader) causes the worst outages.
2. **Assuming messages arrive in order, or once.** Even over TCP, a reconnect can resend a request
   the server already processed. Number your messages and expect duplicates.
3. **Testing only the happy path.** If your tests never drop, delay or partition, you have tested a
   different system from the one you will run. Inject failures deliberately, as our simulator does.
4. **Using wall-clock time to order events on different machines.** Clocks on different machines
   disagree by milliseconds or more. Lesson 2 shows what to do instead.
5. **Unbounded waiting.** A node that waits forever for a reply from a crashed peer is itself
   effectively crashed. Every wait needs a timeout and a plan for what happens when it fires.
6. **Non-reproducible tests.** Using unseeded randomness, or real time, makes a failing test
   impossible to replay. Seed everything.
:::

:::quiz Quick check
- q: "Your client sent a request and the timeout fired with no reply. Which of these could have happened? Select all that apply."
  type: multi
  options: ["The request was lost before reaching the server", "The server processed the request but the reply was lost", "The server is still processing the request", "The server crashed before or after processing it"]
  answer: [A, B, C, D]
  solution: |
    1. A timeout only tells you that no reply arrived within the time you chose.
    2. A: a lost request gives silence. B: a lost reply gives exactly the same silence, even though the work was done. C: a slow server gives silence until it finishes. D: a crash gives silence whether it happened before or after the work.
    3. All four are consistent with what the client observed, which is precisely why retrying is dangerous unless the operation is safe to repeat.
- q: "Which statement is a safety property?"
  options: ["Every request eventually receives a reply", "A leader is eventually elected after a crash", "No two nodes are ever leader in the same term", "The system eventually recovers from a partition"]
  answer: C
  solution: |
    1. A safety property says something bad never happens; a violation occurs at a definite moment.
    2. C forbids a bad state (two leaders in one term): if it happens you can point to the moment. So C is safety.
    3. A, B and D all promise that something good *eventually* happens; no finite observation can refute them. They are liveness properties.
- q: "A monitor's heartbeat timeout is made shorter. What happens?"
  options: ["Crashes are detected sooner and false alarms become more likely", "Crashes are detected sooner and false alarms become less likely", "Crashes are detected later and false alarms become more likely", "Nothing changes as long as messages are not lost"]
  answer: A
  solution: |
    1. With a shorter timeout the monitor gives up waiting sooner, so after a real crash it suspects sooner: faster detection.
    2. But slow heartbeats from a healthy node now exceed the timeout more often, so false alarms increase.
    3. So the answer is A. D is wrong because delays alone, without any loss, can exceed a short timeout.
- q: "What does the FLP result say?"
  options: ["Consensus is impossible in any real network", "In an asynchronous system with even one possible crash, no deterministic protocol can guarantee consensus terminates", "Consensus needs at least 3f+1 nodes to tolerate f crashes", "Two generals can agree if they exchange enough acknowledgements"]
  answer: B
  solution: |
    1. FLP (Fischer, Lynch, Paterson, 1985) is specifically about deterministic protocols in the asynchronous model with at least one crash fault: termination cannot be guaranteed.
    2. A overstates it: real systems reach consensus by assuming partial synchrony or using randomness.
    3. C mixes up a Byzantine bound (3f+1) with crash faults (2f+1). D contradicts the Two Generals result.
:::

## Exercises

:::exercise [easy] Somewhere, something is broken
Write `p_any_fails(p, n)` returning the probability that at least one of `n` machines fails, if each
fails independently with probability `p`. Then write `machines_for(p, target)` returning the smallest
`n` for which that probability is at least `target`.

```python starter
def p_any_fails(p, n):
    pass

def machines_for(p, target):
    pass
```

```python tests
assert abs(p_any_fails(0.5, 1) - 0.5) < 1e-12
assert abs(p_any_fails(0.5, 2) - 0.75) < 1e-12
assert p_any_fails(0.01, 0) == 0
assert abs(p_any_fails(0.001, 1000) - 0.6323) < 1e-3
assert machines_for(0.5, 0.75) == 2
assert machines_for(0.001, 0.5) == 693, machines_for(0.001, 0.5)
assert machines_for(0.1, 0.0) == 0
```

:::solution
```python
def p_any_fails(p, n):
    return 1 - (1 - p) ** n

def machines_for(p, target):
    n = 0
    while p_any_fails(p, n) < target:
        n += 1
    return n
```
"At least one fails" is the complement of "none fails", and with independence
$P(\text{none}) = (1-p)^n$. The search simply grows `n` until the probability reaches the target; it
is fine here because the answers are small. (A closed form is
$n = \lceil \ln(1-\text{target}) / \ln(1-p) \rceil$, which for $p=0.001$ and target $0.5$ gives
693: half a chance of a failure somewhere with fewer than seven hundred machines.)
:::
:::

:::exercise [easy] Name the failure
Fill in the dictionary with the failure model each situation best illustrates. Use exactly one of
the strings `"crash-stop"`, `"crash-recovery"`, `"omission"`, `"byzantine"`, `"partition"`.

1. A server loses power, reboots ten minutes later and reloads its data from disk.
2. A cable between two racks is cut; each rack keeps working internally.
3. A node with a faulty memory chip sends a different balance to each replica that asks.
4. A virtual machine is deleted and never comes back.
5. A switch with a full buffer silently discards some of the packets sent through it.

```python starter
answers = {
    1: "",
    2: "",
    3: "",
    4: "",
    5: "",
}
```

```python tests
allowed = {"crash-stop", "crash-recovery", "omission", "byzantine", "partition"}
assert all(v in allowed for v in answers.values()), "use only the five allowed strings"
assert answers[1] == "crash-recovery", "it restarts with its disk intact"
assert answers[2] == "partition", "two groups that cannot reach each other"
assert answers[3] == "byzantine", "it sends contradictory information"
assert answers[4] == "crash-stop", "it halts and never returns"
assert answers[5] == "omission", "some messages are silently not delivered"
```

:::solution
```python
answers = {
    1: "crash-recovery",
    2: "partition",
    3: "byzantine",
    4: "crash-stop",
    5: "omission",
}
```
1. The server stops and later resumes with its durable state: crash-recovery.
2. Nodes are fine but the network splits them into groups: a partition.
3. Sending *different* wrong values to different nodes is arbitrary, possibly inconsistent behaviour:
   Byzantine. A crash-tolerant protocol is not designed to survive this.
4. Gone for good: crash-stop.
5. The switch follows the protocol but drops some messages: omission.
:::
:::

:::exercise [medium] Reassembling order from chaos
Our network reorders and duplicates messages. Write a class `InOrderReceiver` with a method
`receive(seq, payload)` that returns the **list of payloads that can now be delivered in order**.
Sequence numbers start at 0. A message whose sequence number was already delivered or is already
buffered is a duplicate and is ignored. This is what TCP does inside one connection (net-250,
lesson 4), and what you must do yourself across reconnects.

```python starter
class InOrderReceiver:
    def __init__(self):
        pass

    def receive(self, seq, payload):
        pass
```

```python tests
r = InOrderReceiver()
assert r.receive(1, "b") == [], "seq 0 has not arrived yet"
assert r.receive(2, "c") == []
assert r.receive(0, "a") == ["a", "b", "c"], "0 unlocks 1 and 2"
assert r.receive(1, "b") == [], "duplicate of something already delivered"
assert r.receive(4, "e") == []
assert r.receive(4, "e") == [], "duplicate of something buffered"
assert r.receive(3, "d") == ["d", "e"]
assert r.receive(5, "f") == ["f"]
```

:::hint
Keep `next_seq` (the next number you are waiting for) and a dict `buffer` of early arrivals. After
storing a new message, deliver from the buffer for as long as `next_seq` is in it.
:::

:::solution
```python
class InOrderReceiver:
    def __init__(self):
        self.next_seq = 0
        self.buffer = {}

    def receive(self, seq, payload):
        if seq < self.next_seq or seq in self.buffer:
            return []                          # duplicate
        self.buffer[seq] = payload
        out = []
        while self.next_seq in self.buffer:
            out.append(self.buffer.pop(self.next_seq))
            self.next_seq += 1
        return out
```
Everything below `next_seq` has been delivered, so a number below it is a duplicate; a number already
in the buffer is a duplicate too. After buffering, the `while` loop delivers the longest run of
consecutive numbers starting at `next_seq`. Each message is delivered exactly once, in order,
however the network shuffled and repeated them.
:::
:::

:::exercise [medium] When does the monitor suspect?
A monitor starts at time 0 having just heard from a worker. It suspects the worker whenever more than
`timeout` time units pass without a heartbeat. Write `suspicion_times(arrivals, timeout, end)` that
returns the sorted list of times at which a **new** suspicion begins, given the sorted heartbeat
arrival times and the time `end` at which observation stops. A suspicion that would begin after
`end` is not counted. A heartbeat ends a suspicion; the next suspicion is new.

Precisely: with `last` the time of the latest heartbeat (initially 0), a suspicion begins at
`last + timeout` if no heartbeat arrives at or before that time.

```python starter
def suspicion_times(arrivals, timeout, end):
    pass
```

```python tests
assert suspicion_times([10, 20, 30], 15, 40) == [], "gaps of 10 never exceed 15"
assert suspicion_times([10, 40, 50], 15, 60) == [25], suspicion_times([10, 40, 50], 15, 60)
assert suspicion_times([10, 40], 15, 100) == [25, 55], "suspects again after the last heartbeat"
assert suspicion_times([], 15, 100) == [15]
assert suspicion_times([], 15, 10) == [], "15 is after the end"
assert suspicion_times([10, 25], 15, 40) == [40], "25 arrives exactly at 10+15, so no suspicion then"
```

:::hint
Walk through the arrivals keeping `last`. Before processing an arrival at time `a`, check whether
`a > last + timeout`. After the loop, check the gap between the final `last` and `end`.
:::

:::solution
```python
def suspicion_times(arrivals, timeout, end):
    out = []
    last = 0
    for a in arrivals:
        if a > last + timeout and last + timeout <= end:
            out.append(last + timeout)
        last = a
    if last + timeout <= end:
        out.append(last + timeout)
    return out
```
Between consecutive heartbeats at `last` and `a`, the monitor's patience runs out at `last + timeout`
only if `a` comes strictly later. Each such gap produces one new suspicion, which the arrival at `a`
then cancels. After the final heartbeat nothing cancels it, so the monitor suspects at
`last + timeout` if that is within the observation window. Notice that a single slow heartbeat
causes a false alarm even though the worker never failed: the detector is only as accurate as its
timeout is generous.
:::
:::

:::exercise [hard] An adaptive failure detector
Fixed timeouts are either too eager on a slow network or too lazy on a fast one. Write
`adaptive_suspicions(arrivals, k=4, window=10, min_timeout=5)` that walks through sorted heartbeat
arrival times (the monitor last heard at time 0) and, **before** each arrival, decides whether the
gap since the previous heartbeat exceeded the current timeout. The timeout is

* `min_timeout` while fewer than 2 gaps have been observed;
* otherwise `max(min_timeout, mean + k * std)` of the last `window` observed gaps (population
  standard deviation, `statistics.pstdev`).

Every gap is added to the history after it is judged (even a suspicious one). Return the list of
indices `i` such that the gap ending at `arrivals[i]` exceeded the timeout in force at the time.

```python starter
import statistics

def adaptive_suspicions(arrivals, k=4, window=10, min_timeout=5):
    pass
```

```python tests
# Regular 10-unit heartbeats: the first gap (10) exceeds the starting min_timeout of 5,
# and so does the second (only one gap of history so far).
assert adaptive_suspicions([10, 20, 30, 40, 50]) == [0, 1]
# A big gap after regular ones is suspicious; the very next regular gap is not.
arr = [10, 20, 30, 40, 50, 60, 70, 100, 110]
assert adaptive_suspicions(arr) == [0, 1, 7], adaptive_suspicions(arr)
# A jittery history makes the detector more tolerant: 16 is fine after varied gaps.
arr2 = [10, 22, 30, 43, 50, 62, 70, 86]
assert 7 not in adaptive_suspicions(arr2), adaptive_suspicions(arr2)
assert adaptive_suspicions([]) == []
```

:::hint
Keep `last = 0` and a list `gaps`. For each index `i` and arrival `a`: compute `gap = a - last`,
compute the timeout from `gaps[-window:]` (if at least 2 gaps), compare, then append the gap and set
`last = a`.
:::

:::solution
```python
import statistics

def adaptive_suspicions(arrivals, k=4, window=10, min_timeout=5):
    suspicious = []
    gaps = []
    last = 0
    for i, a in enumerate(arrivals):
        gap = a - last
        recent = gaps[-window:]
        if len(recent) < 2:
            timeout = min_timeout
        else:
            timeout = max(min_timeout,
                          statistics.mean(recent) + k * statistics.pstdev(recent))
        if gap > timeout:
            suspicious.append(i)
        gaps.append(gap)
        last = a
    return suspicious
```
The timeout tracks the network: on a steady network the standard deviation is tiny, so the timeout
hugs the mean and a gap of 30 among gaps of 10 is flagged immediately. On a jittery network the
standard deviation grows and the detector tolerates bigger gaps. The first two judgements use the
fixed minimum because there is no history yet; real detectors start with a conservative default for
the same reason. TCP's retransmission timer (net-250, lesson 4) uses the same mean-plus-deviations
idea.
:::
:::

:::exercise [hard] The uncertain client, simulated
Use the simulated network to reproduce the opening hook. A client sends `("transfer", 1)` to a
server and waits 25 time units for `"ok"`; if none arrives it resends, up to 3 sends in total. The
server **executes the transfer every time it receives the request** and replies `"ok"`. Write
`trial(seed)` that runs the system on `Net(seed=seed, delay=(1, 15), drop=0.3)` until time 200 and
returns `(client_saw_ok, executions)`. Then write `survey(seeds)` that returns a dict counting how
many trials fell into each of these cases: `"ok"` (client saw ok), `"unknown_but_done"` (no ok, but
executed at least once), `"unknown_not_done"` (no ok and never executed), and also `"duplicates"`
(trials with 2 or more executions, whatever the client saw).

```python starter
import heapq, random

class Net:
    def __init__(self, seed=1, delay=(1, 10), drop=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop = delay, drop
        self.now, self.queue, self.seq, self.nodes = 0, [], 0, {}
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if self.rng.random() < self.drop:
            return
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
    pass   # your code

class Server:
    pass   # your code

def trial(seed):
    pass

def survey(seeds):
    pass
```

```python tests
results = [trial(s) for s in range(300)]
for ok, n in results:
    assert not (ok and n == 0), "the client cannot see ok unless the server executed"
    assert 0 <= n <= 3, "at most 3 requests were sent"
s = survey(range(300))
assert set(s) == {"ok", "unknown_but_done", "unknown_not_done", "duplicates"}
assert s["ok"] + s["unknown_but_done"] + s["unknown_not_done"] == 300
assert s["unknown_but_done"] > 0, "sometimes the work is done but the client never hears"
assert s["unknown_not_done"] > 0, "sometimes nothing happened at all"
assert s["duplicates"] > 0, "retries sometimes execute the transfer twice"
assert trial(5) == trial(5), "the simulation must be deterministic"
```

:::hint
The client sends on a timer: in `on_timer`, if it has not seen `"ok"` and has sent fewer than 3
times, send and set another timer for 25 units. In `on_message`, record that it saw ok. The server
counts every request in `on_message` and replies. In `trial`, set the client's first timer at time 0.
:::

:::solution
```python
import heapq, random

class Net:
    def __init__(self, seed=1, delay=(1, 10), drop=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop = delay, drop
        self.now, self.queue, self.seq, self.nodes = 0, [], 0, {}
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if self.rng.random() < self.drop:
            return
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
        self.name, self.sent, self.saw_ok = name, 0, False
    def on_timer(self, msg):
        if not self.saw_ok and self.sent < 3:
            self.sent += 1
            self.net.send(self.name, "S", ("transfer", 1))
            self.net.set_timer(self.name, 25, "retry")
    def on_message(self, src, msg):
        if msg == "ok":
            self.saw_ok = True

class Server:
    def __init__(self, name):
        self.name, self.executions = name, 0
    def on_message(self, src, msg):
        self.executions += 1              # no memory of earlier requests!
        self.net.send(self.name, src, "ok")

def trial(seed):
    net = Net(seed=seed, delay=(1, 15), drop=0.3)
    c, s = Client("C"), Server("S")
    net.add(c); net.add(s)
    net.set_timer("C", 0, "start")
    net.run(until=200)
    return c.saw_ok, s.executions

def survey(seeds):
    out = {"ok": 0, "unknown_but_done": 0, "unknown_not_done": 0, "duplicates": 0}
    for seed in seeds:
        ok, n = trial(seed)
        if ok:
            out["ok"] += 1
        elif n > 0:
            out["unknown_but_done"] += 1
        else:
            out["unknown_not_done"] += 1
        if n >= 2:
            out["duplicates"] += 1
    return out

print(survey(range(300)))
```
All three outcomes of the hook appear. When the client gives up, sometimes the money moved and
sometimes it did not, and the client cannot tell which. Retrying fixes many of the "not done" cases
but creates duplicates, because the server treats each copy as a new transfer. Lesson 3 fixes this
properly with request identifiers and a server-side table of completed requests, which turn "at least
once" into "at most once".
:::
:::

:::summary
- A distributed system is many nodes with private memory and no shared clock, cooperating by messages
  over an unreliable network. We build them for scale, fault tolerance, latency and because the
  parties are far apart.
- **Partial failure** plus **uncertainty** is the root of the difficulty: some parts fail, and the rest
  often cannot tell which.
- A deterministic, seeded **simulated network** with delays, loss, duplication, partitions and crashes
  lets you replay any failure exactly; we use one throughout this module.
- Failure models range from crash-stop through crash-recovery and omission to Byzantine; timing
  models from synchronous through partially synchronous to asynchronous. A protocol's correctness is
  always relative to these assumptions.
- A **timeout cannot distinguish slow from dead**: failure detectors trade detection speed against
  false alarms, so protocols must stay safe when the detector is wrong.
- The **Two Generals** problem shows that the sender of the last message over a lossy link can never
  be sure it arrived; **FLP** shows that consensus cannot be guaranteed to terminate in a fully
  asynchronous system with crashes. Real protocols keep safety always and get liveness when the
  network behaves.
:::
