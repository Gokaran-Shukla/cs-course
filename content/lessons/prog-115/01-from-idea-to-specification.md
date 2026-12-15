---
title: "From idea to specification"
minutes: 60
objectives:
  - "Turn a vague request into a problem statement, user stories and a scope for a first version"
  - "Write a specification that covers commands, outputs, error cases and a sample session"
  - "Choose the data a program keeps before choosing its code"
  - "Break a design into functions with signatures and docstrings before writing their bodies"
  - "Turn the examples in a specification into checks that run"
---

A friend asks: "Could you make me a little program to keep track of my to-do list?" It
sounds like an evening's work, so you open an editor and start typing. Ten minutes later the
questions arrive. Should a task have a due date? What happens if your friend types `done 9`
when there are only four tasks? Is the list still there tomorrow, or does it vanish when the
program stops? Can two tasks have the same text? Every one of these questions has to be
answered by *someone*. If you answer it now, on paper, it costs a minute. If you discover it
after 300 lines of code, it can cost an afternoon of rewriting. This module is about building
a complete program from start to finish, and this lesson is about the part that comes before
any code: deciding, precisely, what the program should do.

## From a wish to a problem statement

A request like "a little program for my to-do list" is a **wish**, not a plan. Turning it into
something you can build takes three kinds of writing, from short and fuzzy to long and exact:

| Document | Length | Answers |
|---|---|---|
| **Problem statement** | 2 to 4 sentences | Who is it for, what problem does it solve, what does success look like? |
| **Requirements** | a list | What must the program do (and be)? |
| **Specification** | a page or more | Exactly what happens for every input, including the wrong ones |

A **requirement** is one thing the program must do or be ("tasks are kept between runs").
A **specification** (or **spec**) is a precise, written description of *what* a program
does: its inputs, its outputs and its behaviour in every case. It deliberately says nothing
about *how* the code achieves it. "Tasks are numbered from 1 in the order they were added" is
specification; "tasks are stored in a Python list" is a design decision, and belongs
elsewhere.

Start with the problem statement. Ask the person who wants the program (even if that person
is you) a handful of questions:

* **Who** will use it, and how often?
* **What** do they do with it, step by step, on a normal day?
* **What goes in and what comes out?** Typed commands? A file? Printed text?
* **What can go wrong?** Mistyped input, a missing file, a full disk?
* **What is it not?** Things you agree to leave out are as important as things you put in.

Here is the result for the to-do program:

```text
Problem statement
A command-line program for one person to keep a short list of things to do.
They add tasks, see the list, tick tasks off and delete them. The list is saved
automatically, so it is still there the next time the program starts.
Success: my friend uses it for a week without asking me how it works.
```

Four sentences, and already several questions are settled: one user, no sharing, no
calendar, the list must survive between runs, and "it works" has a test you can actually
carry out.

## User stories and scope

A good way to collect requirements is to write **user stories**: one-sentence descriptions
of something a user wants to do, in the form

> As a *who*, I want *what*, so that *why*.

The *why* matters: it tells you which details are important. For the to-do program:

1. As a user, I want to add a task, so that I don't forget it.
2. As a user, I want to see all my tasks, numbered, so that I can choose one.
3. As a user, I want to mark a task as done, so that I can see my progress.
4. As a user, I want to delete a task, so that the list stays short.
5. As a user, I want my list saved automatically, so that I never lose it.
6. As a user, I want due dates and reminders, so that I don't miss deadlines.

Each story gets **acceptance criteria**: concrete conditions that decide whether the story
is finished. For story 3: "after `done 2`, task 2 shows as ticked; `done 0`, `done 99` and
`done two` print a helpful message and change nothing".

You will never have time for everything, so decide the **scope**: what is in this version
and what is not. The first complete, useful version is called the **minimum viable
product** (**MVP**). A popular way to sort requirements is **MoSCoW**:

| Priority | Meaning | To-do program |
|---|---|---|
| **M**ust have | the program is useless without it | stories 1 to 5 |
| **S**hould have | important, but there is a workaround | `edit` a task's text |
| **C**ould have | nice if there is time | show only open tasks |
| **W**on't have (this time) | agreed to be out of scope | story 6: due dates, reminders |

Writing "won't have" down is a gift to your future self. Without it, story 6 sneaks in
half-finished and drags the whole project past its deadline. This is called **scope
creep**, and it kills more student projects than any bug.

## Writing the specification

Now make the stories precise. A good specification for a command-line program has four
parts: the commands, what each prints, what happens when things go wrong, and a sample
session that shows it all working together.

```text
TO-DO: SPECIFICATION, version 1

The program reads one command per line. Commands are case-insensitive;
spaces around the command and its argument are ignored.

  add TEXT     Add a task with this text at the end of the list.
               Prints: Added task N.
  list         Prints every task as  N. [ ] text  or  N. [x] text  (x = done),
               then a line  A open, B done.  If there are no tasks: No tasks.
  done N       Mark task N as done. Prints: Task N done.
               If it was already done, prints: Task N was already done.
  remove N     Delete task N; later tasks move up one number.
               Prints: Removed task N: text
  help         Prints the list of commands.
  quit         Saves and ends the program.

Errors (nothing is changed, and the program carries on):
  add with no text            -> Please give the task's text.
  N is not a whole number     -> Please give a task number.
  N is not between 1 and the
  number of tasks             -> There is no task N.
  an unknown command          -> Unknown command 'xyz'. Type help.

Saving: the list is saved to todo.json after every change.
At start-up a missing todo.json means an empty list; a damaged one prints
a warning, is renamed todo.json.bad, and the program starts with an empty list.
```

And a **sample session**, a transcript of an imagined run (`>` is the prompt, followed by
what the user typed):

```text
> add Buy milk
Added task 1.
> add Call Sam
Added task 2.
> done 1
Task 1 done.
> list
1. [x] Buy milk
2. [ ] Call Sam
1 open, 1 done.
> done 7
There is no task 7.
> remove 1
Removed task 1: Buy milk
> list
1. [ ] Call Sam
1 open, 0 done.
> quit
```

Notice how much the spec decides that you might have left to chance: numbers start at 1,
not 0; removing a task renumbers the rest; `done` on a finished task is not an error. Each
decision was made once, on purpose, instead of by whatever the code happened to do.

To check that a spec is complete, walk through an **edge-case checklist** for every input:

| Ask about | To-do example |
|---|---|
| nothing (empty input, empty list) | `list` with no tasks; `add` with no text |
| exactly one | removing the only task |
| the boundaries | `done 1` and `done N` for the last task |
| just outside them | `done 0`, `done N+1` |
| the wrong type | `done two`, `done 1.5` |
| repeats | adding the same text twice (allowed: say so) |
| things outside the program | the save file is missing, or damaged |

## Data first

Before you decide on functions, decide what the program must *remember*. Fred Brooks put it
memorably in *The Mythical Man-Month*: "Show me your flowcharts and conceal your tables, and
I shall continue to be mystified. Show me your tables, and I won't usually need your
flowcharts; they'll be obvious." Get the data right and most of the code writes itself.

The to-do program remembers a list of tasks, and each task has a text and a done flag. A
dataclass (prog-114) is a natural fit, and the order of the list *is* the numbering:

```python run
from dataclasses import dataclass, asdict
import json

@dataclass
class Task:
    text: str
    done: bool = False

tasks = [Task("Buy milk", done=True), Task("Call Sam")]

# Task N, as the user counts, is tasks[N - 1] in Python.
print(tasks[2 - 1])

# What the save file will contain:
print(json.dumps([asdict(t) for t in tasks], indent=2))
```

Write down the rules the data must always obey. These are called **invariants**:

* every task's text is non-empty and has no spaces at either end;
* the user's task N is `tasks[N - 1]`, so valid numbers are 1 to `len(tasks)`;
* the save file is a JSON list of objects with exactly the keys `text` and `done`.

Every function you write may *assume* the invariants on the way in and must *keep* them on
the way out. When a bug appears later, the first question is: "which invariant was broken,
and by whom?"

## Designing the pieces

With the data settled, split the program into pieces, from the top down. This is
**top-down design** (or **decomposition**): describe the whole program as a few big steps,
then describe each step as smaller steps, until each piece is small enough to write as one
function.

```text
main: load the list, then repeat until quit:
 |      read a line -> handle it -> print the reply -> save if changed
 |
 +-- parse_command(line)          -> (command, argument)
 +-- handle(tasks, line)          -> reply text      (changes tasks)
 |     +-- add_task(tasks, text)
 |     +-- format_tasks(tasks)
 |     +-- parse_task_number(text, count)
 |     +-- complete_task(tasks, n)
 |     +-- remove_task(tasks, n)
 +-- load_tasks(path), save_tasks(tasks, path)
```

For each piece, write its **interface** first: its name, its parameters, what it returns
and a docstring that states its promise. Leave the body as a **stub**, a placeholder that
does nothing yet. Python's standard way to say "not written yet" is to raise
`NotImplementedError`:

```python run
def parse_command(line):
    """Split a line into (command, argument).

    The command is the first word in lower case; the argument is the rest of
    the line with spaces removed from its ends. An empty line gives ("", "").
    """
    raise NotImplementedError

def format_tasks(tasks):
    """Return the text that the 'list' command prints."""
    raise NotImplementedError

def remove_task(tasks, n):
    """Delete task number n (counting from 1) and return the removed Task."""
    raise NotImplementedError

# A design you can run: which pieces are still to be written?
for f in [parse_command, format_tasks, remove_task]:
    first_line = f.__doc__.splitlines()[0]
    print(f"{f.__name__:15} TODO  {first_line}")
```

Writing interfaces before bodies forces you to think about how the pieces fit together
while changing your mind is still free. John Ousterhout's *A Philosophy of Software Design*
(chapters 2 and 3) names the enemy you are fighting: **complexity**, which shows up as
*change amplification* (one small change needs edits in many places), *cognitive load* (you
must hold too much in your head to make a change) and *unknown unknowns* (you can't even
tell what you need to know). He contrasts **tactical programming**, getting the next
feature working as fast as possible, with **strategic programming**, spending a little time
on good design now because it makes every later change cheaper. An hour spent on a
specification and a set of interfaces is strategic programming in its purest form.

## Specifications you can run

The examples in a spec are its most valuable part, because they are precise in a way prose
never is. Better still, you can type them in as data and let Python check them. Here is the
spec of `parse_command` turned into an **executable specification**:

```python run
EXAMPLES = [
    # (line,                 expected (command, argument))
    ("add Buy milk",         ("add", "Buy milk")),
    ("  ADD   Buy milk  ",   ("add", "Buy milk")),
    ("add Buy  two  things", ("add", "Buy  two  things")),
    ("list",                 ("list", "")),
    ("",                     ("", "")),
    ("   ",                  ("", "")),
]

def parse_command(line):
    """Split a line into (command, argument)."""
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return ("", "")
    command = parts[0].lower()
    argument = parts[1].strip() if len(parts) == 2 else ""
    return (command, argument)

for line, expected in EXAMPLES:
    got = parse_command(line)
    status = "ok  " if got == expected else "FAIL"
    print(f"{status} {line!r:26} -> {got}")
```

Writing the examples *before* the code is a habit you'll use all through this module. The
list of examples becomes the function's tests (lesson 4), and the moment the code and the
spec disagree, a line says `FAIL`. Note the third example: a careless implementation that
splits on every space would squash `Buy  two  things`. Only an example catches that.

:::example A tip calculator from a one-line request
**Problem.** Someone asks: "Write me something that works out the tip." Turn this into a
specification with examples, then write the function and check it against the examples.

**Plan.** Ask the questions from the first section, settle each answer, write the examples
as data, then code.

**Solution.**

1. *What goes in?* The bill and a tip percentage. Money as floats gives answers like
   `0.30000000000000004`, so decide: amounts are whole **cents** (integers).
2. *What comes out?* The tip in cents and the total in cents, as a tuple.
3. *Rounding?* A 15% tip on 1,234 cents is 185.1 cents. Decide: round to the nearest cent,
   halves up (so 0.5 cent becomes 1).
4. *What can go wrong?* A negative bill or percentage: raise `ValueError`.
5. *Out of scope:* splitting between people, currencies.

```python run
def tip(bill_cents, percent):
    """Return (tip, total) in whole cents for a bill and a tip percentage.

    The tip is rounded to the nearest cent, halves rounded up.
    Raises ValueError if either argument is negative.
    """
    if bill_cents < 0 or percent < 0:
        raise ValueError("bill and percentage must not be negative")
    tip_cents = (bill_cents * percent * 2 + 100) // 200   # round half up, in integers
    return (tip_cents, bill_cents + tip_cents)

EXAMPLES = [
    ((1000, 15), (150, 1150)),     # a simple case
    ((1234, 15), (185, 1419)),     # 185.1 rounds down
    ((1010, 15), (152, 1162)),     # 151.5 rounds up: halves go up
    ((1505, 10), (151, 1656)),     # 150.5 rounds up too
    ((0, 20),    (0, 0)),          # an empty bill
    ((999, 0),   (0, 999)),        # no tip
]
for args, expected in EXAMPLES:
    print(args, "->", tip(*args), "ok" if tip(*args) == expected else "FAIL")

try:
    tip(-5, 10)
except ValueError as e:
    print("(-5, 10) -> ValueError:", e)
```

**Check.** Every example prints `ok`, including both half-cent cases. Those are exactly
the cases where a quick `round(bill * percent / 100)` would betray you: Python's `round`
sends halves to the nearest *even* number, so `round(151.5)` is 152 (right, by luck) but
`round(150.5)` is 150 (wrong by the spec). With only the first half-cent example, the
quick version would have passed. The spec decided "halves up" before any code existed, and
the examples hold the code to it.
:::

:::example Finding the holes in a specification
**Problem.** A first draft of the spec says: "`remove N` deletes task N." Find the holes,
settle them, and write `remove_task` with examples that pin the answers down.

**Plan.** Walk the edge-case checklist over `N` and over the list.

**Solution.**

1. *Nothing:* `remove` on an empty list. Any `N` is out of range, so this is the
   "no task N" error.
2. *Boundaries:* `remove 1` and `remove 3` on a three-task list must both work.
3. *Just outside:* `remove 0` and `remove 4` are errors. Careful: in Python, `tasks[0 - 1]`
   is the *last* task, so a careless `del tasks[n - 1]` would silently delete the wrong task
   for `remove 0`. The spec must say "error", and the code must check.
4. *What happens to the rest?* Later tasks move up one number (the spec says so).
5. *What is returned?* The removed task, so the reply can name it.

```python run
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def remove_task(tasks, n):
    """Delete task number n (counting from 1) and return it.

    Raises IndexError if there is no task n.
    """
    if not 1 <= n <= len(tasks):
        raise IndexError(f"There is no task {n}.")
    return tasks.pop(n - 1)

def fresh():
    return [Task("a"), Task("b"), Task("c")]

tasks = fresh(); gone = remove_task(tasks, 1)
print(gone.text, [t.text for t in tasks])        # a ['b', 'c']
tasks = fresh(); gone = remove_task(tasks, 3)
print(gone.text, [t.text for t in tasks])        # c ['a', 'b']
for bad in [0, 4, -1]:
    try:
        remove_task(fresh(), bad)
    except IndexError as e:
        print(bad, "->", e)
```

**Check.** Both boundaries work, the rest of the list closes up, and 0, 4 and -1 all give
the spec's error instead of deleting the wrong task. The one-word draft hid five
decisions; now each one is written down and checked.
:::

:::warning Common mistakes
1. **Specifying the how instead of the what.** "Store tasks in a dictionary" is a design
   choice. The spec should say what the *user* sees, so you stay free to change the code.
2. **Only the happy path.** A spec without error cases leaves the most important
   decisions to accident. Every input needs an answer to "and if it's wrong?".
3. **Weasel words.** "Fast", "user-friendly", "handles errors properly" cannot be checked.
   Replace them with examples: "`done two` prints `Please give a task number.`".
4. **No "won't have" list.** Without one, the scope quietly grows until nothing is
   finished.
5. **Off-by-one numbering.** Users count from 1, Python from 0. Decide once, write it as an
   invariant, and convert in exactly one place.
6. **Letting the spec go stale.** When you change your mind while coding (you will), change
   the spec too. An out-of-date spec is worse than none, because people trust it.
:::

:::quiz Quick check
- q: "Which of these sentences belongs in a specification rather than in the design?"
  options: ["Tasks are stored in a Python list of dataclasses.", "`done 0` prints `There is no task 0.` and changes nothing.", "The `handle` function calls `complete_task`.", "The save file is written with `json.dump`."]
  answer: B
  solution: |
    1. A specification describes what the user can observe: inputs, outputs, behaviour.
    2. B describes exactly what the user sees for a particular input, so it is specification.
    3. A, C and D describe how the code is organised or which library it uses. A user could not tell them apart from other choices, so they are design decisions.
- q: "In the MoSCoW method, what does writing a requirement under 'Won't have (this time)' achieve?"
  options: ["It deletes the requirement for ever.", "It records an agreement to leave it out of this version, protecting the scope.", "It marks the requirement as the hardest one.", "It means the requirement is optional but should be done if possible."]
  answer: B
  solution: |
    1. 'Won't have (this time)' is an explicit, agreed exclusion for the current version.
    2. It stops scope creep, because everyone knows the feature is deliberately out.
    3. A is wrong: 'this time' means it may come back later. C is unrelated to priority. D describes 'Could have'.
- q: "A list has 3 tasks and the code runs `del tasks[n - 1]` without any check. What happens for `remove 0`?"
  options: ["An `IndexError`.", "Task 1 is deleted.", "Task 3 is deleted.", "Nothing happens."]
  answer: C
  solution: |
    1. For n = 0, the index is `0 - 1 = -1`.
    2. A negative index counts from the end, so `tasks[-1]` is the last task, task 3.
    3. `del tasks[-1]` deletes task 3 silently. That is why the spec must say `remove 0` is an error and the code must check `1 <= n <= len(tasks)`.
- q: "Which of these are invariants of the to-do program as designed in this lesson? Select all that apply."
  type: multi
  options: ["Every task's text is non-empty.", "The user's task N is `tasks[N - 1]`.", "The user types `list` before `done`.", "Every task in the save file has the keys `text` and `done`."]
  answer: [A, B, D]
  solution: |
    1. An invariant is a rule about the program's data that must always hold.
    2. A, B and D are rules about the data in memory or on disk, stated in the lesson.
    3. C is about what the user does, which the program cannot control, so it is not an invariant (and the spec does not require it).
:::

## Exercises

:::exercise [easy] Parse a command
Write `parse_command(line)` to this specification:

* Spaces at either end of the line are ignored.
* An empty (or all-space) line gives `("", "")`.
* The command is the first word, in lower case.
* The argument is the rest of the line after the first word, with spaces removed from its
  ends but its inside left exactly as typed (and in its original case). If there is no
  rest, the argument is `""`.

```python starter
def parse_command(line):
    # your code here
    pass
```

```python tests
assert parse_command("add Buy milk") == ("add", "Buy milk")
assert parse_command("  ADD   Buy milk  ") == ("add", "Buy milk"), "ignore outer spaces, lower-case the command"
assert parse_command("add Buy  two  things") == ("add", "Buy  two  things"), "keep inner spaces of the argument"
assert parse_command("List") == ("list", "")
assert parse_command("") == ("", "")
assert parse_command("    ") == ("", "")
assert parse_command("done 3") == ("done", "3")
assert parse_command("add MiXeD Case") == ("add", "MiXeD Case"), "only the command is lower-cased"
```

:::hint
`line.strip().split(maxsplit=1)` splits at the first run of spaces only, giving a list of
zero, one or two strings.
:::

:::solution
```python
def parse_command(line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return ("", "")
    command = parts[0].lower()
    argument = parts[1].strip() if len(parts) == 2 else ""
    return (command, argument)
```
`split(maxsplit=1)` with no separator splits on any run of whitespace, but only once, so
the argument keeps its inner spaces. An empty list means the line was blank. Only
`parts[0]` is lower-cased, because the spec says the argument keeps its case.
:::
:::

:::exercise [easy] Grade from a specification
Write `grade(score)` to this specification. `score` is an integer.

| Score | Grade |
|---|---|
| 70 to 100 | `"A"` |
| 60 to 69 | `"B"` |
| 50 to 59 | `"C"` |
| 40 to 49 | `"D"` |
| 0 to 39 | `"F"` |
| anything else | raise `ValueError` |

```python starter
def grade(score):
    # your code here
    pass
```

```python tests
for s, g in [(100, "A"), (70, "A"), (69, "B"), (60, "B"), (59, "C"), (50, "C"),
             (49, "D"), (40, "D"), (39, "F"), (0, "F")]:
    assert grade(s) == g, f"grade({s}) should be {g!r}, got {grade(s)!r}"
for bad in [-1, 101, 1000]:
    try:
        grade(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"grade({bad}) should raise ValueError")
```

:::solution
```python
def grade(score):
    if not 0 <= score <= 100:
        raise ValueError(f"score must be from 0 to 100, not {score}")
    if score >= 70:
        return "A"
    if score >= 60:
        return "B"
    if score >= 50:
        return "C"
    if score >= 40:
        return "D"
    return "F"
```
The validity check comes first so that every later line may assume a valid score. The
tests deliberately try both ends of every band (70 and 69, 60 and 59, ...), because
boundaries are where specs and code most often disagree.
:::
:::

:::exercise [medium] Clean the task text
The spec for `add TEXT` says the task's text is cleaned like this. Write
`clean_task_text(text)`:

* Remove spaces (and tabs) at both ends.
* Replace every run of whitespace inside the text by a single space.
* If the result is empty, raise `ValueError("task text is empty")`.
* If the result is longer than 80 characters, raise
  `ValueError("task text is longer than 80 characters")`. Exactly 80 is allowed.

Return the cleaned text.

```python starter
def clean_task_text(text):
    # your code here
    pass
```

```python tests
assert clean_task_text("Buy milk") == "Buy milk"
assert clean_task_text("   Buy   milk \t") == "Buy milk"
assert clean_task_text("Buy\tfresh\t\tmilk") == "Buy fresh milk"
assert clean_task_text("x" * 80) == "x" * 80, "exactly 80 characters is allowed"
for bad, message in [("", "task text is empty"), ("   \t ", "task text is empty"),
                     ("x" * 81, "task text is longer than 80 characters"),
                     ("  " + "y" * 81 + "  ", "task text is longer than 80 characters")]:
    try:
        clean_task_text(bad)
    except ValueError as e:
        assert str(e) == message, f"wrong message {str(e)!r} for {bad[:10]!r}"
    else:
        raise AssertionError(f"{bad[:10]!r}... should raise ValueError")
assert clean_task_text("  " + "z" * 80 + "  ") == "z" * 80, "measure the length after cleaning"
```

:::hint
`" ".join(text.split())` does the first two rules in one go: `split()` with no argument
splits on any whitespace and throws away empty pieces. Then check the length of the
*cleaned* text.
:::

:::solution
```python
def clean_task_text(text):
    cleaned = " ".join(text.split())
    if not cleaned:
        raise ValueError("task text is empty")
    if len(cleaned) > 80:
        raise ValueError("task text is longer than 80 characters")
    return cleaned
```
The order of the rules matters. If you measured the length before cleaning, a short task
with lots of padding would be rejected; the last test checks exactly that. The spec's
exact error messages are part of the contract, so the tests compare them too.
:::
:::

:::exercise [medium] Find the holes
Here is a first draft of a specification. List at least five questions it leaves
unanswered, and propose an answer for each.

```text
streak(days) returns the user's current streak: the number of days in a row
on which they did their habit. days is a list of the dates they did it.
```

:::hint
Walk the edge-case checklist: nothing, one, boundaries, wrong types, repeats, order. And
ask: *current* as of which day?
:::

:::solution
Some good questions, with one reasonable answer each:

1. **What type are the dates?** Say `datetime.date` objects (not strings), to avoid format
   questions.
2. **Are they sorted?** Say: in any order; the function must not assume sorting.
3. **Can a date appear twice?** Say: yes (the user logged twice); duplicates count once.
4. **Current as of when?** Add a parameter `today`. The streak counts back from `today`;
   if today is not logged yet, it counts back from yesterday, so the streak isn't
   "broken" in the morning before the habit is done.
5. **Empty list?** The streak is 0.
6. **Dates in the future?** Say they are ignored (or raise `ValueError`; either is fine
   if it is written down).
7. **What is returned?** A non-negative integer.

Then add examples: `streak([], today=d(5)) == 0`, `streak([d(3), d(4), d(5)], today=d(5))
== 3`, `streak([d(3), d(4)], today=d(5)) == 2`, `streak([d(1), d(3), d(4)], today=d(4))
== 2`, `streak([d(4), d(4)], today=d(4)) == 1`. Six words of draft hid seven decisions.
:::
:::

:::exercise [hard] Examples that catch bugs
Here is a specification:

> `split_bill(total_cents, people)` shares a bill as fairly as possible. It returns a list
> of `people` whole numbers of cents that add up to `total_cents` and differ from each other
> by at most 1; any larger shares come first. It raises `ValueError` if `people < 1` or
> `total_cents < 0`.

Your job is not to write the function but to write the **examples**. Fill in `EXAMPLES`, a
list of `(total_cents, people, expected)` tuples, where `expected` is either the list the
function must return or the string `"ValueError"`. The tests check that your examples agree
with a correct implementation *and* that each of five buggy implementations fails at least
one of your examples. Think about which cases a buggy version might get wrong.

```python starter
EXAMPLES = [
    (300, 3, [100, 100, 100]),
    # add more examples here
]
```

```python tests
def _correct(total, people):
    if people < 1 or total < 0:
        raise ValueError("bad input")
    q, r = divmod(total, people)
    return [q + 1] * r + [q] * (people - r)

def _bug_drops_remainder(total, people):
    if people < 1 or total < 0:
        raise ValueError("bad input")
    return [total // people] * people

def _bug_small_first(total, people):
    if people < 1 or total < 0:
        raise ValueError("bad input")
    q, r = divmod(total, people)
    return [q] * (people - r) + [q + 1] * r

def _bug_no_checks(total, people):
    q, r = divmod(total, people)
    return [q + 1] * r + [q] * (people - r)

def _bug_rounding(total, people):
    if people < 1 or total < 0:
        raise ValueError("bad input")
    share = round(total / people)
    return [share] * (people - 1) + [total - share * (people - 1)]

def _bug_zero_total(total, people):
    if people < 1 or total < 0:
        raise ValueError("bad input")
    if total == 0:
        return []
    q, r = divmod(total, people)
    return [q + 1] * r + [q] * (people - r)

def _passes(impl):
    for total, people, expected in EXAMPLES:
        try:
            got = impl(total, people)
        except Exception as e:
            got = type(e).__name__
        if got != expected:
            return False
    return True

assert len(EXAMPLES) >= 5, "write at least 5 examples"
for total, people, expected in EXAMPLES:
    try:
        got = _correct(total, people)
    except Exception as e:
        got = type(e).__name__
    assert got == expected, f"example ({total}, {people}) expects {expected!r}, but the spec gives {got!r}"
for bug in [_bug_drops_remainder, _bug_small_first, _bug_no_checks, _bug_rounding, _bug_zero_total]:
    assert not _passes(bug), f"none of your examples catches {bug.__name__}"
```

:::hint
Most bugs hide in the remainder. Include a total that doesn't divide evenly where the
remainder is 1 (like 100 among 3) and one where it is bigger than 1. Then cover the
"nothing" cases: a total of 0, zero people, a negative total.
:::

:::solution
```python
EXAMPLES = [
    (300, 3, [100, 100, 100]),      # divides evenly
    (100, 3, [34, 33, 33]),         # remainder 1: larger share first
    (101, 3, [34, 34, 33]),         # remainder 2
    (5, 1, [5]),                    # one person pays everything
    (2, 4, [1, 1, 0, 0]),           # fewer cents than people
    (0, 3, [0, 0, 0]),              # an empty bill
    (100, 0, "ValueError"),         # nobody to pay
    (-1, 2, "ValueError"),          # negative total
]
```
Each example targets a likely mistake: `(100, 3)` catches the dropped remainder (which
gives `[33, 33, 33]`), the small-first order and the rounding version (which gives
`[33, 33, 34]`); `(0, 3)` catches the version returning `[]`; `(100, 0)` catches the
missing check (which raises `ZeroDivisionError` instead of `ValueError`). Choosing
examples on purpose, one per way of being wrong, is the core skill of testing, and you'll
meet it again in lesson 4.
:::
:::

:::exercise [hard] Implement the list command
Write `format_tasks(tasks, show="all")` to this specification. `Task` is the dataclass
from the lesson (it is in the starter).

* An empty list gives exactly `"No tasks."`.
* `show` is `"all"`, `"open"` (not done) or `"done"`; anything else raises `ValueError`.
* Each shown task is one line, `N. [x] text` if done or `N. [ ] text` if not, where `N`
  is its number **in the full list** (so filtering does not renumber).
* If the filter leaves no tasks, there is one line `No matching tasks.` instead.
* The last line is always `A open, B done.`, counting the **full** list.
* Lines are joined with `"\n"`, with no newline at the end.

```python starter
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def format_tasks(tasks, show="all"):
    # your code here
    pass
```

```python tests
T = [Task("Buy milk", True), Task("Call Sam"), Task("Pay rent", True), Task("Read")]
assert format_tasks([]) == "No tasks."
assert format_tasks([], show="done") == "No tasks."
assert format_tasks(T) == "1. [x] Buy milk\n2. [ ] Call Sam\n3. [x] Pay rent\n4. [ ] Read\n2 open, 2 done."
assert format_tasks(T, show="open") == "2. [ ] Call Sam\n4. [ ] Read\n2 open, 2 done.", "keep the full-list numbers"
assert format_tasks(T, "done") == "1. [x] Buy milk\n3. [x] Pay rent\n2 open, 2 done."
assert format_tasks([Task("a")], "done") == "No matching tasks.\n1 open, 0 done."
try:
    format_tasks(T, "everything")
except ValueError:
    pass
else:
    raise AssertionError("an unknown filter should raise ValueError")
```

:::hint
Validate `show` first (but after the empty-list case, since the spec says an empty list
always gives `"No tasks."`). Then loop with `enumerate(tasks, start=1)` so each task keeps
its full-list number, and decide for each one whether the filter keeps it. Count the open
and done tasks from the whole list, not from the lines you kept.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass
class Task:
    text: str
    done: bool = False

def format_tasks(tasks, show="all"):
    if not tasks:
        return "No tasks."
    if show not in ("all", "open", "done"):
        raise ValueError(f"unknown filter {show!r}")
    lines = []
    for n, task in enumerate(tasks, start=1):
        if show == "all" or (show == "done") == task.done:
            mark = "x" if task.done else " "
            lines.append(f"{n}. [{mark}] {task.text}")
    if not lines:
        lines.append("No matching tasks.")
    done = sum(1 for t in tasks if t.done)
    lines.append(f"{len(tasks) - done} open, {done} done.")
    return "\n".join(lines)
```
`(show == "done") == task.done` is a compact filter: for `"done"` it keeps tasks whose
`done` is `True`, for `"open"` it keeps those whose `done` is `False`. Numbering with
`enumerate(tasks, start=1)` over the *full* list is what keeps `2.` and `4.` in the
filtered view, which matters because the user will type `done 4` next. The spec settled
that before any code, and a test enforces it.
:::
:::

:::summary
- Turn a wish into writing before you code: a short **problem statement**, a list of **requirements** (often as **user stories** with **acceptance criteria**), and a precise **specification**.
- A specification says *what* the program does for every input, including wrong ones, never *how*. A **sample session** shows it all at once.
- Decide the **scope**: the **MVP**, sorted with **MoSCoW**. Writing down what you *won't* build protects you from **scope creep**.
- Walk an edge-case checklist for every input: nothing, one, boundaries, just outside, wrong type, repeats, outside world.
- Design the **data** first and write its **invariants**; then decompose the program **top-down** into functions with interfaces and **stubs**.
- Write the spec's examples as data and check them in code: an **executable specification** that later becomes your tests.
:::
