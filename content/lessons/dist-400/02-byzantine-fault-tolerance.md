---
title: "Byzantine fault tolerance"
minutes: 130
objectives:
  - "Define Byzantine failures, the Byzantine generals problem and Byzantine agreement"
  - "Prove that Byzantine agreement without signatures needs n of at least 3f+1, using the hexagon argument"
  - "Implement the oral-messages algorithm OM(m) and check it against every traitor strategy by exhaustive search"
  - "Explain how signatures change the bound, and simulate Dolev-Strong broadcast"
  - "Explain PBFT's three phases and view change, and show by simulation why its quorums must be 2f+1 out of 3f+1"
---

In dist-301 every failure was polite: a node either worked correctly or stopped. Real hardware is not
always so considerate. A memory bit flipped by a cosmic ray, a disk that returns stale data without an
error, a node running a buggy software version, a machine taken over by an attacker: each keeps
sending messages, and the messages are wrong, possibly wrong in a way carefully chosen to cause
maximum damage. Raft's majority votes give no protection here; a single lying node can tell one half
of the cluster "I voted for you" and the other half "I voted for your rival". How many replicas do you
need to survive $f$ such nodes, how much does it cost, and what do protocols that do it look like?
This lesson answers all three, with a proof, an exhaustive check and a working simulation.

## Byzantine failures and the generals

A **Byzantine failure** is an arbitrary deviation from the protocol: a faulty node may send any
messages, to anyone, at any time, including different messages to different nodes, and faulty nodes
may **collude**. The name comes from Leslie Lamport, Robert Shostak and Marshall Pease's 1982 paper
*The Byzantine Generals Problem*, which grew out of work on fault-tolerant flight control computers,
where a single sensor or processor giving inconsistent readings to the others must not crash the
aircraft.

:::definition The Byzantine generals problem
A **commander** sends an order (a value) to $n - 1$ **lieutenants**. Up to $f$ of the $n$ generals,
possibly including the commander, are **traitors**. An algorithm solves the problem if:

* **IC1 (agreement)**: all loyal lieutenants obey the same order;
* **IC2 (validity)**: if the commander is loyal, every loyal lieutenant obeys the order it sent.
:::

This is **Byzantine broadcast** (one sender). The closely related **Byzantine agreement** (or
Byzantine consensus) gives every node an input and requires agreement among correct nodes, validity
("if every correct node has input $v$, correct nodes decide $v$") and termination. Each can be built
from the other when $n > 3f$, so we move freely between them.

Two modelling choices matter enormously:

* **Oral messages**: the receiver knows who sent a message (the channel authenticates the sender),
  but a node can relay a *claim* about what someone else said, and lie about it.
* **Signed messages**: every message carries an unforgeable digital signature, so a node can prove
  what another node said. Traitors can still lie about their own values, but cannot forge loyal
  nodes' statements.

Timing matters too. The classical results assume synchronous rounds; PBFT, later in this lesson,
assumes partial synchrony, as Paxos does.

## Why three generals are not enough

With one traitor among three generals, a lieutenant who hears "attack" from the commander and "the
commander told me retreat" from the other lieutenant cannot tell which of the two is lying. The proof
that *no* algorithm escapes this is a beautiful indistinguishability argument by Fischer, Lynch and
Merritt (1986).

:::theorem Lower bound (Pease, Shostak and Lamport, 1980)
Without signatures, no deterministic algorithm solves Byzantine agreement with $n \le 3f$ nodes.
:::

:::proof
First, $n = 3$ and $f = 1$. Suppose an algorithm $A$ works for nodes $p, q, r$. Build a different
system $S$: six nodes arranged in a **hexagon**
$$p_0 - q_0 - r_0 - p_1 - q_1 - r_1 - p_0,$$
where $p_i$ runs $p$'s code, $q_i$ runs $q$'s code and $r_i$ runs $r$'s code, each wired so that it
thinks its two neighbours are the other two nodes of a triangle. Nodes with subscript $0$ get input
0 and nodes with subscript $1$ get input 1. $S$ is not a system $A$ was designed for, but every node
in it runs $A$'s code and produces *some* output. Now look at three pairs of adjacent nodes.

1. **$q_0$ and $r_0$.** Consider the triangle in which $q, r$ are correct with input 0 and $p$ is
   Byzantine, behaving towards $q$ exactly as $p_0$ does in $S$ and towards $r$ exactly as $p_1$ does.
   (It can: a Byzantine node may send anything, including the messages of two different simulated
   nodes.) Then $q$ and $r$ see exactly what $q_0$ and $r_0$ see in $S$. By validity they decide 0,
   so $q_0$ and $r_0$ decide 0 in $S$.
2. **$p_1$ and $q_1$.** By the same argument with $r$ Byzantine (playing $r_0$ to $p$ and $r_1$ to
   $q$), $p_1$ and $q_1$ decide 1 in $S$.
3. **$r_0$ and $p_1$.** Now take the triangle with $q$ Byzantine, playing $q_0$ towards $r$ and $q_1$
   towards $p$, and inputs $r = 0$, $p = 1$. Then $r$ and $p$ see exactly what $r_0$ and $p_1$ see in
   $S$, so they decide 0 and 1 respectively. But both are correct, so agreement is violated.

So $A$ fails in one of the three triangles, a contradiction.

For general $n \le 3f$, split the $n$ nodes into three groups of at most $f$ each. Given an
$n$-node algorithm, let each of $p, q, r$ simulate one group. A Byzantine $p$ corresponds to up to $f$
Byzantine nodes, which the $n$-node algorithm tolerates, so we would get a three-node algorithm
tolerating one fault, which we just showed is impossible. $\square$
:::

Notice where the proof uses the absence of signatures: in step 1, the Byzantine $p$ forwards to $r$
whatever $p_1$ would, including relayed claims about what $q_1$ said. With signatures it could not
fabricate $q_1$'s signed statements, and the simulation breaks. That is why signed protocols, below,
beat the $3f+1$ bound for broadcast.

:::note The same bound for timing models
Dwork, Lynch and Stockmeyer showed that under partial synchrony Byzantine consensus needs $n \ge 3f+1$
*even with signatures*, because a correct node can never wait for more than $n - f$ replies and must
still be sure those replies contain more correct nodes than faulty ones. This is the bound PBFT meets.
:::

## Oral messages: the OM(m) algorithm

Lamport, Shostak and Pease's algorithm $OM(m)$ tolerates $m$ traitors with $n \ge 3m + 1$ by recursion.
Let $\text{majority}(v_1, \dots, v_k)$ be the value held by a strict majority, or a default (we use 0,
"retreat") when there is none.

* $OM(0)$: the commander sends its value to every lieutenant; each lieutenant uses the value received.
* $OM(m)$, $m > 0$:
  1. The commander sends its value to every lieutenant.
  2. Each lieutenant $i$, with received value $v_i$, acts as commander in $OM(m-1)$ to send $v_i$ to
     the other $n - 2$ lieutenants.
  3. Each lieutenant $i$ takes $v_i$ and, for each $j \ne i$, the value $v_j$ it obtained from $j$'s
     $OM(m-1)$, and uses $\text{majority}(v_1, \dots, v_{n-1})$.

The correctness proof is by induction on $m$. If the commander is loyal, every loyal lieutenant
relays the true value, and among the $n-1$ values each loyal lieutenant collects, at most $m$ come
from traitors; $n - 1 > 2m$ (because $n > 3m$) gives the true value a majority. If the commander is a
traitor, at most $m - 1$ lieutenants are traitors, $n - 1 > 3(m-1)$, so by induction every loyal
lieutenant obtains *the same* vector of values via the sub-calls, and hence the same majority.

Because traitors make finitely many sending choices in a run of fixed shape, you can check small
cases against **every** possible traitor behaviour, not just a few random ones.

```python run
from itertools import product
from collections import Counter

def run_om(n, m, traitors, order, lies):
    """OM(m) with general 0 as commander. Each message a traitor sends takes its value from `lies`."""
    lies = iter(lies)
    sent = [0]
    def send(src, v):
        sent[0] += 1
        return next(lies) if src in traitors else v
    def majority(vals):
        v, k = Counter(vals).most_common(1)[0]
        return v if k > len(vals) / 2 else 0            # default: retreat
    def om(m, cmd, lts, v):
        got = {i: send(cmd, v) for i in lts}
        if m == 0:
            return got
        sub = {j: om(m - 1, j, [k for k in lts if k != j], got[j]) for j in lts}
        return {i: majority([got[i]] + [sub[j][i] for j in lts if j != i]) for i in lts}
    return om(m, 0, list(range(1, n)), order), sent[0]

def traitor_messages(n, m, traitors):
    count = [0]
    class Zeros:
        def __iter__(self): return self
        def __next__(self):
            count[0] += 1
            return 0
    run_om(n, m, traitors, 1, Zeros())
    return count[0]

def check(n, m, traitors):
    k = traitor_messages(n, m, traitors)
    for order in (0, 1):
        for lies in product((0, 1), repeat=k):        # every possible traitor behaviour
            d, sent = run_om(n, m, traitors, order, lies)
            loyal = {i: v for i, v in d.items() if i not in traitors}
            if len(set(loyal.values())) > 1:
                return f"IC1 violated: order={order}, lies={lies}, loyal decisions={loyal}"
            if 0 not in traitors and set(loyal.values()) != {order}:
                return f"IC2 violated: order={order}, lies={lies}, loyal decisions={loyal}"
    return f"ok against all {2 * 2 ** k} behaviours ({sent} messages per run)"

for n in (3, 4):
    for t in range(n):
        print(f"n={n}, OM(1), traitor {t}: {check(n, 1, {t})}")
```

With three generals the search finds the attack in a few milliseconds: a traitorous lieutenant
claims the commander said 0, the loyal lieutenant holds one vote for 1 and one for 0, has no majority
and retreats, violating IC2. With four generals every one of the traitor's behaviours fails.

The price is **message complexity**. $OM(m)$ sends $(n-1) + (n-1)(n-2) + \dots$ messages, roughly
$n^{m+1}$: exponential in the number of faults. Four generals and one traitor need 9 messages; seven
generals and two traitors already need $6 + 6 \cdot 5 + 6 \cdot 5 \cdot 4 = 156$. $OM$ is a proof of
possibility, not a practical protocol.

## Signatures change the picture: Dolev-Strong

With signatures a lie about someone else is detectable, so the $n > 3f$ bound for broadcast
disappears. **Dolev and Strong**'s 1983 protocol solves Byzantine broadcast for *any* number of
traitors $f < n$ in $f + 1$ synchronous rounds.

* A **signature chain** for value $v$ is $v$ signed by the sender, then countersigned by a sequence of
  distinct nodes.
* In round 1 the sender signs its value and sends it to everyone.
* In round $r$, a node **accepts** a chain if it has exactly $r$ distinct valid signatures, the first
  being the sender's, and the node's own signature is not among them. If the value is new to the node,
  it adds it to its **extracted set** and, if $r \le f$, adds its own signature and relays it to all.
* After round $f+1$, a node with exactly one extracted value outputs it; otherwise it outputs a fixed
  "sender faulty" value.

:::proof Why agreement holds
Suppose correct node $i$ extracts $v$ in round $r$. If $r \le f$, $i$ relays $v$ with $r+1$ signatures
in round $r + 1$, and every correct node accepts it, so all extract $v$. If $r = f + 1$, the chain $i$
accepted has $f+1$ distinct signers, so at least one is a correct node $j$; $j$ signed in some round
$r' \le f$ and then relayed to everyone, so every correct node extracted $v$ by round $r' + 1 \le f+1$.
Either way every value extracted by one correct node is extracted by all, so all extracted sets are
equal and all outputs agree. $\square$
:::

The waiting rule "a chain in round $r$ must have $r$ signatures" is what stops a traitor from
whispering a value to one correct node at the last moment. Here is that attack, run with $f$ and with
$f+1$ rounds:

```python run
BOT = "SENDER FAULTY"

def dolev_strong(n, honest, sender_msgs, byz_chains, rounds):
    """sender_msgs: {node: value} the sender (node 0) signs in round 1.
    byz_chains: {round: [(dst, value, signers)]} chains the Byzantine nodes deliver in that round;
    they can only use signatures of Byzantine nodes or chains they have seen."""
    extracted = {i: set() for i in honest}
    inbox = {1: [(dst, v, (0,)) for dst, v in sender_msgs.items()]}
    for r in range(1, rounds + 1):
        for dst, v, sig in inbox.get(r, []) + byz_chains.get(r, []):
            if dst not in extracted:
                continue
            valid = len(set(sig)) == len(sig) == r and sig[0] == 0 and dst not in sig
            if valid and v not in extracted[dst]:
                extracted[dst].add(v)
                if r < rounds:
                    inbox.setdefault(r + 1, []).extend(
                        (k, v, sig + (dst,)) for k in range(n) if k != dst)
    return {i: (next(iter(e)) if len(e) == 1 else BOT) for i, e in sorted(extracted.items())}

# n = 4: the sender (0) and node 1 are Byzantine, f = 2; nodes 2 and 3 are correct.
# The sender signs "retreat" for both; in round 2 node 1 shows node 2 alone a chain for "attack".
late_whisper = {2: [(2, "attack", (0, 1))]}
for rounds in (2, 3):
    print(f"{rounds} rounds:", dolev_strong(4, [2, 3], {2: "retreat", 3: "retreat"}, late_whisper, rounds))
```

With $f = 2$ rounds the whisper arrives in the final round, node 2 sees two values and outputs "sender
faulty", node 3 outputs "retreat": disagreement. With $f + 1 = 3$ rounds node 2 relays the chain, node
3 also extracts "attack", and both agree that the sender is faulty. The traitors cannot repeat the
trick in round 3, because a round-3 chain needs three distinct signers and only two traitors exist:
one signer must be correct, and a correct signer would have relayed to everyone.

Signatures cost CPU time (a public-key signature takes tens of microseconds to verify, against
nanoseconds for a message authentication code), and Dolev-Strong still needs synchrony and $O(n^3)$
signatures. But the idea of **certificates**, signed evidence that a quorum said something, is the
backbone of every practical BFT protocol.

## PBFT: Byzantine fault tolerance in practice

Miguel Castro and Barbara Liskov's **Practical Byzantine Fault Tolerance** (1999) showed that BFT
state machine replication could run with only modest overhead over an unreplicated service. It
replicates a state machine on $n = 3f + 1$ replicas, is **safe under full asynchrony** and **live
under partial synchrony**, exactly like Paxos, and it uses MACs on the normal path to keep
cryptography cheap.

The replicas move through numbered **views**; in view $v$ the **primary** is replica $v \bmod n$.
A client sends a request to the primary and waits for $f + 1$ matching replies (at least one from a
correct replica). The normal case has three phases for each request at sequence number $s$:

```text
client   --request-->  primary
primary  --PRE-PREPARE(v, s, d)-->  all backups          (d = digest of the request)
backup i --PREPARE(v, s, d, i)-->   all                   (I accept this assignment)
         ... replica is PREPARED when it holds the pre-prepare and 2f matching prepares
replica  --COMMIT(v, s, d, i)-->    all
         ... replica COMMITS when it holds 2f+1 matching commits, then executes in order of s
replica  --REPLY-->  client
```

Why $2f + 1$? A **quorum** is any set of $2f+1$ replicas.

:::theorem Quorum intersection
With $n = 3f + 1$, any two quorums of size $2f + 1$ share at least $f + 1$ replicas, so at least one
correct replica.
:::

:::proof
$|Q_1 \cap Q_2| \ge |Q_1| + |Q_2| - n = 2(2f+1) - (3f+1) = f + 1$. At most $f$ replicas are faulty, so
at least one replica in the intersection is correct. $\square$
:::

A correct replica sends at most one PREPARE per view and sequence number. So if one quorum prepared
digest $d$ and another prepared $d'$ for the same $(v, s)$, a correct replica in both would have
prepared two digests, which it never does. Hence **prepared certificates for the same $(v, s)$ agree**,
even when the primary equivocates. The commit phase makes the decision survive view changes: a
committed request is prepared at $f+1$ correct replicas, so any $2f+1$ view-change messages include
at least one that reports it.

:::example Why must the quorum be 2f+1?
**Problem.** Show experimentally that PBFT with quorums of $2f+1$ out of $3f+1$ never lets correct
replicas commit different requests at the same sequence number, even with an equivocating primary, and
that a quorum one smaller does.

**Plan.** Simulate one sequence number with randomly ordered delivery and $f$ Byzantine replicas that
send PREPARE and COMMIT votes for *both* digests to random replicas; if the primary is Byzantine, it
equivocates, sending digest A to some replicas and B to others. Run thousands of seeds for the correct
quorum and for a quorum one too small, and stop at the first safety violation.

**Solution.**

```python run
import random

def pbft_slot(n, q, byz, seed):
    """One slot in view 0, primary = replica 0. Honest replicas accept the first PRE-PREPARE from the
    primary; PREPARED(d) = pre-prepare for d + (q-1) PREPAREs for d from distinct backups; then they
    broadcast COMMIT(d) and commit d on q COMMITs for d. Returns {honest replica: committed digest}."""
    rng = random.Random(seed)
    net = []                                         # (dst, kind, digest, src)
    def bcast(src, kind, d):
        net.extend((j, kind, d, src) for j in range(n))
    if 0 in byz:
        net.extend((j, "pre", rng.choice("AB"), 0) for j in range(n))   # equivocating primary
    else:
        bcast(0, "pre", "A")
    for b in byz:                                    # Byzantine votes for everything
        for kind in ("prep", "commit"):
            for d in "AB":
                net.extend((j, kind, d, b) for j in range(n) if rng.random() < 0.8)
    st = {i: {"pre": None, "prep": {}, "com": {}, "sent": False, "done": None}
          for i in range(n) if i not in byz}
    while net:
        j, kind, d, src = net.pop(rng.randrange(len(net)))   # random delivery order
        if j not in st:
            continue
        s = st[j]
        if kind == "pre" and src == 0 and s["pre"] is None:
            s["pre"] = d
            if j != 0:
                bcast(j, "prep", d)
        elif kind == "prep" and src != 0:
            s["prep"].setdefault(d, set()).add(src)
        elif kind == "commit":
            s["com"].setdefault(d, set()).add(src)
        d0 = s["pre"]
        if d0 and not s["sent"] and len(s["prep"].get(d0, ())) >= q - 1:
            s["sent"] = True
            bcast(j, "commit", d0)
        if s["sent"] and s["done"] is None and len(s["com"].get(d0, ())) >= q:
            s["done"] = d0
    return {i: s["done"] for i, s in st.items()}

def check(n, f, q, trials=3000):
    committed = 0
    for seed in range(trials):
        byz = set(random.Random(seed).sample(range(n), f))
        res = pbft_slot(n, q, byz, seed)
        vals = {d for d in res.values() if d}
        if len(vals) > 1:
            return f"SAFETY VIOLATED (seed {seed}, Byzantine {sorted(byz)}): {res}"
        committed += bool(vals)
    return f"safe in {trials} runs; a value was committed in {committed}"

for n, f, q in ((4, 1, 3), (4, 1, 2), (7, 2, 5), (7, 2, 4)):
    print(f"n={n}, f={f}, quorum {q}: {check(n, f, q)}")
```

**Check.** With quorum $2f+1$ thousands of adversarial runs stay safe, and almost all of them commit
something, so the protocol is not "safe" merely by doing nothing. With one fewer, an equivocating
primary gets two groups of correct replicas to commit different requests at the same sequence number
within the first few seeds. The numbers are not tuning parameters: they are the quorum intersection
theorem, since $2(2f) - (3f+1) = f - 1$ leaves room for every common replica to be faulty.
:::

### View change

If the primary is faulty (it equivocates, stalls, or censors requests), backups time out and start a
**view change** to view $v + 1$. Each sends a VIEW-CHANGE message containing its latest stable
**checkpoint** and a **prepared certificate** (the pre-prepare plus $2f$ prepares) for every request it
prepared after it. The new primary collects $2f + 1$ VIEW-CHANGE messages and, for each sequence
number, re-proposes the digest from the certificate with the **highest view**, or a no-op if none. This
is exactly Paxos's rule "adopt the value of the highest-numbered accepted proposal" (dist-301,
lesson 5), with certificates replacing trust. Correct replicas check the new primary's choice against
the certificates, so it cannot cheat. Checkpoints, taken every few hundred requests and certified by
$2f+1$ signatures, let replicas discard old log entries.

:::example Sizing a BFT deployment
**Problem.** A consortium wants a replicated ledger that survives two simultaneously compromised
replicas *and*, independently, one replica down for maintenance. How many replicas does PBFT need,
what quorum, and how many messages does one request cost in the normal case?

**Plan.** A replica that is down behaves like a (silent) Byzantine one, so count it in $f$. Then apply
$n = 3f+1$, $q = 2f+1$, and count the messages of each phase.

**Solution.**

1. Faults to tolerate: $f = 2 + 1 = 3$.
2. Replicas: $n = 3f + 1 = 10$. Quorum: $q = 2f + 1 = 7$. Client waits for $f + 1 = 4$ matching replies.
3. Messages: pre-prepare $n - 1 = 9$; prepare $(n-1)(n-1) = 81$ (each backup to all others); commit
   $n(n-1) = 90$; replies $n = 10$. Total about $190$, quadratic in $n$.

```python run
def pbft_costs(f):
    n, q = 3 * f + 1, 2 * f + 1
    msgs = (n - 1) + (n - 1) * (n - 1) + n * (n - 1) + n
    overlap = 2 * q - n
    return n, q, msgs, overlap
for f in (1, 2, 3, 10, 33):
    n, q, msgs, overlap = pbft_costs(f)
    print(f"f={f:2}: n={n:3}, quorum={q:3}, quorum overlap={overlap:3} (> f={f}), "
          f"normal-case messages={msgs}")
```

**Check.** The overlap of two quorums is always $f + 1$, one more than the number of liars. For
$f = 3$ we need 10 replicas and about 190 messages per request; for $f = 33$ (100 replicas) about
20,000. This quadratic growth is why permissioned BFT systems stay small and why newer protocols work
to make the normal case linear.
:::

## Costs, and BFT after PBFT

Byzantine tolerance is expensive in four currencies:

| Cost | Crash fault tolerance (Raft) | Byzantine fault tolerance (PBFT) |
|---|---|---|
| Replicas for $f$ faults | $2f + 1$ | $3f + 1$ |
| Normal-case messages per decision | $O(n)$ | $O(n^2)$ |
| Message rounds to commit | 2 (leader to followers and back) | 3 phases |
| Cryptography | none needed | MACs or signatures on every message |

And a hidden fifth: BFT assumes faults are **independent**. Four replicas running the same software
with the same bug are one fault, not four. Serious deployments pair BFT with diversity (different
implementations, operating systems or administrators), which is itself costly.

Later protocols attack these costs:

* **Zyzzyva** (2007) speculates: replicas execute the primary's order immediately and clients detect
  inconsistency, which is fast when nobody misbehaves.
* **Tendermint** (2014 onward) rotates the proposer every height and gossips votes, fitting public
  blockchains with hundreds of validators (lesson 6).
* **HotStuff** (Yin, Malkhi, Reiter, Gueta and Abraham, 2019) has replicas send votes only to the
  leader, which combines $2f+1$ of them into one **threshold signature**, making each phase linear,
  and pipelines the phases of successive blocks. Its view change is also linear, a property called
  **optimistic responsiveness**: progress at network speed once a correct leader is in charge.

:::warning Common mistakes
1. **Using $2f+1$ replicas against Byzantine faults.** Majorities of $2f+1$ intersect in one node,
   which may be the liar. Byzantine quorums must intersect in at least $f+1$ nodes.
2. **Forgetting that a faulty node can say different things to different nodes.** Every Byzantine
   argument (the hexagon, the equivocating primary) uses exactly this. Testing only "crash" or "always
   lies the same way" behaviours misses the real attacks; check against all behaviours on small cases.
3. **Treating signatures as free.** They change the theory ($f < n$ for broadcast) but cost real CPU
   time; PBFT uses MACs on the normal path for this reason.
4. **Believing BFT protects against a common bug.** Identical replicas fail identically. The $f$ in
   $3f+1$ counts *independent* faults.
5. **Thinking $3f+1$ is only needed without signatures.** For broadcast in synchrony, signatures allow
   any $f < n$. For consensus under partial synchrony, $n \ge 3f+1$ holds even with signatures.
6. **Accepting the client's first reply.** A client of a BFT service needs $f+1$ matching replies;
   one reply may come from a faulty replica.
:::

:::quiz Quick check
- q: "Why can three generals not tolerate one traitor without signatures?"
  options: ["A loyal node cannot distinguish a lying commander from a lying lieutenant, as the hexagon argument shows", "Three messages are not enough to send the order", "Majority voting needs an odd number of voters", "The commander cannot reach both lieutenants in one round"]
  answer: A
  solution: |
    1. In the hexagon argument each pair of adjacent nodes sees exactly what it would see in a triangle with the third node Byzantine.
    2. Validity forces two pairs to decide 0 and 1, and the third pair, which straddles them, would then violate agreement.
    3. B, C and D are not the issue: the problem is indistinguishability, not message count, parity or reachability.
- q: "Two PBFT quorums of 2f+1 replicas out of 3f+1 must share at least how many replicas?"
  options: ["1", "f", "f + 1", "2f + 1"]
  answer: C
  solution: |
    1. Their intersection is at least 2(2f+1) - (3f+1) = f + 1.
    2. With at most f faulty replicas, f + 1 guarantees one correct replica in common.
    3. A is the crash-fault intersection of majorities; B would allow all common replicas to be faulty; D is the quorum size itself.
- q: "Which statements about Dolev-Strong broadcast are true? Select all that apply."
  type: multi
  options: ["It tolerates any number of Byzantine nodes f < n", "It runs for f + 1 synchronous rounds", "It works without any signatures", "A chain accepted in round r must carry r distinct signatures"]
  answer: [A, B, D]
  solution: |
    1. A and B: with unforgeable signatures, f + 1 rounds suffice for any f < n.
    2. C is false: signatures are exactly what lets it beat the 3f + 1 bound.
    3. D is the rule that stops a traitor from whispering a value to one correct node in the last round.
- q: "In a PBFT view change, which value does the new primary re-propose for a sequence number?"
  options: ["The one from the prepared certificate with the highest view among 2f+1 view-change messages", "The value reported by the most replicas", "The value the old primary sent last", "Any value, since the old view committed nothing"]
  answer: A
  solution: |
    1. A committed request was prepared by at least f + 1 correct replicas, so any 2f + 1 view-change messages include at least one certificate for it.
    2. Taking the highest-view certificate, as in Paxos, preserves any value that may have been committed.
    3. B can be fooled by Byzantine reports; C trusts a possibly faulty primary; D is unsafe because some replicas may have committed.
:::

## Exercises

:::exercise [easy] How many faults, how big a quorum?
Write `max_faults(n)`, the largest number of Byzantine faults that consensus with $n$ replicas can
tolerate under partial synchrony, and `bft_quorum(n)`, the smallest quorum size $q$ such that any two
quorums intersect in at least $f + 1$ replicas **and** a quorum of correct replicas always exists
($q \le n - f$), with $f = $ `max_faults(n)`.

```python starter
def max_faults(n):
    pass

def bft_quorum(n):
    pass
```

```python tests
assert [max_faults(n) for n in range(1, 11)] == [0, 0, 0, 1, 1, 1, 2, 2, 2, 3]
assert bft_quorum(4) == 3 and bft_quorum(7) == 5 and bft_quorum(10) == 7
assert bft_quorum(5) == 4, "n=5, f=1: q must satisfy 2q - 5 >= 2"
for n in range(1, 40):
    f, q = max_faults(n), bft_quorum(n)
    assert 2 * q - n >= f + 1, (n, q)
    assert q <= n - f, (n, q)
```

:::solution
```python
def max_faults(n):
    return (n - 1) // 3

def bft_quorum(n):
    f = max_faults(n)
    # two quorums overlap in at least 2q - n replicas; need 2q - n >= f + 1
    return -(-(n + f + 1) // 2)       # ceiling of (n + f + 1) / 2
```
From $n \ge 3f + 1$ we get $f = \lfloor (n-1)/3 \rfloor$. Intersection needs $2q - n \ge f + 1$, so
$q = \lceil (n + f + 1)/2 \rceil$. For $n = 3f+1$ this is exactly $2f + 1$; with spare replicas
($n = 5$, $f = 1$) the quorum grows to 4 and still leaves $n - f = 4$ correct replicas able to form one.
:::
:::

:::exercise [easy] Is the overlap trustworthy?
Write `honest_overlap(n, f, q)`: the minimum number of **correct** replicas guaranteed to be in the
intersection of two quorums of size $q$ among $n$ replicas with up to $f$ Byzantine ones (never below
0). Then write `safe(n, f, q)` returning `True` when that number is at least 1.

```python starter
def honest_overlap(n, f, q):
    pass

def safe(n, f, q):
    pass
```

```python tests
assert honest_overlap(4, 1, 3) == 1
assert honest_overlap(4, 1, 2) == 0
assert honest_overlap(7, 2, 5) == 1
assert honest_overlap(3, 0, 2) == 1, "crash-free Raft majority"
assert honest_overlap(10, 3, 10) == 7
assert safe(4, 1, 3) and not safe(4, 1, 2) and not safe(3, 1, 2)
```

:::solution
```python
def honest_overlap(n, f, q):
    return max(0, 2 * q - n - f)

def safe(n, f, q):
    return honest_overlap(n, f, q) >= 1
```
Two quorums share at least $2q - n$ replicas, and in the worst case all $f$ faulty ones are among them,
leaving $2q - n - f$ correct ones. The simulation in the lesson found violations exactly when this was 0.
:::
:::

:::exercise [medium] OM(1) by hand, checked by search
Implement $OM(1)$ for $n$ generals, commander 0, and one traitor. `om1(n, order, traitor, lies)`:
`lies` is an iterator of bits that supplies the value of each message the traitor sends, in the order
they are sent: first the commander's messages to lieutenants $1, \dots, n-1$, then each lieutenant
$j = 1, \dots, n-1$ relays its value to the other lieutenants in increasing order. Return a dict
`{lieutenant: decision}` for all lieutenants, deciding by strict majority with default 0.

```python starter
def om1(n, order, traitor, lies):
    pass
```

```python tests
from itertools import product
assert om1(4, 1, None, iter([])) == {1: 1, 2: 1, 3: 1}
assert om1(3, 1, 1, iter([0])) == {1: 1, 2: 0}, "IC2 fails with three generals: loyal lieutenant 2 retreats"
def traitor_count(n, t):
    return (n - 1) if t == 0 else (n - 2)
for n in (4, 5):
    for t in range(n):
        for order in (0, 1):
            for lies in product((0, 1), repeat=traitor_count(n, t)):
                d = om1(n, order, t, iter(lies))
                loyal = {i: v for i, v in d.items() if i != t}
                assert len(set(loyal.values())) == 1, (n, t, order, lies, d)
                if t != 0:
                    assert set(loyal.values()) == {order}, (n, t, order, lies, d)
```

:::hint
First build `got[i]`, what each lieutenant received from the commander. Then build
`relay[(j, i)]`, what lieutenant `i` heard from `j` about the commander, drawing from `lies` when
`j == traitor`. Each lieutenant `i` votes over `got[i]` and `relay[(j, i)]` for all `j != i`.
:::

:::solution
```python
from collections import Counter

def om1(n, order, traitor, lies):
    lts = list(range(1, n))
    got = {i: (next(lies) if traitor == 0 else order) for i in lts}
    relay = {}
    for j in lts:
        for i in lts:
            if i != j:
                relay[(j, i)] = next(lies) if j == traitor else got[j]
    out = {}
    for i in lts:
        vals = [got[i]] + [relay[(j, i)] for j in lts if j != i]
        v, k = Counter(vals).most_common(1)[0]
        out[i] = v if k > len(vals) / 2 else 0
    return out
```
With $n \ge 4$ and a loyal commander, each loyal lieutenant holds $n-1 \ge 3$ values of which only one
comes from the traitor, so the order wins. With a traitorous commander, all lieutenants are loyal and
relay honestly, so every lieutenant ends with the same multiset of values and the same majority. The
exhaustive loop checks every traitor behaviour, which is a proof for these sizes.
:::
:::

:::exercise [medium] Accepting a signature chain
In Dolev-Strong a node `me` receives, in round `r`, a chain `(value, signers)`. Write
`accept(chain, r, me, sender, n)` that returns `True` exactly when the chain is acceptable: `signers` is
a tuple of exactly `r` distinct node ids in `range(n)`, the first is `sender`, and `me` is not among
them.

```python starter
def accept(chain, r, me, sender, n):
    pass
```

```python tests
assert accept(("attack", (0,)), 1, 2, 0, 4)
assert not accept(("attack", (0,)), 2, 2, 0, 4), "round 2 needs two signatures"
assert accept(("attack", (0, 1)), 2, 2, 0, 4)
assert not accept(("attack", (1, 0)), 2, 2, 0, 4), "the sender must sign first"
assert not accept(("attack", (0, 1, 1)), 3, 2, 0, 4), "signers must be distinct"
assert not accept(("attack", (0, 2)), 2, 2, 0, 4), "a node never re-accepts its own relay"
assert not accept(("attack", (0, 7)), 2, 2, 0, 4), "unknown signer"
```

:::solution
```python
def accept(chain, r, me, sender, n):
    value, signers = chain
    return (len(signers) == r
            and len(set(signers)) == r
            and all(0 <= s < n for s in signers)
            and signers[0] == sender
            and me not in signers)
```
Requiring exactly $r$ distinct signers in round $r$ is what makes late values propagate: a chain
accepted in the last round $f+1$ must contain a correct signer, who relayed the value earlier to
everyone. Allowing repeated signers would let two traitors build arbitrarily long chains alone.
:::
:::

:::exercise [hard] OM(m) in general
Implement the recursive `om(n, m, traitors, order, liar)` for commander 0 and lieutenants
$1, \dots, n-1$. Every time a traitor sends a message, call `liar(src, dst, true_value)` to get the
value actually sent. Return `{lieutenant: decision}` (strict majority, default 0). The tests check
IC1 and IC2 for $n = 7$, $m = 2$ against thousands of random traitor strategies, and check that
$n = 6$ can fail.

```python starter
def om(n, m, traitors, order, liar):
    pass
```

```python tests
import random
def random_liar(seed):
    rng = random.Random(seed)
    return lambda src, dst, v: rng.randint(0, 1)
def ok(n, m, traitors, order, seed):
    d = om(n, m, traitors, order, random_liar(seed))
    loyal = {i: v for i, v in d.items() if i not in traitors}
    if len(set(loyal.values())) > 1:
        return False
    if 0 not in traitors and set(loyal.values()) != {order}:
        return False
    return True
assert om(4, 1, set(), 1, None) == {1: 1, 2: 1, 3: 1}
for seed in range(1500):
    rng = random.Random(seed)
    traitors = set(rng.sample(range(7), 2))
    assert ok(7, 2, traitors, rng.randint(0, 1), seed), (seed, traitors)
bad = 0
for seed in range(1500):
    rng = random.Random(seed)
    traitors = set(rng.sample(range(6), 2))
    bad += not ok(6, 2, traitors, rng.randint(0, 1), seed)
assert bad > 0, "with n = 6 and two traitors some strategy should break OM(2)"
```

:::hint
Write an inner recursive function `rec(m, cmd, lts, v)` that returns the decisions of the lieutenants
in `lts` for a sub-instance. Step 1 builds `got`; for `m > 0`, call `rec(m - 1, j, others, got[j])` for
each `j`, then each `i` takes the majority of `got[i]` and the values `sub[j][i]`.
:::

:::solution
```python
from collections import Counter

def om(n, m, traitors, order, liar):
    def send(src, dst, v):
        return liar(src, dst, v) if src in traitors else v
    def majority(vals):
        v, k = Counter(vals).most_common(1)[0]
        return v if k > len(vals) / 2 else 0
    def rec(m, cmd, lts, v):
        got = {i: send(cmd, i, v) for i in lts}
        if m == 0:
            return got
        sub = {j: rec(m - 1, j, [k for k in lts if k != j], got[j]) for j in lts}
        return {i: majority([got[i]] + [sub[j][i] for j in lts if j != i]) for i in lts}
    return rec(m, 0, list(range(1, n)), order)
```
The recursion mirrors the induction proof: a sub-instance $OM(m-1)$ run by lieutenant $j$ has
$n - 1$ participants and must tolerate the remaining traitors. With $n = 7$ and $m = 2$ every level
satisfies $n' > 3m'$; with $n = 6$ the top level has $6 \le 3 \cdot 2$, and random strategies soon find
a violation, matching the lower bound. Random testing is not a proof for $n = 7$ (there are $2^{31}$
behaviours for some traitor pairs), but the induction is.
:::
:::

:::exercise [hard] The new primary's choice
In a PBFT view change, the new primary collects VIEW-CHANGE messages. Each is a dict mapping sequence
numbers to a prepared certificate `(view, digest)` (only for requests that replica prepared). Write
`new_view(messages, f)` that returns `None` if fewer than $2f + 1$ messages were collected, and
otherwise a dict from every sequence number from 1 to the highest one mentioned to the digest the new
primary must re-propose: the digest of the certificate with the **highest view** for that number, or
`"null"` if no message has a certificate for it.

```python starter
def new_view(messages, f):
    pass
```

```python tests
vc = [
    {1: (0, "a"), 2: (0, "b")},
    {1: (0, "a"), 2: (1, "c")},
    {1: (0, "a"), 4: (1, "e")},
]
assert new_view(vc, 1) == {1: "a", 2: "c", 3: "null", 4: "e"}
assert new_view(vc[:2], 1) is None, "need 2f + 1 = 3 messages"
assert new_view([{}, {}, {}], 1) == {}
assert new_view([{3: (2, "x")}, {3: (5, "y")}, {}, {3: (4, "z")}, {}], 2) == {1: "null", 2: "null", 3: "y"}
```

:::hint
Loop over all certificates, keeping for each sequence number the pair with the largest view. Tuples
compare by their first element first.
:::

:::solution
```python
def new_view(messages, f):
    if len(messages) < 2 * f + 1:
        return None
    best = {}
    for m in messages:
        for s, (v, d) in m.items():
            if s not in best or v > best[s][0]:
                best[s] = (v, d)
    top = max(best, default=0)
    return {s: best[s][1] if s in best else "null" for s in range(1, top + 1)}
```
Why the highest view: if some correct replica committed digest $d$ at $(v, s)$, then $f+1$ correct
replicas prepared it in view $v$, and any $2f+1$ view-change messages include one of them. A
certificate from a *later* view $v' > v$ for the same $s$ can exist only if it, too, re-proposed $d$
(by induction over views, exactly the Paxos argument). So the highest certificate always carries the
committed digest. Gaps get no-ops so that execution, which follows sequence order, never stalls.
:::
:::

:::summary
- **Byzantine** faults are arbitrary: a faulty node may lie, equivocate and collude. They model
  corrupted hardware, divergent software and attackers.
- Without signatures Byzantine agreement needs **$n \ge 3f+1$**; the **hexagon argument** shows three
  nodes cannot tolerate one liar, and simulation by groups extends it to $n \le 3f$.
- **OM(m)** achieves the bound with recursion and majority votes, at exponential message cost; small
  cases can be verified against every traitor behaviour by search.
- **Signatures** let **Dolev-Strong** solve broadcast for any $f < n$ in $f + 1$ rounds; certificates
  of signed votes are the basis of practical protocols.
- **PBFT** runs $n = 3f+1$ replicas through pre-prepare, prepare and commit; **quorums of $2f+1$
  intersect in $f+1$**, so prepared certificates agree, and view changes adopt the highest-view
  certificate as Paxos does.
- BFT costs more replicas, $O(n^2)$ messages, cryptography and diversity; **HotStuff** linearises
  communication with threshold signatures and pipelining.
:::
