---
title: "Working in open source"
minutes: 85
objectives:
  - "Explain what makes software open source, the main licence families and how projects are governed"
  - "Find your way around an unfamiliar project and choose a good first contribution"
  - "Prepare a contribution that maintainers can merge: a clear issue, a minimal reproducible example, focused commits, a tested patch and a good pull request"
  - "Understand the maintainer's side: semantic releases, changelogs, deprecation, security disclosure and supply-chain risk"
---

You are analysing data with a popular library and hit a bug: a function returns the wrong answer
for an empty input. You find the cause in ten minutes; the fix is two lines. Now what? You could
patch your own copy and move on, and carry that patch forever, re-applying it after every upgrade.
Or you could get the fix into the project itself, maintained by people you have never met, on
another continent, who receive hundreds of issues a month. Done well, your two lines help every
user of the library, you learn more about professional software practice than from most courses,
and you leave a public record of your work. Done badly, your pull request sits unanswered for a
year. This lesson is about doing it well, and about the other side: what it takes to maintain a
project that strangers depend on. It brings together everything in this module and in se-270:
tests, review, CI, versioning and communication.

## What open source is

**Open source** software is software whose source code is published under a licence that lets
anyone use, study, change and redistribute it. The licence is what matters: code that is merely
visible on the web, with no licence, is *not* open source, because by default copyright law
reserves all those rights to the author. Richard Stallman's **free software** movement described
the same freedoms in the 1980s (the "four freedoms": to run, study, modify and share); the term
"open source" was coined in 1998 with a more business-friendly emphasis. Today almost every
software system, commercial or not, is built mostly from open-source components.

Licences fall into two broad families:

| Family | Idea | Common licences |
|---|---|---|
| **permissive** | do almost anything, including closing your own changes; keep the copyright notice | MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0 (adds an explicit patent grant) |
| **weak copyleft** | changes to *these files* or *this library* must stay open; the program using it need not | MPL-2.0 (per file), LGPL (per library) |
| **strong copyleft** | if you distribute a work based on it, the whole work must be released under the same licence | GPL-2.0, GPL-3.0; AGPL-3.0 also covers use over a network |

Licences are identified by standard short names from the **SPDX** licence list (`MIT`,
`Apache-2.0`, `GPL-3.0-only`), and a package's licence is written as an **SPDX expression**:
`MIT OR Apache-2.0` means you may choose either (common in the Rust ecosystem), and
`Apache-2.0 AND BSD-3-Clause` means both apply (different parts). Organisations check their
dependencies' licences automatically against a policy. The core of such a check is small:

```python run
ALLOWED = {"MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "MPL-2.0"}

def acceptable(expression):
    """Simplified: OR-alternatives of AND-groups, no parentheses."""
    for alternative in expression.split(" OR "):
        licences = [part.strip() for part in alternative.split(" AND ")]
        if all(l in ALLOWED for l in licences):
            return True, licences
    return False, None

deps = {"numpy": "BSD-3-Clause", "serde": "MIT OR Apache-2.0", "readline-ish": "GPL-3.0-only",
        "mixed": "Apache-2.0 AND BSD-3-Clause", "dual": "GPL-2.0-only OR MIT"}
for pkg, expr in deps.items():
    ok, choice = acceptable(expr)
    print(f"{pkg:13} {expr:30} -> {'ok, use ' + ' + '.join(choice) if ok else 'NEEDS REVIEW'}")
```

This is engineering, not legal advice: real policies depend on how the code is distributed (a
web service, a shipped app, internal use), and lawyers decide the hard cases. The practical rules
for a contributor are simpler: **read the project's licence before contributing**, because your
contribution will be released under it, and never paste code from somewhere else into a project
unless its licence allows that.

**Governance** is how a project makes decisions. Small projects are usually run by their creator,
sometimes called a "benevolent dictator for life" (Python was run this way by Guido van Rossum
until 2018; it now has an elected steering council). Larger projects have a group of
**maintainers** or a core team with commit rights, written decision processes (Python's PEPs,
Rust's RFCs), and often a non-profit foundation that holds trademarks and funds. People move
through roles: **users** report problems, **contributors** send changes, and contributors who are
trusted over time become **maintainers**, who review, merge, release and set direction.

## Finding your way into a project

Before writing any code, read the files that tell you how the project wants to be approached.
Most mature projects have:

| File | What it tells you |
|---|---|
| `README` | what the project is, how to install and use it |
| `CONTRIBUTING` | how to set up a development environment, run tests, style rules, how to submit changes |
| `CODE_OF_CONDUCT` | the expected behaviour, and how to report problems |
| `LICENSE` | the licence your contribution will carry |
| `SECURITY` | how to report a vulnerability privately |
| `CHANGELOG` | what changed in each release |
| `.github/` or `.gitlab/` templates | what an issue or pull request must contain |

Then look at the **issue tracker**. Many projects label issues for newcomers (`good first issue`,
`help wanted`, `easy`); these are usually small, well understood, and the maintainers have
promised to help. Read the recent pull requests too: how big are accepted ones, how long do
reviews take, what do reviewers ask for? That tells you more about the project's real norms than
any document.

To understand the code itself, use the techniques of se-270, lesson 4 and lesson 7: run the
tests first (if you cannot run them, nothing else matters yet), find the code for your issue by
searching for an error message or a function name, read the tests for that code, and read the
history: `git log -p path/to/file` and `git blame` show who changed each line, when and why.

The history also shows who knows which code, which matters for asking good questions and for the
project's health. The **bus factor** (or truck factor) of a project is the smallest number of
people who would have to disappear before the project stalls because nobody left understands most
of its code. Many important projects have a bus factor of one or two, a risk that research on
mining software repositories has measured across thousands of projects.

```python run
commits = [  # (author, files touched), a tiny synthetic history
    ("amira", ["core.py", "io.py"]), ("amira", ["core.py"]), ("ben", ["io.py", "cli.py"]),
    ("amira", ["stats.py"]), ("chen", ["docs.md"]), ("amira", ["plot.py", "core.py"]),
    ("ben", ["cli.py"]), ("amira", ["io.py", "stats.py"]), ("dana", ["plot.py"]),
]
knows = {}
for author, files in commits:
    knows.setdefault(author, set()).update(files)
all_files = set().union(*knows.values())

def bus_factor(knows, all_files):
    remaining, removed = dict(knows), []
    while True:
        covered = set().union(*remaining.values()) if remaining else set()
        if len(covered) <= len(all_files) / 2:          # most files now have nobody who knows them
            return len(removed), removed
        top = max(sorted(remaining), key=lambda a: len(remaining[a]))
        removed.append(top)
        del remaining[top]

for a in sorted(knows, key=lambda a: -len(knows[a])):
    print(f"{a:6} touched {sorted(knows[a])}")
print("bus factor:", bus_factor(knows, all_files))
```

Losing `amira` alone already leaves `core.py` and `stats.py` with nobody who has touched them;
losing `ben` as well leaves only two of the six files known to anyone, so the bus factor is 2.
(Real truck-factor algorithms weight files by authorship
share rather than "touched once", but the idea is the same.) For you as a newcomer, the same data
says whom to ask, and that reviewing and documenting code that only one person understands is
one of the most valuable things you can do.

## The contribution workflow

Most projects that live on a Git hosting service use the **fork and pull request** workflow (some,
such as the Linux kernel, still take patches by e-mail; the principles are the same):

```bash
# once: copy the project to your own account ("fork") in the web interface, then:
git clone <address-of-your-fork> project && cd project
git remote add upstream <address-of-the-original>   # the original repository
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest -q                                   # the tests must pass BEFORE you change anything

# for each contribution:
git switch -c fix-empty-mean upstream/main   # a branch per change, from the latest upstream
# ... edit, add a test, run the tests ...
git commit -s -m "Fix mean() of an empty sequence"   # -s adds a Signed-off-by line (DCO)
git push -u origin fix-empty-mean           # then open a pull request in the web interface

# later, if upstream moved on while you waited:
git fetch upstream && git rebase upstream/main && git push --force-with-lease
```

Some details worth knowing:

* **Never work on your fork's `main`.** Keep it identical to upstream; use one branch per pull
  request, so each can be updated or abandoned independently.
* Many projects require a **Developer Certificate of Origin** (DCO): by adding a
  `Signed-off-by: Your Name <email>` line (`git commit -s`), you certify that you have the right to
  submit the code under the project's licence. Others require you to sign a **Contributor Licence
  Agreement** (CLA) once, before your first merge.
* `--force-with-lease` is the safe way to overwrite your own branch after a rebase: it refuses if
  someone else pushed to it in the meantime.

**Commit messages** are part of the contribution; reviewers read them, and they are what `git log`
and `git blame` show for years. The widely followed conventions (summarised in Tim Pope's well-known
note on commit messages and in many `CONTRIBUTING` files): a subject line of about 50 characters
(72 at most), in the **imperative mood** ("Fix", not "Fixed" or "Fixes"), no full stop at the
end, a blank line, then a body wrapped at 72 characters that explains *what* and *why* (the diff
shows *how*). Many projects also use **Conventional Commits**: a type prefix such as `fix:`,
`feat:`, `docs:` or `refactor:`, an optional scope, and `!` or a `BREAKING CHANGE:` footer for
incompatible changes, which lets tools compute version numbers and changelogs (the last section).
Linters for commit messages run in CI like any other check:

```python run
import re

def lint_commit(message):
    lines = message.splitlines()
    subject = lines[0] if lines else ""
    problems = []
    if len(subject) > 72:
        problems.append(f"subject is {len(subject)} characters (max 72)")
    if subject.endswith("."):
        problems.append("subject ends with a full stop")
    words = re.sub(r"^\w+(\([\w-]+\))?!?:\s*", "", subject).split()
    if words and re.search(r"(ed|es|ing)$", words[0]) and words[0].lower() not in {"embed", "need"}:
        problems.append(f"use the imperative mood: {words[0]!r} -> e.g. 'Fix', 'Add'")
    if len(lines) > 1 and lines[1].strip():
        problems.append("second line must be blank")
    problems += [f"body line {i} longer than 72 characters"
                 for i, l in enumerate(lines[2:], 3) if len(l) > 72]
    return problems

good = "fix(stats): raise ValueError for mean of empty input\n\nPreviously mean([]) raised ZeroDivisionError, which hid the cause.\nMatch statistics.mean and raise a clear ValueError."
bad = "Fixed the bug in mean function that I found yesterday while analysing my data files.\nIt crashed."
for msg in (good, bad):
    print(msg.splitlines()[0][:50], "...")
    print("  ", lint_commit(msg) or "ok")
```

## A pull request that gets merged

Maintainers are volunteers or have many other duties, and review time is the scarcest resource in
any project. Everything you can do to make a review easy raises the chance of a merge. The code
review lesson of se-270 described review from the reviewer's side; from the contributor's side, a
pull request that gets merged usually:

1. **Was discussed first** if it is more than a small fix. Open or comment on an issue: "I would
   like to fix this; my plan is X; does that fit?" A maintainer may tell you it is already being
   fixed, or that they want a different approach, before you spend a week.
2. **Does one thing.** A bug fix, *or* a refactoring, *or* a feature; never "fix + unrelated
   formatting changes across 40 files". Small pull requests are reviewed in minutes; large ones
   wait for a free afternoon that never comes.
3. **Includes a test** that fails without the change and passes with it (a regression test), and
   updates documentation and the changelog if the project keeps one.
4. **Passes CI.** Run the tests, linters and formatter locally first; fix anything red before
   asking for review.
5. **Explains itself.** The description says what problem it solves (link the issue), what it
   changes, how it was tested, and anything the reviewer should look at closely.
6. **Is followed up.** Respond to review comments promptly and politely, push fixes as new
   commits (or as the project prefers), and resolve each comment with a reply. If you disagree,
   explain why once, with evidence; the maintainers own the project and decide.

What reviewers see is the **diff**, usually in **unified diff** format: lines starting with `-`
are removed, `+` added, and a space unchanged context, grouped into **hunks** that begin with
`@@ -old_start,old_count +new_start,new_count @@`. Python's `difflib` produces the same format:

:::example Turn a fix into a reviewable patch
**Problem.** A statistics library's `mean` crashes on an empty list with `ZeroDivisionError`. The
maintainers agreed in the issue that it should raise `ValueError` with a clear message, like the
standard library's `statistics.mean`. Prepare the change: the fix, a regression test, and the
diff and description a reviewer will see.

**Plan.** Reproduce the bug with a test first, so that the test is known to fail for the right
reason. Make the smallest change that passes. Produce the unified diff and write a short
description.

**Solution.**

1. Write the test against the old code and see it fail.
2. Change `mean`; run the test again.
3. Generate the diff and the description.

```python run
import difflib

old_src = '''def mean(xs):
    """Return the arithmetic mean of xs."""
    return sum(xs) / len(xs)
'''
new_src = '''def mean(xs):
    """Return the arithmetic mean of xs.

    Raises ValueError if xs is empty.
    """
    if len(xs) == 0:
        raise ValueError("mean requires at least one data point")
    return sum(xs) / len(xs)
'''

def regression_test(ns):
    try:
        ns["mean"]([])
    except ValueError as e:
        return f"pass ({e})"
    except Exception as e:
        return f"FAIL: raised {type(e).__name__}"
    return "FAIL: no error"

for label, src in [("before", old_src), ("after ", new_src)]:
    ns = {}
    exec(src, ns)
    assert ns["mean"]([1, 2, 3, 6]) == 3, "existing behaviour must not change"
    print(label, "regression test:", regression_test(ns))

print()
print("".join(difflib.unified_diff(old_src.splitlines(keepends=True), new_src.splitlines(keepends=True),
                                   "a/stats/core.py", "b/stats/core.py")))
print("""Fix mean() of an empty sequence (closes #482)

mean([]) raised ZeroDivisionError. As agreed in #482 it now raises
ValueError with a clear message, matching statistics.mean.

Testing: added test_mean_empty_raises (fails before, passes after);
full test suite passes locally. Changelog entry added under "Fixed".""")
```

**Check.** The test fails on the old code for the right reason (it raised `ZeroDivisionError`, not
`ValueError`) and passes on the new code, and the existing behaviour for non-empty input is
unchanged. The diff is one hunk the reviewer can understand in seconds, and the description
answers the three questions every reviewer has: why, what, and how do I know it works.
:::

## Communication: issues, reproducible examples and etiquette

Most open-source work is written communication with strangers, asynchronously, across time zones
and first languages. A few habits make it work.

**Search before you post.** Your question may already have an answer in the documentation, a closed
issue or the discussion forum.

**Write bug reports that can be acted on.** State the version of the project and of the language
and operating system, what you did, what you expected, and what happened instead (the full error
message, as text, not a screenshot). Above all, include a **minimal reproducible example**: the
shortest complete program that shows the problem, with no dependence on your private data. Making
it is delta debugging (se-270, lesson 4) by hand: remove everything that is not needed to trigger
the bug. Often you find the cause, or your own mistake, while doing it.

:::example From a report to a minimal reproducible example
**Problem.** A user reports: "`summarise()` gives wrong averages on my 50,000-row sensor file
(attached privately)". Turn this into something a maintainer can run in one second.

**Plan.** Shrink the input while the bug remains: fewer rows, fewer columns, simpler values. Keep
only what is needed, then state expected versus actual.

**Solution.**

1. Reproduce with a small synthetic dataset of the same shape.
2. Remove rows and columns one at a time while the result stays wrong.
3. Write the example and the expected output.

```python run
def summarise(rows):
    """The (buggy) library function: average 'value' per 'sensor'."""
    totals, counts = {}, {}
    for r in rows:
        if r["value"]:                      # meant to skip missing values (None)...
            totals[r["sensor"]] = totals.get(r["sensor"], 0) + r["value"]
            counts[r["sensor"]] = counts.get(r["sensor"], 0) + 1
    return {s: totals[s] / counts[s] for s in totals}

# The minimal reproducible example, as it would appear in the issue:
rows = [{"sensor": "a", "value": 2.0}, {"sensor": "a", "value": 0.0}]
print("expected {'a': 1.0}")
print("actual  ", summarise(rows))
```

**Check.** Two rows reproduce what 50,000 hid: a reading of exactly `0.0` is treated as missing,
because `if r["value"]` is false for zero as well as for `None`. The issue now needs one line of
explanation, and the maintainer's fix (`if r["value"] is not None`) and regression test follow
directly from the example.
:::

**Be patient and kind.** Maintainers owe you nothing; most work unpaid. Do not "bump" an issue
after a day; after a week or two a polite ping is fine. Thank people. Assume good intent in terse
replies, which are often written on a phone between other tasks. Follow the **code of conduct**:
it protects everyone, including you, and most projects enforce it. If your contribution is
declined, ask what would make it acceptable, or maintain it as a separate package; a "no" to a
change is not a "no" to you.

**Do not overwhelm.** Generated or bulk pull requests (mass typo fixes, unrequested rewrites, code
you do not understand produced by a tool) cost maintainers review time and are increasingly
closed on sight. Contribute what you understand and can stand behind.

## The maintainer's side: releases, security and the supply chain

Seeing the project from the maintainer's chair makes you a better contributor, and one day you
will be in it.

**Releases and versions.** Maintainers publish versions under **semantic versioning** (se-270,
lesson 7) so that users know whether an upgrade can break them. With Conventional Commits, tools
such as semantic-release compute the next version from the commit types since the last release
(`fix` bumps PATCH, `feat` bumps MINOR, a breaking change bumps MAJOR) and generate the changelog:

```python run
import re

log = ["feat(io): read gzip-compressed CSV files", "fix: handle empty input in mean()",
       "docs: explain the tolerance parameter", "refactor!: rename tol to rtol in isclose()",
       "fix(plot): correct axis label units", "chore: update CI image"]
PATTERN = re.compile(r"^(?P<type>\w+)(\((?P<scope>[\w-]+)\))?(?P<bang>!)?: (?P<desc>.+)$")

sections = {"Breaking changes": [], "Features": [], "Fixes": []}
for subject in log:
    m = PATTERN.match(subject)
    if not m:
        continue
    scope = f"**{m['scope']}**: " if m["scope"] else ""
    if m["bang"]:
        sections["Breaking changes"].append(scope + m["desc"])
    if m["type"] == "feat":
        sections["Features"].append(scope + m["desc"])
    elif m["type"] == "fix":
        sections["Fixes"].append(scope + m["desc"])

print("## 3.0.0 (from 2.4.1)")
for title, items in sections.items():
    if items:
        print(f"\n### {title}")
        print("\n".join(f"- {i}" for i in items))
```

**Deprecation.** A maintainer who wants to remove or change an API first **deprecates** it: it
keeps working but emits a warning (Python's `warnings.warn(..., DeprecationWarning)`) naming the
replacement and the version in which it will be removed, and the removal happens in a later MAJOR
release. Contributors who change public behaviour are expected to follow the project's deprecation
policy, which is one reason maintainers ask for discussion before large changes.

**Security disclosure.** Vulnerabilities must **not** be reported in a public issue, where
attackers read them before a fix exists. Use the private channel named in `SECURITY` (an e-mail
address or the hosting service's private advisory feature). Maintainers then fix it, publish a
release and an advisory with a **CVE** identifier (the common catalogue of public
vulnerabilities), and credit the reporter. This is **coordinated disclosure**.

**The software supply chain.** Every dependency is code you run but did not write, and attackers
know it. Three episodes shaped current practice: *Heartbleed* (2014), a memory-safety bug in the
widely used OpenSSL library, maintained at the time by a handful of mostly unpaid people;
*Log4Shell* (2021), a remotely exploitable flaw in a Java logging library present in a vast
number of systems; and the *xz utils backdoor* (2024), in which an attacker spent about two years
earning maintainer trust in a compression library, exploiting an overworked lone maintainer, before
inserting a backdoor that was caught by chance shortly before wide release. The defences connect
the whole module: pinned dependencies and lockfiles with hashes (lesson 4), reproducible builds,
a **software bill of materials** (SBOM: a machine-readable list of every component and version in a
product, in formats such as SPDX or CycloneDX), signed releases (the Sigstore project makes
signing easy), automated checks of project practices (the OpenSSF Scorecard tool), review of every
change, and, not least, funding and help for maintainers. Every reviewed, tested contribution you
make to a project you depend on is also a contribution to its security.

:::warning Common mistakes
1. **Starting with a large, undiscussed change.** Open an issue first; a week of work can be
   declined in one comment because it does not fit the project's plans.
2. **Ignoring `CONTRIBUTING`.** Style, test commands, sign-off and changelog rules are there for a
   reason, and reviewers will ask you to redo work that ignores them.
3. **Mixing changes.** One pull request, one purpose. Reformatting files you did not otherwise
   touch hides the real change.
4. **No test.** A fix without a regression test can silently break again next month.
5. **Unreproducible bug reports.** "It doesn't work" with a screenshot cannot be acted on. Give
   versions, the full error text and a minimal reproducible example.
6. **Public security reports.** Report vulnerabilities privately, through the channel in `SECURITY`.
7. **Working on your fork's `main`, or force-pushing without `--with-lease`.** Use a branch per
   change; never overwrite others' work.
8. **Impatience or entitlement.** Maintainers owe you nothing. Be polite, wait, and ping gently.
9. **Copying code with an incompatible licence**, or no licence, into a project.
:::

:::quiz Quick check
- q: "Code is published on a public hosting site with no licence file. Can you legally reuse and redistribute it in your project?"
  options: ["Yes, public code is open source", "No: without a licence, copyright reserves those rights to the author", "Yes, if you credit the author", "Only for commercial projects"]
  answer: B
  solution: |
    1. Open source requires a licence that grants the rights to use, modify and redistribute.
    2. Without one, the default under copyright law is that the author keeps those rights: **B**.
    3. A confuses visible with licensed. C: crediting does not grant rights. D is invented.
- q: "A dependency is licensed `MIT OR Apache-2.0`. What does that mean?"
  options: ["You must comply with both licences", "You may choose either licence", "Neither licence applies", "It is copyleft"]
  answer: B
  solution: |
    1. In an SPDX expression, `OR` offers a choice and `AND` means both apply.
    2. So you may use it under MIT *or* under Apache-2.0: **B**.
    3. A describes `AND`. C is false. D is false: both are permissive licences.
- q: "Which commit subject follows the usual conventions best?"
  options: ["`Fixed bug.`", "`fix: return nan for mean of empty input`", "`I changed the mean function because it was crashing on empty lists sometimes`", "`misc changes`"]
  answer: B
  solution: |
    1. Conventions: short, imperative mood, no full stop, describes the change (optionally a Conventional Commits type).
    2. B meets all of them: **B**.
    3. A is past tense, ends with a full stop and is vague. C is far too long for a subject and not imperative. D says nothing.
- q: "What should a good pull request for a bug fix include? Select all that apply."
  type: multi
  options: ["A regression test that fails without the fix", "A link to the issue and an explanation of the change", "Reformatting of every file in the package for consistency", "Passing CI checks"]
  answer: [A, B, D]
  solution: |
    1. A proves the fix and prevents the bug returning.
    2. B gives the reviewer the context that the diff alone cannot.
    3. D shows the change does not break anything else and follows the project's checks.
    4. C mixes an unrelated change into the fix and makes it much harder to review.
    5. So **A, B and D**.
- q: "You discover that a library lets any user read other users' files. Where do you report it?"
  options: ["In a public issue, so everyone is warned quickly", "Through the private channel described in the project's SECURITY file", "On social media", "Nowhere; it is not your problem"]
  answer: B
  solution: |
    1. A public report tells attackers about the flaw before a fix exists.
    2. Coordinated disclosure goes through the private channel the project names: **B**.
    3. A and C expose users; D leaves them exposed indefinitely.
:::

## Exercises

:::exercise [easy] Parse a Conventional Commit
Write `parse(subject)` that parses a Conventional Commits subject line of the form
`type(scope)!: description`, where the scope and the `!` are optional and `type` is lower-case
letters. Return a dict with keys `type`, `scope` (or `None`), `breaking` (bool) and `description`,
or `None` if the subject does not match (including an empty description).

```python starter
import re

def parse(subject):
    pass
```

```python tests
assert parse("fix: handle empty input") == {"type": "fix", "scope": None, "breaking": False, "description": "handle empty input"}
assert parse("feat(io): read gzip files") == {"type": "feat", "scope": "io", "breaking": False, "description": "read gzip files"}
assert parse("refactor(api)!: rename tol to rtol")["breaking"] is True
assert parse("feat!: drop Python 3.8")["scope"] is None
assert parse("Fixed the bug") is None
assert parse("fix:") is None and parse("fix: ") is None
assert parse("Feat: capitalised type") is None
```

:::solution
```python
import re

PATTERN = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[\w-]+)\))?(?P<bang>!)?: (?P<desc>\S.*)$")

def parse(subject):
    m = PATTERN.match(subject)
    if not m:
        return None
    return {"type": m["type"], "scope": m["scope"],
            "breaking": m["bang"] is not None, "description": m["desc"]}
```
Named groups make the pattern readable and the result easy to build. `(?:...)?` makes the
parenthesised scope optional without capturing the brackets, and `\S.*` requires the description
to start with a non-space character, so `fix: ` is rejected. Machine-readable commit subjects are
what let tools compute release versions, as the next exercise does.
:::
:::

:::exercise [easy] A commit message checker
Write `check(message)` returning a list of problem strings (empty if fine), checking exactly these
rules: (1) the subject (first line) is not empty, giving `"empty subject"`; (2) the subject is at
most 72 characters, giving `"subject too long"`; (3) the subject does not end with `.`, giving
`"subject ends with a full stop"`; (4) if there is more than one line, the second line is blank,
giving `"no blank line after subject"`; (5) no line is longer than 72 characters except possibly
the subject, giving `"body line N too long"` with N the 1-based line number. Report problems in
that order.

```python starter
def check(message):
    pass
```

```python tests
assert check("Fix mean of empty input\n\nIt raised ZeroDivisionError.") == []
assert check("") == ["empty subject"]
assert check("Fix it.") == ["subject ends with a full stop"]
assert check("x" * 73) == ["subject too long"]
assert check("Fix it\nbody right away") == ["no blank line after subject"]
long = "Fix it\n\n" + "y" * 80
assert check(long) == ["body line 3 too long"]
assert check("Fix.\nnext\n" + "z" * 73) == ["subject ends with a full stop", "no blank line after subject", "body line 3 too long"]
```

:::solution
```python
def check(message):
    lines = message.split("\n")
    subject = lines[0]
    problems = []
    if not subject.strip():
        problems.append("empty subject")
    if len(subject) > 72:
        problems.append("subject too long")
    if subject.endswith("."):
        problems.append("subject ends with a full stop")
    if len(lines) > 1 and lines[1].strip():
        problems.append("no blank line after subject")
    for n, line in enumerate(lines[1:], start=2):
        if len(line) > 72:
            problems.append(f"body line {n} too long")
    return problems
```
Each rule exists for a tool or a reader: `git log --oneline` and hosting services show only the
subject, so it must be short and meaningful; Git treats everything up to the first blank line as
the subject, so a missing blank line merges the body into it; and 72-character lines stay readable
in a terminal with indentation. Projects run checks like this in CI or in a commit hook so that
reviewers never have to mention them.
:::
:::

:::exercise [medium] The next version
Write `next_version(current, subjects)` where `current` is a string like `"2.4.1"` and `subjects`
is a list of commit subjects since that release. Using the parsing rules of the first exercise
(a breaking change is marked by `!` or by a subject containing `BREAKING CHANGE`), return the next
version: MAJOR+1 (minor and patch reset) if any change is breaking; otherwise MINOR+1 (patch reset)
if any `feat`; otherwise PATCH+1 if any `fix` or `perf`; otherwise `current` (nothing to release).
**Special rule**: while MAJOR is 0, a breaking change bumps MINOR instead of MAJOR, and a `feat`
bumps PATCH (a common convention for pre-1.0 projects). Subjects that do not parse are ignored.

```python starter
import re

def next_version(current, subjects):
    pass
```

```python tests
assert next_version("2.4.1", ["fix: a", "docs: b"]) == "2.4.2"
assert next_version("2.4.1", ["fix: a", "feat(io): b"]) == "2.5.0"
assert next_version("2.4.1", ["feat: a", "refactor!: rename"]) == "3.0.0"
assert next_version("2.4.1", ["chore: ci", "docs: typo"]) == "2.4.1"
assert next_version("2.4.1", ["Random message", "perf: faster"]) == "2.4.2"
assert next_version("0.7.3", ["feat!: new API"]) == "0.8.0"
assert next_version("0.7.3", ["feat: x"]) == "0.7.4"
assert next_version("1.0.0", ["fix: x BREAKING CHANGE removed flag"]) == "2.0.0"
```

:::hint
First decide the *kind* of bump (major, minor, patch or none) by scanning the parsed subjects;
then translate it, applying the pre-1.0 shift, and build the new string from the three integers.
:::

:::solution
```python
import re

PATTERN = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[\w-]+)\))?(?P<bang>!)?: (?P<desc>\S.*)$")

def next_version(current, subjects):
    major, minor, patch = map(int, current.split("."))
    level = 0                                 # 0 none, 1 patch, 2 minor, 3 major
    for s in subjects:
        m = PATTERN.match(s)
        if not m:
            continue
        if m["bang"] or "BREAKING CHANGE" in s:
            level = max(level, 3)
        elif m["type"] == "feat":
            level = max(level, 2)
        elif m["type"] in ("fix", "perf"):
            level = max(level, 1)
    if major == 0 and level > 1:
        level -= 1                            # pre-1.0: everything shifts down one place
    if level == 3:
        return f"{major + 1}.0.0"
    if level == 2:
        return f"{major}.{minor + 1}.0"
    if level == 1:
        return f"{major}.{minor}.{patch + 1}"
    return current
```
The bump is the *largest* one any change requires, so a single breaking commit among a hundred
fixes still makes a major release. Under 1.0, semantic versioning says anything may change, and
many tools shift bumps down one level so that early projects do not reach version 37 in a year.
Automating the decision removes a judgement that humans often get wrong under release pressure,
but it is only as good as the commit messages, which is why projects lint them.
:::
:::

:::exercise [medium] Bus factor
Write `bus_factor(commits, threshold=0.5)` where `commits` is a list of `(author, [files])`. An
author *knows* every file they have touched. Repeatedly remove the author who knows the most files
among those still present (ties: alphabetically first), until the fraction of files known by at
least one remaining author is **at most** `threshold`. Return the number of authors removed. A
history with no files returns 0.

```python starter
def bus_factor(commits, threshold=0.5):
    pass
```

```python tests
commits = [("amira", ["core.py", "io.py"]), ("amira", ["core.py"]), ("ben", ["io.py", "cli.py"]),
           ("amira", ["stats.py"]), ("chen", ["docs.md"]), ("amira", ["plot.py", "core.py"]),
           ("ben", ["cli.py"]), ("amira", ["io.py", "stats.py"]), ("dana", ["plot.py"])]
assert bus_factor(commits) == 2
assert bus_factor(commits, threshold=0.2) == 3
spread = [(f"dev{i}", [f"f{i}.py"]) for i in range(10)]
assert bus_factor(spread) == 5
assert bus_factor([]) == 0
assert bus_factor([("solo", ["a.py", "b.py"])]) == 1
```

:::solution
```python
def bus_factor(commits, threshold=0.5):
    knows = {}
    for author, files in commits:
        knows.setdefault(author, set()).update(files)
    all_files = set().union(*knows.values()) if knows else set()
    if not all_files:
        return 0
    remaining = dict(knows)
    removed = 0
    while True:
        known = set().union(*remaining.values()) if remaining else set()
        if len(known) / len(all_files) <= threshold:
            return removed
        top = min(remaining, key=lambda a: (-len(remaining[a]), a))
        del remaining[top]
        removed += 1
```
Removing the most knowledgeable author first is a greedy approximation of the worst case: it finds
quickly how few departures would leave most of the code orphaned. With ten developers who each own
one file, five must leave; with one dominant author, one is enough. The calculation is crude
(touching a file once is not knowing it), but it is useful for spotting risk, and it suggests the
fix: spread knowledge through review and pairing, and document what only one person understands.
:::
:::

:::exercise [hard] Licence expressions with parentheses
Write `choose(expression, allowed)` for SPDX-style expressions built from licence identifiers,
`AND`, `OR` and parentheses, where `AND` binds more tightly than `OR` (so `A OR B AND C` means
`A OR (B AND C)`). A licence identifier may be followed by `WITH exception-id`; treat `X WITH Y` as
the single identifier `"X WITH Y"`. Return a sorted list of the licences you would have to comply
with under one acceptable choice (at each `OR`, prefer the left alternative if it is acceptable),
or `None` if no choice uses only `allowed` licences.

```python starter
def choose(expression, allowed):
    pass
```

```python tests
A = {"MIT", "Apache-2.0", "BSD-3-Clause", "GPL-2.0-only WITH Classpath-exception-2.0"}
assert choose("MIT", A) == ["MIT"]
assert choose("GPL-3.0-only", A) is None
assert choose("MIT OR Apache-2.0", A) == ["MIT"]
assert choose("GPL-3.0-only OR Apache-2.0", A) == ["Apache-2.0"]
assert choose("Apache-2.0 AND BSD-3-Clause", A) == ["Apache-2.0", "BSD-3-Clause"]
assert choose("GPL-3.0-only OR MIT AND BSD-3-Clause", A) == ["BSD-3-Clause", "MIT"]
assert choose("(GPL-3.0-only OR MIT) AND (LGPL-2.1-only OR Apache-2.0)", A) == ["Apache-2.0", "MIT"]
assert choose("MIT AND (GPL-3.0-only OR LGPL-2.1-only)", A) is None
assert choose("GPL-2.0-only WITH Classpath-exception-2.0", A) == ["GPL-2.0-only WITH Classpath-exception-2.0"]
```

:::hint
Tokenise into identifiers, `AND`, `OR`, `(` and `)` (add spaces around parentheses, then
`split()`, then glue `X WITH Y` into one token). Parse with recursive descent: `or_expr` reads
`and_expr` (`OR` `and_expr`)\*, `and_expr` reads `atom` (`AND` `atom`)\*, and `atom` is an
identifier or `( or_expr )`. Make each parse function return the *set of licences* for its
preferred acceptable choice, or `None`: an `AND` needs every part acceptable (union of sets); an
`OR` returns the first acceptable alternative.
:::

:::solution
```python
def choose(expression, allowed):
    raw = expression.replace("(", " ( ").replace(")", " ) ").split()
    tokens = []
    i = 0
    while i < len(raw):
        if i + 2 < len(raw) and raw[i + 1] == "WITH":
            tokens.append(f"{raw[i]} WITH {raw[i + 2]}")
            i += 3
        else:
            tokens.append(raw[i])
            i += 1
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take(expected=None):
        nonlocal pos
        tok = tokens[pos]
        if expected and tok != expected:
            raise ValueError(f"expected {expected}, got {tok}")
        pos += 1
        return tok

    def atom():
        if peek() == "(":
            take("(")
            result = or_expr()
            take(")")
            return result
        tok = take()
        return {tok} if tok in allowed else None

    def and_expr():
        result = atom()
        while peek() == "AND":
            take("AND")
            right = atom()
            result = None if result is None or right is None else result | right
        return result

    def or_expr():
        result = and_expr()
        while peek() == "OR":
            take("OR")
            right = and_expr()
            if result is None:
                result = right
        return result

    result = or_expr()
    if pos != len(tokens):
        raise ValueError("unexpected tokens at end")
    return sorted(result) if result is not None else None
```
This is a recursive-descent parser with one function per precedence level, the standard technique
for small expression languages: `or_expr` calls `and_expr`, so `AND` groups first, exactly as `*`
binds tighter than `+` in arithmetic. Evaluating while parsing works because each sub-expression's
best acceptable choice does not depend on its surroundings. Note that every alternative is still
parsed even after a choice is made, so malformed input is always reported. Real licence scanners
also normalise deprecated identifiers and handle `+` ("or later") suffixes.
:::
:::

:::exercise [hard] Apply a patch
Write `apply_hunk(lines, hunk)` that applies one unified-diff hunk to a list of lines (without
newline characters). `hunk` is a list of strings: a header `@@ -a,b +c,d @@` (counts may be omitted
when they are 1, as in `@@ -3 +3 @@`), then body lines starting with `" "` (context), `"-"`
(removed) or `"+"` (added). Check that the context and removed lines match `lines` starting at line
`a` (1-based); if they do not, raise `ValueError("hunk does not apply")`. Also check that the
numbers of old and new lines in the body equal `b` and `d`. Return the new list of lines.

```python starter
import re

def apply_hunk(lines, hunk):
    pass
```

```python tests
old = ["def mean(xs):", '    """Return the mean."""', "    return sum(xs) / len(xs)"]
hunk = ["@@ -2,2 +2,4 @@",
        '     """Return the mean."""',
        "+    if not xs:",
        '+        raise ValueError("empty")',
        "     return sum(xs) / len(xs)"]
new = apply_hunk(old, hunk)
assert new == ["def mean(xs):", '    """Return the mean."""', "    if not xs:",
               '        raise ValueError("empty")', "    return sum(xs) / len(xs)"]
assert old[2] == "    return sum(xs) / len(xs)", "do not modify the input list"
assert apply_hunk(["a", "b", "c"], ["@@ -2 +2 @@", "-b", "+B"]) == ["a", "B", "c"]
try:
    apply_hunk(["a", "x", "c"], ["@@ -2 +2 @@", "-b", "+B"]); assert False
except ValueError:
    pass
try:
    apply_hunk(["a", "b"], ["@@ -1,2 +1,2 @@", " a", "-b"]); assert False, "counts must match"
except ValueError:
    pass
assert apply_hunk(["x"], ["@@ -1,1 +1,0 @@", "-x"]) == []
```

:::hint
Parse the header with a regular expression like `@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@`,
defaulting missing counts to 1. Build two lists from the body: `old_part` (context and removed
lines, without the first character) and `new_part` (context and added lines). The hunk applies if
`lines[a-1 : a-1+len(old_part)] == old_part`; the result is the lines before, then `new_part`, then
the lines after.
:::

:::solution
```python
import re

HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

def apply_hunk(lines, hunk):
    m = HEADER.match(hunk[0])
    if not m:
        raise ValueError("bad hunk header")
    a = int(m[1])
    b = int(m[2]) if m[2] is not None else 1
    d = int(m[4]) if m[4] is not None else 1
    old_part, new_part = [], []
    for line in hunk[1:]:
        tag, text = line[:1], line[1:]
        if tag == " ":
            old_part.append(text)
            new_part.append(text)
        elif tag == "-":
            old_part.append(text)
        elif tag == "+":
            new_part.append(text)
        else:
            raise ValueError(f"bad hunk line {line!r}")
    if len(old_part) != b or len(new_part) != d:
        raise ValueError("hunk line counts do not match its header")
    start = a - 1 if b > 0 else a
    if lines[start:start + len(old_part)] != old_part:
        raise ValueError("hunk does not apply")
    return lines[:start] + new_part + lines[start + len(old_part):]
```
A hunk carries its own evidence: the context and removed lines must be found where the header
says, otherwise the file has changed since the patch was made, and applying it blindly would
corrupt the file. That check is what a "merge conflict" or a "patch does not apply" message
reports. Real tools such as `git apply` and `patch` go further: they search nearby lines when the
position has shifted ("fuzz"), and three-way merges use the common ancestor to combine both sides'
changes, but the core idea of matching context is the same. (The special case `b == 0` follows
the diff convention that an empty old range names the line *after which* new lines are inserted.)
:::
:::

:::summary
- **Open source** means a licence grants the rights to use, study, change and share; code without a
  licence is not open source. Licences are **permissive** (MIT, BSD, Apache-2.0) or **copyleft**
  (MPL, LGPL, GPL, AGPL), written as **SPDX** identifiers and expressions.
- Projects are **governed** by founders, maintainers, steering councils and foundations; people
  move from user to contributor to maintainer by earning trust.
- Read `README`, `CONTRIBUTING`, `CODE_OF_CONDUCT`, `LICENSE` and `SECURITY` first; start with
  labelled newcomer issues; run the tests before changing anything; use the history to learn who
  knows what (and the **bus factor**).
- Contribute with **fork, branch, commit, pull request**; sign off (DCO) or sign a CLA if required;
  write imperative, well-formed commit messages (optionally **Conventional Commits**).
- A mergeable pull request is **discussed, small, tested, green in CI and well described**, and
  its author responds to review politely and promptly.
- Report bugs with versions and a **minimal reproducible example**; be patient and kind; follow the
  code of conduct.
- Maintainers release with **semantic versioning**, deprecate before removing, handle
  vulnerabilities by **coordinated disclosure**, and defend the **supply chain** with lockfiles,
  SBOMs, signing and review.
:::
