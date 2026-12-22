---
title: "Specifying systems with TLA+"
minutes: 140
objectives:
  - "Read and write TLA+ specifications: variables, Init, Next, primed variables, stuttering and fairness"
  - "Build an explicit-state model checker that mirrors TLC, with shortest counterexample traces"
  - "Model-check safety invariants of two-phase commit and Paxos variants, and find injected bugs"
  - "Check liveness under weak fairness and refinement of one specification by another"
  - "Model-check chain replication against linearizability, and know how to bound a model for TLC"
---

In 2011 a small group of engineers at Amazon Web Services started writing **TLA+** specifications of
the distributed algorithms inside their storage and database services. Their report, *How Amazon Web
Services Uses Formal Methods* (Newcombe and colleagues, 2015), describes the model checker finding a
bug in a replication protocol that had survived design reviews, code reviews and extensive testing; the
shortest trace that triggered it was dozens of steps long, involving an unlucky sequence of crashes and
message deliveries that no test would ever try. In theory-481 you met model checking on mutual-exclusion
protocols and saw a TLA+ module for Peterson's algorithm. In this lesson you will learn to *write*
TLA+, build a checker that works the way the TLC model checker does, and use it on the protocols of
this track: two-phase commit, Paxos and its variants, and chain replication. It is also the
preparation for this module's project, specifying Raft.

## TLA+ in one sitting

TLA+ (the **Temporal Logic of Actions**, plus set theory) was designed by Leslie Lamport. A
specification describes a system as a **state machine**:

* a **state** is an assignment of values to the specification's **variables**;
* a **behaviour** is an infinite sequence of states $s_0 s_1 s_2 \dots$;
* `Init` is a predicate on states saying which states may start a behaviour;
* `Next` is an **action**: a predicate on *pairs* of states, written with unprimed variables for the
  old state and **primed** variables ($x'$) for the new one.

The classic first example is the water-jug puzzle from the film *Die Hard 3*: with a 3-gallon jug and
a 5-gallon jug, measure exactly 4 gallons.

```text
------------------------------- MODULE DieHard -------------------------------
EXTENDS Naturals
VARIABLES small, big

Init == small = 0 /\ big = 0

FillSmall  == small' = 3 /\ big' = big
FillBig    == big' = 5 /\ small' = small
EmptySmall == small' = 0 /\ big' = big
EmptyBig   == big' = 0 /\ small' = small
SmallToBig == IF big + small =< 5 THEN big' = big + small /\ small' = 0
                                  ELSE big' = 5 /\ small' = small - (5 - big)
BigToSmall == IF big + small =< 3 THEN small' = big + small /\ big' = 0
                                  ELSE small' = 3 /\ big' = big - (3 - small)

Next == FillSmall \/ FillBig \/ EmptySmall \/ EmptyBig \/ SmallToBig \/ BigToSmall

TypeOK    == small \in 0..3 /\ big \in 0..5
NotSolved == big /= 4
==============================================================================
```

Three things in this text deserve attention. `/\` is "and", `\/` is "or", `==` defines a name. An
action must say what happens to *every* variable: `big' = big` says `big` is unchanged (TLA+ also has
`UNCHANGED big`). And `Next` is a disjunction: in each step, *one* of the actions happens, chosen
non-deterministically. Non-determinism is how a specification describes everything a system *might*
do: every message order, every crash, every client request.

The complete specification is a single temporal formula:
$$\mathit{Spec} \triangleq \mathit{Init} \land \Box[\mathit{Next}]_{\langle small, big\rangle}.$$
$\Box$ means "always", and $[\mathit{Next}]_v$ means "either a `Next` step, or a step that leaves $v$
unchanged". Such **stuttering steps** are always allowed. They make specifications composable: a
behaviour of the whole system, in which some *other* component takes a step, is a stuttering step of
this one. It also means a specification says nothing about progress until you add fairness, which we
do later.

To check $\mathit{Spec} \Rightarrow \Box \mathit{NotSolved}$ (NotSolved is an **invariant**), the TLC
model checker explores every reachable state breadth-first and reports the first state that breaks the
invariant, with the shortest behaviour leading to it. Here is the same algorithm in Python. States are
frozen dataclasses; `replace(s, big=...)` plays the role of primed variables, and unnamed fields stay
unchanged.

```python run
from collections import deque
from dataclasses import dataclass, replace

def model_check(init, next_fn, invariants):
    """BFS over reachable states. next_fn(s) yields (action name, successor).
    Returns (verdict, trace, number of distinct states)."""
    parent = {s: None for s in init}
    queue = deque(init)
    while queue:
        s = queue.popleft()
        for name, inv in invariants.items():
            if not inv(s):
                trace, cur = [], s
                while cur is not None:
                    p = parent[cur]
                    trace.append((p[1] if p else "Init", cur))
                    cur = p[0] if p else None
                return f"invariant {name} violated", trace[::-1], len(parent)
        for action, t in next_fn(s):
            if t not in parent:
                parent[t] = (s, action)
                queue.append(t)
    return "no invariant violated", None, len(parent)

@dataclass(frozen=True)
class Jugs:
    small: int
    big: int

def next_jugs(s):
    pour = min(s.small, 5 - s.big)            # small -> big
    back = min(s.big, 3 - s.small)            # big -> small
    yield "FillSmall", replace(s, small=3)
    yield "FillBig", replace(s, big=5)
    yield "EmptySmall", replace(s, small=0)
    yield "EmptyBig", replace(s, big=0)
    yield "SmallToBig", replace(s, small=s.small - pour, big=s.big + pour)
    yield "BigToSmall", replace(s, small=s.small + back, big=s.big - back)

verdict, trace, n = model_check([Jugs(0, 0)], next_jugs, {
    "TypeOK": lambda s: 0 <= s.small <= 3 and 0 <= s.big <= 5,
    "NotSolved": lambda s: s.big != 4,
})
print(f"{verdict} after exploring {n} states")
for action, s in trace:
    print(f"  {action:11} small={s.small} big={s.big}")
```

The "violation" is the solution: six steps, and because the search is breadth-first, no shorter
solution exists. Using an invariant violation to *find* a behaviour is a standard trick; you will use it
in the project to confirm that a model can actually elect a leader before trusting that it never
elects two.

:::theorem Invariance rule
If $\mathit{Init} \Rightarrow \mathit{Inv}$ and $\mathit{Inv} \land [\mathit{Next}]_v \Rightarrow
\mathit{Inv}'$, then $\mathit{Init} \land \Box[\mathit{Next}]_v \Rightarrow \Box \mathit{Inv}$.
:::

:::proof
Take a behaviour $s_0 s_1 \dots$ of the specification. $s_0$ satisfies $\mathit{Init}$, hence
$\mathit{Inv}$. If $s_i$ satisfies $\mathit{Inv}$, the step $(s_i, s_{i+1})$ satisfies
$[\mathit{Next}]_v$ (it is a `Next` step or stutters), so $s_{i+1}$ satisfies $\mathit{Inv}$. By
induction every state does. $\square$
:::

An invariant that satisfies the second premise on its own is **inductive**. Interesting invariants
usually are not (two-phase commit's consistency below is not), and a proof must strengthen them; that
is the job of the TLA+ proof system TLAPS and of the Hoare-logic loop invariants you wrote in
theory-481. A model checker sidesteps the question for finite models by visiting every reachable state.

## Safety: model-checking two-phase commit

Lamport's standard example specifies **transaction commit** twice: abstractly, as `TCommit`, where
resource managers (RMs) simply move between states with the rule that none commits if any aborts; and
concretely, as `TwoPhase`, the two-phase commit protocol with a transaction manager (TM) and messages.

```text
------------------------------- MODULE TwoPhase -------------------------------
CONSTANT RM                                   \* the set of resource managers
VARIABLES rmState, tmState, tmPrepared, msgs

Init == /\ rmState = [r \in RM |-> "working"]
        /\ tmState = "init"
        /\ tmPrepared = {}
        /\ msgs = {}

TMRcvPrepared(r) == /\ tmState = "init"
                    /\ [type |-> "Prepared", rm |-> r] \in msgs
                    /\ tmPrepared' = tmPrepared \cup {r}
                    /\ UNCHANGED <<rmState, tmState, msgs>>
TMCommit == /\ tmState = "init" /\ tmPrepared = RM
            /\ tmState' = "done" /\ msgs' = msgs \cup {[type |-> "Commit"]}
            /\ UNCHANGED <<rmState, tmPrepared>>
TMAbort  == /\ tmState = "init"
            /\ tmState' = "done" /\ msgs' = msgs \cup {[type |-> "Abort"]}
            /\ UNCHANGED <<rmState, tmPrepared>>
RMPrepare(r) == /\ rmState[r] = "working"
                /\ rmState' = [rmState EXCEPT ![r] = "prepared"]
                /\ msgs' = msgs \cup {[type |-> "Prepared", rm |-> r]}
                /\ UNCHANGED <<tmState, tmPrepared>>
RMChooseToAbort(r) == /\ rmState[r] = "working"
                      /\ rmState' = [rmState EXCEPT ![r] = "aborted"]
                      /\ UNCHANGED <<tmState, tmPrepared, msgs>>
RMRcvCommitMsg(r) == /\ [type |-> "Commit"] \in msgs
                     /\ rmState' = [rmState EXCEPT ![r] = "committed"]
                     /\ UNCHANGED <<tmState, tmPrepared, msgs>>
RMRcvAbortMsg(r) == /\ [type |-> "Abort"] \in msgs
                    /\ rmState' = [rmState EXCEPT ![r] = "aborted"]
                    /\ UNCHANGED <<tmState, tmPrepared, msgs>>

Next == \/ TMCommit \/ TMAbort
        \/ \E r \in RM : TMRcvPrepared(r) \/ RMPrepare(r) \/ RMChooseToAbort(r)
                         \/ RMRcvCommitMsg(r) \/ RMRcvAbortMsg(r)

TCConsistent == \A r1, r2 \in RM : ~ (rmState[r1] = "aborted" /\ rmState[r2] = "committed")
================================================================================
```

Notice the modelling choices that make this short. `msgs` is a *set* of messages that only grows:
a message, once sent, can be received any number of times, at any later moment, which models delay,
reordering and duplication in one stroke. Losing a message is the same as never receiving it. The
existential `\E r \in RM` makes every RM's actions available in every step. Translating line by line:

```python run
from collections import deque
from dataclasses import dataclass, replace

def model_check(init, next_fn, invariants):
    parent = {s: None for s in init}
    queue = deque(init)
    while queue:
        s = queue.popleft()
        for name, inv in invariants.items():
            if not inv(s):
                trace, cur = [], s
                while cur is not None:
                    p = parent[cur]
                    trace.append((p[1] if p else "Init", cur))
                    cur = p[0] if p else None
                return f"invariant {name} violated", trace[::-1], len(parent)
        for action, t in next_fn(s):
            if t not in parent:
                parent[t] = (s, action)
                queue.append(t)
    return "no invariant violated", None, len(parent)

RM = ("r1", "r2", "r3")

@dataclass(frozen=True)
class TP:
    rmState: tuple
    tmState: str
    tmPrepared: frozenset
    msgs: frozenset

def setrm(t, i, v):
    return t[:i] + (v,) + t[i + 1:]

def next_tp(s, buggy=False):
    for i, r in enumerate(RM):
        if s.tmState == "init" and ("Prepared", r) in s.msgs:
            yield f"TMRcvPrepared({r})", replace(s, tmPrepared=s.tmPrepared | {r})
        if s.rmState[i] == "working":
            yield f"RMPrepare({r})", replace(s, rmState=setrm(s.rmState, i, "prepared"),
                                             msgs=s.msgs | {("Prepared", r)})
            yield f"RMChooseToAbort({r})", replace(s, rmState=setrm(s.rmState, i, "aborted"))
        if ("Commit",) in s.msgs:
            yield f"RMRcvCommitMsg({r})", replace(s, rmState=setrm(s.rmState, i, "committed"))
        if ("Abort",) in s.msgs:
            yield f"RMRcvAbortMsg({r})", replace(s, rmState=setrm(s.rmState, i, "aborted"))
    all_prepared = s.tmPrepared == frozenset(RM)
    if buggy:                                   # "a majority prepared is good enough"
        all_prepared = len(s.tmPrepared) * 2 > len(RM)
    if s.tmState == "init" and all_prepared:
        yield "TMCommit", replace(s, tmState="done", msgs=s.msgs | {("Commit",)})
    if s.tmState == "init":
        yield "TMAbort", replace(s, tmState="done", msgs=s.msgs | {("Abort",)})

init = [TP(("working",) * 3, "init", frozenset(), frozenset())]
consistent = {"TCConsistent": lambda s: not ("aborted" in s.rmState and "committed" in s.rmState)}
for buggy in (False, True):
    verdict, trace, n = model_check(init, lambda s: next_tp(s, buggy), consistent)
    print(f"{'buggy' if buggy else 'correct'} 2PC: {verdict} ({n} distinct states)")
    for action, s in trace or []:
        print(f"    {action:20} rmState={s.rmState} tmState={s.tmState}")
```

The correct protocol has 288 reachable states with three RMs, all consistent (TLC reports the same
number). The "optimisation" of committing once a majority has prepared produces a seven-step
counterexample in which the third RM aborts on its own and the first one then receives *Commit*.

### Refinement: one specification implements another

`TCommit`, the abstract spec, has only `rmState`, with two actions per RM: `Prepare(r)` (working to
prepared) and `Decide(r)`, which commits if every RM is prepared or committed, and aborts if the RM is
working or prepared and nobody has committed. Two-phase commit **implements** `TCommit`: formally,
$$\mathit{TwoPhaseSpec} \Rightarrow \mathit{TCommitSpec},$$
where `TCommit`'s variable `rmState` is interpreted as `TwoPhase`'s `rmState`. Such an interpretation of
the high-level variables as functions of the low-level ones is a **refinement mapping** (Abadi and
Lamport, 1991). For safety it means: every step of the low-level spec, viewed through the mapping, is a
step of the high-level `Next` or a stuttering step. This is how you check that an optimised protocol
still does what the simple one did, and it is the strongest kind of correctness statement TLA+ makes.
You will write a refinement checker in the exercises.

## Liveness and fairness

Safety says nothing bad happens; **liveness** says something good eventually happens. TLA+ writes
"eventually $P$" as $\Diamond P$ and "$P$ leads to $Q$" as $P \leadsto Q \triangleq \Box(P \Rightarrow
\Diamond Q)$. Because $\Box[\mathit{Next}]_v$ allows stuttering for ever, no liveness property follows
from it alone; you must add **fairness**:

$$\mathrm{WF}_v(A) \triangleq \Diamond\Box\,\mathrm{ENABLED}\,\langle A\rangle_v \Rightarrow
\Box\Diamond\langle A\rangle_v \qquad
\mathrm{SF}_v(A) \triangleq \Box\Diamond\,\mathrm{ENABLED}\,\langle A\rangle_v \Rightarrow
\Box\Diamond\langle A\rangle_v$$

**Weak fairness** says: if action $A$ becomes enabled and *stays* enabled, it eventually happens.
**Strong fairness** says: if it is enabled *infinitely often* (perhaps flickering), it eventually happens.
($\langle A \rangle_v$ is an $A$ step that changes $v$.) A typical complete specification is
$$\mathit{Spec} \triangleq \mathit{Init} \land \Box[\mathit{Next}]_v \land \mathrm{WF}_v(\mathit{Next}).$$

For a finite state graph and $\mathrm{WF}_v(\mathit{Next})$, the property $\Diamond \mathit{Goal}$ fails
exactly when there is a reachable behaviour that avoids $\mathit{Goal}$ for ever. Such a behaviour must
end in one of two shapes:

* a **deadlock**: a state with no non-stuttering successor, where stuttering for ever is fair because
  `Next` is not enabled; or
* a **lasso**: a path to a cycle all of whose states violate $\mathit{Goal}$.

(With fairness on individual actions, the cycle must also be fair to each of them; TLC handles that by
analysing strongly connected components. With fairness on `Next` as a whole, any cycle is fair.) Here is
the check for "eventually the TM is done and every RM has decided", for two-phase commit and for a
version where the TM never aborts:

```python run
from collections import deque
from dataclasses import dataclass, replace

RM = ("r1", "r2", "r3")

@dataclass(frozen=True)
class TP:
    rmState: tuple
    tmState: str
    tmPrepared: frozenset
    msgs: frozenset

def setrm(t, i, v):
    return t[:i] + (v,) + t[i + 1:]

def next_tp(s, tm_can_abort=True):
    for i, r in enumerate(RM):
        if s.tmState == "init" and ("Prepared", r) in s.msgs:
            yield f"TMRcvPrepared({r})", replace(s, tmPrepared=s.tmPrepared | {r})
        if s.rmState[i] == "working":
            yield f"RMPrepare({r})", replace(s, rmState=setrm(s.rmState, i, "prepared"),
                                             msgs=s.msgs | {("Prepared", r)})
            yield f"RMChooseToAbort({r})", replace(s, rmState=setrm(s.rmState, i, "aborted"))
        if ("Commit",) in s.msgs:
            yield f"RMRcvCommitMsg({r})", replace(s, rmState=setrm(s.rmState, i, "committed"))
        if ("Abort",) in s.msgs:
            yield f"RMRcvAbortMsg({r})", replace(s, rmState=setrm(s.rmState, i, "aborted"))
    if s.tmState == "init" and s.tmPrepared == frozenset(RM):
        yield "TMCommit", replace(s, tmState="done", msgs=s.msgs | {("Commit",)})
    if s.tmState == "init" and tm_can_abort:
        yield "TMAbort", replace(s, tmState="done", msgs=s.msgs | {("Abort",)})

def find_nonprogress(init, next_fn, goal):
    """Under WF(Next): a reachable deadlock or cycle that never satisfies goal, or None."""
    parent = {s: None for s in init if not goal(s)}
    queue, graph = deque(parent), {}
    def path_to(s):
        out = []
        while s is not None:
            out.append(s)
            s = parent[s]
        return out[::-1]
    while queue:
        s = queue.popleft()
        succ = [t for _, t in next_fn(s) if t != s]          # ignore stuttering steps
        if not succ:
            return "deadlock", path_to(s)
        graph[s] = [t for t in succ if not goal(t)]
        for t in graph[s]:
            if t not in parent:
                parent[t] = s
                queue.append(t)
    colour = {}
    for root in graph:                                       # depth-first cycle search
        if root in colour:
            continue
        colour[root], stack, onpath = 1, [(root, iter(graph[root]))], [root]
        while stack:
            s, it = stack[-1]
            t = next(it, None)
            if t is None:
                colour[s] = 2; stack.pop(); onpath.pop()
            elif colour.get(t) == 1:
                return "cycle", onpath[onpath.index(t):] + [t]
            elif t not in colour:
                colour[t] = 1; stack.append((t, iter(graph[t]))); onpath.append(t)
    return None

goal = lambda s: s.tmState == "done" and all(x in ("committed", "aborted") for x in s.rmState)
init = [TP(("working",) * 3, "init", frozenset(), frozenset())]
print("2PC:", find_nonprogress(init, next_tp, goal))
res = find_nonprogress(init, lambda s: next_tp(s, tm_can_abort=False), goal)
print("2PC where the TM never aborts:", res[0])
for s in res[1]:
    print(f"    rmState={s.rmState} tmState={s.tmState} tmPrepared={sorted(s.tmPrepared)}")
```

Without `TMAbort`, an RM that aborts on its own leaves the TM waiting for a *Prepared* message that
never comes: a deadlock in which the goal is never reached. (The shortest deadlock the search finds has
all three RMs abort; one is enough, but then the others first prepare.) Liveness bugs like this one (a missing
timeout, a retry that can loop) are exactly what testing misses, because a test that hangs just looks
slow.

## Paxos and its variants under the model checker

Lamport's specification of single-decree Paxos (in the TLA+ examples collection that comes with the
tools) keeps, for each acceptor $a$, the highest ballot it has joined (`maxBal`), the highest ballot in
which it voted (`maxVBal`) and that vote's value (`maxVal`), plus a growing set of messages. Its
actions are the phases you met in dist-301: `Phase1a(b)`, `Phase1b(a)`, `Phase2a(b, v)` (a leader that
heard 1b messages from a **phase-1 quorum** proposes the value of the highest-ballot vote reported, or
any value if none), `Phase2b(a)`, and a value is **chosen** when a **phase-2 quorum** has voted for it
in the same ballot. The safety property is that at most one value is chosen.

Classic Paxos uses majorities for both phases. Heidi Howard, Dahlia Malkhi and Alexander Spiegelman
observed in 2016 that this is more than necessary: **Flexible Paxos** is safe as long as *every phase-1
quorum intersects every phase-2 quorum*; phase-2 quorums need not intersect each other. With $n$
acceptors and quorums defined by size, that is $|Q_1| + |Q_2| > n$. A cluster of 4 can then commit
with only 2 votes (fast steady state) at the cost of needing 3 for leader changes.

:::example Checking Flexible Paxos instead of trusting it
**Problem.** Confirm by exhaustive model checking that single-decree Paxos chooses at most one value
with classic majorities ($n = 3$, $|Q_1| = |Q_2| = 2$) and with flexible quorums ($n = 4$, $|Q_1| = 3$,
$|Q_2| = 2$), and find the bug when the quorums do not intersect ($n = 4$, $|Q_1| = |Q_2| = 2$).

**Plan.** Translate Lamport's specification into a successor function parameterised by the quorum
sizes, bound it to two ballots and two values, send all 1a messages at the start (they carry no
information), and run the breadth-first checker with the invariant "at most one value chosen".

**Solution.**

```python run
from collections import deque
from itertools import combinations

def paxos(n, q1, q2, ballots=(0, 1), values=("a", "b")):
    A = range(n)
    Q1 = [frozenset(c) for c in combinations(A, q1)]
    Q2 = [frozenset(c) for c in combinations(A, q2)]
    # state: (maxBal, maxVBal, maxVal, msgs); all 1a messages are sent at the start
    init = (tuple([-1] * n), tuple([-1] * n), tuple([None] * n), frozenset())
    def nxt(s):
        maxBal, maxVBal, maxVal, msgs = s
        for a in A:                                          # Phase1b(a): join ballot b
            for b in ballots:
                if b > maxBal[a]:
                    mb = maxBal[:a] + (b,) + maxBal[a + 1:]
                    yield f"Phase1b(a{a}, b{b})", (mb, maxVBal, maxVal,
                                                   msgs | {("1b", a, b, maxVBal[a], maxVal[a])})
        for b in ballots:                                    # Phase2a(b, v): propose once per ballot
            if any(m[0] == "2a" and m[1] == b for m in msgs):
                continue
            for Q in Q1:
                ones = [m for m in msgs if m[0] == "1b" and m[2] == b and m[1] in Q]
                if len(ones) < len(Q):
                    continue
                best = max(ones, key=lambda m: m[3])
                for v in (values if best[3] == -1 else (best[4],)):
                    yield f"Phase2a(b{b}, {v}) with Q1={sorted(Q)}", (maxBal, maxVBal, maxVal,
                                                                       msgs | {("2a", b, v)})
        for m in msgs:                                       # Phase2b(a): vote
            if m[0] == "2a":
                _, b, v = m
                for a in A:
                    if b >= maxBal[a] and ("2b", a, b, v) not in msgs:
                        mb = maxBal[:a] + (b,) + maxBal[a + 1:]
                        mvb = maxVBal[:a] + (b,) + maxVBal[a + 1:]
                        mv = maxVal[:a] + (v,) + maxVal[a + 1:]
                        yield f"Phase2b(a{a}, b{b}, {v})", (mb, mvb, mv, msgs | {("2b", a, b, v)})
    def chosen(s):
        return {v for b in ballots for v in values for Q in Q2
                if all(("2b", a, b, v) in s[3] for a in Q)}
    return init, nxt, chosen

def check(init, nxt, inv):
    parent, queue = {init: None}, deque([init])
    while queue:
        s = queue.popleft()
        if not inv(s):
            trace = []
            while parent[s] is not None:
                s, action = parent[s]
                trace.append(action)
            return trace[::-1], len(parent)
        for action, t in nxt(s):
            if t not in parent:
                parent[t] = (s, action)
                queue.append(t)
    return None, len(parent)

for n, q1, q2, name in ((3, 2, 2, "classic majorities"), (4, 3, 2, "Flexible Paxos"),
                        (4, 2, 2, "quorums too small")):
    init, nxt, chosen = paxos(n, q1, q2)
    trace, states = check(init, nxt, lambda s: len(chosen(s)) <= 1)
    print(f"n={n}, |Q1|={q1}, |Q2|={q2} ({name}): {states} states, "
          f"{'TWO VALUES CHOSEN' if trace else 'safe'}")
    for action in trace or []:
        print("     ", action)
```

**Check.** Classic and flexible quorums are safe in every reachable state; with $|Q_1| + |Q_2| = n$
the checker prints a trace in which value a is chosen in ballot 0 by acceptors $\{2, 3\}$ while ballot
1's leader, having heard only from $\{0, 1\}$, never learns about it and gets value b chosen too.
Notice the scale: tens of thousands of states for four acceptors and two ballots. Real models of Paxos
variants such as Fast Paxos, EPaxos or Raft's reconfiguration run TLC on millions of states, and the art
is choosing the smallest model that still contains the bug.
:::

:::example Is chain replication linearizable, and what if we read from any replica?
**Problem.** In **chain replication** (van Renesse and Schneider, 2004), servers form a chain
head $\to \dots \to$ tail. Writes enter at the head and are forwarded down the chain; the tail
acknowledges a write once it has applied it. Reads are served by the tail. Check that the reads and
writes clients can observe are always linearizable, and check a tempting optimisation: serving reads
from any replica to spread the load.

**Plan.** Model a three-node chain, one client writing 1 to a register initially 0, and another client
doing two reads one after the other. Explore every interleaving of the protocol's steps, record each
client-visible history (operation, value, invocation time, response time), and test each history for
linearizability by search, as in dist-301 lesson 6.

**Solution.**

1. Events: the write's invocation (the head applies it), each forwarding step, the tail's
   acknowledgement (write response), a read's invocation, the read executing at a replica, the read's
   response. A global counter provides times.
2. Depth-first search over all interleavings collects the complete histories.
3. A history is linearizable if some order of its operations respects real time (an operation that
   responded before another was invoked comes first) and register semantics.

```python run
from itertools import permutations

def chain_histories(read_any):
    histories = set()
    def dfs(vals, fwd, w, r, nreads, t, hist):
        moved = False
        if w == "idle":                                    # write(1) invoked: head applies it
            moved = True
            dfs((1,) + vals[1:], 1, ("pending", t), r, nreads, t + 1, hist)
        if fwd is not None and fwd < 3:                    # forward one hop down the chain
            moved = True
            v = list(vals); v[fwd] = 1
            dfs(tuple(v), fwd + 1, w, r, nreads, t + 1, hist)
        if fwd == 3 and isinstance(w, tuple):              # tail has it: acknowledge
            moved = True
            dfs(vals, fwd, "done", r, nreads, t + 1, hist + (("write", 1, w[1], t),))
        if r is None and nreads < 2:                       # invoke the next read
            moved = True
            dfs(vals, fwd, w, ("inv", t, None), nreads, t + 1, hist)
        if r is not None and r[2] is None:                 # execute the read at a replica
            for node in (range(3) if read_any else (2,)):
                moved = True
                dfs(vals, fwd, w, ("inv", r[1], vals[node]), nreads, t + 1, hist)
        if r is not None and r[2] is not None:             # read responds
            moved = True
            dfs(vals, fwd, w, None, nreads + 1, t + 1, hist + (("read", r[2], r[1], t),))
        if not moved:
            histories.add(hist)
    dfs((0, 0, 0), None, "idle", None, 0, 0, ())
    return histories

def linearizable(hist, initial=0):
    for order in permutations(hist):
        if any(b[3] < a[2] for i, a in enumerate(order) for b in order[i + 1:]):
            continue                                       # violates real-time order
        val, ok = initial, True
        for kind, v, _, _ in order:
            if kind == "write":
                val = v
            elif v != val:
                ok = False
                break
        if ok:
            return True
    return False

for read_any in (False, True):
    hs = chain_histories(read_any)
    bad = sorted(h for h in hs if not linearizable(h))
    print(f"reads from {'any replica' if read_any else 'the tail'}: {len(hs)} histories, "
          f"{len(bad)} not linearizable")
    if bad:
        print("   e.g.", bad[0])
```

**Check.** Every history of the real protocol is linearizable: the tail is the only place a read can
happen, and the tail has a write exactly when the write is complete or about to be acknowledged. With
reads at any replica, 23 histories break: the client reads 1 at the head (the write is in progress, so
that is fine), and then its *next* read, at the tail, returns 0, the "new then old" inversion. Making
reads at any node safe needs extra machinery: CRAQ (Terrace and Freedman, 2009) marks versions *dirty*
until the tail acknowledges them and asks the tail about dirty ones.
:::

## From a toy checker to TLC

Our Python checker is TLC's core algorithm; the real tool adds a great deal.

* **PlusCal.** Many engineers write algorithms in **PlusCal**, a pseudocode-like language that
  translates into TLA+. Labels mark the atomic steps:

```text
(* --algorithm counter
variables x = 0;
process worker \in 1..2
variables tmp = 0;
begin
  Read:  tmp := x;
  Write: x := tmp + 1;
end process;
end algorithm; *)
```

  Checking the property "when both workers finish, `x = 2`" finds the lost update at once: both `Read`
  steps happen before either `Write`.
* **Model values and configuration.** A TLC model fixes constants (`RM <- {r1, r2, r3}`), lists
  invariants and properties, and can declare a **symmetry set** (permutations of RMs give equivalent
  states, so TLC explores one per class), a **state constraint** (for example "terms at most 3") to cut
  an infinite model down to a finite one, and a **view** that hides variables such as history logs from
  state comparison.
* **Bounded but adversarial.** Small models find most bugs (the "small scope hypothesis" that Daniel
  Jackson formulated for the Alloy tool): three servers, two values, terms up to 3. Bugs that need a
  bigger model are rarer, but the AWS report describes one that needed dozens of steps, so let TLC run
  overnight on larger configurations too.
* **Other tools.** **Apalache** checks TLA+ symbolically with an SMT solver (theory-481, lesson 3),
  handling some unbounded parameters; **TLAPS** checks hand-written proofs, which is the only way to
  cover every size of system. Raft's TLA+ specification by Diego Ongaro and Paxos's by Lamport are
  public and are the best models to imitate.

:::warning Common mistakes
1. **Forgetting a variable in an action.** In TLA+ an action that does not mention `x'` allows `x` to
   take *any* value; TLC usually reports this as an error, but in a proof it silently weakens the spec.
   Always end actions with `UNCHANGED` for the rest.
2. **Checking only invariants.** A protocol that never does anything satisfies every safety property.
   Add a liveness property, or at least a "reachability" invariant such as `~Committed` that you
   *expect* to be violated, to confirm the model can make progress.
3. **Fairness that is too strong.** Writing $\mathrm{WF}$ or $\mathrm{SF}$ on actions the real system
   cannot guarantee (message delivery over a lossy network) proves liveness of a system you do not
   have.
4. **Unbounded state.** Message sets, terms and logs grow without limit; without a state constraint TLC
   runs for ever. Bound them deliberately, and remember that bugs beyond the bound are not checked.
5. **Modelling too much.** Encoding byte formats, retries of every RPC and real timeouts explodes the
   state space. Model the *algorithm*: a message set for the network, non-determinism for timing.
6. **Confusing the spec with the code.** A checked spec shows the design is right. The code can still
   differ; trace validation (checking implementation logs against the spec) and refinement close the
   gap.
:::

:::quiz Quick check
- q: "In TLA+, what does the formula Init /\\ [][Next]_vars allow at each step?"
  options: ["A Next step or a step that leaves vars unchanged", "Only Next steps", "Any step at all", "Only steps that change every variable"]
  answer: A
  solution: |
    1. [Next]_vars is defined as Next \/ (vars' = vars).
    2. So each step is either an action of the system or a stuttering step, which is what makes specifications composable.
    3. B forgets stuttering; C ignores Next entirely; D is unrelated.
- q: "Why does the model checker report the DieHard solution as an invariant violation?"
  options: ["Because NotSolved == big /= 4 is false in the state where big = 4, which is reachable", "Because the jugs overflow", "Because TypeOK fails", "Because Next deadlocks"]
  answer: A
  solution: |
    1. Asking TLC to check that big /= 4 always holds makes it search for a reachable state where big = 4.
    2. The counterexample trace is therefore a solution, and breadth-first search makes it a shortest one.
    3. B and C would be modelling errors; D does not happen because filling and emptying are always enabled.
- q: "Which conditions make Flexible Paxos safe with n acceptors and quorums defined by size? Select all that apply."
  type: multi
  options: ["|Q1| + |Q2| > n", "Every phase-1 quorum intersects every phase-2 quorum", "|Q2| > n / 2", "|Q1| = |Q2|"]
  answer: [A, B]
  solution: |
    1. Safety needs each new leader's phase-1 quorum to meet every phase-2 quorum that might have chosen a value. For size-based quorums that is exactly |Q1| + |Q2| > n, so A and B say the same thing.
    2. C is not required: with n = 4, |Q1| = 3, |Q2| = 2 is safe, as the checker showed.
    3. D is not required either.
- q: "Under weak fairness of Next, which reachable structures show that the property <>Goal can fail?"
  type: multi
  options: ["A state where Next is disabled and Goal is false", "A cycle of states all violating Goal", "A single state violating Goal that has a successor", "A path that reaches Goal after many steps"]
  answer: [A, B]
  solution: |
    1. A: in a deadlock, stuttering for ever is fair because Next is not enabled, so Goal is never reached.
    2. B: a behaviour can go around the cycle for ever, taking Next steps, so it is fair and never reaches Goal.
    3. C alone proves nothing: fairness forces a step, which may lead to Goal. D satisfies the property.
:::

## Exercises

:::exercise [easy] Generalised jugs
Write `next_jugs(state, caps)` for any number of jugs. `state` is a tuple of current amounts and `caps`
a tuple of capacities. Yield `(action, new_state)` for: filling jug `i` (`"Fill(i)"`), emptying jug `i`
(`"Empty(i)"`), and pouring from jug `i` into jug `j != i` (`"Pour(i,j)"`) as much as fits. The tests run a
BFS to find shortest solutions.

```python starter
def next_jugs(state, caps):
    pass
```

```python tests
from collections import deque
def shortest(caps, target):
    start = tuple(0 for _ in caps)
    dist, q = {start: 0}, deque([start])
    while q:
        s = q.popleft()
        if target in s:
            return dist[s]
        for _, t in next_jugs(s, caps):
            if t not in dist:
                dist[t] = dist[s] + 1
                q.append(t)
    return None
assert shortest((3, 5), 4) == 6
assert shortest((2, 4), 3) is None, "only even amounts are reachable"
assert shortest((3, 5, 8), 4) is not None and shortest((3, 5, 8), 4) <= 6
acts = dict(next_jugs((3, 1), (3, 5)))
assert acts["Pour(0,1)"] == (0, 4) and acts["Empty(1)"] == (3, 0) and acts["Fill(1)"] == (3, 5)
```

:::solution
```python
def next_jugs(state, caps):
    n = len(state)
    for i in range(n):
        yield f"Fill({i})", state[:i] + (caps[i],) + state[i + 1:]
        yield f"Empty({i})", state[:i] + (0,) + state[i + 1:]
        for j in range(n):
            if i != j:
                amt = min(state[i], caps[j] - state[j])
                s = list(state)
                s[i] -= amt
                s[j] += amt
                yield f"Pour({i},{j})", tuple(s)
```
Each disjunct of TLA+'s `Next` becomes one `yield`; parameters such as `i` and `j` play the role of
`\E i \in Jugs`. Every reachable amount is a multiple of the greatest common divisor of the capacities,
which is why 3 cannot be measured with jugs of 2 and 4: the model checker proves this by exhausting
the 9 reachable states.
:::
:::

:::exercise [easy] Is this a behaviour of the spec?
Write `is_behaviour(states, init_pred, next_fn)` that returns `True` if the finite sequence `states`
starts in a state satisfying `init_pred` and every step is either a `Next` step (the next state is among
`next_fn(s)`'s successors) or a stuttering step (the state does not change). Otherwise return the index
of the first bad step (`0` if the first state is not initial).

```python starter
def is_behaviour(states, init_pred, next_fn):
    pass
```

```python tests
def nxt(s):                       # a counter that may increase by 1 or 2, up to 5
    for d in (1, 2):
        if s + d <= 5:
            yield (f"Add{d}", s + d)
init = lambda s: s == 0
assert is_behaviour([0, 1, 1, 3, 3, 3, 5], init, nxt) is True
assert is_behaviour([0, 3], init, nxt) == 1
assert is_behaviour([1, 2], init, nxt) == 0
assert is_behaviour([0], init, nxt) is True
assert is_behaviour([0, 2, 4, 5, 4], init, nxt) == 4
```

:::solution
```python
def is_behaviour(states, init_pred, next_fn):
    if not init_pred(states[0]):
        return 0
    for i in range(1, len(states)):
        s, t = states[i - 1], states[i]
        if t != s and t not in {u for _, u in next_fn(s)}:
            return i
    return True
```
Stuttering steps are always allowed by $\Box[\mathit{Next}]_v$, which is why `1, 1` and `3, 3, 3` pass.
This function is the core of **trace validation**: logging an implementation's states and checking the
log against the specification, a cheap way to connect code to a checked design.
:::
:::

:::exercise [medium] A model checker with shortest traces
Write `check(init, next_fn, invariants)` where `init` is a list of initial states, `next_fn(s)` yields
`(action, t)` pairs and `invariants` maps names to predicates. Return `("ok", count)` with the number
of distinct reachable states, or `("violation", name, trace)` where `trace` is the list of
`(action, state)` pairs of a **shortest** behaviour to a violating state, starting with `("Init",
initial_state)`. Check invariants in the order given by the dict.

```python starter
def check(init, next_fn, invariants):
    pass
```

```python tests
def jugs(s):
    small, big = s
    p, q = min(small, 5 - big), min(big, 3 - small)
    yield "FillSmall", (3, big)
    yield "FillBig", (small, 5)
    yield "EmptySmall", (0, big)
    yield "EmptyBig", (small, 0)
    yield "SmallToBig", (small - p, big + p)
    yield "BigToSmall", (small + q, big - q)
r = check([(0, 0)], jugs, {"NotSolved": lambda s: s[1] != 4})
assert r[0] == "violation" and r[1] == "NotSolved"
assert len(r[2]) == 7 and r[2][0] == ("Init", (0, 0)) and r[2][-1][1][1] == 4
assert check([(0, 0)], jugs, {"TypeOK": lambda s: 0 <= s[0] <= 3 and 0 <= s[1] <= 5}) == ("ok", 16)
r2 = check([0], lambda s: [("Inc", (s + 1) % 4)], {"Small": lambda s: s < 3})
assert r2 == ("violation", "Small", [("Init", 0), ("Inc", 1), ("Inc", 2), ("Inc", 3)])
r3 = check([5, 0], lambda s: [], {"Pos": lambda s: s > 0})
assert r3 == ("violation", "Pos", [("Init", 0)])
```

:::hint
Use a `deque` for breadth-first order and a dict `parent` mapping each discovered state to `(previous
state, action)`, with `None` for initial states. Check invariants when a state is dequeued, or when it is
discovered; either gives a shortest trace, as long as all initial states go into the queue first.
:::

:::solution
```python
from collections import deque

def check(init, next_fn, invariants):
    parent = {}
    queue = deque()
    for s in init:
        if s not in parent:
            parent[s] = None
            queue.append(s)
    while queue:
        s = queue.popleft()
        for name, inv in invariants.items():
            if not inv(s):
                trace, cur = [], s
                while parent[cur] is not None:
                    prev, action = parent[cur]
                    trace.append((action, cur))
                    cur = prev
                trace.append(("Init", cur))
                return ("violation", name, trace[::-1])
        for action, t in next_fn(s):
            if t not in parent:
                parent[t] = (s, action)
                queue.append(t)
    return ("ok", len(parent))
```
Breadth-first search visits states in order of their distance from the initial states, so the first
violating state dequeued has a shortest behaviour leading to it, and the parent pointers rebuild that
behaviour. Short counterexamples matter: a 7-step trace is readable; a 70-step depth-first trace of the
same bug is not.
:::
:::

:::exercise [medium] Quorum systems for Flexible Paxos
Write `fpaxos_safe(n, q1, q2)` returning `True` iff every size-`q1` subset of `n` acceptors intersects
every size-`q2` subset, computed by checking the subsets (not by the formula), and
`fastest_safe(n)` returning, among the pairs `(q1, q2)` with `1 <= q1, q2 <= n` that are safe, the one
with the smallest `q2`, breaking ties by the smallest `q1`. The tests also run a Paxos model checker on
your choice.

```python starter
from itertools import combinations

def fpaxos_safe(n, q1, q2):
    pass

def fastest_safe(n):
    pass
```

```python tests
from collections import deque
from itertools import combinations
assert fpaxos_safe(3, 2, 2) and fpaxos_safe(4, 3, 2) and not fpaxos_safe(4, 2, 2)
assert fpaxos_safe(5, 5, 1) and not fpaxos_safe(5, 4, 1)
assert fastest_safe(4) == (4, 1) and fastest_safe(1) == (1, 1)
def paxos_ok(n, q1, q2):
    A = range(n)
    Q1 = [frozenset(c) for c in combinations(A, q1)]
    Q2 = [frozenset(c) for c in combinations(A, q2)]
    init = (tuple([-1] * n), tuple([-1] * n), tuple([None] * n), frozenset())
    def nxt(s):
        mB, mVB, mV, msgs = s
        for a in A:
            for b in (0, 1):
                if b > mB[a]:
                    yield (mB[:a] + (b,) + mB[a+1:], mVB, mV, msgs | {("1b", a, b, mVB[a], mV[a])})
        for b in (0, 1):
            if any(m[0] == "2a" and m[1] == b for m in msgs):
                continue
            for Q in Q1:
                ones = [m for m in msgs if m[0] == "1b" and m[2] == b and m[1] in Q]
                if len(ones) == len(Q):
                    best = max(ones, key=lambda m: m[3])
                    for v in (("x", "y") if best[3] == -1 else (best[4],)):
                        yield (mB, mVB, mV, msgs | {("2a", b, v)})
        for m in msgs:
            if m[0] == "2a":
                for a in A:
                    if m[1] >= mB[a] and ("2b", a, m[1], m[2]) not in msgs:
                        yield (mB[:a] + (m[1],) + mB[a+1:], mVB[:a] + (m[1],) + mVB[a+1:],
                               mV[:a] + (m[2],) + mV[a+1:], msgs | {("2b", a, m[1], m[2])})
    seen, q = {init}, deque([init])
    while q:
        s = q.popleft()
        chosen = {v for b in (0, 1) for v in "xy" for Q in Q2 if all(("2b", a, b, v) in s[3] for a in Q)}
        if len(chosen) > 1:
            return False
        for t in nxt(s):
            if t not in seen:
                seen.add(t)
                q.append(t)
    return True
assert paxos_ok(3, *fastest_safe(3)), "your choice must be safe in the model"
assert not paxos_ok(3, 2, 1), "and the checker catches an unsafe choice"
```

:::hint
`fpaxos_safe`: loop over `combinations(range(n), q1)` and `combinations(range(n), q2)` and test
`set(a) & set(b)`. For `fastest_safe`, loop `q2` from 1 upwards and `q1` from 1 upwards and return the
first safe pair.
:::

:::solution
```python
from itertools import combinations

def fpaxos_safe(n, q1, q2):
    for a in combinations(range(n), q1):
        for b in combinations(range(n), q2):
            if not set(a) & set(b):
                return False
    return True

def fastest_safe(n):
    for q2 in range(1, n + 1):
        for q1 in range(1, n + 1):
            if fpaxos_safe(n, q1, q2):
                return (q1, q2)
```
The fastest steady state, `q2 = 1`, forces `q1 = n`: a single vote can commit, but a new leader must hear
from *every* acceptor, so one crash blocks leader changes. Flexible Paxos makes this trade-off explicit;
real deployments pick something in between, such as 3 and 2 out of 4. Checking intersections by
enumeration rather than by the formula matters once quorums are not defined by size (grids, weighted
votes), where the same code still works.
:::
:::

:::exercise [hard] Find a liveness violation
Write `nonprogress(init, next_fn, goal)` that, assuming weak fairness of `Next`, returns `None` if every
behaviour eventually reaches a state satisfying `goal`, and otherwise a witness: `("deadlock", path)`
where `path` is a list of states from an initial state to a non-goal state with no non-stuttering
successor, or `("cycle", states)` where `states` is a list of non-goal states forming a cycle (first and
last equal) that is reachable through non-goal states. Successors equal to the current state are
stuttering and must be ignored. Only explore through non-goal states.

```python starter
def nonprogress(init, next_fn, goal):
    pass
```

```python tests
g = {0: [1], 1: [2, 3], 2: [1], 3: []}
nx = lambda s: [("a", t) for t in g[s]]
r = nonprogress([0], nx, lambda s: s == 3)
assert r[0] == "cycle" and r[1][0] == r[1][-1] and set(r[1]) == {1, 2}
assert nonprogress([0], nx, lambda s: s in (1, 3)) is None
g2 = {0: [1, 0], 1: [2], 2: [2]}
r2 = nonprogress([0], lambda s: [("a", t) for t in g2[s]], lambda s: s == 9)
assert r2 == ("deadlock", [0, 1, 2]), r2
assert nonprogress([0], lambda s: [("a", t) for t in g2[s]], lambda s: s == 2) is None, "self-loops are stuttering"
# two-phase commit where the TM never aborts
RM = range(2)
def tp(s):
    rm, tm, prep, msgs = s
    for r in RM:
        if tm == "init" and ("P", r) in msgs:
            yield "rcv", (rm, tm, prep | {r}, msgs)
        if rm[r] == "w":
            yield "prep", (rm[:r] + ("p",) + rm[r+1:], tm, prep, msgs | {("P", r)})
            yield "abort", (rm[:r] + ("a",) + rm[r+1:], tm, prep, msgs)
        if "C" in msgs:
            yield "c", (rm[:r] + ("c",) + rm[r+1:], tm, prep, msgs)
    if tm == "init" and prep == frozenset(RM):
        yield "commit", (rm, "done", prep, msgs | {"C"})
goal = lambda s: s[1] == "done" and all(x in "ca" for x in s[0])
w = nonprogress([(("w", "w"), "init", frozenset(), frozenset())], tp, goal)
assert w[0] == "deadlock" and "a" in w[1][-1][0]
```

:::hint
Phase 1: BFS from the non-goal initial states, recording parents; ignore successors equal to the
state; if a state has no other successors it is a deadlock (rebuild the path). Keep a graph of edges
between non-goal states. Phase 2: depth-first search with three colours (unvisited, on the current
path, finished); meeting an "on path" state closes a cycle.
:::

:::solution
```python
from collections import deque

def nonprogress(init, next_fn, goal):
    parent = {}
    for s in init:
        if not goal(s) and s not in parent:
            parent[s] = None
    queue, graph = deque(parent), {}
    while queue:
        s = queue.popleft()
        succ = [t for _, t in next_fn(s) if t != s]
        if not succ:
            path = []
            while s is not None:
                path.append(s)
                s = parent[s]
            return ("deadlock", path[::-1])
        graph[s] = [t for t in succ if not goal(t)]
        for t in graph[s]:
            if t not in parent:
                parent[t] = s
                queue.append(t)
    colour = {}
    for root in graph:
        if root in colour:
            continue
        colour[root] = 1
        stack, onpath = [(root, iter(graph[root]))], [root]
        while stack:
            s, it = stack[-1]
            t = next(it, None)
            if t is None:
                colour[s] = 2
                stack.pop()
                onpath.pop()
            elif colour.get(t) == 1:
                return ("cycle", onpath[onpath.index(t):] + [t])
            elif t not in colour:
                colour[t] = 1
                stack.append((t, iter(graph[t])))
                onpath.append(t)
    return None
```
Under weak fairness of `Next`, a behaviour may stutter for ever only where `Next` is disabled, which is
why deadlocks count; elsewhere it must keep moving, and in a finite graph a path that never reaches the
goal must eventually repeat a non-goal state: a cycle. TLC's liveness checker generalises this to
fairness on individual actions by looking for strongly connected components in which every action
that is continuously enabled is also taken.
:::
:::

:::exercise [hard] Check a refinement mapping
Write `refines(low_init, low_next, mapping, high_init_pred, high_next)`. Explore every reachable state of
the low-level spec. Check that `mapping` sends every low initial state to a state satisfying
`high_init_pred`, and every low step `(s, t)` to either a stuttering step (`mapping(s) == mapping(t)`) or
a high step (`mapping(t)` is among `high_next(mapping(s))`'s successors). Return `None` if so; otherwise
return the first failing `(s, t)` pair found in breadth-first order (or `(s, None)` for a bad initial
state). The tests check that two-phase commit refines `TCommit` and that a buggy version does not.

```python starter
def refines(low_init, low_next, mapping, high_init_pred, high_next):
    pass
```

```python tests
RM = range(3)
def tcommit_next(rm):
    for r in RM:
        if rm[r] == "working":
            yield "Prepare", rm[:r] + ("prepared",) + rm[r+1:]
        if rm[r] == "prepared" and all(x in ("prepared", "committed") for x in rm):
            yield "Commit", rm[:r] + ("committed",) + rm[r+1:]
        if rm[r] in ("working", "prepared") and "committed" not in rm:
            yield "Abort", rm[:r] + ("aborted",) + rm[r+1:]
def tp_next(s, buggy=False):
    rm, tm, prep, msgs = s
    for r in RM:
        if tm == "init" and ("P", r) in msgs:
            yield "rcv", (rm, tm, prep | {r}, msgs)
        if rm[r] == "working":
            yield "prep", (rm[:r] + ("prepared",) + rm[r+1:], tm, prep, msgs | {("P", r)})
            yield "abort", (rm[:r] + ("aborted",) + rm[r+1:], tm, prep, msgs)
        if "C" in msgs:
            yield "c", (rm[:r] + ("committed",) + rm[r+1:], tm, prep, msgs)
        if "A" in msgs:
            yield "a", (rm[:r] + ("aborted",) + rm[r+1:], tm, prep, msgs)
    if tm == "init" and (prep == frozenset(RM) or (buggy and len(prep) >= 2)):
        yield "commit", (rm, "done", prep, msgs | {"C"})
    if tm == "init":
        yield "abortTM", (rm, "done", prep, msgs | {"A"})
init = [(("working",) * 3, "init", frozenset(), frozenset())]
hinit = lambda rm: rm == ("working",) * 3
assert refines(init, tp_next, lambda s: s[0], hinit, tcommit_next) is None
bad = refines(init, lambda s: tp_next(s, True), lambda s: s[0], hinit, tcommit_next)
assert bad is not None and bad[1] is not None
assert "committed" in bad[1][0] and "committed" not in bad[0][0]
assert refines([(("prepared",) * 3, "init", frozenset(), frozenset())], tp_next,
               lambda s: s[0], hinit, tcommit_next) == ((("prepared",) * 3, "init", frozenset(), frozenset()), None)
```

:::hint
It is a breadth-first search like the model checker, but the "invariant" is checked on every *edge*:
compute `a, b = mapping(s), mapping(t)` and accept if `a == b` or `b` is a successor of `a` in the high
spec.
:::

:::solution
```python
from collections import deque

def refines(low_init, low_next, mapping, high_init_pred, high_next):
    seen, queue = set(), deque()
    for s in low_init:
        if not high_init_pred(mapping(s)):
            return (s, None)
        if s not in seen:
            seen.add(s)
            queue.append(s)
    while queue:
        s = queue.popleft()
        a = mapping(s)
        high_succ = {u for _, u in high_next(a)}
        for _, t in low_next(s):
            b = mapping(t)
            if b != a and b not in high_succ:
                return (s, t)
            if t not in seen:
                seen.add(t)
                queue.append(t)
    return None
```
In the correct protocol, the TM's `rcv` steps and message sends map to stuttering steps of `TCommit`
(they do not change `rmState`), `prep` maps to `Prepare`, and an RM receiving *Commit* maps to
`TCommit`'s commit, which is allowed because the TM only commits after every RM prepared. In the buggy
version the first RM to receive *Commit* makes a step `TCommit` forbids (not everyone is prepared), and
the checker points at that exact step, which is more informative than the later consistency violation.
This is safety refinement; full refinement in TLA+ also requires the low-level fairness to imply the
high-level fairness.
:::
:::

:::summary
- A TLA+ specification is a state machine: **`Init`**, an action **`Next`** over primed and unprimed
  variables, and $\mathit{Spec} \triangleq \mathit{Init} \land \Box[\mathit{Next}]_v \land$ fairness.
  **Stuttering** steps are always allowed; non-determinism describes every possible ordering and fault.
- **TLC** explores reachable states breadth-first and reports the **shortest** trace to a violated
  invariant; a violated "never solved" invariant is a cheap way to find behaviours.
- Model-checking found the bug in "commit when a majority prepared" in a 288-state model of two-phase
  commit, and showed which **Flexible Paxos** quorums are safe ($|Q_1| + |Q_2| > n$).
- **Liveness** needs **fairness** (WF, SF); under $\mathrm{WF}(\mathit{Next})$, $\Diamond \mathit{Goal}$
  fails exactly at a reachable non-goal **deadlock** or **cycle**.
- **Refinement mappings** check that a protocol implements an abstract spec step by step; exhaustive
  exploration of **chain replication** histories confirmed linearizability and caught read-from-any.
- Real use: PlusCal for algorithms, symmetry sets and state constraints to bound models, Apalache for
  symbolic checking, TLAPS for proofs; small models catch most bugs.
:::
