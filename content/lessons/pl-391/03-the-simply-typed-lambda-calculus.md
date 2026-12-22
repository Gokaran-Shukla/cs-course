---
title: "The simply typed lambda calculus"
minutes: 120
objectives:
  - "State the typing rules of the simply typed lambda calculus and build typing derivations"
  - "Implement a type checker as the typing rules read bottom-up, and prove uniqueness of types"
  - "Explain why self-application and fixed-point combinators are untypable, and what strong normalisation buys"
  - "Extend the calculus with unit, let, products, sums and general recursion"
  - "Compare Church-style and Curry-style typing, and implement bidirectional type checking"
---

In 1940, four years after inventing the lambda calculus, Alonzo Church had a problem. His calculus had been meant as a
foundation for logic, and in that role it was inconsistent: the self-application that powers the $Y$ combinator also
encodes paradoxes like "this statement is false". His fix was to attach a **type** to every variable, so that a
function on numbers could not be applied to itself. The result, the **simply typed lambda calculus** (written
$\lambda^{\to}$), is the core of the type systems of ML, Haskell, OCaml, Rust and Scala, of every proof assistant,
and of the rest of this module. In the previous lesson, terms such as $\mathsf{succ}\ \mathsf{true}$ got **stuck**. This
lesson builds a checker that rejects every such program *before* it runs, and discovers the price: some perfectly good
programs are rejected too, and recursion has to be put back in by hand.

## Types and the typing judgement

The **simple types** are built from base types by the function-type constructor:

$$
T \;::=\; \mathsf{Bool} \mid \mathsf{Nat} \mid T \to T
$$

The arrow associates to the **right**: $\mathsf{Nat} \to \mathsf{Nat} \to \mathsf{Bool}$ means
$\mathsf{Nat} \to (\mathsf{Nat} \to \mathsf{Bool})$, the type of a curried two-argument function, matching the left
associativity of application. In **Church style**, each $\lambda$ carries the type of its parameter:
$\lambda x{:}T.\, t$. The rest of the syntax is the lambda calculus with NB from lesson 2.

A **typing context** $\Gamma$ is a finite list of assumptions $x_1{:}T_1, \ldots, x_n{:}T_n$ about the free variables,
with distinct names (we rename bound variables to keep it so). The **typing judgement**

$$
\Gamma \vdash t : T
$$

reads "under the assumptions $\Gamma$, the term $t$ has type $T$". It is defined by these rules:

$$
\frac{x{:}T \in \Gamma}{\Gamma \vdash x : T}\;\textsf{(T-Var)}
\qquad
\frac{\Gamma, x{:}T_1 \vdash t : T_2}{\Gamma \vdash \lambda x{:}T_1.\, t : T_1 \to T_2}\;\textsf{(T-Abs)}
\qquad
\frac{\Gamma \vdash t_1 : T_{1} \to T_{2} \quad \Gamma \vdash t_2 : T_{1}}{\Gamma \vdash t_1\ t_2 : T_{2}}\;\textsf{(T-App)}
$$

$$
\frac{}{\Gamma \vdash \mathsf{true} : \mathsf{Bool}}\;\textsf{(T-True)}
\qquad
\frac{\Gamma \vdash t_1 : \mathsf{Bool} \quad \Gamma \vdash t_2 : T \quad \Gamma \vdash t_3 : T}{\Gamma \vdash \mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3 : T}\;\textsf{(T-If)}
\qquad
\frac{}{\Gamma \vdash 0 : \mathsf{Nat}}\;\textsf{(T-Zero)}
$$

$$
\frac{\Gamma \vdash t : \mathsf{Nat}}{\Gamma \vdash \mathsf{succ}\ t : \mathsf{Nat}}\;\textsf{(T-Succ)}
\qquad
\frac{\Gamma \vdash t : \mathsf{Nat}}{\Gamma \vdash \mathsf{pred}\ t : \mathsf{Nat}}\;\textsf{(T-Pred)}
\qquad
\frac{\Gamma \vdash t : \mathsf{Nat}}{\Gamma \vdash \mathsf{iszero}\ t : \mathsf{Bool}}\;\textsf{(T-IsZero)}
$$

plus T-False, like T-True. T-Abs is the heart of the system: to give a function a type, *assume* its parameter has the
annotated type and type the body under that assumption. T-App says a function of type $T_1 \to T_2$ accepts exactly
arguments of type $T_1$. T-If asks both branches to have the same type, because the checker cannot know which one runs.

These are the rules you implemented informally in pl-290's checker. Now they are the official definition, and the
checker's job is to find derivations.

## A checker is the rules read upwards

Look at the conclusions of the rules: each one has a different term shape on the left of the colon. A system with that
property is **syntax-directed**: for any term, at most one rule can possibly conclude a judgement about it. Two
consequences follow, both proved by induction on derivations.

:::theorem Inversion
If $\Gamma \vdash \lambda x{:}T_1.\, t : R$ then $R = T_1 \to T_2$ for some $T_2$ with $\Gamma, x{:}T_1 \vdash t : T_2$.
If $\Gamma \vdash t_1\ t_2 : R$ then there is $T_1$ with $\Gamma \vdash t_1 : T_1 \to R$ and $\Gamma \vdash t_2 : T_1$.
Similarly for every other term form: the last rule of any derivation is determined by the term.
:::

:::theorem Uniqueness of types
If $\Gamma \vdash t : T$ and $\Gamma \vdash t : T'$ then $T = T'$, and the derivation is unique.
:::

So type checking is a recursive function: to type $t$, find the one rule whose conclusion fits, recursively type the
premises, and check their side conditions. Our implementation returns the type **and** the derivation tree, so you can
see the proof it found.

```python run
# Types: "Bool" | "Nat" | ("->", T1, T2)
# Terms: ("var", x) | ("lam", x, T, body) | ("app", t1, t2) | "true" | "false" | ("if", c, a, b)
#        | "0" | ("succ", t) | ("pred", t) | ("iszero", t)
def show_ty(T):
    if isinstance(T, str): return T
    _, a, b = T
    return (f"({show_ty(a)})" if isinstance(a, tuple) else show_ty(a)) + " → " + show_ty(b)

def show(t):
    match t:
        case str(): return t
        case ("var", x): return x
        case ("lam", x, T, b):
            return f"λ{x}:{show_ty(T) if isinstance(T, str) else '(' + show_ty(T) + ')'}. {show(b)}"
        case ("app", f, a):
            fs = show(f) if isinstance(f, str) or f[0] in ("var", "app") else f"({show(f)})"
            return fs + " " + (show(a) if isinstance(a, str) or a[0] == "var" else f"({show(a)})")
        case ("if", c, a, b): return f"if {show(c)} then {show(a)} else {show(b)}"
        case (op, a): return f"{op} " + (show(a) if isinstance(a, str) or a[0] == "var" else f"({show(a)})")

class TypeErr(Exception): pass

def derive(ctx, t):
    """Return (T, tree), tree = (rule, judgement, premises): a derivation of ctx ⊢ t : T."""
    def node(rule, T, *premises):
        c = ", ".join(f"{x}:{show_ty(A)}" for x, A in ctx.items())
        return T, (rule, f"{c} ⊢ {show(t)} : {show_ty(T)}", [p[1] for p in premises])
    match t:
        case "true" | "false": return node("T-" + t.capitalize(), "Bool")
        case "0": return node("T-Zero", "Nat")
        case ("var", x):
            if x not in ctx: raise TypeErr(f"unbound variable {x}")
            return node("T-Var", ctx[x])
        case ("lam", x, T1, body):
            p = derive({**ctx, x: T1}, body)
            return node("T-Abs", ("->", T1, p[0]), p)
        case ("app", f, a):
            pf, pa = derive(ctx, f), derive(ctx, a)
            if not (isinstance(pf[0], tuple) and pf[0][0] == "->"):
                raise TypeErr(f"{show(f)} has type {show_ty(pf[0])}, which is not a function type")
            if pf[0][1] != pa[0]:
                raise TypeErr(f"{show(f)} expects {show_ty(pf[0][1])} but {show(a)} has type {show_ty(pa[0])}")
            return node("T-App", pf[0][2], pf, pa)
        case ("if", c, a, b):
            pc, pa, pb = derive(ctx, c), derive(ctx, a), derive(ctx, b)
            if pc[0] != "Bool": raise TypeErr(f"condition {show(c)} has type {show_ty(pc[0])}, not Bool")
            if pa[0] != pb[0]: raise TypeErr(f"branches have types {show_ty(pa[0])} and {show_ty(pb[0])}")
            return node("T-If", pa[0], pc, pa, pb)
        case (("succ" | "pred" | "iszero") as op, a):
            pa = derive(ctx, a)
            if pa[0] != "Nat": raise TypeErr(f"{op} needs a Nat, got {show_ty(pa[0])}")
            rule = {"succ": "T-Succ", "pred": "T-Pred", "iszero": "T-IsZero"}[op]
            return node(rule, "Bool" if op == "iszero" else "Nat", pa)
    raise TypeErr(f"not a term: {t}")

def print_tree(tree, depth=0):
    rule, judgement, premises = tree
    print("  " * depth + judgement + f"   [{rule}]")
    for p in premises: print_tree(p, depth + 1)

V = lambda x: ("var", x)
NN = ("->", "Nat", "Nat")
twice = ("lam", "f", NN, ("lam", "x", "Nat", ("app", V("f"), ("app", V("f"), V("x")))))
T, tree = derive({}, twice)
print_tree(tree)
print()
for bad in [("app", "0", "true"),
            ("lam", "x", "Bool", ("succ", V("x"))),
            ("if", "true", "0", "false"),
            ("app", twice, ("lam", "b", "Bool", V("b")))]:
    try:
        derive({}, bad)
    except TypeErr as e:
        print(f"rejected {show(bad)}\n    because {e}")
```

Each line of the printed tree is a judgement, its premises indented beneath it; the leaves are T-Var instances, whose
premise $x{:}T \in \Gamma$ is a lookup rather than a judgement. Read top-down, this is the derivation that the
worked example below builds by hand.

:::example The type of `twice`, by hand
**Problem.** Derive $\vdash \lambda f{:}\mathsf{Nat}\to\mathsf{Nat}.\, \lambda x{:}\mathsf{Nat}.\, f\,(f\,x) :
(\mathsf{Nat}\to\mathsf{Nat}) \to \mathsf{Nat} \to \mathsf{Nat}$.

**Plan.** Work from the conclusion upwards. Each term shape picks its rule; fill in the context as you pass binders.

**Solution.** Write $\Gamma = f{:}\mathsf{Nat}\to\mathsf{Nat},\ x{:}\mathsf{Nat}$.

1. The term is a $\lambda$, so the last rule is T-Abs, with premise
   $f{:}\mathsf{Nat}\to\mathsf{Nat} \vdash \lambda x{:}\mathsf{Nat}.\, f\,(f\,x) : \mathsf{Nat} \to \mathsf{Nat}$.
2. Again T-Abs, with premise $\Gamma \vdash f\,(f\,x) : \mathsf{Nat}$.
3. An application, so T-App: we need $\Gamma \vdash f : \mathsf{Nat} \to \mathsf{Nat}$ (T-Var) and
   $\Gamma \vdash f\,x : \mathsf{Nat}$.
4. T-App again: $\Gamma \vdash f : \mathsf{Nat}\to\mathsf{Nat}$ and $\Gamma \vdash x : \mathsf{Nat}$, both by T-Var.

As a tree, with the leaves at the top:

$$
\dfrac{\dfrac{\dfrac{\Gamma \vdash f : \mathsf{N}\to\mathsf{N} \qquad
\dfrac{\Gamma \vdash f : \mathsf{N}\to\mathsf{N} \quad \Gamma \vdash x : \mathsf{N}}{\Gamma \vdash f\,x : \mathsf{N}}}
{\Gamma \vdash f\,(f\,x) : \mathsf{N}}}
{f{:}\mathsf{N}\to\mathsf{N} \vdash \lambda x{:}\mathsf{N}.\, f\,(f\,x) : \mathsf{N}\to\mathsf{N}}}
{\vdash \lambda f{:}\mathsf{N}\to\mathsf{N}.\, \lambda x{:}\mathsf{N}.\, f\,(f\,x) : (\mathsf{N}\to\mathsf{N})\to\mathsf{N}\to\mathsf{N}}
$$

writing $\mathsf{N}$ for $\mathsf{Nat}$.

**Check.** The program printed the same seven judgements. Notice that the derivation mirrors the term's syntax tree
exactly, one rule per node: that is what syntax-directed means.
:::

## What types rule out, and what they cost

Try to type $\lambda x{:}T.\, x\, x$ for any $T$. By inversion, the body $x\,x$ needs $x : T_1 \to T_2$ (function
position) and $x : T_1$ (argument position). Uniqueness of types gives $T = T_1 \to T_2$ and $T = T_1$, so
$T_1 = T_1 \to T_2$. But a simple type is a finite tree, and no finite tree equals a proper subtree of itself. So
**self-application is untypable**, and with it $\Omega$, $Y$ and $Z$. That is not a weakness of our checker; it is a
theorem.

The payoff is a celebrated property:

:::theorem Strong normalisation (Tait, 1967)
Every well-typed term of $\lambda^{\to}$ (with Bool and Nat) is **strongly normalising**: every reduction sequence from
it, in any order, is finite.
:::

The obvious proof idea, "reduction makes types smaller", fails: $(\lambda x{:}T.\, t)\,s \to t[x := s]$ may copy $s$
many times and create new redexes. William Tait's proof instead defines, by recursion on the **type**, a stronger
predicate $\mathcal{R}_T$ ("reducible at $T$"): at base types it means "strongly normalising"; at $T_1 \to T_2$ it means
"applied to any reducible argument, gives a reducible result". One then shows every well-typed term is reducible. This
technique, a **logical relation**, recurs throughout type theory; lesson 4 sketches the proof in full.

Strong normalisation means **every** typed program terminates, so $\lambda^{\to}$ is not Turing complete: by the
halting problem, a total language cannot express every computable function. To program, languages add recursion
back as a primitive, deliberately, which we do next. Proof assistants such as Lean and Coq go the other way: they keep
normalisation (a non-terminating "proof" would prove anything) and check that every recursion is well-founded.

## Extending the calculus

Each feature arrives as a type constructor with **introduction** forms (how to build its values) and **elimination**
forms (how to use them), with a typing rule for each and computation rules connecting them. Here are the standard
ones, as in Pierce's *Types and Programming Languages*, chapter 11.

**Unit.** A type with one value, for computations done only for their effects: $\Gamma \vdash \mathsf{unit} : \mathsf{Unit}$.
Sequencing $t_1; t_2$ is sugar for $(\lambda x{:}\mathsf{Unit}.\, t_2)\, t_1$ with $x$ fresh.

**Let.** $\mathsf{let}\ x = t_1\ \mathsf{in}\ t_2$ evaluates $t_1$, binds it, then evaluates $t_2$:

$$
\frac{\Gamma \vdash t_1 : T_1 \quad \Gamma, x{:}T_1 \vdash t_2 : T_2}{\Gamma \vdash \mathsf{let}\ x = t_1\ \mathsf{in}\ t_2 : T_2}\;\textsf{(T-Let)}
$$

**Products** (pairs): $T_1 \times T_2$, built by $(t_1, t_2)$ and used by projections:

$$
\frac{\Gamma \vdash t_1 : T_1 \quad \Gamma \vdash t_2 : T_2}{\Gamma \vdash (t_1, t_2) : T_1 \times T_2}\;\textsf{(T-Pair)}
\qquad
\frac{\Gamma \vdash t : T_1 \times T_2}{\Gamma \vdash \mathsf{fst}\ t : T_1}\;\textsf{(T-Fst)}
\qquad
\frac{\Gamma \vdash t : T_1 \times T_2}{\Gamma \vdash \mathsf{snd}\ t : T_2}\;\textsf{(T-Snd)}
$$

**Sums** (tagged unions, or variants): $T_1 + T_2$ holds *either* a $T_1$ tagged $\mathsf{inl}$ or a $T_2$ tagged
$\mathsf{inr}$, and is used by case analysis. To keep types unique, each injection is annotated with the whole sum type:

$$
\frac{\Gamma \vdash t : T_1}{\Gamma \vdash \mathsf{inl}\ t \mathbin{\mathsf{as}} T_1 + T_2 : T_1 + T_2}\;\textsf{(T-Inl)}
\qquad
\frac{\Gamma \vdash t : T_1 + T_2 \quad \Gamma, x{:}T_1 \vdash t_1 : T \quad \Gamma, y{:}T_2 \vdash t_2 : T}
{\Gamma \vdash \mathsf{case}\ t\ \mathsf{of}\ \mathsf{inl}\ x \Rightarrow t_1 \mid \mathsf{inr}\ y \Rightarrow t_2 : T}\;\textsf{(T-Case)}
$$

Sums are the `Option`, `Result` and `enum` types of Rust, the variants of OCaml, and the tagged unions of
TypeScript. A `case` must handle **both** tags, so "forgot the error case" becomes a type error.

**General recursion.** Add a primitive $\mathsf{fix}$, typed so that it can only build fixed points at one type:

$$
\frac{\Gamma \vdash t : T \to T}{\Gamma \vdash \mathsf{fix}\ t : T}\;\textsf{(T-Fix)}
\qquad
\mathsf{fix}\,(\lambda f{:}T.\, t) \longrightarrow t[f := \mathsf{fix}\,(\lambda f{:}T.\, t)]\;\;\textsf{(E-FixBeta)}
$$

With $\mathsf{fix}$, strong normalisation is gone, deliberately: $\mathsf{fix}\,(\lambda x{:}\mathsf{Nat}.\, x)$ has type
$\mathsf{Nat}$ and loops. This is the design of ML and Haskell: the type system guarantees the *absence of stuck
states*, not termination.

The block below implements all of these: a checker, and a call-by-value evaluator using environments and closures as
in pl-290. The `fix` case builds a closure whose environment refers to itself, which is how real implementations of
`let rec` work.

```python run
# Types: "Bool" | "Nat" | "Unit" | ("->", A, B) | ("*", A, B) | ("+", A, B)
def show_ty(T):
    if isinstance(T, str): return T
    op, a, b = T
    wrap = lambda U: f"({show_ty(U)})" if isinstance(U, tuple) else show_ty(U)
    return f"{wrap(a)} → {show_ty(b)}" if op == "->" else f"{wrap(a)} {'×' if op == '*' else '+'} {wrap(b)}"

def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case "unit": return "Unit"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof({**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(ctx, f), typeof(ctx, a)
            assert F[0] == "->" and F[1] == A, f"bad application {t}"
            return F[2]
        case ("if", c, a, b):
            assert typeof(ctx, c) == "Bool", "condition must be Bool"
            A = typeof(ctx, a); assert A == typeof(ctx, b), "branches differ"
            return A
        case ("succ" | "pred", a): assert typeof(ctx, a) == "Nat"; return "Nat"
        case ("iszero", a): assert typeof(ctx, a) == "Nat"; return "Bool"
        case ("let", x, a, b): return typeof({**ctx, x: typeof(ctx, a)}, b)           # T-Let
        case ("pair", a, b): return ("*", typeof(ctx, a), typeof(ctx, b))             # T-Pair
        case ("fst" | "snd", p):                                                      # T-Fst, T-Snd
            P = typeof(ctx, p); assert P[0] == "*", "projection from a non-pair"
            return P[1] if t[0] == "fst" else P[2]
        case ("inl" | "inr", a, S):                                                   # T-Inl, T-Inr
            assert S[0] == "+" and typeof(ctx, a) == (S[1] if t[0] == "inl" else S[2]), "bad injection"
            return S
        case ("case", s, (x, l), (y, r)):                                             # T-Case
            S = typeof(ctx, s); assert S[0] == "+", "case on a non-sum"
            L, R = typeof({**ctx, x: S[1]}, l), typeof({**ctx, y: S[2]}, r)
            assert L == R, "case branches differ"
            return L
        case ("fix", f):                                                              # T-Fix
            F = typeof(ctx, f); assert F[0] == "->" and F[1] == F[2], "fix needs T → T"
            return F[1]
    raise AssertionError(f"not a term: {t}")

def evaluate(t, env):
    """Call-by-value, big-step, with environments and closures."""
    match t:
        case "true" | "false" | "unit": return t
        case "0": return 0
        case ("var", x): return env[x]
        case ("lam", x, _, b): return ("closure", x, b, env)
        case ("app", f, a):
            _, x, b, cenv = evaluate(f, env)
            return evaluate(b, {**cenv, x: evaluate(a, env)})
        case ("if", c, a, b): return evaluate(a if evaluate(c, env) == "true" else b, env)
        case ("succ", a): return evaluate(a, env) + 1
        case ("pred", a): return max(evaluate(a, env) - 1, 0)
        case ("iszero", a): return "true" if evaluate(a, env) == 0 else "false"
        case ("let", x, a, b): return evaluate(b, {**env, x: evaluate(a, env)})
        case ("pair", a, b): return (evaluate(a, env), evaluate(b, env))
        case ("fst", p): return evaluate(p, env)[0]
        case ("snd", p): return evaluate(p, env)[1]
        case ("inl" | "inr", a, _): return (t[0], evaluate(a, env))
        case ("case", s, (x, l), (y, r)):
            tag, v = evaluate(s, env)
            return evaluate(l, {**env, x: v}) if tag == "inl" else evaluate(r, {**env, y: v})
        case ("fix", f):
            _, x, b, cenv = evaluate(f, env)      # f is λx:T. b, where b is itself a λ
            rec_env = dict(cenv)
            v = evaluate(b, rec_env)              # a closure capturing rec_env ...
            rec_env[x] = v                        # ... which now contains the closure itself
            return v

V = lambda x: ("var", x)
def app(f, *args):
    for a in args: f = ("app", f, a)
    return f
def lam(x, T, body): return ("lam", x, T, body)
def num(k): return "0" if k == 0 else ("succ", num(k - 1))
N, B = "Nat", "Bool"
NNN = ("->", N, ("->", N, N))
m, n = V("m"), V("n")

plus = ("fix", lam("p", NNN, lam("m", N, lam("n", N,
         ("if", ("iszero", m), n, ("succ", app(V("p"), ("pred", m), n)))))))
times = ("fix", lam("t", NNN, lam("m", N, lam("n", N,
         ("if", ("iszero", m), "0", app(plus, n, app(V("t"), ("pred", m), n)))))))
print("times     :", show_ty(typeof({}, times)))
print("times 6 7 :", show_ty(typeof({}, app(times, num(6), num(7)))), "=", evaluate(app(times, num(6), num(7)), {}))

swap = lam("p", ("*", N, B), ("pair", ("snd", V("p")), ("fst", V("p"))))
print("swap      :", show_ty(typeof({}, swap)), "  swap (3, true) =", evaluate(app(swap, ("pair", num(3), "true")), {}))
```

:::example A predecessor that cannot be misused
**Problem.** NB's $\mathsf{pred}\ 0 = 0$ silently hides a likely bug. Write a predecessor that returns "no answer"
for zero, in such a way that a caller **cannot** use the result without handling that case, and use it to write
$\mathit{predOr}\ d\ n$, which returns $n - 1$, or the default $d$ when $n = 0$.

**Plan.** Return a sum $\mathsf{Unit} + \mathsf{Nat}$: $\mathsf{inl}\ \mathsf{unit}$ for "none" and
$\mathsf{inr}\ (n-1)$ otherwise. Any use must go through $\mathsf{case}$, whose rule T-Case demands both branches.

**Solution.**

1. $\mathit{safePred} = \lambda n{:}\mathsf{Nat}.\ \mathsf{if}\ \mathsf{iszero}\ n\ \mathsf{then}\ \mathsf{inl}\ \mathsf{unit}\
   \mathsf{else}\ \mathsf{inr}\,(\mathsf{pred}\ n)$, both injections annotated with $S = \mathsf{Unit} + \mathsf{Nat}$.
   T-If needs both branches of type $S$, which the annotations provide.
2. $\mathit{predOr} = \lambda d{:}\mathsf{Nat}.\ \lambda n{:}\mathsf{Nat}.\ \mathsf{case}\ \mathit{safePred}\ n\ \mathsf{of}\
   \mathsf{inl}\ u \Rightarrow d \mid \mathsf{inr}\ k \Rightarrow k$.
3. Type it: in the $\mathsf{inl}$ branch $u{:}\mathsf{Unit}$ and the result $d$ is $\mathsf{Nat}$; in the $\mathsf{inr}$
   branch $k{:}\mathsf{Nat}$; both branches are $\mathsf{Nat}$, so $\mathit{predOr} : \mathsf{Nat} \to \mathsf{Nat} \to \mathsf{Nat}$.

```python run
def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case "unit": return "Unit"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof({**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(ctx, f), typeof(ctx, a)
            assert F[0] == "->" and F[1] == A, f"bad application {t}"
            return F[2]
        case ("if", c, a, b):
            assert typeof(ctx, c) == "Bool"
            A = typeof(ctx, a); assert A == typeof(ctx, b), f"branches differ: {A} vs {typeof(ctx, b)}"
            return A
        case ("succ" | "pred", a): assert typeof(ctx, a) == "Nat"; return "Nat"
        case ("iszero", a): assert typeof(ctx, a) == "Nat"; return "Bool"
        case ("inl" | "inr", a, S):
            assert S[0] == "+" and typeof(ctx, a) == (S[1] if t[0] == "inl" else S[2]), "bad injection"
            return S
        case ("case", s, (x, l), (y, r)):
            S = typeof(ctx, s); assert S[0] == "+", "case on a non-sum"
            L, R = typeof({**ctx, x: S[1]}, l), typeof({**ctx, y: S[2]}, r)
            assert L == R, f"case branches differ: {L} vs {R}"
            return L
    raise AssertionError(f"cannot type {t}")

def evaluate(t, env):
    match t:
        case "true" | "false" | "unit": return t
        case "0": return 0
        case ("var", x): return env[x]
        case ("lam", x, _, b): return ("closure", x, b, env)
        case ("app", f, a):
            _, x, b, cenv = evaluate(f, env)
            return evaluate(b, {**cenv, x: evaluate(a, env)})
        case ("if", c, a, b): return evaluate(a if evaluate(c, env) == "true" else b, env)
        case ("succ", a): return evaluate(a, env) + 1
        case ("pred", a): return max(evaluate(a, env) - 1, 0)
        case ("iszero", a): return "true" if evaluate(a, env) == 0 else "false"
        case ("inl" | "inr", a, _): return (t[0], evaluate(a, env))
        case ("case", s, (x, l), (y, r)):
            tag, v = evaluate(s, env)
            return evaluate(l, {**env, x: v}) if tag == "inl" else evaluate(r, {**env, y: v})

V = lambda x: ("var", x)
N, S = "Nat", ("+", "Unit", "Nat")
def num(k): return "0" if k == 0 else ("succ", num(k - 1))
safe_pred = ("lam", "n", N, ("if", ("iszero", V("n")), ("inl", "unit", S), ("inr", ("pred", V("n")), S)))
pred_or = ("lam", "d", N, ("lam", "n", N,
            ("case", ("app", safe_pred, V("n")), ("u", V("d")), ("k", V("k")))))
print("safePred :", typeof({}, safe_pred))
print("predOr   :", typeof({}, pred_or))
for k in (0, 1, 5):
    print(f"predOr 9 {k} =", evaluate(("app", ("app", pred_or, num(9)), num(k)), {}))

careless = ("lam", "n", N, ("succ", ("app", safe_pred, V("n"))))      # tries to use the result as a Nat
try:
    typeof({}, careless)
except AssertionError:
    print("careless use of safePred is rejected: a Unit + Nat is not a Nat")
```

**Check.** `predOr 9 0` is 9, the default; `predOr 9 5` is 4. The careless program, which treats the sum as a number,
is rejected statically. This is how `Option` types eliminate null-pointer errors: the "absent" case is a different
type that must be unpacked by a `case` (a `match`), which forces the caller to handle it.
:::

## Church style, Curry style and bidirectional checking

So far every $\lambda$ carries its parameter type. That is **Church style**, also called **intrinsic** typing: terms
without types are not terms of the language. In **Curry style** (or **extrinsic** typing), the terms are untyped
lambda terms, and typing is a separate *property* of them: $\Gamma \vdash \lambda x.\, x : \mathsf{Nat} \to \mathsf{Nat}$
and $\Gamma \vdash \lambda x.\, x : \mathsf{Bool} \to \mathsf{Bool}$ both hold, so types are no longer unique.

The two are linked by **type erasure**, $|\lambda x{:}T.\, t| = \lambda x.\, |t|$. Erasure commutes with evaluation:
running a typed term and erasing the result gives the same as erasing first and running the untyped term. This is why
compilers can throw types away after checking: they are a compile-time discipline with no run-time cost.

Curry style raises a new question: given an unannotated term, is there **any** type for it? For $\lambda^{\to}$ the
answer is computable. Generate constraints and solve them by unification, exactly the algorithm you built in pl-290
lesson 6; Roger Hindley proved in 1969 that every typable term has a **principal type**, of which all its types are
instances, and unification finds it. For richer type systems (lesson 5) full inference becomes undecidable, and modern
languages settle on **bidirectional type checking** (Pierce and Turner, *Local Type Inference*, 2000), which splits the
judgement in two:

* **inference** $\Gamma \vdash t \Rightarrow T$: work out $T$ from $t$ (variables, applications, annotated terms);
* **checking** $\Gamma \vdash t \Leftarrow T$: confirm $t$ has a type $T$ that is already known (unannotated
  $\lambda$s, whose parameter type is read off $T$).

$$
\frac{\Gamma, x{:}T_1 \vdash t \Leftarrow T_2}{\Gamma \vdash \lambda x.\, t \Leftarrow T_1 \to T_2}
\qquad
\frac{\Gamma \vdash t_1 \Rightarrow T_1 \to T_2 \quad \Gamma \vdash t_2 \Leftarrow T_1}{\Gamma \vdash t_1\ t_2 \Rightarrow T_2}
\qquad
\frac{\Gamma \vdash t \Leftarrow T}{\Gamma \vdash (t : T) \Rightarrow T}
\qquad
\frac{\Gamma \vdash t \Rightarrow T}{\Gamma \vdash t \Leftarrow T}
$$

The last rule switches modes: if you can infer a type, you can check against it. This is why in Rust, TypeScript or
Scala you rarely annotate a closure passed to a function: the function's type flows *into* the lambda, telling it its
parameter types. Exercise 5 asks you to implement it.

:::warning Common mistakes
1. **Getting arrow associativity backwards.** $A \to B \to C$ is $A \to (B \to C)$, a curried function, not
   $(A \to B) \to C$, which takes a function as its argument.
2. **Forgetting to extend the context under a binder.** T-Abs types the body in $\Gamma, x{:}T_1$; typing it in
   $\Gamma$ makes every use of the parameter "unbound".
3. **Comparing types by name when they are trees.** $(\mathsf{Nat} \to \mathsf{Nat}) \to \mathsf{Nat}$ and
   $\mathsf{Nat} \to (\mathsf{Nat} \to \mathsf{Nat})$ contain the same symbols; compare structures, not strings with
   the parentheses dropped.
4. **Believing typed programs terminate once `fix` is added.** Strong normalisation is a property of pure
   $\lambda^{\to}$. Adding general recursion keeps safety but loses termination.
5. **Leaving injections unannotated.** Without "$\mathsf{as}\ T_1 + T_2$", the type of $\mathsf{inl}\ 0$ is not
   determined, uniqueness of types fails, and a simple checker cannot proceed. (Inference or bidirectional checking
   can recover the annotation from context.)
:::

:::quiz Quick check
- q: "What is the type of $\\lambda f{:}\\mathsf{Nat}\\to\\mathsf{Bool}.\\, \\lambda x{:}\\mathsf{Nat}.\\, \\mathsf{if}\\ f\\,x\\ \\mathsf{then}\\ 0\\ \\mathsf{else}\\ x$?"
  options: ["$(\\mathsf{Nat}\\to\\mathsf{Bool})\\to\\mathsf{Nat}\\to\\mathsf{Nat}$", "$\\mathsf{Nat}\\to\\mathsf{Bool}\\to\\mathsf{Nat}\\to\\mathsf{Nat}$", "$(\\mathsf{Nat}\\to\\mathsf{Bool})\\to\\mathsf{Nat}\\to\\mathsf{Bool}$", "It has no type"]
  answer: A
  solution: |
    1. Under $f{:}\mathsf{Nat}\to\mathsf{Bool}, x{:}\mathsf{Nat}$, the condition $f\,x$ has type $\mathsf{Bool}$ (T-App).
    2. Both branches, $0$ and $x$, have type $\mathsf{Nat}$, so T-If gives $\mathsf{Nat}$.
    3. Two uses of T-Abs give $(\mathsf{Nat}\to\mathsf{Bool})\to(\mathsf{Nat}\to\mathsf{Nat})$, written **A**.
    4. B drops the parentheses around the argument type, which changes the meaning (a three-argument function). C confuses the condition's type with the result. D is wrong: the derivation exists.
- q: "Why does $\\lambda x{:}T.\\, x\\, x$ have no type, whatever $T$ is?"
  options: ["Because $x$ is used twice", "Because it would need $T = T \\to T'$ for some $T'$, and no finite type satisfies that", "Because the checker is not clever enough; a better one would find a type", "Because $T$ must be $\\mathsf{Bool}$"]
  answer: B
  solution: |
    1. In $x\,x$, the first $x$ must have a function type $T_1 \to T_2$ and the second must have type $T_1$.
    2. Both are the same variable, of type $T$, so $T = T_1 \to T_2$ and $T = T_1$, giving $T_1 = T_1 \to T_2$.
    3. A finite type tree cannot equal a tree that contains it as a proper subtree, so no $T$ works: **B**.
    4. A is wrong: $\lambda x{:}\mathsf{Nat}.\, \mathsf{plus}\, x\, x$ uses $x$ twice and is fine. C is wrong: uniqueness of types makes this a theorem about all derivations. D is wrong: no choice of $T$ helps.
- q: "Which of these become true or false when $\\mathsf{fix}$ is added to $\\lambda^{\\to}$? Select all statements that are TRUE after adding it."
  type: multi
  options: ["Every well-typed closed term has a normal form", "Uniqueness of types still holds", "Some well-typed terms of type $\\mathsf{Nat}$ loop forever", "The term $\\lambda x.\\, x\\, x$ becomes typable"]
  answer: [B, C]
  solution: |
    1. A is now false: $\mathsf{fix}\,(\lambda x{:}\mathsf{Nat}.\, x)$ has type $\mathsf{Nat}$ and reduces to itself forever.
    2. B stays true: T-Fix is one more syntax-directed rule, so inversion and uniqueness still go through.
    3. C is true, by the same example.
    4. D stays false: $\mathsf{fix}$ is a typed primitive; it does not make self-application typable.
- q: "In bidirectional checking, which judgement is used for an unannotated $\\lambda x.\\, t$?"
  options: ["Only inference: $\\Gamma \\vdash \\lambda x.\\, t \\Rightarrow T$", "Only checking: $\\Gamma \\vdash \\lambda x.\\, t \\Leftarrow T_1 \\to T_2$", "Both, equally", "Neither: unannotated λs are forbidden"]
  answer: B
  solution: |
    1. To type the body we need the parameter's type, and an unannotated $\lambda$ does not say it.
    2. In checking mode the expected type $T_1 \to T_2$ is known, so $T_1$ can be read off it: **B**.
    3. A fails because inference would have to guess $T_1$. C is wrong for the same reason. D is wrong: an unannotated λ is fine wherever a type is expected, for example as the argument of a known function.
:::

## Exercises

:::exercise [easy] Printing types
Write `show_ty(T)` for types `"Bool"`, `"Nat"`, other base types as strings, and `("->", A, B)`, printing arrows as
` -> ` with the **fewest** parentheses: arrows associate to the right, so only an arrow in argument position needs
brackets.

```python starter
def show_ty(T):
    pass
```

```python tests
A = lambda a, b: ("->", a, b)
assert show_ty("Nat") == "Nat"
assert show_ty(A("Nat", "Bool")) == "Nat -> Bool"
assert show_ty(A("Nat", A("Nat", "Bool"))) == "Nat -> Nat -> Bool"
assert show_ty(A(A("Nat", "Nat"), "Bool")) == "(Nat -> Nat) -> Bool"
assert show_ty(A(A("a", "b"), A(A("b", "c"), A("a", "c")))) == "(a -> b) -> (b -> c) -> a -> c"
assert show_ty(A(A(A("a", "a"), "a"), "a")) == "((a -> a) -> a) -> a"
```

:::solution
```python
def show_ty(T):
    if isinstance(T, str):
        return T
    _, a, b = T
    left = f"({show_ty(a)})" if isinstance(a, tuple) else show_ty(a)
    return f"{left} -> {show_ty(b)}"
```
Right associativity means $A \to B \to C$ already parses as $A \to (B \to C)$, so the result side never needs
brackets; the argument side needs them exactly when it is itself an arrow.
:::
:::

:::exercise [easy] Write a term of each type
Using the checker in the starter (which accepts any string as a base type and supports pairs and sums), give closed
terms with the following types. Base types `A`, `B`, `C` are arbitrary, so you cannot use constants.

1. `compose`: $(A \to B) \to (B \to C) \to A \to C$
2. `swap`: $A \times B \to B \times A$
3. `left`: $A \to A + B$
4. `curry`: $(A \times B \to C) \to A \to B \to C$
5. `either`: $(A \to C) \to (B \to C) \to A + B \to C$

```python starter
def typeof(ctx, t):
    match t:
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof({**ctx, x: A}, b))
        case ("app", f, a):
            F = typeof(ctx, f)
            assert F[0] == "->" and F[1] == typeof(ctx, a), "bad application"
            return F[2]
        case ("pair", a, b): return ("*", typeof(ctx, a), typeof(ctx, b))
        case ("fst" | "snd", p):
            P = typeof(ctx, p); assert P[0] == "*"
            return P[1] if t[0] == "fst" else P[2]
        case ("inl" | "inr", a, S):
            assert S[0] == "+" and typeof(ctx, a) == (S[1] if t[0] == "inl" else S[2])
            return S
        case ("case", s, (x, l), (y, r)):
            S = typeof(ctx, s); assert S[0] == "+"
            L = typeof({**ctx, x: S[1]}, l); assert L == typeof({**ctx, y: S[2]}, r)
            return L
    raise AssertionError(f"cannot type {t}")

V = lambda x: ("var", x)
ar = lambda a, b: ("->", a, b)
A, B, C = "A", "B", "C"

compose = None
swap = None
left = None
curry = None
either = None
```

```python tests
assert typeof({}, compose) == ar(ar(A, B), ar(ar(B, C), ar(A, C)))
assert typeof({}, swap) == ar(("*", A, B), ("*", B, A))
assert typeof({}, left) == ar(A, ("+", A, B))
assert typeof({}, curry) == ar(ar(("*", A, B), C), ar(A, ar(B, C)))
assert typeof({}, either) == ar(ar(A, C), ar(ar(B, C), ar(("+", A, B), C)))
```

:::solution
```python
def typeof(ctx, t):
    match t:
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof({**ctx, x: A}, b))
        case ("app", f, a):
            F = typeof(ctx, f)
            assert F[0] == "->" and F[1] == typeof(ctx, a), "bad application"
            return F[2]
        case ("pair", a, b): return ("*", typeof(ctx, a), typeof(ctx, b))
        case ("fst" | "snd", p):
            P = typeof(ctx, p); assert P[0] == "*"
            return P[1] if t[0] == "fst" else P[2]
        case ("inl" | "inr", a, S):
            assert S[0] == "+" and typeof(ctx, a) == (S[1] if t[0] == "inl" else S[2])
            return S
        case ("case", s, (x, l), (y, r)):
            S = typeof(ctx, s); assert S[0] == "+"
            L = typeof({**ctx, x: S[1]}, l); assert L == typeof({**ctx, y: S[2]}, r)
            return L
    raise AssertionError(f"cannot type {t}")

V = lambda x: ("var", x)
ar = lambda a, b: ("->", a, b)
A, B, C = "A", "B", "C"

compose = ("lam", "f", ar(A, B), ("lam", "g", ar(B, C), ("lam", "x", A,
              ("app", V("g"), ("app", V("f"), V("x"))))))
swap = ("lam", "p", ("*", A, B), ("pair", ("snd", V("p")), ("fst", V("p"))))
left = ("lam", "a", A, ("inl", V("a"), ("+", A, B)))
curry = ("lam", "f", ar(("*", A, B), C), ("lam", "a", A, ("lam", "b", B,
              ("app", V("f"), ("pair", V("a"), V("b"))))))
either = ("lam", "f", ar(A, C), ("lam", "g", ar(B, C), ("lam", "s", ("+", A, B),
              ("case", V("s"), ("x", ("app", V("f"), V("x"))), ("y", ("app", V("g"), V("y")))))))
```
Each term is forced by its type: with abstract base types there is nothing else to do with an $A$ than pass it to a
function expecting an $A$. In logic, these are proofs of $(A \Rightarrow B) \Rightarrow (B \Rightarrow C) \Rightarrow
A \Rightarrow C$, $A \land B \Rightarrow B \land A$, $A \Rightarrow A \lor B$, and so on: a first glimpse of the
Curry-Howard correspondence of lesson 7.
:::
:::

:::exercise [medium] Let and fix
Extend the derivation-free checker `typeof` with `("let", x, t1, t2)` (rule T-Let) and `("fix", t)` (rule T-Fix), and
the evaluator with both. For `fix`, assume its argument evaluates to a closure whose body is itself a $\lambda$.

```python starter
def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof({**ctx, x: A}, b))
        case ("app", f, a):
            F = typeof(ctx, f)
            assert F[0] == "->" and F[1] == typeof(ctx, a), "bad application"
            return F[2]
        case ("if", c, a, b):
            assert typeof(ctx, c) == "Bool"
            A = typeof(ctx, a); assert A == typeof(ctx, b)
            return A
        case ("succ" | "pred", a): assert typeof(ctx, a) == "Nat"; return "Nat"
        case ("iszero", a): assert typeof(ctx, a) == "Nat"; return "Bool"
        # add let and fix
    raise AssertionError(f"cannot type {t}")

def evaluate(t, env):
    match t:
        case "true" | "false": return t
        case "0": return 0
        case ("var", x): return env[x]
        case ("lam", x, _, b): return ("closure", x, b, env)
        case ("app", f, a):
            _, x, b, cenv = evaluate(f, env)
            return evaluate(b, {**cenv, x: evaluate(a, env)})
        case ("if", c, a, b): return evaluate(a if evaluate(c, env) == "true" else b, env)
        case ("succ", a): return evaluate(a, env) + 1
        case ("pred", a): return max(evaluate(a, env) - 1, 0)
        case ("iszero", a): return "true" if evaluate(a, env) == 0 else "false"
        # add let and fix
```

```python tests
V = lambda x: ("var", x)
N = "Nat"
NN = ("->", N, N)
def num(k): return "0" if k == 0 else ("succ", num(k - 1))
assert typeof({}, ("let", "x", num(2), ("succ", V("x")))) == N
assert evaluate(("let", "x", num(2), ("succ", V("x"))), {}) == 3
# double n = if iszero n then 0 else succ (succ (double (pred n)))
double = ("fix", ("lam", "d", NN, ("lam", "n", N,
          ("if", ("iszero", V("n")), "0", ("succ", ("succ", ("app", V("d"), ("pred", V("n")))))))))
assert typeof({}, double) == NN
assert evaluate(("app", double, num(7)), {}) == 14
assert typeof({}, ("let", "f", double, ("app", V("f"), ("app", V("f"), num(1))))) == N
assert evaluate(("let", "f", double, ("app", V("f"), ("app", V("f"), num(1)))), {}) == 4
for bad in [("fix", ("lam", "x", N, "true")), ("let", "x", "true", ("succ", V("x"))), ("fix", num(1))]:
    try:
        typeof({}, bad)
        assert False, f"{bad} should be rejected"
    except (AssertionError, TypeError, IndexError):
        pass
```

:::hint
T-Let: type `t1`, then type `t2` with `x` bound to that type. T-Fix: the argument must have a type `("->", T, T)`,
with equal sides, and then the result is `T`. For evaluation of `fix`, copy the lesson's trick: evaluate the inner
body in a fresh environment dictionary, then store the resulting closure into that same dictionary under the
recursive name.
:::

:::solution
```python
def typeof(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof({**ctx, x: A}, b))
        case ("app", f, a):
            F = typeof(ctx, f)
            assert F[0] == "->" and F[1] == typeof(ctx, a), "bad application"
            return F[2]
        case ("if", c, a, b):
            assert typeof(ctx, c) == "Bool"
            A = typeof(ctx, a); assert A == typeof(ctx, b)
            return A
        case ("succ" | "pred", a): assert typeof(ctx, a) == "Nat"; return "Nat"
        case ("iszero", a): assert typeof(ctx, a) == "Nat"; return "Bool"
        case ("let", x, a, b):
            return typeof({**ctx, x: typeof(ctx, a)}, b)
        case ("fix", f):
            F = typeof(ctx, f)
            assert isinstance(F, tuple) and F[0] == "->" and F[1] == F[2], "fix needs T -> T"
            return F[1]
    raise AssertionError(f"cannot type {t}")

def evaluate(t, env):
    match t:
        case "true" | "false": return t
        case "0": return 0
        case ("var", x): return env[x]
        case ("lam", x, _, b): return ("closure", x, b, env)
        case ("app", f, a):
            _, x, b, cenv = evaluate(f, env)
            return evaluate(b, {**cenv, x: evaluate(a, env)})
        case ("if", c, a, b): return evaluate(a if evaluate(c, env) == "true" else b, env)
        case ("succ", a): return evaluate(a, env) + 1
        case ("pred", a): return max(evaluate(a, env) - 1, 0)
        case ("iszero", a): return "true" if evaluate(a, env) == 0 else "false"
        case ("let", x, a, b):
            return evaluate(b, {**env, x: evaluate(a, env)})
        case ("fix", f):
            _, x, b, cenv = evaluate(f, env)
            rec_env = dict(cenv)
            v = evaluate(b, rec_env)
            rec_env[x] = v
            return v
```
T-Let is T-App and T-Abs fused: indeed $\mathsf{let}\ x = t_1\ \mathsf{in}\ t_2$ behaves like
$(\lambda x{:}T_1.\, t_2)\ t_1$, except that the programmer need not write $T_1$, because the checker computes it from
$t_1$. For `fix`, the closure built from the body captures `rec_env` *by reference*, so after we store the closure
into `rec_env` under the name `d`, every recursive call finds the function itself: a cycle in memory implements the
unfolding rule E-FixBeta. The checker rejects `fix (λx:Nat. true)` because $\mathsf{Nat} \to \mathsf{Bool}$ does not
have equal sides.
:::
:::

:::exercise [medium] Prove uniqueness of types
Prove that if $\Gamma \vdash t : T$ and $\Gamma \vdash t : T'$ then $T = T'$, for $\lambda^{\to}$ with Bool and Nat.
Name the induction, and give the cases T-Var, T-Abs, T-App and T-If in full.

:::hint
Induct on the derivation of $\Gamma \vdash t : T$ (or, equivalently here, on the structure of $t$). In each case use
inversion on the *other* derivation: its last rule is determined by the shape of $t$.
:::

:::solution
By induction on the derivation $\mathcal{D}$ of $\Gamma \vdash t : T$, for all $T'$ simultaneously. Consider the last
rule of $\mathcal{D}$; by inversion, the derivation $\mathcal{D}'$ of $\Gamma \vdash t : T'$ ends with the same rule,
because each term form is the subject of exactly one rule.

1. **T-Var.** $t = x$ and $x{:}T \in \Gamma$. $\mathcal{D}'$ ends in T-Var, so $x{:}T' \in \Gamma$. Contexts have distinct
   names, so $x$ has one entry, and $T = T'$.
2. **T-Abs.** $t = \lambda x{:}T_1.\, t_2$, $T = T_1 \to T_2$ with $\Gamma, x{:}T_1 \vdash t_2 : T_2$. $\mathcal{D}'$ ends in
   T-Abs, so $T' = T_1 \to T_2'$ with $\Gamma, x{:}T_1 \vdash t_2 : T_2'$; the **annotation** fixes the same $T_1$. The
   induction hypothesis on the premise gives $T_2 = T_2'$, hence $T = T'$.
3. **T-App.** $t = t_1\ t_2$, with $\Gamma \vdash t_1 : T_{11} \to T$ and $\Gamma \vdash t_2 : T_{11}$. $\mathcal{D}'$ gives
   $\Gamma \vdash t_1 : T_{11}' \to T'$. The induction hypothesis on the derivation for $t_1$ gives
   $T_{11} \to T = T_{11}' \to T'$, and two arrow types are equal only if their parts are, so $T = T'$.
4. **T-If.** $t = \mathsf{if}\ t_1\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3$ with $\Gamma \vdash t_2 : T$. $\mathcal{D}'$ has
   $\Gamma \vdash t_2 : T'$, and the induction hypothesis on $t_2$ gives $T = T'$.
5. The constant rules have fixed types, and T-Succ, T-Pred, T-IsZero have fixed result types. $\blacksquare$

The proof uses the annotation in the T-Abs case. In Curry style, where $\lambda x.\, x$ has no annotation, case 2 fails
and so does the theorem: $\lambda x.\, x$ has infinitely many types. The same happens with unannotated injections
$\mathsf{inl}\ t$, which is why the lesson annotates them.
:::
:::

:::exercise [hard] Bidirectional type checking
Implement `infer(ctx, t)` and `check(ctx, t, T)` for a Curry-style language whose $\lambda$s are **unannotated**,
`("lam", x, body)`, with annotations `("ann", t, T)` allowed anywhere, plus the NB constants and operators and
`("if", c, a, b)`. Use the four rules of the lesson, plus: constants, `succ`, `pred` and `iszero` infer; `if` in
checking mode checks both branches against the expected type; `if` in inference mode infers the first branch and
checks the second against it. Raise `TypeErr` on failure, including when asked to infer an unannotated $\lambda$.

```python starter
class TypeErr(Exception):
    pass

def infer(ctx, t):
    pass

def check(ctx, t, T):
    pass
```

```python tests
V = lambda x: ("var", x)
NN = ("->", "Nat", "Nat")
twice = ("lam", "f", ("lam", "x", ("app", V("f"), ("app", V("f"), V("x")))))
T = ("->", NN, NN)
check({}, twice, T)
assert infer({}, ("ann", twice, T)) == T
assert infer({}, ("app", ("app", ("ann", twice, T), ("lam", "n", ("succ", V("n")))), "0")) == "Nat", \
    "the argument λ is checked against Nat -> Nat"
assert infer({"g": ("->", NN, "Bool")}, ("app", V("g"), ("lam", "y", ("pred", V("y"))))) == "Bool"
check({}, ("if", "true", ("lam", "x", V("x")), ("lam", "y", "0")), NN)
assert infer({}, ("if", ("iszero", "0"), ("succ", "0"), "0")) == "Nat"
for bad, mode in [(("lam", "x", V("x")), None), (("app", "0", "0"), None),
                  (("ann", ("lam", "x", ("iszero", V("x"))), NN), None),
                  (("lam", "x", V("x")), "Nat"),
                  (("if", "0", "0", "0"), None)]:
    try:
        infer({}, bad) if mode is None else check({}, bad, mode)
        assert False, f"{bad} should be rejected"
    except TypeErr:
        pass
```

:::hint
Write `check` first: a `lam` case (the expected type must be an arrow; check the body against its result type with
the parameter bound to its argument type), an `if` case, and a fallback that infers and compares. Then `infer`: `var`,
`ann` (check, then return the annotation), `app` (infer the function, *check* the argument), the constants and
operators, and an error for `lam`.
:::

:::solution
```python
class TypeErr(Exception):
    pass

def infer(ctx, t):
    match t:
        case "true" | "false": return "Bool"
        case "0": return "Nat"
        case ("var", x):
            if x not in ctx: raise TypeErr(f"unbound variable {x}")
            return ctx[x]
        case ("ann", e, T):
            check(ctx, e, T)
            return T
        case ("app", f, a):
            F = infer(ctx, f)
            if not (isinstance(F, tuple) and F[0] == "->"):
                raise TypeErr(f"applying a non-function of type {F}")
            check(ctx, a, F[1])
            return F[2]
        case ("succ" | "pred", a):
            check(ctx, a, "Nat"); return "Nat"
        case ("iszero", a):
            check(ctx, a, "Nat"); return "Bool"
        case ("if", c, a, b):
            check(ctx, c, "Bool")
            T = infer(ctx, a)
            check(ctx, b, T)
            return T
        case ("lam", x, b):
            raise TypeErr("cannot infer the type of an unannotated λ: annotate it")
    raise TypeErr(f"not a term: {t}")

def check(ctx, t, T):
    match t:
        case ("lam", x, b):
            if not (isinstance(T, tuple) and T[0] == "->"):
                raise TypeErr(f"a λ cannot have the non-function type {T}")
            check({**ctx, x: T[1]}, b, T[2])
        case ("if", c, a, b):
            check(ctx, c, "Bool")
            check(ctx, a, T)
            check(ctx, b, T)
        case _:
            U = infer(ctx, t)
            if U != T:
                raise TypeErr(f"expected {T}, found {U}")
```
Type information flows in two directions: **up** from variables and annotations (inference) and **down** from known
function types into arguments (checking). In `twice (λn. succ n) 0`, the annotation on `twice` is inferred, the
application rule then *checks* `λn. succ n` against `Nat -> Nat`, which supplies the type of `n`. Only one annotation
is needed for the whole program. The mode-switch rule (the fallback in `check`) is the only place types are compared
for equality; in richer systems (subtyping, lesson 6) that comparison becomes a subtype check.
:::
:::

:::exercise [hard] Enumerating the inhabitants of a type
A term in **β-normal η-long form** is either $\lambda x{:}A.\, t$ at an arrow type, or, at a base type, a variable
applied to all its arguments, $x\ t_1 \cdots t_k$, each argument again in this form. Every closed term of
$\lambda^{\to}$ is equal (by β and η) to exactly one such term, so these are "the" programs of a type.

Write `inhabitants(T, fuel, ctx=())` returning the list of all such closed terms of type `T` (with base types as
strings and arrows `("->", A, B)`), where `fuel` bounds the nesting of applications: a head variable applied to
$k \ge 1$ arguments uses one unit of fuel, and its arguments are built with `fuel - 1`; a variable with no arguments
costs nothing. Name the bound variables `x0`, `x1`, ... by the length of the context. Use terms
`("lam", x, A, body)`, `("var", x)`, `("app", f, a)`.

```python starter
def inhabitants(T, fuel, ctx=()):
    # ctx: tuple of (name, type) pairs for the variables in scope
    pass
```

```python tests
ar = lambda a, b: ("->", a, b)
A = "A"
def typeof(ctx, t):
    match t:
        case ("var", x): return ctx[x]
        case ("lam", x, T, b): return ("->", T, typeof({**ctx, x: T}, b))
        case ("app", f, a):
            F = typeof(ctx, f); assert F[1] == typeof(ctx, a); return F[2]
church = ar(ar(A, A), ar(A, A))
for fuel in range(5):
    found = inhabitants(church, fuel)
    assert len(found) == fuel + 1, f"Church numerals 0..{fuel}, got {len(found)}"
    assert all(typeof({}, t) == church for t in found)
assert len(inhabitants(ar(A, ar(A, A)), 3)) == 2, "λx y. x and λx y. y"
assert inhabitants(ar(A, "B"), 3) == [], "A -> B has no closed inhabitant"
assert len(inhabitants(ar(ar(A, "B"), ar(A, "B")), 3)) == 1
assert len(inhabitants(ar(ar(ar(A, A), A), A), 2)) == 3
assert inhabitants(ar(A, A), 0) == [("lam", "x0", A, ("var", "x0"))]
```

:::hint
At an arrow type, bind a new variable `x{len(ctx)}` and recurse into the result type. At a base type `P`, try each
variable in the context: peel its type into argument types $A_1, \ldots, A_k$ and a final result; if the result is
`P`, it can be the head. With $k = 0$ that is a term on its own; with $k \ge 1$ (and fuel left), combine every choice
of inhabitant for each argument, built with `fuel - 1`.
:::

:::solution
```python
def inhabitants(T, fuel, ctx=()):
    if isinstance(T, tuple):                         # arrow type: η-long, so start with a λ
        x = f"x{len(ctx)}"
        return [("lam", x, T[1], body) for body in inhabitants(T[2], fuel, ctx + ((x, T[1]),))]
    found = []
    for x, U in ctx:                                 # base type: pick a head variable
        args = []
        while isinstance(U, tuple):
            args.append(U[1])
            U = U[2]
        if U != T:
            continue
        if not args:
            found.append(("var", x))
            continue
        if fuel == 0:
            continue
        partial = [("var", x)]
        for A in args:
            partial = [("app", h, a) for h in partial for a in inhabitants(A, fuel - 1, ctx)]
        found += partial
    return found
```
At type $(A \to A) \to A \to A$ the only possible heads are $f$ (needing another $A$) and $x$, so the normal
inhabitants are $\lambda f\, x.\, f^n\, x$: exactly the Church numerals, one per $n$. At $A \to A \to A$ there are just
the two projections, the Church booleans. And $A \to B$ has none: as a logical formula, "$A$ implies $B$" is not a
tautology. This search is **proof search** for intuitionistic implicational logic in disguise, which lesson 7 makes
precise. Restricting to normal forms is what makes the search finite; strong normalisation guarantees we lose nothing
by doing so.
:::
:::

:::summary
- $\lambda^{\to}$ assigns types $T ::= \mathsf{Bool} \mid \mathsf{Nat} \mid T \to T$ by the judgement $\Gamma \vdash t : T$;
  T-Abs assumes the parameter's type, T-App matches argument to parameter.
- The rules are syntax-directed, so inversion and uniqueness of types hold, and a checker is the rules read upwards.
- Self-application, and so $\Omega$ and $Y$, are untypable; every typed term is strongly normalising (Tait), so
  $\lambda^{\to}$ is not Turing complete.
- Types extend by constructors with introduction and elimination forms: unit, let, products, sums; $\mathsf{fix}$
  restores general recursion and gives up termination.
- Sums force callers to handle every case: the type-level fix for null and error values.
- Church style annotates binders; Curry style needs inference (principal types by unification) or bidirectional
  checking, which propagates known types into unannotated λs.
:::
