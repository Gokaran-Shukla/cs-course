---
title: "Propositional and first-order logic"
minutes: 120
objectives:
  - "Define the syntax and semantics of propositional logic, and decide satisfiability, validity and entailment by truth tables"
  - "Convert formulas to NNF and CNF, and use the Tseitin transformation to get an equisatisfiable CNF of linear size"
  - "Prove unsatisfiability with propositional resolution, and state soundness and refutation completeness"
  - "Evaluate first-order formulas in finite structures, and explain why first-order validity is undecidable but semi-decidable"
  - "Skolemise, unify and resolve first-order clauses to prove simple theorems automatically"
---

A chip designer has two versions of a circuit: the original, which everybody trusts, and an optimised one that is
smaller and faster. Before the optimised version is manufactured (at a cost of millions), she must be sure the two
compute the same function on **every** input. With 128 input wires there are $2^{128}$ inputs, far too many to test.
Yet the question is answered routinely, in seconds, by writing "the two circuits differ on some input" as a formula
of logic and asking a solver whether that formula can ever be true. This module is about turning questions like this,
about circuits, programs and protocols, into logic, and then answering them by machine. This first lesson builds the
language: propositional logic, which SAT solvers speak, and first-order logic, which is what specifications, SMT
solvers and proof assistants speak.

You met Boolean formulas, CNF and DPLL in theory-281 as a tool for complexity theory. Here we treat logic as an object
of study in its own right: what formulas **mean**, what it means to **prove** one, and how meaning and proof line up.

## Propositional logic: syntax and meaning

Formulas of **propositional logic** are built from **propositional variables** $p, q, r, \dots$ and the constants
$\top$ (true) and $\bot$ (false) with the connectives $\lnot$ (not), $\land$ (and), $\lor$ (or), $\to$ (implies) and
$\leftrightarrow$ (if and only if). This is the **syntax**: which strings are formulas. The **semantics** says what
they mean.

:::definition Valuations, satisfaction, validity
A **valuation** (or assignment) $v$ maps each variable to $0$ or $1$. It extends to all formulas by the truth tables:
$v(\lnot\varphi) = 1 - v(\varphi)$, $v(\varphi \land \psi) = \min(v(\varphi), v(\psi))$,
$v(\varphi \lor \psi) = \max(v(\varphi), v(\psi))$, $v(\varphi \to \psi) = v(\lnot\varphi \lor \psi)$, and
$v(\varphi \leftrightarrow \psi) = 1$ exactly when $v(\varphi) = v(\psi)$. We write $v \models \varphi$ ("$v$
**satisfies** $\varphi$") when $v(\varphi) = 1$.

* $\varphi$ is **satisfiable** if some $v \models \varphi$, and **unsatisfiable** otherwise.
* $\varphi$ is **valid** (a **tautology**), written $\models \varphi$, if every $v \models \varphi$.
* A set of formulas $\Gamma$ **entails** $\varphi$, written $\Gamma \models \varphi$, if every valuation that satisfies
  all of $\Gamma$ also satisfies $\varphi$.
* $\varphi$ and $\psi$ are **equivalent**, $\varphi \equiv \psi$, if they have the same value under every valuation.
:::

Implication is the connective that surprises people: $p \to q$ is true whenever $p$ is false. "If the moon is cheese,
then $2 + 2 = 5$" is true. This **material implication** is exactly what we want for specifications: a requirement
"if the request is authorised, then it is logged" is only broken by a request that is authorised **and** not logged.

All four notions reduce to one: satisfiability.

:::theorem
1. $\varphi$ is valid if and only if $\lnot\varphi$ is unsatisfiable.
2. $\Gamma \models \varphi$ if and only if $\Gamma \cup \{\lnot\varphi\}$ is unsatisfiable.
:::

:::proof
(2) Suppose $\Gamma \models \varphi$ and some $v$ satisfied $\Gamma \cup \{\lnot\varphi\}$. Then $v$ satisfies
$\Gamma$, so $v \models \varphi$, contradicting $v \models \lnot\varphi$. Conversely, if
$\Gamma \cup \{\lnot\varphi\}$ is unsatisfiable, then every $v$ satisfying $\Gamma$ must fail $\lnot\varphi$, that is,
satisfy $\varphi$; so $\Gamma \models \varphi$. Part (1) is the case $\Gamma = \emptyset$.
:::

This is why every tool in this module is, at heart, a satisfiability checker: to prove something, you show its
negation has no model. The circuit designer's question "are the circuits equivalent?" becomes "is
$\lnot(C_1 \leftrightarrow C_2)$ unsatisfiable?".

In code we represent a formula as a tree: a variable is a string, a constant is a Python `bool`, and a compound formula
is a tuple whose first element names the connective. This is the abstract syntax tree idea from pl-290 lesson 1.

```python run
from itertools import product

def atoms(f):
    if isinstance(f, bool): return set()
    if isinstance(f, str): return {f}
    return set().union(*(atoms(g) for g in f[1:]))

def value(f, v):
    """Truth value of formula f under valuation v (a dict from variables to bools)."""
    if isinstance(f, bool): return f
    if isinstance(f, str): return v[f]
    op, *args = f
    a = [value(g, v) for g in args]
    return {"not": lambda: not a[0], "and": lambda: a[0] and a[1], "or": lambda: a[0] or a[1],
            "imp": lambda: (not a[0]) or a[1], "iff": lambda: a[0] == a[1]}[op]()

def models(f):
    names = sorted(atoms(f))
    for bits in product([False, True], repeat=len(names)):
        v = dict(zip(names, bits))
        if value(f, v):
            yield v

def satisfiable(f): return next(models(f), None) is not None
def valid(f): return not satisfiable(("not", f))
def entails(gamma, f):
    big = ("not", f)
    for g in gamma:
        big = ("and", g, big)
    return not satisfiable(big)

peirce = ("imp", ("imp", ("imp", "p", "q"), "p"), "p")
print("Peirce's law valid?      ", valid(peirce))
print("p -> q valid?            ", valid(("imp", "p", "q")))
print("{p -> q, q -> r} |= p -> r?", entails([("imp", "p", "q"), ("imp", "q", "r")], ("imp", "p", "r")))
print("{p -> q, q} |= p?        ", entails([("imp", "p", "q"), "q"], "p"), "(affirming the consequent)")
print("models of p xor q:", list(models(("not", ("iff", "p", "q")))))
```

Truth tables decide everything, but they cost $2^n$ rows for $n$ variables. Theorem 1 of theory-281 lesson 6 tells you
not to hope for much better in the worst case: SAT is NP-complete, so validity is coNP-complete. The rest of the module
is about doing far better than $2^n$ on the formulas that arise in practice.

:::example Knights and knaves
**Problem.** On an island every inhabitant is a knight (always tells the truth) or a knave (always lies). $A$ says
"$B$ is a knave". $B$ says "$A$ and I are of the same kind". What are $A$ and $B$?

**Plan.** Let $a$ mean "$A$ is a knight" and $b$ likewise. A statement $S$ made by $A$ is true exactly when $A$ is a
knight, so it contributes the formula $a \leftrightarrow S$. Then list the models.

**Solution.**

1. $A$'s statement: $a \leftrightarrow \lnot b$.
2. $B$'s statement: $b \leftrightarrow (a \leftrightarrow b)$.
3. Find all models of the conjunction.

```python run
from itertools import product

def value(f, v):
    if isinstance(f, bool): return f
    if isinstance(f, str): return v[f]
    op, *args = f
    a = [value(g, v) for g in args]
    return {"not": lambda: not a[0], "and": lambda: a[0] and a[1], "or": lambda: a[0] or a[1],
            "imp": lambda: (not a[0]) or a[1], "iff": lambda: a[0] == a[1]}[op]()

puzzle = ("and", ("iff", "a", ("not", "b")), ("iff", "b", ("iff", "a", "b")))
for a, b in product([False, True], repeat=2):
    if value(puzzle, {"a": a, "b": b}):
        print("A is a", "knight" if a else "knave", "and B is a", "knight" if b else "knave")
```

**Check.** The only model is $a = 1, b = 0$. If $A$ is a knight, $B$ is a knave, and $B$'s claim "we are the same kind"
is false, as a knave's claim must be. The puzzle has exactly one solution, so the formula entails both $a$ and
$\lnot b$.
:::

## Normal forms and the Tseitin transformation

Solvers do not accept arbitrary formula trees. They want **conjunctive normal form** (CNF): an AND of **clauses**, each
an OR of **literals** (a variable or its negation). Getting there takes two steps.

1. **Negation normal form** (NNF): eliminate $\to$ and $\leftrightarrow$, then push $\lnot$ inwards with De Morgan's laws
   $\lnot(\varphi \land \psi) \equiv \lnot\varphi \lor \lnot\psi$, $\lnot(\varphi \lor \psi) \equiv \lnot\varphi \land \lnot\psi$
   and $\lnot\lnot\varphi \equiv \varphi$, until negation sits only on variables.
2. **Distribute** $\lor$ over $\land$: $\varphi \lor (\psi \land \chi) \equiv (\varphi \lor \psi) \land (\varphi \lor \chi)$.

Step 2 can explode. The formula $(x_1 \land y_1) \lor (x_2 \land y_2) \lor \cdots \lor (x_n \land y_n)$ has size $O(n)$,
but every equivalent CNF has at least $2^n$ clauses: each clause must pick one of $x_i, y_i$ from every disjunct.
For the circuits in the hook this is fatal.

The way out is to give up **equivalence** and ask only for **equisatisfiability**: a new formula that is satisfiable
exactly when the old one is.

:::definition Tseitin transformation
For every non-variable subformula $\psi$ of $\varphi$, introduce a fresh variable $t_\psi$ that "names" it, and add
clauses saying $t_\psi \leftrightarrow (\text{the connective applied to the names of its children})$. For
$t \leftrightarrow (a \land b)$ the clauses are $(\lnot t \lor a)$, $(\lnot t \lor b)$, $(t \lor \lnot a \lor \lnot b)$;
for $t \leftrightarrow (a \lor b)$ they are $(\lnot t \lor a \lor b)$, $(t \lor \lnot a)$, $(t \lor \lnot b)$; for
$t \leftrightarrow \lnot a$ they are $(\lnot t \lor \lnot a)$, $(t \lor a)$. Finally add the unit clause $(t_\varphi)$.
:::

:::theorem
The Tseitin CNF $T(\varphi)$ has $O(|\varphi|)$ clauses and is satisfiable if and only if $\varphi$ is. Moreover every
model of $\varphi$ extends to a model of $T(\varphi)$, and every model of $T(\varphi)$ restricted to the original
variables is a model of $\varphi$.
:::

:::proof
Each subformula contributes at most four clauses of at most three literals, giving the size bound. If $v \models
\varphi$, extend $v$ by setting $t_\psi := v(\psi)$ for every subformula; every defining clause then holds by the truth
tables, and $t_\varphi = v(\varphi) = 1$. Conversely, let $w \models T(\varphi)$. By induction on subformulas, the
defining clauses force $w(t_\psi) = w(\psi)$ (for a variable, $t_p$ is just $p$). In particular
$w(\varphi) = w(t_\varphi) = 1$.
:::

The code below produces clauses in the DIMACS convention from theory-281 (variable $i$ is the integer `i`, its negation
`-i`). It also handles $\to$ and $\leftrightarrow$ directly.

```python run
from itertools import product

def tseitin(f):
    names, clauses = {}, []
    def lit(g):
        if isinstance(g, str):
            if g not in names: names[g] = len(names) + 1
            return names[g]
        op, *args = g
        a = [lit(x) for x in args]
        t = len(names) + 1
        names[("aux", t)] = t
        if op == "not": clauses.extend([[-t, -a[0]], [t, a[0]]])
        elif op == "and": clauses.extend([[-t, a[0]], [-t, a[1]], [t, -a[0], -a[1]]])
        elif op == "or": clauses.extend([[-t, a[0], a[1]], [t, -a[0]], [t, -a[1]]])
        elif op == "imp": clauses.extend([[-t, -a[0], a[1]], [t, a[0]], [t, -a[1]]])
        elif op == "iff": clauses.extend([[-t, -a[0], a[1]], [-t, a[0], -a[1]], [t, a[0], a[1]], [t, -a[0], -a[1]]])
        return t
    clauses.append([lit(f)])
    return clauses, names

def brute_sat(clauses, n):
    return any(all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in clauses)
               for bits in product([False, True], repeat=n))

# (x1 & y1) | ... | (x4 & y4): distribution would give 2^4 = 16 clauses of length 4
f = ("and", "x1", "y1")
for i in range(2, 5):
    f = ("or", f, ("and", f"x{i}", f"y{i}"))
cnf, names = tseitin(f)
print("Tseitin:", len(cnf), "clauses over", len(names), "variables; satisfiable:", brute_sat(cnf, len(names)))
cnf2, names2 = tseitin(("and", "p", ("not", "p")))
print("p & ~p  :", cnf2, "satisfiable:", brute_sat(cnf2, len(names2)))
```

:::example Proving two circuits equivalent
**Problem.** The "optimised" circuit computes $x \oplus y$ as $(x \lor y) \land \lnot(x \land y)$; the original uses
$(x \land \lnot y) \lor (\lnot x \land y)$. Prove them equivalent, and show the method catches a bug in a third version
$(x \lor y) \land (\lnot x \lor y)$.

**Plan.** Build the **miter** formula $\lnot(C_1 \leftrightarrow C_2)$: it is satisfiable exactly when some input makes
the circuits disagree. Tseitin-encode it and test satisfiability. A model is a concrete distinguishing input.

**Solution.**

1. Build the miter for each pair.
2. Convert with Tseitin and search for a model.
3. Read the original input variables off any model.

```python run
from itertools import product

def tseitin(f):
    names, clauses = {}, []
    def lit(g):
        if isinstance(g, str):
            if g not in names: names[g] = len(names) + 1
            return names[g]
        op, *args = g
        a = [lit(x) for x in args]
        t = len(names) + 1
        names[("aux", t)] = t
        if op == "not": clauses.extend([[-t, -a[0]], [t, a[0]]])
        elif op == "and": clauses.extend([[-t, a[0]], [-t, a[1]], [t, -a[0], -a[1]]])
        elif op == "or": clauses.extend([[-t, a[0], a[1]], [t, -a[0]], [t, -a[1]]])
        elif op == "iff": clauses.extend([[-t, -a[0], a[1]], [-t, a[0], -a[1]], [t, a[0], a[1]], [t, -a[0], -a[1]]])
        return t
    clauses.append([lit(f)])
    return clauses, names

def find_model(clauses, n):
    for bits in product([False, True], repeat=n):
        if all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in clauses):
            return bits
    return None

orig = ("or", ("and", "x", ("not", "y")), ("and", ("not", "x"), "y"))
opt = ("and", ("or", "x", "y"), ("not", ("and", "x", "y")))
buggy = ("and", ("or", "x", "y"), ("or", ("not", "x"), "y"))
for name, c in [("optimised", opt), ("buggy", buggy)]:
    cnf, names = tseitin(("not", ("iff", orig, c)))
    m = find_model(cnf, len(names))
    if m is None:
        print(name, "circuit: miter unsatisfiable, so the circuits are equivalent")
    else:
        print(name, "circuit differs on input x =", int(m[names["x"] - 1]), "y =", int(m[names["y"] - 1]))
```

**Check.** The optimised circuit is equivalent. The buggy one simplifies to $y$, which differs from $x \oplus y$
whenever $x = 1$; the search reports the first such input it meets. Real equivalence checkers do exactly this, with a CDCL solver (next
lesson) instead of brute force.
:::

## Proofs: resolution, soundness and completeness

Truth tables are **semantic**: they look at all valuations. A **proof system** is **syntactic**: it gives rules for
deriving formulas from formulas, and a **proof** is a finite list of rule applications that anyone (or any program)
can check without thinking. We write $\Gamma \vdash \varphi$ when a proof of $\varphi$ from $\Gamma$ exists. The two
fundamental properties of a proof system relate $\vdash$ to $\models$:

* **Soundness**: if $\Gamma \vdash \varphi$ then $\Gamma \models \varphi$. Everything provable is true.
* **Completeness**: if $\Gamma \models \varphi$ then $\Gamma \vdash \varphi$. Everything true is provable.

There are many sound and complete systems for propositional logic. **Natural deduction**, with its introduction and
elimination rules for each connective, is the one proof assistants are built on (lesson 6). The one machines use for
automated search is **resolution**, which works on clauses and has a single rule:

$$
\frac{C \lor \ell \qquad D \lor \lnot\ell}{C \lor D}
$$

The conclusion is the **resolvent** of the two premises on the literal $\ell$. If a set of clauses lets you derive the
**empty clause** $\square$ (an OR of nothing, which is false), the set is unsatisfiable; such a derivation is a
**resolution refutation**.

:::theorem Soundness and refutation completeness of resolution
A finite set of clauses $S$ is unsatisfiable if and only if the empty clause can be derived from $S$ by resolution.
:::

:::proof
**Soundness.** If $v \models C \lor \ell$ and $v \models D \lor \lnot\ell$, then either $v(\ell) = 1$, so the second
premise forces $v \models D$, or $v(\ell) = 0$, so the first forces $v \models C$. Either way $v \models C \lor D$.
So every derived clause is true in every model of $S$; since $\square$ has no models, $S$ has none.

**Completeness**, by induction on the number $n$ of variables in an unsatisfiable $S$. If $n = 0$, the only possible
clause is $\square$, and $S$ is unsatisfiable only if it contains it. Otherwise pick a variable $p$. Let $S_p$ be the
result of setting $p$ to true: delete clauses containing $p$, and delete $\lnot p$ from the rest. Define $S_{\lnot p}$
symmetrically. Both are unsatisfiable (a model of either would extend to one of $S$) and have $n - 1$ variables, so by
induction each has a refutation. Replay the refutation of $S_p$ using the original clauses of $S$: wherever a clause had
$\lnot p$ removed, the same resolution steps now go through with $\lnot p$ carried along, so they derive either
$\square$ or the unit clause $(\lnot p)$. Likewise $S_{\lnot p}$ yields $\square$ or $(p)$. If either gives $\square$ we
are done; otherwise one more resolution of $(p)$ with $(\lnot p)$ gives $\square$.
:::

A program can apply the rule until nothing new appears. This **saturation** procedure always terminates for
propositional clauses (there are only $3^n$ possible clauses) and decides satisfiability, though it can be very slow.

```python run
from itertools import combinations

def resolvents(c1, c2):
    for lit in c1:
        if -lit in c2:
            r = (c1 - {lit}) | (c2 - {-lit})
            if not any(-x in r for x in r):        # skip tautologies like (p or ~p or ...)
                yield frozenset(r)

def refute(clauses):
    known = set(map(frozenset, clauses))
    parent = {}
    while True:
        new = set()
        for c1, c2 in combinations(list(known), 2):
            for r in resolvents(c1, c2):
                if r not in known and r not in new:
                    parent[r] = (c1, c2)
                    new.add(r)
                    if not r:
                        return parent
        if not new:
            return None
        known |= new

def show(c): return "[]" if not c else " v ".join(("~" if l < 0 else "") + "pqr"[abs(l) - 1] for l in sorted(c, key=abs))

def print_proof(c, parent, depth=0):
    if c in parent:
        a, b = parent[c]
        print_proof(a, parent, depth + 1)
        print_proof(b, parent, depth + 1)
        print("  " * depth + show(c) + "   (resolvent)")
    else:
        print("  " * depth + show(c) + "   (given)")

# p, p -> q, q -> r, ~r   (1 = p, 2 = q, 3 = r)
S = [{1}, {-1, 2}, {-2, 3}, {-3}]
parent = refute(S)
print_proof(frozenset(), parent)
print("satisfiable set gives:", refute([{1, 2}, {-1, 2}, {-2, 3}]))
```

The printed tree is a **proof certificate**: a short object that a tiny independent checker can verify. Modern SAT
solvers emit such certificates for unsatisfiable answers (next lesson), because a solver saying "no solution" is
otherwise impossible to double-check.

## First-order logic

Propositional variables cannot look inside statements. "Every process that requests the lock eventually gets it"
talks about **all** processes; "array `a` is sorted" talks about all pairs of indices. **First-order logic** (FOL)
adds objects, functions on them, relations between them, and quantifiers over them.

:::definition First-order syntax
A **signature** fixes function symbols (each with an arity; arity-0 functions are **constants**) and predicate
symbols (each with an arity). **Terms** are variables $x, y, \dots$ and applications $f(t_1, \dots, t_n)$.
**Atomic formulas** are $P(t_1, \dots, t_n)$ and $t_1 = t_2$. **Formulas** close atoms under the propositional
connectives and the quantifiers $\forall x\, \varphi$ and $\exists x\, \varphi$. An occurrence of $x$ is **bound** if
it lies inside a quantifier on $x$, and **free** otherwise. A **sentence** has no free variables.
:::

:::definition Structures and satisfaction
A **structure** $\mathcal{M}$ for a signature is a non-empty set $M$, the **domain**, with a function
$f^{\mathcal{M}} : M^n \to M$ for each $n$-ary function symbol and a relation $P^{\mathcal{M}} \subseteq M^n$ for each
$n$-ary predicate symbol. Given an **environment** $\sigma$ mapping variables to elements of $M$, terms evaluate to
elements, and $\mathcal{M}, \sigma \models \varphi$ is defined by recursion, with the key cases
$\mathcal{M}, \sigma \models \forall x\, \varphi$ iff $\mathcal{M}, \sigma[x \mapsto m] \models \varphi$ for **every**
$m \in M$, and $\exists$ with "for **some**". Validity, satisfiability and entailment are defined as before, now
quantifying over all structures.
:::

The environment $\sigma$ is the same idea as the interpreter environments of pl-290 lesson 2: a map from names to
values, extended as you go under binders. For a **finite** structure, an evaluator is a short interpreter.

```python run
def holds(M, f, env=None):
    env = env or {}
    op = f[0]
    if op == "pred":                     # ("pred", name, var1, var2, ...)
        return tuple(env[x] for x in f[2:]) in M[f[1]]
    if op == "eq":  return env[f[1]] == env[f[2]]
    if op == "not": return not holds(M, f[1], env)
    if op == "and": return holds(M, f[1], env) and holds(M, f[2], env)
    if op == "or":  return holds(M, f[1], env) or holds(M, f[2], env)
    if op == "imp": return (not holds(M, f[1], env)) or holds(M, f[2], env)
    if op == "forall": return all(holds(M, f[2], {**env, f[1]: m}) for m in M["domain"])
    if op == "exists": return any(holds(M, f[2], {**env, f[1]: m}) for m in M["domain"])
    raise ValueError(op)

# "every node has an outgoing edge" and "the relation is transitive"
serial = ("forall", "x", ("exists", "y", ("pred", "E", "x", "y")))
trans = ("forall", "x", ("forall", "y", ("forall", "z",
         ("imp", ("and", ("pred", "E", "x", "y"), ("pred", "E", "y", "z")), ("pred", "E", "x", "z")))))
cycle = {"domain": [0, 1, 2], "E": {(0, 1), (1, 2), (2, 0)}}
less = {"domain": [0, 1, 2], "E": {(a, b) for a in range(3) for b in range(3) if a < b}}
for name, M in [("3-cycle", cycle), ("< on {0,1,2}", less)]:
    print(f"{name:13} serial: {holds(M, serial)!s:5}  transitive: {holds(M, trans)}")
```

Notice that the 3-cycle is serial but not transitive, and $<$ is transitive but not serial (2 has no successor).
Together, "serial and transitive and irreflexive" has **no finite model** (follow edges until a node repeats; then
transitivity gives an edge from that node to itself), yet it is satisfiable: $<$ on the natural numbers. First-order
logic can force a model to be infinite, which is the first hint that it is much harder to decide than propositional
logic.

:::theorem Church and Turing (1936); Gödel (1929)
1. Validity of first-order sentences is **undecidable**.
2. Validity is **semi-decidable**: there is a sound and complete proof system, so a program that enumerates all proofs
   halts with "valid" on every valid sentence (and may run for ever on the others).
:::

Part 1 is a reduction in the style of theory-281 lesson 4: from a Turing machine $T$ and input $w$ one can compute a
sentence $\varphi_{T,w}$ describing configurations and transitions with predicates, which is valid exactly when $T$
halts on $w$. Part 2 is **Gödel's completeness theorem**. Together they place first-order validity exactly where
$\mathit{HALT}$ sits: recognisable but not decidable. The next section turns part 2 into a program.

:::aside Finite models are worse
You might hope that at least "does $\varphi$ have a **finite** model?" is decidable, since each finite structure can
be checked. It is semi-decidable (enumerate finite structures by size), but **Trakhtenbrot's theorem** (1950) says it
is not decidable, and validity over finite structures is not even semi-decidable. So the completeness theorem fails
if you restrict attention to finite structures, the very structures that model computers. Tools cope by working in
decidable **fragments** (the last section) or by asking humans for help (lesson 6).
:::

## Automating first-order proof: Skolemisation, unification, resolution

To refute a first-order sentence by machine, first make it a set of clauses.

1. Put it in **prenex form**, with all quantifiers in front (rename bound variables so they do not clash).
2. **Skolemise**: replace each $\exists y$ by a fresh function of the universally quantified variables to its left.
   $\forall x\, \exists y\, E(x, y)$ becomes $\forall x\, E(x, s(x))$, where $s$ "chooses" a successor. The result is
   **equisatisfiable** with the original (a model of one gives a model of the other), not equivalent.
3. Drop the $\forall$s (all remaining variables are implicitly universal) and convert the body to CNF.

Now a clause like $\lnot \mathit{Human}(x) \lor \mathit{Mortal}(x)$ stands for all its instances. **Herbrand's
theorem** says a set of clauses is unsatisfiable if and only if some **finite** set of **ground** instances (variables
replaced by terms built from the signature) is propositionally unsatisfiable. That reduces first-order refutation to
propositional refutation, except that we must guess the right instances. **Unification**, which you implemented for
type inference in pl-290 lesson 6, finds them lazily: to resolve $P(x, f(y))$ against $\lnot P(g(z), f(a))$, compute
the most general unifier $\{x \mapsto g(z), y \mapsto a\}$ and resolve the instances.

$$
\frac{C \lor P(\vec s) \qquad D \lor \lnot P(\vec t) \qquad \theta = \mathrm{mgu}(\vec s, \vec t)}{(C \lor D)\theta}
$$

With one more rule, **factoring** (unify two literals of the same clause), first-order resolution is refutation
complete: J. Alan Robinson's 1965 result, which launched automated theorem proving. Provers such as Vampire and E are
descendants.

:::example A first-order refutation
**Problem.** Prove $\{P(a),\ \forall x\,(P(x) \to P(f(x)))\} \models P(f(f(a)))$ by resolution.

**Plan.** Negate the goal and refute. The clauses are $P(a)$, $\lnot P(x) \lor P(f(x))$ and $\lnot P(f(f(a)))$.

**Solution.**

1. Resolve $P(a)$ with $\lnot P(x) \lor P(f(x))$ using $\theta = \{x \mapsto a\}$: get $P(f(a))$.
2. Resolve $P(f(a))$ with a renamed copy $\lnot P(x') \lor P(f(x'))$ using $\{x' \mapsto f(a)\}$: get $P(f(f(a)))$.
3. Resolve with $\lnot P(f(f(a)))$: the empty clause. The program below finds this automatically. Variables are
   strings and a term $f(t)$ is the tuple `("f", t)`; constants are 1-tuples like `("a",)`.

```python run
import itertools

def is_var(t): return isinstance(t, str)
def walk(t, s):
    while is_var(t) and t in s: t = s[t]
    return t
def occurs(v, t, s):
    t = walk(t, s)
    return t == v if is_var(t) else any(occurs(v, a, s) for a in t[1:])
def unify(a, b, s):
    if s is None: return None
    a, b = walk(a, s), walk(b, s)
    if a == b: return s
    if is_var(a): return None if occurs(a, b, s) else {**s, a: b}
    if is_var(b): return unify(b, a, s)
    if a[0] != b[0] or len(a) != len(b): return None
    for x, y in zip(a[1:], b[1:]):
        s = unify(x, y, s)
    return s
def apply(t, s):
    t = walk(t, s)
    return t if is_var(t) else (t[0],) + tuple(apply(a, s) for a in t[1:])

fresh = itertools.count()
def rename(clause):                       # standardise apart: each use gets new variable names
    n, m = next(fresh), {}
    def r(t):
        return m.setdefault(t, f"{t}{n}") if is_var(t) else (t[0],) + tuple(r(a) for a in t[1:])
    return frozenset((sign, p, tuple(r(a) for a in args)) for sign, p, args in clause)

def resolvents(c1, c2):
    c1, c2 = rename(c1), rename(c2)
    for l1 in c1:
        for l2 in c2:
            if l1[0] != l2[0] and l1[1] == l2[1]:
                s = {}
                for x, y in zip(l1[2], l2[2]):
                    s = unify(x, y, s)
                if s is not None:
                    yield frozenset((g, p, tuple(apply(a, s) for a in args))
                                    for g, p, args in (c1 - {l1}) | (c2 - {l2}))

def refute(clauses, rounds=5):
    known = set(map(frozenset, clauses))
    for k in range(1, rounds + 1):
        new = {r for c1, c2 in itertools.combinations(list(known), 2) for r in resolvents(c1, c2)}
        if frozenset() in new:
            return f"empty clause derived in round {k}"
        known |= new
    return "no refutation found within the round limit"

a = ("a",)
clauses = [{(True, "P", (a,))},
           {(False, "P", ("x",)), (True, "P", (("f", "x"),))},
           {(False, "P", (("f", ("f", a)),))}]
print(refute(clauses))
print("mgu of P(x, f(y)) and P(g(z), f(a)):", unify(("P", "x", ("f", "y")), ("P", ("g", "z"), ("f", a)), {}))
print("x vs f(x) (occurs check):", unify("x", ("f", "x"), {}))
```

**Check.** The prover derives the empty clause in the second round: round one produces $P(f(a))$, round two combines
that with the implication clause and the negated goal. Without the occurs check, $x$ and $f(x)$ would "unify" to an
infinite term, and the prover would become unsound.
:::

The round limit is not laziness: since validity is undecidable, no complete prover can always stop on satisfiable
input. A prover that finds no refutation within its budget has learnt nothing.

## The map of decidable logics

Practical verification lives on the border between decidable and undecidable. The table is the map for the rest of
the module.

| Logic or fragment | Satisfiability | Used by |
|---|---|---|
| Propositional logic | NP-complete | SAT solvers (lesson 2), bounded model checking (lesson 4) |
| Quantifier-free FOL with equality and uninterpreted functions | NP-complete | SMT solvers (lesson 3) |
| Linear arithmetic over $\mathbb{Z}$ (Presburger arithmetic) | decidable, very expensive with quantifiers | SMT solvers, loop analysis |
| Monadic FOL (only unary predicates); EPR ($\exists^*\forall^*$, no functions) | decidable (NEXPTIME-complete) | protocol verification |
| Temporal logics LTL and CTL over finite systems | PSPACE-complete / polynomial | model checkers (lesson 4) |
| Full first-order logic | undecidable, semi-decidable | resolution provers, SMT with quantifiers |
| Arithmetic with $+$ and $\times$ (Peano) | undecidable, and incomplete (Gödel 1931) | proof assistants (lesson 6) |

Gödel's **incompleteness** theorem (1931) should not be confused with his completeness theorem. Completeness says
first-order **logic** proves every sentence true in **all** structures. Incompleteness says no effective set of axioms
for **arithmetic** proves every sentence true in **the** natural numbers: some true statements about $\mathbb{N}$ have
no proof from the axioms.

:::warning Common mistakes
1. **Reading $p \to q$ as causation.** It is just $\lnot p \lor q$. A false premise makes it true, which is exactly why
   "every element of the empty list is positive" is true.
2. **Confusing valid and satisfiable.** Valid: true under **every** valuation. Satisfiable: true under **some**.
   $\varphi$ is valid iff $\lnot\varphi$ is unsatisfiable, **not** iff $\lnot\varphi$ is satisfiable.
3. **Expecting Tseitin to preserve equivalence.** $T(\varphi)$ has extra variables and is only equisatisfiable. Never
   use the Tseitin CNF of $\varphi$ as if it were $\varphi$ inside a larger formula without its definitions; and to
   prove $\varphi$ valid you must Tseitin-encode $\lnot\varphi$, not negate $T(\varphi)$.
4. **Swapping quantifiers.** $\forall x\, \exists y\, E(x, y)$ (everyone has a successor) differs from
   $\exists y\, \forall x\, E(x, y)$ (one node everybody points to). Skolemisation makes this concrete: $y$ becomes
   $s(x)$ in the first, a constant $c$ in the second.
5. **Skipping the occurs check or the renaming.** Without the occurs check unification is unsound; without renaming
   clauses apart, $P(x)$ and $\lnot P(f(x))$ wrongly fail to resolve even though the $x$s are unrelated.
6. **Mixing up completeness and incompleteness.** First-order logic is complete; arithmetic is incomplete. Both are
   Gödel's theorems.
:::

:::quiz Quick check
- q: 'Which statements are equivalent to "$\varphi$ is valid"? Select all that apply.'
  type: multi
  options: ['$\lnot\varphi$ is unsatisfiable', '$\varphi$ is satisfiable', '$\emptyset \models \varphi$', '$\lnot\varphi$ is satisfiable']
  answer: [A, C]
  solution: |
    1. A: by the theorem in section 1, valid iff the negation has no model. Correct.
    2. B: satisfiable is weaker; $p$ is satisfiable but not valid.
    3. C: entailment from the empty set means every valuation satisfies $\varphi$, which is validity. Correct.
    4. D: that says $\varphi$ is **not** valid.
    5. So **A and C**.
- q: 'The Tseitin CNF of a formula with $m$ connectives has how many clauses?'
  options: ['$O(m)$', '$O(2^m)$', '$O(m^2)$', 'Exactly the number of variables']
  answer: A
  solution: |
    1. Each connective introduces one fresh variable with at most four defining clauses.
    2. Plus one unit clause for the root. So $O(m)$: **A**.
    3. B is the cost of naive distribution, which Tseitin avoids. C and D do not match the construction.
- q: 'What is the most general unifier of $P(x, f(x))$ and $P(g(y), z)$?'
  options: ['$\{x \mapsto g(y),\ z \mapsto f(g(y))\}$', '$\{x \mapsto g(y)\}$', '$\{y \mapsto x,\ z \mapsto f(x)\}$', 'They do not unify']
  answer: A
  solution: |
    1. First arguments: $x$ against $g(y)$ gives $x \mapsto g(y)$.
    2. Second arguments: $f(x)$, now $f(g(y))$, against $z$ gives $z \mapsto f(g(y))$.
    3. So **A**. B leaves the second arguments different ($f(g(y))$ versus $z$).
    4. C binds $y \mapsto x$, which makes the first arguments $x$ and $g(x)$: not equal, and fixing that would need $x \mapsto g(x)$, which fails the occurs check. D is wrong because A works.
- q: 'Which of these are true of first-order logic? Select all that apply.'
  type: multi
  options: ['Validity is semi-decidable', 'Validity is decidable', 'Some satisfiable sentences have only infinite models', 'Every satisfiable sentence has a finite model']
  answer: [A, C]
  solution: |
    1. A: Gödel's completeness theorem gives a proof system; enumerating proofs semi-decides validity. Correct.
    2. B: Church and Turing showed validity is undecidable.
    3. C: "serial, transitive and irreflexive" is satisfied by $<$ on $\mathbb{N}$ but by no finite structure. Correct.
    4. D is the negation of C.
    5. So **A and C**.
:::

## Exercises

:::exercise [easy] Valid, satisfiable or neither
Write `classify(f)` that returns `"valid"`, `"satisfiable"` (satisfiable but not valid) or `"unsatisfiable"`, for
formulas in this lesson's tuple format. The helpers `atoms` and `value` are given.

```python starter
from itertools import product

def atoms(f):
    if isinstance(f, bool): return set()
    if isinstance(f, str): return {f}
    return set().union(*(atoms(g) for g in f[1:]))

def value(f, v):
    if isinstance(f, bool): return f
    if isinstance(f, str): return v[f]
    op, *args = f
    a = [value(g, v) for g in args]
    return {"not": lambda: not a[0], "and": lambda: a[0] and a[1], "or": lambda: a[0] or a[1],
            "imp": lambda: (not a[0]) or a[1], "iff": lambda: a[0] == a[1]}[op]()

def classify(f):
    pass
```

```python tests
assert classify(("or", "p", ("not", "p"))) == "valid"
assert classify(("and", "p", ("not", "p"))) == "unsatisfiable"
assert classify(("imp", "p", "q")) == "satisfiable"
assert classify(("imp", ("imp", ("imp", "p", "q"), "p"), "p")) == "valid", "Peirce's law is valid"
assert classify(True) == "valid" and classify(False) == "unsatisfiable"
assert classify(("iff", ("not", ("and", "p", "q")), ("or", ("not", "p"), ("not", "q")))) == "valid", "De Morgan"
```

:::solution
```python
from itertools import product

def atoms(f):
    if isinstance(f, bool): return set()
    if isinstance(f, str): return {f}
    return set().union(*(atoms(g) for g in f[1:]))

def value(f, v):
    if isinstance(f, bool): return f
    if isinstance(f, str): return v[f]
    op, *args = f
    a = [value(g, v) for g in args]
    return {"not": lambda: not a[0], "and": lambda: a[0] and a[1], "or": lambda: a[0] or a[1],
            "imp": lambda: (not a[0]) or a[1], "iff": lambda: a[0] == a[1]}[op]()

def classify(f):
    names = sorted(atoms(f))
    results = [value(f, dict(zip(names, bits))) for bits in product([False, True], repeat=len(names))]
    if all(results):
        return "valid"
    return "satisfiable" if any(results) else "unsatisfiable"
```
One pass over the truth table gives both answers: **all** rows true means valid, **some** row true means satisfiable.
A formula with no variables (a constant) has exactly one row, the empty valuation, which `product(..., repeat=0)`
produces correctly.
:::
:::

:::exercise [easy] Negation normal form
Write `nnf(f)` returning an equivalent formula that uses only `"and"`, `"or"` and `"not"`, where `"not"` is applied
only to variables. Eliminate `"imp"` and `"iff"` first (or as you go). Leave the constants `True`/`False` alone, but
turn `("not", True)` into `False`.

```python starter
def nnf(f):
    pass
```

```python tests
from itertools import product
def atoms(f):
    if isinstance(f, bool): return set()
    if isinstance(f, str): return {f}
    return set().union(*(atoms(g) for g in f[1:]))
def value(f, v):
    if isinstance(f, bool): return f
    if isinstance(f, str): return v[f]
    op, *args = f
    a = [value(g, v) for g in args]
    return {"not": lambda: not a[0], "and": lambda: a[0] and a[1], "or": lambda: a[0] or a[1],
            "imp": lambda: (not a[0]) or a[1], "iff": lambda: a[0] == a[1]}[op]()
def is_nnf(f):
    if isinstance(f, (bool, str)): return True
    if f[0] == "not": return isinstance(f[1], str)
    return f[0] in ("and", "or") and all(is_nnf(g) for g in f[1:])
cases = [("not", ("and", "p", ("or", "q", ("not", "r")))), ("not", ("imp", "p", "q")),
         ("iff", "p", ("not", "q")), ("not", ("iff", ("imp", "p", "q"), "r")),
         ("not", ("not", ("not", "p"))), ("not", True), ("imp", False, "p")]
for f in cases:
    g = nnf(f)
    assert is_nnf(g), f"not in NNF: {g}"
    names = sorted(atoms(f) | atoms(g))
    for bits in product([False, True], repeat=len(names)):
        v = dict(zip(names, bits))
        assert value(f, v) == value(g, v), f"nnf changed the meaning of {f}"
```

:::solution
```python
def nnf(f, negate=False):
    if isinstance(f, bool):
        return (not f) if negate else f
    if isinstance(f, str):
        return ("not", f) if negate else f
    op = f[0]
    if op == "not":
        return nnf(f[1], not negate)
    if op == "imp":                                  # p -> q  ==  ~p v q
        return nnf(("or", ("not", f[1]), f[2]), negate)
    if op == "iff":                                  # (p & q) v (~p & ~q)
        a, b = f[1], f[2]
        return nnf(("or", ("and", a, b), ("and", ("not", a), ("not", b))), negate)
    a, b = nnf(f[1], negate), nnf(f[2], negate)
    if op == "and":
        return ("or", a, b) if negate else ("and", a, b)
    return ("and", a, b) if negate else ("or", a, b)
```
Carrying a `negate` flag down the tree applies De Morgan's laws in one pass: a negated `and` becomes an `or` of negated
children, and two negations cancel because the flag flips twice. Expanding `iff` duplicates its arguments, so NNF can
be exponentially larger for nested `iff`s, one more reason solvers prefer Tseitin.
:::
:::

:::exercise [medium] Tseitin with sharing
Write `tseitin(f)` returning `(clauses, names)` as in the lesson, but **share** structurally identical subformulas: if
the same subtree appears twice it gets one auxiliary variable, not two. Support `"not"`, `"and"`, `"or"`, `"imp"`,
`"iff"`. `names` maps each original variable name to its number.

```python starter
def tseitin(f):
    pass
```

```python tests
from itertools import product
def value(f, v):
    if isinstance(f, str): return v[f]
    op, *args = f
    a = [value(g, v) for g in args]
    return {"not": lambda: not a[0], "and": lambda: a[0] and a[1], "or": lambda: a[0] or a[1],
            "imp": lambda: (not a[0]) or a[1], "iff": lambda: a[0] == a[1]}[op]()
def nvars(cl): return max(abs(l) for c in cl for l in c)
def models_projected(cl, names):
    n, out = nvars(cl), set()
    for bits in product([False, True], repeat=n):
        if all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in cl):
            out.add(tuple(sorted((k, bits[i - 1]) for k, i in names.items())))
    return out
import random
rng = random.Random(4)
def rand_f(d):
    if d == 0 or rng.random() < 0.3: return rng.choice("pqr")
    op = rng.choice(["not", "and", "or", "imp", "iff"])
    return (op, rand_f(d - 1)) if op == "not" else (op, rand_f(d - 1), rand_f(d - 1))
for _ in range(60):
    f = rand_f(4)
    if isinstance(f, str): continue
    cl, names = tseitin(f)
    vs = sorted(names)
    truth = {tuple(sorted(zip(vs, bits))) for bits in product([False, True], repeat=len(vs))
             if value(f, dict(zip(vs, bits)))}
    assert models_projected(cl, names) == truth, f"models differ for {f}"
g = ("and", "p", "q")
cl, names = tseitin(("or", g, ("not", g)))
assert nvars(cl) == 5, f"(p&q) should be named once: expected 5 variables, got {nvars(cl)}"
```

:::hint
Memoise: keep a dictionary from subformula (tuples are hashable) to its variable number, and look it up before creating
a new one. The test also checks that the models of the CNF, projected onto the original variables, are exactly the
models of the formula: that is the "moreover" part of the theorem.
:::

:::solution
```python
def tseitin(f):
    num, clauses = {}, []
    def lit(g):
        if g in num:
            return num[g]
        if isinstance(g, str):
            num[g] = len(num) + 1
            return num[g]
        op, *args = g
        a = [lit(x) for x in args]
        t = len(num) + 1
        num[g] = t
        if op == "not": clauses.extend([[-t, -a[0]], [t, a[0]]])
        elif op == "and": clauses.extend([[-t, a[0]], [-t, a[1]], [t, -a[0], -a[1]]])
        elif op == "or": clauses.extend([[-t, a[0], a[1]], [t, -a[0]], [t, -a[1]]])
        elif op == "imp": clauses.extend([[-t, -a[0], a[1]], [t, a[0]], [t, -a[1]]])
        elif op == "iff": clauses.extend([[-t, -a[0], a[1]], [-t, a[0], -a[1]],
                                          [t, a[0], a[1]], [t, -a[0], -a[1]]])
        return t
    clauses.append([lit(f)])
    names = {k: v for k, v in num.items() if isinstance(k, str)}
    return clauses, names
```
Because the defining clauses make $t_\psi \leftrightarrow \psi$ hold in every model, two occurrences of the same subtree
can safely share one name: they must have the same value anyway. Real circuits are DAGs with heavy sharing (one gate
feeds many), so this matters: the encoding is linear in the number of **gates**, not in the size of the unfolded tree,
which can be exponentially larger.
:::
:::

:::exercise [medium] Checking first-order sentences on finite structures
Extend the evaluator to **terms**: in this version atoms are `("pred", name, t1, t2, ...)` and `("eq", t1, t2)`, where
each term is a variable name (a string) or a function application `("app", fname, t1, ...)`. A structure maps each
function name to a Python dict from argument tuples to values. Write `holds(M, f, env)`.

```python starter
def holds(M, f, env=None):
    pass
```

```python tests
Z5 = {"domain": list(range(5)),
      "plus": {(a, b): (a + b) % 5 for a in range(5) for b in range(5)},
      "zero": {(): 0},
      "Lt": {(a, b) for a in range(5) for b in range(5) if a < b}}
x, y, z = "x", "y", "z"
zero = ("app", "zero")
def plus(a, b): return ("app", "plus", a, b)
comm = ("forall", x, ("forall", y, ("eq", plus(x, y), plus(y, x))))
inverse = ("forall", x, ("exists", y, ("eq", plus(x, y), zero)))
monotone = ("forall", x, ("forall", y, ("imp", ("pred", "Lt", x, y),
            ("pred", "Lt", plus(x, ("app", "one")), plus(y, ("app", "one"))))))
Z5["one"] = {(): 1}
assert holds(Z5, comm), "addition mod 5 is commutative"
assert holds(Z5, inverse), "every element has an additive inverse mod 5"
assert not holds(Z5, monotone), "adding 1 is not monotone mod 5 (3 < 4 but 4 > 0)"
assert holds(Z5, ("exists", x, ("eq", plus(x, x), ("app", "one")))), "3 + 3 = 1 mod 5"
assert not holds(Z5, ("forall", x, ("pred", "Lt", zero, x))), "0 < 0 is false"
```

:::solution
```python
def term(M, t, env):
    if isinstance(t, str):
        return env[t]
    _, fname, *args = t
    return M[fname][tuple(term(M, a, env) for a in args)]

def holds(M, f, env=None):
    env = env or {}
    op = f[0]
    if op == "pred": return tuple(term(M, t, env) for t in f[2:]) in M[f[1]]
    if op == "eq":   return term(M, f[1], env) == term(M, f[2], env)
    if op == "not":  return not holds(M, f[1], env)
    if op == "and":  return holds(M, f[1], env) and holds(M, f[2], env)
    if op == "or":   return holds(M, f[1], env) or holds(M, f[2], env)
    if op == "imp":  return (not holds(M, f[1], env)) or holds(M, f[2], env)
    if op == "forall": return all(holds(M, f[2], {**env, f[1]: m}) for m in M["domain"])
    if op == "exists": return any(holds(M, f[2], {**env, f[1]: m}) for m in M["domain"])
    raise ValueError(op)
```
Terms and formulas are two mutually recursive interpreters: terms evaluate to **elements**, formulas to **truth values**.
The quantifier cases are loops over the domain, so a formula with $k$ nested quantifiers costs $O(|M|^k)$ evaluations:
model checking a first-order sentence in a finite structure is decidable, in contrast to validity. (It is
PSPACE-complete when the formula is part of the input.)
:::
:::

:::exercise [hard] Resolution saturation as a decision procedure
Write `resolution_sat(clauses)` that returns `True` if a set of DIMACS-style clauses is satisfiable and `False`
otherwise, by saturating under resolution: keep adding non-tautological resolvents until either the empty clause appears
(unsatisfiable) or nothing new can be derived (satisfiable). To keep it fast, also apply **subsumption**: drop any clause
that is a superset of another clause you already have.

```python starter
def resolution_sat(clauses):
    pass
```

```python tests
from itertools import product
import random
def brute(cl, n):
    return any(all(any(b[abs(l) - 1] == (l > 0) for l in c) for c in cl) for b in product([0, 1], repeat=n))
rng = random.Random(7)
for _ in range(150):
    n = rng.randint(1, 5)
    cl = [[rng.choice([1, -1]) * rng.randint(1, n) for _ in range(rng.randint(1, 3))] for _ in range(rng.randint(1, 12))]
    assert resolution_sat(cl) == bool(brute(cl, n)), f"wrong answer on {cl}"
assert resolution_sat([]) is True
assert resolution_sat([[]]) is False
```

:::hint
Represent clauses as `frozenset`s. In each round, compute resolvents of all pairs, discard tautologies and any
resolvent subsumed by a known clause, and stop when a round adds nothing. Subsumption is sound because a superset
clause is implied by its subset, and refutation completeness survives it (a standard result).
:::

:::solution
```python
from itertools import combinations

def resolution_sat(clauses):
    known = set()
    for c in map(frozenset, clauses):
        if not any(-l in c for l in c):
            known.add(c)
    if frozenset() in known:
        return False
    while True:
        new = set()
        for c1, c2 in combinations(list(known), 2):
            for l in c1:
                if -l in c2:
                    r = (c1 - {l}) | (c2 - {-l})
                    if any(-x in r for x in r):
                        continue                       # tautology: useless
                    if any(k <= r for k in known | new):
                        continue                       # subsumed by something we have
                    if not r:
                        return False
                    new = {k for k in new if not r <= k}
                    new.add(r)
        if not new:
            return True
        known = {k for k in known if not any(r < k for r in new)} | new
```
By the theorem in this lesson, resolution derives $\square$ exactly when the set is unsatisfiable, and saturation must
terminate because there are finitely many clauses over $n$ variables. If it stops without $\square$, the set is
satisfiable. Subsumption keeps the clause set small without losing completeness. Even so, resolution is exponential on
some families: Haken (1985) proved every resolution refutation of the pigeonhole formulas has exponential size, and
next lesson's CDCL solvers inherit that limit, since their runs correspond to resolution proofs.
:::
:::

:::exercise [hard] Skolemisation
Formulas in prenex form are written as nested quantifiers around a quantifier-free body, for example
`("forall", "x", ("exists", "y", ("pred", "E", "x", "y")))`. Terms are variables (strings) or `("app", f, args...)`.
Write `skolemize(f)` that removes every `exists`, replacing its variable by a fresh Skolem term
`("app", "sk1", u1, ..., uk)` (names `sk1`, `sk2`, ... in order of appearance) where `u1..uk` are the universally
quantified variables **to its left**, in order. Keep the `forall`s.

```python starter
def skolemize(f):
    pass
```

```python tests
E = lambda a, b: ("pred", "E", a, b)
assert skolemize(("forall", "x", ("exists", "y", E("x", "y")))) == \
       ("forall", "x", E("x", ("app", "sk1", "x")))
assert skolemize(("exists", "y", ("forall", "x", E("x", "y")))) == \
       ("forall", "x", E("x", ("app", "sk1")))
f = ("forall", "x", ("exists", "y", ("forall", "z", ("exists", "w",
     ("and", E("x", "y"), ("pred", "R", "z", ("app", "g", "w"), "y"))))))
assert skolemize(f) == ("forall", "x", ("forall", "z",
       ("and", E("x", ("app", "sk1", "x")),
               ("pred", "R", "z", ("app", "g", ("app", "sk2", "x", "z")), ("app", "sk1", "x")))))
assert skolemize(E("a", "b")) == E("a", "b")
```

:::hint
Walk down the quantifier prefix keeping a list of universal variables seen so far and a substitution from
existential variables to Skolem terms. When you reach the body, apply the substitution to every term (recursing into
`"app"` terms and into connectives).
:::

:::solution
```python
def skolemize(f):
    count = [0]
    def subst_term(t, s):
        if isinstance(t, str):
            return s.get(t, t)
        return t[:2] + tuple(subst_term(a, s) for a in t[2:])
    def subst(g, s):
        if g[0] in ("pred", "eq"):
            head = g[:2] if g[0] == "pred" else g[:1]
            return head + tuple(subst_term(t, s) for t in g[len(head):])
        return (g[0],) + tuple(subst(h, s) for h in g[1:])
    def go(g, univ, s):
        if g[0] == "forall":
            return ("forall", g[1], go(g[2], univ + [g[1]], s))
        if g[0] == "exists":
            count[0] += 1
            sk = ("app", f"sk{count[0]}") + tuple(univ)
            return go(g[2], univ, {**s, g[1]: sk})
        return subst(g, s)
    return go(f, [], {})
```
A Skolem function makes the dependency of a witness explicit: in $\forall x\, \exists y$, the $y$ may depend on $x$,
so it becomes $sk_1(x)$; in $\exists y\, \forall x$ it may not, so it becomes a constant. The result is equisatisfiable
with the input: a model of the original lets you **define** $sk_1$ by choosing a witness for each $x$, and a model of
the Skolemised form gives witnesses directly. It is not equivalent, because the Skolemised formula mentions new symbols.
:::
:::

:::summary
- Propositional semantics is valuations and truth tables. Validity, entailment and equivalence all reduce to
  **unsatisfiability**: $\Gamma \models \varphi$ iff $\Gamma \cup \{\lnot\varphi\}$ has no model.
- CNF by distribution can be exponential; the **Tseitin transformation** gives an **equisatisfiable** CNF of linear
  size by naming subformulas. Equivalence checking of circuits uses a Tseitin-encoded **miter**.
- A proof system is **sound** (provable implies true) and **complete** (true implies provable). **Resolution** is sound
  and refutation complete for clauses, and a refutation is a checkable certificate of unsatisfiability.
- **First-order logic** adds terms, predicates and quantifiers, interpreted in **structures**. Checking a sentence in a
  finite structure is easy; **validity is undecidable** (Church, Turing) but **semi-decidable** (Gödel's completeness).
- Automated first-order proof: prenex form, **Skolemisation** (equisatisfiable), clauses, then resolution with
  **unification** (with the occurs check) and renaming apart, justified by Herbrand's theorem.
- Decidable fragments (propositional, quantifier-free theories, temporal logics on finite systems) are where SAT, SMT
  and model checkers work; full arithmetic needs interactive proof.
:::
