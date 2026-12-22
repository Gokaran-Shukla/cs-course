---
title: "Subtyping and objects"
minutes: 120
objectives:
  - "State the subsumption rule and the subtyping rules for records, functions, Top and Bot"
  - "Explain contravariance of function arguments and invariance of mutable references"
  - "Implement algorithmic subtyping, joins and meets, and an algorithmic type checker"
  - "Explain variance in generic types and the unsoundness of covariant arrays"
  - "Encode objects as records of closures with open recursion, and track effects with subeffecting"
---

This Java program compiles without a warning:

```java
Object[] things = new String[1];   // a String[] is an Object[]
things[0] = Integer.valueOf(42);   // an Integer is an Object
```

and then crashes on the second line with `java.lang.ArrayStoreException`. Java treats arrays **covariantly**: because
`String` is a subtype of `Object`, `String[]` is a subtype of `Object[]`. That rule is unsound, and Java papers over it
with a run-time check on every array store. TypeScript makes a similar trade for method parameters, on purpose, for
convenience. Subtyping, the idea that a value of one type can be used wherever another is expected, is at the heart of
object-oriented programming, and it is surprisingly easy to get wrong. This lesson derives the correct rules from one
principle, shows why arrays and function arguments behave as they do, builds an algorithmic checker, and then uses
the result to explain objects themselves.

## Subsumption and record subtyping

Write $S <: T$, "$S$ is a **subtype** of $T$", to mean that a value of type $S$ may be used safely in every context
expecting a $T$. Barbara Liskov's **substitution principle** says exactly this. In the type system it becomes one
rule, **subsumption**:

$$
\frac{\Gamma \vdash t : S \quad S <: T}{\Gamma \vdash t : T}\;\textsf{(T-Sub)}
$$

Everything else is the definition of $<:$. Start with **records**, $\{l_1 : T_1, \ldots, l_n : T_n\}$, labelled
products with projection $t.l$. A function that reads a point's `x` field works equally well on a coloured point
with an extra field, so:

$$
\frac{}{\{l_i : T_i\}^{i \le n+k} <: \{l_i : T_i\}^{i \le n}}\;\textsf{(S-RcdWidth)}
\qquad
\frac{S_i <: T_i \text{ for each } i}{\{l_i : S_i\} <: \{l_i : T_i\}}\;\textsf{(S-RcdDepth)}
\qquad
\frac{\{k_j : S_j\} \text{ is a permutation of } \{l_i : T_i\}}{\{k_j : S_j\} <: \{l_i : T_i\}}\;\textsf{(S-RcdPerm)}
$$

**Width**: more fields is more specific. **Depth**: each field may be more specific. **Permutation**: field order does
not matter. Add the general rules

$$
\frac{}{S <: S}\;\textsf{(S-Refl)}
\qquad
\frac{S <: U \quad U <: T}{S <: T}\;\textsf{(S-Trans)}
\qquad
\frac{}{S <: \mathsf{Top}}\;\textsf{(S-Top)}
\qquad
\frac{}{\mathsf{Bot} <: T}\;\textsf{(S-Bot)}
$$

$\mathsf{Top}$ is the type of everything (Java's `Object`, TypeScript's `unknown`), and $\mathsf{Bot}$ the empty type
with no values (TypeScript's `never`, Rust's `!`, Scala's `Nothing`), the type of an expression that never returns,
such as `throw` or an infinite loop. Base types may have their own subtyping, such as $\mathsf{Nat} <: \mathsf{Int}$.
This is **structural** subtyping: it follows the shape of types. Java and C# use **nominal** subtyping, declared by
`extends` and `implements`; Go interfaces, TypeScript and OCaml objects are structural.

## Functions: the variance rule

When is a function type a subtype of another? Suppose a context expects $f : T_1 \to T_2$. It will call $f$ with
arguments of type $T_1$ and use the results as $T_2$s. A function $g : S_1 \to S_2$ can take $f$'s place if

* $g$ accepts everything the context passes, so $T_1 <: S_1$: the argument types go the **other** way; and
* $g$'s results are usable as $T_2$s, so $S_2 <: T_2$: the result types go the **same** way.

$$
\frac{T_1 <: S_1 \quad S_2 <: T_2}{S_1 \to S_2 \;<:\; T_1 \to T_2}\;\textsf{(S-Arrow)}
$$

We say $\to$ is **contravariant** in its argument and **covariant** in its result. A function that accepts any point
and returns a coloured point, $\{x\} \to \{x, c\}$, may stand in for one that is only ever given coloured points and
whose result is only ever used as a point, $\{x, c\} \to \{x\}$. Not the other way round.

:::example A variance puzzle
**Problem.** Let $P = \{x : \mathsf{Nat}\}$ and $P_2 = \{x : \mathsf{Nat}, y : \mathsf{Nat}\}$, so $P_2 <: P$. Decide:

1. $(P \to \mathsf{Nat}) \to \mathsf{Nat} \;<:\; (P_2 \to \mathsf{Nat}) \to \mathsf{Nat}$?
2. $(P_2 \to \mathsf{Nat}) \to \mathsf{Nat} \;<:\; (P \to \mathsf{Nat}) \to \mathsf{Nat}$?

**Plan.** Apply S-Arrow at the outer arrow, then again at the inner one, tracking which side each comparison is on.

**Solution.**

1. The outer arrows have the same result, so by S-Arrow we need the arguments reversed:
   $(P_2 \to \mathsf{Nat}) <: (P \to \mathsf{Nat})$.
2. By S-Arrow again, that needs $P <: P_2$, which is false. So statement 1 is **false**.
3. For statement 2, the outer rule needs $(P \to \mathsf{Nat}) <: (P_2 \to \mathsf{Nat})$, which needs $P_2 <: P$: true.
   So statement 2 is **true**.

**Check.** Read statement 2 as programs. A function $h$ of type $(P_2 \to \mathsf{Nat}) \to \mathsf{Nat}$ calls its
callback with points that have a $y$ field. The context expects a function that will pass callbacks of type
$P \to \mathsf{Nat}$; such callbacks accept any point, so they can certainly handle the $P_2$ values that $h$ gives
them. A variable in a doubly-negative position (left of two arrows) behaves covariantly: the signs multiply, like
$(-1) \times (-1) = +1$. The machine agrees in the next code block.
:::

## Algorithmic subtyping

The declarative rules are clear but hard to implement: S-Trans asks us to invent an intermediate type $U$, and
T-Sub can be applied anywhere, so the typing rules are no longer syntax-directed. The standard fix (Pierce, chapter
16) is to prove that **reflexivity and transitivity are admissible**: they can be removed from the subtyping rules
without changing the relation, as long as the other rules are combined (width, depth and permutation into one record
rule). The resulting **algorithmic subtyping** is a recursive function on the two types.

For typing, subsumption is needed in only one place: where a value meets an expectation, at function application.
The **algorithmic typing** rule for application checks the argument's type against the parameter's with $<:$:

$$
\frac{\Gamma \vdash t_1 : T_{11} \to T_{12} \quad \Gamma \vdash t_2 : T_2 \quad T_2 <: T_{11}}{\Gamma \vdash t_1\ t_2 : T_{12}}\;\textsf{(TA-App)}
$$

The algorithm computes, for each term, its **minimal type**, a subtype of every type the declarative rules give it.
One rule still needs care. In $\mathsf{if}\ c\ \mathsf{then}\ t_2\ \mathsf{else}\ t_3$ the branches may have different
types, and the conditional's minimal type is their **join** $T_2 \vee T_3$: the least type that both are subtypes of.
Joins of records keep the common fields; joins of function types need the **meet** (greatest lower bound) of the
argument types, by contravariance.

```python run
# Types: "Top" | "Bot" | "Nat" | "Int" | "Bool" | ("->", A, B) | ("rec", {label: T}) | ("Ref", T)
BASE = {("Nat", "Int")}                       # Nat <: Int

def is_subtype(S, T):
    """Algorithmic subtyping: syntax-directed, with no separate reflexivity or transitivity rule."""
    if S == T or T == "Top" or S == "Bot": return True                       # S-Refl on atoms, S-Top, S-Bot
    if isinstance(S, str) and isinstance(T, str): return (S, T) in BASE
    match S, T:
        case ("->", S1, S2), ("->", T1, T2):                                   # S-Arrow
            return is_subtype(T1, S1) and is_subtype(S2, T2)                    #   contravariant, covariant
        case ("rec", fs), ("rec", ft):                                         # width + depth + permutation
            return all(l in fs and is_subtype(fs[l], ft[l]) for l in ft)
        case ("Ref", S1), ("Ref", T1):                                         # invariant (see below)
            return is_subtype(S1, T1) and is_subtype(T1, S1)
    return False

def join(S, T):
    """Least upper bound."""
    if is_subtype(S, T): return T
    if is_subtype(T, S): return S
    match S, T:
        case ("->", S1, S2), ("->", T1, T2):
            m = meet(S1, T1)
            return "Top" if m is None else ("->", m, join(S2, T2))
        case ("rec", fs), ("rec", ft):
            return ("rec", {l: join(fs[l], ft[l]) for l in fs if l in ft})
    return "Top"

def meet(S, T):
    """Greatest lower bound; None when the only lower bound would be an empty type."""
    if is_subtype(S, T): return S
    if is_subtype(T, S): return T
    match S, T:
        case ("->", S1, S2), ("->", T1, T2):
            m = meet(S2, T2)
            return None if m is None else ("->", join(S1, T1), m)
        case ("rec", fs), ("rec", ft):
            out = {}
            for l in list(fs) + [k for k in ft if k not in fs]:
                if l in fs and l in ft:
                    m = meet(fs[l], ft[l])
                    if m is None: return None
                    out[l] = m
                else:
                    out[l] = fs.get(l, ft.get(l))
            return ("rec", out)
    return None

def show_ty(T):
    match T:
        case ("->", A, B): return f"({show_ty(A)} → {show_ty(B)})"
        case ("rec", fs): return "{" + ", ".join(f"{l}: {show_ty(u)}" for l, u in fs.items()) + "}"
        case ("Ref", A): return f"Ref {show_ty(A)}"
        case _: return T

def typeof(ctx, t):
    match t:
        case int(): return "Nat" if t >= 0 else "Int"
        case "true" | "false": return "Bool"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, typeof({**ctx, x: A}, b))
        case ("app", f, a):                                                    # TA-App
            F, A = typeof(ctx, f), typeof(ctx, a)
            if not (isinstance(F, tuple) and F[0] == "->"): raise TypeError(f"not a function: {show_ty(F)}")
            if not is_subtype(A, F[1]): raise TypeError(f"{show_ty(A)} is not a subtype of {show_ty(F[1])}")
            return F[2]
        case ("rec", fields): return ("rec", {l: typeof(ctx, u) for l, u in fields.items()})
        case ("proj", r, l):
            R = typeof(ctx, r)
            if not (isinstance(R, tuple) and R[0] == "rec" and l in R[1]): raise TypeError(f"no field {l} in {show_ty(R)}")
            return R[1][l]
        case ("if", c, a, b):                                                  # TA-If: join the branches
            if not is_subtype(typeof(ctx, c), "Bool"): raise TypeError("the condition must be Bool")
            return join(typeof(ctx, a), typeof(ctx, b))
    raise TypeError(f"not a term {t}")

R = lambda **fs: ("rec", fs)
P, P2 = R(x="Nat"), R(x="Nat", y="Nat")
for S, T in [(P2, P), (P, P2), (R(y="Nat", x="Nat"), P2), (R(p=P2), R(p=P)),
             (("->", P, P2), ("->", P2, P)), (("->", P2, P), ("->", P, P2)),
             (("->", ("->", P, "Nat"), "Nat"), ("->", ("->", P2, "Nat"), "Nat")),
             (("->", ("->", P2, "Nat"), "Nat"), ("->", ("->", P, "Nat"), "Nat")),
             (("Ref", P2), ("Ref", P)), ("Nat", "Int")]:
    print(f"{show_ty(S):30} <: {show_ty(T):30} {is_subtype(S, T)}")

V = lambda x: ("var", x)
get_x = ("lam", "p", P, ("proj", V("p"), "x"))
print("get_x {x=3, y=4, c=true} :", show_ty(typeof({}, ("app", get_x, ("rec", {"x": 3, "y": 4, "c": "true"})))))
print("if b then {x=1, y=2} else {x=-1, z=true} :",
      show_ty(typeof({"b": "Bool"}, ("if", V("b"), ("rec", {"x": 1, "y": 2}), ("rec", {"x": -1, "z": "true"})))))
print("join of two function types:", show_ty(join(("->", P2, "Nat"), ("->", R(x="Nat", z="Bool"), "Int"))))
```

The `if` example is worth reading slowly. The branches have types $\{x : \mathsf{Nat}, y : \mathsf{Nat}\}$ and
$\{x : \mathsf{Int}, z : \mathsf{Bool}\}$; their join keeps only the common field $x$, at the join of $\mathsf{Nat}$ and
$\mathsf{Int}$, giving $\{x : \mathsf{Int}\}$. The join of the two function types takes the **meet** of the arguments,
$\{x, y, z\}$, because a function that must accept both argument types must accept a record with all their fields.

:::example The minimal type of a conditional of functions
**Problem.** With $\mathsf{Nat} <: \mathsf{Int}$, find the minimal type of
$\mathsf{if}\ b\ \mathsf{then}\ f\ \mathsf{else}\ g$ where
$f : \{x{:}\mathsf{Nat}\} \to \{x{:}\mathsf{Nat}, y{:}\mathsf{Nat}\}$ and
$g : \{x{:}\mathsf{Nat}, z{:}\mathsf{Bool}\} \to \{x{:}\mathsf{Int}, w{:}\mathsf{Bool}\}$, and say which calls of the result type-check.

**Plan.** The algorithmic rule for `if` takes the join of the branch types. For arrows, the join is
$(S_1 \wedge T_1) \to (S_2 \vee T_2)$: meet the arguments, join the results.

**Solution.**

1. Neither type is a subtype of the other. $f <: g$ fails because $f$'s result has no $w$; $g <: f$ fails because
   $g$ demands an argument with a $z$, which $f$'s callers need not supply. So we need the general case.
2. Meet of the arguments: $\{x{:}\mathsf{Nat}\} \wedge \{x{:}\mathsf{Nat}, z{:}\mathsf{Bool}\} = \{x{:}\mathsf{Nat}, z{:}\mathsf{Bool}\}$,
   since the second is already a subtype of the first.
3. Join of the results: common label $x$, with $\mathsf{Nat} \vee \mathsf{Int} = \mathsf{Int}$, giving $\{x{:}\mathsf{Int}\}$.
4. The conditional has type $\{x{:}\mathsf{Nat}, z{:}\mathsf{Bool}\} \to \{x{:}\mathsf{Int}\}$.

**Check.** Both branch types are subtypes of the answer by S-Arrow: for $f$, the argument check
$\{x, z\} <: \{x\}$ holds by width and the result check $\{x{:}\mathsf{Nat}, y{:}\mathsf{Nat}\} <: \{x{:}\mathsf{Int}\}$
by width and depth; for $g$, the argument types are equal and $\{x{:}\mathsf{Int}, w{:}\mathsf{Bool}\} <: \{x{:}\mathsf{Int}\}$
by width. So a call with
$\{x = 1, z = \mathsf{true}\}$ type-checks and its result's $x$ may be used as an $\mathsf{Int}$; a call with
$\{x = 1\}$ is rejected, rightly, because the `else` branch would read a missing $z$. The block above computes the
same join with `join(...)` if you add the line
`print(show_ty(join(("->", P, P2), ("->", R(x="Nat", z="Bool"), R(x="Int", w="Bool")))))`.
:::

Subtyping and polymorphism combine in **bounded quantification**, $\forall \alpha <: T.\, U$ (System $F_{<:}$, Cardelli
and Wegner 1985), the model of Java's `<T extends Comparable<T>>`. Benjamin Pierce proved in 1992 that subtyping in full
$F_{<:}$ is **undecidable**; practical languages restrict the rule for comparing bounded quantifiers, and Java's own
generics turned out to be undecidable too (Radu Grigore, 2017).

## Mutable references, arrays and variance

Should $\mathsf{Ref}\ S <: \mathsf{Ref}\ T$ when $S <: T$? A reference supports two operations, and they pull in
opposite directions:

* **Reading** ($!r$) produces an $S$, usable as a $T$: that needs $S <: T$, **covariance**.
* **Writing** ($r := v$) must accept every $T$ the context might store, and later readers expecting $S$ will see it:
  that needs $T <: S$, **contravariance**.

So $\mathsf{Ref}$ must be **invariant**: $\mathsf{Ref}\ S <: \mathsf{Ref}\ T$ only when $S <: T$ and $T <: S$. Java arrays
are mutable references to their elements and were made covariant anyway (in 1995, before Java had generics, so that a
generic `sort(Object[])` could accept a `String[]`), hence the run-time check and `ArrayStoreException`. Pierce
(chapter 15) gives the clean fix: split a reference into a read capability $\mathsf{Source}\ T$ (covariant) and a write
capability $\mathsf{Sink}\ T$ (contravariant), with $\mathsf{Ref}\ T <: \mathsf{Source}\ T$ and $\mathsf{Ref}\ T <: \mathsf{Sink}\ T$.

The same analysis applies to every **generic** type: each type parameter has a **variance** determined by whether it
appears in output positions, input positions, or both.

| Language | Covariant ("producer") | Contravariant ("consumer") | Invariant |
|---|---|---|---|
| Scala | `List[+A]` | `Function1[-A, +B]` | `Array[A]` |
| Kotlin, C# | `out T` | `in T` | `T` |
| Java (use-site) | `List<? extends T>` | `List<? super T>` | `List<T>` |
| Rust | `&'a T`, `Box<T>` | `fn(T)` | `&'a mut T`, `Cell<T>` |

Java's slogan "PECS" (producer `extends`, consumer `super`) is S-Arrow in disguise. Exercise 2 asks you to rebuild
Java's bug in a small checker and watch it get stuck.

## Objects as records of closures

What is an object? In the model developed by Luca Cardelli, William Cook, Kim Bruce, Pierce and others, an object is
a **record of functions** (its methods) that share **hidden state** captured in their closures. Subtyping of objects
is then record subtyping: an object with more methods can be used where fewer are needed, which is exactly
"a subclass instance can be used where a superclass instance is expected". Encapsulation is closure scope; no special
mechanism is needed.

**Inheritance** adds one more ingredient: **open recursion**. A method may call another method of the same object
through `self`, and a subclass that overrides the second method changes the behaviour of the first. That means
`self` must refer to the **final** object, which does not exist yet when the superclass's methods are created. The
solution is to make a class a function of `self`, and tie the knot only when an object is created, with a fixed point,
the $\mathsf{fix}$ of lesson 3:

```python run
def counter_class(rep, self):
    """A class: a function from instance variables and self to a record of methods."""
    return {
        "get":  lambda: rep["x"],
        "inc":  lambda: rep.update(x=rep["x"] + 1),
        "inc3": lambda: [self()["inc"]() for _ in range(3)],      # calls inc through self: late binding
    }

def instrumented_class(rep, self):
    sup = counter_class(rep, self)                                # super: the parent's methods, same self
    return {**sup,                                                # inherit
            "inc":   lambda: (rep.update(calls=rep["calls"] + 1), sup["inc"]()),   # override, calling super
            "calls": lambda: rep["calls"]}                                         # extend

def new(cls, **fields):
    rep, obj = dict(fields), None
    obj = cls(rep, lambda: obj)          # tie the knot: self is a thunk returning the finished object
    return obj

c = new(counter_class, x=0)
c["inc3"]()
print("counter after inc3:", c["get"]())

i = new(instrumented_class, x=0, calls=0)
i["inc3"]()
print("instrumented after inc3:", i["get"](), "with", i["calls"](), "calls to inc")

def use(p):                              # needs only {inc, get}: any subtype will do
    p["inc"]()
    return p["get"]()
print("use(c) =", use(c), " use(i) =", use(i))
```

`inc3` was written in the parent class, yet on an instrumented counter it calls the **overriding** `inc`, because it
goes through `self`, and `self` is the finished subclass object. Making `self` a thunk delays the lookup until the
method runs, which is the call-by-value fixed point $Z$ of lesson 1 in object-oriented clothing. Kim Bruce's
*Foundations of Object-Oriented Languages* and Pierce's chapter 18 develop this model fully, including the typing
of `self`, which is where object types become genuinely subtle: a method returning "the type of `self`" breaks naive
subtyping, and languages answer with self types, F-bounded polymorphism (`<T extends Comparable<T>>`), or exact
types.

## Effects as a subtyping lattice

Subtyping is useful beyond objects. An **effect system** annotates each function type with the effects that calling it
may have, $T_1 \xrightarrow{\varepsilon} T_2$, where $\varepsilon$ is a set such as $\{\mathsf{io}, \mathsf{exn}\}$, and the
judgement becomes $\Gamma \vdash t : T \mathbin{!} \varepsilon$: "$t$ has type $T$ and running it may cause effects
$\varepsilon$". A function with fewer effects can stand in for one allowed more, so effects are **covariant**:

$$
\frac{T_1 <: S_1 \quad S_2 <: T_2 \quad \varepsilon \subseteq \varepsilon'}{S_1 \xrightarrow{\varepsilon} S_2 \;<:\; T_1 \xrightarrow{\varepsilon'} T_2}
\qquad
\frac{\Gamma \vdash t_1 : T_{11} \xrightarrow{\varepsilon} T_{12} \mathbin{!} \varepsilon_1 \quad \Gamma \vdash t_2 : T_2 \mathbin{!} \varepsilon_2 \quad T_2 <: T_{11}}
{\Gamma \vdash t_1\ t_2 : T_{12} \mathbin{!} \varepsilon_1 \cup \varepsilon_2 \cup \varepsilon}
$$

An application has the effects of evaluating the function, the argument, and then the call's **latent** effect. Java's
checked exceptions are an effect system (`throws` clauses, with overriding methods allowed to throw *fewer*
exceptions: covariance again); so are Koka's row-typed effects, and, informally, Rust's `unsafe` and `async`
markers. Lucassen and Gifford introduced the idea in 1988. Exercise 5 builds one.

:::warning Common mistakes
1. **Making function arguments covariant.** It feels natural ("a function on cats is a function on animals") but is
   backwards: a function on animals can be used as a function on cats. Eiffel made method arguments covariant and
   needed run-time "catcall" checks as a result.
2. **Making mutable containers covariant.** Any type that is both read and written must be invariant. Covariant arrays
   are Java's and C#'s famous hole.
3. **Forgetting joins at conditionals.** Without subsumption at `if`, the checker must compute the least upper bound;
   requiring equal branch types rejects good programs, and picking either branch's type is unsound.
4. **Expecting transitivity in the algorithm.** Algorithmic subtyping has no S-Trans rule; it is admissible. An
   implementation that searches for an intermediate type is both slow and unnecessary.
5. **Calling methods on `this` in a constructor.** With open recursion, a superclass constructor that calls an
   overridable method runs the **subclass's** version before the subclass's fields exist, a classic bug in Java and C++.
:::

:::quiz Quick check
- q: "Which of these subtyping statements hold? Here $P = \\{x{:}\\mathsf{Nat}\\}$ and $P_2 = \\{x{:}\\mathsf{Nat}, y{:}\\mathsf{Nat}\\}$. Select all that apply."
  type: multi
  options: ["$P_2 <: P$", "$P \\to P_2 \\;<:\\; P_2 \\to P$", "$P_2 \\to P \\;<:\\; P \\to P_2$", "$\\mathsf{Ref}\\ P_2 <: \\mathsf{Ref}\\ P$"]
  answer: [A, B]
  solution: |
    1. A: width subtyping, $P_2$ has an extra field. True.
    2. B: S-Arrow needs $P_2 <: P$ (arguments, reversed) and $P_2 <: P$ (results). Both hold. True.
    3. C: needs $P <: P_2$ for the arguments, which fails. False.
    4. D: references are invariant; we would also need $P <: P_2$. False.
- q: "What is the join of $\\{a{:}\\mathsf{Nat}, b{:}\\mathsf{Bool}\\}$ and $\\{a{:}\\mathsf{Int}, c{:}\\mathsf{Nat}\\}$, with $\\mathsf{Nat} <: \\mathsf{Int}$?"
  options: ["$\\{a{:}\\mathsf{Int}\\}$", "$\\{a{:}\\mathsf{Nat}\\}$", "$\\{a{:}\\mathsf{Int}, b{:}\\mathsf{Bool}, c{:}\\mathsf{Nat}\\}$", "$\\mathsf{Top}$"]
  answer: A
  solution: |
    1. A join of records keeps only the labels present in both: here only $a$.
    2. The field's type is the join of $\mathsf{Nat}$ and $\mathsf{Int}$, which is $\mathsf{Int}$. So the join is $\{a{:}\mathsf{Int}\}$: **A**.
    3. B is a lower bound of the field types, not an upper bound ($\mathsf{Int} \not<: \mathsf{Nat}$). C is the meet (it has all fields). D is an upper bound but not the least.
- q: "Why must $\\mathsf{Ref}$ be invariant?"
  options: ["Because references are values", "Because reading needs covariance and writing needs contravariance, so only equal types satisfy both", "Because the store typing must be a list", "It need not: covariant references are sound"]
  answer: B
  solution: |
    1. Reading through a $\mathsf{Ref}\ S$ used as a $\mathsf{Ref}\ T$ yields an $S$ where a $T$ is expected: needs $S <: T$.
    2. Writing a $T$ into it stores a $T$ that other readers expecting $S$ will see: needs $T <: S$.
    3. Both together force $S$ and $T$ to be mutual subtypes: **B**. D is exactly Java's array mistake; A and C are irrelevant.
- q: "In the object encoding, why is `self` passed as a thunk `lambda: obj` rather than as the object?"
  options: ["To make method calls faster", "Because the final object does not exist yet when the class function runs, and late binding needs the final (possibly subclass) object", "To prevent subclasses from overriding methods", "Because Python closures cannot capture dictionaries"]
  answer: B
  solution: |
    1. The class function builds the methods; only after it returns does the object exist. A method that calls another through `self` must reach the object as finally assembled, including subclass overrides.
    2. Delaying the lookup with a thunk (the call-by-value fixed point) achieves this: **B**.
    3. A is false (it is slightly slower). C is the opposite of the purpose. D is false.
:::

## Exercises

:::exercise [easy] Record subtyping
Write `is_subtype(S, T)` for types built from `"Top"`, the base types `"Nat"`, `"Int"`, `"Bool"` with
$\mathsf{Nat} <: \mathsf{Int}$, and records `("rec", {label: type})`, with width, depth and permutation subtyping.

```python starter
def is_subtype(S, T):
    pass
```

```python tests
R = lambda **fs: ("rec", fs)
assert is_subtype("Nat", "Int") and not is_subtype("Int", "Nat")
assert is_subtype("Bool", "Top") and is_subtype(R(a="Nat"), "Top")
assert is_subtype(R(x="Nat", y="Nat"), R(x="Nat")), "width"
assert not is_subtype(R(x="Nat"), R(x="Nat", y="Nat"))
assert is_subtype(R(x="Nat"), R(x="Int")), "depth"
assert is_subtype(R(y="Bool", x="Nat"), R(x="Nat", y="Bool")), "permutation"
assert is_subtype(R(p=R(x="Nat", y="Nat"), q="Nat"), R(p=R(x="Int"))), "width and depth, nested"
assert not is_subtype(R(x="Bool"), R(x="Nat"))
assert not is_subtype("Top", R())
assert is_subtype(R(), R()) and is_subtype(R(a="Nat"), R())
```

:::solution
```python
def is_subtype(S, T):
    if S == T or T == "Top":
        return True
    if (S, T) == ("Nat", "Int"):
        return True
    if isinstance(S, tuple) and isinstance(T, tuple) and S[0] == T[0] == "rec":
        fs, ft = S[1], T[1]
        return all(l in fs and is_subtype(fs[l], ft[l]) for l in ft)
    return False
```
One line handles all three record rules at once: every label the supertype requires must be present (**width**,
because extra labels in `fs` are ignored), with a subtype (**depth**), looked up by name (**permutation**, because
dictionaries have no order). This combined rule is why reflexivity and transitivity are not needed algorithmically.
:::
:::

:::exercise [easy] Rebuild Java's array bug
The starter contains a small language with records and references, a checker whose `Ref` rule can be switched to
**covariant** (as Java arrays are), and an evaluator that raises `Stuck` when a projection finds no such field. Write a
program `prog` that the covariant checker accepts, the correct (invariant) checker rejects, and that gets stuck.

```python starter
class Stuck(Exception): pass

def is_subtype(S, T, covariant_refs=False):
    if S == T or T == "Top": return True
    match S, T:
        case ("->", S1, S2), ("->", T1, T2):
            return is_subtype(T1, S1, covariant_refs) and is_subtype(S2, T2, covariant_refs)
        case ("rec", fs), ("rec", ft):
            return all(l in fs and is_subtype(fs[l], ft[l], covariant_refs) for l in ft)
        case ("Ref", S1), ("Ref", T1):
            if covariant_refs: return is_subtype(S1, T1, True)          # the bug
            return is_subtype(S1, T1) and is_subtype(T1, S1)
    return False

def typeof(ctx, t, cov=False):
    ty = lambda u, c=ctx: typeof(c, u, cov)
    match t:
        case int(): return "Nat"
        case "unit": return "Unit"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, ty(b, {**ctx, x: A}))
        case ("app", f, a):
            F, A = ty(f), ty(a)
            if F[0] != "->" or not is_subtype(A, F[1], cov): raise TypeError("bad application")
            return F[2]
        case ("let", x, a, b): return ty(b, {**ctx, x: ty(a)})
        case ("rec", fs): return ("rec", {l: ty(u) for l, u in fs.items()})
        case ("proj", r, l):
            R = ty(r)
            if R[0] != "rec" or l not in R[1]: raise TypeError(f"no field {l}")
            return R[1][l]
        case ("ref", a): return ("Ref", ty(a))
        case ("deref", a):
            R = ty(a)
            if R[0] != "Ref": raise TypeError("deref of a non-reference")
            return R[1]
        case ("assign", a, b):
            R, B = ty(a), ty(b)
            if R[0] != "Ref" or not is_subtype(B, R[1], cov): raise TypeError("bad assignment")
            return "Unit"
    raise TypeError(f"not a term {t}")

def evaluate(t, env, store):
    ev = lambda u, e=env: evaluate(u, e, store)
    match t:
        case int() | "unit": return t
        case ("var", x): return env[x]
        case ("lam", x, _, b): return ("closure", x, b, env)
        case ("app", f, a):
            _, x, b, cenv = ev(f)
            return ev(b, {**cenv, x: ev(a)})
        case ("let", x, a, b): return ev(b, {**env, x: ev(a)})
        case ("rec", fs): return {l: ev(u) for l, u in fs.items()}
        case ("proj", r, l):
            v = ev(r)
            if l not in v: raise Stuck(f"record {v} has no field {l}")
            return v[l]
        case ("ref", a):
            store.append(ev(a)); return ("loc", len(store) - 1)
        case ("deref", a): return store[ev(a)[1]]
        case ("assign", a, b):
            loc = ev(a); store[loc[1]] = ev(b); return "unit"

V = lambda x: ("var", x)
prog = None
```

```python tests
assert typeof({}, prog, cov=True) is not None, "the covariant checker must accept prog"
try:
    typeof({}, prog)
    assert False, "the invariant checker must reject prog"
except TypeError:
    pass
try:
    evaluate(prog, {}, [])
    assert False, "prog must get stuck"
except Stuck:
    pass
```

:::hint
Allocate a reference to a record with fields `x` and `y`. Pass it to a function whose parameter has type
`Ref {x: Nat}`; that function overwrites the cell with a record that has only `x`. Afterwards, read `y` through the
original reference.
:::

:::solution
```python
class Stuck(Exception): pass

def is_subtype(S, T, covariant_refs=False):
    if S == T or T == "Top": return True
    match S, T:
        case ("->", S1, S2), ("->", T1, T2):
            return is_subtype(T1, S1, covariant_refs) and is_subtype(S2, T2, covariant_refs)
        case ("rec", fs), ("rec", ft):
            return all(l in fs and is_subtype(fs[l], ft[l], covariant_refs) for l in ft)
        case ("Ref", S1), ("Ref", T1):
            if covariant_refs: return is_subtype(S1, T1, True)
            return is_subtype(S1, T1) and is_subtype(T1, S1)
    return False

def typeof(ctx, t, cov=False):
    ty = lambda u, c=ctx: typeof(c, u, cov)
    match t:
        case int(): return "Nat"
        case "unit": return "Unit"
        case ("var", x): return ctx[x]
        case ("lam", x, A, b): return ("->", A, ty(b, {**ctx, x: A}))
        case ("app", f, a):
            F, A = ty(f), ty(a)
            if F[0] != "->" or not is_subtype(A, F[1], cov): raise TypeError("bad application")
            return F[2]
        case ("let", x, a, b): return ty(b, {**ctx, x: ty(a)})
        case ("rec", fs): return ("rec", {l: ty(u) for l, u in fs.items()})
        case ("proj", r, l):
            R = ty(r)
            if R[0] != "rec" or l not in R[1]: raise TypeError(f"no field {l}")
            return R[1][l]
        case ("ref", a): return ("Ref", ty(a))
        case ("deref", a):
            R = ty(a)
            if R[0] != "Ref": raise TypeError("deref of a non-reference")
            return R[1]
        case ("assign", a, b):
            R, B = ty(a), ty(b)
            if R[0] != "Ref" or not is_subtype(B, R[1], cov): raise TypeError("bad assignment")
            return "Unit"
    raise TypeError(f"not a term {t}")

def evaluate(t, env, store):
    ev = lambda u, e=env: evaluate(u, e, store)
    match t:
        case int() | "unit": return t
        case ("var", x): return env[x]
        case ("lam", x, _, b): return ("closure", x, b, env)
        case ("app", f, a):
            _, x, b, cenv = ev(f)
            return ev(b, {**cenv, x: ev(a)})
        case ("let", x, a, b): return ev(b, {**env, x: ev(a)})
        case ("rec", fs): return {l: ev(u) for l, u in fs.items()}
        case ("proj", r, l):
            v = ev(r)
            if l not in v: raise Stuck(f"record {v} has no field {l}")
            return v[l]
        case ("ref", a):
            store.append(ev(a)); return ("loc", len(store) - 1)
        case ("deref", a): return store[ev(a)[1]]
        case ("assign", a, b):
            loc = ev(a); store[loc[1]] = ev(b); return "unit"

V = lambda x: ("var", x)
P = ("rec", {"x": "Nat"})
prog = ("let", "r", ("ref", ("rec", {"x": 1, "y": 2})),
        ("let", "w", ("lam", "s", ("Ref", P), ("assign", V("s"), ("rec", {"x": 3}))),
         ("let", "_", ("app", V("w"), V("r")),
          ("proj", ("deref", V("r")), "y"))))
```
`r` has type `Ref {x: Nat, y: Nat}`. The covariant rule lets it pass as a `Ref {x: Nat}`, through which `w` legally
stores a record without `y`. The original alias `r` still promises a `y`, so the final projection is well typed and
gets stuck. This is `Object[] a = new String[1]; a[0] = 42;` exactly: two aliases at different types, one used to
write and the other to read. Java detects the bad write at run time; our evaluator detects the bad read.
:::
:::

:::exercise [medium] Joins and meets
Write `join(S, T)` and `meet(S, T)` for types built from `"Top"`, `"Nat"`, `"Int"`, `"Bool"` (with
$\mathsf{Nat} <: \mathsf{Int}$), function types and records. `meet` returns `None` when two types have no common
subtype (for example `Nat` and `Bool`, in a language without `Bot`). The starter provides `is_subtype`.

```python starter
def is_subtype(S, T):
    if S == T or T == "Top": return True
    if (S, T) == ("Nat", "Int"): return True
    match S, T:
        case ("->", S1, S2), ("->", T1, T2): return is_subtype(T1, S1) and is_subtype(S2, T2)
        case ("rec", fs), ("rec", ft): return all(l in fs and is_subtype(fs[l], ft[l]) for l in ft)
    return False

def join(S, T):
    pass

def meet(S, T):
    pass
```

```python tests
R = lambda **fs: ("rec", fs)
F = lambda A, B: ("->", A, B)
assert join("Nat", "Int") == "Int" and meet("Nat", "Int") == "Nat"
assert join("Nat", "Bool") == "Top" and meet("Nat", "Bool") is None
assert join(R(a="Nat", b="Bool"), R(a="Int", c="Nat")) == R(a="Int")
assert meet(R(a="Nat", b="Bool"), R(a="Int", c="Nat")) == R(a="Nat", b="Bool", c="Nat")
assert meet(R(a="Nat"), R(a="Bool")) is None
assert join(F("Int", "Nat"), F("Nat", "Bool")) == F("Nat", "Top")
assert join(F(R(x="Nat"), "Nat"), F(R(y="Nat"), "Nat")) == F(R(x="Nat", y="Nat"), "Nat")
assert join(F("Nat", "Nat"), F("Bool", "Nat")) == "Top", "no common argument type"
assert meet(F("Nat", "Nat"), F("Bool", "Int")) == F("Top", "Nat")
assert join(F("Nat", "Nat"), R()) == "Top"
for S in ["Nat", R(a="Nat"), F("Int", "Nat")]:
    for T in ["Int", R(a="Int", b="Nat"), F("Nat", "Int")]:
        J = join(S, T)
        assert is_subtype(S, J) and is_subtype(T, J), f"join({S}, {T}) is not an upper bound"
```

:::hint
If one type is a subtype of the other, the answer is immediate. Otherwise, for two records, the join keeps common
labels (joining their types) and the meet takes all labels (meeting common ones). For two functions, the join is
$(S_1 \wedge T_1) \to (S_2 \vee T_2)$ and the meet is $(S_1 \vee T_1) \to (S_2 \wedge T_2)$: arguments flip. If a
needed meet does not exist, the join of the functions is `Top` and their meet does not exist.
:::

:::solution
```python
def is_subtype(S, T):
    if S == T or T == "Top": return True
    if (S, T) == ("Nat", "Int"): return True
    match S, T:
        case ("->", S1, S2), ("->", T1, T2): return is_subtype(T1, S1) and is_subtype(S2, T2)
        case ("rec", fs), ("rec", ft): return all(l in fs and is_subtype(fs[l], ft[l]) for l in ft)
    return False

def join(S, T):
    if is_subtype(S, T): return T
    if is_subtype(T, S): return S
    match S, T:
        case ("->", S1, S2), ("->", T1, T2):
            m = meet(S1, T1)
            return "Top" if m is None else ("->", m, join(S2, T2))
        case ("rec", fs), ("rec", ft):
            return ("rec", {l: join(fs[l], ft[l]) for l in fs if l in ft})
    return "Top"

def meet(S, T):
    if is_subtype(S, T): return S
    if is_subtype(T, S): return T
    match S, T:
        case ("->", S1, S2), ("->", T1, T2):
            m = meet(S2, T2)
            return None if m is None else ("->", join(S1, T1), m)
        case ("rec", fs), ("rec", ft):
            out = {}
            for l in list(fs) + [k for k in ft if k not in fs]:
                if l in fs and l in ft:
                    m = meet(fs[l], ft[l])
                    if m is None:
                        return None
                    out[l] = m
                else:
                    out[l] = fs.get(l, ft.get(l))
            return ("rec", out)
    return None
```
Joins and meets are defined by mutual recursion because of contravariance: an upper bound of two function types must
accept what **both** accept, a lower bound of their argument types. Pierce (chapter 16) proves that with $\mathsf{Top}$,
joins always exist, while meets may not (here, `Nat` and `Bool`); adding $\mathsf{Bot}$ makes the subtype relation a
lattice with both. Note that `meet` of two records with a conflicting common field fails as a whole.
:::
:::

:::exercise [medium] Variance of a type variable
Write `variance(T, a)` returning the set of **polarities** at which type variable `a` occurs in `T`: `"+"` for
covariant (positive) positions and `"-"` for contravariant (negative) ones. Types are base strings, `("tvar", b)`,
`("->", A, B)`, records `("rec", {l: T})`, `("Ref", T)` (invariant: any occurrence counts as both), `("Source", T)`
(covariant) and `("Sink", T)` (contravariant). A generic type `G[a]` may safely be declared covariant in `a` exactly
when the result is a subset of `{"+"}`.

```python starter
def variance(T, a):
    pass
```

```python tests
TV = lambda b: ("tvar", b)
assert variance(TV("a"), "a") == {"+"}
assert variance(TV("b"), "a") == set() and variance("Nat", "a") == set()
assert variance(("->", TV("a"), "Nat"), "a") == {"-"}
assert variance(("->", ("->", TV("a"), "Nat"), "Nat"), "a") == {"+"}, "two flips make a plus"
assert variance(("->", TV("a"), TV("a")), "a") == {"+", "-"}
assert variance(("Ref", TV("a")), "a") == {"+", "-"}
assert variance(("Source", ("->", "Nat", TV("a"))), "a") == {"+"}
assert variance(("Sink", ("->", TV("a"), "Nat")), "a") == {"+"}
assert variance(("rec", {"x": TV("a"), "f": ("->", TV("a"), "Nat")}), "a") == {"+", "-"}
assert variance(("rec", {}), "a") == set()
```

:::hint
Recurse with a helper that flips `"+"` and `"-"`. An arrow flips its argument side; a `Sink` flips its contents; a
`Ref` turns any non-empty result into both polarities.
:::

:::solution
```python
def flip(p):
    return {{"+": "-", "-": "+"}[x] for x in p}

def variance(T, a):
    match T:
        case ("tvar", b):
            return {"+"} if b == a else set()
        case ("->", A, B):
            return flip(variance(A, a)) | variance(B, a)
        case ("rec", fs):
            return set().union(*(variance(U, a) for U in fs.values()))
        case ("Ref", A):
            return {"+", "-"} if variance(A, a) else set()
        case ("Source", A):
            return variance(A, a)
        case ("Sink", A):
            return flip(variance(A, a))
        case _:
            return set()
```
This is the check that Scala and Kotlin compilers perform on `+A`/`out T` declarations: a type parameter declared
covariant may appear only in positive positions of the class's method signatures. The sign rule, "positive under an
even number of argument positions", is S-Arrow applied repeatedly. `Ref` is invariant because it is a `Source` and a
`Sink` at once.
:::
:::

:::exercise [hard] An effect system with subeffecting
Implement `typeof(ctx, t)` returning `(type, effects)` where effects is a `frozenset`. Types are `"Nat"`, `"Unit"` and
annotated arrows `("->", A, latent, B)` with `latent` a frozenset. Terms: integers (pure), `"unit"`,
`("var", x)`, `("lam", x, A, body)` (pure to build; the body's effects become the latent effect), `("app", f, a)`
(effects of `f`, of `a`, and the latent effect; the argument's type must be a **subtype** of the parameter's),
`("print", t)` (needs `Nat`, adds `"io"`, type `Unit`), `("raise", T)` (type `T`, effect `"exn"`), `("try", t, h)`
(both of the same type; removes `"exn"` from `t`'s effects and adds `h`'s) and `("seq", t1, t2)`. Write `sub(S, T)`
with the effect-annotated S-Arrow rule. Raise `TypeError` for ill-typed programs.

```python starter
def sub(S, T):
    pass

def typeof(ctx, t):
    pass
```

```python tests
V = lambda x: ("var", x)
E = frozenset
loud = ("lam", "n", "Nat", ("seq", ("print", V("n")), V("n")))
assert typeof({}, loud) == (("->", "Nat", E({"io"}), "Nat"), E()), "building a closure is pure"
assert typeof({}, ("app", loud, 3)) == ("Nat", E({"io"}))
risky = ("lam", "n", "Nat", ("raise", "Nat"))
assert typeof({}, ("try", ("app", risky, 1), 0)) == ("Nat", E())
assert typeof({}, ("try", ("app", loud, ("app", risky, 1)), 0)) == ("Nat", E({"io"}))
pure_id = ("lam", "n", "Nat", V("n"))
IOF, PURE = ("->", "Nat", E({"io"}), "Nat"), ("->", "Nat", E(), "Nat")
use_io = ("lam", "f", IOF, ("app", V("f"), 1))
use_pure = ("lam", "f", PURE, ("app", V("f"), 1))
assert typeof({}, ("app", use_io, pure_id)) == ("Nat", E({"io"})), "pure where io is allowed: fine"
assert typeof({}, ("app", use_pure, pure_id)) == ("Nat", E())
assert sub(PURE, IOF) and not sub(IOF, PURE)
assert sub(("->", IOF, E(), "Nat"), ("->", PURE, E(), "Nat")), "contravariant in the argument"
for bad in [("app", use_pure, loud), ("print", "unit"), ("try", 1, "unit"),
            ("app", ("lam", "g", ("->", PURE, E(), "Nat"), ("app", V("g"), pure_id)), use_io)]:
    try:
        typeof({}, bad)
        assert False, f"{bad} should be rejected"
    except TypeError:
        pass
```

:::hint
`sub`: equal types are subtypes; for two arrows, check the argument types the other way round, the latent effects
with `<=` (subset), and the results the same way round. In `typeof`, a `lam` types its body to get `(B, e)` and
returns `(("->", A, e, B), frozenset())`. An `app` unions three effect sets.
:::

:::solution
```python
def sub(S, T):
    if S == T:
        return True
    match S, T:
        case ("->", S1, e1, S2), ("->", T1, e2, T2):
            return sub(T1, S1) and e1 <= e2 and sub(S2, T2)
    return False

def typeof(ctx, t):
    match t:
        case int(): return "Nat", frozenset()
        case "unit": return "Unit", frozenset()
        case ("var", x): return ctx[x], frozenset()
        case ("lam", x, A, b):
            B, e = typeof({**ctx, x: A}, b)
            return ("->", A, e, B), frozenset()
        case ("app", f, a):
            (F, ef), (A, ea) = typeof(ctx, f), typeof(ctx, a)
            if not (isinstance(F, tuple) and F[0] == "->"):
                raise TypeError("applying a non-function")
            if not sub(A, F[1]):
                raise TypeError("argument type is not a subtype of the parameter type")
            return F[3], ef | ea | F[2]
        case ("print", a):
            A, e = typeof(ctx, a)
            if A != "Nat":
                raise TypeError("print needs a Nat")
            return "Unit", e | {"io"}
        case ("raise", T):
            return T, frozenset({"exn"})
        case ("try", a, h):
            (A, ea), (H, eh) = typeof(ctx, a), typeof(ctx, h)
            if A != H:
                raise TypeError("the body and the handler must have the same type")
            return A, (ea - {"exn"}) | eh
        case ("seq", a, b):
            (_, ea), (B, eb) = typeof(ctx, a), typeof(ctx, b)
            return B, ea | eb
    raise TypeError(f"not a term: {t}")
```
The key distinction is between the effect of **evaluating** an expression and the **latent** effect stored in a
function type, released when the function is called. A `lam` is a value, so evaluating it does nothing (pure), even
if its body prints. Subeffecting makes `pure_id` acceptable where an `io` function is expected, because doing less is
always safe; the last rejected program shows the contravariant flip: `use_io` *calls* an `io` function, so it cannot
pass for a function that promises purity. Real effect systems add **effect polymorphism** (`map` has whatever effect
its argument has), which is what Koka's row-polymorphic effects provide.
:::
:::

:::exercise [hard] A class system with super and self
Using the lesson's encoding, write `new(cls, **fields)`, and two "classes" on top of `point_class` (given):

* `moving_class`: inherits from `point_class` and adds `"move"`, which increments `x` and returns the result of calling
  **`describe` through self**.
* `labelled_class`: inherits from `moving_class` and overrides `"describe"` to return `"label:" + super's describe`.

The tests check late binding (a moving, labelled point's `move` must use the **overriding** `describe`), super calls,
independent state for each object, and that a labelled point can be used wherever a point is expected.

```python starter
def point_class(rep, self):
    return {
        "get_x": lambda: rep["x"],
        "describe": lambda: f"point at {self()['get_x']()}",
    }

def moving_class(rep, self):
    pass

def labelled_class(rep, self):
    pass

def new(cls, **fields):
    pass
```

```python tests
p = new(point_class, x=1)
assert p["describe"]() == "point at 1"
m = new(moving_class, x=1)
assert m["move"]() == "point at 2" and m["get_x"]() == 2
l = new(labelled_class, x=5, label="A")
assert l["describe"]() == "A:point at 5", "override with a super call"
assert l["move"]() == "A:point at 6", "move, inherited, must call the overriding describe through self"
l2 = new(labelled_class, x=0, label="B")
l2["move"]()
assert l["get_x"]() == 6 and l2["get_x"]() == 1, "objects must have independent state"
def show_point(obj):                       # a client that needs only {get_x, describe}
    return obj["describe"]()
assert [show_point(o) for o in (p, m, l)] == ["point at 1", "point at 2", "A:point at 6"]
```

:::hint
A subclass calls its parent class with the **same** `rep` and `self`, keeps the resulting dictionary as `sup`, and
returns `{**sup, ...new or overriding methods...}`. Overriding methods call `sup["describe"]()` for super;
inherited methods that should be late-bound go through `self()`. In `new`, create the representation dictionary and
pass `lambda: obj` as self before `obj` is assigned. The label is just another instance variable in `rep`.
:::

:::solution
```python
def point_class(rep, self):
    return {
        "get_x": lambda: rep["x"],
        "describe": lambda: f"point at {self()['get_x']()}",
    }

def moving_class(rep, self):
    sup = point_class(rep, self)
    def move():
        rep["x"] += 1
        return self()["describe"]()          # late-bound: may be overridden below us
    return {**sup, "move": move}

def labelled_class(rep, self):
    sup = moving_class(rep, self)
    return {**sup, "describe": lambda: f"{rep['label']}:{sup['describe']()}"}

def new(cls, **fields):
    rep, obj = dict(fields), None
    obj = cls(rep, lambda: obj)
    return obj
```
`move` was written in `moving_class`, before `labelled_class` existed, yet on a labelled object it prints the label,
because `self()` returns the finished, most-derived object: that is **open recursion**, and it is precisely what
distinguishes inheritance from simple delegation. The super call `sup['describe']` is **statically** bound to the
parent's version, so it does not loop. Each `new` creates a fresh `rep`, which is why objects do not share state, and
the result is a plain record, so a labelled point is usable by any client that needs only `get_x` and `describe`:
record width subtyping is subclass substitutability.
:::
:::

:::summary
- Subsumption lets a term of type $S$ be used at any supertype $T$; $S <: T$ must mean "safe to substitute".
- Records subtype by width, depth and permutation; $\mathsf{Top}$ is above and $\mathsf{Bot}$ below everything.
- Functions are contravariant in arguments and covariant in results; mutable references are invariant, so covariant
  arrays (Java, C#) need run-time checks.
- Algorithmic subtyping drops reflexivity and transitivity; algorithmic typing checks $<:$ at application and takes
  **joins** at conditionals, computing minimal types.
- Variance generalises to every generic type: producers are covariant, consumers contravariant, both invariant.
- Objects are records of closures; inheritance needs open recursion through a late-bound `self`, a fixed point.
- Effect systems annotate arrows with latent effects; subeffecting is covariant in the effect set.
:::
