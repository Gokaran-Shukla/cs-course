---
title: "Documentation and code review"
minutes: 80
objectives:
  - "Write comments and docstrings that record what the code cannot say: intent, contracts, reasons and warnings"
  - "Keep examples in documentation correct by running them with doctest"
  - "Choose the right kind of documentation for each reader, from README to decision records and changelogs"
  - "Review code and respond to review effectively, and automate the routine checks with formatters, linters and a small `ast`-based checker"
---

You inherit a module whose most important function is `adjust(values, mode=2, k=None)`. There is
no docstring. Mode 1 seems to scale the values, mode 2 does something with `k`, and mode 3 is
never called anywhere you can find, but you are afraid to delete it. The author left last year.
After two hours of reading and experimenting you understand it, and you have learnt something
important: the code told you *what* it does, but not *what it is for*, *what it promises*, or
*why* it does it that way. That missing knowledge is what documentation is for. And the reason
the function got into this state is that nobody else read it before it was merged. This lesson
covers both habits that keep a codebase understandable by more than one person: writing down
what the code cannot say, and reading each other's code.

## What documentation is for

Code is the ultimate truth about what a program *does*. It is a poor record of everything else:

* **Intent**: what problem is this solving? What should it do in a case the code does not
  handle?
* **Contracts**: what may callers pass, and what can they rely on (lesson 1)?
* **Reasons**: why this algorithm and not the obvious one? Why is this odd-looking line needed?
* **Warnings**: what will break if you change this?

If that knowledge exists only in the author's head, it leaves with them. Ousterhout argues that
documentation is part of *design*, not an afterthought: if you cannot write a short, simple
comment describing what a function does, its interface is probably too complicated. He
recommends writing the interface comment **first**, before the body, as a cheap design check.

Different readers need different documents. Daniele Procida's **Diátaxis** framework divides
user documentation into four kinds, each answering a different need:

| Kind | Reader's need | Example |
|---|---|---|
| **tutorial** | "teach me": learning by doing, for a beginner | "Your first booking report in ten minutes" |
| **how-to guide** | "help me do X": steps for a specific task | "How to add a new currency" |
| **reference** | "tell me exactly": complete, precise facts | every function, parameter and exception |
| **explanation** | "help me understand": background and reasons | "Why we store money in whole cents" |

Mixing them is the usual failure: a reference page that wanders into a tutorial, or a tutorial
that stops to list every option. For a small project, the **README** carries the first two: what
the project is, how to install it, a short example, how to run the tests, and how to contribute
(se-170's project built one). Docstrings carry the reference.

## Comments that earn their place

A comment should tell the reader something they cannot get quickly from the code itself.

```python
# Bad: repeats the code
i += 1                     # add one to i

# Bad: out of date (the limit was changed to 5 last year, the comment was not)
MAX_RETRIES = 5            # try three times

# Good: the reason, which the code cannot express
# The payment service rejects amounts with more than 2 decimal places,
# so round here rather than at display time.
amount = round(amount, 2)

# Good: a warning about a non-obvious dependency
# Must run before load_plugins(): plugins read the locale at import time.
set_locale(config.locale)

# Good: a precise reference for a non-obvious algorithm
# Welford's online algorithm: numerically stable single-pass variance.
```

Rules of thumb:

* **Comment the why, not the what.** If a comment explains *what* a block does, try a better
  name or an extracted function first (lesson 5). Then the comment is unnecessary.
* **Comment at the level the reader needs.** Interface comments (docstrings) say what a function
  does and promises, without mentioning how. Implementation comments, inside the body, explain
  tricky steps.
* **Keep comments next to what they describe**, and update them in the same commit as the code.
  A wrong comment is worse than none: readers believe it.
* **Mark unfinished work with an owner and a reason**: `# TODO(reem): handle leap seconds, see
  issue 214`. An anonymous `# TODO: fix` lives forever.

## Docstrings: the contract in writing

A **docstring** is a string literal placed first in a module, class or function. Python stores it
in the object's `__doc__` attribute, `help()` displays it, editors show it when you hover over a
call, and documentation generators such as Sphinx and MkDocs turn docstrings into reference web
sites. **PEP 257** sets the basic conventions: a one-line summary in the imperative mood ("Return
the median", not "Returns" or "This function returns"), then a blank line and any details.

For details, most projects follow either the **Google style** or the **NumPy style**. Both list
the arguments, the return value, the exceptions and examples, which together state the function's
contract from lesson 1:

```python run
import inspect

def median(values):
    """Return the median of a non-empty sequence of numbers.

    For an even number of values, return the mean of the two middle values.
    The input is not modified.

    Args:
        values: A non-empty sequence of numbers (ints or floats).

    Returns:
        The median, as a float if the two middle values are averaged,
        otherwise as the middle element itself.

    Raises:
        ValueError: If ``values`` is empty.

    Examples:
        >>> median([3, 1, 2])
        2
        >>> median([4, 1, 3, 2])
        2.5
    """
    if not values:
        raise ValueError("median() of an empty sequence")
    s = sorted(values)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2

print(inspect.getdoc(median).splitlines()[0])      # the summary line
print(median.__doc__ is not None, "- the docstring is stored on the function object")
```

Type hints (prog-210, lesson 7) and docstrings complement each other: hints state the types
precisely and are checked by tools; the docstring says what the values *mean* and what the
function *promises*. If a parameter's type is in the hint, the docstring need not repeat it.

### Examples that are tests: doctest

Examples are the most useful part of most documentation, and the part most likely to go out of
date. Python's standard **doctest** module solves this: it finds every `>>>` line in a docstring,
runs it, and compares the output with the text that follows. Documentation examples become tests,
so they cannot silently drift from the code.

```python run
import doctest

def percent_change(old, new):
    """Return the percentage change from old to new, rounded to 1 decimal place.

    >>> percent_change(50, 60)
    20.0
    >>> percent_change(80, 60)
    -25.0
    >>> percent_change(0, 5)
    Traceback (most recent call last):
        ...
    ValueError: old value must be non-zero
    """
    if old == 0:
        raise ValueError("old value must be non-zero")
    return round((new - old) / old * 100, 1)

def word_count(text):
    """Return the number of words in text.

    >>> word_count("software construction")
    2
    >>> word_count("  spaced   out  ")
    2
    >>> word_count("")
    1
    """
    return len(text.split())

for func in (percent_change, word_count):
    doctest.run_docstring_examples(func, {func.__name__: func}, name=func.__name__)
print("(no output above a function means all its examples passed)")
```

`percent_change` passes, including its documented exception. `word_count`'s last example claims
that the empty string has one word, and doctest reports the mismatch: here the *documentation*
was wrong, but either way the two now disagree and someone must decide which is right. On your
own machine, `python -m doctest -v module.py` runs all the examples in a file, and
`python -m pytest --doctest-modules` runs them along with your other tests.

:::example Document a mystery function
**Problem.** Here is the `adjust` function from the start of the lesson, now understood after the
two hours of reading. Write its documentation so that the next reader needs two minutes, not two
hours.

```python
def adjust(values, mode=2, k=None):
    if mode == 1:
        return [v * k for v in values]
    if mode == 2:
        k = k if k is not None else max(values)
        return [v / k for v in values]
    if mode == 3:
        lo, hi = min(values), max(values)
        return [(v - lo) / (hi - lo) for v in values]
    raise ValueError(mode)
```

**Plan.** The function is really three functions behind a flag argument (control coupling, lesson
6). The best documentation is a better design: three functions with names. Each then gets a short
docstring stating its contract, with examples that doctest checks. The old name stays as a
deprecated wrapper (lesson 5) so no caller breaks.

**Solution.**

1. Name each mode by what it does: scale by a factor, divide by a reference value, rescale to the
   range 0 to 1 (often called min-max normalisation).
2. Write each docstring: a summary line, the contract (including the failure modes found while
   reading: `k = 0` and all-equal values), and examples.
3. Run doctest on all three.

```python run
import doctest

def scale(values, factor):
    """Return each value multiplied by factor.

    >>> scale([1, 2, 3], 10)
    [10, 20, 30]
    """
    return [v * factor for v in values]

def divide_by_reference(values, reference=None):
    """Return each value divided by reference (default: the largest value).

    With the default, the largest value maps to 1.0. Raises ZeroDivisionError
    if the reference is 0.

    >>> divide_by_reference([2, 4, 8])
    [0.25, 0.5, 1.0]
    >>> divide_by_reference([2, 4], reference=4)
    [0.5, 1.0]
    """
    if reference is None:
        reference = max(values)
    return [v / reference for v in values]

def min_max_normalise(values):
    """Rescale values linearly so that the smallest becomes 0.0 and the largest 1.0.

    Raises ZeroDivisionError if all values are equal (the range is zero).

    >>> min_max_normalise([10, 15, 20])
    [0.0, 0.5, 1.0]
    """
    lo, hi = min(values), max(values)
    return [(v - lo) / (hi - lo) for v in values]

for f in (scale, divide_by_reference, min_max_normalise):
    doctest.run_docstring_examples(f, {f.__name__: f}, name=f.__name__)
print("all examples checked")
```

**Check.** Every example passes, so the documentation is true today and will stay checked. Writing
it also surfaced two undocumented failure modes (a zero reference and a zero range) that callers
need to know about; documenting a function carefully is one of the best ways to find its edge
cases. And mode 3 now has a name, `min_max_normalise`, which makes it easy to search for callers
and decide whether it is really unused.
:::

## Decisions and history: ADRs and changelogs

Two more kinds of document record knowledge that no single function owns.

An **architecture decision record** (ADR), a format proposed by Michael Nygard, is a short file
written when the team makes a significant design decision: the *context* (what forces were at
play), the *decision*, and its *consequences* (what becomes easier and what harder). ADRs are
numbered, kept in the repository (`docs/adr/0007-store-money-in-cents.md`), and never edited once
accepted; a later decision that changes course gets a new record that *supersedes* the old one.
Six months later, "why on earth do we do it this way?" has an answer, and so does "can we change
it?".

```text
# 7. Store money as integer cents

Status: accepted (2026-03-02)

Context: Totals computed with floats differed from the bank's by 0.01
on about 1 in 500 invoices (see issue 88).

Decision: Store every amount as an integer number of cents, in the Money
type. Convert to text only for display.

Consequences: Arithmetic is exact. Currencies without cents need a
per-currency scale factor. All code that touched amounts must go through
Money (done in pull request 91).
```

A **changelog** tells *users* what changed between versions, in their terms: "Added", "Changed",
"Deprecated", "Removed", "Fixed" (the headings recommended by the Keep a Changelog convention).
It pairs naturally with **semantic versioning**: a version `MAJOR.MINOR.PATCH` where you increase
MAJOR for changes that break existing users, MINOR for new features that do not, and PATCH for
bug fixes. A user who sees 2.4.1 become 2.5.0 knows they can upgrade safely; 3.0.0 tells them to
read the changelog first. The commit history (se-170) is for developers; the changelog is for
users.

## Code review

**Code review** means that before a change is merged, at least one other person reads it and
either approves it or asks for changes. On GitHub this happens on a pull request (se-170, lesson
4). Review catches defects, but that is not its only purpose, and often not its main one:

* **Knowledge sharing**: at least two people now understand every part of the code, and newer
  team members learn the codebase and its conventions by reading and being read.
* **Design and readability**: a reviewer is the first *other* reader. If they cannot follow it,
  nor will the next person.
* **Consistency**: one style, one way of doing things, across the codebase.

Google's published guide for its reviewers states the standard as: approve a change once it
*definitely improves the overall health of the code*, even if it is not perfect. Review is not a
search for the change the reviewer would have written.

### What to look for

Read in order of importance, and do not spend your attention on what a tool can check:

1. **Design**: does this change belong here? Does it fit the architecture, or leak a secret
   (lesson 6)? Is it more complex than the problem needs?
2. **Correctness**: does it do what the description says? Edge cases: empty inputs, boundaries,
   errors, concurrency. Are the tests checking the right things, and could they fail (lesson 2)?
3. **Readability**: names, function size, comments where the reason is not obvious, docstrings on
   new public functions.
4. **Safety**: input from users validated? Secrets kept out of the code and the logs? Anything
   that deletes or overwrites data guarded?
5. **Style details**: only what automated tools do not already enforce.

Review works best on **small changes**. A widely cited study of code review at Cisco (by SmartBear
Software, reported in *Best Kept Secrets of Peer Code Review*) found that reviewers' defect-finding
rate dropped sharply once a review went beyond roughly 200 to 400 lines, or about an hour. A
3,000-line pull request gets a skim and an "LGTM" ("looks good to me"); split it.

### Writing review comments

A review comment is a message to a colleague about their work, so it should be **specific**,
**explain why**, and be **kind**. Comment on the code, not the person. Make clear how important
each point is, so the author knows what must change before merging and what is optional:

| Instead of | Write |
|---|---|
| "This is wrong." | "`page * per_page` skips the first page, since pages count from 1. Should this be `(page - 1) * per_page`? A test for page 1 would catch it." |
| "Bad name." | "nit: `d` could be `days_overdue`; it took me a moment to see what it held." |
| "Why didn't you use a dict?" | "question: would a dict from kind to rate let us drop the `elif` chain? Happy either way if there's a reason not to." |
| "LGTM" on a change you did not understand | "I don't follow how the retry loop ends if the server never answers. Could you add a comment or a test for that case?" |

Prefixes such as **nit:** (minor, optional), **question:** and **blocking:** (a convention
sometimes called *conventional comments*) make the weight of each comment explicit. Praise good
work too: "nice, this test makes the boundary really clear" teaches as much as criticism.

**As the author**, you make review easy: keep changes small and focused on one thing; write a
description saying *what* changed, *why*, and *how you tested it*; review your own diff before
asking anyone else (you will find the stray `print` and the forgotten `breakpoint()`); and treat
comments as questions about the code, not about you. If a reviewer misunderstood something, the
code or its comments probably need to be clearer.

:::example Review a pull request
**Problem.** A colleague's pull request adds pagination to a web page. Review this function.

```python
def paginate(items, page, per_page=10, seen=[]):
    """Return the items on page `page` (pages count from 1)."""
    seen.append(page)
    start = page * per_page
    end = start + per_page
    if page < 0:
        raise IndexError("bad page")
    return items[start:end]
```

**Plan.** Read for correctness first, using the docstring as the spec, then check each boundary
(page 1, the last page, page 0, a bad `per_page`), then design and readability. Run the cases
rather than guessing.

**Solution.**

```python run
def paginate(items, page, per_page=10, seen=[]):
    """Return the items on page `page` (pages count from 1)."""
    seen.append(page)
    start = page * per_page
    end = start + per_page
    if page < 0:
        raise IndexError("bad page")
    return items[start:end]

items = list(range(1, 26))                 # 25 items: pages of 10, 10 and 5
print("page 1:", paginate(items, 1))       # should be 1..10
print("page 3:", paginate(items, 3))       # should be 21..25
print("page 0:", paginate(items, 0))       # should be rejected
print("state kept between calls:", paginate.__defaults__[1])
```

The review comments, most important first:

1. **blocking:** Page 1 returns items 11 to 20, and page 3 returns nothing; pages are counted from
   0 in the code but from 1 in the docstring. `start` should be `(page - 1) * per_page`. Please
   add tests for the first and last pages.
2. **blocking:** Page 0 is silently accepted (it returns the real first page), and the check for
   `page < 0` happens after the arithmetic. Validate first, and raise `ValueError` for `page < 1`
   or `per_page < 1`: it is a bad argument, not a missing index.
3. **blocking:** `seen=[]` is a mutable default argument: one list is shared by every call, so it
   grows forever, as the last line shows. It is also never read. Remove it.
4. **nit:** the docstring could say what happens past the last page (an empty list, which seems
   right) and document the `ValueError`.

**Check.** Every comment says what is wrong, why it matters, and what would fix it; the blocking
ones are marked, and the evidence is a run, not an opinion. The fixed version is one of this
lesson's exercises.
:::

## Automating the routine parts

Humans are slow and inconsistent at checking formatting, unused imports or a missing docstring;
machines are fast and tireless. Automate everything that can be automated, so review time goes on
design and correctness:

| Tool kind | Examples (Python) | What it settles |
|---|---|---|
| **formatter** | Black, Ruff's formatter | layout, quotes, line length: no more style arguments in review |
| **linter** | Ruff, Flake8, Pylint | unused names, likely bugs (`== None`, bare `except:`), complexity limits, naming rules |
| **type checker** | mypy, Pyright | type errors (prog-210, lesson 7) |
| **tests and coverage** | pytest, coverage.py | behaviour (lessons 2 and 3) |
| **hooks and CI** | pre-commit, GitHub Actions | runs all of the above on every commit and pull request |

Linters work by parsing code into an **abstract syntax tree** (AST) and walking it, looking for
patterns. Python's standard `ast` module gives you the same tree, so a project-specific rule
("every public function has a docstring", "no function over 40 lines") is a few lines of code:

```python run
import ast

SOURCE = '''
def load(path):
    """Read the bookings file."""
    with open(path) as f:
        return f.read()

def save(path, data, mode, encoding, backup, verbose):
    try:
        write(path, data)
    except:
        pass

def _helper(x):
    return x * 2

class Report:
    def render(self):
        return "..."
'''

def lint(source, max_params=4):
    problems = []
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            if not node.name.startswith("_") and ast.get_docstring(node) is None:
                problems.append((node.lineno, f"{node.name}: public, but no docstring"))
        if isinstance(node, ast.FunctionDef) and len(node.args.args) > max_params:
            problems.append((node.lineno, f"{node.name}: {len(node.args.args)} parameters (max {max_params})"))
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            problems.append((node.lineno, "bare 'except:' also catches KeyboardInterrupt and hides bugs"))
    return sorted(problems)

for line, message in lint(SOURCE):
    print(f"line {line}: {message}")
```

`ast.walk` visits every node of the tree; each kind of node (`FunctionDef`, `ExceptHandler` and so
on) carries its parts as attributes, including its line number. Ruff and Pylint contain hundreds
of rules built exactly like these. Run them with **pre-commit** so that they check every commit
before it is made, and in **continuous integration** so that a pull request shows a red cross until
they pass; se-370 sets this up properly.

:::warning Common mistakes
1. **Comments that repeat the code** ("increment i"), or that have gone stale. Delete the first
   kind; fix the second in the same commit as the code change.
2. **Docstrings that describe the implementation** ("loops over the list and keeps a running
   total") instead of the contract (what goes in, what comes out, what is raised).
3. **Examples nobody runs.** An untested example in a README or docstring is wrong within a year.
   Use doctest, or copy examples from real tests.
4. **Huge pull requests.** Reviewers cannot review 3,000 lines; they approve them. Split changes
   into small, self-contained steps.
5. **Reviewing style by hand.** Let a formatter and linter decide; spend human attention on design
   and correctness.
6. **Vague or personal review comments** ("this is bad", "why would you do this?"). Be specific,
   give the reason, suggest a fix, and mark how important it is.
7. **Rubber-stamping.** "LGTM" on code you did not understand makes you a co-author of its bugs.
   Ask the question; it usually improves the code.
:::

:::quiz Quick check
- q: "Which comment adds the most value?"
  options: ["`total += price  # add price to total`", "`# Round before sending: the payment API rejects more than 2 decimal places.`", "`# loop over orders`", "`# TODO: fix`"]
  answer: B
  solution: |
    1. A good comment records what the code cannot say, usually *why*.
    2. B explains a non-obvious reason rooted outside the code (a rule of the payment service): **B**.
    3. A and C repeat what the code already says. D gives no owner, reason or reference, so nobody can act on it.
- q: "A docstring contains `>>> slugify('Hello World')` followed by `'hello-world'`. What does doctest do with it?"
  options: ["Shows it as formatted documentation only", "Runs `slugify('Hello World')` and checks that the output matches `'hello-world'`", "Checks the type hints of `slugify`", "Rewrites the example to match the current output"]
  answer: B
  solution: |
    1. doctest finds lines starting with `>>>`, runs them, and compares what they print or return with the text that follows: **B**.
    2. A is what a documentation viewer does; doctest *executes*. C is a type checker's job. D would defeat the purpose: a mismatch is reported so that a person decides whether the code or the documentation is wrong.
- q: "A library's version goes from 2.4.1 to 3.0.0 under semantic versioning. What does that signal?"
  options: ["Only bug fixes", "New features, all backward compatible", "At least one change that can break existing users", "Nothing: version numbers are arbitrary"]
  answer: C
  solution: |
    1. In `MAJOR.MINOR.PATCH`, the MAJOR number increases for incompatible changes: **C**.
    2. A would increase only PATCH (2.4.2); B only MINOR (2.5.0). D ignores the convention, whose whole point is that the number carries meaning.
- q: "Which are good practices for the author of a pull request? Select all that apply."
  type: multi
  options: ["Keep the change small and about one thing", "Describe what changed, why, and how it was tested", "Review your own diff before requesting review", "Combine a large refactoring and a new feature to save reviewers time"]
  answer: [A, B, C]
  solution: |
    1. A: small, focused changes get careful reviews.
    2. B: the description gives the reviewer the context the diff cannot.
    3. C: self-review catches the obvious problems (stray prints, debug code) before anyone else spends time on them.
    4. D mixes two hats (lesson 5) and makes the change bigger and harder to review; it costs reviewers time.
    5. So **A, B and C**.
:::

## Exercises

:::exercise [easy] Documentation that tests itself
Write `slugify(title)`, which turns a title into a URL-friendly "slug": lower case, every run of
characters that are not letters or digits replaced by a single hyphen, and no hyphens at the start
or end. Give it a docstring with a summary line and **at least three doctest examples**, all of
which must pass. (The tests run your examples with doctest.)

```python starter
import re

def slugify(title):
    """Write the docstring here, with >>> examples."""
    # your code here
    pass
```

```python tests
import doctest
assert slugify("Hello, World!") == "hello-world"
assert slugify("  Software   Construction 270 ") == "software-construction-270"
assert slugify("---") == ""
finder = doctest.DocTestFinder()
tests = finder.find(slugify, "slugify", globs={"slugify": slugify})
examples = sum(len(t.examples) for t in tests)
assert examples >= 3, f"write at least 3 doctest examples, found {examples}"
runner = doctest.DocTestRunner()
for t in tests:
    runner.run(t)
assert runner.failures == 0, "every doctest example must pass"
summary = slugify.__doc__.strip().splitlines()[0]
assert summary.endswith("."), "start with a one-line summary sentence"
```

:::solution
```python
import re

def slugify(title):
    """Return a URL-friendly version of title.

    Letters are lower-cased, each run of other characters becomes one
    hyphen, and hyphens at either end are removed.

    >>> slugify("Hello, World!")
    'hello-world'
    >>> slugify("  Software   Construction 270 ")
    'software-construction-270'
    >>> slugify("C++ & Python")
    'c-python'
    >>> slugify("---")
    ''
    """
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
```
The regular expression `[^a-z0-9]+` matches a run of one or more characters that are not
lower-case letters or digits, and `re.sub` replaces each run with one hyphen. The examples document
the interesting cases (punctuation, repeated spaces, symbols, nothing left at all), and because
doctest runs them they will fail loudly if the function ever changes behaviour.
:::
:::

:::exercise [easy] Find missing docstrings
Write `missing_docstrings(source)` that parses Python source code with `ast` and returns a sorted
list of the names of **public** functions and classes (names not starting with `_`) that have no
docstring, at any level of nesting (methods included).

```python starter
import ast

def missing_docstrings(source):
    # your code here
    pass
```

```python tests
src = '''
def documented():
    """I have one."""

def undocumented():
    return 1

def _private():
    pass

class Account:
    """A bank account."""
    def deposit(self, amount):
        pass
    def _check(self):
        pass

class Empty:
    pass
'''
assert missing_docstrings(src) == ["Empty", "deposit", "undocumented"], missing_docstrings(src)
assert missing_docstrings("x = 1") == []
assert missing_docstrings("async def fetch():\n    pass\n") == ["fetch"], "async functions count too"
```

:::hint
`ast.walk(ast.parse(source))` visits every node. Check `isinstance(node, (ast.FunctionDef,
ast.AsyncFunctionDef, ast.ClassDef))`, and use `ast.get_docstring(node)`, which returns `None` when
there is no docstring.
:::

:::solution
```python
import ast

def missing_docstrings(source):
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    names = [node.name for node in ast.walk(ast.parse(source))
             if isinstance(node, kinds)
             and not node.name.startswith("_")
             and ast.get_docstring(node) is None]
    return sorted(names)
```
`ast.walk` visits nested nodes too, so methods inside classes are found without any extra work.
`ast.get_docstring` knows the rule for what counts as a docstring (a string literal as the first
statement of the body). This is the core of linter rules such as pydocstyle's "missing docstring in
public function".
:::
:::

:::exercise [medium] Measure cyclomatic complexity
Thomas McCabe's **cyclomatic complexity** counts the independent paths through a function: 1, plus
1 for each decision point. Write `complexity(source)` for source containing one function, counting
1 for each `if` (including `elif`, which the AST stores as a nested `if`), `for`, `while`,
`except` handler, conditional expression (`a if c else b`) and `if` clause inside a comprehension,
plus (number of operands minus 1) for each `and`/`or` expression.

```python starter
import ast

def complexity(source):
    # your code here
    pass
```

```python tests
assert complexity("def f(x):\n    return x\n") == 1
assert complexity("def f(x):\n    if x:\n        return 1\n    return 2\n") == 2
src = '''
def grade(m):
    if m >= 70:
        return "A"
    elif m >= 60:
        return "B"
    elif m >= 50 and m <= 59 or m == -1:
        return "C"
    return "F"
'''
assert complexity(src) == 6, complexity(src)
src2 = '''
def g(xs):
    total = 0
    for x in xs:
        try:
            total += 1 / x if x else 0
        except ZeroDivisionError:
            pass
    while total > 10:
        total -= 1
    return [y for y in xs if y > 0]
'''
assert complexity(src2) == 6, complexity(src2)
```

:::hint
Walk the tree and add 1 for nodes of type `ast.If`, `ast.For`, `ast.While`, `ast.ExceptHandler`
and `ast.IfExp`. For `ast.BoolOp` add `len(node.values) - 1`. Comprehension conditions live in
`ast.comprehension` nodes, in the list `node.ifs`: add its length. In the grade example,
`a and b or c` is an `or` whose first operand is an `and`: two `BoolOp` nodes, each adding 1.
:::

:::solution
```python
import ast

def complexity(source):
    score = 1
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp)):
            score += 1
        elif isinstance(node, ast.BoolOp):
            score += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            score += len(node.ifs)
    return score
```
For `grade`: three `if`/`elif` tests (3), one `and` and one `or` (2), plus the base 1 gives 6. For
`g`: `for`, `while`, `except`, the conditional expression and the comprehension's `if` give 5, plus
1. Linters such as Ruff and Flake8 (through its mccabe plugin) report functions above a threshold,
commonly 10. A high number does not prove code is bad, but it is a good prompt to look for
extractions and guard clauses (lesson 5), and it is the minimum number of tests needed to run every
path once.
:::
:::

:::exercise [medium] Semantic versioning
Write `next_version(version, changes)`. `version` is a string `"MAJOR.MINOR.PATCH"`; `changes` is a
list of strings, each `"breaking"`, `"feature"` or `"fix"`. Return the new version: any breaking
change increases MAJOR and resets the others to 0; otherwise any feature increases MINOR and resets
PATCH; otherwise any fix increases PATCH. With no changes, return the version unchanged. Raise
`ValueError` for an unknown kind of change.

```python starter
def next_version(version, changes):
    # your code here
    pass
```

```python tests
assert next_version("2.4.1", ["fix"]) == "2.4.2"
assert next_version("2.4.1", ["fix", "feature"]) == "2.5.0"
assert next_version("2.4.1", ["feature", "breaking", "fix"]) == "3.0.0"
assert next_version("0.9.9", ["feature"]) == "0.10.0", "numbers are compared as numbers, not text"
assert next_version("1.0.0", []) == "1.0.0"
try:
    next_version("1.0.0", ["refactor"])
except ValueError:
    pass
else:
    raise AssertionError("unknown change kinds should raise ValueError")
```

:::solution
```python
def next_version(version, changes):
    kinds = {"breaking", "feature", "fix"}
    unknown = set(changes) - kinds
    if unknown:
        raise ValueError(f"unknown change kind(s): {sorted(unknown)}")
    major, minor, patch = (int(part) for part in version.split("."))
    if "breaking" in changes:
        return f"{major + 1}.0.0"
    if "feature" in changes:
        return f"{major}.{minor + 1}.0"
    if "fix" in changes:
        return f"{major}.{minor}.{patch + 1}"
    return version
```
The most significant change decides the bump, so the checks go from the biggest to the smallest.
Parsing the parts with `int` makes 9 + 1 give 10 rather than a string mistake. Validating first
means a typo such as `"feture"` is an error instead of a release with the wrong number: a version
number is a promise to users about compatibility. (A refactoring, by definition, needs no release
note.)
:::
:::

:::exercise [hard] Act on the review
Write `paginate_fixed(items, page, per_page=10)`, the version of the reviewed `paginate` that
addresses every comment from the worked example: pages count from 1; `page < 1` or `per_page < 1`
raises `ValueError` before anything else happens; a page past the end returns an empty list; there
is no mutable default argument. Give it a docstring stating this contract.

```python starter
def paginate_fixed(items, page, per_page=10):
    # your code here
    pass
```

```python tests
import inspect
items = list(range(1, 26))
assert paginate_fixed(items, 1) == list(range(1, 11))
assert paginate_fixed(items, 2) == list(range(11, 21))
assert paginate_fixed(items, 3) == [21, 22, 23, 24, 25]
assert paginate_fixed(items, 4) == []
assert paginate_fixed(items, 2, per_page=7) == list(range(8, 15))
assert paginate_fixed([], 1) == []
for bad in [(items, 0), (items, -1), (items, 1, 0)]:
    try:
        paginate_fixed(*bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"paginate_fixed{bad[1:]} should raise ValueError")
params = inspect.signature(paginate_fixed).parameters
assert list(params) == ["items", "page", "per_page"], "no extra (mutable) parameters"
assert paginate_fixed.__doc__ and "ValueError" in paginate_fixed.__doc__, "document the ValueError"
```

:::solution
```python
def paginate_fixed(items, page, per_page=10):
    """Return the items on one page of a paginated list.

    Pages are numbered from 1. A page past the end is empty.

    Args:
        items: The full sequence to paginate.
        page: The page number, starting at 1.
        per_page: How many items each page holds (at least 1).

    Raises:
        ValueError: If page or per_page is less than 1.
    """
    if page < 1:
        raise ValueError(f"page must be at least 1, got {page}")
    if per_page < 1:
        raise ValueError(f"per_page must be at least 1, got {per_page}")
    start = (page - 1) * per_page
    return items[start:start + per_page]
```
Validation comes first, so a bad argument can never reach the arithmetic. `(page - 1) * per_page`
converts the 1-based page number to a 0-based index, which is where the original's off-by-one came
from. Slicing past the end of a list returns an empty list instead of raising, which gives the
"past the end is empty" behaviour for free. The useless shared `seen` list is gone. Each line of
the fix answers one review comment, and the tests cover each boundary the review named.
:::
:::

:::exercise [hard] A miniature doctest
Write `check_examples(func)` without using the `doctest` module. Read `func.__doc__`, find every
line whose stripped text starts with `>>> `, evaluate the expression after it with `eval`, using a
namespace `{func.__name__: func}`, and compare `repr(result)` with the stripped text of the next
line. Return a list of `(expression, expected, got)` tuples for the examples that do not match
(an empty list if all pass). If evaluating raises an exception, `got` is the exception's class name.

```python starter
def check_examples(func):
    # your code here
    pass
```

```python tests
def double(x):
    """Return twice x.

    >>> double(2)
    4
    >>> double('ab')
    'abab'
    >>> double(0.5)
    2.0
    >>> double(None)
    None
    """
    return 2 * x

assert check_examples(double) == [("double(0.5)", "2.0", "1.0"), ("double(None)", "None", "TypeError")], check_examples(double)

def no_examples():
    """Nothing to check here."""
assert check_examples(no_examples) == []

def undocumented():
    pass
assert check_examples(undocumented) == []
```

:::hint
`lines = (func.__doc__ or "").splitlines()` gives the lines; loop with an index so you can look at
`lines[i + 1]`. The expression is `stripped[4:]`. Compare `repr(result)` with the expected text:
that is why `'abab'` is written with quotes in the docstring, exactly as the interactive prompt shows
it.
:::

:::solution
```python
def check_examples(func):
    lines = (func.__doc__ or "").splitlines()
    namespace = {func.__name__: func}
    failures = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith(">>> "):
            continue
        expression = stripped[4:]
        expected = lines[i + 1].strip() if i + 1 < len(lines) else ""
        try:
            got = repr(eval(expression, namespace))
        except Exception as e:
            got = type(e).__name__
        if got != expected:
            failures.append((expression, expected, got))
    return failures
```
This is the core of doctest in about fifteen lines: find the prompts, run each one, and compare the
**printed form** (`repr`) with the documented text. The real doctest adds statements as well as
expressions, multi-line output, `print` output, expected tracebacks, and options for output that
varies (such as memory addresses). Notice that comparing text is both its strength (the examples
read exactly like an interactive session) and its weakness: `2.0` and `2.00` are equal numbers but
different text.
:::
:::

:::summary
- Code records what a program does; documentation records what code cannot: **intent**, **contracts**, **reasons** and **warnings**. Writing the interface comment first is a cheap design check.
- Comments should say **why**, not what, and be updated with the code. Docstrings (PEP 257; Google or NumPy style) state the contract: summary, arguments, return value, exceptions, examples.
- **doctest** runs the `>>>` examples in docstrings, so documentation examples are tests and cannot drift silently.
- Match documents to readers: tutorials, how-to guides, reference and explanation (Diátaxis); a README for newcomers; **architecture decision records** for the reasons behind design choices; a **changelog** with **semantic versioning** for users.
- **Code review** shares knowledge and improves design as well as finding defects. Review small changes; look at design and correctness first; write specific, kind comments that explain why and mark their weight.
- Automate the routine: formatters, linters, type checkers and tests in pre-commit hooks and CI. Linters walk the **abstract syntax tree**, which Python's `ast` module lets you do too.
:::
