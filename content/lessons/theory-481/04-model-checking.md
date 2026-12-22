---
title: "Model checking"
minutes: 130
objectives:
  - "Model a concurrent protocol as a transition system and check safety properties by exhaustive state-space search"
  - "Read and write properties in LTL and CTL, and explain the difference between safety and liveness"
  - "Implement CTL model checking with fixpoints, and check LTL formulas on lasso-shaped runs"
  - "Detect liveness violations as fair cycles, and explain the automata-theoretic approach to LTL"
  - "Describe the main weapons against state explosion: symbolic methods, bounded model checking with SAT, and reduction"
---

Two threads share a printer. Each runs the same polite code: "wait until the other thread's flag is down, then raise
my flag, print, lower my flag". It passes every test you run. Months later, in production, two documents come out
interleaved. The bug needs one thread to be paused at exactly the wrong moment, between checking the other flag and
raising its own, and a test run almost never produces that schedule. **Model checking** finds it every time, by
building **every** reachable state of the system and checking the property in each, then printing the exact
interleaving that breaks it. Edmund Clarke, Allen Emerson and Joseph Sifakis received the Turing Award in 2007 for
inventing the method; today it checks chip designs, operating-system drivers, cache-coherence protocols and the
distributed algorithms inside cloud storage services. This lesson builds a model checker for safety and liveness,
covering the temporal logics LTL and CTL along the way.

## Transition systems and safety

:::definition Transition system, Kripke structure
A **transition system** is a tuple $(S, I, R)$: a set of **states** $S$, a set of **initial states** $I \subseteq S$,
and a **transition relation** $R \subseteq S \times S$. A **Kripke structure** adds a labelling $L : S \to 2^{AP}$
saying which **atomic propositions** (facts like "thread 0 is in its critical section") hold in each state. A **path**
is a sequence $s_0 s_1 s_2 \dots$ with $(s_i, s_{i+1}) \in R$; a **run** is a path from an initial state. A state is
**reachable** if some run visits it.
:::

For a concurrent program, a state records every thread's **program counter** and every shared variable, and each
transition is one atomic step of one thread. All interleavings of the threads' steps are paths. With $k$ threads of
$m$ program locations and $v$ Boolean variables there can be $m^k 2^v$ states: the **state-explosion problem**, the
enemy of the whole subject.

The simplest and most important properties are **invariants**: "nothing bad ever happens", such as "the two threads
are never both printing". To check an invariant, explore the reachable states by breadth-first search and test each.
If a bad state turns up, follow parent pointers back to an initial state: BFS gives a **shortest counterexample**.
Also check for **deadlock**: a reachable state with no successor, where the system is stuck.

:::example Three mutual-exclusion protocols
**Problem.** Check three protocols for two threads, each of which loops through an idle section, an entry protocol,
the critical section and an exit protocol. (1) **Check-then-set**: wait until the other's flag is down, then raise
yours. (2) **Set-then-check**: raise your flag, then wait until the other's is down. (3) **Peterson's algorithm**
(1981): raise your flag, give the turn to the other thread, then wait until the other's flag is down **or** it is your
turn.

**Plan.** Write each protocol as a successor function on states `(pcs, flags, turn)`. A waiting step is only enabled
when its condition holds, as a blocked thread would be. Explore by BFS, check mutual exclusion and deadlock freedom,
and print a counterexample trace for each violation.

**Solution.**

1. Encode each step of each thread as a guarded update of the state.
2. Explore all reachable states from the initial state with both threads idle.
3. Report the first violation with its trace, or the number of states if there is none.

```python run
from collections import deque

def step(state, p, pc=None, flag=None, turn=None):
    pcs, flags, t = state
    pcs = pcs[:p] + (pc,) + pcs[p + 1:] if pc else pcs
    flags = flags[:p] + (flag,) + flags[p + 1:] if flag is not None else flags
    return (pcs, flags, t if turn is None else turn)

def check_then_set(s, p):
    pcs, flags, turn = s
    o, pc = 1 - p, pcs[p]
    if pc == "idle": return step(s, p, "check")
    if pc == "check": return step(s, p, "raise") if not flags[o] else None   # blocked while other flag is up
    if pc == "raise": return step(s, p, "cs", flag=True)
    if pc == "cs": return step(s, p, "idle", flag=False)

def set_then_check(s, p):
    pcs, flags, turn = s
    o, pc = 1 - p, pcs[p]
    if pc == "idle": return step(s, p, "wait", flag=True)
    if pc == "wait": return step(s, p, "cs") if not flags[o] else None
    if pc == "cs": return step(s, p, "idle", flag=False)

def peterson(s, p):
    pcs, flags, turn = s
    o, pc = 1 - p, pcs[p]
    if pc == "idle": return step(s, p, "setturn", flag=True)
    if pc == "setturn": return step(s, p, "wait", turn=o)
    if pc == "wait": return step(s, p, "cs") if (not flags[o] or turn == p) else None
    if pc == "cs": return step(s, p, "idle", flag=False)

def check(protocol):
    init = (("idle", "idle"), (False, False), 0)
    parent, queue = {init: None}, deque([init])
    def trace(s):
        path = []
        while s is not None: path.append(s); s = parent[s]
        return path[::-1]
    while queue:
        s = queue.popleft()
        if s[0] == ("cs", "cs"):
            return "MUTUAL EXCLUSION VIOLATED", trace(s)
        succs = [t for p in (0, 1) if (t := protocol(s, p)) is not None]
        if not succs:
            return "DEADLOCK", trace(s)
        for t in succs:
            if t not in parent:
                parent[t] = s; queue.append(t)
    return f"safe and deadlock-free ({len(parent)} reachable states)", []

for proto in (check_then_set, set_then_check, peterson):
    verdict, path = check(proto)
    print(f"{proto.__name__}: {verdict}")
    for pcs, flags, turn in path:
        print(f"    pcs={pcs}  flags={flags}  turn={turn}")
```

**Check.** Check-then-set violates mutual exclusion: both threads pass their checks before either raises its flag, the
bug from the hook. Set-then-check is safe but deadlocks: both raise their flags and wait for each other for ever.
Peterson's algorithm is safe and deadlock-free in all 20 reachable states. The counterexamples are as short as possible
because BFS explores states in order of distance.
:::

## Temporal logic: saying what should happen over time

Invariants talk about single states. Many requirements talk about **sequences** of states: "every request is
eventually granted", "the light turns green infinitely often", "once closed, the file stays closed". **Temporal
logics** say these things precisely. Amir Pnueli introduced them to computer science in 1977 (Turing Award, 1996).

:::definition Linear temporal logic (LTL)
LTL formulas are built from atomic propositions with the Boolean connectives and the temporal operators
$\mathbf{X}\varphi$ (next), $\varphi\, \mathbf{U}\, \psi$ (until), $\mathbf{F}\varphi$ (eventually) and
$\mathbf{G}\varphi$ (always). They are evaluated on an infinite path $\pi = s_0 s_1 \dots$ at position $i$:

* $\pi, i \models p$ iff $p \in L(s_i)$;
* $\pi, i \models \mathbf{X}\varphi$ iff $\pi, i + 1 \models \varphi$;
* $\pi, i \models \varphi\, \mathbf{U}\, \psi$ iff for some $j \ge i$, $\pi, j \models \psi$ and $\pi, k \models \varphi$ for all $i \le k < j$;
* $\mathbf{F}\varphi \equiv \top\, \mathbf{U}\, \varphi$ and $\mathbf{G}\varphi \equiv \lnot\mathbf{F}\lnot\varphi$.

A Kripke structure satisfies $\varphi$ if **every** run satisfies it at position 0.
:::

| Pattern | LTL | Kind |
|---|---|---|
| Never both in the critical section | $\mathbf{G}\,\lnot(c_0 \land c_1)$ | safety |
| Every request is eventually granted | $\mathbf{G}(r \to \mathbf{F} g)$ | liveness |
| $p$ holds infinitely often | $\mathbf{G}\mathbf{F} p$ | liveness |
| Eventually $p$ holds for ever | $\mathbf{F}\mathbf{G} p$ | liveness |
| No grant before a request | $\lnot g\, \mathbf{U}\, r$, or rather $\lnot g\, \mathbf{W}\, r$ (weak until) | safety |

Properties split into two families. A **safety** property says nothing bad happens: every violation has a **finite**
bad prefix (the moment both threads are in the critical section). A **liveness** property says something good
eventually happens: no finite prefix can violate it, because the good thing might still come, so a counterexample must
be an **infinite** run. Alpern and Schneider proved (1985) that every property is the intersection of a safety property
and a liveness property.

For finite systems, an infinite run that violates a property can always be chosen as a **lasso**: a finite prefix
$u$ followed by a loop $v$ repeated for ever, $u v^\omega$. That makes LTL easy to evaluate on a counterexample: a lasso
has only $|u| + |v|$ distinct positions, and the successor of the last one is the start of the loop. $\mathbf{U}$ is
computed by iterating backwards until nothing changes.

```python run
def ltl_lasso(f, prefix, loop):
    """Positions where f holds on the word prefix + loop + loop + ... (each letter is a set of propositions)."""
    word = prefix + loop
    n, start = len(word), len(prefix)
    nxt = lambda i: i + 1 if i + 1 < n else start
    def ev(f):
        if isinstance(f, str): return {i for i in range(n) if f in word[i]}
        op = f[0]
        if op == "true": return set(range(n))
        if op == "not": return set(range(n)) - ev(f[1])
        if op == "and": return ev(f[1]) & ev(f[2])
        if op == "or": return ev(f[1]) | ev(f[2])
        if op == "X": a = ev(f[1]); return {i for i in range(n) if nxt(i) in a}
        if op == "U":                                    # least fixpoint: psi or (phi and X(phi U psi))
            a, b, res = ev(f[1]), ev(f[2]), set()
            while True:
                new = b | {i for i in a if nxt(i) in res}
                if new == res: return res
                res = new
        if op == "F": return ev(("U", ("true",), f[1]))
        if op == "G": return set(range(n)) - ev(("F", ("not", f[1])))
        raise ValueError(op)
    return 0 in ev(f)

req_granted = ("G", ("or", ("not", "req"), ("F", "grant")))
run1 = ([set(), {"req"}], [{"grant"}, {"req"}, set()])              # every request answered
run2 = ([{"req"}, {"grant"}], [{"req"}, set()])                     # requests in the loop never answered
print("G(req -> F grant) on run1:", ltl_lasso(req_granted, *run1))
print("G(req -> F grant) on run2:", ltl_lasso(req_granted, *run2))
print("G F req on run2:          ", ltl_lasso(("G", ("F", "req")), *run2))
print("F G not grant on run2:    ", ltl_lasso(("F", ("G", ("not", "grant"))), *run2))
```

## CTL and fixpoint model checking

LTL describes single runs. **Computation tree logic** (CTL), due to Clarke and Emerson (1981), describes the **tree** of
all possible futures: every temporal operator is paired with a **path quantifier**, $\mathbf{A}$ (on all paths) or
$\mathbf{E}$ (on some path). So $\mathbf{AG}\,\varphi$ is "on all paths, always", $\mathbf{EF}\,\varphi$ is "some
path eventually reaches $\varphi$", and $\mathbf{AG}\,\mathbf{EF}\,\mathit{reset}$ says "from every reachable state it
is still **possible** to reset", a property LTL cannot express. Conversely, the LTL property $\mathbf{FG}\, p$ has no CTL
equivalent ($\mathbf{AF}\mathbf{AG}\, p$ is strictly stronger). The two logics are incomparable; CTL* contains both.

CTL is checked by computing, bottom-up over the formula, the **set** of states satisfying each subformula. Everything
reduces to three operators, $\mathbf{EX}$, $\mathbf{EU}$ and $\mathbf{EG}$, and each is a fixpoint of a monotone
function on sets of states:

$$
\begin{aligned}
[\![\mathbf{EX}\,\varphi]\!] &= \mathrm{pre}([\![\varphi]\!]) = \{s : \exists t.\ (s, t) \in R,\ t \in [\![\varphi]\!]\} \\
[\![\mathbf{E}[\varphi\, \mathbf{U}\, \psi]]\!] &= \mu Z.\ [\![\psi]\!] \cup ([\![\varphi]\!] \cap \mathrm{pre}(Z)) \\
[\![\mathbf{EG}\,\varphi]\!] &= \nu Z.\ [\![\varphi]\!] \cap \mathrm{pre}(Z)
\end{aligned}
$$

Here $\mu$ is the **least** fixpoint (start from $\emptyset$ and iterate) and $\nu$ the **greatest** (start from all
states). By the Knaster-Tarski theorem a monotone function on a finite powerset has both, and iteration reaches them in
at most $|S|$ steps.

:::theorem
$\mathbf{E}[\varphi\, \mathbf{U}\, \psi]$ holds exactly in the least fixpoint above, and $\mathbf{EG}\,\varphi$ exactly
in the greatest.
:::

:::proof
**EU.** Let $Z_0 = \emptyset$ and $Z_{k+1} = [\![\psi]\!] \cup ([\![\varphi]\!] \cap \mathrm{pre}(Z_k))$. By induction,
$Z_k$ is the set of states with a path reaching $\psi$ within $k - 1$ steps through $\varphi$-states. Every witness
path has some finite length, so the union of the $Z_k$, which is the least fixpoint, is exactly the set of states
satisfying the EU formula.

**EG.** If $s \models \mathbf{EG}\,\varphi$, the set $Y$ of states with such a path satisfies
$Y \subseteq [\![\varphi]\!] \cap \mathrm{pre}(Y)$ (the next state on the path is again in $Y$), and every such
post-fixed set lies inside the greatest fixpoint. Conversely, if $Z = [\![\varphi]\!] \cap \mathrm{pre}(Z)$, every state
of $Z$ satisfies $\varphi$ and has a successor in $Z$; following successors forever builds a path that stays in $Z$,
witnessing $\mathbf{EG}\,\varphi$.
:::

The rest is derived: $\mathbf{EF}\varphi = \mathbf{E}[\top\, \mathbf{U}\, \varphi]$, $\mathbf{AX}\varphi = \lnot\mathbf{EX}\lnot\varphi$,
$\mathbf{AG}\varphi = \lnot\mathbf{EF}\lnot\varphi$, $\mathbf{AF}\varphi = \lnot\mathbf{EG}\lnot\varphi$. With a smarter
EG (via strongly connected components) the whole check runs in time $O(|\varphi| \cdot (|S| + |R|))$: **linear** in the
system. (LTL model checking is PSPACE-complete in the formula, but also linear in the system.)

:::example CTL properties of Peterson's algorithm and a spin lock
**Problem.** Check four CTL properties of Peterson's algorithm and of a **test-and-set** lock (an atomic "if the lock is
free, take it"): mutual exclusion $\mathbf{AG}\lnot(c_0 \land c_1)$; the reset property $\mathbf{AG}\,\mathbf{EF}\,
\mathit{idle}$ (both idle); $\mathbf{EF}\, c_0$; and the liveness property
$\mathbf{AG}(w_0 \to \mathbf{AF}\, c_0)$ (if thread 0 is waiting, it reaches the critical section on **every** path).

**Plan.** Build the Kripke structure by exploring reachable states, label each state, and evaluate the formulas with
the fixpoint algorithm.

**Solution.**

1. Generate states and edges by BFS, as before.
2. Implement `EX`, `EU` and `EG` on sets; derive the rest.
3. Evaluate each formula and check whether the initial state belongs to its set.

```python run
def peterson(s, p):
    pcs, flags, turn = s
    o, pc = 1 - p, pcs[p]
    def go(newpc, flag=None, t=None):
        f = flags if flag is None else flags[:p] + (flag,) + flags[p + 1:]
        return (pcs[:p] + (newpc,) + pcs[p + 1:], f, turn if t is None else t)
    if pc == "idle": return go("setturn", flag=True)
    if pc == "setturn": return go("wait", t=o)
    if pc == "wait": return go("cs") if (not flags[o] or turn == p) else None
    if pc == "cs": return go("idle", flag=False)

def tas_lock(s, p):                                  # flags[0] is the lock bit
    pcs, (lock, _), turn = s
    def go(newpc, l=lock): return (pcs[:p] + (newpc,) + pcs[p + 1:], (l, False), turn)
    if pcs[p] == "idle": return go("wait")
    if pcs[p] == "wait": return go("cs", True) if not lock else None   # atomic test-and-set
    if pcs[p] == "cs": return go("idle", False)

def kripke(protocol):
    init = (("idle", "idle"), (False, False), 0)
    states, frontier, succ = {init}, [init], {}
    while frontier:
        s = frontier.pop()
        succ[s] = [t for p in (0, 1) if (t := protocol(s, p)) is not None]
        for t in succ[s]:
            if t not in states: states.add(t); frontier.append(t)
    return init, states, succ

def ctl(f, S, succ):
    if callable(f): return {s for s in S if f(s)}                     # atomic proposition
    op = f[0]
    pre = lambda Z: {s for s in S if any(t in Z for t in succ[s])}
    if op == "not": return S - ctl(f[1], S, succ)
    if op == "and": return ctl(f[1], S, succ) & ctl(f[2], S, succ)
    if op == "or": return ctl(f[1], S, succ) | ctl(f[2], S, succ)
    if op == "imp": return (S - ctl(f[1], S, succ)) | ctl(f[2], S, succ)
    if op == "EX": return pre(ctl(f[1], S, succ))
    if op == "EU":
        a, b, Z = ctl(f[1], S, succ), ctl(f[2], S, succ), set()
        while (new := b | (a & pre(Z))) != Z: Z = new                  # least fixpoint
        return Z
    if op == "EG":
        a = ctl(f[1], S, succ); Z = set(S)
        while (new := a & pre(Z)) != Z: Z = new                        # greatest fixpoint
        return Z
    if op == "EF": return ctl(("EU", lambda s: True, f[1]), S, succ)
    if op == "AG": return S - ctl(("EF", ("not", f[1])), S, succ)
    if op == "AF": return S - ctl(("EG", ("not", f[1])), S, succ)
    raise ValueError(op)

c0 = lambda s: s[0][0] == "cs"
c1 = lambda s: s[0][1] == "cs"
w0 = lambda s: s[0][0] == "wait"
idle = lambda s: s[0] == ("idle", "idle")
props = {"AG ~(c0 & c1)        ": ("AG", ("not", ("and", c0, c1))),
         "AG EF idle           ": ("AG", ("EF", idle)),
         "EF c0                ": ("EF", c0),
         "AG (w0 -> AF c0)     ": ("AG", ("imp", w0, ("AF", c0)))}
for proto in (peterson, tas_lock):
    init, S, succ = kripke(proto)
    print(f"{proto.__name__} ({len(S)} states)")
    for name, f in props.items():
        print("   ", name, init in ctl(f, S, succ))
```

**Check.** Both locks are safe and can always return to idle. Only Peterson's algorithm is live: with the spin lock,
thread 1 can take the lock, release it and take it again for ever while thread 0 waits, so some path never reaches
$c_0$ and $\mathbf{AF}\,c_0$ fails. Peterson's algorithm forbids this because a thread entering the protocol gives the
turn away: after thread 1 sets the turn to 0 it must wait, and thread 0 goes in. This property is called **bounded
bypass**: a waiting thread is overtaken at most once.
:::

## Liveness, fairness and the automata-theoretic approach

The spin lock's failure involved a run where thread 1 does all the work. Is that realistic? Sometimes. But consider a
correct protocol and a run where thread 0 is waiting with nothing blocking it and the scheduler simply never runs it
again: every liveness property would fail for a silly reason. Liveness is therefore checked **under fairness
assumptions** about the scheduler:

* **weak fairness**: a thread that is **continuously** enabled from some point on eventually takes a step;
* **strong fairness**: a thread enabled **infinitely often** eventually takes a step.

A liveness counterexample in a finite system is a lasso, so checking "$\mathbf{G}(w_0 \to \mathbf{F} c_0)$ under weak
fairness" means searching for a reachable **cycle** of states in which thread 0 is waiting throughout, and which is
**fair**: each thread either takes a step on the cycle or is disabled somewhere on it. Inside a strongly connected
component (SCC) one cycle can visit every state and edge, so it suffices to examine SCCs.

```python run
import networkx as nx

def peterson(s, p):
    pcs, flags, turn = s
    o, pc = 1 - p, pcs[p]
    def go(newpc, flag=None, t=None):
        f = flags if flag is None else flags[:p] + (flag,) + flags[p + 1:]
        return (pcs[:p] + (newpc,) + pcs[p + 1:], f, turn if t is None else t)
    if pc == "idle": return go("setturn", flag=True)
    if pc == "setturn": return go("wait", t=o)
    if pc == "wait": return go("cs") if (not flags[o] or turn == p) else None
    if pc == "cs": return go("idle", flag=False)

def tas_lock(s, p):
    pcs, (lock, _), turn = s
    def go(newpc, l=lock): return (pcs[:p] + (newpc,) + pcs[p + 1:], (l, False), turn)
    if pcs[p] == "idle": return go("wait")
    if pcs[p] == "wait": return go("cs", True) if not lock else None
    if pcs[p] == "cs": return go("idle", False)

def starvation_under_weak_fairness(protocol, waiting=lambda s: s[0][0] == "wait"):
    init = (("idle", "idle"), (False, False), 0)
    G, todo, seen = nx.DiGraph(), [init], {init}
    while todo:
        s = todo.pop()
        G.add_node(s)
        for p in (0, 1):
            t = protocol(s, p)
            if t is not None:
                G.add_edge(s, t, proc=p)
                if t not in seen: seen.add(t); todo.append(t)
    W = G.subgraph([s for s in G if waiting(s)])        # states where thread 0 is stuck waiting
    for comp in nx.strongly_connected_components(W):
        C = W.subgraph(comp)
        if C.number_of_edges() == 0:
            continue                                     # a single state with no loop is not a cycle
        fair = all(any(d["proc"] == p for _, _, d in C.edges(data=True)) or
                   any(protocol(s, p) is None for s in comp) for p in (0, 1))
        if fair:
            return sorted(comp)
    return None

for proto in (peterson, tas_lock):
    cyc = starvation_under_weak_fairness(proto)
    print(proto.__name__, "starvation-free under weak fairness" if cyc is None else "can starve thread 0:")
    for s in cyc or []:
        print("    cycle state:", s)
```

The spin lock starves thread 0 even under weak fairness: on the cycle, thread 0 is disabled whenever thread 1 holds the
lock, so it is never **continuously** enabled and weak fairness does not help it. Strong fairness would (thread 0 is
enabled infinitely often), and real hardware locks provide neither guarantee, which is why fair locks such as ticket
locks exist.

General LTL model checking uses the **automata-theoretic approach** of Vardi and Wolper (1986). A **Büchi automaton**
is a finite automaton over infinite words that accepts a run when it visits an accepting state infinitely often. Every
LTL formula $\varphi$ can be translated to a Büchi automaton $A_{\lnot\varphi}$ (exponential in $|\varphi|$, which is
fine because formulas are small) accepting exactly the runs violating $\varphi$. Then:

1. build the **product** of the system with $A_{\lnot\varphi}$ (pairs of a system state and an automaton state, moving
   together);
2. search the product for a reachable **accepting cycle**, a lasso through an accepting state;
3. if one exists, its projection onto the system is a counterexample run; if none exists, $\varphi$ holds.

For $\mathbf{G}(w_0 \to \mathbf{F}\, c_0)$ the violation automaton has two states: it waits in $q_0$, guesses the
moment $w_0 \land \lnot c_0$ holds and moves to the accepting $q_1$, where it stays only while $\lnot c_0$. Step 2 is
done on the fly with **nested depth-first search** (Courcoubetis, Vardi, Wolper and Yannakakis), which uses one extra
bit per state; it is the algorithm inside the SPIN model checker (exercise 5). Fairness is added by making the
automaton **generalised Büchi** (several acceptance sets, each visited infinitely often), handled with SCCs as above.

## Fighting state explosion

Explicit enumeration stops at perhaps $10^9$ states. Real designs have $10^{100}$. Four ideas push the frontier.

* **Symbolic model checking.** Represent **sets** of states as formulas instead of lists, and compute $\mathrm{pre}$
  and fixpoints on formulas. Kenneth McMillan's SMV (1992) used **binary decision diagrams** (BDDs), canonical compressed
  forms of Boolean functions, and verified hardware with over $10^{20}$ states.
* **Bounded model checking** (Biere, Cimatti, Clarke and Zhu, 1999). To find a counterexample of length $k$, unroll the
  transition relation $k$ times into one propositional formula and ask a SAT solver:
  $$I(s_0) \land R(s_0, s_1) \land \cdots \land R(s_{k-1}, s_k) \land (\mathit{bad}(s_0) \lor \cdots \lor \mathit{bad}(s_k)).$$
  A model is a trace; increase $k$ until a bug appears or time runs out (exercise 6). BMC finds deep bugs that BDDs
  cannot, but on its own cannot prove absence of bugs beyond depth $k$.
* **Unbounded SAT-based proof.** **k-induction** and Aaron Bradley's **IC3/PDR** (2011) use the SAT solver to build an
  **inductive invariant**: a property $J$ with $I \subseteq J$, $J \cap \mathit{bad} = \emptyset$, and $J$ closed under
  $R$. An inductive invariant proves safety for all depths, and is exactly what you will write by hand for loops in the
  next lesson.
* **Reduction and abstraction.** **Partial-order reduction** explores only one order of independent steps (two threads
  touching different variables). **Symmetry reduction** treats identical processes as interchangeable. **Abstraction**
  checks a smaller over-approximating model; **CEGAR** (counterexample-guided abstraction refinement) refines it when a
  counterexample turns out to be spurious.

In practice engineers write models in a specification language and let a tool do the search. Here is Peterson's
algorithm in **TLA+**, Leslie Lamport's language, used by engineers to check distributed systems designs before
writing code. `WF_vars(Proc(p))` asserts weak fairness for each process, and `~>` is "leads to"
($\mathbf{G}(P \to \mathbf{F}Q)$).

```text
------------------------------ MODULE Peterson ------------------------------
VARIABLES pc, flag, turn
vars == <<pc, flag, turn>>
Procs == {0, 1}
Other(p) == 1 - p

Init == /\ pc = [p \in Procs |-> "idle"]
        /\ flag = [p \in Procs |-> FALSE]
        /\ turn = 0

SetFlag(p) == /\ pc[p] = "idle"
              /\ flag' = [flag EXCEPT ![p] = TRUE]
              /\ pc' = [pc EXCEPT ![p] = "setturn"]
              /\ UNCHANGED turn
SetTurn(p) == /\ pc[p] = "setturn"
              /\ turn' = Other(p)
              /\ pc' = [pc EXCEPT ![p] = "wait"]
              /\ UNCHANGED flag
Enter(p)   == /\ pc[p] = "wait"
              /\ (~flag[Other(p)] \/ turn = p)
              /\ pc' = [pc EXCEPT ![p] = "cs"]
              /\ UNCHANGED <<flag, turn>>
Exit(p)    == /\ pc[p] = "cs"
              /\ flag' = [flag EXCEPT ![p] = FALSE]
              /\ pc' = [pc EXCEPT ![p] = "idle"]
              /\ UNCHANGED turn

Proc(p) == SetFlag(p) \/ SetTurn(p) \/ Enter(p) \/ Exit(p)
Next == \E p \in Procs : Proc(p)
Spec == Init /\ [][Next]_vars /\ \A p \in Procs : WF_vars(Proc(p))

MutualExclusion == ~(pc[0] = "cs" /\ pc[1] = "cs")
StarvationFree == \A p \in Procs : (pc[p] = "wait") ~> (pc[p] = "cs")
=============================================================================
```

Running the TLC model checker with `MutualExclusion` as an invariant and `StarvationFree` as a property reports, in
abridged form:

```text
Model checking completed. No error has been found.
35 states generated, 20 distinct states found, 0 states left on queue.
```

The 20 distinct states are the 20 our Python checker found. Change `Enter` to the check-then-set protocol and TLC
prints an error trace for the invariant, state by state, just as the BFS did.

:::warning Common mistakes
1. **Checking liveness without fairness, or with the wrong fairness.** Without fairness almost every liveness property
   fails because of a scheduler that stops a thread. With too much (strong fairness that the real scheduler does not
   provide) you may "prove" a property the implementation violates.
2. **Confusing $\mathbf{AF}\mathbf{AG}\,p$ with $\mathbf{FG}\,p$.** They differ; CTL and LTL are incomparable. Read each
   path quantifier as "on all possible futures from here" or "on some".
3. **Forgetting deadlocks.** In a state with no successors there are no infinite paths, so $\mathbf{AG}$ and
   $\mathbf{AF}$ hold vacuously there. Check deadlock freedom separately, or add a self-loop and a `deadlock` label.
4. **Atomicity in the model that the code does not have.** Writing "check the flag and raise mine" as one step hides
   the very interleaving that breaks check-then-set. Each model step should match one atomic action of the real system.
5. **Trusting a bounded result as a proof.** BMC to depth 20 says nothing about depth 21, unless you know the
   system's diameter or prove an inductive invariant.
6. **Mistaking "no counterexample" for "correct code".** The model checker verified the **model**. If the model leaves
   out a behaviour of the implementation (a timeout, a crash, message reordering), the guarantee does not cover it.
:::

:::quiz Quick check
- q: 'Which of these are safety properties? Select all that apply.'
  type: multi
  options: ['$\mathbf{G}\,\lnot(c_0 \land c_1)$', '$\mathbf{G}(r \to \mathbf{F} g)$', '"The balance never goes negative"', '$\mathbf{G}\mathbf{F}\,p$']
  answer: [A, C]
  solution: |
    1. A and C say a bad state never occurs; any violation has a finite bad prefix: safety.
    2. B: a request with no grant **yet** can still be granted later, so no finite prefix violates it: liveness.
    3. D: every finite prefix can be extended by visiting $p$ again: liveness.
    4. So **A and C**.
- q: 'On the lasso $u = \{p\}$, $v = (\{q\}, \emptyset)$ (prefix one letter, loop two letters), which LTL formula holds at position 0?'
  options: ['$\mathbf{G}\mathbf{F}\,q$', '$\mathbf{F}\mathbf{G}\,q$', '$\mathbf{G}\mathbf{F}\,p$', '$\mathbf{G}\,q$']
  answer: A
  solution: |
    1. The run is $\{p\}, \{q\}, \emptyset, \{q\}, \emptyset, \dots$
    2. $q$ recurs in every loop iteration, so $\mathbf{GF}\,q$ holds: **A**.
    3. B fails because $\emptyset$ (no $q$) also recurs. C fails because $p$ appears only once. D fails at position 0.
- q: 'Which CTL fixpoint characterises $\mathbf{EG}\,\varphi$?'
  options: ['The greatest fixpoint of $Z \mapsto [\![\varphi]\!] \cap \mathrm{pre}(Z)$', 'The least fixpoint of $Z \mapsto [\![\varphi]\!] \cap \mathrm{pre}(Z)$', 'The least fixpoint of $Z \mapsto [\![\varphi]\!] \cup \mathrm{pre}(Z)$', 'The greatest fixpoint of $Z \mapsto [\![\varphi]\!] \cup \mathrm{pre}(Z)$']
  answer: A
  solution: |
    1. EG asks for an infinite path staying in $\varphi$: states in $\varphi$ with a successor that again has such a path.
    2. That is a greatest fixpoint of intersection with pre: **A**. Starting from all states and removing states that cannot continue.
    3. B's least fixpoint is the empty set. C is the least fixpoint for EF-like reachability, not EG. D is trivially all states.
- q: 'Why does the test-and-set lock starve a thread even under weak fairness?'
  options: ['The waiting thread is disabled whenever the other holds the lock, so it is never continuously enabled', 'Weak fairness only applies to deadlocked states', 'The lock violates mutual exclusion', 'The model has no cycles']
  answer: A
  solution: |
    1. Weak fairness only forces a step from a thread that stays enabled from some point on.
    2. On the starving cycle, thread 0 is disabled each time thread 1 holds the lock, so weak fairness never applies: **A**.
    3. B is not what weak fairness means. C is false: the lock is safe. D is false: the counterexample is a cycle.
:::

## Exercises

:::exercise [easy] Shortest counterexample
Write `find_bad(init, succ, bad)`: explore by BFS from the initial state `init`, using the function `succ(state)` that
returns a list of successor states, and return the shortest list of states from `init` to a state where `bad(state)` is
true, or `None` if no bad state is reachable.

```python starter
from collections import deque

def find_bad(init, succ, bad):
    pass
```

```python tests
# a counter modulo 10 that can add 3 or add 4
succ = lambda n: [(n + 3) % 10, (n + 4) % 10]
path = find_bad(0, succ, lambda n: n == 5)
assert path is not None and path[0] == 0 and path[-1] == 5
assert all(b in succ(a) for a, b in zip(path, path[1:])), "consecutive states must be transitions"
assert len(path) == 5, "the shortest route to 5 takes four steps, so the path has five states"
assert find_bad(0, lambda n: [(n + 2) % 10], lambda n: n % 2 == 1) is None, "odd numbers are unreachable"
assert find_bad(7, succ, lambda n: n == 7) == [7]
```

:::solution
```python
from collections import deque

def find_bad(init, succ, bad):
    parent, queue = {init: None}, deque([init])
    while queue:
        s = queue.popleft()
        if bad(s):
            path = []
            while s is not None:
                path.append(s)
                s = parent[s]
            return path[::-1]
        for t in succ(s):
            if t not in parent:
                parent[t] = s
                queue.append(t)
    return None
```
BFS visits states in order of distance from `init`, so the first bad state found has a shortest path, and the parent
pointers reconstruct it. Here three steps add at most $12$ and reach only $\{9, 0, 1, 2\}$, so 5 needs four steps
(for example $0 \to 3 \to 7 \to 1 \to 5$, since $3 + 4 + 4 + 4 = 15$), and the path has five states. Marking states
when they are **enqueued**, not when they are expanded, keeps each state in the queue at most once.
:::
:::

:::exercise [easy] Backward reachability: EF
Write `ef(states, succ, target)` returning the set of states satisfying $\mathbf{EF}\,\mathit{target}$, where `succ` is
a dict from state to a list of successors and `target` is a set. Compute it as a least fixpoint: start from `target`
and repeatedly add predecessors.

```python starter
def ef(states, succ, target):
    pass
```

```python tests
S = {1, 2, 3, 4, 5}
succ = {1: [2], 2: [3], 3: [3], 4: [5], 5: [4]}
assert ef(S, succ, {3}) == {1, 2, 3}
assert ef(S, succ, {4}) == {4, 5}
assert ef(S, succ, set()) == set()
assert ef(S, succ, {1}) == {1}, "nothing leads back to 1"
```

:::solution
```python
def ef(states, succ, target):
    Z = set(target)
    while True:
        new = Z | {s for s in states if any(t in Z for t in succ[s])}
        if new == Z:
            return Z
        Z = new
```
Iteration $k$ adds the states that reach the target in exactly $k$ steps, so the loop stops after at most $|S|$ rounds.
An efficient version walks predecessor lists from a work queue instead of rescanning all states, which makes it linear
in $|S| + |R|$. $\mathbf{AG}\,\varphi$ is the complement of $\mathbf{EF}\,\lnot\varphi$, so this same function checks
invariants backwards.
:::
:::

:::exercise [medium] LTL on lassos
Write `ltl_holds(f, prefix, loop)` for the lasso word `prefix + loop + loop + ...`, where each letter is a set of
proposition names and `loop` is non-empty. Formulas: a string (proposition), `("true",)`, `("not", f)`, `("and", f, g)`,
`("or", f, g)`, `("X", f)`, `("U", f, g)`, `("F", f)`, `("G", f)`, and also **release** `("R", f, g)`, the dual of until:
$\varphi\, \mathbf{R}\, \psi \equiv \lnot(\lnot\varphi\, \mathbf{U}\, \lnot\psi)$.

```python starter
def ltl_holds(f, prefix, loop):
    pass
```

```python tests
a, b = "a", "b"
assert ltl_holds(("G", ("F", a)), [], [{a}, set()])
assert not ltl_holds(("F", ("G", a)), [], [{a}, set()])
assert ltl_holds(("F", ("G", a)), [set(), set()], [{a}])
assert ltl_holds(("U", a, b), [{a}, {a}], [{b}])
assert not ltl_holds(("U", a, b), [{a}, set()], [{b}]), "a must hold until b"
assert not ltl_holds(("U", a, b), [], [{a}]), "until requires b eventually"
assert ltl_holds(("R", a, b), [], [{b}]), "release: b may hold for ever"
assert ltl_holds(("R", a, b), [{b}, {a, b}], [set()])
assert not ltl_holds(("R", a, b), [{b}, set()], [{a, b}])
assert ltl_holds(("X", ("X", b)), [{a}], [set(), {b}])
assert ltl_holds(("G", ("or", ("not", a), ("X", b))), [], [{a}, {b}])
```

:::hint
Compute, for each subformula, the set of positions $0, \dots, |u| + |v| - 1$ where it holds, with the successor of the
last position being $|u|$. For until, iterate $Z := [\![\psi]\!] \cup \{i \in [\![\varphi]\!] : \mathrm{next}(i) \in Z\}$
from the empty set until it stops changing (a least fixpoint, so a $\psi$ that never comes is not "assumed").
Release then follows from its definition.
:::

:::solution
```python
def ltl_holds(f, prefix, loop):
    word = list(prefix) + list(loop)
    n, start = len(word), len(prefix)
    nxt = lambda i: i + 1 if i + 1 < n else start
    ALL = set(range(n))
    def ev(f):
        if isinstance(f, str): return {i for i in range(n) if f in word[i]}
        op = f[0]
        if op == "true": return set(ALL)
        if op == "not": return ALL - ev(f[1])
        if op == "and": return ev(f[1]) & ev(f[2])
        if op == "or": return ev(f[1]) | ev(f[2])
        if op == "X":
            a = ev(f[1]); return {i for i in range(n) if nxt(i) in a}
        if op == "U":
            a, b, Z = ev(f[1]), ev(f[2]), set()
            while True:
                new = b | {i for i in a if nxt(i) in Z}
                if new == Z: return Z
                Z = new
        if op == "R": return ev(("not", ("U", ("not", f[1]), ("not", f[2]))))
        if op == "F": return ev(("U", ("true",), f[1]))
        if op == "G": return ALL - ev(("F", ("not", f[1])))
        raise ValueError(op)
    return 0 in ev(f)
```
The least fixpoint is essential for until: on the loop, a position whose successor chain cycles through $\varphi$-states
without ever meeting $\psi$ must **not** satisfy $\varphi\, \mathbf{U}\, \psi$. Starting from the empty set only adds
positions with a finite path to $\psi$. A greatest fixpoint would give **weak until** ($\varphi\,\mathbf{W}\,\psi$),
which also accepts "$\varphi$ for ever".
:::
:::

:::exercise [medium] All-paths operators: AU and AF
Write `au(states, succ, a, b)` returning the set of states satisfying $\mathbf{A}[a\, \mathbf{U}\, b]$ (on every path,
$a$ holds until $b$ does, and $b$ does eventually), for a Kripke structure in which every state has at least one
successor. `a` and `b` are sets. Then write `af(states, succ, b)`.

```python starter
def au(states, succ, a, b):
    pass

def af(states, succ, b):
    pass
```

```python tests
S = {0, 1, 2, 3}
succ = {0: [1, 2], 1: [3], 2: [2], 3: [3]}
assert af(S, succ, {3}) == {1, 3}, "0 can loop in 2 for ever"
assert af(S, succ, {2, 3}) == {0, 1, 2, 3}
assert au(S, succ, {0, 1}, {3}) == {1, 3}
assert au(S, succ, {0}, {1, 2}) == {0, 1, 2}
assert au(S, succ, set(), {3}) == {3}
succ2 = {0: [1], 1: [0], 2: [0], 3: [3]}
assert af({0, 1, 2, 3}, succ2, {0}) == {0, 1, 2}
```

:::hint
$\mathbf{A}[a\,\mathbf{U}\,b]$ is the least fixpoint of $Z \mapsto b \cup (a \cap \{s : \text{all successors of } s
\text{ are in } Z\})$. Note "all successors", not "some". $\mathbf{AF}\,b = \mathbf{A}[\top\,\mathbf{U}\,b]$.
:::

:::solution
```python
def au(states, succ, a, b):
    Z = set()
    while True:
        new = set(b) | {s for s in a if all(t in Z for t in succ[s])}
        if new == Z:
            return Z
        Z = new

def af(states, succ, b):
    return au(states, succ, set(states), b)
```
A state is added once **every** successor is already known to reach $b$ through $a$-states. Because every state has a
successor, "all successors in $Z$" is never vacuously true, which is why the deadlock warning in the lesson matters:
a dead state would satisfy any $\mathbf{AU}$. You could equally compute $\mathbf{AF}\,b = \lnot\mathbf{EG}\,\lnot b$ with
a greatest fixpoint; the two answers agree (a good self-test).
:::
:::

:::exercise [hard] Nested depth-first search
Write `accepting_lasso(init, succ, accepting)`: return `True` if some infinite path from `init` visits an accepting
state infinitely often (that is, a reachable cycle passes through an accepting state), using **nested DFS**. The outer
DFS explores states; when it finishes an accepting state $s$ (in post-order), an inner DFS looks for a path back to $s$.
States visited by any inner search are not searched again by later inner searches. Use iterative DFS or a raised
recursion limit, as graphs may have a few thousand states.

```python starter
def accepting_lasso(init, succ, accepting):
    pass
```

```python tests
import random, sys
import networkx as nx
sys.setrecursionlimit(10000)
def reference(init, succ, acc):
    G, todo, seen = nx.DiGraph(), [init], {init}
    while todo:
        s = todo.pop(); G.add_node(s)
        for t in succ(s):
            G.add_edge(s, t)
            if t not in seen: seen.add(t); todo.append(t)
    for comp in nx.strongly_connected_components(G):
        if (len(comp) > 1 or any(G.has_edge(s, s) for s in comp)) and any(acc(s) for s in comp):
            return True
    return False
rng = random.Random(9)
for _ in range(200):
    n = rng.randint(1, 9)
    edges = {i: rng.sample(range(n), rng.randint(0, min(3, n))) for i in range(n)}
    accset = set(rng.sample(range(n), rng.randint(0, n)))
    succ = lambda s, e=edges: e[s]
    acc = lambda s, a=accset: s in a
    assert accepting_lasso(0, succ, acc) == reference(0, succ, acc), (edges, accset)
chain = lambda s: [s + 1] if s < 3000 else [2990]
assert accepting_lasso(0, chain, lambda s: s == 2995)
assert not accepting_lasso(0, chain, lambda s: s == 10)
```

:::hint
Recursion: `dfs1(s)` marks `s`, recurses into unvisited successors, and **after** them, if `s` is accepting, calls
`dfs2(s, seed=s)`. `dfs2(t, seed)` marks `t` in a second visited set; if any successor of `t` is the seed, a cycle is
found; otherwise it recurses into successors not in the second set. The post-order is what makes sharing the second
visited set between inner searches correct.
:::

:::solution
```python
import sys

def accepting_lasso(init, succ, accepting):
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))
    visited1, visited2 = set(), set()
    class Found(Exception):
        pass
    def dfs2(t, seed):
        visited2.add(t)
        for u in succ(t):
            if u == seed:
                raise Found
            if u not in visited2:
                dfs2(u, seed)
    def dfs1(s):
        visited1.add(s)
        for t in succ(s):
            if t not in visited1:
                dfs1(t)
        if accepting(s):
            dfs2(s, s)                        # post-order: all states below s are finished
    try:
        dfs1(init)
    except Found:
        return True
    return False
```
Why can the inner searches share `visited2`? Suppose an inner search from accepting $s_1$ visited state $t$ without
closing a cycle, and a later inner search from $s_2$ reaches $t$. If $t$ could reach $s_2$, then (by the post-order of
the outer search) $s_2$ would have been reachable from $s_1$'s inner search too, and a careful case analysis shows that
the cycle through $s_2$ would already have been found earlier. So every state is visited at most twice in total, and
the whole check is linear in the size of the product. SPIN runs exactly this on the product of a system with a Büchi
automaton, generating states on the fly so that a counterexample is often found before the full state space is built.
:::
:::

:::exercise [hard] Bounded model checking with SAT
A system has `n` Boolean state variables. State variables at time $t$ are numbered $tn + 1, \dots, tn + n$. `init`
is a CNF over variables $1..n$ (time 0), `trans` a CNF over $1..2n$ (current state $1..n$, next state $n+1..2n$), and
`bad` a CNF over $1..n$. Write `bmc(n, init, trans, bad, k)` that returns the shortest counterexample of length at most
$k$ steps as a list of states (each a tuple of $n$ bools), or `None`. For each depth $d = 0, 1, \dots, k$, build
$I(s_0) \land R(s_0,s_1) \land \cdots \land R(s_{d-1}, s_d) \land \mathit{bad}(s_d)$ by **shifting** variable numbers,
and solve it. A small DPLL is provided.

```python starter
def dpll(clauses, a=None):
    a = dict(a or {})
    while True:
        unit = None
        for c in clauses:
            if any(a.get(abs(l)) == (l > 0) for l in c): continue
            free = [l for l in c if abs(l) not in a]
            if not free: return None
            if len(free) == 1: unit = free[0]; break
        if unit is None: break
        a[abs(unit)] = unit > 0
    for c in clauses:
        if not any(a.get(abs(l)) == (l > 0) for l in c):
            l = next(l for l in c if abs(l) not in a)
            for b in (l > 0, l < 0):
                r = dpll(clauses, {**a, abs(l): b})
                if r is not None: return r
            return None
    return a

def bmc(n, init, trans, bad, k):
    pass
```

```python tests
# 3-bit counter x0 (low), x1, x2: next = current + 1 mod 8. Encode next-bit equations as CNF.
def xor_eq(z, a, b):         # z <-> a xor b
    return [[-z, a, b], [-z, -a, -b], [z, -a, b], [z, a, -b]]
def and_eq(z, a, b):
    return [[-z, a], [-z, b], [z, -a, -b]]
n = 3
init = [[-1], [-2], [-3]]                       # start at 0
# y0 = ~x0 ; y1 = x1 xor x0 ; y2 = x2 xor (x1 & x0) -- needs an auxiliary, so use a direct CNF for y2:
trans = [[4, 1], [-4, -1]] + xor_eq(5, 2, 1) + \
        [[-6, 3, 1], [-6, 3, 2], [-6, -3, -1, -2], [6, -3, 1], [6, -3, 2], [6, 3, -1, -2]]
bad = [[1], [2], [3]]                            # reach 7
trace = bmc(n, init, trans, bad, 10)
assert trace is not None and len(trace) == 8, f"7 is reached after 7 steps, got {trace}"
assert trace[0] == (False, False, False) and trace[-1] == (True, True, True)
vals = [s[0] + 2 * s[1] + 4 * s[2] for s in trace]
assert vals == list(range(8)), vals
assert bmc(n, init, trans, bad, 6) is None, "not reachable within 6 steps"
stuck = [[-4], [-5], [-6]]                       # next state is always 0
assert bmc(n, init, stuck, bad, 5) is None
assert bmc(n, init, trans, [[-1], [-2], [-3]], 3) == [(False, False, False)], "depth 0 counterexample"
```

:::hint
A clause over variables $1..2n$ is shifted to time $t$ by adding $tn$ to each variable's absolute value (keeping the
sign). `init` is used at time 0, `trans` at times $0..d-1$, `bad` at time $d$. Read state $t$ off the model as the
values of variables $tn+1..tn+n$, treating unassigned ones as `False`.
:::

:::solution
```python
def dpll(clauses, a=None):
    a = dict(a or {})
    while True:
        unit = None
        for c in clauses:
            if any(a.get(abs(l)) == (l > 0) for l in c): continue
            free = [l for l in c if abs(l) not in a]
            if not free: return None
            if len(free) == 1: unit = free[0]; break
        if unit is None: break
        a[abs(unit)] = unit > 0
    for c in clauses:
        if not any(a.get(abs(l)) == (l > 0) for l in c):
            l = next(l for l in c if abs(l) not in a)
            for b in (l > 0, l < 0):
                r = dpll(clauses, {**a, abs(l): b})
                if r is not None: return r
            return None
    return a

def bmc(n, init, trans, bad, k):
    def shift(cnf, t):
        return [[(abs(l) + t * n) * (1 if l > 0 else -1) for l in c] for c in cnf]
    for d in range(k + 1):
        f = list(init)
        for t in range(d):
            f += shift(trans, t)
        f += shift(bad, d)
        m = dpll(f)
        if m is not None:
            return [tuple(m.get(t * n + i, False) for i in range(1, n + 1)) for t in range(d + 1)]
    return None
```
Increasing the depth one step at a time makes the first counterexample found a shortest one. Real BMC tools solve the
sequence of formulas **incrementally**, adding the new transition copy and replacing the bad-state constraint by an
assumption, so learnt clauses carry over from depth to depth. If no counterexample exists up to the system's
**recurrence diameter** (the longest loop-free path), none exists at all, but that diameter is usually far too large to
reach, which is why IC3 and k-induction exist.
:::
:::

:::summary
- A **transition system** (with labels, a **Kripke structure**) models a concurrent program; states combine program
  counters and shared variables, and **state explosion** is the central difficulty.
- **Invariants** are checked by exhaustive BFS, which also yields **shortest counterexamples**; check deadlock freedom
  separately.
- **LTL** ($\mathbf{X}, \mathbf{U}, \mathbf{F}, \mathbf{G}$) describes runs; **CTL** pairs each temporal operator with
  $\mathbf{A}$ or $\mathbf{E}$ and describes the computation tree. They are incomparable. **Safety** violations have
  finite prefixes; **liveness** violations are infinite and, in finite systems, **lassos**.
- CTL model checking computes state sets bottom-up with **fixpoints**: EU least, EG greatest; linear in the system.
- Liveness needs **fairness**; a violation is a reachable **fair cycle**. General LTL checking builds the product with a
  **Büchi automaton** for the negated property and searches for an accepting cycle with **nested DFS**.
- Beyond explicit search: **BDD-based symbolic** checking, **bounded model checking** with SAT, **IC3/PDR** and
  k-induction, **partial-order** and **symmetry reduction**, and **CEGAR**. Specification languages such as TLA+ with the
  TLC checker put this into engineers' hands.
:::
