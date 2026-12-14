# Authoring guide

How to write lessons and quiz banks for the course. Run `python build.py --check`
after every change: it validates everything and lists errors with file and line.

## Where files go

| What | Path |
|---|---|
| Curriculum (levels, tracks, modules, lesson titles) | `content/curriculum.yaml` |
| Lesson NN of module M | `content/lessons/M/NN-short-slug.md` (NN = 01, 02, … matching the module's lesson list) |
| Quiz bank for module M | `content/quizzes/M.yaml` |

## The standard every lesson must meet

A lesson teaches **one** big idea well. It should be the best explanation of that
idea anywhere: clear for the stated level, correct, and full of practice.

Each lesson has, in this order:

1. **Front matter** with `title` (exactly the title in curriculum.yaml), `minutes`, and 3–5 `objectives`.
2. **A hook**: a short opening paragraph with a concrete, real question or problem that the lesson answers. No "In this lesson we will…".
3. **The tutorial**: 3–7 `##` sections, each explaining one idea, building from simple to subtle. Short paragraphs. Define every new term the first time it appears, in **bold**. Use tables, diagrams in ASCII where useful, and maths in LaTeX where the level calls for it.
4. **Runnable code** (```` ```python run ````) right where an idea appears, so the reader can try it. Every runnable block must actually run and print something useful. Use `print` liberally.
5. **At least 2 worked examples** (`:::example`), each solving a real problem step by step: state the problem, plan, solve with numbered steps, check the answer.
6. **Common mistakes**: a `:::warning` box (or a `## Common mistakes` section) with the errors real learners make and how to spot them.
7. **An inline quick check** (`:::quiz`) of 3–5 questions in the quiz format below.
8. **At least 6 exercises** (`:::exercise`), graded `[easy]`, `[medium]`, `[hard]`, with at least 2 of each. Coding exercises have a `starter` fence and a `tests` fence so the reader's code is checked automatically. Every exercise has a `:::solution` with a full worked answer and an explanation of *why*, and harder ones also have a `:::hint`.
9. **A summary** (`:::summary`) of the key points in 4–8 bullets.

Length: about 2,000–4,000 words of prose plus code. Depth beats length.

Write in clear, warm, plain English, in the second person ("you"). Never patronise.
Use British or American spelling consistently within a lesson (the course uses British spelling: "optimise", "colour").

## Markdown features

Ordinary Markdown works: headings, lists, tables, links, **bold**, *italic*, `code`,
==highlight==, ~~strike~~, footnote-free. Inline maths `$x^2$` and display maths `$$ ... $$`
render with KaTeX.

### Boxes

```
:::note Optional title
Text, lists, code…
:::
```

Box types: `note`, `tip`, `warning`, `important`, `example`, `exercise`, `solution`, `hint`,
`definition`, `theorem`, `proof`, `aside` (going deeper), `summary`, `challenge`, `quiz`.
Boxes nest (a `solution` inside an `exercise`). Every `:::type` line needs a matching `:::` line.

### Runnable code

````
```python run
print("Hello")
```
````

Languages that run in the browser: `python` (full CPython via Pyodide, with numpy,
matplotlib, pandas, sympy, scipy, networkx and more loaded automatically when imported;
plots made with matplotlib are shown below the code), `javascript`, and `sql`
(SQLite; all SQL blocks on one page share a database, so an earlier block can create tables).
`input()` works: the browser asks the reader in a pop-up.

Plain code that should not run (C, Rust, shell, output samples) uses a normal fence:
```` ```c ````, ```` ```text ````.

### Exercises with automatic tests

````
:::exercise [easy] Double it
Write a function `double(x)` that returns twice `x`.

```python starter
def double(x):
    # your code here
    pass
```

```python tests
assert double(2) == 4, "double(2) should be 4"
assert double(-3) == -6
assert double(0) == 0
```

:::hint
Multiplying by 2 is one way.
:::

:::solution
```python
def double(x):
    return 2 * x
```
We multiply by 2 and **return** the result (printing it would not let the caller use it).
:::
:::
````

The reader edits the starter, presses **Run tests**; the tests run after their code and
the page reports pass or the failing assertion. Write tests with helpful messages. Tests must pass
on the official solution (check this yourself by running solution + tests in Python).

Difficulty tag in brackets: `[easy]`, `[medium]` or `[hard]`.

### Inline quick check

````
:::quiz Quick check
- q: "What does `print(2 + 3)` show?"
  options: ["`23`", "`5`", "`2 + 3`", "An error"]
  answer: B
  solution: |
    1. Python evaluates the expression `2 + 3` first, giving `5`.
    2. `print` then shows that value: **5**.
:::
````

## Quiz banks: `content/quizzes/<module>.yaml`

Every module has a bank of **at least 100 questions**, covering all its lessons, graded:

* about 40% `basic` (recall and direct application),
* about 35% `intermediate` (multi-step reasoning, predicting code output, spotting bugs),
* about 25% `advanced` (tricky edge cases, combining ideas, analysis, design).

Mix **single-answer** (`type: single`, exactly one correct option) and **multiple-answer**
(`type: multi`, two or more correct options; the reader must select exactly the right set)
questions: at least 30% should be `multi`. Multi questions should say "Select all that apply."
at the end of the question text.

Every question has a **full, step-by-step solution**: numbered steps, line by line, that
explain how to reach the answer **and why each wrong option is wrong**. For code questions,
trace the code line by line showing variable values.

```yaml
module: prog-110
questions:
  - id: q001
    lesson: 1               # which lesson it tests (1-based)
    level: basic            # basic | intermediate | advanced
    type: single            # single | multi
    q: "What is the value of `3 > 2 and 2 > 5`?"
    options:
      - "`True`"
      - "`False`"
      - "`None`"
      - "An error"
    answer: B               # one letter for single; a list like [A, C] for multi
    solution: |
      1. Evaluate the left comparison: `3 > 2` is `True`.
      2. Evaluate the right comparison: `2 > 5` is `False`.
      3. `True and False` is `False`, because `and` needs both sides true.
      4. So the answer is **B**. A is wrong because one side is false; C and D are wrong because comparisons always give a bool here.

  - id: q002
    lesson: 3
    level: intermediate
    type: multi
    q: "Which loops print exactly three lines? Select all that apply."
    code: |
      # optional code shown under the question
    lang: python            # language of the code block (default python)
    options: [...]
    answer: [A, C]
    solution: |
      ...
```

Rules:
* `id`s are unique within the file: `q001` … `q120`.
* Options are Markdown; wrap code in backticks. 3–6 options. No "all of the above" / "none of the above".
* Use YAML block scalars (`|`) for any text containing colons, quotes or code, and quote
  short strings that contain `:`, `#`, `[`, `{`, or start with backticks or `*`.
* Double-check every answer. A wrong answer key is the worst possible bug.
* Distractors should be plausible mistakes a real learner makes, not jokes.
* Verify every code question by actually running the code.

## Checklist before you finish a lesson or quiz

- [ ] `python build.py --check` reports no errors for your files.
- [ ] Every `python run` block runs without error (except ones that deliberately show an error, which must say so in the text).
- [ ] Every exercise's official solution passes its tests.
- [ ] Every quiz answer is verified, and every code question was run.
- [ ] Titles match curriculum.yaml exactly.
