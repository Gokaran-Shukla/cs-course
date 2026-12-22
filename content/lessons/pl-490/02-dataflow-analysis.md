---
title: "Dataflow analysis"
minutes: 110
objectives:
  - "Define lattices, monotone transfer functions and fixed points, and explain why a worklist solver terminates with the least fixed point"
  - "Distinguish the meet-over-all-paths solution from the maximal fixed point, and recognise distributive frameworks where they coincide"
  - "Formulate an analysis as abstract interpretation with abstraction and concretisation maps, and derive the best abstract transformer"
  - "Implement interval analysis with widening and narrowing, and use it to remove bounds checks"
---

Java, C#, Rust and Swift all check array indices at run time: `a[i]` first tests
`0 <= i < a.length` and throws or panics otherwise. In a tight loop those tests can cost a large
fraction of the running time, so every serious compiler for these languages tries to prove them
unnecessary. Take `for (i = 0; i < 100; i++) a[i] = 0;` with an array of 100 elements. You can see
at a glance that `i` stays between 0 and 99. But an analysis that simply runs the loop in its head
needs 100 rounds to discover this, and for `i < n` with unknown `n` it would never stop at all.
This lesson builds the theory that tells you exactly when a dataflow analysis terminates, what its
answer means, and how to make it terminate on purpose, quickly, without giving up the precision
that removes the check.

## Lattices and the monotone framework

pl-390 introduced the dataflow framework: a direction, a set of facts, a meet operator, transfer
functions, and a worklist that iterates to a fixed point. Here we make the mathematics precise,
because the precise version tells you what can go wrong.

A **partial order** $(L, \sqsubseteq)$ is a set with a reflexive, antisymmetric, transitive
relation. Read $a \sqsubseteq b$ as "$a$ is more precise than $b$" or "$a$ says more than $b$". A
**join** $a \sqcup b$ is the least upper bound of $a$ and $b$; a **meet** $a \sqcap b$ is the
greatest lower bound. A **lattice** has both for every pair; a **complete lattice** has them for
every subset, and so has a least element $\bot$ and a greatest element $\top$.

Two conventions exist, and the literature uses both. The classical dataflow books (and pl-390) put
the "no information yet" value at the top and *meet* at join points. Abstract interpretation, which
this lesson follows from here on, turns the picture upside down: $\bot$ means "no value can reach
here" (unreachable), facts *grow* as more paths are considered, and paths are combined with
**join**. The two views are mirror images; nothing of substance changes.

| Analysis | Lattice elements | Order | Join | Height |
|---|---|---|---|---|
| Reaching definitions | sets of definitions | $\subseteq$ | $\cup$ | number of definitions + 1 |
| Constant propagation (one variable) | $\bot$, each integer, $\top$ | flat | equal or $\top$ | 3 |
| Signs | $\bot$, $-$, $0$, $+$, $\top$ | flat | equal or $\top$ | 3 |
| Intervals | $\bot$ and $[l, h]$ with $l \le h$ | containment | hull | **infinite** |

The **height** of a lattice is the length of its longest strictly increasing chain. It is the key
number for termination.

A **dataflow framework** consists of a lattice $L$, a CFG, and for each edge (or instruction) a
**transfer function** $f: L \to L$. The framework is **monotone** if every transfer function is:
$a \sqsubseteq b \Rightarrow f(a) \sqsubseteq f(b)$. Monotonicity says "if you know more going in,
you know at least as much coming out", and every sensible analysis has it.

The analysis seeks an assignment of a fact $X_v$ to each program point $v$ satisfying

$$X_{\text{entry}} \sqsupseteq \iota, \qquad X_v \;\sqsupseteq\; \bigsqcup_{(u,v,s)} f_s(X_u),$$

where $\iota$ is the fact at entry. Collect all the $X_v$ into one vector $X$, and the system is
$X = F(X)$ for one monotone function $F$ on the product lattice. Two theorems then do the work.

:::theorem Fixed points of monotone functions
1. (**Knaster and Tarski**) A monotone function on a complete lattice has a least fixed point.
2. (**Kleene**) If the lattice has finite height $h$, the chain $\bot \sqsubseteq F(\bot)
   \sqsubseteq F(F(\bot)) \sqsubseteq \dots$ becomes stationary after at most $h$ steps per
   variable, at the least fixed point.
:::

The worklist algorithm is a clever way of computing Kleene's chain: instead of recomputing every
$X_v$ each round, it recomputes only the points whose inputs changed. Each point's value can
increase at most $h$ times, and each increase puts its successors back on the list, so the total
work is $O(h \cdot |E|)$ transfer-function applications. The order in which points are taken from
the worklist changes the speed (reverse postorder is best for forward problems) but never the
answer: the least fixed point is unique.

```python run
from collections import deque

def solve(nodes, edges, entry, init, bottom, join, transfer, widen=None, widen_at=()):
    """Forward worklist solver for a monotone framework on an edge-labelled CFG.
    edges: (u, v, stmt). Returns the least fixed point (or a post-fixed point with widening)."""
    out = {n: [] for n in nodes}
    for u, v, s in edges:
        out[u].append((v, s))
    state = {n: bottom for n in nodes}
    state[entry] = init
    work, queued, steps = deque([entry]), {entry}, 0
    while work:
        u = work.popleft(); queued.discard(u); steps += 1
        for v, s in out[u]:
            new = join(state[v], transfer(s, state[u]))
            if widen and v in widen_at:
                new = widen(state[v], new)
            if new != state[v]:
                state[v] = new
                if v not in queued:
                    work.append(v); queued.add(v)
    return state, steps

# ---- analysis 1: reaching definitions (powerset lattice, join = union) ----
# statements are ("set", var, label) here: we only care which definition reaches
def rd_transfer(stmt, facts):
    if stmt[0] != "set": return facts
    _, var, label = stmt
    return frozenset(d for d in facts if d[0] != var) | {(var, label)}

#  0 --x=1 (d1)--> 1 --y=x (d2)--> 2 ; 2 --assume--> 3 --x=x+1 (d3)--> 1 ; 2 --assume--> 4
edges = [(0, 1, ("set", "x", "d1")), (1, 2, ("set", "y", "d2")), (2, 3, ("assume",)),
         (3, 1, ("set", "x", "d3")), (2, 4, ("assume",))]
state, steps = solve(range(5), edges, 0, frozenset(), frozenset(),
                     lambda a, b: a | b, rd_transfer)
for n in range(5):
    print(f"point {n}: reaching", sorted(state[n]))
print("worklist steps:", steps)
```

The solver is written once and knows nothing about reaching definitions: it is given a lattice
(bottom and join) and a transfer function. Every analysis in this lesson is an instance of it.

## Meet over paths and maximal fixed points

What answer do we *want*? Every execution follows some path through the CFG. The ideal fact at
point $v$ is the join, over all paths from the entry to $v$, of the transfer functions composed
along that path:

$$\mathrm{MOP}(v) = \bigsqcup_{p \,=\, e_1 \dots e_k \text{ from entry to } v} f_{e_k} \circ \dots \circ f_{e_1}(\iota).$$

This is the **meet-over-all-paths** solution (the name comes from the meet convention). It is
usually uncomputable, because loops make the set of paths infinite. The worklist solver computes
instead the least fixed point, traditionally called the **maximal fixed point** (MFP), which joins
facts *at every merge point* and then continues. Kildall (1973) and Kam and Ullman (1977)
established how the two relate.

* For monotone frameworks, MFP is **sound** with respect to MOP: $\mathrm{MOP}(v) \sqsubseteq
  \mathrm{MFP}(v)$. The fixed point may say less than the ideal, never something false.
* If every transfer function is **distributive**, $f(a \sqcup b) = f(a) \sqcup f(b)$, then
  $\mathrm{MFP} = \mathrm{MOP}$: joining early loses nothing.

The "gen/kill" analyses of pl-390 (liveness, reaching definitions, available expressions) have
transfer functions of the form $f(X) = (X \setminus \mathit{kill}) \cup \mathit{gen}$, which are
distributive, so for them the fixed point *is* the ideal answer. Constant propagation is the
standard example where it is not.

```python run
# Constant propagation: an environment maps each variable to BOT (no value), an int, or TOP.
BOT, TOP = "BOT", "TOP"
def join1(a, b):
    if a == BOT: return b
    if b == BOT: return a
    return a if a == b else TOP
def join_env(e1, e2):
    if e1 is None: return e2          # None: this point is unreachable (the bottom environment)
    if e2 is None: return e1
    return {v: join1(e1.get(v, BOT), e2.get(v, BOT)) for v in set(e1) | set(e2)}
def ev(e, env):
    if isinstance(e, int): return e
    if isinstance(e, str): return env.get(e, TOP)
    op, a, b = e
    a, b = ev(a, env), ev(b, env)
    if BOT in (a, b): return BOT
    if TOP in (a, b): return TOP
    return {"+": a + b, "*": a * b, "-": a - b}[op]
def transfer(stmt, env):
    if env is None or stmt[0] != "set": return env
    return {**env, stmt[1]: ev(stmt[2], env)}

#        c?   a=1  b=2
#   0 ------>1--->2---->5 --x=a+b--> 6
#    \------>3--->4----/
#       !c    a=2  b=1
edges = [(0, 1, ("assume",)), (1, 2, ("set", "a", 1)), (2, 5, ("set", "b", 2)),
         (0, 3, ("assume",)), (3, 4, ("set", "a", 2)), (4, 5, ("set", "b", 1)),
         (5, 6, ("set", "x", ("+", "a", "b")))]

# MFP: join at every merge point, then continue (what the worklist solver computes)
state = {n: None for n in range(7)}; state[0] = {}
for u, v, s in edges:                       # this graph is acyclic and edges are in order
    state[v] = join_env(state[v], transfer(s, state[u]))
print("MFP at 6:", dict(sorted(state[6].items())))

# MOP: push the facts along each complete path separately, join only at the very end
def paths(u, target):
    if u == target: yield []; return
    for e in edges:
        if e[0] == u:
            for rest in paths(e[1], target): yield [e] + rest
mop = None
for p in paths(0, 6):
    env = {}
    for _, _, s in p: env = transfer(s, env)
    print("  path", [e[1] for e in p], "->", dict(sorted(env.items())))
    mop = join_env(mop, env)
print("MOP at 6:", dict(sorted(mop.items())))
```

Along each path, `a + b` is 3. But at the merge point, the solver forgets *which* `a` went with
which `b`: it knows only that `a` is 1 or 2 and `b` is 1 or 2, so `a + b` might be anything from 2
to 4. The transfer function for `x = a + b` is not distributive: applying it to the joined
environment gives $\top$, while joining its results on the two environments gives 3. The
information that was lost is a *relation* between variables ($a + b = 3$), which a domain that
tracks each variable separately cannot express. **Relational domains** such as octagons (Miné,
2006, which track constraints $\pm x \pm y \le c$) and convex polyhedra (Cousot and Halbwachs,
1978) recover such facts, at a higher cost per operation.

:::example Is MFP exact here?
**Problem.** Liveness is a backward analysis with $f_B(X) = \mathit{use}_B \cup (X \setminus
\mathit{def}_B)$ and join $\cup$. Show that its MFP solution equals its MOP solution.

**Plan.** Show that each transfer function is distributive; then the Kam-Ullman theorem applies.

**Solution.**

1. Take any two sets $X$ and $Y$. Then
   $f_B(X \cup Y) = \mathit{use}_B \cup ((X \cup Y) \setminus \mathit{def}_B)$.
2. Set difference distributes over union: $(X \cup Y) \setminus D = (X \setminus D) \cup (Y \setminus D)$.
3. So $f_B(X \cup Y) = \mathit{use}_B \cup (X \setminus \mathit{def}_B) \cup (Y \setminus
   \mathit{def}_B) = f_B(X) \cup f_B(Y)$, because union is idempotent ($\mathit{use}_B$ appears in
   both and is merged).
4. Compositions of distributive functions are distributive, so the theorem applies to every path.

**Check.** Intuitively, a variable is live at a point if it is live along *some* path, and
union-ing early or late cannot change "some path". Contrast constant propagation, where a fact is
about the *combination* of two variables, which merging breaks apart.
:::

## Abstract interpretation

Why is MFP sound at all, and how do you design a new analysis so that it is? **Abstract
interpretation**, introduced by Patrick and Radhia Cousot in 1977, answers both questions by
relating every analysis to the program's real behaviour.

The **concrete domain** is $\mathcal{P}(\mathit{States})$, sets of possible program states, ordered by
$\subseteq$. The **collecting semantics** gives, at each point, the set of states that can occur
there in some execution: the exact but uncomputable answer. An **abstract domain** $A$ is a lattice
of finite descriptions, linked to the concrete one by two monotone maps:

* **abstraction** $\alpha: \mathcal{P}(\mathit{States}) \to A$, the most precise description of a set;
* **concretisation** $\gamma: A \to \mathcal{P}(\mathit{States})$, the set a description stands for.

They form a **Galois connection** when $\alpha(S) \sqsubseteq a \iff S \subseteq \gamma(a)$:
"$a$ describes $S$" means the same thing measured on either side. For signs, $\gamma(+)$ is the set
of positive integers and $\alpha(\{3, 5\}) = +$, while $\alpha(\{-1, 2\}) = \top$.

An abstract transformer $f^\#$ is **sound** for a concrete operation $f$ if it never forgets a
possible outcome: $f(\gamma(a)) \subseteq \gamma(f^\#(a))$. Among the sound ones, the most precise
is the **best abstract transformer** $f^\# = \alpha \circ f \circ \gamma$: concretise, run, abstract.
That formula is usually not directly computable (it ranges over infinite sets), but it is the
specification that every hand-written transformer should meet. On a finite window of integers we
can simply compute it.

```python run
# The sign domain: BOT < NEG, ZERO, POS < TOP.  gamma(a) = the integers a describes.
SAMPLE = range(-6, 7)                        # a finite window, enough to see the pattern
gamma = {"BOT": set(), "NEG": {x for x in SAMPLE if x < 0}, "ZERO": {0},
         "POS": {x for x in SAMPLE if x > 0}, "TOP": set(SAMPLE)}

def alpha(values):
    """The best (smallest) sign describing a set of integers."""
    signs = {("NEG" if x < 0 else "ZERO" if x == 0 else "POS") for x in values}
    return "BOT" if not signs else signs.pop() if len(signs) == 1 else "TOP"

def best_transformer(op):
    """alpha . op . gamma: the most precise abstract operation, computed by brute force."""
    return {(a, b): alpha({op(x, y) for x in gamma[a] for y in gamma[b]})
            for a in gamma for b in gamma}

names = ["NEG", "ZERO", "POS", "TOP"]
for sym, op in [("+", lambda x, y: x + y), ("*", lambda x, y: x * y)]:
    table = best_transformer(op)
    print(f"{sym:>5}", *(f"{n:>5}" for n in names))
    for a in names:
        print(f"{a:>5}", *(f"{table[a, b]:>5}" for b in names))
    print()
x = alpha({3}); y = alpha({-3})
print("x = 3, y = -3:  sign(x + y) =", best_transformer(lambda p, q: p + q)[x, y],
      " but the true value 0 has sign ZERO: precision lost, soundness kept")
```

The tables are exactly the sign rules you learned at school, *derived* rather than guessed. They
also show where abstraction costs precision: a positive plus a negative may be anything. The
general soundness theorem then follows: if the abstract domain forms a Galois connection with the
concrete one and every abstract transformer is sound, the least fixed point of the abstract system
over-approximates the collecting semantics at every program point. In other words, every state
that can really occur is described by the analysis result. That is the guarantee an optimiser
needs before it deletes a check.

## Intervals, widening and narrowing

The **interval domain** describes each integer variable by a range $[l, h]$, where $l$ may be
$-\infty$ and $h$ may be $+\infty$, plus $\bot$ for "no value". Join is the hull,
$[a, b] \sqcup [c, d] = [\min(a, c), \max(b, d)]$, and arithmetic works on endpoints:
$[a, b] + [c, d] = [a + c, b + d]$ and $[a, b] - [c, d] = [a - d, b - c]$. A branch condition
refines the interval on each outgoing edge: on the edge where `i < 100` holds, $i$ is met with
$[-\infty, 99]$.

The problem is the height. The chain $[0,0] \sqsubset [0,1] \sqsubset [0,2] \sqsubset \cdots$ is
infinite, so Kleene iteration on `while (i < n) i++` never terminates, and on `i < 100` it
terminates only after 100 rounds. The Cousots' answer is a **widening** operator $\nabla$, applied
at loop heads instead of the join. It must satisfy two conditions:

1. it over-approximates the join: $a \sqcup b \sqsubseteq a \nabla b$;
2. for every increasing chain $x_0, x_1, \dots$, the chain $y_0 = x_0$, $y_{k+1} = y_k \nabla
   x_{k+1}$ becomes stationary after finitely many steps.

The standard interval widening keeps a bound that is stable and throws away one that moved:

$$[a, b] \,\nabla\, [c, d] = \big[\; c \ge a \;?\; a : -\infty,\quad d \le b \;?\; b : +\infty \;\big].$$

Each bound can jump to infinity only once, so any chain stabilises within two steps per variable.
The result is a **post-fixed point**: sound, but possibly too big. So a second phase applies a
**narrowing** operator $\Delta$, which re-runs the equations and lets them shrink the bounds that
widening made infinite, $[a, b] \,\Delta\, [c, d] = [\,a = -\infty \,?\, c : a,\; b = +\infty \,?\, d :
b\,]$, for a bounded number of rounds.

```python run
from collections import deque
INF = float("inf")

# ---- the interval domain: (lo, hi) with lo <= hi; None is bottom (no value) ----
def join(a, b):
    if a is None: return b
    if b is None: return a
    return (min(a[0], b[0]), max(a[1], b[1]))
def meet(a, b):
    if a is None or b is None: return None
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else None
def widen(old, new):                      # jump unstable bounds to infinity
    if old is None: return new
    if new is None: return old
    return (old[0] if new[0] >= old[0] else -INF, old[1] if new[1] <= old[1] else INF)
def narrow(old, new):                     # only refine bounds that widening made infinite
    if old is None or new is None: return None
    return (new[0] if old[0] == -INF else old[0], new[1] if old[1] == INF else old[1])
def add(a, b): return None if None in (a, b) else (a[0] + b[0], a[1] + b[1])
def sub(a, b): return None if None in (a, b) else (a[0] - b[1], a[1] - b[0])

# ---- environments: dict var -> interval; None = unreachable ----
def env_lift(f):
    def g(e1, e2):
        if e1 is None: return e2
        if e2 is None: return e1
        return {v: f(e1.get(v), e2.get(v)) for v in set(e1) | set(e2)}
    return g
env_join, env_widen = env_lift(join), env_lift(widen)
def env_narrow(e1, e2):
    if e1 is None or e2 is None: return None
    return {v: narrow(e1[v], e2.get(v)) for v in e1}

def ev(e, env):
    if isinstance(e, int): return (e, e)
    if isinstance(e, str): return env[e]
    op, a, b = e
    return {"+": add, "-": sub}[op](ev(a, env), ev(b, env))

def transfer(stmt, env):
    if env is None: return None
    if stmt[0] == "set":
        return {**env, stmt[1]: ev(stmt[2], env)}
    if stmt[0] == "assume":                          # ("assume", x, "<" or ">=", expr)
        _, x, op, e = stmt
        bound = ev(e, env)
        keep = (-INF, bound[1] - 1) if op == "<" else (bound[0], INF)
        new = meet(env[x], keep)
        return None if new is None else {**env, x: new}
    return env

def analyse(edges, nodes, entry, init, heads, use_widening=True, narrowing_rounds=1, limit=10**4):
    out = {n: [] for n in nodes}
    for u, v, s in edges: out[u].append((v, s))
    state = {n: None for n in nodes}; state[entry] = init
    work, steps = deque([entry]), 0
    while work and steps < limit:                    # phase 1: up to a post-fixed point
        u = work.popleft(); steps += 1
        for v, s in out[u]:
            new = env_join(state[v], transfer(s, state[u]))
            if use_widening and v in heads: new = env_widen(state[v], new)
            if new != state[v]: state[v] = new; work.append(v)
    for _ in range(narrowing_rounds):                # phase 2: descend again, carefully
        for v in nodes:
            if v == entry: continue
            new = None
            for u, w, s in edges:
                if w == v: new = env_join(new, transfer(s, state[u]))
            state[v] = env_narrow(state[v], new) if v in heads else new
    return state, steps

# i = 0; while (i < 100) { a[i] = ...; i = i + 1; }        a has 100 elements
#   0 --i=0--> 1 --assume i<100--> 2 --i=i+1--> 1 ;  1 --assume i>=100--> 3
edges = [(0, 1, ("set", "i", 0)), (1, 2, ("assume", "i", "<", 100)),
         (2, 1, ("set", "i", ("+", "i", 1))), (1, 3, ("assume", "i", ">=", 100))]
for name, wid, nar in [("plain", False, 0), ("widen", True, 0), ("widen+narrow", True, 1)]:
    state, steps = analyse(edges, [0, 1, 2, 3], 0, {"i": (-INF, INF)}, heads={1},
                           use_widening=wid, narrowing_rounds=nar)
    print(f"{name:13s} steps={steps:4d}  head: {state[1]['i']}  body: {state[2]['i']}"
          f"  exit: {state[3]['i']}")
lo, hi = state[2]["i"]
print("a[i] needs 0 <= i <= 99; the analysis proves", (lo, hi), "->",
      "check removed" if 0 <= lo and hi <= 99 else "check kept")

# the same loop up to an unknown n: without widening the ascending chain never ends
edges_n = [(0, 1, ("set", "i", 0)), (1, 2, ("assume", "i", "<", "n")),
           (2, 1, ("set", "i", ("+", "i", 1))), (1, 3, ("assume", "i", ">=", "n"))]
init = {"i": (-INF, INF), "n": (-INF, INF)}
for wid in (False, True):
    state, steps = analyse(edges_n, [0, 1, 2, 3], 0, init, heads={1}, use_widening=wid,
                           narrowing_rounds=1 if wid else 0, limit=2000)
    print("i < n,", "widening:   " if wid else "no widening:", f"steps={steps}", " head:", state[1]["i"])
```

Without widening, the analysis of the `i < 100` loop needs 203 worklist steps, and for `i < n` it
is still climbing when the step limit stops it. With widening, it needs 6 or 7 steps. Widening
alone leaves the loop head at $[0, +\infty]$; narrowing recovers $[0, 100]$ by re-applying the
loop's own equations. In both cases the body interval $[0, 99]$, which is what the bounds check
needs, is exact, because the branch condition refines the widened value on the way into the body.

:::example Widening by hand
**Problem.** Analyse `i = 0; while (i < 100) i = i + 1;` with widening at the loop head, then one
round of narrowing, and give the interval of `i` at the head, in the body and at the exit.

**Plan.** Iterate the head equation $H = [0,0] \sqcup (B + 1)$ with $B = H \sqcap [-\infty, 99]$,
widening at $H$; then narrow once.

**Solution.**

1. First visit: $H_0 = [0, 0]$, so $B = [0, 0]$, and the back edge carries $[1, 1]$.
2. Second visit: the join would give $[0, 1]$; widening compares it with $[0, 0]$: the lower bound
   0 is stable, the upper bound grew, so $H_1 = [0, 0] \nabla [0, 1] = [0, +\infty]$.
3. Now $B = [0, +\infty] \sqcap [-\infty, 99] = [0, 99]$ and the back edge carries $[1, 100]$. The
   join $[0, 0] \sqcup [1, 100] = [0, 100]$ is contained in $H_1$, so widening keeps $H_1$: stable.
   The exit is $H_1 \sqcap [100, +\infty] = [100, +\infty]$.
4. Narrowing: recompute $H$ from its equation, $[0, 0] \sqcup [1, 100] = [0, 100]$; $H_1$'s upper
   bound is $+\infty$, so narrowing takes the new one: $H = [0, 100]$. The exit becomes
   $[0, 100] \sqcap [100, +\infty] = [100, 100]$.

**Check.** A real run visits the head with `i` from 0 to 100, the body with 0 to 99, and leaves
with exactly 100. All three results are exact, after six visits instead of two hundred.
:::

Widening is a deliberate loss of precision in exchange for speed and termination, and much of the
craft of static analysis lies in losing as little as possible. **Widening with thresholds** jumps to
the next constant appearing in the program (here 100) rather than straight to infinity, and
**delayed widening** joins normally for the first few iterations. Industrial analysers such as
Astrée, which has proved the absence of run-time errors in commercial flight-control software, combine
intervals, octagons and many specialised domains with exactly these techniques.

## Beyond one function: sparsity, contexts and soundness in practice

Real analyses vary along several axes, and each choice trades precision for cost.

| Axis | Insensitive | Sensitive |
|---|---|---|
| **Flow** | one fact per variable for the whole function | one fact per program point |
| **Path** | merge at joins | keep facts per path or per branch condition |
| **Context** | one summary per function, all callers merged | separate results per call string or per argument facts |
| **Field** (lesson 4) | an object is one blob | each field tracked separately |

**Sparse analyses on SSA.** Lesson 1's SCCP is the dataflow framework run on SSA: because each name
is defined once, a flow-insensitive fact per SSA name is as precise as a flow-sensitive fact per
point for the original variable. The SSA-edge worklist propagates a change only to its uses.

**Interprocedural analysis.** The simplest approach analyses each function once with all callers'
facts joined, which merges unrelated calls. The **call-string** approach (Sharir and Pnueli, 1981)
distinguishes the last $k$ call sites; the **functional** approach computes a summary function per
procedure. For distributive problems over finite sets (such as "is this variable possibly
uninitialised?"), the **IFDS** framework of Reps, Horwitz and Sagiv (1995) reduces the
interprocedural problem to graph reachability and computes the precise, context-sensitive
solution in polynomial time; it underlies many taint-analysis and bug-finding tools.

**Soundness, honestly.** Compilers must be sound: an optimisation may rely only on facts that hold
on every execution. Bug finders often are deliberately *unsound* (they ignore some paths, aliasing
or overflow) to avoid drowning users in false alarms. The essay "In Defense of Soundiness" by
Livshits and colleagues (2015) argues that nearly every practical whole-program analysis makes some
unsound assumption, about reflection or native code for example, and should document it.

:::warning Common mistakes
- **Mixing the two conventions.** In the meet convention, "unreachable" is the top; in the join
  convention it is the bottom. Pick one, write it down, and initialise every non-entry point to the
  value that means "nothing has arrived yet".
- **Non-monotone transfer functions.** A transfer function that, say, returns $\top$ for a
  constant input but a constant for $\top$ input can make the iteration oscillate forever. Check
  monotonicity, especially for branch refinements.
- **Widening everywhere, or nowhere.** Widening is needed only at loop heads (one point on each
  cycle suffices); applying it at every point loses precision for no benefit, and forgetting it at a
  loop head on an infinite-height domain means non-termination.
- **Expecting widening to be monotone.** $\nabla$ depends on the order of iteration; two
  correct implementations may return different (both sound) results. Do not test an analyser
  against exact interval values unless you fixed the iteration order.
- **Assuming MFP is the ideal answer.** It is for distributive frameworks; for constant
  propagation and intervals, it can be strictly less precise than considering paths separately.
- **Forgetting overflow.** Machine integers wrap. An interval analysis for C must model
  `INT_MAX + 1` (which is undefined behaviour for signed `int`), and one for Java must model
  wrapping, or its facts are unsound.
:::

:::quiz Quick check
- q: "Why does the worklist solver terminate for reaching definitions but not, without widening, for intervals?"
  options: ["Reaching definitions is a backward analysis", "The powerset of a finite set has finite height; the interval lattice has infinite ascending chains", "Intervals are not monotone", "The worklist order is different"]
  answer: B
  solution: |
    1. Each worklist step that changes a point moves its value strictly up the lattice.
    2. A finite set of definitions has a powerset of height (number of definitions + 1), so each point can change only that many times.
    3. Intervals admit the infinite chain [0,0], [0,1], [0,2], ..., so a loop like `while (i < n) i++` can raise the bound forever: **B**.
    4. A is false (it is forward); C is false (interval transfer functions are monotone); D does not affect termination.
- q: "For which frameworks is the maximal fixed point equal to the meet-over-all-paths solution? Select all that apply."
  type: multi
  options: ["Liveness", "Reaching definitions", "Constant propagation", "Any monotone framework whose transfer functions are distributive"]
  answer: [A, B, D]
  solution: |
    1. Kam and Ullman's theorem: MFP equals MOP when every transfer function distributes over the join (D).
    2. Liveness (A) and reaching definitions (B) are gen/kill problems, f(X) = (X - kill) + gen, which are distributive.
    3. Constant propagation (C) is not: the lesson's example has a + b = 3 on both paths but T after merging.
- q: "Interval widening is applied with the old value [0, 10] and the new value [-1, 10]. What is the result?"
  options: ["[-1, 10]", "[-inf, 10]", "[0, +inf]", "[-inf, +inf]"]
  answer: B
  solution: |
    1. Widening keeps each bound that did not move outward and replaces each one that did by infinity.
    2. The lower bound moved from 0 to -1 (outward), so it becomes -inf.
    3. The upper bound stayed at 10, so it is kept: **[-inf, 10]**, option B.
    4. A is the join, which does not guarantee termination; C and D change the wrong bound or both.
- q: "An abstract transformer f# for the sign domain sets sign(x * y) = POS whenever both operands are TOP. What is wrong?"
  options: ["Nothing: TOP times TOP is POS", "It is unsound: -1 * 2 = -2 is possible but not described by POS", "It is sound but imprecise", "It is not monotone, but sound"]
  answer: B
  solution: |
    1. Soundness requires f(gamma(a)) to be a subset of gamma(f#(a)): every possible concrete outcome must be described.
    2. gamma(TOP) contains -1 and 2, whose product -2 is negative and not in gamma(POS).
    3. So the transformer forgets a possible outcome: it is **unsound** (B). The best transformer gives TOP.
:::

## Exercises

:::exercise [easy] Join of intervals
Write `ijoin(a, b)` for intervals represented as tuples `(lo, hi)`, with `None` for bottom (no
value). Infinite bounds are `float("inf")` and `-float("inf")`.

```python starter
def ijoin(a, b):
    # your code here
    pass
```

```python tests
INF = float("inf")
assert ijoin((0, 3), (5, 9)) == (0, 9)
assert ijoin((2, 2), (-1, 1)) == (-1, 2)
assert ijoin(None, (4, 7)) == (4, 7) and ijoin((4, 7), None) == (4, 7)
assert ijoin(None, None) is None
assert ijoin((-INF, 0), (3, INF)) == (-INF, INF)
```

:::solution
```python
def ijoin(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return (min(a[0], b[0]), max(a[1], b[1]))
```
Bottom is the identity of join: joining "no value can reach here" with a fact leaves the fact
unchanged. Note that the hull of `(0, 3)` and `(5, 9)` includes 4, which neither operand contains:
intervals cannot represent holes, which is one source of imprecision.
:::
:::

:::exercise [easy] Interval arithmetic
Write `iadd(a, b)` and `isub(a, b)` for intervals as in the previous exercise. If either operand is
`None`, return `None`.

```python starter
def iadd(a, b):
    # your code here
    pass

def isub(a, b):
    # your code here
    pass
```

```python tests
INF = float("inf")
assert iadd((1, 2), (10, 20)) == (11, 22)
assert isub((1, 2), (10, 20)) == (-19, -8), "low = 1 - 20, high = 2 - 10"
assert iadd((0, INF), (1, 1)) == (1, INF)
assert isub((0, 5), (0, 5)) == (-5, 5), "x - x is not [0,0]: intervals forget that both are x"
assert iadd(None, (1, 1)) is None and isub((1, 1), None) is None
import itertools
for a, b in [((-3, 2), (4, 6)), ((0, 0), (-2, 2))]:
    for x, y in itertools.product(range(a[0], a[1] + 1), range(b[0], b[1] + 1)):
        s, d = iadd(a, b), isub(a, b)
        assert s[0] <= x + y <= s[1] and d[0] <= x - y <= d[1], "soundness"
```

:::solution
```python
def iadd(a, b):
    if a is None or b is None:
        return None
    return (a[0] + b[0], a[1] + b[1])

def isub(a, b):
    if a is None or b is None:
        return None
    return (a[0] - b[1], a[1] - b[0])
```
The smallest difference subtracts the *largest* possible subtrahend, hence the crossed bounds. The
test `x - x` shows a classic weakness of non-relational domains: the analysis treats the two
operands as independent, so it answers `[-5, 5]` although the true value is always 0.
:::
:::

:::exercise [medium] Widening and narrowing
Write `widen(old, new)` and `narrow(old, new)` for intervals, as defined in the lesson. `None` is
bottom: widening with a bottom side returns the other side; narrowing with a bottom side returns
`None`.

```python starter
INF = float("inf")

def widen(old, new):
    # your code here
    pass

def narrow(old, new):
    # your code here
    pass
```

```python tests
assert widen((0, 0), (0, 1)) == (0, INF)
assert widen((0, 10), (-1, 10)) == (-INF, 10)
assert widen((0, 10), (2, 8)) == (0, 10), "a shrinking value keeps the old bounds"
assert widen(None, (3, 4)) == (3, 4) and widen((3, 4), None) == (3, 4)
assert narrow((0, INF), (0, 100)) == (0, 100)
assert narrow((-INF, 5), (-3, 2)) == (-3, 5), "finite bounds are left alone"
assert narrow((0, 9), None) is None
x, steps = (0, 0), 0
while True:                        # the loop i = 0; while (true) i = i + 1
    new = widen(x, (min(x[0], x[0] + 1), max(x[1], x[1] + 1)))
    steps += 1
    if new == x: break
    x = new
assert x == (0, INF) and steps <= 3, "widening must stabilise quickly"
```

:::hint
For widening, compare each bound separately: the lower bound survives if `new[0] >= old[0]`, the
upper if `new[1] <= old[1]`. Narrowing does the reverse: it replaces a bound only if it is
infinite.
:::

:::solution
```python
INF = float("inf")

def widen(old, new):
    if old is None:
        return new
    if new is None:
        return old
    lo = old[0] if new[0] >= old[0] else -INF
    hi = old[1] if new[1] <= old[1] else INF
    return (lo, hi)

def narrow(old, new):
    if old is None or new is None:
        return None
    lo = new[0] if old[0] == -INF else old[0]
    hi = new[1] if old[1] == INF else old[1]
    return (lo, hi)
```
Widening guarantees termination because each bound can move to infinity at most once, after which
it can never move again. Narrowing must not undo that guarantee, so it only touches bounds that are
infinite, and it is run for a fixed number of rounds rather than to convergence. Neither operator is
a lattice operation: `widen` is not even commutative, which is why the order in which the solver
visits loop heads can change (soundly) the final answer.
:::
:::

:::exercise [medium] Abstract multiplication of signs
Write `alpha(values)` returning the sign abstraction of a set of integers (`"BOT"` for the empty
set, `"NEG"`, `"ZERO"`, `"POS"`, or `"TOP"` for a mixture) and `smul(a, b)`, the **best** abstract
multiplication on these five values, written by hand (no brute force inside `smul`).

```python starter
def alpha(values):
    # your code here
    pass

def smul(a, b):
    # your code here
    pass
```

```python tests
assert alpha(set()) == "BOT" and alpha({0}) == "ZERO" and alpha({3, 9}) == "POS"
assert alpha({-1, -5}) == "NEG" and alpha({-1, 0}) == "TOP"
W = range(-4, 5)
gamma = {"BOT": set(), "NEG": {x for x in W if x < 0}, "ZERO": {0},
         "POS": {x for x in W if x > 0}, "TOP": set(W)}
for a in gamma:
    for b in gamma:
        best = alpha({x * y for x in gamma[a] for y in gamma[b]})
        assert smul(a, b) == best, f"smul({a}, {b}) should be {best}"
```

:::hint
Handle `"BOT"` first (the product of no values is no value), then `"ZERO"` (zero times anything
that exists is zero, even `"TOP"`), then `"TOP"`, and finally the four combinations of `"NEG"` and
`"POS"`.
:::

:::solution
```python
def alpha(values):
    signs = {"NEG" if x < 0 else "ZERO" if x == 0 else "POS" for x in values}
    if not signs:
        return "BOT"
    return signs.pop() if len(signs) == 1 else "TOP"

def smul(a, b):
    if "BOT" in (a, b):
        return "BOT"
    if "ZERO" in (a, b):
        return "ZERO"
    if "TOP" in (a, b):
        return "TOP"
    return "POS" if a == b else "NEG"
```
The order of the cases matters: `ZERO * TOP` is exactly `ZERO`, more precise than `TOP`, so the
zero rule must come before the top rule. The test checks each entry against
$\alpha \circ {*} \circ \gamma$ on a window of integers, which is the definition of the best
transformer; a sound but lazy implementation that returned `"TOP"` for `ZERO * TOP` would fail.
:::
:::

:::exercise [hard] A generic forward solver
Write `solve(nodes, edges, entry, init, bottom, join, transfer)`: `edges` is a list of
`(u, v, stmt)`, `transfer(stmt, fact)` returns the fact after `stmt`. Return a dict with the least
fixed point fact at every node, where the entry starts at `init` and every other node at `bottom`.
Use a worklist, so that only nodes whose inputs changed are recomputed.

```python starter
def solve(nodes, edges, entry, init, bottom, join, transfer):
    # your code here
    pass
```

```python tests
# reaching definitions on a loop
def rd(stmt, facts):
    if stmt[0] != "set": return facts
    return frozenset(d for d in facts if d[0] != stmt[1]) | {(stmt[1], stmt[2])}
edges = [(0, 1, ("set", "x", "d1")), (1, 2, ("set", "y", "d2")), (2, 3, ("skip",)),
         (3, 1, ("set", "x", "d3")), (2, 4, ("skip",))]
st = solve(range(5), edges, 0, frozenset(), frozenset(), lambda a, b: a | b, rd)
assert st[1] == {("x", "d1"), ("x", "d3"), ("y", "d2")}
assert st[0] == frozenset()
# a reachability analysis: which nodes can be reached (fact True/False)
g = [(0, 1, None), (1, 2, None), (3, 2, None)]
st = solve(range(4), g, 0, True, False, lambda a, b: a or b, lambda s, f: f)
assert st == {0: True, 1: True, 2: True, 3: False}
# a counting lattice capped at 5: each edge adds 1; loops must still terminate
cap = [(0, 1, 1), (1, 1, 1), (1, 2, 1)]
st = solve(range(3), cap, 0, 0, 0, max, lambda s, f: min(f + s, 5))
assert st == {0: 0, 1: 5, 2: 5}
```

:::hint
Index the out-edges of each node. Keep a queue that starts with the entry. When you take a node
`u`, for each edge `(u, v, s)` compute `new = join(state[v], transfer(s, state[u]))`; if it differs
from `state[v]`, store it and enqueue `v` (if it is not already queued).
:::

:::solution
```python
from collections import deque

def solve(nodes, edges, entry, init, bottom, join, transfer):
    out = {n: [] for n in nodes}
    for u, v, s in edges:
        out[u].append((v, s))
    state = {n: bottom for n in nodes}
    state[entry] = init
    work, queued = deque([entry]), {entry}
    while work:
        u = work.popleft()
        queued.discard(u)
        for v, s in out[u]:
            new = join(state[v], transfer(s, state[u]))
            if new != state[v]:
                state[v] = new
                if v not in queued:
                    work.append(v)
                    queued.add(v)
    return state
```
Joining with the old value (rather than overwriting it) makes each update monotone even when
several edges enter `v`: the value of `v` is the join over everything that has arrived so far. Each
change moves `state[v]` strictly up a lattice of finite height (five for the capped counter), so
the loop ends. The `queued` set avoids enqueuing a node twice; it changes the speed, not the
result.
:::
:::

:::exercise [hard] Refining intervals by a comparison
Branch conditions are where interval analysis gains most of its precision. Write
`refine_lt(x, y)`: given intervals `x` and `y` of integer variables, return the pair of intervals
`(x2, y2)` describing the values that satisfy `x < y`, as precisely as intervals allow. If no pair
of values satisfies the condition, return `(None, None)`. Bounds may be infinite.

```python starter
def refine_lt(x, y):
    # your code here
    pass
```

```python tests
INF = float("inf")
assert refine_lt((0, 10), (0, 5)) == ((0, 4), (1, 5))
assert refine_lt((0, 3), (5, 9)) == ((0, 3), (5, 9)), "always true: nothing to refine"
assert refine_lt((5, 9), (0, 5)) == (None, None), "never true"
assert refine_lt((-INF, INF), (100, 100)) == ((-INF, 99), (100, 100))
assert refine_lt((0, INF), (-INF, 7)) == ((0, 6), (1, 7))
import itertools
def exact(x, y):
    pairs = [(a, b) for a in range(x[0], x[1] + 1) for b in range(y[0], y[1] + 1) if a < b]
    if not pairs: return (None, None)
    xs, ys = [a for a, _ in pairs], [b for _, b in pairs]
    return ((min(xs), max(xs)), (min(ys), max(ys)))
for x in [(a, b) for a in range(-2, 3) for b in range(a, 3)]:
    for y in [(a, b) for a in range(-2, 3) for b in range(a, 3)]:
        assert refine_lt(x, y) == exact(x, y), (x, y)
```

:::hint
`x < y` means `x <= y - 1`. So `x`'s upper bound can be lowered to `y.hi - 1`, and `y`'s lower
bound raised to `x.lo + 1`. If either interval becomes empty, the condition is unsatisfiable. Why
is the result then exact, not just sound?
:::

:::solution
```python
def refine_lt(x, y):
    xlo, xhi = x[0], min(x[1], y[1] - 1)
    ylo, yhi = max(y[0], x[0] + 1), y[1]
    if xlo > xhi or ylo > yhi:
        return (None, None)
    return ((xlo, xhi), (ylo, yhi))
```
Soundness: every pair with `a < b` has `a <= b - 1 <= y.hi - 1` and `b >= a + 1 >= x.lo + 1`, so it
survives. Exactness: every value `a` in the refined `x` has a partner, namely `b = y.hi` (which is
at least `a + 1`), and every `b` in the refined `y` has the partner `a = x.lo`; so no bound can be
tightened further. With infinities, `INF - 1` is still `INF` in floating point, which is the right
answer. Refinement of this kind on the outgoing edges of `i < 100` is what turned the widened
`[0, +inf]` into the exact `[0, 99]` in the body.
:::
:::

:::summary
- A dataflow analysis is a **monotone framework**: a lattice of facts, monotone **transfer
  functions**, and a join (or meet) at merge points; its answer is the **least fixed point**, which
  exists by Knaster-Tarski and is reached by Kleene iteration on finite-height lattices.
- The **worklist** algorithm computes that fixed point in $O(h \cdot |E|)$ transfer applications;
  visiting order changes speed, not the answer.
- The fixed point (**MFP**) is sound with respect to the ideal **meet over all paths**; they are
  equal for **distributive** frameworks such as gen/kill problems, but not for constant
  propagation or intervals.
- **Abstract interpretation** relates analyses to real executions through a **Galois connection**
  $(\alpha, \gamma)$; $\alpha \circ f \circ \gamma$ is the **best abstract transformer**, and sound
  transformers give sound results.
- Infinite-height domains such as **intervals** need **widening** at loop heads to terminate, and
  **narrowing** to win back precision; branch refinement makes the result useful, for example to
  remove bounds checks.
- Real analyses choose their flow, path, context and field **sensitivity**; SSA makes analyses
  **sparse**, and IFDS makes a class of interprocedural problems exact and polynomial.
:::
