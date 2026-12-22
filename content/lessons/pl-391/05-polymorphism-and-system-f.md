---
title: "Polymorphism and System F"
minutes: 130
objectives:
  - "State the syntax, typing and evaluation rules of System F, including capture-avoiding type substitution"
  - "Program with impredicative polymorphism: typed Church encodings, and self-application"
  - "Explain parametricity and derive free theorems from polymorphic types"
  - "Explain why inference for System F is undecidable and how Hindley-Milner elaborates into it"
  - "Model abstract data types with existential types"
---

Before 2004, Java collections held `Object`s. You put a `String` into an `ArrayList`, took an `Object` out, and cast it
back, and if someone had slipped an `Integer` in, the cast failed at run time with a `ClassCastException`. Java 5 added
**generics**, `ArrayList<String>`, so the compiler could check what goes in and comes out. The idea behind them had
been discovered twice, thirty years earlier: by the logician Jean-Yves Girard in 1972, as a proof system for
second-order arithmetic (he called it System F), and by the computer scientist John Reynolds in 1974, as the
polymorphic lambda calculus. Reynolds then asked a strange question: what can a function do, if all you know about it is
its polymorphic type? His answer, **parametricity**, means that the type `∀a. a → a` has exactly one total
implementation, and that a function of type `∀a. List a → List a` must commute with `map`, whatever its code. This
lesson builds System F, programs in it, proves things about programs from their types alone, and connects it to the
Hindley-Milner inference you built in pl-290.

## One function, many types

In $\lambda^{\to}$, the identity on numbers and the identity on booleans are different terms,
$\lambda x{:}\mathsf{Nat}.\, x$ and $\lambda x{:}\mathsf{Bool}.\, x$, and a sorting routine must be written once per
element type. **Polymorphism** lets one piece of code work at many types. There are three main kinds:

| Kind | Idea | Examples |
|---|---|---|
| **parametric** | one definition, uniform behaviour at every type | ML and Haskell functions, Java and C# generics, Rust generics |
| **ad hoc** (overloading) | one name, different code per type | `+` on ints and floats, C++ overloading, Haskell type classes, Rust traits |
| **subtype** (inclusion) | a value of type $S$ may be used where $T$ is expected | object-oriented inheritance; lesson 6 |

This lesson is about the first. The key word is *uniform*: a parametric function may not look at what type it was
given, and that restriction is the source of its power.

## System F

System F adds **type variables** and **universal types** to $\lambda^{\to}$:

$$
T \;::=\; \alpha \mid T \to T \mid \forall \alpha.\, T \mid \mathsf{Nat} \mid \mathsf{Bool}
\qquad\qquad
t \;::=\; x \mid \lambda x{:}T.\, t \mid t\ t \mid \Lambda \alpha.\, t \mid t\ [T]
$$

$\Lambda \alpha.\, t$ is a **type abstraction**: a term parameterised by a type. $t\ [T]$ is a **type application**:
supplying the type. The polymorphic identity is $\mathit{id} = \Lambda \alpha.\, \lambda x{:}\alpha.\, x$, of type
$\forall \alpha.\, \alpha \to \alpha$, and $\mathit{id}\ [\mathsf{Nat}]$ is the identity on numbers. Contexts now also
record which type variables are in scope. The two new typing rules mirror T-Abs and T-App one level up:

$$
\frac{\Gamma, \alpha \vdash t : T}{\Gamma \vdash \Lambda \alpha.\, t : \forall \alpha.\, T}\;\textsf{(T-TAbs)}
\qquad
\frac{\Gamma \vdash t : \forall \alpha.\, T}{\Gamma \vdash t\ [S] : T[\alpha := S]}\;\textsf{(T-TApp)}
$$

and one new computation rule, with a congruence rule for the function part:

$$
(\Lambda \alpha.\, t)\ [S] \longrightarrow t[\alpha := S]\;\;\textsf{(E-TAppTAbs)}
\qquad
\frac{t \longrightarrow t'}{t\ [S] \longrightarrow t'\ [S]}\;\textsf{(E-TApp)}
$$

$\forall$ is a binder, so everything from lesson 1 returns one level up. Types are equal up to renaming of bound type
variables ($\forall \alpha.\, \alpha \to \alpha$ and $\forall \beta.\, \beta \to \beta$ are the same type), and **type
substitution must avoid capture**: $(\forall \beta.\, \alpha \to \beta)[\alpha := \beta]$ is
$\forall \beta'.\, \beta \to \beta'$, not $\forall \beta.\, \beta \to \beta$. The checker below implements both.

```python run
# Types: "Nat" | "Bool" | ("tvar", a) | ("->", A, B) | ("forall", a, T)
# Terms: ("var", x) | ("lam", x, T, t) | ("app", t, u) | ("tlam", a, t) | ("tapp", t, T) | "0" | ("succ", t)
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()

def tsubst(T, a, S):
    """T[a := S], renaming bound type variables to avoid capture."""
    match T:
        case ("tvar", b): return S if b == a else T
        case ("->", A, B): return ("->", tsubst(A, a, S), tsubst(B, a, S))
        case ("forall", b, B):
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return ("forall", b, tsubst(B, a, S))
        case _: return T

def alpha_eq(T, U, env=()):
    """Type equality up to renaming of bound variables. env pairs up binders, innermost first."""
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case ("->", A1, B1), ("->", A2, B2): return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case ("forall", a, B1), ("forall", b, B2): return alpha_eq(B1, B2, ((a, b),) + env)
        case _: return T == U

def show_ty(T):
    match T:
        case ("tvar", a): return a
        case ("->", A, B):
            left = show_ty(A)
            return (f"({left})" if A[0] in ("->", "forall") else left) + " → " + show_ty(B)
        case ("forall", a, B): return f"∀{a}. {show_ty(B)}"
        case _: return T

class TypeErr(Exception): pass

def typeof(tvars, ctx, t):
    """tvars: type variables in scope; ctx: term variables to types."""
    match t:
        case "0": return "Nat"
        case ("succ", a):
            if typeof(tvars, ctx, a) != "Nat": raise TypeErr("succ needs a Nat")
            return "Nat"
        case ("var", x):
            if x not in ctx: raise TypeErr(f"unbound variable {x}")
            return ctx[x]
        case ("lam", x, A, b):
            if not ftv(A) <= tvars: raise TypeErr(f"type variable out of scope in {show_ty(A)}")
            return ("->", A, typeof(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(tvars, ctx, f), typeof(tvars, ctx, a)
            if not (isinstance(F, tuple) and F[0] == "->"): raise TypeErr(f"applying a non-function of type {show_ty(F)}")
            if not alpha_eq(F[1], A): raise TypeErr(f"expected {show_ty(F[1])}, got {show_ty(A)}")
            return F[2]
        case ("tlam", a, b):                                                    # T-TAbs
            return ("forall", a, typeof(tvars | {a}, ctx, b))
        case ("tapp", f, S):                                                    # T-TApp
            F = typeof(tvars, ctx, f)
            if not (isinstance(F, tuple) and F[0] == "forall"): raise TypeErr(f"type application to {show_ty(F)}")
            return tsubst(F[2], F[1], S)
    raise TypeErr(f"not a term: {t}")

V, TV = (lambda x: ("var", x)), (lambda a: ("tvar", a))
def arr(*Ts): return Ts[-1] if len(Ts) == 1 else ("->", Ts[0], arr(*Ts[1:]))
a = TV("a")

ident = ("tlam", "a", ("lam", "x", a, V("x")))
twice = ("tlam", "a", ("lam", "f", arr(a, a), ("lam", "x", a, ("app", V("f"), ("app", V("f"), V("x"))))))
for name, t in [("id", ident), ("id [Nat]", ("tapp", ident, "Nat")), ("twice", twice),
                ("twice [Nat]", ("tapp", twice, "Nat"))]:
    print(f"{name:12}: {show_ty(typeof(set(), {}, t))}")

ID = ("forall", "a", arr(a, a))
self_app = ("lam", "x", ID, ("app", ("tapp", V("x"), ID), V("x")))           # λx:∀a.a→a. x [∀a.a→a] x
print(f"{'self_app':12}: {show_ty(typeof(set(), {}, self_app))}")

print("capture-avoiding:", show_ty(tsubst(("forall", "b", arr(TV("a"), TV("b"))), "a", TV("b"))))
print("alpha-equal:", alpha_eq(ID, ("forall", "z", arr(TV("z"), TV("z")))))
```

Look at `self_app`: $\lambda x{:}\forall\alpha.\, \alpha \to \alpha.\ x\ [\forall\alpha.\,\alpha\to\alpha]\ x$. Lesson 3 proved
self-application untypable in $\lambda^{\to}$; in System F it is fine, because $x$ is polymorphic and can be
instantiated at its own type. This is **impredicativity**: a $\forall$ ranges over **all** types, including the
polymorphic type being defined. It makes System F very expressive, and, as we will see, makes inference undecidable.

## Programming in System F

Church encodings, which in lesson 1 were untyped and ambiguous, become typed in System F. Each encoding's type says
"I am a thing that can be used like this, for any result type $\alpha$":

$$
\begin{aligned}
\mathsf{CBool} &= \forall \alpha.\, \alpha \to \alpha \to \alpha &
\mathsf{true} &= \Lambda \alpha.\, \lambda t{:}\alpha.\, \lambda f{:}\alpha.\, t\\
\mathsf{CNat} &= \forall \alpha.\, (\alpha \to \alpha) \to \alpha \to \alpha &
\bar 0 &= \Lambda \alpha.\, \lambda f{:}\alpha \to \alpha.\, \lambda x{:}\alpha.\, x\\
A \times B &= \forall \alpha.\, (A \to B \to \alpha) \to \alpha &
\mathsf{List}\ A &= \forall \alpha.\, (A \to \alpha \to \alpha) \to \alpha \to \alpha
\end{aligned}
$$

A list is its own `fold`: give it what to do with a cons cell and what to return for nil. The ambiguity of lesson 1
(is $\lambda t\, f.\, f$ false or zero?) is gone: $\mathsf{CBool}$ and $\mathsf{CNat}$ are different types.

:::example Typing successor and addition on Church numerals
**Problem.** Write $\mathsf{succ} : \mathsf{CNat} \to \mathsf{CNat}$ and $\mathsf{plus} : \mathsf{CNat} \to \mathsf{CNat} \to \mathsf{CNat}$
in System F, check their types by hand and by machine, and compute $2 + 3$.

**Plan.** $\mathsf{succ}\ n$ must be a $\mathsf{CNat}$, so it starts with $\Lambda \alpha.\, \lambda f.\, \lambda x$; inside,
use $n$ at the same $\alpha$, then apply $f$ once more. For $\mathsf{plus}\ m\ n$, apply $\mathsf{succ}$ $m$ times to $n$:
instantiate $m$ at the type $\mathsf{CNat}$ itself.

**Solution.**

1. $\mathsf{succ} = \lambda n{:}\mathsf{CNat}.\ \Lambda \alpha.\ \lambda f{:}\alpha \to \alpha.\ \lambda x{:}\alpha.\ f\,(n\ [\alpha]\ f\ x)$.
   By T-TApp, $n\ [\alpha] : (\alpha \to \alpha) \to \alpha \to \alpha$, so $n\ [\alpha]\ f\ x : \alpha$ and so is
   $f\,(\ldots)$. T-Abs three times and T-TAbs give the body type $\forall \alpha.\, (\alpha\to\alpha)\to\alpha\to\alpha = \mathsf{CNat}$.
2. $\mathsf{plus} = \lambda m{:}\mathsf{CNat}.\ \lambda n{:}\mathsf{CNat}.\ m\ [\mathsf{CNat}]\ \mathsf{succ}\ n$. Here
   $m\ [\mathsf{CNat}] : (\mathsf{CNat} \to \mathsf{CNat}) \to \mathsf{CNat} \to \mathsf{CNat}$, using T-TApp with
   $\alpha := \mathsf{CNat}$: an instantiation at a polymorphic type, which only impredicativity allows.
3. To run a program, **erase** the types: drop every $\Lambda$ and $[T]$ and every annotation. The block below checks the
   typed terms, erases them to Python closures, and runs them.

```python run
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()
def tsubst(T, a, S):
    match T:
        case ("tvar", b): return S if b == a else T
        case ("->", A, B): return ("->", tsubst(A, a, S), tsubst(B, a, S))
        case ("forall", b, B):
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return ("forall", b, tsubst(B, a, S))
        case _: return T
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case ("->", A1, B1), ("->", A2, B2): return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case ("forall", a, B1), ("forall", b, B2): return alpha_eq(B1, B2, ((a, b),) + env)
        case _: return T == U
def typeof(tvars, ctx, t):
    match t:
        case "0": return "Nat"
        case ("succ", a): assert typeof(tvars, ctx, a) == "Nat"; return "Nat"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(tvars, ctx, f), typeof(tvars, ctx, a)
            assert F[0] == "->" and alpha_eq(F[1], A), "bad application"
            return F[2]
        case ("tlam", a, b): return ("forall", a, typeof(tvars | {a}, ctx, b))
        case ("tapp", f, S):
            F = typeof(tvars, ctx, f); assert F[0] == "forall", "not polymorphic"
            return tsubst(F[2], F[1], S)
def erase(t, env):
    """Type erasure, straight into Python closures: Λ and [T] disappear."""
    match t:
        case "0": return 0
        case ("succ", a): return erase(a, env) + 1
        case ("var", x): return env[x]
        case ("lam", x, _, b): return lambda v: erase(b, {**env, x: v})
        case ("app", f, a): return erase(f, env)(erase(a, env))
        case ("tlam", _, b): return erase(b, env)
        case ("tapp", f, _): return erase(f, env)

V, TV = (lambda x: ("var", x)), (lambda a: ("tvar", a))
def arr(*Ts): return Ts[-1] if len(Ts) == 1 else ("->", Ts[0], arr(*Ts[1:]))
def app(f, *args):
    for x in args: f = ("app", f, x)
    return f
a = TV("a")
CNat = ("forall", "a", arr(arr(a, a), a, a))
zero = ("tlam", "a", ("lam", "f", arr(a, a), ("lam", "x", a, V("x"))))
succ = ("lam", "n", CNat, ("tlam", "a", ("lam", "f", arr(a, a), ("lam", "x", a,
          app(V("f"), app(("tapp", V("n"), a), V("f"), V("x")))))))
plus = ("lam", "m", CNat, ("lam", "n", CNat, app(("tapp", V("m"), CNat), succ, V("n"))))
times = ("lam", "m", CNat, ("lam", "n", CNat, app(("tapp", V("m"), CNat), app(plus, V("n")), zero)))
def church(k):
    t = zero
    for _ in range(k): t = app(succ, t)
    return t
to_int = lambda t: app(("tapp", t, "Nat"), ("lam", "k", "Nat", ("succ", V("k"))), "0")   # n [Nat] (+1) 0

expected = {"succ": ("CNat → CNat", arr(CNat, CNat)), "plus": ("CNat → CNat → CNat", arr(CNat, CNat, CNat)),
            "times": ("CNat → CNat → CNat", arr(CNat, CNat, CNat))}
for name, t in [("succ", succ), ("plus", plus), ("times", times)]:
    shown, T = expected[name]
    print(f"{name:6}: {shown:20} checks: {alpha_eq(typeof(set(), {}, t), T)}")
for name, t in [("2 + 3", app(plus, church(2), church(3))), ("2 × 3", app(times, church(2), church(3)))]:
    prog = to_int(t)
    print(f"{name} : {typeof(set(), {}, prog)} = {erase(prog, {})}")
```

**Check.** All three functions have the intended types, and the erased programs compute 5 and 6. The conversion to a
built-in number, $n\ [\mathsf{Nat}]\ (\lambda k.\, \mathsf{succ}\ k)\ 0$, is itself just an instantiation: a Church
numeral *is* its own iterator.
:::

Two deep facts about System F are worth knowing. Girard proved it **strongly normalising** in 1972, using
**reducibility candidates**, a version of lesson 4's logical relation in which the relation for $\forall \alpha.\, T$
quantifies over *all* candidate relations for $\alpha$. And the functions $\mathbb{N} \to \mathbb{N}$ it can define
are exactly those that second-order arithmetic can prove total: far more than primitive recursion (Ackermann's
function is definable), but still not every computable function.

## Parametricity: theorems for free

A polymorphic function cannot inspect its type argument, because System F has no operation that asks "is $\alpha$
$\mathsf{Nat}$?". Reynolds turned that into a theorem. Interpret each type as a **relation** between values, defined by
induction on the type as in lesson 4's logical relations, with $\forall \alpha$ meaning "for **every** relation chosen
for $\alpha$". The **abstraction theorem** (or **parametricity**) says every closed term is related to itself by its
type's relation. Philip Wadler's 1989 paper *Theorems for free!* showed how to read off useful consequences:

* **$\forall \alpha.\, \alpha \to \alpha$.** Pick any value $v$ and the relation $\{(v, v)\}$ on its type. A function
  $f$ of this type must map related arguments to related results, so $f\ v$ is related to $f\ v$ only if
  $f\,[A]\ v = v$. So every total $f$ of this type is the identity.
* **$\forall \alpha.\, \mathsf{List}\ \alpha \to \mathsf{List}\ \alpha$.** Choose the relation "$b = g(a)$" for an
  arbitrary function $g$. The theorem says $\mathsf{map}\ g \circ r = r \circ \mathsf{map}\ g$ for any such $r$: a
  function that can only rearrange, drop or duplicate elements commutes with transforming them. Compilers use free
  theorems like this one to justify fusion optimisations, such as GHC's `foldr/build` rule.

Python has no parametric polymorphism, so a Python function "of type $\forall \alpha.\, \mathsf{List}\ \alpha \to \mathsf{List}\ \alpha$"
may cheat by inspecting elements. The free theorem is then a test that separates the honest functions from the cheats:

```python run
import random
candidates = {
    "reverse":        lambda xs: xs[::-1],
    "tail":           lambda xs: xs[1:],
    "first twice":    lambda xs: xs[:1] * 2,
    "every other":    lambda xs: xs[::2],
    "drop ints > 3":  lambda xs: [x for x in xs if not (isinstance(x, int) and x > 3)],   # inspects elements
    "sort":           lambda xs: sorted(xs),                                               # needs an ordering
}
fs = [lambda x: 2 * x, lambda x: -x, lambda x: str(x), lambda x: x % 3]
random.seed(0)
for name, r in candidates.items():
    verdict = "holds"
    for _ in range(300):
        xs = [random.randint(-5, 9) for _ in range(random.randint(0, 6))]
        g = random.choice(fs)
        if [g(x) for x in r(xs)] != r([g(x) for x in xs]):
            verdict = f"FAILS, for example on {xs}"
            break
    print(f"{name:14} map g ∘ r == r ∘ map g : {verdict}")
```

`sort` fails because it is not parametric: its real type is $\forall \alpha.\, \mathsf{Ord}\ \alpha \Rightarrow \mathsf{List}\ \alpha \to \mathsf{List}\ \alpha$,
and its free theorem holds only for **monotone** $g$. Type classes and type tests (Java's `instanceof`, Python's
`isinstance`, C#'s reflection) all weaken parametricity, which is why Haskell's types say so explicitly.

:::example What can a function of type ∀α. (α → α) → α → α do?
**Problem.** Use parametricity to show that every closed term of type $\mathsf{CNat}$ behaves like a Church numeral:
there is an $n$ with $c\,[A]\ f\ x = f^{n}\,x$ for all $A$, $f$ and $x$.

**Plan.** Choose the relation cleverly, as Wadler does. We want to relate an arbitrary use of $c$ to a use at the
type $\mathsf{Nat}$ of natural numbers, where we can read off a number.

**Solution.**

1. Let $n = c\,[\mathsf{Nat}]\ (\lambda k.\, k + 1)\ 0$. This is some natural number, because $c$ is total.
2. Fix $A$, $f : A \to A$ and $x : A$. Define the relation $R \subseteq \mathbb{N} \times A$ by $k \mathrel{R} a \iff a = f^{k}\,x$.
3. The relation for $(\alpha \to \alpha) \to \alpha \to \alpha$ at $R$ says: if the two step functions map
   $R$-related inputs to $R$-related outputs, and the two starting points are $R$-related, then the results are
   $R$-related.
4. The step functions are $\lambda k.\, k+1$ and $f$: if $a = f^{k}\,x$ then $f\,a = f^{k+1}\,x$, so they preserve $R$. The
   starting points $0$ and $x$ are related, since $x = f^0\,x$.
5. Parametricity of $c$ therefore gives $n \mathrel{R} c\,[A]\ f\ x$, that is, $c\,[A]\ f\ x = f^{n}\,x$.

**Check.** This agrees with lesson 3's exercise, which enumerated the normal inhabitants of
$(A \to A) \to A \to A$ and found exactly the Church numerals. Parametricity reaches the same conclusion semantically,
without looking at any term.
:::

## Inference: from System F back to Hindley-Milner

Writing $[\mathsf{CNat}]$ and every $\Lambda$ by hand is tiresome. Could the compiler infer them? For full System F,
no: Joe Wells proved in 1994 that both **type checking without annotations** and **typability** are undecidable. The
classical answer, which you implemented in pl-290 lesson 6, is to restrict where $\forall$ may appear:

* **Types** (monotypes) $\tau ::= \alpha \mid \tau \to \tau \mid \mathsf{Nat} \mid \ldots$ contain no $\forall$.
* **Type schemes** $\sigma ::= \tau \mid \forall \alpha.\, \sigma$ put all quantifiers at the front (**rank-1** or **prenex**
  polymorphism), and only `let`-bound variables get schemes.

This is the **Hindley-Milner** (HM) system of ML and Haskell 98. Inference is decidable (Damas and Milner's
Algorithm W, 1982) and finds a principal type scheme. HM is a **fragment of System F**: every HM derivation can be
**elaborated** into an explicitly typed System F term, with a $\Lambda$ at each generalisation (`let`) and a type
application at each instantiation (variable use). That is exactly what compilers do: GHC elaborates Haskell into a
System F variant called Core, and every later optimisation works on explicitly typed terms.

The block below runs Algorithm W, unification as in pl-290, and records the elaboration as it goes. Unknown types are
**unification variables** `?n`, solved in the dictionary `S`. The final System F term is then checked by an
independent System F checker.

```python run
import itertools
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()
def tsubst(T, a, S_):
    match T:
        case ("tvar", b): return S_ if b == a else T
        case ("->", A, B): return ("->", tsubst(A, a, S_), tsubst(B, a, S_))
        case ("forall", b, B): return T if b == a else ("forall", b, tsubst(B, a, S_))   # names are unique here
        case _: return T
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case ("->", A1, B1), ("->", A2, B2): return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case ("forall", a, B1), ("forall", b, B2): return alpha_eq(B1, B2, ((a, b),) + env)
        case _: return T == U
def check_f(tvars, ctx, t):                       # an independent System F checker
    match t:
        case "0": return "Nat"
        case ("succ", a): assert check_f(tvars, ctx, a) == "Nat"; return "Nat"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b):
            assert ftv(A) <= tvars, "type variable out of scope"
            return ("->", A, check_f(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = check_f(tvars, ctx, f), check_f(tvars, ctx, a)
            assert F[0] == "->" and alpha_eq(F[1], A), "bad application"
            return F[2]
        case ("tlam", a, b): return ("forall", a, check_f(tvars | {a}, ctx, b))
        case ("tapp", f, A):
            F = check_f(tvars, ctx, f); assert F[0] == "forall"
            return tsubst(F[2], F[1], A)
def show_ty(T):
    match T:
        case ("tvar", a): return a
        case ("meta", n): return f"?{n}"
        case ("->", A, B):
            left = show_ty(A)
            return (f"({left})" if A[0] in ("->", "forall") else left) + " → " + show_ty(B)
        case ("forall", a, B): return f"∀{a}. {show_ty(B)}"
        case _: return T

counter = itertools.count()
S = {}                                              # solutions of unification variables

def zonk(T):                                        # apply the solutions found so far
    match T:
        case ("meta", n): return zonk(S[n]) if n in S else T
        case ("->", A, B): return ("->", zonk(A), zonk(B))
        case ("forall", a, B): return ("forall", a, zonk(B))
        case _: return T

def metas(T):
    match zonk(T):
        case ("meta", n): return [n]
        case ("->", A, B): return metas(A) + [m for m in metas(B) if m not in metas(A)]
        case ("forall", _, B): return metas(B)
        case _: return []

def unify(A, B):
    A, B = zonk(A), zonk(B)
    if A == B: return
    if isinstance(B, tuple) and B[0] == "meta": A, B = B, A
    if isinstance(A, tuple) and A[0] == "meta":
        if A[1] in metas(B): raise TypeError("occurs check: infinite type")
        S[A[1]] = B
    elif isinstance(A, tuple) and isinstance(B, tuple) and A[0] == B[0] == "->":
        unify(A[1], B[1]); unify(A[2], B[2])
    else:
        raise TypeError(f"cannot unify {show_ty(A)} with {show_ty(B)}")

def infer(env, e):
    """Algorithm W. Returns (type, elaborated System F term). env maps names to type schemes."""
    match e:
        case "0": return "Nat", "0"
        case ("succ", a):
            A, a2 = infer(env, a); unify(A, "Nat")
            return "Nat", ("succ", a2)
        case ("var", x):                              # instantiate: x [?1] ... [?n]
            T, t = env[x], ("var", x)
            while isinstance(T, tuple) and T[0] == "forall":
                m = ("meta", next(counter))
                T, t = tsubst(T[2], T[1], m), ("tapp", t, m)
            return T, t
        case ("lam", x, b):
            A = ("meta", next(counter))
            B, b2 = infer({**env, x: A}, b)
            return ("->", A, B), ("lam", x, A, b2)
        case ("app", f, a):
            F, f2 = infer(env, f)
            A, a2 = infer(env, a)
            R = ("meta", next(counter))
            unify(F, ("->", A, R))
            return R, ("app", f2, a2)
        case ("let", x, a, b):                        # generalise: Λa1 ... an. a
            A, a2 = infer(env, a)
            fixed = {m for U in env.values() for m in metas(U)}
            names = []
            for n in metas(A):
                if n not in fixed:
                    S[n] = ("tvar", f"a{n}")          # unique names avoid any capture
                    names.append(f"a{n}")
            A = zonk(A)
            for v in reversed(names):
                A, a2 = ("forall", v, A), ("tlam", v, a2)
            B, b2 = infer({**env, x: A}, b)
            return B, ("app", ("lam", x, A, b2), a2)  # let x = a in b  is  (λx:A. b) a
    raise TypeError(f"not a term: {e}")

def zonk_term(t):
    match t:
        case ("lam", x, A, b): return ("lam", x, zonk(A), zonk_term(b))
        case ("tapp", f, A): return ("tapp", zonk_term(f), zonk(A))
        case ("tlam", a, b): return ("tlam", a, zonk_term(b))
        case ("app", f, a): return ("app", zonk_term(f), zonk_term(a))
        case ("succ", a): return ("succ", zonk_term(a))
        case _: return t

def show(t):
    match t:
        case str(): return t
        case ("var", x): return x
        case ("lam", x, A, b): return f"λ{x}:{show_ty(A) if isinstance(A, str) or A[0] == 'tvar' else '(' + show_ty(A) + ')'}. {show(b)}"
        case ("tlam", a, b): return f"Λ{a}. {show(b)}"
        case ("tapp", f, A): return f"{show(f)} [{show_ty(A)}]"
        case ("app", f, a):
            fs = f"({show(f)})" if f[0] in ("lam", "tlam") else show(f)
            return f"{fs} " + (show(a) if isinstance(a, str) or a[0] == "var" else f"({show(a)})")
        case ("succ", a): return f"succ ({show(a)})"

V = lambda x: ("var", x)
# let id = λx. x in let twice = λf. λx. f (f x) in twice (id (λn. succ n)) (id 0)
prog = ("let", "id", ("lam", "x", V("x")),
        ("let", "twice", ("lam", "f", ("lam", "x", ("app", V("f"), ("app", V("f"), V("x"))))),
          ("app", ("app", V("twice"), ("app", V("id"), ("lam", "n", ("succ", V("n"))))), ("app", V("id"), "0"))))
T, t = infer({}, prog)
T, t = zonk(T), zonk_term(t)
print("HM type      :", show_ty(T))
print("System F term:", show(t))
print("System F checker agrees:", show_ty(check_f(set(), {}, t)))
```

Read the elaborated term: `id` is used twice, at two different types, `id [Nat → Nat]` and `id [Nat]`. That is
**let-polymorphism**, and the elaboration makes the instantiations explicit. If you replaced the `let` by a
$\lambda$, the parameter would get a monotype, and the program would be rejected: HM never infers a polymorphic
parameter, because that is the rank-2 territory where Wells's undecidability lives.

Real languages go beyond rank 1 with annotations: Haskell's `RankNTypes` accepts
`runST :: (forall s. ST s a) -> a`, whose rank-2 type guarantees that a mutable state thread cannot leak, and
bidirectional checking (lesson 3) propagates such annotations. GHC's "Quick Look" and OCaml's polymorphic record fields
are practical forms of impredicativity.

:::aside Existential types and abstraction
Universal types say "works for every type". **Existential types**, $\exists \alpha.\, T$, say "for **some** type, hidden
from you", and they model abstract data types (Mitchell and Plotkin, *Abstract types have existential type*, 1988). A
counter module has type $\exists \alpha.\, \alpha \times (\alpha \to \alpha) \times (\alpha \to \mathsf{Nat})$: an initial
state, an increment and a read-out, with the representation $\alpha$ hidden. You build one by **packing** a concrete
representation, and use one by **unpacking** it into a fresh type variable that the rest of the program cannot equate
with anything:

$$
\frac{\Gamma \vdash t : T[\alpha := S]}{\Gamma \vdash \{{*}S, t\} \mathbin{\mathsf{as}} \exists \alpha.\, T : \exists \alpha.\, T}\;\textsf{(T-Pack)}
\qquad
\frac{\Gamma \vdash t_1 : \exists \alpha.\, T \quad \Gamma, \alpha, x{:}T \vdash t_2 : T_2 \quad \alpha \notin \mathrm{FV}(T_2)}{\Gamma \vdash \mathsf{let}\ \{\alpha, x\} = t_1\ \mathsf{in}\ t_2 : T_2}\;\textsf{(T-Unpack)}
$$

The side condition $\alpha \notin \mathrm{FV}(T_2)$ stops the abstract type escaping its scope. Existentials can even be
encoded with universals: $\exists \alpha.\, T \;\cong\; \forall \beta.\, (\forall \alpha.\, T \to \beta) \to \beta$, "give
me a consumer that works for any representation, and I will run it on mine". Exercise 5 implements the direct rules.
:::

:::warning Common mistakes
1. **Capturing during type substitution.** $(\forall \beta.\, \alpha \to \beta)[\alpha := \beta]$ must rename the
   binder. The bug is easy to miss because it only shows when a type argument mentions a bound name.
2. **Comparing types syntactically.** $\forall \alpha.\, \alpha \to \alpha$ and $\forall \beta.\, \beta \to \beta$ are
   equal; `==` on the tuples says no. Use alpha-equivalence (or de Bruijn indices).
3. **Expecting HM to infer polymorphic arguments.** `(λf. (f 0, f true)) id` is rejected by ML and Haskell 98, though
   it is fine in System F with the annotation $f : \forall \alpha.\, \alpha \to \alpha$.
4. **Confusing parametric and ad hoc polymorphism.** A function that uses `==`, `<` or a type test is not parametric,
   and its free theorem is weaker (it needs a type-class constraint in its type).
5. **Letting an abstract type escape.** `let {α, x} = pkg in x` would have type $\alpha$ outside the scope of $\alpha$:
   T-Unpack's side condition must reject it.
:::

:::quiz Quick check
- q: "What is the type of $\\Lambda \\alpha.\\, \\Lambda \\beta.\\, \\lambda x{:}\\alpha.\\, \\lambda y{:}\\beta.\\, x$?"
  options: ["$\\forall \\alpha.\\, \\forall \\beta.\\, \\alpha \\to \\beta \\to \\alpha$", "$\\forall \\alpha.\\, \\alpha \\to \\alpha \\to \\alpha$", "$\\alpha \\to \\beta \\to \\alpha$", "$\\forall \\alpha.\\, \\forall \\beta.\\, \\alpha \\to \\beta \\to \\beta$"]
  answer: A
  solution: |
    1. The body $\lambda x{:}\alpha.\, \lambda y{:}\beta.\, x$ has type $\alpha \to \beta \to \alpha$ under $\alpha, \beta$ (T-Abs twice, T-Var).
    2. T-TAbs twice wraps it as $\forall \alpha.\, \forall \beta.\, \alpha \to \beta \to \alpha$: **A**.
    3. B forces both arguments to have the same type, which the term does not require. C forgets the quantifiers, leaving free type variables. D returns the second argument's type, but the term returns $x$.
- q: "What is $(\\forall \\beta.\\, \\alpha \\to \\beta)[\\alpha := \\beta \\to \\beta]$?"
  options: ["$\\forall \\beta.\\, (\\beta \\to \\beta) \\to \\beta$", "$\\forall \\beta'.\\, (\\beta \\to \\beta) \\to \\beta'$", "$\\forall \\beta.\\, \\alpha \\to \\beta$", "$(\\beta \\to \\beta) \\to \\beta$"]
  answer: B
  solution: |
    1. The substituted type $\beta \to \beta$ mentions $\beta$, which the $\forall$ binds: substituting naively would capture it.
    2. Rename the binder first: $\forall \beta'.\, \alpha \to \beta'$. Then substitute: $\forall \beta'.\, (\beta \to \beta) \to \beta'$, **B**.
    3. A is the captured result (it now ties the argument to the quantified variable). C forgets to substitute. D drops the quantifier.
- q: "Which statements about System F are true? Select all that apply."
  type: multi
  options: ["Self-application $\\lambda x{:}\\forall\\alpha.\\,\\alpha\\to\\alpha.\\ x\\,[\\forall\\alpha.\\,\\alpha\\to\\alpha]\\,x$ is typable", "Every well-typed term is strongly normalising", "Type inference for unannotated terms is decidable", "Hindley-Milner programs can be elaborated into System F terms"]
  answer: [A, B, D]
  solution: |
    1. A is true: impredicativity lets $x$ be instantiated at its own type.
    2. B is true: Girard's theorem, proved with reducibility candidates.
    3. C is false: Wells (1994) proved typability and type checking without annotations undecidable.
    4. D is true: put a Λ at each let-generalisation and a type application at each instantiation.
- q: "A total function $f$ has type $\\forall \\alpha.\\, \\alpha \\to \\alpha \\to \\alpha$. What can it be?"
  options: ["Only $\\Lambda\\alpha.\\,\\lambda x\\,y.\\, x$", "Only the two projections, returning the first or the second argument", "Any function that compares $x$ and $y$ and returns the larger", "Infinitely many different functions"]
  answer: B
  solution: |
    1. Parametricity: $f$ cannot inspect its arguments or build new values of an unknown type $\alpha$, so it must return one of them, and the choice cannot depend on them.
    2. Hence $f$ is $\lambda x\, y.\, x$ or $\lambda x\, y.\, y$: the Church booleans. **B**.
    3. A misses one. C needs a comparison on $\alpha$, which an unconstrained type variable does not provide. D is false by the free theorem (and lesson 3's enumeration found exactly two normal inhabitants).
:::

## Exercises

:::exercise [easy] Capture-avoiding type substitution
Implement `tsubst(T, a, S)`, computing $T[a := S]$ for types built from base strings, `("tvar", a)`, `("->", A, B)` and
`("forall", a, B)`. When a binder would capture a free variable of `S`, rename it by appending `'` until the name is
fresh (not free in `S` or in the body).

```python starter
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()

def tsubst(T, a, S):
    pass
```

```python tests
TV = lambda a: ("tvar", a)
ar = lambda A, B: ("->", A, B)
assert tsubst(TV("a"), "a", "Nat") == "Nat"
assert tsubst(ar(TV("a"), TV("b")), "a", "Bool") == ar("Bool", TV("b"))
assert tsubst(("forall", "a", TV("a")), "a", "Nat") == ("forall", "a", TV("a")), "a is bound: no change"
assert tsubst(("forall", "b", ar(TV("a"), TV("b"))), "a", "Nat") == ("forall", "b", ar("Nat", TV("b")))
r = tsubst(("forall", "b", ar(TV("a"), TV("b"))), "a", TV("b"))
assert r == ("forall", "b'", ar(TV("b"), TV("b'"))), f"must rename the binder, got {r}"
r2 = tsubst(("forall", "b", ar(TV("a"), ar(TV("b"), TV("b'")))), "a", TV("b"))
assert r2[1] not in ("b", "b'"), "the new name must not clash with a free variable of the body"
assert ftv(r2) == {"b", "b'"}
```

:::solution
```python
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()

def tsubst(T, a, S):
    match T:
        case ("tvar", b):
            return S if b == a else T
        case ("->", A, B):
            return ("->", tsubst(A, a, S), tsubst(B, a, S))
        case ("forall", b, B):
            if b == a:
                return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B):
                    c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return ("forall", b, tsubst(B, a, S))
        case _:
            return T
```
This is lesson 1's capture-avoiding substitution, one level up. The fresh name must avoid the free variables of `S`
(or it would capture them) **and** of the body (or the renaming itself would capture a free variable such as `b'` in
the last test).
:::
:::

:::exercise [easy] Polymorphic programs
Using the System F checker in the starter, write closed terms with these types (up to renaming of bound variables):

1. `compose`: $\forall \alpha.\, \forall \beta.\, \forall \gamma.\, (\alpha \to \beta) \to (\beta \to \gamma) \to \alpha \to \gamma$
2. `flip`: $\forall \alpha.\, \forall \beta.\, \forall \gamma.\, (\alpha \to \beta \to \gamma) \to \beta \to \alpha \to \gamma$
3. `cnot`: $\mathsf{CBool} \to \mathsf{CBool}$, Church negation, where $\mathsf{CBool} = \forall \alpha.\, \alpha \to \alpha \to \alpha$
4. `poly_pair`: $(\forall \alpha.\, \alpha \to \alpha) \to \mathsf{Nat} \to \mathsf{Bool} \to \mathsf{Nat}$, which must use its first
   argument at **both** $\mathsf{Nat}$ and $\mathsf{Bool}$ (the tests check that both instantiations occur).

```python starter
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()
def tsubst(T, a, S):
    match T:
        case ("tvar", b): return S if b == a else T
        case ("->", A, B): return ("->", tsubst(A, a, S), tsubst(B, a, S))
        case ("forall", b, B):
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return ("forall", b, tsubst(B, a, S))
        case _: return T
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case ("->", A1, B1), ("->", A2, B2): return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case ("forall", a, B1), ("forall", b, B2): return alpha_eq(B1, B2, ((a, b),) + env)
        case _: return T == U
def typeof(tvars, ctx, t):
    match t:
        case "0": return "Nat"
        case "true" | "false": return "Bool"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b):
            assert ftv(A) <= tvars, "type variable out of scope"
            return ("->", A, typeof(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(tvars, ctx, f), typeof(tvars, ctx, a)
            assert F[0] == "->" and alpha_eq(F[1], A), "bad application"
            return F[2]
        case ("tlam", a, b): return ("forall", a, typeof(tvars | {a}, ctx, b))
        case ("tapp", f, S):
            F = typeof(tvars, ctx, f); assert F[0] == "forall", "not polymorphic"
            return tsubst(F[2], F[1], S)
    raise AssertionError(f"not a term {t}")

V, TV = (lambda x: ("var", x)), (lambda a: ("tvar", a))
ar = lambda A, B: ("->", A, B)
a, b, c = TV("a"), TV("b"), TV("c")
CBool = ("forall", "a", ar(a, ar(a, a)))

compose = None
flip = None
cnot = None
poly_pair = None
```

```python tests
def F3(T): return ("forall", "a", ("forall", "b", ("forall", "c", T)))
assert alpha_eq(typeof(set(), {}, compose), F3(ar(ar(a, b), ar(ar(b, c), ar(a, c)))))
assert alpha_eq(typeof(set(), {}, flip), F3(ar(ar(a, ar(b, c)), ar(b, ar(a, c)))))
assert alpha_eq(typeof(set(), {}, cnot), ar(CBool, CBool))
assert alpha_eq(typeof(set(), {}, poly_pair), ar(("forall", "a", ar(a, a)), ar("Nat", ar("Bool", "Nat"))))
def tapps(t):
    if not isinstance(t, tuple): return []
    here = [t[2]] if t[0] == "tapp" else []
    return here + [x for k in t[1:] for x in tapps(k)]
assert "Nat" in tapps(poly_pair) and "Bool" in tapps(poly_pair), "use the argument at Nat and at Bool"
```

:::solution
```python
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()
def tsubst(T, a, S):
    match T:
        case ("tvar", b): return S if b == a else T
        case ("->", A, B): return ("->", tsubst(A, a, S), tsubst(B, a, S))
        case ("forall", b, B):
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return ("forall", b, tsubst(B, a, S))
        case _: return T
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case ("->", A1, B1), ("->", A2, B2): return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case ("forall", a, B1), ("forall", b, B2): return alpha_eq(B1, B2, ((a, b),) + env)
        case _: return T == U
def typeof(tvars, ctx, t):
    match t:
        case "0": return "Nat"
        case "true" | "false": return "Bool"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b):
            assert ftv(A) <= tvars, "type variable out of scope"
            return ("->", A, typeof(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(tvars, ctx, f), typeof(tvars, ctx, a)
            assert F[0] == "->" and alpha_eq(F[1], A), "bad application"
            return F[2]
        case ("tlam", a, b): return ("forall", a, typeof(tvars | {a}, ctx, b))
        case ("tapp", f, S):
            F = typeof(tvars, ctx, f); assert F[0] == "forall", "not polymorphic"
            return tsubst(F[2], F[1], S)
    raise AssertionError(f"not a term {t}")

V, TV = (lambda x: ("var", x)), (lambda a: ("tvar", a))
ar = lambda A, B: ("->", A, B)
a, b, c = TV("a"), TV("b"), TV("c")
CBool = ("forall", "a", ar(a, ar(a, a)))

def L3(t): return ("tlam", "a", ("tlam", "b", ("tlam", "c", t)))
compose = L3(("lam", "f", ar(a, b), ("lam", "g", ar(b, c), ("lam", "x", a,
              ("app", V("g"), ("app", V("f"), V("x")))))))
flip = L3(("lam", "f", ar(a, ar(b, c)), ("lam", "y", b, ("lam", "x", a,
              ("app", ("app", V("f"), V("x")), V("y"))))))
cnot = ("lam", "p", CBool, ("tlam", "a", ("lam", "t", a, ("lam", "f", a,
              ("app", ("app", ("tapp", V("p"), a), V("f")), V("t"))))))
poly_pair = ("lam", "i", ("forall", "a", ar(a, a)), ("lam", "n", "Nat", ("lam", "q", "Bool",
              ("app", ("lam", "_", "Bool", ("app", ("tapp", V("i"), "Nat"), V("n"))),
                      ("app", ("tapp", V("i"), "Bool"), V("q"))))))
```
`cnot p` must itself be a `CBool`, so it starts with `Λa. λt f.` and asks `p`, instantiated at the same `a`, to choose
between `f` and `t`, swapped. In `poly_pair`, the language has no pairs or sequencing, so we use the `Bool` result by
passing it to a function that ignores it; the point is that one argument, `i`, is instantiated at two types inside
one body. In HM that requires `i` to be `let`-bound; as a **parameter** it needs the rank-2 type that only System F
(or annotations) provides.
:::
:::

:::exercise [medium] Type equality up to renaming
Write `alpha_eq(T, U)`: are two System F types equal up to renaming of bound type variables? Do not rename by string
manipulation; track which binders correspond. Free variables must match by name.

```python starter
def alpha_eq(T, U):
    pass
```

```python tests
TV = lambda a: ("tvar", a)
ar = lambda A, B: ("->", A, B)
F = lambda a, B: ("forall", a, B)
assert alpha_eq(F("a", ar(TV("a"), TV("a"))), F("b", ar(TV("b"), TV("b"))))
assert not alpha_eq(F("a", ar(TV("a"), TV("a"))), F("b", ar(TV("b"), TV("a"))))
assert alpha_eq(F("a", F("b", ar(TV("a"), TV("b")))), F("b", F("a", ar(TV("b"), TV("a")))))
assert not alpha_eq(F("a", F("b", ar(TV("a"), TV("b")))), F("a", F("b", ar(TV("b"), TV("a")))))
assert alpha_eq(ar(TV("c"), "Nat"), ar(TV("c"), "Nat")), "free variables compare by name"
assert not alpha_eq(TV("c"), TV("d"))
assert not alpha_eq(F("a", TV("c")), F("c", TV("c"))), "a bound c is not the free c"
assert alpha_eq(F("a", F("a", TV("a"))), F("x", F("y", TV("y")))), "inner binder shadows"
assert not alpha_eq(F("a", F("a", TV("a"))), F("x", F("y", TV("x"))))
assert not alpha_eq("Nat", "Bool") and alpha_eq("Bool", "Bool")
```

:::hint
Carry a list of pairs of corresponding binder names, innermost first. Under two `forall`s, push `(a, b)`. At two
variables, scan the list from the innermost: the first pair mentioning **either** name decides, and it must be the
pair `(a, b)` exactly. If neither name is bound, they are free and must be equal.
:::

:::solution
```python
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:                       # innermost binding first
                if x == a or y == b:
                    return x == a and y == b
            return a == b                          # both free
        case ("->", A1, B1), ("->", A2, B2):
            return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case ("forall", a, B1), ("forall", b, B2):
            return alpha_eq(B1, B2, ((a, b),) + env)
        case _:
            return T == U
```
Scanning innermost first handles shadowing: in $\forall a.\, \forall a.\, a$ the variable refers to the inner binder,
which is paired with $y$ in $\forall x.\, \forall y.\, y$. The check "the first pair mentioning either name" catches
the asymmetric case where $a$ is bound on one side but its partner is bound elsewhere or free. This is the same
information a de Bruijn representation would encode: comparing the two types in de Bruijn form is an equivalent
solution.
:::
:::

:::exercise [medium] Testing free theorems
Every function $r : \forall \alpha\, \beta.\, (\alpha \to \beta) \to \mathsf{List}\ \alpha \to \mathsf{List}\ \beta$ satisfies
the free theorem $\mathsf{map}\ g \circ r\ f = r\,(g \circ f)$ for all $f$, $g$. Write `respects_free_theorem(r)` that
tests the law on random lists of integers and random $f$, $g$ from a pool you choose, and returns `False` as soon as it
finds a counterexample. Then decide which of the given candidates are genuinely parametric.

```python starter
import random

def respects_free_theorem(r, trials=300):
    pass

candidates = {
    "map":          lambda f, xs: [f(x) for x in xs],
    "map reversed": lambda f, xs: [f(x) for x in reversed(xs)],
    "map twice":    lambda f, xs: [f(x) for x in xs] * 2,
    "dedupe":       lambda f, xs: list(dict.fromkeys(f(x) for x in xs)),
    "drop zeros":   lambda f, xs: [f(x) for x in xs if f(x) != 0],
}
parametric = set()     # the names of the candidates that pass
```

```python tests
random.seed(1)
assert respects_free_theorem(candidates["map"])
assert respects_free_theorem(candidates["map reversed"])
assert respects_free_theorem(candidates["map twice"])
assert not respects_free_theorem(candidates["dedupe"]), "dedupe compares results with =="
assert not respects_free_theorem(candidates["drop zeros"]), "drop zeros inspects results"
assert parametric == {"map", "map reversed", "map twice"}
```

:::hint
Use a pool of functions that are not injective and that can map non-zero numbers to zero, such as `lambda x: x % 3`,
`lambda x: x // 2`, `lambda x: 0` and `lambda x: x - 1`: a non-parametric function shows itself when $g$ merges or
changes values that it inspected.
:::

:::solution
```python
import random

def respects_free_theorem(r, trials=300):
    pool = [lambda x: x % 3, lambda x: x // 2, lambda x: 0, lambda x: x - 1, lambda x: 2 * x, lambda x: -x]
    for _ in range(trials):
        xs = [random.randint(-4, 6) for _ in range(random.randint(0, 6))]
        f, g = random.choice(pool), random.choice(pool)
        left = [g(y) for y in r(f, xs)]
        right = r(lambda x: g(f(x)), xs)
        if left != right:
            return False
    return True

candidates = {
    "map":          lambda f, xs: [f(x) for x in xs],
    "map reversed": lambda f, xs: [f(x) for x in reversed(xs)],
    "map twice":    lambda f, xs: [f(x) for x in xs] * 2,
    "dedupe":       lambda f, xs: list(dict.fromkeys(f(x) for x in xs)),
    "drop zeros":   lambda f, xs: [f(x) for x in xs if f(x) != 0],
}
parametric = {name for name, r in candidates.items() if respects_free_theorem(r)}
```
The parametric candidates only *move* the results of `f` around, so post-composing `g` commutes with them. `dedupe`
compares elements of type $\beta$ for equality: with $g = \lambda x.\, 0$ it merges values that the left side kept
apart. `drop zeros` inspects them. Both secretly need an equality on $\beta$, so their honest type carries a
constraint (Haskell's `Eq b =>`), and their free theorem only holds for injective $g$. A random test cannot prove the
theorem, but a single counterexample disproves parametricity.
:::
:::

:::exercise [hard] Existential types
Extend a System F checker with products and existential types: `("pair", t1, t2)`, `("fst", t)`, `("snd", t)` with
type `("*", A, B)`; `("pack", S, t, E)` for $\{{*}S, t\} \mathbin{\mathsf{as}} E$ with `E = ("exists", a, T)`; and
`("unpack", a, x, t1, t2)` for $\mathsf{let}\ \{a, x\} = t_1\ \mathsf{in}\ t_2$. Implement T-Pack and T-Unpack exactly,
including the side condition that `a` does not occur free in the result type. The starter's `ftv`, `tsubst` and
`alpha_eq` already handle `"*"` and `"exists"`.

```python starter
BINDERS = ("forall", "exists")
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case (q, a, B) if q in BINDERS: return ftv(B) - {a}
        case (_, A, B): return ftv(A) | ftv(B)
        case _: return set()
def tsubst(T, a, S):
    match T:
        case ("tvar", b): return S if b == a else T
        case (q, b, B) if q in BINDERS:
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return (q, b, tsubst(B, a, S))
        case (op, A, B): return (op, tsubst(A, a, S), tsubst(B, a, S))
        case _: return T
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case (q1, a, B1), (q2, b, B2) if q1 == q2 and q1 in BINDERS: return alpha_eq(B1, B2, ((a, b),) + env)
        case (o1, A1, B1), (o2, A2, B2) if o1 == o2: return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case _: return T == U
class TypeErr(Exception): pass

def typeof(tvars, ctx, t):
    match t:
        case "0": return "Nat"
        case "true" | "false": return "Bool"
        case ("succ", a):
            if typeof(tvars, ctx, a) != "Nat": raise TypeErr("succ needs Nat")
            return "Nat"
        case ("var", x):
            if x not in ctx: raise TypeErr(f"unbound {x}")
            return ctx[x]
        case ("lam", x, A, b):
            if not ftv(A) <= tvars: raise TypeErr("type variable out of scope")
            return ("->", A, typeof(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(tvars, ctx, f), typeof(tvars, ctx, a)
            if not (isinstance(F, tuple) and F[0] == "->" and alpha_eq(F[1], A)): raise TypeErr("bad application")
            return F[2]
        case ("tlam", a, b): return ("forall", a, typeof(tvars | {a}, ctx, b))
        case ("tapp", f, S):
            F = typeof(tvars, ctx, f)
            if not (isinstance(F, tuple) and F[0] == "forall"): raise TypeErr("not polymorphic")
            return tsubst(F[2], F[1], S)
        # add pair, fst, snd, pack and unpack
    raise TypeErr(f"not a term {t}")
```

```python tests
V, TV = (lambda x: ("var", x)), (lambda a: ("tvar", a))
ar = lambda A, B: ("->", A, B)
c = TV("c")
Counter = ("exists", "c", ("*", c, ("*", ar(c, c), ar(c, "Nat"))))
nat_impl = ("pack", "Nat", ("pair", "0", ("pair", ("lam", "n", "Nat", ("succ", V("n"))), ("lam", "n", "Nat", V("n")))), Counter)
assert alpha_eq(typeof(set(), {}, nat_impl), Counter)
use = ("unpack", "s", "ops", nat_impl,
       ("app", ("snd", ("snd", V("ops"))), ("app", ("fst", ("snd", V("ops"))), ("fst", V("ops")))))
assert typeof(set(), {}, use) == "Nat", "read (inc init) : Nat"
def rejects(t):
    try:
        typeof(set(), {}, t)
        return False
    except TypeErr:
        return True
assert rejects(("unpack", "s", "ops", nat_impl, ("fst", V("ops")))), "the abstract type must not escape"
assert rejects(("unpack", "s", "ops", nat_impl, ("succ", ("fst", V("ops"))))), "the representation is hidden"
assert rejects(("pack", "Bool", ("pair", "0", ("pair", ("lam", "n", "Nat", V("n")), ("lam", "n", "Nat", V("n")))), Counter)), \
    "the implementation must match the claimed representation"
bool_impl = ("pack", "Bool", ("pair", "false", ("pair", ("lam", "b", "Bool", "true"),
             ("lam", "b", "Bool", "0"))), Counter)
assert alpha_eq(typeof(set(), {}, bool_impl), Counter), "two implementations, one interface"
```

:::hint
T-Pack: check that `t` has type `T[a := S]`, using `alpha_eq`, and return `E`. T-Unpack: type `t1` and make sure it is
an `exists`; type `t2` with the type variable `a` in scope and `x` bound to the body of the existential with its bound
variable replaced by `("tvar", a)`; then reject the result if `a` is free in it.
:::

:::solution
```python
BINDERS = ("forall", "exists")
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case (q, a, B) if q in BINDERS: return ftv(B) - {a}
        case (_, A, B): return ftv(A) | ftv(B)
        case _: return set()
def tsubst(T, a, S):
    match T:
        case ("tvar", b): return S if b == a else T
        case (q, b, B) if q in BINDERS:
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return (q, b, tsubst(B, a, S))
        case (op, A, B): return (op, tsubst(A, a, S), tsubst(B, a, S))
        case _: return T
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case (q1, a, B1), (q2, b, B2) if q1 == q2 and q1 in BINDERS: return alpha_eq(B1, B2, ((a, b),) + env)
        case (o1, A1, B1), (o2, A2, B2) if o1 == o2: return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case _: return T == U
class TypeErr(Exception): pass

def typeof(tvars, ctx, t):
    match t:
        case "0": return "Nat"
        case "true" | "false": return "Bool"
        case ("succ", a):
            if typeof(tvars, ctx, a) != "Nat": raise TypeErr("succ needs Nat")
            return "Nat"
        case ("var", x):
            if x not in ctx: raise TypeErr(f"unbound {x}")
            return ctx[x]
        case ("lam", x, A, b):
            if not ftv(A) <= tvars: raise TypeErr("type variable out of scope")
            return ("->", A, typeof(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(tvars, ctx, f), typeof(tvars, ctx, a)
            if not (isinstance(F, tuple) and F[0] == "->" and alpha_eq(F[1], A)): raise TypeErr("bad application")
            return F[2]
        case ("tlam", a, b): return ("forall", a, typeof(tvars | {a}, ctx, b))
        case ("tapp", f, S):
            F = typeof(tvars, ctx, f)
            if not (isinstance(F, tuple) and F[0] == "forall"): raise TypeErr("not polymorphic")
            return tsubst(F[2], F[1], S)
        case ("pair", a, b):
            return ("*", typeof(tvars, ctx, a), typeof(tvars, ctx, b))
        case ("fst" | "snd", p):
            P = typeof(tvars, ctx, p)
            if not (isinstance(P, tuple) and P[0] == "*"): raise TypeErr("projection from a non-pair")
            return P[1] if t[0] == "fst" else P[2]
        case ("pack", S, body, E):                                              # T-Pack
            if not (isinstance(E, tuple) and E[0] == "exists"): raise TypeErr("pack needs an existential type")
            if not alpha_eq(typeof(tvars, ctx, body), tsubst(E[2], E[1], S)):
                raise TypeErr("the implementation does not have the interface type at the hidden representation")
            return E
        case ("unpack", a, x, pkg, body):                                       # T-Unpack
            E = typeof(tvars, ctx, pkg)
            if not (isinstance(E, tuple) and E[0] == "exists"): raise TypeErr("unpack needs an existential")
            T = typeof(tvars | {a}, {**ctx, x: tsubst(E[2], E[1], ("tvar", a))}, body)
            if a in ftv(T): raise TypeErr(f"the abstract type {a} escapes its scope")
            return T
    raise TypeErr(f"not a term {t}")
```
Inside the `unpack`, the client sees the operations at the fresh type `s` and can only combine them: `succ (fst ops)`
fails because `s` is not `Nat`, even though the representation happens to be `Nat`. That is **representation
independence**, and it is why the two packages `nat_impl` and `bool_impl` are interchangeable for every client:
parametricity, again, applied to existentials. The escape check stops `fst ops`, of type `s`, from leaking out where
`s` means nothing. ML modules and signatures, Java interfaces with private classes, and Rust's `impl Trait` return
types are all variations on this rule.
:::
:::

:::exercise [hard] Type-passing evaluation
Give System F a small-step, call-by-value semantics **without** erasing types: E-AppAbs, E-App1, E-App2,
E-TAppTAbs and E-TApp, with $\lambda$ and $\Lambda$ both values. E-TAppTAbs needs substitution of a **type** for a type
variable inside a **term**'s annotations: write `tsubst_term(t, a, S)`, renaming a `tlam` binder when it would capture
a free variable of `S` (choose a name not free in `S` and not used anywhere in `t`). Then write `step(t)`. The tests
run Church-numeral programs to values and check preservation at every step.

```python starter
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()
def tsubst(T, a, S):
    match T:
        case ("tvar", b): return S if b == a else T
        case ("->", A, B): return ("->", tsubst(A, a, S), tsubst(B, a, S))
        case ("forall", b, B):
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return ("forall", b, tsubst(B, a, S))
        case _: return T
def subst(t, x, v):
    """Term substitution of a closed value: no capture possible."""
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, A, b): return t if y == x else ("lam", y, A, subst(b, x, v))
        case ("tlam", a, b): return ("tlam", a, subst(b, x, v))
        case ("tapp", f, A): return ("tapp", subst(f, x, v), A)
        case ("app", f, u): return ("app", subst(f, x, v), subst(u, x, v))
        case ("succ", u): return ("succ", subst(u, x, v))
        case _: return t
def is_value(t):
    return t == "0" or (isinstance(t, tuple) and (t[0] in ("lam", "tlam") or (t[0] == "succ" and is_value(t[1]))))

def tsubst_term(t, a, S):
    pass

def step(t):
    pass
```

```python tests
def alpha_eq(T, U, env=()):
    match T, U:
        case ("tvar", a), ("tvar", b):
            for x, y in env:
                if x == a or y == b: return x == a and y == b
            return a == b
        case ("->", A1, B1), ("->", A2, B2): return alpha_eq(A1, A2, env) and alpha_eq(B1, B2, env)
        case ("forall", a, B1), ("forall", b, B2): return alpha_eq(B1, B2, ((a, b),) + env)
        case _: return T == U
def typeof(tvars, ctx, t):
    match t:
        case "0": return "Nat"
        case ("succ", a): assert typeof(tvars, ctx, a) == "Nat"; return "Nat"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof(tvars, {**ctx, x: A}, b))
        case ("app", f, a):
            F, A = typeof(tvars, ctx, f), typeof(tvars, ctx, a)
            assert F[0] == "->" and alpha_eq(F[1], A); return F[2]
        case ("tlam", a, b): return ("forall", a, typeof(tvars | {a}, ctx, b))
        case ("tapp", f, S):
            F = typeof(tvars, ctx, f); assert F[0] == "forall"
            return tsubst(F[2], F[1], S)
V, TV = (lambda x: ("var", x)), (lambda a: ("tvar", a))
ar = lambda A, B: ("->", A, B)
a = TV("a")
CNat = ("forall", "a", ar(ar(a, a), ar(a, a)))
zero = ("tlam", "a", ("lam", "f", ar(a, a), ("lam", "x", a, V("x"))))
succ = ("lam", "n", CNat, ("tlam", "a", ("lam", "f", ar(a, a), ("lam", "x", a,
        ("app", V("f"), ("app", ("app", ("tapp", V("n"), a), V("f")), V("x")))))))
plus = ("lam", "m", CNat, ("lam", "n", CNat, ("app", ("app", ("tapp", V("m"), CNat), succ), V("n"))))
times = ("lam", "m", CNat, ("lam", "n", CNat, ("app", ("app", ("tapp", V("m"), CNat), ("app", plus, V("n"))), zero)))
def church(k):
    t = zero
    for _ in range(k): t = ("app", succ, t)
    return t
to_nat = lambda t: ("app", ("app", ("tapp", t, "Nat"), ("lam", "k", "Nat", ("succ", V("k")))), "0")
def run(t):
    T = typeof(set(), {}, t)
    for _ in range(5000):
        if is_value(t): return t
        t2 = step(t)
        assert t2 is not None, f"stuck at {t}"
        assert alpha_eq(typeof(set(), {}, t2), T), "preservation fails"
        t = t2
def count(v):
    k = 0
    while v != "0": v, k = v[1], k + 1
    return k
assert count(run(to_nat(church(3)))) == 3
assert count(run(to_nat(("app", ("app", plus, church(2)), church(3))))) == 5
assert count(run(to_nat(("app", ("app", times, church(2)), church(3))))) == 6
assert step(("tapp", ("tlam", "a", ("lam", "x", a, V("x"))), "Nat")) == ("lam", "x", "Nat", V("x"))
r = tsubst_term(("tlam", "b", ("lam", "x", ar(TV("a"), TV("b")), V("x"))), "a", TV("b"))
assert r[0] == "tlam" and r[1] != "b", "the binder must be renamed"
assert r[2][2] == ar(TV("b"), TV(r[1])), f"wrong renaming: {r}"
assert tsubst_term(("tlam", "a", ("lam", "x", a, V("x"))), "a", "Nat") == ("tlam", "a", ("lam", "x", a, V("x")))
```

:::hint
`tsubst_term` walks the term: for `lam` substitute in the annotation and the body; for `tapp` in the function and the
type argument; for `tlam b` stop if `b == a`, rename if `b` is free in `S`, then continue. To rename, collect every
type-variable name used in the term (bound or free) so the new name cannot clash. `step` follows lesson 4's pattern
with two more cases: `("tapp", ("tlam", a, b), T)` contracts, otherwise `("tapp", f, T)` steps `f`.
:::

:::solution
```python
def ftv(T):
    match T:
        case ("tvar", a): return {a}
        case ("->", A, B): return ftv(A) | ftv(B)
        case ("forall", a, B): return ftv(B) - {a}
        case _: return set()
def tsubst(T, a, S):
    match T:
        case ("tvar", b): return S if b == a else T
        case ("->", A, B): return ("->", tsubst(A, a, S), tsubst(B, a, S))
        case ("forall", b, B):
            if b == a: return T
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | ftv(B): c += "'"
                B, b = tsubst(B, b, ("tvar", c)), c
            return ("forall", b, tsubst(B, a, S))
        case _: return T
def subst(t, x, v):
    match t:
        case ("var", y): return v if y == x else t
        case ("lam", y, A, b): return t if y == x else ("lam", y, A, subst(b, x, v))
        case ("tlam", a, b): return ("tlam", a, subst(b, x, v))
        case ("tapp", f, A): return ("tapp", subst(f, x, v), A)
        case ("app", f, u): return ("app", subst(f, x, v), subst(u, x, v))
        case ("succ", u): return ("succ", subst(u, x, v))
        case _: return t
def is_value(t):
    return t == "0" or (isinstance(t, tuple) and (t[0] in ("lam", "tlam") or (t[0] == "succ" and is_value(t[1]))))

def type_names(t):
    """Every type-variable name mentioned in a term or type, bound or free."""
    match t:
        case ("tvar", a): return {a}
        case ("tlam", a, b) | ("forall", a, b): return {a} | type_names(b)
        case tuple(): return set().union(*(type_names(k) for k in t[1:] if isinstance(k, tuple)))
        case _: return set()

def tsubst_term(t, a, S):
    match t:
        case ("lam", x, A, b): return ("lam", x, tsubst(A, a, S), tsubst_term(b, a, S))
        case ("tapp", f, A): return ("tapp", tsubst_term(f, a, S), tsubst(A, a, S))
        case ("app", f, u): return ("app", tsubst_term(f, a, S), tsubst_term(u, a, S))
        case ("succ", u): return ("succ", tsubst_term(u, a, S))
        case ("tlam", b, body):
            if b == a:
                return t
            if b in ftv(S):
                c = b + "'"
                while c in ftv(S) | type_names(body): c += "'"
                body, b = tsubst_term(body, b, ("tvar", c)), c
            return ("tlam", b, tsubst_term(body, a, S))
        case _:
            return t

def step(t):
    match t:
        case ("app", ("lam", x, _, b), v) if is_value(v): return subst(b, x, v)       # E-AppAbs
        case ("app", f, u) if not is_value(f): return (r := step(f)) and ("app", r, u)  # E-App1
        case ("app", f, u): return (r := step(u)) and ("app", f, r)                     # E-App2
        case ("tapp", ("tlam", a, b), T): return tsubst_term(b, a, T)                   # E-TAppTAbs
        case ("tapp", f, T): return (r := step(f)) and ("tapp", r, T)                   # E-TApp
        case ("succ", u): return (r := step(u)) and ("succ", r)
    return None
```
The tests confirm **preservation** for System F along every step: E-TAppTAbs needs a *type substitution lemma*,
$\Gamma, \alpha \vdash t : T \Rightarrow \Gamma \vdash t[\alpha := S] : T[\alpha := S]$, the type-level twin of lesson 4's
substitution lemma, and our `tsubst_term` is its computational content. Type-passing semantics and erasure agree (types
never influence which branch is taken), which is why compilers can drop types after checking. Languages with run-time
type information, such as C# generics or Java's `instanceof` on erased types, live in the gap between the two.
:::
:::

:::summary
- System F adds type abstraction $\Lambda \alpha.\, t$ and application $t\,[T]$ with universal types $\forall \alpha.\, T$;
  types are equal up to renaming, and type substitution must avoid capture.
- Impredicativity lets $\forall$ range over all types, so self-application and typed Church encodings of booleans,
  numbers, pairs and lists are expressible; System F is still strongly normalising (Girard).
- Parametricity: a polymorphic function cannot inspect its type argument, so its type yields free theorems such as
  "$\forall \alpha.\, \alpha \to \alpha$ is the identity" and "list functions commute with map".
- Full inference for System F is undecidable (Wells); Hindley-Milner restricts to rank-1 schemes with let-generalisation
  and elaborates into System F by inserting $\Lambda$s and type applications.
- Existential types model abstract data types: pack hides a representation, unpack uses it abstractly, and the abstract
  type may not escape.
:::
