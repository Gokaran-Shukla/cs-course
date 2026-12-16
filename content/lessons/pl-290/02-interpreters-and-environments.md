---
title: "Interpreters and environments"
minutes: 75
objectives:
  - "Write a tree-walking interpreter as a recursive function from ASTs to values"
  - "Explain the substitution model of local definitions and why interpreters use environments instead"
  - "Implement environments that support shadowing without mutation, and trace evaluation with them"
  - "Distinguish primitives from special forms, and add new constructs by desugaring"
  - "Make deliberate design decisions about truth, run-time errors and evaluation order"
---

What is the value of `let x = 1 in (let x = 2 in x) + x`? You probably said 3, and you are
right, but how do you **know**? You applied a rule about which `x` each use refers to, a rule
nobody wrote down for you. Language manuals try to write such rules in English, and English is
slippery: the C standard runs to hundreds of pages and still has corners that experts argue
about. There is a sharper way to say what a language means: write a program that runs it. An
**interpreter** is a precise, executable definition of a language, and in this lesson you will
write one for the Fun language from lesson 1, in about forty lines of Python.

## An interpreter is a function on trees

Lesson 1 turned text into trees. An interpreter takes a tree and produces the **value** it
denotes. For arithmetic it is a structural recursion with one case per kind of node, the same
shape as the `eval` function over expression trees in prog-212 (lesson 5):

```python run
def read(src):
    """S-expression text -> nested lists (from lesson 1)."""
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

def evaluate(e):
    match e:
        case int():
            return e
        case ["+", a, b]:
            return evaluate(a) + evaluate(b)
        case ["-", a, b]:
            return evaluate(a) - evaluate(b)
        case ["*", a, b]:
            return evaluate(a) * evaluate(b)
        case _:
            raise ValueError(f"cannot evaluate {e!r}")

for src in ["42", "(+ 2 (* 3 4))", "(- (* 6 7) (+ 1 1))"]:
    print(f"{src:22} => {evaluate(read(src))}")
```

Two languages are in play here. **Fun** is the **object language**, the language being defined.
**Python** is the **meta-language**, the language the definition is written in. The line
`return evaluate(a) + evaluate(b)` says "the meaning of Fun's `+` is Python's `+` applied to the
meanings of the operands". That is a real decision: Python integers never overflow, so neither
do Fun's. If you wrote this interpreter in C, Fun's `+` would silently wrap around at $2^{31}$.
An interpreter inherits everything you do not override from its meta-language, so you must
decide each case on purpose.

Language researchers write the same definition as **inference rules** for a relation
$e \Downarrow v$, read "$e$ evaluates to $v$". This style is called **big-step operational
semantics**:

$$
\frac{}{n \Downarrow n}
\qquad
\frac{e_1 \Downarrow n_1 \qquad e_2 \Downarrow n_2}{(+\ e_1\ e_2) \Downarrow n_1 + n_2}
$$

Read a rule as "if everything above the line holds, then the thing below holds". Each rule is
one `case` of the interpreter, and the premises above the line are its recursive calls. You do
not need the notation to write interpreters, but you will meet it in every programming-languages
paper, and now you can read it.

## Names: the substitution model

Arithmetic alone is a calculator. A language needs **names**: `(let (x 5) (* x x))` binds `x` to
5 in the **body** `(* x x)`. The most direct definition is the one you learnt in school algebra:
evaluate the right-hand side, then **substitute** the value for the name everywhere in the body,
and evaluate the result.

$$
\frac{e_1 \Downarrow v_1 \qquad e_2[x := v_1] \Downarrow v_2}{(\mathtt{let}\ (x\ e_1)\ e_2) \Downarrow v_2}
$$

Here $e_2[x := v_1]$ means "$e_2$ with $v_1$ put in place of $x$". Substitution must respect
**shadowing**: an inner `let` that binds the same name starts a new scope, and substitution must
stop at its body.

```python run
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
        return (int(tok) if tok.lstrip("-").isdigit() else tok), i + 1
    return parse(0)[0]

def subst(e, x, v):
    """e with value v in place of every free occurrence of name x."""
    match e:
        case str() if e == x:
            return v
        case int() | str():
            return e
        case ["let", [y, rhs], body]:
            new_rhs = subst(rhs, x, v)            # the rhs is outside y's scope
            new_body = body if y == x else subst(body, x, v)   # inner x shadows
            return ["let", [y, new_rhs], new_body]
        case [op, *args]:
            return [op] + [subst(a, x, v) for a in args]

def evaluate(e):
    match e:
        case int():
            return e
        case str():
            raise NameError(f"unbound variable {e!r}")
        case ["let", [x, rhs], body]:
            return evaluate(subst(body, x, evaluate(rhs)))
        case ["+", a, b]:
            return evaluate(a) + evaluate(b)
        case ["*", a, b]:
            return evaluate(a) * evaluate(b)

prog = read("(let (x 1) (+ (let (x 2) x) x))")
print("substituting 1 for x in the body gives", subst(prog[2], "x", 1))
print("value:", evaluate(prog))
print(evaluate(read("(let (x 5) (let (y (* x x)) (+ y x)))")))
```

The substitution model is a fine **specification**, but a poor **implementation**. Every `let`
copies its whole body, so a program with $n$ nested `let`s does $O(n^2)$ work before computing
anything. And once functions arrive (lesson 3), substituting into a function body that has its
own bound names becomes subtle enough to have a famous bug of its own, **variable capture**.
Real interpreters do something lazier.

## Environments

Instead of rewriting the program, remember the bindings and look names up when you meet them.
An **environment** is a finite map from names to values. The interpreter now takes two
arguments: the expression, and the environment that says what its free names mean.

$$
\frac{}{\rho \vdash x \Downarrow \rho(x)}
\qquad
\frac{\rho \vdash e_1 \Downarrow v_1 \qquad \rho[x \mapsto v_1] \vdash e_2 \Downarrow v_2}{\rho \vdash (\mathtt{let}\ (x\ e_1)\ e_2) \Downarrow v_2}
$$

$\rho$ (rho) is the traditional name for an environment, and $\rho[x \mapsto v]$ is "$\rho$, but
with $x$ bound to $v$", which **hides** any older binding of $x$. In Python, `{**env, x: v}`
builds exactly that as a new dictionary and leaves `env` unchanged:

```python run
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
        return (int(tok) if tok.lstrip("-").isdigit() else tok), i + 1
    return parse(0)[0]

def evaluate(e, env, depth=0):
    print("  " * depth + f"eval {e}   env={env}")
    match e:
        case int():
            return e
        case str():
            if e not in env:
                raise NameError(f"unbound variable {e!r}")
            return env[e]
        case ["let", [x, rhs], body]:
            v = evaluate(rhs, env, depth + 1)
            return evaluate(body, {**env, x: v}, depth + 1)
        case ["+", a, b]:
            return evaluate(a, env, depth + 1) + evaluate(b, env, depth + 1)

print("result:", evaluate(read("(let (x 1) (+ (let (x 2) x) x))"), {}))
```

The trace answers the hook's question mechanically. The inner `let` evaluates its body in
`{'x': 2}`, but that dictionary is a **new** one; when control returns to the outer `+`, the
second `x` is evaluated in the outer environment `{'x': 1}`. Nothing had to be undone, because
nothing was changed. This is why environments that are extended, never mutated, make scoping
easy to get right.

How should an environment be stored? Three common answers:

| Representation | Extend | Look up | Notes |
|---|---|---|---|
| Copy a dictionary (`{**env, x: v}`) | $O(n)$ | $O(1)$ | simple; what this module uses |
| Linked list of frames, each pointing to its parent | $O(1)$ | $O(\text{depth})$ | how most interpreters and Python's own scopes work |
| Array slots computed before running (lexical addresses) | $O(1)$ | $O(1)$ | what compilers do; see lesson 3 |

A chain of frames looks like this after entering both `let`s of the hook:

```text
  inner frame: { x: 2 } ──parent──► outer frame: { x: 1 } ──parent──► global frame: { }
```

Lookup walks right until it finds the name, so the innermost binding wins, which is shadowing.

:::example Tracing with environments
**Problem.** Evaluate `(let (a 3) (let (b (+ a 1)) (let (a 10) (+ a b))))` by hand, writing the
environment at every step, and check the answer by running it.

**Plan.** Each `let` evaluates its right-hand side in the **current** environment, then the body
in an extended one.

**Solution.**

1. Start with $\rho_0 = \{\}$. The outer `let` evaluates `3` and extends: $\rho_1 = \{a: 3\}$.
2. The second `let` evaluates `(+ a 1)` in $\rho_1$: $3 + 1 = 4$. So $\rho_2 = \{a: 3, b: 4\}$.
3. The third `let` evaluates `10` and extends: $\rho_3 = \{a: 10, b: 4\}$. The new `a` hides the
   old one.
4. The body `(+ a b)` in $\rho_3$ is $10 + 4 = 14$.

**Check.** The important point is step 2: `b` was computed when `a` was 3, and rebinding `a`
afterwards does not change `b`. Bindings hold **values**, not formulas.

```python run
def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)

prog = ["let", ["a", 3], ["let", ["b", ["+", "a", 1]], ["let", ["a", 10], ["+", "a", "b"]]]]
print(evaluate(prog, {}))
```
:::

## Booleans, conditionals and errors

Add `true`, `false`, comparisons and `if`. The rule for `if` has a twist: it must **not** evaluate
both branches.

$$
\frac{\rho \vdash c \Downarrow \mathtt{true} \qquad \rho \vdash e_1 \Downarrow v}{\rho \vdash (\mathtt{if}\ c\ e_1\ e_2) \Downarrow v}
\qquad
\frac{\rho \vdash c \Downarrow \mathtt{false} \qquad \rho \vdash e_2 \Downarrow v}{\rho \vdash (\mathtt{if}\ c\ e_1\ e_2) \Downarrow v}
$$

There is no rule for a condition that evaluates to `7`. What should happen then? Languages
disagree, and the choice is part of the language's design:

| Language | What counts as false in a condition |
|---|---|
| Python | `False`, `None`, `0`, `0.0`, `""`, empty containers, ... (**truthiness**) |
| JavaScript | `false`, `0`, `-0`, `0n`, `""`, `null`, `undefined`, `NaN` |
| Scheme, Clojure | only `#f` (and `nil` in Clojure); `0` and the empty list are true |
| OCaml, Haskell, Rust, Java | the condition must be a boolean, or the program is rejected |
| C | any zero value is false |

Fun takes the strict road: a condition that is not a boolean is a **run-time error**. We give
our errors their own exception class, so that errors in the *Fun* program are distinguishable
from bugs in the *interpreter*. Here is the complete interpreter for this lesson; primitives live
in a table, so adding one is a one-line change.

```python run
class FunError(Exception):
    """An error in the Fun program being run (not in the interpreter)."""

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

def num(op, v):
    if type(v) is not int:               # True is an int in Python: exclude it
        raise FunError(f"{op} expects a number, got {show(v)}")
    return v

def show(v):
    return str(v).lower() if isinstance(v, bool) else str(v)

def boolean(op, v):
    if not isinstance(v, bool):
        raise FunError(f"{op} expects a boolean, got {show(v)}")
    return v

PRIMS = {
    "+": lambda a, b: num("+", a) + num("+", b),
    "-": lambda a, b: num("-", a) - num("-", b),
    "*": lambda a, b: num("*", a) * num("*", b),
    "<": lambda a, b: num("<", a) < num("<", b),
    "=": lambda a, b: a == b and type(a) is type(b),
    "not": lambda a: not boolean("not", a),
}

def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            if e not in env:
                raise FunError(f"unbound variable {e}")
            return env[e]
        case ["let", [str(x), rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["if", cond, yes, no]:
            c = evaluate(cond, env)
            if not isinstance(c, bool):
                raise FunError(f"if expects a boolean condition, got {show(c)}")
            return evaluate(yes if c else no, env)
        case [str(op), *args] if op in PRIMS:
            values = [evaluate(a, env) for a in args]
            try:
                return PRIMS[op](*values)
            except TypeError:
                raise FunError(f"{op} got {len(values)} argument(s)")
        case _:
            raise FunError(f"not an expression: {e}")

def run(src):
    try:
        return show(evaluate(read(src), {}))
    except FunError as err:
        return f"error: {err}"

tests = ["(if (< 1 2) 10 20)",
         "(let (x 4) (if (= (* x x) 16) true false))",
         "(if (< 1 2) 10 (+ 1 true))",       # the bad branch is never run
         "(+ 1 true)",
         "(if 0 1 2)",
         "(let (y 1) z)",
         "(< 1)"]
for src in tests:
    print(f"{src:45} => {run(src)}")
```

Line 3 of the output deserves a look: `(+ 1 true)` is wrong, but it sits in a branch that never
runs, so the program succeeds. A dynamically checked language reports errors only on the paths a
run actually takes. In lesson 5 you will build a type checker that rejects this program before it
runs, and you will see what that costs.

## Special forms, primitives and desugaring

`+` and `if` look alike in S-expression syntax, but they differ in one deep way. A **primitive**
such as `+` evaluates all its arguments first and then combines the values; it could be any
Python function in the table. A **special form** such as `if` or `let` controls **which** parts
are evaluated, and **in which environment**, so it must be a case of its own in the interpreter.
If `if` were a primitive, `(if (= n 0) 1 (/ 100 n))` would divide by zero.

The boolean operators `and` and `or` are special forms in nearly every language for the same
reason: **short-circuit evaluation** means `(and false e)` never evaluates `e`. You could add a
new case to `evaluate` for each, but there is a cheaper trick. **Desugaring** rewrites a new
construct into constructs the interpreter already understands, before evaluation:

$$
(\mathtt{and}\ a\ b) \;\Rightarrow\; (\mathtt{if}\ a\ b\ \mathtt{false})
\qquad
(\mathtt{or}\ a\ b) \;\Rightarrow\; (\mathtt{if}\ a\ \mathtt{true}\ b)
$$

The surface constructs that disappear this way are **syntactic sugar**; the language left after
desugaring is the **core language**. Keeping the core small means fewer cases in the
interpreter, the type checker and the compiler, and every one of them gets the new features for
free. Python's `with` statement, list comprehensions, and `a += 1` are all specified in the
language reference by translation into simpler code.

:::example Desugaring `and`, `or` and `let*`
**Problem.** Add `and`, `or` and `let*`, where `(let* ((x 1) (y (+ x 1))) body)` binds names one
after another, each seeing the previous ones, without touching `evaluate`.

**Plan.** Write `desugar(e)`, a tree-to-tree function that rewrites bottom-up. `let*` with
several bindings becomes nested single `let`s: the first binding outermost.

**Solution.**

1. Leaves are unchanged.
2. For `and` and `or`, desugar the operands and build an `if`.
3. For `let*`, desugar each right-hand side and the body, then wrap the body in `let`s from the
   last binding to the first.
4. Any other node: desugar its children and keep its head.

```python run
def desugar(e):
    match e:
        case ["and", a, b]:
            return ["if", desugar(a), desugar(b), False]
        case ["or", a, b]:
            return ["if", desugar(a), True, desugar(b)]
        case ["let*", bindings, body]:
            result = desugar(body)
            for name, rhs in reversed(bindings):
                result = ["let", [name, desugar(rhs)], result]
            return result
        case ["let", [x, rhs], body]:
            return ["let", [x, desugar(rhs)], desugar(body)]
        case [head, *rest]:
            return [head] + [desugar(r) for r in rest]
        case _:
            return e

def evaluate(e, env):            # the core interpreter, unchanged and unaware of the sugar
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
        case ["<", a, b]:
            return evaluate(a, env) < evaluate(b, env)
        case ["/", a, b]:
            return evaluate(a, env) // evaluate(b, env)

prog = ["let*", [["n", 0], ["m", ["+", "n", 5]]],
        ["and", ["<", 0, "n"], ["<", ["/", 100, "n"], "m"]]]
core = desugar(prog)
print("core:", core)
print("value:", evaluate(core, {}))
```

**Check.** `n` is 0, so `(< 0 n)` is false, and `and` must not evaluate `(/ 100 n)`. The desugared
`if` never reaches it, so the program answers `False` instead of crashing with a division by
zero. The core interpreter has no idea that `and` or `let*` exist.
:::

One more decision hides in the primitive case: `[evaluate(a, env) for a in args]` evaluates
arguments **left to right**. In a language without side effects you cannot tell, but add a
`print` primitive and the order becomes visible. Java and JavaScript guarantee left to right; C
and C++ leave the order of function arguments unspecified, so `f(printf("a"), printf("b"))` may
print either `ab` or `ba` depending on the compiler. Again: an interpreter forces you to decide.

:::warning Common mistakes
1. **Mutating the environment.** Writing `env[x] = v; return evaluate(body, env)` makes the inner
   binding leak out: in the hook program the second `x` would see 2 and the answer would be 4.
   Extend by building a new map.
2. **Evaluating the right-hand side in the extended environment.** `(let (x (+ x 1)) x)` must use
   the **outer** `x` on the right. Evaluate `rhs` in `env`, then extend.
3. **Making `if`, `and` or `or` a primitive.** Primitives evaluate every argument, which breaks
   short-circuiting and can crash or loop on the branch that should be skipped.
4. **Letting the meta-language leak.** Python's `True + 1 == 2` and `7 // -2 == -4`; if you do not
   check, Fun inherits both. Decide each behaviour and test it.
5. **Confusing Fun errors with interpreter bugs.** Raise your own exception class for errors in the
   object program, so a crash with a Python `KeyError` clearly means *your* interpreter is wrong.
:::

:::quiz Quick check
- q: "With the environment interpreter, what is `(let (x 2) (let (y (* x 10)) (let (x 5) (+ x y))))`?"
  options: ["25", "55", "70", "An unbound-variable error"]
  answer: A
  solution: |
    1. Outer `let`: $\rho = \{x: 2\}$.
    2. `y` is `(* x 10)` evaluated with $x = 2$: 20, so $\rho = \{x: 2, y: 20\}$.
    3. The inner `let` rebinds $x$ to 5: $\rho = \{x: 5, y: 20\}$.
    4. `(+ x y)` is $5 + 20 = 25$, answer **A**. B would recompute `y` with the new `x` (formulas, not values); C mixes up the bindings; there is no unbound variable.
- q: "Why must `if` be a special form rather than a primitive?"
  options: ["Because it has three arguments", "Because only one branch may be evaluated", "Because it returns a boolean", "Because primitives cannot see the environment"]
  answer: B
  solution: |
    1. A primitive's arguments are all evaluated before it runs.
    2. `if` must evaluate the condition and then exactly **one** branch; evaluating both could crash, loop forever, or cause side effects. That is **B**.
    3. Arity (A) is irrelevant: primitives may take three arguments. `if` returns whatever its branch returns, not a boolean (C). D is not the reason; the problem is evaluation, not access.
- q: "Which of these constructs can be desugared into `let` and `if` alone, with the same meaning? Select all that apply."
  type: multi
  options: ["`(and a b)`", "`(or a b)`", "`(let* ((x 1) (y x)) y)`", "`(+ a b)`"]
  answer: [A, B, C]
  solution: |
    1. A: `(if a b false)` has the same short-circuit behaviour.
    2. B: `(if a true b)`.
    3. C: `(let (x 1) (let (y x) y))`, nested `let`s.
    4. D: addition is real computation; `let` and `if` cannot add numbers, so `+` must stay a primitive. So **A, B and C**.
- q: "In the substitution model, what is `(let (x 3) (+ x (let (x 4) x)))` after substituting 3 for `x` in the body?"
  options: ["`(+ 3 (let (x 4) 3))`", "`(+ 3 (let (3 4) 3))`", "`(+ 3 (let (x 4) x))`", "`(+ 3 4)`"]
  answer: C
  solution: |
    1. The first `x` in the body is free, so it becomes 3.
    2. The inner `let` binds `x` again; inside its body, `x` refers to the inner binding, so substitution must stop there. Its right-hand side `4` has no `x`.
    3. Result: **`(+ 3 (let (x 4) x))`** (C), whose value is 7.
    4. A ignores shadowing (and would give 6); B substitutes into the binder itself, which is not even a valid program; D evaluates the inner `let`, which substitution does not do.
:::

## Exercises

:::exercise [easy] More primitives
The interpreter below has `+` only. Add `-`, `*`, `<`, `=` and a two-argument `max`, so that the
tests pass.

```python starter
def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
        case _:
            raise ValueError(f"bad expression {e!r}")
```

```python tests
assert evaluate(["-", 10, 3], {}) == 7
assert evaluate(["*", "x", "x"], {"x": 9}) == 81
assert evaluate(["<", 2, 1], {}) is False
assert evaluate(["=", ["+", 2, 2], 4], {}) is True
assert evaluate(["max", 3, ["*", 2, 5]], {}) == 10
assert evaluate(["if", ["<", 1, 2], ["max", 7, 4], 0], {}) == 7
```

:::solution
```python
PRIMS = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "<": lambda a, b: a < b,
    "=": lambda a, b: a == b,
    "max": lambda a, b: max(a, b),
}

def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case [str(op), *args] if op in PRIMS:
            return PRIMS[op](*[evaluate(a, env) for a in args])
        case _:
            raise ValueError(f"bad expression {e!r}")
```
A table of primitives turns five new cases into five table rows, and keeps the special forms
visibly separate from the ordinary operations. Note the order of `case`s: `let` and `if` are
matched before the general primitive case.
:::
:::

:::exercise [easy] Division the C way
Python's `//` rounds towards minus infinity, so `-7 // 2 == -4`. C, Java and JavaScript's
`Math.trunc(a / b)` round towards zero, giving `-3`. Write `fun_div(a, b)` that implements Fun's
`/`: integer division rounding **towards zero**, raising `ZeroDivisionError` when `b` is 0.

```python starter
def fun_div(a, b):
    # your code here
    pass
```

```python tests
assert fun_div(7, 2) == 3
assert fun_div(-7, 2) == -3, "round towards zero, not down"
assert fun_div(7, -2) == -3
assert fun_div(-7, -2) == 3
assert fun_div(6, 3) == 2
try:
    fun_div(1, 0)
    assert False, "dividing by zero must raise"
except ZeroDivisionError:
    pass
```

:::hint
Divide the absolute values with `//`, then put the sign back: the result is negative exactly
when `a` and `b` have different signs.
:::

:::solution
```python
def fun_div(a, b):
    if b == 0:
        raise ZeroDivisionError("division by zero")
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q
```
For non-negative operands both conventions agree; they differ only when exactly one operand is
negative. Avoid `int(a / b)`: it goes through floating point and gives wrong answers for integers
above $2^{53}$. This is the "meta-language leaks" trap: had you written `a // b`, Fun would
silently have Python's rounding rather than the one you chose.
:::
:::

:::exercise [medium] Free variables
A variable occurrence is **free** if no enclosing `let` binds it. Write `free_vars(e)` returning
the set of names that occur free in `e`. Remember that in `(let (x rhs) body)`, `x` is bound in
`body` but **not** in `rhs`. Operator names at the head of a list (`+`, `if`, `let`) are not
variables.

```python starter
def free_vars(e):
    # your code here
    pass
```

```python tests
assert free_vars(5) == set()
assert free_vars("x") == {"x"}
assert free_vars(["+", "x", ["*", "y", 2]]) == {"x", "y"}
assert free_vars(["let", ["x", 1], ["+", "x", "y"]]) == {"y"}
assert free_vars(["let", ["x", "x"], "x"]) == {"x"}, "the rhs is outside the binding"
assert free_vars(["let", ["a", "b"], ["let", ["b", "a"], ["+", "a", ["+", "b", "c"]]]]) == {"b", "c"}
assert free_vars(["if", "p", True, "q"]) == {"p", "q"}
```

:::hint
For a `let`, the answer is the free variables of `rhs`, together with the free variables of
`body` **minus** `{x}`. Booleans are not names: check for `str` specifically.
:::

:::solution
```python
def free_vars(e):
    match e:
        case str():
            return {e}
        case ["let", [x, rhs], body]:
            return free_vars(rhs) | (free_vars(body) - {x})
        case [_, *args]:
            result = set()
            for a in args:
                result |= free_vars(a)
            return result
        case _:
            return set()
```
This function is a tiny **static analysis**: it learns something about a program without running
it. A program is **closed** when it has no free variables, and only closed programs can run in
the empty environment. Compilers compute free variables to decide what a closure must capture,
as you will see in lesson 3.
:::
:::

:::exercise [medium] A `cond` form
Add `cond` to the interpreter by **desugaring** it into nested `if`s. `(cond (c1 e1) (c2 e2) ...
(else en))` evaluates the first `e` whose condition is true; the last clause is always an `else`.
Write `desugar(e)` (which must also desugar inside every other node) so that the tests pass with
the given `evaluate`.

```python starter
def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["<", a, b]:
            return evaluate(a, env) < evaluate(b, env)
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
        case ["cond", *_]:
            raise ValueError("cond should have been desugared")

def desugar(e):
    # your code here
    pass
```

```python tests
grade = ["cond", [["<", "s", 50], 0], [["<", "s", 70], 1], ["else", 2]]
assert evaluate(desugar(["let", ["s", 45], grade]), {}) == 0
assert evaluate(desugar(["let", ["s", 65], grade]), {}) == 1
assert evaluate(desugar(["let", ["s", 90], grade]), {}) == 2
assert desugar(["cond", ["else", 7]]) == 7
assert desugar(["cond", [True, 1], ["else", 2]]) == ["if", True, 1, 2]
inner = ["+", 1, ["cond", [False, 5], ["else", 6]]]
assert evaluate(desugar(inner), {}) == 7, "cond nested inside + must be desugared too"
```

:::hint
Handle the clauses recursively: a `cond` whose only clause is `(else e)` becomes `e`; otherwise
`(cond (c e) rest...)` becomes `(if c e (cond rest...))`, and you desugar that inner `cond` in
turn.
:::

:::solution
```python
def evaluate(e, env):            # unchanged from the starter
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["<", a, b]:
            return evaluate(a, env) < evaluate(b, env)
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
        case ["cond", *_]:
            raise ValueError("cond should have been desugared")

def desugar(e):
    match e:
        case ["cond", ["else", last]]:
            return desugar(last)
        case ["cond", [test, result], *rest]:
            return ["if", desugar(test), desugar(result), desugar(["cond", *rest])]
        case ["let", [x, rhs], body]:
            return ["let", [x, desugar(rhs)], desugar(body)]
        case [head, *args]:
            return [head] + [desugar(a) for a in args]
        case _:
            return e
```
The `else` case must come first, otherwise `["else", 7]` would match `[test, result]` with the
variable `else` as its test. Every other node is rebuilt with desugared children, which is what
lets `cond` appear anywhere. `cond` adds no power to the language, only convenience, which is the
definition of syntactic sugar.
:::
:::

:::exercise [hard] An honest substitution interpreter
Write `subst(e, x, v)` and `evaluate_subst(e)`, an interpreter for integers, names, `+`, `*` and
single-binding `let` that uses **only** substitution (no environments). It must agree with the
environment interpreter on every closed program, including ones with shadowing, and raise
`NameError` for an unbound variable.

```python starter
def subst(e, x, v):
    # your code here
    pass

def evaluate_subst(e):
    # your code here
    pass
```

```python tests
def evaluate_env(e, env):
    match e:
        case int(): return e
        case str():
            if e not in env: raise NameError(e)
            return env[e]
        case ["let", [x, rhs], body]: return evaluate_env(body, {**env, x: evaluate_env(rhs, env)})
        case ["+", a, b]: return evaluate_env(a, env) + evaluate_env(b, env)
        case ["*", a, b]: return evaluate_env(a, env) * evaluate_env(b, env)

progs = [
    ["let", ["x", 5], ["*", "x", "x"]],
    ["let", ["x", 1], ["+", ["let", ["x", 2], "x"], "x"]],
    ["let", ["x", 2], ["let", ["x", ["+", "x", 1]], ["*", "x", "x"]]],
    ["let", ["a", 3], ["let", ["b", ["+", "a", 1]], ["let", ["a", 10], ["+", "a", "b"]]]],
    ["+", ["let", ["y", 4], "y"], ["let", ["y", 6], "y"]],
]
for p in progs:
    assert evaluate_subst(p) == evaluate_env(p, {}), f"disagree on {p}"
assert subst(["let", ["x", "x"], "x"], "x", 9) == ["let", ["x", 9], "x"]
try:
    evaluate_subst(["+", 1, "z"])
    assert False, "z is unbound"
except NameError:
    pass
```

:::hint
The only subtle case is `let`. Substitute into the right-hand side always; substitute into the
body only if the `let` binds a **different** name. `evaluate_subst` on a bare name means the name
was never substituted away, so it is unbound.
:::

:::solution
```python
def subst(e, x, v):
    match e:
        case str() if e == x:
            return v
        case int() | str():
            return e
        case ["let", [y, rhs], body]:
            new_body = body if y == x else subst(body, x, v)
            return ["let", [y, subst(rhs, x, v)], new_body]
        case [op, *args]:
            return [op] + [subst(a, x, v) for a in args]

def evaluate_subst(e):
    match e:
        case int():
            return e
        case str():
            raise NameError(f"unbound variable {e!r}")
        case ["let", [x, rhs], body]:
            return evaluate_subst(subst(body, x, evaluate_subst(rhs)))
        case ["+", a, b]:
            return evaluate_subst(a) + evaluate_subst(b)
        case ["*", a, b]:
            return evaluate_subst(a) * evaluate_subst(b)
```
The two interpreters agree because an environment is a **delayed substitution**: instead of
replacing `x` everywhere now, you remember "`x` means 5" and replace each occurrence when you
reach it. Substituting only **values** (never unevaluated expressions) is what makes this safe
here; lesson 3 shows that substituting expressions that contain free names, under a function
that binds those names, captures them by accident.
:::
:::

:::exercise [hard] Parallel and sequential binding
Scheme has two multi-binding forms. In `(let-par ((x e1) (y e2)) body)` **all** right-hand sides
are evaluated in the outer environment, and then all names are bound at once. In
`(let* ((x e1) (y e2)) body)` each right-hand side sees the bindings before it. Write `evaluate`
supporting integers, names, `+`, `let-par` and `let*` (not by desugaring this time).

```python starter
def evaluate(e, env):
    # your code here
    pass
```

```python tests
outer = {"x": 1}
assert evaluate(["let-par", [["x", 10], ["y", "x"]], ["+", "x", "y"]], outer) == 11, "y sees the OUTER x"
assert evaluate(["let*", [["x", 10], ["y", "x"]], ["+", "x", "y"]], outer) == 20, "y sees the NEW x"
assert evaluate(["let-par", [["a", "b"], ["b", "a"]], "a"], {"a": 1, "b": 2}) == 2, "a parallel swap"
assert evaluate(["let*", [], 5], {}) == 5
assert evaluate(["let-par", [["p", 2], ["q", 3]], ["let*", [["r", ["+", "p", "q"]], ["s", ["+", "r", "r"]]], "s"]], {}) == 10
assert outer == {"x": 1}, "the environment must not be modified"
```

:::hint
For `let-par`, compute the list of values first, all with `env`, and only then build one new
environment. For `let*`, thread the environment through a loop, extending it after each binding
and evaluating the next right-hand side in the extended one.
:::

:::solution
```python
def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return env[e]
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
        case ["let-par", bindings, body]:
            values = [evaluate(rhs, env) for _, rhs in bindings]
            new_env = dict(env)
            for (name, _), v in zip(bindings, values):
                new_env[name] = v
            return evaluate(body, new_env)
        case ["let*", bindings, body]:
            new_env = env
            for name, rhs in bindings:
                new_env = {**new_env, name: evaluate(rhs, new_env)}
            return evaluate(body, new_env)
```
The only difference between the forms is **which environment each right-hand side is evaluated
in**, and that difference is visible in the swap test: `let-par` evaluates `b` and `a` before
rebinding either, so it swaps, while a `let*` would bind `a` to 2 and then `b` to the new `a`, 2.
Python's `a, b = b, a` is parallel assignment for the same reason. `new_env = dict(env)` copies,
so the caller's dictionary is untouched.
:::
:::

:::summary
- An **interpreter** is a function from an AST (and an environment) to a value, with one case per kind of node; it is an executable definition of the **object language**, written in a **meta-language** whose behaviour leaks in unless you decide otherwise.
- **Big-step semantics** writes the same definition as inference rules $\rho \vdash e \Downarrow v$; each rule is one case of the interpreter.
- The **substitution model** explains `let` exactly but is slow; an **environment** maps names to values and acts as a delayed substitution.
- Extend environments with a **new** map (`{**env, x: v}`) so that inner bindings **shadow** outer ones and vanish automatically when their scope ends; evaluate a `let`'s right-hand side in the outer environment.
- **Primitives** evaluate all their arguments; **special forms** (`if`, `let`, `and`, `or`) control evaluation and need their own cases or a desugaring.
- **Desugaring** rewrites surface constructs into a small **core language**, so every later tool handles fewer cases.
- Truth values, run-time errors and evaluation order are design decisions: make them on purpose and test them.
:::
