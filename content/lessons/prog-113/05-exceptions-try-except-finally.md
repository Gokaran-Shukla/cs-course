---
title: "Exceptions: try, except, finally"
minutes: 60
objectives:
  - "Explain what an exception is, how it travels up through function calls, and how exception types form a hierarchy"
  - "Catch specific exceptions with `try` and `except`, and use the exception object with `as`"
  - "Use `else` and `finally`, and predict exactly which blocks run"
  - "Choose where to handle an error, and compare 'look before you leap' with 'easier to ask forgiveness'"
  - "Write robust input loops and batch jobs that report bad data instead of crashing"
---

A lab instrument has logged 10,000 temperature readings, one per line, and your program
averages them. At line 7,431 it stops with `ValueError: could not convert string to float:
'n/a'`: someone typed "n/a" during a power cut. Seven thousand good readings were
processed, and the program threw all of them away because of one bad line. Should the
program crash? Skip the line? Skip it and *say so*? Real programs meet bad input,
missing files, full disks and broken networks every day. This lesson gives you the tools
to decide what should happen when things go wrong, and to make it happen.

## What an exception is

When Python meets a situation it can't handle, such as dividing by zero, converting
`"n/a"` to a number or opening a missing file, it **raises an exception**: it creates an
**exception object** describing the problem and stops the normal flow of the program. If
nothing **catches** the exception, the program ends and prints a **traceback**, which you
learnt to read in *Errors and how to read them*.

An exception doesn't stop only the line where it happened. It travels **up the chain of
function calls**: out of the current function, into the line that called it, out of that
function, and so on, until either something catches it or it reaches the top and ends the
program. This travelling is called **propagation**, and the traceback is a record of it:

```python run expect-error
def parse(text):
    return float(text)            # 3. the error happens here...

def average(lines):
    values = [parse(t) for t in lines]   # 2. ...and travels up through here...
    return sum(values) / len(values)

print(average(["21.5", "22.0", "n/a"]))  # 1. ...and here, where the program ends
```

Read the traceback from the bottom: the last line names the exception, `ValueError`, and
its message; the lines above show the path it took, from the outermost call down to
`float(text)`.

### Exception types form a family tree

Every exception is an object of some **exception type**, and the types are arranged in a
**hierarchy**: each type is a more specific kind of its parent. Here is the part you'll
meet most:

```text
BaseException
 ├── KeyboardInterrupt          (the user pressed Ctrl+C)
 ├── SystemExit                 (the program asked to stop)
 └── Exception                  (everything a program normally handles)
      ├── ArithmeticError
      │    └── ZeroDivisionError
      ├── LookupError
      │    ├── IndexError        (list index out of range)
      │    └── KeyError          (missing dictionary key)
      ├── OSError                (anything the operating system refuses)
      │    ├── FileNotFoundError
      │    ├── FileExistsError
      │    └── PermissionError
      ├── TypeError              (wrong type: "a" + 1)
      ├── ValueError             (right type, wrong value: int("ten"))
      │    ├── UnicodeDecodeError
      │    └── json.JSONDecodeError
      └── AttributeError, NameError, ...
```

`issubclass(child, parent)` asks Python whether one type sits below another:

```python run
import json
print(issubclass(FileNotFoundError, OSError))
print(issubclass(KeyError, LookupError))
print(issubclass(json.JSONDecodeError, ValueError))
print(issubclass(KeyboardInterrupt, Exception))
```

The tree matters because, as you'll see next, catching a type also catches everything
below it.

## Catching exceptions with `try` and `except`

Put the code that might fail in a **`try` block**, and say what to do about a particular
exception in an **`except` block**:

```python run
for text in ["42", "ten", "7"]:
    try:
        number = int(text)
        print(f"{text!r} -> {number}")
    except ValueError:
        print(f"{text!r} is not a whole number, skipping it")
print("the loop finished normally")
```

Python runs the `try` block. If a `ValueError` is raised inside it, Python abandons the
rest of the `try` block *at that point*, runs the `except` block, and carries on after the
whole statement. If no exception happens, the `except` block is skipped. Either way, the
program goes on.

To see the details of the problem, name the exception object with **`as`**. Converting it
to a string gives its message, and `type(e).__name__` gives its type's name:

```python run
data = {"name": "Amina"}
try:
    print(data["email"])
except KeyError as e:
    print("missing key:", e)
    print("type:", type(e).__name__)
```

### Several kinds of error

A `try` statement can have several `except` blocks; Python checks them from top to bottom
and runs the **first** one whose type matches (the exception's own type or any ancestor
of it). A tuple of types catches any of them:

```python run
def describe(a, b):
    try:
        return f"{a} / {b} = {int(a) / int(b)}"
    except ZeroDivisionError:
        return "can't divide by zero"
    except (ValueError, TypeError) as e:
        return f"bad input: {e}"

print(describe("10", "4"))
print(describe("10", "0"))
print(describe("ten", "4"))
print(describe(None, "4"))
```

Because the first match wins, put **specific types before general ones**. If
`except Exception:` came first, it would catch everything, and the more specific blocks
below it would never run.

Catching a parent type is useful when several errors deserve the same response.
`except LookupError` handles both a missing key and an index out of range; `except OSError`
handles a missing file, a permission problem and a full disk alike.

## `else` and `finally`

The full `try` statement has two more optional parts:

```python
try:
    ...   # code that might fail
except SomeError:
    ...   # runs only if SomeError happened in the try block
else:
    ...   # runs only if NO exception happened in the try block
finally:
    ...   # runs ALWAYS, last, however the statement is left
```

**`else`** is for code that should run only after success, but that you *don't* want
protected by the `except`. Keeping the `try` block small means you only catch errors from
the line you expected to fail. **`finally`** is for clean-up that must happen whatever
occurred: closing a connection, deleting a temporary file, printing "done".

```python run
def convert(text):
    print(f"--- converting {text!r}")
    try:
        value = int(text)
    except ValueError:
        print("except: not a number")
        return None
    else:
        print("else: converted fine")
        return value
    finally:
        print("finally: always runs")

print("result:", convert("12"))
print("result:", convert("twelve"))
```

Look closely at the output: `finally` runs even though both the `except` and the `else`
blocks **return**. Python remembers the return value, runs `finally`, and only then leaves
the function. `finally` also runs when an exception is *not* caught and continues to
propagate, and when a loop is left with `break`.

| What happens in `try` | `except` (matching) | `else` | `finally` | Afterwards |
|---|---|---|---|---|
| no exception | skipped | runs | runs | carries on |
| a matching exception | runs | skipped | runs | carries on |
| a non-matching exception | skipped | skipped | runs | exception keeps propagating |

This is exactly what the `with` statement from lesson 3 does for files: it is a `try` with
a `finally` that closes the file, packaged so you can't forget it.

:::example Averaging a messy data file
**Problem.** Average the readings in a file, one number per line, skipping any line that
isn't a number, and report which lines were skipped. If the file doesn't exist, say so
clearly instead of crashing.

**Plan.**

1. Wrap the conversion of each line in its own `try`, so one bad line only skips that line.
2. Collect the line numbers of bad lines in a list.
3. Wrap the opening of the file in an outer `try` that catches `FileNotFoundError`.
4. Guard the division against having no good values at all.

**Solution.**

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())   # practice folder, as in lesson 3

def average_file(path):
    values, bad = [], []
    try:
        with open(path, encoding="utf-8") as f:
            for number, line in enumerate(f, start=1):
                text = line.strip()
                if not text:
                    continue                       # blank lines are not errors
                try:
                    values.append(float(text))
                except ValueError:
                    bad.append(number)
    except FileNotFoundError:
        print(f"Error: there is no file called {path!r}.")
        return None
    if bad:
        print(f"Skipped {len(bad)} bad line(s): {bad}")
    if not values:
        print("No readings to average.")
        return None
    return sum(values) / len(values)

with open("temps.txt", "w", encoding="utf-8") as f:
    f.write("21.5\n22.0\nn/a\n\n23.1\n22,4\n")

print(average_file("temps.txt"))
print(average_file("tmeps.txt"))
```

**Check.** Lines 1, 2 and 5 are numbers: `(21.5 + 22.0 + 23.1) / 3 = 22.2`. Line 3 (`n/a`) and
line 6 (`22,4`, a European decimal comma) are reported, and the blank line 4 is ignored
on purpose. The misspelt file name gives one clear sentence instead of a traceback. The
crucial design choice is *two* `try` statements: the inner one is per line, so a bad line
costs only itself.
:::

## Where to handle an error

When a function meets a problem, it has two choices: handle it, or let the exception
propagate to its caller. The rule of thumb is: **catch an exception where you know what to
do about it.**

A low-level function like `parse(text)` usually doesn't know whether a bad value should be
skipped, replaced with zero, or should stop the program; only the code that called it
knows what the data is for. So low-level functions often let exceptions propagate, and the
higher-level code, which knows the situation, catches them. In the example above,
`float(text)` raises and `average_file` decides "skip and report".

### Look before you leap, or ask forgiveness?

There are two styles of protecting code. **LBYL** ("look before you leap") checks first:

```python
if os.path.exists(path):
    with open(path, encoding="utf-8") as f:
        ...
```

**EAFP** ("it's easier to ask forgiveness than permission") just tries, and handles the
failure:

```python
try:
    with open(path, encoding="utf-8") as f:
        ...
except FileNotFoundError:
    ...
```

Python programmers usually prefer EAFP, for three reasons. The check and the action can
disagree: another program might delete the file *between* your `exists` check and your
`open` (a **race condition**), and only EAFP is safe against that. The check often can't
cover everything: a file can exist but be unreadable, or `text.isdecimal()` can be true for
`"٣"` while you meant ASCII digits. And the normal path, with no check in front of it,
reads more simply. LBYL is still right when failure is common and the check is cheap and
complete, such as `if key in d:` before using a dictionary.

:::example Asking until the answer is valid
**Problem.** Write `ask_int(prompt, low, high)` that keeps asking the user until they type
a whole number between `low` and `high`, then returns it.

**Plan.** Loop forever. Inside, `try` the conversion; on `ValueError`, explain and
`continue`. If the number is out of range, explain and continue. Otherwise `return`, which
also ends the loop. The `try` block holds only the conversion, the one line expected to
fail.

**Solution.**

```python run
def ask_int(prompt, low, high):
    while True:
        text = input(prompt)
        try:
            number = int(text)
        except ValueError:
            print(f"{text!r} isn't a whole number. Please try again.")
            continue
        if low <= number <= high:
            return number
        print(f"Please choose a number from {low} to {high}.")

age = ask_int("How old are you? ", 0, 130)
print("Next year you will be", age + 1)
```

**Check.** Run it and type `forty`, then `-3`, then `40`: you get two helpful messages and
then the answer `41`. Compare this with the `isdigit` check from *While loops*: `int` also
accepts `-3` and `" 40 "` (it ignores surrounding spaces), which `isdigit` would have
rejected, so EAFP accepts exactly what `int` understands and nothing less.
:::

## Mistakes that make errors worse

Catching exceptions badly is worse than not catching them at all, because the program
then goes on with wrong data and nobody knows. Learn to recognise these:

```python run
def risky_total(items):
    total = 0
    try:
        for x in items:
            total += x
    except:                  # BAD: a "bare" except catches absolutely everything
        pass                 # BAD: and silently ignores it
    return total

print(risky_total([1, 2, "3", 4]))   # prints 3: wrong, and no hint why
```

That function returned `3`, a wrong answer, with no warning: the `"3"` raised a
`TypeError`, the bare `except` swallowed it, and the loop stopped early. A crash would
have been *better*, because at least you'd know.

## Common mistakes

:::warning Exception traps
1. **Bare `except:`.** It catches everything, including `KeyboardInterrupt` when the user
   presses Ctrl+C to stop your program. Always name the types you expect.
2. **`except Exception: pass`.** Swallowing errors silently hides bugs. If you really must
   ignore an error, ignore one specific type, and leave a comment explaining why.
3. **A `try` block that's too big.** Wrapping fifty lines in one `try` with
   `except ValueError` catches `ValueError`s from places you never expected, and reports them
   wrongly. Keep `try` blocks to the lines that can fail in the way you're handling; use
   `else` for the rest.
4. **General before specific.** With `except Exception` above `except ValueError`, the
   second block never runs. Order from specific to general.
5. **Using a variable the `try` block never set.** If `value = int(text)` fails, `value`
   doesn't exist; using it after the `except` raises `NameError` (or
   `UnboundLocalError` inside a function). Return, continue or set a default in the `except`.
6. **Catching errors you can't handle.** If you can't do anything useful about an error
   where it happens, let it propagate to code that can.
:::

:::quiz Quick check
- q: "What does this program print?"
  code: |
    try:
        print("A")
        x = 1 / 0
        print("B")
    except ZeroDivisionError:
        print("C")
    else:
        print("D")
    finally:
        print("E")
  options: ["`A C E`", "`A B C E`", "`A C D E`", "`A E`"]
  answer: A
  solution: |
    1. `print("A")` runs: **A**.
    2. `1 / 0` raises `ZeroDivisionError`, so the rest of the `try` block, `print("B")`, is skipped.
    3. The matching `except` block runs: **C**.
    4. `else` runs only when there was no exception, so **D** is not printed.
    5. `finally` always runs: **E**.
    6. Output: A, C, E (each on its own line), option **A**. B wrongly runs the rest of the `try`; C wrongly runs `else`; D forgets the `except`.
- q: "Which `except` clauses would catch the exception raised by `[1, 2, 3][10]`? Select all that apply."
  type: multi
  options: ["`except IndexError:`", "`except LookupError:`", "`except KeyError:`", "`except Exception:`", "`except ValueError:`"]
  answer: [A, B, D]
  solution: |
    1. Indexing a list beyond its end raises `IndexError`.
    2. A: catches it directly.
    3. B: `IndexError` is a kind of `LookupError`, so the parent catches it.
    4. C: `KeyError` is a sibling of `IndexError`, not a parent, so it doesn't match.
    5. D: almost every exception, `IndexError` included, is below `Exception`.
    6. E: `ValueError` is a different branch of the tree.
    7. So the answer is **A, B and D**.
- q: "What does `f()` return?"
  code: |
    def f():
        try:
            return "try"
        finally:
            print("cleaning up")
  options: ["`'try'`, after printing `cleaning up`", "`None`, after printing `cleaning up`", "`'try'`, and nothing is printed", "It's a `SyntaxError`"]
  answer: A
  solution: |
    1. The `try` block executes `return "try"`. Python remembers the value `'try'`.
    2. Before the function actually returns, the `finally` block runs and prints `cleaning up`.
    3. The function then returns the remembered value, **`'try'`** (A).
    4. B is wrong because the return value is kept; C forgets that `finally` always runs; D is wrong because `try` with only `finally` is allowed.
- q: "Why is 'easier to ask forgiveness' (try to open the file, catch `FileNotFoundError`) safer than checking `os.path.exists` first?"
  options: ["The file could be deleted between the check and the `open`", "`os.path.exists` is slower than an exception", "`open` can't raise `FileNotFoundError` after a check", "`os.path.exists` only works on Windows"]
  answer: A
  solution: |
    1. With LBYL, the check and the action are two separate steps, and the world can change between them (a race condition).
    2. EAFP does the action itself and handles its failure, so there's no gap.
    3. So the answer is **A**. B isn't the reason (speed rarely matters here); C is false, which is exactly the problem; D is false, `os.path.exists` works everywhere.
:::

## Exercises

:::exercise [easy] Safe division
Write `safe_divide(a, b)` that returns `a / b`, or `None` if `b` is zero. Use `try` and
`except`, not an `if`.

```python starter
def safe_divide(a, b):
    # your code here
    pass
```

```python tests
assert safe_divide(10, 4) == 2.5
assert safe_divide(1, 0) is None
assert safe_divide(0, 5) == 0
```

:::solution
```python
def safe_divide(a, b):
    try:
        return a / b
    except ZeroDivisionError:
        return None
```
Only `ZeroDivisionError` is caught. If someone passes a string, the `TypeError` still
propagates, which is right: that's a bug in the caller, not a zero divisor, and hiding it
would make it harder to find.
:::
:::

:::exercise [easy] Text to number
Write `to_number(text)` that returns an `int` if the text is a whole number, otherwise a
`float` if it's a decimal number, otherwise `None`. Surrounding spaces are fine.

```python starter
def to_number(text):
    # your code here
    pass
```

```python tests
assert to_number("42") == 42 and type(to_number("42")) is int
assert to_number(" -3 ") == -3
assert to_number("2.5") == 2.5 and type(to_number("2.5")) is float
assert to_number("1e3") == 1000.0
assert to_number("ten") is None
assert to_number("") is None
```

:::hint
Try `int` first. In its `except ValueError`, try `float` in a second `try`.
:::

:::solution
```python
def to_number(text):
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return None
```
`int` and `float` are the real authorities on what counts as a number, and both ignore
surrounding whitespace. Trying `int` first keeps whole numbers as ints. Here
`except ValueError: pass` is an acceptable "ignore", because we deliberately move on to the
next attempt and the case is handled two lines later.
:::
:::

:::exercise [medium] Digging into nested data
Write `get_path(data, path, default=None)` that follows a list of keys and indexes into
nested dicts and lists, returning `default` if any step fails: a missing key, an index out
of range, or indexing into something that can't be indexed.

```python starter
def get_path(data, path, default=None):
    # your code here
    pass
```

```python tests
doc = {"user": {"name": "Amina", "phones": ["111", "222"]}, "count": 3}
assert get_path(doc, ["user", "name"]) == "Amina"
assert get_path(doc, ["user", "phones", 1]) == "222"
assert get_path(doc, ["user", "email"], "none") == "none", "missing key"
assert get_path(doc, ["user", "phones", 5]) is None, "index out of range"
assert get_path(doc, ["count", "x"]) is None, "an int can't be indexed"
assert get_path(doc, []) == doc
```

:::hint
Loop over the path, replacing `data` with `data[step]`. Which exceptions can that raise?
A missing key and a bad index share a parent; indexing an `int` raises a `TypeError`.
:::

:::solution
```python
def get_path(data, path, default=None):
    try:
        for step in path:
            data = data[step]
    except (LookupError, TypeError):
        return default
    return data
```
`LookupError` covers both `KeyError` and `IndexError`, and `TypeError` covers indexing
something like `3["x"]`. Real data, such as JSON from a web service, is often missing
pieces, and this function turns "a dozen `if` checks" into one clear statement.
:::
:::

:::exercise [medium] Load the good lines
Write `load_numbers(path)` that returns a tuple `(numbers, bad)`: the list of numbers (as
floats) on the lines of the file that hold one, and a list of the 1-based line numbers of
the non-blank lines that don't. If the file doesn't exist, return `([], [])`.

```python starter
def load_numbers(path):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
with open("data.txt", "w", encoding="utf-8") as f:
    f.write("1.5\nabc\n\n2\n3,5\n  4  \n")
assert load_numbers("data.txt") == ([1.5, 2.0, 4.0], [2, 5]), load_numbers("data.txt")
assert load_numbers("missing.txt") == ([], [])
```

:::hint
Use two `try` statements: an outer one around the `with open(...)` block for
`FileNotFoundError`, and an inner one around `float(text)` for `ValueError`. Skip blank
lines before trying to convert.
:::

:::solution
```python
def load_numbers(path):
    numbers, bad = [], []
    try:
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, start=1):
                text = line.strip()
                if not text:
                    continue
                try:
                    numbers.append(float(text))
                except ValueError:
                    bad.append(i)
    except FileNotFoundError:
        return [], []
    return numbers, bad
```
Two `try` statements with two different jobs: the outer one handles the whole file being
missing, the inner one a single bad line. The inner `try` contains just the conversion,
so an unexpected problem elsewhere would not be mistaken for a bad number.
:::
:::

:::exercise [hard] Which blocks ran?
Write `flow(action, log)` that calls `action()` inside a `try` statement with
`except ValueError`, `else` and `finally` blocks. Each part appends its name to the list
`log`: `"try"` before calling `action`, `"except"`, `"else"` or `"finally"` as they run. It
returns `"handled"` after a `ValueError` and `"ok"` after success. Any other exception must
propagate to the caller, after `"finally"` has been logged.

```python starter
def flow(action, log):
    # your code here
    pass
```

```python tests
def fine():
    return 1
def bad_value():
    raise ValueError("nope")
def bad_key():
    return {}["x"]

log = []
assert flow(fine, log) == "ok" and log == ["try", "else", "finally"], log
log = []
assert flow(bad_value, log) == "handled" and log == ["try", "except", "finally"], log
log = []
try:
    flow(bad_key, log)
    assert False, "a KeyError should have propagated"
except KeyError:
    pass
assert log == ["try", "finally"], log
```

:::hint
Use `return` statements in the `except` and `else` blocks. Remember that `finally` runs
before the function actually returns, and also when an exception passes through
uncaught.
:::

:::solution
```python
def flow(action, log):
    try:
        log.append("try")
        action()
    except ValueError:
        log.append("except")
        return "handled"
    else:
        log.append("else")
        return "ok"
    finally:
        log.append("finally")
```
The tests pin down the three rows of the flow table. On success, `else` runs and its
`return` is held while `finally` runs. On a `ValueError`, the `except` runs instead. On a
`KeyError`, neither matches, `finally` still runs, and the exception continues to the
caller, which is why the test catches it. Notice that the test itself uses `try`/`except`
to check that something *does* raise: that's how tests for errors are written, and you'll
use it again in the next lesson.
:::
:::

:::exercise [hard] Try again
Some operations fail now and then for reasons outside your control (a busy server, a
locked file). Write `retry(func, attempts, errors=(OSError,))` that calls `func()` up to
`attempts` times. It returns the result of the first call that doesn't raise one of the
`errors`. If every attempt fails, it re-raises the last exception. Exceptions not in
`errors` propagate at once, without retrying.

```python starter
def retry(func, attempts, errors=(OSError,)):
    # your code here
    pass
```

```python tests
calls = []
def flaky():
    calls.append(1)
    if len(calls) < 3:
        raise ConnectionError("server busy")    # a kind of OSError
    return "data"
assert retry(flaky, 5) == "data" and len(calls) == 3, len(calls)

calls.clear()
def always_busy():
    calls.append(1)
    raise TimeoutError("still busy")           # also an OSError
try:
    retry(always_busy, 4)
    assert False, "should re-raise after 4 attempts"
except TimeoutError:
    pass
assert len(calls) == 4, len(calls)

calls.clear()
def broken():
    calls.append(1)
    raise ValueError("a bug, not bad luck")
try:
    retry(broken, 4)
    assert False, "ValueError is not retried"
except ValueError:
    pass
assert len(calls) == 1, "other errors must not be retried"
```

:::hint
Loop `attempts` times. Inside, `try: return func()`. In `except errors as e:` remember
`e` in a variable `last`. After the loop, `raise last` re-raises the stored exception.
:::

:::solution
```python
def retry(func, attempts, errors=(OSError,)):
    last = None
    for _ in range(attempts):
        try:
            return func()
        except errors as e:
            last = e
    raise last
```
`except errors` works because `except` accepts a tuple of types held in a variable.
`return func()` inside the `try` ends the function at the first success. Exceptions not in
the tuple aren't caught, so they leave at once. After the last failure we write
`raise last`: you've used `raise` here for the first time, to throw a stored exception
again; the next lesson is all about raising. Real retry code also waits a little longer
after each failure (**exponential backoff**), so that a struggling server isn't hammered.
:::
:::

:::summary
- An **exception** is raised when something goes wrong; it **propagates** up through the calling functions until it's caught or ends the program with a traceback.
- Exception types form a **hierarchy**: catching a type also catches its descendants (`LookupError` catches `KeyError` and `IndexError`; `OSError` catches `FileNotFoundError`).
- `try`/`except Type as e:` handles one kind of error; several `except` blocks are tried top to bottom, so put specific types first; a tuple catches several types.
- `else` runs only if the `try` block raised nothing; `finally` always runs, even after `return` or an uncaught exception. `with` is `try`/`finally` in a package.
- Catch errors where you know what to do about them. Python favours EAFP (try it, handle failure) over LBYL (check first), which can suffer from race conditions.
- Keep `try` blocks small, name the exceptions you expect, and never silently swallow errors with a bare `except` or `except Exception: pass`.
:::
