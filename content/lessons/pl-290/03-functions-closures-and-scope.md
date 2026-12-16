---
title: "Functions, closures and scope"
minutes: 80
objectives:
  - "Add first-class functions to an interpreter, with closures that capture their defining environment"
  - "Explain the difference between lexical and dynamic scope, and predict a program's result under each"
  - "Implement recursion with `letrec` by tying a knot in the environment"
  - "Read the scope rules of Python and JavaScript, including `nonlocal`, hoisting and per-iteration bindings"
  - "Resolve variables to lexical addresses before running a program"
---

Here is a short program in Fun. What does it return?

```text
let x = 1 in
let f = fun y -> x + y in
let x = 100 in
f(1)
```

When `f` was **defined**, `x` was 1. When `f` is **called**, the nearest `x` is 100. So is the
answer 2 or 101? Both answers have been the official one in real, widely used languages: early
Lisp said 101, Scheme said 2, and Emacs Lisp said 101 until 2012, when it started to move to 2.
This lesson adds functions to the interpreter, and the choice you make in one line of `apply`
decides the answer. Along the way you will see what a **closure** really is, why recursion needs
special care, and how Python and JavaScript draw the boundaries of a name's scope.

## Functions as values

A **function** in Fun is written `(lambda (x y) body)`, after Alonzo Church's lambda calculus,
and applied by putting it first in a list: `(f 3 4)`. Functions are **first-class values**: they
can be bound to names, passed as arguments and returned as results, exactly like numbers
(prog-212, lesson 2).

Two new pieces of syntax need two new interpreter cases:

* evaluating a `lambda` expression produces a **function value**;
* evaluating an **application** `(f a1 ... an)` evaluates `f` and the arguments, then **applies**
  the function to the argument values.

A neat simplification: put the primitives `+`, `-`, `<` and so on into the starting environment
as ordinary Python functions. Then `(+ 1 2)` is just an application whose function happens to
be a primitive, and the interpreter needs no separate primitive case.

What should a function value contain? Its parameter names and its body, certainly. The
interesting question is what to do with the body's **free variables**, like `x` in
`(lambda (y) (+ x y))`. They must be looked up in *some* environment when the body runs, and there
are two candidates.

## Lexical scope and closures

Under **lexical scope** (also called **static scope**), a free variable refers to the binding
that encloses the `lambda` **in the program text**. To make that possible, a function value
remembers the environment in which the `lambda` was evaluated. This pair of code and environment
is a **closure**: the function "closes over" the bindings it needs.

Under **dynamic scope**, a free variable refers to the most recent binding **at run time**, that
is, whatever the caller's environment says when the function is called. The function value needs
no environment at all.

The difference is one line in `apply`: which environment do we extend with the parameters?

$$
\frac{\rho \vdash f \Downarrow \langle \lambda x.\,b,\ \rho_f \rangle \qquad \rho \vdash a \Downarrow v \qquad \rho_f[x \mapsto v] \vdash b \Downarrow w}{\rho \vdash (f\ a) \Downarrow w}\ \text{(lexical)}
$$

In the lexical rule the body runs in $\rho_f$, the closure's saved environment. The dynamic rule
is identical except that the body runs in $\rho[x \mapsto v]$, the caller's. Here is an
interpreter that can do either:

```python run
class FunError(Exception):
    pass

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

class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env
    def __repr__(self):
        return f"<function ({' '.join(self.params)})>"

PRIMITIVES = {
    "+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
    "<": lambda a, b: a < b, "=": lambda a, b: a == b,
}

def evaluate(e, env, scope):
    match e:
        case bool() | int():
            return e
        case str():
            if e not in env:
                raise FunError(f"unbound variable {e}")
            return env[e]
        case ["let", [str(x), rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env, scope)}, scope)
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env, scope) else b, env, scope)
        case ["lambda", list(params), body]:
            return Closure(params, body, env)        # remember where we were defined
        case [fn, *args]:
            f = evaluate(fn, env, scope)
            values = [evaluate(a, env, scope) for a in args]
            return apply(f, values, env, scope)
        case _:
            raise FunError(f"bad expression {e}")

def apply(f, values, caller_env, scope):
    if callable(f):                               # a primitive
        return f(*values)
    if not isinstance(f, Closure):
        raise FunError(f"cannot call {f!r}")
    if len(values) != len(f.params):
        raise FunError(f"expected {len(f.params)} argument(s), got {len(values)}")
    base = f.env if scope == "lexical" else caller_env    # THE line
    return evaluate(f.body, {**base, **dict(zip(f.params, values))}, scope)

hook = read("""
(let (x 1)
  (let (f (lambda (y) (+ x y)))
    (let (x 100)
      (f 1))))""")
print("lexical scope:", evaluate(hook, PRIMITIVES, "lexical"))
print("dynamic scope:", evaluate(hook, PRIMITIVES, "dynamic"))

adder = read("""
(let (make-adder (lambda (n) (lambda (k) (+ n k))))
  (let (add5 (make-adder 5))
    (let (n 1000)
      (add5 10))))""")
print("make-adder, lexical:", evaluate(adder, PRIMITIVES, "lexical"))
try:
    print("make-adder, dynamic:", evaluate(adder, PRIMITIVES, "dynamic"))
except FunError as err:
    print("make-adder, dynamic: error:", err)
```

The `make-adder` example shows why nearly every modern language chose lexical scope. `add5` is
supposed to add 5. Under lexical scope it does, because its closure remembers `n = 5` from the
call that created it. Under dynamic scope, `n` is looked up when `add5` *runs*, by which time
the binding of `n` from `make-adder` is long gone and a stranger, `n = 1000`, is in scope; with
no outer `n` at all it would be an unbound-variable error. Under dynamic scope you cannot tell
what a function does by reading it: you must know every caller. Under lexical scope, the meaning
of every name is fixed by the program text, so you can **reason locally**, rename a variable
safely, and let a compiler resolve every name before the program runs.

:::example The hook program, traced both ways
**Problem.** Trace the hook program under both scope rules and explain each result.

**Plan.** Track the environment at each `let`, and at the call `(f 1)` see which environment the
body `(+ x y)` runs in.

**Solution.**

1. `(let (x 1) ...)`: $\rho_1 = \{x: 1\}$ (plus the primitives).
2. `(let (f (lambda (y) (+ x y))) ...)`: evaluating the `lambda` in $\rho_1$ gives the closure
   $\langle (y),\ (+\ x\ y),\ \rho_1 \rangle$. Then $\rho_2 = \{x: 1, f: \text{closure}\}$.
3. `(let (x 100) ...)`: $\rho_3 = \{x: 100, f: \text{closure}\}$.
4. `(f 1)` in $\rho_3$: the argument is 1.
   * **Lexical:** the body runs in $\rho_1[y \mapsto 1] = \{x: 1, y: 1\}$, giving $1 + 1 = 2$.
   * **Dynamic:** the body runs in $\rho_3[y \mapsto 1] = \{x: 100, f: \ldots, y: 1\}$, giving
     $100 + 1 = 101$.

**Check.** The interpreter printed 2 and 101. Notice that under lexical scope the closure kept
$\rho_1$ alive even though the `let` that created it had "finished": environments can outlive the
code that built them. That is why closures need the heap, not the stack, and why lesson 7's
garbage collector must treat closures' environments as reachable.
:::

Dynamic scope has not disappeared; it survives where it is genuinely useful. Shell environment
variables are dynamically scoped (a child process sees its parent's `PATH`); so are exception
handlers (a `raise` finds the most recent `try` at run time, not the one around it in the text),
Python's `contextvars` and `decimal.localcontext()`, Perl's `local`, Common Lisp's "special"
variables, and the "context" mechanism of user-interface libraries. In all of these, the
programmer asks for dynamic scope explicitly, for one variable at a time.

## Recursion: tying the knot

Try to write factorial with `let`:

```text
(let (fact (lambda (n) (if (= n 0) 1 (* n (fact (- n 1))))))
  (fact 5))
```

Under lexical scope this fails: the `lambda` is evaluated in the environment **before** `fact`
is bound, so its closure does not contain `fact`, and the recursive call is an unbound variable.
(Under dynamic scope it accidentally works, because `fact` is bound in the caller's environment.
Early Lisp programmers relied on this.)

The fix is a new special form, `letrec`, whose binding is visible in its own right-hand side.
The implementation is a small, famous trick: create the closure with an environment that does
not exist yet, then **tie the knot** by putting the closure into that environment.

```text
  new_env = { ...outer bindings..., fact: ● }
                                        │
                                        ▼
                          closure(n, body, env = new_env)   ◄── points back to new_env
```

The closure points to the environment and the environment points to the closure: a **cycle**.
That is fine for the interpreter (and lesson 7 shows why it matters to garbage collectors).

:::example Recursion with `letrec`
**Problem.** Add `(letrec (f (lambda ...)) body)` to the lexical interpreter and use it to compute
$10!$ and the 20th Fibonacci number.

**Plan.** Evaluate the `lambda` to get a closure, make a new environment that binds `f` to it,
then overwrite the closure's saved environment with the new one.

**Solution.**

1. `closure = evaluate(rhs, env)` builds a closure whose `env` lacks `f`.
2. `new_env = {**env, f: closure}` adds the binding.
3. `closure.env = new_env` ties the knot: now the body can see `f`.
4. Evaluate the `letrec` body in `new_env`.

```python run
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

PRIMITIVES = {"+": lambda a, b: a + b, "-": lambda a, b: a - b,
              "*": lambda a, b: a * b, "<": lambda a, b: a < b, "=": lambda a, b: a == b}

def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["letrec", [f, ["lambda", params, fbody]], body]:
            closure = Closure(params, fbody, None)
            new_env = {**env, f: closure}
            closure.env = new_env                      # tie the knot
            return evaluate(body, new_env)
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            vals = [evaluate(a, env) for a in args]
            if callable(f):
                return f(*vals)
            return evaluate(f.body, {**f.env, **dict(zip(f.params, vals))})

fact = ["letrec", ["fact", ["lambda", ["n"],
           ["if", ["=", "n", 0], 1, ["*", "n", ["fact", ["-", "n", 1]]]]]],
        ["fact", 10]]
print("10! =", evaluate(fact, PRIMITIVES))

fib = ["letrec", ["fib", ["lambda", ["n"],
          ["if", ["<", "n", 2], "n", ["+", ["fib", ["-", "n", 1]], ["fib", ["-", "n", 2]]]]]],
       ["fib", 20]]
print("fib(20) =", evaluate(fib, PRIMITIVES))

try:
    broken = ["let", ["fact", fact[1][1]], ["fact", 3]]   # plain let instead of letrec
    evaluate(broken, PRIMITIVES)
except KeyError as err:
    print("with plain let:", "unbound variable", err)
```

**Check.** $10! = 3{,}628{,}800$ and $F_{20} = 6765$. With plain `let`, the recursive call cannot
find `fact`, exactly as predicted. Python's own `def` works like `letrec`: the function's name is
bound in the enclosing scope, which is also the scope its body looks names up in.
:::

:::aside Recursion without `letrec`
Recursion does not actually need any special form. The **Z combinator** (a strict-language
version of Haskell Curry's **Y combinator**) builds a recursive function from a non-recursive one
that takes "itself" as a parameter, using nothing but closures and application:

```python run
Z = lambda f: (lambda x: f(lambda v: x(x)(v)))(lambda x: f(lambda v: x(x)(v)))

fact = Z(lambda self: lambda n: 1 if n == 0 else n * self(n - 1))
print([fact(n) for n in range(8)])
```

This is a famous result of the lambda calculus: functions and application alone can express any
computation (the Church-Turing thesis, which you will meet in theory-281). Real languages provide
`letrec` or `def` because tying the knot directly is clearer and faster.
:::

## Scope rules in real languages

Lexical scope settles **where** to look for a name. Each language still decides **which
constructs create a new scope**, and these decisions cause real bugs.

**Python** has function scope with the **LEGB** rule: a name is looked up in the **L**ocal
function, then **E**nclosing functions, then the module's **G**lobal scope, then **B**uilt-ins.
Blocks such as `if` and `for` do not create scopes. The twist: Python decides at compile time
that any name **assigned** anywhere in a function is local to the whole function. To assign to an
enclosing variable you must say so with `nonlocal` (or `global`):

```python run
x = "global"

def outer():
    x = "enclosing"
    def inner():
        return x                 # a free variable: found in the enclosing scope
    return inner

f = outer()
print(f())
print("free variables of inner:", f.__code__.co_freevars)
print("captured value:", f.__closure__[0].cell_contents)

def make_counter_broken():
    count = 0
    def tick():
        count = count + 1        # assignment makes count LOCAL to tick...
        return count             # ...so the read on the right-hand side fails
    return tick

try:
    make_counter_broken()()
except UnboundLocalError as err:
    print("UnboundLocalError:", err)

def make_counter():
    count = 0
    def tick():
        nonlocal count           # assign to the enclosing variable instead
        count += 1
        return count
    return tick

c = make_counter()
print(c(), c(), c())
```

Python's closures store a **cell** (`__closure__[0]` above), a little box holding the variable,
not a copy of its value. That is why `tick` can update `count`, and why the late-binding trap from
prog-212 happens: every lambda made in a loop shares the one cell of the loop variable. Boxes and
mutation are the subject of lesson 4.

**JavaScript** has two scoping regimes side by side. Variables declared with `var` have
function scope and are **hoisted**: the declaration (but not the assignment) is moved to the top
of the function, so the name exists, holding `undefined`, before its line runs. Variables
declared with `let` and `const` (added in 2015) have **block scope**, and a `for (let ...)` loop
creates a **fresh binding for every iteration**:

```javascript run
var fs = [];
for (var i = 0; i < 3; i++) fs.push(() => i);
console.log("var:", fs.map(f => f()));        // one shared i, which ends at 3

var gs = [];
for (let j = 0; j < 3; j++) gs.push(() => j);
console.log("let:", gs.map(g => g()));        // a new j each time round

console.log("before its line, hoisted is", hoisted);
var hoisted = 5;

try {
  console.log(early);                          // let: the "temporal dead zone"
  let early = 1;
} catch (e) {
  console.log(e.name + ": " + e.message);
}
```

| Question | Python | JavaScript (`let`) | JavaScript (`var`) | C, Java |
|---|---|---|---|---|
| Unit of scope | function | block `{ }` | function | block `{ }` |
| Use before declaration | `UnboundLocalError` | `ReferenceError` | `undefined` | compile error |
| Loop variable in a closure | one shared variable | fresh per iteration | one shared variable | Java: must be effectively final |
| Assign to an outer variable | needs `nonlocal` | allowed | allowed | allowed |

## Resolving names before running

With lexical scope, the binding each variable refers to is fixed by the program text. So you
can work it out **once**, before running, instead of searching dictionaries by name on every
access. A **resolver** pass replaces each variable by its **lexical address**: how many scopes
out its binding is (the **depth**), and its position in that scope (the **index**). At run time,
the environment is a chain of plain lists, and lookup is "go up `depth` frames, take element
`index`", with no names at all.

```text
(lambda (a b)            frame 1: [a, b]
  (lambda (c)            frame 0: [c]
    (+ a c)))            a ↦ (depth 1, index 0),  c ↦ (depth 0, index 0)
```

Addresses counted this way are a form of **de Bruijn indices**, invented by Nicolaas de Bruijn in
1972 so that a machine could compare lambda terms without worrying about variable names:
`(lambda (x) x)` and `(lambda (y) y)` resolve to the same thing. Compilers for every lexically
scoped language do this, and it is also the moment when "unbound variable" becomes a
**compile-time** error rather than a run-time surprise. A resolver is the last exercise of this
lesson.

:::warning Common mistakes
1. **Capturing the caller's environment.** Running a function body in the environment of the
   call (`caller_env`) gives dynamic scope. A closure must save the environment where the
   `lambda` was **evaluated**, and the body must run there.
2. **Saving the environment too late or too early.** The closure is made when the `lambda`
   expression is *evaluated*, not when the program is parsed and not when the function is
   called.
3. **Recursion with plain `let`.** The right-hand side of `let` cannot see the name being
   defined. Use `letrec` and tie the knot.
4. **Assuming blocks create scopes in Python.** A variable assigned inside an `if` or `for` is
   visible in the rest of the function; and assigning to an outer variable needs `nonlocal`,
   or you get `UnboundLocalError`.
5. **Loop closures in Python and in JavaScript's `var`.** Every closure created in the loop shares
   one variable and sees its final value. Use `let` in JavaScript, or a default argument or a
   factory function in Python.
:::

:::quiz Quick check
- q: "What does this program return under lexical scope, and under dynamic scope?"
  code: |
    (let (n 10)
      (let (g (lambda (k) (* n k)))
        (let (n 2)
          (g 3))))
  lang: text
  options: ["30 and 30", "30 and 6", "6 and 30", "6 and 6"]
  answer: B
  solution: |
    1. `g` is created where `n = 10`, so its closure saves $\{n: 10\}$.
    2. Lexical: the body `(* n k)` runs in the saved environment with $k = 3$: $10 \times 3 = 30$.
    3. Dynamic: the body runs in the caller's environment, where the nearest `n` is 2: $2 \times 3 = 6$.
    4. So **30 and 6**, answer B. C swaps the two rules; A and D ignore that the rules differ.
- q: "Which of these does a closure need to store? Select all that apply."
  type: multi
  options: ["The parameter names", "The body", "The environment where the `lambda` was evaluated", "The environment of the caller"]
  answer: [A, B, C]
  solution: |
    1. To run the function later you need its parameters (A) and its body (B).
    2. Under lexical scope, its free variables are looked up in the environment of its definition (C).
    3. The caller's environment is not known when the closure is made, and lexical scope never uses it, so D is wrong. The correct set is **A, B and C**.
- q: "Why does `(let (f (lambda (n) ... (f ...) ...)) (f 5))` fail with lexical scope?"
  options: ["`let` does not allow functions", "The lambda's closure is built before `f` is bound, so `f` is unbound in its body", "Recursion is impossible in the lambda calculus", "The body runs in the caller's environment"]
  answer: B
  solution: |
    1. `let` evaluates its right-hand side in the **outer** environment, which has no `f`.
    2. The closure saves that environment, so the recursive call looks `f` up and fails: **B**.
    3. A is false (functions are values like any other); C is false (the Z combinator shows recursion is possible); D describes dynamic scope, under which the program would actually work.
- q: "In Python, what happens when you call `h()`?"
  code: |
    total = 5
    def h():
        print(total)
        total = 6
  options: ["It prints 5", "It prints 6", "`UnboundLocalError`", "`NameError: total is not defined`"]
  answer: C
  solution: |
    1. Python sees the assignment `total = 6` anywhere in `h`, so it makes `total` local to the **whole** of `h`.
    2. The `print` therefore reads the local `total` before it has been assigned: **`UnboundLocalError`** (C).
    3. A would need `global total` (or no assignment); B is impossible since the print comes first; D is the error for a name that exists nowhere, but here the name is known to be local.
:::

## Exercises

:::exercise [easy] A counter with `nonlocal`
Write `make_counter(start, step)` returning a function that, on each call, adds `step` to an
internal total (which starts at `start`) and returns the new total. Two counters must not share
their totals.

```python starter
def make_counter(start, step):
    # your code here
    pass
```

```python tests
c = make_counter(0, 1)
assert [c(), c(), c()] == [1, 2, 3]
d = make_counter(10, 5)
assert d() == 15 and d() == 20
assert c() == 4, "counters must be independent"
```

:::solution
```python
def make_counter(start, step):
    total = start
    def tick():
        nonlocal total
        total += step
        return total
    return tick
```
Each call to `make_counter` creates a new local `total`, and the returned closure captures that
particular variable. Without `nonlocal`, the `+=` would make `total` local to `tick` and fail with
`UnboundLocalError`. `step` is only read, so it needs no declaration.
:::
:::

:::exercise [easy] What must a closure capture?
Extend `free_vars` from lesson 2 to handle `(lambda (params...) body)`: the parameters are bound
in the body. Primitive names count as free variables too (they live in the starting environment).
Then the free variables of a `lambda` are exactly what its closure needs from the environment.

```python starter
def free_vars(e):
    match e:
        case str():
            return {e}
        case ["let", [x, rhs], body]:
            return free_vars(rhs) | (free_vars(body) - {x})
        # add a case for lambda here
        case [head, *args] if head in ("if",):
            return set().union(*[free_vars(a) for a in args])
        case [fn, *args]:
            return set().union(free_vars(fn), *[free_vars(a) for a in args])
        case _:
            return set()
```

```python tests
assert free_vars(["lambda", ["y"], ["+", "x", "y"]]) == {"+", "x"}
assert free_vars(["lambda", ["a", "b"], ["*", "a", "b"]]) == {"*"}
assert free_vars(["lambda", ["n"], ["lambda", ["k"], ["+", "n", ["*", "k", "m"]]]]) == {"+", "*", "m"}
assert free_vars(["let", ["f", ["lambda", ["x"], "x"]], ["f", "z"]]) == {"z"}
assert free_vars(["if", "p", ["lambda", ["p"], "p"], "q"]) == {"p", "q"}
```

:::solution
```python
def free_vars(e):
    match e:
        case str():
            return {e}
        case ["let", [x, rhs], body]:
            return free_vars(rhs) | (free_vars(body) - {x})
        case ["lambda", params, body]:
            return free_vars(body) - set(params)
        case [head, *args] if head in ("if",):
            return set().union(*[free_vars(a) for a in args])
        case [fn, *args]:
            return set().union(free_vars(fn), *[free_vars(a) for a in args])
        case _:
            return set()
```
The `lambda` case must come before the general application case, or `lambda` would be treated
as a variable being called. Compilers use exactly this computation for **closure conversion**:
a closure stores only its free variables, not the whole environment, which saves memory and lets
the rest of the environment be garbage-collected.
:::
:::

:::exercise [medium] Currying by desugaring
Haskell functions take one argument at a time (prog-212, lesson 4). Write `curry(e)` that
rewrites every multi-parameter `(lambda (x y z) b)` into nested one-parameter lambdas
`(lambda (x) (lambda (y) (lambda (z) b)))`, and every application with several arguments
`(f a b c)` into `(((f a) b) c)`. The special forms `let`, `if` and `lambda` must not be treated
as applications, but their sub-expressions must be curried too.

```python starter
def curry(e):
    # your code here
    pass
```

```python tests
assert curry(["lambda", ["x", "y"], "x"]) == ["lambda", ["x"], ["lambda", ["y"], "x"]]
assert curry(["f", 1, 2, 3]) == [[["f", 1], 2], 3]
assert curry(["f", 1]) == ["f", 1]
assert curry(["let", ["g", ["lambda", ["a", "b"], ["+", "a", "b"]]], ["g", 1, 2]]) == \
    ["let", ["g", ["lambda", ["a"], ["lambda", ["b"], [["+", "a"], "b"]]]], [["g", 1], 2]]
assert curry(["if", ["<", "x", 1], ["h", "x", "x"], 0]) == ["if", [["<", "x"], 1], [["h", "x"], "x"], 0]

# the curried program still computes the same thing with one-argument functions
class Clo:
    def __init__(s, p, b, env): s.p, s.b, s.env = p, b, env
def ev(e, env):
    match e:
        case int(): return e
        case str(): return env[e]
        case ["let", [x, r], b]: return ev(b, {**env, x: ev(r, env)})
        case ["lambda", [p], b]: return Clo(p, b, env)
        case [f, a]:
            fv, av = ev(f, env), ev(a, env)
            return fv(av) if callable(fv) else ev(fv.b, {**fv.env, fv.p: av})
prims = {"+": lambda a: lambda b: a + b, "*": lambda a: lambda b: a * b}
prog = ["let", ["f", ["lambda", ["x", "y", "z"], ["+", "x", ["*", "y", "z"]]]], ["f", 1, 2, 3]]
assert ev(curry(prog), prims) == 7
```

:::hint
Fold over the parameters from the right for lambdas (`for p in reversed(params)`), and over the
arguments from the left for applications. Match the special forms before the general application
case. A one-argument application is a special case of the general rule, so it needs no case of
its own.
:::

:::solution
```python
def curry(e):
    match e:
        case ["let", [x, rhs], body]:
            return ["let", [x, curry(rhs)], curry(body)]
        case ["if", c, a, b]:
            return ["if", curry(c), curry(a), curry(b)]
        case ["lambda", params, body]:
            result = curry(body)
            for p in reversed(params):
                result = ["lambda", [p], result]
            return result
        case [fn, *args]:
            result = curry(fn)
            for a in args:
                result = [result, curry(a)]
            return result
        case _:
            return e
```
Nesting lambdas from the right puts the first parameter outermost, so it is supplied first.
Wrapping applications from the left makes `(f 1 2 3)` apply `f` to 1, then apply the resulting
function to 2, and so on. This is exactly why Haskell's function arrow associates to the right
and application to the left: `a -> b -> c` is `a -> (b -> c)` and `f x y` is `(f x) y`.
:::
:::

:::exercise [medium] Dynamic scope on purpose
Complete `apply_dynamic(f, values, caller_env)` so that `evaluate` below uses **dynamic** scope:
the function body runs in the caller's environment extended with the parameters. Function values
here are tuples `(params, body)` with no environment.

```python starter
def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["lambda", params, body]:
            return (params, body)
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
        case [fn, *args]:
            return apply_dynamic(evaluate(fn, env), [evaluate(a, env) for a in args], env)

def apply_dynamic(f, values, caller_env):
    # your code here
    pass
```

```python tests
hook = ["let", ["x", 1], ["let", ["f", ["lambda", ["y"], ["+", "x", "y"]]],
        ["let", ["x", 100], ["f", 1]]]]
assert evaluate(hook, {}) == 101
fact_like = ["let", ["count", ["lambda", ["n"], ["+", "n", "base"]]],
             ["let", ["base", 7], ["count", 3]]]
assert evaluate(fact_like, {}) == 10, "base is found in the caller's environment"
assert evaluate(["let", ["g", ["lambda", ["a", "b"], ["+", "a", "b"]]], ["g", 2, 3]], {}) == 5
```

:::solution
```python
def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["lambda", params, body]:
            return (params, body)
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
        case [fn, *args]:
            return apply_dynamic(evaluate(fn, env), [evaluate(a, env) for a in args], env)

def apply_dynamic(f, values, caller_env):
    params, body = f
    return evaluate(body, {**caller_env, **dict(zip(params, values))})
```
Dynamic scope is actually *simpler* to implement: a function value is just code, with no saved
environment. That simplicity is why the first Lisp had it. The second test shows its danger:
`count` uses a variable `base` that does not exist where `count` is defined, and works only
because some caller happens to bind it.
:::
:::

:::exercise [hard] Mutual recursion with `letrec`
Extend `letrec` to several bindings, so that the functions can call **each other**:
`(letrec ((even? (lambda (n) ...)) (odd? (lambda (n) ...))) body)`. All the closures must share
one environment that contains all of them. Complete the `letrec` case.

```python starter
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

PRIMS = {"-": lambda a, b: a - b, "=": lambda a, b: a == b, "*": lambda a, b: a * b}

def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["letrec", bindings, body]:
            pass   # your code here
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            vals = [evaluate(a, env) for a in args]
            if callable(f):
                return f(*vals)
            return evaluate(f.body, {**f.env, **dict(zip(f.params, vals))})
```

```python tests
even_odd = ["letrec",
    [["even?", ["lambda", ["n"], ["if", ["=", "n", 0], True, ["odd?", ["-", "n", 1]]]]],
     ["odd?", ["lambda", ["n"], ["if", ["=", "n", 0], False, ["even?", ["-", "n", 1]]]]]],
    ["even?", "k"]]
assert evaluate(even_odd, {**PRIMS, "k": 10}) is True
assert evaluate(even_odd, {**PRIMS, "k": 7}) is False
fact = ["letrec", [["f", ["lambda", ["n"], ["if", ["=", "n", 0], 1, ["*", "n", ["f", ["-", "n", 1]]]]]]],
        ["f", 6]]
assert evaluate(fact, PRIMS) == 720
assert evaluate(["letrec", [], 42], PRIMS) == 42
```

:::hint
First create all the closures with a placeholder environment. Then build **one** new environment
containing all the names. Finally set every closure's `env` to that one environment.
:::

:::solution
```python
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

PRIMS = {"-": lambda a, b: a - b, "=": lambda a, b: a == b, "*": lambda a, b: a * b}

def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return env[e]
        case ["letrec", bindings, body]:
            closures = {name: Closure(params, fbody, None)
                        for name, (_, params, fbody) in bindings}
            new_env = {**env, **closures}
            for c in closures.values():
                c.env = new_env              # every closure sees every name
            return evaluate(body, new_env)
        case ["if", c, a, b]:
            return evaluate(a if evaluate(c, env) else b, env)
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            vals = [evaluate(a, env) for a in args]
            if callable(f):
                return f(*vals)
            return evaluate(f.body, {**f.env, **dict(zip(f.params, vals))})
```
The comprehension unpacks each binding in its `for` clause, `name, (_, params, fbody)`,
skipping the word `lambda`. The key design point is a **single shared** environment: if each closure got
its own copy, `even?`'s copy would contain an `odd?` whose environment lacked `even?`. Python's
module scope and Haskell's top level both behave like one big `letrec`, which is why you can
define functions in any order there.
:::
:::

:::exercise [hard] A resolver for lexical addresses
Write `resolve(e, scopes)` that replaces every variable with `["var", depth, index]`, where
`scopes` is a list of frames (lists of names), innermost **last**. `let` creates a frame with one
name and `lambda` a frame with its parameters. Raise `NameError` for an unbound variable. Leave
numbers and the heads of `let`, `lambda` and `+` alone, but resolve inside them. Then complete
`run`, which evaluates a resolved program with a list of value frames.

```python starter
def resolve(e, scopes):
    # your code here
    pass

def run(e, frames):
    """frames: list of lists of values, innermost last."""
    match e:
        case int():
            return e
        case ["var", depth, index]:
            pass   # your code here
        case ["let", [x, rhs], body]:
            return run(body, frames + [[run(rhs, frames)]])
        case ["lambda", params, body]:
            return ("closure", body, frames)
        case ["+", a, b]:
            return run(a, frames) + run(b, frames)
        case [fn, *args]:
            _, body, saved = run(fn, frames)
            return run(body, saved + [[run(a, frames) for a in args]])
```

```python tests
assert resolve(["lambda", ["a", "b"], ["lambda", ["c"], ["+", "a", "c"]]], []) == \
    ["lambda", ["a", "b"], ["lambda", ["c"], ["+", ["var", 1, 0], ["var", 0, 0]]]]
assert resolve(["let", ["x", 1], ["let", ["x", 2], "x"]], []) == \
    ["let", ["x", 1], ["let", ["x", 2], ["var", 0, 0]]]
assert resolve(["let", ["x", 1], ["let", ["y", "x"], "x"]], []) == \
    ["let", ["x", 1], ["let", ["y", ["var", 0, 0]], ["var", 1, 0]]], "the rhs is outside the new frame"
try:
    resolve(["let", ["x", 1], "y"], [])
    assert False, "y is unbound"
except NameError:
    pass
hook = ["let", ["x", 1], ["let", ["f", ["lambda", ["y"], ["+", "x", "y"]]], ["let", ["x", 100], ["f", 1]]]]
assert run(resolve(hook, []), []) == 2, "lexical scope: 2"
adder = ["let", ["add", ["lambda", ["a", "b"], ["+", "a", "b"]]], ["add", 20, 22]]
assert run(resolve(adder, []), []) == 42
```

:::hint
To resolve a name, scan `scopes` from the innermost frame (the last one) outwards; the depth is
how many frames you skipped, and the index is the name's position in its frame. For `let`,
resolve the right-hand side with the old `scopes` and the body with `scopes + [[x]]`. In `run`,
the frame at depth `d` is `frames[-1 - d]`.
:::

:::solution
```python
def resolve(e, scopes):
    match e:
        case int():
            return e
        case str():
            for depth, frame in enumerate(reversed(scopes)):
                if e in frame:
                    return ["var", depth, frame.index(e)]
            raise NameError(f"unbound variable {e!r}")
        case ["let", [x, rhs], body]:
            return ["let", [x, resolve(rhs, scopes)], resolve(body, scopes + [[x]])]
        case ["lambda", params, body]:
            return ["lambda", params, resolve(body, scopes + [params])]
        case ["+", a, b]:
            return ["+", resolve(a, scopes), resolve(b, scopes)]
        case [fn, *args]:
            return [resolve(fn, scopes)] + [resolve(a, scopes) for a in args]

def run(e, frames):
    """frames: list of lists of values, innermost last."""
    match e:
        case int():
            return e
        case ["var", depth, index]:
            return frames[-1 - depth][index]
        case ["let", [x, rhs], body]:
            return run(body, frames + [[run(rhs, frames)]])
        case ["lambda", params, body]:
            return ("closure", body, frames)
        case ["+", a, b]:
            return run(a, frames) + run(b, frames)
        case [fn, *args]:
            _, body, saved = run(fn, frames)
            return run(body, saved + [[run(a, frames) for a in args]])
```
The resolver mirrors the interpreter's scoping exactly, but runs once, over the text. Afterwards
`run` never compares a name: the hook program gives 2 because the closure saves `frames` and the
body's `x` is "one frame out from `y`'s frame", which is the frame of the **outer** `x = 1`. A
bonus: the unbound `y` is reported before anything runs. Python itself compiles each name to
`LOAD_FAST` (a local slot), `LOAD_DEREF` (a closure cell) or `LOAD_GLOBAL` by exactly this kind
of analysis.
:::
:::

:::summary
- A function value made from `(lambda (params) body)` is a **closure**: parameters, body, and the environment in which the `lambda` was evaluated. Application evaluates the function and arguments, then runs the body in the closure's environment extended with the parameters.
- **Lexical (static) scope** looks free variables up where the function was **defined**; **dynamic scope** looks them up where it is **called**. Lexical scope lets you understand a function by reading it, and is the default in almost every modern language; dynamic scope survives, by explicit request, in environment variables, exception handlers and context variables.
- Closures can outlive the scope that created them, so environments live on the heap.
- `let` cannot define a recursive function; `letrec` creates the closure first and then **ties the knot** by putting it into its own environment, forming a cycle.
- Python uses function scope with the LEGB rule and needs `nonlocal` to assign to an enclosing variable; JavaScript's `let` is block-scoped with a fresh binding per loop iteration, while `var` is function-scoped and hoisted.
- Because lexical scope is fixed by the text, a **resolver** can replace names with **lexical addresses** (depth, index) before running, making lookup fast and unbound variables a compile-time error.
:::
