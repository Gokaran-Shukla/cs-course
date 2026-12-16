---
title: "Type inference"
minutes: 90
objectives:
  - "Generate type constraints from an unannotated program and solve them by hand"
  - "Implement unification with an occurs check, and explain most general unifiers"
  - "Implement type inference for a language with functions, and explain each error it reports"
  - "Explain let-polymorphism: type schemes, generalisation and instantiation, as in Hindley-Milner"
  - "Describe where type inference stops working and how languages such as Rust and TypeScript use local inference instead"
---

Type this into GHCi, Haskell's interactive prompt, without any type annotations:

```text
ghci> compose f g x = f (g x)
ghci> :type compose
compose :: (b -> c) -> (a -> b) -> a -> c
```

Haskell has worked out the most general type of your function: whatever `g` returns, `f` must
accept; whatever `g` accepts, `x` must be. It knows that `compose` works for **every** choice of
`a`, `b` and `c`, and it found this without running anything and without a single hint from you.
The checker of lesson 5 needed every parameter annotated and could only describe a function at
one type. This lesson builds the algorithm that GHCi used, **Hindley-Milner type inference**,
first published by Roger Hindley in 1969 for logic and rediscovered by Robin Milner in 1978 for
the ML language. Its heart is a twenty-line function called **unification**.

## Unknown types as variables

Start from an unannotated function: `(lambda (f x) (f (+ x 1)))`. We do not know the types of `f`
and `x`, so give each a **type variable**, a placeholder for a type we have yet to discover. We
write type variables with a leading apostrophe, as OCaml does: `'a`, `'b`, ... Then walk the body
and write down every **constraint** (an equation between types) that the typing rules of lesson 5
demand:

| Sub-expression | What the rule demands | Constraint |
|---|---|---|
| `f`, `x` | fresh variables for the parameters | $f : \alpha,\ x : \beta$ |
| `(+ x 1)` | `+` has type $(\mathtt{int}, \mathtt{int}) \to \mathtt{int}$, applied to $x$ and `1` with result $\gamma$ | $(\mathtt{int}, \mathtt{int}) \to \mathtt{int} = (\beta, \mathtt{int}) \to \gamma$ |
| `(f (+ x 1))` | `f` applied to a $\gamma$, with result $\delta$ | $\alpha = (\gamma) \to \delta$ |

The whole function then has type $(\alpha, \beta) \to \delta$. Solving the constraints is a
little algebra:

1. Two function types are equal exactly when their parts are equal. The first constraint gives
   $\mathtt{int} = \beta$, $\mathtt{int} = \mathtt{int}$ and $\mathtt{int} = \gamma$.
2. So $\beta = \mathtt{int}$ and $\gamma = \mathtt{int}$.
3. The second constraint becomes $\alpha = (\mathtt{int}) \to \delta$.
4. Nothing constrains $\delta$, so it stays a variable.

Substituting back: the function has type $((\mathtt{int}) \to \delta,\ \mathtt{int}) \to \delta$.
In words: give me a function from `int` to anything, and an `int`, and I will return that
anything. The leftover $\delta$ means the function is **polymorphic**: it works for every
$\delta$.

Type inference is exactly this process, mechanised: **generate** constraints by walking the
tree, and **solve** them by unification.

## Unification

A **substitution** is a mapping from type variables to types, such as
$\{\beta \mapsto \mathtt{int},\ \alpha \mapsto (\mathtt{int}) \to \delta\}$. Applying it to a type
replaces each variable by its image. Two types $s$ and $t$ **unify** if some substitution makes
them identical; such a substitution is a **unifier**. Among all unifiers there is a **most general
unifier** (**MGU**), one that commits to nothing more than it must: every other unifier is the MGU
followed by some further substitution. (Unifying $\alpha$ with $\beta$ could be done by setting
both to `int`, but $\{\alpha \mapsto \beta\}$ is more general.) John Alan Robinson's 1965
algorithm finds the MGU or reports that none exists:

1. Look both types up in the current substitution. If they are now identical, succeed.
2. If one is a variable $\alpha$, bind $\alpha$ to the other type, **unless** $\alpha$ occurs
   inside that type (the **occurs check**).
3. If both are compound types with the same constructor (both functions with the same number of
   parameters, or both lists, ...), unify their parts pairwise.
4. Otherwise (`int` against `bool`, a function against `int`) fail.

Why the occurs check? Consider $\alpha = (\alpha) \to \mathtt{int}$. Any solution would be an
infinite type, $((((\ldots) \to \mathtt{int}) \to \mathtt{int}) \to \mathtt{int})$, which our
types cannot express. Without the check, the substitution would contain a cycle and the next
lookup would loop forever.

In the code, a type variable is a string starting with `'`, and compound types are lists, as in
lesson 5: `["->", [params...], result]` for functions and, for other constructors such as lists,
`["list", element]`. Two helpers, `parts` and `rebuild`, treat every compound type uniformly as a
constructor with a list of component types.

```python run
def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    """Apply substitution s to type t, all the way down."""
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def show(t):
    if isinstance(t, list):
        if t[0] == "->":
            return "(" + ", ".join(show(p) for p in t[1]) + ") -> " + show(t[2])
        return "(" + t[0] + " " + " ".join(show(p) for p in t[1:]) + ")"
    return t

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a                       # make sure a variable, if any, is on the left
    if is_var(a):
        if occurs(a, b):
            raise TypeError(f"infinite type: {show(a)} = {show(b)}")
        s[a] = b
        return
    if (isinstance(a, list) and isinstance(b, list)
            and a[0] == b[0] and len(parts(a)) == len(parts(b))):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {show(a)} with {show(b)}")

examples = [
    (["->", ["int", "int"], "int"], ["->", ["'b", "int"], "'c"]),
    (["->", ["'a", "int"], "'a"], ["->", ["bool", "'b"], "'c"]),
    (["list", "'a"], ["list", ["list", "int"]]),
    (["->", ["'a"], "'a"], ["->", ["int"], "bool"]),
    ("'a", ["->", ["'a"], "int"]),
    (["->", ["int"], "int"], ["->", ["int", "int"], "int"]),
]
for a, b in examples:
    s = {}
    try:
        unify(a, b, s)
        print(f"{show(a):22} ~ {show(b):24} MGU {{{', '.join(f'{k} := {show(v)}' for k, v in s.items())}}}")
    except TypeError as err:
        print(f"{show(a):22} ~ {show(b):24} fails: {err}")
```

:::example Unifying by hand
**Problem.** Find the most general unifier of $(\alpha, \mathtt{int}) \to \alpha$ and
$(\mathtt{bool}, \beta) \to \gamma$, and check it.

**Plan.** Both are function types with two parameters, so unify the parts pairwise, carrying the
substitution along.

**Solution.**

1. First parameters: $\alpha$ against $\mathtt{bool}$. $\alpha$ is a variable not occurring in
   `bool`, so $s = \{\alpha \mapsto \mathtt{bool}\}$.
2. Second parameters: $\mathtt{int}$ against $\beta$. Swap so the variable is on the left and bind:
   $s = \{\alpha \mapsto \mathtt{bool},\ \beta \mapsto \mathtt{int}\}$.
3. Results: $\alpha$ against $\gamma$. Under $s$, $\alpha$ is already `bool`, so we are really
   unifying `bool` with $\gamma$: $s = \{\alpha \mapsto \mathtt{bool},\ \beta \mapsto \mathtt{int},\
   \gamma \mapsto \mathtt{bool}\}$.

**Check.** Apply $s$ to both types: the first becomes $(\mathtt{bool}, \mathtt{int}) \to
\mathtt{bool}$, and so does the second. The code above prints the same MGU (as `'a := bool`, `'b :=
int`, `'c := bool`). Step 3 shows why `resolve` comes first in `unify`: without it, we would have
bound $\alpha$ a second time.
:::

## The inference algorithm

Now combine constraint generation with unification, solving each constraint as soon as it is
generated. The function `infer(e, env, s)` returns the type of `e`, possibly containing
variables, and extends the substitution `s` as it learns. Each case is the lesson 5 rule, with
"must equal" turned into a call to `unify`:

* a **literal** has its known type;
* a **variable** has the type recorded in the environment;
* `lambda`: give each parameter a **fresh** type variable, infer the body;
* **application** `(f a1 ... an)`: infer `f` and the arguments, invent a fresh variable $\rho$ for
  the result, and unify the type of `f` with $(t_1, \ldots, t_n) \to \rho$;
* `if`: unify the condition with `bool` and the two branches with each other.

At the end, `resolve` the answer with the final substitution, and print the leftover variables
as `'a`, `'b`, ... in order of appearance.

```python run
import itertools

counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def show(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        if t[0] == "->":
            return "(" + ", ".join(show(p, names) for p in t[1]) + ") -> " + show(t[2], names)
        return "(" + t[0] + " " + " ".join(show(p, names) for p in t[1:]) + ")"
    return t

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            names = {}
            raise TypeError(f"infinite type: {show(a, names)} = {show(b, names)}")
        s[a] = b
        return
    if (isinstance(a, list) and isinstance(b, list)
            and a[0] == b[0] and len(parts(a)) == len(parts(b))):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    names = {}
    raise TypeError(f"cannot unify {show(a, names)} with {show(b, names)}")

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            if e not in env:
                raise TypeError(f"unbound variable {e}")
            return env[e]
        case ["if", c, a, b]:
            unify(infer(c, env, s), "bool", s)
            ta = infer(a, env, s)
            unify(ta, infer(b, env, s), s)
            return ta
        case ["let", [x, rhs], body]:
            return infer(body, {**env, x: infer(rhs, env, s)}, s)
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            body_type = infer(body, {**env, **dict(zip(params, tvs))}, s)
            return ["->", tvs, body_type]
        case [fn, *args]:
            tf = infer(fn, env, s)
            targs = [infer(a, env, s) for a in args]
            result = fresh()
            unify(tf, ["->", targs, result], s)
            return result

PRIMS = {"+": ["->", ["int", "int"], "int"], "*": ["->", ["int", "int"], "int"],
         "<": ["->", ["int", "int"], "bool"], "=": ["->", ["int", "int"], "bool"]}

def type_of(e):
    s = {}
    try:
        return show(resolve(infer(e, PRIMS, s), s))
    except TypeError as err:
        return "type error: " + str(err)

programs = {
    "(lambda (f x) (f (+ x 1)))": ["lambda", ["f", "x"], ["f", ["+", "x", 1]]],
    "(lambda (x) x)": ["lambda", ["x"], "x"],
    "compose": ["lambda", ["f", "g", "x"], ["f", ["g", "x"]]],
    "twice": ["lambda", ["f", "x"], ["f", ["f", "x"]]],
    "(lambda (p a b) (if (p a) a b))": ["lambda", ["p", "a", "b"], ["if", ["p", "a"], "a", "b"]],
    "(lambda (x) (+ x true))": ["lambda", ["x"], ["+", "x", True]],
    "(lambda (x) (x x))": ["lambda", ["x"], ["x", "x"]],
    "(lambda (f) (f 1 2))": ["lambda", ["f"], ["f", 1, 2]],
}
for name, prog in programs.items():
    print(f"{name:34} : {type_of(prog)}")
```

Read the results. The identity function gets `('a) -> 'a`, compose gets the type GHCi printed in
the hook (with multi-argument functions instead of curried ones), and `twice` gets
`(('a) -> 'a, 'a) -> 'a`: because `f`'s result is fed back into `f`, its argument and result types
must be the same. The two errors are different in kind. `(+ x true)` is a plain clash. `(x x)` asks
for a type $\alpha$ with $\alpha = (\alpha) \to \beta$, which fails the occurs check: in simply
typed languages, self-application has no type. (This is why the Z combinator of lesson 3 cannot be
typed in Haskell or OCaml without a recursive type, and why those languages build recursion in
instead.)

Two facts make this algorithm special. It always finds the **principal type**, the most general
type, of which every other valid type is an instance: `('a) -> 'a` rather than `(int) -> int`.
And it needs no annotations at all: the types are entirely determined by how the program uses its
values.

## Polymorphism and let-generalisation

Try using the identity function twice at different types:

```text
(let (id (lambda (x) x))
  (if (id true) (id 1) 2))
```

This is obviously safe, but the inferencer above rejects it. The `let` binds `id` to the type
$(\alpha) \to \alpha$ with one particular $\alpha$. The first use unifies $\alpha$ with `bool`, and
the second use then demands $\alpha = \mathtt{int}$: clash. The variable $\alpha$ is shared by
every use, so `id` is **monomorphic**.

The fix is to distinguish a type from a **type scheme**. A type scheme
$\forall \alpha.\ (\alpha) \to \alpha$ ("for all $\alpha$") says: this value has type
$(\alpha) \to \alpha$ for **every** $\alpha$, and each use may choose its own. Two operations move
between types and schemes:

* **Generalisation**, at `let`: after inferring the right-hand side's type, quantify every type
  variable that does not also appear free in the environment. Those variables are unconstrained
  by anything outside, so they may be anything.
* **Instantiation**, at each use of a variable: replace the quantified variables of its scheme by
  fresh type variables, so that this use can be unified without affecting others.

The proviso in generalisation matters. In `(lambda (y) (let (k (lambda (z) y)) ...))`, the type
of `k` is $(\gamma) \to \beta$ where $\beta$ is `y`'s type. $\gamma$ may be generalised, but
$\beta$ may not: it belongs to the enclosing `lambda`'s parameter, which is one fixed (though
unknown) type, and quantifying it would let different uses of `k` pretend `y` has different types.

This combination, unification plus generalisation at `let`, is **Hindley-Milner** type inference,
the core of ML, OCaml, F#, Haskell and Elm. It is often called **let-polymorphism**, because
`let` is the only place where polymorphism is introduced. The algorithm written this way, with a
substitution threaded through, is Milner's **Algorithm W**.

```python run
import itertools

counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def free_vars(t):
    if is_var(t):
        return {t}
    if isinstance(t, list):
        return set().union(*[free_vars(p) for p in parts(t)])
    return set()

def show(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        if t[0] == "->":
            return "(" + ", ".join(show(p, names) for p in t[1]) + ") -> " + show(t[2], names)
        return "(" + t[0] + " " + " ".join(show(p, names) for p in t[1:]) + ")"
    return t

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError("infinite type")
        s[a] = b
        return
    if (isinstance(a, list) and isinstance(b, list)
            and a[0] == b[0] and len(parts(a)) == len(parts(b))):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    names = {}
    raise TypeError(f"cannot unify {show(a, names)} with {show(b, names)}")

# A type scheme is a tuple (quantified_variables, type); a plain type is not a tuple.
def generalize(t, env, s):
    t = resolve(t, s)
    env_vars = set()
    for sc in env.values():
        qs, body = sc if isinstance(sc, tuple) else ([], sc)
        env_vars |= free_vars(resolve(body, s)) - set(qs)
    return (sorted(free_vars(t) - env_vars), t)

def instantiate(sc):
    if not isinstance(sc, tuple):
        return sc
    qs, body = sc
    fresh_for = {q: fresh() for q in qs}
    def sub(t):
        if is_var(t):
            return fresh_for.get(t, t)
        if isinstance(t, list):
            return rebuild(t, [sub(p) for p in parts(t)])
        return t
    return sub(body)

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            if e not in env:
                raise TypeError(f"unbound variable {e}")
            return instantiate(env[e])                    # fresh copy per use
        case ["if", c, a, b]:
            unify(infer(c, env, s), "bool", s)
            ta = infer(a, env, s)
            unify(ta, infer(b, env, s), s)
            return ta
        case ["let", [x, rhs], body]:
            t = infer(rhs, env, s)
            return infer(body, {**env, x: generalize(t, env, s)}, s)   # quantify
        case ["letrec", [f, rhs], body]:
            tf = fresh()                                  # f is monomorphic inside itself
            t = infer(rhs, {**env, f: tf}, s)
            unify(tf, t, s)
            return infer(body, {**env, f: generalize(t, env, s)}, s)
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            body_type = infer(body, {**env, **dict(zip(params, tvs))}, s)
            return ["->", tvs, body_type]
        case [fn, *args]:
            tf = infer(fn, env, s)
            targs = [infer(a, env, s) for a in args]
            result = fresh()
            unify(tf, ["->", targs, result], s)
            return result

ENV = {
    "+": ["->", ["int", "int"], "int"], "-": ["->", ["int", "int"], "int"],
    "*": ["->", ["int", "int"], "int"], "=": ["->", ["int", "int"], "bool"],
    "nil": (["'a"], ["list", "'a"]),
    "cons": (["'a"], ["->", ["'a", ["list", "'a"]], ["list", "'a"]]),
    "head": (["'a"], ["->", [["list", "'a"]], "'a"]),
    "tail": (["'a"], ["->", [["list", "'a"]], ["list", "'a"]]),
    "empty?": (["'a"], ["->", [["list", "'a"]], "bool"]),
}

def type_of(e):
    s = {}
    try:
        return show(resolve(infer(e, ENV, s), s))
    except TypeError as err:
        return "type error: " + str(err)

id_twice = ["let", ["id", ["lambda", ["x"], "x"]], ["if", ["id", True], ["id", 1], 2]]
print("id used at bool and int:", type_of(id_twice))

lambda_bound = ["lambda", ["id"], ["if", ["id", True], ["id", 1], 2]]
print("same, but id is a parameter:", type_of(lambda_bound))

map_def = ["letrec", ["map", ["lambda", ["f", "xs"],
              ["if", ["empty?", "xs"], "nil",
               ["cons", ["f", ["head", "xs"]], ["map", "f", ["tail", "xs"]]]]]],
           "map"]
print("map:", type_of(map_def))

length = ["letrec", ["len", ["lambda", ["xs"],
             ["if", ["empty?", "xs"], 0, ["+", 1, ["len", ["tail", "xs"]]]]]], "len"]
print("length:", type_of(length))

uses = ["letrec", ["len", length[1][1]],
        ["+", ["len", ["cons", 1, "nil"]], ["len", ["cons", True, "nil"]]]]
print("length of an int list plus length of a bool list:", type_of(uses))
```

Now `id` works at two types, and the inferencer finds the textbook type of `map`,
`(('a) -> 'b, (list 'a)) -> (list 'b)`, entirely from its definition. The second program shows the
boundary of Hindley-Milner: when `id` is a **`lambda` parameter** rather than a `let` binding, it
is not generalised, so it cannot be used at two types. A function whose **argument** must itself
be polymorphic has a **rank-2 type**, and inferring such types is undecidable in general;
Haskell supports them only with explicit annotations.

:::example Let-generalisation, step by step
**Problem.** Trace the inference of `(let (id (lambda (x) x)) (if (id true) (id 1) 2))` and show
where generalisation and instantiation happen.

**Plan.** Follow `infer` case by case, writing the substitution as it grows.

**Solution.**

1. The right-hand side `(lambda (x) x)`: `x` gets fresh $\alpha$; the body has type $\alpha$; the
   lambda has type $(\alpha) \to \alpha$. No constraints yet.
2. Generalise: the environment (just the primitives) has no free type variables, so $\alpha$ is
   quantified: $id : \forall \alpha.\ (\alpha) \to \alpha$.
3. `(id true)`: instantiate the scheme with fresh $\beta$: $(\beta) \to \beta$. Unify with
   $(\mathtt{bool}) \to \rho_1$: $\beta \mapsto \mathtt{bool}$, $\rho_1 \mapsto \mathtt{bool}$. The
   condition is `bool`, as required.
4. `(id 1)`: instantiate again with a **new** $\gamma$: $(\gamma) \to \gamma$. Unify with
   $(\mathtt{int}) \to \rho_2$: $\gamma \mapsto \mathtt{int}$, $\rho_2 \mapsto \mathtt{int}$. This
   does not touch $\beta$, which is why there is no clash.
5. `2` is `int`; unifying the two branches, `int` with `int`, succeeds. The program has type `int`.

**Check.** The code prints `int`. Without step 2, both uses would share $\alpha$: step 3 would set
$\alpha \mapsto \mathtt{bool}$, and step 4 would try to unify `bool` with `int` and fail, which is
what the monomorphic inferencer did.
:::

## Where inference stops

Hindley-Milner is a sweet spot: complete inference, principal types, no annotations. It stays
there only if the language stays within its limits, and every extension pushes against them.

* **Mutable references.** If a `let` could generalise the type of `(box nil)` to
  $\forall \alpha.\ \mathtt{box}\ (\mathtt{list}\ \alpha)$, you could store a list of integers in
  it and take out a list of strings: unsound. ML's fix is the **value restriction**: only
  generalise when the right-hand side is a syntactic value, such as a `lambda`, not a computation.
* **Complexity.** Each `let` can double the size of a type: nest $n$ of them and the type has
  $2^n$ parts. Hindley-Milner inference is complete for exponential time in the worst case
  (Mairson, 1990), yet in real programs it runs in practically linear time, because nobody writes
  such programs.
* **Error messages.** Unification discovers that two constraints conflict, but not which one was
  the programmer's mistake. The error is often reported far from the bug. Research on better
  type-error localisation continues, and the Elm compiler's messages show how much careful design
  helps.
* **Richer type systems.** Subtyping, overloading, higher-rank polymorphism and dependent types
  all make full inference undecidable or ambiguous.

So most modern languages use **local type inference**: types are inferred within a function body,
but function signatures are written by hand. Rust, Swift, Kotlin, Scala, TypeScript, C++'s `auto`
and Java's `var` all work this way:

```rust
fn add_all(xs: &[i64]) -> i64 {       // the signature is written out...
    let mut total = 0;                 // ...but the type of total is inferred as i64
    for x in xs { total += x; }
    total
}
```

Many of them use **bidirectional type checking**: types flow down from annotations into
expressions (checking mode) and up from expressions to their uses (inference mode). Even Haskell
programmers write top-level signatures by convention: inference saves typing, and signatures
document intent and pin error messages to the right place.

:::warning Common mistakes
1. **Forgetting to resolve.** Comparing types before applying the current substitution misses
   bindings already made, and can bind a variable twice. Always `resolve` both sides first.
2. **Skipping the occurs check.** Without it, `(lambda (x) (x x))` creates a cyclic substitution
   and the next `resolve` recurses forever.
3. **Reusing type variables.** Every parameter and every application result needs a **fresh**
   variable; reusing a name silently links unrelated types.
4. **Generalising too much.** Quantifying a variable that is still free in the environment (a
   type belonging to an enclosing parameter) is unsound. Subtract the environment's free
   variables.
5. **Forgetting to instantiate.** Using a scheme's body directly at every use makes all uses share
   its variables, so `let`-bound functions are monomorphic again.
6. **Expecting polymorphic parameters.** `(lambda (f) (pair (f 1) (f true)))` has no
   Hindley-Milner type: only `let`-bound names are polymorphic.
:::

:::quiz Quick check
- q: "What type does Hindley-Milner infer for `(lambda (f g x) (g (f x) x))`?"
  options: ["`(('a) -> 'b, ('b, 'a) -> 'c, 'a) -> 'c`", "`(('a) -> 'a, ('a, 'a) -> 'a, 'a) -> 'a`", "`(('a) -> 'b, ('a, 'b) -> 'c, 'a) -> 'c`", "A type error"]
  answer: A
  solution: |
    1. Let `x : 'a`. `(f x)` makes `f : ('a) -> 'b` for a fresh result `'b`.
    2. `(g (f x) x)` applies `g` to a `'b` and an `'a`, with fresh result `'c`, so `g : ('b, 'a) -> 'c`.
    3. The whole function: **`(('a) -> 'b, ('b, 'a) -> 'c, 'a) -> 'c`** (A).
    4. B is a valid but less general type (an instance), not the principal one; C has `g`'s parameters in the wrong order; nothing clashes, so D is wrong.
- q: "Which unification problems have no solution? Select all that apply."
  type: multi
  options: ["`'a` with `(list 'a)`", "`('a) -> int` with `(bool) -> 'b`", "`(int) -> 'a` with `(int, int) -> 'a`", "`(list 'a)` with `(list (list 'b))`"]
  answer: [A, C]
  solution: |
    1. A fails the occurs check: `'a` would have to be an infinite nesting of lists.
    2. B succeeds with `'a := bool`, `'b := int`.
    3. C fails: the function types have different numbers of parameters.
    4. D succeeds with `'a := (list 'b)`. So **A and C**.
- q: "Why does `(let (id (lambda (x) x)) (if (id true) (id 1) 2))` type check, while `((lambda (id) (if (id true) (id 1) 2)) (lambda (x) x))` does not?"
  options: ["Because `let` is evaluated before `lambda`", "Because `let`-bound names are generalised to type schemes, while `lambda` parameters stay monomorphic", "Because the second program has a run-time error", "Because the occurs check fails in the second program"]
  answer: B
  solution: |
    1. At a `let`, the inferencer generalises `id` to $\forall \alpha.\ (\alpha) \to \alpha$, and each use instantiates a fresh copy.
    2. A `lambda` parameter gets a single type variable shared by every use, so `bool` and `int` clash: **B**.
    3. Both programs run fine (C is wrong); evaluation order is irrelevant to typing (A); the failure is a clash, not an infinite type (D).
- q: "When is it unsafe to generalise a type variable at a `let`?"
  options: ["When it appears in the type of the right-hand side", "When it is also free in the type environment", "When the right-hand side is a `lambda`", "Whenever the body uses the name more than once"]
  answer: B
  solution: |
    1. A variable free in the environment belongs to an enclosing binding, such as an outer `lambda` parameter, and stands for one fixed type.
    2. Quantifying it would let different uses pretend that the enclosing value has different types, which is unsound: **B**.
    3. A describes exactly the variables we *do* generalise; C is the safe case under the value restriction; D is when generalisation is useful, not when it is unsafe.
:::

## Exercises

:::exercise [easy] Free type variables
Write `free_vars(t)` returning the set of type variables (strings starting with `'`) in a type.
Types are `"int"`, `"bool"`, variables, `["->", [params...], result]` or other constructors
such as `["list", t]` and `["*", t1, t2]`.

```python starter
def free_vars(t):
    # your code here
    pass
```

```python tests
assert free_vars("int") == set()
assert free_vars("'a") == {"'a"}
assert free_vars(["->", ["'a", "int"], "'b"]) == {"'a", "'b"}
assert free_vars(["list", ["->", ["'x"], "'x"]]) == {"'x"}
assert free_vars(["*", ["list", "'p"], ["->", [], "'q"]]) == {"'p", "'q"}
```

:::solution
```python
def free_vars(t):
    if isinstance(t, str):
        return {t} if t.startswith("'") else set()
    if t[0] == "->":
        components = t[1] + [t[2]]
    else:
        components = t[1:]
    result = set()
    for c in components:
        result |= free_vars(c)
    return result
```
Function types store their parameters as a nested list, so they need their own way of listing
components; every other constructor lists them directly after its name. This function is the
heart of generalisation: the variables to quantify are the free variables of the type minus the
free variables of the environment.
:::
:::

:::exercise [easy] Pretty type variables
Inference produces variable names such as `'t17`. Write `rename(t)` that returns a copy of `t` in
which the type variables are renamed `'a`, `'b`, `'c`, ... in the order they are **first met**
in a left-to-right walk (for a function type: parameters first, then result).

```python starter
def rename(t):
    # your code here
    pass
```

```python tests
assert rename(["->", ["'t7"], "'t7"]) == ["->", ["'a"], "'a"]
assert rename(["->", [["->", ["'t3"], "'t9"], "'t3"], "'t9"]) == ["->", [["->", ["'a"], "'b"], "'a"], "'b"]
assert rename(["list", "'t42"]) == ["list", "'a"]
assert rename(["->", ["int", "'z", "'y"], "'z"]) == ["->", ["int", "'a", "'b"], "'a"]
assert rename("bool") == "bool"
```

:::hint
Keep a dictionary from old names to new names, shared by every recursive call (pass it as an
argument, or use a closure). The next new name is `"'" + "abcdefghijklmnopqrstuvwxyz"[len(d)]`.
:::

:::solution
```python
def rename(t, names=None):
    if names is None:
        names = {}
    if isinstance(t, str):
        if not t.startswith("'"):
            return t
        if t not in names:
            names[t] = "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)]
        return names[t]
    if t[0] == "->":
        params = [rename(p, names) for p in t[1]]
        return ["->", params, rename(t[2], names)]
    return [t[0]] + [rename(c, names) for c in t[1:]]
```
The dictionary must be shared across the whole walk so that a variable gets the same new name
everywhere it appears. Renaming does not change the meaning of a type: `('t7) -> 't7` and
`('a) -> 'a` both mean "for every type, a function from it to itself". Two types that differ only
by renaming are called **alpha-equivalent**, the same notion as for bound variables in lambda
terms.
:::
:::

:::exercise [medium] Write unification
Write `unify(a, b, s)` that extends the substitution dictionary `s` (in place) so that the two
types become equal, or raises `TypeError`. Use the helpers provided. Remember to resolve first, to
perform the occurs check, and to unify compound types part by part.

```python starter
def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def unify(a, b, s):
    # your code here
    pass
```

```python tests
s = {}
unify(["->", ["'a", "int"], "'a"], ["->", ["bool", "'b"], "'c"], s)
assert resolve(["->", ["'a", "'b"], "'c"], s) == ["->", ["bool", "int"], "bool"]
s = {}
unify(["list", "'a"], ["list", ["list", "'b"]], s)
assert resolve("'a", s) == ["list", "'b"]
s = {}
unify("'a", "'b", s)
unify("'b", "int", s)
assert resolve("'a", s) == "int"
for a, b in [("int", "bool"), ("'a", ["list", "'a"]),
             (["->", ["int"], "int"], ["->", ["int", "int"], "int"]),
             (["list", "int"], ["->", [], "int"])]:
    try:
        unify(a, b, {})
        assert False, f"{a} and {b} should not unify"
    except TypeError:
        pass
```

:::hint
After resolving, there are four cases in order: identical (done); `b` is a variable (swap so the
variable is `a`); `a` is a variable (occurs check, then bind); both compound with the same
constructor and the same number of parts (recurse pairwise). Anything else is an error.
:::

:::solution
```python
def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError(f"infinite type {a} = {b}")
        s[a] = b
        return
    if (isinstance(a, list) and isinstance(b, list)
            and a[0] == b[0] and len(parts(a)) == len(parts(b))):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {a} with {b}")
```
Because `resolve` is applied first, every variable we bind is currently unbound, and the occurs
check runs on the fully resolved type, so it sees through earlier bindings. Each successful
binding removes one variable from play, and each recursive step works on smaller types, which is
why unification always terminates. Real implementations use a **union-find** structure (dsa-230)
instead of resolving whole types, which makes unification nearly linear.
:::
:::

:::exercise [medium] Inferring pairs
Extend the (monomorphic) inferencer below with `(pair a b)`, `(fst p)` and `(snd p)`, using a
pair type `["*", t1, t2]`. For `fst` and `snd`, invent fresh variables for the two components and
**unify** the argument's type with a pair of them, so that `(lambda (p) (fst p))` gets the type
`((* 'a 'b)) -> 'a`.

```python starter
import itertools
counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError("infinite type")
        s[a] = b
        return
    if isinstance(a, list) and isinstance(b, list) and a[0] == b[0] and len(parts(a)) == len(parts(b)):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {a} with {b}")

def rename(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        return rebuild(t, [rename(p, names) for p in parts(t)])
    return t

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return env[e]
        # add pair, fst and snd here
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            return ["->", tvs, infer(body, {**env, **dict(zip(params, tvs))}, s)]
        case [fn, *args]:
            tf = infer(fn, env, s)
            r = fresh()
            unify(tf, ["->", [infer(a, env, s) for a in args], r], s)
            return r

def type_of(e, env={"+": ["->", ["int", "int"], "int"]}):
    s = {}
    return rename(resolve(infer(e, env, s), s))
```

```python tests
assert type_of(["pair", 1, True]) == ["*", "int", "bool"]
assert type_of(["lambda", ["p"], ["fst", "p"]]) == ["->", [["*", "'a", "'b"]], "'a"]
assert type_of(["lambda", ["p"], ["pair", ["snd", "p"], ["fst", "p"]]]) == \
    ["->", [["*", "'a", "'b"]], ["*", "'b", "'a"]]
assert type_of(["lambda", ["p"], ["+", ["fst", "p"], 1]]) == ["->", [["*", "int", "'a"]], "int"]
try:
    type_of(["fst", 3])
    assert False, "fst of an int is an error"
except TypeError:
    pass
```

:::hint
`["pair", a, b]` returns `["*", infer(a...), infer(b...)]`. For `["fst", p]`: make `ta, tb =
fresh(), fresh()`, unify `infer(p, env, s)` with `["*", ta, tb]`, and return `ta`.
:::

:::solution
```python
import itertools
counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError("infinite type")
        s[a] = b
        return
    if isinstance(a, list) and isinstance(b, list) and a[0] == b[0] and len(parts(a)) == len(parts(b)):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {a} with {b}")

def rename(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        return rebuild(t, [rename(p, names) for p in parts(t)])
    return t

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return env[e]
        case ["pair", a, b]:
            return ["*", infer(a, env, s), infer(b, env, s)]
        case ["fst" | "snd" as which, p]:
            ta, tb = fresh(), fresh()
            unify(infer(p, env, s), ["*", ta, tb], s)
            return ta if which == "fst" else tb
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            return ["->", tvs, infer(body, {**env, **dict(zip(params, tvs))}, s)]
        case [fn, *args]:
            tf = infer(fn, env, s)
            r = fresh()
            unify(tf, ["->", [infer(a, env, s) for a in args], r], s)
            return r

def type_of(e, env={"+": ["->", ["int", "int"], "int"]}):
    s = {}
    return rename(resolve(infer(e, env, s), s))
```
In lesson 5's checker, `fst` had to inspect its argument's type and complain if it was not a
pair. Here the argument's type may still be unknown (a bare variable `'t3`), so instead we
**state** what it must be and let unification do the rest: if it is unknown, it becomes a pair;
if it is a pair, the components are matched; if it is `int`, unification fails. Expressing every
rule as "these types must be equal" is what makes inference work.
:::
:::

:::exercise [hard] Add let-polymorphism
The inferencer below is monomorphic. Add **type schemes**: write `generalize(t, env, s)`, which
returns a tuple `(quantified_vars, t)` quantifying the variables of `t` (after resolving) that are
not free in the environment, and `instantiate(scheme)`, which replaces the quantified variables
with fresh ones (and returns plain types unchanged). Then use them in the `str` and `let` cases.

```python starter
import itertools
counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def free_vars(t):
    if is_var(t):
        return {t}
    if isinstance(t, list):
        return set().union(*[free_vars(p) for p in parts(t)])
    return set()

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError("infinite type")
        s[a] = b
        return
    if isinstance(a, list) and isinstance(b, list) and a[0] == b[0] and len(parts(a)) == len(parts(b)):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {a} with {b}")

def rename(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        return rebuild(t, [rename(p, names) for p in parts(t)])
    return t

def generalize(t, env, s):
    pass   # your code here

def instantiate(sc):
    pass   # your code here

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return env[e]                      # change: instantiate
        case ["if", c, a, b]:
            unify(infer(c, env, s), "bool", s)
            ta = infer(a, env, s)
            unify(ta, infer(b, env, s), s)
            return ta
        case ["let", [x, rhs], body]:
            return infer(body, {**env, x: infer(rhs, env, s)}, s)   # change: generalize
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            return ["->", tvs, infer(body, {**env, **dict(zip(params, tvs))}, s)]
        case [fn, *args]:
            tf = infer(fn, env, s)
            r = fresh()
            unify(tf, ["->", [infer(a, env, s) for a in args], r], s)
            return r

def type_of(e):
    s = {}
    return rename(resolve(infer(e, {"+": ["->", ["int", "int"], "int"]}, s), s))
```

```python tests
ident = ["lambda", ["x"], "x"]
assert type_of(["let", ["id", ident], ["if", ["id", True], ["id", 1], 2]]) == "int"
assert type_of(["let", ["id", ident], "id"]) == ["->", ["'a"], "'a"]
k = ["lambda", ["a"], ["lambda", ["b"], "a"]]
assert type_of(["let", ["k", k], ["if", [["k", True], 1], ["+", [["k", 2], False], 1], 0]]) == "int"
# a variable free in the environment must NOT be generalised:
bad = ["lambda", ["y"], ["let", ["g", ["lambda", ["z"], "y"]], ["if", ["g", 1], ["+", ["g", 2], 1], 0]]]
try:
    type_of(bad)
    assert False, "y has one type, so (g 1) cannot be both bool and int"
except TypeError:
    pass
try:
    type_of(["lambda", ["id"], ["if", ["id", True], ["id", 1], 2]])
    assert False, "lambda-bound id is monomorphic"
except TypeError:
    pass
```

:::hint
`generalize`: resolve `t`; collect the free variables of every type in `env` (for a scheme, only
its unquantified ones, and resolve each type first); return
`(sorted(free_vars(t) - env_vars), t)`. `instantiate`: if the argument is a tuple, build a
dictionary from each quantified variable to `fresh()` and copy the type, replacing variables
through the dictionary.
:::

:::solution
```python
import itertools
counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def free_vars(t):
    if is_var(t):
        return {t}
    if isinstance(t, list):
        return set().union(*[free_vars(p) for p in parts(t)])
    return set()

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError("infinite type")
        s[a] = b
        return
    if isinstance(a, list) and isinstance(b, list) and a[0] == b[0] and len(parts(a)) == len(parts(b)):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {a} with {b}")

def rename(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        return rebuild(t, [rename(p, names) for p in parts(t)])
    return t

def generalize(t, env, s):
    t = resolve(t, s)
    env_vars = set()
    for sc in env.values():
        qs, body = sc if isinstance(sc, tuple) else ([], sc)
        env_vars |= free_vars(resolve(body, s)) - set(qs)
    return (sorted(free_vars(t) - env_vars), t)

def instantiate(sc):
    if not isinstance(sc, tuple):
        return sc
    qs, body = sc
    mapping = {q: fresh() for q in qs}
    def copy(t):
        if is_var(t):
            return mapping.get(t, t)
        if isinstance(t, list):
            return rebuild(t, [copy(p) for p in parts(t)])
        return t
    return copy(body)

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return instantiate(env[e])
        case ["if", c, a, b]:
            unify(infer(c, env, s), "bool", s)
            ta = infer(a, env, s)
            unify(ta, infer(b, env, s), s)
            return ta
        case ["let", [x, rhs], body]:
            t = infer(rhs, env, s)
            return infer(body, {**env, x: generalize(t, env, s)}, s)
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            return ["->", tvs, infer(body, {**env, **dict(zip(params, tvs))}, s)]
        case [fn, *args]:
            tf = infer(fn, env, s)
            r = fresh()
            unify(tf, ["->", [infer(a, env, s) for a in args], r], s)
            return r

def type_of(e):
    s = {}
    return rename(resolve(infer(e, {"+": ["->", ["int", "int"], "int"]}, s), s))
```
The `bad` test is the important one. Inside `(lambda (y) ...)`, `g` has type `('z) -> 'y` where
`'y` is the type of the parameter `y`, free in the environment. Generalising only `'z` keeps `'y`
shared, so `(g 1)` as a condition forces `'y = bool` and `(+ (g 2) 1)` then needs `'y = int`:
rejected, correctly, since `y` is one value of one type. Resolving the environment's types before
collecting their variables matters too: a variable bound to another variable must be counted
under its current name.
:::
:::

:::exercise [hard] Polymorphic lists and recursion
Starting from the full Hindley-Milner inferencer (given below without `letrec`), do two things.
First, add `(letrec (f rhs) body)`: bind `f` to a fresh **monomorphic** variable while inferring
`rhs`, unify that variable with the result, and generalise for the body. Second, fill in
`LIST_ENV` with type schemes for `nil` (a value), `cons`, `head`, `tail` and `empty?`, so that the
tests pass.

```python starter
import itertools
counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def free_vars(t):
    if is_var(t):
        return {t}
    if isinstance(t, list):
        return set().union(*[free_vars(p) for p in parts(t)])
    return set()

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError("infinite type")
        s[a] = b
        return
    if isinstance(a, list) and isinstance(b, list) and a[0] == b[0] and len(parts(a)) == len(parts(b)):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {a} with {b}")

def rename(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        return rebuild(t, [rename(p, names) for p in parts(t)])
    return t

def generalize(t, env, s):
    t = resolve(t, s)
    env_vars = set()
    for sc in env.values():
        qs, body = sc if isinstance(sc, tuple) else ([], sc)
        env_vars |= free_vars(resolve(body, s)) - set(qs)
    return (sorted(free_vars(t) - env_vars), t)

def instantiate(sc):
    if not isinstance(sc, tuple):
        return sc
    qs, body = sc
    mapping = {q: fresh() for q in qs}
    def copy(t):
        if is_var(t):
            return mapping.get(t, t)
        if isinstance(t, list):
            return rebuild(t, [copy(p) for p in parts(t)])
        return t
    return copy(body)

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return instantiate(env[e])
        case ["if", c, a, b]:
            unify(infer(c, env, s), "bool", s)
            ta = infer(a, env, s)
            unify(ta, infer(b, env, s), s)
            return ta
        case ["let", [x, rhs], body]:
            t = infer(rhs, env, s)
            return infer(body, {**env, x: generalize(t, env, s)}, s)
        # add letrec here
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            return ["->", tvs, infer(body, {**env, **dict(zip(params, tvs))}, s)]
        case [fn, *args]:
            tf = infer(fn, env, s)
            r = fresh()
            unify(tf, ["->", [infer(a, env, s) for a in args], r], s)
            return r

LIST_ENV = {
    "+": ["->", ["int", "int"], "int"],
    # your type schemes here, e.g. "nil": (["'a"], ["list", "'a"]),
}

def type_of(e):
    s = {}
    return rename(resolve(infer(e, LIST_ENV, s), s))
```

```python tests
assert type_of(["cons", 1, "nil"]) == ["list", "int"]
assert type_of(["cons", ["cons", True, "nil"], "nil"]) == ["list", ["list", "bool"]]
assert type_of(["lambda", ["xs"], ["head", ["tail", "xs"]]]) == ["->", [["list", "'a"]], "'a"]
length = ["letrec", ["len", ["lambda", ["xs"],
            ["if", ["empty?", "xs"], 0, ["+", 1, ["len", ["tail", "xs"]]]]]], "len"]
assert type_of(length) == ["->", [["list", "'a"]], "int"]
mapper = ["letrec", ["map", ["lambda", ["f", "xs"],
            ["if", ["empty?", "xs"], "nil", ["cons", ["f", ["head", "xs"]], ["map", "f", ["tail", "xs"]]]]]], "map"]
assert type_of(mapper) == ["->", [["->", ["'a"], "'b"], ["list", "'a"]], ["list", "'b"]]
both = ["letrec", ["len", length[1][1]],
        ["+", ["len", ["cons", 1, "nil"]], ["len", ["cons", True, "nil"]]]]
assert type_of(both) == "int", "len is generalised for the body"
try:
    type_of(["cons", 1, ["cons", True, "nil"]])
    assert False, "a list cannot mix int and bool"
except TypeError:
    pass
```

:::hint
`cons` is `(['a'], ["->", ["'a", ["list", "'a"]], ["list", "'a"]])`, and the others follow the
same pattern. Because `nil` is used as a plain value (`"nil"`, not `["nil"]`), its scheme is just
`(["'a"], ["list", "'a"])`. For `letrec`, mirror the `let` case, but put `f` with a fresh variable
into the environment **before** inferring `rhs`.
:::

:::solution
```python
import itertools
counter = itertools.count()

def fresh():
    return f"'t{next(counter)}"

def is_var(t):
    return isinstance(t, str) and t.startswith("'")

def parts(t):
    return t[1] + [t[2]] if t[0] == "->" else t[1:]

def rebuild(t, ps):
    return ["->", ps[:-1], ps[-1]] if t[0] == "->" else [t[0], *ps]

def resolve(t, s):
    if is_var(t):
        return resolve(s[t], s) if t in s else t
    if isinstance(t, list):
        return rebuild(t, [resolve(p, s) for p in parts(t)])
    return t

def occurs(v, t):
    return t == v or (isinstance(t, list) and any(occurs(v, p) for p in parts(t)))

def free_vars(t):
    if is_var(t):
        return {t}
    if isinstance(t, list):
        return set().union(*[free_vars(p) for p in parts(t)])
    return set()

def unify(a, b, s):
    a, b = resolve(a, s), resolve(b, s)
    if a == b:
        return
    if is_var(b):
        a, b = b, a
    if is_var(a):
        if occurs(a, b):
            raise TypeError("infinite type")
        s[a] = b
        return
    if isinstance(a, list) and isinstance(b, list) and a[0] == b[0] and len(parts(a)) == len(parts(b)):
        for x, y in zip(parts(a), parts(b)):
            unify(x, y, s)
        return
    raise TypeError(f"cannot unify {a} with {b}")

def rename(t, names=None):
    names = {} if names is None else names
    if is_var(t):
        names.setdefault(t, "'" + "abcdefghijklmnopqrstuvwxyz"[len(names)])
        return names[t]
    if isinstance(t, list):
        return rebuild(t, [rename(p, names) for p in parts(t)])
    return t

def generalize(t, env, s):
    t = resolve(t, s)
    env_vars = set()
    for sc in env.values():
        qs, body = sc if isinstance(sc, tuple) else ([], sc)
        env_vars |= free_vars(resolve(body, s)) - set(qs)
    return (sorted(free_vars(t) - env_vars), t)

def instantiate(sc):
    if not isinstance(sc, tuple):
        return sc
    qs, body = sc
    mapping = {q: fresh() for q in qs}
    def copy(t):
        if is_var(t):
            return mapping.get(t, t)
        if isinstance(t, list):
            return rebuild(t, [copy(p) for p in parts(t)])
        return t
    return copy(body)

def infer(e, env, s):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return instantiate(env[e])
        case ["if", c, a, b]:
            unify(infer(c, env, s), "bool", s)
            ta = infer(a, env, s)
            unify(ta, infer(b, env, s), s)
            return ta
        case ["let", [x, rhs], body]:
            t = infer(rhs, env, s)
            return infer(body, {**env, x: generalize(t, env, s)}, s)
        case ["letrec", [f, rhs], body]:
            tf = fresh()
            t = infer(rhs, {**env, f: tf}, s)
            unify(tf, t, s)
            return infer(body, {**env, f: generalize(t, env, s)}, s)
        case ["lambda", params, body]:
            tvs = [fresh() for _ in params]
            return ["->", tvs, infer(body, {**env, **dict(zip(params, tvs))}, s)]
        case [fn, *args]:
            tf = infer(fn, env, s)
            r = fresh()
            unify(tf, ["->", [infer(a, env, s) for a in args], r], s)
            return r

LIST_ENV = {
    "+": ["->", ["int", "int"], "int"],
    "nil": (["'a"], ["list", "'a"]),
    "cons": (["'a"], ["->", ["'a", ["list", "'a"]], ["list", "'a"]]),
    "head": (["'a"], ["->", [["list", "'a"]], "'a"]),
    "tail": (["'a"], ["->", [["list", "'a"]], ["list", "'a"]]),
    "empty?": (["'a"], ["->", [["list", "'a"]], "bool"]),
}

def type_of(e):
    s = {}
    return rename(resolve(infer(e, LIST_ENV, s), s))
```
Polymorphic primitives need no special code: they are type schemes in the starting environment,
and every use instantiates them afresh, which is why `nil` can be an empty list of `int` in one
place and of `bool` in another. Inside its own definition, a recursive function is
**monomorphic** (every recursive call shares the variable `tf`); only after the definition is
complete is it generalised. Allowing polymorphic recursive calls, called **polymorphic recursion**,
makes inference undecidable, so Haskell accepts it only with a type signature. Lesson 5's typed
lists needed `(nil int)` annotations; here, the type of `nil` is worked out from how it is used.
:::
:::

:::summary
- **Type inference** gives each unknown type a **type variable**, generates **constraints** (type equations) from the typing rules, and solves them.
- **Unification** solves a type equation by finding a **most general unifier**: resolve both sides, bind a variable (after the **occurs check**), or unify the parts of two compound types with the same constructor; otherwise fail.
- The inference algorithm gives parameters and application results **fresh** variables and turns every "must be equal" in the typing rules into a call to `unify`. It finds the **principal type** of every typable expression, with no annotations.
- **Let-polymorphism** (Hindley-Milner, Algorithm W): **generalise** a `let`-bound type into a **type scheme** $\forall \alpha.\ t$, quantifying only variables not free in the environment, and **instantiate** a scheme with fresh variables at each use. `lambda` parameters stay monomorphic.
- Limits: the value restriction for mutable references, exponential worst cases, hard-to-localise errors, and undecidability for higher-rank and richer type systems. Most modern languages therefore use **local** (often **bidirectional**) inference with written signatures.
:::
