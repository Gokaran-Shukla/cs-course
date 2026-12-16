---
title: "Testing strategies"
minutes: 80
objectives:
  - "Distinguish unit, integration and end-to-end tests, and decide how many of each a project needs"
  - "Choose test inputs systematically with equivalence partitioning and boundary value analysis"
  - "Replace slow or unpredictable dependencies with stubs, fakes, mocks and spies by injecting them"
  - "Measure how good a test suite is with line coverage and mutation testing, and explain the limits of each"
---

A library system has 40 tests and every one of them passes. Then a reader born in 1900 is
told they owe a fine for a book they returned on time, because the system thinks 1900 was a
leap year. Nobody wrote a bad test; they just never wrote the test that mattered. "All tests
pass" tells you only that the code does what the tests check, so the real questions are:
*which* tests should you write, at which level, with which inputs, and how can you tell
whether your suite would actually notice a bug? In se-170 you learnt to write tests with
pytest. This lesson is about **testing strategy**: choosing tests so that a passing suite
means something.

:::note Where to try this
On your own machine you would run the tests in this lesson with pytest. On this page, the
green boxes use plain `assert` and a few lines of runner code, which is all pytest does
underneath.
:::

## Unit, integration and end-to-end tests

Tests differ in how much of the system they exercise at once.

* A **unit test** checks one small piece, usually a function or a class, on its own. It
  runs in milliseconds and, when it fails, points at a few lines of code.
* An **integration test** checks that several pieces work *together*: your parser with the
  real file system, your code with a real database, two modules through the interface
  between them. Many bugs live in the seams, where each side made a different assumption
  (one module sends dates as `"2026-12-16"`, the other expects `"16/12/2026"`).
* An **end-to-end test** (or **system test**) drives the whole program the way a user would:
  run the command-line tool with arguments, click through the web page, and check the
  output. It gives the most confidence that the product works, but it is slow, needs the
  whole environment set up, and when it fails it does not tell you where.

Mike Cohn's **test pyramid** is a rule of thumb for the mix: many unit tests at the base, a
smaller layer of integration tests, and a few end-to-end tests at the top.

```text
           /\          few: slow, broad, brittle, high confidence
          /E2E\
         /------\
        /  inte- \     some: real components together
       / gration  \
      /------------\
     /  unit tests  \  many: fast, focused, precise failures
    /________________\
```

The pyramid is a guide, not a law. A small script that glues two libraries together has
little logic of its own, so most of its risk is in the seams and integration tests matter
most. What the pyramid warns against is the **ice-cream cone**: a suite made mostly of slow
end-to-end tests, which takes an hour to run and so is run rarely.

Here is the same feature tested at two levels. The unit test checks the calculation with
plain values. The integration test writes a real file, runs the reading *and* the
calculation together, and checks the written report: it would catch an encoding bug or a
wrong column that the unit test cannot see.

```python run
import os, tempfile

def total_by_city(rows):
    """Unit under test: sum the amounts for each city."""
    totals = {}
    for city, amount in rows:
        totals[city] = totals.get(city, 0) + amount
    return totals

def make_report(in_path, out_path):
    """Reads a CSV of city,amount lines and writes city=total lines, sorted by city."""
    with open(in_path, encoding="utf-8") as f:
        rows = [(c.strip(), float(a)) for c, a in (line.split(",") for line in f if line.strip())]
    with open(out_path, "w", encoding="utf-8") as f:
        for city, total in sorted(total_by_city(rows).items()):
            f.write(f"{city}={total:g}\n")

# Unit test: no files, just values.
assert total_by_city([("Jeddah", 5), ("Thuwal", 2), ("Jeddah", 1)]) == {"Jeddah": 6, "Thuwal": 2}

# Integration test: real files in a temporary folder that is deleted afterwards.
with tempfile.TemporaryDirectory() as folder:
    src, dst = os.path.join(folder, "in.csv"), os.path.join(folder, "out.txt")
    with open(src, "w", encoding="utf-8") as f:
        f.write("Thuwal, 2\n\nJeddah,5\nJeddah, 1.5\n")
    make_report(src, dst)
    with open(dst, encoding="utf-8") as f:
        report = f.read()
assert report == "Jeddah=6.5\nThuwal=2\n", repr(report)
print("unit and integration tests passed")
```

## Choosing inputs: partitions and boundaries

You cannot test every input, so you choose a few that stand for all the others. Two
classic techniques make the choice systematic.

**Equivalence partitioning** divides the inputs into **partitions**: groups the
specification treats the same way. If the code is right for one member of a partition, it is
probably right for all of them, so one test per partition is the minimum. Remember to
include the partitions of *invalid* input too.

**Boundary value analysis** adds tests at the edges of each partition, because that is where
off-by-one mistakes live: `<` written for `<=`, a range that stops one early. For a partition
running from `lo` to `hi`, test `lo` and `hi` themselves and the values just outside,
`lo - 1` and `hi + 1`.

Take a cinema's rule: children under 5 go free, ages 5 to 17 pay 5, adults 18 to 64 pay 10,
and people aged 65 or over pay 6. A negative age is an error.

| Partition | Range | One typical value | Boundaries to test |
|---|---|---|---|
| invalid | age < 0 | -10 | -1 |
| free | 0 to 4 | 2 | 0, 4 |
| child | 5 to 17 | 11 | 5, 17 |
| adult | 18 to 64 | 40 | 18, 64 |
| senior | 65 and over | 80 | 65 |

Thirteen inputs instead of infinitely many, and every boundary in the rule is tested from
both sides.

:::example Boundary tests find an off-by-one bug
**Problem.** Test this implementation of the cinema rule.

```python
def ticket_price(age):
    if age < 0:
        raise ValueError("age cannot be negative")
    if age < 5:
        return 0
    if age < 17:
        return 5
    if age < 65:
        return 10
    return 6
```

**Plan.** Turn the partition table into a table of `(age, expected price)` cases, run each
one as a separate test so that one failure does not hide another, and report every failure.

**Solution.**

1. Write the expected price for each typical and boundary value, straight from the rule, not
   from the code.
2. Loop over the table, collecting failures.
3. Check the invalid partition separately: it must raise.

```python run
def ticket_price(age):
    if age < 0:
        raise ValueError("age cannot be negative")
    if age < 5:
        return 0
    if age < 17:
        return 5
    if age < 65:
        return 10
    return 6

cases = [(2, 0), (0, 0), (4, 0),
         (11, 5), (5, 5), (17, 5),
         (40, 10), (18, 10), (64, 10),
         (80, 6), (65, 6)]
failures = [(age, want, ticket_price(age)) for age, want in cases if ticket_price(age) != want]
for age, want, got in failures:
    print(f"FAIL age {age}: expected {want}, got {got}")
print(f"{len(cases) - len(failures)} passed, {len(failures)} failed")

for bad in (-1, -10):
    try:
        ticket_price(bad)
        print("FAIL: no error for", bad)
    except ValueError:
        pass
```

4. The only failure is age 17, charged as an adult. The rule says "5 to 17", so the test
   must be `age < 18` (or `age <= 17`).

**Check.** The typical value 11 passed, so a suite of only typical values would have
missed this. Every partition boundary is a place where the spec's words ("to 17", "or over")
must be translated into `<` or `<=`, and each translation is a chance to slip. With pytest
you would write the `cases` table as `@pytest.mark.parametrize`, getting one named test per
row.
:::

## Test doubles: replacing what you cannot control

Some code depends on things that are slow (a network service), unpredictable (the clock,
random numbers), or that you must not trigger in a test (sending an email, charging a card).
A **test double**, a term from Gerard Meszaros's *xUnit Test Patterns*, is an object that
stands in for such a dependency during a test, the way a stunt double stands in for an
actor. There are several kinds:

| Double | What it does | Example |
|---|---|---|
| **stub** | returns fixed answers | a clock whose `now()` always says 16 December 2026 at 09:00 |
| **fake** | a working but simplified implementation | a dictionary standing in for a database |
| **spy** | records how it was called, so you can check afterwards | a mailer that appends each message to a list |
| **mock** | a spy that is told in advance what calls to expect, and checks them | `unittest.mock.Mock` with `assert_called_once_with` |

A test double only helps if the code lets you swap it in. That is **dependency injection**:
instead of reaching out for a dependency (calling `datetime.now()` or creating an
`SmtpMailer()` inside the function), the code *receives* it as a parameter. The simplest form
is passing a value: a function that takes `today` as an argument instead of reading the
clock can be tested on any date, including 29 February.

```python run
from datetime import date

class SpyMailer:
    """A spy: remembers every message instead of sending it."""
    def __init__(self):
        self.sent = []
    def send(self, to, text):
        self.sent.append((to, text))

def remind_overdue(loans, today, mailer):
    """Email every borrower whose book is overdue; return how many were emailed."""
    count = 0
    for borrower, due in loans:
        if due < today:
            days = (today - due).days
            mailer.send(borrower, f"Your book is {days} day(s) overdue.")
            count += 1
    return count

loans = [("reem@example.org", date(2026, 12, 10)),
         ("ghaith@example.org", date(2026, 12, 16)),     # due today: not overdue
         ("shatha@example.org", date(2026, 11, 30))]
spy = SpyMailer()
n = remind_overdue(loans, today=date(2026, 12, 16), mailer=spy)
assert n == 2
assert spy.sent == [("reem@example.org", "Your book is 6 day(s) overdue."),
                    ("shatha@example.org", "Your book is 16 day(s) overdue.")]
print("sent:", spy.sent)
```

No email left the computer, the date was fixed, and the boundary "due today is not overdue"
is tested exactly. Python's standard library also has `unittest.mock`, which builds doubles
for you:

```python run
from unittest.mock import Mock

def charge_order(order_total, gateway):
    if order_total <= 0:
        raise ValueError("nothing to charge")
    receipt = gateway.charge(amount_cents=round(order_total * 100))
    return receipt["id"]

gateway = Mock()
gateway.charge.return_value = {"id": "rcpt-42"}       # stub behaviour
assert charge_order(19.99, gateway) == "rcpt-42"
gateway.charge.assert_called_once_with(amount_cents=1999)  # mock check
print("calls recorded:", gateway.charge.call_args_list)
```

:::warning Do not mock what you do not own, and do not mock everything
A mock encodes *your belief* about how the real dependency behaves. If the belief is wrong
(the real gateway wants `amount` in riyals, not cents), the unit test passes and production
fails. So: keep doubles at the edges of your system (network, clock, randomness, hardware),
prefer simple fakes to elaborate mocks, and back each double with at least one integration
test against the real thing. A test that checks *which methods were called in which order*
is tied to the implementation and breaks on every refactoring, even when the behaviour is
unchanged. Test results, not internal steps, wherever you can.
:::

## How good is your test suite?

A suite is good if it would **fail when the code is wrong**. Two tools estimate this.

### Coverage

**Line coverage** (or **statement coverage**) is the fraction of lines that ran at least once
during the tests. **Branch coverage** is stricter: every `if` must have been seen going both
ways. The standard Python tool is coverage.py, used through the pytest-cov plugin. The idea
behind it fits in a few lines: Python can call a **trace function** before every line it
runs, through `sys.settrace`, and the tracer records the line numbers.

```python run
import sys

SOURCE = """\
def shipping(total, member):
    if member:
        return 0
    if total >= 50:
        return 0
    return 5
"""
namespace = {}
exec(compile(SOURCE, "shop.py", "exec"), namespace)
shipping = namespace["shipping"]

def run_with_coverage(tests):
    executed = set()
    def tracer(frame, event, arg):
        if frame.f_code.co_filename == "shop.py":
            if event == "line":
                executed.add(frame.f_lineno)
            return tracer
        return None
    sys.settrace(tracer)
    try:
        tests()
    finally:
        sys.settrace(None)
    return executed

def weak_tests():
    assert shipping(10, member=True) == 0
    assert shipping(10, member=False) == 5

executed = run_with_coverage(weak_tests)
for number, line in enumerate(SOURCE.splitlines(), start=1):
    mark = "   " if number in executed or number == 1 else ">>>"
    print(f"{mark} {number}: {line}")
print("lines never run are marked >>>")
```

The report shows at once that no test reached the free-shipping rule for big orders (line 5).
That is coverage's real value: it finds code that **no test checks at all**. But it cannot
tell you that code is tested *well*. A test with no `assert` that calls every function scores
100% coverage and checks nothing. Treat low coverage as an alarm, and high coverage as
necessary but not sufficient.

### Mutation testing

**Mutation testing** asks the question directly: if I put a bug in the code, does a test
fail? A tool makes many small changes to the code, each one a **mutant**: `<` becomes `<=`,
`==` becomes `!=`, a constant `4` becomes `5`. It runs the suite against each mutant. If some
test fails, the mutant is **killed**; if all tests still pass, it **survived**, and a
survivor is a bug your suite cannot see. The **mutation score** is the fraction killed.
Tools that do this for Python include mutmut and Cosmic Ray; the core is small enough to
write ourselves with the `tokenize` module, which splits source code into tokens with their
positions.

```python run
import io, tokenize

SWAPS = {"==": "!=", "!=": "==", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "+": "-", "-": "+"}

def mutants(source):
    """Yield (description, mutated source), one small change at a time."""
    lines = source.splitlines(keepends=True)
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.OP and tok.string in SWAPS:
            new = SWAPS[tok.string]
        elif tok.type == tokenize.NUMBER and tok.string.isdigit():
            new = str(int(tok.string) + 1)
        else:
            continue
        row, col = tok.start
        line = lines[row - 1]
        mutated = lines[:]
        mutated[row - 1] = line[:col] + new + line[col + len(tok.string):]
        yield f"line {row}: {tok.string} -> {new}", "".join(mutated)

def survivors(source, name, tests):
    alive, total = [], 0
    for description, code in mutants(source):
        total += 1
        ns = {}
        exec(code, ns)
        try:
            tests(ns[name])
            alive.append(description)          # every test passed: the mutant survived
        except Exception:
            pass                               # some test failed: killed
    return alive, total

LEAP = """\
def is_leap(year):
    if year % 400 == 0:
        return True
    if year % 100 == 0:
        return False
    return year % 4 == 0
"""
print(LEAP)

def weak(is_leap):
    assert is_leap(2024) is True
    assert is_leap(2023) is False

alive, total = survivors(LEAP, "is_leap", weak)
print(f"weak suite: {total - len(alive)}/{total} killed; survivors:", alive)
```

Four mutants survive, all on lines 2 and 4: the suite would not notice if the century rules
were wrong. Line coverage would have looked fine for lines 2 and 4, because they *ran*; they
were simply never tested on a year where they matter.

:::example Kill the survivors
**Problem.** Add the fewest tests that kill every surviving mutant of `is_leap`.

**Plan.** Each survivor changes a rule about centuries, so we need years where those rules
decide the answer: a century that is not a leap year, and one that is.

**Solution.**

1. 1900 is divisible by 100 but not 400: not a leap year. It exercises line 4.
2. 2000 is divisible by 400: a leap year. It exercises line 2.
3. Add both to the suite and run the mutants again (this block reuses `survivors` and `LEAP`
   from the block above, so run that one first).

```python run
import io, tokenize
SWAPS = {"==": "!=", "!=": "==", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "+": "-", "-": "+"}
def mutants(source):
    lines = source.splitlines(keepends=True)
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.OP and tok.string in SWAPS:
            new = SWAPS[tok.string]
        elif tok.type == tokenize.NUMBER and tok.string.isdigit():
            new = str(int(tok.string) + 1)
        else:
            continue
        row, col = tok.start
        mutated = lines[:]
        mutated[row - 1] = lines[row - 1][:col] + new + lines[row - 1][col + len(tok.string):]
        yield f"line {row}: {tok.string} -> {new}", "".join(mutated)
def survivors(source, name, tests):
    alive, total = [], 0
    for description, code in mutants(source):
        total += 1
        ns = {}
        exec(code, ns)
        try:
            tests(ns[name]); alive.append(description)
        except Exception:
            pass
    return alive, total
LEAP = "def is_leap(year):\n    if year % 400 == 0:\n        return True\n    if year % 100 == 0:\n        return False\n    return year % 4 == 0\n"

def stronger(is_leap):
    assert is_leap(2024) is True
    assert is_leap(2023) is False
    assert is_leap(1900) is False      # century, not divisible by 400
    assert is_leap(2000) is True       # divisible by 400

alive, total = survivors(LEAP, "is_leap", stronger)
print(f"stronger suite: {total - len(alive)}/{total} killed; survivors:", alive)
```

**Check.** All 9 mutants are killed. The two new tests are exactly the boundary cases of the
specification ("divisible by 100, except when divisible by 400"), which is what partitioning
the input by the rules would have suggested in the first place. That is typical: mutation
testing finds the partitions you forgot.
:::

Mutation testing is slow (the suite runs once per mutant) and some mutants are
**equivalent**: they change the code without changing its behaviour, so no test could ever
kill them. Use it on the logic that matters most, and read each survivor as a question, "do
I care about this?", not as an order.

## Flaky tests and test hygiene

A **flaky test** passes and fails on the same code. Flaky tests are poison: once people
learn that "it fails sometimes", they stop believing *any* failure, and real bugs slip
through. The usual causes and cures:

| Cause | Cure |
|---|---|
| reading the clock (`date.today()`) | inject the date or a clock |
| randomness | inject a `random.Random(seed)` object, or a seed |
| order dependence: one test leaves state that another relies on | give each test fresh data (pytest fixtures); never share mutable globals |
| real network or services | a fake in unit tests; a controlled environment for integration tests |
| timing (`sleep(0.1)` and hope) | wait for the condition, with a timeout; or remove the concurrency from the unit test |
| floating-point equality | compare with a tolerance (`pytest.approx`, `math.isclose`) |

Two more habits keep a suite healthy. Make every test **independent**: you should be able to
run any one test alone, or all of them in any order (the pytest-randomly plugin shuffles them
to prove it). And make tests **fast**: a suite that runs in seconds gets run after every
change, and a suite that takes twenty minutes gets run before lunch, if at all.

:::warning Common mistakes
1. **Testing only typical values.** Bugs live at boundaries and in error cases. Partition the
   inputs from the *specification*, then test each partition and both sides of each boundary.
2. **Deriving expected values from the code.** If you run the function and paste its output
   into the test, the test checks that the code does what it does. Work out the expected
   answer from the spec, by hand or with an independent method.
3. **Over-mocking.** A test that mocks every collaborator tests the mocks, and breaks whenever
   the implementation is reorganised. Mock only at the system's edges.
4. **Chasing 100% coverage.** Coverage shows what was *run*, not what was *checked*. A few
   assertion-free tests can push coverage up while catching nothing.
5. **Hidden dependencies on the environment**: today's date, the time zone, the current
   folder, files on your own disk. The test passes on your machine and fails everywhere else.
6. **Only end-to-end tests.** They are slow, and when one fails you still have to find the
   bug. Push each check down to the lowest level that can make it.
:::

:::quiz Quick check
- q: "A function accepts percentages from 0 to 100 inclusive. Which set of inputs is the best boundary-value test set?"
  options: ["`50`", "`0, 100`", "`-1, 0, 100, 101`", "`1, 99`"]
  answer: C
  solution: |
    1. Boundary value analysis tests each edge of a partition and the value just outside it.
    2. The edges are 0 and 100; just outside are -1 and 101. Testing both sides checks that the valid edges are accepted *and* the invalid neighbours rejected: **C**.
    3. A is one typical value. B misses the outside values, so `<=` written as `<` on the rejection side would go unnoticed. D tests neither edge.
- q: "A test replaces the payment service with an object that records each call so the test can inspect them afterwards. What kind of test double is it?"
  options: ["A stub", "A fake", "A spy", "An end-to-end test"]
  answer: C
  solution: |
    1. An object that **records** its calls for later inspection is a **spy**: **C**.
    2. A stub (A) only returns fixed answers; a fake (B) is a working simplified implementation, like an in-memory database.
    3. D is a level of testing, not a double.
- q: "Your suite has 100% line coverage, and a mutant that changes `<` to `<=` survives. What does this tell you?"
  options: ["The coverage tool is broken", "The line runs during the tests, but no test checks the boundary where `<` and `<=` differ", "The mutant must be equivalent", "The code has a bug"]
  answer: B
  solution: |
    1. 100% coverage means the line ran; a surviving mutant means no test's outcome depended on the comparison.
    2. The two operators differ only when the two sides are equal, so no test uses that boundary value: **B**.
    3. A is wrong: the two measurements are consistent. C is possible but cannot be concluded without checking. D does not follow: the original may be right; the suite just cannot tell.
- q: "Which of these make a test flaky? Select all that apply."
  type: multi
  options: ["It calls `date.today()` to decide what is overdue", "It relies on a list that an earlier test filled", "It compares two floats with `pytest.approx`", "It uses `random.Random(42)` for its data"]
  answer: [A, B]
  solution: |
    1. A depends on the day the test runs, so it can pass today and fail tomorrow.
    2. B depends on test order: run it alone, or in another order, and it fails.
    3. C is the cure for float rounding, not a cause of flakiness. D uses a fixed seed, so the "random" data is the same on every run.
    4. So **A and B**.
:::

## Exercises

:::exercise [easy] Boundary values
Write `boundary_values(lo, hi)` that returns the boundary test inputs for the whole-number
range `lo` to `hi` inclusive, in increasing order and without duplicates: `lo - 1`, `lo`,
`lo + 1`, `hi - 1`, `hi`, `hi + 1`.

```python starter
def boundary_values(lo, hi):
    # your code here
    pass
```

```python tests
assert boundary_values(0, 100) == [-1, 0, 1, 99, 100, 101]
assert boundary_values(5, 17) == [4, 5, 6, 16, 17, 18]
assert boundary_values(3, 4) == [2, 3, 4, 5], "values shared by both ends appear once"
assert boundary_values(7, 7) == [6, 7, 8]
```

:::solution
```python
def boundary_values(lo, hi):
    return sorted({lo - 1, lo, lo + 1, hi - 1, hi, hi + 1})
```
A set removes the duplicates that appear when the range is short (for `3` to `4`, `lo + 1`
is `hi`), and `sorted` returns them as a list in increasing order. These six values test both
edges from both sides, plus one step inside each edge.
:::
:::

:::exercise [easy] A stub clock
`greeting(clock)` asks a clock object for the hour and greets accordingly. Write a stub class
`FixedClock(hour)` whose method `hour()` always returns the hour it was given, so that every
branch can be tested at any time of day.

```python starter
def greeting(clock):
    h = clock.hour()
    if h < 12:
        return "Good morning"
    if h < 18:
        return "Good afternoon"
    return "Good evening"

class FixedClock:
    # your code here
    pass
```

```python tests
assert greeting(FixedClock(9)) == "Good morning"
assert greeting(FixedClock(11)) == "Good morning"
assert greeting(FixedClock(12)) == "Good afternoon"
assert greeting(FixedClock(17)) == "Good afternoon"
assert greeting(FixedClock(18)) == "Good evening"
assert greeting(FixedClock(0)) == "Good morning"
```

:::solution
```python
def greeting(clock):
    h = clock.hour()
    if h < 12:
        return "Good morning"
    if h < 18:
        return "Good afternoon"
    return "Good evening"

class FixedClock:
    def __init__(self, hour):
        self._hour = hour

    def hour(self):
        return self._hour
```
The stub has the same method as the real clock, so `greeting` cannot tell the difference
(this is duck typing). Because the clock is passed in, the tests can cover the boundaries 11,
12, 17 and 18 at any time of day, every time.
:::
:::

:::exercise [medium] A fake user store
`rename_user(store, user_id, new_name)` should rename a user, strip spaces from the new name,
and raise `ValueError` if the stripped name is empty. The real store is a database; write a
fake `InMemoryUserStore` with `add(user_id, name)`, `get(user_id)` (raising `KeyError` for an
unknown id) and `set_name(user_id, name)`, then write `rename_user` to use it.

```python starter
class InMemoryUserStore:
    # your code here
    pass

def rename_user(store, user_id, new_name):
    # your code here
    pass
```

```python tests
store = InMemoryUserStore()
store.add(1, "Reem")
store.add(2, "Ghaith")
rename_user(store, 1, "  Reem A.  ")
assert store.get(1) == "Reem A."
assert store.get(2) == "Ghaith", "other users must be unchanged"
try:
    rename_user(store, 2, "   ")
except ValueError:
    pass
else:
    raise AssertionError("an empty name should raise ValueError")
assert store.get(2) == "Ghaith", "a rejected rename must not change the store"
try:
    store.get(99)
except KeyError:
    pass
else:
    raise AssertionError("unknown id should raise KeyError")
```

:::hint
A dictionary from id to name is the whole fake. In `rename_user`, validate the name before
calling `set_name`.
:::

:::solution
```python
class InMemoryUserStore:
    def __init__(self):
        self._names = {}

    def add(self, user_id, name):
        self._names[user_id] = name

    def get(self, user_id):
        return self._names[user_id]          # KeyError for an unknown id

    def set_name(self, user_id, name):
        if user_id not in self._names:
            raise KeyError(user_id)
        self._names[user_id] = name

def rename_user(store, user_id, new_name):
    cleaned = new_name.strip()
    if not cleaned:
        raise ValueError("name cannot be empty")
    store.set_name(user_id, cleaned)
```
A fake *works*, unlike a stub, so tests can check the resulting state (`store.get(1)`)
rather than which methods were called. That makes them robust: `rename_user` could be
rewritten in many ways and these tests would still apply.
:::
:::

:::exercise [medium] Partition, then test
Write `classify_bmi(bmi)` returning `"underweight"` below 18.5, `"healthy"` from 18.5 up to
but not including 25, `"overweight"` from 25 up to but not including 30, and `"obese"` from
30. Non-positive values raise `ValueError`. Then write `cases`, a list of `(bmi, expected)`
pairs with at least one typical value per partition and the exact boundary values 18.5, 25
and 30.

```python starter
def classify_bmi(bmi):
    # your code here
    pass

cases = []
```

```python tests
for bmi, want in cases:
    assert classify_bmi(bmi) == want, f"{bmi}: expected {want}, got {classify_bmi(bmi)}"
values = {b for b, _ in cases}
assert {18.5, 25, 30} <= values, "include the three boundary values"
assert {w for _, w in cases} == {"underweight", "healthy", "overweight", "obese"}, "cover every partition"
assert classify_bmi(18.4) == "underweight" and classify_bmi(24.9) == "healthy" and classify_bmi(29.9) == "overweight"
for bad in [0, -3]:
    try:
        classify_bmi(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"classify_bmi({bad}) should raise ValueError")
```

:::solution
```python
def classify_bmi(bmi):
    if bmi <= 0:
        raise ValueError(f"BMI must be positive, got {bmi}")
    if bmi < 18.5:
        return "underweight"
    if bmi < 25:
        return "healthy"
    if bmi < 30:
        return "overweight"
    return "obese"

cases = [(16, "underweight"), (18.5, "healthy"),
         (22, "healthy"), (25, "overweight"),
         (27, "overweight"), (30, "obese"), (35, "obese")]
```
The words "up to but not including" translate to `<`; "from 18.5" means 18.5 itself is
healthy. The table has a typical value per partition and each boundary, written from the
rule rather than from the code. With real numbers there is no "one below", so values just
below each boundary (18.4, 24.9, 29.9) play that role.
:::
:::

:::exercise [hard] A line-coverage tool
Write `lines_run(func, *args)` that calls `func(*args)` and returns the set of line numbers
of `func`'s body that ran, counted from the `def` line as 0 (so the first body line is 1).
Use `sys.settrace`, record only `"line"` events in frames running `func`'s code object
(`func.__code__`), and always switch tracing off again.

```python starter
import sys

def lines_run(func, *args):
    # your code here
    pass
```

```python tests
def sign(x):
    if x > 0:
        return 1
    if x < 0:
        return -1
    return 0

assert lines_run(sign, 5) == {1, 2}, lines_run(sign, 5)
assert lines_run(sign, -5) == {1, 3, 4}, lines_run(sign, -5)
assert lines_run(sign, 0) == {1, 3, 5}, lines_run(sign, 0)
all_lines = lines_run(sign, 5) | lines_run(sign, -5) | lines_run(sign, 0)
assert all_lines == {1, 2, 3, 4, 5}, "the three cases together cover every body line"
assert sys.gettrace() is None, "switch tracing off afterwards"
```

:::hint
Python calls the global tracer with event `"call"` whenever a new frame starts. If it returns a
function, that function becomes the frame's local tracer and receives `"line"` events. So: in
the tracer, if `frame.f_code is func.__code__`, record `frame.f_lineno - func.__code__.co_firstlineno`
on `"line"` events and return the tracer; otherwise return `None`. Put `sys.settrace(None)`
in a `finally` block.
:::

:::solution
```python
import sys

def lines_run(func, *args):
    code = func.__code__
    seen = set()

    def tracer(frame, event, arg):
        if frame.f_code is code:
            if event == "line":
                seen.add(frame.f_lineno - code.co_firstlineno)
            return tracer
        return None

    sys.settrace(tracer)
    try:
        func(*args)
    finally:
        sys.settrace(None)
    return seen
```
Comparing code objects with `is` picks out exactly the frames running `func`, even if it calls
other functions (returning `None` for those frames means "do not trace inside them"). The
`finally` block switches tracing off even if `func` raises, so the rest of the program does not
run slowly under a forgotten tracer. This is the heart of coverage.py, which adds branch
tracking, reports and speed.
:::
:::

:::exercise [hard] A mutation score
Using the `mutants(source)` generator below (the one from the lesson), write
`mutation_score(source, name, tests)` that returns `(killed, total)`: it runs `tests` against
the function called `name` in every mutant and counts a mutant as killed when `tests` raises
any exception. Then write a test function `max3_tests(max3)` strong enough to kill every
mutant of `MAX3`.

```python starter
import io, tokenize

SWAPS = {"==": "!=", "!=": "==", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "+": "-", "-": "+"}

def mutants(source):
    lines = source.splitlines(keepends=True)
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.OP and tok.string in SWAPS:
            new = SWAPS[tok.string]
        elif tok.type == tokenize.NUMBER and tok.string.isdigit():
            new = str(int(tok.string) + 1)
        else:
            continue
        row, col = tok.start
        mutated = lines[:]
        mutated[row - 1] = lines[row - 1][:col] + new + lines[row - 1][col + len(tok.string):]
        yield f"line {row}: {tok.string} -> {new}", "".join(mutated)

MAX3 = """\
def max3(a, b, c):
    if a > b and a > c:
        return a
    if b > c:
        return b
    return c
"""

def mutation_score(source, name, tests):
    # your code here
    pass

def max3_tests(max3):
    # your tests here
    pass
```

```python tests
ns = {}
exec(MAX3, ns)
max3_tests(ns["max3"])                      # the tests must pass on the real code
killed, total = mutation_score(MAX3, "max3", max3_tests)
assert total == 3, f"MAX3 has 3 mutants, got {total}"
assert killed == 3, f"only {killed} of 3 mutants killed: strengthen max3_tests"
def no_tests(f):
    pass
assert mutation_score(MAX3, "max3", no_tests) == (0, 3), "a suite with no checks kills nothing"
```

:::hint
For the tests: each mutant turns one `>` into `>=`, which only matters when two arguments are
**equal**. But `max3` returns a value, and when two values tie, returning either gives the same
number, so equal *numbers* cannot tell `a` from `b`. Use values that are equal but
distinguishable: `1` and `1.0` compare equal but have different types, so
`type(max3(1, 1.0, 0)) is int` checks *which* one came back. Think about which argument the
real code returns on each tie.
:::

:::solution
```python
import io, tokenize

SWAPS = {"==": "!=", "!=": "==", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "+": "-", "-": "+"}

def mutants(source):
    lines = source.splitlines(keepends=True)
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.OP and tok.string in SWAPS:
            new = SWAPS[tok.string]
        elif tok.type == tokenize.NUMBER and tok.string.isdigit():
            new = str(int(tok.string) + 1)
        else:
            continue
        row, col = tok.start
        mutated = lines[:]
        mutated[row - 1] = lines[row - 1][:col] + new + lines[row - 1][col + len(tok.string):]
        yield f"line {row}: {tok.string} -> {new}", "".join(mutated)

MAX3 = """\
def max3(a, b, c):
    if a > b and a > c:
        return a
    if b > c:
        return b
    return c
"""

def mutation_score(source, name, tests):
    killed = total = 0
    for _description, code in mutants(source):
        total += 1
        ns = {}
        exec(code, ns)
        try:
            tests(ns[name])
        except Exception:
            killed += 1
    return killed, total

def max3_tests(max3):
    assert max3(3, 2, 1) == 3 and max3(1, 3, 2) == 3 and max3(1, 2, 3) == 3
    # ties: the original returns a only when a is strictly bigger than both others
    assert type(max3(1, 1.0, 0)) is float     # a ties with b: b is returned
    assert type(max3(1, 0, 1.0)) is float     # a ties with c: c is returned
    assert type(max3(0, 1, 1.0)) is float     # b ties with c: c is returned
```
Each mutant changes how a tie is broken, and with plain numbers a tie gives the same value
whichever argument wins, so a normal suite *cannot* kill them: they behave like equivalent
mutants. Here they become killable only because `1` and `1.0` are equal but different objects.
Whether tie-breaking matters is a question for the spec: for numbers it usually does not (the
mutants are harmless), but for objects such as "the student with the highest mark" it decides
*which* student you get. Mutation testing raises exactly these questions.
:::
:::

:::summary
- **Unit tests** check one piece in isolation; **integration tests** check pieces together, where many bugs hide; **end-to-end tests** drive the whole program. Aim for the **test pyramid**: many fast unit tests, fewer integration tests, a few end-to-end tests.
- **Equivalence partitioning** picks one input per group the spec treats alike (including invalid input); **boundary value analysis** adds the edges of each group and their neighbours.
- **Test doubles** (stubs, fakes, spies, mocks) replace slow or unpredictable dependencies. They need **dependency injection**: pass the clock, the random source or the mailer in. Mock only at the system's edges.
- **Coverage** finds code that no test runs; it cannot show that the code is checked well.
- **Mutation testing** puts small bugs in the code and checks that some test fails; surviving mutants reveal missing tests, usually missing boundaries.
- Keep tests fast, independent and deterministic; a **flaky** test destroys trust in the whole suite.
:::
