---
title: "Consensus: Paxos and Raft"
minutes: 110
objectives:
  - "State the consensus problem and explain why majorities let a cluster of 2f+1 nodes tolerate f crashes"
  - "Trace two-phase commit and explain why it blocks when the coordinator fails"
  - "Explain single-decree Paxos and why a proposer must adopt the highest-numbered accepted value"
  - "Explain Raft's terms, leader election, log replication and commitment rules, and simulate elections under crashes and partitions"
  - "Implement the follower and leader sides of Raft's log-consistency check and commit rule"
---

Kubernetes clusters, the systems that run a large share of the world's containerised software, keep
every piece of their configuration in **etcd**: a small key-value store replicated on three or five
machines. If etcd's replicas ever disagreed about which pods exist or which node holds which volume,
two machines could run the same database, both writing to the same disk. So etcd's replicas must agree
on every change, in the same order, even when a machine crashes in the middle of an update or the
network splits the cluster in two. Lesson 4 ended with exactly this need: to fail over safely, all
nodes must agree who the leader is. Agreeing on anything at all, despite crashes and an unreliable
network, is called **consensus**, and etcd solves it with **Raft**, the algorithm at the centre of this
lesson and of this module's project.

## The consensus problem

In the **consensus** problem, each of several nodes may **propose** a value, and the nodes must
**decide** on one, such that:

* **Agreement**: no two nodes decide different values.
* **Validity**: the decided value was proposed by some node (no making things up).
* **Integrity**: a node decides at most once.
* **Termination**: every node that does not crash eventually decides.

The first three are safety properties; termination is liveness (lesson 1). FLP says no deterministic
protocol can guarantee all four in an asynchronous network with even one crash, so practical
protocols guarantee the safety properties always and termination whenever the network is
well-behaved for long enough.

Why is this the key to replication? A **replicated log** is just a sequence of consensus instances:
"what is command 1?", "what is command 2?", and so on. Agree on every slot of the log, apply the log
as a replicated state machine (lesson 4), and every replica holds the same state.

The basic tool is the **majority quorum**. With $n$ nodes, any two sets of more than $n/2$ nodes share
at least one node. So if every decision must be accepted by a majority, two conflicting decisions would
need two majorities, and the node they share would have to accept both, which the protocol forbids. A
cluster of $n = 2f + 1$ nodes has majorities of size $f + 1$ and keeps working with $f$ nodes crashed:

| Nodes $n$ | Majority | Crashes tolerated |
|---|---|---|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Even sizes add cost without adding tolerance, which is why consensus clusters almost always have 3 or 5
members.

## Two-phase commit: agreement that blocks

Before consensus, consider a related problem from databases. A transaction updates data on several
machines (**participants**): debit an account on one, credit another on a second. **Atomic commit**
requires that either all participants commit or all abort. The classic protocol is **two-phase commit
(2PC)**, run by a **coordinator**:

1. **Prepare phase.** The coordinator sends `prepare` to every participant. Each participant decides
   whether it *can* commit (no constraint violated, data written durably to its log). If yes, it records
   "prepared" on disk and votes **yes**; from now on it has promised to commit if told to, and may not
   change its mind. Otherwise it votes **no** and aborts.
2. **Commit phase.** If every vote is yes, the coordinator writes "commit" to its own log and sends
   `commit` to all; otherwise (any no, or a timeout) it sends `abort`.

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

class Coordinator:
    def __init__(self, name, participants, crash_after_votes=False):
        self.name, self.participants = name, participants
        self.votes, self.decision = {}, None
        self.crash_after_votes = crash_after_votes
    def on_timer(self, msg):
        if msg == "start":
            for p in self.participants:
                self.net.send(self.name, p, "prepare")      # phase 1
            self.net.set_timer(self.name, 100, "timeout")
        elif msg == "timeout" and self.decision is None:
            self.decide("abort")                             # a missing vote counts as no
    def on_message(self, src, vote):
        self.votes[src] = vote
        if vote == "no":
            self.decide("abort")
        elif len(self.votes) == len(self.participants):
            if self.crash_after_votes:
                self.net.crash(self.name)                    # dies before announcing
                return
            self.decide("commit")
    def decide(self, outcome):
        if self.decision is None:
            self.decision = outcome                          # (written to its log first)
            for p in self.participants:
                self.net.send(self.name, p, outcome)         # phase 2

class Participant:
    def __init__(self, name, vote):
        self.name, self.vote, self.state = name, vote, "working"
    def on_message(self, src, msg):
        if msg == "prepare":
            self.state = "prepared" if self.vote == "yes" else "aborted"
            self.net.send(self.name, src, self.vote)
        elif msg in ("commit", "abort"):
            self.state = {"commit": "committed", "abort": "aborted"}[msg]

def scenario(title, votes, crash_after_votes=False):
    net = Net(seed=1)
    names = [f"P{i + 1}" for i in range(len(votes))]
    net.add(Coordinator("C", names, crash_after_votes))
    for n, v in zip(names, votes):
        net.add(Participant(n, v))
    net.set_timer("C", 0, "start")
    net.run(until=1000)
    states = {n: net.nodes[n].state for n in names}
    print(f"{title:37} decision={net.nodes['C'].decision!s:7} {states}")

scenario("all vote yes", ["yes", "yes", "yes"])
scenario("P2 votes no", ["yes", "no", "yes"])
scenario("coordinator crashes after the votes", ["yes", "yes", "yes"], crash_after_votes=True)
```

The third line shows 2PC's flaw. All three participants voted yes and are **prepared**: they have
promised to commit if asked, so none may abort on its own; but none knows whether the coordinator
decided commit (perhaps it did and told someone) or abort (perhaps it timed out). They must wait,
holding their locks, until the coordinator recovers. 2PC is a **blocking** protocol. It is still used
everywhere (inside distributed databases, and in the XA standard), usually with the coordinator itself
replicated by a consensus protocol so that "the coordinator crashed" stops being a long outage.

Note the difference in goals. 2PC needs *every* participant's yes, because each participant has a veto
(perhaps its disk is full). Consensus needs only a *majority* to agree on *some* proposed value, which is
exactly what lets it carry on when a minority has crashed.

## Paxos: the idea at the heart of consensus

Leslie Lamport's **Paxos** (described in *The Part-Time Parliament*, published in 1998, and more
accessibly in *Paxos Made Simple*, 2001) was the first practical consensus algorithm proven correct in
the asynchronous crash-recovery model. Google's Chubby lock service and Spanner, and Apache ZooKeeper's
similar protocol Zab, belong to its family. Single-decree Paxos decides *one* value. Nodes play three
roles: **proposers** suggest values, **acceptors** vote, **learners** find out the result. Every proposal
carries a unique **proposal number** (or ballot), for example a counter combined with the proposer's id,
so that numbers are totally ordered.

**Phase 1 (prepare / promise).** A proposer picks a number $n$ larger than any it has used and sends
`prepare(n)` to the acceptors. An acceptor that has not already promised a number $\ge n$ replies
`promise(n)`, including the highest-numbered proposal it has already **accepted**, if any, and promises
never to accept a proposal numbered less than $n$.

**Phase 2 (accept / accepted).** If a majority promised, the proposer sends `accept(n, v)`, where $v$ is
**the value of the highest-numbered proposal reported in the promises**, or its own value if none
reported any. An acceptor accepts unless it has since promised a number greater than $n$. A value is
**chosen** once a majority of acceptors has accepted the same proposal.

The rule in bold is the whole trick. Once a value $v$ might have been chosen by a majority, any later
proposer's phase 1 reaches a majority that overlaps it, so it hears about $v$ and must propose $v$
again. Values can be re-proposed under new numbers, but a different value can never be chosen.

```python run
class Acceptor:
    def __init__(self, name):
        self.name, self.promised, self.accepted = name, 0, None   # accepted = (n, value)
    def prepare(self, n):
        if n > self.promised:
            self.promised = n
            return ("promise", self.accepted)
        return None                                  # ignore: already promised higher
    def accept(self, n, v):
        if n >= self.promised:
            self.promised, self.accepted = n, (n, v)
            return "accepted"
        return None

def propose(n, my_value, acceptors, reach_prepare, reach_accept):
    """Run both phases, reaching only the named acceptors in each phase."""
    replies = [a.prepare(n) for a in acceptors if a.name in reach_prepare]
    promises = [r for r in replies if r is not None]
    if len(promises) <= len(acceptors) // 2:
        return f"  n={n}: only {len(promises)} promises, gives up"
    reported = [acc for _, acc in promises if acc is not None]
    value = max(reported)[1] if reported else my_value   # adopt the highest accepted value
    oks = [a.accept(n, value) for a in acceptors if a.name in reach_accept]
    count = sum(r == "accepted" for r in oks)
    status = "CHOSEN" if count > len(acceptors) // 2 else "not chosen (yet)"
    return f"  n={n}: wanted {my_value!r}, proposed {value!r}, accepted by {count} -> {status}"

print("Run 1: X reaches a majority before Y's proposer arrives")
A = [Acceptor(x) for x in ("A1", "A2", "A3")]
print(propose(1, "X", A, {"A1", "A2", "A3"}, {"A1", "A2"}))
print(propose(2, "Y", A, {"A2", "A3"}, {"A2", "A3"}))
print("  acceptors hold:", [a.accepted for a in A])

print("Run 2: X is accepted only by A1, then Y wins, then X's proposer retries")
A = [Acceptor(x) for x in ("A1", "A2", "A3")]
print(propose(1, "X", A, {"A1", "A2", "A3"}, {"A1"}))
print(propose(2, "Y", A, {"A2", "A3"}, {"A2", "A3"}))
print(propose(3, "X", A, {"A1", "A2"}, {"A1", "A2", "A3"}))
print("  acceptors hold:", [a.accepted for a in A])
```

In run 1, proposer 2 wanted `Y` but learnt from A2 that `X` had been accepted, so it proposed `X`: the
chosen value survived. In run 2, `X` was never chosen (only A1 accepted it), so `Y` was free to win;
when `X`'s proposer retried with number 3, it heard about both `(1, X)` and `(2, Y)`, adopted the
higher-numbered `Y`, and the decision stayed `Y`.

Paxos guarantees safety but not progress: two proposers can keep pre-empting each other with ever
higher numbers (**duelling proposers**). Practical systems elect a **distinguished proposer**, a
leader, to avoid this, and run **Multi-Paxos**: once a leader's phase 1 succeeds, it skips phase 1 for
later log slots and needs only one round trip per command. Filling in the details of Multi-Paxos
(leader changes, gaps in the log, membership changes) is notoriously hard; the 2007 paper *Paxos Made
Live* from Google describes the many surprises of building it for Chubby.

## Raft: consensus designed to be understood

Diego Ongaro and John Ousterhout designed **Raft** (*In Search of an Understandable Consensus
Algorithm*, 2014) to be easier to understand and implement than Multi-Paxos, with the same guarantees.
It separates the problem into **leader election**, **log replication** and **safety**, and has a
strong leader: all log entries flow from the leader to followers.

**Terms.** Time is divided into **terms**, numbered $1, 2, 3, \ldots$. Each term begins with an
election and has at most one leader. Every message carries the sender's term, and two rules apply
everywhere:

* If a node sees a term **higher** than its own, it adopts that term and becomes a follower.
* A node rejects any request carrying a term **lower** than its own.

Terms act as a logical clock (lesson 2) that exposes stale leaders, the fencing token that lesson 4
asked for.

**Roles.** Each node is a **follower**, a **candidate** or a **leader**. Raft uses just two RPCs:
`RequestVote` (sent by candidates) and `AppendEntries` (sent by the leader to replicate entries, and,
empty, as a **heartbeat**).

**Leader election.**

1. A follower that hears nothing from a leader for its **election timeout** becomes a candidate:
   it increments its term, votes for itself and sends `RequestVote` to all others.
2. Each node grants **at most one vote per term**, first come first served (subject to the log check
   in the next section), and records the vote on disk before replying.
3. A candidate that collects votes from a majority becomes leader and immediately sends heartbeats,
   which stop other elections.
4. If the vote splits and nobody wins, candidates time out and try again in a new term.

The decisive trick is that election timeouts are **randomised**, typically between 150 and 300 ms in
the paper's setting, with heartbeats much more frequent. Usually one node times out first, wins
before anyone else wakes up, and split votes are rare and short-lived. Here is election alone,
on our simulated network, with a crash and then a partition:

```python run
import heapq, random

class Net:
    def __init__(self, seed=1, delay=(5, 20), drop=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop = delay, drop
        self.now, self.queue, self.seq = 0, [], 0
        self.nodes, self.crashed, self.blocked = {}, set(), set()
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
                continue
            if kind == "msg":
                if (src, dst) not in self.blocked:
                    self.nodes[dst].on_message(src, msg)
            else:
                self.nodes[dst].on_timer(msg)
        self.now = until

def log(net, text):
    print(f"t={net.now:5}  {text}")

class RaftNode:
    def __init__(self, name, peers):
        self.name, self.peers = name, peers
        self.term, self.voted_for, self.role = 0, None, "follower"
        self.votes, self.timer_id = set(), 0
    def majority(self):
        return (len(self.peers) + 1) // 2 + 1
    def reset_election_timer(self):
        self.timer_id += 1                                   # cancels any older timer
        self.net.set_timer(self.name, self.net.rng.randint(150, 300), ("election", self.timer_id))
    def on_timer(self, msg):
        kind, tag = msg
        if kind == "election" and tag == self.timer_id and self.role != "leader":
            self.start_election()
        elif kind == "heartbeat" and self.role == "leader" and tag == self.term:
            self.broadcast(("AppendEntries", self.term))
            self.net.set_timer(self.name, 50, ("heartbeat", self.term))
    def broadcast(self, msg):
        for p in self.peers:
            self.net.send(self.name, p, msg)
    def start_election(self):
        self.term += 1
        self.role, self.voted_for, self.votes = "candidate", self.name, {self.name}
        log(self.net, f"{self.name} times out, becomes candidate for term {self.term}")
        self.broadcast(("RequestVote", self.term))
        self.reset_election_timer()
    def become_leader(self):
        self.role = "leader"
        log(self.net, f"{self.name} is LEADER of term {self.term} with votes {sorted(self.votes)}")
        self.on_timer(("heartbeat", self.term))
    def on_message(self, src, msg):
        kind, term = msg[0], msg[1]
        if term > self.term:                                 # newer term: step down
            if self.role == "leader":
                log(self.net, f"{self.name} sees term {term} and steps down")
            self.term, self.role, self.voted_for = term, "follower", None
        if kind == "RequestVote":
            grant = term == self.term and self.voted_for in (None, src)
            if grant:
                self.voted_for = src
                self.reset_election_timer()
            self.net.send(self.name, src, ("Vote", self.term, grant))
        elif kind == "Vote":
            if self.role == "candidate" and term == self.term and msg[2]:
                self.votes.add(src)
                if len(self.votes) >= self.majority():
                    self.become_leader()
        elif kind == "AppendEntries" and term == self.term:
            self.role = "follower"                           # a legitimate leader exists
            self.reset_election_timer()

names = ["S1", "S2", "S3", "S4", "S5"]
def cluster(seed):
    net = Net(seed=seed)
    for n in names:
        net.add(RaftNode(n, [p for p in names if p != n]))
    for n in names:
        net.nodes[n].reset_election_timer()
    return net

def leaders(net):
    return [n for n in names if net.nodes[n].role == "leader" and n not in net.crashed]

print("=== Scenario 1: the leader crashes")
net = cluster(seed=2)
net.run(until=1000)
old = leaders(net)[0]
print(f"--- t=1000: crash {old}")
net.crash(old)
net.run(until=2000)

print("\n=== Scenario 2: the leader is cut off in a minority")
net = cluster(seed=3)
net.run(until=1000)
old = leaders(net)[0]
buddy = next(n for n in names if n != old)
minority = {old, buddy}
majority = set(names) - minority
print(f"--- t=1000: partition {sorted(minority)} | {sorted(majority)}")
net.partition(minority, majority)
net.run(until=2000)
print("--- t=2000: nodes that believe they are leader:",
      [(n, net.nodes[n].term) for n in leaders(net)])
net.heal()
print("--- t=2000: partition healed")
net.run(until=2500)
print("--- t=2500: leaders now:", [(n, net.nodes[n].term) for n in leaders(net)])
```

Read scenario 2 carefully, because it is the situation that kills naive failover. After the partition,
the old leader S3 still believes it is leader of term 1, while the majority side elects S5 in term 3
(after a split vote in term 2). Two nodes call themselves leader at once. That is safe in Raft because
they lead *different terms*, and the old leader cannot commit anything: committing needs a majority,
and S3 can reach only one other node. When the partition heals, S3 sees term 3 and steps down.
Election Safety, the guarantee, is "at most one leader *per term*", not "at most one node that thinks
it is leader".

## Log replication and commitment

Each node keeps a **log**: a list of entries, each holding a command and the term in which the leader
received it. Indices start at 1. The leader appends each client command to its own log and sends it to
followers in `AppendEntries`, which carries:

* `prevLogIndex` and `prevLogTerm`: the index and term of the entry just before the new ones;
* `entries`: the new entries (empty for a heartbeat);
* `leaderCommit`: the leader's commit index.

**The consistency check.** A follower accepts `AppendEntries` only if its own log has an entry at
`prevLogIndex` with term `prevLogTerm`. If it does, it deletes any existing entries that *conflict*
with the new ones (same index, different term), appends the new entries it does not already have, and
updates its commit index. If the check fails, it replies false, and the leader retries with
`prevLogIndex` one lower (it keeps a **nextIndex** per follower), walking backwards until the logs agree,
then sending everything from there. This guarantees the **Log Matching Property**: if two logs have an
entry with the same index and term, the logs are identical in all entries up to that index.

**Commitment.** The leader tracks, per follower, the **matchIndex**: the highest entry known to be
replicated there. An entry is **committed** once it is stored on a majority *and* it is from the
leader's current term (committing it also commits every earlier entry). The leader then applies
committed entries to its state machine, answers the client, and tells followers the new commit index
in later messages so they apply them too.

**The election restriction.** A node grants its vote only to a candidate whose log is **at least as
up to date** as its own: the candidate's last entry has a higher term, or the same last term and an
index at least as large. Since a committed entry is on a majority and a winner needs votes from a
majority, some voter holds every committed entry and refuses any candidate missing it. This gives
**Leader Completeness**: every leader holds all entries committed in earlier terms. Leaders never
delete or overwrite their own entries; followers' logs are made to match the leader's.

:::example Who can win the next election?
**Problem.** The leader of term 3 crashed. The five servers' logs (each number is an entry's term) are
below. Entry 4 is stored on S1, S3 and S5. Which servers can win the election for term 4, and does
every possible winner hold entry 4?

```text
S1: 1 1 2 3          S2: 1 1 2          S3: 1 1 2 3 3
S4: 1 1              S5: 1 1 2 3        (S1 was the leader of term 3, now crashed)
```

**Plan.** S1 is down, so the candidates are S2 to S5 and the voters are the live servers plus the
candidate itself. A voter grants its vote if the candidate's `(last term, last index)` is at least its
own. A candidate needs 3 votes of the 5 configured servers.

**Solution.**

1. Summaries: S2 = (2, 3), S3 = (3, 5), S4 = (1, 2), S5 = (3, 4).
2. S3 is at least as up to date as everyone: votes from S2, S3, S4, S5: **can win**.
3. S5 beats S2 and S4 and ties with itself, but S3's (3, 5) is ahead of it: votes S2, S4, S5 = 3:
   **can win**.
4. S2 gets votes only from itself and S4: **cannot win**. S4 gets only its own vote: **cannot win**.

```python run
logs = {"S2": [1, 1, 2], "S3": [1, 1, 2, 3, 3], "S4": [1, 1], "S5": [1, 1, 2, 3]}
summary = {s: (log[-1] if log else 0, len(log)) for s, log in logs.items()}
for cand in logs:
    voters = [v for v in logs if summary[cand] >= summary[v]]
    verdict = "can win" if len(voters) >= 3 else "cannot win"
    print(f"{cand} {summary[cand]}: votes from {voters} -> {verdict}"
          f"{', holds entry 4' if len(logs[cand]) >= 4 else ''}")
```

**Check.** Both possible winners hold entry 4. That is no accident: entry 4 is on a majority (S1, S3,
S5), a winner needs a majority of votes, the two majorities share a server, and that server refuses any
candidate missing the entry. Here S1 has crashed, but S3 and S5 together still block S2 and S4, each
of which can collect at most two votes. So if entry 4 was committed, no leader of term 4 can lose it.
:::

:::example Repairing a follower's log
**Problem.** A new leader in term 6 has the log below (each number is an entry's term). A follower came
back after being disconnected and has a different log. Trace the leader's `AppendEntries` attempts,
starting from `nextIndex = 8` (one past the leader's last entry), and give the follower's final log.

```text
index:     1  2  3  4  5  6  7
leader:    1  1  1  4  4  5  6
follower:  1  1  1  2  2  2  2  2  2
```

**Plan.** Each attempt sends `prevLogIndex = nextIndex - 1` and the leader's term at that index. The
follower checks its own term at that index. On failure, decrement `nextIndex`. On success, the follower
deletes conflicting entries and copies the leader's.

**Solution.**

1. `nextIndex = 8`: prev is index 7, leader term 6; follower has term 2 there: **fail**.
2. `nextIndex = 7`: index 6, leader term 5, follower 2: **fail**.
3. `nextIndex = 6`: index 5, leader term 4, follower 2: **fail**.
4. `nextIndex = 5`: index 4, leader term 4, follower 2: **fail**.
5. `nextIndex = 4`: index 3, leader term 1, follower term 1: **match**. The leader sends entries 4 to 7
   (terms 4, 4, 5, 6). Index 4 conflicts (2 against 4), so the follower deletes indices 4 to 9 and
   appends the four new entries.

```python run
leader = [1, 1, 1, 4, 4, 5, 6]
follower = [1, 1, 1, 2, 2, 2, 2, 2, 2]

def term_at(log, i):                 # index 0 means "before the log": always matches
    return 0 if i == 0 else (log[i - 1] if i <= len(log) else None)

next_index = len(leader) + 1
while True:
    prev = next_index - 1
    ok = term_at(follower, prev) == term_at(leader, prev)
    print(f"nextIndex={next_index}: prevLogIndex={prev}, prevLogTerm={term_at(leader, prev)}, "
          f"follower has {term_at(follower, prev)} -> {'match' if ok else 'fail'}")
    if ok:
        break
    next_index -= 1
follower = follower[:prev] + leader[prev:]    # delete the conflict, copy the rest
print("follower's log is now:", follower, "(identical to the leader's)" if follower == leader else "")
```

**Check.** The follower's extra entries from term 2 (indices 4 to 9) were never committed: if they had
been, they would be on a majority, and the election restriction would have stopped this leader, which
lacks them, from winning. So deleting them loses nothing a client was told succeeded. Walking back
one entry at a time can be slow for long divergences; the Raft paper notes that a follower can reply
with the first index of the conflicting term, letting the leader skip a whole term per round trip.
:::

:::aside Why only current-term entries are committed by counting
Section 5.4.2 of the Raft paper shows a subtle trap. A leader may find an entry from an *older* term
stored on a majority, yet that entry can still be overwritten by a future leader, because a node with a
newer last term (but without that entry) can win an election. So Raft never commits an old-term entry
by counting replicas; it commits an entry of its *own* term, and earlier entries become committed
indirectly by the Log Matching Property. A common fix in practice is for a new leader to append a
no-op entry in its term at once, so earlier entries commit quickly. The paper's figure 8 is worth
studying until you can redraw it from memory.
:::

**Persistence and the rest.** Each node must write `currentTerm`, `votedFor` and its log to stable
storage before answering an RPC; otherwise a node that crashes and restarts could vote twice in one
term or forget entries it acknowledged. Full Raft also covers **cluster membership changes** (adding or
removing servers safely, by joint consensus or one server at a time) and **log compaction** (replacing
an old prefix of the log by a snapshot of the state machine, sent to followers that are far behind with
`InstallSnapshot`). Production systems add a **PreVote** phase so that a node rejoining after a partition
does not disrupt a healthy leader by forcing a higher term, and **leader leases** or read-index checks
so that a leader that has been partitioned away does not serve stale reads.

:::warning Common mistakes
1. **Counting a majority of the nodes that are up instead of all nodes.** A majority is
   $\lfloor n/2 \rfloor + 1$ of the *configured* cluster. If a partitioned minority used "majority of
   the nodes I can see", both sides would elect leaders and diverge.
2. **Forgetting to step down on a higher term.** Every message, request or reply, can reveal a higher
   term; ignoring it leaves stale leaders and candidates acting.
3. **Truncating the follower's log on every `AppendEntries`.** Delete only from the first *conflicting*
   entry. A delayed, older `AppendEntries` must not erase entries that a newer one already added.
4. **Committing an old-term entry because it is on a majority.** Only current-term entries are committed
   by counting (the figure 8 trap).
5. **Granting a vote without the up-to-date log check**, or voting twice in a term after a restart
   because `votedFor` was not persisted.
6. **Using the same election timeout everywhere.** Without randomisation, nodes time out together and
   split the vote forever.
7. **Thinking 2PC is consensus.** 2PC needs every participant and blocks if the coordinator dies;
   consensus needs a majority and carries on.
:::

:::quiz Quick check
- q: "A Raft cluster has 5 servers. How many can crash while it still commits new entries?"
  options: ["1", "2", "3", "4"]
  answer: B
  solution: |
    1. Committing needs a majority of the 5 configured servers: ⌊5/2⌋ + 1 = 3.
    2. With 2 crashed, 3 remain, which is still a majority. With 3 crashed, only 2 remain.
    3. So the cluster tolerates **2** crashes. In general 2f + 1 servers tolerate f.
- q: "In 2PC, all participants voted yes and then the coordinator crashed before sending its decision. What can a participant safely do?"
  options: ["Commit, because everyone voted yes", "Abort, because the coordinator is gone", "Wait until the coordinator recovers (or another participant knows the decision)", "Ask a majority of participants to vote again"]
  answer: C
  solution: |
    1. A prepared participant has promised to follow the coordinator's decision, but does not know it.
    2. Committing (A) is unsafe: the coordinator might have timed out on a vote and decided abort. Aborting (B) is unsafe: the coordinator might have decided commit and told someone already.
    3. Re-voting (D) is not part of 2PC. The participant must **wait**: this is why 2PC is called blocking.
- q: "In Paxos, a proposer's phase 1 receives promises reporting accepted proposals (2, 'A') and (5, 'B'). Its own value is 'C'. What must it propose?"
  options: ["'A'", "'B'", "'C'", "Any of them"]
  answer: B
  solution: |
    1. The rule: propose the value of the highest-numbered accepted proposal among the promises.
    2. 5 > 2, so the proposer must propose **'B'**, under its own new number.
    3. 'B' may already have been chosen; proposing anything else could choose a second value and break agreement.
- q: "Which Raft rules make it safe that two nodes can believe they are leader at the same time? Select all that apply."
  type: multi
  options: ["Each node votes at most once per term", "A leader needs a majority to commit an entry", "A node that sees a higher term steps down", "Election timeouts are randomised"]
  answer: [A, B, C]
  solution: |
    1. A: one vote per term plus majority voting means at most one leader per term, so the two leaders are in different terms.
    2. B: the leader of the older term cannot reach a majority (the majority elected someone else under a newer term), so it can commit nothing.
    3. C: as soon as the old leader hears the newer term, it stops acting as leader.
    4. D helps elections finish quickly (liveness), but safety does not depend on it.
- q: "A voter's last log entry has term 5 at index 9. Which candidates is it allowed to vote for (if it has not voted this term)? Select all that apply."
  type: multi
  options: ["last term 5, last index 9", "last term 5, last index 7", "last term 6, last index 3", "last term 4, last index 20"]
  answer: [A, C]
  solution: |
    1. A candidate is at least as up to date if its last term is higher, or its last term is equal and its last index is at least as large.
    2. A: equal term, equal index: yes. B: equal term, shorter log: no. C: higher last term wins regardless of length: yes. D: lower last term loses regardless of length: no.
:::

## Exercises

:::exercise [easy] Majorities
Write `majority(n)`, the smallest number of nodes that is more than half of `n`, and
`tolerated(n)`, the number of crashed nodes a majority-based cluster of `n` survives. Then write
`smallest_cluster(f)`, the fewest nodes needed to tolerate `f` crashes.

```python starter
def majority(n):
    pass

def tolerated(n):
    pass

def smallest_cluster(f):
    pass
```

```python tests
assert [majority(n) for n in range(1, 8)] == [1, 2, 2, 3, 3, 4, 4]
assert [tolerated(n) for n in range(1, 8)] == [0, 0, 1, 1, 2, 2, 3]
assert [smallest_cluster(f) for f in range(4)] == [1, 3, 5, 7]
for n in range(1, 30):
    assert 2 * majority(n) > n and 2 * (majority(n) - 1) <= n
```

:::solution
```python
def majority(n):
    return n // 2 + 1

def tolerated(n):
    return n - majority(n)

def smallest_cluster(f):
    return 2 * f + 1
```
A majority must exceed $n/2$, so it is $\lfloor n/2\rfloor + 1$. The cluster keeps a majority alive
while at most $n - \text{majority}$ nodes are down, which is $\lfloor (n-1)/2 \rfloor$. A fourth node
in a cluster of three raises the majority from 2 to 3 and tolerates no extra crash, which is why
clusters have odd sizes.
:::
:::

:::exercise [easy] Is the candidate up to date?
Write `grant_vote(my_last_term, my_last_index, cand_last_term, cand_last_index)` returning whether a
voter (that has not yet voted in this term) may vote for the candidate under Raft's election
restriction. An empty log has last term 0 and last index 0.

```python starter
def grant_vote(my_last_term, my_last_index, cand_last_term, cand_last_index):
    pass
```

```python tests
assert grant_vote(5, 9, 5, 9) is True
assert grant_vote(5, 9, 5, 7) is False
assert grant_vote(5, 9, 6, 3) is True, "a higher last term wins"
assert grant_vote(5, 9, 4, 20) is False, "a lower last term loses, however long the log"
assert grant_vote(0, 0, 0, 0) is True, "two empty logs"
assert grant_vote(1, 1, 0, 0) is False
```

:::solution
```python
def grant_vote(my_last_term, my_last_index, cand_last_term, cand_last_index):
    if cand_last_term != my_last_term:
        return cand_last_term > my_last_term
    return cand_last_index >= my_last_index
```
Comparing last terms first is the key: a log whose last entry is from a later term has heard from a
more recent leader, and by Leader Completeness that leader held every committed entry. Only when the
last terms are equal does length decide. The equivalent one-liner is
`(cand_last_term, cand_last_index) >= (my_last_term, my_last_index)` using tuple comparison.
:::
:::

:::exercise [medium] The follower's side of AppendEntries
Logs are lists of `(term, command)` with index 1 at position 0. Write
`append_entries(log, commit, prev_index, prev_term, entries, leader_commit)` returning
`(success, new_log, new_commit)` (do not modify `log` in place). Implement Raft's rules (the term
check on the RPC itself is done elsewhere):

1. Fail (return the log and commit unchanged) if the log has no entry at `prev_index` with term
   `prev_term` (`prev_index = 0` always matches).
2. For each new entry at index `prev_index + 1 + i`: if an existing entry there has a different term,
   delete it and everything after it; then append any entries not already present.
3. If `leader_commit > commit`, set commit to `min(leader_commit, index of the last new entry)`.

```python starter
def append_entries(log, commit, prev_index, prev_term, entries, leader_commit):
    pass
```

```python tests
log = [(1, "a"), (1, "b"), (2, "c")]
ok, new, c = append_entries(log, 1, 3, 2, [(3, "d")], 3)
assert ok and new == log + [(3, "d")] and c == 3
assert log == [(1, "a"), (1, "b"), (2, "c")], "must not modify the input"
ok, new, c = append_entries(log, 1, 4, 3, [(3, "x")], 1)
assert not ok and new == log and c == 1, "no entry at index 4"
ok, new, c = append_entries(log, 1, 2, 2, [], 1)
assert not ok, "term mismatch at index 2"
# conflict: index 3 has term 2 but the leader says term 3 -> truncate and replace
ok, new, c = append_entries(log, 0, 2, 1, [(3, "C"), (3, "D")], 4)
assert ok and new == [(1, "a"), (1, "b"), (3, "C"), (3, "D")] and c == 4
# a delayed, older AppendEntries must NOT truncate entries it agrees with
long = [(1, "a"), (1, "b"), (2, "c"), (2, "d")]
ok, new, c = append_entries(long, 0, 1, 1, [(1, "b")], 0)
assert ok and new == long, "entry 2 already matches: nothing to delete"
ok, new, c = append_entries([], 0, 0, 0, [(1, "a")], 5)
assert ok and new == [(1, "a")] and c == 1, "commit cannot pass the last new entry"
```

:::hint
Check `prev_index > len(log)` first, then the term at `log[prev_index - 1]`. Copy the log with
`list(log)`. Walk the entries with an index `idx`; if `idx <= len(new)` and the terms differ, cut with
`new = new[:idx - 1]`; if `idx > len(new)`, append.
:::

:::solution
```python
def append_entries(log, commit, prev_index, prev_term, entries, leader_commit):
    if prev_index > len(log):
        return False, list(log), commit
    if prev_index > 0 and log[prev_index - 1][0] != prev_term:
        return False, list(log), commit
    new = list(log)
    for i, entry in enumerate(entries):
        idx = prev_index + 1 + i
        if idx <= len(new) and new[idx - 1][0] != entry[0]:
            new = new[:idx - 1]                # delete the conflict and all that follows
        if idx > len(new):
            new.append(entry)
    last_new = prev_index + len(entries)
    if leader_commit > commit:
        commit = min(leader_commit, last_new)
    return True, new, commit
```
The consistency check guarantees, by induction, that once it passes the follower's log matches the
leader's up to `prev_index`. Deleting only from a *conflict* matters because messages are reordered: an
old `AppendEntries` carrying entries the follower already has (with the same terms) must be harmless,
or it could erase entries that the leader has already counted towards a commit. The commit index is
capped at the last entry this message vouched for, because entries beyond it might not match the
leader's.
:::
:::

:::exercise [medium] The leader's commit rule
Write `advance_commit(log_terms, match_index, current_term, commit)`. `log_terms` lists the term of
each entry in the leader's log (index 1 first), `match_index` lists, for **every** server including
the leader itself, the highest index known to be stored there. Return the new commit index: the
largest `N > commit` such that a majority of servers have `match_index >= N` and
`log_terms[N - 1] == current_term`, or `commit` unchanged if there is none.

```python starter
def advance_commit(log_terms, match_index, current_term, commit):
    pass
```

```python tests
terms = [1, 1, 2, 3, 3]
assert advance_commit(terms, [5, 5, 3, 1, 0], 3, 0) == 0, "index 5 is on only 2 of 5"
assert advance_commit(terms, [5, 5, 5, 1, 0], 3, 0) == 5
assert advance_commit(terms, [5, 4, 4, 1, 0], 3, 2) == 4
# Figure 8: index 2 (term 2) is on a majority, but the leader is in term 4.
assert advance_commit([1, 2], [2, 2, 2, 1, 1], 4, 1) == 1, "never commit an old-term entry by counting"
assert advance_commit([1, 2, 4], [3, 3, 3, 1, 1], 4, 1) == 3, "a current-term entry commits both"
assert advance_commit([1], [1, 1, 1], 1, 1) == 1
```

:::hint
Try `N` from `len(log_terms)` down to `commit + 1`; return the first that satisfies both conditions.
A majority of `len(match_index)` servers is `len(match_index) // 2 + 1`.
:::

:::solution
```python
def advance_commit(log_terms, match_index, current_term, commit):
    need = len(match_index) // 2 + 1
    for n in range(len(log_terms), commit, -1):
        if log_terms[n - 1] != current_term:
            continue
        if sum(m >= n for m in match_index) >= need:
            return n
    return commit
```
Searching from the end finds the largest committable index first; committing it commits every
earlier entry too, by the Log Matching Property. The term condition is Raft's defence against the
figure 8 scenario: an old-term entry on a majority can still be overwritten, so it becomes committed
only when a current-term entry after it is committed. The fourth test is exactly that case: entry 2 is
on three of five servers, but it is from term 2 and the leader is in term 4, so the commit index stays
at 1 until the term-4 entry at index 3 reaches a majority, which commits entries 2 and 3 together.
:::
:::

:::exercise [hard] Two-phase commit with timeouts and loss
Implement 2PC on the simulated network, then check atomicity over many seeds. The coordinator `"C"`
starts on a timer message `"start"`, sends `"prepare"` to each participant, and sets a timeout of 100.
It decides `"commit"` when every participant has voted `"yes"`, `"abort"` on any `"no"` or on the
timeout, sends the decision to every participant, **and resends the decision every 50 time units to
participants that have not acknowledged it** (participants reply `"ack"` to a decision). A
participant votes as configured; a `"no"` voter aborts at once. Participants that are prepared wait
for the decision.

Write `run_2pc(seed, votes, drop=0.0, crash=None)` that builds the system with participants
`P1, P2, ...`, crashes the named node (if any) at time 0 (so it never sends anything), runs until
time 2000, and returns `(decision, states)` where `states` maps each participant to `"working"`,
`"prepared"`, `"committed"` or `"aborted"`.

```python starter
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

class Coordinator:
    pass

class Participant:
    pass

def run_2pc(seed, votes, drop=0.0, crash=None):
    pass
```

```python tests
d, s = run_2pc(1, ["yes", "yes", "yes"])
assert d == "commit" and set(s.values()) == {"committed"}, (d, s)
d, s = run_2pc(1, ["yes", "no", "yes"])
assert d == "abort" and set(s.values()) == {"aborted"}, (d, s)
d, s = run_2pc(1, ["yes", "yes", "yes"], crash="P3")
assert d == "abort", "a silent participant must lead to abort after the timeout"
assert s["P1"] == "aborted" and s["P2"] == "aborted"
d, s = run_2pc(1, ["yes", "yes"], crash="C")
assert d is None and set(s.values()) == {"working"}
for seed in range(200):
    d, s = run_2pc(seed, ["yes", "yes", "yes", "yes"], drop=0.2)
    final = {v for v in s.values() if v in ("committed", "aborted")}
    assert len(final) <= 1, f"seed {seed}: atomicity violated {s}"
    if d == "commit":
        assert "aborted" not in s.values()
    assert all(v in ("committed", "aborted") for v in s.values()), \
        f"seed {seed}: resending decisions should reach everyone: {s}"
```

:::hint
The coordinator keeps `votes`, `decision` and a set `acked`. In `decide`, record the decision once,
send it, and set a `"resend"` timer. On `"resend"`, send the decision to every participant not in
`acked` and set the timer again if anyone is missing. Note that with message loss a `"prepare"` or a
vote may be lost too: the timeout then aborts, which is safe. A participant that never received
`"prepare"` still accepts an `"abort"` decision.
:::

:::solution
```python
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

class Coordinator:
    def __init__(self, name, participants):
        self.name, self.participants = name, participants
        self.votes, self.decision, self.acked = {}, None, set()
    def on_timer(self, msg):
        if msg == "start":
            for p in self.participants:
                self.net.send(self.name, p, "prepare")
            self.net.set_timer(self.name, 100, "timeout")
        elif msg == "timeout" and self.decision is None:
            self.decide("abort")
        elif msg == "resend":
            missing = [p for p in self.participants if p not in self.acked]
            for p in missing:
                self.net.send(self.name, p, self.decision)
            if missing:
                self.net.set_timer(self.name, 50, "resend")
    def on_message(self, src, msg):
        if msg == "ack":
            self.acked.add(src)
            return
        self.votes[src] = msg
        if msg == "no":
            self.decide("abort")
        elif len(self.votes) == len(self.participants) and \
                all(v == "yes" for v in self.votes.values()):
            self.decide("commit")
    def decide(self, outcome):
        if self.decision is not None:
            return
        self.decision = outcome
        for p in self.participants:
            self.net.send(self.name, p, outcome)
        self.net.set_timer(self.name, 50, "resend")

class Participant:
    def __init__(self, name, vote):
        self.name, self.vote, self.state = name, vote, "working"
    def on_message(self, src, msg):
        if msg == "prepare":
            if self.state == "working":
                self.state = "prepared" if self.vote == "yes" else "aborted"
            if self.state in ("prepared", "aborted") and self.vote == "no":
                self.net.send(self.name, src, "no")
            elif self.state == "prepared":
                self.net.send(self.name, src, "yes")
        elif msg in ("commit", "abort"):
            self.state = {"commit": "committed", "abort": "aborted"}[msg]
            self.net.send(self.name, src, "ack")

def run_2pc(seed, votes, drop=0.0, crash=None):
    net = Net(seed=seed, drop=drop)
    names = [f"P{i + 1}" for i in range(len(votes))]
    net.add(Coordinator("C", names))
    for n, v in zip(names, votes):
        net.add(Participant(n, v))
    if crash:
        net.crash(crash)
    net.set_timer("C", 0, "start")
    net.run(until=2000)
    return net.nodes["C"].decision, {n: net.nodes[n].state for n in names}

print(run_2pc(3, ["yes", "yes", "yes"], drop=0.3))
```
Atomicity rests on one fact: the coordinator decides exactly once, and every participant's final
state is that decision (a no-voter's own abort agrees with it, because one no forces abort). Message
loss can only delay the decision, and the resend loop eventually delivers it. Notice what the tests
*cannot* make work: when the coordinator itself is down, nothing happens at all, and had it crashed
after the votes, the prepared participants would wait for ever. Replacing the single coordinator by a
Raft group is the standard cure.
:::
:::

:::exercise [hard] Paxos survives any schedule
Implement the acceptor and the proposer's value rule, then let a random scheduler try to break
agreement. `Acceptor.prepare(n)` returns `("promise", accepted)` if `n` is greater than every number
it has promised (and promises `n`), else `None`; `accepted` is `None` or the pair `(number, value)` it
last accepted. `Acceptor.accept(n, v)` accepts (recording `(n, v)` and promising `n`) and returns
`True` if `n` is at least its promised number, else `False`. `choose_value(promises, own)` returns
the value of the highest-numbered accepted pair among the promises, or `own` if none.

```python starter
class Acceptor:
    def __init__(self):
        self.promised = 0
        self.accepted = None

    def prepare(self, n):
        pass

    def accept(self, n, v):
        pass

def choose_value(promises, own):
    pass
```

```python tests
a = Acceptor()
assert a.prepare(1) == ("promise", None)
assert a.prepare(1) is None, "must be strictly greater"
assert a.accept(1, "X") is True and a.accepted == (1, "X")
assert a.prepare(3) == ("promise", (1, "X"))
assert a.accept(2, "Y") is False, "promised 3"
assert choose_value([("promise", None), ("promise", (4, "B")), ("promise", (2, "A"))], "C") == "B"
assert choose_value([("promise", None)], "C") == "C"

import random
def chaos(seed, proposers=3, acceptors=3, steps=60):
    rng = random.Random(seed)
    accs = [Acceptor() for _ in range(acceptors)]
    state = {p: {"round": 0, "phase": "prepare", "value": None} for p in range(proposers)}
    accepted_by = {}                 # proposal number -> set of acceptors that accepted it
    chosen = set()
    for _ in range(steps):
        p = rng.randrange(proposers)
        st = state[p]
        n = st["round"] * proposers + p + 1          # unique, increasing per proposer
        reach = [i for i in range(acceptors) if rng.random() < 0.7]
        if st["phase"] == "prepare":
            promises = [r for r in (accs[i].prepare(n) for i in reach) if r is not None]
            if len(promises) > acceptors // 2:
                st["value"] = choose_value(promises, f"value-from-{p}")
                st["phase"] = "accept"
            else:
                st["round"] += 1
        else:
            for i in reach:
                if accs[i].accept(n, st["value"]):
                    accepted_by.setdefault(n, set()).add(i)
                    if len(accepted_by[n]) > acceptors // 2:
                        chosen.add(st["value"])
            st["phase"], st["round"] = "prepare", st["round"] + 1
    return chosen

some_choice = 0
for seed in range(3000):
    c = chaos(seed)
    assert len(c) <= 1, f"seed {seed}: two different values were chosen: {c}"
    some_choice += len(c)
assert some_choice > 1000, "most runs should choose a value"
```

:::hint
`prepare`: compare with `self.promised` using `>`, update, and return the pair. `accept`: compare with
`>=`. In `choose_value`, collect the non-`None` accepted pairs and take `max` (tuples compare by
number first).
:::

:::solution
```python
class Acceptor:
    def __init__(self):
        self.promised = 0
        self.accepted = None

    def prepare(self, n):
        if n > self.promised:
            self.promised = n
            return ("promise", self.accepted)
        return None

    def accept(self, n, v):
        if n >= self.promised:
            self.promised = n
            self.accepted = (n, v)
            return True
        return False

def choose_value(promises, own):
    reported = [acc for _, acc in promises if acc is not None]
    return max(reported)[1] if reported else own
```
The scheduler interleaves three proposers' phases at random, loses 30% of messages and runs 3,000
times, yet never chooses two values. Try breaking it: change `choose_value` to always return `own`,
or let `prepare` accept equal numbers, and the assertion soon fails. Those two lines are the whole
of Paxos's safety. Notice also how often the duelling proposers interfere; that is the liveness
problem a stable leader solves.
:::
:::

:::summary
- **Consensus** makes nodes decide one proposed value with agreement, validity, integrity and (when the
  network behaves) termination. A **replicated log** is a sequence of consensus decisions.
- **Majority quorums** intersect, so a cluster of $2f+1$ nodes tolerates $f$ crashes; use 3 or 5 nodes.
- **Two-phase commit** gives atomic commitment across participants but needs everyone's vote and
  **blocks** if the coordinator fails after participants are prepared.
- **Paxos** uses numbered proposals: phase 1 collects promises from a majority, phase 2 asks a majority
  to accept the **highest-numbered previously accepted value** (or the proposer's own). Multi-Paxos with
  a stable leader makes it efficient.
- **Raft** splits consensus into leader election (terms, one vote per term, randomised timeouts),
  log replication (`AppendEntries` with the `prevLogIndex`/`prevLogTerm` consistency check) and safety
  (the up-to-date-log voting restriction, committing only current-term entries by counting).
- At most one leader exists **per term**; stale leaders cannot commit and step down when they see a
  higher term. Persist term, vote and log before replying.
:::
