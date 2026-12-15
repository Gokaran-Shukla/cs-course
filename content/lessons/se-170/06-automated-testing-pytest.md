---
title: "Automated testing with pytest"
minutes: 75
objectives:
  - "Explain why automated tests matter and what a regression is"
  - "Write tests as functions containing `assert`, and run them with pytest"
  - "Read pytest's output to locate a failing test and the bug behind it"
  - "Choose test cases well: typical, boundary, edge and error cases, with `approx` and `raises`"
  - "Remove repetition with `parametrize`, and describe how a test runner works inside"
---

In lesson 5 you found and fixed a bug: `average` replaced the total instead of adding to it.
Three weeks later, a teammate tidies up the function and, without noticing, brings the bug
back. Nobody checks the average by hand any more, so it ships, and the wrong number reaches
your supervisor's report. A bug that comes back after being fixed is called a
**regression**, and the cure is to make the computer do the checking: write small programs
that call your code with inputs whose answers you know, and complain loudly if the answer
is wrong. Run them after every change, and in about a second you know whether you broke
anything. These are **automated tests**, and **pytest** is the tool almost every Python
project uses to run them.

:::note Where to try this
pytest runs on your own computer: install it into your project's virtual environment with
`python -m pip install pytest`. The pytest sessions below are real. Inside this page, the
green boxes use Python's `assert` and a small test runner we build ourselves, which works
just like pytest underneath.
:::

## Checking code with `assert`

A **test** is a piece of code that runs part of your program and checks the result.
Python's **`assert`** statement is the basic tool: `assert condition` does nothing if the
condition is true, and raises an **`AssertionError`** if it is false. You can add a message
after a comma, shown when it fails.

```python run
def mean(values):
    return sum(values) / len(values)

assert mean([31, 12, 29]) == 24
assert mean([5]) == 5
print("both checks passed")
```

Now a failing check. Read the message on the last line of the error:

```python run expect-error
def mean(values):
    total = 0
    for v in values:
        total = v                     # the bug from lesson 5
    return total / len(values)

assert mean([31, 12, 29]) == 24, f"mean([31, 12, 29]) should be 24, got {mean([31, 12, 29])}"
```

Good tests follow a pattern called **Arrange, Act, Assert**: *arrange* the input, *act* by
calling the code, *assert* that the result is what it should be. Short tests often do all
three on one line, as above.

## Your first pytest suite

Checks scattered at the bottom of a file are awkward: the first failure stops the rest, and
they run every time the file is imported. pytest organises them. The rules are simple:

* put tests in files whose names start with `test_`, such as `test_temps.py`;
* write each test as a function whose name starts with `test_`, containing plain `assert`s;
* run `pytest` (or `python -m pytest`) in the project folder. pytest **discovers** every
  matching file and function by name, runs each test separately and reports the results.

Here is the code to test, in `temps.py`:

```python
# temps.py
def mean(values):
    """Return the arithmetic mean of a non-empty list of numbers."""
    return sum(values) / len(values)


def c_to_f(celsius):
    """Convert degrees Celsius to degrees Fahrenheit."""
    return celsius * 9 / 5 + 32
```

and the tests, in `test_temps.py` in the same folder:

```python
# test_temps.py
from temps import mean, c_to_f


def test_mean_of_three_numbers():
    assert mean([31, 12, 29]) == 24


def test_freezing_point():
    assert c_to_f(0) == 32


def test_boiling_point():
    assert c_to_f(100) == 212
```

```text
$ python -m pytest
============================= test session starts ==============================
platform linux -- Python 3.13.1, pytest-8.3.4, pluggy-1.5.0
rootdir: /home/ada/weather
collected 3 items

test_temps.py ...                                                        [100%]

============================== 3 passed in 0.03s ===============================
```

Each dot is a passing test. `-v` (verbose) names them instead:

```text
$ python -m pytest -v
collected 3 items

test_temps.py::test_mean_of_three_numbers PASSED                         [ 33%]
test_temps.py::test_freezing_point PASSED                                [ 66%]
test_temps.py::test_boiling_point PASSED                                 [100%]

============================== 3 passed in 0.01s ===============================
```

Give tests long names that say what they check: when one fails in six months, its name
is the first thing you read. Useful options:

| Option | Effect |
|---|---|
| `-v` | one line per test, with its name |
| `-q` | quiet: just dots and a summary |
| `-x` | stop at the first failure |
| `-k mean` | run only tests whose names contain `mean` |
| `path/to/test_file.py` | run only that file; `test_file.py::test_name` runs one test |

pytest's exit status is 0 when every test passes and non-zero otherwise, which is how
other tools, such as GitHub's automatic checks, know whether to show a green tick.

## Reading a failure

Now someone adds a conversion the other way, with a mistake in it, and two more tests:

```python
def f_to_c(fahrenheit):
    """Convert degrees Fahrenheit to degrees Celsius."""
    return fahrenheit - 32 * 5 / 9
```

```text
$ python -m pytest
collected 5 items

test_temps.py ...FF                                                      [100%]

=================================== FAILURES ===================================
_____________________________ test_f_to_c_boiling ______________________________

    def test_f_to_c_boiling():
>       assert f_to_c(212) == 100
E       assert 194.22222222222223 == 100
E        +  where 194.22222222222223 = f_to_c(212)

test_temps.py:17: AssertionError
____________________________ test_mean_of_decimals _____________________________

    def test_mean_of_decimals():
>       assert mean([0.1, 0.2, 0.3]) == 0.2
E       assert 0.19999999999999998 == 0.2
E        +  where 0.19999999999999998 = mean([0.1, 0.2, 0.3])

test_temps.py:21: AssertionError
=========================== short test summary info ============================
FAILED test_temps.py::test_f_to_c_boiling - assert 194.22222222222223 == 100
FAILED test_temps.py::test_mean_of_decimals - assert 0.19999999999999998 == 0.2
========================= 2 failed, 3 passed in 0.02s ==========================
```

The `F`s are failures. For each one, pytest shows the test's code, marks the failing line
with `>`, and, on the `E` lines, the **actual values** on both sides of the `==`. You wrote
a plain `assert`; pytest rewrote it behind the scenes to report the values, so you rarely
need a message of your own. Read the two failures:

1. `f_to_c(212)` gave 194.2, not 100. That is a real bug: `fahrenheit - 32 * 5 / 9`
   multiplies before subtracting (precedence, from found-101). It must be
   `(fahrenheit - 32) * 5 / 9`.
2. `mean([0.1, 0.2, 0.3])` gave 0.19999999999999998. The code is fine; the *test* is wrong.
   Decimal fractions such as 0.1 cannot be stored exactly in binary floating point, so tiny
   rounding errors are normal, and comparing floats with `==` is a mistake.

When a test fails, there are always two suspects: the code and the test. Decide which is
wrong before changing either.

## Choosing good test cases

You cannot test every input, so choose inputs that are most likely to reveal bugs:

| Kind of case | Example for `mean` |
|---|---|
| **typical**: an ordinary input | `[31, 12, 29]` gives 24 |
| **boundary**: at the edge of a range or rule | a list of one value; scores of exactly 50 for a pass mark of 50 |
| **edge**: unusual but legal | negative numbers, very large numbers, floats |
| **error**: illegal input that should be rejected | the empty list `[]` |

Bugs cluster at boundaries (`<` written where `<=` was meant, a loop that stops one early),
so test both sides of every boundary. Two tools from pytest handle the cases that plain
`==` cannot:

* **`pytest.approx`** compares floating-point numbers with a small tolerance:
  `assert mean([0.1, 0.2, 0.3]) == pytest.approx(0.2)`.
* **`pytest.raises`** checks that code raises an exception: the test fails if the block
  inside does *not* raise.

```python
import pytest
from temps import mean


def test_mean_of_decimals():
    assert mean([0.1, 0.2, 0.3]) == pytest.approx(0.2)


def test_mean_of_empty_list_raises():
    with pytest.raises(ValueError):
        mean([])
```

The idea behind `approx` is easy to model: two numbers are "close enough" when their
difference is tiny compared with their size. Python's `math.isclose` does exactly this:

```python run
import math
x = (0.1 + 0.2 + 0.3) / 3
print("x =", repr(x))
print("x == 0.2?            ", x == 0.2)
print("math.isclose(x, 0.2)?", math.isclose(x, 0.2))
print("difference:", abs(x - 0.2))
```

:::example From bug report to regression test
**Problem.** A user reports that the weather report crashes with
`ZeroDivisionError: division by zero` when a station sent no readings. The team decides that
`mean([])` should instead raise a `ValueError` whose message mentions "empty", which the
report can catch and explain. Fix it so that it can never silently return.

**Plan.** Write the test **first** and watch it fail for the reason in the bug report; only
then change the code; then run the whole suite.

**Solution.**

1. Add a test that states the wanted behaviour. `match="empty"` also checks the message:

```python
def test_mean_of_empty_list_raises_value_error():
    with pytest.raises(ValueError, match="empty"):
        mean([])
```

2. Run it and read the failure. It reproduces the user's crash exactly:

```text
$ python -m pytest -q
F                                                                        [100%]
=================================== FAILURES ===================================
__________________ test_mean_of_empty_list_raises_value_error __________________

    def test_mean_of_empty_list_raises_value_error():
        with pytest.raises(ValueError, match="empty"):
>           mean([])

test_temps.py:7:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

values = []

    def mean(values):
        """Return the arithmetic mean of a non-empty list of numbers."""
>       return sum(values) / len(values)
E       ZeroDivisionError: division by zero

temps.py:3: ZeroDivisionError
=========================== short test summary info ============================
FAILED test_temps.py::test_mean_of_empty_list_raises_value_error - ZeroDivisi...
1 failed in 0.01s
```

   The report follows the call into `temps.py` and shows the local variable `values = []`:
   pytest prints the frames like a small post-mortem debugger.

3. Fix the code by checking the input before dividing:

```python
def mean(values):
    """Return the arithmetic mean of a non-empty list of numbers."""
    if not values:
        raise ValueError("mean() of an empty list")
    return sum(values) / len(values)
```

4. Run the **whole** suite, not just the new test, to be sure the fix broke nothing else.

**Check.** All tests pass. Commit the fix and the test together ("Raise ValueError for the
mean of an empty list"). If anyone ever removes the check, this test fails at once, naming
exactly the behaviour that was lost. Writing the test before the fix also proved the test
*can* fail; a test written after the fix might pass for the wrong reason.
:::

:::example Test-driven development of a parser
**Problem.** You need `parse_reading(line)` that turns `"Thuwal, 31.5"` into the tuple
`("Thuwal", 31.5)`, ignoring spaces around the parts, and raises `ValueError` for a line
without exactly one comma. Develop it **test first**.

**Plan.** **Test-driven development** (TDD) repeats a short cycle: **red** (write a test
that fails, because the feature does not exist yet), **green** (write the simplest code
that makes it pass), **refactor** (tidy the code while the tests stay green).

**Solution.**

1. **Red.** Write the first test before any code:

```python
# test_readings.py
import pytest
from readings import parse_reading


def test_parses_city_and_temperature():
    assert parse_reading("Thuwal,31.5") == ("Thuwal", 31.5)
```

   Running pytest fails with `ImportError` (no `readings.py` yet): red.

2. **Green.** Write just enough code:

```python
# readings.py
def parse_reading(line):
    city, temp = line.split(",")
    return city, float(temp)
```

   pytest: `1 passed`.

3. **Red again.** Add the next behaviour as a test:

```python
def test_ignores_spaces():
    assert parse_reading("  Thuwal , 31.5 ") == ("Thuwal", 31.5)
```

   It fails: pytest reports `assert ('  Thuwal ', 31.5) == ('Thuwal', 31.5)` and adds
   `At index 0 diff: '  Thuwal ' != 'Thuwal'`. (`float` ignores spaces, but the city
   keeps them.)

4. **Green.** Change the return line to `return city.strip(), float(temp)`. Two pass.

5. **Red, green** for the error case:

```python
def test_rejects_line_without_comma():
    with pytest.raises(ValueError):
        parse_reading("Kanpur 29")
```

   This one passes at once, because unpacking one piece into two names already raises
   `ValueError`. That's fine, but make it deliberate and add a clear message:

```python
def parse_reading(line):
    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError(f"expected 'city,temperature', got {line!r}")
    city, temp = parts
    return city.strip(), float(temp)
```

**Check.** `python -m pytest -v` shows three passing tests, each naming one behaviour. The
tests now document what the function does, and any later change that breaks one of those
behaviours will be caught at once.
:::

## Removing repetition: `parametrize` and fixtures

Many tests share a shape and differ only in their data. Instead of copying the function,
**parametrize** it: give pytest a table of inputs, and it runs the test once per row, each
as a separate test with its own name.

```python
import pytest
from temps import c_to_f


@pytest.mark.parametrize("celsius, fahrenheit", [
    (0, 32),
    (100, 212),
    (-40, -40),
    (37, 98.6),
])
def test_c_to_f(celsius, fahrenheit):
    assert c_to_f(celsius) == pytest.approx(fahrenheit)
```

```text
$ python -m pytest -v
test_temps.py::test_c_to_f[0-32] PASSED                                  [ 25%]
test_temps.py::test_c_to_f[100-212] PASSED                               [ 50%]
test_temps.py::test_c_to_f[-40--40] PASSED                               [ 75%]
test_temps.py::test_c_to_f[37-98.6] PASSED                               [100%]
```

The `@` line is a **decorator**, a way of attaching extra behaviour to a function; you will
meet decorators properly in later modules. Adding a case is now one line.

A **fixture** provides something a test needs, such as a temporary folder or some sample
data, set up fresh for each test. A test asks for a fixture simply by naming it as a
parameter. pytest's built-in `tmp_path` fixture gives every test its own empty temporary
directory, perfect for code that reads and writes files:

```python
def test_reads_file(tmp_path):
    data = tmp_path / "temps.csv"
    data.write_text("Thuwal,31\nDublin,12\n")
    assert count_lines(data) == 2
```

You can write your own fixtures with the `@pytest.fixture` decorator, and share them
between test files by putting them in a file called `conftest.py`.

## How a test runner works

pytest is a big program, but its core idea fits in a few lines: find every function whose
name starts with `test_`, call each one, and sort the results into passes, failures (an
`AssertionError`) and errors (any other exception). Here is a working miniature:

```python run
import traceback

def mean(values):
    return sum(values) / len(values)

def test_typical():
    assert mean([31, 12, 29]) == 24

def test_single_value():
    assert mean([7]) == 7

def test_wrong_expectation():
    assert mean([1, 2]) == 1, "deliberately wrong, to see a failure"

def test_empty_list():
    assert mean([]) == 0           # raises ZeroDivisionError: an error, not a failure

def run_tests(namespace):
    names = sorted(n for n, f in namespace.items() if n.startswith("test_") and callable(f))
    passed = failed = errors = 0
    for name in names:
        try:
            namespace[name]()
            print("PASS ", name)
            passed += 1
        except AssertionError as e:
            print("FAIL ", name, "-", e)
            failed += 1
        except Exception as e:
            print("ERROR", name, "-", type(e).__name__, e)
            errors += 1
    print(f"{passed} passed, {failed} failed, {errors} errors")

run_tests(dict(globals()))
```

That is the whole trick: **discovery by naming convention**, then running each test in
isolation so that one failure does not stop the others. pytest adds assertion rewriting,
fixtures, parametrization, plugins and helpful reports on top.

### Tests in your daily workflow

* Run the tests **before every commit**. If they fail, don't commit (or commit only to a
  branch, saying so).
* When you fix a bug, **first** write a test that reproduces it and watch it fail, **then**
  fix the code. That test is a **regression test**: the bug can never come back unnoticed.
* Keep tests **fast** and **independent**: no test should depend on another having run
  first, or on files left behind by one.
* Let a service run them for you. With **continuous integration**, GitHub runs your suite on
  every push and pull request (lesson 4). A minimal GitHub Actions workflow, saved as
  `.github/workflows/tests.yml`, looks like this:

```yaml
name: tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - run: python -m pip install -r requirements.txt pytest
      - run: python -m pytest
```

* **Coverage** tools such as the `pytest-cov` plugin (`python -m pytest --cov`) report which
  lines your tests ran. A line no test runs is a line no test checks, but 100% coverage does
  not mean the code is correct, only that every line ran at least once.

:::warning Common mistakes
1. **Names pytest cannot find.** A file called `temps_test.py` or `tests.py`, or a function
   called `check_mean`, is silently skipped. The output says `collected 0 items`: always
   check that number. Files must be `test_*.py` (or `*_test.py`) and functions `test_*`.
2. **Comparing floats with `==`.** Use `pytest.approx` (or `math.isclose`).
3. **Tests that cannot fail.** A test with no `assert`, or `assert result` when `result` is
   any non-empty value, passes even when the code is wrong. Make a test fail once on
   purpose (break the code) to prove it can.
4. **Testing only the happy path.** Typical inputs rarely find bugs; boundaries, empty
   inputs and bad inputs do.
5. **Changing the test to match a wrong answer.** When a test fails, work out whether the
   code or the test is wrong. Editing the expected value until it passes defeats the point.
6. **Tests that depend on each other**, or on the order they run in, or on the current date,
   or on a file on your own disk. They pass for you and fail for everyone else. Use fixtures
   such as `tmp_path`.
7. **`print` instead of `assert`.** A test that prints a value for you to eyeball is not
   automated; nobody reads the output after the first week.
:::

:::quiz Quick check
- q: "Which of these will pytest discover and run as a test, using its default rules?"
  options: ["A function `check_mean()` in `test_temps.py`", "A function `test_mean()` in `temps_tests.py`", "A function `test_mean()` in `test_temps.py`", "A function `mean_test()` in `test_temps.py`"]
  answer: C
  solution: |
    1. By default pytest looks in files named `test_*.py` or `*_test.py`, for functions named `test_*`.
    2. A has the right file but the function name lacks the `test_` prefix. B's file `temps_tests.py` matches neither pattern (note the extra `s`). D's function ends in `_test` instead of starting with `test_`.
    3. Only **C** satisfies both rules.
- q: "pytest reports `E assert 0.30000000000000004 == 0.3`. What is the best fix?"
  options: ["Write the test with `pytest.approx(0.3)`", "Change the code to round every result to one decimal place", "Change the expected value to `0.30000000000000004`", "Delete the test"]
  answer: A
  solution: |
    1. The difference is floating-point rounding error, not a bug in the code.
    2. `pytest.approx` compares with a small tolerance, so the test checks what we actually care about: **A**.
    3. B changes the program's behaviour to suit the test; C makes the test depend on rounding details that could change; D throws away the check.
- q: "A test checks `mean([])`. What kind of test case is this?"
  options: ["A typical case", "An edge or error case", "A performance test", "A parametrized test"]
  answer: B
  solution: |
    1. An empty list is not an ordinary input; it sits at the very edge of what the function could receive, and for `mean` it has no sensible answer.
    2. Such inputs are **edge** or **error** cases, and they are where bugs hide: **B**.
    3. It says nothing about speed (C) and is a single case, not a table (D).
- q: "Which statements about the test-driven development cycle are true? Select all that apply."
  type: multi
  options: ["You write a failing test before the code that makes it pass", "You write all the code first and the tests at the end", "Refactoring happens while all the tests are passing", "Each cycle adds one small piece of behaviour"]
  answer: [A, C, D]
  solution: |
    1. A: red comes first: a test that fails because the behaviour does not exist yet. True.
    2. B: that is testing after the fact, the opposite of TDD. False.
    3. C: you tidy the code only when green, so the tests tell you if tidying broke anything. True.
    4. D: the cycle is short, one behaviour at a time. True.
    5. So **A, C and D**.
- q: "In the mini test runner, why is `test_empty_list` reported as an ERROR rather than a FAIL?"
  options: ["Because its name is too long", "Because it has no assert statement", "Because errors and failures mean the same thing", "Because `mean([])` raised `ZeroDivisionError` before the `assert` could be checked"]
  answer: D
  solution: |
    1. A **failure** is an `assert` that evaluated to false, raising `AssertionError`.
    2. In `test_empty_list`, calling `mean([])` divides by zero, raising `ZeroDivisionError`, an unexpected exception, so the runner classes it as an **error**: **D**.
    3. The name plays no part (A), the test does contain an `assert` (B), and the runner reports errors and failures separately (C). pytest makes the same distinction: an error usually means the code (or the test's setup) crashed, rather than returned a wrong answer.
:::

## Exercises

:::exercise [easy] Make the tests pass
Write `f_to_c(fahrenheit)` so that the tests pass. Watch the precedence: this is the bug
pytest caught earlier in the lesson.

```python starter
def f_to_c(fahrenheit):
    # your code here
    pass
```

```python tests
import math
assert f_to_c(32) == 0, f"freezing: f_to_c(32) should be 0, got {f_to_c(32)}"
assert f_to_c(212) == 100, f"boiling: f_to_c(212) should be 100, got {f_to_c(212)}"
assert f_to_c(-40) == -40, f"-40 is the same on both scales, got {f_to_c(-40)}"
assert math.isclose(f_to_c(98.6), 37), f"body temperature: about 37, got {f_to_c(98.6)}"
```

:::solution
```python
def f_to_c(fahrenheit):
    return (fahrenheit - 32) * 5 / 9
```
Without the brackets, `fahrenheit - 32 * 5 / 9` computes `32 * 5 / 9` first (about 17.8) and
subtracts that, giving 194.2 for 212. The test for 98.6 uses `math.isclose` because
`(98.6 - 32) * 5 / 9` is `36.99999999999999...` in floating point, not exactly 37.
:::
:::

:::exercise [easy] Write a test that catches bugs
`shout(text)` should return the text in capitals with one `!` added at the end:
`shout("hello")` is `"HELLO!"`. Write a test function `test_shout()` containing `assert`s
that **pass** for the correct `shout` but **fail** for each of two buggy versions that the
checker will swap in.

```python starter
def shout(text):
    return text.upper() + "!"

def test_shout():
    # write assert statements that check shout
    pass
```

```python tests
_real = shout
try:
    test_shout()
except AssertionError as _e:
    raise AssertionError(f"test_shout should pass for the correct shout, but it failed: {_e}")
def _no_bang(text):
    return text.upper()
def _no_upper(text):
    return text + "!"
for _mutant, _why in [(_no_bang, "forgets the '!'"), (_no_upper, "forgets the capitals")]:
    shout = _mutant
    try:
        test_shout()
        _caught = False
    except Exception:
        _caught = True
    shout = _real
    assert _caught, f"test_shout did not notice a buggy shout that {_why}: add an assert that would catch it"
```

:::solution
```python
def shout(text):
    return text.upper() + "!"

def test_shout():
    assert shout("hello") == "HELLO!"
    assert shout("Hi there") == "HI THERE!"
```
Comparing the **whole** result with the exact expected string catches both bugs: the
missing `!` and the missing capitals. A weak test such as `assert shout("hello")` (true for
any non-empty string) or `assert "!" in shout("hello")` would let one or both bugs through.
Swapping in deliberately broken versions to see whether the tests notice is called
**mutation testing**, and it is the best way to measure how strong a test suite really is.
:::
:::

:::exercise [medium] Your own `approx`
Write `approx_equal(a, b, rel=1e-6, abs_tol=1e-12)` that returns `True` when `a` and `b` are
close: when $|a - b| \le \max(\text{rel} \times \max(|a|, |b|),\ \text{abs\_tol})$. This is the
rule `pytest.approx` and `math.isclose` use (with slightly different default tolerances).
Don't use `math.isclose`.

```python starter
def approx_equal(a, b, rel=1e-6, abs_tol=1e-12):
    # your code here
    pass
```

```python tests
assert approx_equal(0.1 + 0.2, 0.3), "0.1 + 0.2 is close to 0.3"
assert not approx_equal(0.3, 0.31), "0.3 and 0.31 differ by over 3%"
assert approx_equal(1e9, 1e9 + 1), "a difference of 1 in a billion is within one part per million"
assert not approx_equal(1.0, 1.0 + 1e-3)
assert approx_equal(0.0, 1e-13), "near zero, the absolute tolerance applies"
assert not approx_equal(0.0, 1e-9), "1e-9 is not within the absolute tolerance of 1e-12"
assert approx_equal(-2.0, -2.0000001), "negative numbers work too"
assert approx_equal(5, 5.4, rel=0.1), "the relative tolerance can be changed"
```

:::hint
Translate the formula directly: `abs(a - b) <= max(rel * max(abs(a), abs(b)), abs_tol)`.
Think about why a relative tolerance alone fails near zero: what is `rel * max(abs(0.0),
abs(1e-13))`?
:::

:::solution
```python
def approx_equal(a, b, rel=1e-6, abs_tol=1e-12):
    return abs(a - b) <= max(rel * max(abs(a), abs(b)), abs_tol)
```
A **relative** tolerance scales with the numbers: one part in a million of a billion is
1000, so `1e9` and `1e9 + 1` count as equal. Near zero, though, a relative tolerance shrinks
to nothing and even a microscopic rounding error would fail; the **absolute** tolerance is
the floor that handles that case. Taking the larger of the two gives sensible behaviour at
every scale.
:::
:::

:::exercise [medium] Test the boundaries
`grade(score)` returns `"fail"` for scores below 50, `"pass"` from 50 up to (but not
including) 70, and `"distinction"` from 70 to 100. Fill the list `cases` with
`(score, expected)` pairs, like a pytest `parametrize` table. Your cases must all agree with
the correct `grade`, and they must catch four buggy versions, each wrong at a boundary.
Use **at most 8** cases: choose them well.

```python starter
def grade(score):
    if score < 50:
        return "fail"
    elif score < 70:
        return "pass"
    else:
        return "distinction"

cases = [
    (30, "fail"),
    # add your cases here
]

def test_grade():
    for score, expected in cases:
        assert grade(score) == expected, f"grade({score}) should be {expected!r}"
```

```python tests
_real = grade
assert len(cases) <= 8, f"use at most 8 cases, you have {len(cases)}"
for _s, _e in cases:
    assert _real(_s) == _e, f"case ({_s}, {_e!r}) is wrong: the correct grade({_s}) is {_real(_s)!r}"
_mutants = [
    (lambda s: "fail" if s <= 50 else ("pass" if s < 70 else "distinction"), "treats exactly 50 as a fail"),
    (lambda s: "fail" if s < 49 else ("pass" if s < 70 else "distinction"), "lets 49 pass"),
    (lambda s: "fail" if s < 50 else ("pass" if s <= 70 else "distinction"), "treats exactly 70 as a pass"),
    (lambda s: "fail" if s < 50 else ("pass" if s < 69 else "distinction"), "gives 69 a distinction"),
]
for _m, _why in _mutants:
    grade = _m
    try:
        test_grade()
        _caught = False
    except AssertionError:
        _caught = True
    grade = _real
    assert _caught, f"your cases miss a bug: a version that {_why} passes all of them"
```

:::hint
A boundary bug is wrong at, or just next to, the boundary. For a boundary at 50, test both
49 and 50; for 70, test 69 and 70. Typical scores such as 30 or 85 never notice an
off-by-one.
:::

:::solution
```python
def grade(score):
    if score < 50:
        return "fail"
    elif score < 70:
        return "pass"
    else:
        return "distinction"

cases = [
    (30, "fail"),
    (49, "fail"),
    (50, "pass"),
    (69, "pass"),
    (70, "distinction"),
    (100, "distinction"),
]

def test_grade():
    for score, expected in cases:
        assert grade(score) == expected, f"grade({score}) should be {expected!r}"
```
This is **boundary-value analysis**: for each boundary, test the last value on one side and
the first on the other. `49`/`50` pin down the first boundary from both sides and `69`/`70`
the second, so any `<` written as `<=`, or a limit off by one, changes at least one result.
In pytest you would write the same table in `@pytest.mark.parametrize("score, expected",
cases)` and get one named test per row.
:::
:::

:::exercise [hard] Build a test runner
Write `run_tests(namespace)`. `namespace` is a dictionary from names to objects (like
`globals()`). Find every **callable** whose name starts with `test_`, call each with no
arguments, in alphabetical order of name, and return a dictionary with three keys:

* `"passed"`: names of tests that returned normally;
* `"failed"`: names of tests that raised `AssertionError`;
* `"errors"`: names of tests that raised any other exception.

Each list must be in alphabetical order. One test raising must not stop the others.

```python starter
def run_tests(namespace):
    # your code here
    pass
```

```python tests
def _t_ok():
    assert 1 + 1 == 2
def _t_bad():
    assert 1 + 1 == 3
def _t_crash():
    return 1 / 0
def _t_also_ok():
    pass
_ns = {"test_b_ok": _t_ok, "test_a_bad": _t_bad, "test_c_crash": _t_crash,
       "test_d_ok": _t_also_ok, "helper": _t_bad, "test_value": 42}
_r = run_tests(_ns)
assert _r == {"passed": ["test_b_ok", "test_d_ok"], "failed": ["test_a_bad"], "errors": ["test_c_crash"]}, f"got {_r}"
assert run_tests({}) == {"passed": [], "failed": [], "errors": []}, "no tests: three empty lists"
_order = []
_ns2 = {"test_z": lambda: _order.append("z"), "test_m": lambda: _order.append("m"), "test_a": lambda: _order.append("a")}
run_tests(_ns2)
assert _order == ["a", "m", "z"], f"run the tests in alphabetical order, ran {_order}"
```

:::hint
`sorted(name for name, obj in namespace.items() if name.startswith("test_") and
callable(obj))` gives the tests in order (`helper` is skipped by its name, `test_value` by
`callable`). Then, for each, use `try`/`except AssertionError`/`except Exception`, in that
order: `AssertionError` is itself an `Exception`, so the more specific clause must come
first.
:::

:::solution
```python
def run_tests(namespace):
    result = {"passed": [], "failed": [], "errors": []}
    names = sorted(name for name, obj in namespace.items()
                   if name.startswith("test_") and callable(obj))
    for name in names:
        try:
            namespace[name]()
        except AssertionError:
            result["failed"].append(name)
        except Exception:
            result["errors"].append(name)
        else:
            result["passed"].append(name)
    return result
```
Discovery is just a filter on names, which is why pytest's naming rules matter so much. The
`except` clauses are tried in order, and since `AssertionError` is a subclass of
`Exception`, putting `except Exception` first would label every failure an error. The
`else` clause runs only when no exception was raised. Because each call is wrapped in its own
`try`, one crashing test cannot stop the rest: **test isolation**, the property that makes a
test report trustworthy.
:::
:::

:::exercise [hard] Kill the mutants
`parse_reading(line)` turns `"Thuwal, 31.5"` into `("Thuwal", 31.5)`: it splits at the
comma, strips spaces from the city, converts the temperature to a `float`, and raises
`ValueError` unless the line has exactly one comma. Write test functions (any number, each
named `test_...`) that pass for this correct version and that, between them, catch **all
four** buggy versions the checker swaps in. pytest is not available here, so check for an
exception with `try`/`except`.

```python starter
def parse_reading(line):
    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError(f"expected 'city,temperature', got {line!r}")
    city, temp = parts
    return city.strip(), float(temp)

def test_typical_line():
    assert parse_reading("Thuwal,31.5") == ("Thuwal", 31.5)

# add more tests here
```

```python tests
_real = parse_reading
_tests = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
assert len(_tests) >= 2, "write at least one more test function, named test_..."
for _t in _tests:
    try:
        _t()
    except Exception as _e:
        raise AssertionError(f"{_t.__name__} should pass for the correct parse_reading, but raised {type(_e).__name__}: {_e}")

def _m_no_strip(line):
    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError("bad")
    city, temp = parts
    return city, float(temp)

def _m_int(line):
    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError("bad")
    city, temp = parts
    return city.strip(), int(float(temp))

def _m_extra_ok(line):
    parts = line.split(",")
    if len(parts) < 2:
        raise ValueError("bad")
    return parts[0].strip(), float(parts[1])

def _m_swapped(line):
    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError("bad")
    city, temp = parts
    return (city.strip(), float(temp)) if float(temp) >= 0 else (city.strip(), -float(temp))

for _m, _why in [(_m_no_strip, "does not strip spaces from the city"),
                 (_m_int, "throws away the decimal part of the temperature"),
                 (_m_extra_ok, "accepts lines with more than one comma"),
                 (_m_swapped, "drops the minus sign of negative temperatures")]:
    parse_reading = _m
    _caught = False
    for _t in _tests:
        try:
            _t()
        except Exception:
            _caught = True
    parse_reading = _real
    assert _caught, f"no test noticed a parse_reading that {_why}"
```

:::hint
Think about each way the function could go wrong and write one test for it: a line with
spaces around the city, a temperature with a decimal part (your first test already has
one, but check it would notice), a line with **two** commas, and a **negative**
temperature. For the error case:

```text
def test_rejects_two_commas():
    try:
        parse_reading("Dublin,12,13")
    except ValueError:
        return                      # the exception we wanted
    assert False, "expected ValueError for a line with two commas"
```
:::

:::solution
```python
def parse_reading(line):
    parts = line.split(",")
    if len(parts) != 2:
        raise ValueError(f"expected 'city,temperature', got {line!r}")
    city, temp = parts
    return city.strip(), float(temp)

def test_typical_line():
    assert parse_reading("Thuwal,31.5") == ("Thuwal", 31.5)

def test_strips_spaces():
    assert parse_reading("  Dublin , 12 ") == ("Dublin", 12.0)

def test_negative_temperature():
    assert parse_reading("Oymyakon,-50.5") == ("Oymyakon", -50.5)

def test_rejects_two_commas():
    try:
        parse_reading("Dublin,12,13")
    except ValueError:
        return
    assert False, "expected ValueError for a line with two commas"

def test_rejects_no_comma():
    try:
        parse_reading("Kanpur 29")
    except ValueError:
        return
    assert False, "expected ValueError for a line with no comma"
```
Each test targets one rule in the specification: `test_strips_spaces` kills the mutant that
forgets `.strip()`; `test_typical_line` already kills the one that truncates to an integer,
because 31.5 would become 31; `test_rejects_two_commas` kills the one that accepts extra
fields; `test_negative_temperature` kills the one that loses the sign. The "no comma" test
kills none of these four, but it protects a rule that a future change could break. Writing a
test for **every rule** in the specification, including the error rules, is what makes a
suite strong. With pytest you would write the error tests as `with pytest.raises(ValueError):`.
:::
:::

:::summary
- **Automated tests** are code that checks code; run them after every change to catch **regressions**, bugs that come back.
- A test calls the code and checks the result with **`assert`** (Arrange, Act, Assert). pytest **discovers** files named `test_*.py` and functions named `test_*`, runs each separately and reports passes (`.`), failures (`F`) and errors.
- pytest's failure report shows the failing line and the actual values; decide whether the code or the test is wrong. Use `-v`, `-x`, `-k` to control a run, and check the `collected N items` count.
- Choose **typical, boundary, edge and error** cases; test both sides of every boundary. Compare floats with **`pytest.approx`**; check exceptions with **`pytest.raises`**.
- **`parametrize`** runs one test over a table of cases; **fixtures** such as `tmp_path` provide fresh resources.
- Write a failing test before fixing a bug (**TDD**: red, green, refactor), keep tests fast and independent, and let **continuous integration** run them on every push.
:::
