---
title: "Impossibility results: FLP and CAP"
minutes: 130
objectives:
  - "State the asynchronous model of FLP precisely and define bivalent and univalent configurations"
  - "Follow the full FLP proof, including the bivalent initial configuration lemma and the commutativity argument"
  - "Compute the valence of configurations of small protocols by exhaustive search"
  - "Prove the CAP theorem in the Gilbert and Lynch formulation and the f+1 round lower bound for synchronous crash consensus"
  - "Explain how partial synchrony, failure detectors and randomisation escape FLP, and simulate Ben-Or's randomised consensus"
---

In dist-301 you built Raft and watched it elect leaders and replicate logs through crashes and
partitions. You were also told, in one paragraph, that a 1985 theorem says no algorithm like it can
*guarantee* to finish. That should bother you. Raft runs in etcd, in CockroachDB and in thousands of
other systems; how can a proof say it might run for ever, and why should an engineer care? The answer
is that impossibility results are not pessimism. They are precise maps of which combinations of
guarantees cannot coexist, and every successful protocol you will meet in this module is a deliberate
choice of which guarantee to weaken. In this lesson you will prove FLP and CAP properly, check the key
steps by exhaustive search on small protocols, and then meet the three standard escapes.

## The asynchronous model, precisely

Informal statements of FLP ("consensus is impossible with one crash") are wrong in ways that matter,
so we start with the exact model from Fischer, Lynch and Paterson's paper.

:::definition The FLP model
A system has $n \ge 2$ **processes**, each a deterministic state machine with an input bit
$x_p \in \{0,1\}$ and a write-once **output register** $y_p \in \{b, 0, 1\}$ ($b$ means undecided).
Processes communicate through a **message buffer**, a multiset of pairs $(p, m)$ meaning "message $m$
is on its way to $p$".

* A **configuration** $C$ is the internal state of every process together with the buffer.
* An **event** $e = (p, m)$ is the receipt of $m$ by $p$ (removing it from the buffer) followed by one
  deterministic step of $p$ that may send finitely many messages. The **null event** $(p, \varnothing)$,
  in which $p$ receives nothing, is always applicable. We write $e(C)$ for the resulting configuration.
* A **schedule** $\sigma$ is a finite or infinite sequence of events, and $\sigma(C)$ is the result of
  applying them in order. A configuration is **reachable** from $C$ if some schedule leads to it.
* A process is **non-faulty** in a run if it takes infinitely many steps, and **faulty** (crashed)
  otherwise. A run is **admissible** if at most one process is faulty and every message sent to a
  non-faulty process is eventually received.
:::

Nothing bounds how long a message takes, nor how many steps one process takes before another moves.
That is all "asynchronous" means. Note what the model *does* grant: messages are never lost, never
corrupted, never duplicated. FLP is impossible even in this friendly world.

The protocol must solve **binary consensus**. It is **partially correct** if (1) no reachable
configuration has two processes that have decided different values (**agreement**), and (2) for each
$v \in \{0,1\}$ some reachable configuration has a process that decided $v$ (**non-triviality**, a
weak form of validity that rules out "always decide 0"). It is **totally correct despite one fault** if
it is partially correct and in every admissible run some process decides (**termination**).

:::theorem FLP (Fischer, Lynch and Paterson, 1985)
No consensus protocol is totally correct despite one fault.
:::

The proof works with one idea: how undetermined the outcome still is.

:::definition Valence
Let $V(C)$ be the set of decision values that appear in configurations reachable from $C$. If
$V(C) = \{0, 1\}$ then $C$ is **bivalent**; if $V(C) = \{v\}$ it is **$v$-valent**, and either kind of
single-valued configuration is **univalent**.
:::

A bivalent configuration is one where the future can still go either way. Once a configuration is
univalent the decision is fixed, even if nobody has decided yet. Valence is not visible to any single
process; it is a property of the whole tree of possible futures, which is exactly why you can compute
it by search.

## Valence by search: the dilemma in miniature

Here is a concrete model with three processes. Each process first broadcasts its input (a "send" step),
then repeatedly receives one value. It decides the minimum of the values it holds once it holds
`wait_for` of them, counting its own. We explore every reachable configuration by depth-first search,
collecting $V(C)$, checking agreement, and asking whether a single crash (a process that never takes a
step) can leave a live process stuck with nothing to receive and no decision.

```python run
N = 3

def initial(inputs, wait_for):
    # local state: (input, has_sent, values received as (sender, value) pairs, decision)
    procs = tuple((x, False, (), None) for x in inputs)
    return (procs, (), wait_for)

def events(cfg, crashed=frozenset()):
    procs, msgs, w = cfg
    ev = []
    for p in range(N):
        if p in crashed:
            continue
        if not procs[p][1]:
            ev.append(("send", p))
        for i, (dst, val, src) in enumerate(msgs):
            if dst == p:
                ev.append(("recv", p, i))
    return ev

def apply(cfg, e):
    procs, msgs, w = cfg
    procs = list(procs)
    if e[0] == "send":
        p = e[1]
        x, _, got, dec = procs[p]
        got = tuple(sorted(got + ((p, x),)))              # a process hears itself
        msgs = tuple(sorted(msgs + tuple((q, x, p) for q in range(N) if q != p)))
        procs[p] = (x, True, got, dec)
    else:
        _, p, i = e
        dst, val, src = msgs[i]
        msgs = msgs[:i] + msgs[i + 1:]
        x, s, got, dec = procs[p]
        procs[p] = (x, s, tuple(sorted(got + ((src, val),))), dec)
    x, s, got, dec = procs[p]
    if dec is None and len(got) >= w:                     # deterministic decision rule
        procs[p] = (x, s, got, min(v for _, v in got))
    return (tuple(procs), msgs, w)

def explore(cfg, crashed=frozenset()):
    seen, stack = {cfg}, [cfg]
    decisions, disagree, stuck = set(), False, False
    while stack:
        c = stack.pop()
        ds = {pr[3] for pr in c[0] if pr[3] is not None}
        decisions |= ds
        disagree |= len(ds) > 1
        ev = events(c, crashed)
        if not ev and any(c[0][p][3] is None for p in range(N) if p not in crashed):
            stuck = True                                  # a live process can never decide
        for e in ev:
            d = apply(c, e)
            if d not in seen:
                seen.add(d)
                stack.append(d)
    return decisions, disagree, stuck

for w, name in ((3, "A: wait for all 3 values"), (2, "B: wait for 2 of 3 values")):
    print(name)
    for inputs in [(0, 0, 0), (0, 0, 1), (0, 1, 1), (1, 1, 1)]:
        dec, dis, _ = explore(initial(inputs, w))
        blocks = any(explore(initial(inputs, w), frozenset({c}))[2] for c in range(N))
        print(f"  inputs {inputs}: V(C) = {sorted(dec)}, disagreement {dis}, "
              f"one crash can block {blocks}")
```

The output is FLP in miniature. Protocol A never disagrees, but one crash blocks it for ever. Protocol
B never blocks, but with inputs `(0, 1, 1)` the initial configuration is bivalent *and* two processes
can decide differently: process 0 may hear `{0, 1}` and decide 0 while process 1 hears `{1, 1}` and
decides 1. Waiting for everyone sacrifices liveness; not waiting sacrifices safety. FLP says this is not
a weakness of two naive protocols: *every* deterministic protocol falls into one of the two traps on
some schedule.

Look also at protocol A's chain of initial configurations: `(0,1,1)` is 0-valent and `(1,1,1)` is
1-valent, and they differ only in process 0's input. That observation is the first step of the proof.

## The proof of FLP

Assume, for contradiction, a protocol $P$ that is totally correct despite one fault. The proof has a
small lemma and two main lemmas.

:::theorem Lemma 1 (commutativity)
Let $\sigma_1, \sigma_2$ be schedules applicable to $C$ such that no process takes a step in both.
Then $\sigma_2$ is applicable to $\sigma_1(C)$, $\sigma_1$ is applicable to $\sigma_2(C)$, and
$\sigma_1(\sigma_2(C)) = \sigma_2(\sigma_1(C))$.
:::

:::proof
An event of $p$ depends only on $p$'s state and on a message for $p$ already in the buffer, and
changes only $p$'s state, removes that message and adds new messages. Events of disjoint processes
read disjoint parts of the configuration, and adding messages to a multiset is order-independent, so
the two schedules can be interleaved in either order with the same final state and buffer. $\square$
:::

This "diamond" is the fundamental fact of asynchrony: steps of different processes cannot observe
their relative order. Every model checker that uses partial-order reduction (theory-481, lesson 4)
exploits exactly this property.

:::theorem Lemma 2 (a bivalent start)
$P$ has a bivalent initial configuration.
:::

:::proof
Suppose not, so every initial configuration is univalent. Non-triviality says each value $v$ is
decided in some reachable configuration; that configuration is reached from some initial
configuration, which, being univalent, is $v$-valent. So there are 0-valent and 1-valent initial
configurations. Any two initial configurations are joined by
a chain of initial configurations in which neighbours differ in the input of exactly one process, for
example
$$(0,0,\dots,0),\ (1,0,\dots,0),\ (1,1,0,\dots,0),\ \dots,\ (1,1,\dots,1).$$
Walk along such a chain from a 0-valent to a 1-valent configuration. Since every link is univalent, the
valence flips somewhere: there are neighbours $C_0, C_1$ with $C_0$ 0-valent and $C_1$ 1-valent,
differing only in the input of one process $p$.

Now crash $p$ at the start. Because $P$ tolerates one fault, there is an admissible run from $C_0$ in
which $p$ takes no steps and some process decides; let $\sigma$ be a finite prefix that reaches a
decision. The configurations $C_0$ and $C_1$ differ only in $p$'s state, and $p$ never moves in
$\sigma$, so $\sigma$ is applicable to $C_1$ and every other process passes through identical states.
Hence $\sigma(C_0)$ and $\sigma(C_1)$ contain the same decision $v$. If $v = 1$, then $C_0$ can reach a
1-decision and is not 0-valent; if $v = 0$, $C_1$ is not 1-valent. Either way one of them is bivalent,
a contradiction. $\square$
:::

The second lemma is the heart: from a bivalent configuration, the adversary can always stay bivalent,
whatever event it is forced to schedule next.

:::theorem Lemma 3 (staying bivalent)
Let $C$ be bivalent and $e = (p, m)$ an event applicable to $C$. Let $\mathcal{C}$ be the set of
configurations reachable from $C$ without applying $e$, and $\mathcal{D} = e(\mathcal{C}) =
\{e(E) : E \in \mathcal{C}\}$. Then $\mathcal{D}$ contains a bivalent configuration.
:::

:::proof
First, $e$ is applicable to every $E \in \mathcal{C}$: the message $m$ stays in the buffer until $e$
happens, and messages can be delayed arbitrarily. Suppose, for contradiction, that every configuration
in $\mathcal{D}$ is univalent.

**Step 1: $\mathcal{D}$ contains both a 0-valent and a 1-valent configuration.** Since $C$ is bivalent,
for each $i$ there is an $i$-valent $E_i$ reachable from $C$. If $E_i \in \mathcal{C}$, let
$F_i = e(E_i) \in \mathcal{D}$; it is univalent by assumption and reachable from an $i$-valent
configuration, so it is $i$-valent. Otherwise $e$ was applied on the way to $E_i$, so some
$F_i \in \mathcal{D}$ lies on that path, $E_i$ is reachable from $F_i$, and the univalent $F_i$ must be
$i$-valent.

**Step 2: find neighbours.** Call $C_0, C_1 \in \mathcal{C}$ **neighbours** if $C_1 = e'(C_0)$ for a
single event $e'$. Walking from $C$ along the path inside $\mathcal{C}$ towards the configuration whose
image is 1-valent, the valence of $e(\cdot)$ must switch somewhere, so there are neighbours
$C_0, C_1$ with $D_0 = e(C_0)$ 0-valent and $D_1 = e(C_1)$ 1-valent. Let $e' = (p', m')$ with
$C_1 = e'(C_0)$.

**Case $p' \neq p$.** By Lemma 1, $D_1 = e(e'(C_0)) = e'(e(C_0)) = e'(D_0)$. A successor of a 0-valent
configuration is 0-valent, but $D_1$ is 1-valent. Contradiction.

**Case $p' = p$.** Now commutativity fails, and we use the crash. Take a finite schedule $\sigma$ from
$C_0$ in which $p$ takes no steps and some process decides (it exists because $P$ tolerates the crash
of $p$), and let $A = \sigma(C_0)$. Since $\sigma$ involves no step of $p$, Lemma 1 lets it commute with
both $e$ and $e' e$:
$$e(A) = e(\sigma(C_0)) = \sigma(e(C_0)) = \sigma(D_0), \qquad
e(e'(A)) = \sigma(e(e'(C_0))) = \sigma(D_1).$$
So $A$ can reach the 0-valent $\sigma(D_0)$ and the 1-valent $\sigma(D_1)$: $A$ is bivalent. But a
process has already decided in $A$, so $A$ is univalent. Contradiction. $\square$
:::

:::proof Proof of the FLP theorem
Build an admissible run that never decides. Start from a bivalent initial configuration (Lemma 2).
Keep the processes in a round-robin queue and the buffer's messages in order of sending. At each
stage, let $p$ be the process at the head of the queue and $m$ the oldest message for $p$ (or
$\varnothing$). By Lemma 3, some configuration reachable from the current bivalent one by a schedule
that *ends* with $e = (p, m)$ is bivalent; move there, and put $p$ at the back of the queue. Every
stage gives each process its turn and delivers its oldest pending message, so in the infinite run
every process takes infinitely many steps and every message is delivered. The run is admissible, and
it stays bivalent for ever, so nobody decides. $\square$
:::

Notice the twist: **the run the adversary builds contains no crash at all.** The *possibility* of a
crash is what forces the protocol to make progress without hearing from everyone (Lemma 2 and the
case $p' = p$), and an adversary that controls timing can then keep it on the fence for ever.

:::aside What FLP does not say
FLP is about *guaranteed* termination of *deterministic* protocols in the *fully asynchronous* model.
It does not say consensus fails in practice: the bad schedule is a knife-edge that a real network
almost never follows. It does not apply to randomised protocols, to systems with timing assumptions,
or to systems with failure detectors. And it is about decision, not about safety: Paxos and Raft are
safe on every schedule.
:::

## Escaping FLP: three exits

Every practical consensus protocol weakens one assumption of the FLP model.

| Exit | What is assumed | Representative result |
|---|---|---|
| **Partial synchrony** | Message delays and step times are bounded, but the bound is unknown or holds only after an unknown **global stabilisation time** (GST) | Dwork, Lynch and Stockmeyer (1988): consensus is solvable iff $n \ge 2f+1$ for crashes, $n \ge 3f+1$ for Byzantine faults |
| **Failure detectors** | Each process has an oracle that suspects crashed processes, with bounded mistakes | Chandra and Toueg (1996); the eventual leader oracle $\Omega$ is the weakest detector that solves consensus (Chandra, Hadzilacos and Toueg) |
| **Randomisation** | Processes may flip coins | Ben-Or (1983): termination with probability 1, agreement always |

Paxos and Raft take the first exit: safe under asynchrony, live after GST. Their randomised election
timeouts implement $\Omega$ in practice. Ben-Or's algorithm takes the third, and it is short enough to
simulate in full. Each round has two phases; $n > 2f$ processes tolerate $f$ crashes, and every wait
is for $n - f$ messages, the most a process can safely wait for.

1. **Report.** Broadcast your estimate $x$. Wait for $n-f$ reports. If more than $n/2$ of *all*
   processes reported the same $v$, **propose** $v$; otherwise propose "?".
2. **Propose.** Broadcast your proposal. Wait for $n-f$ proposals. If at least $f+1$ are $v$, decide
   $v$. If at least one is $v$, set $x = v$. Otherwise set $x$ to a fair coin flip.

Two processes cannot propose different values in one round, because two sets of more than $n/2$
reports intersect. If some process decides $v$ (it saw $f+1$ proposals of $v$), every other process's
$n - f$ proposals include at least one $v$ (since $f+1 + n - f > n$), so everyone adopts $v$, and in the
next round all reports are $v$ and everyone decides $v$. The coin is needed only when the scheduler
manages to keep proposals split; with probability 1 the coins eventually agree.

```python run
import random
from collections import Counter

def ben_or(inputs, f, seed, max_rounds=200):
    """Ben-Or for crash faults (n > 2f) with a random scheduler: every live process hears
    from a random n - f live processes in each phase; up to f processes crash early on."""
    rng = random.Random(seed)
    n = len(inputs)
    x = list(inputs)
    decided = [None] * n
    crashed = set(rng.sample(range(n), rng.randint(0, f)))
    crash_round = {p: rng.randint(1, 3) for p in crashed}
    for r in range(1, max_rounds + 1):
        live = [p for p in range(n) if not (p in crashed and crash_round[p] <= r)]
        reports = {p: x[p] for p in live}
        prop = {}
        for p in live:                                     # phase 1
            heard = rng.sample(live, n - f)
            v, k = Counter(reports[q] for q in heard).most_common(1)[0]
            prop[p] = v if k > n // 2 else None
        for p in live:                                     # phase 2
            heard = rng.sample(live, n - f)
            vals = [prop[q] for q in heard if prop[q] is not None]
            if vals:
                v = vals[0]
                if vals.count(v) >= f + 1 and decided[p] is None:
                    decided[p] = v
                x[p] = v
            else:
                x[p] = rng.randint(0, 1)                   # the coin
        if all(decided[p] is not None for p in live):
            return {p: decided[p] for p in live}, r
    return None, None

rounds = Counter()
for seed in range(5000):
    rng = random.Random(seed)
    inputs = [rng.randint(0, 1) for _ in range(5)]
    d, r = ben_or(inputs, f=2, seed=seed)
    assert r is not None, f"seed {seed} did not terminate"
    assert len(set(d.values())) == 1, f"seed {seed}: disagreement {d}"
    if len(set(inputs)) == 1:
        assert set(d.values()) == set(inputs), "validity"
    rounds[r] += 1
print("5000 runs with n = 5, f = 2: agreement and validity held in every run")
print("rounds until all live processes decided:", dict(sorted(rounds.items())))
```

The round counts have a geometric-looking tail: each round has a constant chance of the coins
lining up, so the probability of running more than $k$ rounds decays exponentially. With $n$ local
coins the expected number of rounds can be exponential in $n$ in the worst case; using a **common
coin** (one shared random bit per round, built with threshold cryptography) brings it to a constant.
That is the design of many modern Byzantine protocols.

## The synchronous lower bound: f+1 rounds

What if we assume full synchrony: lock-step rounds, every message sent in round $r$ arrives in round
$r$? Then consensus is easy, but not free. The **FloodSet** algorithm has each process keep the set $W$
of values it has seen, broadcast $W$ in every round, and after $R$ rounds decide $\min W$. A process can
crash in the middle of a broadcast, so some receivers get its message and others do not.

:::theorem The f+1 round bound (Fischer and Lynch 1982; Dolev and Strong 1983)
Every deterministic consensus algorithm for the synchronous model tolerating $f < n - 1$ crashes has a
run that needs at least $f + 1$ rounds. FloodSet with $R = f+1$ rounds is correct.
:::

:::proof Why f+1 rounds suffice for FloodSet
Among $f+1$ rounds at most $f$ contain a crash, so some round $r$ is **clean**. In a clean round every
live process sends $W$ to every other, so at the end of round $r$ all live processes hold the same
set (each holds the union of everyone's sets). After a round in which all live sets are equal, no new
value can appear: any message carries a subset of that common set. So all live processes end with the
same $W$ and decide the same minimum. $\square$
:::

The lower bound's proof is a chain argument like Lemma 2: with only $f$ rounds, an adversary crashes
one process per round, each time delivering its last message to exactly one process, so a single
value can be "whispered" along a chain and reach some processes but not others. You can find such
runs by brute force.

```python run
from itertools import product, combinations

def floodset(inputs, crashes, rounds):
    """crashes: {p: (round, receivers)} -- p crashes in that round after sending only to receivers."""
    n = len(inputs)
    W = [{x} for x in inputs]
    alive = set(range(n))
    for r in range(1, rounds + 1):
        inbox = [set() for _ in range(n)]
        for p in sorted(alive):
            receivers = crashes[p][1] if p in crashes and crashes[p][0] == r else range(n)
            for q in receivers:
                inbox[q] |= W[p]
        alive -= {p for p in crashes if crashes[p][0] == r}
        for q in alive:
            W[q] |= inbox[q]
    return {q: min(W[q]) for q in alive}

def subsets(s):
    s = sorted(s)
    for k in range(len(s) + 1):
        yield from (set(c) for c in combinations(s, k))

def crash_patterns(n, f, rounds):
    yield {}
    for k in range(1, f + 1):
        for ps in combinations(range(n), k):
            choices = [[(r, S) for r in range(1, rounds + 1) for S in subsets(set(range(n)) - {p})]
                       for p in ps]
            for combo in product(*choices):
                yield dict(zip(ps, combo))

def find_disagreement(n, f, rounds):
    for inputs in product((0, 1), repeat=n):
        for cr in crash_patterns(n, f, rounds):
            d = floodset(inputs, cr, rounds)
            if len(set(d.values())) > 1:
                return inputs, cr, d
    return None

for n, f in ((3, 1), (4, 2)):
    for rounds in range(1, f + 2):
        print(f"n={n} f={f} rounds={rounds}: counterexample = {find_disagreement(n, f, rounds)}")
```

For $n = 4, f = 2$ with two rounds the search finds the whisper chain: process 0 holds the only 0,
crashes in round 1 after telling only process 1, which crashes in round 2 after telling only process
2. Process 2 decides 0, process 3 never heard of 0 and decides 1. With three rounds there is a clean
round, and no counterexample exists among all inputs and crash patterns.

## CAP, proved

dist-301 stated CAP and its practical reading. Here is the theorem as Seth Gilbert and Nancy Lynch
proved it in 2002, after Eric Brewer's conjecture.

:::definition The three properties
* **Consistency** (C) means the service implements an **atomic** (linearizable) read/write register:
  every execution is equivalent to a sequential one that respects real-time order (dist-301, lesson 6).
* **Availability** (A) means every request received by a non-failed node eventually gets a response.
* **Partition tolerance** (P) means the guarantees must hold even when the network loses arbitrarily
  many messages between nodes.
:::

:::theorem CAP (Gilbert and Lynch, 2002)
In the asynchronous network model, no algorithm implements a read/write register that is both
atomic and available in all executions, including those in which messages are lost.
:::

:::proof
Suppose algorithm $A$ is atomic, available and partition tolerant. Split the nodes into non-empty
disjoint groups $G_1, G_2$ and consider executions in which every message between them is lost. Let
the register's initial value be $v_0$.

Let $\alpha_1$ be an execution that starts with a single write of $v_1 \neq v_0$ at a node of $G_1$.
By availability the write completes, and no message reaches $G_2$. Let $\alpha_2$ be an execution in
which no write happens and a client reads at a node of $G_2$; by availability it completes, and by
atomicity it returns $v_0$.

Now let $\alpha$ be $\alpha_1$ followed by the read of $\alpha_2$. No node of $G_2$ received any message
during $\alpha_1$, so $G_2$'s nodes pass through exactly the states they have in $\alpha_2$ and the
read returns $v_0$. But in $\alpha$ the write of $v_1$ completed before the read began, so atomicity
requires the read to return $v_1$. Contradiction. $\square$
:::

The proof is again **indistinguishability**: a group that receives no messages cannot know what
happened elsewhere. It shows why CAP is narrower than its slogan:

* It forbids *linearizability* plus availability under partitions. Weaker models escape it: causal
  consistency can be provided by always-available replicas (Mahajan, Alvisi and Dahlin showed that
  nothing much stronger than a real-time variant of causal consistency can be).
* Its "A" is total: *every* non-failed node must answer. A majority-quorum system that serves the
  majority side of a partition is "CP" yet highly available in the everyday sense.
* Without partitions there is still a cost. Attiya and Welch proved that in a system whose message
  delay is $d$, a linearizable register cannot make both reads and writes faster than $d$; this
  latency trade-off is the "else" of PACELC.

:::example The CAP trade-off inside quorum systems
**Problem.** A Dynamo-style store keeps each key on $N$ replicas, a write waits for $W$ replies and a
read for $R$. Show that if $R + W > N$ (so read and write quorums always intersect), then some
partition leaves at least one side unable to complete both a read and a write; and find, for $N = 5$,
which settings let *both* sides of every partition read and write.

**Plan.** A side with $k$ reachable replicas can complete reads iff $k \ge R$ and writes iff $k \ge W$.
Enumerate every split $k \mid N - k$ with both sides non-empty.

**Solution.**

1. If both sides could read and write, then $k \ge W$ and $N - k \ge R$, so $N \ge W + R$,
   contradicting $R + W > N$. That is CAP for quorum systems in one line.
2. Check it exhaustively:

```python run
def both_sides_ok(N, R, W):
    """True if every partition into two non-empty sides lets each side both read and write."""
    return all(min(k, N - k) >= max(R, W) for k in range(1, N))

N = 5
for R in range(1, N + 1):
    for W in range(1, N + 1):
        overlap = R + W > N
        assert not (overlap and both_sides_ok(N, R, W))
        if both_sides_ok(N, R, W):
            print(f"R={R}, W={W}: both sides always available, overlap={overlap}")
print("no setting with R + W > N keeps both sides available")
```

**Check.** Only $R = W = 1$ survives: the split $1 \mid 4$ leaves a side with a single replica, so
any quorum larger than 1 fails there. And $R = W = 1$ has $R + W \le N$: a read may miss the latest
write. The search agrees with the
one-line argument.
:::

:::example Running the FLP adversary by hand
**Problem.** In protocol B above (wait for 2 of 3 values, decide the minimum), the initial
configuration with inputs `(0, 1, 1)` is bivalent. Show a schedule that keeps it bivalent as long as
possible, and explain why it fails to stay bivalent for ever and what that says about protocol B.

**Plan.** Use the search functions from the first code block: from each configuration, list the
events and keep only those leading to a bivalent configuration.

**Solution.**

1. Start at $C = $ `initial((0,1,1), 2)`; $V(C) = \{0, 1\}$.
2. Greedily follow events that keep $V = \{0,1\}$ and print the trace.

```python run
N = 3
def initial(inputs, w):
    return (tuple((x, False, (), None) for x in inputs), (), w)
def events(cfg):
    procs, msgs, w = cfg
    ev = [("send", p) for p in range(N) if not procs[p][1]]
    ev += [("recv", d, i) for i, (d, v, s) in enumerate(msgs)]
    return ev
def apply(cfg, e):
    procs, msgs, w = cfg
    procs = list(procs)
    if e[0] == "send":
        p = e[1]; x, _, got, dec = procs[p]
        got = tuple(sorted(got + ((p, x),)))
        msgs = tuple(sorted(msgs + tuple((q, x, p) for q in range(N) if q != p)))
        procs[p] = (x, True, got, dec)
    else:
        _, p, i = e; d, val, src = msgs[i]; msgs = msgs[:i] + msgs[i + 1:]
        x, s, got, dec = procs[p]; procs[p] = (x, s, tuple(sorted(got + ((src, val),))), dec)
    x, s, got, dec = procs[p]
    if dec is None and len(got) >= w:
        procs[p] = (x, s, got, min(v for _, v in got))
    return (tuple(procs), msgs, w)
memo = {}
def V(c):
    if c not in memo:
        out = {pr[3] for pr in c[0] if pr[3] is not None}
        for e in events(c):
            out |= V(apply(c, e))
        memo[c] = frozenset(out)
    return memo[c]

c = initial((0, 1, 1), 2)
step = 0
while True:
    nxt = [(e, apply(c, e)) for e in events(c) if V(apply(c, e)) == {0, 1}]
    print(f"step {step}: V = {sorted(V(c))}, decisions = {[pr[3] for pr in c[0]]}")
    if not nxt:
        print("no event keeps the configuration bivalent")
        break
    e, c = nxt[0]
    print(f"   schedule {e}")
    step += 1
```

3. The trace reaches step 4, where process 0 has *already decided* 0 while the configuration is still
   bivalent, and it ends with processes 0 and 1 holding 0 and process 2 holding 1.

**Check.** In a correct protocol that can never happen: once anyone decides, agreement forces the
configuration to be univalent. Protocol B escapes the FLP adversary only by violating agreement. The
proof's case $p' = p$ is exactly where a protocol must either wait for $p$ (and block if $p$ crashed)
or not wait (and risk this).
:::

:::warning Common mistakes
1. **"FLP says consensus is impossible."** It says *guaranteed termination* is impossible for
   deterministic protocols in the asynchronous model with one crash. Safety is always achievable, and
   termination is achievable with timing assumptions, oracles or coins.
2. **Thinking the FLP run contains a crash.** The non-terminating run is failure-free. The mere
   *possibility* of a crash is what forces the protocol to move on without some process.
3. **Confusing valence with knowledge.** A configuration can be univalent while no process knows the
   outcome yet. Valence is a property of all futures, not of any local state.
4. **Reading CAP as "pick two of three".** P is not optional in a real network. The real choice is what
   to do *during* a partition (refuse some requests, or answer and give up linearizability), and CAP
   says nothing about weaker consistency models.
5. **Mixing models in bounds.** $2f+1$ is for crash faults under partial synchrony, $3f+1$ for
   Byzantine faults, $f+1$ *rounds* is a time bound in the synchronous model. They answer different
   questions.
6. **Counting Ben-Or's majority over the messages received.** The proposal rule needs more than $n/2$
   of *all* $n$ processes. With "more than half of what I heard", two processes hearing different
   $n - f$ subsets can propose different values and agreement breaks.
:::

:::quiz Quick check
- q: "In the FLP model, which of these is assumed? Select all that apply."
  type: multi
  options: ["Every message to a non-faulty process is eventually delivered", "Message delays are bounded by an unknown constant", "Processes are deterministic", "At most one process may crash"]
  answer: [A, C, D]
  solution: |
    1. A: FLP's network is reliable; admissible runs deliver every message to non-faulty processes eventually.
    2. B is wrong: an unknown bound is partial synchrony (Dwork, Lynch and Stockmeyer), which is exactly an escape from FLP. FLP assumes no bound at all.
    3. C: determinism is essential; Ben-Or's coin flips escape the theorem.
    4. D: the theorem needs only the possibility of a single crash.
- q: "A configuration C has V(C) = {1}, and no process has decided yet. What is C?"
  options: ["Bivalent", "1-valent", "Undetermined, because nobody has decided", "0-valent"]
  answer: B
  solution: |
    1. Valence is defined by the decisions reachable in the future, not by decisions already made.
    2. Every reachable decision is 1, so C is 1-valent (univalent).
    3. C is wrong because valence does not require anyone to know the outcome; A and D contradict V(C) = {1}.
- q: "In Lemma 3's case p' = p, why can the proof not simply use commutativity?"
  options: ["Because e and e' are both events of the same process p, so their order is visible to p", "Because the buffer may lose m", "Because p has already decided", "Because e' is a null event"]
  answer: A
  solution: |
    1. Lemma 1 lets events commute only when they belong to different processes.
    2. With p' = p, receiving m before or after m' can leave p in different states, so the two orders may differ.
    3. The proof therefore crashes p and runs a deciding schedule without p, which commutes with both orders. B is wrong because messages are never lost in this model; C and D are not part of the argument.
- q: "FloodSet runs for f+1 rounds. Which fact makes it correct?"
  options: ["Some round has no crash, and after it all live processes hold the same set", "Every process receives every message in every round", "At most f processes start with value 0", "The minimum is unaffected by crashes"]
  answer: A
  solution: |
    1. With f+1 rounds and at most f crashes, some round is clean.
    2. In a clean round every live process receives everyone's set, so all live sets become equal, and later messages only carry subsets of that common set.
    3. B is false precisely because a crashing process may reach only some receivers. C and D are not true in general; the whisper chain shows how a crash changes the minimum some processes see.
- q: "Which system behaviours are consistent with the CAP theorem during a network partition? Select all that apply."
  options: ["Every replica answers reads and writes and the register stays linearizable", "Only replicas on the majority side answer, and the register stays linearizable", "Every replica answers and reads may return stale values", "Each replica answers reads with a value causally consistent with its own writes"]
  answer: [B, C, D]
  type: multi
  solution: |
    1. CAP forbids only the combination of linearizability with availability at every non-failed node under partitions, so A is impossible.
    2. B gives up availability on the minority side: allowed (this is what Raft-based stores do).
    3. C gives up linearizability: allowed (Dynamo-style stores with small quorums).
    4. D: causal consistency is achievable while always available, so it is allowed too.
:::

## Exercises

:::exercise [easy] Classify a configuration
Write `classify(decisions)` that takes the set $V(C)$ of decision values reachable from a configuration
(a subset of `{0, 1}`) and returns `"bivalent"`, `"0-valent"` or `"1-valent"`. For the empty set (no
decision is reachable: the protocol blocks) return `"blocked"`.

```python starter
def classify(decisions):
    pass
```

```python tests
assert classify({0, 1}) == "bivalent"
assert classify({0}) == "0-valent"
assert classify({1}) == "1-valent"
assert classify(set()) == "blocked"
assert classify(frozenset({1, 0})) == "bivalent", "frozensets must work too"
```

:::solution
```python
def classify(decisions):
    d = set(decisions)
    if d == {0, 1}:
        return "bivalent"
    if d == {0}:
        return "0-valent"
    if d == {1}:
        return "1-valent"
    return "blocked"
```
Valence is a property of the *set* of reachable decisions. The "blocked" case never happens in a
totally correct protocol (every admissible run decides), but it is exactly what protocol A reaches
after a crash, so a search tool should report it rather than crash.
:::
:::

:::exercise [easy] The chain of initial configurations
Lemma 2 walks along a chain of input vectors from all zeros to all ones, changing one input at a time.
Write `initial_chain(n)` returning the list of $n + 1$ tuples
`(0,...,0), (1,0,...,0), (1,1,0,...,0), ..., (1,...,1)`, and `differ_in(a, b)` returning the list of
positions where two tuples differ.

```python starter
def initial_chain(n):
    pass

def differ_in(a, b):
    pass
```

```python tests
assert initial_chain(3) == [(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 1)]
for n in range(1, 7):
    ch = initial_chain(n)
    assert len(ch) == n + 1 and ch[0] == (0,) * n and ch[-1] == (1,) * n
    for a, b in zip(ch, ch[1:]):
        assert len(differ_in(a, b)) == 1, "neighbours must differ in exactly one process"
assert differ_in((0, 1, 1), (1, 1, 0)) == [0, 2]
```

:::solution
```python
def initial_chain(n):
    return [tuple([1] * k + [0] * (n - k)) for k in range(n + 1)]

def differ_in(a, b):
    return [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
```
Each neighbour pair differs in exactly one process, the one whose crash the proof then simulates.
Because the chain starts at an all-zero input (0-valent for any protocol with validity) and ends at
all ones (1-valent), if every link were univalent the valence would have to flip across some link,
which is where Lemma 2 finds its contradiction.
:::
:::

:::exercise [medium] CAP for quorum systems
For a store with $N$ replicas, read quorum $R$ and write quorum $W$, write:

* `overlap(N, R, W)`: `True` if every read quorum intersects every write quorum;
* `available_split(N, R, W)`: a split `(k, N - k)` with $1 \le k \le N-1$ in which **both** sides can
  complete both reads and writes, or `None` if there is none.

Then the tests check the CAP-style claim: `overlap` and a fully available split never coexist.

```python starter
def overlap(N, R, W):
    pass

def available_split(N, R, W):
    pass
```

```python tests
assert overlap(3, 2, 2) and not overlap(3, 1, 2) and overlap(3, 3, 1)
assert available_split(4, 2, 2) == (2, 2)
assert available_split(3, 2, 2) is None
assert available_split(6, 1, 3) == (3, 3)
for N in range(2, 9):
    for R in range(1, N + 1):
        for W in range(1, N + 1):
            s = available_split(N, R, W)
            assert not (overlap(N, R, W) and s is not None), (N, R, W, s)
            if s is not None:
                k, m = s
                assert k + m == N and min(k, m) >= max(R, W)
```

:::hint
Two subsets of sizes $R$ and $W$ of an $N$-set must intersect exactly when $R + W > N$. A side with $k$
replicas can do both operations iff $k \ge \max(R, W)$.
:::

:::solution
```python
def overlap(N, R, W):
    return R + W > N

def available_split(N, R, W):
    for k in range(1, N):
        if min(k, N - k) >= max(R, W):
            return (k, N - k)
    return None
```
If both sides of a split $k \mid N-k$ could serve reads and writes, a write on one side and a read on
the other would touch disjoint replica sets, so $R + W \le k + (N - k) = N$. Intersection of quorums is
precisely the property that buys linearizable-looking reads, and precisely what makes a minority side
unavailable. This is the Gilbert and Lynch indistinguishability argument specialised to quorums.
:::
:::

:::exercise [medium] FloodSet and the clean round
Implement `floodset(inputs, crashes, rounds)` as in the lesson: `crashes` maps a process to
`(round, receivers)`, meaning it crashes in that round after sending its set only to `receivers`
(and takes no further part). Every live process starts with `W = {input}`, broadcasts `W` each round,
merges what it receives, and finally decides `min(W)`. Return a dict from each process alive at the
end to its decision. The tests search all crash patterns.

```python starter
def floodset(inputs, crashes, rounds):
    pass
```

```python tests
from itertools import product, combinations
def subsets(s):
    s = sorted(s)
    for k in range(len(s) + 1):
        yield from (set(c) for c in combinations(s, k))
def patterns(n, f, rounds):
    yield {}
    for k in range(1, f + 1):
        for ps in combinations(range(n), k):
            ch = [[(r, S) for r in range(1, rounds + 1) for S in subsets(set(range(n)) - {p})] for p in ps]
            for combo in product(*ch):
                yield dict(zip(ps, combo))
def agree_always(n, f, rounds):
    for inp in product((0, 1), repeat=n):
        for cr in patterns(n, f, rounds):
            d = floodset(inp, cr, rounds)
            if len(set(d.values())) > 1:
                return False
            if len(set(inp)) == 1 and d and set(d.values()) != set(inp):
                return False
    return True
assert floodset((0, 1, 1), {}, 1) == {0: 0, 1: 0, 2: 0}
assert floodset((0, 1, 1), {0: (1, {1})}, 1) == {1: 0, 2: 1}
assert floodset((0, 1, 1), {0: (1, {1})}, 2) == {1: 0, 2: 0}
assert not agree_always(3, 1, 1) and agree_always(3, 1, 2)
assert not agree_always(4, 2, 2) and agree_always(4, 2, 3)
```

:::hint
Collect each round's messages in a per-process inbox first, then remove the processes that crashed in
that round, then merge inboxes into the sets of the survivors. Merging while still sending would let a
value travel two hops in one round.
:::

:::solution
```python
def floodset(inputs, crashes, rounds):
    n = len(inputs)
    W = [{x} for x in inputs]
    alive = set(range(n))
    for r in range(1, rounds + 1):
        inbox = [set() for _ in range(n)]
        for p in sorted(alive):
            if p in crashes and crashes[p][0] == r:
                receivers = crashes[p][1]
            else:
                receivers = range(n)
            for q in receivers:
                inbox[q] |= W[p]
        alive -= {p for p in crashes if crashes[p][0] == r}
        for q in alive:
            W[q] |= inbox[q]
    return {q: min(W[q]) for q in alive}
```
The two-phase structure of each round (everyone sends, then everyone receives) is what "synchronous
round" means. The exhaustive tests confirm both halves of the theorem for small cases: $f$ rounds admit
a whisper-chain counterexample, $f+1$ rounds never do, because one of them is clean.
:::
:::

:::exercise [hard] Ben-Or's second phase
Implement the second phase of a Ben-Or round. `phase2(proposals, f, coin)` receives the list of
proposals a process heard (each `0`, `1` or `None` for "?"), the fault bound `f`, and a function
`coin()` returning a random bit. Return `(new_estimate, decision)` where `decision` is the decided
value or `None`. The tests plug your function into a full simulation with a random scheduler and check
agreement and validity over many seeds.

```python starter
def phase2(proposals, f, coin):
    pass
```

```python tests
import random
from collections import Counter
def run(inputs, f, seed):
    rng = random.Random(seed)
    n = len(inputs)
    x, decided = list(inputs), [None] * n
    crashed = set(rng.sample(range(n), rng.randint(0, f)))
    when = {p: rng.randint(1, 3) for p in crashed}
    for r in range(1, 300):
        live = [p for p in range(n) if not (p in crashed and when[p] <= r)]
        prop = {}
        for p in live:
            heard = rng.sample(live, n - f)
            v, k = Counter(x[q] for q in heard).most_common(1)[0]
            prop[p] = v if k > n // 2 else None
        for p in live:
            heard = rng.sample(live, n - f)
            x[p], d = phase2([prop[q] for q in heard], f, lambda: rng.randint(0, 1))
            if d is not None and decided[p] is None:
                decided[p] = d
        if all(decided[p] is not None for p in live):
            return {p: decided[p] for p in live}
    raise AssertionError("did not terminate")
assert phase2([1, None, 1], 1, lambda: 0) == (1, 1)
assert phase2([None, None, 0], 1, lambda: 1) == (0, None)
assert phase2([None, None, None], 1, lambda: 1) == (1, None)
for seed in range(2000):
    rng = random.Random(seed)
    n, f = rng.choice([(3, 1), (5, 2), (7, 3)])
    inputs = [rng.randint(0, 1) for _ in range(n)]
    d = run(inputs, f, seed)
    assert len(set(d.values())) == 1, f"seed {seed}: disagreement"
    if len(set(inputs)) == 1:
        assert set(d.values()) == set(inputs), f"seed {seed}: validity"
```

:::hint
At most one non-`None` value can appear among the proposals of a round. Count it. Deciding needs $f+1$
copies; adopting needs one. Only with no non-`None` proposal at all do you flip the coin. Why $f+1$ and
not 1: think about what a process that heard a *different* $n-f$ subset sees.
:::

:::solution
```python
def phase2(proposals, f, coin):
    vals = [v for v in proposals if v is not None]
    if not vals:
        return coin(), None
    v = vals[0]
    if vals.count(v) >= f + 1:
        return v, v
    return v, None
```
Why it is safe: if a process decides $v$, it saw at least $f+1$ proposals of $v$. Any other process
hears $n - f$ proposals, and $(f + 1) + (n - f) > n$, so it sees at least one $v$, and since no
process proposed the other value it adopts $v$. In the next round every report is $v$, every process
proposes $v$ and everyone decides $v$. Deciding on a single $v$ would be unsafe: another process could
hear $n-f$ senders that miss it and flip a coin to the other value.
:::
:::

:::exercise [hard] Find Lemma 2's witness by search
Use the protocol model from the lesson (included in the starter) and write:

* `valence(cfg, crashed)`: the set of decisions reachable from `cfg` when the processes in `crashed`
  never take a step;
* `lemma2_witness(w)`: for the protocol that waits for `w` values, walk the chain
  `(0,0,0), (1,0,0), (1,1,0), (1,1,1)` (note the order: process 0 changes first). Return
  `("bivalent", inputs)` for the first bivalent initial configuration on the chain if there is one;
  otherwise return `("adjacent", a, b, p)` for the first neighbours where `a` is 0-valent, `b` is
  1-valent and `p` is the process whose input differs.

Then think: for protocol A (`w = 3`), what happens to `valence` from `a` and `b` when `p` is crashed,
and why does this not contradict Lemma 2?

```python starter
N = 3
def initial(inputs, w):
    return (tuple((x, False, (), None) for x in inputs), (), w)
def events(cfg, crashed=frozenset()):
    procs, msgs, w = cfg
    ev = [("send", p) for p in range(N) if p not in crashed and not procs[p][1]]
    ev += [("recv", d, i) for i, (d, v, s) in enumerate(msgs) if d not in crashed]
    return ev
def apply(cfg, e):
    procs, msgs, w = cfg
    procs = list(procs)
    if e[0] == "send":
        p = e[1]; x, _, got, dec = procs[p]
        got = tuple(sorted(got + ((p, x),)))
        msgs = tuple(sorted(msgs + tuple((q, x, p) for q in range(N) if q != p)))
        procs[p] = (x, True, got, dec)
    else:
        _, p, i = e; d, val, src = msgs[i]; msgs = msgs[:i] + msgs[i + 1:]
        x, s, got, dec = procs[p]; procs[p] = (x, s, tuple(sorted(got + ((src, val),))), dec)
    x, s, got, dec = procs[p]
    if dec is None and len(got) >= w:
        procs[p] = (x, s, got, min(v for _, v in got))
    return (tuple(procs), msgs, w)

def valence(cfg, crashed=frozenset()):
    pass

def lemma2_witness(w):
    pass
```

```python tests
assert valence(initial((0, 0, 0), 3)) == {0}
assert valence(initial((1, 1, 0), 2)) == {0, 1}
assert valence(initial((1, 1, 1), 3), frozenset({0})) == set(), "protocol A blocks after a crash"
assert lemma2_witness(2) == ("bivalent", (1, 1, 0))
assert lemma2_witness(3) == ("adjacent", (1, 1, 0), (1, 1, 1), 2)
```

:::hint
`valence` is a depth-first search that unions the decisions found in every reachable configuration
(keep a `seen` set; the state space is finite). For the witness, compute each chain element's valence
once and scan pairs.
:::

:::solution
```python
N = 3
def initial(inputs, w):
    return (tuple((x, False, (), None) for x in inputs), (), w)
def events(cfg, crashed=frozenset()):
    procs, msgs, w = cfg
    ev = [("send", p) for p in range(N) if p not in crashed and not procs[p][1]]
    ev += [("recv", d, i) for i, (d, v, s) in enumerate(msgs) if d not in crashed]
    return ev
def apply(cfg, e):
    procs, msgs, w = cfg
    procs = list(procs)
    if e[0] == "send":
        p = e[1]; x, _, got, dec = procs[p]
        got = tuple(sorted(got + ((p, x),)))
        msgs = tuple(sorted(msgs + tuple((q, x, p) for q in range(N) if q != p)))
        procs[p] = (x, True, got, dec)
    else:
        _, p, i = e; d, val, src = msgs[i]; msgs = msgs[:i] + msgs[i + 1:]
        x, s, got, dec = procs[p]; procs[p] = (x, s, tuple(sorted(got + ((src, val),))), dec)
    x, s, got, dec = procs[p]
    if dec is None and len(got) >= w:
        procs[p] = (x, s, got, min(v for _, v in got))
    return (tuple(procs), msgs, w)

def valence(cfg, crashed=frozenset()):
    seen, stack, out = {cfg}, [cfg], set()
    while stack:
        c = stack.pop()
        out |= {pr[3] for pr in c[0] if pr[3] is not None}
        for e in events(c, crashed):
            d = apply(c, e)
            if d not in seen:
                seen.add(d)
                stack.append(d)
    return out

def lemma2_witness(w):
    chain = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 1)]
    vals = [valence(initial(c, w)) for c in chain]
    for c, v in zip(chain, vals):
        if v == {0, 1}:
            return ("bivalent", c)
    for (a, va), (b, vb) in zip(zip(chain, vals), zip(chain[1:], vals[1:])):
        if va == {0} and vb == {1}:
            p = [i for i in range(N) if a[i] != b[i]][0]
            return ("adjacent", a, b, p)
    return None
```
For protocol B the chain hits a bivalent configuration, as Lemma 2 predicts, but B buys that by
violating agreement. Protocol A has no bivalent initial configuration; instead the search returns the
adjacent pair `(1,1,0)` (0-valent) and `(1,1,1)` (1-valent), differing in process 2. Crash process 2
and both have valence `set()`: neither can decide. Lemma 2's proof needed a deciding run without $p$,
which exists only if the protocol tolerates the crash. Protocol A does not, so there is no
contradiction: Lemma 2 holds for protocols that are totally correct despite one fault, and A is not one.
:::
:::

:::summary
- FLP's model is asynchronous but reliable: no message loss, unbounded delays, deterministic processes,
  at most one crash. In it no consensus protocol guarantees termination.
- **Valence** is the set of decisions reachable from a configuration. The proof shows a bivalent start
  exists (Lemma 2) and that any forced event can be scheduled so as to stay bivalent (Lemma 3), using
  commutativity of steps by different processes and the possibility of a crash.
- The adversary's never-deciding run contains **no crash**; the threat of one is enough.
- Escapes: **partial synchrony** (Paxos and Raft, live after GST; $n \ge 2f+1$ for crashes,
  $3f+1$ for Byzantine), **failure detectors** ($\Omega$ is the weakest), **randomisation** (Ben-Or).
- Synchronous crash consensus needs **$f+1$ rounds**; FloodSet achieves it because some round is clean.
- **CAP** (Gilbert and Lynch) is an indistinguishability argument: a partitioned side cannot see a
  completed write, so linearizability and total availability cannot coexist. Weaker models such as
  causal consistency escape it, and latency bounds (PACELC) apply even without partitions.
:::
