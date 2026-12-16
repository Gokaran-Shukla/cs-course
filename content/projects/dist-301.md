---
title: "Project: A fault-tolerant key-value store on Raft"
lead: "Implement Raft leader election and log replication on a deterministic simulated network, build a key-value store on top of it, and prove to yourself that it stays correct through crashes, restarts, message loss and network partitions."
---

In this module you met partial failure, logical clocks, at-most-once RPC, replication, consensus and
consistency models. Now you put them together in the system that sits under etcd, Consul and
CockroachDB: a **replicated state machine** driven by **Raft**, exposing a **linearizable key-value
store** that keeps working while a minority of its servers crash or are cut off. This is the classic
capstone of distributed-systems courses (MIT 6.5840 builds the same thing in Go over several labs),
and it is famous for bugs that appear once in a thousand runs. You will find them with the tool this
module has used from the first lesson: a seeded, deterministic simulation that can break the network
on purpose and replay any failure exactly. Build it yourself first; a complete reference solution
(about 260 lines plus a test harness) is folded away at the end.

## What you'll build

Three layers, all in one Python file that runs in your browser or on your own machine:

1. **A simulated network** (lesson 1's `Net`, extended): message delays, loss, duplication,
   partitions, crashes and **restarts** that keep a node's "disk" but wipe its memory.
2. **Raft** (lesson 5): leader election with randomised timeouts, log replication with the
   `AppendEntries` consistency check, the commit rule, the election restriction and persistence of
   term, vote and log.
3. **A key-value service** on top: clients send `put`, `append` and `get`; the leader appends each
   command to the log; every server applies committed commands in order to a dictionary. Requests
   carry `(client id, sequence number)` so that retries are executed **at most once** (lesson 3).

A test harness then runs three clients against five servers while it partitions, crashes and
restarts servers every few hundred time units, and checks the results:

```text
seed  0: 120/120 operations, all checks passed, highest term 15
seed  1: 120/120 operations, all checks passed, highest term 10
seed  2: 120/120 operations, all checks passed, highest term 8
...
```

## Specification

**Network.** Use the `Net` from lesson 1 with two additions: `restart(name)` brings a crashed node
back by calling its `on_restart()` method, and timers set before a crash must never fire after the
restart (keep an **epoch** per node and drop timers from older epochs).

**Raft servers.** Each server must:

1. Keep **persistent** state that survives `crash`/`restart`: `term`, `voted_for`, and `log` (a list of
   `(term, command)` entries, index 1 first). Everything else (role, commit index, state machine,
   duplicate table, `next_index`, `match_index`) is **volatile** and reset by `on_restart`.
2. Run **leader election** exactly as in lesson 5: randomised election timeouts (say 150 to 300 time
   units), heartbeats much more often (say every 30), one vote per term, step down on any higher
   term, and grant votes only to candidates whose log is at least as up to date.
3. Run **log replication**: `AppendEntries(term, prev_index, prev_term, entries, leader_commit)`,
   follower-side consistency check and conflict truncation (delete only from the first conflicting
   entry), leader-side `next_index` back-off on failure.
4. **Commit** an index when it is stored on a majority and its entry is from the leader's current
   term; apply committed entries to the state machine in order on every server. A new leader appends a
   no-op entry so that earlier entries commit promptly.

**Key-value service.**

5. A client request is `("Request", client, seq, op)` with `op` one of `("put", key, value)`,
   `("append", key, value)` or `("get", key)`. A non-leader replies `("Reply", seq, False, None,
   leader_hint)`. The leader appends the request to its log and replies
   `("Reply", seq, True, value_after_op, leader)` when the entry is applied.
6. **At-most-once**: the state machine keeps, per client, the last `seq` applied and its result; a
   repeated `seq` is not executed again and gets the saved result.
7. **Linearizable reads**: `get` goes through the log like any other command (simple and correct; see
   the stretch goals for faster alternatives).

**Clients.** A client issues one operation at a time, retries after a timeout (try the next server),
follows leader hints, and records `(op, result, start time, end time)` for every completed operation.

**Checks.** Your harness must verify, on every run: (a) **State Machine Safety**: for any two
servers, their logs agree on every index both have committed; (b) every acknowledged `append` appears
**exactly once** in the final value; (c) every `get` returns a value that existed (a prefix of the
final value, since only appends are used) and that includes every append acknowledged **before the
get started** (no stale reads).

## Leads

Build in this order and keep every milestone working before moving on. Use one fixed seed while you
develop a milestone, then run many seeds; when a seed fails, rerun exactly that seed with printing
switched on. Most Raft bugs are found this way, not by reading code.

### Milestone 1: the network, with restarts

Extend lesson 1's `Net` with `restart` and epochs, and add a `Node` base class with `on_message`,
`on_timer` and `on_restart`. Test it on its own: a node that sets a timer, crashes and restarts must
not see the old timer fire.

:::hint
Store the node's epoch inside each timer event when you schedule it (the queue entry has a spare
`src` field for timers), and in `run` deliver a timer only if its epoch equals the node's current
epoch. `restart` increments the epoch, removes the node from `crashed` and calls `on_restart()`.
:::

### Milestone 2: leader election

Start from the election-only simulation in lesson 5. Add the up-to-date check to `RequestVote` (it
carries the candidate's last log index and term) even though logs are still empty. Test: one leader
emerges quickly; after crashing it, a new one is elected in a higher term; with the cluster split 2 | 3,
only the side with three elects a leader; after healing, exactly one leader remains.

:::hint
Count leaders *per term*: a dictionary from term to the set of nodes that were ever leader in it must
never hold a set larger than one. That is the Election Safety property, and it is cheap to check after
every event. If elections keep splitting, check that every reset of the election timer draws a *new*
random timeout and that old timers are cancelled (a `timer_id` tag works well).
:::

### Milestone 3: log replication without failures

Let the leader accept commands, send `AppendEntries` with entries, and let followers append them.
Track `match_index` and `next_index` on the leader. With no failures, every follower's log should equal
the leader's.

:::hint
Write the follower's handler as the pure function from the lesson 5 exercise first and test it on the
textbook cases (missing `prev`, mismatched term, conflict in the middle, delayed duplicate message).
Then call it from `on_message`. Cap the number of entries per message (20 is plenty) so that a far-behind
follower catches up over several rounds.
:::

### Milestone 4: commit and apply

Implement the commit rule and apply committed entries to a dictionary on every server. Then add
failures: crashes and partitions from the harness. Check State Machine Safety after each run.

:::hint
The commit rule is lesson 5's `advance_commit` exercise: search from the end of the log downwards and
stop at the first entry of an older term. Followers learn the commit index from `leader_commit`, capped
at the last entry the message vouched for. Apply in a loop `while applied < commit`. The no-op entry a
new leader appends is what lets entries from earlier terms commit without waiting for a client request.
:::

### Milestone 5: persistence and restarts

Make `crash` followed by `restart` wipe everything except `term`, `voted_for` and `log`. A restarted
node rebuilds its state machine by re-applying the log as its commit index rises again.

:::hint
In real Raft each server writes these three fields to disk before answering any message. In the
simulation, "disk" is simply the attributes your `on_restart` does not reset. Try the experiment of
resetting `voted_for` on restart too: with enough seeds the harness should find a term with two
leaders. Seeing a safety violation you caused on purpose is the best evidence that your checks work.
:::

### Milestone 6: clients and at-most-once

Add the client, leader hints, retries and the duplicate table in the state machine. Keep the duplicate
table inside the replicated state (it is updated by applying log entries), so every server agrees on
it and it survives leader changes.

:::hint
A client retry can reach a new leader while the original request is still somewhere in the log.
Deduplicate when **applying**: if the entry's `seq` is not newer than the client's last applied `seq`,
skip execution and reuse the saved result. The leader may also refuse to append a request whose
`(client, seq)` is already in its uncommitted log suffix, which saves log space but is not needed for
correctness. Tag each client retry timer with an attempt counter so that a reply-triggered resend
cancels the old timer; otherwise a stale timer can move the client away from the leader it was just
told about.
:::

### Milestone 7: the chaos harness

Write the harness from the specification: every 400 time units, randomly partition one or two
servers away, crash a server (at most two down at once, so a majority can survive), or heal everything
and restart crashed servers. End with a calm period so that liveness can be checked too.

:::hint
Put clients on the majority side of a partition (or on both sides, as a harder variant). Make the
history checker independent of your implementation: it should only use what clients observed and
the servers' final logs. Run at least a few hundred seeds; a seed that fails is a gift, because it
replays exactly.
:::

## How to test

| Test | Setup | Expected |
|---|---|---|
| Initial election | 5 servers, no failures | one leader within a few election timeouts; all in the same term |
| Leader crash | crash the leader | new leader in a higher term within a few hundred time units |
| Minority partition | partition leader + 1 away | majority elects a new leader; old leader commits nothing; one leader after healing |
| No quorum | crash 3 of 5 | no commits, no client acknowledgements; progress resumes after restarts |
| Follower far behind | crash a follower, run 200 commands, restart it | it catches up; its log equals the leader's |
| Divergent logs | leader appends entries, is partitioned alone, new leader commits others | old leader's uncommitted entries are overwritten after healing |
| Restart safety | crash and restart nodes during elections | never two leaders in one term (check per event) |
| Duplicate requests | network duplication on, client retries | every append appears exactly once |
| Stale reads | partitions while clients `get` | every `get` contains all appends acknowledged before it started |
| Liveness | chaos then 3,000 calm units | all client operations complete |

Two habits pay off. First, check **invariants continuously** rather than only at the end: Election
Safety (one leader per term), Log Matching (same index and term implies identical prefix) and Leader
Completeness (a new leader's log contains every committed entry) can each be asserted after every
event. Second, **break your implementation on purpose** and confirm the harness notices: remove the
up-to-date vote check, truncate the follower's log unconditionally, or drop the duplicate table, and
each should fail some seeds.

If you want a stricter consistency check than the append-based one, record a short history with `put`
and `get` on one key and feed it to the linearizability checker from lesson 6; keep histories to a few
dozen operations, because the search is exponential.

## Stretch goals

* **Faster reads.** Serve `get` without appending to the log using Raft's **ReadIndex** technique: the
  leader records its commit index, confirms it is still leader with a round of heartbeats, waits until
  it has applied up to that index, then answers. Show with your checker that it is still linearizable,
  and that serving reads from a leader that skips the heartbeat round is not.
* **Snapshots and log compaction.** When the log exceeds some length, replace the applied prefix by a
  snapshot of the dictionary and duplicate table; send `InstallSnapshot` to followers whose `next_index`
  falls inside the discarded prefix.
* **Fast log back-off.** Let a rejecting follower report the term of the conflicting entry and the first
  index of that term, so the leader skips a whole term per round trip (section 5.3 of the Raft paper).
* **PreVote.** Add the PreVote phase from Ongaro's PhD thesis so that a node rejoining after a partition
  does not force the healthy leader to step down. Measure how many unnecessary elections it removes.
* **Membership changes.** Add and remove servers one at a time, as in the thesis, and test that a
  majority of the old configuration and of the new one can never both elect leaders.
* **Sharding.** Run several Raft groups, each owning a range of keys chosen by consistent hashing
  (lesson 7), with a configuration service (itself a Raft group) that moves shards between groups.
  This is MIT 6.5840's final lab, and the architecture of CockroachDB and TiKV.

:::challenge Build your own
Each idea starts from this project and leads towards questions that engineers and researchers work on
now. Each has a concrete first step.

1. **Model-check your Raft.** Exhaustive search can find bugs that random seeds miss. *Lead:* read
   Lamport's *Specifying Systems* or his TLA+ video course, and the TLA+ specification of Raft that
   Ongaro published with his thesis. *First milestone:* in Python, enumerate *all* interleavings of
   message deliveries for a three-server cluster up to a small depth (a breadth-first search over
   global states, deduplicating states you have seen) and check Election Safety in each. Compare how
   deep you can go with how many random seeds you would need to find the same bug.
2. **Jepsen-style testing of a real system.** *Lead:* read Kyle Kingsbury's Jepsen analyses of etcd,
   MongoDB or Redis and the paper on the **Elle** transaction checker (Kingsbury and Alvaro, 2020).
   *First milestone:* run a three-node etcd cluster in containers on your own computer, generate a
   history of concurrent `put`/`get` operations while you pause and kill containers, and check it with
   your lesson 6 linearizability checker or with the **Porcupine** checker.
3. **Flexible quorums.** Heidi Howard and colleagues' *Flexible Paxos* (2016) showed that leader
   election quorums and replication quorums need only intersect each other, not themselves. *Lead:*
   read the paper, then change your Raft so that replication needs $Q_2$ acknowledgements and elections
   $Q_1$ votes with $Q_1 + Q_2 > N$. *First milestone:* with $N = 5$, $Q_2 = 2$, $Q_1 = 4$, measure commit
   latency against standard Raft in your simulator, and confirm your safety checks still pass.
4. **Byzantine fault tolerance.** Raft trusts every server. *Lead:* read Castro and Liskov's *Practical
   Byzantine Fault Tolerance* (OSDI 1999) and the HotStuff paper (2019) that underlies several
   blockchains. *First milestone:* add a "liar" mode to one simulated server (it votes for everyone
   and sends conflicting `AppendEntries` to different followers) and watch which of your invariants
   break; then implement PBFT's three-phase normal case for $N = 4$, $f = 1$.
5. **Deterministic simulation at scale.** *Lead:* read the FoundationDB team's paper *FoundationDB:
   A Distributed Unbundled Transactional Key Value Store* (SIGMOD 2021), which describes the simulator
   they used to test the database for years before shipping. *First milestone:* add simulated disks
   that can lose unsynced writes on crash, and buggify-style random delays inside your servers, and see
   whether your Raft survives when a "persisted" vote can be lost.
:::

## Reference solution

Only open this once your own store passes your own tests. It is one way to do it, kept short for
reading: the network (about 55 lines), Raft with the key-value state machine (about 170), the client
(about 45) and the test harness. Run it as one file; it prints one line per seed and raises an
assertion error if any check fails.

:::solution Show a reference solution
```python
import heapq, random

# ---------------------------------------------------------------- the network
class Net:
    """Deterministic simulated network with delay, loss, duplication,
    partitions, crashes and restarts."""
    def __init__(self, seed=1, delay=(2, 12), drop=0.0, dup=0.0):
        self.rng = random.Random(seed)
        self.delay, self.drop, self.dup = delay, drop, dup
        self.now, self.queue, self.seq = 0, [], 0
        self.nodes, self.crashed, self.blocked = {}, set(), set()
        self.epoch = {}                       # bumps on restart: kills old timers
    def add(self, node):
        self.nodes[node.name] = node
        node.net = self
        self.epoch[node.name] = 0
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if src in self.crashed or self.rng.random() < self.drop:
            return
        copies = 2 if self.rng.random() < self.dup else 1
        for _ in range(copies):
            self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)
    def set_timer(self, name, after, msg):
        self._push(self.now + after, "timer", name, self.epoch[name], msg)
    def crash(self, name):
        self.crashed.add(name)
    def restart(self, name):
        self.crashed.discard(name)
        self.epoch[name] += 1
        self.nodes[name].on_restart()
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
            elif src == self.epoch[dst]:          # for timers, src holds the epoch
                self.nodes[dst].on_timer(msg)
        self.now = until

# ---------------------------------------------------------------- Raft + KV
HEARTBEAT = 30
ELECTION = (150, 300)

class RaftKV:
    def __init__(self, name, peers):
        self.name, self.peers = name, peers
        # persistent state (survives crashes)
        self.term, self.voted_for, self.log = 0, None, []     # log: [(term, command)]
        self.reset_volatile()

    def reset_volatile(self):
        self.role, self.leader = "follower", None
        self.commit, self.applied = 0, 0
        self.kv, self.last = {}, {}           # state machine and duplicate table
        self.votes = set()
        self.next_index, self.match_index = {}, {}
        self.timer_id = 0

    def on_restart(self):                    # memory is lost, disk is kept
        self.reset_volatile()
        self.reset_election_timer()

    # -- helpers
    def majority(self):
        return (len(self.peers) + 1) // 2 + 1
    def last_index(self):
        return len(self.log)
    def term_at(self, i):
        return self.log[i - 1][0] if i > 0 else 0
    def send(self, dst, msg):
        self.net.send(self.name, dst, msg)
    def reset_election_timer(self):
        self.timer_id += 1
        self.net.set_timer(self.name, self.net.rng.randint(*ELECTION), ("election", self.timer_id))

    def become_follower(self, term):
        self.term, self.role, self.voted_for = term, "follower", None

    # -- timers
    def on_timer(self, msg):
        kind, tag = msg
        if kind == "election" and tag == self.timer_id and self.role != "leader":
            self.term += 1
            self.role, self.voted_for, self.votes = "candidate", self.name, {self.name}
            for p in self.peers:
                self.send(p, ("RequestVote", self.term, self.last_index(),
                              self.term_at(self.last_index())))
            self.reset_election_timer()
        elif kind == "heartbeat" and self.role == "leader" and tag == self.term:
            for p in self.peers:
                self.replicate(p)
            self.net.set_timer(self.name, HEARTBEAT, ("heartbeat", self.term))

    # -- leader side
    def replicate(self, p):
        prev = self.next_index[p] - 1
        entries = self.log[prev:prev + 20]                    # at most 20 per message
        self.send(p, ("AppendEntries", self.term, prev, self.term_at(prev),
                      entries, self.commit))

    def become_leader(self):
        self.role, self.leader = "leader", self.name
        self.next_index = {p: self.last_index() + 1 for p in self.peers}
        self.match_index = {p: 0 for p in self.peers}
        self.log.append((self.term, None))                    # no-op: commits older entries
        self.on_timer(("heartbeat", self.term))

    def advance_commit(self):
        for n in range(self.last_index(), self.commit, -1):
            if self.term_at(n) != self.term:
                break                                         # only current-term entries
            count = 1 + sum(m >= n for m in self.match_index.values())
            if count >= self.majority():
                self.commit = n
                self.apply()
                break

    # -- applying committed entries to the key-value state machine
    def apply(self):
        while self.applied < self.commit:
            self.applied += 1
            cmd = self.log[self.applied - 1][1]
            if cmd is None:
                continue
            client, seq, op = cmd
            if client in self.last and seq <= self.last[client][0]:
                result = self.last[client][1] if seq == self.last[client][0] else None
            else:
                result = self.execute(op)
                self.last[client] = (seq, result)
            if self.role == "leader":
                self.send(client, ("Reply", seq, True, result, self.name))

    def execute(self, op):
        kind, key = op[0], op[1]
        if kind == "put":
            self.kv[key] = op[2]
        elif kind == "append":
            self.kv[key] = self.kv.get(key, "") + op[2]
        return self.kv.get(key, "")

    # -- messages
    def on_message(self, src, msg):
        kind = msg[0]
        if kind == "Request":
            return self.on_client(src, msg)
        term = msg[1]
        if term > self.term:
            self.become_follower(term)
        if kind == "RequestVote":
            _, term, last_idx, last_term = msg
            up_to_date = (last_term, last_idx) >= (self.term_at(self.last_index()), self.last_index())
            grant = (term == self.term and self.voted_for in (None, src) and up_to_date)
            if grant:
                self.voted_for = src
                self.reset_election_timer()
            self.send(src, ("Vote", self.term, grant))
        elif kind == "Vote":
            if self.role == "candidate" and term == self.term and msg[2]:
                self.votes.add(src)
                if len(self.votes) >= self.majority():
                    self.become_leader()
        elif kind == "AppendEntries":
            _, term, prev, prev_term, entries, leader_commit = msg
            if term < self.term:
                self.send(src, ("AppendReply", self.term, False, 0))
                return
            self.role, self.leader = "follower", src
            self.reset_election_timer()
            if prev > self.last_index() or self.term_at(prev) != prev_term:
                self.send(src, ("AppendReply", self.term, False, 0))
                return
            for i, e in enumerate(entries):
                idx = prev + 1 + i
                if idx <= self.last_index() and self.term_at(idx) != e[0]:
                    del self.log[idx - 1:]                    # delete the conflict only
                if idx > self.last_index():
                    self.log.append(e)
            match = prev + len(entries)
            if leader_commit > self.commit:
                self.commit = min(leader_commit, match)
                self.apply()
            self.send(src, ("AppendReply", self.term, True, match))
        elif kind == "AppendReply":
            if self.role != "leader" or term != self.term:
                return
            _, _, success, match = msg
            if success:
                if match > self.match_index[src]:
                    self.match_index[src] = match
                    self.next_index[src] = match + 1
                    self.advance_commit()
            else:
                self.next_index[src] = max(1, self.next_index[src] - 1)
                self.replicate(src)

    def on_client(self, src, msg):
        _, client, seq, op = msg
        if self.role != "leader":
            self.send(src, ("Reply", seq, False, None, self.leader))
            return
        if client in self.last and seq <= self.last[client][0]:
            if seq == self.last[client][0]:
                self.send(src, ("Reply", seq, True, self.last[client][1], self.name))
            return
        if any(e[1] is not None and e[1][:2] == (client, seq) for e in self.log[self.commit:]):
            return                                            # already in the log, uncommitted
        self.log.append((self.term, (client, seq, op)))
        for p in self.peers:
            self.replicate(p)

# ---------------------------------------------------------------- clients
class Client:
    def __init__(self, name, servers, ops):
        self.name, self.servers, self.ops = name, servers, list(ops)
        self.seq, self.target, self.tries, self.history = 0, 0, 0, []
        self.started = None
    def on_restart(self):
        pass
    def next_op(self):
        if not self.ops:
            return
        self.seq += 1
        self.op = self.ops.pop(0)
        self.started = self.net.now
        self.attempt()
    def attempt(self):
        self.tries += 1                                       # tags the retry timer
        server = self.servers[self.target % len(self.servers)]
        self.net.send(self.name, server, ("Request", self.name, self.seq, self.op))
        self.net.set_timer(self.name, 100, ("retry", self.tries))
    def on_timer(self, msg):
        if msg == "start":
            self.next_op()
        elif msg[0] == "retry" and msg[1] == self.tries and self.started is not None:
            self.target += 1                                  # no answer: try another server
            self.attempt()
    def on_message(self, src, msg):
        _, seq, ok, result, hint = msg
        if seq != self.seq or self.started is None:
            return                                            # old or duplicate reply
        if not ok:
            if hint in self.servers and hint != src:
                self.target = self.servers.index(hint)        # follow the hint at once
                self.attempt()
            return                                            # else the retry timer moves on
        self.history.append((self.op, result, self.started, self.net.now))
        self.started = None
        self.next_op()

# ---------------------------------------------------------------- the test harness
def run(seed, T=6000, chaos=True):
    rng = random.Random(seed)
    servers = [f"S{i}" for i in range(5)]
    net = Net(seed=seed, drop=0.05 if chaos else 0.0, dup=0.02 if chaos else 0.0)
    for s in servers:
        net.add(RaftKV(s, [p for p in servers if p != s]))
    clients = []
    for c in range(3):
        ops = [("append", rng.choice("xy"), f"<c{c}.{i}>") if rng.random() < 0.6
               else ("get", rng.choice("xy")) for i in range(40)]
        cl = Client(f"C{c}", servers, ops)
        net.add(cl)
        clients.append(cl)
        net.set_timer(cl.name, 10 * c, "start")
    for s in servers:
        net.nodes[s].reset_election_timer()
    t = 0
    while t < T:                                  # every 400 units, something goes wrong
        t += 400
        if chaos:
            r = rng.random()
            if r < 0.35:                          # cut off one or two servers
                cut = set(rng.sample(servers, rng.randint(1, 2)))
                net.partition(cut, set(servers) - cut | {c.name for c in clients})
            elif r < 0.55:                        # crash a server (at most two down)
                victim = rng.choice(servers)
                if victim not in net.crashed and len(net.crashed) < 2:
                    net.crash(victim)
            else:                                 # heal and restart everything
                net.heal()
                for s in list(net.crashed):
                    net.restart(s)
        net.run(until=t)
    net.heal()
    for s in list(net.crashed):
        net.restart(s)
    net.run(until=T + 3000)                       # a calm period to finish
    return net, servers, clients

def check(net, servers, clients):
    nodes = [net.nodes[s] for s in servers]
    for a in nodes:                               # State Machine Safety
        for b in nodes:
            n = min(a.commit, b.commit)
            assert a.log[:n] == b.log[:n], "committed log prefixes differ"
    final = max(nodes, key=lambda n: n.applied).kv
    history = [h for c in clients for h in c.history]
    acked = [(op[1], op[2], end) for op, res, start, end in history if op[0] == "append"]
    for key, value, end in acked:                 # at-most-once and durability
        assert final.get(key, "").count(value) == 1, f"append {value} lost or doubled"
    for op, res, start, end in history:           # reads are fresh and consistent
        if op[0] == "get":
            assert final.get(op[1], "").startswith(res), "a read saw a value that never existed"
            for key, value, end2 in acked:
                if key == op[1] and end2 < start:
                    assert value in res, f"stale read: missing {value}"
    return len(history)

for seed in range(20):
    net, servers, clients = run(seed)
    done = check(net, servers, clients)
    print(f"seed {seed:2}: {done}/120 operations, all checks passed, "
          f"highest term {max(net.nodes[s].term for s in servers)}")
```

How it fits together:

* **Persistence by omission.** `reset_volatile` is called at construction and on restart; `term`,
  `voted_for` and `log` are set only in `__init__`, so they play the part of the disk. A restarted
  server rebuilds `kv` and the duplicate table `last` by re-applying its log as the commit index rises.
* **Elections.** Any message with a higher term turns the receiver into a follower of that term. Votes
  compare `(last_term, last_index)` tuples, which is exactly the up-to-date rule. The candidate's own
  timer is reset when it starts an election, so a split vote leads to a fresh election with a new random
  timeout.
* **Replication.** The leader sends up to 20 entries from `next_index`; a rejection decrements
  `next_index` by one and retries at once. Followers delete only from the first conflicting entry, so
  delayed duplicate `AppendEntries` are harmless.
* **Commitment.** `advance_commit` searches down from the end of the log and stops at the first entry
  from an older term (it can only be committed indirectly). The no-op appended by `become_leader`
  guarantees there is a current-term entry to commit.
* **Exactly-once effects.** Each command carries `(client, seq)`. `apply` executes a command only if its
  `seq` is newer than the client's last applied one, so a request appended twice (for example, by two
  successive leaders) changes the state once, and every server agrees because the duplicate table is part
  of the replicated state.
* **Clients.** A client resends to a new server when its timer fires, and jumps straight to the leader
  named in a hint. Timers are tagged with an attempt number so that an outdated timer cannot redirect it.

With message loss raised to 20% and duplication to 10% the safety checks still pass on every seed, but
a few runs do not finish all 120 operations in the calm period: Raft is always safe, and live only when
the network allows. Lengthening the calm period, or adding the fast back-off and PreVote stretch goals,
helps.
:::
