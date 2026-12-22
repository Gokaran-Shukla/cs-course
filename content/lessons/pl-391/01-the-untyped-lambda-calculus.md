---
title: "The untyped lambda calculus"
minutes: 120
objectives:
  - "Read and write lambda terms, and identify free and bound variables"
  - "Perform capture-avoiding substitution and beta reduction, by hand and in code"
  - "Compare reduction strategies and explain confluence and normal forms"
  - "Encode booleans, numbers, pairs and recursion using nothing but functions"
  - "Represent terms with de Bruijn indices and explain why implementations use them"
---

Open the intermediate language that the Glasgow Haskell Compiler uses internally and you will find a lambda calculus
with types added. Look at how OCaml, Scheme, Lean or the JavaScript you write with arrow functions are defined and
you will find the same thing underneath. Yet the core language has only **three** constructs: variables, functions
of one argument, and application. There are no numbers, no `if`, no loops, no recursion. In 1936 Alonzo Church
proposed this tiny language as a definition of "computable", and Alan Turing soon showed it computes exactly what his
machines compute. How can three constructs be enough to write factorial? And what, precisely, does it mean to
"run" a function call? This lesson answers both questions, and builds the reducer that the rest of the module
extends with types.

## Syntax: three constructs

A **lambda term** is built from this grammar, where $x$ ranges over an infinite set of variable names:

$$
t \;::=\; x \;\mid\; \lambda x.\, t \;\mid\; t\; t
$$

* A **variable** $x$.
* An **abstraction** $\lambda x.\, t$: the function with **parameter** $x$ and **body** $t$. In Python,
  `lambda x: t`.
* An **application** $t_1\, t_2$: the function $t_1$ applied to the argument $t_2$. In Python, `t1(t2)`.

Two conventions keep terms readable. Application associates to the **left**, so $f\,a\,b$ means $(f\,a)\,b$.
The body of a $\lambda$ extends as far **right** as possible, so $\lambda x.\, x\, y$ means $\lambda x.\,(x\,y)$,
not $(\lambda x.\, x)\, y$. We also abbreviate $\lambda x.\, \lambda y.\, t$ as $\lambda x\, y.\, t$. A function of
two arguments is simply a function that returns a function: **currying**, which you met in pl-290.

In $\lambda x.\, t$ the $\lambda$ **binds** $x$ in $t$. An occurrence of a variable is **bound** if it sits inside
a $\lambda$ that binds it, and **free** otherwise. The set of free variables is defined by recursion on the term:

$$
\mathrm{FV}(x) = \{x\} \qquad
\mathrm{FV}(\lambda x.\, t) = \mathrm{FV}(t) \setminus \{x\} \qquad
\mathrm{FV}(t_1\, t_2) = \mathrm{FV}(t_1) \cup \mathrm{FV}(t_2)
$$

A term with no free variables is **closed**, also called a **combinator**. In $\lambda x.\, x\, y$, the $x$ is bound
and $y$ is free. Note that "free" describes an *occurrence*: in $(\lambda x.\, x)\, x$ the first $x$ is bound and the
second is free.

We represent terms as nested tuples: `("var", x)`, `("lam", x, body)` and `("app", f, a)`. The block below is the
core we use throughout the lesson: a parser that accepts `λ` or a backslash, a printer, and `free_vars`.

```python run
import re

def parse(src):
    toks = re.findall(r"[λ\\.()]|[A-Za-z_][A-Za-z0-9_']*", src)
    pos = 0
    def peek(): return toks[pos] if pos < len(toks) else None
    def eat(expected=None):
        nonlocal pos
        tok = toks[pos]; pos += 1
        assert expected is None or tok == expected, f"expected {expected}, got {tok}"
        return tok
    def term():                                   # a λ extends as far right as possible
        if peek() in ("λ", "\\"):
            eat(); params = []
            while peek() != ".": params.append(eat())
            eat(".")
            body = term()
            for x in reversed(params): body = ("lam", x, body)
            return body
        t = atom()
        while peek() not in (None, ")"):          # application associates to the left
            t = ("app", t, term() if peek() in ("λ", "\\") else atom())
        return t
    def atom():
        if peek() == "(":
            eat("("); t = term(); eat(")"); return t
        return ("var", eat())
    t = term()
    assert pos == len(toks), "trailing input"
    return t

def show(t):
    match t:
        case ("var", x): return x
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a):
            fs = f"({show(f)})" if f[0] == "lam" else show(f)
            return fs + " " + (show(a) if a[0] == "var" else f"({show(a)})")

def free_vars(t):
    match t:
        case ("var", x): return {x}
        case ("lam", x, b): return free_vars(b) - {x}
        case ("app", f, a): return free_vars(f) | free_vars(a)

for src in ["λx. x y", "(λx. x) x", "λf x. f (f x)", "f a b", "f (a b)"]:
    t = parse(src)
    print(f"{src:16} parses as {t}")
    print(f"{'':16} prints as {show(t)!r}, free variables {sorted(free_vars(t))}")
```

The printer adds exactly the parentheses the conventions need, so `f a b` and `f (a b)` come out differently, just as
they should.

## Substitution without capture

Calling a function means replacing its parameter by the argument. Write $t[x := s]$ for **substitution**: $t$ with
every *free* occurrence of $x$ replaced by $s$. The naive definition goes wrong in one place. Consider

$$
(\lambda y.\, x)[x := y]
$$

Replacing blindly gives $\lambda y.\, y$, the identity function. But $\lambda y.\, x$ was a **constant** function
that ignores its argument and returns whatever $x$ is. The free $y$ we substituted has been **captured** by the
binder $\lambda y$, and the meaning has changed.

The fix rests on the observation that bound names do not matter: $\lambda y.\, x$ and $\lambda z.\, x$ are the same
function. Two terms that differ only in the names of bound variables are **alpha-equivalent** ($\alpha$-equivalent),
and we treat them as equal. So before substituting under a binder whose name would capture, we **rename** the binder
to a fresh name. **Capture-avoiding substitution** is:

$$
\begin{aligned}
x[x := s] &= s \\
y[x := s] &= y \quad (y \ne x)\\
(t_1\, t_2)[x := s] &= t_1[x := s]\;\, t_2[x := s]\\
(\lambda x.\, t)[x := s] &= \lambda x.\, t \quad \text{(}x\text{ is shadowed: stop)}\\
(\lambda y.\, t)[x := s] &= \lambda y.\, t[x := s] \quad (y \ne x,\ y \notin \mathrm{FV}(s))\\
(\lambda y.\, t)[x := s] &= \lambda z.\, t[y := z][x := s] \quad (y \in \mathrm{FV}(s),\ z \text{ fresh})
\end{aligned}
$$

"Fresh" means not free in $s$ or $t$ and not $x$. The definition is by recursion on the size of $t$, and renaming does
not change size, so it terminates.

```python run
def free_vars(t):
    match t:
        case ("var", x): return {x}
        case ("lam", x, b): return free_vars(b) - {x}
        case ("app", f, a): return free_vars(f) | free_vars(a)

def fresh(x, avoid):
    i = 1
    while f"{x}{i}" in avoid: i += 1
    return f"{x}{i}"

def subst(t, x, s):
    """t[x := s], renaming bound variables to avoid capture."""
    match t:
        case ("var", y): return s if y == x else t
        case ("app", f, a): return ("app", subst(f, x, s), subst(a, x, s))
        case ("lam", y, b):
            if y == x: return t                                  # x is shadowed
            if y in free_vars(s):                                # y would capture: rename it
                z = fresh(y, free_vars(s) | free_vars(b) | {x})
                b, y = subst(b, y, ("var", z)), z
            return ("lam", y, subst(b, x, s))

const = ("lam", "y", ("var", "x"))                               # λy. x
print(subst(const, "x", ("var", "y")))                           # λy1. y : still constant
print(subst(("lam", "x", ("var", "x")), "x", ("var", "z")))      # λx. x : x was shadowed
print(subst(("app", ("var", "x"), ("lam", "x", ("var", "x"))), "x", ("var", "w")))
```

The last line shows that only the *free* $x$ is replaced: the $x$ under $\lambda x$ belongs to that inner function.

:::example Substituting under two binders
**Problem.** Compute $(\lambda y.\, \lambda z.\, x\, y\, z)[x := y\, z]$.

**Plan.** Walk inward. At each binder, check whether its name is free in $s = y\,z$, whose free variables are
$\{y, z\}$. Both binders clash.

**Solution.**

1. The outer binder is $y$, which is free in $s$. Rename it to a fresh name, say $y_1$: the term becomes
   $\lambda y_1.\, \lambda z.\, x\, y_1\, z$.
2. Continue inside. The next binder $z$ is also free in $s$. Rename it to $z_1$:
   $\lambda y_1.\, \lambda z_1.\, x\, y_1\, z_1$.
3. Now replace the free $x$: $\lambda y_1.\, \lambda z_1.\, (y\, z)\, y_1\, z_1$.

**Check.** The original term was "a function of two arguments that passes them both to $x$". The result is "a
function of two arguments that passes them both to $y\,z$", where $y$ and $z$ are still the outer, free ones. Without
the renaming we would have produced $\lambda y.\, \lambda z.\, y\, z\, y\, z$, in which the argument's $y$ and $z$ have
been captured: a different function.
:::

## Beta reduction, normal forms and strategies

The single computation rule of the lambda calculus is **beta reduction**:

$$
(\lambda x.\, t)\; s \;\longrightarrow_\beta\; t[x := s]
$$

A term of the form $(\lambda x.\, t)\, s$ is a **redex** (reducible expression). Beta reduction may happen anywhere
inside a term, including under a $\lambda$; this unrestricted relation is **full beta reduction**. We write
$\to_\beta^*$ for zero or more steps. A term with no redex is in **normal form**: it is the "answer".

Three famous terms show the range of behaviour:

| Term | Name | Behaviour |
|---|---|---|
| $I = \lambda x.\, x$ | identity | already normal |
| $\Omega = (\lambda x.\, x\, x)\,(\lambda x.\, x\, x)$ | omega | reduces to itself forever: no normal form |
| $K\, I\, \Omega$ where $K = \lambda x\, y.\, x$ | | has normal form $I$, but also an infinite reduction |

The third line is the interesting one. If we reduce $\Omega$ first we loop forever; if we reduce the outer redexes
first, $K\,I\,\Omega \to (\lambda y.\, I)\,\Omega \to I$, and $\Omega$ is thrown away. So **which** redex we reduce
matters for termination. Does it matter for the *answer*?

:::theorem Church-Rosser (confluence)
If $t \to_\beta^* u_1$ and $t \to_\beta^* u_2$, then there is a term $v$ with $u_1 \to_\beta^* v$ and
$u_2 \to_\beta^* v$. Consequently a term has **at most one** normal form, up to alpha-equivalence.
:::

The proof (Church and Rosser, 1936; the standard modern proof uses Tait and Martin-Löf's **parallel reduction**)
is in Pierce's *Types and Programming Languages* and in Barendregt's *The Lambda Calculus*. The consequence is that
reduction order cannot change the answer, only whether you reach it. A **reduction strategy** fixes the order:

| Strategy | Which redex next | Reduces under λ? | Used by |
|---|---|---|---|
| **normal order** | leftmost, outermost | yes | proof assistants' normalisers |
| **call-by-name** | leftmost, outermost | no | Algol 60 parameters; the idea behind laziness |
| **call-by-value** | leftmost, outermost *whose argument is a value* | no | OCaml, Scheme, Python, JavaScript |
| **applicative order** | leftmost, innermost | yes | |

A **value**, in call-by-value, is a $\lambda$-abstraction: functions are the only results. A term whose head is
a $\lambda$, or a variable applied to arguments, is in **weak head normal form**; call-by-name and call-by-value stop
there, without looking inside function bodies. The **standardisation theorem** guarantees that normal order finds the
normal form whenever one exists, which is why we use it for our reducer.

```python run
import re
def parse(src):
    toks = re.findall(r"[λ\\.()]|[A-Za-z_][A-Za-z0-9_']*", src); pos = 0
    def peek(): return toks[pos] if pos < len(toks) else None
    def eat():
        nonlocal pos; pos += 1; return toks[pos - 1]
    def term():
        if peek() in ("λ", "\\"):
            eat(); ps = []
            while peek() != ".": ps.append(eat())
            eat(); b = term()
            for x in reversed(ps): b = ("lam", x, b)
            return b
        t = atom()
        while peek() not in (None, ")"): t = ("app", t, term() if peek() in ("λ", "\\") else atom())
        return t
    def atom():
        if peek() == "(":
            eat(); t = term(); eat(); return t
        return ("var", eat())
    return term()
def show(t):
    match t:
        case ("var", x): return x
        case ("lam", x, b): return f"λ{x}. {show(b)}"
        case ("app", f, a):
            return (f"({show(f)})" if f[0] == "lam" else show(f)) + " " + (show(a) if a[0] == "var" else f"({show(a)})")
def free_vars(t):
    match t:
        case ("var", x): return {x}
        case ("lam", x, b): return free_vars(b) - {x}
        case ("app", f, a): return free_vars(f) | free_vars(a)
def fresh(x, avoid):
    i = 1
    while f"{x}{i}" in avoid: i += 1
    return f"{x}{i}"
def subst(t, x, s):
    match t:
        case ("var", y): return s if y == x else t
        case ("app", f, a): return ("app", subst(f, x, s), subst(a, x, s))
        case ("lam", y, b):
            if y == x: return t
            if y in free_vars(s):
                z = fresh(y, free_vars(s) | free_vars(b) | {x}); b, y = subst(b, y, ("var", z)), z
            return ("lam", y, subst(b, x, s))

def step(t):
    """One normal-order step: contract the leftmost-outermost redex. None if t is normal."""
    match t:
        case ("app", ("lam", x, b), a): return subst(b, x, a)
        case ("app", f, a):
            f2 = step(f)
            if f2 is not None: return ("app", f2, a)
            a2 = step(a)
            return None if a2 is None else ("app", f, a2)
        case ("lam", x, b):
            b2 = step(b)
            return None if b2 is None else ("lam", x, b2)
        case _: return None

def normalise(t, limit=10_000, trace=False):
    for n in range(limit):
        if trace: print(f"  {n:2}: {show(t)}")
        t2 = step(t)
        if t2 is None: return t
        t = t2
    raise RuntimeError(f"no normal form within {limit} steps")

normalise(parse("(λx y. x) (λx. x) ((λx. x x) (λx. x x))"), trace=True)
print("Ω on its own:")
try:
    normalise(parse("(λx. x x) (λx. x x)"), limit=5, trace=True)
except RuntimeError as e:
    print("  ", e)
```

Normal order discards $\Omega$ unevaluated in two steps, while $\Omega$ alone steps to itself forever. Under
applicative order, $K\,I\,\Omega$ would also loop, because the innermost redex is inside $\Omega$. Exercise 5 asks you
to build that strategy and watch it happen.

## Programming with nothing but functions

If functions are all we have, data must *be* functions. The idea of **Church encodings** is to represent a value by
what it **does**: by how you would *use* it.

A boolean is used to choose between two things. So make it the chooser:

$$
\mathsf{true} = \lambda t\, f.\, t \qquad \mathsf{false} = \lambda t\, f.\, f \qquad
\mathsf{if} = \lambda b\, t\, f.\, b\, t\, f
$$

A natural number $n$ is used to repeat something $n$ times. So the **Church numeral** $\bar n$ takes a function $f$
and a starting point $x$ and applies $f$ to $x$ exactly $n$ times:

$$
\bar 0 = \lambda f\, x.\, x \qquad \bar 1 = \lambda f\, x.\, f\, x \qquad \bar 2 = \lambda f\, x.\, f\,(f\, x)
\qquad \bar n = \lambda f\, x.\, f^{n}\, x
$$

Arithmetic follows from that reading:

$$
\begin{aligned}
\mathsf{succ} &= \lambda n\, f\, x.\, f\,(n\, f\, x) && \text{one more } f \text{ after } n \text{ of them}\\
\mathsf{plus} &= \lambda m\, n.\, m\; \mathsf{succ}\; n && \text{apply succ } m \text{ times to } n\\
\mathsf{times} &= \lambda m\, n.\, m\,(\mathsf{plus}\, n)\, \bar 0 && \text{add } n,\ m \text{ times, to } 0\\
\mathsf{iszero} &= \lambda n.\, n\,(\lambda z.\, \mathsf{false})\; \mathsf{true} && \text{any application of } f \text{ gives false}
\end{aligned}
$$

A **pair** is used by handing both components to a consumer: $\mathsf{pair} = \lambda a\, b\, s.\, s\, a\, b$, with
$\mathsf{fst} = \lambda p.\, p\, \mathsf{true}$ and $\mathsf{snd} = \lambda p.\, p\, \mathsf{false}$.

The predecessor is the one hard case. Church himself could not find it; Stephen Kleene found it, by his own account,
at the dentist's. Iterate on pairs: start from $(\bar 0, \bar 0)$ and $n$ times map $(a, b) \mapsto (b, b + 1)$. After
$n$ steps the pair is $(n - 1, n)$, so take the first component:

$$
\mathsf{pred} = \lambda n.\, \mathsf{fst}\,\big(n\,(\lambda p.\, \mathsf{pair}\,(\mathsf{snd}\, p)\,(\mathsf{succ}\,(\mathsf{snd}\, p)))\,(\mathsf{pair}\, \bar 0\, \bar 0)\big)
$$

The predecessor of $\bar 0$ comes out as $\bar 0$: Church numerals have no negative numbers.

:::example Computing 2 + 3 and 2 × 3 by reduction
**Problem.** Show that $\mathsf{plus}\, \bar 2\, \bar 3$ and $\mathsf{times}\, \bar 2\, \bar 3$ normalise to $\bar 5$
and $\bar 6$, by hand for the first and by machine for both.

**Plan.** Unfold the definitions, then beta-reduce in normal order. To run it, we substitute earlier definitions into
later ones, so that every term is closed, and decode the normal form by counting the $f$'s.

**Solution.**

1. $\mathsf{plus}\, \bar 2\, \bar 3 \to^* \bar 2\; \mathsf{succ}\; \bar 3$, by two beta steps.
2. $\bar 2\; \mathsf{succ}\; \bar 3 \to^* \mathsf{succ}\,(\mathsf{succ}\, \bar 3)$, since $\bar 2$ applies its first
   argument twice.
3. $\mathsf{succ}\, \bar 3 \to \lambda f\, x.\, f\,(\bar 3\, f\, x) \to^* \lambda f\, x.\, f\,(f\,(f\,(f\, x))) = \bar 4$,
   and once more gives $\bar 5$.

```python run
import re
def parse(src):
    toks = re.findall(r"[λ\\.()]|[A-Za-z_][A-Za-z0-9_']*", src); pos = 0
    def peek(): return toks[pos] if pos < len(toks) else None
    def eat():
        nonlocal pos; pos += 1; return toks[pos - 1]
    def term():
        if peek() in ("λ", "\\"):
            eat(); ps = []
            while peek() != ".": ps.append(eat())
            eat(); b = term()
            for x in reversed(ps): b = ("lam", x, b)
            return b
        t = atom()
        while peek() not in (None, ")"): t = ("app", t, term() if peek() in ("λ", "\\") else atom())
        return t
    def atom():
        if peek() == "(":
            eat(); t = term(); eat(); return t
        return ("var", eat())
    return term()
def free_vars(t):
    match t:
        case ("var", x): return {x}
        case ("lam", x, b): return free_vars(b) - {x}
        case ("app", f, a): return free_vars(f) | free_vars(a)
def fresh(x, avoid):
    i = 1
    while f"{x}{i}" in avoid: i += 1
    return f"{x}{i}"
def subst(t, x, s):
    match t:
        case ("var", y): return s if y == x else t
        case ("app", f, a): return ("app", subst(f, x, s), subst(a, x, s))
        case ("lam", y, b):
            if y == x: return t
            if y in free_vars(s):
                z = fresh(y, free_vars(s) | free_vars(b) | {x}); b, y = subst(b, y, ("var", z)), z
            return ("lam", y, subst(b, x, s))
def step(t):
    match t:
        case ("app", ("lam", x, b), a): return subst(b, x, a)
        case ("app", f, a):
            f2 = step(f)
            if f2 is not None: return ("app", f2, a)
            a2 = step(a)
            return None if a2 is None else ("app", f, a2)
        case ("lam", x, b):
            b2 = step(b)
            return None if b2 is None else ("lam", x, b2)
def normalise(t, limit=20_000):
    for n in range(limit):
        t2 = step(t)
        if t2 is None: return t, n
        t = t2
    raise RuntimeError("no normal form within the limit")

defs = {}
def define(name, src):
    t = parse(src)
    for k, v in defs.items(): t = subst(t, k, v)     # inline earlier definitions
    defs[name] = t

def church(n):
    body = ("var", "x")
    for _ in range(n): body = ("app", ("var", "f"), body)
    return ("lam", "f", ("lam", "x", body))

def decode(t):
    """Read a normal form back as a Python int or bool."""
    match t:
        case ("lam", a, ("lam", b, ("var", c))) if c in (a, b) and a != b:
            return True if c == a else "0 or false"     # λt f. t, or λf x. x (both false and 0)
        case ("lam", f, ("lam", x, body)):
            n = 0
            while body != ("var", x):
                assert body[0] == "app" and body[1] == ("var", f), "not a numeral"
                body, n = body[2], n + 1
            return n

for n in range(4): defs[f"c{n}"] = church(n)
define("true", "λt f. t");  define("false", "λt f. f")
define("succ", "λn f x. f (n f x)")
define("plus", "λm n. m succ n")
define("times", "λm n. m (plus n) c0")
define("iszero", "λn. n (λz. false) true")
define("pair", "λa b s. s a b"); define("fst", "λp. p true"); define("snd", "λp. p false")
define("pred", "λn. fst (n (λp. pair (snd p) (succ (snd p))) (pair c0 c0))")

for expr in ["plus c2 c3", "times c2 c3", "pred c3", "pred c0", "iszero c0", "iszero (pred c1)", "iszero c2"]:
    define("_", expr)
    nf, steps = normalise(defs["_"])
    print(f"{expr:18} = {decode(nf)!s:10} ({steps} steps)")
```

**Check.** The machine agrees with the hand calculation, $2 + 3 = 5$ and $2 \times 3 = 6$. Note the last line:
$\mathsf{iszero}\, \bar 2$ normalises to $\lambda t\, f.\, f$, which is *both* $\mathsf{false}$ and $\bar 0$. The same
term means different things depending on how you use it: the untyped calculus has no way to tell a boolean from a
number. That ambiguity is exactly what types, from lesson 3 on, will rule out.
:::

## Recursion without names: fixed points

To define factorial we want to write $\mathit{fact} = \lambda n.\, \mathsf{if}\,(\mathsf{iszero}\, n)\, \bar 1\,
(\mathsf{times}\, n\, (\mathit{fact}\,(\mathsf{pred}\, n)))$, but there is no way to refer to $\mathit{fact}$ inside
its own definition. The trick is to make the recursive call a **parameter**:

$$
F = \lambda r\, n.\, \mathsf{if}\,(\mathsf{iszero}\, n)\, \bar 1\, (\mathsf{times}\, n\,(r\,(\mathsf{pred}\, n)))
$$

Now $\mathit{fact}$ is a function with $F\, \mathit{fact} = \mathit{fact}$: a **fixed point** of $F$. The **Y
combinator** produces fixed points:

$$
Y = \lambda f.\, (\lambda x.\, f\,(x\, x))\,(\lambda x.\, f\,(x\, x))
$$

Check: $Y\, F \to (\lambda x.\, F\,(x\, x))\,(\lambda x.\, F\,(x\, x)) \to F\,\big((\lambda x.\, F\,(x\, x))\,(\lambda x.\, F\,(x\, x))\big)$,
and the argument of that last $F$ is what $Y\,F$ reduced to in one step. So $Y\, F =_\beta F\,(Y\, F)$: every term
has a fixed point. Notice the self-application $x\,x$, the same engine that drives $\Omega$.

Under **call-by-value**, $Y\,F$ loops: the argument $x\,x$ is evaluated before $F$ gets a chance to ignore it. The fix
is to delay the self-application behind a $\lambda$, giving the **Z combinator**
$Z = \lambda f.\, (\lambda x.\, f\,(\lambda v.\, x\, x\, v))\,(\lambda x.\, f\,(\lambda v.\, x\, x\, v))$. This is
**eta expansion**: $\lambda v.\, t\, v$ behaves like $t$ when applied, but is already a value. Python evaluates by
value, so Python needs $Z$:

```python run
Z = lambda f: (lambda x: f(lambda v: x(x)(v)))(lambda x: f(lambda v: x(x)(v)))

F = lambda r: lambda n: 1 if n == 0 else n * r(n - 1)       # no recursion in sight
fact = Z(F)
print([fact(n) for n in range(8)])

# The Y combinator in Python loops: x(x) is evaluated eagerly before f is called.
Y = lambda f: (lambda x: f(x(x)))(lambda x: f(x(x)))
try:
    Y(F)
except RecursionError:
    print("Y(F) under call-by-value: RecursionError, as predicted")
```

:::example Factorial in the pure calculus
**Problem.** Compute $Y\, F\, \bar 3$ in the pure lambda calculus with normal-order reduction, where $F$ is the
factorial functional above, and check that the result is $\bar 6$.

**Plan.** Reuse the definitions of the previous example, define $Y$ and $\mathit{fact} = Y\, F$, and normalise.
Expect thousands of steps: Church arithmetic is unary.

**Solution.**

1. $Y\,F\,\bar 3 \to^* F\,(Y\, F)\,\bar 3$, unfolding the recursion one level.
2. $F\,(Y\,F)\,\bar 3 \to^* \mathsf{if}\,(\mathsf{iszero}\,\bar 3)\,\bar 1\,(\mathsf{times}\,\bar 3\,(Y\,F\,(\mathsf{pred}\,\bar 3)))$.
3. $\mathsf{iszero}\,\bar 3 \to^* \mathsf{false}$, so the $\mathsf{if}$ selects the third argument. Normal order
   never evaluates the discarded branch, so the recursion stops when $n$ reaches $\bar 0$.

```python run
import re
def parse(src):
    toks = re.findall(r"[λ\\.()]|[A-Za-z_][A-Za-z0-9_']*", src); pos = 0
    def peek(): return toks[pos] if pos < len(toks) else None
    def eat():
        nonlocal pos; pos += 1; return toks[pos - 1]
    def term():
        if peek() in ("λ", "\\"):
            eat(); ps = []
            while peek() != ".": ps.append(eat())
            eat(); b = term()
            for x in reversed(ps): b = ("lam", x, b)
            return b
        t = atom()
        while peek() not in (None, ")"): t = ("app", t, term() if peek() in ("λ", "\\") else atom())
        return t
    def atom():
        if peek() == "(":
            eat(); t = term(); eat(); return t
        return ("var", eat())
    return term()
def free_vars(t):
    match t:
        case ("var", x): return {x}
        case ("lam", x, b): return free_vars(b) - {x}
        case ("app", f, a): return free_vars(f) | free_vars(a)
def fresh(x, avoid):
    i = 1
    while f"{x}{i}" in avoid: i += 1
    return f"{x}{i}"
def subst(t, x, s):
    match t:
        case ("var", y): return s if y == x else t
        case ("app", f, a): return ("app", subst(f, x, s), subst(a, x, s))
        case ("lam", y, b):
            if y == x: return t
            if y in free_vars(s):
                z = fresh(y, free_vars(s) | free_vars(b) | {x}); b, y = subst(b, y, ("var", z)), z
            return ("lam", y, subst(b, x, s))
def step(t):
    match t:
        case ("app", ("lam", x, b), a): return subst(b, x, a)
        case ("app", f, a):
            f2 = step(f)
            if f2 is not None: return ("app", f2, a)
            a2 = step(a)
            return None if a2 is None else ("app", f, a2)
        case ("lam", x, b):
            b2 = step(b)
            return None if b2 is None else ("lam", x, b2)
def normalise(t, limit=20_000):
    for n in range(limit):
        t2 = step(t)
        if t2 is None: return t, n
        t = t2
    raise RuntimeError("no normal form within the limit")
defs = {}
def define(name, src):
    t = parse(src)
    for k, v in defs.items(): t = subst(t, k, v)
    defs[name] = t
def numeral(t):
    _, f, (_, x, body) = t
    n = 0
    while body != ("var", x): body, n = body[2], n + 1
    return n

define("c0", "λf x. x"); define("c1", "λf x. f x"); define("c3", "λf x. f (f (f x))")
define("true", "λt f. t"); define("false", "λt f. f"); define("if", "λb t f. b t f")
define("succ", "λn f x. f (n f x)"); define("plus", "λm n. m succ n")
define("times", "λm n. m (plus n) c0"); define("iszero", "λn. n (λz. false) true")
define("pair", "λa b s. s a b"); define("fst", "λp. p true"); define("snd", "λp. p false")
define("pred", "λn. fst (n (λp. pair (snd p) (succ (snd p))) (pair c0 c0))")
define("Y", "λf. (λx. f (x x)) (λx. f (x x))")
define("fact", "Y (λr n. if (iszero n) c1 (times n (r (pred n))))")
define("main", "fact c3")
nf, steps = normalise(defs["main"])
print("fact 3 =", numeral(nf), "after", steps, "beta steps")
```

**Check.** $3! = 6$. The roughly 1,600 steps show why nobody computes with Church numerals in practice: the encoding
is a proof of *expressiveness*, not a sensible implementation. Real languages add numbers and `if` as primitives,
exactly as the next lesson does.
:::

Fixed points make the calculus **Turing complete**: every computable function on numerals is lambda-definable (Church
and Kleene; Turing proved the equivalence with his machines in 1937). The price is the halting problem: whether a term
has a normal form is undecidable. Types will buy decidable termination back, at the cost of forbidding $Y$.

## Names are a nuisance: de Bruijn indices

Fresh names, renaming and alpha-equivalence cause most of the bugs in implementations of binders. Nicolaas de Bruijn,
building the Automath proof checker in the late 1960s, removed names altogether. In **de Bruijn notation** a variable
is a number: how many $\lambda$'s you must cross, going outward, to reach its binder (counting from 0).

| Named | de Bruijn |
|---|---|
| $\lambda x.\, x$ | $\lambda.\, 0$ |
| $\lambda x\, y.\, x$ | $\lambda.\, \lambda.\, 1$ |
| $\lambda f\, x.\, f\,(f\, x)$ | $\lambda.\, \lambda.\, 1\,(1\, 0)$ |
| $\lambda x.\, (\lambda y.\, y\, x)\, x$ | $\lambda.\, (\lambda.\, 0\, 1)\, 0$ |

Now alpha-equivalent terms are **syntactically identical**, so equality is plain structural equality, and there is
nothing to capture. The price is that substitution must **shift** indices when a term moves under binders; Pierce's
*Types and Programming Languages*, chapter 6, gives the shifting rules. Many real implementations, including Lean's
kernel, use de Bruijn **indices** for bound variables, and some use **levels** (counting from the outside in), which
we use for the dependent type checker in lesson 7. Exercise 3 asks you to convert to indices.

:::warning Common mistakes
1. **Misreading the conventions.** $\lambda x.\, x\, y$ is $\lambda x.\,(x\, y)$, and $f\, a\, b$ is $(f\, a)\, b$.
   When in doubt, add the parentheses before reducing.
2. **Naive substitution.** Substituting under a binder without checking capture gives wrong answers that *look*
   plausible. Test every substitution function on $(\lambda y.\, x)[x := y]$.
3. **Substituting for bound occurrences.** $(\lambda x.\, x)[x := s] = \lambda x.\, x$. The inner $x$ is a different
   variable that happens to share a name.
4. **Assuming any order terminates.** Confluence says normal forms are unique, not that every strategy reaches them.
   $K\,I\,\Omega$ normalises under normal order and loops under applicative order.
5. **Using $Y$ in a call-by-value language.** It loops. Use the eta-expanded $Z$.
6. **Reading meaning into normal forms.** $\lambda t\, f.\, f$ is both $\mathsf{false}$ and $\bar 0$. The untyped
   calculus cannot tell them apart.
:::

:::quiz Quick check
- q: "Which variables are free in $\\lambda x.\\, (\\lambda y.\\, x\\, y\\, z)\\, y$?"
  options: ["$x$ and $y$", "$y$ and $z$", "$z$ only", "none: the term is closed"]
  answer: B
  solution: |
    1. The outer $\lambda x$ binds every $x$, so $x$ is not free.
    2. Inside $\lambda y.\, x\, y\, z$ the $y$ is bound, but the final $y$ (the argument) is outside that binder and is free.
    3. Nothing binds $z$, so $z$ is free.
    4. The free set is $\{y, z\}$: **B**. A wrongly counts $x$; C misses the outer $y$; D ignores both.
- q: "What is $(\\lambda y.\\, x\\, y)[x := y]$, using capture-avoiding substitution?"
  options: ["$\\lambda y.\\, y\\, y$", "$\\lambda y_1.\\, y\\, y_1$", "$\\lambda y.\\, x\\, y$", "$\\lambda y_1.\\, y_1\\, y_1$"]
  answer: B
  solution: |
    1. The binder $y$ is free in the substituted term $y$, so it would capture: rename it to a fresh $y_1$, giving $\lambda y_1.\, x\, y_1$.
    2. Now replace $x$ by $y$: $\lambda y_1.\, y\, y_1$, answer **B**.
    3. A is the naive, capturing result (it applies the argument to itself, a different function). C forgets to substitute. D renames the free $y$ as well, which changes which variable is meant.
- q: "Which statements are true of $K\\, I\\, \\Omega$, where $K = \\lambda x\\, y.\\, x$? Select all that apply."
  type: multi
  options: ["It has a normal form, $I$", "Normal-order reduction reaches $I$", "Applicative-order reduction reaches $I$", "Every reduction sequence from it terminates"]
  answer: [A, B]
  solution: |
    1. Reducing the outer redexes: $K\, I\, \Omega \to (\lambda y.\, I)\, \Omega \to I$. So A is true.
    2. Normal order picks the leftmost-outermost redex, which is exactly that sequence: B is true (and the standardisation theorem guarantees it in general).
    3. Applicative order reduces the innermost redex first, which lies inside $\Omega$, and $\Omega \to \Omega$ forever: C is false.
    4. Because one sequence loops, D is false. Confluence guarantees a unique normal form, not termination of every path.
- q: "What does the Church numeral $\\bar 2$ applied to $\\bar 3$, that is $\\bar 2\\, \\bar 3$, normalise to?"
  options: ["$\\bar 5$", "$\\bar 6$", "$\\bar 8$", "$\\bar 9$"]
  answer: D
  solution: |
    1. $\bar 2\, \bar 3 \to \lambda x.\, \bar 3\,(\bar 3\, x)$: apply "three times" twice.
    2. Applying a function "three times, three times" applies it $3 \times 3 = 9$ times. Concretely, $\bar 3\, (\bar 3\, x)$ with $x$ a function $f$ gives $f^9$.
    3. In general $\bar m\, \bar n = \overline{n^m}$, here $3^2 = 9$: **D**. A is addition, B multiplication, C is $2^3$ (the arguments the other way round).
:::

## Exercises

:::exercise [easy] Counting redexes
Write `count_redexes(t)` that returns the number of beta-redexes in a term, anywhere inside it (including inside
other redexes and under $\lambda$). Terms are tuples `("var", x)`, `("lam", x, body)`, `("app", f, a)`.

```python starter
def count_redexes(t):
    # your code here
    pass
```

```python tests
V = lambda x: ("var", x)
L = lambda x, b: ("lam", x, b)
A = lambda f, a: ("app", f, a)
I = L("x", V("x"))
omega = L("x", A(V("x"), V("x")))
assert count_redexes(V("x")) == 0
assert count_redexes(I) == 0
assert count_redexes(A(I, V("y"))) == 1
assert count_redexes(A(omega, omega)) == 1, "Ω has exactly one redex"
assert count_redexes(A(A(L("x", L("y", V("x"))), I), A(omega, omega))) == 2, "K I Ω: the K I redex and the Ω redex"
assert count_redexes(L("z", A(I, A(I, V("z"))))) == 2
assert count_redexes(A(V("f"), A(I, I))) == 1
```

:::solution
```python
def count_redexes(t):
    match t:
        case ("var", _):
            return 0
        case ("lam", _, b):
            return count_redexes(b)
        case ("app", f, a):
            here = 1 if f[0] == "lam" else 0
            return here + count_redexes(f) + count_redexes(a)
```
A redex is an application whose function part is syntactically a $\lambda$. We count the node itself if it is one,
then recurse into **both** children, because redexes nest. In $K\,I\,\Omega = ((\lambda x\, y.\, x)\, I)\, \Omega$
the outer application's function part is an application, not a $\lambda$, so it is not (yet) a redex; it becomes one
after one step.
:::
:::

:::exercise [easy] Church booleans in Python
Python's `lambda` is a call-by-value lambda calculus. Using only one-argument lambdas and the given `TRUE` and
`FALSE` (no `if`, no `and`/`or`, no Python booleans), define `NOT`, `AND`, `OR` and `XOR`, curried:
`AND(p)(q)`.

```python starter
TRUE = lambda t: lambda f: t
FALSE = lambda t: lambda f: f
to_bool = lambda b: b(True)(False)     # only for testing

NOT = None
AND = None
OR = None
XOR = None
```

```python tests
for p in (TRUE, FALSE):
    assert to_bool(NOT(p)) == (not to_bool(p))
    for q in (TRUE, FALSE):
        P, Q = to_bool(p), to_bool(q)
        assert to_bool(AND(p)(q)) == (P and Q), f"AND {P} {Q}"
        assert to_bool(OR(p)(q)) == (P or Q), f"OR {P} {Q}"
        assert to_bool(XOR(p)(q)) == (P != Q), f"XOR {P} {Q}"
```

:::solution
```python
TRUE = lambda t: lambda f: t
FALSE = lambda t: lambda f: f
to_bool = lambda b: b(True)(False)

NOT = lambda p: p(FALSE)(TRUE)
AND = lambda p: lambda q: p(q)(FALSE)
OR = lambda p: lambda q: p(TRUE)(q)
XOR = lambda p: lambda q: p(NOT(q))(q)
```
A Church boolean *is* an `if`: `p(a)(b)` means "if p then a else b". So `NOT p` is "if p then false else true";
`AND p q` is "if p then q else false" (if p is true the answer is whatever q is); `OR p q` is "if p then true else q";
`XOR p q` is "if p then not q else q". Because Python evaluates arguments first, both branches are computed, which is
harmless here because they are values.
:::
:::

:::exercise [medium] Converting to de Bruijn indices
Write `to_debruijn(t)` that converts a closed named term into de Bruijn form: `("var", i)` with an integer index,
`("lam", body)` and `("app", f, a)`. If the term has a free variable, raise `ValueError`.

```python starter
def to_debruijn(t, ctx=()):
    # ctx: names of the enclosing binders, innermost first
    pass
```

```python tests
V = lambda x: ("var", x)
L = lambda x, b: ("lam", x, b)
A = lambda f, a: ("app", f, a)
assert to_debruijn(L("x", V("x"))) == ("lam", ("var", 0))
assert to_debruijn(L("x", L("y", V("x")))) == ("lam", ("lam", ("var", 1)))
two = L("f", L("x", A(V("f"), A(V("f"), V("x")))))
assert to_debruijn(two) == ("lam", ("lam", ("app", ("var", 1), ("app", ("var", 1), ("var", 0)))))
t = L("x", A(L("y", A(V("y"), V("x"))), V("x")))
assert to_debruijn(t) == ("lam", ("app", ("lam", ("app", ("var", 0), ("var", 1))), ("var", 0)))
shadow = L("x", L("x", V("x")))
assert to_debruijn(shadow) == ("lam", ("lam", ("var", 0))), "the inner binder wins"
assert to_debruijn(L("a", V("a"))) == to_debruijn(L("b", V("b"))), "alpha-equivalent terms coincide"
try:
    to_debruijn(L("x", V("y")))
    assert False, "free variable must raise ValueError"
except ValueError:
    pass
```

:::hint
Keep the binder names in a tuple with the innermost first. Under `("lam", x, b)` recurse with `(x,) + ctx`.
A variable's index is the position of its **first** occurrence in `ctx`, which automatically handles shadowing.
:::

:::solution
```python
def to_debruijn(t, ctx=()):
    match t:
        case ("var", x):
            if x not in ctx:
                raise ValueError(f"free variable {x}")
            return ("var", ctx.index(x))
        case ("lam", x, b):
            return ("lam", to_debruijn(b, (x,) + ctx))
        case ("app", f, a):
            return ("app", to_debruijn(f, ctx), to_debruijn(a, ctx))
```
The index counts the binders crossed between the occurrence and its own binder, which is exactly the position of
the name in the innermost-first context. `tuple.index` returns the first match, so a shadowed outer `x` is never
chosen. Since names disappear, alpha-equivalent terms map to identical tuples, which is the whole point.
:::
:::

:::exercise [medium] Church arithmetic in Python
Using Church numerals as Python lambdas, define `TIMES`, `POW` (with `POW(m)(n)` meaning $m^n$) and `IS_ZERO`
(returning a Church boolean). Use only lambdas and the given definitions.

```python starter
ZERO = lambda f: lambda x: x
SUCC = lambda n: lambda f: lambda x: f(n(f)(x))
PLUS = lambda m: lambda n: lambda f: lambda x: m(f)(n(f)(x))
TRUE = lambda t: lambda f: t
FALSE = lambda t: lambda f: f
to_int = lambda n: n(lambda k: k + 1)(0)     # only for testing
to_bool = lambda b: b(True)(False)

def church(k):
    return ZERO if k == 0 else SUCC(church(k - 1))

TIMES = None
POW = None
IS_ZERO = None
```

```python tests
for m in range(5):
    for n in range(4):
        assert to_int(TIMES(church(m))(church(n))) == m * n, f"TIMES {m} {n}"
        assert to_int(POW(church(m))(church(n))) == m ** n, f"POW {m} {n}"
    assert to_bool(IS_ZERO(church(m))) == (m == 0), f"IS_ZERO {m}"
```

:::hint
Multiplication: apply "n times f" m times, so `TIMES = lambda m: lambda n: lambda f: m(n(f))`. For powers, recall
the quiz: $\bar n\, \bar m$ is $m^n$. Mind the order of arguments.
:::

:::solution
```python
ZERO = lambda f: lambda x: x
SUCC = lambda n: lambda f: lambda x: f(n(f)(x))
PLUS = lambda m: lambda n: lambda f: lambda x: m(f)(n(f)(x))
TRUE = lambda t: lambda f: t
FALSE = lambda t: lambda f: f
to_int = lambda n: n(lambda k: k + 1)(0)
to_bool = lambda b: b(True)(False)

def church(k):
    return ZERO if k == 0 else SUCC(church(k - 1))

TIMES = lambda m: lambda n: lambda f: m(n(f))
POW = lambda m: lambda n: n(m)
IS_ZERO = lambda n: n(lambda _: FALSE)(TRUE)
```
`n(f)` is "f, n times"; doing that m times is f, $m \cdot n$ times. For powers, `n(m)` applies the function
"m times" n times, composing it with itself: $m^n$. `IS_ZERO` starts from `TRUE` and replaces it with `FALSE` at the
first application of the step function, so only zero leaves `TRUE`. The lesson's encodings `times = λm n. m (plus n) 0`
also work; these are shorter because they compose functions directly.
:::
:::

:::exercise [hard] Applicative order and divergence
Write `step_app(t)`, one step of **applicative order**: contract the leftmost-**innermost** redex, meaning that in an
application you first reduce inside the function part, then inside the argument, and only contract
$(\lambda x.\, b)\, a$ itself when neither $\lambda x.\, b$ nor $a$ can step. Under a $\lambda$ reduce the body.
Return `None` for a normal form. Then `run_app(t, limit)` returns `(normal_form, steps)` or `None` if the limit is
hit. The starter provides capture-avoiding `subst`.

```python starter
def free_vars(t):
    match t:
        case ("var", x): return {x}
        case ("lam", x, b): return free_vars(b) - {x}
        case ("app", f, a): return free_vars(f) | free_vars(a)

def subst(t, x, s):
    match t:
        case ("var", y): return s if y == x else t
        case ("app", f, a): return ("app", subst(f, x, s), subst(a, x, s))
        case ("lam", y, b):
            if y == x: return t
            if y in free_vars(s):
                z, i = y, 1
                while z in free_vars(s) | free_vars(b) | {x}: z, i = f"{y}{i}", i + 1
                b, y = subst(b, y, ("var", z)), z
            return ("lam", y, subst(b, x, s))

def step_app(t):
    pass

def run_app(t, limit=1000):
    pass
```

```python tests
V = lambda x: ("var", x)
L = lambda x, b: ("lam", x, b)
A = lambda f, a: ("app", f, a)
I = L("x", V("x"))
K = L("x", L("y", V("x")))
w = L("x", A(V("x"), V("x")))
Omega = A(w, w)
assert step_app(I) is None
assert step_app(A(I, V("z"))) == V("z")
# innermost first: the argument's redex is contracted before the outer one
t = A(L("y", V("c")), A(I, V("d")))
assert step_app(t) == A(L("y", V("c")), V("d")), "argument first"
assert run_app(A(A(K, I), A(I, I))) == (I, 3)
assert run_app(A(A(K, I), Omega), limit=200) is None, "K I Ω must diverge under applicative order"
assert run_app(L("z", A(I, V("z")))) == (L("z", V("z")), 1), "reduce under λ"
two = L("f", L("x", A(V("f"), A(V("f"), V("x")))))
nf, n = run_app(A(A(two, two), V("g")))
assert free_vars(nf) == {"g"} and nf[0] == "lam"
```

:::hint
Order the cases: for `("app", f, a)` try `step_app(f)`; if that is `None` try `step_app(a)`; if both are `None` and
`f` is a `lam`, contract. For `run_app`, loop at most `limit` times; if a step returns `None`, return the term and the
count.
:::

:::solution
```python
def free_vars(t):
    match t:
        case ("var", x): return {x}
        case ("lam", x, b): return free_vars(b) - {x}
        case ("app", f, a): return free_vars(f) | free_vars(a)

def subst(t, x, s):
    match t:
        case ("var", y): return s if y == x else t
        case ("app", f, a): return ("app", subst(f, x, s), subst(a, x, s))
        case ("lam", y, b):
            if y == x: return t
            if y in free_vars(s):
                z, i = y, 1
                while z in free_vars(s) | free_vars(b) | {x}: z, i = f"{y}{i}", i + 1
                b, y = subst(b, y, ("var", z)), z
            return ("lam", y, subst(b, x, s))

def step_app(t):
    match t:
        case ("var", _):
            return None
        case ("lam", x, b):
            b2 = step_app(b)
            return None if b2 is None else ("lam", x, b2)
        case ("app", f, a):
            f2 = step_app(f)
            if f2 is not None:
                return ("app", f2, a)
            a2 = step_app(a)
            if a2 is not None:
                return ("app", f, a2)
            if f[0] == "lam":
                return subst(f[2], f[1], a)
            return None

def run_app(t, limit=1000):
    for n in range(limit):
        t2 = step_app(t)
        if t2 is None:
            return t, n
        t = t2
    return None
```
The only change from normal order is the **position** of the contraction: normal order contracts the outer redex
before looking inside it; applicative order looks inside first. On $K\,I\,\Omega$ the innermost redex sits inside
$\Omega$, which steps to itself, so the loop never reaches the outer redexes and the limit is hit. On
$K\,I\,(I\,I)$ we take three steps: $I\,I \to I$ inside the argument, then $K\,I \to \lambda y.\, I$, then that applied
to $I$ gives $I$. Applicative order is what a call-by-value language would do if it also evaluated function bodies.
:::
:::

:::exercise [hard] Predecessor and recursion with Z
Using Church numerals as Python lambdas, define `PRED` (with `PRED(ZERO)` equal to zero) by Kleene's pair trick, then
`SUB(m)(n)` for truncated subtraction $\max(m - n, 0)$, and `LEQ(m)(n)` returning a Church boolean for $m \le n$.
Finally define `fib` on **Python** integers using the `Z` combinator, with no named recursion: the body of `F` may
not mention `fib`.

```python starter
ZERO = lambda f: lambda x: x
SUCC = lambda n: lambda f: lambda x: f(n(f)(x))
TRUE = lambda t: lambda f: t
FALSE = lambda t: lambda f: f
PAIR = lambda a: lambda b: lambda s: s(a)(b)
FST = lambda p: p(TRUE)
SND = lambda p: p(FALSE)
IS_ZERO = lambda n: n(lambda _: FALSE)(TRUE)
to_int = lambda n: n(lambda k: k + 1)(0)
to_bool = lambda b: b(True)(False)
def church(k):
    return ZERO if k == 0 else SUCC(church(k - 1))
Z = lambda f: (lambda x: f(lambda v: x(x)(v)))(lambda x: f(lambda v: x(x)(v)))

PRED = None
SUB = None
LEQ = None
F = None          # F = lambda r: lambda n: ...   (Fibonacci, without mentioning fib)
fib = Z(F) if F else None
```

```python tests
for m in range(6):
    assert to_int(PRED(church(m))) == max(m - 1, 0), f"PRED {m}"
    for n in range(6):
        assert to_int(SUB(church(m))(church(n))) == max(m - n, 0), f"SUB {m} {n}"
        assert to_bool(LEQ(church(m))(church(n))) == (m <= n), f"LEQ {m} {n}"
assert [fib(n) for n in range(10)] == [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]
import inspect
assert "fib" not in inspect.getsource(F), "F must not refer to fib"
```

:::hint
`PRED`: iterate `lambda p: PAIR(SND(p))(SUCC(SND(p)))` n times from `PAIR(ZERO)(ZERO)` and take `FST`. Subtraction is
"apply PRED n times to m". And $m \le n$ exactly when $m - n$ is zero.
:::

:::solution
```python
ZERO = lambda f: lambda x: x
SUCC = lambda n: lambda f: lambda x: f(n(f)(x))
TRUE = lambda t: lambda f: t
FALSE = lambda t: lambda f: f
PAIR = lambda a: lambda b: lambda s: s(a)(b)
FST = lambda p: p(TRUE)
SND = lambda p: p(FALSE)
IS_ZERO = lambda n: n(lambda _: FALSE)(TRUE)
to_int = lambda n: n(lambda k: k + 1)(0)
to_bool = lambda b: b(True)(False)
def church(k):
    return ZERO if k == 0 else SUCC(church(k - 1))
Z = lambda f: (lambda x: f(lambda v: x(x)(v)))(lambda x: f(lambda v: x(x)(v)))

PRED = lambda n: FST(n(lambda p: PAIR(SND(p))(SUCC(SND(p))))(PAIR(ZERO)(ZERO)))
SUB = lambda m: lambda n: n(PRED)(m)
LEQ = lambda m: lambda n: IS_ZERO(SUB(m)(n))
F = lambda r: lambda n: n if n < 2 else r(n - 1) + r(n - 2)
fib = Z(F)
```
`PRED` slides a window $(a, b) \mapsto (b, b + 1)$ along the numbers, $n$ times from $(0, 0)$, ending at $(n-1, n)$
(or $(0, 0)$ for $n = 0$). Subtraction iterates `PRED`, so $m - n$ costs $O(n \cdot m)$ steps: unary arithmetic is
slow. `F` receives "the recursive call" as its argument `r`, and `Z` ties the knot with the eta-expanded
self-application, which Python's call-by-value can evaluate without looping.
:::
:::

:::summary
- Lambda terms have three forms: variables, abstractions $\lambda x.\, t$ and applications $t\, t$. Application
  associates left and $\lambda$ bodies extend right.
- Bound names do not matter (alpha-equivalence), so substitution must rename binders to avoid **capture**.
- Beta reduction $(\lambda x.\, t)\, s \to t[x := s]$ is the only computation rule. A term with no redex is in normal form.
- Church-Rosser: reduction is confluent, so normal forms are unique; normal order finds one whenever it exists,
  while other strategies may diverge ($K\,I\,\Omega$).
- Church encodings represent data by its use: booleans choose, numerals iterate, pairs hand over their parts.
- Fixed-point combinators ($Y$, and $Z$ under call-by-value) give recursion, making the calculus Turing complete and
  normalisation undecidable.
- De Bruijn indices replace names by binder distances, making alpha-equivalence syntactic equality.
:::
