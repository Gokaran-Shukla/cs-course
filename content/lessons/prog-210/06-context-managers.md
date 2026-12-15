---
title: "Context managers"
minutes: 75
objectives:
  - "Explain why cleanup code must run even when an exception is raised, and write it with `try`/`finally`"
  - "Describe exactly what the `with` statement does through `__enter__` and `__exit__`"
  - "Write context managers as classes and as generators with `contextlib.contextmanager`, and decide when to suppress an exception"
  - "Use the standard library's context managers, including `suppress`, `redirect_stdout` and `ExitStack`"
---

This function writes a small report. One of the values is zero, so it crashes half way
through. The question is: what state does it leave behind?

```python run
opened = []

def save_report(path, values):
    f = open(path, "w")
    opened.append(f)                     # keep a reference so we can inspect it afterwards
    for v in values:
        f.write(f"{100 / v:.2f}\n")
    f.close()

try:
    save_report("report.txt", [4, 2, 0, 5])
except ZeroDivisionError:
    print("the report failed")

print("is the file closed?", opened[0].closed)
```

The file is still open. The exception jumped straight past `f.close()`. On a server that
handles thousands of requests, each failure leaks one open file, and after about a thousand
(a typical operating-system limit) every request fails with *Too many open files*. Lines you
wrote may also sit unsaved in a buffer. Files are only one example. Locks that are never
released freeze a program, database transactions that are never finished hold up other
users, and a setting changed "just for a moment" stays changed for ever. This lesson is about
the tool Python gives you to make cleanup certain: the `with` statement and the objects that
power it, **context managers**.

## Cleanup that always runs: `try`/`finally`

Many tasks have the same three-part shape: **acquire** something, **use** it, **release** it.
Open a file, write, close. Take a lock, update shared data, release the lock. Change a setting,
do some work, put the setting back. The release must happen whether the middle part succeeds,
returns early or raises an exception.

The basic tool is `try`/`finally`. A `finally` block runs however the `try` block is left:
normally, through `return` or `break`, or by an exception (which then carries on propagating
after the `finally` block has run).

```python run
def save_report(path, values):
    f = open(path, "w")
    try:
        for v in values:
            f.write(f"{100 / v:.2f}\n")
    finally:
        f.close()                        # runs on success and on failure
        print("closed:", f.closed)

try:
    save_report("report.txt", [4, 2, 0, 5])
except ZeroDivisionError as e:
    print("the report failed:", e)
```

Notice that `open` is **outside** the `try`. If `open` itself fails, there is no file to close,
and `f` would not even exist in the `finally` block.

`try`/`finally` is correct but clumsy. The acquire and release are far apart, every use repeats
the same scaffolding, and it is easy to forget. Python packages the pattern into an object.

## The `with` statement and the context manager protocol

You have written this many times:

```python
with open("report.txt", "w") as f:
    f.write("hello\n")
```

A **context manager** is an object that defines two special methods (lesson 1's data model
again):

* **`__enter__(self)`** is called when the `with` block starts. Its **return value** is bound to
  the name after `as`.
* **`__exit__(self, exc_type, exc_value, traceback)`** is called when the block ends, **however**
  it ends. If the block raised an exception, the three arguments describe it (its class, the
  exception object and its traceback); otherwise all three are `None`. If `__exit__` returns a
  true value, the exception is **suppressed** (swallowed); otherwise it continues to propagate.

Precisely, `with EXPR as VAR: BODY` does this:

```text
manager = EXPR
value = type(manager).__enter__(manager)
try:
    VAR = value
    BODY
except BaseException as error:
    if not type(manager).__exit__(manager, type(error), error, error.__traceback__):
        raise                       # __exit__ returned a false value: re-raise
else:
    type(manager).__exit__(manager, None, None, None)
```

Two consequences are worth memorising. First, `__exit__` runs exactly once, on every way out of
the block. Second, if `__enter__` itself raises, the block never starts and `__exit__` is **not**
called: there is nothing to clean up yet.

The best way to see the protocol is to log it:

```python run
class Noisy:
    def __init__(self, name):
        self.name = name

    def __enter__(self):
        print(f"enter {self.name}")
        return f"<resource {self.name}>"      # this is what 'as' receives

    def __exit__(self, exc_type, exc_value, traceback):
        print(f"exit {self.name}: exc_type={exc_type and exc_type.__name__}, exc_value={exc_value!r}")
        return False                          # do not suppress

with Noisy("A") as r:
    print("inside, r =", r)

try:
    with Noisy("B"):
        print("inside B, about to fail")
        1 / 0
        print("never printed")
except ZeroDivisionError:
    print("the caller still sees the ZeroDivisionError")
```

The value after `as` is whatever `__enter__` returns. A file's `__enter__` returns the file
itself, which is why `with open(...) as f` gives you the file. Our `Noisy` returns a string,
so `r` is a string, not the `Noisy` object. Remember that, because it surprises people.

Several managers can share one `with` statement. They are entered left to right and exited
in **reverse** order, like nested blocks. Since Python 3.10 you may wrap a long list in
parentheses:

```python run
class Named:
    def __init__(self, name):
        self.name = name
    def __enter__(self):
        print("enter", self.name)
        return self.name
    def __exit__(self, *exc_info):          # the three exception arguments, collected
        print("exit", self.name)

with Named("outer") as a, Named("inner") as b:
    print("using", a, "and", b)
```

## Writing a context manager class

A context manager class is worth writing whenever a resource or a temporary change has a
clear beginning and end. Return `self` from `__enter__` if the caller needs the object itself.

:::example A stopwatch for blocks of code
**Problem.** You want to measure how long several parts of a program take, by name, and print
a summary at the end, like a tiny profiler. The timing must be recorded even if a block fails.

**Plan.** A class `Timer` holds a dictionary of totals. Calling `timer.section("load")` returns
a small context manager for one section; its `__enter__` reads the clock, its `__exit__` reads it
again and adds the difference to the totals. Because `__exit__` runs on every way out, failed
sections are timed too.

**Solution.**

1. `Timer.__init__` creates an empty dictionary `totals`.
2. `Section.__enter__` stores `time.perf_counter()`.
3. `Section.__exit__` adds the elapsed time under the section's name and returns `False`, so
   exceptions still propagate.

```python run
import time

class Section:
    def __init__(self, totals, name):
        self.totals, self.name = totals, name

    def __enter__(self):
        self.start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        elapsed = time.perf_counter() - self.start
        self.totals[self.name] = self.totals.get(self.name, 0.0) + elapsed
        return False

class Timer:
    def __init__(self):
        self.totals = {}

    def section(self, name):
        return Section(self.totals, name)

    def report(self):
        for name, seconds in sorted(self.totals.items(), key=lambda kv: -kv[1]):
            print(f"{name:>8}: {seconds * 1000:8.2f} ms")

timer = Timer()
with timer.section("build"):
    data = [i % 97 for i in range(300_000)]
for _ in range(3):                          # the same name accumulates
    with timer.section("sort"):
        sorted(data)
try:
    with timer.section("broken"):
        sum(data) / 0
except ZeroDivisionError:
    pass
timer.report()
print(sorted(timer.totals))
```

**Check.** All three names appear in the totals, including `broken`, whose block raised: the
`__exit__` ran on the way out. The three `sort` blocks add up under one name, and the report is
sorted slowest first. Returning `False` from `__exit__` let the `ZeroDivisionError` reach the
`try` around it.
:::

### Suppressing exceptions, on purpose

If `__exit__` returns `True`, the exception stops there and execution continues after the
`with` block. That is a powerful and dangerous ability. Use it only for exceptions you mean
to ignore, and check the type:

```python run
class Ignore:
    def __init__(self, *exception_types):
        self.exception_types = exception_types

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        # exc_type is None when there was no exception; issubclass(None, ...) would fail
        return exc_type is not None and issubclass(exc_type, self.exception_types)

import os
with Ignore(FileNotFoundError):
    os.remove("no-such-file.txt")          # nothing to delete? fine
print("carried on")

try:
    with Ignore(FileNotFoundError):
        int("forty-two")                   # ValueError is not ignored
except ValueError as e:
    print("still raised:", e)
```

The standard library already has this, as `contextlib.suppress(FileNotFoundError)`. Note that
`__exit__` returns a *true* value only for the listed types. Returning `True` unconditionally
would silently hide every bug in the block, including typos that raise `NameError`.

## Generator-based context managers: `@contextmanager`

Writing a class with two methods for a small job is heavy. The `contextlib` module offers a
lighter way that combines two earlier lessons: a **generator** (lesson 3) turned into a context
manager by a **decorator** (lesson 5).

```python run
from contextlib import contextmanager

@contextmanager
def noisy(name):
    print(f"enter {name}")             # this part is __enter__
    try:
        yield f"<resource {name}>"     # the yielded value is what 'as' receives
    finally:
        print(f"exit {name}")          # this part is __exit__

with noisy("A") as r:
    print("inside, r =", r)

try:
    with noisy("B"):
        raise RuntimeError("boom")
except RuntimeError as e:
    print("caller sees:", e)
```

The rules:

1. The code **before** `yield` runs at the start of the `with` block.
2. The generator must `yield` **exactly once**. The yielded value is bound by `as`.
3. When the block ends normally, the generator resumes after the `yield`.
4. When the block raises, `@contextmanager` re-raises the exception **inside the generator, at
   the `yield`**. That is why the cleanup must be in a `finally` block: without `try`/`finally`,
   the exception would end the generator before the cleanup line is ever reached.
5. To suppress an exception, catch it around the `yield` with `except` and do not re-raise.

This is exactly the generator cleanup you saw in lesson 3, where `close()` raised
`GeneratorExit` at the paused `yield`. `@contextmanager` uses the same machinery.

:::example A transaction that rolls back
**Problem.** A program keeps account balances in a dictionary. A transfer changes two entries,
and checks run in between. If anything fails half way, the dictionary must be left exactly as
it was before the transfer: no money created, none destroyed. This all-or-nothing property is
called **atomicity**, and a group of changes with it is a **transaction**.

**Plan.** On entry, take a snapshot copy of the dictionary. Run the block. If it raises, restore
the snapshot (a **rollback**) and re-raise so the caller knows. If it succeeds, keep the changes
(a **commit**).

**Solution.**

1. Copy the dictionary with `copy.deepcopy`, so nested values are copied too.
2. `yield` the live dictionary for the block to change.
3. In `except BaseException`, restore with `clear()` and `update(snapshot)`, so that every
   reference to the dictionary sees the restored contents, then `raise`.

```python run
import copy
from contextlib import contextmanager

@contextmanager
def transaction(data):
    snapshot = copy.deepcopy(data)
    try:
        yield data
    except BaseException:
        data.clear()                 # restore in place: other references see it too
        data.update(snapshot)
        raise                        # do not hide the failure

accounts = {"ada": 100, "alan": 50}

def transfer(accounts, source, target, amount):
    with transaction(accounts) as acc:
        acc[source] -= amount
        if acc[source] < 0:
            raise ValueError(f"{source} cannot afford {amount}")
        acc[target] += amount

transfer(accounts, "ada", "alan", 30)
print("after a good transfer:", accounts)

try:
    transfer(accounts, "alan", "ada", 500)
except ValueError as e:
    print("refused:", e)
print("after a refused transfer:", accounts)

try:
    transfer(accounts, "ada", "grace", 10)   # KeyError half way: 'grace' has no account
except KeyError as e:
    print("failed:", repr(e))
print("after a failed transfer:", accounts)
```

**Check.** The good transfer moves 30 (70 and 80, total 150). The refused one had already
subtracted 500 from `alan` before the check failed, and the rollback restored it. The third
failed *after* taking 10 from `ada`, because the `KeyError` came on the second line, and that
too was undone. The total is 150 throughout. We catch `BaseException`, not just `Exception`, so
that even a `KeyboardInterrupt` (Ctrl+C) rolls back. Databases give you the same guarantee:
with Python's `sqlite3`, `with connection:` commits on success and rolls back on an exception.
:::

## The standard library's context managers

Once you know the protocol you will spot context managers everywhere. A few worth knowing:

| Context manager | What it guarantees |
|---|---|
| `open(...)` | the file is closed |
| `tempfile.TemporaryDirectory()` | a scratch folder, deleted afterwards with everything in it |
| `contextlib.suppress(E1, E2)` | the listed exceptions are ignored |
| `contextlib.redirect_stdout(f)` | `print` writes to `f` instead of the screen, then is restored |
| `contextlib.closing(obj)` | `obj.close()` is called, for objects with `close` but no `__exit__` |
| `contextlib.nullcontext(x)` | does nothing and yields `x`; a stand-in when a manager is optional |
| `contextlib.ExitStack()` | any number of managers and callbacks, all cleaned up in reverse order |
| `decimal.localcontext()` | a temporary arithmetic precision, restored afterwards |
| `threading.Lock()` | the lock is released (locks are covered in sys-241, Operating systems) |
| `sqlite3.connect(...)` | used in `with`: commit on success, roll back on an exception |

```python run
import io
from contextlib import redirect_stdout, suppress
from decimal import Decimal, localcontext

buffer = io.StringIO()
with redirect_stdout(buffer):
    print("this goes into the buffer")
print("captured:", repr(buffer.getvalue()))

with localcontext() as ctx:
    ctx.prec = 50
    print(Decimal(1) / Decimal(7))       # 50 significant digits here
print(Decimal(1) / Decimal(7))           # back to the default 28

with suppress(KeyError):
    del {}["missing"]
print("no KeyError escaped")
```

**`ExitStack`** solves a problem a fixed `with` statement cannot: managing a number of resources
that is only known at run time. Each `stack.enter_context(cm)` enters a context manager and
promises to exit it when the stack closes, in reverse order, even if a later one fails to open.

```python run
import os
import tempfile
from contextlib import ExitStack

with tempfile.TemporaryDirectory() as folder:
    # make three small sorted files
    data = {"a.txt": [1, 4, 9], "b.txt": [2, 3, 10], "c.txt": [5, 6]}
    for name, numbers in data.items():
        with open(os.path.join(folder, name), "w") as f:
            f.write("".join(f"{n}\n" for n in numbers))

    # open all of them at once, however many there are
    with ExitStack() as stack:
        files = [stack.enter_context(open(os.path.join(folder, name)))
                 for name in sorted(data)]
        print("open:", [os.path.basename(f.name) for f in files])
        firsts = [int(f.readline()) for f in files]
        print("first line of each:", firsts)
    print("all closed:", all(f.closed for f in files))
print("folder removed:", not os.path.exists(folder))
```

`ExitStack` also has `stack.callback(func, *args)`, which schedules any function call for the
end. You will build a small version of it in the last exercise. (Merging sorted files one line
at a time is the job of `heapq.merge`, a lazy iterator in the spirit of lesson 3.)

:::aside Going deeper: reuse and `async with`
Some context managers are **reusable**: you can use the same object in several `with` blocks
one after another (a `threading.Lock`, `suppress(...)`). Many are **single use**: a file
cannot be reopened by a second `with`, and an object made by a `@contextmanager` function
raises `RuntimeError` if you try, because its generator has finished. Make a fresh one each
time by calling the function again. Asynchronous code (Python's `asyncio`; prog-213 meets the same ideas in JavaScript) has its own version of the
protocol, `__aenter__` and `__aexit__`, used with `async with`, and `contextlib` has
`asynccontextmanager` to match.
:::

:::warning Common mistakes with context managers
1. **Cleanup outside `finally` in a `@contextmanager` generator.** Code after a bare `yield`
   runs only when the block succeeds. If the block raises, the exception is thrown in at the
   `yield` and the cleanup is skipped. Always write `try: yield ... finally: cleanup`.
2. **Suppressing by accident.** An `__exit__` that ends with `return True`, or a generator that
   catches every exception around its `yield` without re-raising, silently swallows every
   error in the block, bugs included. Return a true value only for exceptions you name.
3. **Expecting `as` to give you the manager.** `as` receives what `__enter__` returns. If
   `__enter__` forgets to `return self`, the name is bound to `None`.
4. **Acquiring before the `try`, or inside it, wrongly.** In hand-written `try`/`finally`, the
   acquisition belongs *before* the `try`; if it is inside and fails, the `finally` tries to
   release something that was never acquired.
5. **Using the resource after the block.** The file object still exists after `with open(...)
   as f:`, but it is closed, so `f.read()` raises `ValueError: I/O operation on closed file`.
   The same goes for returning a generator that reads from a file opened in a `with` block in
   the function: the file closes as soon as the function returns, before anyone iterates.
6. **Yielding twice, or not at all.** A `@contextmanager` generator must yield exactly once;
   otherwise you get `RuntimeError: generator didn't yield` or `generator didn't stop`.
:::

:::quiz Quick check
- q: "What does this print?"
  code: |
    class M:
        def __enter__(self):
            return 42
        def __exit__(self, *exc):
            return False

    with M() as x:
        print(x)
  options: ["`42`", "`<__main__.M object at ...>`", "`None`", "An error, because `__exit__` takes three arguments"]
  answer: A
  solution: |
    1. `with M() as x` calls `__enter__` and binds its **return value** to `x`.
    2. `__enter__` returns `42`, so `x` is `42` and the block prints **42**: option A.
    3. B would be printed only if `__enter__` returned `self`; C if it returned nothing. D is wrong: `*exc` accepts the three exception arguments.
- q: "A context manager's `__exit__` returns `True`. The block raises `ValueError`. What happens?"
  options: ["The `ValueError` propagates to the caller as usual", "The exception is suppressed and execution continues after the `with` block", "`__exit__` is called a second time", "Python raises `RuntimeError`"]
  answer: B
  solution: |
    1. When the block raises, `with` calls `__exit__` with the exception's details.
    2. A true return value tells `with` that the exception has been handled, so it is **not** re-raised.
    3. Execution continues with the first statement after the block: **B**. A is what happens when `__exit__` returns a false value (including `None`); `__exit__` runs exactly once, so C is wrong.
- q: "What does this print?"
  code: |
    from contextlib import contextmanager

    @contextmanager
    def tag():
        print("open")
        yield
        print("close")

    try:
        with tag():
            raise KeyError("k")
    except KeyError:
        print("caught")
  options: ["`open`, `close`, `caught`", "`open`, `caught`", "`open`, `caught`, `close`", "`caught`"]
  answer: B
  solution: |
    1. Entering the block runs the generator up to `yield`, printing **open**.
    2. The block raises `KeyError`; `@contextmanager` throws it into the generator at the `yield`.
    3. There is no `try`/`finally`, so the exception ends the generator immediately and `print("close")` never runs.
    4. The exception reaches the outer `except`, which prints **caught**. So **B**. Option A is what you get with `try: yield` / `finally: print("close")`, which is how it should be written.
- q: "Which of these are guaranteed by `with open('data.txt') as f: ...`? Select all that apply."
  type: multi
  options: ["`f.close()` is called when the block ends normally", "`f.close()` is called when the block raises an exception", "Exceptions raised in the block are suppressed", "If `open` itself raises `FileNotFoundError`, the block does not run"]
  answer: [A, B, D]
  solution: |
    1. A and B: a file's `__exit__` closes it, and `__exit__` runs on every way out of the block.
    2. C is false: a file's `__exit__` returns a false value, so exceptions propagate.
    3. D is true: the expression `open(...)` is evaluated before the block starts; if it raises, there is nothing to enter, so neither the block nor `__exit__` runs.
    4. So **A, B and D**.
:::

## Exercises

:::exercise [easy] A logging context manager
Write a class `Logged(log, name)`. Entering it appends `"enter NAME"` to the list `log` and
returns the `Logged` object itself; leaving it appends `"exit NAME"`, also when the block raises.
It must **not** suppress exceptions.

```python starter
class Logged:
    def __init__(self, log, name):
        pass
```

```python tests
log = []
with Logged(log, "a") as m:
    log.append("work")
assert isinstance(m, Logged), "__enter__ should return self"
assert log == ["enter a", "work", "exit a"], log

log.clear()
try:
    with Logged(log, "b"):
        raise ValueError("oops")
except ValueError:
    pass
else:
    assert False, "the ValueError must not be suppressed"
assert log == ["enter b", "exit b"], log

log.clear()
with Logged(log, "outer"), Logged(log, "inner"):
    pass
assert log == ["enter outer", "enter inner", "exit inner", "exit outer"], log
```

:::solution
```python
class Logged:
    def __init__(self, log, name):
        self.log = log
        self.name = name

    def __enter__(self):
        self.log.append(f"enter {self.name}")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.log.append(f"exit {self.name}")
        return False
```
`__exit__` runs however the block ends, so `"exit b"` is logged even though the block raised.
Returning `False` (returning nothing, `None`, would work too) lets the exception propagate. The
last test shows that two managers in one `with` are exited in reverse order.
:::
:::

:::exercise [easy] Tags with `@contextmanager`
Using `contextlib.contextmanager`, write `tag(out, name)`: it appends `"<name>"` to the list
`out` on entry and `"</name>"` on exit, **even if the block raises** (the exception must still
propagate).

```python starter
from contextlib import contextmanager

@contextmanager
def tag(out, name):
    # your code here
    yield
```

```python tests
out = []
with tag(out, "html"):
    with tag(out, "body"):
        out.append("hi")
assert out == ["<html>", "<body>", "hi", "</body>", "</html>"], out

out = []
try:
    with tag(out, "p"):
        raise RuntimeError("fail")
except RuntimeError:
    pass
else:
    assert False, "the exception must propagate"
assert out == ["<p>", "</p>"], "the closing tag must be added even when the block raises"
```

:::hint
Put the `yield` inside `try:` and the closing tag in `finally:`.
:::

:::solution
```python
from contextlib import contextmanager

@contextmanager
def tag(out, name):
    out.append(f"<{name}>")
    try:
        yield
    finally:
        out.append(f"</{name}>")
```
When the block raises, `@contextmanager` throws the exception into the generator at `yield`.
The `finally` block runs, adds the closing tag, and the exception carries on to the caller.
Without `try`/`finally`, the second test would leave the tag unclosed.
:::
:::

:::exercise [medium] Temporarily set an attribute
Write a context manager `temporary_attr(obj, name, value)` (a class or a generator, your
choice) that sets `obj.name = value` for the duration of the block and restores the previous
state afterwards, even on an exception. If the attribute did not exist before, it must be
**deleted** afterwards. The block receives `obj` through `as`.

```python starter
from contextlib import contextmanager

def temporary_attr(obj, name, value):
    # your code here
    pass
```

```python tests
class Config:
    debug = False            # a class attribute

c = Config()
c.level = 1
with temporary_attr(c, "level", 5) as same:
    assert same is c
    assert c.level == 5
assert c.level == 1, "the old value must be restored"

with temporary_attr(c, "colour", "red"):
    assert c.colour == "red"
assert not hasattr(c, "colour"), "a new attribute must be removed afterwards"

try:
    with temporary_attr(c, "level", 99):
        raise KeyError("x")
except KeyError:
    pass
assert c.level == 1, "restore even when the block raises"

with temporary_attr(c, "debug", True):
    assert c.debug is True
assert c.debug is False and "debug" not in vars(c), "the class attribute must show through again"
```

:::hint
Before changing anything, record whether the *instance itself* has the attribute:
`name in vars(obj)` (for the last test, `hasattr` is not enough, because `debug` is found on
the class). Save the old value if so. In the cleanup, either `setattr` the old value back or
`delattr` the attribute.
:::

:::solution
```python
from contextlib import contextmanager

@contextmanager
def temporary_attr(obj, name, value):
    had_own = name in vars(obj)
    old = vars(obj).get(name)
    setattr(obj, name, value)
    try:
        yield obj
    finally:
        if had_own:
            setattr(obj, name, old)
        else:
            delattr(obj, name)
```
The subtle case is the class attribute. `hasattr(c, "debug")` is true because lookup falls back
to the class (lesson 1), but the instance's own `__dict__` has no `debug`. Setting it creates
an instance attribute that hides the class one, so restoring must **delete** that instance
attribute, letting the class value show through again. Copying the old value back instead
would leave a stray instance attribute behind, and a later change to `Config.debug` would no
longer be seen by `c`. The standard library's `unittest.mock.patch.object` is a polished
version of this, widely used in tests.
:::
:::

:::exercise [medium] Suppress and remember
Write a class `Catch(*exception_types)`: a context manager that suppresses exceptions of the
given types (and their subclasses) and stores the caught exception in its attribute `error`.
`error` is `None` if nothing was caught. Other exceptions must propagate. `__enter__` returns the
`Catch` object.

```python starter
class Catch:
    def __init__(self, *exception_types):
        pass
```

```python tests
with Catch(ZeroDivisionError) as c:
    1 / 0
assert isinstance(c.error, ZeroDivisionError)

with Catch(LookupError) as c:
    {}["missing"]
assert isinstance(c.error, KeyError), "KeyError is a subclass of LookupError"

with Catch(ValueError) as c:
    x = 1
assert c.error is None, "error is None when nothing was raised"

try:
    with Catch(ValueError) as c:
        raise TypeError("not caught")
except TypeError:
    pass
else:
    assert False, "TypeError must propagate"

reused = Catch(ValueError)
with reused:
    int("x")
with reused:
    pass
assert reused.error is None, "a new block must reset error"
```

:::hint
Reset `self.error = None` in `__enter__` (the last test reuses one object). In `__exit__`,
return `True` only when `exc_type is not None and issubclass(exc_type, self.types)`;
`issubclass` accepts a tuple of classes.
:::

:::solution
```python
class Catch:
    def __init__(self, *exception_types):
        self.types = exception_types
        self.error = None

    def __enter__(self):
        self.error = None
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is not None and issubclass(exc_type, self.types):
            self.error = exc_value
            return True
        return False
```
The `exc_type is not None` check matters: `issubclass(None, ...)` raises `TypeError`. Resetting
`error` in `__enter__` rather than only in `__init__` makes the object **reusable**: each block
starts clean. This is `contextlib.suppress` plus a memory of what was suppressed, which is
exactly how `pytest.raises` works in tests: `with pytest.raises(ValueError) as info:` and
then inspect `info.value`.
:::
:::

:::exercise [hard] Atomic file writes
A program that overwrites `settings.json` and crashes half way leaves a corrupt, half-written
file. The standard fix is to write to a temporary file next to it and, only when the writing
has succeeded, **rename** it over the original: on the same disk a rename replaces the file in
one step, so readers see either the old file or the new one, never a mixture.

Write `atomic_write(path)` with `@contextmanager`. It opens `path + ".tmp"` for writing and
yields that file object. If the block succeeds, close the file and `os.replace` it onto `path`.
If the block raises, close and **delete** the temporary file, leave `path` untouched, and let
the exception propagate.

```python starter
import os
from contextlib import contextmanager

@contextmanager
def atomic_write(path):
    # your code here
    yield
```

```python tests
import os, tempfile

folder = tempfile.mkdtemp()
target = os.path.join(folder, "settings.txt")

with atomic_write(target) as f:
    f.write("version 1\n")
with open(target) as f:
    assert f.read() == "version 1\n"

try:
    with atomic_write(target) as f:
        f.write("version 2, half writ")
        raise OSError("disk full")
except OSError:
    pass
else:
    assert False, "the exception must propagate"
with open(target) as f:
    assert f.read() == "version 1\n", "a failed write must leave the old file untouched"
assert not os.path.exists(target + ".tmp"), "the temporary file must be removed"

with atomic_write(target) as f:
    f.write("version 3\n")
with open(target) as f:
    assert f.read() == "version 3\n"
assert sorted(os.listdir(folder)) == ["settings.txt"], os.listdir(folder)
```

:::hint
Open the temporary file before the `try`. Use `try: yield f` / `except BaseException:` (close,
`os.remove` the temporary file, `raise`) / `else:` (close, `os.replace(tmp, path)`). The `else`
branch of a `try` runs only if no exception was raised.
:::

:::solution
```python
import os
from contextlib import contextmanager

@contextmanager
def atomic_write(path):
    tmp = path + ".tmp"
    f = open(tmp, "w")
    try:
        yield f
    except BaseException:
        f.close()
        os.remove(tmp)
        raise
    else:
        f.close()
        os.replace(tmp, path)
```
Closing before `os.replace` matters: it flushes the buffered text to the file, so the renamed
file is complete. The temporary file lives in the same folder as the target, because a rename
is only a one-step (atomic) operation within one file system. `os.replace` overwrites an
existing target on every operating system, unlike `os.rename` on Windows. Production versions
also call `f.flush()` and `os.fsync(f.fileno())` before renaming so the data has truly reached
the disk before the old file disappears; many editors and databases rely on this
write-then-rename pattern.
:::
:::

:::exercise [hard] Build a small `ExitStack`
Write a class `CleanupStack`, a context manager that collects cleanup actions while the block
runs and performs them at the end:

* `callback(func, *args, **kwargs)` registers a call `func(*args, **kwargs)` to make at exit;
* `enter_context(cm)` calls `cm.__enter__()`, returns its result, and registers a call of
  `cm.__exit__(None, None, None)` for the end;
* on exit, the registered calls run in **reverse** order of registration (last in, first out);
* **all** of them run, even if some raise. If the block itself raised, its exception propagates
  and exceptions from cleanups are ignored. If the block succeeded but one or more cleanups
  raised, the **first** of those exceptions (in the order they were raised) propagates once all
  cleanups have run.

```python starter
class CleanupStack:
    def __init__(self):
        pass
```

```python tests
order = []
with CleanupStack() as stack:
    stack.callback(order.append, "first registered")
    stack.callback(order.append, "second registered")
    order.append("body")
assert order == ["body", "second registered", "first registered"], order

class Res:
    def __init__(self, name, log):
        self.name, self.log = name, log
    def __enter__(self):
        self.log.append(f"open {self.name}")
        return self.name.upper()
    def __exit__(self, *exc):
        self.log.append(f"close {self.name}")
        return False

log = []
with CleanupStack() as stack:
    values = [stack.enter_context(Res(n, log)) for n in "abc"]
assert values == ["A", "B", "C"]
assert log == ["open a", "open b", "open c", "close c", "close b", "close a"], log

ran = []
def boom(msg):
    ran.append(msg)
    raise RuntimeError(msg)
try:
    with CleanupStack() as stack:
        stack.callback(ran.append, "x")
        stack.callback(boom, "cleanup 1")
        stack.callback(boom, "cleanup 2")
except RuntimeError as e:
    assert str(e) == "cleanup 2", "the first exception raised by a cleanup wins"
else:
    assert False, "a failing cleanup must be reported"
assert ran == ["cleanup 2", "cleanup 1", "x"], "every cleanup must run"

ran = []
try:
    with CleanupStack() as stack:
        stack.callback(boom, "cleanup")
        raise KeyError("body")
except KeyError:
    pass
else:
    assert False, "the body's exception must propagate"
assert ran == ["cleanup"]
```

:::hint
Store the registered calls as a list of zero-argument functions (a `lambda` or
`functools.partial` closes over the arguments). In `__exit__`, pop them from the end in a
loop; wrap each call in `try`/`except Exception as e`, remembering the first `e`. After the
loop: if the body raised (`exc_type is not None`), return `False`; otherwise raise the first
remembered exception if there is one.
:::

:::solution
```python
from functools import partial

class CleanupStack:
    def __init__(self):
        self._actions = []

    def callback(self, func, *args, **kwargs):
        self._actions.append(partial(func, *args, **kwargs))
        return func

    def enter_context(self, cm):
        result = cm.__enter__()
        self._actions.append(partial(cm.__exit__, None, None, None))
        return result

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        first_error = None
        while self._actions:
            action = self._actions.pop()          # last registered first
            try:
                action()
            except Exception as e:
                if first_error is None:
                    first_error = e
        if exc_type is None and first_error is not None:
            raise first_error
        return False
```
`partial` freezes each call's arguments, so every action is a zero-argument callable; a
lambda would need default arguments to avoid the late-binding trap from lesson 4. Popping from
the end gives last-in-first-out order, which mirrors nesting: the resource opened last
may depend on the earlier ones, so it must close first. Catching each cleanup's exception lets
the loop carry on, so one failing `close` does not leak the rest. The real
`contextlib.ExitStack` goes further: it passes the active exception's details to each
`__exit__` (so an inner manager may suppress it) and chains the exceptions together instead
of dropping the later ones.
:::
:::

:::summary
- Acquire, use, release: the release must run on every way out. `try`/`finally` guarantees it; context managers package that guarantee into an object.
- `with EXPR as VAR` calls `__enter__` (its **return value** goes to `VAR`) and then, however the block ends, `__exit__(exc_type, exc_value, traceback)`. If `__enter__` raises, `__exit__` is not called.
- A true return value from `__exit__` **suppresses** the exception. Do it only for exception types you name; otherwise return `False` or `None`.
- `@contextlib.contextmanager` turns a generator into a context manager: code before `yield` is the entry, the yielded value is bound by `as`, and cleanup after `yield` must sit in `finally` because exceptions are thrown in at the `yield`.
- Several managers in one `with` are exited in reverse order. `ExitStack` manages a number of them that is only known at run time.
- Know the standard toolbox: `open`, `TemporaryDirectory`, `suppress`, `redirect_stdout`, `closing`, `nullcontext`, `ExitStack`, `decimal.localcontext`, locks and database connections.
:::
