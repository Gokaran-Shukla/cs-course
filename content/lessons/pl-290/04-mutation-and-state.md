---
title: "Mutation and state"
minutes: 80
objectives:
  - "Explain why an environment alone cannot model assignment, and add a store of locations to an interpreter"
  - "Implement boxes, sequencing and assignment to variables, and trace programs through the environment and the store"
  - "Describe mutation without mutation, using store-passing style"
  - "Compare call by value, call by reference, call by sharing, call by name and call by need, and implement them"
  - "Recognise aliasing, and the difference between identity and equality"
---

Run this in Python and look at the last line before you run it:

```python run
a = [1, 2]
b = a
b.append(3)
print("a is", a)

x = 10
y = x
y = y + 1
print("x is", x)
```

The list changed through a name you never touched, but the number did not. And the counter
closure from lesson 3 kept a running total between calls, even though the interpreters you have
built so far could never do such a thing: their environments are rebuilt, never changed. Real
programs are full of **state**, values that change over time, and this lesson adds it to Fun.
To do it properly you will split one idea, "the value of a name", into two: **where** the name
lives, and **what** is stored there. That split explains aliasing, Python's list surprise,
`nonlocal`, C's pointers and every parameter-passing mode in use today.

## Why environments are not enough

**Mutation** is changing the value associated with something that already exists. An expression
that does something besides producing its value, such as mutating, printing or reading input, has
a **side effect**. Let us try to add Scheme's assignment form `(set! x e)` and the sequencing form
`(begin e1 e2 ... en)`, which evaluates each expression in turn and returns the last, to the
closure interpreter of lesson 3, in the most obvious way: overwrite the binding in the dictionary.

```python run
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

PRIMS = {"+": lambda a, b: a + b}

def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["set!", x, rhs]:
            env[x] = evaluate(rhs, env)          # the naive idea
            return env[x]
        case ["begin", *es]:
            for sub in es:
                result = evaluate(sub, env)
            return result
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            vals = [evaluate(a, env) for a in args]
            if callable(f):
                return f(*vals)
            return evaluate(f.body, {**f.env, **dict(zip(f.params, vals))})

counter = ["let", ["count", 0],
           ["let", ["tick", ["lambda", [], ["begin", ["set!", "count", ["+", "count", 1]], "count"]]],
            ["begin", ["tick"], ["tick"], ["tick"]]]]
print("three ticks give", evaluate(counter, PRIMS), "(we wanted 3)")
```

Each call runs the body in a **fresh copy** of the closure's environment, so `set!` changes the
copy, and the change vanishes when the call returns. The second call starts again from
`count = 0`. Could we stop copying and share one dictionary? Then the shadowing trick from
lesson 2 breaks: an inner `let` would overwrite the outer binding for good. Environments are
right for what they do, which is to record **which** binding a name refers to. They are the wrong
tool for recording **what that binding currently holds**.

## Locations and the store

The solution is a second map. A **location** (or **address**) is an abstract name for a storage
cell. The **store** (or **heap**, or **memory**) maps locations to values. The environment now
maps names to **locations**:

```text
   environment            store
   ┌──────────────┐       ┌──────────────┐
   │ count ─► ℓ7  │──────►│ ℓ7 : 2       │   reading count:  store[env["count"]]
   │ tick  ─► ℓ8  │       │ ℓ8 : <fn>    │   (set! count 3): store[env["count"]] = 3
   └──────────────┘       └──────────────┘
```

Environments still obey lexical scope and are still extended, never changed. All the change
happens in the store, which is shared by the whole program and threaded through it in order.
This is exactly the machine you program in C: a variable name denotes an address, and the address
holds a value that can change.

The smallest way in is a **box**: a first-class value that *is* a location. `(box e)` allocates a
new location holding the value of `e` and returns the location; `(unbox b)` reads it;
`(set-box! b e)` writes it. Boxes are mutable cells with nothing else attached: Standard ML calls
them `ref`, OCaml `ref`, Rust `Cell`, and Python's closures use them under the name **cell**, as
you saw with `__closure__` in lesson 3.

```python run
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

class Box:
    """A box value: just a location in the store."""
    def __init__(self, loc):
        self.loc = loc
    def __repr__(self):
        return f"<box at ℓ{self.loc}>"

store = {}

def alloc(value):
    loc = len(store)
    store[loc] = value
    return loc

PRIMS = {"+": lambda a, b: a + b, "*": lambda a, b: a * b}

def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return env[e]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["begin", *es]:
            for sub in es:
                result = evaluate(sub, env)
            return result
        case ["box", rhs]:
            return Box(alloc(evaluate(rhs, env)))
        case ["unbox", b]:
            return store[evaluate(b, env).loc]
        case ["set-box!", b, rhs]:
            box = evaluate(b, env)
            store[box.loc] = evaluate(rhs, env)
            return store[box.loc]
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            vals = [evaluate(a, env) for a in args]
            if callable(f):
                return f(*vals)
            return evaluate(f.body, {**f.env, **dict(zip(f.params, vals))})

counter = ["let", ["count", ["box", 0]],
           ["let", ["tick", ["lambda", [],
                             ["begin", ["set-box!", "count", ["+", ["unbox", "count"], 1]],
                                       ["unbox", "count"]]]],
            ["begin", ["tick"], ["tick"], ["tick"]]]]
print("three ticks give", evaluate(counter, PRIMS))
print("store afterwards:", store)

aliases = ["let", ["p", ["box", 10]],
           ["let", ["q", "p"],
            ["begin", ["set-box!", "q", 99], ["unbox", "p"]]]]
print("changing q changed p:", evaluate(aliases, PRIMS))
```

Now the counter counts: every call copies the **environment**, but the copies all contain the
same box, so they all reach the same location. The second program shows **aliasing**: two names,
`p` and `q`, for one location. Writing through either one is visible through the other. This is
precisely the Python list from the hook: `b = a` copies a reference, not the list.

## Assignment to variables

Boxes make mutation explicit: you can see from the code which values might change. Many
languages instead make **every variable** mutable. To model that, the interpreter allocates a
location for every binding, so `let`, function parameters and the primitives all live in the
store, and `set!` writes to the location of a name.

The formal rule now carries a store $\sigma$ in and a (possibly different) store out:

$$
\frac{\rho, \sigma \vdash e \Downarrow v, \sigma'}{\rho, \sigma \vdash (\mathtt{set!}\ x\ e) \Downarrow v,\ \sigma'[\rho(x) \mapsto v]}
$$

Read it as: evaluate $e$ (which may itself change the store, giving $\sigma'$), then update the
location that $x$ denotes. Note that $\rho$ does not change: assignment changes the store, never
the environment.

:::example A counter, traced through the store
**Problem.** Add `set!` by giving every variable a location, run the counter program written with
plain variables, and trace the environment and store.

**Plan.** Change three cases: a name reads `store[env[x]]`; `let` and parameter binding allocate
fresh locations; `set!` writes `store[env[x]]`.

**Solution.**

1. `(let (count 0) ...)`: allocate $\ell_0$ holding 0; $\rho_1 = \{count: \ell_0\}$.
2. `(let (tick (lambda ...)) ...)`: the closure saves $\rho_1$; allocate $\ell_1$ for it.
3. First `(tick)`: the body runs in $\rho_1$ (no parameters). `(+ count 1)` reads
   $\sigma(\ell_0) = 0$ and gives 1; `set!` makes $\sigma(\ell_0) = 1$.
4. The second and third calls read 1 and 2 and write 2 and 3.
5. The final `count` inside the last `(tick)` reads $\sigma(\ell_0) = 3$.

```python run
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

store = {}

def alloc(value):
    loc = len(store)
    store[loc] = value
    return loc

def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return store[env[e]]                     # name -> location -> value
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: alloc(evaluate(rhs, env))})
        case ["set!", x, rhs]:
            store[env[x]] = evaluate(rhs, env)       # change the store, not env
            return store[env[x]]
        case ["begin", *es]:
            for sub in es:
                result = evaluate(sub, env)
            return result
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            vals = [evaluate(a, env) for a in args]
            if callable(f):
                return f(*vals)
            new_env = {**f.env, **{p: alloc(v) for p, v in zip(f.params, vals)}}
            return evaluate(f.body, new_env)

genv = {"+": alloc(lambda a, b: a + b)}
counter = ["let", ["count", 0],
           ["let", ["tick", ["lambda", [], ["begin", ["set!", "count", ["+", "count", 1]], "count"]]],
            ["begin", ["tick"], ["tick"], ["tick"]]]]
print("three ticks give", evaluate(counter, genv))
print("store:", {loc: (v if isinstance(v, int) else type(v).__name__) for loc, v in store.items()})
```

**Check.** The result is 3, and the store shows the location of `count` (after the primitive at
$\ell_0$, it is $\ell_1$) holding 3. Every call to `tick` copied the *environment* but found the
same *location* for `count`. This two-level structure is exactly what Python builds for
`nonlocal count`, and what C builds for a variable whose address is taken.
:::

Once there is state, **order** becomes part of the meaning. `(begin (set! x 1) x)` and
`(begin x (set! x 1))` differ, and so does `(+ (begin (set! x 1) x) (begin (set! x 2) x))` if the
language evaluates arguments right to left. Your interpreter's left-to-right list comprehension
is now a visible language rule. This is one reason prog-212 preferred pure functions: without
side effects, evaluation order cannot change the answer, and code can be reordered, cached and
parallelised freely.

## Mutation without mutation: store-passing style

The interpreter above uses Python's mutation (`store[loc] = ...`) to implement Fun's mutation.
That is convenient, but it explains assignment in terms of assignment. The rule
$\rho, \sigma \vdash e \Downarrow v, \sigma'$ suggests something better: make the store an ordinary
immutable value that every evaluation **takes and returns**. This is **store-passing style**.

```python run
def evaluate(e, env, store):
    """Returns (value, new_store). Never mutates anything."""
    match e:
        case int():
            return e, store
        case str():
            return store[env[e]], store
        case ["let", [x, rhs], body]:
            v, store = evaluate(rhs, env, store)
            loc = len(store)
            return evaluate(body, {**env, x: loc}, {**store, loc: v})
        case ["set!", x, rhs]:
            v, store = evaluate(rhs, env, store)
            return v, {**store, env[x]: v}           # a new store with one cell changed
        case ["begin", *es]:
            result = None
            for sub in es:
                result, store = evaluate(sub, env, store)
            return result, store
        case ["+", a, b]:
            va, store = evaluate(a, env, store)      # the store from a flows into b:
            vb, store = evaluate(b, env, store)      # this IS left-to-right order
            return va + vb, store

prog = ["let", ["x", 1],
        ["begin", ["set!", "x", ["+", "x", 10]],
                  ["set!", "x", ["+", "x", 100]],
                  "x"]]
empty = {}
value, final = evaluate(prog, {}, empty)
print("value:", value, " final store:", final, " original store still:", empty)
```

Every intermediate store still exists; nothing was destroyed. Notice how the store threads
through `+`: the store produced by evaluating `a` is the one used for `b`, which makes evaluation
order explicit in the data flow. This is how state is handled in a pure language: Haskell's `State`
monad (prog-212, lesson 6) is store-passing style with the plumbing hidden by `>>=`, and `IO` is,
conceptually, passing the state of the whole world.

## Parameter passing

When a function is called with a variable as an argument, what does the parameter get? The
answer is called the language's **parameter-passing mode**, and with locations you can finally
say precisely what each mode means.

| Mode | The parameter gets | Seen in |
|---|---|---|
| **Call by value** | a new location holding a copy of the argument's value | C, Java primitives, Fun so far |
| **Call by reference** | the argument variable's own location (an alias) | C++ `&` parameters, Pascal `var`, C# `ref`, Fortran |
| **Call by sharing** | a copy of a reference to an object; the object itself is shared | Python, JavaScript, Java objects, Ruby |
| **Call by name** | the unevaluated argument expression, re-evaluated at each use | ALGOL 60, Scala `=> T` parameters |
| **Call by need** | like call by name, but evaluated at most once and remembered | Haskell (**lazy evaluation**) |

Call by sharing is call by value where the values happen to be references: assigning to the
parameter changes only the local copy, but mutating the object it refers to is visible to the
caller.

```javascript run
function rename(p) { p.name = "Bo"; }          // mutates the shared object
function replace(p) { p = { name: "Cy" }; }    // rebinds the local parameter only
const person = { name: "Al" };
rename(person);
console.log("after rename:", person.name);
replace(person);
console.log("after replace:", person.name);
```

C++ makes call by reference explicit with `&`:

```cpp
void swap(int &x, int &y) { int t = x; x = y; y = t; }   // x and y ARE the caller's variables
int a = 1, b = 2;
swap(a, b);           // now a == 2 and b == 1
```

```text
Output (after printing a and b): 2 1
```

Python cannot write this `swap` at all: no function can rebind its caller's variables. That is
why Python writes `a, b = b, a` instead.

:::example Swap by value and by reference
**Problem.** Run the same Fun `swap` function under call by value and call by reference, and
explain the two results.

**Plan.** In the application case, decide each parameter's location: by value, allocate a fresh
location holding the argument's value; by reference, when the argument is a bare variable, reuse
that variable's location.

**Solution.**

1. The program binds `a` to 1 and `b` to 2, calls `(swap a b)`, then returns `(+ (* a 10) b)`,
   which shows `a` and `b` as two digits.
2. By value: `x` and `y` get new locations holding 1 and 2. `swap` exchanges those copies; `a` and
   `b` are untouched, so the result is 12.
3. By reference: `x` **is** $\rho(a)$ and `y` **is** $\rho(b)$, so the exchange writes the caller's
   locations, giving 21.

```python run
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

def make_interpreter(mode):
    store = {}
    def alloc(v):
        store[len(store)] = v
        return len(store) - 1
    def evaluate(e, env):
        match e:
            case int():
                return e
            case str():
                return store[env[e]]
            case ["let", [x, rhs], body]:
                return evaluate(body, {**env, x: alloc(evaluate(rhs, env))})
            case ["set!", x, rhs]:
                store[env[x]] = evaluate(rhs, env)
                return store[env[x]]
            case ["begin", *es]:
                for sub in es:
                    result = evaluate(sub, env)
                return result
            case ["lambda", params, body]:
                return Closure(params, body, env)
            case [fn, *args]:
                f = evaluate(fn, env)
                if callable(f):
                    return f(*[evaluate(a, env) for a in args])
                locs = []
                for a in args:
                    if mode == "reference" and isinstance(a, str):
                        locs.append(env[a])              # pass the variable itself
                    else:
                        locs.append(alloc(evaluate(a, env)))
                return evaluate(f.body, {**f.env, **dict(zip(f.params, locs))})
    genv = {"+": alloc(lambda a, b: a + b), "*": alloc(lambda a, b: a * b)}
    return lambda prog: evaluate(prog, genv)

swap_prog = ["let", ["a", 1], ["let", ["b", 2],
             ["let", ["swap", ["lambda", ["x", "y"],
                               ["let", ["t", "x"], ["begin", ["set!", "x", "y"], ["set!", "y", "t"]]]]],
              ["begin", ["swap", "a", "b"], ["+", ["*", "a", 10], "b"]]]]]
print("call by value:    ", make_interpreter("value")(swap_prog))
print("call by reference:", make_interpreter("reference")(swap_prog))
```

**Check.** 12 by value and 21 by reference. The function body is identical; only the binding of
parameters to locations differs. Call by reference has a cost: inside a function you can no
longer tell whether assigning to a parameter will change some faraway variable, which is aliasing
by another name.
:::

## Identity, equality and aliasing

With locations comes a new question: are two values **the same object**, or merely **equal**?
Python asks the first with `is` and the second with `==`; Scheme has `eq?` and `equal?`; Java has
`==` and `.equals()`; JavaScript compares objects by identity with `===`.

```python run
a = [1, 2, 3]
b = a            # an alias: the same location
c = [1, 2, 3]    # an equal but separate list
print("a == c:", a == c, "  a is c:", a is c)
print("a == b:", a == b, "  a is b:", a is b)
c.append(4)
print("after c.append(4): a =", a)
b.append(5)
print("after b.append(5): a =", a)
```

Aliasing is the root of a family of bugs: a function that mutates its argument while the caller
still uses it, a default argument `def f(xs=[])` shared by every call, a list of lists made with
`[[0] * 3] * 3` whose three rows are one row. In each case, two paths lead to one location. Rust's
**borrow checker** is a type system built to rule out the dangerous cases: at any moment a value
may have either many readers or one writer, never both.

:::warning Common mistakes
1. **Modelling assignment by changing the environment.** Copies of the environment do not see
   the change, and a shared environment breaks shadowing. Names map to locations; locations hold
   values.
2. **Forgetting to allocate.** If `let` or a parameter reuses the argument's location, you have
   built call by reference by accident, and assignment to a parameter will change the caller's
   variable.
3. **Thinking Python passes by reference.** Python passes references **by value** (call by
   sharing): mutating the object is visible to the caller, rebinding the parameter is not.
4. **Confusing `is` with `==`.** `is` asks "same object?", `==` asks "equal contents?". Use `is`
   only for identity, as in `x is None`.
5. **Ignoring evaluation order.** With side effects, `f(g(), h())` depends on whether `g` or `h`
   runs first. Your interpreter must pick an order and stick to it.
:::

:::quiz Quick check
- q: "With every variable stored in a location, what does this Fun program return?"
  code: |
    (let (x 1)
      (let (f (lambda () x))
        (begin (set! x 5) (f))))
  lang: text
  options: ["1", "5", "6", "An error, because `f` captured the old value"]
  answer: B
  solution: |
    1. `x` is bound to a location, say $\ell$, holding 1.
    2. The closure `f` saves the environment $\{x: \ell\}$: the **location**, not the value.
    3. `(set! x 5)` writes 5 into $\ell$.
    4. Calling `f` reads $\ell$: **5** (B). A would be right only if closures captured values; this is the late-binding effect from lesson 3. Nothing adds the numbers (C), and there is no error (D).
- q: "Which statements about store-passing style are true? Select all that apply."
  type: multi
  options: ["The store is passed into and returned from every evaluation", "It needs a mutable dictionary to work", "The way the store flows from one sub-expression to the next fixes the evaluation order", "Haskell's `State` monad hides exactly this plumbing"]
  answer: [A, C, D]
  solution: |
    1. A: that is the definition: evaluation takes a store and returns a value and a new store.
    2. B is false: the whole point is that each store is an immutable value; new stores are built, old ones are untouched.
    3. C: whichever sub-expression receives the earlier store is evaluated first.
    4. D: `State s a` is a function `s -> (a, s)`, store passing with `>>=` doing the threading. So **A, C and D**.
- q: "In Python, `def f(lst): lst.append(1); lst = [9]`. After `xs = []; f(xs)`, what is `xs`?"
  options: ["`[]`", "`[1]`", "`[9]`", "`[1, 9]`"]
  answer: B
  solution: |
    1. Python passes a copy of the reference to the list (call by sharing).
    2. `lst.append(1)` mutates the shared list, so `xs` sees `[1]`.
    3. `lst = [9]` rebinds only the local name `lst`; `xs` still refers to the original list.
    4. So `xs` is **`[1]`** (B). C and D would need call by reference; A ignores the mutation.
- q: "Under call by need, how many times is the argument `(expensive)` evaluated in `((lambda (x) (+ x x)) (expensive))`, and in `((lambda (x) 0) (expensive))`?"
  options: ["2 and 1", "1 and 1", "1 and 0", "2 and 0"]
  answer: C
  solution: |
    1. Call by need delays the argument until it is first used, then remembers the value.
    2. In the first program `x` is used twice: the first use evaluates it, the second reuses it, so **once**.
    3. In the second program `x` is never used, so it is evaluated **zero** times. Answer **C**.
    4. D describes call by name, which re-evaluates at each use; A and B evaluate unused arguments, which call by value does but call by need does not.
:::

## Exercises

:::exercise [easy] Boxes in Python
Write a class `Box` with a constructor taking the initial value, a method `get()` and a method
`set(v)`, and a function `swap_boxes(a, b)` that exchanges the contents of two boxes. Because
boxes are shared, `swap_boxes` works even though Python has no call by reference.

```python starter
class Box:
    # your code here
    pass

def swap_boxes(a, b):
    # your code here
    pass
```

```python tests
p, q = Box(1), Box(2)
swap_boxes(p, q)
assert (p.get(), q.get()) == (2, 1)
r = p
r.set(42)
assert p.get() == 42, "r and p are aliases of one box"
s = Box([])
s.get().append(1)
assert s.get() == [1]
```

:::solution
```python
class Box:
    def __init__(self, value):
        self.value = value
    def get(self):
        return self.value
    def set(self, v):
        self.value = v

def swap_boxes(a, b):
    t = a.get()
    a.set(b.get())
    b.set(t)
```
The parameters `a` and `b` are copies of references to the caller's boxes (call by sharing), so
writing **into** the boxes is visible to the caller. A box turns "pass a variable by reference"
into "pass a reference by value", which is how Java, Python and JavaScript programmers get the
effect of C++'s `&`.
:::
:::

:::exercise [easy] A bank account from a closure
Write `make_account(balance)` returning a function `acct(op, amount=0)`. `acct("deposit", n)`
adds `n` and returns the new balance; `acct("withdraw", n)` subtracts `n` and returns the new
balance, raising `ValueError` if that would make the balance negative (leaving it unchanged);
`acct("balance")` returns the balance. Two accounts are independent.

```python starter
def make_account(balance):
    # your code here
    pass
```

```python tests
a = make_account(100)
assert a("deposit", 50) == 150
assert a("withdraw", 30) == 120
try:
    a("withdraw", 500)
    assert False, "overdraft must raise ValueError"
except ValueError:
    pass
assert a("balance") == 120, "a failed withdrawal must not change the balance"
b = make_account(0)
assert b("deposit", 5) == 5 and a("balance") == 120
```

:::solution
```python
def make_account(balance):
    def acct(op, amount=0):
        nonlocal balance
        if op == "deposit":
            balance += amount
        elif op == "withdraw":
            if amount > balance:
                raise ValueError("insufficient funds")
            balance -= amount
        elif op != "balance":
            raise ValueError(f"unknown operation {op!r}")
        return balance
    return acct
```
This is an **object** built from nothing but a closure and a mutable variable: the hidden
`balance` is private state, and `acct` dispatches on a message, the style Abelson and Sussman call
**message passing**. Each call to `make_account` creates a new location for `balance`, which is
why accounts do not share money. Classes in Python are, underneath, a more convenient syntax for
the same idea.
:::
:::

:::exercise [medium] A `while` loop
Add `(while cond body)` to the interpreter below: evaluate `cond`; while it is true, evaluate
`body` and repeat. The loop's own value is 0. Then the test computes $1 + 2 + \cdots + 10$ with
assignment.

```python starter
store = {}

def alloc(v):
    store[len(store)] = v
    return len(store) - 1

def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return store[env[e]]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: alloc(evaluate(rhs, env))})
        case ["set!", x, rhs]:
            store[env[x]] = evaluate(rhs, env)
            return store[env[x]]
        case ["begin", *es]:
            for sub in es:
                result = evaluate(sub, env)
            return result
        # add while here
        case [op, a, b]:
            x, y = evaluate(a, env), evaluate(b, env)
            return {"+": x + y, "-": x - y, "<": x < y}[op]
```

```python tests
prog = ["let", ["i", 1], ["let", ["total", 0],
        ["begin",
         ["while", ["<", "i", 11],
          ["begin", ["set!", "total", ["+", "total", "i"]], ["set!", "i", ["+", "i", 1]]]],
         "total"]]]
assert evaluate(prog, {}) == 55
assert evaluate(["while", False, 99], {}) == 0
countdown = ["let", ["n", 5], ["begin", ["while", ["<", 0, "n"], ["set!", "n", ["-", "n", 1]]], "n"]]
assert evaluate(countdown, {}) == 0
```

:::hint
`while` is a special form: it must evaluate `cond` again on every iteration. A Python `while`
loop around two calls to `evaluate` does it. Put the new case **before** the three-element
operator case, which would otherwise match `["while", c, b]`.
:::

:::solution
```python
store = {}

def alloc(v):
    store[len(store)] = v
    return len(store) - 1

def evaluate(e, env):
    match e:
        case bool() | int():
            return e
        case str():
            return store[env[e]]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: alloc(evaluate(rhs, env))})
        case ["set!", x, rhs]:
            store[env[x]] = evaluate(rhs, env)
            return store[env[x]]
        case ["begin", *es]:
            for sub in es:
                result = evaluate(sub, env)
            return result
        case ["while", cond, body]:
            while evaluate(cond, env):
                evaluate(body, env)
            return 0
        case [op, a, b]:
            x, y = evaluate(a, env), evaluate(b, env)
            return {"+": x + y, "-": x - y, "<": x < y}[op]
```
Without mutation, a `while` loop is useless: the condition would give the same answer every time,
so the loop would run zero times or forever. Loops and assignment come as a pair, which is why
pure functional languages use recursion instead. The case order matters because `match` takes the
first case that fits, and `["while", c, b]` has three elements just like `["+", a, b]`.
:::
:::

:::exercise [medium] Pure boxes
Write a store-passing evaluator `evaluate(e, env, store)` returning `(value, new_store)` for
integers, names (bound directly to values, not locations), `+`, `let`, `begin`, `box`, `unbox` and
`set-box!`. Box values are represented as `("loc", n)`. The store is a dictionary that must
**never be mutated**: build new dictionaries instead.

```python starter
def evaluate(e, env, store):
    # your code here
    pass
```

```python tests
prog = ["let", ["b", ["box", 1]],
        ["begin", ["set-box!", "b", ["+", ["unbox", "b"], 41]], ["unbox", "b"]]]
s0 = {}
v, s1 = evaluate(prog, {}, s0)
assert v == 42
assert s0 == {}, "the original store must be untouched"
assert list(s1.values()) == [42]
alias = ["let", ["p", ["box", 10]], ["let", ["q", "p"], ["begin", ["set-box!", "q", 7], ["unbox", "p"]]]]
assert evaluate(alias, {}, {})[0] == 7
two = ["let", ["a", ["box", 1]], ["let", ["c", ["box", 2]], ["+", ["unbox", "a"], ["unbox", "c"]]]]
v, s = evaluate(two, {}, {})
assert v == 3 and len(s) == 2, "two boxes, two locations"
```

:::hint
`box` evaluates its argument (getting a value and a store), picks the next free location
`len(store)`, and returns `(("loc", n), {**store, n: v})`. In `begin` and `+`, pass the store
returned by one sub-expression into the next.
:::

:::solution
```python
def evaluate(e, env, store):
    match e:
        case int():
            return e, store
        case str():
            return env[e], store
        case ["+", a, b]:
            va, store = evaluate(a, env, store)
            vb, store = evaluate(b, env, store)
            return va + vb, store
        case ["let", [x, rhs], body]:
            v, store = evaluate(rhs, env, store)
            return evaluate(body, {**env, x: v}, store)
        case ["begin", *es]:
            result = None
            for sub in es:
                result, store = evaluate(sub, env, store)
            return result, store
        case ["box", rhs]:
            v, store = evaluate(rhs, env, store)
            n = len(store)
            return ("loc", n), {**store, n: v}
        case ["unbox", b]:
            (_, n), store = evaluate(b, env, store)
            return store[n], store
        case ["set-box!", b, rhs]:
            (_, n), store = evaluate(b, env, store)
            v, store = evaluate(rhs, env, store)
            return v, {**store, n: v}
```
Every case returns the store it was handed, possibly with changes, and never writes into a
dictionary it received. Reassigning the local Python name `store` is fine: that is only naming
the newest version. The aliasing test passes because `p` and `q` are bound to the same value,
`("loc", 0)`, so writing through one changes what the other reads, with no mutation in sight.
:::
:::

:::exercise [hard] Call by need
Make the interpreter **lazy**: a closure's arguments are not evaluated at the call. Instead each
parameter is bound to a `Thunk` holding the argument expression and the caller's environment.
When a name is looked up and holds a thunk, **force** it: evaluate it the first time and remember
the value, so later uses do not evaluate it again. Primitive calls (Python functions) still
evaluate their arguments first.

```python starter
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

class Thunk:
    # your code here
    pass

def force(v):
    # your code here
    pass

def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return force(env[e])
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            if callable(f):
                return f(*[evaluate(a, env) for a in args])
            # your code here: bind each parameter to a Thunk
            pass
```

```python tests
COUNT = [0]
def work(x):
    COUNT[0] += 1
    return x
env = {"+": lambda a, b: a + b, "work": work}

COUNT[0] = 0
assert evaluate([["lambda", ["x"], ["+", "x", "x"]], ["work", 5]], env) == 10
assert COUNT[0] == 1, "a used argument is evaluated exactly once"

COUNT[0] = 0
assert evaluate([["lambda", ["x"], 7], ["work", 5]], env) == 7
assert COUNT[0] == 0, "an unused argument is never evaluated"

loop = ["lambda", [], ["loop"]]          # calling it would never finish
COUNT[0] = 0
prog = ["let", ["loop", loop], [["lambda", ["a", "b"], "a"], 1, ["loop"]]]
assert evaluate(prog, env) == 1, "the infinite computation is never started"
```

:::hint
A `Thunk` stores `expr`, `env`, a flag `done` and a `value`. `force(v)` returns `v` unchanged
unless it is a `Thunk`; for a thunk that is not done, it evaluates `expr` in the thunk's **own**
saved environment, stores the result and sets `done`. In the application case, build
`{**f.env, p: Thunk(a, env) ...}`: the argument must be evaluated later in the **caller's**
environment, not the callee's.
:::

:::solution
```python
class Closure:
    def __init__(self, params, body, env):
        self.params, self.body, self.env = params, body, env

class Thunk:
    def __init__(self, expr, env):
        self.expr, self.env = expr, env
        self.done, self.value = False, None

def force(v):
    if isinstance(v, Thunk):
        if not v.done:
            v.value = force(evaluate(v.expr, v.env))
            v.done = True
            v.env = None          # the environment is no longer needed
        return v.value
    return v

def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return force(env[e])
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: evaluate(rhs, env)})
        case ["lambda", params, body]:
            return Closure(params, body, env)
        case [fn, *args]:
            f = evaluate(fn, env)
            if callable(f):
                return f(*[evaluate(a, env) for a in args])
            thunks = {p: Thunk(a, env) for p, a in zip(f.params, args)}
            return evaluate(f.body, {**f.env, **thunks})
```
A thunk is a tiny closure with no parameters, plus a memo. Dropping the `done` check gives **call
by name**, which re-evaluates `(work 5)` at every use. Evaluating the thunk in its own saved
environment is essential: the argument's free names belong to the caller, and evaluating them in
the callee would be dynamic scope again. Setting `v.env = None` after forcing lets the garbage
collector reclaim the caller's environment, which matters in Haskell, where unevaluated thunks
holding on to large structures are the classic cause of **space leaks**. Note the mutation inside
`force`: laziness is implemented with state, even though the language it gives you looks pure.
:::
:::

:::exercise [hard] Mutable records and aliasing
Add mutable two-field records to the location-based interpreter: `(pair a b)` allocates **two**
consecutive locations and returns `("pair", loc)` where `loc` is the first; `(fst p)` and `(snd p)`
read them; `(set-fst! p v)` writes the first. Then the tests check that aliasing behaves as in
Python. Start from the given code.

```python starter
store = {}

def alloc(v):
    store[len(store)] = v
    return len(store) - 1

def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return store[env[e]]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: alloc(evaluate(rhs, env))})
        case ["begin", *es]:
            for sub in es:
                result = evaluate(sub, env)
            return result
        # add pair, fst, snd, set-fst! here
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
```

```python tests
p = ["let", ["p", ["pair", 1, 2]], ["+", ["fst", "p"], ["snd", "p"]]]
assert evaluate(p, {}) == 3
alias = ["let", ["p", ["pair", 1, 2]], ["let", ["q", "p"],
          ["begin", ["set-fst!", "q", 100], ["fst", "p"]]]]
assert evaluate(alias, {}) == 100, "q is an alias of p's record"
copy = ["let", ["p", ["pair", 1, 2]], ["let", ["q", ["pair", ["fst", "p"], ["snd", "p"]]],
         ["begin", ["set-fst!", "q", 100], ["fst", "p"]]]]
assert evaluate(copy, {}) == 1, "a fresh pair is a separate record"
nested = ["let", ["p", ["pair", ["pair", 5, 6], 0]], ["snd", ["fst", "p"]]]
assert evaluate(nested, {}) == 6
```

:::hint
For `pair`, evaluate both fields first, then call `alloc` twice; the two locations are
consecutive because `alloc` uses `len(store)`. `fst` reads `store[loc]` and `snd` reads
`store[loc + 1]`.
:::

:::solution
```python
store = {}

def alloc(v):
    store[len(store)] = v
    return len(store) - 1

def evaluate(e, env):
    match e:
        case int():
            return e
        case str():
            return store[env[e]]
        case ["let", [x, rhs], body]:
            return evaluate(body, {**env, x: alloc(evaluate(rhs, env))})
        case ["begin", *es]:
            for sub in es:
                result = evaluate(sub, env)
            return result
        case ["pair", a, b]:
            va, vb = evaluate(a, env), evaluate(b, env)
            loc = alloc(va)
            alloc(vb)
            return ("pair", loc)
        case ["fst", p]:
            return store[evaluate(p, env)[1]]
        case ["snd", p]:
            return store[evaluate(p, env)[1] + 1]
        case ["set-fst!", p, v]:
            loc = evaluate(p, env)[1]
            store[loc] = evaluate(v, env)
            return store[loc]
        case ["+", a, b]:
            return evaluate(a, env) + evaluate(b, env)
```
The value of a pair is a **reference** (the location of its first field), so `(let (q p) ...)`
copies the reference, not the record: two names, one record. Making a fresh pair from the fields
is a **shallow copy**, which is independent at the top level. This is precisely the model of
objects in Python, Java and JavaScript, and evaluating both fields before allocating keeps a
record's two cells next to each other, the way a C `struct` is laid out in memory.
:::
:::

:::summary
- **State** needs two maps: the **environment** maps names to **locations** (and still follows lexical scope), and the **store** maps locations to values (and is the only thing that changes).
- A **box** is a first-class location; making every variable a location gives assignment (`set!`). Closures capture locations, so they see later assignments.
- With side effects, **evaluation order** is part of the language's meaning; sequencing with `begin` makes it explicit.
- **Store-passing style** describes mutation with pure functions by threading the store through evaluation, which is what the `State` monad does.
- Parameter passing: **call by value** copies, **call by reference** aliases the caller's variable, **call by sharing** copies a reference to a shared object (Python, JavaScript, Java), **call by name** re-evaluates the argument at each use, and **call by need** evaluates it at most once (Haskell).
- **Aliasing** means two paths to one location; distinguish **identity** (`is`) from **equality** (`==`).
:::
