---
title: "Debugging large programs"
minutes: 85
objectives:
  - "Trace a failure back through infected program state to the defect that caused it, using a hypothesis-driven method"
  - "Instrument a program with the `logging` module: loggers per module, levels, formats and handlers"
  - "Narrow a bug down by bisection: over the input with delta debugging, and over the history with `git bisect`"
  - "Read chained tracebacks, inspect the state at a crash post-mortem, and use assertions as tripwires"
---

The monthly sales report says the Europe region earned 18,240 riyals in November. The finance
team says it should be about 31,000. The report is produced by a pipeline of forty modules and
twenty thousand lines, written by six people over three years; it was right in October, and
212 commits have been made since. You cannot read twenty thousand lines, and stepping through
the pipeline in a debugger (se-170, lesson 5) would take a week. Debugging a program this size
is not about staring harder. It is about **searching**: cutting the space where the bug could
be in half, again and again, until it has nowhere left to hide. This lesson gives you the
tools for that search.

## Defect, infection, failure

Andreas Zeller's book *Why Programs Fail* separates three things that everyday speech calls
"the bug":

1. A **defect** (or **fault**) is a wrong piece of code: `rates.get(currency, 0)` where a
   missing currency should be an error.
2. When the defect runs, it may produce an **infection**: a wrong value in the program's state,
   such as an amount converted at a rate of 0.
3. The infection spreads through later computations until it causes a **failure**: a wrong
   result someone can see, like the report's total.

Debugging is following this **cause-effect chain** backwards: from the failure, to the
infected state that produced it, to the earlier state that infected *that*, until you reach the
line where correct state first became wrong. That line is the defect. In a large program the
chain can pass through many modules, and the defect is usually far from where the failure
shows.

The method from se-170 still applies, but each step now needs a tool that scales:

| Step | In a small program | In a large program |
|---|---|---|
| reproduce | run it | capture the exact input, version, configuration and environment; make it deterministic |
| simplify | delete lines by hand | **delta debugging** over the input; **bisection** over the history |
| observe | `print` and the debugger | **logging** left in the code permanently; post-mortem inspection |
| hypothesise and test | one guess at a time | write each hypothesis down; test the one that halves the search |
| fix and guard | fix, rerun | fix the defect (not the symptom), add a regression test, look for the same defect elsewhere |

:::tip Keep a debugging log
For any bug that takes more than half an hour, keep a plain text file: each hypothesis, the
experiment, and the result. It stops you repeating experiments, it shows you when you are going
in circles, and it becomes the explanation in the commit message and the bug report.
:::

## Logging instead of print

`print` statements are added to hunt one bug and deleted afterwards, so the next bug starts
from nothing. **Logging** keeps permanent, switchable instrumentation in the code. Python's
standard `logging` module gives every message a **level** of importance:

| Level | Use it for |
|---|---|
| `DEBUG` | detailed internal state, useful only when hunting a bug |
| `INFO` | normal milestones: "loaded 3,412 orders" |
| `WARNING` | something unexpected that the program handled: "unknown currency ' EUR', using 0" |
| `ERROR` | an operation failed |
| `CRITICAL` | the program cannot continue |

You choose at run time which levels to show, so the `DEBUG` messages cost almost nothing in
normal running and are one setting away when you need them. Three habits make logging work
in a large program:

* **One logger per module**, created with `logging.getLogger(__name__)`. Messages are then
  labelled with the module they came from, and you can turn up the detail for one module only.
* **Configure once, at the entry point** of the program (`logging.basicConfig(...)` in the
  `main` function), never inside library modules.
* **Pass values as arguments**: `log.debug("rate for %s is %s", cur, rate)`. The string is only
  built if the message will actually be shown.

```python run
import logging, sys

logging.basicConfig(stream=sys.stdout, level=logging.DEBUG, force=True,
                    format="%(levelname)-7s %(name)s: %(message)s")
log = logging.getLogger("sales.convert")

RATES_TO_SAR = {"SAR": 1.0, "EUR": 4.05, "USD": 3.75}

def to_sar(amount, currency):
    rate = RATES_TO_SAR.get(currency, 0)              # the defect: a silent default
    if rate == 0:
        log.warning("unknown currency %r; amount %s counted as 0", currency, amount)
    log.debug("%s %s -> %s SAR", amount, currency, amount * rate)
    return amount * rate

orders = [(1200, "EUR"), (800, " EUR"), (950, "EUR"), (300, "USD")]
total = sum(to_sar(a, c) for a, c in orders)
logging.getLogger("sales.report").info("total %.2f SAR from %d orders", total, len(orders))

print("--- now only warnings and above ---")
logging.getLogger("sales").setLevel(logging.WARNING)   # quieten the whole 'sales' family
total = sum(to_sar(a, c) for a, c in orders)
```

The warning points straight at the infection: an order whose currency is `' EUR'`, with a
leading space, converted at a rate of 0. That is the kind of clue that turns a week of
searching into ten minutes. The logger names form a hierarchy (`sales.convert` is a child of
`sales`), so one `setLevel` on `sales` changed every module in the package.

:::note Where log messages go
A logger passes each message to **handlers**, which decide where it goes: the screen
(`StreamHandler`), a file (`FileHandler`), a file that starts afresh each day
(`TimedRotatingFileHandler`), or a central log service. A **formatter** decides what each line
looks like; in production you usually add `%(asctime)s` for the time. Large systems often log
in a structured format such as JSON, one object per line, so that a tool can search for "every
warning about currency in the last hour".
:::

## Bisecting the input: delta debugging

The bug report says "the importer crashes on this file", and the file has 200,000 lines. The
first job is to **simplify** the failing input: find a small piece of it that still fails. The
simplest version is **bisection**: try the first half; if it still fails, keep it; otherwise
try the second half. But a failure may need two lines that sit in different halves, and then
neither half fails on its own.

**Delta debugging**, by Andreas Zeller and Ralf Hildebrandt (2002), handles that case. Its
algorithm, called **ddmin**, splits the input into `n` chunks and tries two things for each
chunk: keeping *only* that chunk, and keeping *everything except* that chunk. If either still
fails, it continues from that smaller input. If neither does, it splits more finely (doubling
`n`). It ends with a **1-minimal** input: removing any single element makes the failure go
away.

```python run
import math

def ddmin(items, fails):
    """Shrink a failing list of items until removing any one item makes it pass."""
    n = 2
    while len(items) >= 2:
        size = math.ceil(len(items) / n)
        chunks = [items[i:i + size] for i in range(0, len(items), size)]
        for i, chunk in enumerate(chunks):
            rest = [x for j, c in enumerate(chunks) if j != i for x in c]
            if fails(chunk):                 # one chunk alone still fails
                items, n = chunk, 2
                break
            if fails(rest):                  # dropping this chunk still fails
                items, n = rest, max(n - 1, 2)
                break
        else:                                # nothing could be dropped at this granularity
            if n >= len(items):
                break
            n = min(2 * n, len(items))
    return items

# A failure that needs TWO particular items together.
data = list(range(100))
fails = lambda xs: 13 in xs and 87 in xs
print("1-minimal failing input:", ddmin(data, fails))
```

Plain halving would get stuck at once here (neither half contains both 13 and 87), but ddmin
finds the pair. The same algorithm works on lines of a file, characters of a string, commits,
configuration options, or the list of changes between a working and a broken version.

:::example Shrink a crashing data file
**Problem.** An importer that totals `name;quantity;price` lines crashes on a 200-line file.
Find the smallest part of the file that still makes it crash.

**Plan.** Treat the file as a list of lines and write `fails(lines)`, which runs the importer on
those lines and reports whether it crashed. Count how many times ddmin runs the importer, since
on a real program each run might take seconds.

**Solution.**

1. Build (here, simulate) the input and confirm that the whole file fails.
2. Wrap the importer in a `fails` function that catches the crash and counts the runs.
3. Run ddmin and read the result.

```python run
import math, random

def ddmin(items, fails):
    n = 2
    while len(items) >= 2:
        size = math.ceil(len(items) / n)
        chunks = [items[i:i + size] for i in range(0, len(items), size)]
        for i, chunk in enumerate(chunks):
            rest = [x for j, c in enumerate(chunks) if j != i for x in c]
            if fails(chunk):
                items, n = chunk, 2
                break
            if fails(rest):
                items, n = rest, max(n - 1, 2)
                break
        else:
            if n >= len(items):
                break
            n = min(2 * n, len(items))
    return items

def import_total(lines):
    total = 0
    for line in lines:
        name, qty, price = line.split(";")
        total += int(qty) * float(price)
    return total

rng = random.Random(4)
lines = [f"item{i};{rng.randint(1, 9)};{rng.randint(1, 99)}.{rng.randint(0, 99):02d}" for i in range(200)]
lines[137] = "widget;3;1.299,00"            # one line, written by a European spreadsheet

runs = 0
def fails(ls):
    global runs
    runs += 1
    try:
        import_total(ls)
        return False
    except Exception:
        return True

print("whole file fails:", fails(lines))
print("minimal input:", ddmin(lines, fails))
print("importer runs:", runs)
```

4. The result is a single line, `widget;3;1.299,00`, found in about a dozen runs instead of 200.
   The price uses a comma as the decimal separator and a dot to group thousands, and
   `float("1.299,00")` raises `ValueError`.

**Check.** One line on its own reproduces the crash, so this is the input for the regression
test. The deeper question is what the importer *should* do with such a line: reject it with a
message naming the line number, or understand the format. That is a decision for the
specification, and debugging has made the question precise.
:::

## Bisecting the history: `git bisect`

When something worked in October and fails in November, the defect is in one of the commits in
between. If you can test any version in a few minutes, **binary search over the history** finds
the first bad commit with about $\log_2 n$ tests: 212 commits need at most 8. Git automates the
bookkeeping with `git bisect` (se-170 lesson 5 introduced the idea):

```text
$ git bisect start
$ git bisect bad                       # the current version is broken
$ git bisect good v2.3                 # the October release was fine
Bisecting: 105 revisions left to test after this (roughly 7 steps)
[3f2a9c1] Cache exchange rates per day
$ python -m pytest tests/test_report.py -q
1 failed in 0.41s
$ git bisect bad
Bisecting: 52 revisions left to test after this (roughly 6 steps)
...
a41be07 is the first bad commit
    Strip spaces from region names only, not currencies
$ git bisect reset                     # go back to where you started
```

(The output is abridged.) Even better, `git bisect run python -m pytest tests/test_report.py -q`
runs the test at every step for you, using its exit status as good or bad: you go and make tea
while Git finds the commit. Two things make bisection work well: a **reliable test** for the
bug (a flaky test sends the search the wrong way), and a history of **small commits that each
work**, which is one more reason for the habits from se-170. A first bad commit of five lines
tells you almost exactly where the defect is; one of 3,000 lines only tells you it is somewhere
in a bad week.

The same search works on anything ordered: versions of a dependency, dates of the input data,
or settings of a configuration flag.

:::example Find the first bad version
**Problem.** Simulate a history of 212 versions in which version 151 introduced a bug, and find
it with as few tests as possible.

**Plan.** The versions are ordered and "bad" is monotone: every version after the first bad one
is also bad. Keep an interval `(good, bad]` that must contain the first bad version, and test
its midpoint.

**Solution.**

1. Start with `good = 0` (a version known to work, before the first) and `bad = 212`.
2. Test the midpoint. If it is bad, the first bad version is at or before it, so move `bad`
   there; otherwise move `good` there.
3. Stop when `bad = good + 1`: `bad` is the first bad version.

```python run
FIRST_BAD = 151                       # unknown to the search
tests_run = []

def is_bad(version):
    tests_run.append(version)
    return version >= FIRST_BAD

def first_bad(good, bad, is_bad):
    """Invariant: version `good` works and version `bad` is broken."""
    while bad - good > 1:
        mid = (good + bad) // 2
        if is_bad(mid):
            bad = mid
        else:
            good = mid
    return bad

print("first bad version:", first_bad(0, 212, is_bad))
print("versions tested:", tests_run, f"({len(tests_run)} tests)")
```

**Check.** Eight tests found version 151, and $\lceil \log_2 212 \rceil = 8$. The comment states
the loop invariant (lesson 1): because version `good` always works and version `bad` is always
broken, when they are adjacent, `bad` must be the first broken one.
:::

## Reading the evidence

### Chained tracebacks

In a large program an exception often passes through several layers, and each layer may
translate it into its own terms. Python keeps the whole story. Writing
`raise NewError(...) from original` records the original exception as the new one's
**cause** (its `__cause__` attribute), and the traceback shows both, joined by *"The above
exception was the direct cause of the following exception"*. Read the *last* traceback to
see what failed at the top, and the *first* to see where it started.

```python run
import traceback

class ConfigError(Exception):
    pass

def parse_port(text):
    return int(text)

def load_config(lines):
    config = {}
    for number, line in enumerate(lines, start=1):
        key, value = line.split("=")
        try:
            config[key.strip()] = parse_port(value.strip()) if key.strip() == "port" else value.strip()
        except ValueError as e:
            raise ConfigError(f"line {number}: bad value for {key.strip()!r}") from e
    return config

try:
    load_config(["host = example.org", "port = 80a"])
except ConfigError as e:
    traceback.print_exc(file=__import__("sys").stdout)
    print("cause:", repr(e.__cause__))
```

The top-level error says *where in the user's file* the problem is (line 2); the cause says
*what* went wrong underneath. Translating exceptions this way, with `from`, keeps both, whereas
catching and raising a new exception without `from` (or worse, catching and ignoring) destroys
the evidence.

### Post-mortem: the state at the crash

When a long job crashes after an hour, you want the values of the variables at that moment,
not a rerun. Every exception carries its traceback (`e.__traceback__`), a linked list of frames
from the outermost call to the one that raised, and each frame keeps its local variables. This
is what `pdb.post_mortem()` and pytest's detailed failure reports show you; you can read them
yourself too:

```python run
def mean_speed(trips):
    return sum(distance / hours for distance, hours in trips) / len(trips)

def weekly_report(log):
    week = [trip for trip in log if trip[0] > 0]
    return round(mean_speed(week), 1)

try:
    weekly_report([(120, 1.5), (0, 0.2), (80, 0), (60, 1.0)])
except ZeroDivisionError as e:
    tb = e.__traceback__.tb_next          # skip this top-level frame; start at the call
    while tb is not None:
        frame = tb.tb_frame
        shown = {k: v for k, v in frame.f_locals.items() if not k.startswith(".")}
        print(f"{frame.f_code.co_name:>14}, line {tb.tb_lineno}: {shown}")
        tb = tb.tb_next
```

The innermost frame (the generator expression inside `mean_speed`) shows
`distance = 80, hours = 0`: a trip with zero hours. The frames above show that `trips` and
`week` still contain it, so the filter in `weekly_report` (which removes trips
with zero *distance*) is where correct state should have been protected. In a real crash you
would get the same view with `python -m pdb script.py`, which enters post-mortem debugging
automatically, or by calling `pdb.post_mortem()` in an `except` block.

### Assertions as tripwires

When you know the failure but not where the infection starts, add assertions about what must be
true at the boundaries between stages: "every amount is non-negative after conversion", "every
date is in November after filtering". Run again. The *first* assertion that fails is right after
the infection, which halves the chain each time you add one in the middle. This is bisection
again, this time over the **program's execution**. Assertions that turn out to be useful can stay
in the code as permanent contracts (lesson 1).

## When the bug will not hold still

Some bugs vanish when you look at them. Heisenbugs (named after Heisenberg's uncertainty
principle) change when you add a `print` or run under the debugger, usually because of timing,
uninitialised state, or memory corruption in native code. Other bugs appear only on one
machine. The cure is always the same: find the **hidden input** and control it.

| Hidden input | How to control it |
|---|---|
| randomness | seed it, and log the seed |
| time and time zone | inject the clock (lesson 2); log timestamps in UTC |
| order of a `set` or of files in a folder | sort explicitly |
| versions of Python and libraries | pin them (`requirements.txt` with exact versions); log them at startup |
| environment variables, locale, current folder | log them; set them explicitly in tests |
| concurrency and timing | reduce to one thread to confirm; add logging with thread names |

Two last techniques cost nothing. **Rubber-duck debugging**, from *The Pragmatic Programmer*:
explain the code, line by line, to someone (or a rubber duck). Saying "and here `week` contains
only valid trips, because..." is often the moment you notice it does not. And **time-box**: if a
hypothesis has not paid off in an hour, step back, re-read your debugging log, and question the
assumption you have not tested ("the input file is the one I think it is").

After the fix, ask one more question: **where else** does this defect exist? A bug from
`rates.get(currency, 0)` probably has siblings wherever someone used a silent default. Search
for the pattern and fix them all, each with a test.

:::warning Common mistakes
1. **Fixing the symptom.** Clamping a negative total to zero makes the report look plausible and
   hides the infection. Follow the chain back to the first wrong value.
2. **Changing several things at once.** If you change three things and the bug disappears, you
   do not know which change fixed it, or whether one of them only hid it. One experiment at a
   time.
3. **Bisecting with a flaky test.** One wrong "good" sends the search into the wrong half and it
   confidently reports the wrong commit. Make the test reliable first.
4. **Silent defaults and swallowed exceptions.** `dict.get(key, 0)`, `except: pass` and
   `except Exception: return None` turn loud, local failures into quiet infections that surface
   far away. Fail loudly, or at least log a warning.
5. **`logging.basicConfig` in library code**, or `print` mixed with logging. Configure logging
   once at the program's entry point; libraries only create loggers.
6. **Building log strings eagerly**: `log.debug(f"state {expensive()}")` runs `expensive()` even
   when debug messages are off. Pass arguments, or check `log.isEnabledFor(logging.DEBUG)`.
7. **Raising a new exception without `from`** (or catching and ignoring), which throws away the
   original traceback.
:::

:::quiz Quick check
- q: "A function uses `rates.get(currency, 0)`. A misspelt currency makes one order worth 0, and the monthly total is too low. In Zeller's terms, what is the zero-valued order?"
  options: ["The defect", "An infection", "The failure", "A regression test"]
  answer: B
  solution: |
    1. The **defect** is the code `rates.get(currency, 0)`; the **failure** is the visible wrong total.
    2. The wrong value sitting in the program's state between them, the order converted to 0, is an **infection**: **B**.
    3. D is the cure, not part of the chain.
- q: "You have 1,000 commits between a good and a bad version, and a reliable test. About how many test runs does `git bisect` need?"
  options: ["About 10", "About 32", "About 500", "1,000"]
  answer: A
  solution: |
    1. Each test halves the range of candidate commits.
    2. $2^{10} = 1024 \ge 1000$, so about **10** tests suffice: **A**.
    3. B is $\sqrt{1000}$, which has no role here; C and D are what a linear search would need on average and at worst.
- q: "Which logging call is best inside a library module, for detail that is only useful when hunting a bug?"
  options: ["`print(f\"rate is {rate}\")`", "`logging.basicConfig(level=logging.DEBUG)` followed by `logging.debug(...)`", "`log = logging.getLogger(__name__)` at the top, then `log.debug(\"rate is %s\", rate)`", "`log.error(\"rate is %s\", rate)`"]
  answer: C
  solution: |
    1. A per-module logger, created with `getLogger(__name__)`, lets the application choose how much detail each module shows; `DEBUG` is the right level for hunting detail; passing `rate` as an argument avoids building the string when debug output is off: **C**.
    2. A cannot be switched off. B configures logging from inside a library, overriding the application's choices. D uses the wrong level: this is not an error.
- q: "Which of these are hidden inputs that can make a bug appear on one machine but not another? Select all that apply."
  type: multi
  options: ["The installed version of a library", "The time zone", "The order in which files are listed in a folder", "The names of local variables"]
  answer: [A, B, C]
  solution: |
    1. A: a different library version can behave differently; pin versions.
    2. B: date calculations can change with the time zone; inject the clock and work in UTC.
    3. C: folder listings are not guaranteed to come in a fixed order; sort them.
    4. D: renaming a local variable does not change what the program does on different machines.
    5. So **A, B and C**.
:::

## Exercises

:::exercise [easy] First bad version
Write `first_bad(n, is_bad)` that returns the first bad version among versions `1` to `n`, given
that version `n` is bad and that once a version is bad, all later ones are too. Use binary
search: the tests check that you call `is_bad` at most 11 times for `n = 1000`.

```python starter
def first_bad(n, is_bad):
    # your code here
    pass
```

```python tests
for target in [1, 2, 499, 500, 777, 1000]:
    calls = []
    def is_bad(v, target=target):
        calls.append(v)
        return v >= target
    assert first_bad(1000, is_bad) == target, f"expected {target}"
    assert len(calls) <= 11, f"{len(calls)} calls for target {target}: use binary search"
assert first_bad(1, lambda v: True) == 1
```

:::hint
Keep `good = 0` (an imaginary version before the first, which counts as good) and `bad = n`.
While they are more than 1 apart, test the middle and move one end to it.
:::

:::solution
```python
def first_bad(n, is_bad):
    good, bad = 0, n          # invariant: good is good (or before the start), bad is bad
    while bad - good > 1:
        mid = (good + bad) // 2
        if is_bad(mid):
            bad = mid
        else:
            good = mid
    return bad
```
Each test halves the interval `(good, bad]`, so `n = 1000` needs at most
$\lceil \log_2 1000 \rceil = 10$ tests. Starting `good` at 0 means version 1 can be the answer
without a special case, and we never test `n` because we already know it is bad.
:::
:::

:::exercise [easy] A call tracer
Write a decorator factory `traced(record)` that appends a tuple `(function name, args, result)`
to the list `record` every time the decorated function returns. If the function raises, append
`(function name, args, the exception's class name)` instead and re-raise.

```python starter
import functools

def traced(record):
    # your code here
    pass
```

```python tests
log = []

@traced(log)
def area(w, h):
    return w * h

@traced(log)
def ratio(a, b):
    return a / b

assert area(3, 4) == 12
assert ratio(1, 2) == 0.5
try:
    ratio(1, 0)
except ZeroDivisionError:
    pass
else:
    raise AssertionError("the exception must be re-raised")
assert log == [("area", (3, 4), 12), ("ratio", (1, 2), 0.5), ("ratio", (1, 0), "ZeroDivisionError")], log
assert area.__name__ == "area"
```

:::solution
```python
import functools

def traced(record):
    def decorate(func):
        @functools.wraps(func)
        def wrapper(*args):
            try:
                result = func(*args)
            except Exception as e:
                record.append((func.__name__, args, type(e).__name__))
                raise
            record.append((func.__name__, args, result))
            return result
        return wrapper
    return decorate
```
A bare `raise` inside `except` re-raises the same exception with its original traceback, so the
tracer observes without changing behaviour. Tracing every call into a list is a cheap way to see
the path a large program took before failing; in real code you would send these records to a
logger at `DEBUG` level instead of a list.
:::
:::

:::exercise [medium] A logger you can test
Write `make_logger(name, stream)` that returns the logger called `name`, set to level `DEBUG`,
with exactly one handler that writes to `stream` using the format `"%(levelname)s:%(name)s:%(message)s"`,
and with `propagate` set to `False` so messages are not also passed to the root logger. Calling
it twice with the same name must not add a second handler.

```python starter
import logging

def make_logger(name, stream):
    # your code here
    pass
```

```python tests
import io, logging
buf = io.StringIO()
log = make_logger("app.db", buf)
log.debug("connecting to %s", "orders.db")
log.warning("slow query: %d ms", 950)
log = make_logger("app.db", buf)          # second call: no duplicate lines
log.info("done")
assert buf.getvalue().splitlines() == [
    "DEBUG:app.db:connecting to orders.db",
    "WARNING:app.db:slow query: 950 ms",
    "INFO:app.db:done",
], buf.getvalue()
assert len(logging.getLogger("app.db").handlers) == 1
```

:::hint
`logging.getLogger(name)` always returns the same object for the same name, so handlers added
in the first call are still there in the second. Remove the old handlers first
(`for h in list(log.handlers): log.removeHandler(h)`), or only add one when `log.handlers` is
empty. `logging.StreamHandler(stream)` and `logging.Formatter(fmt)` do the rest.
:::

:::solution
```python
import logging

def make_logger(name, stream):
    log = logging.getLogger(name)
    log.setLevel(logging.DEBUG)
    for old in list(log.handlers):
        log.removeHandler(old)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
    log.addHandler(handler)
    log.propagate = False
    return log
```
Loggers are shared, process-wide objects, which is why the duplicate-handler bug is so common:
every call to a careless setup function adds another handler, and every message appears twice,
then three times. Replacing the handlers makes the function **idempotent** (lesson 3). Logging
to a `StringIO` like this is also how you test that code logs the right warnings.
:::
:::

:::exercise [medium] Translate errors, keep the cause
Write `parse_settings(lines)` that turns lines like `"timeout = 30"` into a dictionary
`{"timeout": 30}` (keys stripped, values converted with `int`). Blank lines are skipped. A line
without `=`, or with a value that is not an integer, must raise `SettingsError` whose message
contains `"line N"` (N counted from 1), raised **from** the original exception so that
`__cause__` is set.

```python starter
class SettingsError(Exception):
    pass

def parse_settings(lines):
    # your code here
    pass
```

```python tests
assert parse_settings(["timeout = 30", "", "retries=3"]) == {"timeout": 30, "retries": 3}
for bad, n in [(["a = 1", "b = x"], 2), (["oops"], 1), (["a=1", "", "c"], 3)]:
    try:
        parse_settings(bad)
    except SettingsError as e:
        assert f"line {n}" in str(e), f"message should mention line {n}: {e}"
        assert e.__cause__ is not None, "raise ... from the original exception"
    else:
        raise AssertionError(f"{bad} should raise SettingsError")
```

:::hint
`key, value = line.split("=")` raises `ValueError` when there is no `=` (too few values to
unpack), and `int("x")` raises `ValueError` too, so one `try` around both, with
`except ValueError as e: raise SettingsError(...) from e`, handles both.
:::

:::solution
```python
class SettingsError(Exception):
    pass

def parse_settings(lines):
    settings = {}
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            key, value = line.split("=")
            settings[key.strip()] = int(value)
        except ValueError as e:
            raise SettingsError(f"line {number}: cannot parse {line!r}") from e
    return settings
```
The `SettingsError` speaks the user's language (which line of *their* file is wrong) while the
chained `ValueError` keeps the technical detail for whoever debugs it. `int` accepts surrounding
spaces, so `" 30"` needs no `strip`. Counting lines with `enumerate(..., start=1)` matches how
editors number lines.
:::
:::

:::exercise [hard] Delta debugging
Write `ddmin(items, fails)` that takes a list for which `fails(items)` is true and returns a
**1-minimal** failing sub-list: one that still fails, but for which removing any single element
makes `fails` false. Keep the items in their original order. Follow the algorithm in the lesson
(try each chunk alone, then each complement; otherwise double the number of chunks).

```python starter
import math

def ddmin(items, fails):
    # your code here
    pass
```

```python tests
def check(items, fails):
    out = ddmin(items, fails)
    assert fails(out), f"{out} must still fail"
    for i in range(len(out)):
        assert not fails(out[:i] + out[i + 1:]), f"{out}: removing index {i} still fails"
    assert out == [x for x in items if x in out], "keep the original order"
    return out

assert check(list(range(50)), lambda xs: 37 in xs) == [37]
assert check(list(range(64)), lambda xs: 5 in xs and 60 in xs) == [5, 60]
assert check(list("debugging is fun"), lambda xs: xs.count("g") >= 3) == ["g", "g", "g"]
check(list(range(30)), lambda xs: sum(xs) > 100)
```

:::hint
Split into `n` chunks of size `ceil(len(items) / n)`. For each chunk, if `fails(chunk)`, continue
with that chunk and `n = 2`; else if `fails(complement)`, continue with the complement and
`n = max(n - 1, 2)`. If no chunk or complement fails: stop when `n >= len(items)` (every single
element has been tried as a chunk), otherwise double `n`, capped at `len(items)`.
:::

:::solution
```python
import math

def ddmin(items, fails):
    n = 2
    while len(items) >= 2:
        size = math.ceil(len(items) / n)
        chunks = [items[i:i + size] for i in range(0, len(items), size)]
        for i, chunk in enumerate(chunks):
            rest = [x for j, c in enumerate(chunks) if j != i for x in c]
            if fails(chunk):
                items, n = chunk, 2
                break
            if fails(rest):
                items, n = rest, max(n - 1, 2)
                break
        else:
            if n >= len(items):
                break
            n = min(2 * n, len(items))
    return items
```
When `n` equals `len(items)`, every chunk is a single element and every complement is "the list
minus one element"; if none of those complements fails, the list is 1-minimal by definition,
which is exactly when the loop stops. Building chunks and complements by slicing keeps the
original order. Each successful step makes the list shorter, so the loop always ends.
:::
:::

:::exercise [hard] Locals at the crash
Write `locals_at_crash(func, *args)` that calls `func(*args)`. If it returns normally, return
`None`. If it raises, return a list with one `(function name, locals)` pair for each frame in the
exception's traceback, from the outermost call inside `func` to the frame that raised, **leaving
out** the frame of `locals_at_crash` itself. `locals` is a plain dictionary copy of the frame's
local variables.

```python starter
def locals_at_crash(func, *args):
    # your code here
    pass
```

```python tests
def inner(values, k):
    scale = 10
    return values[k] * scale

def outer(values):
    total = 0
    for k in range(len(values) + 1):
        total += inner(values, k)
    return total

frames = locals_at_crash(outer, [1, 2])
assert [name for name, _ in frames] == ["outer", "inner"], frames
assert frames[0][1]["total"] == 30 and frames[0][1]["k"] == 2
assert frames[1][1] == {"values": [1, 2], "k": 2, "scale": 10}
assert locals_at_crash(outer, []) is not None
assert locals_at_crash(len, [1]) is None
```

:::hint
Catch the exception as `e` and walk `tb = e.__traceback__` with `tb = tb.tb_next`. The first
entry is the frame of `locals_at_crash` (the `try` block that called `func`), so skip it:
start from `e.__traceback__.tb_next`. Each `tb.tb_frame.f_code.co_name` is a function name and
`dict(tb.tb_frame.f_locals)` a copy of its locals.
:::

:::solution
```python
def locals_at_crash(func, *args):
    try:
        func(*args)
    except Exception as e:
        frames = []
        tb = e.__traceback__.tb_next          # skip our own frame
        while tb is not None:
            frame = tb.tb_frame
            frames.append((frame.f_code.co_name, dict(frame.f_locals)))
            tb = tb.tb_next
        return frames
    return None
```
A traceback is a linked list of entries, one per frame the exception passed through, starting
where it was caught and ending where it was raised. The frames are kept alive with all their
locals, which is how post-mortem debuggers can show you the state of every function at the
moment of the crash. Here `outer` crashed on its third pass, `k = 2`, when `inner` indexed past
the end of a two-element list. (`len([1])` succeeds, so that call returns `None`.)
:::
:::

:::summary
- A **defect** in the code creates an **infection** in the program's state, which spreads until it causes a visible **failure**; debugging follows that chain backwards to the first wrong state.
- Large programs need search, not staring: reproduce deterministically, simplify, observe, test one hypothesis at a time, fix the defect, add a regression test, and look for siblings.
- **Logging** is permanent, switchable instrumentation: one logger per module with `getLogger(__name__)`, levels from `DEBUG` to `CRITICAL`, configuration once at the entry point, arguments passed lazily.
- **Bisection** is the master technique: over the input (**delta debugging**, which finds 1-minimal failing inputs even when two parts interact), over the history (`git bisect`, about $\log_2 n$ tests), and over the execution (assertions between stages).
- Chained exceptions (`raise ... from e`) keep the original cause; a traceback keeps every frame's local variables for post-mortem inspection.
- Bugs that vanish or appear on one machine have **hidden inputs** (randomness, time, ordering, versions, environment); find them and control them.
:::
