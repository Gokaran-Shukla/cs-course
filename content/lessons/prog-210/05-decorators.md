---
title: "Decorators"
minutes: 80
objectives:
  - "Explain that `@decorator` above a `def` means `f = decorator(f)`, and say when the decorator's code runs"
  - "Write decorators that wrap any function with `*args, **kwargs` and keep its name and docstring with `functools.wraps`"
  - "Write decorators that take arguments, keep state, or register functions, and predict the order of stacked decorators"
  - "Use the standard library's decorators: `functools.cache` and `lru_cache`, `property`, `classmethod`, `staticmethod` and `dataclass`"
---

Here is the textbook recursive Fibonacci function, with a counter that records how many times
it is called while working out the 25th Fibonacci number. Run it.

```python run
calls = 0

def fib(n):
    global calls
    calls += 1
    return n if n < 2 else fib(n - 1) + fib(n - 2)

print(fib(25), "after", calls, "calls")
```

A quarter of a million calls to compute one number, because the same small cases are
recomputed again and again. Now add **one line** above the function and run it again:

```python run
from functools import cache

calls = 0

@cache
def fib(n):
    global calls
    calls += 1
    return n if n < 2 else fib(n - 1) + fib(n - 2)

print(fib(25), "after", calls, "calls")
print(fib(100))      # instant; the naive version would need about 10^21 calls, millions of years
```

Twenty-six calls instead of 242,785, and we did not touch the body of `fib`. The line
`@cache` is a **decorator**: a function that takes your function and hands back an improved
one. Logging, timing, retrying, caching, checking permissions, registering web routes and
command-line commands: whenever the same extra behaviour belongs around many functions,
a decorator adds it in one line. In this lesson you will see that there is no magic in them
at all: a decorator is a closure (lesson 4) applied with a little syntax.

## `@` is shorthand for reassignment

A **decorator** is any callable that takes a function and returns something to use in its
place. The `@` syntax

```python
@decorator
def f(x):
    ...
```

means exactly the same as

```python
def f(x):
    ...
f = decorator(f)
```

Python defines `f`, passes the function object to `decorator`, and binds the name `f` to
whatever comes back. That is the whole rule. It follows that a decorator runs **once, when
the `def` statement runs** (at **decoration time**, usually when the module is imported),
not each time `f` is called. Watch the order of the printed lines:

```python run
def announce(func):
    print(f"decorating {func.__name__}")
    return func                       # hand back the very same function

print("before the def")

@announce
def greet(name):
    print(f"hello, {name}")

print("after the def")
greet("Ada")
greet("Grace")
```

`decorating greet` appears once, between the two other lines, and never again. `announce`
returns `func` unchanged, so calling `greet` afterwards is an ordinary call.

A decorator that returns the function unchanged is still useful: it can **record** the
function somewhere. This is a **registration decorator**, and it is how web frameworks
connect URLs to handler functions and how test runners find tests. It is also the neatest
way to fill the dispatch table you built by hand in lesson 4:

```python run
COMMANDS = {}

def command(func):
    COMMANDS[func.__name__] = func    # register it under its own name
    return func

@command
def add(a, b):
    return a + b

@command
def mul(a, b):
    return a * b

print(sorted(COMMANDS))
for line in ["add 2 3", "mul 4 5"]:
    name, *args = line.split()
    print(line, "->", COMMANDS[name](*map(int, args)))
```

Each new command is now a single decorated function. Nothing else in the program changes.

## Wrapping a function

Most decorators do not return the original function. They return a new function, the
**wrapper**, that calls the original and does something before or after. The wrapper is an
inner function, so it is a closure that captures `func`:

```python run
def trace(func):
    def wrapper(*args, **kwargs):
        print(f"-> {func.__name__}{args}")
        result = func(*args, **kwargs)     # call the original and keep its result
        print(f"<- {func.__name__} returned {result!r}")
        return result                      # pass the result back to the caller
    return wrapper

@trace
def area(width, height):
    return width * height

total = area(3, 4) + area(2, 5)
print("total:", total)
```

Every wrapping decorator has this shape. Learn it by heart:

```text
def decorator(func):                 # runs once, at decoration time
    def wrapper(*args, **kwargs):    # runs on every call, instead of func
        ... before ...
        result = func(*args, **kwargs)
        ... after ...
        return result
    return wrapper                   # the name now refers to wrapper
```

Three details matter:

1. **`*args, **kwargs`** (prog-111) collects whatever positional and keyword arguments the
   caller passed, and `func(*args, **kwargs)` passes them on unchanged. That is what lets one
   decorator wrap functions of any signature.
2. **`return result`**. Forget it and every decorated function returns `None`.
3. **`return wrapper`**, without parentheses. You return the function, not the result of
   calling it.

After decoration the name `area` refers to `wrapper`. The original function still exists,
captured in the wrapper's closure: you can see it with `area.__closure__`, as in lesson 4.

:::example Timing any function
**Problem.** You want to know how long some functions take, without editing their bodies and
without changing what they return.

**Plan.** Read a clock before and after the call inside a wrapper. `time.perf_counter()` is
the right clock for measuring intervals: it is high resolution and never jumps backwards.
Store the last timing on the wrapper as an attribute, so a program can read it as well as see
it printed.

**Solution.**

1. Write the standard wrapper shape.
2. Read `perf_counter()` before the call and again in a `finally` block, so a call that
   raises an exception is timed too.
3. Save the elapsed time in `wrapper.last_seconds` and print it.

```python run
import time

def timed(func):
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            wrapper.last_seconds = time.perf_counter() - start
            print(f"{func.__name__} took {wrapper.last_seconds * 1000:.2f} ms")
    wrapper.last_seconds = None
    return wrapper

@timed
def total_of_squares(n):
    return sum(i * i for i in range(n))

print(total_of_squares(200_000))
print(total_of_squares(10))
print("last call:", total_of_squares.last_seconds, "seconds")
```

**Check.** Both calls print their result *and* a timing, and the 200,000-item call takes far
longer than the 10-item one. `return func(...)` inside `try` still returns the value: the
`finally` block runs on the way out without changing it. Functions are objects (lesson 1), so
we can hang attributes such as `last_seconds` on them.
:::

## Keeping the function's identity: `functools.wraps`

Our decorators have a flaw. Ask the decorated function its name:

```python run
def trace(func):
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    return wrapper

@trace
def area(width, height):
    """Return the area of a rectangle."""
    return width * height

print(area.__name__)    # wrapper, not area
print(area.__doc__)     # None: the docstring is gone
```

The name `area` now refers to `wrapper`, so its **metadata** (the attributes that describe it:
`__name__`, `__doc__`, `__module__`, `__qualname__`) is the wrapper's. Error messages,
`help(area)`, debuggers, test reports and documentation generators all show the wrong thing.

The fix is one more decorator, **`functools.wraps`**, applied to the wrapper. It copies the
original's metadata onto the wrapper and adds an attribute `__wrapped__` that points at the
original function:

```python run
from functools import wraps

def trace(func):
    @wraps(func)                       # copy func's name, docstring etc. onto wrapper
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    return wrapper

@trace
def area(width, height):
    """Return the area of a rectangle."""
    return width * height

print(area.__name__, "|", area.__doc__)
print(area.__wrapped__(3, 4))          # the undecorated original, handy in tests
```

Notice that `@wraps(func)` is a decorator that *takes an argument*. You will write one of
those yourself in the next section. From now on, **every** wrapper you write gets `@wraps`.

## Decorators with arguments

Sometimes the extra behaviour needs settings: retry *3* times, cache at most *128* results,
repeat *n* times. You write `@repeat(3)`. Apply the reassignment rule carefully: Python first
evaluates the expression after `@`, which is the call `repeat(3)`, and then uses **its result**
as the decorator. So `repeat` is not itself a decorator. It is a **decorator factory**: a
function that returns a decorator.

```python
@repeat(3)
def f(): ...
```

means

```python
decorator = repeat(3)
f = decorator(f)
```

That gives three nested functions, each a closure over the one outside it:

```python run
from functools import wraps

def repeat(times):                     # level 1: takes the settings
    def decorator(func):               # level 2: takes the function
        @wraps(func)
        def wrapper(*args, **kwargs):  # level 3: takes the call's arguments
            return [func(*args, **kwargs) for _ in range(times)]
        return wrapper
    return decorator

@repeat(3)
def roll(sides=6):
    import random
    return random.randint(1, sides)

print(roll())          # a list of three rolls
print(roll(sides=20))
print(roll.__name__)
```

The innermost function can use all three levels' variables: `times`, `func`, and the call's
`args` and `kwargs`.

:::example A retry decorator for a flaky service
**Problem.** A function that talks to a network service sometimes fails with a
`ConnectionError` and works if you simply try again. Write a decorator `@retry(times=3)` that
retries up to `times` attempts in total, only for the exceptions you name, and re-raises the
last error if every attempt fails. Real code would wait between attempts; we will record the
waits instead of sleeping so the example runs instantly.

**Plan.** A decorator factory with settings `times`, `exceptions` and a base `delay`. The
wrapper loops over the attempt numbers, returns as soon as a call succeeds, and catches only the
listed exception types. Waiting twice as long after each failure is called **exponential
backoff**; it stops a crowd of clients from hammering a struggling server.

**Solution.**

1. Level 1 takes the settings and returns `decorator`.
2. Level 2 takes `func` and returns `wrapper`, with `@wraps`.
3. Level 3 tries `func` up to `times` times; on a listed exception it records the wait
   `delay * 2 ** (attempt - 1)` and tries again; after the last attempt it re-raises.

```python run
from functools import wraps

waits = []                                     # stands in for time.sleep

def retry(times=3, exceptions=(Exception,), delay=0.1):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as error:
                    if attempt == times:
                        raise                  # out of attempts: let the caller see it
                    wait = delay * 2 ** (attempt - 1)
                    waits.append(wait)         # real code: time.sleep(wait)
                    print(f"attempt {attempt} failed ({error}); retrying in {wait}s")
        return wrapper
    return decorator

failures_left = 2

@retry(times=4, exceptions=(ConnectionError,))
def fetch_price(item):
    global failures_left
    if failures_left > 0:
        failures_left -= 1
        raise ConnectionError("server busy")
    return {"tea": 4.5}[item]

print("price:", fetch_price("tea"))
print("waits:", waits)

try:
    fetch_price("coffee")                     # KeyError is not retried
except KeyError as e:
    print("not retried:", repr(e))
```

**Check.** The first two calls fail, with waits of 0.1 s and 0.2 s, and the third succeeds, so
`fetch_price("tea")` returns 4.5. A `KeyError` is a bug, not a temporary network fault, and
it is not in `exceptions`, so it goes straight to the caller without any retry. Retrying
**every** exception would turn bugs into slow bugs: always list the ones that are worth
retrying.
:::

### Stacking decorators

You can apply several decorators to one function. They are applied **from the bottom up**
(the one nearest the `def` first), so the top one ends up outermost and runs first on each
call:

```python run
from functools import wraps

def tag(name):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            return f"<{name}>{func(*args, **kwargs)}</{name}>"
        return wrapper
    return decorator

@tag("b")
@tag("i")
def hello(who):
    return f"hello {who}"

print(hello("Ada"))     # same as tag("b")(tag("i")(hello))
```

The output is `<b><i>hello Ada</i></b>`: `tag("i")` wrapped `hello` first, then `tag("b")`
wrapped the result. With a timing decorator and a cache, the order decides whether you time
cache lookups or real computations.

## Decorators with state, and the standard library's cache

A wrapper is a closure, so it can keep state between calls, exactly like the counters in
lesson 4. Here is a hand-made cache. It stores results in a dictionary keyed by the arguments
(a technique called **memoisation**):

```python run
from functools import wraps

def memoise(func):
    results = {}                         # captured by wrapper, survives between calls
    @wraps(func)
    def wrapper(*args):
        if args not in results:
            results[args] = func(*args)
        return results[args]
    wrapper.results = results            # expose it, for inspection
    return wrapper

@memoise
def slow_square(n):
    print(f"  computing {n}^2")
    return n * n

print(slow_square(4), slow_square(4), slow_square(5))
print(slow_square.results)
```

Two things make this work. The arguments tuple `args` is the dictionary key, so the arguments
must be **hashable** (lesson 1): `slow_square([1, 2])` would raise `TypeError`. And because
`fib` calls itself **through its name**, and that name now refers to the wrapper, every
recursive call goes through the cache too. That is why the hook's `fib(25)` needed only 26
calls.

You rarely need to write this yourself. The `functools` module provides:

| Decorator | What it does |
|---|---|
| `@cache` | remembers every result, forever (unbounded) |
| `@lru_cache(maxsize=128)` | remembers the 128 most recently used results, discarding the **least recently used** when full |
| `.cache_info()` | hits, misses and current size, on either |
| `.cache_clear()` | forgets everything |

```python run
from functools import lru_cache

@lru_cache(maxsize=2)
def square(n):
    return n * n

for n in [1, 2, 1, 3, 2, 1]:
    square(n)
print(square.cache_info())
```

Trace it: 1 miss, 2 miss, 1 hit, 3 miss (evicting 2, the least recently used), 2 miss
(evicting 1), 1 miss. That is 1 hit and 5 misses, with 2 items stored.

Caching is only correct for **pure** functions: the same arguments must always give the same
result, and the function must have no side effects that matter. Caching `random_quote()` or
`read_sensor()` would freeze their first answer forever.

A decorator can also be a **class**. In lesson 1 you wrote `CallCounter`, whose instances wrap
a function and have a `__call__` method. Since `@CallCounter` means
`f = CallCounter(f)`, that class already *is* a decorator:

```python run
import functools

class CallCounter:
    def __init__(self, func):
        functools.update_wrapper(self, func)   # what @wraps does, for an object
        self.func = func
        self.count = 0

    def __call__(self, *args, **kwargs):
        self.count += 1
        return self.func(*args, **kwargs)

@CallCounter
def hello(name):
    """Say hello."""
    return f"hello {name}"

hello("Ada"); hello("Alan")
print(hello.count, hello.__name__, hello.__doc__)
```

Use a class when the state is rich or needs methods (`reset()`, `report()`); a closure with an
attribute or two is enough otherwise. One caution: a class instance does not become a bound
method when stored on a class, so class-based decorators do not work on methods without extra
work (a `__get__` method; see the descriptors aside in lesson 1). Function decorators do.

## Decorators you already use: `property`, `classmethod`, `staticmethod`, `dataclass`

The built-in decorators for classes are decorators in exactly the sense above. They take a
function and return an object, which happens to be a **descriptor** that changes how the
attribute behaves when looked up on a class (lesson 1's aside).

**`@property`** turns a method into an attribute that is computed when read. Adding
`@name.setter` lets you check values when they are assigned. Callers write
`t.celsius = 25`, never `t.set_celsius(25)`, and you can add the checks later without
changing a single caller:

```python run
class Temperature:
    def __init__(self, celsius):
        self.celsius = celsius            # goes through the setter below

    @property
    def celsius(self):
        return self._celsius

    @celsius.setter
    def celsius(self, value):
        if value < -273.15:
            raise ValueError(f"{value} °C is below absolute zero")
        self._celsius = value

    @property
    def fahrenheit(self):                 # read-only: there is no setter
        return self._celsius * 9 / 5 + 32

t = Temperature(25)
print(t.celsius, t.fahrenheit)
t.celsius = 100
print(t.fahrenheit)
try:
    t.celsius = -300
except ValueError as e:
    print("rejected:", e)
try:
    t.fahrenheit = 0
except AttributeError as e:
    print("rejected:", e)
```

**`@classmethod`** makes a method receive the **class** as its first argument (by convention
`cls`) instead of an instance. Its main use is an **alternative constructor**, a second way to
build objects. **`@staticmethod`** receives neither; it is an ordinary function kept in the
class's namespace because it belongs there logically.

```python run
class Date:
    def __init__(self, year, month, day):
        self.year, self.month, self.day = year, month, day

    @classmethod
    def from_iso(cls, text):              # "2026-12-15" -> Date(2026, 12, 15)
        return cls(*map(int, text.split("-")))

    @staticmethod
    def is_leap(year):
        return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)

    def __repr__(self):
        return f"{type(self).__name__}({self.year}, {self.month}, {self.day})"

class Holiday(Date):
    pass

print(Date.from_iso("2026-12-15"))
print(Holiday.from_iso("2027-01-01"))     # cls is Holiday, so we get a Holiday
print(Date.is_leap(2024), Date.is_leap(1900), Date.is_leap(2000))
```

Because `from_iso` calls `cls(...)` rather than `Date(...)`, it builds the right type for
subclasses too.

Decorators can be applied to **classes** as well: `@decorator` above `class C:` means
`C = decorator(C)`. The best-known class decorator is **`@dataclass`** from the
`dataclasses` module. It reads the class's annotated attributes and writes `__init__`,
`__repr__` and `__eq__` for you (and with `order=True`, comparisons; with `frozen=True`, an
immutable, hashable class):

```python run
from dataclasses import dataclass

@dataclass(frozen=True)
class Point:
    x: float
    y: float = 0.0

    def distance_to_origin(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5

p = Point(3, 4)
print(p, p == Point(3.0, 4.0), p.distance_to_origin())
print({p: "a dictionary key"})            # frozen, so hashable
try:
    p.x = 10
except Exception as e:
    print(type(e).__name__, e)
```

The `x: float` lines are **type hints**, the subject of lesson 7. `@dataclass` is one of the
few places where hints change what a program does at run time.

:::warning Common mistakes with decorators
1. **Calling instead of returning.** `return wrapper()` calls the wrapper once, at decoration
   time, and binds the function's name to its *result*. Return `wrapper`, without parentheses.
2. **Losing the result.** A wrapper that calls `func(*args, **kwargs)` without `return` makes
   every decorated function return `None`. Watch for it whenever a decorated function
   suddenly "returns nothing".
3. **Forgetting `@wraps(func)`.** Everything still runs, but names, docstrings and
   `__wrapped__` are lost, and test reports and tracebacks name `wrapper`.
4. **Mixing up factories and decorators.** `@repeat` (no parentheses) passes your *function*
   to `repeat` as `times`; the "decorated" function is then a `decorator` that expects a
   function. `@cache` takes no arguments; `@lru_cache(maxsize=128)` does (modern Python also
   accepts a bare `@lru_cache`). If decorating seems to "eat" your function, check the
   parentheses.
5. **Doing work at decoration time by accident.** Code in the decorator body but outside the
   wrapper runs once, at import. That is right for registration and wrong for timing.
6. **Caching impure functions or unhashable arguments.** A cache freezes the first answer of
   a function that reads the clock, a file or random numbers, and `@cache` on a function
   called with a list raises `TypeError: unhashable type: 'list'`. On methods, `@cache` also
   keeps every `self` alive for as long as the cache lives.
7. **Stacking in the wrong order.** The decorator nearest the `def` is applied first and is
   innermost. Read a stack bottom-up to see what it builds.
:::

:::quiz Quick check
- q: "What does this program print?"
  code: |
    def deco(func):
        print("A")
        def wrapper():
            print("B")
            return func()
        return wrapper

    @deco
    def f():
        print("C")

    f()
    f()
  options: ["`A B C B C`", "`B A C B A C`", "`A B C A B C`", "`C A B C A B`"]
  answer: A
  solution: |
    1. `@deco` runs `f = deco(f)` once, when the `def` runs: `deco` prints **A** and returns `wrapper`.
    2. The first `f()` calls `wrapper`, which prints **B** and then calls the original, which prints **C**.
    3. The second call prints **B** and **C** again; `deco` does not run again.
    4. So `A B C B C` (one per line), option **A**. C wrongly re-runs the decorator on every call; B and D have the order inside a call wrong.
- q: "A decorator is written as `@retry(times=3)`. What is `retry`?"
  options: ["A decorator that takes the function and `times` together", "A decorator factory: `retry(times=3)` returns the decorator that then receives the function", "A class that must define `__call__`", "A generator"]
  answer: B
  solution: |
    1. Python evaluates the expression after `@` first: `retry(times=3)`.
    2. Its result is then called with the function: `f = retry(times=3)(f)`.
    3. So `retry` is a **factory** returning a decorator: **B**. A is wrong because the function arrives in a second, separate call; C and D describe possible implementations, not what the syntax requires.
- q: "Which statements about `functools.wraps` are true? Select all that apply."
  type: multi
  options: ["It copies the original function's `__name__` and `__doc__` onto the wrapper", "It adds a `__wrapped__` attribute pointing at the original function", "Without it, the decorated function no longer works", "It is itself used as a decorator with an argument: `@wraps(func)`"]
  answer: [A, B, D]
  solution: |
    1. A is true: that is its purpose, so the wrapper looks like the original to tools and readers.
    2. B is true: `__wrapped__` lets tests and tools reach the undecorated function.
    3. C is false: without `@wraps` the code still runs correctly; only the metadata is wrong.
    4. D is true: `wraps(func)` returns a decorator that is then applied to `wrapper`.
    5. So **A, B and D**.
- q: "What does this print?"
  code: |
    def plus1(f):
        return lambda x: f(x) + 1
    def times2(f):
        return lambda x: f(x) * 2

    @plus1
    @times2
    def ident(x):
        return x

    print(ident(5))
  options: ["`11`", "`12`", "`10`", "`6`"]
  answer: A
  solution: |
    1. Decorators apply bottom-up: `ident = plus1(times2(ident))`.
    2. Calling it with 5: the outer `plus1` wrapper calls the `times2` wrapper, which calls `ident(5) = 5` and doubles it to 10.
    3. `plus1` then adds 1: **11**, option A. B (12) is `(5 + 1) * 2`, the order you get if you apply the decorators top-down.
:::

## Exercises

:::exercise [easy] Shout the result
Write a decorator `shout` for functions that return strings: the decorated function returns
the original result in upper case with `"!"` added. Use `functools.wraps`.

```python starter
from functools import wraps

def shout(func):
    # your code here
    pass
```

```python tests
@shout
def greet(name, punctuation=""):
    """Greet someone."""
    return f"hello {name}{punctuation}"

assert greet("ada") == "HELLO ADA!", greet("ada")
assert greet("ada", punctuation="?") == "HELLO ADA?!", "keyword arguments must be passed on"
assert greet.__name__ == "greet", "use @wraps(func) on the wrapper"
assert greet.__doc__ == "Greet someone."
```

:::solution
```python
from functools import wraps

def shout(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs).upper() + "!"
    return wrapper
```
The wrapper calls the original with exactly the arguments it received, transforms the result
and returns it. `@wraps(func)` keeps the name and docstring. This is the plain "after"
variety of the standard wrapper shape.
:::
:::

:::exercise [easy] Count the calls
Write a decorator `count_calls` that adds an attribute `calls` to the decorated function,
starting at 0 and increased by one on every call.

```python starter
from functools import wraps

def count_calls(func):
    # your code here
    pass
```

```python tests
@count_calls
def square(x):
    return x * x

@count_calls
def cube(x):
    return x ** 3

assert square.calls == 0
assert square(3) == 9 and square(4) == 16
assert square.calls == 2, f"expected 2 calls, got {square.calls}"
assert cube.calls == 0, "each decorated function needs its own counter"
cube(2)
assert cube.calls == 1 and square.calls == 2
assert square.__name__ == "square"
```

:::hint
Functions are objects, so you can set `wrapper.calls = 0` after defining the wrapper, and
increase `wrapper.calls` inside it. Inside the wrapper, the name `wrapper` refers to the
function itself (it is a free variable from the decorator's scope).
:::

:::solution
```python
from functools import wraps

def count_calls(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        wrapper.calls += 1
        return func(*args, **kwargs)
    wrapper.calls = 0
    return wrapper
```
Each call of `count_calls` creates a new `wrapper` with its own `calls` attribute, so
`square` and `cube` count separately. Using an attribute (instead of a `nonlocal` counter)
makes the count readable from outside. Note that `wrapper.calls += 1` mutates the function
object; it does not rebind the name `wrapper`, so no `nonlocal` is needed.
:::
:::

:::exercise [medium] Clamp the result
Write a decorator factory `clamp(low, high)` whose decorator makes a numeric function's result
stay within `[low, high]`: results below `low` become `low`, above `high` become `high`.
Raise `ValueError` at **decoration time** if `low > high`.

```python starter
from functools import wraps

def clamp(low, high):
    # your code here
    pass
```

```python tests
@clamp(0, 100)
def percent(part, whole):
    return 100 * part / whole

assert percent(1, 4) == 25
assert percent(5, 4) == 100, "results above high are clamped"
assert percent(-1, 4) == 0, "results below low are clamped"
assert percent.__name__ == "percent"

try:
    @clamp(10, 1)
    def bad(x):
        return x
except ValueError:
    pass
else:
    assert False, "clamp(10, 1) must raise ValueError when it is applied"
```

:::hint
Three levels: `clamp(low, high)` returns `decorator(func)`, which returns `wrapper(*args, **kwargs)`.
Where you check `low > high` decides *when* the error appears. Checking in `clamp` itself
(level 1) raises as soon as `@clamp(10, 1)` is evaluated. `max(low, min(high, value))` clamps
a value.
:::

:::solution
```python
from functools import wraps

def clamp(low, high):
    if low > high:
        raise ValueError(f"low ({low}) must not exceed high ({high})")

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            return max(low, min(high, func(*args, **kwargs)))
        return wrapper
    return decorator
```
The check sits in the factory, so a bad setting fails when the module is loaded, not later
when the function is first called in production. Failing early is a general principle: the
sooner an error appears, the closer it is to its cause. The wrapper captures `low` and
`high` from level 1 and `func` from level 2.
:::
:::

:::exercise [medium] A memoiser with statistics
Write a decorator `memoise` for functions with hashable positional arguments. It caches
results in a dictionary and gives the decorated function two attributes, `hits` and
`misses`, counting calls answered from the cache and calls that ran the function. Recursive
calls must go through the cache too.

```python starter
from functools import wraps

def memoise(func):
    # your code here
    pass
```

```python tests
@memoise
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)

assert fib(30) == 832040
assert fib.misses == 31, f"each of fib(0..30) should be computed once, got {fib.misses}"
assert fib.hits == 28, f"expected 28 hits, got {fib.hits}"
fib(30)
assert fib.hits == 29 and fib.misses == 31

@memoise
def add(a, b):
    return a + b
assert add(1, 2) == 3 and add(1, 2) == 3 and add(2, 1) == 3
assert (add.hits, add.misses) == (1, 2), "(1, 2) and (2, 1) are different keys"
assert fib.__name__ == "fib"
```

:::hint
Keep a dictionary in the decorator's scope and use `args` (a tuple) as the key. Count with
attributes on the wrapper, as in the previous exercise. For `fib(30)`, every value from 0 to
30 is computed exactly once (31 misses); work out the hits by counting the calls `fib(n)` makes
for `n >= 2`.
:::

:::solution
```python
from functools import wraps

def memoise(func):
    cache = {}

    @wraps(func)
    def wrapper(*args):
        if args in cache:
            wrapper.hits += 1
        else:
            wrapper.misses += 1
            cache[args] = func(*args)
        return cache[args]

    wrapper.hits = 0
    wrapper.misses = 0
    return wrapper
```
Why 28 hits? Each `fib(n)` with `n >= 2` that is actually computed makes two calls,
`fib(n-1)` and `fib(n-2)`. That is 29 values (2 to 30), so 58 inner calls, plus the outer call:
59 calls in all. 31 of them are misses, so $59 - 31 = 28$ are hits. Recursion goes through the
cache because the name `fib` inside the body is looked up at call time (late binding, lesson
4) and by then refers to the wrapper. Order matters inside the wrapper: we count the miss
*before* computing, but store the result only after `func` returns, so a call that raises is
not cached.
:::
:::

:::exercise [hard] Retry with a predicate
Write a decorator factory `retry(times, exceptions=(Exception,), on_retry=None)`:

* it calls the function up to `times` times in total, returning the first successful result;
* only exceptions that are instances of a type in the tuple `exceptions` are retried; others
  propagate immediately;
* before each retry it calls `on_retry(attempt, error)` if `on_retry` is given (`attempt` is
  the number of the attempt that just failed, starting at 1);
* if the last attempt fails, the last exception propagates unchanged;
* `times < 1` raises `ValueError` at decoration time.

```python starter
from functools import wraps

def retry(times, exceptions=(Exception,), on_retry=None):
    # your code here
    pass
```

```python tests
log = []
attempts = {"n": 0}

@retry(3, exceptions=(TimeoutError,), on_retry=lambda a, e: log.append((a, str(e))))
def flaky():
    attempts["n"] += 1
    if attempts["n"] < 3:
        raise TimeoutError(f"slow {attempts['n']}")
    return "ok"

assert flaky() == "ok"
assert attempts["n"] == 3
assert log == [(1, "slow 1"), (2, "slow 2")], log

calls = {"n": 0}
@retry(5, exceptions=(TimeoutError,))
def buggy():
    calls["n"] += 1
    raise KeyError("bug")
try:
    buggy()
except KeyError:
    pass
else:
    assert False, "KeyError must propagate"
assert calls["n"] == 1, "exceptions not listed must not be retried"

count = {"n": 0}
@retry(2)
def always_fails():
    count["n"] += 1
    raise ValueError(f"fail {count['n']}")
try:
    always_fails()
except ValueError as e:
    assert str(e) == "fail 2", "the last exception must propagate"
assert count["n"] == 2

try:
    retry(0)
except ValueError:
    pass
else:
    assert False, "retry(0) must raise ValueError"
assert flaky.__name__ == "flaky"
```

:::hint
Loop `for attempt in range(1, times + 1)`. Inside, `try: return func(*args, **kwargs)`, and
`except exceptions as error:` catches only the listed types (an `except` clause accepts a
tuple). If `attempt == times`, re-raise with a bare `raise`; otherwise call `on_retry`.
:::

:::solution
```python
from functools import wraps

def retry(times, exceptions=(Exception,), on_retry=None):
    if times < 1:
        raise ValueError("times must be at least 1")

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as error:
                    if attempt == times:
                        raise
                    if on_retry is not None:
                        on_retry(attempt, error)
        return wrapper
    return decorator
```
`except exceptions as error` catches exactly the listed types and their subclasses, so a
`KeyError` passes straight through on the first attempt. A bare `raise` re-raises the
exception being handled with its original traceback, which is far more useful to whoever
debugs it than a new exception. The `on_retry` hook is a **callback** (a function passed in to
be called later): it lets the caller decide what happens between attempts (log, sleep, count)
without the decorator knowing. Real libraries such as *tenacity* are built the same way.
:::
:::

:::exercise [hard] Dispatch on the type of the first argument
Write a decorator `typedispatch` that makes a function **generic**: the decorated function
gets a `register(cls)` method, itself a decorator, that registers an implementation for
arguments of type `cls`. Calling the generic function picks the implementation for the type of
the **first** argument, searching the type's method resolution order (`type(arg).__mro__`) so
that subclasses use their parent's implementation. If nothing is registered for any class in
the MRO, the original (default) function runs.

```python starter
from functools import wraps

def typedispatch(default):
    # your code here
    pass
```

```python tests
@typedispatch
def describe(x):
    return "something"

@describe.register(int)
def _(x):
    return f"the integer {x}"

@describe.register(list)
def _(x, sep=", "):
    return "a list of " + sep.join(describe(item) for item in x)

assert describe(3) == "the integer 3"
assert describe("hi") == "something", "unregistered types use the default"
assert describe(True) == "the integer True", "bool is a subclass of int, so it uses int's implementation"
assert describe([1, "a"]) == "a list of the integer 1, something"
assert describe([1, 2], sep=" & ") == "a list of the integer 1 & the integer 2"
assert describe.__name__ == "describe"

class Count(int):
    pass
assert describe(Count(7)) == "the integer 7"

@describe.register(bool)
def _(x):
    return "a truth value"
assert describe(True) == "a truth value", "a more specific registration wins"
assert describe(1) == "the integer 1"
```

:::hint
Keep a dictionary `registry` from classes to functions in the decorator's scope. `register(cls)`
is a decorator factory: it returns a decorator that stores the function in the registry and
returns it. The wrapper takes `(arg, *args, **kwargs)`, walks `type(arg).__mro__` (most
specific class first) and calls the first registered function it finds. Attach `register` to
the wrapper as an attribute.
:::

:::solution
```python
from functools import wraps

def typedispatch(default):
    registry = {}

    def register(cls):
        def decorator(func):
            registry[cls] = func
            return func
        return decorator

    @wraps(default)
    def wrapper(arg, *args, **kwargs):
        for cls in type(arg).__mro__:
            if cls in registry:
                return registry[cls](arg, *args, **kwargs)
        return default(arg, *args, **kwargs)

    wrapper.register = register
    return wrapper
```
This combines both kinds of decorator in the lesson. `typedispatch` *wraps* the default
function, and `register` is a *registration* decorator factory. The MRO of `bool` is
`(bool, int, object)`, so before `bool` is registered, `True` finds `int`'s implementation; after,
it finds its own. Every `_` function is registered when its `def` runs, so reusing the throwaway
name `_` does no harm. The standard library has a polished version of this,
`functools.singledispatch`: the same idea, plus support for abstract base classes and for
reading the type from an annotation.
:::
:::

:::summary
- `@decorator` above a `def` means `f = decorator(f)`. The decorator runs **once, at decoration time**; whatever it returns replaces the function.
- A **registration** decorator records the function and returns it unchanged. A **wrapping** decorator returns a closure, the wrapper, that calls `func(*args, **kwargs)`, does work before or after, and **returns the result**.
- Always put `@functools.wraps(func)` on the wrapper, to keep `__name__`, `__doc__` and add `__wrapped__`.
- `@factory(settings)` calls the factory first; it returns the real decorator, so it has three nested levels. Stacked decorators apply **bottom-up**, so the top one is outermost.
- Wrappers can keep state in closures or function attributes. `functools.cache` and `lru_cache` memoise **pure** functions with hashable arguments; a class with `__call__` can also be a decorator.
- `property` (with `.setter`), `classmethod`, `staticmethod` and the class decorator `dataclass` are ordinary decorators that return descriptors or modified classes.
:::
