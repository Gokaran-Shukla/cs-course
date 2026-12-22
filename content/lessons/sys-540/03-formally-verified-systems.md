---
title: "Formally verified systems"
minutes: 150
objectives:
  - "Explain what a machine-checked proof of a systems artefact guarantees, and what lies outside it (the trusted base and the specification)"
  - "Build an explicit-state model checker and use it to find a concurrency bug with a shortest counterexample"
  - "Check whether an invariant is inductive, and strengthen it until it is"
  - "Compare interactive, auto-active, push-button and lightweight verification by cost and assurance"
  - "Identify open problems in systems verification, from proof maintenance to AI-assisted proof"
---

In 2011 a team testing C compilers with millions of randomly generated programs found wrong-code bugs in
every compiler they tried, except in one part of one compiler: the middle of CompCert, whose
optimisations had been proved correct in a proof assistant. A few years later, a study of three verified
distributed systems found more than a dozen bugs, and not one of them was in the verified code; every
bug lived in the unverified glue around it, in the specification, or in the tools. Those two findings
summarise this lesson. Machine-checked proofs of operating systems, compilers, file systems and
distributed protocols are now real, sometimes deployed, and remarkably free of bugs where they apply.
The frontier questions are about where they apply, what they cost, and how to make that cost fall. In
this lesson you will build the core of a model checker and an invariant checker in Python, use them the
way verification engineers do, and see where the research is going.

## What a verified system guarantees

A **formally verified** system comes with a **machine-checked proof** that its implementation satisfies a
**specification**, a precise mathematical statement of what it should do. A proof assistant or verifier
checks every step, so the proof cannot contain the hand-waving that slips into paper proofs. Three things
sit outside the proof and must be trusted:

* the **specification**: if it says the wrong thing, the proof proves the wrong thing;
* the **trusted computing base** (**TCB**) of the verification: the proof checker, the compiler (unless it
  too is verified), the hardware model, and any code assumed rather than proved;
* the **assumptions**: what the environment is assumed to do (for example, that the network can drop and
  reorder messages but never corrupt them).

The landmark results each moved one of these boundaries.

| Work | What was verified | Tool | Notes |
|---|---|---|---|
| Gerwin Klein and colleagues, *seL4: Formal Verification of an OS Kernel* (SOSP 2009) | the C implementation of a microkernel refines an abstract specification | Isabelle/HOL (interactive) | about 8,700 lines of C; a proof of roughly 200,000 lines; on the order of 20 person-years including tools |
| Xavier Leroy, *Formal Verification of a Realistic Compiler* (Communications of the ACM, 2009) | the CompCert C compiler preserves program semantics | Coq (interactive) | generated code behaves as the source says, so source-level proofs carry to machine code |
| Chris Hawblitzel and colleagues, *IronFleet: Proving Practical Distributed Systems Correct* (SOSP 2015) | a Paxos-based replicated state machine and a sharded key-value store, safety and liveness | Dafny (auto-active) | layered refinement from protocol to implementation |
| James R. Wilcox and colleagues, *Verdi: A Framework for Implementing and Formally Verifying Distributed Systems* (PLDI 2015) | Raft-based replication under a network fault model | Coq | "verified system transformers" add fault tolerance |
| Haogang Chen and colleagues, *Using Crash Hoare Logic for Certifying the FSCQ File System* (SOSP 2015) | a file system that recovers correctly from a crash at any point | Coq | crash safety as a first-class specification |
| Luke Nelson and colleagues, *Hyperkernel: Push-Button Verification of an OS Kernel* (SOSP 2017) | a kernel whose interface was designed to be checkable automatically | Z3 (SMT, push-button) | no manual proofs; the design was changed to fit the tool |
| Jean Karim Zinzindohoué and colleagues, *HACL\*: A Verified Modern Cryptographic Library* (CCS 2017) | cryptographic primitives: memory safety, functional correctness, side-channel resistance | F\* | code from it ships in mainstream browsers and operating systems |

These are **Established** results: the artefacts exist, the proofs check, and several are maintained and
deployed. The CompCert finding comes from Xuejun Yang, Yang Chen, Eric Eide and John Regehr's *Finding and
Understanding Bugs in C Compilers* (PLDI 2011), whose random tester Csmith found no wrong-code bugs in
CompCert's verified middle end. The study of bugs at the boundary is Pedro Fonseca, Kaiyuan Zhang, Xi Wang
and Arvind Krishnamurthy's *An Empirical Study on the Correctness of Formally Verified Distributed Systems*
(EuroSys 2017), which examined IronFleet, Verdi and Chapar.

:::note Four styles of verification, by who does the work
**Interactive** (Isabelle, Coq): a human writes the proof, the machine checks it. Most expressive, most
expensive. **Auto-active** (Dafny, Verus, F\*): the human writes code plus annotations (invariants,
pre- and post-conditions, lemmas) and an SMT solver discharges the proof obligations. **Push-button**
(Hyperkernel, Serval): the system is designed so that a solver can check it with no annotations.
**Lightweight formal methods** (TLA+ model checking, property-based testing against an executable
specification): bounded or partial checking, cheap, and used widely in industry, as described in Chris
Newcombe and colleagues' *How Amazon Web Services Uses Formal Methods* (Communications of the ACM, 2015)
and James Bornholt and colleagues' *Using Lightweight Formal Methods to Validate a Key-Value Storage Node in
Amazon S3* (SOSP 2021).
:::

## Model checking: exploring every interleaving

Concurrency bugs hide in interleavings that tests rarely hit. An **explicit-state model checker**
represents the system as a set of **states** and a **transition relation** (which states can follow
which), explores every reachable state by breadth-first search, and checks a **safety invariant** (a
property that must hold in every reachable state) in each one. When the invariant fails, breadth-first
search gives a **shortest counterexample**: the minimal sequence of steps that reaches the bad state. TLA+'s
model checker TLC, described in Leslie Lamport's book *Specifying Systems*, works this way on
specifications written in TLA+.

Here is a model checker in fifteen lines, applied to a broken lock in which each process tests a flag and
then, in a separate step, sets it.

```python run
from collections import deque

def model_check(init, step, invariant):
    """Breadth-first search of all reachable states. Returns (states seen, counterexample or None)."""
    parent = {init: None}
    frontier = deque([init])
    while frontier:
        s = frontier.popleft()
        if not invariant(s):
            path = []
            while s is not None:
                path.append(s)
                s = parent[s]
            return len(parent), path[::-1]
        for t in step(s):
            if t not in parent:
                parent[t] = s
                frontier.append(t)
    return len(parent), None

# Naive lock. State: (pc of process 0, pc of process 1, flag).
# pc 0: test the flag; pc 1: set the flag; pc 2: in the critical section (then release).
def naive_step(s):
    pcs, flag = list(s[:2]), s[2]
    for i in range(2):
        nxt, f = pcs.copy(), flag
        if pcs[i] == 0:
            if flag:
                continue                         # flag taken: keep spinning
            nxt[i] = 1
        elif pcs[i] == 1:
            nxt[i], f = 2, True
        else:
            nxt[i], f = 0, False
        yield (nxt[0], nxt[1], f)

mutual_exclusion = lambda s: not (s[0] == 2 and s[1] == 2)
seen, trace = model_check((0, 0, False), naive_step, mutual_exclusion)
print(f"explored {seen} states")
for k, s in enumerate(trace):
    print(f"  step {k}: P0 at {s[0]}, P1 at {s[1]}, flag {s[2]}")
```

The trace is the classic race: both processes see the flag clear before either sets it. Replace the lock
with Peterson's algorithm and the same checker explores every state without finding a violation:

```python run
from collections import deque

def model_check(init, step, invariant):
    parent, frontier = {init: None}, deque([init])
    while frontier:
        s = frontier.popleft()
        if not invariant(s):
            path = []
            while s is not None:
                path.append(s); s = parent[s]
            return len(parent), path[::-1]
        for t in step(s):
            if t not in parent:
                parent[t] = s; frontier.append(t)
    return len(parent), None

# Peterson's algorithm. State: (pc0, pc1, flag0, flag1, turn).
# pc 0: raise my flag; 1: give the turn away; 2: wait while the other wants in and it is their turn;
# pc 3: critical section; then lower my flag and return to 0.
def peterson_step(s):
    pc, flag, turn = list(s[:2]), list(s[2:4]), s[4]
    for i in range(2):
        j = 1 - i
        p, f, t = pc.copy(), flag.copy(), turn
        if pc[i] == 0:
            f[i], p[i] = True, 1
        elif pc[i] == 1:
            t, p[i] = j, 2
        elif pc[i] == 2:
            if flag[j] and turn == j:
                continue                        # wait
            p[i] = 3
        else:
            f[i], p[i] = False, 0
        yield (p[0], p[1], f[0], f[1], t)

seen, trace = model_check((0, 0, False, False, 0), peterson_step, lambda s: not (s[0] == 3 and s[1] == 3))
print(f"Peterson: explored {seen} reachable states, counterexample: {trace}")
```

Two facts make model checking useful and limited. The **small-scope hypothesis**, argued in Daniel
Jackson's book *Software Abstractions* about the Alloy analyser, says that most bugs show up in small
instances: two processes, three messages, one failure. That is why bounded checking finds real bugs
cheaply (**Established** empirically). But a clean run proves the property only for the instance checked,
and the state space grows exponentially with the number of processes and the size of the data, the
**state explosion** problem. To prove a protocol correct for *any* number of nodes, you need an argument
that does not enumerate states: an inductive invariant.

:::example Finding a bug in a protocol design
**Problem.** A replicated counter has two replicas. A client increments by sending `inc` to replica A,
which applies it and forwards it to B. A reader may read either replica. The designer claims "the two
replicas never differ by more than 1." Is that true if A can apply a second increment before B receives
the first forward?

**Plan.** Model the state as (value at A, value at B, number of forwards in flight), bound the number of
increments at 3, and check the invariant $|A - B| \le 1$.

**Solution.**

1. Transitions: if fewer than 3 increments have happened, A increments and adds a forward; if a forward is
   in flight, B applies it.
2. Explore with the model checker and print the counterexample.

```python run
from collections import deque

def model_check(init, step, invariant):
    parent, frontier = {init: None}, deque([init])
    while frontier:
        s = frontier.popleft()
        if not invariant(s):
            path = []
            while s is not None:
                path.append(s); s = parent[s]
            return len(parent), path[::-1]
        for t in step(s):
            if t not in parent:
                parent[t] = s; frontier.append(t)
    return len(parent), None

def step(s):
    a, b, in_flight = s
    if a < 3:
        yield (a + 1, b, in_flight + 1)       # client increment applied at A, forward sent
    if in_flight:
        yield (a, b + 1, in_flight - 1)       # B applies one forward

seen, trace = model_check((0, 0, 0), step, lambda s: abs(s[0] - s[1]) <= 1)
print("states explored:", seen)
print("counterexample (A, B, in flight):", trace)
```

**Check.** Two increments at A before B hears of either give A = 2, B = 0. The claim is false; the true
invariant is $A - B = \text{in flight}$, which says the replicas differ by exactly the forwards not yet
delivered. Writing that down is the first step of a proof, and it is the kind of statement the next
section makes precise.
:::

## Inductive invariants: proofs that scale

An invariant $I$ is **inductive** if it holds in the initial state and is **preserved by every step**:
for every state $s$ satisfying $I$ and every successor $t$ of $s$, $t$ satisfies $I$. If $I$ is
inductive and implies the safety property, the property holds in every reachable state, for any system
size, with no enumeration of reachable states. Finding an inductive invariant is the creative heart of
verifying a distributed protocol; IronFleet, Verdi and their successors are mostly inductive invariants
plus machinery to connect them to code.

The catch is that the safety property itself is usually **not** inductive. Consider a lock server in which
the node holding a lock can release it by sending a grant message to any node, and a node receiving a
grant takes the lock. Safety says at most one node holds the lock. But a state with node 0 holding the lock
*and* a grant to node 1 in flight satisfies safety, and one step later two nodes hold it. That state is not
reachable, but nothing in the safety property says so. The fix is to **strengthen** the invariant until it
rules out such states: here, "the number of holders plus the number of grants in flight is exactly one".

The miniature checks inductiveness by brute force over *all* states of a small instance, reachable or not,
which is exactly what an SMT solver does symbolically for all sizes at once.

```python run
from itertools import product

def all_states(n):
    for held in product([False, True], repeat=n):
        for msgs in product([False, True], repeat=n):
            yield held, frozenset(i for i in range(n) if msgs[i])

def step(s, n):
    held, msgs = s
    for i in range(n):
        if held[i]:                                   # holder releases, granting to node j
            for j in range(n):
                h = list(held); h[i] = False
                yield tuple(h), msgs | {j}
    for j in msgs:                                    # node j receives its grant
        h = list(held); h[j] = True
        yield tuple(h), msgs - {j}

def counterexample_to_induction(inv, n):
    for s in all_states(n):
        if inv(s):
            for t in step(s, n):
                if not inv(t):
                    return s, t
    return None

safety = lambda s: sum(s[0]) <= 1
strengthened = lambda s: sum(s[0]) + len(s[1]) == 1
for n in [2, 3, 4, 6]:
    cti = counterexample_to_induction(safety, n)
    ok = counterexample_to_induction(strengthened, n) is None
    implies = all(safety(s) for s in all_states(n) if strengthened(s))
    print(f"n={n}: {2 ** (2 * n):5d} states; safety inductive? {cti is None}; "
          f"strengthened inductive? {ok}; implies safety? {implies}")
print("counterexample to induction for safety (n=3):", counterexample_to_induction(safety, 3))
```

A **counterexample to induction** (**CTI**) like the one printed is the verification engineer's daily
bread: a state that satisfies the current invariant but steps outside it. Each CTI either reveals a real
bug or shows that the invariant needs another conjunct. Oded Padon, Kenneth L. McMillan, Aurojit Panda,
Mooly Sagiv and Sharon Shoham's *Ivy: Safety Verification by Interactive Generalization* (PLDI 2016)
built a tool around this loop, keeping the logic decidable so that the solver always answers. Haojun Ma and
colleagues' *I4: Incremental Inference of Inductive Invariants for Verification of Distributed Protocols*
(SOSP 2019) and Jianan Yao and colleagues' *DistAI: Data-Driven Automated Invariant Learning for
Distributed Protocols* (OSDI 2021) go further: they infer the invariant automatically, by model checking a
small instance and generalising, or by learning from sampled reachable states, which is the brute-force
miniature above turned into an algorithm (**Emerging**: works on many textbook protocols; the hardest
production protocols still need human insight).

:::example Strengthening an invariant for the replicated counter
**Problem.** For the replicated counter of the previous example, prove that $B \le A$ always, for any
number of increments.

**Plan.** Check whether $B \le A$ is inductive; if not, find a CTI and strengthen.

**Solution.**

1. Is $B \le A$ inductive? Take the state $(A, B, \text{in flight}) = (1, 1, 1)$. It satisfies $B \le A$,
   and delivering the forward gives $(1, 2, 0)$, which violates it. That state is unreachable, but the
   invariant does not know.
2. Strengthen to $A - B = \text{in flight} \wedge \text{in flight} \ge 0$. Check: an increment adds 1 to
   both $A$ and in-flight; a delivery adds 1 to $B$ and removes 1 from in-flight. Both preserve
   $A - B = \text{in flight}$, and the guard on delivery keeps in-flight non-negative.
3. The strengthened invariant holds initially $(0, 0, 0)$ and implies $B \le A$ because
   $A - B = \text{in flight} \ge 0$.

```python run
from itertools import product

def successors(s, cap=50):
    a, b, f = s
    if a < cap:
        yield (a + 1, b, f + 1)
    if f > 0:
        yield (a, b + 1, f - 1)

states = list(product(range(8), range(8), range(8)))
weak = lambda s: s[1] <= s[0]
strong = lambda s: s[0] - s[1] == s[2] and s[2] >= 0
for name, inv in [("B <= A", weak), ("A - B = in flight", strong)]:
    ctis = [(s, t) for s in states if inv(s) for t in successors(s) if not inv(t)]
    print(f"{name:18} inductive on the sample: {not ctis}; first CTI: {ctis[0] if ctis else None}")
```

**Check.** The weak property has CTIs; the strengthened one has none, and it implies the weak one. A
symbolic tool would prove step 2 for all integers in one query; the miniature samples a box of states,
which can find CTIs but cannot prove their absence beyond the box.
:::

## The cost of proof, and how it is falling

Verification has been expensive. seL4's proof took on the order of 20 person-years, and its authors
reported a proof many times longer than the code. Proofs must also be **maintained**: a small change to
the code can break thousands of lines of proof. The research of the last decade has attacked cost from
four directions.

1. **Design for verification.** Hyperkernel changed a kernel's interface so that every system call is a
   finite, loop-free function, making push-button SMT verification possible; Luke Nelson and colleagues'
   *Scaling Symbolic Evaluation for Automated Verification of Systems Code with Serval* (SOSP 2019)
   generalised the approach into a framework for building such verifiers. The lesson: **verifiability is a
   design property**, like performance (**Established**).
2. **Better languages.** Verus (Andrea Lattuada and colleagues, *Verus: Verifying Rust Programs using
   Linear Ghost Types*, OOPSLA 2023) verifies Rust code with SMT, using Rust's ownership types to avoid much
   of the reasoning about aliasing that made earlier tools slow. Travis Hance and colleagues' *Storage
   Systems are Distributed Systems (So Verify Them That Way!)* (OSDI 2020) showed the distributed-systems
   proof style working for a crash-safe key-value store (**Emerging**: a growing set of systems verified
   with markedly less effort than seL4 needed).
3. **Lightweight methods first.** Industry has embraced model checking of designs and property-based
   testing of implementations against executable reference models, because they find most bugs at a small
   fraction of the cost of proof (**Established** in practice).
4. **Machine-learned proof assistance.** Emily First, Markus N. Rabe, Talia Ringer and Yuriy Brun's
   *Baldur: Whole-Proof Generation and Repair with Large Language Models* (ESEC/FSE 2023) generated whole
   proofs for a share of theorems in a large Isabelle corpus. Whether language models can write the
   invariants and lemmas of a new systems proof is open (**Speculative**, and one of the most active
   frontiers; the attraction is that a proof checker makes model errors harmless, because a wrong proof is
   simply rejected).

:::warning Common mistakes
1. **"Verified" means "bug-free".** It means the implementation meets the specification under the stated
   assumptions. Bugs remain possible in the specification, the trusted base and the unverified glue,
   exactly where the EuroSys 2017 study found them.
2. **A clean model-checking run is a proof.** It covers only the instance and bounds checked; state
   explosion stops you from checking large instances.
3. **Trying to prove the safety property directly.** It is rarely inductive; expect counterexamples to
   induction and strengthen the invariant.
4. **Mistaking an unreachable CTI for a bug.** A CTI is a state that satisfies the invariant, not
   necessarily a reachable one; check reachability before reporting a bug.
5. **Forgetting liveness.** Safety says nothing bad happens; a system that does nothing is safe. Liveness
   ("every request eventually gets a reply") needs separate, usually harder, proofs and fairness
   assumptions.
6. **Ignoring proof maintenance.** A proof that cannot follow the code's evolution becomes stale, and a
   stale proof proves nothing about the shipped system.
:::

## Open problems

| Open problem | Status | Lead |
|---|---|---|
| Automatic invariant inference for real protocols | **Emerging** | Read I4 and DistAI; extend the brute-force checker above into a CTI-driven loop that proposes candidate conjuncts from a template grammar and prunes them; test on two-phase commit and a simple leader election |
| Verifying performance, not just correctness | **Speculative** | Proofs usually say nothing about latency or resource use; start from the idea of verified resource bounds and try to prove a bound on the number of messages per request in a small protocol model |
| Proof repair under code change | **Emerging** | Take a small Dafny or Verus project, make a series of refactorings, and measure which proof annotations break; a dataset of such breakages is a research contribution in itself |
| Language models as proof assistants for systems code | **Speculative** | Read Baldur; build a benchmark of small systems lemmas (list, map and lock invariants) with checked solutions; measure how often a model's proposed invariant is inductive using a checker like the one in this lesson |
| Verified systems on weak memory and real hardware | **Emerging** | Most proofs assume sequential consistency or a simple hardware model; read about CertiKOS (Ronghui Gu and colleagues, *CertiKOS: An Extensible Architecture for Building Certified Concurrent OS Kernels*, OSDI 2016) and model a lock under a store buffer to see which interleavings appear |
| Closing the gap at the boundaries | **Emerging** | Following the EuroSys 2017 study, apply property-based testing to the unverified shim of an open-source verified system and report what you find |

:::quiz Quick check
- q: "A breadth-first model checker reports a counterexample of 5 states. What can you conclude?"
  options: ["The invariant is violated, and no shorter execution violates it", "The invariant is not inductive but may still hold", "The system is safe for 5 processes", "The specification is wrong"]
  answer: A
  solution: |
    1. A model checker explores only reachable states, so the bad state is reachable: the invariant really is violated.
    2. Breadth-first search reaches each state by a shortest path, so no shorter violating execution exists: **A**.
    3. B describes a counterexample to induction, which comes from checking all states, not reachable ones. C is the opposite of what was found. D may or may not be true; the implementation could be wrong instead.
- q: "Which of these are inside the trusted computing base of a verified kernel proof? Select all that apply."
  type: multi
  options: ["The proof checker", "The specification", "Assumptions about the hardware", "The C functions covered by the refinement proof"]
  answer: [A, B, C]
  solution: |
    1. A: if the checker accepts a wrong proof, all bets are off.
    2. B: the proof only shows the code meets the specification; the specification itself is trusted.
    3. C: the proof is relative to a model of the hardware.
    4. D: the verified code is exactly what you no longer need to trust.
- q: "An invariant holds in every reachable state of a protocol but is not inductive. What does that mean?"
  options: ["The protocol has a bug", "Some unreachable state satisfying the invariant has a successor that violates it", "The invariant is false", "Model checking will find a counterexample"]
  answer: B
  solution: |
    1. Inductiveness quantifies over all states satisfying the invariant, reachable or not.
    2. An invariant can be true of all reachable states while some unreachable state satisfying it steps outside it: **B**.
    3. A and C are false because the invariant does hold on every reachable state. D is false: a model checker explores only reachable states and so finds nothing.
- q: "Why did Hyperkernel's authors change the kernel's system-call interface?"
  options: ["To make it faster", "So that each call is finite and loop-free and an SMT solver can verify it automatically", "To support more hardware", "Because the original interface was insecure"]
  answer: B
  solution: |
    1. Push-button verification works when every proof obligation is a decidable, bounded query for the solver.
    2. Designing the interface for that is the paper's central idea: **B**. The others are not the stated motivation.
:::

## Exercises

:::exercise [easy] Reachable states
Write `reachable(init, step)` returning the set of all states reachable from `init`, where `step(s)`
returns an iterable of successors. Then write `count_states(n)` for a system of `n` independent toggle
switches (a state is a tuple of `n` booleans, a step flips any one switch, starting from all `False`).

```python starter
from collections import deque

def reachable(init, step):
    pass

def count_states(n):
    pass
```

```python tests
assert reachable(0, lambda s: [s + 1] if s < 5 else []) == {0, 1, 2, 3, 4, 5}
assert reachable("a", lambda s: []) == {"a"}
assert count_states(1) == 2
assert count_states(4) == 16
assert count_states(10) == 1024, "state explosion: 2**n"
```

:::solution
```python
from collections import deque

def reachable(init, step):
    seen, frontier = {init}, deque([init])
    while frontier:
        s = frontier.popleft()
        for t in step(s):
            if t not in seen:
                seen.add(t)
                frontier.append(t)
    return seen

def count_states(n):
    def flip(s):
        for i in range(n):
            yield s[:i] + (not s[i],) + s[i + 1:]
    return len(reachable((False,) * n, flip))
```
Breadth-first search visits each reachable state once. The toggle system reaches every combination, so it
has $2^n$ states: ten independent bits already give 1,024, and a protocol with a few dozen bits of state
per node and a handful of nodes is far beyond enumeration. That is the state explosion problem.
:::
:::

:::exercise [easy] Is it inductive?
Write `is_inductive(states, init, inv, step)` returning `True` if `inv(init)` holds and, for every state in
the iterable `states` that satisfies `inv`, every successor satisfies `inv`.

```python starter
def is_inductive(states, init, inv, step):
    pass
```

```python tests
step = lambda s: [s + 2]
states = range(-10, 10)
assert is_inductive(states, 0, lambda s: s % 2 == 0, step)
assert not is_inductive(states, 1, lambda s: s % 2 == 0, step), "must hold initially"
assert not is_inductive(states, 0, lambda s: s <= 4, step), "4 steps to 6"
assert is_inductive(states, 0, lambda s: s >= 0, step)
```

:::solution
```python
def is_inductive(states, init, inv, step):
    if not inv(init):
        return False
    for s in states:
        if inv(s):
            for t in step(s):
                if not inv(t):
                    return False
    return True
```
The two conditions are the base case and the inductive step of a proof by induction on the length of an
execution. Checking only a sample of states can refute inductiveness (by finding a CTI) but can never prove
it for an infinite state space; a solver proves the step symbolically.
:::
:::

:::exercise [medium] Shortest counterexample
Model a "check-then-act" bank account bug. Two withdrawals of 60 run concurrently on a balance of 100. Each
withdrawal has three steps: read the balance into a local variable; check that the local value is at least
60 (if not, finish without withdrawing); write back `local - 60` and pay out 60. The state is
`(pc0, local0, pc1, local1, balance, paid)`, where pc is 0 (read), 1 (check), 2 (write) or 3 (done) and
`paid` counts the withdrawals paid out. Write `step(s)`. The invariant is conservation of money:
`balance + 60 * paid == 100`. Use the `model_check` function given to find the shortest violation, and set
`cex_length` to the number of states in it.

```python starter
from collections import deque

def model_check(init, step, invariant):
    parent, frontier = {init: None}, deque([init])
    while frontier:
        s = frontier.popleft()
        if not invariant(s):
            path = []
            while s is not None:
                path.append(s); s = parent[s]
            return len(parent), path[::-1]
        for t in step(s):
            if t not in parent:
                parent[t] = s; frontier.append(t)
    return len(parent), None

def step(s):
    return []          # replace: yield one successor for each process that is not done

init = (0, None, 0, None, 100, 0)
conserved = lambda s: s[4] + 60 * s[5] == 100
seen, trace = model_check(init, step, conserved)
cex_length = None
```

```python tests
assert trace is not None, "the race exists"
assert trace[-1][4] == 40 and trace[-1][5] == 2, "both writes of 100 - 60 land: 120 paid from 100"
assert cex_length == 7, cex_length
assert all(conserved(s) for s in trace[:-1]), "only the last state violates the invariant"
assert min(s[4] for s in trace) >= 0, "the balance never goes negative, so a non-negativity check misses this bug"
```

:::hint
For process `i`, at pc 0 copy the balance into its local and go to pc 1; at pc 1 go to pc 2 if
`local >= 60`, else to pc 3; at pc 2 set the balance to `local - 60`, add 1 to `paid` and go to pc 3. The
shortest race reads twice, checks twice and writes twice: six steps, so seven states including the initial
one.
:::

:::solution
```python
from collections import deque

def model_check(init, step, invariant):
    parent, frontier = {init: None}, deque([init])
    while frontier:
        s = frontier.popleft()
        if not invariant(s):
            path = []
            while s is not None:
                path.append(s); s = parent[s]
            return len(parent), path[::-1]
        for t in step(s):
            if t not in parent:
                parent[t] = s; frontier.append(t)
    return len(parent), None

def step(s):
    procs = [[s[0], s[1]], [s[2], s[3]]]
    balance, paid = s[4], s[5]
    for i in range(2):
        pc, local = procs[i]
        if pc == 3:
            continue
        new = [p.copy() for p in procs]
        b, n = balance, paid
        if pc == 0:
            new[i] = [1, balance]
        elif pc == 1:
            new[i] = [2 if local >= 60 else 3, local]
        else:
            b, n = local - 60, paid + 1
            new[i] = [3, local]
        yield (new[0][0], new[0][1], new[1][0], new[1][1], b, n)

init = (0, None, 0, None, 100, 0)
conserved = lambda s: s[4] + 60 * s[5] == 100
seen, trace = model_check(init, step, conserved)
cex_length = len(trace)
```
Both processes read 100 before either writes, both pass the check, and both write 40. The balance never
goes negative, so an invariant that only says "balance is at least 0" misses the bug; the invariant that
catches it states what the system must conserve, money paid out plus money left. Breadth-first search finds
the six-step race directly, while a test would need to hit that exact interleaving. The fix is to make
read, check and write one atomic step (a lock or a compare-and-swap), after which the same checker explores
every state without a violation.
:::
:::

:::exercise [medium] Checking a refinement
An implementation **refines** a specification if, through an **abstraction function** `abs_fn`, every
implementation step maps to a specification step or to a **stutter** (no change in the abstract state).
Write `refines(impl_init, impl_step, abs_fn, spec_init, spec_step)` that explores all reachable
implementation states and returns `True` if `abs_fn(impl_init) == spec_init` and, for every reachable
implementation transition `s -> t`, either `abs_fn(t) == abs_fn(s)` or `abs_fn(t) in spec_step(abs_fn(s))`.

```python starter
from collections import deque

def refines(impl_init, impl_step, abs_fn, spec_init, spec_step):
    pass
```

```python tests
# Spec: a counter from 0 to 4 that goes up by one.
spec_step = lambda c: [c + 1] if c < 4 else []
# Impl: a counter split into (committed, pending): pending increments are added later.
def impl_step(s):
    c, p = s
    if c + p < 4:
        yield (c, p + 1)            # accept an increment
    if p > 0:
        yield (c + 1, p - 1)        # commit one
assert refines((0, 0), impl_step, lambda s: s[0], 0, spec_step), "commits are steps, accepts are stutters"
assert not refines((0, 0), impl_step, lambda s: s[0] + s[1], 1, spec_step), "wrong initial state"
def bad_step(s):
    c, p = s
    if c < 4:
        yield (min(c + 2, 4), 0)     # jumps by two
assert not refines((0, 0), bad_step, lambda s: s[0], 0, spec_step)
```

:::hint
Combine the reachable-state search with a check on each edge: for each state you pop, compute its
abstraction once and compare it with the abstraction of each successor before adding the successor to the
frontier.
:::

:::solution
```python
from collections import deque

def refines(impl_init, impl_step, abs_fn, spec_init, spec_step):
    if abs_fn(impl_init) != spec_init:
        return False
    seen, frontier = {impl_init}, deque([impl_init])
    while frontier:
        s = frontier.popleft()
        a = abs_fn(s)
        allowed = set(spec_step(a))
        for t in impl_step(s):
            b = abs_fn(t)
            if b != a and b not in allowed:
                return False
            if t not in seen:
                seen.add(t)
                frontier.append(t)
    return True
```
Refinement is how seL4 and IronFleet connect code to specifications: prove that every concrete step looks,
through the abstraction, like an allowed abstract step or like nothing at all. Stutters are essential:
implementations take many internal steps (accepting a request, logging, sending a message) for each
visible abstract step. Mapping the split counter by `committed` makes accepts stutters and commits
increments; mapping it by `committed + pending` would also work if the initial state matched, which shows
that choosing the abstraction is part of the design of a proof.
:::
:::

:::exercise [hard] Find an inductive invariant
A token ring of `n` nodes passes one token. State: `(tokens, msgs)` where `tokens` is a tuple of `n`
booleans and `msgs` a tuple of `n` booleans meaning "a token message is in flight to node i". Steps: a node
holding the token sends it to its successor `(i + 1) % n` (its token becomes `False`, the message to the
successor becomes `True`); a message to node `j` is delivered (it becomes `False`, `tokens[j]` becomes
`True`). The initial state has the token at node 0 and no messages. Write `step(s, n)`, the safety property
`safe(s)` (at most one node holds a token), and an invariant `inv(s)` that is inductive, holds initially and
implies `safe`, checked over all $4^n$ states for `n` from 2 to 5.

```python starter
from itertools import product

def step(s, n):
    pass

def safe(s):
    pass

def inv(s):
    pass
```

```python tests
from itertools import product
def all_states(n):
    for t in product([False, True], repeat=n):
        for m in product([False, True], repeat=n):
            yield t, m
for n in range(2, 6):
    init = (tuple(i == 0 for i in range(n)), (False,) * n)
    assert inv(init), "must hold initially"
    for s in all_states(n):
        if inv(s):
            assert safe(s), ("must imply safety", s)
            for t in step(s, n):
                assert inv(t), ("not inductive", s, t)
    cti = [(s, t) for s in all_states(n) if safe(s) for t in step(s, n) if not safe(t)]
    assert cti, "safety alone should not be inductive"
```

:::hint
Count both the tokens held and the messages in flight. What quantity does every step preserve?
:::

:::solution
```python
from itertools import product

def step(s, n):
    tokens, msgs = s
    for i in range(n):
        if tokens[i]:
            t = list(tokens); m = list(msgs)
            t[i] = False
            m[(i + 1) % n] = True
            yield tuple(t), tuple(m)
    for j in range(n):
        if msgs[j]:
            t = list(tokens); m = list(msgs)
            m[j] = False
            t[j] = True
            yield tuple(t), tuple(m)

def safe(s):
    return sum(s[0]) <= 1

def inv(s):
    return sum(s[0]) + sum(s[1]) == 1
```
The invariant "exactly one token exists, either held or in flight" is preserved by both kinds of step: a
send moves the one token from a node to a message, and a delivery moves it back. It holds initially and
implies safety because at most one of the counted items can be a held token. Safety alone fails to be
inductive: a state with one held token and one message in flight is safe and steps to two holders. Note one
subtlety: if the successor already had a message in flight, setting its flag `True` again would lose a
token in a set-based model; the strengthened invariant excludes such states, which is exactly why it is
inductive.
:::
:::

:::exercise [hard] Where would the bugs be?
You are asked to audit a distributed key-value store whose consensus protocol and state-machine code are
verified in Dafny. The system also contains: a network shim in C that serialises messages and calls the
operating system; a configuration file parser; a specification of the client-visible behaviour (a
linearisable map); and a build script that invokes the Dafny compiler. Rank where you would look for bugs
first, and say what technique you would use on each (about 200 words).

:::hint
Recall the EuroSys 2017 study: where were the bugs in verified distributed systems? Think about every
component that is trusted rather than proved.
:::

:::solution
A model answer.

1. **The network shim** first: it is unverified, written in C, and sits on the boundary where the proof's
   assumptions (well-formed messages, a fault model that drops but never corrupts) meet reality. Use
   property-based and fuzz testing of serialisation round trips, oversized and truncated messages, and
   resource exhaustion (what happens when the operating system refuses a send?).
2. **The specification**: check that it says what clients need. Write small client programs and test
   them against an executable version of the specification; look for missing cases such as behaviour
   during reconfiguration or after a crash.
3. **Configuration parsing**: unverified, and a misconfiguration can violate the proof's assumptions (for
   example, two nodes with the same identity). Fuzz it and add validation that the assumptions hold.
4. **Build and toolchain**: is the verified code the code that ships? Check that the build cannot silently
   skip verification and that the verifier version is pinned.
5. **The verified protocol** last: bugs there are possible only through the trusted base (the verifier,
   the compiler, the runtime).

This ordering mirrors the published evidence: in verified systems, bugs cluster at trusted boundaries.
:::
:::

## Reading list

* Gerwin Klein and colleagues, *seL4: Formal Verification of an OS Kernel*, SOSP 2009.
* Xavier Leroy, *Formal Verification of a Realistic Compiler*, Communications of the ACM, 2009.
* Xuejun Yang, Yang Chen, Eric Eide and John Regehr, *Finding and Understanding Bugs in C Compilers*, PLDI
  2011.
* Chris Hawblitzel and colleagues, *IronFleet: Proving Practical Distributed Systems Correct*, SOSP 2015.
* James R. Wilcox and colleagues, *Verdi: A Framework for Implementing and Formally Verifying Distributed
  Systems*, PLDI 2015.
* Haogang Chen and colleagues, *Using Crash Hoare Logic for Certifying the FSCQ File System*, SOSP 2015.
* Oded Padon and colleagues, *Ivy: Safety Verification by Interactive Generalization*, PLDI 2016.
* Pedro Fonseca, Kaiyuan Zhang, Xi Wang and Arvind Krishnamurthy, *An Empirical Study on the Correctness of
  Formally Verified Distributed Systems*, EuroSys 2017.
* Luke Nelson and colleagues, *Hyperkernel: Push-Button Verification of an OS Kernel*, SOSP 2017, and
  *Scaling Symbolic Evaluation for Automated Verification of Systems Code with Serval*, SOSP 2019.
* Haojun Ma and colleagues, *I4*, SOSP 2019; Jianan Yao and colleagues, *DistAI*, OSDI 2021.
* James Bornholt and colleagues, *Using Lightweight Formal Methods to Validate a Key-Value Storage Node in
  Amazon S3*, SOSP 2021.
* Andrea Lattuada and colleagues, *Verus: Verifying Rust Programs using Linear Ghost Types*, OOPSLA 2023.
* Emily First, Markus N. Rabe, Talia Ringer and Yuriy Brun, *Baldur: Whole-Proof Generation and Repair with
  Large Language Models*, ESEC/FSE 2023.

:::summary
- A verified system has a **machine-checked proof** that its implementation meets a **specification**;
  the specification, the trusted base and the assumptions remain outside the proof, and that is where bugs
  in verified systems have been found.
- **Explicit-state model checking** explores every reachable state and returns a shortest
  counterexample; it finds most bugs in small instances (the **small-scope hypothesis**) but suffers
  **state explosion**.
- **Inductive invariants** prove safety for all sizes; the safety property is rarely inductive, so
  engineers strengthen it using **counterexamples to induction**.
- **Refinement** with stuttering connects implementations to specifications, layer by layer.
- Verification cost is falling through **design for verifiability** (push-button), better languages
  (Dafny, Verus), lightweight methods in industry, and, speculatively, machine-learned proof assistance.
:::
