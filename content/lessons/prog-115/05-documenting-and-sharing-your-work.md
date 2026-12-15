---
title: "Documenting and sharing your work"
minutes: 60
objectives:
  - "Decide what each reader of a project needs, and write names, comments and docstrings that serve them"
  - "Keep documentation honest by running the examples in docstrings with `doctest`"
  - "Write a README that lets a stranger install, run and test a program"
  - "Lay out a project so it runs with one command, and give it a command-line interface"
  - "Share a project with version control, a licence and version numbers, and decide when it is done"
---

Six months from now you open the folder of your to-do program to add one small feature. What
does `handle` return, a string or a tuple? Why does `load_tasks` rename files to `.bad`? How
did you even run it: `python todo.py`, `python -m todo`, something else? And the friend you
promised it to has downloaded the folder and is staring at five `.py` files with no idea
which one to start. The program works, but only you, today, know how to use it. A program
that nobody else can run, and that you yourself can't change without archaeology, is not
finished. This lesson covers the last stretch: documentation that stays true, a project that
runs with one command, and the habits for sharing it.

## Who reads your project?

Documentation is writing for a reader, so start with the readers. A small project has three:

| Reader | Wants to know | Where they look |
|---|---|---|
| **A user** | What is it? How do I install, run and use it? | the README, `--help`, the program's messages |
| **Future you, or a teammate** | How is it organised? Why was it done this way? How do I change it safely? | module and function docstrings, comments, tests |
| **A contributor** | How do I run the tests? What are the rules? What changed recently? | the README's development section, the changelog |

Each layer of documentation serves one of these readers:

```text
names            todo.storage.load_tasks          what a thing is, everywhere it is used
comments         # rename, don't delete: ...      why a piece of code is the way it is
docstrings       """Load the task list ..."""     how to use a function, class or module
tests            test_damaged_file_is_kept        what the code promises, checked
README.md        Installation, Usage, ...         how to get started, for a stranger
CHANGELOG.md     ## 1.1.0 - Added: edit command   what changed between versions
LICENSE          MIT License ...                  what others may do with it
```

## Names and comments that earn their place

The cheapest documentation is a good name. `done_count` needs no comment; `dc` needs one
everywhere it appears. A function name should say what it returns or does
(`format_tasks`, `parse_task_number`), a boolean should read as a yes/no question (`is_done`,
`has_tasks`), and a constant should name its meaning (`MAX_TASK_LENGTH = 80` rather than a
bare `80` in three places).

**Comments** should say what the code *can't* say for itself. Ousterhout (in the later
chapters of *A Philosophy of Software Design*) puts it as: comments should describe things
that aren't obvious from the code. Compare:

```python
# Bad: repeats the code
n = n + 1          # add one to n

# Bad: out of date (the limit changed to 80 last month)
if len(text) > MAX_TASK_LENGTH:     # texts over 60 characters are rejected

# Good: explains a decision a reader would otherwise question or "fix"
# Rename rather than delete a damaged file: it may be the user's only copy,
# and they may be able to repair it by hand.
os.replace(path, path + ".bad")

# Good: explains *why* the obvious code would be wrong
# Users count from 1; tasks[0 - 1] would silently be the LAST task,
# so check the range before indexing.
if not 1 <= n <= len(tasks):
```

The second example shows the worst problem with comments: nothing checks them. A comment can
be wrong from the day it is written or become wrong when the code changes, and a wrong
comment is worse than none, because readers believe it.

## Docstrings and doctests

A **docstring** (prog-111) describes how to *use* a function. Modules and classes have
docstrings too: the first string in a file is the **module docstring**, the first thing a
reader sees and what `help(module)` shows. One sentence saying what the module is for is
enough to start:

```python
"""Save the task list to a JSON file and load it back.

The file is a JSON list of objects with the keys "text" and "done".
A damaged file is renamed with a .bad suffix rather than deleted.
"""
```

The most useful thing a docstring can contain is an **example**. Python's standard module
**`doctest`** makes examples checkable: an example written as an interactive session,
`>>>` followed by the expected result, can be run, and `doctest` reports every example whose
real output differs from what the docstring claims. Documentation that is checked can't
silently go stale.

```python run
import doctest

def count_reply(tasks_done, tasks_open):
    """Return the reply to the 'count' command.

    >>> count_reply(1, 2)
    '3 tasks: 2 open, 1 done.'
    >>> count_reply(0, 1)
    '1 task: 1 open, 0 done.'
    """
    total = tasks_done + tasks_open
    word = "task" if total == 1 else "tasks"
    return f"{total} {word}: {tasks_open} open, {tasks_done} done."

def run_doctests(func):
    """Run the examples in func's docstring; return (failed, attempted)."""
    runner = doctest.DocTestRunner()
    for test in doctest.DocTestFinder().find(func, func.__name__,
                                             globs={func.__name__: func}):
        runner.run(test)
    failed, attempted = runner.summarize(verbose=False)
    return failed, attempted

print("failed, attempted =", run_doctests(count_reply))
```

On your own computer, `python -m doctest todo/model.py -v` runs every example in a file, and
pytest can run them too (`python -m pytest --doctest-modules`), so your examples become part
of the test suite.

:::example Doctests catch documentation that went stale
**Problem.** `format_duration` used to print `1h 05m`. Last week its output changed to the
`h:mm:ss` style, and the code's tests were updated, but nobody touched the docstring. Find
the stale documentation and fix it.

**Plan.** Run the docstring's examples with `doctest`; fix whatever disagrees with the
code's *intended* behaviour. Here the code is right and the docs are wrong.

**Solution.**

1. Run the doctests:

```python run
import doctest

def format_duration(seconds):
    """Return a number of seconds as hours, minutes and seconds.

    >>> format_duration(3900)
    '1h 05m'
    >>> format_duration(59)
    '0:00:59'
    """
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{secs:02}"

runner = doctest.DocTestRunner()
for test in doctest.DocTestFinder().find(format_duration, "format_duration",
                                         globs={"format_duration": format_duration}):
    runner.run(test)
print(runner.summarize(verbose=False))
```

2. The report shows the first example, `'1h 05m'`, is stale: the code gives `'1:05:00'`.
   The second example was added with the new style, so it passes.

3. Fix the docstring, and make it describe the format precisely while you're there:

```python run
import doctest

def format_duration(seconds):
    """Return a number of seconds as 'H:MM:SS'.

    Hours are not padded and may exceed 24; minutes and seconds always
    have two digits.

    >>> format_duration(3900)
    '1:05:00'
    >>> format_duration(59)
    '0:00:59'
    >>> format_duration(90061)
    '25:01:01'
    """
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{secs:02}"

runner = doctest.DocTestRunner()
for test in doctest.DocTestFinder().find(format_duration, "format_duration",
                                         globs={"format_duration": format_duration}):
    runner.run(test)
print(runner.summarize(verbose=False))
```

**Check.** All three examples pass. The third one documents an edge case (more than a day)
that a reader would otherwise have to discover by experiment. Because the examples run, the
next change that forgets the docstring will be caught at once.
:::

## The README

The **README** (traditionally `README.md`, written in Markdown) is the front door of a
project: the first file anyone opens. It should let a stranger go from "what is this?" to
using it in a few minutes. A good README for a small program has these sections, in this
order:

| Section | Contents |
|---|---|
| Title and one-line summary | what it is, for whom |
| Example | a short sample session or screenshot: seeing it beats reading about it |
| Requirements and installation | Python version, how to get and set it up |
| Usage | how to start it, every command or option, where data is stored |
| Running the tests | the exact command |
| Project layout | one line per module (for contributors) |
| Licence and author | who made it and what others may do with it |

:::example A README for the to-do program
**Problem.** Write the README for the finished to-do program, for a friend who knows how to
open a terminal but has never seen the code.

**Plan.** Follow the section table. Copy the sample session from the specification
(lesson 1), so the README shows exactly what the program does. Give every command as
something the reader can type.

**Solution.**

```markdown
# todo: a tiny to-do list for the terminal

Keep a short list of things to do. Add tasks, tick them off, delete them.
The list is saved automatically after every change.

## Example

    $ python -m todo
    > add Buy milk
    Added task 1.
    > done 1
    Task 1 done.
    > list
    1. [x] Buy milk
    0 open, 1 done.
    > quit

## Requirements

Python 3.10 or newer. No other packages are needed.

## Installation

Download or clone this folder, then open a terminal in it.

## Usage

    python -m todo                  # uses todo.json in the current folder
    python -m todo --file work.json # keep a separate list

| Command      | What it does                           |
|--------------|----------------------------------------|
| add TEXT     | add a task                             |
| list         | show all tasks with their numbers      |
| done N       | mark task N as done                    |
| remove N     | delete task N (later tasks move up)    |
| help         | show the commands                      |
| quit         | save and leave                         |

If the save file is damaged, the program renames it todo.json.bad
(so nothing is lost) and starts with an empty list.

## Running the tests

    python -m pytest

## Project layout

    todo/model.py      Task and the operations on a list of tasks
    todo/commands.py   turns a command line into a change and a reply
    todo/storage.py    reading and writing the JSON file
    todo/__main__.py   the command-line interface
    tests/             unit, integration and end-to-end tests

## Licence

MIT. See LICENSE.
```

**Check.** Read it as the friend would: the first two lines say what it is, the example shows
it working, and every instruction is a command to type. The damaged-file sentence answers
the one question that would otherwise come by message at 11 pm. Notice what the README
leaves out: how the code works inside. That belongs in docstrings, next to the code it
describes.
:::

## Making it easy to run

A program is easy to share when it starts with **one command** that the README can state.
For a package, that command is `python -m todo`, which runs `todo/__main__.py` (lesson 2).
Keep `__main__.py` tiny: read the command-line options, then call `main`.

**Command-line options** such as `--file work.json` are handled by the standard module
**`argparse`**, which also writes the `--help` text for you, from the descriptions you give it:

```python run
import argparse

parser = argparse.ArgumentParser(
    prog="todo",
    description="A tiny to-do list for the terminal.",
)
parser.add_argument("--file", default="todo.json",
                    help="where to keep the list (default: todo.json)")
parser.add_argument("--version", action="version", version="todo 1.1.0")

# On a real terminal you'd call parser.parse_args() with no arguments,
# and it would read what the user typed after `python -m todo`.
args = parser.parse_args(["--file", "work.json"])
print("Using the list in", args.file)
print()
parser.print_help()
```

Two more files make the project installable and repeatable:

* `requirements.txt` lists the third-party packages the project needs, one per line (for
  example `pytest`), so others can install them all with `python -m pip install -r
  requirements.txt`.
* `pyproject.toml` is the standard description of a Python project: its name, version and
  how to start it. With it, `python -m pip install .` installs the program, and the
  `[project.scripts]` entry creates a `todo` command that calls `todo.__main__.main`:

```toml
[project]
name = "todo-cli"
version = "1.1.0"
description = "A tiny to-do list for the terminal"
readme = "README.md"
requires-python = ">=3.10"

[project.scripts]
todo = "todo.__main__:main"

[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"
```

Publishing on the Python Package Index (PyPI), so that anyone can `pip install` your program,
builds on exactly this file; the *Python Packaging User Guide* walks through it.

## Sharing: version control, licences and versions

**Version control** records every saved state of a project, so you can see what changed,
when and why, and go back to any earlier version. The standard tool is **Git**. Each saved
state is a **commit**, with a message saying what it changed; a **repository** is the project
together with its whole history. Hosting sites such as GitHub, GitLab and Codeberg keep a copy
online that others can download. The everyday commands look like this:

```text
$ git init                          # start recording history in this folder
$ git add todo tests README.md      # choose the changes to record
$ git commit -m "Add edit command"  # record them, with a message
$ git log --oneline                 # see the history
a41c2e9 Add edit command
7d03b1f Save after every change, not only after add
2f9e6aa First working version: add, list, done, quit
```

Small steps (lesson 3) and small commits go together: each commit is one working step, so
`git bisect` (lesson 3's bisection) can find the change that broke something. A file called
`.gitignore` lists files that should *not* be shared, such as your own `todo.json`,
`__pycache__/` folders and anything containing passwords.

A **licence** says what others may do with your code. Without one, the law in most countries
gives others no right to copy or change it, even if they can see it. Common open-source
choices:

| Licence | In one line |
|---|---|
| **MIT** | anyone may do anything with it, as long as they keep your copyright notice; short and permissive |
| **Apache 2.0** | like MIT, plus an explicit patent grant; common in companies |
| **GPL 3.0** | anyone may use and change it, but programs they distribute that include it must also be GPL ("copyleft") |

**Version numbers** tell users what to expect from an update. The most common scheme is
**semantic versioning**: `MAJOR.MINOR.PATCH`, as in `1.4.2`.

* Increase **PATCH** for bug fixes that change nothing else (`1.4.2` to `1.4.3`).
* Increase **MINOR** for new features that keep old usage working (`1.4.3` to `1.5.0`).
* Increase **MAJOR** when you break something users relied on, such as a changed file format
  (`1.5.0` to `2.0.0`).

A **changelog** (`CHANGELOG.md`) lists what changed in each version, newest first, grouped
under headings such as *Added*, *Changed* and *Fixed*, in words a user understands:

```markdown
## 1.1.0
### Added
- `edit N TEXT` changes a task's text.
- `--file` chooses which list to use.
### Fixed
- Ticking a task off is now saved (before, only `add` was saved).
```

## Finishing: the definition of done

Projects rarely fail at the start; they fade out at 90%. A **definition of done** is a
checklist, written before you begin the last stretch, that says when the project is
finished. For a program in this course:

* Every "must have" requirement in the specification works, and the sample session runs
  exactly as written.
* Every error case in the specification has been tried and gives its specified message; no
  input crashes the program.
* The tests pass with one command, and include unit, integration and end-to-end tests.
* Every module and public function has a docstring; the examples in them pass `doctest`.
* The README is complete, and *someone else* has followed it from a fresh copy and run the
  program without your help.
* Leftovers are gone: debugging `print`s, commented-out code, unused functions, the secret
  number printed "for testing".
* The project has a licence, a version number and, if shared, a history of small commits.

The "someone else" test matters more than any other: you cannot see the gaps in your own
instructions, because you fill them in without noticing.

:::warning Common mistakes
1. **Comments that repeat the code.** `i += 1  # increment i` adds reading time and nothing
   else. Comment the *why*.
2. **Stale documentation.** Changing behaviour without changing the docstring, README or
   help text. Put examples in doctests so stale docs fail loudly.
3. **A README that starts with how the code works.** Readers first want what it is, an
   example, and how to run it. Internals belong in docstrings.
4. **"Works on my machine".** Instructions that depend on your folder layout, your Python
   version or a file only you have. Test them on a fresh copy.
5. **Sharing secrets or personal data.** A save file with your real tasks, an API key or a
   password pushed to a public repository stays in its history even after you delete it. Use
   `.gitignore` from the first commit.
6. **No licence.** Without one, others may not legally reuse your code, however public it is.
:::

:::quiz Quick check
- q: "Which comment adds the most value?"
  options: ["`count += 1  # add one to count`", "`# loop over the tasks`", "`# Rename instead of delete: the damaged file may be the user's only copy.`", "`# TODO`"]
  answer: C
  solution: |
    1. A good comment says something the code can't: a reason, a decision, a warning.
    2. C explains *why* the code renames rather than deletes, which stops a future reader from 'simplifying' it into data loss.
    3. A and B repeat what the code already says. D, with no detail, says nothing useful.
- q: "A function's docstring contains `>>> double(4)` followed by `9`, but `double(4)` returns 8. What does `doctest` do?"
  options: ["Nothing: docstrings are ignored when the code runs.", "It reports the example as failed, showing expected 9 and got 8.", "It changes the docstring to say 8.", "It raises a SyntaxError."]
  answer: B
  solution: |
    1. `doctest` finds lines starting with `>>>` in docstrings, runs them, and compares the output with the lines that follow.
    2. Here the expected output is `9` but the real output is `8`, so it reports a failure with both values.
    3. It never edits your files (C), and the docstring is valid Python (D). A is true of running the program normally, but not of running `doctest`.
- q: "Your program is at version 2.3.1. You change the save-file format so that old files can no longer be read. Under semantic versioning, what is the next version?"
  options: ["2.3.2", "2.4.0", "3.0.0", "2.3.1-new"]
  answer: C
  solution: |
    1. Semantic versioning increases MAJOR for changes that break what users relied on.
    2. Old save files no longer loading is a breaking change.
    3. So MAJOR goes from 2 to 3, and MINOR and PATCH reset to 0: **3.0.0**. A is for bug fixes, B for compatible new features.
- q: "Which of these belong in a README for users? Select all that apply."
  type: multi
  options: ["A short example of the program in use.", "How to install and start it.", "A line-by-line explanation of the `handle` function.", "How to run the tests."]
  answer: [A, B, D]
  solution: |
    1. A README is the front door for strangers: what it is, what it looks like, how to install, run and test it.
    2. A, B and D are exactly that.
    3. C is internal detail that changes with the code; it belongs in docstrings and comments next to the code.
:::

## Exercises

Several exercises check docstring examples with this helper, which the tests define for you:

```python
import doctest

def run_doctests(func):
    runner = doctest.DocTestRunner()
    for test in doctest.DocTestFinder().find(func, func.__name__, globs={func.__name__: func}):
        runner.run(test)
    return runner.summarize(verbose=False)     # (failed, attempted)
```

:::exercise [easy] Examples that run
Write `initials(name)`, which returns the initials of a name, each upper-case and followed by
a full stop: `initials("Ada Lovelace")` is `"A.L."`. Extra spaces between or around words are
ignored, and an empty name gives `""`. Give it a docstring with **at least two** `>>>`
examples that pass.

```python starter
def initials(name):
    """Return the initials of a name, like 'A.L.' for 'Ada Lovelace'.
    """
    # your code here
    pass
```

```python tests
import doctest
def _run_doctests(func):
    runner = doctest.DocTestRunner(verbose=False)
    for test in doctest.DocTestFinder().find(func, func.__name__, globs={func.__name__: func}):
        runner.run(test, out=lambda s: None)
    return runner.summarize(verbose=False)
assert initials("Ada Lovelace") == "A.L."
assert initials("grace brewster murray hopper") == "G.B.M.H."
assert initials("  Plato ") == "P."
assert initials("") == ""
_failed, _attempted = _run_doctests(initials)
assert _attempted >= 2, f"write at least 2 examples in the docstring (found {_attempted})"
assert _failed == 0, f"{_failed} docstring example(s) fail"
```

:::solution
```python
def initials(name):
    """Return the initials of a name, like 'A.L.' for 'Ada Lovelace'.

    Each initial is upper-case and followed by a full stop; extra spaces
    are ignored.

    >>> initials("Ada Lovelace")
    'A.L.'
    >>> initials("  grace  hopper ")
    'G.H.'
    >>> initials("")
    ''
    """
    return "".join(word[0].upper() + "." for word in name.split())
```
`name.split()` with no argument discards all extra spaces, so the edge cases need no special
code; for an empty name the loop runs zero times and `join` gives `""`. The examples show a
reader the exact format, and each one is a test that `doctest` can rerun forever.
:::
:::

:::exercise [easy] Fix the documentation, not the code
The code of `percent` is correct, but its docstring has fallen out of date. Change **only the
docstring** so that every example passes and the description matches what the function
does.

```python starter
def percent(part, whole):
    """Return part as a percentage of whole, with two decimal places and a space before %.

    >>> percent(1, 8)
    '12.50 %'
    >>> percent(1, 3)
    '33.33 %'
    >>> percent(0, 5)
    '0.00 %'
    """
    return f"{100 * part / whole:.1f}%"
```

```python tests
import doctest
def _run_doctests(func):
    runner = doctest.DocTestRunner(verbose=False)
    for test in doctest.DocTestFinder().find(func, func.__name__, globs={func.__name__: func}):
        runner.run(test, out=lambda s: None)
    return runner.summarize(verbose=False)
assert percent(1, 8) == "12.5%" and percent(2, 3) == "66.7%", "don't change the code"
_failed, _attempted = _run_doctests(percent)
assert _attempted >= 3, "keep (at least) three examples"
assert _failed == 0, f"{_failed} example(s) still fail"
_doc = percent.__doc__.lower()
assert "two decimal" not in _doc and "space before" not in _doc, "the description is still stale"
```

:::solution
```python
def percent(part, whole):
    """Return part as a percentage of whole, rounded to one decimal place.

    >>> percent(1, 8)
    '12.5%'
    >>> percent(1, 3)
    '33.3%'
    >>> percent(0, 5)
    '0.0%'
    """
    return f"{100 * part / whole:.1f}%"
```
The format `:.1f` gives one decimal place and the `%` follows directly, so both the summary
line and every example were wrong. Note that fixing the examples alone isn't enough: the
prose description was stale too, and nothing but a careful reader can catch that. Keep
descriptions short and let examples carry the detail.
:::
:::

:::exercise [medium] Check a README
Write `missing_sections(readme, required)`. A **section heading** is a line that starts with
exactly `## ` (two hashes and a space); its name is the rest of the line with spaces stripped
from both ends. Lines inside fenced code blocks (between lines starting with three
backticks) don't count. Return the names in `required` that have no matching heading,
comparing case-insensitively, in the order they appear in `required`.

```python starter
def missing_sections(readme, required):
    # your code here
    pass
```

```python tests
F = "`" * 3
readme = "\n".join([
    "# todo", "", "## Example", "    > add Buy milk", "## installation  ",
    "### Usage notes", F + "markdown", "## Running the tests", F, "##Licence", "## Usage",
])
assert missing_sections(readme, ["Example", "Installation", "Usage"]) == []
assert missing_sections(readme, ["Usage", "Running the tests", "Licence"]) == ["Running the tests", "Licence"], \
    missing_sections(readme, ["Usage", "Running the tests", "Licence"])
assert missing_sections("", ["Usage"]) == ["Usage"]
assert missing_sections("## USAGE", ["usage"]) == []
assert missing_sections("### Usage", ["Usage"]) == ["Usage"], "### is a smaller heading, not a section"
```

:::hint
Go through the lines once, keeping a flag `in_code` that flips each time a line starts with
three backticks. Collect the lower-cased heading names in a set, then keep the required names
whose lower-case form is missing.
:::

:::solution
```python
FENCE = "`" * 3          # three backticks

def missing_sections(readme, required):
    found = set()
    in_code = False
    for line in readme.split("\n"):
        if line.startswith(FENCE):
            in_code = not in_code
            continue
        if not in_code and line.startswith("## "):
            found.add(line[3:].strip().lower())
    return [name for name in required if name.lower() not in found]
```
The fence flag is the subtle part: a README full of examples often contains lines that look
like headings inside code blocks, and they mustn't count. `"### Usage"` doesn't start with
`"## "` (the third character is `#`, not a space), and `"##Licence"` lacks the space, so
neither counts. A check like this, run automatically, is how projects keep their READMEs
complete.
:::
:::

:::exercise [medium] Help from docstrings
Write `build_help(commands)`. `commands` maps command names to the functions that carry them
out. Return the help text: a first line `Commands:`, then one line per command in
alphabetical order, made of two spaces, the name padded with spaces to the length of the
longest name, two spaces, and the **first line** of the function's docstring (cleaned of
indentation), or `(no description)` if it has none.

```python starter
import inspect

def build_help(commands):
    # your code here
    pass
```

```python tests
def _add(tasks, arg):
    """Add a task.

    The text is cleaned first.
    """
def _remove(tasks, arg):
    """
    Delete task N; later tasks move up.
    """
def _q(tasks, arg):
    pass
h = build_help({"remove": _remove, "add": _add, "quit": _q})
assert h == ("Commands:\n"
             "  add     Add a task.\n"
             "  quit    (no description)\n"
             "  remove  Delete task N; later tasks move up."), repr(h)
assert build_help({}) == "Commands:"
```

:::hint
`inspect.getdoc(f)` returns the docstring with the indentation cleaned up and blank lines at
the ends removed, or `None`. Then `.splitlines()[0]` is the summary. `f"{name:<{width}}"`
pads a name to `width` characters.
:::

:::solution
```python
import inspect

def build_help(commands):
    lines = ["Commands:"]
    if commands:
        width = max(len(name) for name in commands)
        for name in sorted(commands):
            doc = inspect.getdoc(commands[name])
            summary = doc.splitlines()[0] if doc else "(no description)"
            lines.append(f"  {name:<{width}}  {summary}")
    return "\n".join(lines)
```
With a dispatch table (lesson 3) and this function, the `help` command writes itself, and it
can never fall out of step with the real commands: add a command with a docstring and it
appears in the help. `inspect.getdoc` handles a docstring that starts on the line after the
quotes, like `_remove`'s, by removing the leading blank line.
:::
:::

:::exercise [hard] Semantic versions
Write two functions.

* `bump(version, part)` takes a version string `"MAJOR.MINOR.PATCH"` and `part`, one of
  `"major"`, `"minor"`, `"patch"`, and returns the next version under semantic versioning
  (parts to the right of the bumped one reset to 0).
* `newest(versions)` returns the newest version in a non-empty list.

A valid version is exactly three parts separated by dots, each a whole number written with
digits only and with no leading zeros (`0` itself is fine). Both functions raise
`ValueError` for an invalid version, and `bump` raises `ValueError` for an unknown `part`.

```python starter
def bump(version, part):
    # your code here
    pass

def newest(versions):
    # your code here
    pass
```

```python tests
assert bump("1.4.2", "patch") == "1.4.3"
assert bump("1.4.2", "minor") == "1.5.0"
assert bump("1.4.2", "major") == "2.0.0"
assert bump("0.9.9", "minor") == "0.10.0"
assert newest(["1.9.0", "1.10.0", "1.2.3"]) == "1.10.0", "compare numbers, not strings"
assert newest(["2.0.0", "10.0.0", "9.99.99"]) == "10.0.0"
assert newest(["0.0.1"]) == "0.0.1"
for bad in ["1.2", "1.2.3.4", "1.02.3", "a.b.c", "1.2.-3", "", "1..3", " 1.2.3"]:
    for f in (lambda v: bump(v, "patch"), lambda v: newest([v])):
        try:
            f(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{bad!r} should be rejected")
try:
    bump("1.2.3", "micro")
except ValueError:
    pass
else:
    raise AssertionError("an unknown part should raise ValueError")
```

:::hint
Write a private helper `_parse(version)` that returns a tuple of three ints or raises
`ValueError`; both public functions use it. Tuples compare element by element, so
`max(versions, key=_parse)` finds the newest. For "no leading zeros", a part is valid if it
`isdigit()` and (it is `"0"` or it doesn't start with `"0"`).
:::

:::solution
```python
def _parse(version):
    """Return (major, minor, patch) as ints, or raise ValueError."""
    parts = version.split(".")
    if len(parts) != 3:
        raise ValueError(f"{version!r} is not MAJOR.MINOR.PATCH")
    for p in parts:
        if not p.isdigit() or (p != "0" and p.startswith("0")):
            raise ValueError(f"{version!r} has an invalid part {p!r}")
    return tuple(int(p) for p in parts)

def bump(version, part):
    major, minor, patch = _parse(version)
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    if part == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise ValueError(f"unknown part {part!r}; use major, minor or patch")

def newest(versions):
    return max(versions, key=_parse)
```
The trap is comparing versions as strings: `"1.10.0" < "1.9.0"` as text, because `"1"` comes
before `"9"`. Converting to a tuple of integers, `(1, 10, 0) > (1, 9, 0)`, compares the way
people mean. `max` calls `_parse` on every version, so an invalid one raises `ValueError`
there too. One validating parser, used by everything, is a small example of a deep module.
:::
:::

:::exercise [hard] Docstring coverage
Write `missing_docstrings(source)`. `source` is the text of a Python module. Return a list of
what lacks a docstring, in order of appearance:

* `"<module>"` first, if the module itself has no docstring;
* every top-level function and class whose name doesn't start with `_`, by name;
* every method (a function directly inside such a class) whose name doesn't start with `_`,
  as `"Class.method"`.

Ignore private functions and classes (and everything inside a private class), and functions
nested inside other functions.

```python starter
import ast

def missing_docstrings(source):
    # your code here
    pass
```

```python tests
src = '''
import json

def load(path):
    """Load it."""
    def helper():
        pass
    return helper

def save(path):
    return None

class Store:
    def get(self):
        """Get."""
    def put(self):
        pass
    def _secret(self):
        pass
    def __init__(self):
        pass

class _Hidden:
    def visible(self):
        pass

def _private():
    pass

async def fetch():
    pass
'''
assert missing_docstrings(src) == ["<module>", "save", "Store", "Store.put", "fetch"], missing_docstrings(src)
assert missing_docstrings('"""Docs."""\ndef f():\n    """F."""\n') == []
assert missing_docstrings("") == ["<module>"]
assert missing_docstrings('"""M."""\nclass A:\n    """A."""\n    def m(self):\n        pass\n') == ["A.m"]
```

:::hint
`tree = ast.parse(source)`; `ast.get_docstring(node)` works on the module, a function or a
class and returns `None` when there is no docstring. Loop over `tree.body` (top level only),
and for a class over its `.body`. Functions are `ast.FunctionDef` or `ast.AsyncFunctionDef`;
classes are `ast.ClassDef`.
:::

:::solution
```python
import ast

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)

def missing_docstrings(source):
    tree = ast.parse(source)
    missing = []
    if ast.get_docstring(tree) is None:
        missing.append("<module>")
    for node in tree.body:
        if not isinstance(node, FUNCTIONS + (ast.ClassDef,)) or node.name.startswith("_"):
            continue
        if ast.get_docstring(node) is None:
            missing.append(node.name)
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, FUNCTIONS) and not item.name.startswith("_"):
                    if ast.get_docstring(item) is None:
                        missing.append(f"{node.name}.{item.name}")
    return missing
```
Parsing with `ast` rather than searching the text for `def` means comments, strings and
nested functions can't confuse the check. Looping over `tree.body` (not `ast.walk`) visits
only top-level statements, which is why the nested `helper` is ignored. `__init__` starts with
an underscore, so it is skipped like any private name. Tools such as `interrogate` and the
linter `ruff` (its pydocstyle rules) report the same kind of docstring coverage for real
projects.
:::
:::

:::summary
- Write for three readers: **users** (README, help), **future you** (docstrings, comments, tests) and **contributors** (how to test, the changelog).
- Good **names** are the cheapest documentation. **Comments** explain *why*, never repeat *what*; a stale comment is worse than none.
- **Module** and function **docstrings** say how to use the code; **`doctest`** runs their `>>>` examples so the documentation can't silently go stale.
- A **README** gives a summary, an example, installation, usage, how to run the tests, the layout and the licence, in that order.
- Make the program start with **one command** (`python -m todo`), handle options with **`argparse`**, and describe the project in **`pyproject.toml`**.
- Share with **version control** (Git, small commits, `.gitignore`), a **licence** (MIT, Apache 2.0, GPL), **semantic version numbers** and a **changelog**.
- Finish against a written **definition of done**, including a stranger following your README on a fresh copy.
:::
