---
title: "Project: Model-checking Raft"
---

In dist-301 you implemented Raft and tested it with partitions. Tests try the schedules you thought of;
a model checker tries all of them, up to a bound. In this project you write a TLA+ specification of
Raft's leader election, log replication and commitment, check its safety properties with the TLC model
checker, and then do what the engineers in lesson 5's opening story did: find a real bug, with a
counterexample trace short enough to read. You will also mirror the specification in Python with the
checker you built in lesson 5, so that every step can be run and inspected in the browser, and connect
the specification back to your own implementation. A reference design is folded away at the end.

## What you'll build

1. **`Raft.tla`**: a TLA+ module with Raft's state (current term, role, vote, log, commit index, and
   the leader's bookkeeping), its actions (timeouts, vote requests, becoming leader, client requests,
   log replication, commit), and Raft's safety properties as invariants.
2. **`Raft.cfg`**: a TLC configuration with three servers and small bounds on terms and log length,
   checking the invariants and using symmetry to cut the state space.
3. **A bug, found and explained**: a variant of your specification with one of Raft's classic mistakes
   injected, the shortest counterexample trace TLC finds, a written explanation of why each step is
   allowed and why the end state is wrong, and the fix re-checked.
4. **A Python mirror** of the specification, checked with your lesson 5 model checker, that reproduces
   the same verdicts and traces.
5. **(Recommended) trace validation**: logs from your dist-301 implementation replayed against the
   specification, as in lesson 5's `is_behaviour` exercise.

A successful run of the buggy model looks like this (the Python mirror's output; TLC prints the same
behaviour as a sequence of states):

```text
bug=count-old-entries, MaxTerm=4, MaxLogLen=1: 113992 states, violates StateMachineSafety
     Timeout(s0)
     RequestVote(s0->s1) granted
     BecomeLeader(s0, term 1)
     ClientRequest(s0, term 1)
     ...
     BecomeLeader(s0, term 3)
     AppendEntries(s0->s2, log [1])
     AdvanceCommitIndex(s0, 1)          <- commits a term-1 entry by counting replicas
     Timeout(s1)
     RequestVote(s1->s0) granted
     BecomeLeader(s1, term 4)
     AppendEntries(s1->s0, log [2])     <- overwrites the "committed" entry
     AdvanceCommitIndex(s1, 1)          <- index 1 is now committed twice, with different entries
```

## Specification

Your specification must:

1. Declare constants `Server` (a set of server ids), `MaxTerm`, `MaxLogLen` and `Nil`, and the
   variables `currentTerm`, `role` (`"Follower"`, `"Candidate"` or `"Leader"`), `votedFor`, `log` (a
   sequence of entries; an entry may simply be its term, or a record with term and value),
   `commitIndex`, `votesGranted` and `matchIndex`. Add a **history variable** `committed`, the set of
   `<<index, entry>>` pairs any server has ever committed: it exists only to state a property.
2. Define `Init` and the actions `Timeout(i)`, `RequestVote(i, j)`, `BecomeLeader(i)`,
   `ClientRequest(i)`, `AppendEntries(i, j)` and `AdvanceCommitIndex(i)`, following Raft's rules from
   dist-301 lesson 5: terms only grow; a server that sees a higher term becomes a follower and clears its
   vote; a vote is granted only to a candidate whose log is at least as up to date; a leader commits an
   index only when a majority stores it **and** the entry is from the leader's current term.
3. State the invariants:
   * **ElectionSafety**: at most one leader per term;
   * **LogMatching**: if two logs have the same entry at the same index, they are identical up to it;
   * **StateMachineSafety**: no index is ever committed with two different entries;
   * and, as a sanity check expected to **fail**, **NoCommit**: `committed = {}` (proving the model can
     commit at all).
4. Check with TLC on 3 servers, `MaxTerm` at least 3 and `MaxLogLen` at least 1, with a symmetry set
   over `Server`. Record the number of distinct states and the time.
5. Inject at least one bug from this list (or a bug you found in your own implementation), obtain the
   shortest counterexample, explain it step by step, fix it and re-check:
   * committing an entry from an earlier term by counting replicas (the scenario of Figure 8 in the
     Raft paper);
   * granting votes without the log up-to-date check;
   * a follower that truncates its log when it receives an AppendEntries whose entries it already has
     (a stale, reordered message);
   * a server that forgets `votedFor` when it restarts (needs a `Restart(i)` action).
6. Mirror the specification in Python and confirm that the Python checker and TLC agree on which
   variants are safe.

## Leads

**First step.** Do not start with the whole protocol. Write a module with only `currentTerm`, `role` and
`votedFor`, and only `Timeout` and a vote action; check `ElectionSafety` with `MaxTerm = 2`; then add a
deliberately wrong vote rule (vote for anyone) and watch TLC find two leaders. A specification you have
seen fail is one you can trust when it passes.

### Lead 1: choose the level of atomicity

Raft's real protocol sends messages that can be delayed, duplicated, reordered and lost. Diego Ongaro's
published TLA+ specification models all of that with a bag of messages, and it is the right final
target. But it makes the state space large. A good first model treats each RPC as **atomic**: the
request and the reply happen in one step. Atomic RPCs still let any server talk to any other at any
time, so most interesting interleavings remain.

:::hint
Write `RequestVote(i, j)` as one action: candidate `i` asks `j`; if `j`'s term is lower, `j` adopts
`i`'s term and becomes a follower; if `j` can grant, it records `votedFor[j] = i` and `i` adds `j` to
`votesGranted[i]`, all in the same step. Later, split it into `RequestVoteRequest` (puts a message in a
set or bag) and `HandleRequestVoteRequest` / `HandleRequestVoteResponse`, and check that your
invariants still hold. The message-level version finds bugs the atomic one cannot, such as stale replies
from an old term being counted.
:::

### Lead 2: log replication without indexes everywhere

`AppendEntries` with `prevLogIndex`, `prevLogTerm` and `nextIndex` is the most intricate part. Start by
letting the leader send its **whole log** and the follower apply Raft's append rule to it: keep its own
log if the leader's log is a prefix of it, and otherwise take the leader's log.

:::hint
In TLA+ that rule is one line:
`NewLog(fl, ll) == IF Len(fl) > Len(ll) /\ SubSeq(fl, 1, Len(ll)) = ll THEN fl ELSE ll`. Convince
yourself it equals "truncate at the first conflict and append the rest". The leader records
`matchIndex[i][j] = Len(log[i])` on success. When this version passes, refine it to send only
`SubSeq(log[i], nextIndex[i][j], ...)` with a consistency check on the previous entry, which is where
the "truncate on a stale message" bug lives.
:::

### Lead 3: the commit rule and the history variable

`AdvanceCommitIndex(i)` lets a leader pick an index `n` above its commit index that a quorum has
replicated. State machine safety is about what was *ever* committed, by anyone, so record it.

:::hint
`\E n \in (commitIndex[i] + 1)..Len(log[i]) : {i} \cup {k \in Server : matchIndex[i][k] >= n} \in Quorum
/\ log[i][n] = currentTerm[i] /\ ...`, where `Quorum == {Q \in SUBSET Server : 2 * Cardinality(Q) >
Cardinality(Server)}`. Add `committed' = committed \cup {<<k, log[i][k]>> : k \in 1..n}`. The invariant is
then `\A a, b \in committed : a[1] = b[1] => a[2] = b[2]`. Deleting the conjunct
`log[i][n] = currentTerm[i]` injects the Figure 8 bug.
:::

### Lead 4: make the model finite and small

TLC needs a finite state space. Terms, logs and (in the message-level version) the message bag grow
without limit.

:::hint
Guard `Timeout` with `currentTerm[i] < MaxTerm` and `ClientRequest` with `Len(log[i]) < MaxLogLen`.
Using the term as the entry (rather than a separate value) keeps logs small and loses nothing for safety.
Declare `Perms == Permutations(Server)` and `SYMMETRY Perms` in the configuration; with three servers
this divides the state count by up to 6. Start with `MaxTerm = 3, MaxLogLen = 1`, then grow one bound at
a time and watch the state count; most Raft bugs appear with terms up to 4 and logs of length 2.
:::

### Lead 5: read a counterexample like a detective

TLC's trace lists every variable in every state. For a 20-step trace that is a wall of text.

:::hint
Add a variable or `ALIAS` that shows only what matters (each server's term, role and log), or use TLC's
trace explorer. For each step, ask: which action is this, which server took it, and which guard made it
enabled? Then find the single step that a correct Raft server would refuse. In the Figure 8 trace it is
the first `AdvanceCommitIndex`: the leader of term 3 commits an entry from term 1. Everything after it
is legal behaviour that merely exposes the damage.
:::

### Lead 6: mirror it in Python

The browser cannot run TLC, but it can run lesson 5's checker. A mirror also catches mistakes in your
TLA+: if the two disagree on a variant, one of them has a bug.

:::hint
Represent a server as a tuple `(term, role, votedFor, log, commitIndex, votes, match)` and the state as
`(servers, committed)`, all immutable so that states can go in a dict. Write `raft_next(state)` that
yields `(action_name, new_state)` exactly as the disjuncts of `Next` do, and reuse your breadth-first
`check`. Expect tens of thousands of states for `MaxTerm = 4, MaxLogLen = 1`; Python handles that in a
few seconds.
:::

### Lead 7: connect the specification to your implementation

A checked specification shows the *design* is right; your code may still differ from it.

:::hint
Make your dist-301 implementation log, after every event, the abstract state of each server: term, role,
vote, log terms and commit index. Map the logs of a test run to a sequence of specification states and
check each step with the `is_behaviour` function from lesson 5 (stuttering steps allowed). A step that
no action explains is a divergence between code and design, and it usually points straight at a bug.
:::

## How to test

| Check | How | Expected |
|---|---|---|
| The model can elect | invariant `NoLeader == \A s \in Server : role[s] # "Leader"` | violated within a few steps |
| The model can commit | invariant `NoCommit == committed = {}` | violated |
| Correct Raft, small | `MaxTerm = 3, MaxLogLen = 1` | all invariants hold |
| Correct Raft, larger | `MaxTerm = 4, MaxLogLen = 2` (TLC; may take minutes) | all invariants hold |
| Figure 8 bug | remove the current-term conjunct of the commit rule | `StateMachineSafety` violated, terms up to 4 needed |
| Vote without log check | drop the up-to-date condition | `StateMachineSafety` violated with terms up to 2 |
| Wrong quorum | `Quorum` = sets of size 1 | `ElectionSafety` violated |
| Symmetry | run with and without `SYMMETRY` | same verdicts, fewer states with symmetry |
| Python mirror | same variants with your Python checker | same verdicts; traces of the same length |

Two habits from lesson 5 apply. Always run the "expected to fail" invariants first: a model in which
nothing can happen satisfies every safety property. And when a bound hides a bug (the Figure 8 bug
needs four terms), say so in your write-up: the result is "no violation up to these bounds", not "Raft is
correct".

## Stretch goals

* **Message-level model.** Replace atomic RPCs by a message bag with `Duplicate` and `Drop` actions, as
  in Ongaro's specification. Find a bug that only appears there, such as counting a vote reply from an
  earlier term.
* **Leader completeness.** Add a history of which term each entry was committed in, and check that every
  leader of a later term has every committed entry.
* **Liveness.** Add weak fairness and check that, if no server times out again after some point (model
  this by bounding terms), a leader is eventually elected and a client request eventually committed. Use
  lesson 5's lasso search on the Python mirror to see the livelock of repeated split votes.
* **Restarts and persistence.** Add `Restart(i)`, which keeps `currentTerm`, `votedFor` and `log` (they
  are persistent in Raft) and resets the rest. Then forget `votedFor` on restart and find the double
  vote.
* **Refinement.** Write a tiny spec `Log` whose state is a single sequence that only grows, and check
  that the committed prefix of Raft refines it, as two-phase commit refined `TCommit` in lesson 5.
* **Apalache.** Run the symbolic model checker Apalache on your spec and compare what it can check (for
  example, inductive invariants for all sizes of a bounded execution) with TLC.

:::challenge Build your own
Model checking at this level is a research tool. Here are directions with concrete first steps.

1. **Membership change.** Raft's single-server membership change had a safety bug, discovered after
   publication and discussed by Diego Ongaro on the Raft mailing list in 2015, when changes overlap with
   leader changes. *Lead:* extend your spec with a configuration stored in the log, quorums computed
   from the latest configuration entry, and an `AddServer` action; try to rediscover the bug with four
   servers. Read the membership-change chapter of Ongaro's PhD thesis, *Consensus: Bridging Theory and
   Practice*, and the fix. A first milestone is a spec where adding one server works when nothing else
   happens concurrently.
2. **PreVote and CheckQuorum.** These extensions stop a partitioned server from disrupting a healthy
   cluster when it rejoins with a high term. *Lead:* model a partition as a set of pairs that cannot
   communicate, and check the liveness property "a stable leader with a majority is not deposed". Then
   add PreVote and see whether the property holds. Production Raft libraries such as etcd's implement
   both; their documentation describes the behaviour you should expect.
3. **Specify a CRDT and check convergence.** Write a TLA+ spec of the OR-Set or RGA from lesson 3 with a
   network that delivers states in any order, and check strong convergence as an invariant over pairs of
   replicas that have seen the same updates. *Lead:* start from the Python exhaustive checks in lesson 3;
   the history variable is the set of updates each replica has seen.
4. **Byzantine Raft.** Replace one server with a Byzantine one that may send any message, and see which
   invariants break; then add signatures (messages a faulty node cannot forge) and quorums of $2f+1$ out
   of $3f+1$. *Lead:* model the Byzantine node's actions as "send any message in a small finite set of
   well-formed messages", as the exhaustive checks of lesson 2 did.
5. **Deterministic simulation testing.** FoundationDB's engineers test their database by running the real
   code in a deterministic simulator that injects faults, a middle ground between testing and model
   checking. *Lead:* make your dist-301 implementation's network and timers pluggable, drive them from a
   seeded random generator, and use the specification's invariants as assertions on every step; the P
   language and the Jepsen testing library's linearizability checker (Knossos) are other tools worth
   reading about.
6. **Trace validation at scale.** Recent work checks production logs against TLA+ specs automatically.
   *Lead:* instrument your implementation as in Lead 7, then feed thousands of randomly generated test
   runs through your Python checker; measure how many divergences you find and classify them.
:::

## Reference solution

Open this only after your own specification checks. Yours may model more (messages, restarts); the
reference uses atomic RPCs and whole-log replication, the simplest model in which the Figure 8 bug
appears.

:::solution Show a reference design
**The TLA+ module** (atomic RPCs, entries are terms):

```text
------------------------------ MODULE RaftAtomic ------------------------------
EXTENDS Naturals, Sequences, FiniteSets, TLC
CONSTANTS Server, MaxTerm, MaxLogLen, Nil
VARIABLES currentTerm, role, votedFor, log, commitIndex, votesGranted, matchIndex, committed
vars == <<currentTerm, role, votedFor, log, commitIndex, votesGranted, matchIndex, committed>>

Quorum == {Q \in SUBSET Server : 2 * Cardinality(Q) > Cardinality(Server)}
LastTerm(l) == IF Len(l) = 0 THEN 0 ELSE l[Len(l)]
Max(a, b) == IF a > b THEN a ELSE b
NewLog(fl, ll) == IF Len(fl) > Len(ll) /\ SubSeq(fl, 1, Len(ll)) = ll THEN fl ELSE ll
Perms == Permutations(Server)

Init == /\ currentTerm = [s \in Server |-> 0]
        /\ role = [s \in Server |-> "Follower"]
        /\ votedFor = [s \in Server |-> Nil]
        /\ log = [s \in Server |-> << >>]
        /\ commitIndex = [s \in Server |-> 0]
        /\ votesGranted = [s \in Server |-> {}]
        /\ matchIndex = [s \in Server |-> [t \in Server |-> 0]]
        /\ committed = {}

Timeout(i) ==
  /\ role[i] # "Leader" /\ currentTerm[i] < MaxTerm
  /\ currentTerm' = [currentTerm EXCEPT ![i] = @ + 1]
  /\ role' = [role EXCEPT ![i] = "Candidate"]
  /\ votedFor' = [votedFor EXCEPT ![i] = i]
  /\ votesGranted' = [votesGranted EXCEPT ![i] = {i}]
  /\ UNCHANGED <<log, commitIndex, matchIndex, committed>>

RequestVote(i, j) ==
  /\ role[i] = "Candidate" /\ j # i /\ j \notin votesGranted[i]
  /\ currentTerm[j] <= currentTerm[i]
  /\ LET newer == currentTerm[j] < currentTerm[i]
         vf    == IF newer THEN Nil ELSE votedFor[j]
         logOk == \/ LastTerm(log[i]) > LastTerm(log[j])
                  \/ /\ LastTerm(log[i]) = LastTerm(log[j])
                     /\ Len(log[i]) >= Len(log[j])
         grant == vf \in {Nil, i} /\ logOk
     IN /\ grant \/ newer
        /\ currentTerm' = [currentTerm EXCEPT ![j] = currentTerm[i]]
        /\ role' = [role EXCEPT ![j] = IF newer THEN "Follower" ELSE @]
        /\ votedFor' = [votedFor EXCEPT ![j] = IF grant THEN i ELSE vf]
        /\ votesGranted' = [votesGranted EXCEPT ![i] = IF grant THEN @ \cup {j} ELSE @,
                                                ![j] = IF newer THEN {} ELSE @]
  /\ UNCHANGED <<log, commitIndex, matchIndex, committed>>

BecomeLeader(i) ==
  /\ role[i] = "Candidate" /\ votesGranted[i] \in Quorum
  /\ role' = [role EXCEPT ![i] = "Leader"]
  /\ matchIndex' = [matchIndex EXCEPT ![i] = [t \in Server |-> 0]]
  /\ UNCHANGED <<currentTerm, votedFor, log, commitIndex, votesGranted, committed>>

ClientRequest(i) ==
  /\ role[i] = "Leader" /\ Len(log[i]) < MaxLogLen
  /\ log' = [log EXCEPT ![i] = Append(@, currentTerm[i])]
  /\ UNCHANGED <<currentTerm, role, votedFor, commitIndex, votesGranted, matchIndex, committed>>

AppendEntries(i, j) ==
  /\ role[i] = "Leader" /\ j # i /\ currentTerm[j] <= currentTerm[i]
  /\ currentTerm' = [currentTerm EXCEPT ![j] = currentTerm[i]]
  /\ role' = [role EXCEPT ![j] = "Follower"]
  /\ votedFor' = [votedFor EXCEPT ![j] = IF currentTerm[j] = currentTerm[i] THEN @ ELSE Nil]
  /\ log' = [log EXCEPT ![j] = NewLog(log[j], log[i])]
  /\ commitIndex' = [commitIndex EXCEPT ![j] = Max(@, commitIndex[i])]
  /\ votesGranted' = [votesGranted EXCEPT ![j] = {}]
  /\ matchIndex' = [matchIndex EXCEPT ![i][j] = Len(log[i])]
  /\ UNCHANGED committed

AdvanceCommitIndex(i) ==
  /\ role[i] = "Leader"
  /\ \E n \in (commitIndex[i] + 1)..Len(log[i]) :
       /\ {i} \cup {k \in Server : matchIndex[i][k] >= n} \in Quorum
       /\ log[i][n] = currentTerm[i]        \* delete this line: the Figure 8 bug
       /\ commitIndex' = [commitIndex EXCEPT ![i] = n]
       /\ committed' = committed \cup {<<k, log[i][k]>> : k \in 1..n}
  /\ UNCHANGED <<currentTerm, role, votedFor, log, votesGranted, matchIndex>>

Next == \E i \in Server :
          \/ Timeout(i) \/ BecomeLeader(i) \/ ClientRequest(i) \/ AdvanceCommitIndex(i)
          \/ \E j \in Server : RequestVote(i, j) \/ AppendEntries(i, j)

Spec == Init /\ [][Next]_vars

ElectionSafety == \A a, b \in Server :
                    (role[a] = "Leader" /\ role[b] = "Leader" /\ currentTerm[a] = currentTerm[b]) => a = b
LogMatching == \A a, b \in Server : \A k \in 1..Len(log[a]) :
                 (k <= Len(log[b]) /\ log[a][k] = log[b][k]) => SubSeq(log[a], 1, k) = SubSeq(log[b], 1, k)
StateMachineSafety == \A x, y \in committed : x[1] = y[1] => x[2] = y[2]
NoCommit == committed = {}
================================================================================
```

```text
\* RaftAtomic.cfg
CONSTANTS
    Server = {s1, s2, s3}
    Nil = Nil
    MaxTerm = 4
    MaxLogLen = 1
SPECIFICATION Spec
SYMMETRY Perms
INVARIANTS ElectionSafety LogMatching StateMachineSafety
```

**The Python mirror**, with the two bugs as switches. All four checks together take about ten seconds
in desktop Python, and longer in the browser.

```python
from collections import deque

SERVERS = 3
MAJ = SERVERS // 2 + 1

def last_term(log):
    return log[-1] if log else 0

def new_log(fl, ll):
    return fl if len(fl) > len(ll) and fl[:len(ll)] == ll else ll

def raft_next(state, max_term, max_log, bug=None):
    """state = (servers, committed); a server is (term, role, votedFor, log, commit, votes, match)."""
    ss, committed = state
    def put(ss, i, srv):
        return ss[:i] + (srv,) + ss[i + 1:]
    for i in range(SERVERS):
        t, role, vf, log, ci, votes, match = ss[i]
        if role != "L" and t < max_term:
            yield f"Timeout(s{i})", (put(ss, i, (t + 1, "C", i, log, ci, frozenset({i}), (0,) * SERVERS)), committed)
        if role == "C":
            for j in range(SERVERS):
                if j == i or j in votes:
                    continue
                tj, rj, vfj, logj, cij, vj, mj = ss[j]
                if tj > t:
                    continue
                newer = tj < t
                if newer:
                    rj, vfj, vj = "F", None, frozenset()
                log_ok = (last_term(log), len(log)) >= (last_term(logj), len(logj)) or bug == "no-log-check"
                grant = vfj in (None, i) and log_ok
                if grant:
                    s2 = put(ss, j, (t, rj, i, logj, cij, vj, mj))
                    s2 = put(s2, i, (t, role, vf, log, ci, votes | {j}, match))
                    yield f"RequestVote(s{i}->s{j}) granted", (s2, committed)
                elif newer:
                    yield f"RequestVote(s{i}->s{j}) denied", (put(ss, j, (t, rj, vfj, logj, cij, vj, mj)), committed)
            if len(votes) >= MAJ:
                yield f"BecomeLeader(s{i}, term {t})", (put(ss, i, (t, "L", vf, log, ci, votes, (0,) * SERVERS)), committed)
        if role == "L":
            if len(log) < max_log:
                yield f"ClientRequest(s{i}, term {t})", (put(ss, i, (t, role, vf, log + (t,), ci, votes, match)), committed)
            for j in range(SERVERS):
                if j == i:
                    continue
                tj, rj, vfj, logj, cij, vj, mj = ss[j]
                if tj > t:
                    continue
                nl = new_log(logj, log)
                if (tj, rj, nl) == (t, "F", logj) and match[j] == len(log):
                    continue                     # a step that changes nothing is stuttering
                s2 = put(ss, j, (t, "F", vfj if tj == t else None, nl, max(cij, ci), frozenset(), mj))
                s2 = put(s2, i, (t, role, vf, log, ci, votes, match[:j] + (len(log),) + match[j + 1:]))
                yield f"AppendEntries(s{i}->s{j}, log {list(log)})", (s2, committed)
            for n in range(ci + 1, len(log) + 1):
                acks = 1 + sum(1 for j in range(SERVERS) if j != i and match[j] >= n)
                if acks >= MAJ and (log[n - 1] == t or bug == "count-old-entries"):
                    c2 = committed | {(k + 1, log[k]) for k in range(n)}
                    yield f"AdvanceCommitIndex(s{i}, {n})", (put(ss, i, (t, role, vf, log, n, votes, match)), c2)

def init_state():
    return (((0, "F", None, (), 0, frozenset(), (0,) * SERVERS),) * SERVERS, frozenset())

INVARIANTS = {
    "ElectionSafety": lambda s: len([v[0] for v in s[0] if v[1] == "L"]) ==
                                len({v[0] for v in s[0] if v[1] == "L"}),
    "LogMatching": lambda s: all(a[:k] == b[:k] for a in (v[3] for v in s[0]) for b in (v[3] for v in s[0])
                                 for k in range(1, min(len(a), len(b)) + 1) if a[k - 1] == b[k - 1]),
    "StateMachineSafety": lambda s: len({i for i, _ in s[1]}) == len(s[1]),
}

def check(max_term, max_log, bug=None):
    init = init_state()
    parent, queue = {init: None}, deque([init])
    while queue:
        s = queue.popleft()
        for name, inv in INVARIANTS.items():
            if not inv(s):
                trace = []
                while parent[s] is not None:
                    s, action = parent[s]
                    trace.append(action)
                return name, trace[::-1], len(parent)
        for action, t in raft_next(s, max_term, max_log, bug):
            if t not in parent:
                parent[t] = (s, action)
                queue.append(t)
    return None, None, len(parent)

for bug, mt, ml in ((None, 4, 1), ("count-old-entries", 4, 1), ("no-log-check", 3, 1), (None, 3, 2)):
    name, trace, n = check(mt, ml, bug)
    print(f"bug={bug}, MaxTerm={mt}, MaxLogLen={ml}: {n} states, "
          f"{'violates ' + name if name else 'all invariants hold'}")
    for a in trace or []:
        print("    ", a)
```

Its output (abridged): correct Raft passes with 82,911 states for `MaxTerm = 4, MaxLogLen = 1` and
149,965 states for `MaxTerm = 3, MaxLogLen = 2`; the Figure 8 variant violates `StateMachineSafety`
after exploring 113,992 states with the 20-step trace shown at the top of this page; the variant without
the log check violates it in 12 steps with only two terms.

**Reading the Figure 8 trace.** Server 0 leads term 1 and appends an entry it never replicates. Server 1
leads term 2 (votes from itself and server 2) and appends a term-2 entry it never replicates. Server 0
wins term 3 with server 2's vote (server 2's log is empty, so server 0's is up to date), replicates its
old term-1 entry to server 2, and, under the buggy rule, commits it because two of three servers store
it. Server 1 then wins term 4: its last entry has term 2, newer than server 0's term-1 entry, so server
0 votes for it. Server 1 replicates its term-2 entry over server 0's, and index 1 is now committed with
two different entries. Under the correct rule, server 0 could not commit in term 3 because the entry is
not from term 3; it would first have to replicate a term-3 entry, which would make server 1's log out of
date and cost it server 0's vote.

**Design notes.**

* Atomic RPCs shrink the state space by orders of magnitude and keep every interleaving of *requests*;
  they hide bugs about stale or duplicated *messages*, which is why the message-level model is the first
  stretch goal.
* `committed` is a **history variable**: it never influences an action, it only records the past so that
  a property about the past can be stated as an invariant. Adding one never changes behaviours.
* Using terms as entries is enough for safety properties about which entry occupies which index,
  because Raft's leaders never write two different entries at the same index in the same term.
* The bounds matter: the Figure 8 bug needs four terms. Always report results as "safe up to these
  bounds", and push the bounds as far as your patience and TLC allow.
:::
