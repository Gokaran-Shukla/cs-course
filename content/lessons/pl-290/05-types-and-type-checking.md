---
title: "Types and type checking"
minutes: 80
objectives:
  - "Explain what a type error is, and place languages on the static/dynamic and strong/weak axes"
  - "Read and write typing rules of the form Γ ⊢ e : t, and build typing derivations by hand"
  - "Implement a type checker for a small language with functions, and produce helpful error messages"
  - "Explain soundness, why static checking is conservative, and what gradual typing adds"
---

Ask three languages to multiply the strings `"5"` and `"2"`. Python starts running your program
and stops at that line with `TypeError: can't multiply sequence by non-int of type 'str'`.
JavaScript runs it happily and answers `10`, having quietly turned both strings into numbers.
Haskell refuses to run the program at all: it reports the mistake, with the line number, before
a single instruction executes. Three different answers to one question: **when** should a
language notice that an operation makes no sense, and **what** should it do then? This lesson
gives you the vocabulary to compare those answers, and then you will build the Haskell-style
answer for Fun: a **type checker** that finds such mistakes without running the program.

## What types are for

A **type** is a set of values together with the operations that make sense on them: `int` is
the integers with `+`, `*` and `<`; `bool` is `true` and `false` with `if`, `and` and `not`. A
**type error** is an attempt to apply an operation to a value outside the set it was designed for:
adding a boolean, calling a number, taking the `if` of a string. A language is **type safe** if
no program can perform such an operation and carry on with a meaningless result.

Languages differ along two independent axes:

* **Static** versus **dynamic** typing is about **when** types are checked. A **static** type
  checker examines the program text before it runs and rejects programs that might go wrong. A
  **dynamically** typed language attaches a **tag** to every value at run time and checks the tags
  when an operation is performed, as your interpreter's `num` and `boolean` helpers did in
  lesson 2.
* **Strong** versus **weak** typing is about **what happens** on a mismatch. A strongly typed
  language refuses; a weakly typed one performs an implicit **coercion** (a conversion you did not
  ask for) or, in the worst case, reinterprets the bits.

| | Strong (mismatches are errors) | Weak (mismatches are coerced) |
|---|---|---|
| **Static** (checked before running) | Haskell, OCaml, Rust, Java, Fun after this lesson | C (`int` from a pointer, unchecked casts) |
| **Dynamic** (checked while running) | Python, Ruby, Scheme, Fun before this lesson | JavaScript, PHP, Perl |

"Strong" and "weak" are informal terms, and every language has some coercions (Python turns
`1 + 2.5` into a float), but the extremes are instructive:

```javascript run
console.log("5" * "2");        // both strings coerced to numbers: 10
console.log("5" + 2);          // + prefers strings: "52"
console.log("5" - 2);          // - only does numbers: 3
console.log([] + {});          // "[object Object]"
console.log(true + true);      // 2
console.log("b" + "a" + +"a" + "a");   // +"a" is NaN: "baNaNa"
```

Each of these was a deliberate design choice in 1995, made to keep web pages running whatever
their authors typed. The cost is that a mistake surfaces far from where it was made, as a strange
value rather than an error. TypeScript, which adds static types to JavaScript, exists largely to
catch these mistakes before the code runs.

## Typing rules

A static type system for Fun assigns a type to every expression. The types are:

* `int` and `bool`;
* **function types**, written `(-> (t1 ... tn) t)` in S-expression syntax and
  $(t_1, \ldots, t_n) \to t$ in maths: the type of functions taking arguments of types
  $t_1, \ldots, t_n$ and returning a $t$.

A variable's type depends on where it is bound, so the checker needs a **type environment**
$\Gamma$ (gamma), mapping names to types, just as the interpreter needed an environment mapping
names to values. The **typing judgement** $\Gamma \vdash e : t$ reads "in type environment
$\Gamma$, expression $e$ has type $t$". The rules look like the big-step rules of lesson 2, with
types where values were:

$$
\frac{}{\Gamma \vdash n : \mathtt{int}}
\qquad
\frac{x : t \in \Gamma}{\Gamma \vdash x : t}
\qquad
\frac{\Gamma \vdash e_1 : \mathtt{int} \quad \Gamma \vdash e_2 : \mathtt{int}}{\Gamma \vdash (+\ e_1\ e_2) : \mathtt{int}}
$$

$$
\frac{\Gamma \vdash c : \mathtt{bool} \quad \Gamma \vdash e_1 : t \quad \Gamma \vdash e_2 : t}{\Gamma \vdash (\mathtt{if}\ c\ e_1\ e_2) : t}
\qquad
\frac{\Gamma \vdash e_1 : t_1 \quad \Gamma, x : t_1 \vdash e_2 : t_2}{\Gamma \vdash (\mathtt{let}\ (x\ e_1)\ e_2) : t_2}
$$

$$
\frac{\Gamma, x_1 : t_1, \ldots, x_n : t_n \vdash b : t}{\Gamma \vdash (\mathtt{lambda}\ ((x_1\ t_1) \ldots (x_n\ t_n))\ b) : (t_1, \ldots, t_n) \to t}
\qquad
\frac{\Gamma \vdash f : (t_1, \ldots, t_n) \to t \quad \Gamma \vdash a_i : t_i \text{ for each } i}{\Gamma \vdash (f\ a_1 \ldots a_n) : t}
$$

Three things to notice:

1. The `if` rule demands that **both branches have the same type**, because the checker does not
   know which branch will run. This is the price of checking before running.
2. The `lambda` rule needs the parameter types, so in this lesson parameters carry
   **annotations**: `(lambda ((x int) (y int)) (+ x y))`. Lesson 6 removes them.
3. The `lambda` rule checks the body **once**, with the parameters' types, not once per call. A
   function's type is a promise about every call, checked in advance.

:::example A typing derivation by hand
**Problem.** Find the type of
`(lambda ((f (-> (int) int)) (x int)) (f (f x)))`, the function that applies `f` twice.

**Plan.** Use the `lambda` rule, which asks for the type of the body in an extended environment,
and work inwards through the two applications.

**Solution.**

1. Let $\Gamma = \{f : (\mathtt{int}) \to \mathtt{int},\ x : \mathtt{int}\}$, the parameters'
   annotations.
2. Inner application `(f x)`: $f$ has type $(\mathtt{int}) \to \mathtt{int}$ and $x$ has type
   $\mathtt{int}$, which matches the parameter type, so `(f x) : int`.
3. Outer application `(f (f x))`: the argument `(f x)` has type `int` by step 2, which matches
   again, so the body has type `int`.
4. The `lambda` rule packages the parameter types and the body type:
   $((\mathtt{int}) \to \mathtt{int},\ \mathtt{int}) \to \mathtt{int}$.

Written as a **derivation tree**, with the conclusion at the bottom:

$$
\dfrac{\dfrac{\Gamma \vdash f : (\mathtt{int}) \to \mathtt{int} \qquad \dfrac{\Gamma \vdash f : (\mathtt{int}) \to \mathtt{int} \quad \Gamma \vdash x : \mathtt{int}}{\Gamma \vdash (f\ x) : \mathtt{int}}}{\Gamma \vdash (f\ (f\ x)) : \mathtt{int}}}{\{\} \vdash (\mathtt{lambda}\ ((f \ldots)\ (x\ \mathtt{int}))\ (f\ (f\ x))) : ((\mathtt{int}) \to \mathtt{int},\ \mathtt{int}) \to \mathtt{int}}
$$

**Check.** The checker in the next section prints `((int) -> int, int) -> int` for this
expression. A derivation tree is a **proof** that the expression is well typed; a type checker is
a program that searches for such a proof and reports where the search failed.
:::

## A type checker

Each rule becomes one case of a function `check(e, tenv)` that returns the type of `e` or raises
an error. It has the same shape as `evaluate`, and that is no coincidence: a type checker is an
interpreter that computes with types instead of values. Types are represented exactly as you
would write them in the S-expression syntax: `"int"`, `"bool"`, or
`["->", [param types...], result type]`, so that Python's `==` compares them.

```python run
class FunTypeError(Exception):
    pass

def show(t):
    if isinstance(t, list):
        _, params, result = t
        return "(" + ", ".join(show(p) for p in params) + ") -> " + show(result)
    return t

def expect(actual, wanted, what):
    if actual != wanted:
        raise FunTypeError(f"{what} should have type {show(wanted)}, but has type {show(actual)}")

PRIM_TYPES = {
    "+": ["->", ["int", "int"], "int"],
    "-": ["->", ["int", "int"], "int"],
    "*": ["->", ["int", "int"], "int"],
    "<": ["->", ["int", "int"], "bool"],
    "not": ["->", ["bool"], "bool"],
}

def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            if e not in tenv:
                raise FunTypeError(f"unbound variable {e}")
            return tenv[e]
        case ["let", [str(x), rhs], body]:
            return check(body, {**tenv, x: check(rhs, tenv)})
        case ["if", c, a, b]:
            expect(check(c, tenv), "bool", "the condition of if")
            ta, tb = check(a, tenv), check(b, tenv)
            if ta != tb:
                raise FunTypeError(f"the branches of if differ: {show(ta)} and {show(tb)}")
            return ta
        case ["lambda", list(params), body]:
            names = [p for p, _ in params]
            types = [t for _, t in params]
            body_type = check(body, {**tenv, **dict(zip(names, types))})
            return ["->", types, body_type]
        case [fn, *args]:
            tf = check(fn, tenv)
            if not (isinstance(tf, list) and tf[0] == "->"):
                raise FunTypeError(f"cannot call a value of type {show(tf)}")
            _, param_types, result = tf
            if len(args) != len(param_types):
                raise FunTypeError(f"expected {len(param_types)} argument(s), got {len(args)}")
            for i, (arg, pt) in enumerate(zip(args, param_types), start=1):
                expect(check(arg, tenv), pt, f"argument {i}")
            return result
        case _:
            raise FunTypeError(f"not an expression: {e}")

def read(src):
    tokens = src.replace("(", " ( ").replace(")", " ) ").split()
    def parse(i):
        if tokens[i] == "(":
            items, i = [], i + 1
            while tokens[i] != ")":
                item, i = parse(i)
                items.append(item)
            return items, i + 1
        tok = tokens[i]
        if tok in ("true", "false"):
            return tok == "true", i + 1
        return (int(tok) if tok.lstrip("-").isdigit() else tok), i + 1
    return parse(0)[0]

programs = [
    "(+ 1 (* 2 3))",
    "(lambda ((x int) (y int)) (< x y))",
    "(lambda ((f (-> (int) int)) (x int)) (f (f x)))",
    "(let (inc (lambda ((n int)) (+ n 1))) (inc (inc 40)))",
    "(+ 1 true)",
    "(if 1 2 3)",
    "(if true 1 false)",
    "(5 6)",
    "(let (f (lambda ((b bool)) (not b))) (f 3))",
    "(let (f (lambda ((n int)) n)) (f 1 2))",
]
for src in programs:
    try:
        print(f"{src:55} : {show(check(read(src), PRIM_TYPES))}")
    except FunTypeError as err:
        print(f"{src:55} : type error: {err}")
```

Look at the error messages. "argument 2 should have type int, but has type bool" names the
problem, the place, the expected type and the actual type. Good error messages are much of what
separates a usable type checker from a frustrating one; the Elm and Rust compilers are famous for
spending great effort on them.

## What a type checker guarantees, and what it costs

The promise of a static type system was put memorably by Robin Milner in 1978: **"well-typed
programs cannot go wrong"**. Made precise, this property is called **type soundness**, and it is
usually proved as two lemmas about the step-by-step execution of programs:

* **Progress:** a well-typed program is either finished (it is a value) or can take another step;
  it is never stuck at an operation like `(+ 1 true)` that has no rule.
* **Preservation:** taking a step keeps the type: if $e : t$ and $e$ steps to $e'$, then
  $e' : t$.

Together they say that a well-typed program never reaches a type error, however long it runs.
They do **not** say it terminates, or that it is free of other errors: division by zero,
indexing out of bounds or an infinite loop all pass a type checker. A type system rules out one
well-defined class of mistakes, completely.

The price is that the checker is **conservative**: it rejects some programs that would never go
wrong.

:::example A safe program the checker rejects
**Problem.** Show a program that runs without any error but is rejected by the checker, and
explain why no sensible static checker can accept every safe program.

**Plan.** Use the `if` rule's demand that both branches agree, with a condition whose value is
obvious to us but which the checker does not evaluate.

**Solution.**

1. `(+ 1 (if (< 1 2) 10 false))` evaluates `(< 1 2)` to `true`, takes the first branch, and
   returns 11. The `false` branch never runs.
2. The checker sees branches of types `int` and `bool` and rejects the `if`.
3. Could a cleverer checker evaluate the condition? Only sometimes. A condition can be any
   computation, including one that never finishes, and deciding which branch a program takes is,
   in general, as hard as the **halting problem**: no algorithm can do it for every program
   (theory-281). So any checker that always terminates must sometimes reject safe programs.

```python run
def evaluate(e):
    match e:
        case bool() | int():
            return e
        case ["+", a, b]:
            return evaluate(a) + evaluate(b)
        case ["<", a, b]:
            return evaluate(a) < evaluate(b)
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c) else b)

def check(e):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case ["+", a, b]:
            assert check(a) == check(b) == "int", "+ needs ints"
            return "int"
        case ["<", a, b]:
            assert check(a) == check(b) == "int", "< needs ints"
            return "bool"
        case ["if", c, a, b]:
            assert check(c) == "bool", "condition must be bool"
            assert check(a) == check(b), "branches must agree"
            return check(a)

prog = ["+", 1, ["if", ["<", 1, 2], 10, False]]
print("running it gives:", evaluate(prog))
try:
    check(prog)
except AssertionError as err:
    print("checking it says:", err)
```

**Check.** The program runs and gives 11, and the checker rejects it. This is the fundamental
trade-off: a dynamic language accepts every program and reports errors only on paths that
actually run (lesson 2); a static checker reports every possible error in advance and, in return,
rejects some correct programs. Every static type system is designed to make the rejected-but-safe
programs rare and easy to rewrite: here, by making the branches agree.
:::

Two more properties are worth noticing:

* The checker visits each node of the program **once**, so it always terminates, in time
  proportional to the size of the program, even when the program itself would loop forever.
  Checking `(lambda ((n int)) ...)` does not run the function.
* Type checking is a form of **abstract interpretation**: it runs the program on abstract values
  ("some int", "some bool") instead of real ones. Compare the two `match` statements above: they
  have identical shapes. Many static analyses (for nulls, units, signs, ranges) are built the
  same way, with a different set of abstract values.

Recursion needs one extra piece of information. To check the body of a recursive function, the
checker must already know the function's type, because the body calls it. So a typed `letrec`
carries the function's full type as an annotation:
`(letrec (fact (-> (int) int) (lambda ((n int)) ...)) body)`. The checker assumes the annotation
while checking the `lambda`, then checks that the `lambda` really has that type. You will write
this rule in an exercise.

## Types in the languages you use

Real type systems add more kinds of type to the same machinery: **product types** (pairs,
tuples, records), **sum types** (prog-212's algebraic data types), **lists** and other
**parameterised types**, and **subtyping**, where a value of one type may be used where another
is expected (a `Cat` where an `Animal` is wanted). Two further design choices separate them:

* **Nominal** versus **structural** typing. In Java, two classes with identical fields are
  different types because they have different **names**. In TypeScript and Go's interfaces, any
  value with the right **structure** (the right fields or methods) fits.
* **Gradual typing** mixes static and dynamic checking in one language. Python's type hints are
  ignored when the program runs; a separate tool such as mypy or Pyright checks them statically,
  and unannotated code (type `Any`) is trusted.

```python run
def double(x: int) -> int:
    return x * 2

print(double(21))
print(double("ab"))                 # the hint is not enforced at run time
print(double.__annotations__)       # the hints are just data attached to the function
```

Running a static checker such as mypy on that file would report the second call: `Argument 1 to
"double" has incompatible type "str"; expected "int"`. Gradual typing lets a large codebase add
types one function at a time, which is how Python, JavaScript (via TypeScript), PHP and Ruby have
all acquired static checking without breaking existing programs.

Finally, look back at the checker's annotations. To write the identity function you must choose:
`(lambda ((x int)) x)` or `(lambda ((x bool)) x)`, two different functions for one idea. And
every parameter needs its type written out, even when the body makes it obvious. Lesson 6 fixes
both problems at once, with **type inference** and **polymorphism**.

:::warning Common mistakes
1. **Confusing static with strong.** Python is dynamically but strongly typed (`1 + "a"` is an
   error); C is statically but weakly typed. The two axes are independent.
2. **Evaluating in the checker.** A checker must not run the program: it checks both branches of
   `if`, and checks a function body once with the parameter types, never with argument values.
3. **Forgetting to compare the branches of `if`.** Checking each branch but returning only the
   first type makes the checker **unsound**: `(+ 1 (if c 2 true))` would pass and crash.
4. **Comparing function types loosely.** Two function types are equal only if the number of
   parameters, every parameter type and the result type all match.
5. **Expecting types to catch every bug.** Soundness rules out type errors only. Division by
   zero, wrong answers and infinite loops are all well typed.
:::

:::quiz Quick check
- q: "What type does the checker give `(lambda ((p bool) (n int)) (if p n (+ n 1)))`?"
  options: ["`int`", "`(bool, int) -> int`", "`(bool, int) -> bool`", "A type error, because the branches differ"]
  answer: B
  solution: |
    1. In the body, $\Gamma = \{p: \mathtt{bool}, n: \mathtt{int}\}$.
    2. The condition `p` is `bool`; both branches, `n` and `(+ n 1)`, are `int`, so the `if` is `int`.
    3. The `lambda` rule gives **`(bool, int) -> int`** (B).
    4. A is the type of the body, not of the function; C confuses the condition's type with the result; D is wrong because both branches are `int`.
- q: "Which languages are statically typed? Select all that apply."
  type: multi
  options: ["Haskell", "Python (running a program with `python`)", "Java", "JavaScript", "Rust"]
  answer: [A, C, E]
  solution: |
    1. Haskell, Java and Rust check types before the program runs: A, C and E.
    2. Python checks types at run time; its hints are only checked by separate tools such as mypy, never by `python` itself.
    3. JavaScript checks (and coerces) at run time; TypeScript is the statically typed variant. So **A, C and E**.
- q: "Why does the checker reject `(if true 1 false)` even though it always returns 1?"
  options: ["`true` is not a boolean", "The `if` rule requires both branches to have the same type, because the checker does not evaluate the condition", "`1` and `false` are the same type", "The program does not terminate"]
  answer: B
  solution: |
    1. The checker never runs the program, so it does not know which branch will be taken.
    2. To give the `if` a single type in every case, the rule demands the branches agree. `int` and `bool` do not, so the program is rejected: **B**.
    3. A and C are false; D is false, as the program terminates immediately.
- q: "Which of these can a sound static type checker for Fun guarantee about a well-typed program? Select all that apply."
  type: multi
  options: ["It never adds a boolean to a number", "It never divides by zero", "It never calls something that is not a function", "It terminates"]
  answer: [A, C]
  solution: |
    1. Adding a boolean (A) and calling a non-function (C) are type errors, which soundness rules out.
    2. Division by zero (B) involves the integer *value* 0, which has type `int` like any other integer; types do not track it.
    3. Termination (D) is not guaranteed: with `letrec`, a well-typed function can loop forever. So **A and C**.
:::

## Exercises

:::exercise [easy] Printing types
Write `show(t)` that turns a type into readable text. `"int"` and `"bool"` print as themselves;
`["->", [t1, ..., tn], r]` prints as `(t1, ..., tn) -> r`, with each part shown recursively, so
that a function type inside a parameter list keeps its own brackets.

```python starter
def show(t):
    # your code here
    pass
```

```python tests
assert show("int") == "int"
assert show(["->", ["int", "int"], "bool"]) == "(int, int) -> bool"
assert show(["->", [], "int"]) == "() -> int"
assert show(["->", [["->", ["int"], "int"], "int"], "int"]) == "((int) -> int, int) -> int"
assert show(["->", ["bool"], ["->", ["int"], "int"]]) == "(bool) -> (int) -> int"
```

:::solution
```python
def show(t):
    if isinstance(t, list):
        _, params, result = t
        return "(" + ", ".join(show(p) for p in params) + ") -> " + show(result)
    return t
```
Writing the parameter list in brackets always, even for one parameter, means a function type in
a parameter position never needs extra brackets: the structure stays unambiguous. Haskell instead
curries everything and writes `(Int -> Int) -> Int -> Int`, where brackets are only needed on the
left of an arrow.
:::
:::

:::exercise [easy] Equality
Add a primitive-like rule for `(= a b)`: both operands must have the **same** type, which must be
`int` or `bool` (comparing functions is not allowed), and the result is `bool`. Complete the `=`
case in the checker.

```python starter
def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["=", a, b]:
            pass   # your code here
        case ["+", a, b]:
            if check(a, tenv) != "int" or check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["if", c, a, b]:
            if check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            ta = check(a, tenv)
            if ta != check(b, tenv):
                raise TypeError("branches differ")
            return ta
        case ["lambda", params, body]:
            return ["->", [t for _, t in params], check(body, {**tenv, **dict(params)})]
```

```python tests
assert check(["=", 1, ["+", 2, 3]], {}) == "bool"
assert check(["=", True, False], {}) == "bool"
assert check(["if", ["=", "x", 0], 1, 2], {"x": "int"}) == "int"
for bad in (["=", 1, True], ["=", ["lambda", [["x", "int"]], "x"], ["lambda", [["x", "int"]], "x"]]):
    try:
        check(bad, {})
        assert False, f"{bad} should be rejected"
    except TypeError:
        pass
```

:::solution
```python
def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["=", a, b]:
            ta, tb = check(a, tenv), check(b, tenv)
            if ta != tb:
                raise TypeError(f"cannot compare {ta} with {tb}")
            if ta not in ("int", "bool"):
                raise TypeError("functions cannot be compared")
            return "bool"
        case ["+", a, b]:
            if check(a, tenv) != "int" or check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["if", c, a, b]:
            if check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            ta = check(a, tenv)
            if ta != check(b, tenv):
                raise TypeError("branches differ")
            return ta
        case ["lambda", params, body]:
            return ["->", [t for _, t in params], check(body, {**tenv, **dict(params)})]
```
`=` cannot be given a single function type such as `(int, int) -> bool`, because it works on two
types; that is why it needs its own rule here. Comparing functions is excluded because deciding
whether two functions are equal on every input is undecidable in general. Haskell handles both
issues with the `Eq` type class (prog-212, lesson 6): `(==) :: Eq a => a -> a -> Bool`, with no
`Eq` instance for functions.
:::
:::

:::exercise [medium] Pairs
Add **product types**: `(pair a b)` has type `["*", ta, tb]` (written `(* ta tb)` in
S-expression syntax), `(fst p)` has type `ta` and `(snd p)` has type `tb`, where `p` must be a
pair. Extend the checker below.

```python starter
def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        # add pair, fst and snd here
        case ["+", a, b]:
            if check(a, tenv) != "int" or check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["lambda", params, body]:
            return ["->", [t for _, t in params], check(body, {**tenv, **dict(params)})]
        case [fn, *args]:
            tf = check(fn, tenv)
            if not (isinstance(tf, list) and tf[0] == "->") or [check(a, tenv) for a in args] != tf[1]:
                raise TypeError("bad call")
            return tf[2]
```

```python tests
assert check(["pair", 1, True], {}) == ["*", "int", "bool"]
assert check(["fst", ["pair", 1, True]], {}) == "int"
assert check(["snd", ["pair", 1, True]], {}) == "bool"
swap = ["lambda", [["p", ["*", "int", "bool"]]], ["pair", ["snd", "p"], ["fst", "p"]]]
assert check(swap, {}) == ["->", [["*", "int", "bool"]], ["*", "bool", "int"]]
assert check(["+", ["fst", ["pair", 2, 3]], ["snd", ["pair", 4, 5]]], {}) == "int"
try:
    check(["fst", 5], {})
    assert False, "fst of a non-pair must be rejected"
except TypeError:
    pass
```

:::hint
For `fst p`, check `p`, then make sure the result is a list whose first element is `"*"`; the
answer is its second element. Put the new cases before the general application case.
:::

:::solution
```python
def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["pair", a, b]:
            return ["*", check(a, tenv), check(b, tenv)]
        case ["fst" | "snd" as which, p]:
            tp = check(p, tenv)
            if not (isinstance(tp, list) and tp[0] == "*"):
                raise TypeError(f"{which} needs a pair, got {tp}")
            return tp[1] if which == "fst" else tp[2]
        case ["+", a, b]:
            if check(a, tenv) != "int" or check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["lambda", params, body]:
            return ["->", [t for _, t in params], check(body, {**tenv, **dict(params)})]
        case [fn, *args]:
            tf = check(fn, tenv)
            if not (isinstance(tf, list) and tf[0] == "->") or [check(a, tenv) for a in args] != tf[1]:
                raise TypeError("bad call")
            return tf[2]
```
The type of a pair records the types of **both** components, so the checker knows exactly what
`fst` and `snd` produce. It is called a product type because the number of values of
`(* bool bool)` is $2 \times 2 = 4$, as in prog-212's counting of algebraic data types. The
or-pattern `"fst" | "snd" as which` handles both selectors in one case.
:::
:::

:::exercise [medium] Typed `letrec`
Add `(letrec (f type (lambda ...)) body)`, where `type` is the declared function type of `f`. Check
the `lambda` with `f` already in the environment at its declared type, make sure the `lambda`'s
actual type equals the declaration, then check `body` with `f` in the environment.

```python starter
PRIMS = {"-": ["->", ["int", "int"], "int"], "*": ["->", ["int", "int"], "int"],
         "=": ["->", ["int", "int"], "bool"]}

def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        # add letrec here
        case ["if", c, a, b]:
            if check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            ta = check(a, tenv)
            if ta != check(b, tenv):
                raise TypeError("branches differ")
            return ta
        case ["lambda", params, body]:
            return ["->", [t for _, t in params], check(body, {**tenv, **dict(params)})]
        case [fn, *args]:
            tf = check(fn, tenv)
            if not (isinstance(tf, list) and tf[0] == "->") or [check(a, tenv) for a in args] != tf[1]:
                raise TypeError(f"bad call of {fn}")
            return tf[2]
```

```python tests
fact = ["letrec", ["fact", ["->", ["int"], "int"],
          ["lambda", [["n", "int"]], ["if", ["=", "n", 0], 1, ["*", "n", ["fact", ["-", "n", 1]]]]]],
        ["fact", 5]]
assert check(fact, PRIMS) == "int"
wrong = ["letrec", ["f", ["->", ["int"], "bool"], ["lambda", [["n", "int"]], "n"]], ["f", 1]]
try:
    check(wrong, PRIMS)
    assert False, "the lambda returns int, not the declared bool"
except TypeError:
    pass
misuse = ["letrec", ["g", ["->", ["int"], "int"],
           ["lambda", [["n", "int"]], ["g", True]]], 0]
try:
    check(misuse, PRIMS)
    assert False, "the recursive call passes a bool"
except TypeError:
    pass
loop = ["letrec", ["h", ["->", ["int"], "int"], ["lambda", [["n", "int"]], ["h", "n"]]], ["h", 3]]
assert check(loop, PRIMS) == "int", "a well-typed program may still loop forever"
```

:::hint
Build `inner = {**tenv, f: declared}` first. Then `actual = check(lam, inner)`; compare it with
`declared`; finally return `check(body, inner)`.
:::

:::solution
```python
PRIMS = {"-": ["->", ["int", "int"], "int"], "*": ["->", ["int", "int"], "int"],
         "=": ["->", ["int", "int"], "bool"]}

def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["letrec", [f, declared, lam], body]:
            inner = {**tenv, f: declared}
            actual = check(lam, inner)
            if actual != declared:
                raise TypeError(f"{f} is declared as {declared} but has type {actual}")
            return check(body, inner)
        case ["if", c, a, b]:
            if check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            ta = check(a, tenv)
            if ta != check(b, tenv):
                raise TypeError("branches differ")
            return ta
        case ["lambda", params, body]:
            return ["->", [t for _, t in params], check(body, {**tenv, **dict(params)})]
        case [fn, *args]:
            tf = check(fn, tenv)
            if not (isinstance(tf, list) and tf[0] == "->") or [check(a, tenv) for a in args] != tf[1]:
                raise TypeError(f"bad call of {fn}")
            return tf[2]
```
The rule is circular in a harmless way: it **assumes** the declared type to check the body, then
**confirms** the assumption. This is the type-level version of tying the knot from lesson 3, and
the same pattern as an induction proof. The last test is the important caveat: `h` loops forever
and is perfectly well typed, because soundness promises no type errors, not termination.
:::
:::

:::exercise [hard] Typed lists
Add lists whose elements all have one type. `(nil t)` is the empty list of element type `t` and
has type `["list", t]`. `(cons h tl)` needs `tl : (list t)` and `h : t`, and has type `(list t)`.
`(head l)` has type `t`, `(tail l)` has type `(list t)`, and `(empty? l)` has type `bool`, each
requiring `l` to be a list. Extend the checker.

```python starter
def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        # add nil, cons, head, tail and empty? here
        case ["+", a, b]:
            if check(a, tenv) != "int" or check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["if", c, a, b]:
            if check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            ta = check(a, tenv)
            if ta != check(b, tenv):
                raise TypeError("branches differ")
            return ta
```

```python tests
ints = ["cons", 1, ["cons", 2, ["nil", "int"]]]
assert check(ints, {}) == ["list", "int"]
assert check(["head", ints], {}) == "int"
assert check(["tail", ints], {}) == ["list", "int"]
assert check(["empty?", ["nil", "bool"]], {}) == "bool"
assert check(["if", ["empty?", "xs"], 0, ["+", ["head", "xs"], 1]], {"xs": ["list", "int"]}) == "int"
nested = ["cons", ["nil", "int"], ["nil", ["list", "int"]]]
assert check(nested, {}) == ["list", ["list", "int"]]
for bad in (["cons", True, ["nil", "int"]], ["head", 3], ["cons", 1, 2],
            ["if", True, ["nil", "int"], ["nil", "bool"]]):
    try:
        check(bad, {})
        assert False, f"{bad} should be rejected"
    except TypeError:
        pass
```

:::hint
Write a helper `elem(t)` that checks `t` is a list type (`isinstance(t, list) and t[0] == "list"`)
and returns its element type, raising `TypeError` otherwise. Then `cons` is: element type of the
tail, compared with the head's type.
:::

:::solution
```python
def elem(t):
    if isinstance(t, list) and t[0] == "list":
        return t[1]
    raise TypeError(f"expected a list, got {t}")

def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["nil", t]:
            return ["list", t]
        case ["cons", h, tl]:
            t = elem(check(tl, tenv))
            th = check(h, tenv)
            if th != t:
                raise TypeError(f"cannot put a {th} into a list of {t}")
            return ["list", t]
        case ["head", l]:
            return elem(check(l, tenv))
        case ["tail", l]:
            return ["list", elem(check(l, tenv))]
        case ["empty?", l]:
            elem(check(l, tenv))
            return "bool"
        case ["+", a, b]:
            if check(a, tenv) != "int" or check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["if", c, a, b]:
            if check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            ta = check(a, tenv)
            if ta != check(b, tenv):
                raise TypeError("branches differ")
            return ta
```
`(list t)` is a **parameterised type**: one type constructor, `list`, gives a type for every
element type. `nil` needs an annotation because an empty list contains no element to show its
type, which is another annotation that lesson 6 will infer. Note what the checker cannot catch:
`(head (nil int))` is well typed and fails at run time. Haskell's `head` has the same problem,
which is why its type `[a] -> a` is often called a lie, and why many Haskell programmers prefer a
version returning `Maybe a`.
:::
:::

:::exercise [hard] Find the soundness bug
The checker `buggy_check` below has a **soundness bug**: it accepts a program that then crashes
with a type error when run by `evaluate`. Find the bug, set `counterexample` to such a program,
and write a corrected `check` (same interface) that rejects it while still accepting the good
programs in the tests.

```python starter
def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["+", a, b]:
            x, y = evaluate(a, env), evaluate(b, env)
            if type(x) is not int or type(y) is not int:
                raise RuntimeError("+ applied to a non-number")
            return x + y
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})

def buggy_check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["+", a, b]:
            if buggy_check(a, tenv) != "int" or buggy_check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["if", c, a, b]:
            if buggy_check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            buggy_check(b, tenv)
            return buggy_check(a, tenv)
        case ["let", [x, rhs], body]:
            return buggy_check(body, {**tenv, x: buggy_check(rhs, tenv)})

counterexample = None   # your program here

def check(e, tenv):
    # your corrected checker here
    pass
```

```python tests
assert buggy_check(counterexample, {}) is not None, "the buggy checker must accept it"
try:
    evaluate(counterexample, {})
    assert False, "the counterexample must crash when run"
except RuntimeError:
    pass
try:
    check(counterexample, {})
    assert False, "the fixed checker must reject it"
except TypeError:
    pass
good = [["+", 1, 2], ["if", True, 1, 2], ["let", ["x", ["if", False, True, False]], "x"],
        ["+", ["if", True, 3, 4], 5]]
for g in good:
    assert check(g, {}) == buggy_check(g, {}), f"must still accept {g}"
```

:::hint
Look at what `buggy_check` does with the type of the `else` branch. A program whose `else` branch
has a different type, and is the branch actually taken, will produce a value of a type the
checker did not predict. Feed that value to `+`.
:::

:::solution
```python
def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["+", a, b]:
            x, y = evaluate(a, env), evaluate(b, env)
            if type(x) is not int or type(y) is not int:
                raise RuntimeError("+ applied to a non-number")
            return x + y
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})

def buggy_check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["+", a, b]:
            if buggy_check(a, tenv) != "int" or buggy_check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["if", c, a, b]:
            if buggy_check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            buggy_check(b, tenv)
            return buggy_check(a, tenv)
        case ["let", [x, rhs], body]:
            return buggy_check(body, {**tenv, x: buggy_check(rhs, tenv)})

counterexample = ["+", 1, ["if", False, 2, True]]

def check(e, tenv):
    match e:
        case bool():
            return "bool"
        case int():
            return "int"
        case str():
            return tenv[e]
        case ["+", a, b]:
            if check(a, tenv) != "int" or check(b, tenv) != "int":
                raise TypeError("+ needs ints")
            return "int"
        case ["if", c, a, b]:
            if check(c, tenv) != "bool":
                raise TypeError("condition must be bool")
            ta, tb = check(a, tenv), check(b, tenv)
            if ta != tb:
                raise TypeError(f"branches differ: {ta} and {tb}")
            return ta
        case ["let", [x, rhs], body]:
            return check(body, {**tenv, x: check(rhs, tenv)})
```
The buggy checker checks the `else` branch for internal errors but then **ignores its type**, so
it predicts `int` for `(if false 2 true)`, whose value is actually `true`. Preservation fails: the
expression's type changed from the predicted `int` to `bool` as it ran, and `+` then gets a
boolean. This is exactly how real soundness bugs look: one rule forgets one premise. Language
designers guard against them by proving progress and preservation for every rule, often
mechanically with proof assistants such as Coq and Lean, and by **fuzzing**: generating random
well-typed programs and checking that none of them gets stuck.
:::
:::

:::summary
- A **type** is a set of values with their operations; a **type error** applies an operation outside its set. **Static** typing checks before running, **dynamic** typing checks tags while running; **strong** typing refuses mismatches, **weak** typing coerces them.
- Typing rules $\Gamma \vdash e : t$ mirror the evaluation rules, with a **type environment** $\Gamma$ in place of the value environment; a **derivation tree** proves a program well typed.
- A type checker is a recursive function with one case per rule; it runs in time proportional to the program's size, always terminates, and checks function bodies once using parameter **annotations**.
- **Soundness** (progress and preservation): well-typed programs never get stuck on a type error. It does not promise termination or freedom from other errors.
- Static checking is **conservative**: it must reject some safe programs, such as an `if` whose branches differ, because predicting which branch runs is undecidable.
- Real languages add products, sums, lists, subtyping, **nominal** or **structural** typing, and **gradual typing** (Python hints with mypy, TypeScript) that mixes static and dynamic checks.
:::
