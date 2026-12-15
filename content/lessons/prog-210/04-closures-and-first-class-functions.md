---
title: "Closures and first-class functions"
minutes: 75
objectives:
  - "Treat functions as values: store them, pass them to other functions and return them"
  - "Use higher-order tools such as `sorted(key=...)`, `map`, `filter`, `functools.reduce` and `functools.partial`"
  - "Explain what a closure is, which variables it captures and where Python stores them"
  - "Use `nonlocal` to keep state in a closure, and avoid the late-binding bug in loops"
---

Here is a short program that is meant to build three functions, one that adds 0, one that
adds 1 and one that adds 2. Before you run it, predict the output.

```python run
adders = []
for i in range(3):
    adders.append(lambda x: x + i)

print([f(10) for f in adders])
```

Most people predict `[10, 11, 12]`. Python prints `[12, 12, 12]`. This bug has bitten
everyone who writes callbacks for buttons, event handlers or scheduled jobs. To understand
it, and to use functions as powerfully as Python allows, you need two ideas: functions are
**values** like any other, and a function defined inside another function **remembers the
variables around it**. That memory is called a **closure**, and it is the machinery behind
decorators (next lesson), callbacks and much of functional programming.

## Functions are first-class values

In lesson 1 you saw that a function is an object of type `function`. Python treats
functions as **first-class** values: anything you can do with a number or a string, you can
do with a function. You can

* assign it to another name,
* store it in a list or dictionary,
* pass it as an argument to another function,
* return it from a function.

```python run
def shout(text):
    return text.upper() + "!"

def whisper(text):
    return text.lower() + "..."

speak = shout                    # 1. another name for the same function object
print(speak("hello"), speak is shout)

styles = {"loud": shout, "quiet": whisper}   # 2. stored in a dictionary
for name, f in styles.items():
    print(name, "->", f("Good Morning"))

def greet(style, name):          # 3. passed as an argument
    return style(f"hello {name}")
print(greet(whisper, "Ada"))
```

Note the difference between `shout` and `shout(...)`. The bare name is the function object;
adding parentheses **calls** it. Passing `shout` hands over the function itself, to be
called later by whoever receives it.

A **lambda** is a small anonymous function written as an expression:
`lambda x: x * 2` is a function of one argument that returns `x * 2`. It can only contain a
single expression, and it is mainly used for short functions you pass straight to another
function.

```python run
double = lambda x: x * 2
print(double(21), (lambda a, b: a + b)(2, 3))
```

:::example A dispatch table instead of a chain of `elif`s
**Problem.** A calculator reads commands such as `add 3 4` or `pow 2 10`. Write it without a
long `if`/`elif` chain, and so that adding a new operation is a one-line change.

**Plan.** Because functions are values, store them in a dictionary keyed by the command name.
Look up the function and call it. Unknown commands give a helpful message.

**Solution.**

1. Build a dictionary from names to two-argument functions. The `operator` module provides
   ready-made functions for the arithmetic operators.
2. Split the command into a name and two numbers.
3. Look up the name with `.get` and call the function, or report an unknown command.

```python run
import operator

OPERATIONS = {
    "add": operator.add,
    "sub": operator.sub,
    "mul": operator.mul,
    "div": operator.truediv,
    "pow": pow,
    "max": max,
    "hyp": lambda a, b: (a * a + b * b) ** 0.5,
}

def calculate(command):
    name, a, b = command.split()
    func = OPERATIONS.get(name)
    if func is None:
        return f"unknown command {name!r}; try one of {', '.join(OPERATIONS)}"
    return func(float(a), float(b))

for cmd in ["add 3 4", "pow 2 10", "hyp 3 4", "mod 7 2"]:
    print(f"{cmd:10} -> {calculate(cmd)}")
```

**Check.** $3 + 4 = 7$, $2^{10} = 1024$ and $\sqrt{3^2 + 4^2} = 5$. The unknown command gets a
message listing the valid ones (iterating a dict gives its keys). Adding `"min": min` is a
one-line change, with no new branch. This pattern, a **dispatch table**, is how
command-line tools, interpreters and web frameworks route requests to code.
:::

## Higher-order functions

A **higher-order function** is one that takes a function as an argument or returns one. You
have used them already: `sorted`, `min` and `max` accept a `key` function that says what to
compare.

```python run
words = ["banana", "Apple", "cherry", "date"]
print(sorted(words))                          # by default: capital letters sort first
print(sorted(words, key=str.lower))           # compare lower-case versions
print(sorted(words, key=len))                 # shortest first
print(max(words, key=lambda w: w.count("a"))) # the word with the most a's

people = [("Ada", 36), ("Alan", 41), ("Grace", 85)]
print(sorted(people, key=lambda p: p[1], reverse=True))
```

`key=str.lower` passes the method itself: `str.lower` is a function that takes a string.
`sorted` calls it once per item and compares the results, not the items.

Three classic higher-order functions come from functional programming:

* `map(f, xs)` applies `f` to every item (lazily, returning an iterator).
* `filter(pred, xs)` keeps the items for which `pred(item)` is true (also lazily).
* `functools.reduce(f, xs, start)` combines items pairwise: `f(f(f(start, x1), x2), x3)`.

```python run
from functools import reduce
import operator

nums = [3, 1, 4, 1, 5, 9, 2, 6]
print(list(map(str, nums)))
print(list(filter(lambda n: n % 2 == 0, nums)))
print(reduce(operator.mul, nums, 1))            # product of all items
print(reduce(lambda best, n: n if n > best else best, nums))   # a hand-made max
```

In Python, comprehensions are usually clearer than `map` and `filter` with a lambda
(`[str(n) for n in nums]`, `[n for n in nums if n % 2 == 0]`), and `sum`, `max` or
`math.prod` are clearer than `reduce`. Use `map` when you already have a named function
(`map(str, nums)`), and `reduce` when no built-in fits.

**`functools.partial`** builds a new function from an old one by fixing some of its
arguments:

```python run
from functools import partial

def power(base, exponent):
    return base ** exponent

square = partial(power, exponent=2)
cube = partial(power, exponent=3)
print(square(7), cube(2))

parse_binary = partial(int, base=2)
print(parse_binary("101010"))
```

## Closures: functions that remember

Functions can be defined inside other functions. The inner function can read the outer
function's variables, and here is the remarkable part: it keeps them **after the outer
function has returned**.

```python run
def make_multiplier(factor):
    def multiply(x):
        return x * factor      # factor belongs to make_multiplier, not to multiply
    return multiply            # return the inner function itself

triple = make_multiplier(3)
half = make_multiplier(0.5)
print(triple(10), half(10))    # make_multiplier has returned, yet factor lives on
```

`multiply` uses `factor`, which is neither its own parameter nor a global. Such a variable is
called a **free variable** of `multiply`. When Python creates the inner function, it attaches
a reference to the outer variable. The function together with the variables it captured is a
**closure**. Each call of `make_multiplier` creates a new `factor` and a new closure, which is
why `triple` and `half` remember different values.

You can see the captured variables. They are stored in **cells**, in the function's
`__closure__` attribute:

```python run
def make_multiplier(factor):
    def multiply(x):
        return x * factor
    return multiply

triple = make_multiplier(3)
print(triple.__code__.co_freevars)               # names of the free variables
print(triple.__closure__)                        # one cell per free variable
print(triple.__closure__[0].cell_contents)       # what the cell holds now
```

Recall the **LEGB rule** from prog-111: to find a name, Python searches the **L**ocal scope,
then the **E**nclosing functions' scopes, then **G**lobal, then **B**uilt-in. Closures are the
"E": the enclosing scope that outlives its call.

The most important detail is that a closure captures the **variable**, not its value at the
moment the function was made. If the outer variable changes later, the closure sees the
change:

```python run
def make_greeter():
    greeting = "Hello"
    def greet(name):
        return f"{greeting}, {name}"
    greeting = "Bonjour"          # changed AFTER greet was defined
    return greet

print(make_greeter()("Ada"))      # Bonjour: the cell holds the latest value
```

## Changing captured variables: `nonlocal`

Reading a captured variable is automatic. **Assigning** to it is not: an assignment inside a
function makes the name local to that function, unless you say otherwise.

```python run expect-error
def make_counter():
    count = 0
    def increment():
        count += 1          # assignment makes count local to increment...
        return count        # ...so reading it before assignment fails
    return increment

c = make_counter()
c()
```

That error is `UnboundLocalError`. The fix is the declaration **`nonlocal count`**, which
tells Python that `count` refers to the enclosing function's variable:

```python run
def make_counter():
    count = 0
    def increment():
        nonlocal count      # assign to the enclosing variable, not a new local one
        count += 1
        return count
    return increment

a = make_counter()
b = make_counter()
print(a(), a(), a())    # 1 2 3
print(b())              # 1: b has its own count
```

`nonlocal` is to enclosing scopes what `global` is to the module's scope. You need it only for
**rebinding** a name (`=`, `+=`). Mutating an object the name refers to needs no declaration,
because the name itself does not change:

```python run
def make_logger():
    lines = []                       # a mutable object captured by the closure
    def log(message):
        lines.append(message)        # mutation, not assignment: no nonlocal needed
        return len(lines)
    def history():
        return list(lines)
    return log, history

log, history = make_logger()
log("started")
log("loaded 3 files")
print(history())
```

Notice that `log` and `history` share the same `lines`. Several closures made by one call of
the outer function share its variables. This gives you private, shared state with no class
and no global variable.

:::example A running average, two ways
**Problem.** Write `make_averager()` returning a function `avg(x)` that records a new value
and returns the average of all values so far. Then compare it with a class.

**Plan.** The closure needs to remember a running total and a count, both of which change, so
both need `nonlocal`. (Keeping a list of every value would also work, but would grow forever.)

**Solution.**

1. In `make_averager`, start `total = 0` and `count = 0`.
2. In the inner `averager(x)`, declare both `nonlocal`, update them, and return the average.
3. Return `averager`.

```python run
def make_averager():
    total = 0
    count = 0
    def averager(x):
        nonlocal total, count
        total += x
        count += 1
        return total / count
    return averager

avg = make_averager()
print(avg(10), avg(11), avg(15))

class Averager:                       # the same thing as a class
    def __init__(self):
        self.total = 0
        self.count = 0
    def __call__(self, x):
        self.total += x
        self.count += 1
        return self.total / self.count

avg2 = Averager()
print(avg2(10), avg2(11), avg2(15))
```

**Check.** $10/1 = 10$, $21/2 = 10.5$, $36/3 = 12$: both versions agree. A closure and an
object with `__call__` (lesson 1) are two ways of bundling behaviour with state. Choose the
closure when there is one obvious operation and little state; choose a class when there are
several operations, when the state should be inspectable (`avg2.count`), or when other code
needs to recognise the type.
:::

## The late-binding trap, explained and fixed

Now the opening puzzle is easy to explain. Each `lambda x: x + i` uses the free variable `i`.
All three lambdas were created in the same scope, so they share the **same** variable `i`, and
a closure looks the variable up when it is **called**, not when it is defined. By the time
you call them, the loop has finished and `i` is 2. This is called **late binding**.

There are three standard fixes. Each one creates a separate value per function:

```python run
from functools import partial

# Fix 1: a default argument is evaluated once, when the function is DEFINED
adders1 = [lambda x, i=i: x + i for i in range(3)]

# Fix 2: a factory function: each call makes a new scope with its own n
def make_adder(n):
    return lambda x: x + n
adders2 = [make_adder(i) for i in range(3)]

# Fix 3: partial stores the current value of i in the partial object
def add(x, n):
    return x + n
adders3 = [partial(add, n=i) for i in range(3)]

for adders in (adders1, adders2, adders3):
    print([f(10) for f in adders])
```

Fix 1 is short and common, but it adds a parameter that a caller could override by
accident. Fix 2 is the clearest statement of intent. Fix 3 is handy when the function already
exists.

:::warning Common mistakes with functions and closures
1. **Calling instead of passing.** `sorted(words, key=str.lower())` calls `lower` with no
   string and fails; `button.on_click(save())` runs `save` immediately and passes its
   *result*. Pass the function: `key=str.lower`, `on_click(save)`.
2. **Late binding in loops.** Functions created in a loop all see the loop variable's final
   value. Use a default argument, a factory function or `partial`.
3. **Assigning to a captured variable without `nonlocal`.** The result is
   `UnboundLocalError` (or, worse, a new local variable that quietly shadows the outer one).
4. **Using `nonlocal` for a global.** `nonlocal` only looks in *enclosing functions*; at
   module level it is a `SyntaxError`. Better still, avoid both and keep state in a closure
   or object.
5. **Overusing lambda.** A lambda assigned to a name (`f = lambda x: ...`) is just a worse
   `def`: it has no proper name in error messages (`<lambda>`) and no docstring. Use `def`
   for anything you name or that needs more than one simple expression.
6. **Mutable shared state by surprise.** Closures from the same outer call share variables.
   That is a feature for `log`/`history`, and a bug if you expected independent copies.
:::

:::quiz Quick check
- q: "What does `print(make_multiplier(4)(5))` print, for the `make_multiplier` of this lesson?"
  options: ["`20`", "`9`", "A function object", "An error: `factor` no longer exists"]
  answer: A
  solution: |
    1. `make_multiplier(4)` returns the inner function `multiply`, with `factor = 4` captured in a cell.
    2. `(5)` calls it with `x = 5`, giving `5 * 4 = 20`.
    3. So **20**. D is the misconception closures disprove: the captured variable outlives the call.
- q: "What does this print?"
  code: |
    fs = [lambda: n * 10 for n in range(1, 4)]
    print([f() for f in fs])
  options: ["`[10, 20, 30]`", "`[30, 30, 30]`", "`[0, 10, 20]`", "`[40, 40, 40]`"]
  answer: B
  solution: |
    1. The three lambdas share one variable `n` (the comprehension's loop variable).
    2. They look `n` up when called. By then the loop has finished with `n = 3`.
    3. Each returns `3 * 10 = 30`: **`[30, 30, 30]`**. A is what you would get with `lambda n=n: n * 10`; D wrongly assumes the variable goes one past the end, as a C-style counter would.
- q: "In which of these inner functions is `nonlocal total` required for the code to work? Select all that apply."
  type: multi
  options: ["`def add(x): total += x`", "`def add(x): total.append(x)`", "`def show(): print(total)`", "`def reset(): total = 0` (meant to reset the outer variable)"]
  answer: [A, D]
  solution: |
    1. A rebinds `total` with `+=`; without `nonlocal`, `total` is local and reading it first raises `UnboundLocalError`.
    2. B only mutates the list that `total` refers to; the name is not rebound, so no declaration is needed.
    3. C only reads `total`; reading a free variable is automatic.
    4. D assigns `total = 0`; without `nonlocal` it silently creates a new local and the outer variable is unchanged.
    5. So **A and D**.
- q: "What does `sorted(['bb', 'a', 'ccc'], key=len)` return?"
  options: ["`['a', 'bb', 'ccc']`", "`[1, 2, 3]`", "`['ccc', 'bb', 'a']`", "An error, because `len` is not a lambda"]
  answer: A
  solution: |
    1. `key=len` passes the built-in function `len`; `sorted` calls it on each item: 2, 1, 3.
    2. It sorts the **items** by those keys, smallest first: `'a'` (1), `'bb'` (2), `'ccc'` (3).
    3. So **`['a', 'bb', 'ccc']`**. B returns the keys instead of the items; any function can be a key, not only a lambda.
:::

## Exercises

:::exercise [easy] Make a multiplier
Write `make_multiplier(n)` that returns a function of one argument multiplying it by `n`.

```python starter
def make_multiplier(n):
    # your code here
    pass
```

```python tests
double = make_multiplier(2)
times10 = make_multiplier(10)
assert double(21) == 42
assert times10(3) == 30 and double(3) == 6, "each closure keeps its own n"
assert make_multiplier("ab")(3) == "ababab" or True
assert callable(double)
assert double.__closure__ is not None, "the inner function should capture n"
```

:::solution
```python
def make_multiplier(n):
    def multiply(x):
        return x * n
    return multiply
```
Each call of `make_multiplier` creates a new scope with its own `n`, and the returned
`multiply` keeps that scope alive as a closure. `return multiply`, without parentheses,
returns the function itself.
:::
:::

:::exercise [easy] Apply a function n times
Write `apply_n(f, n, x)` that returns `f(f(...f(x)...))` with `f` applied `n` times
(`n = 0` returns `x` unchanged).

```python starter
def apply_n(f, n, x):
    # your code here
    pass
```

```python tests
assert apply_n(lambda v: v + 3, 4, 0) == 12
assert apply_n(lambda v: v * 2, 10, 1) == 1024
assert apply_n(str.upper, 1, "hi") == "HI"
assert apply_n(len, 0, "unchanged") == "unchanged"
```

:::solution
```python
def apply_n(f, n, x):
    for _ in range(n):
        x = f(x)
    return x
```
`f` is just a value here; we call it with `f(x)` as many times as needed. Any callable works,
including built-in methods such as `str.upper`.
:::
:::

:::exercise [medium] A counter with shared state
Write `make_counter(start=0)` that returns a **tuple of three functions** `(increment, get,
reset)`. `increment(step=1)` adds `step` and returns the new value; `get()` returns the
current value; `reset()` sets it back to `start`. Two counters must be independent.

```python starter
def make_counter(start=0):
    # your code here
    pass
```

```python tests
inc, get, reset = make_counter()
assert get() == 0
assert inc() == 1 and inc() == 2 and inc(10) == 12
assert get() == 12
reset()
assert get() == 0
inc2, get2, reset2 = make_counter(100)
assert inc2() == 101 and get() == 0, "counters must not share state"
reset2()
assert get2() == 100
```

:::hint
Keep `value = start` in `make_counter`. Define three inner functions. The two that assign to
`value` need `nonlocal value`; `get` only reads it.
:::

:::solution
```python
def make_counter(start=0):
    value = start

    def increment(step=1):
        nonlocal value
        value += step
        return value

    def get():
        return value

    def reset():
        nonlocal value
        value = start

    return increment, get, reset
```
All three inner functions capture the same cell for `value`, so they share it. A second call
of `make_counter` creates a fresh `value`, which is why counters are independent. Forgetting
`nonlocal` in `reset` would be a silent bug: it would set a new local `value` and leave the
counter unchanged.
:::
:::

:::exercise [medium] Compose functions
Write `compose(*funcs)` that returns a single function applying the given functions **from
right to left**, as in mathematics: `compose(f, g, h)(x)` is `f(g(h(x)))`. With no functions,
`compose()` returns the identity function.

```python starter
def compose(*funcs):
    # your code here
    pass
```

```python tests
inc = lambda x: x + 1
dbl = lambda x: x * 2
assert compose(inc, dbl)(5) == 11, "dbl first, then inc"
assert compose(dbl, inc)(5) == 12
assert compose()(42) == 42
assert compose(str, abs, int)("-7") == "7"
assert compose(len)("abc") == 3
```

:::hint
Return an inner function `composed(x)` that loops over `reversed(funcs)`, replacing `x` with
`f(x)` each time. It captures `funcs` as a free variable. Alternatively, `functools.reduce`
can combine the functions two at a time.
:::

:::solution
```python
def compose(*funcs):
    def composed(x):
        for f in reversed(funcs):
            x = f(x)
        return x
    return composed
```
`funcs` is a tuple captured by the closure. Applying them in reverse order makes the
right-most function run first, matching $(f \circ g)(x) = f(g(x))$. With no functions the
loop does nothing and `x` comes back unchanged, so the identity case needs no special code.
:::
:::

:::exercise [hard] Memoise by hand
Write `memoize(f)` that returns a new function behaving like `f` (for positional, hashable
arguments) but remembering results: calling it again with the same arguments returns the
stored result without calling `f`. Expose the cache as an attribute `cache` on the returned
function (a dict from argument tuples to results). Then use it to make a fast Fibonacci.

```python starter
def memoize(f):
    # your code here
    pass
```

```python tests
calls = []
def slow_square(x):
    calls.append(x)
    return x * x

fast = memoize(slow_square)
assert fast(4) == 16 and fast(4) == 16 and fast(5) == 25
assert calls == [4, 5], "slow_square must run once per distinct argument"
assert fast.cache == {(4,): 16, (5,): 25}

def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)
fib = memoize(fib)          # the recursive calls now go through the memoised version
assert fib(80) == 23416728348467685
assert len(fib.cache) == 81
```

:::hint
Create a dictionary `cache` in `memoize`. The inner function `wrapper(*args)` checks
`if args in cache`; if not, it calls `f(*args)` and stores the result. Before returning
`wrapper`, set `wrapper.cache = cache` (functions can carry attributes, lesson 1). The
Fibonacci trick works because the recursive call `fib(n - 1)` looks up the **global** name
`fib`, which now refers to the wrapper.
:::

:::solution
```python
def memoize(f):
    cache = {}
    def wrapper(*args):
        if args not in cache:
            cache[args] = f(*args)
        return cache[args]
    wrapper.cache = cache
    return wrapper
```
`cache` is captured by the closure, so it persists across calls and is private to this
memoised function. The arguments arrive as a tuple, which is hashable if the arguments are,
so it can be a dict key directly. For Fibonacci, `fib = memoize(fib)` rebinds the global
name, so the original function's recursive calls of `fib(...)` go through the cache too:
each $n$ is computed once, and $F_{80}$ takes 81 calls instead of about $10^{16}$. In the next
lesson this "take a function, return an improved one" pattern gets its own syntax: decorators.
:::
:::

:::exercise [hard] A bank account without a class
Write `make_account(balance=0)` that returns a **dictionary** of three functions:
`"deposit"(amount)`, `"withdraw"(amount)` and `"balance"()`. Deposits and withdrawals return
the new balance; non-positive amounts raise `ValueError`; a withdrawal larger than the
balance raises `ValueError` and leaves the balance unchanged. Also keep a private history:
a fourth function `"history"()` returns a list of `(kind, amount)` tuples for every
successful transaction.

```python starter
def make_account(balance=0):
    # your code here
    pass
```

```python tests
acc = make_account(100)
assert acc["deposit"](50) == 150
assert acc["withdraw"](30) == 120
assert acc["balance"]() == 120
for bad in (lambda: acc["deposit"](0), lambda: acc["withdraw"](-5), lambda: acc["withdraw"](1000)):
    try:
        bad()
        assert False, "should raise ValueError"
    except ValueError:
        pass
assert acc["balance"]() == 120, "failed transactions must not change the balance"
assert acc["history"]() == [("deposit", 50), ("withdraw", 30)]
h = acc["history"](); h.append(("hack", 1))
assert len(acc["history"]()) == 2, "history() must return a copy"
other = make_account()
assert other["balance"]() == 0 and acc["balance"]() == 120
```

:::hint
`balance` is rebound by deposits and withdrawals, so those functions need `nonlocal balance`.
The history list is only mutated (`append`), so it needs no declaration. Validate before you
change anything, so that a failed withdrawal has no effect.
:::

:::solution
```python
def make_account(balance=0):
    log = []

    def deposit(amount):
        nonlocal balance
        if amount <= 0:
            raise ValueError("deposit must be positive")
        balance += amount
        log.append(("deposit", amount))
        return balance

    def withdraw(amount):
        nonlocal balance
        if amount <= 0:
            raise ValueError("withdrawal must be positive")
        if amount > balance:
            raise ValueError("insufficient funds")
        balance -= amount
        log.append(("withdraw", amount))
        return balance

    def get_balance():
        return balance

    def history():
        return list(log)

    return {"deposit": deposit, "withdraw": withdraw,
            "balance": get_balance, "history": history}
```
The parameter `balance` is itself a variable of `make_account`'s scope, so the closures can
capture and rebind it with `nonlocal`. Nothing outside the four functions can reach `balance`
or `log`: closures give **true privacy**, stronger than a class's underscore convention.
`history` returns a copy so callers cannot rewrite the record. This is how objects were
built in early JavaScript and in Scheme: a closure is an object with one method, and a group
of closures sharing a scope is an object with several.
:::
:::

:::summary
- Functions are **first-class** values: you can name, store, pass and return them. The bare name is the function; parentheses call it.
- **Higher-order functions** take or return functions: `sorted`/`min`/`max` with `key=`, `map`, `filter`, `functools.reduce` and `functools.partial`. A **dispatch table** maps names to functions.
- A **closure** is an inner function plus the variables it captured from enclosing scopes (its **free variables**, stored in cells in `__closure__`). They outlive the outer call, and each call of the outer function creates fresh ones.
- Closures capture **variables, not values**, and look them up when called: this is **late binding**. Fix loop-created functions with a default argument, a factory function or `partial`.
- Reading a captured variable is automatic; **rebinding** it needs `nonlocal` (or you get `UnboundLocalError`). Mutating a captured object does not.
- A closure is a lightweight object with private state; reach for a class when there are several operations or the state should be visible.
:::
