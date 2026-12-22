---
title: "Dependent types and Curry-Howard"
minutes: 130
objectives:
  - "Extend the Curry-Howard correspondence to quantifiers, equality and induction"
  - "State the rules for dependent function (Π) and pair (Σ) types, and the conversion rule"
  - "Explain why dependent type checking needs evaluation, termination and universes"
  - "Implement a small dependent type checker by normalisation by evaluation, and prove theorems in it"
  - "Relate linear types to linear logic, and write length-indexed programs in Lean"
---

Here is a function type from Lean:

```lean
def Vec.head {α : Type} {n : Nat} : Vec α (n + 1) → α
```

It takes a vector whose **length** is $n + 1$, so it can never be called on an empty vector, and the type checker
proves that at compile time: no run-time check, no exception, no `Option`. The type mentions a **value**, the number
$n$. That is a **dependent type**, and once types can mention values, something remarkable happens: types can state
theorems. In theory-481 you met the Curry-Howard correspondence for propositional logic, where $A \to B$ is
implication and a proof is a program. This lesson finishes the story. Dependent types give **quantifiers**, equality
and induction, which is enough to state and prove all of mathematics, as Lean's Mathlib library is doing, and to
verify real software, as CompCert (a C compiler proved correct in Coq) and seL4 (an operating system kernel proved
correct in Isabelle) have done. You will build a dependent type checker in about 150 lines of Python and prove
$n + 0 = n$ in it by induction.

## Propositions as types, all the way

Recall the propositional part of the correspondence from theory-481 and lesson 3's last exercise:

| Logic | Types | Programs |
|---|---|---|
| $A \Rightarrow B$ | $A \to B$ | functions |
| $A \land B$ | $A \times B$ | pairs |
| $A \lor B$ | $A + B$ | tagged unions, `case` |
| $\top$, $\bot$ | $\mathsf{Unit}$, $\mathsf{Empty}$ | the unit value; no values at all |
| proof | term | program |
| proof normalisation | $\beta$-reduction | running the program |

The logic is **intuitionistic**: a proof of $A \lor B$ says which side holds. What is missing is quantifiers. A proof
of $\forall n{:}\mathbb{N}.\, P(n)$ must produce, for **each** number $n$, a proof of $P(n)$: a function whose result
**type** depends on its argument. A proof of $\exists n{:}\mathbb{N}.\, P(n)$ must give a witness $n$ together with a proof
of $P(n)$: a pair whose second component's type depends on the first. These are the two dependent type formers:

| Logic | Dependent types | Lean syntax |
|---|---|---|
| $\forall x{:}A.\, P(x)$ | $\Pi (x{:}A).\, B(x)$, the **dependent function type** | `(x : A) → B x`, `∀ x : A, B x` |
| $\exists x{:}A.\, P(x)$ | $\Sigma (x{:}A).\, B(x)$, the **dependent pair type** | `(x : A) × B x`, `∃ x : A, B x` |
| $a = b$ | $\mathsf{Eq}\ A\ a\ b$, the **identity type** | `a = b` |
| induction on $\mathbb{N}$ | the recursor $\mathsf{natrec}$ | `Nat.rec`, structural recursion |

When $B$ does not mention $x$, $\Pi(x{:}A).\, B$ is just $A \to B$ and $\Sigma(x{:}A).\, B$ is just $A \times B$: the
propositional connectives are special cases. The family of systems built this way, starting with Per Martin-Löf's
**intuitionistic type theory** (1972-1984) and Thierry Coquand and Gérard Huet's **calculus of constructions** (1988),
underlies Agda, Coq (now called Rocq), Lean and Idris.

## Π, Σ and the conversion rule

In a dependent type theory, types are terms, so the typing judgement must also say which terms are types. A
**universe** $\mathsf{Type}$ (or $\mathcal{U}$) is a type whose elements are types: $\mathsf{Nat} : \mathsf{Type}$. The
rules for $\Pi$ are those of $\lambda^{\to}$, with the bound variable allowed to appear in the result type:

$$
\frac{\Gamma \vdash A : \mathsf{Type} \quad \Gamma, x{:}A \vdash B : \mathsf{Type}}{\Gamma \vdash \Pi(x{:}A).\, B : \mathsf{Type}}
\qquad
\frac{\Gamma, x{:}A \vdash t : B}{\Gamma \vdash \lambda x.\, t : \Pi(x{:}A).\, B}
\qquad
\frac{\Gamma \vdash f : \Pi(x{:}A).\, B \quad \Gamma \vdash a : A}{\Gamma \vdash f\ a : B[x := a]}
$$

The last rule is the heart of it: the type of $f\ a$ is $B$ with the **argument** substituted in. Applying a proof of
$\forall n.\, P(n)$ to $3$ gives a proof of $P(3)$. The $\Sigma$ rules are similar:

$$
\frac{\Gamma \vdash a : A \quad \Gamma \vdash b : B[x := a]}{\Gamma \vdash (a, b) : \Sigma(x{:}A).\, B}
\qquad
\frac{\Gamma \vdash p : \Sigma(x{:}A).\, B}{\Gamma \vdash \mathsf{fst}\ p : A}
\qquad
\frac{\Gamma \vdash p : \Sigma(x{:}A).\, B}{\Gamma \vdash \mathsf{snd}\ p : B[x := \mathsf{fst}\ p]}
$$

Now a new problem. Suppose $v : \mathsf{Vec}\ \mathsf{Nat}\ (2 + 2)$ and $\mathit{f} : \mathsf{Vec}\ \mathsf{Nat}\ 4 \to \mathsf{Bool}$.
Is $f\ v$ well typed? The types $\mathsf{Vec}\ \mathsf{Nat}\ (2+2)$ and $\mathsf{Vec}\ \mathsf{Nat}\ 4$ are different
syntax, but should surely be the same type. So dependent type theories have a **conversion rule**:

$$
\frac{\Gamma \vdash t : A \quad A \equiv B}{\Gamma \vdash t : B}\;\textsf{(T-Conv)}
$$

where $A \equiv B$ is **definitional equality**: equality by computation ($\beta$-reduction, unfolding definitions,
running recursors). Type checking now involves **evaluation**. Three consequences shape every proof assistant:

1. **Termination matters.** To decide $A \equiv B$ we normalise both sides and compare. If evaluation could loop, type
   checking could loop. So the language must be **total**: Lean, Coq and Agda accept only recursion they can see
   terminates (structural, or well-founded with a proof).
2. **Totality is also consistency.** A looping term $\mathit{loop} : \bot$, defined by $\mathit{loop} = \mathit{loop}$,
   would prove anything. General recursion is not just inconvenient, it is unsound as logic.
3. **Definitional versus propositional equality.** $2 + 2 \equiv 4$ holds by computation, so $\mathsf{refl}$ proves
   $2 + 2 = 4$. But $n + 0 = n$, for a variable $n$, may be stuck: if $+$ recurses on its first argument, $n + 0$
   cannot compute. It is still **provably** equal, by induction, and the proof is a term of the identity type
   $\mathsf{Eq}\ \mathsf{Nat}\ (n+0)\ n$. Which equations are definitional depends on how functions are defined.

**Universes** need care too. If $\mathsf{Type} : \mathsf{Type}$, the system is inconsistent (**Girard's paradox**, a
type-theoretic Burali-Forti paradox), so systems use a hierarchy $\mathsf{Type}_0 : \mathsf{Type}_1 : \mathsf{Type}_2 : \cdots$.
Lean and Coq add an impredicative universe $\mathsf{Prop}$ of propositions, which is System F's impredicativity from
lesson 5 confined to where it is safe.

## A dependent type checker

The checker below implements a small Martin-Löf-style theory: universes $\mathsf{Type}_i$, $\Pi$, $\mathsf{Nat}$ with
$\mathsf{zero}$, $\mathsf{succ}$ and the dependent recursor $\mathsf{natrec}$, and the identity type with
$\mathsf{refl}$ and $\mathsf{subst}$ (from $a = b$ and $P\ a$, conclude $P\ b$). It uses two ideas from the research
literature that real implementations share:

* **Normalisation by evaluation** (NbE; Berger and Schwichtenberg, 1991). Terms are evaluated into Python **values**,
  where a binder is a Python function, so substitution is Python's own function call. A value with an unknown
  variable in it is **neutral** (stuck). To compare two values, **quote** both back into normal-form terms, naming
  bound variables by their de Bruijn **level** (lesson 1), so alpha-equivalent terms come out identical.
* **Bidirectional checking** (lesson 3). `check` handles unannotated $\lambda$ and $\mathsf{refl}$ against a known type;
  `infer` handles everything else; annotations `(t : T)` switch modes.

The recursor $\mathsf{natrec}\ P\ z\ s\ n$ is **induction**: given a motive $P : \mathsf{Nat} \to \mathsf{Type}$, a base
case $z : P\ 0$ and a step $s : \Pi(k{:}\mathsf{Nat}).\, P\ k \to P\ (\mathsf{succ}\ k)$, it produces $P\ n$. With a
constant motive it is ordinary recursion, which is how `plus` is defined below; with a motive that is a proposition
it is a proof by induction. One construct, two readings: Curry-Howard.

```python run
# A small dependently typed language, checked by normalisation by evaluation.
# Terms: ("var", x) | ("U", i) | ("Pi", x, A, B) | ("lam", x, body) | ("app", f, a) | ("ann", t, T)
#        | "Nat" | "zero" | ("succ", t) | ("natrec", P, z, s, n)
#        | ("Eq", A, a, b) | "refl" | ("subst", P, e, p)
# Values: Python tuples; binders hold Python functions (closures) from values to values.
class TypeErr(Exception): pass

def evaluate(t, env):
    match t:
        case ("var", x): return env[x]
        case ("U", i): return ("VU", i)
        case ("Pi", x, A, B): return ("VPi", x, evaluate(A, env), lambda v: evaluate(B, {**env, x: v}))
        case ("lam", x, b): return ("VLam", x, lambda v: evaluate(b, {**env, x: v}))
        case ("app", f, a): return apply(evaluate(f, env), evaluate(a, env))
        case ("ann", u, _): return evaluate(u, env)
        case "Nat": return ("VNat",)
        case "zero": return ("VZero",)
        case ("succ", n): return ("VSucc", evaluate(n, env))
        case ("natrec", P, z, s, n):
            return natrec(evaluate(P, env), evaluate(z, env), evaluate(s, env), evaluate(n, env))
        case ("Eq", A, a, b): return ("VEq", evaluate(A, env), evaluate(a, env), evaluate(b, env))
        case "refl": return ("VRefl",)
        case ("subst", P, e, p):
            ev = evaluate(e, env)
            return evaluate(p, env) if ev == ("VRefl",) else ("VNe", ("subst", evaluate(P, env), ev[1], evaluate(p, env)))
    raise TypeErr(f"cannot evaluate {t}")

def apply(f, a):
    if f[0] == "VLam": return f[2](a)
    return ("VNe", ("app", f[1], a))                         # f is neutral: a stuck application

def natrec(P, z, s, n):
    if n[0] == "VZero": return z
    if n[0] == "VSucc": return apply(apply(s, n[1]), natrec(P, z, s, n[1]))
    return ("VNe", ("natrec", P, z, s, n[1]))                # stuck on a variable

def fresh(lvl): return ("VNe", ("var", lvl))

def quote(v, lvl):
    """Read a value back as a normal-form term; bound variables are named by their level."""
    match v:
        case ("VU", i): return ("U", i)
        case ("VPi", x, A, B): return ("Pi", f"#{lvl}", quote(A, lvl), quote(B(fresh(lvl)), lvl + 1))
        case ("VLam", x, b): return ("lam", f"#{lvl}", quote(b(fresh(lvl)), lvl + 1))
        case ("VNat",): return "Nat"
        case ("VZero",): return "zero"
        case ("VSucc", n): return ("succ", quote(n, lvl))
        case ("VEq", A, a, b): return ("Eq", quote(A, lvl), quote(a, lvl), quote(b, lvl))
        case ("VRefl",): return "refl"
        case ("VNe", ne): return quote_ne(ne, lvl)

def quote_ne(ne, lvl):
    match ne:
        case ("var", k): return ("var", f"#{k}")
        case ("app", f, a): return ("app", quote_ne(f, lvl), quote(a, lvl))
        case ("natrec", P, z, s, n): return ("natrec", quote(P, lvl), quote(z, lvl), quote(s, lvl), quote_ne(n, lvl))
        case ("subst", P, e, p): return ("subst", quote(P, lvl), quote_ne(e, lvl), quote(p, lvl))

def conv(u, v, lvl):
    """Definitional equality: do the two values have the same normal form?"""
    return quote(u, lvl) == quote(v, lvl)

class Ctx:
    def __init__(self, env=None, types=None, lvl=0):
        self.env, self.types, self.lvl = env or {}, types or {}, lvl
    def bind(self, x, A):                                    # a new variable of type A
        return Ctx({**self.env, x: fresh(self.lvl)}, {**self.types, x: A}, self.lvl + 1)
    def define(self, x, t):                                  # a named definition x := t
        T = infer(self, t)
        return Ctx({**self.env, x: evaluate(t, self.env)}, {**self.types, x: T}, self.lvl)

def infer(ctx, t):
    match t:
        case ("var", x):
            if x not in ctx.types: raise TypeErr(f"unbound variable {x}")
            return ctx.types[x]
        case ("U", i): return ("VU", i + 1)
        case ("Pi", x, A, B):
            i = universe(ctx, A)
            j = universe(ctx.bind(x, evaluate(A, ctx.env)), B)
            return ("VU", max(i, j))
        case ("app", f, a):
            F = infer(ctx, f)
            if F[0] != "VPi": raise TypeErr(f"applying a non-function {show(quote(F, ctx.lvl))}")
            check(ctx, a, F[2])
            return F[3](evaluate(a, ctx.env))                # the result type depends on the argument!
        case ("ann", u, T):
            universe(ctx, T)
            Tv = evaluate(T, ctx.env)
            check(ctx, u, Tv)
            return Tv
        case "Nat": return ("VU", 0)
        case "zero": return ("VNat",)
        case ("succ", n):
            check(ctx, n, ("VNat",)); return ("VNat",)
        case ("natrec", P, z, s, n):                         # induction on natural numbers
            check(ctx, P, ("VPi", "_", ("VNat",), lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, z, apply(Pv, ("VZero",)))
            check(ctx, s, ("VPi", "k", ("VNat",), lambda k: ("VPi", "ih", apply(Pv, k), lambda _: apply(Pv, ("VSucc", k)))))
            check(ctx, n, ("VNat",))
            return apply(Pv, evaluate(n, ctx.env))
        case ("Eq", A, a, b):
            i = universe(ctx, A)
            Av = evaluate(A, ctx.env)
            check(ctx, a, Av); check(ctx, b, Av)
            return ("VU", i)
        case ("subst", P, e, p):                             # from a = b and P a, conclude P b
            E = infer(ctx, e)
            if E[0] != "VEq": raise TypeErr("subst needs a proof of an equation")
            _, A, a, b = E
            check(ctx, P, ("VPi", "_", A, lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, p, apply(Pv, a))
            return apply(Pv, b)
    raise TypeErr(f"cannot infer a type for {show(t)}; add an annotation")

def check(ctx, t, A):
    match t:
        case ("lam", x, b):
            if A[0] != "VPi": raise TypeErr(f"a λ cannot have type {show(quote(A, ctx.lvl))}")
            check(ctx.bind(x, A[2]), b, A[3](fresh(ctx.lvl)))
        case "refl":
            if A[0] != "VEq": raise TypeErr(f"refl cannot have type {show(quote(A, ctx.lvl))}")
            if not conv(A[2], A[3], ctx.lvl):
                raise TypeErr(f"refl: {show(quote(A[2], ctx.lvl))} and {show(quote(A[3], ctx.lvl))} are not definitionally equal")
        case _:
            B = infer(ctx, t)
            if not conv(A, B, ctx.lvl) and not (A[0] == B[0] == "VU" and B[1] <= A[1]):
                raise TypeErr(f"expected {show(quote(A, ctx.lvl))}, found {show(quote(B, ctx.lvl))}")

def universe(ctx, T):
    U = infer(ctx, T)
    if U[0] != "VU": raise TypeErr(f"{show(T)} is not a type")
    return U[1]

def show(t):
    match t:
        case "zero": return "0"
        case str(): return t
        case ("var", x): return x
        case ("U", i): return f"Type{i}"
        case ("Pi", "_", A, B): return (f"({show(A)})" if A[0:1] == ("Pi",) else show(A)) + f" → {show(B)}"
        case ("Pi", x, A, B): return f"Π({x} : {show(A)}). {show(B)}"
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a): return f"{show(f)} ({show(a)})"
        case ("ann", u, T): return f"({show(u)} : {show(T)})"
        case ("succ", n):
            k = 1
            while isinstance(n, tuple) and n[0] == "succ": n, k = n[1], k + 1
            return str(k) if n == "zero" else "succ (" * k + show(n) + ")" * k
        case ("natrec", P, z, s, n): return f"natrec ({show(P)}) ({show(z)}) ({show(s)}) ({show(n)})"
        case ("Eq", A, a, b): return f"{show(a)} = {show(b)}"
        case ("subst", P, e, p): return f"subst ({show(P)}) ({show(e)}) ({show(p)})"
V = lambda x: ("var", x)
def app(f, *xs):
    for x in xs: f = ("app", f, x)
    return f
def num(k): return "zero" if k == 0 else ("succ", num(k - 1))
def arrow(A, B): return ("Pi", "_", A, B)

def declare(ctx, name, term):
    """term is ("ann", t, T): check t against T, or report why not."""
    try:
        infer(ctx, term)
        print(f"✓ {name} : {show(term[2])}")
    except TypeErr as e:
        print(f"✗ {name} rejected: {e}")

# plus m n, by recursion on m:  plus 0 n = n,  plus (succ k) n = succ (plus k n)
plus_def = ("ann", ("lam", "m", ("lam", "n",
                ("natrec", ("lam", "_", "Nat"), V("n"), ("lam", "k", ("lam", "r", ("succ", V("r")))), V("m")))),
            arrow("Nat", arrow("Nat", "Nat")))
declare(Ctx(), "plus", plus_def)
ctx = Ctx().define("plus", plus_def)            # from now on, "plus" is a defined name
plus = V("plus")
print("  plus 2 3 normalises to", show(quote(evaluate(app(plus, num(2), num(3)), ctx.env), 0)))
declare(ctx, "id", ("ann", ("lam", "A", ("lam", "x", V("x"))), ("Pi", "A", ("U", 0), arrow(V("A"), V("A")))))
declare(ctx, "two_plus_two", ("ann", "refl", ("Eq", "Nat", app(plus, num(2), num(2)), num(4))))
declare(ctx, "two_plus_two_is_five", ("ann", "refl", ("Eq", "Nat", app(plus, num(2), num(2)), num(5))))
declare(ctx, "zero_plus", ("ann", ("lam", "n", "refl"), ("Pi", "n", "Nat", ("Eq", "Nat", app(plus, "zero", V("n")), V("n")))))
declare(ctx, "plus_zero_by_refl", ("ann", ("lam", "n", "refl"), ("Pi", "n", "Nat", ("Eq", "Nat", app(plus, V("n"), "zero"), V("n")))))
```

Read the last four lines as mathematics. $2 + 2 = 4$ is proved by $\mathsf{refl}$, because both sides compute to the
same numeral, and $2 + 2 = 5$ is rejected for the same reason. $\forall n.\, 0 + n = n$ is proved by $\mathsf{refl}$
under a $\lambda$: `plus` recurses on its **first** argument, so $0 + n$ computes to $n$ even though $n$ is a variable.
But $\forall n.\, n + 0 = n$ is **rejected** by $\mathsf{refl}$: $n + 0$ is a neutral term, a $\mathsf{natrec}$ stuck on
the variable $n$, as the error message shows (the checker names bound variables by their level, so `#0` is $n$). It is true, and the next example proves it, by induction.

:::example Proving n + 0 = n by induction
**Problem.** Construct a term of type $\Pi(n{:}\mathsf{Nat}).\, \mathsf{Eq}\ \mathsf{Nat}\ (\mathit{plus}\ n\ 0)\ n$.

**Plan.** Use $\mathsf{natrec}$ with the **motive** $P = \lambda n.\, \mathsf{Eq}\ \mathsf{Nat}\ (\mathit{plus}\ n\ 0)\ n$,
the statement to prove, as a function of $n$. We need a base case of type $P\ 0$ and a step of type
$\Pi k.\, P\ k \to P\ (\mathsf{succ}\ k)$.

**Solution.**

1. **Base.** $P\ 0 = \mathsf{Eq}\ \mathsf{Nat}\ (\mathit{plus}\ 0\ 0)\ 0$, and $\mathit{plus}\ 0\ 0$ computes to $0$: so
   $\mathsf{refl}$ works.
2. **Step.** Given $k$ and the induction hypothesis $\mathit{ih} : \mathit{plus}\ k\ 0 = k$, we need
   $\mathit{plus}\ (\mathsf{succ}\ k)\ 0 = \mathsf{succ}\ k$. The left side computes, by one unfolding of `plus`, to
   $\mathsf{succ}\,(\mathit{plus}\ k\ 0)$. So the goal is definitionally $\mathsf{succ}\,(\mathit{plus}\ k\ 0) = \mathsf{succ}\ k$.
3. That follows from $\mathit{ih}$ by **congruence** (apply $\mathsf{succ}$ to both sides). We build it with
   $\mathsf{subst}$: take $Q = \lambda y.\, \mathsf{succ}\,(\mathit{plus}\ k\ 0) = \mathsf{succ}\ y$. Then
   $Q\,(\mathit{plus}\ k\ 0)$ is proved by $\mathsf{refl}$, and $\mathsf{subst}\ Q\ \mathit{ih}\ \mathsf{refl} : Q\ k$, which is the goal.
4. Assemble: $\lambda n.\ \mathsf{natrec}\ P\ \mathsf{refl}\ (\lambda k\, \mathit{ih}.\ \mathsf{subst}\ Q\ \mathit{ih}\ \mathsf{refl})\ n$.

```python run
# A small dependently typed language, checked by normalisation by evaluation.
# Terms: ("var", x) | ("U", i) | ("Pi", x, A, B) | ("lam", x, body) | ("app", f, a) | ("ann", t, T)
#        | "Nat" | "zero" | ("succ", t) | ("natrec", P, z, s, n)
#        | ("Eq", A, a, b) | "refl" | ("subst", P, e, p)
# Values: Python tuples; binders hold Python functions (closures) from values to values.
class TypeErr(Exception): pass

def evaluate(t, env):
    match t:
        case ("var", x): return env[x]
        case ("U", i): return ("VU", i)
        case ("Pi", x, A, B): return ("VPi", x, evaluate(A, env), lambda v: evaluate(B, {**env, x: v}))
        case ("lam", x, b): return ("VLam", x, lambda v: evaluate(b, {**env, x: v}))
        case ("app", f, a): return apply(evaluate(f, env), evaluate(a, env))
        case ("ann", u, _): return evaluate(u, env)
        case "Nat": return ("VNat",)
        case "zero": return ("VZero",)
        case ("succ", n): return ("VSucc", evaluate(n, env))
        case ("natrec", P, z, s, n):
            return natrec(evaluate(P, env), evaluate(z, env), evaluate(s, env), evaluate(n, env))
        case ("Eq", A, a, b): return ("VEq", evaluate(A, env), evaluate(a, env), evaluate(b, env))
        case "refl": return ("VRefl",)
        case ("subst", P, e, p):
            ev = evaluate(e, env)
            return evaluate(p, env) if ev == ("VRefl",) else ("VNe", ("subst", evaluate(P, env), ev[1], evaluate(p, env)))
    raise TypeErr(f"cannot evaluate {t}")

def apply(f, a):
    if f[0] == "VLam": return f[2](a)
    return ("VNe", ("app", f[1], a))                         # f is neutral: a stuck application

def natrec(P, z, s, n):
    if n[0] == "VZero": return z
    if n[0] == "VSucc": return apply(apply(s, n[1]), natrec(P, z, s, n[1]))
    return ("VNe", ("natrec", P, z, s, n[1]))                # stuck on a variable

def fresh(lvl): return ("VNe", ("var", lvl))

def quote(v, lvl):
    """Read a value back as a normal-form term; bound variables are named by their level."""
    match v:
        case ("VU", i): return ("U", i)
        case ("VPi", x, A, B): return ("Pi", f"#{lvl}", quote(A, lvl), quote(B(fresh(lvl)), lvl + 1))
        case ("VLam", x, b): return ("lam", f"#{lvl}", quote(b(fresh(lvl)), lvl + 1))
        case ("VNat",): return "Nat"
        case ("VZero",): return "zero"
        case ("VSucc", n): return ("succ", quote(n, lvl))
        case ("VEq", A, a, b): return ("Eq", quote(A, lvl), quote(a, lvl), quote(b, lvl))
        case ("VRefl",): return "refl"
        case ("VNe", ne): return quote_ne(ne, lvl)

def quote_ne(ne, lvl):
    match ne:
        case ("var", k): return ("var", f"#{k}")
        case ("app", f, a): return ("app", quote_ne(f, lvl), quote(a, lvl))
        case ("natrec", P, z, s, n): return ("natrec", quote(P, lvl), quote(z, lvl), quote(s, lvl), quote_ne(n, lvl))
        case ("subst", P, e, p): return ("subst", quote(P, lvl), quote_ne(e, lvl), quote(p, lvl))

def conv(u, v, lvl):
    """Definitional equality: do the two values have the same normal form?"""
    return quote(u, lvl) == quote(v, lvl)

class Ctx:
    def __init__(self, env=None, types=None, lvl=0):
        self.env, self.types, self.lvl = env or {}, types or {}, lvl
    def bind(self, x, A):                                    # a new variable of type A
        return Ctx({**self.env, x: fresh(self.lvl)}, {**self.types, x: A}, self.lvl + 1)
    def define(self, x, t):                                  # a named definition x := t
        T = infer(self, t)
        return Ctx({**self.env, x: evaluate(t, self.env)}, {**self.types, x: T}, self.lvl)

def infer(ctx, t):
    match t:
        case ("var", x):
            if x not in ctx.types: raise TypeErr(f"unbound variable {x}")
            return ctx.types[x]
        case ("U", i): return ("VU", i + 1)
        case ("Pi", x, A, B):
            i = universe(ctx, A)
            j = universe(ctx.bind(x, evaluate(A, ctx.env)), B)
            return ("VU", max(i, j))
        case ("app", f, a):
            F = infer(ctx, f)
            if F[0] != "VPi": raise TypeErr(f"applying a non-function {show(quote(F, ctx.lvl))}")
            check(ctx, a, F[2])
            return F[3](evaluate(a, ctx.env))                # the result type depends on the argument!
        case ("ann", u, T):
            universe(ctx, T)
            Tv = evaluate(T, ctx.env)
            check(ctx, u, Tv)
            return Tv
        case "Nat": return ("VU", 0)
        case "zero": return ("VNat",)
        case ("succ", n):
            check(ctx, n, ("VNat",)); return ("VNat",)
        case ("natrec", P, z, s, n):                         # induction on natural numbers
            check(ctx, P, ("VPi", "_", ("VNat",), lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, z, apply(Pv, ("VZero",)))
            check(ctx, s, ("VPi", "k", ("VNat",), lambda k: ("VPi", "ih", apply(Pv, k), lambda _: apply(Pv, ("VSucc", k)))))
            check(ctx, n, ("VNat",))
            return apply(Pv, evaluate(n, ctx.env))
        case ("Eq", A, a, b):
            i = universe(ctx, A)
            Av = evaluate(A, ctx.env)
            check(ctx, a, Av); check(ctx, b, Av)
            return ("VU", i)
        case ("subst", P, e, p):                             # from a = b and P a, conclude P b
            E = infer(ctx, e)
            if E[0] != "VEq": raise TypeErr("subst needs a proof of an equation")
            _, A, a, b = E
            check(ctx, P, ("VPi", "_", A, lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, p, apply(Pv, a))
            return apply(Pv, b)
    raise TypeErr(f"cannot infer a type for {show(t)}; add an annotation")

def check(ctx, t, A):
    match t:
        case ("lam", x, b):
            if A[0] != "VPi": raise TypeErr(f"a λ cannot have type {show(quote(A, ctx.lvl))}")
            check(ctx.bind(x, A[2]), b, A[3](fresh(ctx.lvl)))
        case "refl":
            if A[0] != "VEq": raise TypeErr(f"refl cannot have type {show(quote(A, ctx.lvl))}")
            if not conv(A[2], A[3], ctx.lvl):
                raise TypeErr(f"refl: {show(quote(A[2], ctx.lvl))} and {show(quote(A[3], ctx.lvl))} are not definitionally equal")
        case _:
            B = infer(ctx, t)
            if not conv(A, B, ctx.lvl) and not (A[0] == B[0] == "VU" and B[1] <= A[1]):
                raise TypeErr(f"expected {show(quote(A, ctx.lvl))}, found {show(quote(B, ctx.lvl))}")

def universe(ctx, T):
    U = infer(ctx, T)
    if U[0] != "VU": raise TypeErr(f"{show(T)} is not a type")
    return U[1]

def show(t):
    match t:
        case "zero": return "0"
        case str(): return t
        case ("var", x): return x
        case ("U", i): return f"Type{i}"
        case ("Pi", "_", A, B): return (f"({show(A)})" if A[0:1] == ("Pi",) else show(A)) + f" → {show(B)}"
        case ("Pi", x, A, B): return f"Π({x} : {show(A)}). {show(B)}"
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a): return f"{show(f)} ({show(a)})"
        case ("ann", u, T): return f"({show(u)} : {show(T)})"
        case ("succ", n):
            k = 1
            while isinstance(n, tuple) and n[0] == "succ": n, k = n[1], k + 1
            return str(k) if n == "zero" else "succ (" * k + show(n) + ")" * k
        case ("natrec", P, z, s, n): return f"natrec ({show(P)}) ({show(z)}) ({show(s)}) ({show(n)})"
        case ("Eq", A, a, b): return f"{show(a)} = {show(b)}"
        case ("subst", P, e, p): return f"subst ({show(P)}) ({show(e)}) ({show(p)})"
V = lambda x: ("var", x)
def app(f, *xs):
    for x in xs: f = ("app", f, x)
    return f
def arrow(A, B): return ("Pi", "_", A, B)
plus_def = ("ann", ("lam", "m", ("lam", "n",
                ("natrec", ("lam", "_", "Nat"), V("n"), ("lam", "k", ("lam", "r", ("succ", V("r")))), V("m")))),
            arrow("Nat", arrow("Nat", "Nat")))
ctx = Ctx().define("plus", plus_def)
plus = V("plus")

motive = ("lam", "n", ("Eq", "Nat", app(plus, V("n"), "zero"), V("n")))
Q = ("lam", "y", ("Eq", "Nat", ("succ", app(plus, V("k"), "zero")), ("succ", V("y"))))
step = ("lam", "k", ("lam", "ih", ("subst", Q, V("ih"), "refl")))
plus_zero = ("ann", ("lam", "n", ("natrec", motive, "refl", step, V("n"))),
             ("Pi", "n", "Nat", ("Eq", "Nat", app(plus, V("n"), "zero"), V("n"))))
infer(ctx, plus_zero)
print("✓ plus_zero :", show(plus_zero[2]))

# Using the theorem is applying a function: instantiate it at 3.
inst = ("app", plus_zero, ("succ", ("succ", ("succ", "zero"))))
print("  plus_zero 3 :", show(quote(infer(ctx, inst), 0)))

# A wrong step is caught: forget the congruence and return ih directly.
bad = ("ann", ("lam", "n", ("natrec", motive, "refl", ("lam", "k", ("lam", "ih", V("ih"))), V("n"))), plus_zero[2])
try:
    infer(ctx, bad)
except TypeErr as e:
    print("✗ the version without congruence is rejected:", e)
```

**Check.** The checker accepts the proof, and instantiating the theorem at $3$ gives a proof of $3 + 0 = 3$, which
normalises to $3 = 3$. The broken version, which offers $\mathit{ih} : \mathit{plus}\ k\ 0 = k$ where
$\mathsf{succ}\,(\mathit{plus}\ k\ 0) = \mathsf{succ}\ k$ is needed, is rejected with the two types it could not
equate. The proof term **is** a recursive program: run on a number, $\mathsf{natrec}$ unfolds the step that many
times, exactly as an inductive proof "unfolds" for a particular $n$.
:::

## Dependent types in a real proof assistant

Lean (like Agda, Coq and Idris) adds **inductive families**: data types indexed by values. Here is the
length-indexed vector, with the head function from the opening and a length-respecting append:

```lean
inductive Vec (α : Type) : Nat → Type where
  | nil : Vec α 0
  | cons {n : Nat} : α → Vec α n → Vec α (n + 1)

def Vec.head {α : Type} {n : Nat} : Vec α (n + 1) → α
  | .cons x _ => x                     -- no case for nil: its length 0 can never equal n + 1

def Vec.append {α : Type} {m n : Nat} : Vec α m → Vec α n → Vec α (n + m)
  | .nil, ys => ys                     -- needs Vec α n = Vec α (n + 0): true by computation
  | .cons x xs, ys => .cons x (Vec.append xs ys)

theorem zero_add' : ∀ n : Nat, 0 + n = n
  | 0 => rfl
  | n + 1 => congrArg Nat.succ (zero_add' n)

example : ∃ n : Nat, n + n = 4 := ⟨2, rfl⟩
```

Two details connect directly to the Python checker:

* `Vec.head` has one case. Lean's pattern compiler checks the `nil` case is impossible by **unifying the indices**
  $0$ and $n + 1$, which fails because $0$ and $\mathsf{succ}$ are different constructors.
* `zero_add'` is the mirror image of our `plus_zero`: a structurally recursive function that **is** the induction,
  with `congrArg Nat.succ` playing the role of our `subst`-based congruence. The existential is a pair of a witness
  and a proof, exactly a $\Sigma$.

:::example Why append's type is n + m and not m + n
**Problem.** Explain why each case of `Vec.append` type-checks against the result type `Vec α (n + m)`, and what goes
wrong if the result type is written `Vec α (m + n)`. Lean's `Nat.add` is defined by recursion on its **second**
argument: $a + 0 = a$ and $a + (b + 1) = (a + b) + 1$.

**Plan.** In each case of a dependent pattern match, the patterns refine the indices. Substitute them into the
result type, normalise with the defining equations of `+` (conversion), and compare with the type of the right-hand
side.

**Solution.**

1. `nil` case: the first vector is `nil`, so $m = 0$. The goal becomes `Vec α (n + 0)`. By the first equation,
   $n + 0$ computes to $n$, so the goal is definitionally `Vec α n`, and `ys : Vec α n` fits by T-Conv.
2. `cons` case: the first vector is `cons x xs` with `xs : Vec α k`, so $m = k + 1$. The goal is `Vec α (n + (k + 1))`,
   which computes to `Vec α ((n + k) + 1)`. The recursive call gives `Vec.append xs ys : Vec α (n + k)`, and `cons`
   adds one: `Vec α ((n + k) + 1)`. Definitionally equal again.
3. With `Vec α (m + n)` instead, the `nil` case needs `Vec α n` to match `Vec α (0 + n)`. But $0 + n$ is stuck: the
   recursion is on the second argument, a variable. The equation $0 + n = n$ is true but only **propositionally**, by
   induction (`zero_add'` above). Lean rejects the definition unless you rewrite with that lemma, and the `cons` case
   needs $(k + 1) + n = (k + n) + 1$, another lemma.

**Check.** This is exactly the Python checker's behaviour with the roles of the arguments swapped: our `plus`
recurses on the first argument, so `plus 0 n` computes and `plus n 0` is stuck, and $\mathsf{refl}$ succeeded for
`zero_plus` but failed for `plus_zero_by_refl`. Choosing indices that compute is a real design skill in dependently
typed programming; the alternative is to transport values along propositional equalities, which works but clutters
programs with proofs.
:::

Large proofs are written with **tactics** (theory-481 lesson 6), which build terms like ours behind the scenes. The
kernel then checks the final term with a checker much like the one above: small, trusted, and independent of the
tactics that found the proof. This is the **de Bruijn criterion**: trust only a small checker of proof objects.

## Beyond intuitionistic logic

Curry-Howard is not one correspondence but a pattern, and each logic has its programming language.

**Linear logic** (Jean-Yves Girard, 1987) treats hypotheses as **resources** that must be used exactly once: no
weakening (discarding) and no contraction (duplicating). Its programming counterpart is **linear types**, where a
variable of linear type must be used exactly once. The typing rules split the context between subterms, so nothing is
shared:

$$
\frac{\Gamma, x{:}A \vdash t : B}{\Gamma \vdash \lambda x.\, t : A \multimap B}
\qquad
\frac{\Gamma_1 \vdash t_1 : A \multimap B \quad \Gamma_2 \vdash t_2 : A}{\Gamma_1, \Gamma_2 \vdash t_1\ t_2 : B}
\qquad
\frac{}{x{:}A \vdash x : A}
$$

The variable rule has a context with **only** $x$: everything else in the context must have been consumed elsewhere.
Linearity tracks resources that must not be duplicated or leaked: memory that must be freed once, file handles,
channels, quantum states (which cannot be copied). Rust's ownership is **affine** typing (use at most once: weakening
allowed, contraction forbidden), which is why moving a `String` makes the old variable unusable; Linear Haskell and
Idris 2's quantities make the discipline explicit. Exercises 2 and 3 build a linear checker.

**Classical logic** corresponds to **control operators**. Timothy Griffin observed in 1990 that `call/cc`, Scheme's
operator for capturing the current continuation, has the type of **Peirce's law**, $((A \to B) \to A) \to A$, which is
classically valid but not intuitionistically provable. A classical proof is a program that may jump. Other pairings
include modal logic with staged computation, and the **univalent foundations** of homotopy type theory, which read the
identity type $a = b$ as a space of paths.

:::warning Common mistakes
1. **Confusing definitional and propositional equality.** $\mathsf{refl}$ proves only equations that hold by
   computation. If $\mathsf{refl}$ fails on a true equation, you need induction or a lemma, not a better checker.
2. **Forgetting which argument recursion is on.** Whether $n + 0$ or $0 + n$ computes depends on the definition of
   $+$. Proof assistants' standard libraries document this, and good index choices (`Vec α (n + m)`) save rewrites.
3. **Writing $\mathsf{Type} : \mathsf{Type}$.** It makes the logic inconsistent (Girard's paradox). Use a universe hierarchy.
4. **Allowing general recursion in proofs.** A non-terminating "proof" proves $\bot$. Total languages check
   termination; partial features (like Lean's `partial def`) are kept out of the logic.
5. **Reading $\Sigma$ as "or".** $\Sigma(x{:}A).\, B$ is "there exists $x$ with $B$"; a disjoint union $A + B$ is the
   special case $\Sigma(b{:}\mathsf{Bool}).\, \mathsf{if}\ b\ \mathsf{then}\ A\ \mathsf{else}\ B$.
:::

:::quiz Quick check
- q: "Under Curry-Howard, what does a term of type $\\Pi(n{:}\\mathsf{Nat}).\\, \\mathsf{Eq}\\ \\mathsf{Nat}\\ (n + 0)\\ n$ represent?"
  options: ["A proof that some $n$ satisfies $n + 0 = n$", "A proof that every $n$ satisfies $n + 0 = n$", "A function that computes $n + 0$", "A type that is inhabited only when $n = 0$"]
  answer: B
  solution: |
    1. A $\Pi$ type is a dependent function type; read logically it is a universal quantifier.
    2. A term of it maps every $n$ to a proof of $n + 0 = n$: a proof of $\forall n.\, n + 0 = n$, **B**.
    3. A would be a $\Sigma$ type (a witness and a proof). C ignores the result type, which is an equation, not a number. D confuses the quantified variable with a fixed value.
- q: "With `plus` defined by recursion on its first argument, which equations are provable by `refl` alone, for a variable $n$? Select all that apply."
  type: multi
  options: ["$\\mathit{plus}\\ 0\\ n = n$", "$\\mathit{plus}\\ n\\ 0 = n$", "$\\mathit{plus}\\ 2\\ 2 = 4$", "$\\mathit{plus}\\ (\\mathsf{succ}\\ n)\\ 0 = \\mathsf{succ}\\,(\\mathit{plus}\\ n\\ 0)$"]
  answer: [A, C, D]
  solution: |
    1. A: recursion on the first argument, which is the constructor $0$, so the left side computes to $n$. `refl` works.
    2. B: the first argument is the variable $n$, so the recursor is stuck; the two sides have different normal forms. It needs induction.
    3. C: closed arithmetic computes completely, to $4$. `refl` works.
    4. D: the first argument is $\mathsf{succ}\ n$, a constructor, so one unfolding gives exactly the right side. `refl` works.
- q: "Why must a dependently typed language used as a logic reject non-terminating definitions?"
  options: ["Because non-terminating programs are slow", "Because a looping term could inhabit any type, including the empty type, proving false; and conversion checking could loop", "Because Π types cannot express loops", "Because Church encodings require termination"]
  answer: B
  solution: |
    1. A definition like $\mathit{loop} : \bot,\ \mathit{loop} = \mathit{loop}$ would type-check by its own type, giving a "proof" of falsehood.
    2. Also, type checking evaluates terms (the conversion rule), so a looping term inside a type could make the checker loop.
    3. Both are reasons for **B**. A is about efficiency, not soundness. C is false (recursion is expressible). D is unrelated.
- q: "Which typing discipline does Rust's ownership system most closely match?"
  options: ["Linear: every value used exactly once", "Affine: every value used at most once", "Relevant: every value used at least once", "Unrestricted: values may be used any number of times"]
  answer: B
  solution: |
    1. A moved value cannot be used again (no contraction), but a value may be dropped without being used (weakening is allowed).
    2. "At most once" is **affine**: **B**.
    3. A would forbid simply dropping a value. C forbids discarding but allows copying, the opposite of Rust's moves. D ignores moves altogether (it describes `Copy` types only).
:::

## Exercises

:::exercise [easy] Reading types as propositions
For each type, state the proposition it expresses, say whether it is provable in the intuitionistic type theory of
this lesson, and if so give a proof term. $\bot$ is the empty type, and $\lnot X$ abbreviates $X \to \bot$.

1. $\Pi(A\ B : \mathsf{Type}).\, A \to B \to A$
2. $\Pi(A\ B : \mathsf{Type}).\, (A \to B) \to \lnot B \to \lnot A$
3. $\Pi(A : \mathsf{Type}).\, \lnot\lnot A \to A$
4. $\Pi(P : \mathsf{Nat} \to \mathsf{Type}).\, (\Pi(n{:}\mathsf{Nat}).\, P\ n) \to P\ 3$
5. $\Sigma(n : \mathsf{Nat}).\, \mathsf{Eq}\ \mathsf{Nat}\ (n + n)\ 6$
6. $\Pi(A : \mathsf{Type})\,(P : A \to \mathsf{Type}).\, (\Sigma(x{:}A).\, P\ x) \to \lnot (\Pi(x{:}A).\, \lnot P\ x)$

:::solution
1. "If $A$, then ($B$ implies $A$)." Provable: $\lambda A\, B\, a\, b.\ a$.
2. **Contraposition**: if $A$ implies $B$, then not-$B$ implies not-$A$. Provable: $\lambda A\, B\, f\, nb\, a.\ nb\,(f\, a)$.
   Given a proof $a$ of $A$, $f\,a$ proves $B$, and $nb$ turns that into $\bot$.
3. **Double-negation elimination**. Not provable intuitionistically: it is equivalent to excluded middle, and there is
   no program that, from a function refuting $\lnot A$, extracts an actual $A$ for arbitrary $A$. It is classically
   true, and corresponds to a control operator (Griffin).
4. "If $P$ holds for every $n$, it holds for $3$." Provable: $\lambda P\, h.\ h\ 3$. Universal instantiation is
   function application.
5. "There is an $n$ with $n + n = 6$." Provable: $(3, \mathsf{refl})$, since $3 + 3$ computes to $6$. An existential
   proof is a witness with evidence.
6. "If some $x$ has property $P$, then it is not the case that every $x$ fails $P$." Provable:
   $\lambda A\, P\, w\, h.\ h\ (\mathsf{fst}\ w)\ (\mathsf{snd}\ w)$. The converse,
   $\lnot(\Pi x.\, \lnot P\ x) \to \Sigma x.\, P\ x$, is classical and not provable: refuting a universal statement does
   not produce a witness.

Items 3 and the converse of 6 mark the line between intuitionistic and classical logic. Proof assistants let you add
classical axioms (Lean's `Classical.em`), and `#print axioms` reports which theorems depend on them.
:::
:::

:::exercise [easy] Counting uses
A term is **linear** when every bound variable is used exactly once in its scope (and it has no free variables).
Write `count(t, x)`, the number of free occurrences of `x` in `t`, and `is_linear(t)`, for terms `("var", x)`,
`("lam", x, A, body)`, `("app", f, a)`, `("pair", a, b)` and `("letpair", x, y, p, body)`, which binds `x` and `y` in
`body` to the components of the pair `p`. Assume all bound names are distinct.

```python starter
def count(t, x):
    pass

def is_linear(t):
    pass
```

```python tests
V = lambda x: ("var", x)
I = ("lam", "x", "A", V("x"))
K = ("lam", "x", "A", ("lam", "y", "B", V("x")))
dup = ("lam", "x", "A", ("pair", V("x"), V("x")))
swap = ("lam", "p", ("*", "A", "B"), ("letpair", "a", "b", V("p"), ("pair", V("b"), V("a"))))
twice = ("lam", "f", "F", ("lam", "x", "A", ("app", V("f"), ("app", V("f"), V("x")))))
assert count(("pair", V("x"), ("app", V("x"), V("y"))), "x") == 2
assert count(("lam", "x", "A", V("x")), "x") == 0, "x is bound inside, not free"
assert is_linear(I) and is_linear(swap)
assert not is_linear(K), "y is discarded"
assert not is_linear(dup), "x is duplicated"
assert not is_linear(twice), "f is used twice"
assert is_linear(("lam", "f", "F", ("lam", "x", "A", ("app", V("f"), V("x")))))
assert not is_linear(V("z")), "free variables are not allowed"
```

:::solution
```python
def count(t, x):
    match t:
        case ("var", y):
            return 1 if y == x else 0
        case ("lam", y, _, b):
            return 0 if y == x else count(b, x)
        case ("app", f, a) | ("pair", f, a):
            return count(f, x) + count(a, x)
        case ("letpair", y, z, p, b):
            return count(p, x) + (0 if x in (y, z) else count(b, x))

def free(t):
    match t:
        case ("var", y): return {y}
        case ("lam", y, _, b): return free(b) - {y}
        case ("app", f, a) | ("pair", f, a): return free(f) | free(a)
        case ("letpair", y, z, p, b): return free(p) | (free(b) - {y, z})

def is_linear(t):
    def ok(u):
        match u:
            case ("var", _):
                return True
            case ("lam", y, _, b):
                return count(b, y) == 1 and ok(b)
            case ("app", f, a) | ("pair", f, a):
                return ok(f) and ok(a)
            case ("letpair", y, z, p, b):
                return count(b, y) == 1 and count(b, z) == 1 and ok(p) and ok(b)
    return not free(t) and ok(t)
```
Each binder checks that its variable occurs exactly once in its scope: zero would be **weakening** (as in $K$) and two
would be **contraction** (as in `dup` and `twice`). Note that `twice`, the Church numeral 2, is not linear: iterating
a function needs to copy it. In linear logic, copying is allowed only for hypotheses marked with the "of course"
modality $!A$, which Rust approximates with the `Copy` and `Clone` traits.
:::
:::

:::exercise [medium] A linear type checker
Write `typeof(ctx, t)` for the linear lambda calculus with the term forms of the previous exercise. Types are base
strings, `("-o", A, B)` for $A \multimap B$ and `("*", A, B)` for $A \otimes B$. Return `(type, used)`, where `used` is
the set of context variables the term consumes. Raise `TypeError` when a variable would be used twice (two subterms
share a used variable), when a bound variable is not used, or for ordinary type errors.

```python starter
def typeof(ctx, t):
    pass
```

```python tests
V = lambda x: ("var", x)
def ty(t): return typeof({}, t)[0]
assert ty(("lam", "x", "A", V("x"))) == ("-o", "A", "A")
swap = ("lam", "p", ("*", "A", "B"), ("letpair", "a", "b", V("p"), ("pair", V("b"), V("a"))))
assert ty(swap) == ("-o", ("*", "A", "B"), ("*", "B", "A"))
apply_ = ("lam", "f", ("-o", "A", "B"), ("lam", "x", "A", ("app", V("f"), V("x"))))
assert ty(apply_) == ("-o", ("-o", "A", "B"), ("-o", "A", "B"))
curry = ("lam", "f", ("-o", ("*", "A", "B"), "C"), ("lam", "a", "A", ("lam", "b", "B", ("app", V("f"), ("pair", V("a"), V("b"))))))
assert ty(curry) == ("-o", ("-o", ("*", "A", "B"), "C"), ("-o", "A", ("-o", "B", "C")))
assert typeof({"z": "A"}, V("z")) == ("A", {"z"})
for bad in [("lam", "x", "A", ("lam", "y", "B", V("x"))),
            ("lam", "x", "A", ("pair", V("x"), V("x"))),
            ("lam", "f", ("-o", "A", "A"), ("lam", "x", "A", ("app", V("f"), ("app", V("f"), V("x"))))),
            ("lam", "p", ("*", "A", "B"), ("letpair", "a", "b", V("p"), V("a"))),
            ("lam", "x", "A", ("app", V("x"), V("x")))]:
    try:
        typeof({}, bad)
        assert False, f"{bad} should be rejected"
    except TypeError:
        pass
```

:::hint
A variable uses `{x}`. For an application or a pair, type both parts and reject if their `used` sets intersect; the
result uses their union. A `lam` must find its variable in the body's `used` set, and removes it. A `letpair` types
the pair, then the body with both new variables; both must be used, and the body's remaining uses must not overlap
the pair's.
:::

:::solution
```python
def typeof(ctx, t):
    match t:
        case ("var", x):
            if x not in ctx:
                raise TypeError(f"unbound variable {x}")
            return ctx[x], {x}
        case ("lam", x, A, b):
            B, used = typeof({**ctx, x: A}, b)
            if x not in used:
                raise TypeError(f"{x} is never used (no weakening)")
            return ("-o", A, B), used - {x}
        case ("app", f, a):
            (F, u1), (A, u2) = typeof(ctx, f), typeof(ctx, a)
            if u1 & u2:
                raise TypeError(f"{sorted(u1 & u2)} used twice (no contraction)")
            if not (isinstance(F, tuple) and F[0] == "-o" and F[1] == A):
                raise TypeError("bad application")
            return F[2], u1 | u2
        case ("pair", a, b):
            (A, u1), (B, u2) = typeof(ctx, a), typeof(ctx, b)
            if u1 & u2:
                raise TypeError(f"{sorted(u1 & u2)} used twice (no contraction)")
            return ("*", A, B), u1 | u2
        case ("letpair", x, y, p, b):
            P, u1 = typeof(ctx, p)
            if not (isinstance(P, tuple) and P[0] == "*"):
                raise TypeError("letpair needs a pair")
            B, u2 = typeof({**ctx, x: P[1], y: P[2]}, b)
            for v in (x, y):
                if v not in u2:
                    raise TypeError(f"{v} is never used (no weakening)")
            u2 = u2 - {x, y}
            if u1 & u2:
                raise TypeError(f"{sorted(u1 & u2)} used twice (no contraction)")
            return B, u1 | u2
    raise TypeError(f"not a term: {t}")
```
Rather than guessing how to split $\Gamma$ into $\Gamma_1, \Gamma_2$ for the application rule, which would be an
exponential search, the checker computes what each subterm **actually** uses and checks the parts are disjoint. This
"input/output context" technique is how practical linear checkers (and Rust's borrow checker, in a much richer form)
avoid guessing. `curry` shows that linear logic still proves $(A \otimes B \multimap C) \multimap A \multimap B \multimap C$:
resources are moved, never copied.
:::
:::

:::exercise [medium] Vectors in Lean
Using the lesson's `Vec`, write in Lean 4: `Vec.map`, which applies a function to every element and keeps the length;
`Vec.zip : Vec α n → Vec β n → Vec (α × β) n`, which can only be called on vectors of equal length; `Vec.toList`; and
prove `(Vec.toList v).length = n`. Explain why `zip` needs no case for vectors of different lengths.

:::hint
Each function has one case per constructor. In `zip`, match on both vectors at once; Lean rules out the mixed cases
because their indices cannot unify. For the theorem, use `induction v` and `simp` with the definition of `toList` and
the induction hypothesis.
:::

:::solution
```lean
def Vec.map {α β : Type} {n : Nat} (f : α → β) : Vec α n → Vec β n
  | .nil => .nil
  | .cons x xs => .cons (f x) (Vec.map f xs)

def Vec.zip {α β : Type} {n : Nat} : Vec α n → Vec β n → Vec (α × β) n
  | .nil, .nil => .nil
  | .cons x xs, .cons y ys => .cons (x, y) (Vec.zip xs ys)

def Vec.toList {α : Type} {n : Nat} : Vec α n → List α
  | .nil => []
  | .cons x xs => x :: Vec.toList xs

theorem Vec.length_toList {α : Type} {n : Nat} (v : Vec α n) : (Vec.toList v).length = n := by
  induction v with
  | nil => rfl
  | cons x xs ih => simp [Vec.toList, ih]
```
Both arguments of `zip` have the **same** index `n`. If the first is `nil`, then `n = 0`, so the second, of type
`Vec β 0`, can only be `nil`: a `cons` would need `0 = m + 1`, which unification refutes. The mixed cases are not
merely unhandled; they are **uninhabited**, and the type checker knows it. In an ordinary language, `zip` must either
truncate silently or throw. The `length_toList` theorem connects the indexed type to the unindexed list: in the `cons`
case the goal `(x :: toList xs).length = n + 1` simplifies, with the induction hypothesis, to `n + 1 = n + 1`. (This
code was written for Lean 4 and its core library; check it in a current Lean installation, since tactic behaviour
can change between versions.)
:::
:::

:::exercise [hard] Equality lemmas and plus_succ
In the lesson's checker, prove three general lemmas about equality and one about addition. Each must be an annotated
term `("ann", t, T)` with exactly the type given.

1. `sym`: $\Pi(A{:}\mathsf{Type}_0)\,(a\ b : A).\ \mathsf{Eq}\ A\ a\ b \to \mathsf{Eq}\ A\ b\ a$
2. `trans`: $\Pi(A{:}\mathsf{Type}_0)\,(a\ b\ c : A).\ \mathsf{Eq}\ A\ a\ b \to \mathsf{Eq}\ A\ b\ c \to \mathsf{Eq}\ A\ a\ c$
3. `cong`: $\Pi(f : \mathsf{Nat} \to \mathsf{Nat})\,(a\ b : \mathsf{Nat}).\ \mathsf{Eq}\ \mathsf{Nat}\ a\ b \to \mathsf{Eq}\ \mathsf{Nat}\ (f\ a)\ (f\ b)$
4. `plus_succ`: $\Pi(m\ n : \mathsf{Nat}).\ \mathsf{Eq}\ \mathsf{Nat}\ (\mathit{plus}\ m\ (\mathsf{succ}\ n))\ (\mathsf{succ}\,(\mathit{plus}\ m\ n))$

```python starter
# A small dependently typed language, checked by normalisation by evaluation.
# Terms: ("var", x) | ("U", i) | ("Pi", x, A, B) | ("lam", x, body) | ("app", f, a) | ("ann", t, T)
#        | "Nat" | "zero" | ("succ", t) | ("natrec", P, z, s, n)
#        | ("Eq", A, a, b) | "refl" | ("subst", P, e, p)
# Values: Python tuples; binders hold Python functions (closures) from values to values.
class TypeErr(Exception): pass

def evaluate(t, env):
    match t:
        case ("var", x): return env[x]
        case ("U", i): return ("VU", i)
        case ("Pi", x, A, B): return ("VPi", x, evaluate(A, env), lambda v: evaluate(B, {**env, x: v}))
        case ("lam", x, b): return ("VLam", x, lambda v: evaluate(b, {**env, x: v}))
        case ("app", f, a): return apply(evaluate(f, env), evaluate(a, env))
        case ("ann", u, _): return evaluate(u, env)
        case "Nat": return ("VNat",)
        case "zero": return ("VZero",)
        case ("succ", n): return ("VSucc", evaluate(n, env))
        case ("natrec", P, z, s, n):
            return natrec(evaluate(P, env), evaluate(z, env), evaluate(s, env), evaluate(n, env))
        case ("Eq", A, a, b): return ("VEq", evaluate(A, env), evaluate(a, env), evaluate(b, env))
        case "refl": return ("VRefl",)
        case ("subst", P, e, p):
            ev = evaluate(e, env)
            return evaluate(p, env) if ev == ("VRefl",) else ("VNe", ("subst", evaluate(P, env), ev[1], evaluate(p, env)))
    raise TypeErr(f"cannot evaluate {t}")

def apply(f, a):
    if f[0] == "VLam": return f[2](a)
    return ("VNe", ("app", f[1], a))                         # f is neutral: a stuck application

def natrec(P, z, s, n):
    if n[0] == "VZero": return z
    if n[0] == "VSucc": return apply(apply(s, n[1]), natrec(P, z, s, n[1]))
    return ("VNe", ("natrec", P, z, s, n[1]))                # stuck on a variable

def fresh(lvl): return ("VNe", ("var", lvl))

def quote(v, lvl):
    """Read a value back as a normal-form term; bound variables are named by their level."""
    match v:
        case ("VU", i): return ("U", i)
        case ("VPi", x, A, B): return ("Pi", f"#{lvl}", quote(A, lvl), quote(B(fresh(lvl)), lvl + 1))
        case ("VLam", x, b): return ("lam", f"#{lvl}", quote(b(fresh(lvl)), lvl + 1))
        case ("VNat",): return "Nat"
        case ("VZero",): return "zero"
        case ("VSucc", n): return ("succ", quote(n, lvl))
        case ("VEq", A, a, b): return ("Eq", quote(A, lvl), quote(a, lvl), quote(b, lvl))
        case ("VRefl",): return "refl"
        case ("VNe", ne): return quote_ne(ne, lvl)

def quote_ne(ne, lvl):
    match ne:
        case ("var", k): return ("var", f"#{k}")
        case ("app", f, a): return ("app", quote_ne(f, lvl), quote(a, lvl))
        case ("natrec", P, z, s, n): return ("natrec", quote(P, lvl), quote(z, lvl), quote(s, lvl), quote_ne(n, lvl))
        case ("subst", P, e, p): return ("subst", quote(P, lvl), quote_ne(e, lvl), quote(p, lvl))

def conv(u, v, lvl):
    """Definitional equality: do the two values have the same normal form?"""
    return quote(u, lvl) == quote(v, lvl)

class Ctx:
    def __init__(self, env=None, types=None, lvl=0):
        self.env, self.types, self.lvl = env or {}, types or {}, lvl
    def bind(self, x, A):                                    # a new variable of type A
        return Ctx({**self.env, x: fresh(self.lvl)}, {**self.types, x: A}, self.lvl + 1)
    def define(self, x, t):                                  # a named definition x := t
        T = infer(self, t)
        return Ctx({**self.env, x: evaluate(t, self.env)}, {**self.types, x: T}, self.lvl)

def infer(ctx, t):
    match t:
        case ("var", x):
            if x not in ctx.types: raise TypeErr(f"unbound variable {x}")
            return ctx.types[x]
        case ("U", i): return ("VU", i + 1)
        case ("Pi", x, A, B):
            i = universe(ctx, A)
            j = universe(ctx.bind(x, evaluate(A, ctx.env)), B)
            return ("VU", max(i, j))
        case ("app", f, a):
            F = infer(ctx, f)
            if F[0] != "VPi": raise TypeErr(f"applying a non-function {show(quote(F, ctx.lvl))}")
            check(ctx, a, F[2])
            return F[3](evaluate(a, ctx.env))                # the result type depends on the argument!
        case ("ann", u, T):
            universe(ctx, T)
            Tv = evaluate(T, ctx.env)
            check(ctx, u, Tv)
            return Tv
        case "Nat": return ("VU", 0)
        case "zero": return ("VNat",)
        case ("succ", n):
            check(ctx, n, ("VNat",)); return ("VNat",)
        case ("natrec", P, z, s, n):                         # induction on natural numbers
            check(ctx, P, ("VPi", "_", ("VNat",), lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, z, apply(Pv, ("VZero",)))
            check(ctx, s, ("VPi", "k", ("VNat",), lambda k: ("VPi", "ih", apply(Pv, k), lambda _: apply(Pv, ("VSucc", k)))))
            check(ctx, n, ("VNat",))
            return apply(Pv, evaluate(n, ctx.env))
        case ("Eq", A, a, b):
            i = universe(ctx, A)
            Av = evaluate(A, ctx.env)
            check(ctx, a, Av); check(ctx, b, Av)
            return ("VU", i)
        case ("subst", P, e, p):                             # from a = b and P a, conclude P b
            E = infer(ctx, e)
            if E[0] != "VEq": raise TypeErr("subst needs a proof of an equation")
            _, A, a, b = E
            check(ctx, P, ("VPi", "_", A, lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, p, apply(Pv, a))
            return apply(Pv, b)
    raise TypeErr(f"cannot infer a type for {show(t)}; add an annotation")

def check(ctx, t, A):
    match t:
        case ("lam", x, b):
            if A[0] != "VPi": raise TypeErr(f"a λ cannot have type {show(quote(A, ctx.lvl))}")
            check(ctx.bind(x, A[2]), b, A[3](fresh(ctx.lvl)))
        case "refl":
            if A[0] != "VEq": raise TypeErr(f"refl cannot have type {show(quote(A, ctx.lvl))}")
            if not conv(A[2], A[3], ctx.lvl):
                raise TypeErr(f"refl: {show(quote(A[2], ctx.lvl))} and {show(quote(A[3], ctx.lvl))} are not definitionally equal")
        case _:
            B = infer(ctx, t)
            if not conv(A, B, ctx.lvl) and not (A[0] == B[0] == "VU" and B[1] <= A[1]):
                raise TypeErr(f"expected {show(quote(A, ctx.lvl))}, found {show(quote(B, ctx.lvl))}")

def universe(ctx, T):
    U = infer(ctx, T)
    if U[0] != "VU": raise TypeErr(f"{show(T)} is not a type")
    return U[1]

def show(t):
    match t:
        case "zero": return "0"
        case str(): return t
        case ("var", x): return x
        case ("U", i): return f"Type{i}"
        case ("Pi", "_", A, B): return (f"({show(A)})" if A[0:1] == ("Pi",) else show(A)) + f" → {show(B)}"
        case ("Pi", x, A, B): return f"Π({x} : {show(A)}). {show(B)}"
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a): return f"{show(f)} ({show(a)})"
        case ("ann", u, T): return f"({show(u)} : {show(T)})"
        case ("succ", n):
            k = 1
            while isinstance(n, tuple) and n[0] == "succ": n, k = n[1], k + 1
            return str(k) if n == "zero" else "succ (" * k + show(n) + ")" * k
        case ("natrec", P, z, s, n): return f"natrec ({show(P)}) ({show(z)}) ({show(s)}) ({show(n)})"
        case ("Eq", A, a, b): return f"{show(a)} = {show(b)}"
        case ("subst", P, e, p): return f"subst ({show(P)}) ({show(e)}) ({show(p)})"
V = lambda x: ("var", x)
def app(f, *xs):
    for x in xs: f = ("app", f, x)
    return f
def arrow(A, B): return ("Pi", "_", A, B)
plus = ("ann", ("lam", "m", ("lam", "n",
            ("natrec", ("lam", "_", "Nat"), V("n"), ("lam", "k", ("lam", "r", ("succ", V("r")))), V("m")))),
        arrow("Nat", arrow("Nat", "Nat")))
def Eq(A, a, b): return ("Eq", A, a, b)

SYM_T = ("Pi", "A", ("U", 0), ("Pi", "a", V("A"), ("Pi", "b", V("A"), arrow(Eq(V("A"), V("a"), V("b")), Eq(V("A"), V("b"), V("a"))))))
TRANS_T = ("Pi", "A", ("U", 0), ("Pi", "a", V("A"), ("Pi", "b", V("A"), ("Pi", "c", V("A"),
            arrow(Eq(V("A"), V("a"), V("b")), arrow(Eq(V("A"), V("b"), V("c")), Eq(V("A"), V("a"), V("c"))))))))
CONG_T = ("Pi", "f", arrow("Nat", "Nat"), ("Pi", "a", "Nat", ("Pi", "b", "Nat",
            arrow(Eq("Nat", V("a"), V("b")), Eq("Nat", ("app", V("f"), V("a")), ("app", V("f"), V("b")))))))
PLUS_SUCC_T = ("Pi", "m", "Nat", ("Pi", "n", "Nat",
            Eq("Nat", app(plus, V("m"), ("succ", V("n"))), ("succ", app(plus, V("m"), V("n"))))))

sym = None        # ("ann", ..., SYM_T)
trans = None      # ("ann", ..., TRANS_T)
cong = None       # ("ann", ..., CONG_T)
plus_succ = None  # ("ann", ..., PLUS_SUCC_T)
```

```python tests
for name, term, T in [("sym", sym, SYM_T), ("trans", trans, TRANS_T), ("cong", cong, CONG_T),
                      ("plus_succ", plus_succ, PLUS_SUCC_T)]:
    assert term is not None and term[0] == "ann" and term[2] == T, f"{name} must be annotated with exactly its type"
    infer(Ctx(), term)
inst = app(plus_succ, ("succ", "zero"), ("succ", ("succ", "zero")))
assert show(quote(infer(Ctx(), inst), 0)) == "4 = 4"
```

:::hint
Everything comes from `subst P e p`: from `e : a = b` and `p : P a`, it gives `P b`. For `sym`, choose
`P = λy. Eq A y a`; then `P a` is proved by `refl`, and `P b` is the goal. For `trans`, substitute along the second
equation into the first: `P = λy. Eq A a y`. For `cong`, `P = λy. Eq Nat (f a) (f y)`. For `plus_succ`, do induction on
`m` with `natrec`, as in the worked example; the step needs congruence under `succ`.
:::

:::solution
```python
# A small dependently typed language, checked by normalisation by evaluation.
# Terms: ("var", x) | ("U", i) | ("Pi", x, A, B) | ("lam", x, body) | ("app", f, a) | ("ann", t, T)
#        | "Nat" | "zero" | ("succ", t) | ("natrec", P, z, s, n)
#        | ("Eq", A, a, b) | "refl" | ("subst", P, e, p)
# Values: Python tuples; binders hold Python functions (closures) from values to values.
class TypeErr(Exception): pass

def evaluate(t, env):
    match t:
        case ("var", x): return env[x]
        case ("U", i): return ("VU", i)
        case ("Pi", x, A, B): return ("VPi", x, evaluate(A, env), lambda v: evaluate(B, {**env, x: v}))
        case ("lam", x, b): return ("VLam", x, lambda v: evaluate(b, {**env, x: v}))
        case ("app", f, a): return apply(evaluate(f, env), evaluate(a, env))
        case ("ann", u, _): return evaluate(u, env)
        case "Nat": return ("VNat",)
        case "zero": return ("VZero",)
        case ("succ", n): return ("VSucc", evaluate(n, env))
        case ("natrec", P, z, s, n):
            return natrec(evaluate(P, env), evaluate(z, env), evaluate(s, env), evaluate(n, env))
        case ("Eq", A, a, b): return ("VEq", evaluate(A, env), evaluate(a, env), evaluate(b, env))
        case "refl": return ("VRefl",)
        case ("subst", P, e, p):
            ev = evaluate(e, env)
            return evaluate(p, env) if ev == ("VRefl",) else ("VNe", ("subst", evaluate(P, env), ev[1], evaluate(p, env)))
    raise TypeErr(f"cannot evaluate {t}")

def apply(f, a):
    if f[0] == "VLam": return f[2](a)
    return ("VNe", ("app", f[1], a))                         # f is neutral: a stuck application

def natrec(P, z, s, n):
    if n[0] == "VZero": return z
    if n[0] == "VSucc": return apply(apply(s, n[1]), natrec(P, z, s, n[1]))
    return ("VNe", ("natrec", P, z, s, n[1]))                # stuck on a variable

def fresh(lvl): return ("VNe", ("var", lvl))

def quote(v, lvl):
    """Read a value back as a normal-form term; bound variables are named by their level."""
    match v:
        case ("VU", i): return ("U", i)
        case ("VPi", x, A, B): return ("Pi", f"#{lvl}", quote(A, lvl), quote(B(fresh(lvl)), lvl + 1))
        case ("VLam", x, b): return ("lam", f"#{lvl}", quote(b(fresh(lvl)), lvl + 1))
        case ("VNat",): return "Nat"
        case ("VZero",): return "zero"
        case ("VSucc", n): return ("succ", quote(n, lvl))
        case ("VEq", A, a, b): return ("Eq", quote(A, lvl), quote(a, lvl), quote(b, lvl))
        case ("VRefl",): return "refl"
        case ("VNe", ne): return quote_ne(ne, lvl)

def quote_ne(ne, lvl):
    match ne:
        case ("var", k): return ("var", f"#{k}")
        case ("app", f, a): return ("app", quote_ne(f, lvl), quote(a, lvl))
        case ("natrec", P, z, s, n): return ("natrec", quote(P, lvl), quote(z, lvl), quote(s, lvl), quote_ne(n, lvl))
        case ("subst", P, e, p): return ("subst", quote(P, lvl), quote_ne(e, lvl), quote(p, lvl))

def conv(u, v, lvl):
    """Definitional equality: do the two values have the same normal form?"""
    return quote(u, lvl) == quote(v, lvl)

class Ctx:
    def __init__(self, env=None, types=None, lvl=0):
        self.env, self.types, self.lvl = env or {}, types or {}, lvl
    def bind(self, x, A):                                    # a new variable of type A
        return Ctx({**self.env, x: fresh(self.lvl)}, {**self.types, x: A}, self.lvl + 1)
    def define(self, x, t):                                  # a named definition x := t
        T = infer(self, t)
        return Ctx({**self.env, x: evaluate(t, self.env)}, {**self.types, x: T}, self.lvl)

def infer(ctx, t):
    match t:
        case ("var", x):
            if x not in ctx.types: raise TypeErr(f"unbound variable {x}")
            return ctx.types[x]
        case ("U", i): return ("VU", i + 1)
        case ("Pi", x, A, B):
            i = universe(ctx, A)
            j = universe(ctx.bind(x, evaluate(A, ctx.env)), B)
            return ("VU", max(i, j))
        case ("app", f, a):
            F = infer(ctx, f)
            if F[0] != "VPi": raise TypeErr(f"applying a non-function {show(quote(F, ctx.lvl))}")
            check(ctx, a, F[2])
            return F[3](evaluate(a, ctx.env))                # the result type depends on the argument!
        case ("ann", u, T):
            universe(ctx, T)
            Tv = evaluate(T, ctx.env)
            check(ctx, u, Tv)
            return Tv
        case "Nat": return ("VU", 0)
        case "zero": return ("VNat",)
        case ("succ", n):
            check(ctx, n, ("VNat",)); return ("VNat",)
        case ("natrec", P, z, s, n):                         # induction on natural numbers
            check(ctx, P, ("VPi", "_", ("VNat",), lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, z, apply(Pv, ("VZero",)))
            check(ctx, s, ("VPi", "k", ("VNat",), lambda k: ("VPi", "ih", apply(Pv, k), lambda _: apply(Pv, ("VSucc", k)))))
            check(ctx, n, ("VNat",))
            return apply(Pv, evaluate(n, ctx.env))
        case ("Eq", A, a, b):
            i = universe(ctx, A)
            Av = evaluate(A, ctx.env)
            check(ctx, a, Av); check(ctx, b, Av)
            return ("VU", i)
        case ("subst", P, e, p):                             # from a = b and P a, conclude P b
            E = infer(ctx, e)
            if E[0] != "VEq": raise TypeErr("subst needs a proof of an equation")
            _, A, a, b = E
            check(ctx, P, ("VPi", "_", A, lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, p, apply(Pv, a))
            return apply(Pv, b)
    raise TypeErr(f"cannot infer a type for {show(t)}; add an annotation")

def check(ctx, t, A):
    match t:
        case ("lam", x, b):
            if A[0] != "VPi": raise TypeErr(f"a λ cannot have type {show(quote(A, ctx.lvl))}")
            check(ctx.bind(x, A[2]), b, A[3](fresh(ctx.lvl)))
        case "refl":
            if A[0] != "VEq": raise TypeErr(f"refl cannot have type {show(quote(A, ctx.lvl))}")
            if not conv(A[2], A[3], ctx.lvl):
                raise TypeErr(f"refl: {show(quote(A[2], ctx.lvl))} and {show(quote(A[3], ctx.lvl))} are not definitionally equal")
        case _:
            B = infer(ctx, t)
            if not conv(A, B, ctx.lvl) and not (A[0] == B[0] == "VU" and B[1] <= A[1]):
                raise TypeErr(f"expected {show(quote(A, ctx.lvl))}, found {show(quote(B, ctx.lvl))}")

def universe(ctx, T):
    U = infer(ctx, T)
    if U[0] != "VU": raise TypeErr(f"{show(T)} is not a type")
    return U[1]

def show(t):
    match t:
        case "zero": return "0"
        case str(): return t
        case ("var", x): return x
        case ("U", i): return f"Type{i}"
        case ("Pi", "_", A, B): return (f"({show(A)})" if A[0:1] == ("Pi",) else show(A)) + f" → {show(B)}"
        case ("Pi", x, A, B): return f"Π({x} : {show(A)}). {show(B)}"
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a): return f"{show(f)} ({show(a)})"
        case ("ann", u, T): return f"({show(u)} : {show(T)})"
        case ("succ", n):
            k = 1
            while isinstance(n, tuple) and n[0] == "succ": n, k = n[1], k + 1
            return str(k) if n == "zero" else "succ (" * k + show(n) + ")" * k
        case ("natrec", P, z, s, n): return f"natrec ({show(P)}) ({show(z)}) ({show(s)}) ({show(n)})"
        case ("Eq", A, a, b): return f"{show(a)} = {show(b)}"
        case ("subst", P, e, p): return f"subst ({show(P)}) ({show(e)}) ({show(p)})"
V = lambda x: ("var", x)
def app(f, *xs):
    for x in xs: f = ("app", f, x)
    return f
def arrow(A, B): return ("Pi", "_", A, B)
plus = ("ann", ("lam", "m", ("lam", "n",
            ("natrec", ("lam", "_", "Nat"), V("n"), ("lam", "k", ("lam", "r", ("succ", V("r")))), V("m")))),
        arrow("Nat", arrow("Nat", "Nat")))
def Eq(A, a, b): return ("Eq", A, a, b)

SYM_T = ("Pi", "A", ("U", 0), ("Pi", "a", V("A"), ("Pi", "b", V("A"), arrow(Eq(V("A"), V("a"), V("b")), Eq(V("A"), V("b"), V("a"))))))
TRANS_T = ("Pi", "A", ("U", 0), ("Pi", "a", V("A"), ("Pi", "b", V("A"), ("Pi", "c", V("A"),
            arrow(Eq(V("A"), V("a"), V("b")), arrow(Eq(V("A"), V("b"), V("c")), Eq(V("A"), V("a"), V("c"))))))))
CONG_T = ("Pi", "f", arrow("Nat", "Nat"), ("Pi", "a", "Nat", ("Pi", "b", "Nat",
            arrow(Eq("Nat", V("a"), V("b")), Eq("Nat", ("app", V("f"), V("a")), ("app", V("f"), V("b")))))))
PLUS_SUCC_T = ("Pi", "m", "Nat", ("Pi", "n", "Nat",
            Eq("Nat", app(plus, V("m"), ("succ", V("n"))), ("succ", app(plus, V("m"), V("n"))))))

sym = ("ann", ("lam", "A", ("lam", "a", ("lam", "b", ("lam", "e",
          ("subst", ("lam", "y", Eq(V("A"), V("y"), V("a"))), V("e"), "refl"))))), SYM_T)
trans = ("ann", ("lam", "A", ("lam", "a", ("lam", "b", ("lam", "c", ("lam", "e1", ("lam", "e2",
          ("subst", ("lam", "y", Eq(V("A"), V("a"), V("y"))), V("e2"), V("e1")))))))), TRANS_T)
cong = ("ann", ("lam", "f", ("lam", "a", ("lam", "b", ("lam", "e",
          ("subst", ("lam", "y", Eq("Nat", ("app", V("f"), V("a")), ("app", V("f"), V("y")))), V("e"), "refl"))))), CONG_T)
motive = ("lam", "m", Eq("Nat", app(plus, V("m"), ("succ", V("n"))), ("succ", app(plus, V("m"), V("n")))))
step = ("lam", "k", ("lam", "ih",
          ("subst", ("lam", "y", Eq("Nat", ("succ", app(plus, V("k"), ("succ", V("n")))), ("succ", V("y")))),
                    V("ih"), "refl")))
plus_succ = ("ann", ("lam", "m", ("lam", "n", ("natrec", motive, "refl", step, V("m")))), PLUS_SUCC_T)
```
All three equality lemmas are one `subst` with a well-chosen motive: this is the **Leibniz** view of equality,
"$a = b$ means everything true of $a$ is true of $b$". In `trans`, the motive $\lambda y.\, a = y$ is proved at $b$ by
`e1` and transported along `e2` to $c$. For `plus_succ`, the base case $\mathit{plus}\ 0\ (\mathsf{succ}\ n) = \mathsf{succ}\,(\mathit{plus}\ 0\ n)$
computes to $\mathsf{succ}\ n = \mathsf{succ}\ n$, so `refl`. In the step, both sides unfold once:
$\mathsf{succ}\,(\mathit{plus}\ k\ (\mathsf{succ}\ n)) = \mathsf{succ}\,(\mathsf{succ}\,(\mathit{plus}\ k\ n))$, which
is the induction hypothesis under one more `succ`: congruence again, inlined. With `plus_zero` and `plus_succ` you
have everything needed for commutativity, $m + n = n + m$, which is the stretch goal of this module's project in Lean.
:::
:::

:::exercise [hard] Dependent pairs
Extend the checker with $\Sigma$ types: terms `("Sigma", x, A, B)`, `("pair", a, b)`, `("fst", p)` and `("snd", p)`.
You need new cases in `evaluate` (values `("VSigma", x, A, closure)` and `("VPair", a, b)`, and neutral `fst`/`snd`
when the pair is stuck), `quote` and `quote_ne`, `infer` (formation, which lives in a universe like $\Pi$; `fst`; and
`snd`, whose type is $B[x := \mathsf{fst}\ p]$) and `check` (a pair is checked against a $\Sigma$, the second component
against $B$ at the first component's **value**). Then prove that 4 is even in the sense
$\Sigma(n{:}\mathsf{Nat}).\, \mathsf{Eq}\ \mathsf{Nat}\ (\mathit{plus}\ n\ n)\ 4$.

```python starter
# A small dependently typed language, checked by normalisation by evaluation.
# Terms: ("var", x) | ("U", i) | ("Pi", x, A, B) | ("lam", x, body) | ("app", f, a) | ("ann", t, T)
#        | "Nat" | "zero" | ("succ", t) | ("natrec", P, z, s, n)
#        | ("Eq", A, a, b) | "refl" | ("subst", P, e, p)
# Values: Python tuples; binders hold Python functions (closures) from values to values.
class TypeErr(Exception): pass

def evaluate(t, env):
    match t:
        case ("var", x): return env[x]
        case ("U", i): return ("VU", i)
        case ("Pi", x, A, B): return ("VPi", x, evaluate(A, env), lambda v: evaluate(B, {**env, x: v}))
        case ("lam", x, b): return ("VLam", x, lambda v: evaluate(b, {**env, x: v}))
        case ("app", f, a): return apply(evaluate(f, env), evaluate(a, env))
        case ("ann", u, _): return evaluate(u, env)
        case "Nat": return ("VNat",)
        case "zero": return ("VZero",)
        case ("succ", n): return ("VSucc", evaluate(n, env))
        case ("natrec", P, z, s, n):
            return natrec(evaluate(P, env), evaluate(z, env), evaluate(s, env), evaluate(n, env))
        case ("Eq", A, a, b): return ("VEq", evaluate(A, env), evaluate(a, env), evaluate(b, env))
        case "refl": return ("VRefl",)
        case ("subst", P, e, p):
            ev = evaluate(e, env)
            return evaluate(p, env) if ev == ("VRefl",) else ("VNe", ("subst", evaluate(P, env), ev[1], evaluate(p, env)))
    raise TypeErr(f"cannot evaluate {t}")

def apply(f, a):
    if f[0] == "VLam": return f[2](a)
    return ("VNe", ("app", f[1], a))                         # f is neutral: a stuck application

def natrec(P, z, s, n):
    if n[0] == "VZero": return z
    if n[0] == "VSucc": return apply(apply(s, n[1]), natrec(P, z, s, n[1]))
    return ("VNe", ("natrec", P, z, s, n[1]))                # stuck on a variable

def fresh(lvl): return ("VNe", ("var", lvl))

def quote(v, lvl):
    """Read a value back as a normal-form term; bound variables are named by their level."""
    match v:
        case ("VU", i): return ("U", i)
        case ("VPi", x, A, B): return ("Pi", f"#{lvl}", quote(A, lvl), quote(B(fresh(lvl)), lvl + 1))
        case ("VLam", x, b): return ("lam", f"#{lvl}", quote(b(fresh(lvl)), lvl + 1))
        case ("VNat",): return "Nat"
        case ("VZero",): return "zero"
        case ("VSucc", n): return ("succ", quote(n, lvl))
        case ("VEq", A, a, b): return ("Eq", quote(A, lvl), quote(a, lvl), quote(b, lvl))
        case ("VRefl",): return "refl"
        case ("VNe", ne): return quote_ne(ne, lvl)

def quote_ne(ne, lvl):
    match ne:
        case ("var", k): return ("var", f"#{k}")
        case ("app", f, a): return ("app", quote_ne(f, lvl), quote(a, lvl))
        case ("natrec", P, z, s, n): return ("natrec", quote(P, lvl), quote(z, lvl), quote(s, lvl), quote_ne(n, lvl))
        case ("subst", P, e, p): return ("subst", quote(P, lvl), quote_ne(e, lvl), quote(p, lvl))

def conv(u, v, lvl):
    """Definitional equality: do the two values have the same normal form?"""
    return quote(u, lvl) == quote(v, lvl)

class Ctx:
    def __init__(self, env=None, types=None, lvl=0):
        self.env, self.types, self.lvl = env or {}, types or {}, lvl
    def bind(self, x, A):                                    # a new variable of type A
        return Ctx({**self.env, x: fresh(self.lvl)}, {**self.types, x: A}, self.lvl + 1)
    def define(self, x, t):                                  # a named definition x := t
        T = infer(self, t)
        return Ctx({**self.env, x: evaluate(t, self.env)}, {**self.types, x: T}, self.lvl)

def infer(ctx, t):
    match t:
        case ("var", x):
            if x not in ctx.types: raise TypeErr(f"unbound variable {x}")
            return ctx.types[x]
        case ("U", i): return ("VU", i + 1)
        case ("Pi", x, A, B):
            i = universe(ctx, A)
            j = universe(ctx.bind(x, evaluate(A, ctx.env)), B)
            return ("VU", max(i, j))
        case ("app", f, a):
            F = infer(ctx, f)
            if F[0] != "VPi": raise TypeErr(f"applying a non-function {show(quote(F, ctx.lvl))}")
            check(ctx, a, F[2])
            return F[3](evaluate(a, ctx.env))                # the result type depends on the argument!
        case ("ann", u, T):
            universe(ctx, T)
            Tv = evaluate(T, ctx.env)
            check(ctx, u, Tv)
            return Tv
        case "Nat": return ("VU", 0)
        case "zero": return ("VNat",)
        case ("succ", n):
            check(ctx, n, ("VNat",)); return ("VNat",)
        case ("natrec", P, z, s, n):                         # induction on natural numbers
            check(ctx, P, ("VPi", "_", ("VNat",), lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, z, apply(Pv, ("VZero",)))
            check(ctx, s, ("VPi", "k", ("VNat",), lambda k: ("VPi", "ih", apply(Pv, k), lambda _: apply(Pv, ("VSucc", k)))))
            check(ctx, n, ("VNat",))
            return apply(Pv, evaluate(n, ctx.env))
        case ("Eq", A, a, b):
            i = universe(ctx, A)
            Av = evaluate(A, ctx.env)
            check(ctx, a, Av); check(ctx, b, Av)
            return ("VU", i)
        case ("subst", P, e, p):                             # from a = b and P a, conclude P b
            E = infer(ctx, e)
            if E[0] != "VEq": raise TypeErr("subst needs a proof of an equation")
            _, A, a, b = E
            check(ctx, P, ("VPi", "_", A, lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, p, apply(Pv, a))
            return apply(Pv, b)
    raise TypeErr(f"cannot infer a type for {show(t)}; add an annotation")

def check(ctx, t, A):
    match t:
        case ("lam", x, b):
            if A[0] != "VPi": raise TypeErr(f"a λ cannot have type {show(quote(A, ctx.lvl))}")
            check(ctx.bind(x, A[2]), b, A[3](fresh(ctx.lvl)))
        case "refl":
            if A[0] != "VEq": raise TypeErr(f"refl cannot have type {show(quote(A, ctx.lvl))}")
            if not conv(A[2], A[3], ctx.lvl):
                raise TypeErr(f"refl: {show(quote(A[2], ctx.lvl))} and {show(quote(A[3], ctx.lvl))} are not definitionally equal")
        case _:
            B = infer(ctx, t)
            if not conv(A, B, ctx.lvl) and not (A[0] == B[0] == "VU" and B[1] <= A[1]):
                raise TypeErr(f"expected {show(quote(A, ctx.lvl))}, found {show(quote(B, ctx.lvl))}")

def universe(ctx, T):
    U = infer(ctx, T)
    if U[0] != "VU": raise TypeErr(f"{show(T)} is not a type")
    return U[1]

def show(t):
    match t:
        case "zero": return "0"
        case str(): return t
        case ("var", x): return x
        case ("U", i): return f"Type{i}"
        case ("Pi", "_", A, B): return (f"({show(A)})" if A[0:1] == ("Pi",) else show(A)) + f" → {show(B)}"
        case ("Pi", x, A, B): return f"Π({x} : {show(A)}). {show(B)}"
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a): return f"{show(f)} ({show(a)})"
        case ("ann", u, T): return f"({show(u)} : {show(T)})"
        case ("succ", n):
            k = 1
            while isinstance(n, tuple) and n[0] == "succ": n, k = n[1], k + 1
            return str(k) if n == "zero" else "succ (" * k + show(n) + ")" * k
        case ("natrec", P, z, s, n): return f"natrec ({show(P)}) ({show(z)}) ({show(s)}) ({show(n)})"
        case ("Eq", A, a, b): return f"{show(a)} = {show(b)}"
        case ("subst", P, e, p): return f"subst ({show(P)}) ({show(e)}) ({show(p)})"
V = lambda x: ("var", x)
def app(f, *xs):
    for x in xs: f = ("app", f, x)
    return f
def num(k): return "zero" if k == 0 else ("succ", num(k - 1))
def arrow(A, B): return ("Pi", "_", A, B)
plus = ("ann", ("lam", "m", ("lam", "n",
            ("natrec", ("lam", "_", "Nat"), V("n"), ("lam", "k", ("lam", "r", ("succ", V("r")))), V("m")))),
        arrow("Nat", arrow("Nat", "Nat")))

# Extend evaluate, quote, quote_ne, infer and check above with Sigma, pair, fst and snd.

EVEN4_T = ("Sigma", "n", "Nat", ("Eq", "Nat", app(plus, V("n"), V("n")), num(4)))
four_is_even = None     # ("ann", ..., EVEN4_T)
```

```python tests
infer(Ctx(), four_is_even)
assert four_is_even[2] == EVEN4_T
assert show(quote(evaluate(("fst", four_is_even), {}), 0)) == "2"
assert show(quote(infer(Ctx(), ("snd", four_is_even)), 0)) == "4 = 4"
try:
    infer(Ctx(), ("ann", ("pair", num(3), "refl"), EVEN4_T))
    assert False, "3 is not a witness"
except TypeErr:
    pass
# projections from a variable: the type of snd p mentions fst p
F_T = ("Pi", "p", EVEN4_T, ("Eq", "Nat", app(plus, ("fst", V("p")), ("fst", V("p"))), num(4)))
infer(Ctx(), ("ann", ("lam", "p", ("snd", V("p"))), F_T))
assert infer(Ctx(), ("Sigma", "n", "Nat", ("Eq", "Nat", V("n"), V("n")))) == ("VU", 0)
# a non-dependent pair is a product
infer(Ctx(), ("ann", ("pair", "zero", "refl"), ("Sigma", "_", "Nat", ("Eq", "Nat", "zero", "zero"))))
```

:::hint
Mirror $\Pi$ everywhere. In `evaluate`, `fst` of a `VPair` is its first component; of a neutral value `("VNe", ne)` it
is `("VNe", ("fst", ne))`. In `infer` for `snd p`, evaluate `("fst", p)` in the current environment and pass it to the
$\Sigma$'s closure. In `check`, a pair against `("VSigma", x, A, B)` checks `a` against `A` and `b` against
`B(evaluate(a, ctx.env))`.
:::

:::solution
```python
# A small dependently typed language, checked by normalisation by evaluation.
# Terms: ("var", x) | ("U", i) | ("Pi", x, A, B) | ("lam", x, body) | ("app", f, a) | ("ann", t, T)
#        | "Nat" | "zero" | ("succ", t) | ("natrec", P, z, s, n)
#        | ("Eq", A, a, b) | "refl" | ("subst", P, e, p)
# Values: Python tuples; binders hold Python functions (closures) from values to values.
class TypeErr(Exception): pass

def evaluate(t, env):
    match t:
        case ("var", x): return env[x]
        case ("U", i): return ("VU", i)
        case ("Pi", x, A, B): return ("VPi", x, evaluate(A, env), lambda v: evaluate(B, {**env, x: v}))
        case ("lam", x, b): return ("VLam", x, lambda v: evaluate(b, {**env, x: v}))
        case ("app", f, a): return apply(evaluate(f, env), evaluate(a, env))
        case ("ann", u, _): return evaluate(u, env)
        case "Nat": return ("VNat",)
        case "zero": return ("VZero",)
        case ("succ", n): return ("VSucc", evaluate(n, env))
        case ("natrec", P, z, s, n):
            return natrec(evaluate(P, env), evaluate(z, env), evaluate(s, env), evaluate(n, env))
        case ("Eq", A, a, b): return ("VEq", evaluate(A, env), evaluate(a, env), evaluate(b, env))
        case "refl": return ("VRefl",)
        case ("Sigma", x, A, B): return ("VSigma", x, evaluate(A, env), lambda v: evaluate(B, {**env, x: v}))
        case ("pair", a, b): return ("VPair", evaluate(a, env), evaluate(b, env))
        case ("fst", p):
            v = evaluate(p, env)
            return v[1] if v[0] == "VPair" else ("VNe", ("fst", v[1]))
        case ("snd", p):
            v = evaluate(p, env)
            return v[2] if v[0] == "VPair" else ("VNe", ("snd", v[1]))
        case ("subst", P, e, p):
            ev = evaluate(e, env)
            return evaluate(p, env) if ev == ("VRefl",) else ("VNe", ("subst", evaluate(P, env), ev[1], evaluate(p, env)))
    raise TypeErr(f"cannot evaluate {t}")

def apply(f, a):
    if f[0] == "VLam": return f[2](a)
    return ("VNe", ("app", f[1], a))                         # f is neutral: a stuck application

def natrec(P, z, s, n):
    if n[0] == "VZero": return z
    if n[0] == "VSucc": return apply(apply(s, n[1]), natrec(P, z, s, n[1]))
    return ("VNe", ("natrec", P, z, s, n[1]))                # stuck on a variable

def fresh(lvl): return ("VNe", ("var", lvl))

def quote(v, lvl):
    """Read a value back as a normal-form term; bound variables are named by their level."""
    match v:
        case ("VU", i): return ("U", i)
        case ("VPi", x, A, B): return ("Pi", f"#{lvl}", quote(A, lvl), quote(B(fresh(lvl)), lvl + 1))
        case ("VLam", x, b): return ("lam", f"#{lvl}", quote(b(fresh(lvl)), lvl + 1))
        case ("VSigma", x, A, B): return ("Sigma", f"#{lvl}", quote(A, lvl), quote(B(fresh(lvl)), lvl + 1))
        case ("VPair", a, b): return ("pair", quote(a, lvl), quote(b, lvl))
        case ("VNat",): return "Nat"
        case ("VZero",): return "zero"
        case ("VSucc", n): return ("succ", quote(n, lvl))
        case ("VEq", A, a, b): return ("Eq", quote(A, lvl), quote(a, lvl), quote(b, lvl))
        case ("VRefl",): return "refl"
        case ("VNe", ne): return quote_ne(ne, lvl)

def quote_ne(ne, lvl):
    match ne:
        case ("var", k): return ("var", f"#{k}")
        case ("app", f, a): return ("app", quote_ne(f, lvl), quote(a, lvl))
        case ("natrec", P, z, s, n): return ("natrec", quote(P, lvl), quote(z, lvl), quote(s, lvl), quote_ne(n, lvl))
        case ("subst", P, e, p): return ("subst", quote(P, lvl), quote_ne(e, lvl), quote(p, lvl))
        case ("fst", p): return ("fst", quote_ne(p, lvl))
        case ("snd", p): return ("snd", quote_ne(p, lvl))

def conv(u, v, lvl):
    """Definitional equality: do the two values have the same normal form?"""
    return quote(u, lvl) == quote(v, lvl)

class Ctx:
    def __init__(self, env=None, types=None, lvl=0):
        self.env, self.types, self.lvl = env or {}, types or {}, lvl
    def bind(self, x, A):                                    # a new variable of type A
        return Ctx({**self.env, x: fresh(self.lvl)}, {**self.types, x: A}, self.lvl + 1)
    def define(self, x, t):                                  # a named definition x := t
        T = infer(self, t)
        return Ctx({**self.env, x: evaluate(t, self.env)}, {**self.types, x: T}, self.lvl)

def infer(ctx, t):
    match t:
        case ("var", x):
            if x not in ctx.types: raise TypeErr(f"unbound variable {x}")
            return ctx.types[x]
        case ("U", i): return ("VU", i + 1)
        case ("Pi", x, A, B):
            i = universe(ctx, A)
            j = universe(ctx.bind(x, evaluate(A, ctx.env)), B)
            return ("VU", max(i, j))
        case ("Sigma", x, A, B):
            i = universe(ctx, A)
            j = universe(ctx.bind(x, evaluate(A, ctx.env)), B)
            return ("VU", max(i, j))
        case ("fst", p):
            P = infer(ctx, p)
            if P[0] != "VSigma": raise TypeErr("fst of a non-pair")
            return P[2]
        case ("snd", p):
            P = infer(ctx, p)
            if P[0] != "VSigma": raise TypeErr("snd of a non-pair")
            return P[3](evaluate(("fst", p), ctx.env))
        case ("app", f, a):
            F = infer(ctx, f)
            if F[0] != "VPi": raise TypeErr(f"applying a non-function {show(quote(F, ctx.lvl))}")
            check(ctx, a, F[2])
            return F[3](evaluate(a, ctx.env))                # the result type depends on the argument!
        case ("ann", u, T):
            universe(ctx, T)
            Tv = evaluate(T, ctx.env)
            check(ctx, u, Tv)
            return Tv
        case "Nat": return ("VU", 0)
        case "zero": return ("VNat",)
        case ("succ", n):
            check(ctx, n, ("VNat",)); return ("VNat",)
        case ("natrec", P, z, s, n):                         # induction on natural numbers
            check(ctx, P, ("VPi", "_", ("VNat",), lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, z, apply(Pv, ("VZero",)))
            check(ctx, s, ("VPi", "k", ("VNat",), lambda k: ("VPi", "ih", apply(Pv, k), lambda _: apply(Pv, ("VSucc", k)))))
            check(ctx, n, ("VNat",))
            return apply(Pv, evaluate(n, ctx.env))
        case ("Eq", A, a, b):
            i = universe(ctx, A)
            Av = evaluate(A, ctx.env)
            check(ctx, a, Av); check(ctx, b, Av)
            return ("VU", i)
        case ("subst", P, e, p):                             # from a = b and P a, conclude P b
            E = infer(ctx, e)
            if E[0] != "VEq": raise TypeErr("subst needs a proof of an equation")
            _, A, a, b = E
            check(ctx, P, ("VPi", "_", A, lambda _: ("VU", 0)))
            Pv = evaluate(P, ctx.env)
            check(ctx, p, apply(Pv, a))
            return apply(Pv, b)
    raise TypeErr(f"cannot infer a type for {show(t)}; add an annotation")

def check(ctx, t, A):
    match t:
        case ("lam", x, b):
            if A[0] != "VPi": raise TypeErr(f"a λ cannot have type {show(quote(A, ctx.lvl))}")
            check(ctx.bind(x, A[2]), b, A[3](fresh(ctx.lvl)))
        case ("pair", a, b):
            if A[0] != "VSigma": raise TypeErr("a pair needs a Σ type")
            check(ctx, a, A[2])
            check(ctx, b, A[3](evaluate(a, ctx.env)))
        case "refl":
            if A[0] != "VEq": raise TypeErr(f"refl cannot have type {show(quote(A, ctx.lvl))}")
            if not conv(A[2], A[3], ctx.lvl):
                raise TypeErr(f"refl: {show(quote(A[2], ctx.lvl))} and {show(quote(A[3], ctx.lvl))} are not definitionally equal")
        case _:
            B = infer(ctx, t)
            if not conv(A, B, ctx.lvl) and not (A[0] == B[0] == "VU" and B[1] <= A[1]):
                raise TypeErr(f"expected {show(quote(A, ctx.lvl))}, found {show(quote(B, ctx.lvl))}")

def universe(ctx, T):
    U = infer(ctx, T)
    if U[0] != "VU": raise TypeErr(f"{show(T)} is not a type")
    return U[1]

def show(t):
    match t:
        case "zero": return "0"
        case str(): return t
        case ("var", x): return x
        case ("U", i): return f"Type{i}"
        case ("Pi", "_", A, B): return (f"({show(A)})" if A[0:1] == ("Pi",) else show(A)) + f" → {show(B)}"
        case ("Pi", x, A, B): return f"Π({x} : {show(A)}). {show(B)}"
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a): return f"{show(f)} ({show(a)})"
        case ("ann", u, T): return f"({show(u)} : {show(T)})"
        case ("succ", n):
            k = 1
            while isinstance(n, tuple) and n[0] == "succ": n, k = n[1], k + 1
            return str(k) if n == "zero" else "succ (" * k + show(n) + ")" * k
        case ("natrec", P, z, s, n): return f"natrec ({show(P)}) ({show(z)}) ({show(s)}) ({show(n)})"
        case ("Eq", A, a, b): return f"{show(a)} = {show(b)}"
        case ("subst", P, e, p): return f"subst ({show(P)}) ({show(e)}) ({show(p)})"
        case ("Sigma", x, A, B): return f"Σ({x} : {show(A)}). {show(B)}"
        case ("pair", a, b): return f"({show(a)}, {show(b)})"
        case ("fst" | "snd", p): return f"{t[0]} ({show(p)})"
V = lambda x: ("var", x)
def app(f, *xs):
    for x in xs: f = ("app", f, x)
    return f
def num(k): return "zero" if k == 0 else ("succ", num(k - 1))
def arrow(A, B): return ("Pi", "_", A, B)
plus = ("ann", ("lam", "m", ("lam", "n",
            ("natrec", ("lam", "_", "Nat"), V("n"), ("lam", "k", ("lam", "r", ("succ", V("r")))), V("m")))),
        arrow("Nat", arrow("Nat", "Nat")))

EVEN4_T = ("Sigma", "n", "Nat", ("Eq", "Nat", app(plus, V("n"), V("n")), num(4)))
four_is_even = ("ann", ("pair", num(2), "refl"), EVEN4_T)
```
The new code is in `evaluate`, `quote`, `quote_ne`, `infer` and `check`: look for `Sigma`, `pair`, `fst` and `snd`.
The proof of evenness is the pair $(2, \mathsf{refl})$: when checking it, the second component is checked against
$\mathsf{Eq}\ \mathsf{Nat}\ (\mathit{plus}\ 2\ 2)\ 4$, the $\Sigma$'s body with the **value** $2$ substituted, and
$\mathsf{refl}$ succeeds by computation. That substitution of a value into a type is the whole difference between
$\Sigma$ and a plain product. The `snd` rule's type mentions $\mathsf{fst}\ p$, which for a variable $p$ stays a
neutral term, and the function `λp. snd p` type-checks because both sides of the conversion check contain the same
stuck $\mathsf{fst}\ p$. Constructive existence is a pair of a witness and its evidence: you can always ask an
existence proof for its witness, which is why proofs in these systems can be run as programs ("program extraction").
:::
:::

:::summary
- Curry-Howard extends to predicate logic: $\forall$ is the dependent function type $\Pi$, $\exists$ is the dependent pair
  type $\Sigma$, equality is the identity type, and induction is a recursor.
- Types may mention values, so type checking needs the conversion rule and therefore evaluation; definitional equality
  is equality by computation, propositional equality is equality by proof.
- Proof assistants require totality (for decidable checking and logical consistency) and a universe hierarchy (to
  avoid Girard's paradox).
- Normalisation by evaluation plus bidirectional checking gives a compact, trustworthy kernel: proofs are terms,
  checked by a small program.
- Inductive families such as length-indexed vectors make whole classes of run-time errors impossible by construction.
- Other logics, other languages: linear logic gives linear and affine types (resources, Rust ownership); classical
  logic gives control operators.
:::
