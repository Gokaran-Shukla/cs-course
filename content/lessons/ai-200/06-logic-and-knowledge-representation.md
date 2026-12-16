---
title: "Logic and knowledge representation"
minutes: 80
objectives:
  - "Write facts in propositional logic and evaluate sentences in a model"
  - "Decide entailment by model checking, and explain soundness and completeness"
  - "Prove entailment with resolution, and reason efficiently with Horn clauses by forward and backward chaining"
  - "Describe how SAT solvers such as DPLL work and why satisfiability is so widely used"
  - "Read first-order logic and represent knowledge with objects, relations, rules and categories"
---

On an island, every inhabitant is either a **knight**, who always tells the truth, or a
**knave**, who always lies. You meet two of them, A and B. A says: "At least one of us is a
knave." What are they? You can probably work it out with a minute of careful thought: if A were
a knave, A's statement would be true, which a knave cannot say; so A is a knight, the statement is
true, and B must be the knave. Notice what you did. You did not search a map or play against an
opponent; you *reasoned* from statements you knew to be true to a new statement that must also be
true. The agents of the earlier lessons knew their world through code written for one problem.
A **knowledge-based agent** keeps what it knows as sentences in a formal language and derives new
facts from them by general-purpose inference, so the same reasoning engine works for puzzles,
diagnosis, planning or a robot exploring a cave. This lesson builds that engine.

## Propositional logic: syntax and semantics

A **knowledge base (KB)** is a set of **sentences** in a **knowledge representation language**.
An agent **tells** the KB new sentences (what it perceives) and **asks** it questions; the answer
must follow from what has been told. Every such language needs a **syntax** (which sentences are
well formed) and a **semantics** (what makes a sentence true).

**Propositional logic** is the simplest. Its **atomic sentences** are **proposition symbols** such
as $P$, $Q$ or $\mathit{Rain}$, each standing for a statement that is true or false. Complex
sentences are built with five **connectives**:

| Connective | Name | $P \circ Q$ is true when |
|---|---|---|
| $\lnot P$ | negation, "not" | $P$ is false |
| $P \land Q$ | conjunction, "and" | both are true |
| $P \lor Q$ | disjunction, "or" (inclusive) | at least one is true |
| $P \Rightarrow Q$ | implication, "if P then Q" | $P$ is false or $Q$ is true |
| $P \Leftrightarrow Q$ | biconditional, "if and only if" | both have the same value |

A **model** fixes the truth value of every symbol. The semantics says how to compute the value of
any sentence in a model, by the table above, recursively. Implication often surprises people:
$P \Rightarrow Q$ is *true* whenever $P$ is false. "If the moon is made of cheese, then 2 + 2 = 5"
is true in propositional logic; implication makes no claim about cause, only "it is not the case
that $P$ is true and $Q$ false".

We will represent sentences in Python as nested tuples: a symbol is a string, and compound
sentences are `("not", s)`, `("and", s1, s2, ...)`, `("or", s1, s2, ...)`, `("implies", s1, s2)`
and `("iff", s1, s2)`.

```python run
from itertools import product

def pl_true(s, model):
    """Truth value of sentence s in model (a dict from symbols to bool)."""
    if isinstance(s, str):
        return model[s]
    op, *args = s
    if op == "not":
        return not pl_true(args[0], model)
    if op == "and":
        return all(pl_true(a, model) for a in args)
    if op == "or":
        return any(pl_true(a, model) for a in args)
    if op == "implies":
        return (not pl_true(args[0], model)) or pl_true(args[1], model)
    if op == "iff":
        return pl_true(args[0], model) == pl_true(args[1], model)
    raise ValueError(op)

sentences = {
    "P => Q": ("implies", "P", "Q"),
    "~Q => ~P": ("implies", ("not", "Q"), ("not", "P")),
    "Q => P": ("implies", "Q", "P"),
}
print("P     Q     | " + " | ".join(f"{name:8s}" for name in sentences))
for p, q in product([True, False], repeat=2):
    model = {"P": p, "Q": q}
    print(f"{p!s:5} {q!s:5} | " + " | ".join(f"{pl_true(s, model)!s:8}" for s in sentences.values()))
```

The columns for $P \Rightarrow Q$ and its **contrapositive** $\lnot Q \Rightarrow \lnot P$ agree in
every row: they are **logically equivalent**. The **converse** $Q \Rightarrow P$ differs, which is
why "if it rains the grass is wet" does not let you conclude rain from wet grass.

Some vocabulary you will use constantly:

- A sentence is **valid** (a **tautology**) if it is true in *every* model, like $P \lor \lnot P$.
- It is **satisfiable** if it is true in *some* model, and **unsatisfiable** if in none, like
  $P \land \lnot P$.
- $\alpha$ **entails** $\beta$, written $\alpha \models \beta$, if $\beta$ is true in every model
  in which $\alpha$ is true. Entailment is what "follows logically" means.

These are linked: $\alpha \models \beta$ exactly when $\alpha \land \lnot \beta$ is unsatisfiable.
That is proof by contradiction, and it is the basis of most automated reasoning.

## Inference by model checking

The most direct way to decide whether $\mathit{KB} \models \alpha$ is to **enumerate every model**,
and check that $\alpha$ is true in each one where the KB is true. With $n$ symbols there are $2^n$
models, so this is exponential, but it is simple and always right.

An inference algorithm is **sound** if everything it derives is really entailed, and **complete**
if it can derive everything that is entailed. Model checking by enumeration is both (for finite
propositional KBs). The cave-exploring **wumpus world** of Russell and Norvig gives a classic
test. The agent is in a grid of rooms; some rooms contain bottomless **pits**, and a room next to
a pit is **breezy**. The agent starts in room [1,1], feels no breeze there, moves to [2,1] and
feels a breeze. Let $P_{x,y}$ mean "there is a pit in $[x, y]$" and $B_{x,y}$ "$[x, y]$ is
breezy". The KB contains the rules of breezes for the squares the agent has visited, and its
percepts:

$$
\begin{aligned}
R_1&: \lnot P_{1,1} \\
R_2&: B_{1,1} \Leftrightarrow (P_{1,2} \lor P_{2,1}) \\
R_3&: B_{2,1} \Leftrightarrow (P_{1,1} \lor P_{2,2} \lor P_{3,1}) \\
R_4&: \lnot B_{1,1} \qquad R_5: B_{2,1}
\end{aligned}
$$

Is [1,2] safe? Is there a pit in [2,2]?

```python run
from itertools import product

def pl_true(s, model):
    if isinstance(s, str):
        return model[s]
    op, *args = s
    if op == "not": return not pl_true(args[0], model)
    if op == "and": return all(pl_true(a, model) for a in args)
    if op == "or": return any(pl_true(a, model) for a in args)
    if op == "implies": return (not pl_true(args[0], model)) or pl_true(args[1], model)
    if op == "iff": return pl_true(args[0], model) == pl_true(args[1], model)

def symbols_in(s, found=None):
    found = set() if found is None else found
    if isinstance(s, str):
        found.add(s)
    else:
        for a in s[1:]:
            symbols_in(a, found)
    return found

def tt_entails(kb, alpha):
    symbols = sorted(symbols_in(("and", kb, alpha)))
    kb_models = 0
    for values in product([True, False], repeat=len(symbols)):
        model = dict(zip(symbols, values))
        if pl_true(kb, model):
            kb_models += 1
            if not pl_true(alpha, model):
                return False, kb_models
    return True, kb_models

KB = ("and",
      ("not", "P11"),
      ("iff", "B11", ("or", "P12", "P21")),
      ("iff", "B21", ("or", "P11", "P22", "P31")),
      ("not", "B11"),
      "B21")

for name, query in [("no pit in [1,2]", ("not", "P12")),
                    ("no pit in [2,2]", ("not", "P22")),
                    ("pit in [2,2] or [3,1]", ("or", "P22", "P31"))]:
    entailed, models = tt_entails(KB, query)
    print(f"KB entails '{name}'? {entailed}")
```

The KB entails that [1,2] is safe: the lack of breeze in [1,1] rules out pits in both its
neighbours. It does *not* entail that [2,2] is safe, nor that it holds a pit: the breeze in [2,1]
could come from [2,2] or [3,1]. It does entail that one of them has a pit. A rational agent moves
to [1,2], not [2,2].

:::example Knights and knaves by model checking
**Problem.** A says "B is a knave." B says "A and I are of the same kind." What are A and B?

**Plan.** Let $A$ mean "A is a knight" and $B$ "B is a knight". A knight's statements are true
and a knave's false, so "A says $\varphi$" translates to $A \Leftrightarrow \varphi$. Then list
the models of the KB.

**Solution.**

1. A's statement: $A \Leftrightarrow \lnot B$.
2. B's statement, "we are of the same kind", is $A \Leftrightarrow B$, so: $B \Leftrightarrow (A \Leftrightarrow B)$.
3. Enumerate the four models and keep those where both sentences hold.

```python run
from itertools import product

def says(speaker_is_knight, statement):
    return speaker_is_knight == statement           # knights tell the truth, knaves lie

for A, B in product([True, False], repeat=2):
    kb = says(A, not B) and says(B, A == B)
    kind = lambda x: "knight" if x else "knave"
    print(f"A {kind(A):6s} B {kind(B):6s} -> {'consistent' if kb else 'impossible'}")
```

**Check.** Only one model survives: A is a knight and B is a knave. Verify it: A (truthful) says B
is a knave, which is true; B (a liar) says they are the same kind, which is false, as a knave's
statement must be. Because exactly one model satisfies the KB, the KB entails both "A is a knight"
and "B is a knave". The hook's puzzle works the same way: $A \Leftrightarrow (\lnot A \lor \lnot B)$
has the single model $A$ true, $B$ false.
:::

## Theorem proving and resolution

Model checking costs $2^n$ even when the answer follows in two steps. **Theorem proving** instead
applies **inference rules** to sentences, deriving new sentences that are guaranteed to be
entailed. Two familiar rules are **Modus Ponens** (from $\alpha \Rightarrow \beta$ and $\alpha$,
infer $\beta$) and **And-Elimination** (from $\alpha \land \beta$, infer $\alpha$). Equivalences
such as De Morgan's laws, $\lnot(\alpha \land \beta) \equiv \lnot \alpha \lor \lnot \beta$, and
$\alpha \Rightarrow \beta \equiv \lnot\alpha \lor \beta$ let you rewrite sentences.

A single rule turns out to be enough for a complete prover. **Resolution** works on **clauses**,
disjunctions of **literals** (a literal is a symbol or its negation). If one clause contains a
literal $\ell$ and another contains its complement $\lnot \ell$, they **resolve** to a clause
containing all the other literals of both:

$$\frac{\ell_1 \lor \dots \lor \ell_k \lor \ell \qquad m_1 \lor \dots \lor m_n \lor \lnot \ell}{\ell_1 \lor \dots \lor \ell_k \lor m_1 \lor \dots \lor m_n}$$

For example, "the pit is in [2,2] or [3,1]" and "there is no pit in [3,1]" resolve to "the pit is
in [2,2]". Resolving $\ell$ with $\lnot\ell$ gives the **empty clause**, which is false: a
contradiction.

Every propositional sentence can be rewritten in **conjunctive normal form (CNF)**, a conjunction
of clauses: eliminate $\Leftrightarrow$ (as two implications), eliminate $\Rightarrow$
($\alpha \Rightarrow \beta$ becomes $\lnot\alpha \lor \beta$), push $\lnot$ inwards with De Morgan's
laws, and distribute $\lor$ over $\land$. For instance $B_{1,1} \Leftrightarrow (P_{1,2} \lor P_{2,1})$
becomes the three clauses $(\lnot B_{1,1} \lor P_{1,2} \lor P_{2,1})$,
$(\lnot P_{1,2} \lor B_{1,1})$ and $(\lnot P_{2,1} \lor B_{1,1})$.

**Resolution refutation** proves $\mathit{KB} \models \alpha$ by contradiction: convert
$\mathit{KB} \land \lnot\alpha$ to CNF, then resolve pairs of clauses again and again. If the empty
clause appears, $\mathit{KB} \land \lnot\alpha$ is unsatisfiable, so the KB entails $\alpha$. If no
new clauses can be produced, it does not. This procedure is sound and complete for propositional
logic (the **ground resolution theorem**).

```python run
from itertools import combinations

def negate(literal):
    return literal[1:] if literal.startswith("~") else "~" + literal

def resolve(c1, c2):
    resolvents = []
    for lit in c1:
        if negate(lit) in c2:
            new = (c1 - {lit}) | (c2 - {negate(lit)})
            if not any(negate(l) in new for l in new):   # skip tautologies like P | ~P
                resolvents.append(frozenset(new))
    return resolvents

def refute(clauses):
    """True if the clauses are unsatisfiable (the empty clause is derived)."""
    clauses = set(clauses)
    origin = {}
    while True:
        new = set()
        for c1, c2 in combinations(clauses, 2):
            for r in resolve(c1, c2):
                if r not in clauses and r not in new:
                    origin[r] = (c1, c2)
                    new.add(r)
                if not r:
                    return True, origin
        if not new:
            return False, origin
        clauses |= new

def show(c):
    return " | ".join(sorted(c)) if c else "EMPTY"

# KB: R2 in CNF and R4, i.e. B11 <=> (P12 | P21) and ~B11.  Query: ~P12, so add its negation P12.
kb = [frozenset({"~B11", "P12", "P21"}), frozenset({"~P12", "B11"}),
      frozenset({"~P21", "B11"}), frozenset({"~B11"})]
proved, origin = refute(kb + [frozenset({"P12"})])
print("KB entails ~P12:", proved)

def explain(c, depth=0):
    if c in origin:
        a, b = origin[c]
        print("   " * depth + f"{show(c)}   from   ({show(a)})  and  ({show(b)})")
        explain(a, depth + 1); explain(b, depth + 1)
explain(frozenset())

proved, _ = refute(kb + [frozenset({"~P12"})])
print("KB entails P12:", proved)
```

The printed proof is a tree, read from the indented lines up: $\lnot P_{1,2} \lor B_{1,1}$ and
$\lnot B_{1,1}$ resolve to $\lnot P_{1,2}$ ("no breeze in [1,1], so no pit in [1,2]"), which
clashes with the assumption $P_{1,2}$ to give the empty clause. (The program may find a different
but equally valid proof if the clauses are visited in another order.) Resolution is complete, but on large
problems the number of clauses can explode, and proofs in general take exponential time (deciding
satisfiability is NP-complete, as you will see in the theory track). The art lies in restricting
the language, or in clever search.

## Horn clauses, forward and backward chaining

Many real knowledge bases need only a restricted kind of clause. A **definite clause** has exactly
one positive literal; written as an implication, it is a conjunction of positive facts implying one
positive fact, such as $L \land M \Rightarrow P$. A single positive literal ($A$) is a **fact**. A
**Horn clause** has at most one positive literal. Rule bases, database queries and the programming
language **Prolog** all use this form, because inference with it is easy: it takes time linear in
the size of the KB.

**Forward chaining** is data-driven: start from the known facts and fire every rule whose premises
are all known, adding its conclusion, until the query is derived or nothing new appears. Each rule
keeps a count of premises not yet known; when the count reaches zero, the rule fires.

```python run
from collections import deque

def forward_chain(rules, facts, query, verbose=True):
    """rules: list of (premises, conclusion). Returns True if the query is derived."""
    count = [len(premises) for premises, _ in rules]
    inferred = set()
    agenda = deque(facts)
    while agenda:
        p = agenda.popleft()
        if p == query:
            return True
        if p in inferred:
            continue
        inferred.add(p)
        for i, (premises, conclusion) in enumerate(rules):
            if p in premises:
                count[i] -= 1
                if count[i] == 0:
                    if verbose:
                        print(f"  {' & '.join(premises)} => {conclusion}   fires")
                    agenda.append(conclusion)
    return False

rules = [(["P"], "Q"), (["L", "M"], "P"), (["B", "L"], "M"),
         (["A", "P"], "L"), (["A", "B"], "L")]
print("Q derived:", forward_chain(rules, ["A", "B"], "Q"))
```

From the facts $A$ and $B$, the rule $A \land B \Rightarrow L$ fires, then $B \land L \Rightarrow M$,
then $L \land M \Rightarrow P$, then $P \Rightarrow Q$. Forward chaining is sound and, for definite
clauses, complete; it derives every atomic fact that is entailed. It is how production-rule
systems and many business rule engines work.

**Backward chaining** is goal-driven: to prove $Q$, find rules concluding $Q$ and try to prove
their premises, recursively, until reaching known facts. It touches only the facts relevant to the
query, which is often far fewer, and it is how Prolog answers questions. It must watch for loops
(here $P$ needs $L$, and one way to $L$ needs $P$) by refusing to pursue a goal already on the
current chain of subgoals.

:::example Tracing forward chaining
**Problem.** With the rules above and the facts $A$, $B$, show the order in which forward chaining
derives facts, and why the rule $A \land P \Rightarrow L$ never fires before $L$ is already known.

**Plan.** Track the agenda and each rule's count of unknown premises.

**Solution.**

1. Counts: $P{\Rightarrow}Q$: 1, $L{\land}M{\Rightarrow}P$: 2, $B{\land}L{\Rightarrow}M$: 2,
   $A{\land}P{\Rightarrow}L$: 2, $A{\land}B{\Rightarrow}L$: 2. Agenda: $A, B$.
2. Pop $A$: the counts of $A{\land}P{\Rightarrow}L$ and $A{\land}B{\Rightarrow}L$ drop to 1.
3. Pop $B$: $B{\land}L{\Rightarrow}M$ drops to 1; $A{\land}B{\Rightarrow}L$ drops to 0 and fires.
   Agenda: $L$.
4. Pop $L$: $L{\land}M{\Rightarrow}P$ drops to 1; $B{\land}L{\Rightarrow}M$ drops to 0 and fires.
   Agenda: $M$.
5. Pop $M$: $L{\land}M{\Rightarrow}P$ fires. Pop $P$: $P{\Rightarrow}Q$ fires (and
   $A{\land}P{\Rightarrow}L$ reaches 0 too and adds $L$, which is already inferred). Pop $Q$: done.

**Check.** The printed trace shows the same four firings in this order, plus the harmless fifth.
The rule $A \land P \Rightarrow L$ needs $P$, and $P$ needs $L$: there is a cycle in the rules,
but the counting algorithm handles it naturally, because each symbol is processed once. Every
rule's count only decreases, and each symbol enters `inferred` once, so the total work is linear in
the size of the KB.
:::

:::aside SAT solvers
Satisfiability is the problem underneath everything in this lesson: $\mathit{KB} \models \alpha$
iff $\mathit{KB} \land \lnot\alpha$ is unsatisfiable. The **DPLL** algorithm (Davis, Putnam,
Logemann and Loveland, 1960s) is backtracking search over truth assignments for a CNF formula, with
three improvements: **early termination** (a clause is satisfied as soon as one literal is true;
the formula fails as soon as one clause has all literals false), the **unit clause heuristic** (if a
clause has only one unassigned literal left, that literal is forced, which is constraint
propagation again), and the **pure symbol heuristic** (a symbol that appears with only one sign can
be set to make it true). Modern **CDCL** solvers add clause learning, restarts and clever data
structures, and routinely solve industrial formulas with millions of variables. Hardware
verification, software model checking, package dependency resolution and planning are all solved by
translating them into SAT. Local search also works: **WalkSAT** flips a variable in an unsatisfied
clause, a cousin of min-conflicts. You will write DPLL in the exercises.
:::

## First-order logic and knowledge representation

Propositional logic cannot say "every room next to a pit is breezy" without writing one sentence
per room. **First-order logic (FOL)** adds what natural language takes for granted: **objects**
(people, rooms, numbers), **relations** among them ($\mathit{Adjacent}(r_1, r_2)$,
$\mathit{Parent}(\mathit{Ann}, \mathit{Bob})$), **functions** ($\mathit{Mother}(\mathit{Bob})$) and
**quantifiers**:

- $\forall x\; \mathit{King}(x) \Rightarrow \mathit{Person}(x)$: "for all $x$, if $x$ is a king then
  $x$ is a person" (**universal**, usually with $\Rightarrow$);
- $\exists x\; \mathit{Crown}(x) \land \mathit{OnHead}(x, \mathit{John})$: "there is a crown on
  John's head" (**existential**, usually with $\land$).

The wumpus rule becomes one sentence:
$\forall r\; \mathit{Breezy}(r) \Leftrightarrow \exists s\; \mathit{Adjacent}(r, s) \land \mathit{Pit}(s)$.
Inference in FOL generalises the propositional methods with **unification**, which finds values for
variables that make two expressions identical (unifying $\mathit{Knows}(\mathit{John}, x)$ with
$\mathit{Knows}(y, \mathit{Mother}(y))$ gives $y = \mathit{John}$, $x = \mathit{Mother}(\mathit{John})$).
Resolution with unification is complete for FOL, but FOL entailment is only **semi-decidable**: if
$\alpha$ is entailed a proof will be found, but if it is not, the search may run forever.

**Knowledge representation** is the craft of choosing what to say. Large knowledge bases organise
objects into **categories** ($\mathit{Basketball} \subset \mathit{Ball}$), arranged in a
**taxonomy** where members **inherit** the properties of their categories (all balls are round, so
basketballs are). **Semantic networks** draw categories and objects as nodes and relations as
labelled links; **description logics**, which underlie the Web Ontology Language OWL and medical
ontologies such as SNOMED CT, make category reasoning efficient. Representing **events**, **time**
and **change**, and **default** knowledge ("birds fly", except penguins) needs further machinery,
and remains hard.

The Horn-clause subset of FOL without functions is **Datalog**, the logic behind deductive databases
and many program-analysis tools. Forward chaining a Datalog program is simple: apply every rule to
the current facts until nothing new appears (a **fixpoint**).

```python run
# facts: Parent(x, y) means x is a parent of y
parent = {("Ann", "Bob"), ("Bob", "Cara"), ("Bob", "Dev"), ("Cara", "Eli"), ("Fay", "Ann")}

# rules:  Ancestor(x, y) <= Parent(x, y)
#         Ancestor(x, z) <= Parent(x, y) and Ancestor(y, z)
ancestor = set()
rounds = 0
while True:
    rounds += 1
    new = set(parent)
    new |= {(x, z) for (x, y) in parent for (y2, z) in ancestor if y == y2}
    if new <= ancestor:
        break
    ancestor |= new

print("rounds to reach the fixpoint:", rounds)
print("ancestors of Eli:", sorted(x for x, y in ancestor if y == "Eli"))
print("descendants of Fay:", sorted(y for x, y in ancestor if x == "Fay"))
```

Two rules, applied until nothing changes, deduce every ancestor relation, including ones four
generations deep that no fact states directly. The variables $x$, $y$, $z$ make each rule cover
every person at once, which propositional logic cannot do.

:::warning Common mistakes
1. **Reading $\Rightarrow$ as causation.** $P \Rightarrow Q$ is true whenever $P$ is false, and it
   says nothing about $Q$ causing anything. In particular it does not allow you to infer $P$ from
   $Q$ (affirming the consequent).
2. **Confusing entailment with satisfiability.** "The KB does not entail $\lnot P_{2,2}$" does not
   mean it entails $P_{2,2}$. Often neither is entailed, and the agent simply does not know.
3. **Quantifier connective mix-ups.** $\forall x\; \mathit{King}(x) \land \mathit{Person}(x)$ says
   *everything* is a king; use $\Rightarrow$ with $\forall$. $\exists x\; \mathit{Crown}(x)
   \Rightarrow \mathit{OnHead}(x, \mathit{John})$ is true if anything at all is not a crown; use
   $\land$ with $\exists$.
4. **Forgetting to negate the query in resolution.** Refutation adds $\lnot\alpha$ to the KB.
   Adding $\alpha$ itself and finding a contradiction proves that $\alpha$ is *inconsistent* with
   the KB, the opposite of what you wanted.
5. **Keeping tautological resolvents.** Resolving on one pair of complementary literals at a time is
   correct; resolving two pairs at once ($P \lor Q$ with $\lnot P \lor \lnot Q$ giving the empty
   clause) is a classic error that "proves" falsehoods.
6. **Expecting forward chaining to handle any sentence.** It is complete only for definite clauses.
   A disjunctive fact like $P_{2,2} \lor P_{3,1}$ cannot be used by it at all.
:::

:::quiz Quick check
- q: "In which models is $P \\Rightarrow Q$ false?"
  options: ["$P$ true, $Q$ false", "$P$ false, $Q$ true", "$P$ false, $Q$ false", "$P$ true, $Q$ true"]
  answer: A
  solution: |
    1. $P \Rightarrow Q$ is defined as true unless the premise holds and the conclusion fails.
    2. So it is false only when $P$ is true and $Q$ is false: **A**.
    3. In B and C the premise is false, so the implication is (vacuously) true; in D both are true.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["$\\alpha \\models \\beta$ exactly when $\\alpha \\land \\lnot\\beta$ is unsatisfiable", "A valid sentence is true in at least one model but not necessarily all", "Model checking by enumeration is sound and complete for propositional logic", "Forward chaining is complete for any propositional knowledge base"]
  answer: [A, C]
  solution: |
    1. A is true: if no model makes $\alpha$ true and $\beta$ false, every model of $\alpha$ is a model of $\beta$.
    2. B describes a *satisfiable* sentence; a valid sentence is true in every model. False.
    3. C is true: enumeration checks every model, so it never errs and never misses an entailment.
    4. D is false: forward chaining is complete only for definite clauses (Horn form); it cannot use disjunctions.
- q: "What do the clauses $(A \\lor B \\lor \\lnot C)$ and $(\\lnot B \\lor D)$ resolve to?"
  options: ["$A \\lor \\lnot C \\lor D$", "$A \\lor B \\lor D$", "$A \\lor \\lnot C$", "They cannot be resolved"]
  answer: A
  solution: |
    1. The complementary pair is $B$ and $\lnot B$.
    2. Remove them and join the remaining literals: $A \lor \lnot C$ from the first and $D$ from the second.
    3. The resolvent is $A \lor \lnot C \lor D$: **A**. B keeps $B$, which was resolved away; C drops $D$; D is wrong because a complementary pair exists.
- q: "Which first-order sentence correctly says 'every student passed some exam'?"
  options: ["$\\forall s\\; \\mathit{Student}(s) \\Rightarrow \\exists e\\; \\mathit{Exam}(e) \\land \\mathit{Passed}(s, e)$", "$\\forall s\\; \\mathit{Student}(s) \\land \\exists e\\; \\mathit{Exam}(e) \\land \\mathit{Passed}(s, e)$", "$\\exists e\\; \\forall s\\; \\mathit{Student}(s) \\Rightarrow \\mathit{Passed}(s, e)$", "$\\forall s\\; \\exists e\\; \\mathit{Exam}(e) \\Rightarrow \\mathit{Passed}(s, e)$"]
  answer: A
  solution: |
    1. "Every student" is a universal restricted by $\Rightarrow$; "some exam" is an existential restricted by $\land$. That is **A**.
    2. B says everything is a student. C says there is one exam that all students passed (a stronger claim, and it lacks $\mathit{Exam}(e)$).
    3. D uses $\Rightarrow$ with $\exists$, which is satisfied by choosing any non-exam for $e$, so it says almost nothing.
:::

## Exercises

:::exercise [easy] Evaluate a sentence
Write `pl_true(s, model)` for sentences written as nested tuples, as in the lesson: a string is a
symbol, and compound sentences are `("not", s)`, `("and", ...)`, `("or", ...)`,
`("implies", a, b)` and `("iff", a, b)`. `"and"` and `"or"` may have any number of arguments.

```python starter
def pl_true(s, model):
    # your code here
    pass
```

```python tests
m = {"P": True, "Q": False, "R": True}
assert pl_true("P", m) is True
assert pl_true(("not", "Q"), m) is True
assert pl_true(("and", "P", "Q", "R"), m) is False
assert pl_true(("or", "Q", "Q", "R"), m) is True
assert pl_true(("implies", "Q", "P"), m) is True, "a false premise makes the implication true"
assert pl_true(("implies", "P", "Q"), m) is False
assert pl_true(("iff", ("not", "P"), "Q"), m) is True
```

:::solution
```python
def pl_true(s, model):
    if isinstance(s, str):
        return model[s]
    op, *args = s
    if op == "not":
        return not pl_true(args[0], model)
    if op == "and":
        return all(pl_true(a, model) for a in args)
    if op == "or":
        return any(pl_true(a, model) for a in args)
    if op == "implies":
        return (not pl_true(args[0], model)) or pl_true(args[1], model)
    if op == "iff":
        return pl_true(args[0], model) == pl_true(args[1], model)
    raise ValueError(f"unknown connective {op!r}")
```
The function follows the recursive definition of the semantics: the value of a compound sentence
depends only on the values of its parts. `all` and `any` handle any number of arguments and stop
early, just as a careful human would.
:::
:::

:::exercise [easy] Is it valid?
Write `is_valid(s, symbols)` that returns `True` if sentence `s` is true in every model over the
list `symbols`. You may use `pl_true` from the previous exercise (include it in your answer).

```python starter
from itertools import product

def pl_true(s, model):
    # copy your answer from the previous exercise
    pass

def is_valid(s, symbols):
    # your code here
    pass
```

```python tests
assert is_valid(("or", "P", ("not", "P")), ["P"]) is True
assert is_valid(("implies", "P", "Q"), ["P", "Q"]) is False
contrapositive = ("iff", ("implies", "P", "Q"), ("implies", ("not", "Q"), ("not", "P")))
assert is_valid(contrapositive, ["P", "Q"]) is True
de_morgan = ("iff", ("not", ("and", "P", "Q")), ("or", ("not", "P"), ("not", "Q")))
assert is_valid(de_morgan, ["P", "Q"]) is True
assert is_valid(("implies", ("and", ("implies", "P", "Q"), "Q"), "P"), ["P", "Q"]) is False, "affirming the consequent"
```

:::solution
```python
from itertools import product

def pl_true(s, model):
    if isinstance(s, str):
        return model[s]
    op, *args = s
    if op == "not":
        return not pl_true(args[0], model)
    if op == "and":
        return all(pl_true(a, model) for a in args)
    if op == "or":
        return any(pl_true(a, model) for a in args)
    if op == "implies":
        return (not pl_true(args[0], model)) or pl_true(args[1], model)
    if op == "iff":
        return pl_true(args[0], model) == pl_true(args[1], model)

def is_valid(s, symbols):
    return all(pl_true(s, dict(zip(symbols, values)))
               for values in product([True, False], repeat=len(symbols)))
```
`product([True, False], repeat=n)` lists all $2^n$ models. The last test checks the fallacy of
*affirming the consequent*, "if P then Q; Q; therefore P", which fails in the model where $P$ is
false and $Q$ is true.
:::
:::

:::exercise [medium] Resolve two clauses
Clauses are `frozenset`s of literals, where a literal is a string such as `"P"` or `"~P"`. Write
`resolve(c1, c2)` returning a set of all resolvents obtained by resolving on **one** complementary
pair at a time. Leave out resolvents that are tautologies (contain both `X` and `~X`).

```python starter
def resolve(c1, c2):
    # your code here
    pass
```

```python tests
f = frozenset
assert resolve(f({"A", "B", "~C"}), f({"~B", "D"})) == {f({"A", "~C", "D"})}
assert resolve(f({"P"}), f({"~P"})) == {f()}, "the empty clause"
assert resolve(f({"P", "Q"}), f({"R"})) == set()
assert resolve(f({"P", "Q"}), f({"~P", "~Q"})) == set(), "both resolvents are tautologies"
assert resolve(f({"~B11", "P12", "P21"}), f({"~P12", "B11"})) == set()
assert resolve(f({"~P21", "B11"}), f({"~B11"})) == {f({"~P21"})}
```

:::hint
For each literal `lit` in `c1`, its complement is `lit[1:]` if it starts with `~`, otherwise
`"~" + lit`. If the complement is in `c2`, the resolvent is `(c1 - {lit}) | (c2 - {complement})`.
:::

:::solution
```python
def resolve(c1, c2):
    def neg(l):
        return l[1:] if l.startswith("~") else "~" + l
    out = set()
    for lit in c1:
        if neg(lit) in c2:
            r = (c1 - {lit}) | (c2 - {neg(lit)})
            if not any(neg(l) in r for l in r):
                out.add(frozenset(r))
    return out
```
$P \lor Q$ and $\lnot P \lor \lnot Q$ can be resolved on $P$ (giving $Q \lor \lnot Q$) or on $Q$
(giving $P \lor \lnot P$); both are tautologies and useless. Resolving on both pairs at once would
give the empty clause and "prove" a contradiction from two satisfiable clauses (take $P$ true, $Q$
false), which is exactly the mistake the one-pair rule prevents.
:::
:::

:::exercise [medium] Forward chaining
Write `forward_chain(rules, facts, query)` for definite clauses: `rules` is a list of
`(premises, conclusion)` pairs, `facts` a list of known symbols. Return `True` if `query` can be
derived. Your algorithm must terminate even when rules form cycles.

```python starter
from collections import deque

def forward_chain(rules, facts, query):
    # your code here
    pass
```

```python tests
rules = [(["P"], "Q"), (["L", "M"], "P"), (["B", "L"], "M"), (["A", "P"], "L"), (["A", "B"], "L")]
assert forward_chain(rules, ["A", "B"], "Q") is True
assert forward_chain(rules, ["A"], "Q") is False, "without B nothing fires"
assert forward_chain(rules, ["A", "B"], "Z") is False
assert forward_chain([], ["X"], "X") is True
assert forward_chain([(["X"], "Y"), (["Y"], "X")], ["X"], "Y") is True
assert forward_chain([(["X"], "Y"), (["Y"], "X")], [], "Y") is False
```

:::hint
Either use the counting algorithm from the lesson, or the simpler loop: repeat "fire every rule
whose premises are all known and whose conclusion is new" until a pass adds nothing.
:::

:::solution
```python
from collections import deque

def forward_chain(rules, facts, query):
    count = [len(p) for p, _ in rules]
    inferred = set()
    agenda = deque(facts)
    while agenda:
        p = agenda.popleft()
        if p == query:
            return True
        if p in inferred:
            continue
        inferred.add(p)
        for i, (premises, conclusion) in enumerate(rules):
            if p in premises:
                count[i] -= 1
                if count[i] == 0:
                    agenda.append(conclusion)
    return False
```
Each symbol is processed at most once (the `inferred` check), so cycles such as $X \Rightarrow Y$,
$Y \Rightarrow X$ cannot cause an infinite loop. A symbol's count decreases once per rule premise
it satisfies, so the total work is proportional to the size of the rule base. (If a premise could
appear twice in one rule, a set of premises would be the safer representation.)
:::
:::

:::exercise [hard] DPLL
Write `dpll(clauses)` for a list of clauses (each a `frozenset` of literals like `"P"` or `"~P"`).
Return a satisfying model as a dictionary from symbols to booleans (it may leave irrelevant symbols
out), or `None` if the clauses are unsatisfiable. Use unit propagation; splitting on a symbol when
no unit clause remains.

```python starter
def dpll(clauses):
    # your code here
    pass
```

```python tests
f = frozenset
def satisfies(model, clauses):
    def val(l):
        return model.get(l[1:]) is False if l.startswith("~") else model.get(l) is True
    return all(any(val(l) for l in c) for c in clauses)

cs = [f({"P", "Q"}), f({"~P", "R"}), f({"~Q", "~R"}), f({"~R", "S"})]
m = dpll(cs)
assert m is not None and satisfies(m, cs), m
assert dpll([f({"P"}), f({"~P"})]) is None
assert dpll([]) == {} or satisfies(dpll([]), [])
# pigeonhole: 3 pigeons, 2 holes is unsatisfiable
pig = [f({f"p{i}h1", f"p{i}h2"}) for i in range(3)]
pig += [f({f"~p{i}h{h}", f"~p{j}h{h}"}) for h in (1, 2) for i in range(3) for j in range(i + 1, 3)]
assert dpll(pig) is None
# the wumpus KB with the negated query ~P12 added (i.e. P12) is unsatisfiable
wump = [f({"~B11", "P12", "P21"}), f({"~P12", "B11"}), f({"~P21", "B11"}), f({"~B11"}), f({"P12"})]
assert dpll(wump) is None
```

:::hint
Write `simplify(clauses, literal)`: drop every clause containing `literal` (it is satisfied) and
remove the complement of `literal` from the others. Then `dpll`: if there are no clauses, return
the model; if some clause is empty, fail; if a clause has one literal, simplify with it and recurse;
otherwise pick any literal, try it true, and if that fails try its complement.
:::

:::solution
```python
def dpll(clauses):
    def neg(l):
        return l[1:] if l.startswith("~") else "~" + l

    def simplify(clauses, lit):
        out = []
        for c in clauses:
            if lit in c:
                continue                       # clause satisfied
            out.append(c - {neg(lit)})         # complement can no longer help
        return out

    def assign(model, lit):
        model = dict(model)
        if lit.startswith("~"):
            model[lit[1:]] = False
        else:
            model[lit] = True
        return model

    def solve(clauses, model):
        if not clauses:
            return model
        if any(len(c) == 0 for c in clauses):
            return None
        for c in clauses:                      # unit propagation
            if len(c) == 1:
                (lit,) = c
                return solve(simplify(clauses, lit), assign(model, lit))
        lit = next(iter(clauses[0]))           # split
        for choice in (lit, neg(lit)):
            result = solve(simplify(clauses, choice), assign(model, choice))
            if result is not None:
                return result
        return None

    return solve([frozenset(c) for c in clauses], {})
```
Simplifying removes satisfied clauses and shortens the others; an empty clause means every literal
in it has been made false, so the branch fails. A unit clause forces its literal, which is the
propagation that makes DPLL far faster than trying all $2^n$ models. The pigeonhole formulas are
famously hard for resolution-based methods as the number of pigeons grows, though three pigeons are
easy. The wumpus test repeats the lesson's refutation: the KB plus $P_{1,2}$ is unsatisfiable, so
the KB entails $\lnot P_{1,2}$.
:::
:::

:::exercise [hard] Entailment by resolution
Write `entails(kb, literal)` where `kb` is a list of clauses (frozensets of literal strings) and
`literal` a single literal. Return `True` if the KB entails the literal, by resolution refutation:
add the clause containing the literal's complement, and resolve until the empty clause appears or
no new clauses can be added.

```python starter
from itertools import combinations

def entails(kb, literal):
    # your code here
    pass
```

```python tests
f = frozenset
wumpus = [f({"~B11", "P12", "P21"}), f({"~P12", "B11"}), f({"~P21", "B11"}), f({"~B11"})]
assert entails(wumpus, "~P12") is True
assert entails(wumpus, "~P21") is True
assert entails(wumpus, "P12") is False
assert entails(wumpus, "~B11") is True, "anything in the KB is entailed"
chain = [f({"~A", "B"}), f({"~B", "C"}), f({"A"})]
assert entails(chain, "C") is True
assert entails(chain, "~C") is False
assert entails([f({"P", "Q"}), f({"~P", "Q"})], "Q") is True, "case analysis on P"
```

:::hint
Saturate: keep a set of clauses; on each round compute all resolvents of all pairs; if the empty
clause is among them return `True`; if none is new return `False`; otherwise add them and repeat.
Skipping tautologies keeps the clause set small.
:::

:::solution
```python
from itertools import combinations

def entails(kb, literal):
    def neg(l):
        return l[1:] if l.startswith("~") else "~" + l

    def resolve(c1, c2):
        out = set()
        for lit in c1:
            if neg(lit) in c2:
                r = (c1 - {lit}) | (c2 - {neg(lit)})
                if not any(neg(l) in r for l in r):
                    out.add(frozenset(r))
        return out

    clauses = set(kb) | {frozenset({neg(literal)})}
    while True:
        new = set()
        for c1, c2 in combinations(clauses, 2):
            for r in resolve(c1, c2):
                if not r:
                    return True
                new.add(r)
        if new <= clauses:
            return False
        clauses |= new
```
The procedure always terminates in propositional logic: there are only finitely many clauses over a
finite set of symbols (each symbol is in a clause positively, negatively or not at all), so
eventually no new clause can be produced. The last test is a small piece of reasoning by cases:
$P \lor Q$ and $\lnot P \lor Q$ resolve on $P$ to give $Q$ directly. This brute-force saturation is
exponential in the worst case; real provers use strategies such as the **set of support** (always
resolve with a clause descended from the negated query) to stay focused.
:::
:::

:::summary
- A **knowledge-based agent** stores sentences in a formal language and answers questions by inference; propositional logic uses symbols and the connectives $\lnot, \land, \lor, \Rightarrow, \Leftrightarrow$, evaluated in **models**.
- $\mathit{KB} \models \alpha$ (**entailment**) means $\alpha$ is true in every model of the KB, equivalently $\mathit{KB} \land \lnot\alpha$ is **unsatisfiable**; **model checking** decides it soundly and completely in $O(2^n)$ time.
- **Resolution** on clauses in CNF is a single sound and complete rule for refutation proofs; **Horn/definite clauses** allow linear-time **forward chaining** (data-driven) and **backward chaining** (goal-driven).
- **SAT solvers** (DPLL with unit propagation; modern CDCL) decide satisfiability for huge formulas and solve many practical problems by translation.
- **First-order logic** adds objects, relations, functions and the quantifiers $\forall$ (with $\Rightarrow$) and $\exists$ (with $\land$); **knowledge representation** organises facts into categories, taxonomies and rules, as in ontologies and Datalog.
:::
