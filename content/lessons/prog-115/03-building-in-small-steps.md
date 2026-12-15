---
title: "Building in small steps"
minutes: 65
objectives:
  - "Explain why writing a whole program before running it fails, and what to do instead"
  - "Start a project with a walking skeleton that runs end to end"
  - "Separate a program's logic from its input and output so each step can be checked"
  - "Add features test-first with the red, green, refactor cycle"
  - "Find the change that broke a program by bisection, and refactor safely"
---

You have a specification and a design, and you are keen. You write the whole to-do program
in one sitting: three hundred lines, every command, the save file, the help text. You press
**Run**, and the screen fills with a traceback. You fix it and run again: a different
traceback. After the fifth fix the program starts, but `done 2` ticks the wrong task, and
`list` crashes after a `remove`. Which of the three hundred lines is wrong? It could be any
of them, or two of them working against each other. Experienced programmers almost never
work like this. They grow a program the way you would build a bridge you have to walk on
while it is being built: in small steps, each of which leaves something that works. This
lesson shows you how.

## Why big-bang programming fails

Writing everything and then running it is called **big-bang development** (or big-bang
integration). Its problem is simple arithmetic. If you change one line and the program
breaks, the bug is almost certainly in that line. If you change three hundred lines, the bug
could be anywhere in them, and there may be several bugs that hide each other.

**Incremental development** means growing the program in small steps, running and checking
it after each one:

```text
        +------------------------------------------+
        |                                          |
        v                                          |
   choose the next small step  ->  write it  ->  run and check  -- works? -- yes --+
                                                   |
                                                   no: the bug is in what you just wrote
```

A "small step" is something you can write in a few minutes and check in a few seconds: one
new command, one new error message, one new field. The golden rule: **always keep the
program working**. At the end of every step you have a program that runs, does a little more
than before, and does everything it did before.

There is a hidden benefit too. A working program after every step means that if you run out
of time, you have something to hand in: a program with five of its eight features, not one
with eight half-finished features and zero that work.

## Start with a walking skeleton

The first step is the strangest. Instead of writing the most interesting part (say, the
storage), write the *thinnest possible version of the whole program*: something that starts,
reads input, replies and stops, with almost nothing in between. This is called a **walking
skeleton**: all the bones, no muscle, but it walks.

For the to-do program, the skeleton reads commands in a loop, understands only `quit`, and
replies "not built yet" to everything else. One design decision makes everything that
follows easier: the main loop does **not** call `input` and `print` directly. It receives
them as parameters, with the real functions as defaults. That way a test can hand it a
**fake** input function that "types" a prepared script.

```python run
def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    return parts[0].lower(), (parts[1].strip() if len(parts) == 2 else "")

def handle(tasks, line):
    """Carry out one command line. Return (reply, keep_going)."""
    command, argument = parse_command(line)
    if command == "quit":
        return "Bye!", False
    return f"Not built yet: {command!r}", True

def main(input_fn=input, print_fn=print):
    tasks = []
    keep_going = True
    while keep_going:
        line = input_fn("> ")
        reply, keep_going = handle(tasks, line)
        print_fn(reply)

def scripted(lines):
    """Return a fake input function that 'types' the given lines, echoing them."""
    remaining = iter(lines)
    def fake_input(prompt=""):
        line = next(remaining)
        print(prompt + line)
        return line
    return fake_input

main(scripted(["add Buy milk", "list", "quit"]))
```

That is the whole program, start to finish, in twenty lines. It does nothing useful yet, but
every later step is now "make one reply less useless", and after each one you can run the
same script and watch the transcript improve.

Notice that `handle` is a **stub** for most commands: it has its final interface
(`(tasks, line) -> (reply, keep_going)`), but most of its behaviour is a placeholder. Stubs
let you build the outside of the program before the inside.

## Separate the core from input and output

Look again at the skeleton's shape. All the decisions live in `handle`, which takes data and
returns data: it never reads the keyboard or prints. All the input and output live in
`main`, which makes no decisions. This split has a name: a **functional core** (the logic,
as functions from data to data) inside an **imperative shell** (the thin outer layer that
talks to the user, the files and the clock).

| | Core (`handle` and friends) | Shell (`main`) |
|---|---|---|
| Talks to the user or files? | never | yes |
| Makes decisions? | all of them | as few as possible |
| How to check it | call it and compare the result | run a script through it |
| Size | most of the code | a few lines |

The payoff is enormous. Checking a function that returns a value takes one line:
`assert handle([], "quit") == ("Bye!", False)`. Checking a function that calls `input()` and
prints means a human sitting at the keyboard, every time. Code that mixes logic with input
and output can only be tested by hand, so in practice it is barely tested at all.

:::example Growing the core, one step at a time
**Problem.** Starting from the skeleton, add `add`, `list` and `done`, checking after each
step that the old commands still work.

**Plan.** Three steps, smallest first. After each step, check the new behaviour with a
couple of `assert`s and rerun the earlier ones. A shared `check` function keeps the
transcript of each step short.

**Solution.**

*Step 1: `add` and `list`.* Store tasks as dataclasses; `list` prints them numbered.

```python run
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    return parts[0].lower(), (parts[1].strip() if len(parts) == 2 else "")

def format_tasks(tasks):
    if not tasks:
        return "No tasks."
    return "\n".join(f"{n}. [{'x' if t.done else ' '}] {t.text}"
                     for n, t in enumerate(tasks, start=1))

def handle(tasks, line):
    command, argument = parse_command(line)
    if command == "quit":
        return "Bye!", False
    if command == "add":
        tasks.append(Task(argument))
        return f"Added task {len(tasks)}.", True
    if command == "list":
        return format_tasks(tasks), True
    return f"Not built yet: {command!r}", True

tasks = []
assert handle(tasks, "add Buy milk") == ("Added task 1.", True)
assert handle(tasks, "add Call Sam") == ("Added task 2.", True)
assert handle(tasks, "list") == ("1. [ ] Buy milk\n2. [ ] Call Sam", True)
assert handle([], "list") == ("No tasks.", True)
assert handle([], "quit") == ("Bye!", False)          # the old behaviour still works
print("step 1: all checks pass")
```

*Step 2: `done N`.* Only the happy path for now; we'll handle bad numbers in the next step.

```python run
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    return parts[0].lower(), (parts[1].strip() if len(parts) == 2 else "")

def format_tasks(tasks):
    if not tasks:
        return "No tasks."
    return "\n".join(f"{n}. [{'x' if t.done else ' '}] {t.text}"
                     for n, t in enumerate(tasks, start=1))

def handle(tasks, line):
    command, argument = parse_command(line)
    if command == "quit":
        return "Bye!", False
    if command == "add":
        tasks.append(Task(argument))
        return f"Added task {len(tasks)}.", True
    if command == "list":
        return format_tasks(tasks), True
    if command == "done":                                  # new in step 2
        n = int(argument)
        tasks[n - 1].done = True
        return f"Task {n} done.", True
    return f"Not built yet: {command!r}", True

tasks = [Task("Buy milk"), Task("Call Sam")]
assert handle(tasks, "done 2") == ("Task 2 done.", True)
assert tasks[1].done and not tasks[0].done
assert handle(tasks, "list") == ("1. [ ] Buy milk\n2. [x] Call Sam", True)
assert handle(tasks, "add Read") == ("Added task 3.", True)       # step 1 still works
print("step 2: all checks pass")

# Before step 3, try the unhappy paths and see what the spec still needs:
for bad in ["done two", "done 9", "done 0", "add"]:
    try:
        print(f"{bad!r:12} ->", handle([Task("a"), Task("b")], bad))
    except Exception as e:
        print(f"{bad!r:12} -> crashes with {type(e).__name__}: {e}")
```

The last loop is a deliberate look at the unhappy paths. It shows exactly what step 3 must
fix: `done two` and `done 9` crash, `done 0` silently ticks the *last* task (index `-1`),
and `add` with no text adds an empty task. Each is now a small, well-defined step.

*Step 3: errors.* One helper, `parse_task_number`, checks a number against the list, and
`add` checks for empty text.

```python run
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    return parts[0].lower(), (parts[1].strip() if len(parts) == 2 else "")

def parse_task_number(text, count):
    """Return the task number in text, or raise ValueError with a message for the user."""
    if not text.strip().isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n

def handle(tasks, line):
    command, argument = parse_command(line)
    if command == "quit":
        return "Bye!", False
    if command == "add":
        if not argument:
            return "Please give the task's text.", True
        tasks.append(Task(argument))
        return f"Added task {len(tasks)}.", True
    if command == "done":
        try:
            n = parse_task_number(argument, len(tasks))
        except ValueError as e:
            return str(e), True
        tasks[n - 1].done = True
        return f"Task {n} done.", True
    return f"Not built yet: {command!r}", True

two = lambda: [Task("a"), Task("b")]
assert handle(two(), "done two") == ("Please give a task number.", True)
assert handle(two(), "done 9") == ("There is no task 9.", True)
assert handle(two(), "done 0") == ("There is no task 0.", True)
assert handle(two(), "add") == ("Please give the task's text.", True)
assert handle(two(), "done 2") == ("Task 2 done.", True)          # happy path still works
print("step 3: all checks pass")
```

(For brevity this step leaves out `list`; in your own file you would of course keep it.)

**Check.** After each step the new checks pass *and* the earlier ones still do. When a check
failed along the way, there were only a few new lines it could be blamed on. Three steps,
three working programs, and no long hunt for a bug.
:::

## Test first: red, green, refactor

In the example, each step's checks were written right after its code. Many programmers go one
step further and write the check **before** the code. This is **test-driven development**
(**TDD**), and it runs in a three-beat rhythm:

1. **Red.** Write a check for the next small piece of behaviour and run it. It must *fail*.
   (If it passes, either the feature already exists or the check doesn't test what you
   think.)
2. **Green.** Write the *simplest* code that makes the check pass. Not the cleverest: the
   simplest.
3. **Refactor.** Now that everything passes, tidy the code without changing what it does,
   rerunning the checks to prove it.

**Refactoring** means changing the structure of code without changing its behaviour:
renaming, extracting a function, removing duplication. You may only refactor when all checks
pass, and they must still pass afterwards.

:::example Adding `edit N TEXT`, test-first
**Problem.** Add the command `edit N TEXT`, which replaces task N's text and replies
`Task N is now: TEXT`. Bad numbers give the same errors as `done`; a missing text gives
`Please give the new text.`

**Plan.** Red: write the checks and see them fail. Green: the simplest code. Refactor:
notice duplication.

**Solution.**

1. **Red.** Write the checks first, run them against the current `handle`, and confirm they
   fail.

```python run
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    return parts[0].lower(), (parts[1].strip() if len(parts) == 2 else "")

def parse_task_number(text, count):
    if not text.strip().isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n

def handle(tasks, line):                     # the current version: no edit yet
    command, argument = parse_command(line)
    if command == "quit":
        return "Bye!", False
    return f"Not built yet: {command!r}", True

def edit_checks():
    """Return a list of failure messages (empty means all pass)."""
    failures = []
    cases = [
        ("edit 1 Buy oat milk", "Task 1 is now: Buy oat milk"),
        ("edit 2   Call  Sam  ", "Task 2 is now: Call  Sam"),
        ("edit 3 x", "There is no task 3."),
        ("edit one x", "Please give a task number."),
        ("edit 1", "Please give the new text."),
    ]
    for line, expected in cases:
        tasks = [Task("Buy milk"), Task("Call Sam")]
        reply, _ = handle(tasks, line)
        if reply != expected:
            failures.append(f"{line!r}: expected {expected!r}, got {reply!r}")
    return failures

print("RED:" if edit_checks() else "GREEN:")
for f in edit_checks():
    print("  ", f)
```

2. **Green.** Now write just enough code. The argument is `N TEXT`, so split it once more.

```python run
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    return parts[0].lower(), (parts[1].strip() if len(parts) == 2 else "")

def parse_task_number(text, count):
    if not text.strip().isdigit():
        raise ValueError("Please give a task number.")
    n = int(text)
    if not 1 <= n <= count:
        raise ValueError(f"There is no task {n}.")
    return n

def handle(tasks, line):
    command, argument = parse_command(line)
    if command == "quit":
        return "Bye!", False
    if command == "edit":
        number_text, new_text = parse_command(argument)   # reuse: splits off the first word
        try:
            n = parse_task_number(number_text, len(tasks))
        except ValueError as e:
            return str(e), True
        if not new_text:
            return "Please give the new text.", True
        tasks[n - 1].text = new_text
        return f"Task {n} is now: {new_text}", True
    return f"Not built yet: {command!r}", True

def edit_checks():
    failures = []
    cases = [
        ("edit 1 Buy oat milk", "Task 1 is now: Buy oat milk"),
        ("edit 2   Call  Sam  ", "Task 2 is now: Call  Sam"),
        ("edit 3 x", "There is no task 3."),
        ("edit one x", "Please give a task number."),
        ("edit 1", "Please give the new text."),
    ]
    for line, expected in cases:
        tasks = [Task("Buy milk"), Task("Call Sam")]
        reply, _ = handle(tasks, line)
        if reply != expected:
            failures.append(f"{line!r}: expected {expected!r}, got {reply!r}")
    return failures

print("RED:" if edit_checks() else "GREEN: all edit checks pass")
```

3. **Refactor.** With green checks, look for duplication. `done`, `remove` and `edit` all
   contain the same four lines (`try`, `parse_task_number`, `except`, return the message).
   One tidy option is to let `handle` catch the `ValueError` once, around all the
   commands, so each command simply calls `parse_task_number` and lets the error fly. After
   the change, rerun every check: if they are all still green, the refactoring is safe.

**Check.** We saw the checks fail before the code existed (so they really test something),
pass after the smallest change, and we had a safety net ready for the tidy-up. Notice that
`parse_command` got reused for a job we hadn't planned, splitting `N TEXT`: a sign that it
was a well-chosen, general piece.
:::

## When a step goes wrong

Even in small steps, things break. A calm routine beats staring at the code:

1. **Read the traceback from the bottom.** The last line names the error; the lines above
   show which function called which, ending at the line that failed.
2. **Reproduce it with the smallest input.** "It crashed during my long session" becomes
   "`handle([], 'done 1')` raises `IndexError`." A one-line reproduction is half the fix.
3. **Check your assumptions with `print`.** Print the values just before the failing line.
   The bug lives where what you *believe* and what you *see* differ.
4. **Explain the code out loud**, line by line, to a friend or a rubber duck. The act of
   explaining forces you to look at what the code says rather than what you meant.
5. **Go back to the last working version** if all else fails. Small steps make this cheap:
   you lose minutes, not days.

When you can't tell *which* change broke something, use **bisection**: binary search
(which you met in the guessing game of prog-110) over your history of changes. If version 1
worked and version 16 doesn't, test version 8. If 8 works, the bug arrived between 9 and 16;
test 12. Each test halves the suspects, so 16 versions need only 4 tests, and 1,000 need
about 10. Version control tools such as Git automate this (`git bisect`), and you will build
the algorithm yourself in an exercise.

```text
versions:  1   2   3   4   5   6   7   8   9  10  11  12  13  14  15  16
           ok                              ?                             bad
test 8:    ok  ok  ok  ok  ok  ok  ok  ok  -------- the bug is here -------
test 12:                                    ok  ok  ok  ok  ---- here ----
test 14:                                                    bad  -  -  -     (13 or 14)
test 13:                                                ok  -> the first bad version is 14
```

## Refactoring without fear

Programs that grow step by step collect clutter: an `if`/`elif` chain twenty branches long,
the same three lines copied into five places, a name that no longer fits. Ousterhout's
*strategic programming* (chapter 3 of *A Philosophy of Software Design*) asks you to spend a
little of each step's time leaving the code better than you found it. The tool that makes
this safe is a set of checks you run before and after.

When the existing behaviour has no checks yet, write a **characterisation test** first:
record what the program does *now* (whatever that is) on a set of inputs, then refactor, then
confirm the outputs are identical. Here the long `if` chain in `handle` becomes a dictionary
that maps each command to its function, a common refactoring called a **dispatch table**:

```python run
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    return parts[0].lower(), (parts[1].strip() if len(parts) == 2 else "")

# --- before: an if/elif chain ---
def handle_old(tasks, line):
    command, argument = parse_command(line)
    if command == "add":
        tasks.append(Task(argument))
        return f"Added task {len(tasks)}."
    elif command == "count":
        return f"{len(tasks)} tasks."
    elif command == "clear":
        tasks.clear()
        return "All tasks removed."
    else:
        return f"Unknown command {command!r}."

# --- after: a dispatch table, one small function per command ---
def cmd_add(tasks, argument):
    tasks.append(Task(argument))
    return f"Added task {len(tasks)}."

def cmd_count(tasks, argument):
    return f"{len(tasks)} tasks."

def cmd_clear(tasks, argument):
    tasks.clear()
    return "All tasks removed."

COMMANDS = {"add": cmd_add, "count": cmd_count, "clear": cmd_clear}

def handle_new(tasks, line):
    command, argument = parse_command(line)
    if command not in COMMANDS:
        return f"Unknown command {command!r}."
    return COMMANDS[command](tasks, argument)

# characterisation test: same script, same transcript?
script = ["add a", "add b", "count", "fly", "clear", "count", "ADD  c"]
old_tasks, new_tasks = [], []
old = [handle_old(old_tasks, line) for line in script]
new = [handle_new(new_tasks, line) for line in script]
for line, o, n in zip(script, old, new):
    print(f"{line!r:10} {o!r:22} {'same' if o == n else 'DIFFERENT: ' + repr(n)}")
print("identical:", old == new and old_tasks == new_tasks)
```

Now adding a command means writing one small function and one dictionary entry, and the list
of commands is data you can print, which comes in handy for a `help` command (lesson 5).

:::warning Common mistakes
1. **Steps that are too big.** If a step takes an hour to write, it will take another hour to
   debug. Split it: "the happy path", then "the errors", then "the edge cases".
2. **Not rerunning the old checks.** A new feature that breaks an old one is a
   **regression**. Rerun *everything* after each step; that is what the checks are for.
3. **Logic tangled with `input` and `print`.** If a function both decides and talks to the
   user, you can only test it by hand. Return values from the core; do the talking in the
   shell.
4. **Refactoring and adding features at the same time.** If something breaks, you won't know
   which change did it. Refactor on green, in a separate step.
5. **Skipping the "red" in red-green-refactor.** A check that has never failed may not be
   testing anything (a typo in the expected value, or a check that's never actually run).
6. **Debugging by random changes.** Changing things until the error goes away usually hides
   the bug rather than fixing it. Reproduce, observe, explain, then change one thing.
:::

:::quiz Quick check
- q: "What is a walking skeleton?"
  options: ["A complete program with all features but no error handling.", "The thinnest version of the whole program that runs end to end, with most parts stubbed.", "A list of the functions you plan to write.", "A program that only contains tests."]
  answer: B
  solution: |
    1. A walking skeleton connects all the main parts (input, core, output) in the thinnest possible way, so the program runs from start to finish.
    2. Most behaviour is stubbed; later steps fill it in.
    3. A is the opposite (all muscle, no early running). C is a design document, not a program. D is not a skeleton of the program.
- q: "Why does the skeleton's `main` take `input_fn` and `print_fn` as parameters?"
  options: ["Because `input` and `print` are slow.", "So that a check can supply a fake input function that types a prepared script, and capture the output.", "Because Python requires it for loops.", "So that the program runs faster in the browser."]
  answer: B
  solution: |
    1. Passing in the input and output functions lets a test replace them with fakes.
    2. A fake input function returns prepared lines, so the whole program can be run automatically and its transcript checked.
    3. Speed has nothing to do with it (A, D), and Python has no such rule (C).
- q: "In test-driven development, what should happen when you first run a new check, before writing the code?"
  options: ["It should pass.", "It should fail.", "It should be skipped.", "It should print a warning."]
  answer: B
  solution: |
    1. TDD's first beat is red: the new check fails because the behaviour doesn't exist yet.
    2. Seeing it fail proves the check really tests something.
    3. If it passes straight away, either the feature already exists or the check is broken.
- q: "Version 1 of a program works and version 64 does not. With bisection, at most how many versions must you test to find the first bad one?"
  options: ["6", "8", "32", "63"]
  answer: A
  solution: |
    1. Between the known-good version 1 and the known-bad version 64 there are 63 candidates for the first bad version (2 to 64).
    2. Each test halves the remaining candidates: 63, 32, 16, 8, 4, 2, 1 takes 6 halvings.
    3. Equivalently, $2^6 = 64$, so six tests suffice. 32 or 63 would be testing one by one.
- q: "Which of these are refactorings? Select all that apply."
  type: multi
  options: ["Renaming `f` to `format_tasks` everywhere.", "Replacing an if/elif chain with a dispatch table that behaves identically.", "Adding a new `edit` command.", "Changing the reply to `done 9` from `There is no task 9.` to `No such task.`"]
  answer: [A, B]
  solution: |
    1. A refactoring changes the structure of code without changing its behaviour.
    2. A and B change only the structure; every input gives the same output.
    3. C adds behaviour (a new feature). D changes behaviour (a different reply). Neither is a refactoring.
:::

## Exercises

All exercises use the `Task` dataclass from this lesson, which is included in each starter.

:::exercise [easy] The count command
Write `count_reply(tasks)`, which returns the reply to a `count` command:
`"N tasks: A open, B done."`, with `task` (singular) when there is exactly one task.
An empty list gives `"0 tasks: 0 open, 0 done."`.

```python starter
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def count_reply(tasks):
    # your code here
    pass
```

```python tests
assert count_reply([]) == "0 tasks: 0 open, 0 done."
assert count_reply([Task("a")]) == "1 task: 1 open, 0 done."
assert count_reply([Task("a", True)]) == "1 task: 0 open, 1 done."
assert count_reply([Task("a", True), Task("b"), Task("c")]) == "3 tasks: 2 open, 1 done."
```

:::solution
```python
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def count_reply(tasks):
    done = sum(1 for t in tasks if t.done)
    word = "task" if len(tasks) == 1 else "tasks"
    return f"{len(tasks)} {word}: {len(tasks) - done} open, {done} done."
```
This is a perfect small step: one pure function, four checks, a minute's work. It returns
the reply rather than printing it, so the shell decides what to do with it and the checks
can compare it.
:::
:::

:::exercise [easy] Parse a task number
Write `parse_task_number(text, count)`. It returns the whole number written in `text`
(spaces around it are allowed). If `text` is not made only of digits, raise
`ValueError("Please give a task number.")`. If the number is not from 1 to `count`, raise
`ValueError("There is no task N.")` with the number in place of N.

```python starter
def parse_task_number(text, count):
    # your code here
    pass
```

```python tests
assert parse_task_number("1", 3) == 1
assert parse_task_number(" 3 ", 3) == 3
def _msg(text, count):
    try:
        parse_task_number(text, count)
    except ValueError as e:
        return str(e)
    return None
assert _msg("0", 3) == "There is no task 0."
assert _msg("4", 3) == "There is no task 4."
assert _msg("1", 0) == "There is no task 1.", "an empty list has no task 1"
assert _msg("two", 3) == "Please give a task number."
assert _msg("", 3) == "Please give a task number."
assert _msg("-1", 3) == "Please give a task number.", "'-1' is not made only of digits"
assert _msg("1.5", 3) == "Please give a task number."
```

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
```
`isdigit()` is `False` for `""`, `"-1"` and `"1.5"`, so the first check rejects all of them
before `int` could crash or accept a negative number. The message is written for the
*user*, because the core's error message becomes the reply the shell prints.
:::
:::

:::exercise [medium] Untangle input and output
This function works, but it can only be tested by a person at a keyboard: it reads with
`input`, prints, and changes a global list. Write a pure core function
`add_reply(tasks, text)` that does the same job and **returns** the reply instead:

* strip the text; if it is empty, return `"Please give the task's text."` and add nothing;
* otherwise append a new `Task` and return `"Added task N."`;
* but if an **open** task already has the same text, ignoring case, still add it and
  return `"Added task N (same as open task M)."` where M is the first such task.

```python
TASKS = []

def add_interactive():
    text = input("Task: ").strip()
    if text == "":
        print("Please give the task's text.")
        return
    for i, t in enumerate(TASKS):
        if not t.done and t.text.lower() == text.lower():
            TASKS.append(Task(text))
            print(f"Added task {len(TASKS)} (same as open task {i + 1}).")
            return
    TASKS.append(Task(text))
    print(f"Added task {len(TASKS)}.")
```

```python starter
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def add_reply(tasks, text):
    # your code here
    pass
```

```python tests
ts = []
assert add_reply(ts, "Buy milk") == "Added task 1."
assert add_reply(ts, "  Call Sam ") == "Added task 2."
assert ts[1].text == "Call Sam", "store the stripped text"
assert add_reply(ts, "buy MILK") == "Added task 3 (same as open task 1)."
assert len(ts) == 3
ts[0].done = True
assert add_reply(ts, "Buy milk") == "Added task 4 (same as open task 3).", "done tasks don't count"
assert add_reply(ts, "   ") == "Please give the task's text."
assert len(ts) == 4, "an empty text adds nothing"
other = []
add_reply(other, "x")
assert len(ts) == 4 and len(other) == 1, "use the list you are given, not a global"
```

:::hint
Find the duplicate *before* appending (so you don't find the new task itself), then append,
then build the reply from `len(tasks)`.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def add_reply(tasks, text):
    text = text.strip()
    if not text:
        return "Please give the task's text."
    same = None
    for n, t in enumerate(tasks, start=1):
        if not t.done and t.text.lower() == text.lower():
            same = n
            break
    tasks.append(Task(text))
    if same is None:
        return f"Added task {len(tasks)}."
    return f"Added task {len(tasks)} (same as open task {same})."
```
The logic is the same; what changed is where the inputs come from (parameters, not `input`
and a global) and where the result goes (a return value, not `print`). The shell becomes
one line, `print_fn(add_reply(tasks, input_fn("Task: ")))`, and the core can be checked by
the eight assertions above in a millisecond.
:::
:::

:::exercise [medium] A new command without regressions
Below is the current `handle`. Add a command `clear` that removes every **done** task. Reply
`"Cleared N done tasks."`, `"Cleared 1 done task."` or `"No done tasks to clear."`. Every
existing command must keep working, and `clear` must change the list the caller passed in.

```python starter
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def handle(tasks, line):
    parts = line.strip().split(maxsplit=1)
    command = parts[0].lower() if parts else ""
    argument = parts[1].strip() if len(parts) == 2 else ""
    if command == "add":
        tasks.append(Task(argument))
        return f"Added task {len(tasks)}."
    if command == "done":
        tasks[int(argument) - 1].done = True
        return f"Task {argument} done."
    if command == "count":
        return f"{len(tasks)} tasks."
    return f"Unknown command {command!r}."
```

```python tests
ts = []
assert handle(ts, "add a") == "Added task 1."
assert handle(ts, "add b") == "Added task 2."
assert handle(ts, "add c") == "Added task 3."
assert handle(ts, "clear") == "No done tasks to clear."
assert handle(ts, "done 1") == "Task 1 done."
assert handle(ts, "done 3") == "Task 3 done."
same_list = ts
assert handle(ts, "clear") == "Cleared 2 done tasks."
assert ts is same_list and [t.text for t in ts] == ["b"], "clear must change the caller's list in place"
assert handle(ts, "count") == "1 tasks."
assert handle(ts, "done 1") == "Task 1 done."
assert handle(ts, "CLEAR") == "Cleared 1 done task."
assert ts == []
assert handle(ts, "fly") == "Unknown command 'fly'.", "old behaviour must not change"
```

:::hint
`tasks = [t for t in tasks if not t.done]` only rebinds the *local* name `tasks`; the
caller's list is unchanged (prog-112, lesson 7). Assign to the slice `tasks[:] = ...`
instead, which replaces the contents of the same list object.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def handle(tasks, line):
    parts = line.strip().split(maxsplit=1)
    command = parts[0].lower() if parts else ""
    argument = parts[1].strip() if len(parts) == 2 else ""
    if command == "add":
        tasks.append(Task(argument))
        return f"Added task {len(tasks)}."
    if command == "done":
        tasks[int(argument) - 1].done = True
        return f"Task {argument} done."
    if command == "count":
        return f"{len(tasks)} tasks."
    if command == "clear":
        before = len(tasks)
        tasks[:] = [t for t in tasks if not t.done]
        cleared = before - len(tasks)
        if cleared == 0:
            return "No done tasks to clear."
        return f"Cleared {cleared} done task{'' if cleared == 1 else 's'}."
    return f"Unknown command {command!r}."
```
Counting before and after is simpler than counting the done tasks separately, and it can't
disagree with what was actually removed. The tests rerun every old command around the new
one: that is how you catch a regression. (The existing commands still have holes, such as
`done 9` crashing; fixing them would be a separate step.)
:::
:::

:::exercise [hard] Find the first bad version
You have a list of versions of a program, oldest first. `versions[0]` is known to be good and
`versions[-1]` is known to be bad, and once a version is bad every later version is bad too.
`is_good(version)` runs the checks on a version and returns `True` or `False`; it is slow, so
call it as few times as possible. Write `first_bad(versions, is_good)`, returning the
**index** of the first bad version. With `n` versions, use at most `ceil(log2(n))` calls.

```python starter
def first_bad(versions, is_good):
    # your code here
    pass
```

```python tests
import math
def _make(n, bad_from):
    calls = []
    def is_good(v):
        calls.append(v)
        return v < bad_from
    return list(range(n)), is_good, calls
for n in [2, 3, 5, 16, 17, 100, 1000]:
    for bad_from in sorted({1, 2, n // 2, n - 1}):
        if not 1 <= bad_from <= n - 1:
            continue
        versions, is_good, calls = _make(n, bad_from)
        got = first_bad(versions, is_good)
        assert got == bad_from, f"n={n}: first bad is {bad_from}, you said {got}"
        assert len(calls) <= math.ceil(math.log2(n)), f"n={n}: {len(calls)} calls is too many"
assert first_bad(["v1", "v2", "v3"], lambda v: v == "v1") == 1
```

:::hint
Keep two indices: `good` (a version known to be good, starting at 0) and `bad` (known bad,
starting at `len(versions) - 1`). While they are more than one apart, test the version in
the middle and move one of them there. When `bad == good + 1`, `bad` is the answer. Don't
call `is_good` on the two ends: you already know them.
:::

:::solution
```python
def first_bad(versions, is_good):
    good, bad = 0, len(versions) - 1        # invariant: good is good, bad is bad
    while bad - good > 1:
        middle = (good + bad) // 2
        if is_good(versions[middle]):
            good = middle
        else:
            bad = middle
    return bad
```
The **invariant** ("`versions[good]` is good and `versions[bad]` is bad") is true at the
start and each step keeps it true, while halving the gap between them. When the gap is 1, the
first bad version must be `bad`. Each call halves the `n - 1` candidates, so there are at most
$\lceil \log_2 n \rceil$ calls: 10 for a thousand versions. This is exactly what `git bisect`
does with your project's history.
:::
:::

:::exercise [hard] Undo
Here is a small to-do app as a class. Add an `undo` command that reverses the most recent
command that **changed** the list (`add`, `done` or `remove`), as many times as the user
likes. It replies `"Undid: LINE"`, where LINE is that command line with spaces stripped from
its ends, or `"Nothing to undo."`. Commands that change nothing (`list`, and commands that
fail) are not undone. Careful: undoing a `done` must make the task open again.

```python starter
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

class TodoApp:
    def __init__(self):
        self.tasks = []

    def handle(self, line):
        parts = line.strip().split(maxsplit=1)
        command = parts[0].lower() if parts else ""
        argument = parts[1].strip() if len(parts) == 2 else ""
        if command == "add":
            self.tasks.append(Task(argument))
            return f"Added task {len(self.tasks)}."
        if command in ("done", "remove"):
            if not argument.isdigit() or not 1 <= int(argument) <= len(self.tasks):
                return "No such task."
            n = int(argument)
            if command == "done":
                self.tasks[n - 1].done = True
                return f"Task {n} done."
            removed = self.tasks.pop(n - 1)
            return f"Removed task {n}: {removed.text}"
        if command == "list":
            return "\n".join(f"{n}. [{'x' if t.done else ' '}] {t.text}"
                             for n, t in enumerate(self.tasks, start=1)) or "No tasks."
        return f"Unknown command {command!r}."
```

```python tests
app = TodoApp()
assert app.handle("undo") == "Nothing to undo."
app.handle("add Buy milk")
app.handle("add Call Sam")
app.handle("done 1")
assert app.handle("list") == "1. [x] Buy milk\n2. [ ] Call Sam"
assert app.handle("undo") == "Undid: done 1"
assert app.handle("list") == "1. [ ] Buy milk\n2. [ ] Call Sam", "undoing done must reopen the task"
assert app.handle("remove 1") == "Removed task 1: Buy milk"
assert app.handle("done 9") == "No such task."
assert app.handle("undo") == "Undid: remove 1", "failed commands are not undone"
assert app.handle("list") == "1. [ ] Buy milk\n2. [ ] Call Sam"
assert app.handle("  undo  ") == "Undid: add Call Sam"
assert app.handle("undo") == "Undid: add Buy milk"
assert app.handle("list") == "No tasks."
assert app.handle("undo") == "Nothing to undo."
app.handle("add x")
app.handle("done 1")
app.handle("undo")
assert app.tasks[0].done is False
app.handle("done 1")
assert app.tasks[0].done is True, "undo must not leave tasks shared with an old snapshot"
```

:::hint
Before a command that may change the list, save a **snapshot** of it. Afterwards, if the list
actually changed, push `(line, snapshot)` onto a history stack. `undo` pops the last entry
and restores the snapshot. A shallow copy, `list(self.tasks)`, is not enough: it shares the
same `Task` objects, so a later `done` would change the snapshot too. Copy each task, or use
`copy.deepcopy`.
:::

:::solution
```python
import copy
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

class TodoApp:
    def __init__(self):
        self.tasks = []
        self.history = []                      # stack of (command line, snapshot)

    def handle(self, line):
        line = line.strip()
        if line.lower() == "undo":
            if not self.history:
                return "Nothing to undo."
            old_line, snapshot = self.history.pop()
            self.tasks = snapshot
            return f"Undid: {old_line}"
        before = copy.deepcopy(self.tasks)
        reply = self._run(line)
        if self.tasks != before:               # dataclasses compare field by field
            self.history.append((line, before))
        return reply

    def _run(self, line):
        parts = line.split(maxsplit=1)
        command = parts[0].lower() if parts else ""
        argument = parts[1].strip() if len(parts) == 2 else ""
        if command == "add":
            self.tasks.append(Task(argument))
            return f"Added task {len(self.tasks)}."
        if command in ("done", "remove"):
            if not argument.isdigit() or not 1 <= int(argument) <= len(self.tasks):
                return "No such task."
            n = int(argument)
            if command == "done":
                self.tasks[n - 1].done = True
                return f"Task {n} done."
            removed = self.tasks.pop(n - 1)
            return f"Removed task {n}: {removed.text}"
        if command == "list":
            return "\n".join(f"{n}. [{'x' if t.done else ' '}] {t.text}"
                             for n, t in enumerate(self.tasks, start=1)) or "No tasks."
        return f"Unknown command {command!r}."
```
The old body moved, unchanged, into `_run` (a refactoring, done first, with the old checks
still passing). Then `handle` wraps it: snapshot, run, and record only if something changed,
which neatly skips `list` and failed commands without special cases. `copy.deepcopy` copies
the `Task` objects too, so later changes can't reach back into the history; the last
assertion catches the shared-object bug. Keeping whole snapshots is simple but uses memory;
real editors often store the *inverse* of each change instead (the **command pattern**).
:::
:::

:::summary
- **Big-bang development** (write everything, then run) makes bugs hard to find. **Incremental development** grows the program in small steps and checks after each one, keeping it always working.
- Start with a **walking skeleton**: the thinnest program that runs end to end, with **stubs** for the rest.
- Put the decisions in a **functional core** that takes and returns data, and the talking in a thin **imperative shell**; pass `input`/`print` in so a script can drive the program.
- **TDD** runs **red** (a failing check), **green** (the simplest code that passes), **refactor** (tidy with the checks still passing).
- Rerun all old checks after every step to catch **regressions**. Debug by reproducing small, observing and explaining; find the breaking change by **bisection**.
- **Refactor** only on green, separately from new features; a **characterisation test** pins down current behaviour before you restructure untested code.
:::
