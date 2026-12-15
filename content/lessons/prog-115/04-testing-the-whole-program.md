---
title: "Testing the whole program"
minutes: 70
objectives:
  - "Distinguish unit, integration and end-to-end tests, and say what each kind catches"
  - "Organise tests as test functions and run them with a runner such as `unittest` or pytest"
  - "Test code that uses files with temporary folders, and whole programs with scripted input"
  - "Test error paths, and use randomised and property-based tests to find cases you didn't think of"
  - "Judge how good a set of tests is, using regression tests, coverage and mutants"
---

Every function in your to-do program has its checks, and every check passes. You add a task,
tick it off, quit, and start the program again the next morning. The task is not ticked. No
function is wrong on its own: `handle` ticks the task, `save_tasks` saves whatever it is
given, `load_tasks` loads whatever is in the file. The bug lives *between* them: the main loop
only saves after `add`, and nobody ever checked a whole session from start to restart. Tests
of single functions are essential, but a program is more than its functions. This lesson is
about testing the joins and the whole, and about making your tests find the bugs you didn't
think of.

## Units pass, program fails

There are several levels of testing, distinguished by how much of the program a test
exercises at once:

| Level | Tests | Example | Catches |
|---|---|---|---|
| **Unit test** | one function or class, alone | `parse_task_number("0", 3)` raises `ValueError` | logic mistakes inside one piece |
| **Integration test** | several pieces working together | save a list, load it back, compare | pieces that disagree about how they fit |
| **End-to-end test** (or **system test**) | the whole program, through its real entry point | type a script into `main`, check the transcript | wiring mistakes, like forgetting to save |
| **Acceptance test** | the program against the *specification* | the spec's sample session, line by line | building the wrong thing |

Unit tests are fast, precise (a failure points at one function) and easy to write, so you
want many of them. End-to-end tests are slower and a failure can come from anywhere, but they
are the only ones that test what the user actually experiences. The usual advice is the
**test pyramid**: lots of unit tests at the bottom, fewer integration tests, and a handful
of end-to-end tests at the top.

```text
              /\
             /  \        a few end-to-end tests: whole sessions
            /----\
           /      \      some integration tests: save + load, handle + storage
          /--------\
         /          \    many unit tests: every function, every edge case
        /------------\
```

## Organising tests

So far you have written checks as loose `assert` lines. In a real project, tests live in
**test functions**: functions whose names start with `test_`, each checking one behaviour,
usually kept in their own module (`test_model.py`, `test_storage.py`). A **test runner** is a
program that finds all the test functions, runs each one, and reports which passed and which
failed, carrying on after a failure so you see *all* the problems at once.

A runner is simpler than you might think. Here is a complete one in a dozen lines:

```python run
def parse_task_number(text, count):
    text = text.strip()
    if not text.isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n

# --- the tests ---
def test_valid_numbers():
    assert parse_task_number("1", 3) == 1
    assert parse_task_number(" 3 ", 3) == 3

def test_out_of_range():
    for text in ["0", "4"]:
        try:
            parse_task_number(text, 3)
        except ValueError:
            continue
        raise AssertionError(f"{text!r} should be rejected")

def test_negative_is_not_a_number():
    try:
        parse_task_number("-1", 3)
    except ValueError as e:
        assert str(e) == "Please give a task number.", str(e)

def test_a_wrong_expectation():          # deliberately wrong, to see a failure
    assert parse_task_number("2", 3) == 3, "expected 3"

# --- a tiny test runner ---
passed = failed = 0
for name, obj in list(globals().items()):
    if name.startswith("test_") and callable(obj):
        try:
            obj()
            print(f"PASS  {name}")
            passed += 1
        except Exception as e:
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
            failed += 1
print(f"{passed} passed, {failed} failed")
```

Python's standard library includes a full test runner, **`unittest`**. Tests are methods of
a class that inherits from `unittest.TestCase`, and it provides checks such as `assertEqual`,
which print both values when they differ, and `assertRaises`, which checks that an error is
raised:

```python run
import sys, unittest

def parse_task_number(text, count):
    text = text.strip()
    if not text.isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n

class TestParseTaskNumber(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_task_number(" 2 ", 3), 2)

    def test_zero_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_task_number("0", 3)

    def test_message_names_the_number(self):
        with self.assertRaisesRegex(ValueError, "There is no task 9"):
            parse_task_number("9", 3)

suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestParseTaskNumber)
unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
```

(On your own computer you would just run `python -m unittest` in the project folder, and it
finds every file named `test*.py`.) Most Python projects today use **pytest**, a third-party
runner that lets you write tests as plain functions with plain `assert`, exactly like the
first example, and explains failures in detail:

```text
$ python -m pytest -q
.....F
==================== FAILURES ====================
____________ test_a_wrong_expectation ____________
    def test_a_wrong_expectation():
>       assert parse_task_number("2", 3) == 3
E       assert 2 == 3
E        +  where 2 = parse_task_number('2', 3)
test_model.py:28: AssertionError
1 failed, 5 passed in 0.02s
```

A common project layout keeps the tests next to the package:

```text
todo-project/
    todo/                 the package (lesson 2)
        __init__.py  __main__.py  model.py  commands.py  storage.py
    tests/
        test_model.py     unit tests
        test_storage.py   integration tests (real files in temporary folders)
        test_session.py   end-to-end tests (scripted sessions)
```

## Integration tests: pieces that must agree

An integration test checks that two pieces agree about how they fit together. For storage,
the natural integration test is a **round trip**: save some data, load it back, and check you
get what you started with. Tests must not touch your real files, so they work in a
**temporary folder** that is deleted afterwards; `tempfile.TemporaryDirectory()` makes one.

:::example A round trip finds a bug that unit tests missed
**Problem.** A CSV version of the storage has two unit tests, and both pass: one checks that
`save_csv` writes the right header, and one loads a hand-written test file whose `done`
column holds `True` or is empty. Yet users report that every task is ticked after a restart.
Find the bug with an integration test, and fix it.

**Plan.** Save a list with one done and one open task, load it back, compare.

**Solution.**

1. Write the round-trip test in a temporary folder:

```python run
import csv, os, tempfile
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def save_csv(tasks, path):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "done"])
        for t in tasks:
            writer.writerow([t.text, t.done])

def load_csv(path):
    with open(path, newline="") as f:
        return [Task(row["text"], bool(row["done"])) for row in csv.DictReader(f)]

def test_round_trip(save, load):
    original = [Task("Buy milk", True), Task("Call Sam, then Ana", False)]
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "tasks.csv")
        save(original, path)
        print("file contents:", repr(open(path).read()))
        loaded = load(path)
    print("original:", original)
    print("loaded:  ", loaded)
    print("PASS" if loaded == original else "FAIL")

test_round_trip(save_csv, load_csv)
```

2. Read the evidence. The file stores the words `True` and `False`, because `csv.writer`
   turns each value into a string. `load_csv` turns them back with `bool(...)`, but `bool`
   of **any** non-empty string is `True`, including `bool("False")`. Each unit test was
   consistent with its author's belief about the file ("an open task has an empty cell"),
   but the two units disagreed with each other.

3. Fix the loader to decide by the actual text, then rerun the same test:

```python run
import csv, os, tempfile
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def save_csv(tasks, path):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "done"])
        for t in tasks:
            writer.writerow([t.text, t.done])

def load_csv(path):
    with open(path, newline="") as f:
        return [Task(row["text"], row["done"] == "True") for row in csv.DictReader(f)]

original = [Task("Buy milk", True), Task("Call Sam, then Ana", False), Task('Say "hi"')]
with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "tasks.csv")
    save_csv(original, path)
    print("PASS" if load_csv(path) == original else "FAIL")
```

**Check.** The round trip now passes, including a text with a comma and one with quotes,
which the `csv` module quotes correctly. The lesson: a unit test checks a piece against what
*you* think the other pieces do; only an integration test checks it against what they
*actually* do.
:::

## End-to-end tests: the whole program, scripted

An end-to-end test runs the program through its real entry point, `main`, as a user would.
Lesson 3's design pays off here: because `main` takes `input_fn` and `print_fn`, a test can
feed it a script and collect everything it prints, a **transcript**. Comparing a transcript
with a stored, known-good one is called a **golden test** (or snapshot test).

:::example The bug that only a whole session reveals
**Problem.** Write an end-to-end test of the to-do program that spans *two* runs: in the
first, add two tasks, tick one off and quit; in the second, list the tasks. Use it to find
and fix the bug from the start of the lesson.

**Plan.** A helper `run_session(path, lines)` runs `main` once with scripted input and
returns the printed lines. Run it twice on the same file in a temporary folder.

**Solution.**

```python run
import copy, json, os, tempfile
from dataclasses import dataclass, asdict

@dataclass
class Task:
    text: str
    done: bool = False

def load_tasks(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [Task(**d) for d in json.load(f)]

def save_tasks(tasks, path):
    with open(path, "w") as f:
        json.dump([asdict(t) for t in tasks], f)

def handle(tasks, command, argument):
    if command == "add":
        tasks.append(Task(argument))
        return f"Added task {len(tasks)}."
    if command == "done":
        tasks[int(argument) - 1].done = True
        return f"Task {argument} done."
    if command == "list":
        return "\n".join(f"{n}. [{'x' if t.done else ' '}] {t.text}"
                         for n, t in enumerate(tasks, start=1)) or "No tasks."
    return f"Unknown command {command!r}."

def main_buggy(path, input_fn=input, print_fn=print):
    tasks = load_tasks(path)
    while True:
        parts = input_fn("> ").strip().split(maxsplit=1)
        command = parts[0].lower() if parts else ""
        argument = parts[1] if len(parts) == 2 else ""
        if command == "quit":
            print_fn("Bye!")
            return
        print_fn(handle(tasks, command, argument))
        if command == "add":                      # the bug: only add is saved
            save_tasks(tasks, path)

def run_session(main, path, lines):
    """Run main once with scripted input; return everything it printed, line by line."""
    printed = []
    feed = iter(lines)
    main(path, input_fn=lambda prompt="": next(feed), print_fn=printed.append)
    return "\n".join(printed).split("\n")

def test_tick_survives_restart(main):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "todo.json")
        run_session(main, path, ["add Buy milk", "add Call Sam", "done 1", "quit"])
        second = run_session(main, path, ["list", "quit"])
    expected = ["1. [x] Buy milk", "2. [ ] Call Sam", "Bye!"]
    print("PASS" if second == expected else f"FAIL: second run printed {second}")

test_tick_survives_restart(main_buggy)

def main_fixed(path, input_fn=input, print_fn=print):
    tasks = load_tasks(path)
    while True:
        parts = input_fn("> ").strip().split(maxsplit=1)
        command = parts[0].lower() if parts else ""
        argument = parts[1] if len(parts) == 2 else ""
        if command == "quit":
            print_fn("Bye!")
            return
        before = copy.deepcopy(tasks)
        print_fn(handle(tasks, command, argument))
        if tasks != before:                       # save after *any* change
            save_tasks(tasks, path)

test_tick_survives_restart(main_fixed)
```

**Check.** The buggy version fails with `1. [ ] Buy milk`: the tick never reached the file.
The fix saves whenever the list changed, which also covers commands added in future
(`remove`, `edit`, `clear`) without anyone having to remember to add them to a list. Every
function had passing unit tests; only a test of the *whole* program, across a restart, could
see this bug.
:::

## Testing what goes wrong

Beginners test that the program works. Experienced testers spend at least as much effort on
how it fails, because error paths are where users get stuck and where data gets lost. For
every error case in the specification, write a test that the program responds exactly as
specified, and that nothing was damaged.

The to-do spec says: a damaged save file prints a warning, is renamed `todo.json.bad`, and
the program starts with an empty list. That is a promise about files, so the test sets up a
damaged file in a temporary folder and checks all three parts:

```python run
import json, os, tempfile

def load_tasks_safely(path, warn=print):
    """Load the task list; a damaged file is set aside as PATH.bad and [] is returned."""
    if not os.path.exists(path):
        return []
    try:
        with open(path) as f:
            data = json.load(f)
        return [(d["text"], d["done"]) for d in data]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        os.replace(path, path + ".bad")
        warn(f"Warning: {os.path.basename(path)} was damaged ({type(e).__name__}); "
             f"it was renamed {os.path.basename(path)}.bad")
        return []

def test_damaged_file(contents):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "todo.json")
        with open(path, "w") as f:
            f.write(contents)
        warnings = []
        tasks = load_tasks_safely(path, warn=warnings.append)
        assert tasks == [], "start with an empty list"
        assert len(warnings) == 1, "warn the user exactly once"
        assert not os.path.exists(path), "the damaged file is moved away..."
        with open(path + ".bad") as f:
            assert f.read() == contents, "...and kept intact, not deleted"
    print(f"PASS for {contents!r}")

test_damaged_file('[{"text": "Buy milk", "do')       # cut off half-way
test_damaged_file('[{"txt": "Buy milk"}]')            # wrong key
test_damaged_file('42')                               # valid JSON, wrong shape
test_damaged_file('')                                 # empty file
```

Notice the last assertion: it checks that the user's data was *kept*. A loader that simply
deleted bad files would pass a careless test and lose someone's month of tasks.

## Tests that think for you: random inputs and properties

Every test so far uses inputs you chose, so it can only find bugs you were already half
expecting. A **randomised test** generates many inputs automatically. Since you can't know
the exact expected output for a random input, you check a **property** instead: a rule that
must hold for *every* input. Good properties include:

* **Round trip**: `load(save(x)) == x` for every list `x`.
* **Invariants**: `split_bill(total, people)` always adds up to `total`, and the shares
  differ by at most 1.
* **Agreement with a simple model**: a fast, clever implementation gives the same answers as
  a slow, obviously correct one.

```python run
import json, os, random, tempfile

def save(tasks, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(tasks, f)

def load(path):
    with open(path, encoding="utf-8") as f:
        return [tuple(t) for t in json.load(f)]

def split_bill(total, people):
    q, r = divmod(total, people)
    return [q + 1] * r + [q] * (people - r)

rng = random.Random(2026)          # a fixed seed: the same "random" cases every run
ALPHABET = "abc XYZ,;\"'\\\n\té€🙂"

with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "t.json")
    for trial in range(300):
        tasks = [("".join(rng.choice(ALPHABET) for _ in range(rng.randint(1, 12))),
                  rng.random() < 0.5) for _ in range(rng.randint(0, 6))]
        save(tasks, path)
        assert load(path) == tasks, f"round trip failed for {tasks!r}"
print("round trip: 300 random lists survived")

for trial in range(1000):
    total, people = rng.randint(0, 10_000), rng.randint(1, 50)
    shares = split_bill(total, people)
    assert len(shares) == people and sum(shares) == total, (total, people)
    assert max(shares) - min(shares) <= 1, (total, people, shares)
    assert shares == sorted(shares, reverse=True), (total, people, shares)
print("split_bill: 1000 random cases obey every property")
```

The alphabet deliberately includes the awkward characters (quotes, backslashes, newlines,
tabs, accented letters, an emoji) that break hand-made file formats. Always use a **fixed
seed** (`random.Random(2026)`) so that a failure can be reproduced exactly.

This idea, taken further, is **property-based testing**. The library **Hypothesis** generates
inputs cleverly (it tries empty lists, huge numbers and strange characters first) and, when a
property fails, *shrinks* the failing input to the smallest example that still fails, so you
are shown `[("\\", False)]` rather than a list of 40 random tasks.

## How good are your tests?

Passing tests prove only that the program does what the tests check. Three ideas help you
judge whether they check enough.

**Regression tests.** Every time you find a bug, first write a test that fails because of it,
then fix the bug and watch the test pass. The test stays in the suite for ever, so that bug
can never come back silently. The round-trip and restart tests above are exactly this.

**Coverage.** A coverage tool records which lines of your program ran during the tests. A
line that never ran was never tested. The standard Python tool is **coverage.py**:

```text
$ python -m coverage run -m pytest
$ python -m coverage report -m
Name               Stmts   Miss  Cover   Missing
------------------------------------------------
todo/commands.py      48      3    94%   61-63
todo/storage.py       22      5    77%   30-34
```

"Missing 30-34" in `storage.py` might be the damaged-file branch: a clear hint for the next
test. But 100% coverage is not 100% correct: a line can run without its result ever being
checked.

**Mutants.** The sharpest question is: *if the code were wrong, would a test notice?*
**Mutation testing** answers it by making small deliberate changes to your code (`<` becomes
`<=`, `+ 1` becomes `- 1`, `True` becomes `False`), each one a **mutant**, and running your
tests against each. A mutant that no test catches reveals a gap. Tools such as **mutmut** do
this automatically; you did it by hand in lesson 1's "Examples that catch bugs", and you will
again in the exercises.

:::warning Common mistakes
1. **Only unit tests.** All the pieces pass and the program still fails at the joins. Add at
   least one round-trip test per file format and one end-to-end session test.
2. **Tests that touch real files.** A test that writes `todo.json` in your project folder can
   destroy your real data, or pass only because of a file left over from yesterday. Use
   temporary folders.
3. **Tests that depend on each other or on order.** Each test should set up its own data from
   scratch. If `test_b` only passes after `test_a`, both are fragile.
4. **Testing only the happy path.** Every error case in the spec needs a test, including a
   check that nothing was lost or changed.
5. **Unseeded randomness.** A random test that fails once and never again is useless. Fix the
   seed, and print the failing input in the assertion message.
6. **Trusting coverage.** A line that ran is not a line that was checked. Ask whether a wrong
   result would make some test fail.
:::

:::quiz Quick check
- q: "Saving a list of tasks to a file and loading it back, then comparing, is which kind of test?"
  options: ["A unit test", "An integration test", "An acceptance test", "A mutation test"]
  answer: B
  solution: |
    1. The test exercises two pieces, `save` and `load`, plus the file between them.
    2. It checks that they agree with each other, which is the job of an integration test.
    3. A unit test checks one piece alone; an acceptance test checks the program against the spec as a whole; mutation testing judges the tests themselves.
- q: "What does `bool(\"False\")` evaluate to in Python?"
  options: ["`False`", "`True`", "`None`", "It raises `ValueError`"]
  answer: B
  solution: |
    1. `bool` of a string asks only whether the string is empty.
    2. `"False"` has five characters, so it is not empty.
    3. So the result is `True`. This is the bug in the CSV loader: you must compare the text, `row["done"] == "True"`.
- q: "Why should a randomised test use a fixed seed such as `random.Random(2026)`?"
  options: ["It makes the test run faster.", "It makes the random numbers better.", "So that a failure can be reproduced exactly on the next run.", "Python requires a seed for random numbers."]
  answer: C
  solution: |
    1. With a fixed seed, the generator produces the same sequence of 'random' cases on every run.
    2. If a case fails, rerunning the test produces the same case, so you can debug it.
    3. A seed does not change speed or quality (A, B), and Python does not require one (D).
- q: "Which statements about coverage are true? Select all that apply."
  type: multi
  options: ["A line that no test runs is certainly untested.", "100% coverage proves the program is correct.", "Coverage can point you at an untested branch, such as an error path.", "A line can be covered even if no test checks its result."]
  answer: [A, C, D]
  solution: |
    1. A: if a line never runs during the tests, nothing about it was tested. True.
    2. B: false. Coverage only records which lines ran, not whether their results were checked.
    3. C: true. Uncovered line numbers often belong to an error branch you forgot.
    4. D: true, which is exactly why B is false.
:::

## Exercises

:::exercise [easy] Write the test
Write a test function `test_parse_task_number()` that checks `parse_task_number(text,
count)` from lesson 3: it returns the number for valid input (spaces allowed), and raises
`ValueError` when the text is not all digits or the number is outside 1 to `count`. The
automatic tests run your test function against a correct version, where it must pass, and
against three buggy versions, where it must fail.

```python starter
def parse_task_number(text, count):
    text = text.strip()
    if not text.isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n

def test_parse_task_number():
    assert parse_task_number("2", 3) == 2
    # add more checks here
```

```python tests
_correct = parse_task_number
def _bug_allows_zero(text, count):
    text = text.strip()
    if not text.isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 0 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n
def _bug_no_upper_limit(text, count):
    text = text.strip()
    if not text.isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if n < 1:
        raise ValueError(f"There is no task {n}.")
    return n
def _bug_no_strip(text, count):
    if not text.isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n
parse_task_number = _correct
test_parse_task_number()          # must pass on the correct version
for _bug in [_bug_allows_zero, _bug_no_upper_limit, _bug_no_strip]:
    parse_task_number = _bug
    try:
        test_parse_task_number()
    except (AssertionError, ValueError):
        pass
    else:
        raise AssertionError(f"your test does not catch {_bug.__name__}")
    finally:
        parse_task_number = _correct
```

:::hint
Each buggy version gets one boundary wrong. Test both boundaries from both sides (`"1"`,
`"3"`, `"0"`, `"4"` with `count=3`) and a number with spaces around it. For an expected
error, use `try`/`except ValueError` and raise an `AssertionError` in the `else` branch.
:::

:::solution
```python
def parse_task_number(text, count):
    text = text.strip()
    if not text.isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n

def _rejects(text, count):
    try:
        parse_task_number(text, count)
    except ValueError:
        return True
    return False

def test_parse_task_number():
    assert parse_task_number("2", 3) == 2
    assert parse_task_number("1", 3) == 1          # lower boundary
    assert parse_task_number("3", 3) == 3          # upper boundary
    assert parse_task_number(" 2 ", 3) == 2        # spaces allowed
    assert _rejects("0", 3), "0 is not a task"
    assert _rejects("4", 3), "4 is past the end"
    assert _rejects("two", 3)
    assert _rejects("-1", 3)
```
Each assertion is aimed at one possible mistake: `"0"` catches the off-by-one lower limit,
`"4"` the missing upper limit, `" 2 "` the missing `strip`. (In the no-strip version,
`" 2 ".isdigit()` is `False`, so it raises `ValueError` instead of returning 2; the
automatic tests count that as your test catching it.) A small helper, `_rejects`, keeps the
error checks to one readable line each.
:::
:::

:::exercise [easy] A test runner
Write `run_tests(namespace)`. `namespace` is a dictionary of names to objects (such as
`globals()`). Run every callable whose name starts with `test_`, in alphabetical order of
name. A test passes if it returns without raising anything; any exception is a failure.
Return a tuple `(passed, failed)` of two lists of names, each in alphabetical order.

```python starter
def run_tests(namespace):
    # your code here
    pass
```

```python tests
def _t_ok(): assert 1 + 1 == 2
def _t_bad(): assert 1 + 1 == 3
def _t_crash(): return [][0]
ns = {"test_b_ok": _t_ok, "test_a_bad": _t_bad, "test_c_crash": _t_crash,
      "helper": _t_bad, "test_value": 42, "TEST_upper": _t_bad}
assert run_tests(ns) == (["test_b_ok"], ["test_a_bad", "test_c_crash"]), run_tests(ns)
assert run_tests({}) == ([], [])
order = []
ns2 = {"test_z": lambda: order.append("z"), "test_m": lambda: order.append("m")}
run_tests(ns2)
assert order == ["m", "z"], "run the tests in alphabetical order"
```

:::solution
```python
def run_tests(namespace):
    passed, failed = [], []
    for name in sorted(namespace):
        obj = namespace[name]
        if not (name.startswith("test_") and callable(obj)):
            continue
        try:
            obj()
        except Exception:
            failed.append(name)
        else:
            passed.append(name)
    return passed, failed
```
Catching `Exception` (not just `AssertionError`) matters: a test that crashes with
`IndexError` has failed just as surely as one whose assertion is false, and the runner must
carry on to the next test either way. Running in sorted order makes results repeatable.
Real runners add timing, captured output and tracebacks, but this is their heart.
:::
:::

:::exercise [medium] Fix the round trip
`save_csv` and `load_csv` don't agree: tasks that were open come back done. Fix `load_csv`
(not `save_csv`) so that every list of tasks survives a round trip, including texts with
commas, quotes and line breaks.

```python starter
import csv
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def save_csv(tasks, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "done"])
        for t in tasks:
            writer.writerow([t.text, t.done])

def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [Task(row["text"], bool(row["done"])) for row in csv.DictReader(f)]
```

```python tests
import os, tempfile, random
def _round_trip(tasks):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.csv")
        save_csv(tasks, p)
        return load_csv(p)
assert _round_trip([]) == []
assert _round_trip([Task("a", False)]) == [Task("a", False)], "an open task must stay open"
assert _round_trip([Task("a", True)]) == [Task("a", True)]
weird = [Task('He said "hi", then left', False), Task("line one\nline two", True), Task("tab\there")]
assert _round_trip(weird) == weird
_rng = random.Random(7)
for _ in range(100):
    ts = [Task("".join(_rng.choice('ab ,"\n\'é') for _ in range(_rng.randint(1, 8))), _rng.random() < 0.5)
          for _ in range(_rng.randint(0, 5))]
    assert _round_trip(ts) == ts, ts
```

:::solution
```python
import csv
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def save_csv(tasks, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "done"])
        for t in tasks:
            writer.writerow([t.text, t.done])

def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [Task(row["text"], row["done"] == "True") for row in csv.DictReader(f)]
```
`csv.writer` writes `True` and `False` as the words `"True"` and `"False"`, and `bool` of
any non-empty string is `True`. Comparing with `"True"` reads the flag correctly. The text
column needed no fix: `csv` quotes fields with commas, quotes or line breaks, as long as the
file is opened with `newline=""`. The random part of the test checks exactly that.
:::
:::

:::exercise [medium] A session harness
Write `run_session(main, lines)`. `main` is a program's entry point that takes two keyword
arguments, `input_fn` and `print_fn`. Run it with a fake `input_fn` that returns the strings
in `lines` one at a time (ignoring the prompt), and a `print_fn` that records what is
printed. Return the printed text as a list of lines (a printed string containing `\n` counts
as several lines). If `main` asks for more input than `lines` provides, raise
`RuntimeError("script ran out of input")`.

```python starter
def run_session(main, lines):
    # your code here
    pass
```

```python tests
def _echo_main(input_fn=input, print_fn=print):
    print_fn("Echo! Type stop to end.")
    while True:
        line = input_fn("> ")
        if line == "stop":
            print_fn("Bye!")
            return
        print_fn(line.upper() + "\n" + line[::-1])
assert run_session(_echo_main, ["hi", "abc", "stop"]) == [
    "Echo! Type stop to end.", "HI", "ih", "ABC", "cba", "Bye!"]
assert run_session(_echo_main, ["stop"]) == ["Echo! Type stop to end.", "Bye!"]
try:
    run_session(_echo_main, ["hi"])
except RuntimeError as e:
    assert str(e) == "script ran out of input"
else:
    raise AssertionError("should raise RuntimeError when the script runs out")
assert run_session(_echo_main, ["stop", "unused"])[-1] == "Bye!"
```

:::hint
Keep an iterator, `feed = iter(lines)`. Inside your fake input function, `next(feed)` raises
`StopIteration` when the lines run out: catch it and raise the `RuntimeError` instead. For
output, append each printed string to a list, then join with `"\n"` and split again.
:::

:::solution
```python
def run_session(main, lines):
    feed = iter(lines)
    printed = []

    def fake_input(prompt=""):
        try:
            return next(feed)
        except StopIteration:
            raise RuntimeError("script ran out of input") from None

    main(input_fn=fake_input, print_fn=printed.append)
    if not printed:
        return []
    return "\n".join(printed).split("\n")
```
`printed.append` is itself a function that takes one argument, so it can stand in for
`print` directly. Turning `StopIteration` into a clear `RuntimeError` matters: a script that
forgets `quit` should fail with a helpful message, not hang or crash somewhere confusing.
(`from None` hides the internal `StopIteration` from the traceback.) With this harness, every
sample session in your specification becomes an end-to-end test.
:::
:::

:::exercise [hard] Test against a model
`TaskList` is a class with `add(text)` (returns the new task's number), `done(n)`,
`remove(n)` (returns the removed text) and `items()` (returns a list of `(text, done)`
tuples); numbers count from 1. Write `check_against_model(make_list, steps, seed)`, a
model-based random test:

* create `tl = make_list()` and a **model**: a plain list of `[text, done]` pairs;
* using `random.Random(seed)`, do `steps` random operations. Choose `add` (with a random
  short text) when the list is empty, otherwise any of `add`, `done` or `remove` on a random
  valid number. Apply each operation to both `tl` and the model, compare return values where
  there are any, and compare `tl.items()` with the model;
* keep a history of the operations as strings like `"add 'xy'"`, `"done 2"`, `"remove 1"`;
* if `tl` raises an exception or disagrees with the model, raise `AssertionError` with a
  message containing the history so far;
* otherwise return `steps`.

```python starter
import random

def check_against_model(make_list, steps, seed):
    # your code here
    pass
```

```python tests
class _Good:
    def __init__(self): self._t = []
    def add(self, text): self._t.append([text, False]); return len(self._t)
    def done(self, n): self._t[n - 1][1] = True
    def remove(self, n): return self._t.pop(n - 1)[0]
    def items(self): return [(a, b) for a, b in self._t]
class _BugDoneIndex(_Good):
    def done(self, n): self._t[n % len(self._t)][1] = True
class _BugRemoveReturn(_Good):
    def remove(self, n): self._t.pop(n - 1); return "?"
class _BugAddNumber(_Good):
    def __init__(self): super().__init__(); self._count = 0
    def add(self, text):
        self._count += 1; self._t.append([text, False]); return self._count
class _BugSharedRow(_Good):
    def add(self, text):
        if self._t and self._t[-1][0] == text:
            self._t.append(self._t[-1])
        else:
            self._t.append([text, False])
        return len(self._t)
assert check_against_model(_Good, 300, 1) == 300
for s in range(5):
    assert check_against_model(_Good, 200, s) == 200
for _bug in [_BugDoneIndex, _BugRemoveReturn, _BugAddNumber]:
    try:
        check_against_model(_bug, 300, 1)
    except AssertionError as e:
        assert "add" in str(e), "the message should include the history of operations"
    else:
        raise AssertionError(f"your checker misses {_bug.__name__}")
```

:::hint
Wrap each step in `try`/`except Exception as e` and re-raise as
`AssertionError(f"... after {history}: {e!r}")`. Pick the operation first, append its
description to `history`, then apply it to the model (where you know it is right) and to
`tl`. Use short texts from a tiny alphabet, such as `"ab"`, so repeated texts happen often:
many bugs only show up with duplicates.
:::

:::solution
```python
import random

def check_against_model(make_list, steps, seed):
    rng = random.Random(seed)
    tl = make_list()
    model = []
    history = []
    for _ in range(steps):
        try:
            if not model or rng.random() < 0.4:
                text = "".join(rng.choice("ab") for _ in range(rng.randint(1, 2)))
                history.append(f"add {text!r}")
                model.append([text, False])
                got = tl.add(text)
                assert got == len(model), f"add returned {got}, expected {len(model)}"
            else:
                n = rng.randint(1, len(model))
                if rng.random() < 0.5:
                    history.append(f"done {n}")
                    model[n - 1][1] = True
                    tl.done(n)
                else:
                    history.append(f"remove {n}")
                    expected = model.pop(n - 1)[0]
                    got = tl.remove(n)
                    assert got == expected, f"remove returned {got!r}, expected {expected!r}"
            actual = tl.items()
            wanted = [(text, done) for text, done in model]
            assert actual == wanted, f"items() is {actual}, model says {wanted}"
        except Exception as e:
            raise AssertionError(f"failed after {history}: {e}") from None
    return steps
```
The model is deliberately the dumbest possible implementation, a list of pairs, so it is
obviously right; the test's power comes from comparing the real class with it after *every*
step of hundreds of random sequences. The bugs it catches (wrong indexing, a wrong return
value, numbering that ignores removals) are the kind that only appear after a particular
sequence of operations, which hand-written tests easily miss. The history in the message
lets you replay the failure by hand. (The tests include one extra buggy class, sharing rows
between equal texts, that your checker might or might not catch: try it and see why.)
:::
:::

:::exercise [hard] Kill the mutants
`days_in_month(year, month)` returns the number of days in a month of the Gregorian calendar,
and raises `ValueError` if `month` is not from 1 to 12. (February has 29 days in leap years:
years divisible by 4, except those divisible by 100, unless also divisible by 400.) Write
`test_days_in_month()` so that it passes on the correct version and fails on each of five
mutants hidden in the tests.

```python starter
def days_in_month(year, month):
    if not 1 <= month <= 12:
        raise ValueError(f"no month {month}")
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    return 30 if month in (4, 6, 9, 11) else 31

def test_days_in_month():
    assert days_in_month(2025, 1) == 31
    # add more checks here
```

```python tests
_correct = days_in_month
def _m_no_century(year, month):
    if not 1 <= month <= 12: raise ValueError(month)
    if month == 2: return 29 if year % 4 == 0 else 28
    return 30 if month in (4, 6, 9, 11) else 31
def _m_no_400(year, month):
    if not 1 <= month <= 12: raise ValueError(month)
    if month == 2: return 29 if (year % 4 == 0 and year % 100 != 0) else 28
    return 30 if month in (4, 6, 9, 11) else 31
def _m_alternating(year, month):
    if not 1 <= month <= 12: raise ValueError(month)
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    return 31 if month % 2 == 1 else 30
def _m_december(year, month):
    if not 1 <= month < 12: raise ValueError(month)
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    return 30 if month in (4, 6, 9, 11) else 31
def _m_no_check(year, month):
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    return 30 if month in (4, 6, 9, 11) else 31
days_in_month = _correct
test_days_in_month()
for _m in [_m_no_century, _m_no_400, _m_alternating, _m_december, _m_no_check]:
    days_in_month = _m
    try:
        test_days_in_month()
    except (AssertionError, ValueError):
        pass
    else:
        raise AssertionError(f"your test lets the mutant {_m.__name__} survive")
    finally:
        days_in_month = _correct
```

:::hint
Think about what each kind of mutant would get wrong. The leap-year rule has three parts, so
you need a February in a year that tests each: 2024, 2023, 1900 and 2000. Months alternate
31 and 30 until July, but July and August both have 31 days. And check both invalid
neighbours of the valid range, 0 and 13, as well as December itself.
:::

:::solution
```python
def days_in_month(year, month):
    if not 1 <= month <= 12:
        raise ValueError(f"no month {month}")
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    return 30 if month in (4, 6, 9, 11) else 31

def _raises(month):
    try:
        days_in_month(2025, month)
    except ValueError:
        return True
    return False

def test_days_in_month():
    assert days_in_month(2025, 1) == 31
    expected = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    for month, days in enumerate(expected, start=1):
        assert days_in_month(2025, month) == days, f"month {month}"
    assert days_in_month(2024, 2) == 29      # divisible by 4
    assert days_in_month(2023, 2) == 28      # not divisible by 4
    assert days_in_month(1900, 2) == 28      # divisible by 100: not leap
    assert days_in_month(2000, 2) == 29      # divisible by 400: leap after all
    assert _raises(0) and _raises(13)
```
Checking all twelve months of an ordinary year kills the "alternating" mutant (which gets
August wrong) and the "December" mutant (which rejects month 12). The four Februaries pin down
each clause of the leap-year rule: 1900 kills the mutant that ignores centuries and 2000
kills the one that forgets the 400 rule. Months 0 and 13 kill the mutant with no check
(month 13 would return 31). This is mutation testing by hand: each assertion is justified by
a mistake it catches.
:::
:::

:::summary
- **Unit tests** check one piece, **integration tests** check pieces together, **end-to-end tests** check the whole program through `main`; **acceptance tests** check it against the spec. Follow the **test pyramid**: many small tests, a few big ones.
- Put tests in `test_` functions run by a **test runner**: `unittest` (standard library) or **pytest** (the common choice).
- Test files with **round trips** in **temporary folders**; never let tests touch real data.
- Test the whole program by injecting a scripted `input_fn` and capturing `print_fn`: a **transcript** compared with a known-good one is a **golden test**.
- Test every error path, including that nothing was lost.
- **Randomised** and **property-based** tests (round trips, invariants, agreement with a **model**) find cases you didn't think of; fix the seed. **Hypothesis** does this well.
- Judge your tests with **regression tests** for every bug, **coverage** (lines that ran) and **mutation testing** (would a wrong program fail?).
:::
