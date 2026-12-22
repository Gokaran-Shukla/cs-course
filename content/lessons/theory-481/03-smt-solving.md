---
title: "SMT solving"
minutes: 120
objectives:
  - "Explain satisfiability modulo theories, and read and write simple SMT-LIB queries"
  - "Decide equality with uninterpreted functions by congruence closure"
  - "Decide difference logic with negative-cycle detection and linear real arithmetic with Fourier-Motzkin elimination"
  - "Implement the lazy DPLL(T) loop: Boolean abstraction, theory checks and conflict clauses"
  - "Reduce bit-vector questions to SAT by bit-blasting, and find overflow bugs with it"
---

Here is a function every programmer has written:

```c
int abs(int x) { return x < 0 ? -x : x; }
```

Can it ever return a negative number? Test it on a million random inputs and every result is non-negative. Ask an
**SMT solver** and in a few milliseconds it answers: yes, when `x` is the most negative integer, $-2^{31}$, because
$-x$ overflows back to $-2^{31}$. The solver did not test anything. It treated `x` as an unknown 32-bit vector, wrote
"the result is negative" as a formula, and searched for a satisfying assignment with the same CDCL machinery as the
last lesson, extended to understand arithmetic, arrays and functions. That extension, **satisfiability modulo
theories** (SMT), is the engine inside most of today's program verifiers, symbolic executors and test generators. This
lesson builds its pieces.

## From SAT to SMT

A SAT solver sees only Boolean variables. Program questions are about integers, arrays, pointers and functions. You
could encode everything in bits (and for bit-vectors we will), but you would lose structure: "$x < y \land y < z \land
z < x$" is obviously contradictory to anyone who knows what $<$ means, and hard for a SAT solver staring at 96 bits.

:::definition Theories and T-satisfiability
A **theory** $T$ is a signature plus a class of intended structures (or the set of sentences true in them). A formula
is **$T$-satisfiable** if some structure of $T$ satisfies it. The SMT problem: given a quantifier-free first-order
formula over the theory's signature, decide $T$-satisfiability and, if satisfiable, produce a model.
:::

The theories that matter most in practice:

| Theory | Signature | Decision complexity (conjunctions of literals) |
|---|---|---|
| **EUF**: equality with uninterpreted functions | $=$, function symbols with no fixed meaning | polynomial (congruence closure) |
| **Difference logic** (DL) | $x - y \le c$ | polynomial (shortest paths) |
| **LRA**: linear real arithmetic | $+$, constants, $\le$ over $\mathbb{R}$ | polynomial (simplex works well in practice) |
| **LIA**: linear integer arithmetic | the same over $\mathbb{Z}$ | NP-complete |
| **Arrays** | `select`, `store` | NP-complete |
| **BV**: fixed-width bit-vectors | machine arithmetic, bitwise operations | NP-complete (and harder with huge widths) |
| Nonlinear integer arithmetic | $+, \times$ over $\mathbb{Z}$ | **undecidable** (Hilbert's tenth problem) |

The standard input language is **SMT-LIB**, a Lisp-like syntax every solver reads. Here are three queries and the
answers a solver such as Z3 or cvc5 gives (exact formatting varies a little between solvers).

```text
; 1. linear integer arithmetic: a unique solution
(declare-const x Int)
(declare-const y Int)
(assert (= (+ x y) 10))
(assert (= (- x y) 4))
(check-sat)
(get-value (x y))

; 2. uninterpreted functions: f(f(f(a))) = a and f^5(a) = a force f(a) = a
(declare-sort U 0)
(declare-fun f (U) U)
(declare-const a U)
(assert (= (f (f (f a))) a))
(assert (= (f (f (f (f (f a))))) a))
(assert (not (= (f a) a)))
(check-sat)

; 3. bit-vectors: can abs return a negative 8-bit value?
(declare-const v (_ BitVec 8))
(define-fun absv () (_ BitVec 8) (ite (bvslt v #x00) (bvneg v) v))
(assert (bvslt absv #x00))
(check-sat)
(get-value (v))
```

```text
sat
((x 7)
 (y 3))
unsat
sat
((v #x80))
```

`#x80` is the 8-bit pattern of $-128$. Each query is answered by a **theory solver** for conjunctions of literals,
wrapped in a SAT solver that handles the Boolean structure. We build both halves.

## Equality and uninterpreted functions

An **uninterpreted function** $f$ promises only one thing, **functional consistency**: equal inputs give equal
outputs. This is exactly what you want when a function is too complicated to reason about precisely (a hash, a
floating-point multiplier, a library call): if two programs call it on equal arguments, you can conclude the results
are equal without knowing anything else. EUF is the theory whose only axioms are those of equality (reflexivity,
symmetry, transitivity) and **congruence**: $s_1 = t_1 \land \cdots \land s_n = t_n \to f(\vec s) = f(\vec t)$.

:::definition Congruence closure
Given equalities $E$ and disequalities $D$ between terms, let $S$ be the set of all subterms. Maintain a partition of
$S$ (a union-find structure). Merge the two sides of each equality. Then repeatedly merge $f(s_1, \dots, s_n)$ and
$f(t_1, \dots, t_n)$ whenever each $s_i$ and $t_i$ are already in the same class. When nothing more merges, the
conjunction is satisfiable iff no disequality $s \ne t$ in $D$ has $s$ and $t$ in the same class.
:::

:::theorem
Congruence closure decides satisfiability of conjunctions of EUF literals, in polynomial time.
:::

:::proof
**Sound for "unsatisfiable".** Every merge is justified by the equality axioms or congruence, so in every model, terms
in one class are equal. If a disequality relates two terms of one class, no model exists.

**Complete.** Suppose no disequality is violated. Build a structure whose domain is the set of final classes. For a
function symbol $f$, define $f^{\mathcal M}([s_1], \dots, [s_n]) = [f(s_1, \dots, s_n)]$ when such a term is in $S$,
and an arbitrary class otherwise. This is well defined precisely because the closure is congruence-closed: two terms
$f(\vec s)$ and $f(\vec t)$ with pairwise-equal argument classes were merged. Each term in $S$ evaluates to its own
class, so equalities in $E$ hold, and disequalities hold because their sides are in different classes.

**Polynomial**: at most $|S| - 1$ merges, each followed by a polynomial scan. (Downey, Sethi and Tarjan gave an
$O(n \log n)$ algorithm.)
:::

:::example Functional consistency in action
**Problem.** Show $f(f(f(a))) = a \land f(f(f(f(f(a))))) = a \land f(a) \ne a$ is unsatisfiable, the classic example of
Nelson and Oppen.

**Plan.** Collect the subterms $a, f(a), f^2(a), \dots, f^5(a)$, merge the equalities, run congruence closure, then
check the disequality.

**Solution.**

1. Merge $f^3(a)$ with $a$, and $f^5(a)$ with $a$.
2. Congruence: $f^3(a) \sim a$ gives $f^4(a) \sim f(a)$, and then $f^5(a) \sim f^2(a)$. Since $f^5(a) \sim a$, now
   $f^2(a) \sim a$.
3. Congruence on $f^2(a) \sim a$ gives $f^3(a) \sim f(a)$, and since $f^3(a) \sim a$, we get $f(a) \sim a$.
4. The disequality $f(a) \ne a$ is violated: unsatisfiable.

```python run
def subterms(t, acc):
    if t not in acc:
        acc.add(t)
        for arg in t[1:]:
            subterms(arg, acc)
    return acc

def euf_sat(eqs, neqs, verbose=False):
    terms = set()
    for s, t in eqs + neqs:
        subterms(s, terms); subterms(t, terms)
    parent = {t: t for t in terms}
    def find(t):
        while parent[t] != t:
            parent[t] = parent[parent[t]]                 # path halving
            t = parent[t]
        return t
    for s, t in eqs:
        parent[find(s)] = find(t)
    changed = True
    while changed:
        changed = False
        apps = [t for t in terms if len(t) > 1]          # function applications
        for i, u in enumerate(apps):
            for v in apps[i + 1:]:
                if (u[0] == v[0] and len(u) == len(v) and find(u) != find(v)
                        and all(find(x) == find(y) for x, y in zip(u[1:], v[1:]))):
                    if verbose: print("  congruence merges", show(u), "and", show(v))
                    parent[find(u)] = find(v)
                    changed = True
    return all(find(s) != find(t) for s, t in neqs)

def show(t): return t[0] if len(t) == 1 else f"{t[0]}({', '.join(show(a) for a in t[1:])})"
a = ("a",)
def f(x, n=1):
    for _ in range(n): x = ("f", x)
    return x

print("f^3(a)=a, f^5(a)=a, f(a)!=a satisfiable?", euf_sat([(f(a, 3), a), (f(a, 5), a)], [(f(a), a)], verbose=True))
print("f^3(a)=a, f(a)!=a satisfiable?          ", euf_sat([(f(a, 3), a)], [(f(a), a)]))
# Functional consistency: x = y implies g(x, z) = g(y, z)
x, y, z = ("x",), ("y",), ("z",)
print("x=y, g(x,z) != g(y,z) satisfiable?      ", euf_sat([(x, y)], [(("g", x, z), ("g", y, z))]))
```

**Check.** The second query is satisfiable: take a domain of three elements with $f$ a 3-cycle. The first is not,
because $3$ and $5$ are coprime, so $f^3(a) = f^5(a) = a$ forces $f(a) = a$ (by the same reasoning as Euclid's
algorithm on the exponents).
:::

## Arithmetic theories

**Difference logic.** Many scheduling and timing constraints have the form $x - y \le c$: "task $y$ starts at least
$-c$ after $x$" or "within $c$ of it". Build a graph with an edge $y \to x$ of weight $c$ for each constraint.

:::theorem
A conjunction of difference constraints is satisfiable (over $\mathbb{Z}$ or $\mathbb{R}$) if and only if its graph has
no negative cycle. If there is none, adding a source with 0-weight edges to every node and taking $x :=
\mathrm{dist}(x)$ gives a solution.
:::

:::proof
If a cycle $x_1 \to x_2 \to \cdots \to x_k \to x_1$ has negative total weight, add up its constraints: the left sides
telescope to $0$, giving $0 \le (\text{negative number})$, a contradiction. If there is no negative cycle, shortest
distances from the source exist and satisfy the triangle inequality $\mathrm{dist}(x) \le \mathrm{dist}(y) + c$ for
every edge $y \to x$, which is exactly $x - y \le c$. With integer constants all distances are integers.
:::

Bellman-Ford finds a negative cycle or the distances in $O(|V| \cdot |E|)$ time. Crucially, the cycle is an
**explanation**: the small set of constraints responsible for the contradiction. That is what DPLL(T) needs.

**Linear real arithmetic.** For general constraints $\sum_i a_i x_i \le b$, the classic method is **Fourier-Motzkin
elimination**: to eliminate $x$, split the constraints into those giving upper bounds on $x$ ($a > 0$), lower bounds
($a < 0$) and those without $x$. Every pair of a lower and an upper bound combines into one constraint without $x$
(scale so the coefficients of $x$ cancel, then add). The original system is feasible iff the new one is: given values
for the other variables, $x$ can be placed between the largest lower bound and the smallest upper bound exactly when
every lower bound is at most every upper bound. Eliminate all variables and check that each remaining constraint
$0 \le b$ has $b \ge 0$.

```python run
from fractions import Fraction as Fr

def eliminate(cons, x):
    """cons: list of (coeffs dict, bound) meaning sum(coeffs[v] * v) <= bound."""
    pos = [(c, b) for c, b in cons if c.get(x, 0) > 0]
    neg = [(c, b) for c, b in cons if c.get(x, 0) < 0]
    out = [(c, b) for c, b in cons if c.get(x, 0) == 0]
    for cp, bp in pos:
        for cn, bn in neg:
            p, n = cp[x], -cn[x]                       # multiply the first by n, the second by p, add
            coeffs = {v: n * cp.get(v, 0) + p * cn.get(v, 0) for v in set(cp) | set(cn) if v != x}
            out.append(({v: a for v, a in coeffs.items() if a != 0}, n * bp + p * bn))
    return out

def lra_feasible(cons, variables):
    for x in variables:
        cons = eliminate(cons, x)
        print(f"  after eliminating {x}: {len(cons)} constraints")
    return all(b >= 0 for c, b in cons)                # only 0 <= b is left

# x + y <= 4, x - y <= 1, x >= 3 (written -x <= -3), y >= 1
system = [({"x": 1, "y": 1}, Fr(4)), ({"x": 1, "y": -1}, Fr(1)), ({"x": -1}, Fr(-3)), ({"y": -1}, Fr(-1))]
print("feasible?", lra_feasible(system, ["x", "y"]))
system[1] = ({"x": 1, "y": -1}, Fr(2))                  # relax x - y <= 2
print("relaxed feasible?", lra_feasible(system, ["x", "y"]))
```

Fourier-Motzkin is easy to understand but can square the number of constraints at each step. Industrial solvers use a
variant of the **simplex** method tuned for incremental use (adding and retracting bounds as the SAT solver moves),
due to Dutertre and de Moura, and for **integers** wrap it in **branch and bound** and **cutting planes**: if the real
optimum puts $x = 2.5$, split into the cases $x \le 2$ and $x \ge 3$.

## DPLL(T): combining a SAT solver with a theory solver

Real queries mix Boolean structure with theory atoms: "either job A finishes before B starts, or B finishes before A
starts". The **lazy** approach, called **DPLL(T)** or CDCL(T), lets a SAT solver handle the Booleans and consults the
theory solver only about conjunctions.

1. **Boolean abstraction.** Replace each distinct theory atom by a fresh Boolean variable. The result is a CNF formula
   the SAT solver understands.
2. **Search.** The SAT solver finds a propositional model, which asserts some atoms true and others false.
3. **Theory check.** The theory solver checks whether that conjunction of literals is $T$-satisfiable. If yes, we have
   a model of the original formula. If no, the theory solver returns an **explanation**: a (preferably small) subset of
   the literals that is already $T$-unsatisfiable.
4. **Learn.** Add the **theory conflict clause** (the negation of the explanation) to the CNF and continue.

:::theorem
If the theory solver is sound and complete for conjunctions and each explanation is a $T$-unsatisfiable subset of the
asserted literals, DPLL(T) terminates and is correct.
:::

:::proof
A returned model satisfies the Boolean skeleton and its literals are jointly $T$-satisfiable, so it gives a model of the
formula. Each theory conflict clause is $T$-valid (it negates a $T$-unsatisfiable conjunction), so adding it removes no
$T$-models; therefore "unsatisfiable" is correct. Each learnt clause excludes the current propositional model, and there
are finitely many propositional models over the atoms, so the loop terminates.
:::

Production solvers integrate the theory far more tightly than this loop: they check partial assignments as the trail
grows, **theory-propagate** (if $x - y \le 2$ is asserted, then $x - y \le 5$ is implied, so assign it), and use
**backtrackable** theory solvers that undo work cheaply when the SAT solver backjumps. The shape is the same.

:::example Scheduling with DPLL(T)
**Problem.** Three jobs run on two machines A and B. Job 0 needs A for 2 hours then B for 1; job 1 needs B for 2 then
A for 2; job 2 needs A for 1 then B for 3. A machine runs one task at a time. What is the shortest **makespan** (time
until everything is finished)?

**Plan.** Use start-time variables $s_{jk}$ and a reference point $z$ (time zero). All constraints are difference
constraints: start $\ge 0$ is $z - s \le 0$; finish by $T$ is $s - z \le T - d$; job order is $s_{j,k-1} - s_{j,k} \le
-d_{j,k-1}$; two tasks on one machine must not overlap, a **disjunction**
$(s_1 - s_2 \le -d_1) \lor (s_2 - s_1 \le -d_2)$. Over the integers, the negation of $x - y \le c$ is $y - x \le -c-1$.
Solve with DPLL(T) for decreasing $T$.

**Solution.**

1. Abstract each atom as a Boolean variable; the disjunctions become two-literal clauses.
2. The SAT solver (a plain DPLL here) proposes which side of each disjunction holds.
3. Bellman-Ford checks the chosen constraints; a negative cycle becomes a conflict clause.
4. Lower $T$ until the formula becomes unsatisfiable.

```python run
def dpll(clauses, a=None):
    a = dict(a or {})
    while True:                                            # unit propagation
        unit = None
        for c in clauses:
            if any(a.get(abs(l)) == (l > 0) for l in c): continue
            free = [l for l in c if abs(l) not in a]
            if not free: return None
            if len(free) == 1: unit = free[0]; break
        if unit is None: break
        a[abs(unit)] = unit > 0
    for c in clauses:                                      # branch on an unsatisfied clause
        if not any(a.get(abs(l)) == (l > 0) for l in c):
            l = next(l for l in c if abs(l) not in a)
            for b in (l > 0, l < 0):
                r = dpll(clauses, {**a, abs(l): b})
                if r is not None: return r
            return None
    return a

def theory_check(lits):
    """lits: (x, y, c, tag) meaning x - y <= c. Returns ('sat', values) or ('unsat', tags on a negative cycle)."""
    nodes = {v for x, y, c, t in lits for v in (x, y)}
    dist, pred = {v: 0 for v in nodes}, {}
    for _ in range(len(nodes)):
        changed = None
        for x, y, c, t in lits:                            # edge y -> x, weight c
            if dist[y] + c < dist[x]:
                dist[x], pred[x], changed = dist[y] + c, (y, t), x
        if changed is None:
            return "sat", dist
    v = changed
    for _ in range(len(nodes)): v = pred[v][0]             # step back onto the cycle
    cycle, u = [], v
    while True:
        u, t = pred[u]; cycle.append(t)
        if u == v: return "unsat", cycle

def smt_dl(atoms, clauses):
    clauses, rounds = [list(c) for c in clauses], 0
    while True:
        rounds += 1
        m = dpll(clauses)
        if m is None: return None, rounds
        lits = []
        for i, (x, y, c) in enumerate(atoms):
            if m.get(i + 1) is True: lits.append((x, y, c, i + 1))
            elif m.get(i + 1) is False: lits.append((y, x, -c - 1, -(i + 1)))   # integer negation
        res, info = theory_check(lits)
        if res == "sat": return info, rounds
        clauses.append([-t for t in info])                 # theory conflict clause

jobs = [[("A", 2), ("B", 1)], [("B", 2), ("A", 2)], [("A", 1), ("B", 3)]]
def schedule(T):
    atoms, clauses = [], []
    def atom(x, y, c):
        atoms.append((x, y, c)); return len(atoms)
    tasks = [(j, k, m, d) for j, job in enumerate(jobs) for k, (m, d) in enumerate(job)]
    s = lambda j, k: f"s{j}{k}"
    for j, k, m, d in tasks:
        clauses.append([atom("z", s(j, k), 0)])            # start >= 0
        clauses.append([atom(s(j, k), "z", T - d)])        # finish <= T
        if k > 0: clauses.append([atom(s(j, k - 1), s(j, k), -jobs[j][k - 1][1])])
    for i, (j1, k1, m1, d1) in enumerate(tasks):
        for j2, k2, m2, d2 in tasks[i + 1:]:
            if m1 == m2:                                    # no overlap on a shared machine
                clauses.append([atom(s(j1, k1), s(j2, k2), -d1), atom(s(j2, k2), s(j1, k1), -d2)])
    return smt_dl(atoms, clauses)

for T in range(8, 4, -1):
    model, rounds = schedule(T)
    if model is None:
        print(f"T = {T}: unsatisfiable ({rounds} SAT calls)")
    else:
        starts = {k: v - model["z"] for k, v in sorted(model.items()) if k != "z"}
        print(f"T = {T}: schedule found after {rounds} SAT calls: {starts}")
```

**Check.** The optimum is 6. Machine B alone has $1 + 2 + 3 = 6$ hours of work, so no schedule can be shorter, and the
schedule found at $T = 6$ keeps B busy without a gap. The solver proved $T = 5$ impossible by accumulating theory
conflict clauses until the Boolean skeleton itself became unsatisfiable.
:::

## Bit-vectors and bit-blasting

Machine integers are not mathematical integers: they wrap around. The bit-vector theory models them exactly, with
signed and unsigned comparisons, shifts, bitwise operators, multiplication and division of a fixed width. The workhorse
decision procedure is brutally simple: **bit-blasting**. Represent each $w$-bit vector by $w$ Boolean variables, build
the circuit for each operation (a ripple-carry adder for $+$, a shift-and-add array for $\times$), Tseitin-encode the
gates as in lesson 1, and call a SAT solver. Solvers add many refinements (word-level simplification first, lazy
blasting of expensive operations like multiplication, abstraction), but most answers still come out of a SAT solver.

The program below is the hook's bug, found by search over all $2^8$ values of an 8-bit `x` at once, followed by a
proof that 4-bit addition commutes.

```python run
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

class Circuit:
    """Builds Tseitin clauses; a 'bit' is a SAT literal, so NOT is just negation."""
    def __init__(self): self.n, self.cl = 0, []
    def var(self): self.n += 1; return self.n
    def gate(self, kind, a, b):
        t = self.var()
        if kind == "and": self.cl += [[-t, a], [-t, b], [t, -a, -b]]
        if kind == "or":  self.cl += [[-t, a, b], [t, -a], [t, -b]]
        if kind == "xor": self.cl += [[-t, a, b], [-t, -a, -b], [t, -a, b], [t, a, -b]]
        return t
    def const(self, bit):
        t = self.var(); self.cl.append([t] if bit else [-t]); return t
    def bv(self, w): return [self.var() for _ in range(w)]                 # bit 0 first
    def add(self, xs, ys):                                                 # ripple-carry adder
        out, carry = [], self.const(0)
        for x, y in zip(xs, ys):
            s = self.gate("xor", x, y)
            out.append(self.gate("xor", s, carry))
            carry = self.gate("or", self.gate("and", x, y), self.gate("and", s, carry))
        return out
    def neg(self, xs):                                                     # two's complement: ~x + 1
        return self.add([-x for x in xs], [self.const(1)] + [self.const(0)] * (len(xs) - 1))
    def ite(self, c, xs, ys):
        return [self.gate("or", self.gate("and", c, x), self.gate("and", -c, y)) for x, y in zip(xs, ys)]
    def differ(self, xs, ys):
        d = self.const(0)
        for x, y in zip(xs, ys): d = self.gate("or", d, self.gate("xor", x, y))
        return d

def signed(bits, model):
    u = sum(1 << i for i, b in enumerate(bits) if model.get(b, False))
    return u - (1 << len(bits)) if u >> (len(bits) - 1) else u

C = Circuit()
x = C.bv(8)
absx = C.ite(x[-1], C.neg(x), x)          # x < 0 iff its sign bit (the top bit) is 1
C.cl.append([absx[-1]])                    # ask: can the result be negative?
m = dpll(C.cl)
print(f"{len(C.cl)} clauses; abs can be negative: x = {signed(x, m)}, abs(x) = {signed(absx, m)}")

C = Circuit()
x, y = C.bv(4), C.bv(4)
C.cl.append([C.differ(C.add(x, y), C.add(y, x))])      # ask: can x + y differ from y + x?
print("4-bit x + y == y + x for all x, y:", dpll(C.cl) is None)
```

The first query took a SAT solver to find the single bad input out of 256; at 32 bits it would be one out of four
billion, which random testing essentially never hits and an SMT solver finds just as fast. This is the basis of
**symbolic execution** tools (KLEE is a well-known open-source one): run the program on symbolic inputs, collect the
**path condition** (the conjunction of branch conditions along a path) as a bit-vector formula, and ask the solver for
inputs that drive execution down each path or violate an assertion.

:::aside Combining theories and handling quantifiers
Program queries mix theories: `a[i + 1] = f(x)` involves arrays, integers and an uninterpreted function. The
**Nelson-Oppen** method (1979) combines decision procedures for theories with disjoint signatures. **Purify** the
formula by naming mixed subterms with fresh variables so every literal belongs to one theory, run each theory solver on
its part, and have them **exchange equalities** between shared variables until one finds a contradiction or no new
equalities arise. It is complete when the theories are **stably infinite** (every satisfiable formula has an infinite
model); for **convex** theories like LRA and EUF exchanging single equalities suffices, while non-convex ones like LIA
must exchange disjunctions of equalities. With **quantifiers**, SMT becomes undecidable again (lesson 1). Solvers use
**E-matching**: instantiate $\forall x.\, \varphi(x)$ with ground terms that match a user-chosen **trigger** pattern,
which is fast and incomplete; or **model-based quantifier instantiation**, which builds a candidate model and looks for
a counterexample instance. Verification tools such as Dafny (lesson 5) live or die by good triggers.
:::

:::warning Common mistakes
1. **Treating `Int` as machine integers.** SMT-LIB `Int` is unbounded mathematical integers; `abs` on `Int` is never
   negative. To find overflow bugs you must use bit-vectors of the right width.
2. **Negating difference atoms over the reals as over the integers.** Over $\mathbb{Z}$, $\lnot(x - y \le c)$ is
   $y - x \le -c - 1$; over $\mathbb{R}$ it is the strict $y - x < -c$. Mixing them up gives wrong answers at the
   boundary.
3. **Returning the whole assignment as the conflict.** A theory conflict clause that negates every asserted literal is
   valid but only blocks one propositional model. Small explanations (a negative cycle, an unsat core) prune
   exponentially more.
4. **Expecting uninterpreted functions to know facts.** If `f` is uninterpreted, $f(2) = 4$ is not known even if you
   called it `square`. EUF knows only functional consistency; add axioms if you need more.
5. **Trusting `unknown`.** With quantifiers or nonlinear arithmetic, solvers may answer `unknown` or time out. That is
   neither a proof nor a counterexample.
6. **Forgetting signed versus unsigned.** `bvslt` and `bvult` differ: `#x80` is $128$ unsigned and $-128$ signed.
:::

:::quiz Quick check
- q: 'Which conjunctions are satisfiable in EUF? Select all that apply.'
  type: multi
  options: ['$a = b \land f(a) \ne f(b)$', '$f(a) = a \land f(f(a)) \ne a$', '$f(a) = b \land f(b) = a \land a \ne b$', '$a = b \land b = c \land g(a, c) \ne g(c, a)$']
  answer: [C]
  solution: |
    1. A: congruence from $a = b$ gives $f(a) = f(b)$: unsatisfiable.
    2. B: from $f(a) = a$, congruence gives $f(f(a)) = f(a) = a$: unsatisfiable.
    3. C: a two-element domain with $f$ swapping $a$ and $b$ satisfies it: satisfiable.
    4. D: $a = b = c$, so $g(a, c)$ and $g(c, a)$ have pairwise-equal arguments and are equal: unsatisfiable.
    5. So only **C**.
- q: 'The constraints $x - y \le 2$, $y - z \le -1$, $z - x \le -2$ are'
  options: ['unsatisfiable: the cycle has weight $-1$', 'satisfiable with $x = y = z = 0$', 'satisfiable only over the reals', 'unsatisfiable: the cycle has weight $-5$']
  answer: A
  solution: |
    1. Adding the three constraints, the left sides telescope: $0 \le 2 - 1 - 2 = -1$.
    2. That is a negative cycle of weight $-1$, so the system is unsatisfiable over the integers and the reals: **A**.
    3. B fails $y - z \le -1$. C is wrong because negative cycles refute real solutions too. D adds the weights wrongly.
- q: 'In DPLL(T), what does the theory solver return when the asserted literals are inconsistent?'
  options: ['A subset of the asserted literals that is already inconsistent, whose negation is added as a clause', 'A new value for one Boolean variable', 'A satisfying assignment of the theory variables', 'Nothing: the SAT solver backtracks chronologically']
  answer: A
  solution: |
    1. The theory solver explains the conflict with an inconsistent subset (for difference logic, the negative cycle).
    2. The negation of that subset is a $T$-valid clause, learnt by the SAT solver like any conflict clause: **A**.
    3. B describes theory propagation, which is a different step. C happens when the literals are consistent. D throws away the explanation.
- q: 'Which statements about bit-blasting are true? Select all that apply.'
  type: multi
  options: ['It reduces bit-vector formulas to SAT by encoding each operation as a circuit', 'A 32-bit multiplication produces far more clauses than a 32-bit addition', 'It decides the theory of unbounded integers', 'Signed and unsigned comparison need different circuits']
  answer: [A, B, D]
  solution: |
    1. A is the definition.
    2. B: an adder is linear in the width; a multiplier is quadratic (an array of adders), which is why solvers often blast multiplication lazily.
    3. C is false: bit-blasting needs a fixed width; unbounded integers need arithmetic procedures.
    4. D: signed comparison treats the top bit as negative weight, so the circuits differ (one way is to flip the sign bits and compare unsigned).
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Difference constraints
Write `diff_solve(constraints)`, where each constraint is a triple `(x, y, c)` meaning $x - y \le c$ over the
integers. Return a dict of integer values satisfying all constraints, or `None` if there is no solution. Use
Bellman-Ford with a virtual source.

```python starter
def diff_solve(constraints):
    pass
```

```python tests
from itertools import product
import random
def ok(cons, v): return all(v[x] - v[y] <= c for x, y, c in cons)
assert diff_solve([("x", "y", 2), ("y", "z", -1), ("z", "x", -2)]) is None
v = diff_solve([("x", "y", 3), ("y", "x", -1)])
assert v is not None and ok([("x", "y", 3), ("y", "x", -1)], v)
rng = random.Random(5)
for _ in range(150):
    names = "abc"
    cons = [(rng.choice(names), rng.choice(names), rng.randint(-3, 3)) for _ in range(rng.randint(1, 5))]
    cons = [(x, y, c) for x, y, c in cons if x != y] or [("a", "b", 0)]
    v = diff_solve(cons)
    brute = any(ok(cons, dict(zip(names, t))) for t in product(range(-12, 13), repeat=3))
    assert (v is not None) == brute, cons
    if v is not None: assert ok(cons, v), (cons, v)
```

:::solution
```python
def diff_solve(constraints):
    nodes = {v for x, y, c in constraints for v in (x, y)}
    dist = {v: 0 for v in nodes}                 # virtual source at distance 0
    for _ in range(len(nodes)):
        changed = False
        for x, y, c in constraints:              # edge y -> x with weight c
            if dist[y] + c < dist[x]:
                dist[x] = dist[y] + c
                changed = True
        if not changed:
            return dist
    return None                                  # still improving: negative cycle
```
Shortest-path distances satisfy $d(x) \le d(y) + c$ for every edge, which is the constraint. With $|V|$ nodes plus the
source, simple shortest paths have at most $|V|$ edges; the source edges are built into the initial distances, so if
distances still improve after $|V|$ rounds a negative cycle exists. All distances are integers, as the theorem says.
:::
:::

:::exercise [easy] Equalities between constants
Write `eq_sat(eqs, neqs)` for constants only (no functions): `eqs` and `neqs` are lists of pairs of names. Return
`True` if the conjunction of all equalities and disequalities is satisfiable. Use union-find.

```python starter
def eq_sat(eqs, neqs):
    pass
```

```python tests
assert eq_sat([("a", "b"), ("b", "c")], [("a", "d")])
assert not eq_sat([("a", "b"), ("b", "c")], [("c", "a")])
assert not eq_sat([], [("a", "a")]), "a != a is unsatisfiable"
assert eq_sat([], [])
assert not eq_sat([("p", "q"), ("r", "s"), ("q", "r")], [("s", "p")])
assert eq_sat([("p", "q"), ("r", "s")], [("s", "p")])
```

:::solution
```python
def eq_sat(eqs, neqs):
    parent = {}
    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in eqs:
        parent[find(a)] = find(b)
    return all(find(a) != find(b) for a, b in neqs)
```
Equality is an equivalence relation, so the equalities partition the constants into classes, and any assignment of
distinct values to distinct classes satisfies the conjunction unless a disequality lies inside one class. This is
congruence closure without the congruence step.
:::
:::

:::exercise [medium] Congruence closure
Write `euf_entails(eqs, s, t)`: does the conjunction of equalities `eqs` entail $s = t$ in EUF? Terms are tuples as in
the lesson: `("a",)` is a constant and `("f", t1, t2)` an application. (Entailment is unsatisfiability of
`eqs` together with $s \ne t$.)

```python starter
def euf_entails(eqs, s, t):
    pass
```

```python tests
a, b, c = ("a",), ("b",), ("c",)
f = lambda x: ("f", x)
g = lambda x, y: ("g", x, y)
assert euf_entails([(a, b)], f(a), f(b))
assert not euf_entails([(f(a), f(b))], a, b), "f need not be injective"
assert euf_entails([(f(f(f(a))), a), (f(f(f(f(f(a))))), a)], f(a), a)
assert euf_entails([(a, b), (b, c)], g(a, f(c)), g(c, f(a)))
assert not euf_entails([(a, b)], g(a, c), g(c, a))
assert euf_entails([], g(a, b), g(a, b))
assert euf_entails([(f(a), b), (f(b), a), (a, c)], f(f(c)), c)
```

:::hint
Collect subterms of the equalities **and** of $s$ and $t$, merge the equalities, then repeatedly merge applications
with the same function symbol whose arguments are pairwise in the same class. Finally test whether $s$ and $t$ ended in
the same class.
:::

:::solution
```python
def euf_entails(eqs, s, t):
    terms = set()
    def collect(u):
        if u not in terms:
            terms.add(u)
            for x in u[1:]:
                collect(x)
    for l, r in eqs + [(s, t)]:
        collect(l); collect(r)
    parent = {u: u for u in terms}
    def find(u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u
    for l, r in eqs:
        parent[find(l)] = find(r)
    apps = [u for u in terms if len(u) > 1]
    changed = True
    while changed:
        changed = False
        for i, u in enumerate(apps):
            for v in apps[i + 1:]:
                if (u[0] == v[0] and len(u) == len(v) and find(u) != find(v)
                        and all(find(x) == find(y) for x, y in zip(u[1:], v[1:]))):
                    parent[find(u)] = find(v)
                    changed = True
    return find(s) == find(t)
```
Including $s$ and $t$ among the subterms matters: in the last test, $f(f(c))$ appears nowhere in the equalities, and it
is only congruence on that new term ($c \sim a$, so $f(c) \sim f(a) \sim b$, so $f(f(c)) \sim f(b) \sim a \sim c$)
that proves the claim. The second test shows the other side: congruence runs from arguments to results, never back.
:::
:::

:::exercise [medium] Fourier-Motzkin feasibility
Write `lra_feasible(cons)` where each constraint is `(coeffs, bound)` with `coeffs` a dict from variable name to a
number, meaning $\sum a_v v \le b$ over the reals. Return `True` if the system is feasible. Use exact `Fraction`
arithmetic.

```python starter
from fractions import Fraction

def lra_feasible(cons):
    pass
```

```python tests
from fractions import Fraction as Fr
import random
from scipy.optimize import linprog
assert not lra_feasible([({"x": 1, "y": 1}, 4), ({"x": 1, "y": -1}, 1), ({"x": -1}, -3), ({"y": -1}, -1)])
assert lra_feasible([({"x": 1, "y": 1}, 4), ({"x": 1, "y": -1}, 2), ({"x": -1}, -3), ({"y": -1}, -1)])
assert lra_feasible([]) and not lra_feasible([({}, -1)])
rng = random.Random(2)
for _ in range(80):
    vs = ["x", "y", "z"]
    cons = [({v: rng.randint(-3, 3) for v in vs}, rng.randint(-5, 5)) for _ in range(rng.randint(1, 6))]
    A = [[c.get(v, 0) for v in vs] for c, b in cons]
    res = linprog([0, 0, 0], A_ub=A, b_ub=[b for c, b in cons], bounds=[(None, None)] * 3, method="highs")
    assert lra_feasible(cons) == (res.status == 0), cons
```

:::hint
Eliminate variables one at a time. For variable $x$, combine every constraint with a positive coefficient of $x$ with
every one with a negative coefficient, scaling by the absolute values so $x$ cancels. Constraints with no variables
left are checks $0 \le b$. Be careful with coefficients that become $0$: treat them as absent.
:::

:::solution
```python
from fractions import Fraction

def lra_feasible(cons):
    cons = [({v: Fraction(a) for v, a in c.items() if a != 0}, Fraction(b)) for c, b in cons]
    variables = sorted({v for c, b in cons for v in c})
    for x in variables:
        pos = [(c, b) for c, b in cons if c.get(x, 0) > 0]
        neg = [(c, b) for c, b in cons if c.get(x, 0) < 0]
        rest = [(c, b) for c, b in cons if c.get(x, 0) == 0]
        for cp, bp in pos:
            for cn, bn in neg:
                p, n = cp[x], -cn[x]
                coeffs = {}
                for v in set(cp) | set(cn):
                    if v != x:
                        a = n * cp.get(v, 0) + p * cn.get(v, 0)
                        if a != 0:
                            coeffs[v] = a
                rest.append((coeffs, n * bp + p * bn))
        cons = rest
    return all(b >= 0 for c, b in cons)
```
Multiplying the upper-bound constraint by $n > 0$ and the lower-bound one by $p > 0$ preserves both inequalities, and
adding them cancels $x$; the projection argument in the lesson shows nothing is lost. The test compares with a linear
programming solver from SciPy on random systems. On larger systems you would see the weakness: $m$ constraints can
become $m^2/4$ after one elimination, which is why solvers use simplex.
:::
:::

:::exercise [hard] DPLL(T) for difference logic
Write `smt_diff(atoms, clauses)`: `atoms[i] = (x, y, c)` is Boolean variable `i + 1` and means $x - y \le c$ over the
integers; `clauses` is a CNF over those Boolean variables (DIMACS integers). Return `True` if some integer assignment
makes the formula true. Use the lazy DPLL(T) loop with negative-cycle explanations (you may write any SAT procedure).

```python starter
def smt_diff(atoms, clauses):
    pass
```

```python tests
from itertools import product
import random
def brute(atoms, clauses, names, R=8):
    for vals in product(range(-R, R + 1), repeat=len(names)):
        v = dict(zip(names, vals))
        truth = [v[x] - v[y] <= c for x, y, c in atoms]
        if all(any(truth[abs(l) - 1] == (l > 0) for l in cl) for cl in clauses):
            return True
    return False
atoms = [("x", "y", 2), ("y", "z", -1), ("z", "x", -2)]
assert smt_diff(atoms, [[1], [2], [3]]) is False
assert smt_diff(atoms, [[1], [2], [-3]]) is True
assert smt_diff(atoms, [[1, 3], [-1], [-3]]) is False
rng = random.Random(11)
for _ in range(60):
    names = ["a", "b", "c"]
    atoms = []
    for _ in range(rng.randint(1, 4)):
        x, y = rng.sample(names, 2)
        atoms.append((x, y, rng.randint(-2, 2)))
    n = len(atoms)
    clauses = [[rng.choice([1, -1]) * rng.randint(1, n) for _ in range(rng.randint(1, 2))] for _ in range(rng.randint(1, 5))]
    assert smt_diff(atoms, clauses) == brute(atoms, clauses, names), (atoms, clauses)
```

:::hint
Reuse the pieces from the scheduling example: a DPLL that returns a model of the Boolean skeleton, a Bellman-Ford
that returns the constraint tags on a negative cycle, and a loop that adds the negated cycle as a new clause. Unassigned
atoms can be left out of the theory check, since the skeleton is already satisfied without them. The brute-force test
range is wide enough because solutions with a fixed point of reference never need values beyond the sum of the
absolute constants.
:::

:::solution
```python
def smt_diff(atoms, clauses):
    def dpll(cl, a):
        a = dict(a)
        while True:
            unit = None
            for c in cl:
                if any(a.get(abs(l)) == (l > 0) for l in c): continue
                free = [l for l in c if abs(l) not in a]
                if not free: return None
                if len(free) == 1: unit = free[0]; break
            if unit is None: break
            a[abs(unit)] = unit > 0
        for c in cl:
            if not any(a.get(abs(l)) == (l > 0) for l in c):
                l = next(l for l in c if abs(l) not in a)
                for b in (l > 0, l < 0):
                    r = dpll(cl, {**a, abs(l): b})
                    if r is not None: return r
                return None
        return a

    def negative_cycle(lits):
        nodes = {v for x, y, c, t in lits for v in (x, y)}
        dist, pred, changed = {v: 0 for v in nodes}, {}, None
        for _ in range(len(nodes)):
            changed = None
            for x, y, c, t in lits:
                if dist[y] + c < dist[x]:
                    dist[x], pred[x], changed = dist[y] + c, (y, t), x
            if changed is None:
                return None
        v = changed
        for _ in range(len(nodes)): v = pred[v][0]
        cycle, u = [], v
        while True:
            u, t = pred[u]; cycle.append(t)
            if u == v: return cycle

    cl = [list(c) for c in clauses]
    while True:
        m = dpll(cl, {})
        if m is None:
            return False
        lits = []
        for i, (x, y, c) in enumerate(atoms):
            if m.get(i + 1) is True: lits.append((x, y, c, i + 1))
            elif m.get(i + 1) is False: lits.append((y, x, -c - 1, -(i + 1)))
        cycle = negative_cycle(lits)
        if cycle is None:
            return True
        cl.append([-t for t in cycle])
```
Each iteration either finds a theory-consistent model (done) or learns a clause that is $T$-valid and excludes the
current Boolean model. Using only the cycle's literals, rather than all asserted literals, also excludes every other
Boolean model containing the same cycle, often exponentially many. Note the integer negation
$\lnot(x - y \le c) \iff y - x \le -c - 1$; the second hand-written test depends on it.
:::
:::

:::exercise [hard] Factoring by bit-blasting
Write `factor4(N)` that uses bit-blasting and a SAT search to find integers $2 \le a, b \le 15$ with $a \times b = N$
(an 8-bit product), returning `(a, b)` or `None`. Build a multiplier circuit from AND gates and ripple-carry adders,
fix the product bits to $N$, and solve.

```python starter
def factor4(N):
    pass
```

```python tests
for N in [143, 35, 169, 30, 225, 4]:
    r = factor4(N)
    assert r is not None and r[0] * r[1] == N and 2 <= r[0] <= 15 and 2 <= r[1] <= 15, (N, r)
for N in [13, 221, 1, 0, 2, 31]:
    assert factor4(N) is None, f"{N} has no factorisation into two numbers from 2 to 15"
```

:::hint
Use 4-bit inputs, zero-extended to 8 bits. Multiplication is the sum, over the bits $b_i$ of $b$, of $a$ shifted left
by $i$ and ANDed with $b_i$: four partial products and four 8-bit additions. "$a \ge 2$" means some bit other than bit
0 is set: one clause. `221 = 13 * 17` needs a factor above 15, so `None` is right.
:::

:::solution
```python
def factor4(N):
    n, cl = [0], []
    def var():
        n[0] += 1; return n[0]
    def gate(kind, a, b):
        t = var()
        if kind == "and": cl.extend([[-t, a], [-t, b], [t, -a, -b]])
        if kind == "or":  cl.extend([[-t, a, b], [t, -a], [t, -b]])
        if kind == "xor": cl.extend([[-t, a, b], [-t, -a, -b], [t, -a, b], [t, a, -b]])
        return t
    def const(bit):
        t = var(); cl.append([t] if bit else [-t]); return t
    def add(xs, ys):
        out, carry = [], const(0)
        for x, y in zip(xs, ys):
            s = gate("xor", x, y)
            out.append(gate("xor", s, carry))
            carry = gate("or", gate("and", x, y), gate("and", s, carry))
        return out                                   # the final carry is dropped: arithmetic mod 2^8
    a = [var() for _ in range(4)]
    b = [var() for _ in range(4)]
    zero = const(0)
    acc = [zero] * 8
    for i, bi in enumerate(b):
        row = [zero] * i + [gate("and", x, bi) for x in a]
        acc = add(acc, (row + [zero] * 8)[:8])
    for i, bit in enumerate(acc):
        cl.append([bit] if (N >> i) & 1 else [-bit])
    cl.append(a[1:]); cl.append(b[1:])                # a >= 2 and b >= 2

    def dpll(a_):
        a_ = dict(a_)
        while True:
            unit = None
            for c in cl:
                if any(a_.get(abs(l)) == (l > 0) for l in c): continue
                free = [l for l in c if abs(l) not in a_]
                if not free: return None
                if len(free) == 1: unit = free[0]; break
            if unit is None: break
            a_[abs(unit)] = unit > 0
        for c in cl:
            if not any(a_.get(abs(l)) == (l > 0) for l in c):
                l = next(l for l in c if abs(l) not in a_)
                for v in (l > 0, l < 0):
                    r = dpll({**a_, abs(l): v})
                    if r is not None: return r
                return None
        return a_
    m = dpll({})
    if m is None:
        return None
    value = lambda bits: sum(1 << i for i, v in enumerate(bits) if m.get(v, False))
    return value(a), value(b)
```
The product of two 4-bit numbers is below $2^8$, so the 8-bit adder chain never overflows and fixing its bits to $N$
means exactly $a \times b = N$. The SAT solver runs the multiplier **backwards**, from output to inputs, which no
ordinary program can do. Factoring by SAT is a standard benchmark: for numbers of cryptographic size it is hopeless,
which is reassuring, but the same backwards reasoning finds the inputs that trigger a bug in a real arithmetic unit.
:::
:::

:::summary
- **SMT** decides satisfiability of quantifier-free formulas over **theories**: EUF, difference logic, linear real and
  integer arithmetic, arrays, bit-vectors. SMT-LIB is the common input language. Nonlinear integer arithmetic is
  undecidable.
- **Congruence closure** decides EUF conjunctions: union-find plus "equal arguments give equal results".
- **Difference logic** is infeasible exactly when its constraint graph has a **negative cycle**, which is also the
  explanation. **Fourier-Motzkin** eliminates variables from linear real constraints; solvers use incremental simplex
  and, for integers, branch and bound.
- **DPLL(T)**: abstract atoms to Booleans, let the SAT solver choose, have the theory solver check and return small
  **explanations**, and learn their negations as **theory conflict clauses**.
- **Bit-blasting** turns machine arithmetic into circuits and SAT; it finds overflow bugs that testing misses and
  powers symbolic execution. Theories combine by **Nelson-Oppen**; quantifiers need instantiation heuristics.
:::
