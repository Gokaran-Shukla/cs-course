---
title: "Operational semantics"
minutes: 120
objectives:
  - "Read and write inference rules, and build derivations of judgements"
  - "Define a language by small-step (structural) and big-step (natural) operational semantics"
  - "Distinguish values, normal forms and stuck terms, and prove determinism by induction on derivations"
  - "Specify call-by-value and call-by-name evaluation, including with evaluation contexts"
  - "Implement each kind of semantics as an interpreter and test that two semantics agree"
---

What does this C program print?

```c
int i = 1;
printf("%d\n", i++ + i++);
```

Different compilers print different numbers, and both are right: the C standard says the behaviour is
**undefined**, because `i` is modified twice without an intervening sequence point. You can only know that by reading
the standard, and the standard is English prose, hundreds of pages of it, which people argue about. In 1990 the
designers of Standard ML did something different: *The Definition of Standard ML* specifies the whole language with
mathematical rules, so that "what does this program do?" has exactly one answer, checkable by anyone. Later projects
gave C itself such a semantics (the CompCert verified compiler and the K framework's executable C semantics are two).
This lesson teaches the notation they use, **operational semantics**, which defines a language by rules that say how a
program takes steps. It is the foundation for everything else in the module: you cannot prove that a type system is
sound (lesson 4) until you have said precisely what running a program means.

## Judgements and inference rules

A **judgement** is a statement we may or may not be able to establish, such as "$t$ steps to $t'$", written
$t \longrightarrow t'$. An **inference rule** says how to establish a judgement from others:

$$
\frac{\text{premise}_1 \quad \cdots \quad \text{premise}_n}{\text{conclusion}}\;\textsf{(Name)}
$$

read "if all the premises hold, the conclusion holds". A rule with no premises is an **axiom**. Rules contain
**metavariables** ($t$, $v$, $x$) that stand for any term of the right kind, so one rule is really infinitely many
instances. A **derivation** is a tree of rule instances whose leaves are axioms and whose root is the judgement being
proved. A set of rules defines a relation **inductively**: the judgement holds exactly when it has a finite derivation.
That gives a proof principle, **induction on derivations** (or **rule induction**): to prove that every derivable
judgement has some property, show that each rule preserves it, assuming the property for its premises.

You have seen this in theory-481, where logical proof systems were sets of rules and proofs were derivation trees, and
in pl-290, where typing rules defined the checker. Now we use the same notation for running programs.

Our first language is Pierce's **NB**, booleans and natural numbers, small enough to see every rule at once:

$$
t \;::=\; \mathsf{true} \mid \mathsf{false} \mid \mathsf{if}\ t\ \mathsf{then}\ t\ \mathsf{else}\ t
\mid 0 \mid \mathsf{succ}\ t \mid \mathsf{pred}\ t \mid \mathsf{iszero}\ t
$$

Some terms are finished answers. These are the **values**:

$$
v \;::=\; \mathsf{true} \mid \mathsf{false} \mid nv \qquad\qquad nv \;::=\; 0 \mid \mathsf{succ}\ nv
$$

so $\mathsf{succ}\,(\mathsf{succ}\,0)$, the number 2, is a value, but $\mathsf{succ}\,(\mathsf{pred}\,0)$ is not yet.

## Small-step semantics

A **small-step** (or **structural**) operational semantics, introduced by Gordon Plotkin in 1981, defines a relation
$t \longrightarrow t'$ meaning "$t$ reduces to $t'$ in one step". There are two kinds of rule. **Computation** rules
(axioms) do real work at the top of a term:

$$
\frac{}{\mathsf{if}\ \mathsf{true}\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \longrightarrow t_2}\;\textsf{(E-IfTrue)}
\qquad
\frac{}{\mathsf{if}\ \mathsf{false}\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \longrightarrow t_3}\;\textsf{(E-IfFalse)}
$$

$$
\frac{}{\mathsf{pred}\ 0 \longrightarrow 0}\;\textsf{(E-PredZero)}
\qquad
\frac{}{\mathsf{pred}\,(\mathsf{succ}\ nv) \longrightarrow nv}\;\textsf{(E-PredSucc)}
\qquad
\frac{}{\mathsf{iszero}\ 0 \longrightarrow \mathsf{true}}\;\textsf{(E-IsZeroZero)}
\qquad
\frac{}{\mathsf{iszero}\,(\mathsf{succ}\ nv) \longrightarrow \mathsf{false}}\;\textsf{(E-IsZeroSucc)}
$$

**Congruence** rules say where computation may happen inside a term, and therefore fix the evaluation order:

$$
\frac{t_1 \longrightarrow t_1'}{\mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \longrightarrow \mathsf{if}\ t_1'\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3}\;\textsf{(E-If)}
\qquad
\frac{t_1 \longrightarrow t_1'}{\mathsf{succ}\ t_1 \longrightarrow \mathsf{succ}\ t_1'}\;\textsf{(E-Succ)}
$$

$$
\frac{t_1 \longrightarrow t_1'}{\mathsf{pred}\ t_1 \longrightarrow \mathsf{pred}\ t_1'}\;\textsf{(E-Pred)}
\qquad
\frac{t_1 \longrightarrow t_1'}{\mathsf{iszero}\ t_1 \longrightarrow \mathsf{iszero}\ t_1'}\;\textsf{(E-IsZero)}
$$

Notice what is *absent*: there is no congruence rule for the branches of an `if`, so they are evaluated only after the
condition has chosen one. The rules **are** the specification; an interpreter is a function that searches for a
derivation. Ours returns the new term together with the derivation, written as nested rule names, so you can see which
rules fired.

```python run
# NB terms: "true" | "false" | "0" | ("succ", t) | ("pred", t) | ("iszero", t) | ("if", c, a, b)
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)

def step(t):
    """Return (t2, derivation) with t --> t2, or None if no rule applies."""
    match t:
        case ("if", "true", a, _): return a, "E-IfTrue"
        case ("if", "false", _, b): return b, "E-IfFalse"
        case ("if", c, a, b):
            r = step(c)
            return r and (("if", r[0], a, b), f"E-If[{r[1]}]")
        case ("succ", t1):
            r = step(t1)
            return r and (("succ", r[0]), f"E-Succ[{r[1]}]")
        case ("pred", "0"): return "0", "E-PredZero"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv, "E-PredSucc"
        case ("pred", t1):
            r = step(t1)
            return r and (("pred", r[0]), f"E-Pred[{r[1]}]")
        case ("iszero", "0"): return "true", "E-IsZeroZero"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false", "E-IsZeroSucc"
        case ("iszero", t1):
            r = step(t1)
            return r and (("iszero", r[0]), f"E-IsZero[{r[1]}]")
    return None

def show(t):
    if isinstance(t, str): return t
    if t[0] == "if": return f"if {show(t[1])} then {show(t[2])} else {show(t[3])}"
    a = show(t[1])
    return f"{t[0]} ({a})" if " " in a else f"{t[0]} {a}"

def run(t):
    while (r := step(t)) is not None:
        print(f"  {show(t):45} --{r[1]}-->")
        t = r[0]
    print(f"  {show(t):45} {'a value' if is_value(t) else 'STUCK: a normal form that is not a value'}")

run(("if", ("iszero", ("pred", ("succ", "0"))), "0", ("succ", "0")))
print()
run(("pred", ("succ", ("succ", ("pred", "0")))))
print()
run(("succ", ("if", "true", "false", "0")))
```

:::example A derivation tree, by hand
**Problem.** Give the full derivation of the first step of
$\mathsf{if}\ (\mathsf{iszero}\,(\mathsf{pred}\,(\mathsf{succ}\,0)))\ \mathsf{then}\ 0\ \mathsf{else}\ \mathsf{succ}\,0$.

**Plan.** The term is an `if` whose condition is not a boolean, so no computation rule matches at the top; only
E-If can apply, and its premise asks us to step the condition. Repeat the question one level down until an axiom
applies.

**Solution.**

1. The condition $\mathsf{iszero}\,(\mathsf{pred}\,(\mathsf{succ}\,0))$ is not $\mathsf{iszero}\,0$ or
   $\mathsf{iszero}\,(\mathsf{succ}\,nv)$, so we need E-IsZero, whose premise steps $\mathsf{pred}\,(\mathsf{succ}\,0)$.
2. $\mathsf{pred}\,(\mathsf{succ}\,0)$ matches the axiom E-PredSucc with $nv = 0$.
3. Stacking the rules gives the tree, axiom at the top:

$$
\dfrac{\dfrac{\dfrac{}{\mathsf{pred}\,(\mathsf{succ}\,0) \longrightarrow 0}\;\textsf{E-PredSucc}}
{\mathsf{iszero}\,(\mathsf{pred}\,(\mathsf{succ}\,0)) \longrightarrow \mathsf{iszero}\,0}\;\textsf{E-IsZero}}
{\mathsf{if}\ \mathsf{iszero}\,(\mathsf{pred}\,(\mathsf{succ}\,0))\ \mathsf{then}\ 0\ \mathsf{else}\ \mathsf{succ}\,0
\longrightarrow \mathsf{if}\ \mathsf{iszero}\,0\ \mathsf{then}\ 0\ \mathsf{else}\ \mathsf{succ}\,0}\;\textsf{E-If}
$$

**Check.** The interpreter's first line reports the derivation `E-If[E-IsZero[E-PredSucc]]`, the same tree read
from the root up. Two more steps (E-If over E-IsZeroZero, then E-IfTrue) reach the value $0$.
:::

## Values, normal forms and stuck terms

A term is in **normal form** if no rule applies to it. The multi-step relation $\longrightarrow^*$ is the
reflexive-transitive closure of $\longrightarrow$: zero or more steps. Three properties of NB, each proved by
induction, are worth stating precisely.

:::theorem Determinism
If $t \longrightarrow t'$ and $t \longrightarrow t''$ then $t' = t''$.
:::

:::proof
By induction on the derivation of $t \longrightarrow t'$, considering the last rule used.

* **E-IfTrue.** Then $t = \mathsf{if}\ \mathsf{true}\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3$ and $t' = t_2$. Which
  rule could derive $t \longrightarrow t''$? Not E-IfFalse (the condition is $\mathsf{true}$). Not E-If, because its
  premise would need $\mathsf{true} \longrightarrow s$, and no rule has a value on the left (a quick separate induction
  shows values are normal forms). So the last rule is E-IfTrue too, and $t'' = t_2 = t'$.
* **E-If.** Then $t = \mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3$ with $t_1 \longrightarrow t_1'$. Since
  $t_1$ steps, it is not a value, so E-IfTrue and E-IfFalse cannot derive $t \longrightarrow t''$. So that derivation
  also ends in E-If, with some $t_1 \longrightarrow t_1''$. By the induction hypothesis on the smaller derivation of
  $t_1 \longrightarrow t_1'$, we get $t_1' = t_1''$, hence $t' = t''$.
* The remaining cases have the same shape: each computation rule's left side is a value pattern where congruence rules
  need a non-value, so at most one rule matches, and congruence cases follow from the induction hypothesis. $\blacksquare$
:::

The key step was "the left sides of different rules do not overlap". That is a property of the *rule design*: if we
added a congruence rule $\mathsf{succ}\ t \longrightarrow \ldots$ for the branches of an `if`, determinism would fail.

Every value is a normal form (no rule's left side is a value). The converse fails in NB: $\mathsf{succ}\ \mathsf{true}$
and $\mathsf{if}\ 0\ \mathsf{then}\ \mathsf{true}\ \mathsf{else}\ \mathsf{false}$ are normal forms that are **not**
values. A closed term that is in normal form but is not a value is **stuck**. Stuck terms are the formal counterpart of
a run-time type error: the machine has reached a state that its definition does not cover. Making that precise, and
then ruling it out, is the job of type soundness in lesson 4.

Finally, every NB term reaches a normal form: each step reduces the number of nodes in the term, so evaluation
**terminates**. Together with determinism, this means that $\longrightarrow^*$ gives every term exactly one normal form.

## Big-step semantics

A **big-step** (or **natural**) semantics, from Gilles Kahn in 1987, relates a term directly to its final value:
$t \Downarrow v$, "$t$ evaluates to $v$". Each rule mirrors how you would evaluate by hand, recursively:

$$
\frac{}{v \Downarrow v}\;\textsf{(B-Value)}
\qquad
\frac{t_1 \Downarrow \mathsf{true} \quad t_2 \Downarrow v_2}{\mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \Downarrow v_2}\;\textsf{(B-IfTrue)}
\qquad
\frac{t_1 \Downarrow \mathsf{false} \quad t_3 \Downarrow v_3}{\mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \Downarrow v_3}\;\textsf{(B-IfFalse)}
$$

$$
\frac{t_1 \Downarrow nv_1}{\mathsf{succ}\ t_1 \Downarrow \mathsf{succ}\ nv_1}\;\textsf{(B-Succ)}
\qquad
\frac{t_1 \Downarrow 0}{\mathsf{pred}\ t_1 \Downarrow 0}\;\textsf{(B-PredZero)}
\qquad
\frac{t_1 \Downarrow \mathsf{succ}\ nv_1}{\mathsf{pred}\ t_1 \Downarrow nv_1}\;\textsf{(B-PredSucc)}
$$

and two similar rules for $\mathsf{iszero}$. A big-step semantics translates directly into a recursive interpreter,
which is how you wrote interpreters in pl-290. The two styles define the same thing:

:::theorem Agreement of the two semantics
For every term $t$ and value $v$: $t \Downarrow v$ if and only if $t \longrightarrow^* v$.
:::

The forward direction is an induction on the derivation of $t \Downarrow v$; the backward direction is an induction on
the number of steps, using a lemma that a single step "backwards" preserves big-step results. A good habit, before (or
instead of) proving such a theorem, is to **test** it: generate thousands of random terms and compare.

```python run
import random
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)
def step(t):                                      # small-step, as above, without derivations
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case (op, t1): return (r := step(t1)) and (op, r)
    return None

def eval_big(t):
    """Return v with t ⇓ v, or None if no derivation exists."""
    if is_value(t): return t                                    # B-Value
    match t:
        case ("if", c, a, b):
            vc = eval_big(c)
            if vc == "true": return eval_big(a)                 # B-IfTrue
            if vc == "false": return eval_big(b)                # B-IfFalse
        case ("succ", t1):
            v = eval_big(t1)
            if v is not None and is_nv(v): return ("succ", v)   # B-Succ
        case ("pred", t1):
            v = eval_big(t1)
            if v == "0": return "0"                             # B-PredZero
            if v is not None and is_nv(v): return v[1]          # B-PredSucc
        case ("iszero", t1):
            v = eval_big(t1)
            if v == "0": return "true"                          # B-IsZeroZero
            if v is not None and is_nv(v): return "false"       # B-IsZeroSucc
    return None

def normal_form(t):
    while (r := step(t)) is not None: t = r
    return t

def rand_term(depth):
    if depth == 0 or random.random() < 0.25:
        return random.choice(["true", "false", "0"])
    k = random.choice(["succ", "pred", "iszero", "if"])
    if k == "if": return ("if", rand_term(depth - 1), rand_term(depth - 1), rand_term(depth - 1))
    return (k, rand_term(depth - 1))

random.seed(2026)
values = stuck = 0
for _ in range(5000):
    t = rand_term(5)
    nf, bv = normal_form(t), eval_big(t)
    if is_value(nf):
        assert bv == nf, f"disagree on {t}"
        values += 1
    else:
        assert bv is None, f"big-step found a value for the stuck term {t}"
        stuck += 1
print(f"5000 random terms: {values} evaluate to values, {stuck} get stuck; the semantics agree on all")
```

Each style has its strengths:

| | Small-step $t \longrightarrow t'$ | Big-step $t \Downarrow v$ |
|---|---|---|
| Interpreter shape | a loop over `step` | one recursive function |
| Stuck vs. loops forever | different: a stuck normal form vs. an infinite sequence | the same: no derivation either way |
| Concurrency, interleaving | natural: steps of threads interleave | awkward |
| Proof of type soundness | progress + preservation (lesson 4) | needs extra "goes wrong" rules |
| Cost model | count steps | count rule instances in the tree |

The second row is the important one. A big-step semantics cannot tell "crashed" from "ran forever", because both have
no derivation. Robin Milner's 1978 soundness theorem for ML used a semantics (a denotational one) with an explicit
error value, $\mathit{wrong}$, to make the difference visible; the same trick works for big-step rules, and
exercise 6 asks you to add it.

## Functions: call-by-value and call-by-name

Now add the lambda calculus of lesson 1 to NB, giving a language with first-class functions and numbers. Abstractions
are values: $v \;::=\; \ldots \mid \lambda x.\, t$. **Call-by-value** evaluates the function, then the argument, and
substitutes only values:

$$
\frac{t_1 \longrightarrow t_1'}{t_1\ t_2 \longrightarrow t_1'\ t_2}\;\textsf{(E-App1)}
\qquad
\frac{t_2 \longrightarrow t_2'}{v_1\ t_2 \longrightarrow v_1\ t_2'}\;\textsf{(E-App2)}
\qquad
\frac{}{(\lambda x.\, t)\ v \longrightarrow t[x := v]}\;\textsf{(E-AppAbs)}
$$

The metavariable $v_1$ in E-App2 forces left-to-right order: the argument may step only once the function is a value.
**Call-by-name** keeps E-App1 but drops E-App2 and substitutes unevaluated arguments:

$$
\frac{}{(\lambda x.\, t_1)\ t_2 \longrightarrow t_1[x := t_2]}\;\textsf{(E-AppAbs-Name)}
$$

Neither strategy reduces under $\lambda$: a function body runs only when it is called. Since we evaluate **closed**
programs and call-by-value substitutes only values, every substituted term is closed, and capture cannot happen.
Real implementations exploit this: closures and environments (pl-290) implement call-by-value substitution lazily, and
the two are provably equivalent.

### Evaluation contexts

Congruence rules multiply as a language grows. Matthias Felleisen's **reduction semantics** packs them all into one
grammar of **evaluation contexts**, terms with a single hole $[\,]$ marking where the next step happens:

$$
E \;::=\; [\,] \mid E\ t \mid v\ E \mid \mathsf{if}\ E\ \mathsf{then}\ t\ \mathsf{else}\ t
\mid \mathsf{succ}\ E \mid \mathsf{pred}\ E \mid \mathsf{iszero}\ E
$$

and a single congruence rule, where $r \leadsto r'$ ranges over the computation rules:

$$
\frac{r \leadsto r'}{E[r] \longrightarrow E[r']}\;\textsf{(E-Ctx)}
$$

The grammar says the same as E-App1 and E-App2: the hole may be in the function position, or in the argument position
once the function is a value. Replace $E\ t \mid v\ E$ by $t\ E \mid E\ v$ and you have a language that evaluates
the argument first, right to left. To take a step you
**decompose** the term into a context and a redex, **contract** the redex, and **plug** the result back in. This is
exactly how the interpreter below works, and it is how PLT Redex, the Racket tool for executable semantics, lets you
define and test a language.

```python run
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t) or (isinstance(t, tuple) and t[0] == "lam")

def subst(t, x, v):
    """t[x := v] for a CLOSED value v, so no capture is possible."""
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, b): return t if y == x else ("lam", y, subst(b, x, v))
        case str(): return t
        case (op, *kids): return (op, *[subst(k, x, v) for k in kids])

def contract(r):
    """Apply a computation rule at the top of r, or return None."""
    match r:
        case ("app", ("lam", x, b), v) if is_value(v): return subst(b, x, v)   # E-AppAbs
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
    return None

def decompose(t):
    """Return (context, redex) with t = context[redex], or None for values and stuck terms.
    A context is a list of frames, outermost first; a frame is a term containing "HOLE"."""
    if is_value(t): return None
    match t:
        case ("app", f, a) if not is_value(f): frame, sub = ("app", "HOLE", a), f      # E t
        case ("app", f, a) if not is_value(a): frame, sub = ("app", f, "HOLE"), a      # v E
        case ("if", c, a, b) if not is_value(c): frame, sub = ("if", "HOLE", a, b), c
        case (("succ" | "pred" | "iszero") as op, a) if not is_value(a): frame, sub = (op, "HOLE"), a
        case _: return ([], t) if contract(t) is not None else None
    inner = decompose(sub)
    return None if inner is None else ([frame] + inner[0], inner[1])

def plug(ctx, t):
    for frame in reversed(ctx):
        t = tuple(t if k == "HOLE" else k for k in frame)
    return t

def show(t):
    match t:
        case str(): return t
        case ("var", x): return x
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a):
            fs = show(f) if f[0] in ("var", "app") else f"({show(f)})"
            return fs + " " + (show(a) if isinstance(a, str) or a[0] == "var" else f"({show(a)})")
        case ("if", c, a, b): return f"if {show(c)} then {show(a)} else {show(b)}"
        case (op, a): return f"{op} " + (show(a) if isinstance(a, str) or a[0] == "var" else f"({show(a)})")

def run(t, limit=50):
    for _ in range(limit):
        d = decompose(t)
        if d is None: break
        ctx, r = d
        print(f"  {show(t):52} redex  {show(r)}")
        t = plug(ctx, contract(r))
    print(f"  {show(t):52} {'value' if is_value(t) else 'STUCK'}")

V = lambda x: ("var", x)
twice = ("lam", "f", ("lam", "y", ("app", V("f"), ("app", V("f"), V("y")))))
inc = ("lam", "n", ("succ", V("n")))
run(("app", ("app", twice, inc), ("succ", "0")))
print()
run(("succ", ("app", ("lam", "x", ("iszero", V("x"))), "0")))
```

The trace prints the redex chosen at each step: the context machinery finds it, and `contract` does the work. The
second program gets stuck at $\mathsf{succ}\ \mathsf{true}$, the familiar kind of run-time type error.

:::example Call-by-value versus call-by-name
**Problem.** Let $\Omega = (\lambda x.\, x\,x)\,(\lambda x.\, x\,x)$. Evaluate $(\lambda y.\, 0)\ \Omega$ and
$(\lambda y.\, \mathsf{succ}\,(\mathsf{succ}\,y))\,(\mathsf{pred}\,(\mathsf{succ}\,0))$ under both strategies.
Count the steps.

**Plan.** Under call-by-value the argument must become a value before E-AppAbs applies; under call-by-name the
argument is substituted as it stands. Follow the rules.

**Solution.**

1. CBV, first term: the function $\lambda y.\, 0$ is a value, so E-App2 steps the argument:
   $(\lambda y.\, 0)\ \Omega \longrightarrow (\lambda y.\, 0)\ \Omega \longrightarrow \cdots$ forever, because
   $\Omega \longrightarrow \Omega$.
2. CBN, first term: E-AppAbs-Name applies at once: $(\lambda y.\, 0)\ \Omega \longrightarrow 0$. One step.
3. CBV, second term: $\mathsf{pred}\,(\mathsf{succ}\,0) \longrightarrow 0$ by E-App2 over E-PredSucc, then E-AppAbs
   gives $\mathsf{succ}\,(\mathsf{succ}\,0)$. Two steps.
4. CBN, second term: substitute first, giving $\mathsf{succ}\,(\mathsf{succ}\,(\mathsf{pred}\,(\mathsf{succ}\,0)))$,
   then E-Succ twice over E-PredSucc gives $\mathsf{succ}\,(\mathsf{succ}\,0)$. Two steps again.

**Check.** Where both terminate they agree, as confluence of the underlying calculus suggests. Call-by-name
terminates more often (whenever any strategy does, for pure terms), but it may evaluate an argument **many** times:
if the body uses $y$ in $k$ places, call-by-name repeats the argument's work up to $k$ times. **Call-by-need** (lazy evaluation, as in Haskell) substitutes a shared, memoised thunk, getting
call-by-name's termination with at most one evaluation per argument. Exercise 5 implements call-by-name.
:::

:::aside Other ways to give meaning
Operational semantics is one of three classic approaches. **Denotational semantics** (Dana Scott and Christopher
Strachey, from 1969) maps each program to a mathematical object, such as a function on domains, so that the meaning
of a whole is built from the meanings of its parts. **Axiomatic semantics** defines a language by the logical
properties you can prove of programs, as with the Hoare logic of theory-481. Between operational semantics and
implementation sit **abstract machines**, such as Felleisen and Friedman's CEK machine (Control, Environment,
Kontinuation), which make the evaluation context an explicit stack and are a short step from a compiler. Harper's
*Practical Foundations for Programming Languages* uses structural operational semantics throughout; the K framework
and PLT Redex make such semantics executable, so a language definition can be run and tested like a program.
:::

:::warning Common mistakes
1. **Forgetting that congruence rules fix the order.** Removing E-App2's requirement that the function be a value, or
   adding a congruence rule for `if` branches, silently changes the language and can break determinism.
2. **Confusing normal forms with values.** Every value is a normal form; not every normal form is a value. The gap is
   exactly the stuck terms.
3. **Using a big-step semantics to talk about crashes.** "No derivation" means "stuck *or* diverging". If you need to
   tell them apart, use small steps or add explicit error rules.
4. **Matching a rule too eagerly.** E-PredSucc applies to $\mathsf{pred}\,(\mathsf{succ}\ nv)$ only when the inner term
   is a *numeric value*. $\mathsf{pred}\,(\mathsf{succ}\,(\mathsf{pred}\,0))$ must first step inside.
5. **Capture in call-by-name.** Call-by-name substitutes open terms only if you evaluate under binders; for closed
   programs it is safe, but the moment you reduce under $\lambda$ you need lesson 1's capture-avoiding substitution.
:::

:::quiz Quick check
- q: "Which of these NB terms are stuck? Select all that apply."
  type: multi
  options: ["$\\mathsf{succ}\\ \\mathsf{false}$", "$\\mathsf{pred}\\ 0$", "$\\mathsf{if}\\ 0\\ \\mathsf{then}\\ 0\\ \\mathsf{else}\\ 0$", "$\\mathsf{iszero}\\,(\\mathsf{succ}\\ \\mathsf{true})$", "$\\mathsf{succ}\\,(\\mathsf{succ}\\ 0)$"]
  answer: [A, C, D]
  solution: |
    1. A: no computation rule mentions $\mathsf{succ}$ at the top, and E-Succ needs $\mathsf{false}$ to step, which it cannot. Normal form, not a value: stuck.
    2. B: E-PredZero applies, giving $0$. Not stuck.
    3. C: E-IfTrue and E-IfFalse need a boolean condition; E-If needs the condition $0$ to step. Nothing applies: stuck.
    4. D: E-IsZeroSucc needs $\mathsf{succ}\ nv$, but $\mathsf{true}$ is not a numeric value; E-IsZero would need $\mathsf{succ}\ \mathsf{true}$ to step, which needs $\mathsf{true}$ to step. Stuck.
    5. E is a numeric value, so it is a normal form but not stuck. The answer is **A, C, D**.
- q: "Under call-by-value, which rule takes the first step of $(\\lambda x.\\, x)\\,(\\mathsf{pred}\\ 0)$?"
  options: ["E-AppAbs", "E-App1 over E-PredZero", "E-App2 over E-PredZero", "No rule: the term is stuck"]
  answer: C
  solution: |
    1. E-AppAbs needs the argument to be a value; $\mathsf{pred}\ 0$ is not, so A is wrong.
    2. E-App1 steps the function part, but $\lambda x.\, x$ is already a value and cannot step, so B is wrong.
    3. The function is a value $v_1$, so E-App2 may step the argument, with premise $\mathsf{pred}\ 0 \longrightarrow 0$ by E-PredZero: **C**.
    4. D is wrong because a step exists.
- q: "Why can a big-step semantics not distinguish a stuck term from a diverging one?"
  options: ["Because big-step semantics is non-deterministic", "Because in both cases there is no derivation of $t \\Downarrow v$ for any $v$", "Because big-step rules cannot mention values", "It can: diverging terms have infinite derivations"]
  answer: B
  solution: |
    1. A derivation is a finite tree. A stuck term has no tree because no rule applies at some point; a diverging term has no tree because every attempt needs an infinite one.
    2. Either way, the only observation is "no derivation exists": **B**.
    3. A is false (NB's big-step relation is deterministic). C is false (rules mention values everywhere). D is false: derivations in an inductive definition are finite by definition, so infinite ones are not derivations.
- q: "In the evaluation-context grammar $E ::= [\\,] \\mid E\\ t \\mid v\\ E \\mid \\ldots$, what does replacing $v\\ E$ by $t\\ E$ change?"
  options: ["Nothing", "Arguments could be evaluated before the function is a value, so evaluation is no longer deterministic", "The language becomes call-by-name", "Functions could be evaluated under their binders"]
  answer: B
  solution: |
    1. With $t\ E$, the hole can sit in the argument even when the function part is not yet a value.
    2. A term like $(\mathsf{pred}\ 0)\,(\mathsf{pred}\ 0)$ can then be decomposed in two ways (hole on the left, or hole on the right), so two different steps are possible: determinism is lost. **B**.
    3. A is wrong for that reason. C is wrong: arguments are still evaluated, only earlier. D is wrong: no context goes under $\lambda$.
:::

## Exercises

:::exercise [easy] Values
Write `is_nv(t)` and `is_value(t)` for NB terms, represented as in the lesson: `"true"`, `"false"`, `"0"`,
`("succ", t)`, `("pred", t)`, `("iszero", t)`, `("if", c, a, b)`.

```python starter
def is_nv(t):
    pass

def is_value(t):
    pass
```

```python tests
assert is_nv("0") and is_nv(("succ", ("succ", "0")))
assert not is_nv("true")
assert not is_nv(("succ", ("pred", "0"))), "succ (pred 0) is not yet a value"
assert not is_nv(("succ", "true"))
assert is_value("true") and is_value("false") and is_value(("succ", "0"))
assert not is_value(("pred", "0")) and not is_value(("if", "true", "0", "0"))
assert not is_value(("iszero", "0"))
```

:::solution
```python
def is_nv(t):
    return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))

def is_value(t):
    return t in ("true", "false") or is_nv(t)
```
The functions transcribe the grammars $nv ::= 0 \mid \mathsf{succ}\ nv$ and $v ::= \mathsf{true} \mid \mathsf{false} \mid nv$.
The recursion in `is_nv` is what rules out $\mathsf{succ}\ \mathsf{true}$: the *argument* of `succ` must itself be a
numeric value.
:::
:::

:::exercise [easy] Classify the normal form
Using the provided `step`, write `classify(t)` that runs `t` to its normal form and returns `("value", v)` or
`("stuck", s)`, and `steps(t)` that returns the number of steps taken.

```python starter
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)
def step(t):
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case (op, t1): return (r := step(t1)) and (op, r)
    return None

def classify(t):
    pass

def steps(t):
    pass
```

```python tests
t = ("if", ("iszero", ("pred", ("succ", "0"))), "0", ("succ", "0"))
assert classify(t) == ("value", "0")
assert steps(t) == 3
assert classify(("succ", ("if", "true", "false", "0"))) == ("stuck", ("succ", "false"))
assert classify("true") == ("value", "true") and steps("true") == 0
assert classify(("pred", ("succ", ("succ", ("pred", "0"))))) == ("value", ("succ", "0"))
assert steps(("pred", ("succ", ("succ", ("pred", "0"))))) == 2
assert classify(("if", "0", "true", "false"))[0] == "stuck"
```

:::solution
```python
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)
def step(t):
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case (op, t1): return (r := step(t1)) and (op, r)
    return None

def classify(t):
    while (r := step(t)) is not None:
        t = r
    return ("value", t) if is_value(t) else ("stuck", t)

def steps(t):
    n = 0
    while (r := step(t)) is not None:
        t, n = r, n + 1
    return n
```
Because NB terminates, the loop always ends; the normal form is then either a value or, by definition, stuck. This
is the "small-step interpreter is a loop over `step`" shape from the comparison table.
:::
:::

:::exercise [medium] Adding addition
Extend NB's small-step semantics with $\mathsf{plus}\ t_1\ t_2$, represented as `("plus", t1, t2)`. Evaluate the
left operand first, then the right, then compute by these rules:

$$
\frac{}{\mathsf{plus}\ 0\ nv \longrightarrow nv}\;\textsf{(E-PlusZero)}
\qquad
\frac{}{\mathsf{plus}\,(\mathsf{succ}\ nv_1)\ nv_2 \longrightarrow \mathsf{succ}\,(\mathsf{plus}\ nv_1\ nv_2)}\;\textsf{(E-PlusSucc)}
$$

Write the two congruence rules yourself (in the code), keeping the semantics deterministic.

```python starter
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)

def step(t):
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        # add plus here, before the generic congruence cases
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case (op, t1): return (r := step(t1)) and (op, r)
    return None

def evaluate(t):
    while (r := step(t)) is not None:
        t = r
    return t
```

```python tests
def num(n): return "0" if n == 0 else ("succ", num(n - 1))
for a in range(4):
    for b in range(4):
        assert evaluate(("plus", num(a), num(b))) == num(a + b), f"{a}+{b}"
assert evaluate(("plus", ("pred", num(3)), ("plus", num(1), num(1)))) == num(4)
# left operand first:
assert step(("plus", ("pred", num(1)), ("pred", num(1)))) == ("plus", "0", ("pred", num(1)))
assert step(("plus", num(1), ("pred", num(1)))) == ("plus", num(1), "0")
assert evaluate(("plus", "true", num(1))) == ("plus", "true", num(1)), "stuck"
assert evaluate(("plus", num(1), "false"))[0] == "plus", "stuck"
```

:::hint
Order the cases: the two computation rules first (both need numeric values), then "left operand steps"
(when it is not a value), then "right operand steps" when the left operand **is** a value. Place them before the
generic `(op, t1)` case, which matches only pairs.
:::

:::solution
```python
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)

def step(t):
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case ("plus", "0", nv) if is_nv(nv): return nv                                   # E-PlusZero
        case ("plus", ("succ", n1), n2) if is_nv(n1) and is_nv(n2):
            return ("succ", ("plus", n1, n2))                                            # E-PlusSucc
        case ("plus", t1, t2) if not is_value(t1): return (r := step(t1)) and ("plus", r, t2)   # E-Plus1
        case ("plus", v1, t2): return (r := step(t2)) and ("plus", v1, r)                       # E-Plus2
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case (op, t1): return (r := step(t1)) and (op, r)
    return None

def evaluate(t):
    while (r := step(t)) is not None:
        t = r
    return t
```
In rule form the congruences are $\dfrac{t_1 \longrightarrow t_1'}{\mathsf{plus}\ t_1\ t_2 \longrightarrow \mathsf{plus}\ t_1'\ t_2}$
and $\dfrac{t_2 \longrightarrow t_2'}{\mathsf{plus}\ v_1\ t_2 \longrightarrow \mathsf{plus}\ v_1\ t_2'}$. Requiring
$v_1$ in the second keeps the rules from overlapping, so determinism still holds. E-PlusSucc produces a new `plus`
under a `succ`, which E-Succ then reduces: a small-step semantics expresses recursion by **rewriting**, not by calling.
:::
:::

:::exercise [medium] Prove that big-step evaluation is deterministic
Prove: if $t \Downarrow v$ and $t \Downarrow v'$ then $v = v'$, for NB's big-step rules. Write a careful proof, naming
the induction and handling at least the cases B-Value, B-IfTrue and B-PredSucc in full.

:::hint
Induct on the derivation of $t \Downarrow v$ and look at the last rule. For each case, ask which rules could have
ended the *other* derivation, $t \Downarrow v'$. Two different rules can end derivations for the same $t$ only if their
conclusions have the same shape, and then their premises must disagree, which the induction hypothesis rules out.
:::

:::solution
We prove, by induction on the derivation $\mathcal{D}$ of $t \Downarrow v$, that for every $v'$ with $t \Downarrow v'$
we have $v = v'$. Consider the last rule of $\mathcal{D}$.

1. **B-Value.** Then $t$ is a value and $v = t$. The other derivation of $t \Downarrow v'$ can end in B-Value, giving
   $v' = t$, or, if $t = \mathsf{succ}\ nv$, in B-Succ, because a numeric value is also a `succ` term. So we first prove a
   small lemma, "if $u$ is a value and $u \Downarrow w$ then $w = u$", by induction on the derivation of $u \Downarrow w$:
   B-Value gives it at once, and B-Succ gives $\mathsf{succ}\ nv \Downarrow \mathsf{succ}\ w_1$ with $nv \Downarrow w_1$,
   so $w_1 = nv$ by the lemma's induction hypothesis. The lemma gives $v' = t = v$.
2. **B-IfTrue.** Then $t = \mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3$, with sub-derivations
   $t_1 \Downarrow \mathsf{true}$ and $t_2 \Downarrow v$. The other derivation ends in B-IfTrue or B-IfFalse (an `if`
   is not a value). If B-IfFalse, it contains $t_1 \Downarrow \mathsf{false}$; the induction hypothesis on the
   sub-derivation $t_1 \Downarrow \mathsf{true}$ gives $\mathsf{false} = \mathsf{true}$, a contradiction. So it ends in
   B-IfTrue with $t_2 \Downarrow v'$, and the induction hypothesis on $t_2 \Downarrow v$ gives $v = v'$.
3. **B-PredSucc.** Then $t = \mathsf{pred}\ t_1$ with $t_1 \Downarrow \mathsf{succ}\ nv_1$ and $v = nv_1$. The other
   derivation ends in B-PredZero or B-PredSucc. B-PredZero would need $t_1 \Downarrow 0$, and the induction hypothesis
   gives $0 = \mathsf{succ}\ nv_1$, impossible. So it is B-PredSucc with $t_1 \Downarrow \mathsf{succ}\ nv_1'$, and the
   induction hypothesis gives $\mathsf{succ}\ nv_1 = \mathsf{succ}\ nv_1'$, so $v = nv_1 = nv_1' = v'$.
4. The remaining cases (B-IfFalse, B-Succ, B-PredZero, the two `iszero` rules) are symmetric. $\blacksquare$

The pattern, "the induction hypothesis forces the premises of the two derivations to agree, so the conclusions do",
is the big-step analogue of the small-step determinism proof. The subtle point is case 1: values can be the subject of
two rules (B-Value and B-Succ), which is why many presentations omit B-Value for `succ` terms or prove the lemma first.
:::
:::

:::exercise [hard] Call-by-name
Write `step_name(t)` for the lambda calculus with NB under **call-by-name**: E-App1, E-AppAbs-Name (substitute the
argument unevaluated), and the NB rules. There is no E-App2. Programs are closed and we never step under a
$\lambda$, so every substituted argument is a closed term and the given capture-unaware `subst` is safe. Return `None`
for normal forms.

```python starter
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t) or (isinstance(t, tuple) and t[0] == "lam")

def subst(t, x, s):
    match t:
        case ("var", y): return s if y == x else t
        case ("lam", y, b): return t if y == x else ("lam", y, subst(b, x, s))
        case str(): return t
        case (op, *kids): return (op, *[subst(k, x, s) for k in kids])

def step_name(t):
    pass

def run_name(t, limit=1000):
    for n in range(limit):
        r = step_name(t)
        if r is None:
            return t, n
        t = r
    return None
```

```python tests
V = lambda x: ("var", x)
w = ("lam", "x", ("app", V("x"), V("x")))
Omega = ("app", w, w)
assert run_name(("app", ("lam", "y", "0"), Omega)) == ("0", 1), "the argument is never evaluated"
arg = ("pred", ("succ", "0"))
assert step_name(("app", ("lam", "y", ("succ", V("y"))), arg)) == ("succ", arg), "substitute unevaluated"
assert run_name(("app", ("lam", "y", ("succ", ("succ", V("y")))), arg)) == (("succ", ("succ", "0")), 2)
twice = ("lam", "f", ("lam", "y", ("app", V("f"), ("app", V("f"), V("y")))))
inc = ("lam", "n", ("succ", V("n")))
nf, n = run_name(("app", ("app", twice, inc), "0"))
assert nf == ("succ", ("succ", "0"))
assert step_name(("succ", "true")) is None
assert step_name(("lam", "x", ("pred", "0"))) is None, "no evaluation under λ"
assert run_name(Omega, limit=50) is None
```

:::hint
Handle `("app", f, a)` in two cases: if `f` is a `lam`, substitute `a` into its body; otherwise step `f`. All NB rules
are as before. Do not step `a`.
:::

:::solution
```python
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t) or (isinstance(t, tuple) and t[0] == "lam")

def subst(t, x, s):
    match t:
        case ("var", y): return s if y == x else t
        case ("lam", y, b): return t if y == x else ("lam", y, subst(b, x, s))
        case str(): return t
        case (op, *kids): return (op, *[subst(k, x, s) for k in kids])

def step_name(t):
    match t:
        case ("app", ("lam", x, b), a): return subst(b, x, a)                    # E-AppAbs-Name
        case ("app", f, a): return (r := step_name(f)) and ("app", r, a)        # E-App1
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("if", c, a, b): return (r := step_name(c)) and ("if", r, a, b)
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case (("succ" | "pred" | "iszero") as op, t1): return (r := step_name(t1)) and (op, r)
    return None

def run_name(t, limit=1000):
    for n in range(limit):
        r = step_name(t)
        if r is None:
            return t, n
        t = r
    return None
```
The only difference from call-by-value is the missing E-App2 and the absent "is a value" guard on the argument. That
is why $(\lambda y.\, 0)\ \Omega$ finishes in one step. In `twice inc 0` the inner call `inc 0` is passed to the
outer `inc` unevaluated and only computed when `succ` needs it. Count the steps of a program that uses its argument
twice under both strategies, and you will see call-by-name repeat work that call-by-value does once.
:::
:::

:::exercise [hard] A big-step evaluator that can go wrong
Milner's trick: add a result $\mathit{wrong}$ so that big-step evaluation distinguishes stuck from not-yet-finished.
Write `eval_w(t)` for NB that returns a value, or the string `"wrong"` whenever evaluation would get stuck. Then check
your evaluator against the small-step semantics: for every term, `eval_w(t)` must equal the normal form if that is a
value, and `"wrong"` if the normal form is stuck.

```python starter
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)

def eval_w(t):
    pass
```

```python tests
import random
def step(t):
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case (op, t1): return (r := step(t1)) and (op, r)
    return None
def nf(t):
    while (r := step(t)) is not None: t = r
    return t
def rand_term(d):
    if d == 0 or random.random() < 0.25: return random.choice(["true", "false", "0"])
    k = random.choice(["succ", "pred", "iszero", "if"])
    if k == "if": return ("if", rand_term(d - 1), rand_term(d - 1), rand_term(d - 1))
    return (k, rand_term(d - 1))
assert eval_w(("succ", "true")) == "wrong"
assert eval_w(("if", "true", "0", ("succ", "true"))) == "0", "the unchosen branch is never evaluated"
assert eval_w(("pred", ("succ", ("iszero", "0")))) == "wrong"
random.seed(7)
for _ in range(3000):
    t = rand_term(5)
    n = nf(t)
    expected = n if is_value(n) else "wrong"
    assert eval_w(t) == expected, f"{t}: expected {expected}, got {eval_w(t)}"
```

:::hint
Every rule that inspects a sub-result needs a "wrong" rule for the shapes it does not expect, and every rule must
propagate `"wrong"` from its premises. For instance, if the condition of an `if` evaluates to anything other than a
boolean (a number, or `"wrong"`), the whole `if` is `"wrong"`.
:::

:::solution
```python
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)

def eval_w(t):
    if is_value(t):
        return t
    match t:
        case ("if", c, a, b):
            vc = eval_w(c)
            if vc == "true": return eval_w(a)
            if vc == "false": return eval_w(b)
            return "wrong"                      # a number, or wrong, in the condition
        case ("succ", t1):
            v = eval_w(t1)
            return ("succ", v) if v != "wrong" and is_nv(v) else "wrong"
        case ("pred", t1):
            v = eval_w(t1)
            if v == "0": return "0"
            if v != "wrong" and is_nv(v): return v[1]
            return "wrong"
        case ("iszero", t1):
            v = eval_w(t1)
            if v == "0": return "true"
            if v != "wrong" and is_nv(v): return "false"
            return "wrong"
    return "wrong"
```
In rule form we added, for example, $\dfrac{t_1 \Downarrow r \quad r \notin \{\mathsf{true}, \mathsf{false}\}}{\mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \Downarrow \mathit{wrong}}$.
Now every NB term has a derivation, and "stuck" becomes the observable result $\mathit{wrong}$. Milner's 1978 theorem
"well-typed programs cannot go wrong" means exactly: no well-typed program evaluates to $\mathit{wrong}$. The random
test checks the theorem's precondition, that $\mathit{wrong}$ coincides with getting stuck in the small-step semantics.
:::
:::

:::summary
- Inference rules define relations inductively; a judgement holds exactly when it has a finite derivation, which
  gives the proof method of induction on derivations.
- Small-step semantics $t \longrightarrow t'$ uses computation rules (axioms) and congruence rules; the congruence rules
  fix the evaluation order.
- Values are normal forms; normal forms that are not values are **stuck**, the formal version of a run-time type error.
- Determinism is proved by induction on derivations and depends on rules not overlapping.
- Big-step semantics $t \Downarrow v$ gives a recursive interpreter; it agrees with small steps, but cannot separate
  crashing from diverging without an explicit $\mathit{wrong}$.
- Call-by-value substitutes values (E-App2 then E-AppAbs); call-by-name substitutes unevaluated arguments.
- Evaluation contexts capture all congruence rules in one grammar: decompose, contract, plug.
:::
