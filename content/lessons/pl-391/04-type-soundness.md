---
title: "Type soundness"
minutes: 130
objectives:
  - "State type safety precisely as progress plus preservation"
  - "Prove progress using canonical forms, and preservation using the substitution lemma"
  - "Explain which lemma breaks when a typing or evaluation rule is changed"
  - "Test soundness with type-directed random generation, and extend it to references with store typing"
  - "Explain the logical-relations method and use it to sketch strong normalisation"
---

In 1978 Robin Milner proved a theorem about his new language ML and summed it up in five words: **well-typed programs
cannot go wrong**. Forty years later the claim is still the main selling point of static types, and it is still
broken surprisingly often. In 2016 Nada Amin and Ross Tate published a short Java program that compiles without
warnings and then crashes with a `ClassCastException` on a line containing no casts: Java's and Scala's type systems
were unsound, because of an interaction between generics, wildcards and `null` that nobody had proved anything about.
In 2018 Conrad Watt mechanised the specification of WebAssembly in the Isabelle proof assistant and, in doing so,
found errors in the official specification, including one that broke the soundness of its type system; they were
corrected in the specification. This lesson shows you what "cannot go wrong" means as a theorem, how to prove it, how to *test* it
before you prove it, and how Watt-style mechanisation and the logical relations behind modern projects such as
RustBelt go further.

## What soundness says

Lesson 2 defined a closed term to be **stuck** if it is a normal form but not a value: the machine has reached a
state its rules do not cover, the formal shadow of a segmentation fault or a "`NoneType` has no attribute" crash.
**Type safety** (or **soundness**) says that well-typed terms never reach a stuck state. Andrew Wright and Matthias
Felleisen showed in 1994 that the cleanest way to prove it is to split it into two lemmas about single steps:

:::theorem Progress
If $\vdash t : T$ (so $t$ is closed and well typed) then either $t$ is a value or there is a $t'$ with $t \longrightarrow t'$.
:::

:::theorem Preservation (subject reduction)
If $\Gamma \vdash t : T$ and $t \longrightarrow t'$ then $\Gamma \vdash t' : T$.
:::

Together they give safety by a trivial induction on the number of steps: a well-typed term is not stuck (progress),
and its successor is well typed again (preservation), so is not stuck either, and so on forever.

$$
\vdash t : T \;\text{ and }\; t \longrightarrow^* t' \;\implies\; t' \text{ is a value, or } t' \longrightarrow t'' \text{ for some } t''
$$

Notice what is **not** claimed. Safety says nothing about termination (once $\mathsf{fix}$ is added, programs may
loop forever, safely). It says nothing about correctness: a program that computes the wrong answer can be perfectly
well typed. And it is relative to the operational semantics: if division by zero is a stuck state, a sound type system
must reject `1 / 0`, which no practical type system can do in general, so real languages make such cases **errors**
(exceptions) that the semantics does cover, and restate progress as "a value, an error, or a step".

We prove safety for the language of lesson 3: $\lambda^{\to}$ with Bool and Nat, under the call-by-value semantics of
lesson 2. The proof is in Pierce's *Types and Programming Languages*, chapters 8 and 9, and Harper's *Practical
Foundations for Programming Languages*, chapter 6; what follows is the proof in full, case by case.

## Progress, via canonical forms

To show that an application $t_1\ t_2$ can step when $t_1$ and $t_2$ are values, we must know that $t_1$ is a
$\lambda$, not, say, $\mathsf{true}$. The types tell us so:

:::theorem Canonical forms
Let $v$ be a closed value.

1. If $\vdash v : \mathsf{Bool}$ then $v$ is $\mathsf{true}$ or $\mathsf{false}$.
2. If $\vdash v : \mathsf{Nat}$ then $v$ is a numeric value $nv$.
3. If $\vdash v : T_1 \to T_2$ then $v = \lambda x{:}T_1.\, t$ for some $x$ and $t$.
:::

:::proof
Values come in four shapes: $\mathsf{true}$, $\mathsf{false}$, numeric values and abstractions. By inversion, each
shape can only be typed by one rule: T-True, T-False, T-Zero or T-Succ, and T-Abs. These rules give types
$\mathsf{Bool}$, $\mathsf{Bool}$, $\mathsf{Nat}$ and an arrow respectively, so a value of type $\mathsf{Bool}$ can only
have one of the first two shapes, and so on. $\blacksquare$
:::

:::proof Proof of progress
By induction on the derivation of $\vdash t : T$, looking at the last rule.

* **T-Var.** Impossible: the context is empty, so $x{:}T \in \emptyset$ fails.
* **T-Abs, T-True, T-False, T-Zero.** $t$ is a value.
* **T-App.** $t = t_1\ t_2$ with $\vdash t_1 : T_{11} \to T$ and $\vdash t_2 : T_{11}$. By the induction hypothesis,
  $t_1$ is a value or steps, and likewise $t_2$. If $t_1 \longrightarrow t_1'$, then E-App1 gives
  $t_1\ t_2 \longrightarrow t_1'\ t_2$. If $t_1$ is a value and $t_2 \longrightarrow t_2'$, E-App2 applies. If both
  are values, canonical forms (3) says $t_1 = \lambda x{:}T_{11}.\, t_{12}$, so E-AppAbs gives
  $t \longrightarrow t_{12}[x := t_2]$.
* **T-If.** $t = \mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3$ with $\vdash t_1 : \mathsf{Bool}$. If $t_1$ steps,
  E-If applies. If $t_1$ is a value, canonical forms (1) makes it $\mathsf{true}$ or $\mathsf{false}$, and E-IfTrue or
  E-IfFalse applies.
* **T-Succ.** $t = \mathsf{succ}\ t_1$ with $\vdash t_1 : \mathsf{Nat}$. If $t_1$ steps, E-Succ applies. If $t_1$ is a
  value, canonical forms (2) makes it some $nv$, and then $\mathsf{succ}\ nv$ is itself a value.
* **T-Pred.** If $t_1$ steps, E-Pred. Otherwise $t_1$ is $0$ (E-PredZero) or $\mathsf{succ}\ nv$ (E-PredSucc).
* **T-IsZero.** The same, with E-IsZero, E-IsZeroZero and E-IsZeroSucc. $\blacksquare$
:::

The structure is worth remembering: **every elimination form needs a canonical forms lemma for its type**, and every
congruence rule appears in the case where a subterm steps. If you add a type constructor and forget a computation rule
for one of its canonical forms, the progress proof is exactly where you will notice.

## Preservation, via substitution

Preservation is harder, because of one rule. E-AppAbs replaces $(\lambda x{:}T_{11}.\, t_{12})\ v$ by
$t_{12}[x := v]$, a term that did not exist before, and we must show it still has the right type. The body $t_{12}$
was typed under the extra assumption $x{:}T_{11}$; substitution must **discharge** that assumption using the fact that
$v$ really has type $T_{11}$. Two small structural lemmas come first.

* **Weakening.** If $\Gamma \vdash t : T$ and $x \notin \mathrm{dom}(\Gamma)$ then $\Gamma, x{:}S \vdash t : T$.
  Extra assumptions never hurt.
* **Permutation.** If $\Gamma \vdash t : T$ and $\Delta$ is a reordering of $\Gamma$, then $\Delta \vdash t : T$.

Both are proved by induction on the typing derivation, with nothing interesting in any case.

:::theorem Substitution lemma
If $\Gamma, x{:}S \vdash t : T$ and $\Gamma \vdash s : S$, then $\Gamma \vdash t[x := s] : T$.
:::

:::proof
By induction on the derivation of $\Gamma, x{:}S \vdash t : T$.

* **T-Var, $t = x$.** Then $T = S$ and $x[x := s] = s$, and $\Gamma \vdash s : S$ is our assumption.
* **T-Var, $t = y \neq x$.** Then $y[x := s] = y$ and $y{:}T \in \Gamma$, so T-Var gives $\Gamma \vdash y : T$.
* **T-Abs, $t = \lambda y{:}T_2.\, t_1$.** By renaming we may assume $y \neq x$ and $y \notin \mathrm{FV}(s)$. Then
  $T = T_2 \to T_1$ with $\Gamma, x{:}S, y{:}T_2 \vdash t_1 : T_1$. By permutation,
  $\Gamma, y{:}T_2, x{:}S \vdash t_1 : T_1$; by weakening, $\Gamma, y{:}T_2 \vdash s : S$. The induction hypothesis
  (with context $\Gamma, y{:}T_2$) gives $\Gamma, y{:}T_2 \vdash t_1[x := s] : T_1$, and T-Abs gives
  $\Gamma \vdash \lambda y{:}T_2.\, t_1[x := s] : T_2 \to T_1$, which is $(\lambda y{:}T_2.\, t_1)[x := s]$.
* **T-App, T-If and the others.** Substitution distributes over the subterms; apply the induction hypothesis to each
  premise and reapply the rule. $\blacksquare$
:::

The T-Abs case is where weakening, permutation and capture-avoidance (lesson 1) all earn their keep, and it is the
case that mechanised proofs spend most of their effort on.

:::proof Proof of preservation
By induction on the derivation of $\Gamma \vdash t : T$. In each case we look at which evaluation rules could have
produced $t \longrightarrow t'$.

* **T-Var, T-Abs and the constants.** Values and variables do not step, so the case is vacuous.
* **T-App.** $t = t_1\ t_2$, $\Gamma \vdash t_1 : T_{11} \to T$, $\Gamma \vdash t_2 : T_{11}$. Three rules can step an
  application.
  * E-App1: $t' = t_1'\ t_2$ with $t_1 \longrightarrow t_1'$. The induction hypothesis gives
    $\Gamma \vdash t_1' : T_{11} \to T$, and T-App gives $\Gamma \vdash t' : T$.
  * E-App2: symmetric, using the induction hypothesis on $t_2$.
  * E-AppAbs: $t_1 = \lambda x{:}T_{11}.\, t_{12}$, $t_2 = v$ and $t' = t_{12}[x := v]$. By inversion of T-Abs,
    $\Gamma, x{:}T_{11} \vdash t_{12} : T$. The substitution lemma gives $\Gamma \vdash t' : T$.
* **T-If.** For E-IfTrue, $t' = t_2$, which has type $T$ by the premise of T-If. E-IfFalse likewise. For E-If, use the
  induction hypothesis on the condition.
* **T-Pred.** For E-PredZero, $t' = 0 : \mathsf{Nat}$. For E-PredSucc, $t = \mathsf{pred}\,(\mathsf{succ}\ nv)$ and
  $t' = nv$; inversion of T-Succ on the premise gives $\Gamma \vdash nv : \mathsf{Nat}$. E-Pred uses the induction hypothesis.
* **T-Succ, T-IsZero.** Similar. $\blacksquare$
:::

:::example Which lemma does a change break?
**Problem.** A language designer proposes two "harmless" changes to $\lambda^{\to}$ with Bool and Nat. For each, decide
whether progress and preservation still hold, and give a counterexample where they fail.

* (a) Following C, add the typing rule $\Gamma \vdash 0 : \mathsf{Bool}$, so zero can also be used as false.
* (b) Add the evaluation rule $\mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \longrightarrow t_3$ whenever
  $t_1$ is stuck, "to recover from errors".

**Plan.** For each lemma, re-run its proof and find the case that uses the changed rule.

**Solution.**

1. (a), progress: canonical forms (1) is now false, since $0$ is a value of type $\mathsf{Bool}$ that is neither
   $\mathsf{true}$ nor $\mathsf{false}$. The T-If case of progress used that lemma, and indeed
   $\mathsf{if}\ 0\ \mathsf{then}\ 0\ \mathsf{else}\ 0$ is well typed and stuck. **Progress fails.**
2. (a), preservation: the new rule only adds derivations for the value $0$, which never steps, and every step that
   produces $0$ (E-PredZero, E-IfTrue with $t_2 = 0$, ...) produces it at type $\mathsf{Nat}$, or at $\mathsf{Bool}$ via the
   new rule. Going through the cases, preservation survives. The fix is to add evaluation rules for
   $\mathsf{if}\ 0$, which is what C effectively does.
3. (b): in a well-typed closed term, the condition of an `if` is itself well typed and closed, so by progress it is
   a value or steps; it is never stuck. The new rule therefore never fires on a well-typed term, and both lemmas
   survive. It changes only the behaviour of ill-typed programs, which soundness says nothing about.

**Check.** For (a), the term $\mathsf{if}\ 0\ \mathsf{then}\ 0\ \mathsf{else}\ 0$ is accepted (T-If, using the new
rule for the condition) and no evaluation rule applies to it. For (b), the safety theorem itself is the check: if
progress holds, a stuck subterm in evaluation position cannot occur, so a rule that needs one is dead code.
:::

## Testing soundness before proving it

Proofs of soundness are long, and the bugs are usually in the rules, not in the proof steps. So before proving, test.
The idea, used by PLT Redex in Racket and by the QuickChick tool for Coq, is to **generate random well-typed terms and
check progress and preservation at every step of their evaluation**. To get well-typed terms we read the typing rules
backwards: to build a term of type $T$, pick a rule whose conclusion has type $T$ and build its premises recursively.
This is **type-directed generation**.

```python run
import random
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t) or (isinstance(t, tuple) and t[0] == "lam")
def subst(t, x, v):
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, T, b): return t if y == x else ("lam", y, T, subst(b, x, v))
        case str(): return t
        case (op, *kids): return (op, *[subst(k, x, v) for k in kids])
def step(t):
    match t:
        case ("app", ("lam", x, _, b), v) if is_value(v): return subst(b, x, v)    # E-AppAbs
        case ("app", f, a) if not is_value(f): return (r := step(f)) and ("app", r, a)
        case ("app", f, a): return (r := step(a)) and ("app", f, r)
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case (("succ" | "pred" | "iszero") as op, a): return (r := step(a)) and (op, r)
    return None
def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x): return ctx.get(x)
        case ("lam", x, A, b):
            B = typeof({**ctx, x: A}, b)
            return B and ("->", A, B)
        case ("app", f, a):
            F, A = typeof(ctx, f), typeof(ctx, a)
            return F[2] if isinstance(F, tuple) and F[1] == A else None
        case ("if", c, a, b):
            A = typeof(ctx, a)
            return A if typeof(ctx, c) == "Bool" and A == typeof(ctx, b) else None
        case ("succ" | "pred", a): return "Nat" if typeof(ctx, a) == "Nat" else None
        case ("iszero", a): return "Bool" if typeof(ctx, a) == "Nat" else None
    return None

def rand_type(depth):
    if depth == 0 or random.random() < 0.6: return random.choice(["Nat", "Bool"])
    return ("->", rand_type(depth - 1), rand_type(depth - 1))

def gen(ctx, T, depth):
    """A random term of type T under ctx: the typing rules, read as a recipe."""
    choices = []
    names = [x for x, A in ctx.items() if A == T]
    if names: choices.append(lambda: ("var", random.choice(names)))                    # T-Var
    if T == "Nat": choices.append(lambda: "0")                                          # T-Zero
    if T == "Bool": choices.append(lambda: random.choice(["true", "false"]))            # T-True, T-False
    if isinstance(T, tuple):                                                            # T-Abs
        x = f"x{len(ctx)}"
        choices.append(lambda: ("lam", x, T[1], gen({**ctx, x: T[1]}, T[2], max(depth - 1, 0))))
    if depth > 0:
        def app():                                                                      # T-App
            A = rand_type(1)
            return ("app", gen(ctx, ("->", A, T), depth - 1), gen(ctx, A, depth - 1))
        choices += [app, app, lambda: ("if", gen(ctx, "Bool", depth - 1), gen(ctx, T, depth - 1), gen(ctx, T, depth - 1))]
        if T == "Nat":
            choices += [lambda: ("succ", gen(ctx, "Nat", depth - 1)), lambda: ("pred", gen(ctx, "Nat", depth - 1))]
        if T == "Bool":
            choices.append(lambda: ("iszero", gen(ctx, "Nat", depth - 1)))
    return random.choice(choices)()

random.seed(391)
terms = steps = longest = 0
for _ in range(2000):
    T = rand_type(2)
    t = gen({}, T, 5)
    assert typeof({}, t) == T
    n = 0
    while not is_value(t):
        t2 = step(t)
        assert t2 is not None, f"PROGRESS fails: {t} is stuck"
        assert typeof({}, t2) == T, f"PRESERVATION fails: {t} --> {t2}"
        t, n = t2, n + 1
    terms, steps, longest = terms + 1, steps + n, max(longest, n)
print(f"{terms} random well-typed terms, {steps} steps checked: progress and preservation held at every step")
print(f"every term reached a value (longest run: {longest} steps), as strong normalisation predicts")
```

Twenty thousand checked steps prove nothing, but they find most bugs in seconds. The next example plants one.

:::example Catching a bug in a typing rule
**Problem.** A checker's T-App case was written as "if the function has an arrow type, the application has its result
type", forgetting to compare the argument type with the parameter type. Find a counterexample to soundness
automatically, and the smallest one you can.

**Plan.** The type-directed generator follows the *correct* rules, so it never produces the terms the bug lets
through. Instead generate random annotated terms without regard to types, keep those the buggy checker accepts, and
run the progress and preservation checks on them. Report the smallest failure.

**Solution.**

1. Write `buggy_typeof`, identical to `typeof` except in the application case.
2. Generate 20,000 random terms; keep the ones with a buggy type.
3. Evaluate each, checking progress and preservation **with respect to the buggy checker**: that is the system whose
   soundness is in question.
4. Sort the failures by size.

```python run
import random
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t) or (isinstance(t, tuple) and t[0] == "lam")
def subst(t, x, v):
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, T, b): return t if y == x else ("lam", y, T, subst(b, x, v))
        case str(): return t
        case (op, *kids): return (op, *[subst(k, x, v) for k in kids])
def step(t):
    match t:
        case ("app", ("lam", x, _, b), v) if is_value(v): return subst(b, x, v)
        case ("app", f, a) if not is_value(f): return (r := step(f)) and ("app", r, a)
        case ("app", f, a): return (r := step(a)) and ("app", f, r)
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case (("succ" | "pred" | "iszero") as op, a): return (r := step(a)) and (op, r)
    return None

def buggy_typeof(ctx, t):
    ty = lambda u, c=ctx: buggy_typeof(c, u)
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x): return ctx.get(x)
        case ("lam", x, A, b):
            B = ty(b, {**ctx, x: A})
            return B and ("->", A, B)
        case ("app", f, a):
            F, A = ty(f), ty(a)
            return F[2] if isinstance(F, tuple) and A is not None else None    # BUG: F[1] == A is never checked
        case ("if", c, a, b):
            A = ty(a)
            return A if ty(c) == "Bool" and A == ty(b) else None
        case ("succ" | "pred", a): return "Nat" if ty(a) == "Nat" else None
        case ("iszero", a): return "Bool" if ty(a) == "Nat" else None
    return None

def rand_term(scope, depth):
    leaves = ["true", "false", "0"] + [("var", x) for x in scope]
    if depth == 0 or random.random() < 0.3: return random.choice(leaves)
    k = random.choice(["lam", "app", "app", "if", "succ", "pred", "iszero"])
    if k == "lam":
        x = f"x{len(scope)}"
        return ("lam", x, random.choice(["Nat", "Bool"]), rand_term(scope + [x], depth - 1))
    if k == "app": return ("app", rand_term(scope, depth - 1), rand_term(scope, depth - 1))
    if k == "if": return ("if", rand_term(scope, depth - 1), rand_term(scope, depth - 1), rand_term(scope, depth - 1))
    return (k, rand_term(scope, depth - 1))

def size(t): return 1 if isinstance(t, str) else 1 + sum(size(k) for k in t[1:] if isinstance(k, tuple) or k in ("true", "false", "0"))

random.seed(1)
accepted, failures = 0, []
for _ in range(20000):
    t = rand_term([], 4)
    T = buggy_typeof({}, t)
    if T is None: continue
    accepted += 1
    u = t
    for _ in range(50):
        if is_value(u): break
        u2 = step(u)
        if u2 is None:
            failures.append((size(t), t, "progress", u)); break
        if buggy_typeof({}, u2) != T:
            failures.append((size(t), t, "preservation", u2)); break
        u = u2
failures.sort(key=lambda f: f[0])
print(f"{accepted} terms accepted by the buggy checker, {len(failures)} counterexamples")
_, t, which, bad = failures[0]
print("smallest:", t)
print(f"  buggy type {buggy_typeof({}, t)}; {which} fails at {bad}, whose type is {buggy_typeof({}, bad)}")
```

**Check.** The smallest counterexample is a one-step program such as $(\lambda x{:}\mathsf{Bool}.\, x)\ 0$: the buggy
checker says it has type $\mathsf{Bool}$, and one E-AppAbs step produces $0$, of type $\mathsf{Nat}$. Preservation fails,
in the very case of the proof that used the substitution lemma: the lemma needed $\Gamma \vdash v : T_{11}$, which is
exactly the premise the bug dropped. A slightly larger one, $\mathsf{iszero}\,((\lambda x{:}\mathsf{Nat}.\, x)\ \mathsf{true})$, shows
the consequence: one step later it is the stuck term $\mathsf{iszero}\ \mathsf{true}$. Random testing turned a subtle proof obligation into a concrete four-node program.
:::

## Beyond syntax: logical relations

Progress and preservation are **syntactic**: they reason about terms and typing derivations. Some properties need a
different tool. Strong normalisation (lesson 3) is the classic example. Try to prove "every closed well-typed term
halts" by induction on typing derivations, and the T-App case fails: knowing that $t_1$ and $t_2$ halt tells you
nothing about whether $t_1\ t_2$ halts, because the body of $t_1$ may do anything with its argument.

Tait's solution is to **strengthen the induction hypothesis** with a predicate defined by recursion on types. For the
call-by-value calculus, define the set $\mathcal{R}_T$ of closed terms of type $T$:

$$
\begin{aligned}
t \in \mathcal{R}_{\mathsf{Bool}} &\iff\ \vdash t : \mathsf{Bool} \text{ and } t \text{ halts}\\
t \in \mathcal{R}_{\mathsf{Nat}} &\iff\ \vdash t : \mathsf{Nat} \text{ and } t \text{ halts}\\
t \in \mathcal{R}_{T_1 \to T_2} &\iff\ \vdash t : T_1 \to T_2,\ t \text{ halts, and } t\, s \in \mathcal{R}_{T_2} \text{ for every } s \in \mathcal{R}_{T_1}
\end{aligned}
$$

The arrow case is the point: a function is "good" if it **maps good arguments to good results**. This is a
**logical relation** (here a unary one, a predicate): defined by induction on types, with the function case built
from the cases of its parts, exactly as logical implication is built from its premise and conclusion. The proof has
three steps:

1. **Halting.** Every $t \in \mathcal{R}_T$ halts. Immediate from the definition.
2. **Closure under evaluation.** If $\vdash t : T$ and $t \longrightarrow t'$ then $t \in \mathcal{R}_T \iff t' \in \mathcal{R}_T$.
   By induction on $T$, using determinism.
3. **The fundamental lemma.** If $x_1{:}T_1, \ldots, x_n{:}T_n \vdash t : T$ and $v_i \in \mathcal{R}_{T_i}$ are closed
   values, then $t[x_1 := v_1, \ldots, x_n := v_n] \in \mathcal{R}_T$. By induction on the typing derivation. The
   T-App case is now free: the induction hypothesis says $t_1$'s instance is in $\mathcal{R}_{T_{11} \to T}$, which by
   definition maps the argument's instance, in $\mathcal{R}_{T_{11}}$, into $\mathcal{R}_T$. The T-Abs case uses
   step 2: applying the abstraction to $s \in \mathcal{R}_{T_1}$ first evaluates $s$ to a value $v$ (in $\mathcal{R}_{T_1}$ by
   step 2), then steps to the body with $x := v$, which is in $\mathcal{R}_{T_2}$ by the induction hypothesis.

With $n = 0$, every closed well-typed term is in $\mathcal{R}_T$, so halts. Pierce's chapter 12 gives the full details.

The same recipe proves far more. A **binary** logical relation, "$t_1$ and $t_2$ are related at $T_1 \to T_2$ if they
map related arguments to related results", defines **contextual equivalence** and proves that program transformations
are correct. Lesson 5 uses one to derive **free theorems** from polymorphic types (parametricity). When types are
recursive, the definition by induction on types breaks, and Amal Ahmed's **step-indexed** logical relations count
evaluation steps instead; the Iris framework (Jung, Krebbers and others) builds on them, and RustBelt used Iris to prove
that important Rust libraries built on `unsafe` code, such as `Rc`, `Arc`, `Cell` and `Mutex`, are **semantically**
sound: code that does not type-check syntactically can still be proved to be in the logical relation.

:::aside Mechanising the proof
Every case of progress and preservation is routine, which is precisely why people make mistakes in them and why they
are ideal for a proof assistant. This module's project asks you to mechanise soundness in Lean. The statements look
like this (the proofs are the project), with variables as de Bruijn indices (lesson 1) so that there is no renaming:

```lean
inductive Ty where
  | bool
  | arr (a b : Ty)

inductive Tm where
  | var (i : Nat)
  | lam (a : Ty) (body : Tm)
  | app (f x : Tm)
  | tt
  | ff
  | ite (c t e : Tm)

inductive HasType : List Ty → Tm → Ty → Prop where
  | var {Γ i T} : Γ[i]? = some T → HasType Γ (.var i) T
  | lam {Γ A B t} : HasType (A :: Γ) t B → HasType Γ (.lam A t) (.arr A B)
  | app {Γ A B f x} : HasType Γ f (.arr A B) → HasType Γ x A → HasType Γ (.app f x) B
  | tt {Γ} : HasType Γ .tt .bool
  | ff {Γ} : HasType Γ .ff .bool
  | ite {Γ T c t e} : HasType Γ c .bool → HasType Γ t T → HasType Γ e T → HasType Γ (.ite c t e) T

-- with Value and Step defined as in lesson 2:
theorem progress {t T} : HasType [] t T → Value t ∨ ∃ t', Step t t' := by sorry
theorem preservation {t t' T} : HasType [] t T → Step t t' → HasType [] t' T := by sorry
```

Software Foundations, volume 2 (*Programming Language Foundations*, by Pierce and others), walks through exactly this
development in Coq, chapter by chapter; it is the standard companion to this lesson.
:::

:::warning Common mistakes
1. **Proving progress for open terms.** Progress is false for $x$, which is neither a value nor steps. The theorem is
   about **closed** terms; preservation, by contrast, holds in any context.
2. **Forgetting the substitution lemma's T-Abs case.** It needs renaming, weakening and permutation. Proofs that skip
   it silently assume a capture-free substitution.
3. **Thinking soundness means "no run-time errors".** It means "no stuck states". Division by zero, array bounds and
   pattern-match failures are usually *defined* as errors by the semantics, and then progress must say "value, error,
   or step".
4. **Testing with only well-typed generators.** A type-directed generator follows the rules you believe are correct;
   it cannot reveal that a checker accepts too much. To test a checker, also generate ill-typed-looking terms and
   filter them through it, as in the second example.
5. **Inducting on the wrong thing for strong normalisation.** Plain induction on derivations fails at T-App; the
   type-indexed logical relation is the strengthening that makes the induction go through.
:::

:::quiz Quick check
- q: "Which lemma does the T-App case of the **progress** proof use when both $t_1$ and $t_2$ are values?"
  options: ["The substitution lemma", "Canonical forms for arrow types", "Weakening", "Determinism"]
  answer: B
  solution: |
    1. With both subterms values, the only rule that can step $t_1\ t_2$ is E-AppAbs, which needs $t_1$ to be a $\lambda$.
    2. We know $\vdash t_1 : T_{11} \to T$, and canonical forms (3) turns that into $t_1 = \lambda x{:}T_{11}.\, t_{12}$: **B**.
    3. A is used by preservation, not progress. C is used inside the substitution lemma. D is not needed for safety at all.
- q: "Adding the typing rule $\\Gamma \\vdash \\mathsf{true} : \\mathsf{Nat}$ to $\\lambda^{\\to}$ with Bool and Nat breaks which property?"
  options: ["Only progress", "Only preservation", "Both", "Neither"]
  answer: A
  solution: |
    1. Canonical forms for $\mathsf{Nat}$ now fails: $\mathsf{true}$ is a value of type $\mathsf{Nat}$ that is not a numeral. So $\mathsf{succ}\ \mathsf{true}$ is well typed and stuck: progress fails.
    2. Preservation: the new rule types a value, which never steps. Every step produces a term typed by the old rules or the value $\mathsf{true}$, which may now be typed at $\mathsf{Nat}$ too. Going through the cases, preservation still holds (for example, $\mathsf{if}\ \mathsf{true}\ \mathsf{then}\ \mathsf{true}\ \mathsf{else}\ 0 \longrightarrow \mathsf{true}$ keeps type $\mathsf{Nat}$).
    3. So **A**.
- q: "Which statements about type safety are true? Select all that apply."
  type: multi
  options: ["It implies every well-typed program terminates", "It is usually proved as progress plus preservation", "It is relative to a chosen operational semantics", "Progress holds for open terms as well as closed ones"]
  answer: [B, C]
  solution: |
    1. A is false: with $\mathsf{fix}$, well-typed programs may loop; safety only rules out stuck states.
    2. B is true: Wright and Felleisen's syntactic method.
    3. C is true: "stuck" is defined by the semantics; change the rules and the theorem changes.
    4. D is false: a free variable $x$ is neither a value nor able to step.
- q: "Why does a direct induction on typing derivations fail to prove strong normalisation?"
  options: ["Because typing derivations can be infinite", "Because in the T-App case, knowing $t_1$ and $t_2$ halt says nothing about $t_1\\, t_2$", "Because preservation fails for $\\lambda^{\\to}$", "Because the T-Var case is impossible"]
  answer: B
  solution: |
    1. The induction hypothesis for T-App gives only "$t_1$ halts" and "$t_2$ halts".
    2. But $t_1$ might be a function whose body does unbounded work on its argument; halting of the parts does not imply halting of the application. **B**.
    3. The logical relation strengthens "halts" at arrow types to "maps good arguments to good results", which is exactly what T-App needs. A is false (derivations are finite), C is false (preservation holds), D is irrelevant.
:::

## Exercises

:::exercise [easy] A stuck, well-typed term
A checker's T-IsZero rule was relaxed to accept an argument of **any** type: `("iszero", t)` has type `Bool` whenever
`t` has a type. Find a closed term that this buggy checker accepts and that gets stuck. Set `counterexample`.

```python starter
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)
def step(t):
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case (("succ" | "pred" | "iszero") as op, a): return (r := step(a)) and (op, r)
    return None
def buggy_typeof(t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("if", c, a, b):
            A = buggy_typeof(a)
            return A if buggy_typeof(c) == "Bool" and A == buggy_typeof(b) else None
        case ("succ" | "pred", a): return "Nat" if buggy_typeof(a) == "Nat" else None
        case ("iszero", a): return "Bool" if buggy_typeof(a) is not None else None    # BUG
    return None

counterexample = None
```

```python tests
assert buggy_typeof(counterexample) is not None, "the buggy checker must accept it"
t = counterexample
while (r := step(t)) is not None:
    assert buggy_typeof(r) is not None, "it stays well typed..."
    t = r
assert not is_value(t), f"...and gets stuck at a non-value; it ended at the value {t}"
```

:::solution
```python
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t): return t in ("true", "false") or is_nv(t)
def step(t):
    match t:
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case (("succ" | "pred" | "iszero") as op, a): return (r := step(a)) and (op, r)
    return None
def buggy_typeof(t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("if", c, a, b):
            A = buggy_typeof(a)
            return A if buggy_typeof(c) == "Bool" and A == buggy_typeof(b) else None
        case ("succ" | "pred", a): return "Nat" if buggy_typeof(a) == "Nat" else None
        case ("iszero", a): return "Bool" if buggy_typeof(a) is not None else None    # BUG
    return None

counterexample = ("iszero", "true")
```
The relaxed rule breaks the **canonical forms** step used by progress in the T-IsZero case: the argument is a value
of type `Bool`, not a numeral, so neither E-IsZeroZero nor E-IsZeroSucc applies, and the term is stuck immediately.
Any term with a boolean (or a term evaluating to one) under `iszero` works, for example
`("iszero", ("if", "true", "false", "true"))`, which takes one step first.
:::
:::

:::exercise [easy] Five changes to the rules
For each change to $\lambda^{\to}$ with Bool and Nat (call-by-value), say whether progress and preservation still hold.
Where one fails, give a counterexample term.

1. Add the evaluation rule $\mathsf{iszero}\ 0 \longrightarrow 0$ (alongside E-IsZeroZero).
2. Remove the congruence rule E-If.
3. Add the typing rule $\dfrac{\Gamma \vdash t : \mathsf{Bool}}{\Gamma \vdash \mathsf{succ}\ t : \mathsf{Bool}}$.
4. Add the evaluation rule $\mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 \longrightarrow \mathsf{if}\ t_1\ \mathsf{then}\ t_2'\ \mathsf{else}\ t_3$ when $t_2 \longrightarrow t_2'$.
5. Add the typing rule $\Gamma \vdash \lambda x{:}T_1.\, t : \mathsf{Bool}$ for every abstraction.

:::solution
1. **Preservation fails**: $\mathsf{iszero}\ 0 : \mathsf{Bool}$ may now step to $0 : \mathsf{Nat}$. Progress still holds
   (we only added a step). Determinism also fails.
2. **Progress fails**: $\mathsf{if}\ (\mathsf{iszero}\ 0)\ \mathsf{then}\ 0\ \mathsf{else}\ 0$ is well typed, but no rule
   evaluates the condition, so it is stuck. Preservation holds: fewer steps cannot break it.
3. **Progress fails**: $\mathsf{succ}\ \mathsf{true} : \mathsf{Bool}$ is a stuck normal form (it is not a value, since
   $\mathsf{true}$ is not a numeral). It also feeds into $\mathsf{if}$:
   $\mathsf{if}\ \mathsf{succ}\ \mathsf{true}\ \mathsf{then}\ 0\ \mathsf{else}\ 0$ is stuck. Preservation still holds:
   E-Succ preserves the type $\mathsf{Bool}$ by the same argument as for $\mathsf{Nat}$.
4. **Both hold**: the new step changes a branch to a term of the same type (by the induction hypothesis), and progress
   only gains steps. Only determinism is lost, and the semantics now evaluates branches speculatively.
5. **Progress fails**: $\mathsf{if}\ (\lambda x{:}\mathsf{Nat}.\, x)\ \mathsf{then}\ 0\ \mathsf{else}\ 0$ is well typed and
   stuck, because canonical forms for $\mathsf{Bool}$ fails. Preservation: E-AppAbs on $(\lambda f{:}\mathsf{Bool}.\, f)\ (\lambda x{:}\mathsf{Nat}.\, x)$
   gives $\lambda x{:}\mathsf{Nat}.\, x$, which still has type $\mathsf{Bool}$ by the new rule, and generally the substitution
   lemma survives, so preservation holds.

The pattern: new **typing** rules threaten canonical forms and hence progress; new **evaluation** rules threaten
preservation (and determinism); removed congruence rules threaten progress.
:::
:::

:::exercise [medium] A type-directed generator
Write `gen(ctx, T, depth)` that returns a random term of type `T` under the context `ctx` (a dict from names to types),
for $\lambda^{\to}$ with Bool and Nat, using the lesson's term format. It must always produce a well-typed term, and
should be able to produce variables, abstractions, applications, conditionals and every Nat/Bool operation. When
`depth` is 0, use only rules with no term premises, or abstractions (whose body you build with depth 0).

```python starter
import random

def rand_type(depth):
    if depth == 0 or random.random() < 0.6:
        return random.choice(["Nat", "Bool"])
    return ("->", rand_type(depth - 1), rand_type(depth - 1))

def gen(ctx, T, depth):
    pass
```

```python tests
def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x): return ctx.get(x)
        case ("lam", x, A, b):
            B = typeof({**ctx, x: A}, b); return B and ("->", A, B)
        case ("app", f, a):
            F, A = typeof(ctx, f), typeof(ctx, a)
            return F[2] if isinstance(F, tuple) and F[1] == A else None
        case ("if", c, a, b):
            A = typeof(ctx, a); return A if typeof(ctx, c) == "Bool" and A == typeof(ctx, b) else None
        case ("succ" | "pred", a): return "Nat" if typeof(ctx, a) == "Nat" else None
        case ("iszero", a): return "Bool" if typeof(ctx, a) == "Nat" else None
    return None
random.seed(3)
seen = set()
def forms(t):
    if isinstance(t, str): seen.add(t if t in ("0",) else "bool")
    else:
        seen.add(t[0])
        for k in t[1:]:
            if isinstance(k, tuple) and k[0] != "->" or k in ("true", "false", "0"): forms(k)
for i in range(600):
    T = rand_type(2)
    ctx = {"y": "Nat"} if i % 2 else {}
    t = gen(ctx, T, 4)
    assert typeof(ctx, t) == T, f"gen produced {t}, not of type {T}"
    forms(t)
for f in ["var", "lam", "app", "if", "succ", "pred", "iszero", "0", "bool"]:
    assert f in seen, f"never generated a {f}"
assert typeof({}, gen({}, ("->", "Nat", "Nat"), 0)) == ("->", "Nat", "Nat")
```

:::hint
Collect a list of zero-argument functions ("choices"), each building one kind of term of type `T`, and call a random
one. Variables are possible when `ctx` has a name of type `T`; `0` when `T` is `Nat`; booleans when `T` is `Bool`;
an abstraction when `T` is an arrow. With depth left, add an `if`, an application (pick a random argument type `A`
and build a function of type `A -> T`), and the operators whose result type is `T`.
:::

:::solution
```python
import random

def rand_type(depth):
    if depth == 0 or random.random() < 0.6:
        return random.choice(["Nat", "Bool"])
    return ("->", rand_type(depth - 1), rand_type(depth - 1))

def gen(ctx, T, depth):
    choices = []
    names = [x for x, A in ctx.items() if A == T]
    if names:
        choices.append(lambda: ("var", random.choice(names)))
    if T == "Nat":
        choices.append(lambda: "0")
    if T == "Bool":
        choices.append(lambda: random.choice(["true", "false"]))
    if isinstance(T, tuple):
        x = f"x{len(ctx)}"
        choices.append(lambda: ("lam", x, T[1], gen({**ctx, x: T[1]}, T[2], max(depth - 1, 0))))
    if depth > 0:
        def app():
            A = rand_type(1)
            return ("app", gen(ctx, ("->", A, T), depth - 1), gen(ctx, A, depth - 1))
        choices += [app, lambda: ("if", gen(ctx, "Bool", depth - 1), gen(ctx, T, depth - 1), gen(ctx, T, depth - 1))]
        if T == "Nat":
            choices += [lambda: ("succ", gen(ctx, "Nat", depth - 1)), lambda: ("pred", gen(ctx, "Nat", depth - 1))]
        if T == "Bool":
            choices.append(lambda: ("iszero", gen(ctx, "Nat", depth - 1)))
    return random.choice(choices)()
```
Each choice is a typing rule run backwards: its conclusion matches `T`, and the recursive calls build its premises at
the types the rule demands. That is why the result is well typed **by construction**. At depth 0 there is always a
choice: a constant for a base type, an abstraction for an arrow type (whose body at a base type again has a constant).
Fresh names `x{len(ctx)}` avoid shadowing. Generators like this one are what PLT Redex and QuickChick derive
automatically from a typing relation.
:::
:::

:::exercise [medium] Where the logical relation breaks
Add $\mathsf{fix}$ (lesson 3) to $\lambda^{\to}$. Strong normalisation is now false, so Tait's proof must break.
Find the exact step that fails: which of the three steps (halting, closure under evaluation, fundamental lemma) and
which case. Then explain why progress and preservation, by contrast, extend to $\mathsf{fix}$ with only routine new cases.

:::hint
Try to prove the fundamental lemma's case for T-Fix: from "$t \in \mathcal{R}_{T \to T}$" you must conclude
"$\mathsf{fix}\ t \in \mathcal{R}_T$". What would you need to know about $\mathsf{fix}\ t$ first?
:::

:::solution
Steps 1 and 2 are unaffected: they are statements about the predicate $\mathcal{R}_T$, whose definition does not
mention $\mathsf{fix}$. The failure is in **step 3, the case T-Fix**. The induction hypothesis gives
$t \in \mathcal{R}_{T \to T}$: $t$ maps good arguments to good results. To show $\mathsf{fix}\ t \in \mathcal{R}_T$ we
unfold $\mathsf{fix}\ t \longrightarrow t\ (\mathsf{fix}\ t)$ (closure under evaluation lets us show the right-hand side
instead), and to use the hypothesis on $t$ we need its argument, $\mathsf{fix}\ t$, to be in $\mathcal{R}_T$ already:
exactly what we are trying to prove. The argument is circular, and no amount of cleverness fixes it, because
$\mathsf{fix}\,(\lambda x{:}\mathsf{Nat}.\, x)$ really does not halt.

Progress and preservation are **local**: they look at one step at a time. T-Fix adds one progress case ($\mathsf{fix}\ t$
steps by the congruence rule if $t$ steps, otherwise canonical forms makes $t$ a $\lambda$ and E-FixBeta applies) and
one preservation case (the unfolding $t_2[f := \mathsf{fix}\,(\lambda f{:}T.\, t_2)]$ has type $T$ by the substitution
lemma, since $\mathsf{fix}\,(\lambda f{:}T.\, t_2) : T$). Safety is about the absence of bad steps, which is local;
termination is about the absence of infinite sequences, which is global and needs the logical relation. Step-indexed
logical relations repair the fundamental lemma for $\mathsf{fix}$ by proving only "good for the next $k$ steps", for
every $k$, which is enough for safety and contextual equivalence, though not for termination.
:::
:::

:::exercise [hard] Soundness for pairs
Extend the lesson's language with pairs: `("pair", t1, t2)`, `("fst", t)` and `("snd", t)`, with type
`("*", T1, T2)`. A pair is a value when both components are values. Evaluate left component first, then right; the
projections step only on a pair **of values** (E-PairBeta1 and 2). Write `is_value`, `step` and `typeof` (returning
`None` for ill-typed terms). The tests run a type-directed soundness check on thousands of terms with pairs.

```python starter
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))

def is_value(t):
    return t in ("true", "false") or is_nv(t) or (isinstance(t, tuple) and t[0] == "lam")

def subst(t, x, v):
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, T, b): return t if y == x else ("lam", y, T, subst(b, x, v))
        case str(): return t
        case (op, *kids): return (op, *[subst(k, x, v) for k in kids])

def step(t):
    match t:
        case ("app", ("lam", x, _, b), v) if is_value(v): return subst(b, x, v)
        case ("app", f, a) if not is_value(f): return (r := step(f)) and ("app", r, a)
        case ("app", f, a): return (r := step(a)) and ("app", f, r)
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case (("succ" | "pred" | "iszero") as op, a): return (r := step(a)) and (op, r)
    return None

def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x): return ctx.get(x)
        case ("lam", x, A, b):
            B = typeof({**ctx, x: A}, b); return B and ("->", A, B)
        case ("app", f, a):
            F, A = typeof(ctx, f), typeof(ctx, a)
            return F[2] if isinstance(F, tuple) and F[0] == "->" and F[1] == A else None
        case ("if", c, a, b):
            A = typeof(ctx, a); return A if typeof(ctx, c) == "Bool" and A == typeof(ctx, b) else None
        case ("succ" | "pred", a): return "Nat" if typeof(ctx, a) == "Nat" else None
        case ("iszero", a): return "Bool" if typeof(ctx, a) == "Nat" else None
    return None
```

```python tests
import random
def rand_type(d):
    if d == 0 or random.random() < 0.5: return random.choice(["Nat", "Bool"])
    return (random.choice(["->", "*"]), rand_type(d - 1), rand_type(d - 1))
def gen(ctx, T, d):
    ch = []
    vs = [x for x, A in ctx.items() if A == T]
    if vs: ch.append(lambda: ("var", random.choice(vs)))
    if T == "Nat": ch.append(lambda: "0")
    if T == "Bool": ch.append(lambda: random.choice(["true", "false"]))
    if isinstance(T, tuple) and T[0] == "->":
        x = f"x{len(ctx)}"
        ch.append(lambda: ("lam", x, T[1], gen({**ctx, x: T[1]}, T[2], max(d - 1, 0))))
    if isinstance(T, tuple) and T[0] == "*":
        ch.append(lambda: ("pair", gen(ctx, T[1], max(d - 1, 0)), gen(ctx, T[2], max(d - 1, 0))))
    if d > 0:
        def app():
            A = rand_type(1); return ("app", gen(ctx, ("->", A, T), d - 1), gen(ctx, A, d - 1))
        def proj():
            O = rand_type(1)
            return ("fst", gen(ctx, ("*", T, O), d - 1)) if random.random() < 0.5 else ("snd", gen(ctx, ("*", O, T), d - 1))
        ch += [app, proj, proj, lambda: ("if", gen(ctx, "Bool", d - 1), gen(ctx, T, d - 1), gen(ctx, T, d - 1))]
        if T == "Nat": ch += [lambda: ("succ", gen(ctx, "Nat", d - 1)), lambda: ("pred", gen(ctx, "Nat", d - 1))]
        if T == "Bool": ch.append(lambda: ("iszero", gen(ctx, "Nat", d - 1)))
    return random.choice(ch)()
assert is_value(("pair", "0", ("lam", "x", "Nat", ("var", "x"))))
assert not is_value(("pair", "0", ("pred", "0")))
assert step(("fst", ("pair", ("pred", "0"), "true"))) == ("fst", ("pair", "0", "true")), "evaluate inside the pair first"
assert step(("pair", "0", ("pred", "0"))) == ("pair", "0", "0")
assert step(("snd", ("pair", "0", "true"))) == "true"
assert typeof({}, ("snd", "0")) is None and typeof({}, ("pair", "0", "true")) == ("*", "Nat", "Bool")
random.seed(11)
for _ in range(1500):
    T = rand_type(2)
    t = gen({}, T, 4)
    assert typeof({}, t) == T, f"typeof disagrees with the generator on {t}"
    for _ in range(200):
        if is_value(t): break
        t2 = step(t)
        assert t2 is not None, f"progress fails: {t}"
        assert typeof({}, t2) == T, f"preservation fails: {t} --> {t2}"
        t = t2
```

:::hint
`is_value` gains one case (a pair of values). `step` gains four: step the left component if it is not a value, else
step the right one; `fst`/`snd` of a pair of values return the component; otherwise step the projection's argument
(add `fst` and `snd` to the generic congruence case). `typeof` gains T-Pair, T-Fst and T-Snd.
:::

:::solution
```python
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))

def is_value(t):
    return (t in ("true", "false") or is_nv(t) or (isinstance(t, tuple) and t[0] == "lam")
            or (isinstance(t, tuple) and t[0] == "pair" and is_value(t[1]) and is_value(t[2])))

def subst(t, x, v):
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, T, b): return t if y == x else ("lam", y, T, subst(b, x, v))
        case str(): return t
        case (op, *kids): return (op, *[subst(k, x, v) for k in kids])

def step(t):
    match t:
        case ("app", ("lam", x, _, b), v) if is_value(v): return subst(b, x, v)
        case ("app", f, a) if not is_value(f): return (r := step(f)) and ("app", r, a)
        case ("app", f, a): return (r := step(a)) and ("app", f, r)
        case ("if", "true", a, _): return a
        case ("if", "false", _, b): return b
        case ("if", c, a, b): return (r := step(c)) and ("if", r, a, b)
        case ("pred", "0"): return "0"
        case ("pred", ("succ", nv)) if is_nv(nv): return nv
        case ("iszero", "0"): return "true"
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false"
        case ("pair", a, b) if not is_value(a): return (r := step(a)) and ("pair", r, b)       # E-Pair1
        case ("pair", a, b): return (r := step(b)) and ("pair", a, r)                          # E-Pair2
        case ("fst", ("pair", a, b)) if is_value(a) and is_value(b): return a                  # E-PairBeta1
        case ("snd", ("pair", a, b)) if is_value(a) and is_value(b): return b                  # E-PairBeta2
        case (("succ" | "pred" | "iszero" | "fst" | "snd") as op, a): return (r := step(a)) and (op, r)
    return None

def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x): return ctx.get(x)
        case ("lam", x, A, b):
            B = typeof({**ctx, x: A}, b); return B and ("->", A, B)
        case ("app", f, a):
            F, A = typeof(ctx, f), typeof(ctx, a)
            return F[2] if isinstance(F, tuple) and F[0] == "->" and F[1] == A else None
        case ("if", c, a, b):
            A = typeof(ctx, a); return A if typeof(ctx, c) == "Bool" and A == typeof(ctx, b) else None
        case ("succ" | "pred", a): return "Nat" if typeof(ctx, a) == "Nat" else None
        case ("iszero", a): return "Bool" if typeof(ctx, a) == "Nat" else None
        case ("pair", a, b):
            A, B = typeof(ctx, a), typeof(ctx, b)
            return ("*", A, B) if A and B else None
        case ("fst" | "snd", p):
            P = typeof(ctx, p)
            if isinstance(P, tuple) and P[0] == "*":
                return P[1] if t[0] == "fst" else P[2]
            return None
    return None
```
The proof extends exactly where the lesson predicted. Progress needs a new **canonical forms** clause: a closed value
of type $T_1 \times T_2$ is a pair of values; without the "pair of values" case in `is_value`, the generator's
`("pair", "0", "true")` would be a well-typed normal form that is not a value, and progress would fail. Preservation
needs new cases for E-PairBeta (by inversion of T-Pair, the component has the projected type) and for the congruences
(induction hypothesis). Note the arrow check `F[0] == "->"` in T-App: with two type constructors, an application of a
pair must be rejected.
:::
:::

:::exercise [hard] References and store typing
Add ML-style mutable references: `("ref", t)` allocates a new cell holding the value of `t`; `("deref", t)` reads it;
`("assign", t1, t2)` writes and returns `"unit"`. At run time a reference is a location `("loc", i)`, an index into
a **store** (a Python list). Types gain `"Unit"` and `("Ref", T)`.

Typing a location needs a **store typing** $\Sigma$, a list giving the type of each cell, and the judgement becomes
$\Gamma \mid \Sigma \vdash t : T$ with $\Gamma \mid \Sigma \vdash \ell_i : \mathsf{Ref}\ \Sigma_i$. Preservation becomes:
if $\Gamma \mid \Sigma \vdash t : T$, the store is well typed under $\Sigma$, and $t \mid \mu \longrightarrow t' \mid \mu'$,
then for some $\Sigma' \supseteq \Sigma$, $\Gamma \mid \Sigma' \vdash t' : T$ and $\mu'$ is well typed under $\Sigma'$.

Complete `step(t, store)` (returning `(t2, store2)` or `None`) and `typeof(ctx, sigma, t)`. Evaluate left to right;
`ref v` allocates at the end of the store.

```python starter
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t):
    return t in ("true", "false", "unit") or is_nv(t) or (isinstance(t, tuple) and t[0] in ("lam", "loc"))
def subst(t, x, v):
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, T, b): return t if y == x else ("lam", y, T, subst(b, x, v))
        case ("loc", _) | str(): return t
        case (op, *kids): return (op, *[subst(k, x, v) for k in kids])

def step(t, store):
    def cong(make, sub):
        r = step(sub, store)
        return r and (make(r[0]), r[1])
    match t:
        case ("app", ("lam", x, _, b), v) if is_value(v): return subst(b, x, v), store
        case ("app", f, a) if not is_value(f): return cong(lambda r: ("app", r, a), f)
        case ("app", f, a): return cong(lambda r: ("app", f, r), a)
        case ("if", "true", a, _): return a, store
        case ("if", "false", _, b): return b, store
        case ("if", c, a, b): return cong(lambda r: ("if", r, a, b), c)
        case ("pred", "0"): return "0", store
        case ("pred", ("succ", nv)) if is_nv(nv): return nv, store
        case ("iszero", "0"): return "true", store
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false", store
        # add ref, deref and assign here
        case (("succ" | "pred" | "iszero") as op, a): return cong(lambda r: (op, r), a)
    return None

def typeof(ctx, sigma, t):
    ty = lambda u, c=ctx: typeof(c, sigma, u)
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case "unit": return "Unit"
        case ("var", x): return ctx.get(x)
        case ("lam", x, A, b):
            B = ty(b, {**ctx, x: A}); return B and ("->", A, B)
        case ("app", f, a):
            F, A = ty(f), ty(a)
            return F[2] if isinstance(F, tuple) and F[0] == "->" and F[1] == A else None
        case ("if", c, a, b):
            A = ty(a); return A if ty(c) == "Bool" and A == ty(b) else None
        case ("succ" | "pred", a): return "Nat" if ty(a) == "Nat" else None
        case ("iszero", a): return "Bool" if ty(a) == "Nat" else None
        # add loc, ref, deref and assign here
    return None
```

```python tests
import random
assert step(("ref", "0"), []) == (("loc", 0), ["0"])
assert step(("ref", ("pred", "0")), []) == (("ref", "0"), [])
assert step(("assign", ("loc", 0), "true"), ["false"]) == ("unit", ["true"])
assert step(("deref", ("loc", 1)), ["0", "true"]) == ("true", ["0", "true"])
assert step(("assign", ("ref", "0"), ("succ", "0")), []) == (("assign", ("loc", 0), ("succ", "0")), ["0"])
assert typeof({}, ["Nat"], ("loc", 0)) == ("Ref", "Nat")
assert typeof({}, [], ("deref", ("ref", "true"))) == "Bool"
assert typeof({}, [], ("assign", ("ref", "0"), "true")) is None, "cannot store a Bool in a Ref Nat"
assert typeof({}, [], ("deref", "0")) is None
def rand_type(d):
    r = random.random()
    if d == 0 or r < 0.5: return random.choice(["Nat", "Bool", "Unit"])
    if r < 0.75: return ("Ref", rand_type(d - 1))
    return ("->", rand_type(d - 1), rand_type(d - 1))
def gen(ctx, T, d):
    ch = []
    vs = [x for x, A in ctx.items() if A == T]
    if vs: ch.append(lambda: ("var", random.choice(vs)))
    if T == "Nat": ch.append(lambda: "0")
    if T == "Bool": ch.append(lambda: random.choice(["true", "false"]))
    if T == "Unit": ch.append(lambda: "unit")
    if isinstance(T, tuple) and T[0] == "->":
        x = f"x{len(ctx)}"
        ch.append(lambda: ("lam", x, T[1], gen({**ctx, x: T[1]}, T[2], max(d - 1, 0))))
    if isinstance(T, tuple) and T[0] == "Ref":
        ch.append(lambda: ("ref", gen(ctx, T[1], max(d - 1, 0))))
    if d > 0:
        def app():
            A = rand_type(1); return ("app", gen(ctx, ("->", A, T), d - 1), gen(ctx, A, d - 1))
        ch += [app, lambda: ("deref", gen(ctx, ("Ref", T), d - 1)),
               lambda: ("if", gen(ctx, "Bool", d - 1), gen(ctx, T, d - 1), gen(ctx, T, d - 1))]
        if T == "Nat": ch += [lambda: ("succ", gen(ctx, "Nat", d - 1)), lambda: ("pred", gen(ctx, "Nat", d - 1))]
        if T == "Bool": ch.append(lambda: ("iszero", gen(ctx, "Nat", d - 1)))
        if T == "Unit":
            def asg():
                A = rand_type(1); return ("assign", gen(ctx, ("Ref", A), d - 1), gen(ctx, A, d - 1))
            ch.append(asg)
    return random.choice(ch)()
random.seed(5)
for _ in range(1200):
    T = rand_type(2)
    t, store, sigma = gen({}, T, 4), [], []
    assert typeof({}, sigma, t) == T, f"typeof disagrees with the generator on {t}"
    for _ in range(200):
        if is_value(t): break
        r = step(t, store)
        assert r is not None, f"progress fails: {t} with store {store}"
        t, store = r
        for v in store[len(sigma):]:                     # extend Σ with the types of new cells
            sigma = sigma + [typeof({}, sigma, v)]
        assert typeof({}, sigma, t) == T, f"preservation fails at {t}"
        assert all(typeof({}, sigma, v) == S for v, S in zip(store, sigma)), "the store is no longer well typed"
```

:::hint
Evaluation: `ref v` (a value) returns `(("loc", len(store)), store + [v])`; `deref (loc i)` returns `store[i]`;
`assign (loc i) v` returns `"unit"` and a **new** list with position `i` replaced (do not mutate the old store). Add
congruence cases for `assign` (left operand, then right) and add `ref` and `deref` to the generic one-argument case.
Typing: T-Loc reads `sigma`; T-Ref wraps the argument's type in `Ref`; T-Deref unwraps; T-Assign requires the right
side's type to equal the cell type, and gives `Unit`.
:::

:::solution
```python
def is_nv(t): return t == "0" or (isinstance(t, tuple) and t[0] == "succ" and is_nv(t[1]))
def is_value(t):
    return t in ("true", "false", "unit") or is_nv(t) or (isinstance(t, tuple) and t[0] in ("lam", "loc"))
def subst(t, x, v):
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, T, b): return t if y == x else ("lam", y, T, subst(b, x, v))
        case ("loc", _) | str(): return t
        case (op, *kids): return (op, *[subst(k, x, v) for k in kids])

def step(t, store):
    def cong(make, sub):
        r = step(sub, store)
        return r and (make(r[0]), r[1])
    match t:
        case ("app", ("lam", x, _, b), v) if is_value(v): return subst(b, x, v), store
        case ("app", f, a) if not is_value(f): return cong(lambda r: ("app", r, a), f)
        case ("app", f, a): return cong(lambda r: ("app", f, r), a)
        case ("if", "true", a, _): return a, store
        case ("if", "false", _, b): return b, store
        case ("if", c, a, b): return cong(lambda r: ("if", r, a, b), c)
        case ("pred", "0"): return "0", store
        case ("pred", ("succ", nv)) if is_nv(nv): return nv, store
        case ("iszero", "0"): return "true", store
        case ("iszero", ("succ", nv)) if is_nv(nv): return "false", store
        case ("ref", v) if is_value(v): return ("loc", len(store)), store + [v]              # E-RefV
        case ("deref", ("loc", i)): return store[i], store                                   # E-DerefLoc
        case ("assign", ("loc", i), v) if is_value(v):                                        # E-Assign
            return "unit", store[:i] + [v] + store[i + 1:]
        case ("assign", a, b) if not is_value(a): return cong(lambda r: ("assign", r, b), a)
        case ("assign", a, b): return cong(lambda r: ("assign", a, r), b)
        case (("succ" | "pred" | "iszero" | "ref" | "deref") as op, a): return cong(lambda r: (op, r), a)
    return None

def typeof(ctx, sigma, t):
    ty = lambda u, c=ctx: typeof(c, sigma, u)
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case "unit": return "Unit"
        case ("var", x): return ctx.get(x)
        case ("lam", x, A, b):
            B = ty(b, {**ctx, x: A}); return B and ("->", A, B)
        case ("app", f, a):
            F, A = ty(f), ty(a)
            return F[2] if isinstance(F, tuple) and F[0] == "->" and F[1] == A else None
        case ("if", c, a, b):
            A = ty(a); return A if ty(c) == "Bool" and A == ty(b) else None
        case ("succ" | "pred", a): return "Nat" if ty(a) == "Nat" else None
        case ("iszero", a): return "Bool" if ty(a) == "Nat" else None
        case ("loc", i): return ("Ref", sigma[i]) if i < len(sigma) else None                # T-Loc
        case ("ref", a):
            A = ty(a); return A and ("Ref", A)                                                # T-Ref
        case ("deref", a):
            R = ty(a); return R[1] if isinstance(R, tuple) and R[0] == "Ref" else None       # T-Deref
        case ("assign", a, b):
            R, B = ty(a), ty(b)
            return "Unit" if isinstance(R, tuple) and R[0] == "Ref" and R[1] == B else None  # T-Assign
    return None
```
Why a store typing, and not simply "type a location by looking at what the store holds"? Because the store can
contain **cycles**: a cell can hold a function that dereferences the cell itself (Landin's knot, which recovers
recursion from references alone), and typing by inspection would loop. $\Sigma$ fixes each cell's type once, at
allocation, and preservation says $\Sigma$ only **grows**: E-RefV extends it, and E-Assign must store a value of the
**same** type, which is exactly what T-Assign checks. Remove that check and the tester finds a preservation failure
within seconds: write a `Bool` into a `Ref Nat`, then read it back into `succ`. This is Pierce's chapter 13, and the
same invariant is the heart of every safety proof for languages with mutable state.
:::
:::

:::summary
- Type safety means well-typed closed terms never get stuck; it is proved as **progress** (a well-typed closed term is
  a value or steps) plus **preservation** (steps keep the type).
- Progress uses a **canonical forms** lemma for each type; preservation uses the **substitution lemma**, whose
  $\lambda$ case needs renaming, weakening and permutation.
- New typing rules tend to break canonical forms (progress); new evaluation rules tend to break preservation.
- Soundness is relative to the semantics, and says nothing about termination or correctness.
- Type-directed random generation tests progress and preservation cheaply; filtering random terms through a checker
  tests whether it accepts too much.
- References need a store typing $\Sigma$ that only grows; preservation becomes "for some $\Sigma' \supseteq \Sigma$".
- **Logical relations**, defined by induction on types with "related arguments to related results" at arrows, prove
  properties such as strong normalisation, equivalence and parametricity that syntactic induction cannot.
:::
