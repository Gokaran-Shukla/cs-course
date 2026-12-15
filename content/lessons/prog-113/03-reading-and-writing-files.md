---
title: "Reading and writing files"
minutes: 60
objectives:
  - "Explain what a file, a path and the current working directory are"
  - "Open files for reading, writing and appending with `open` and a `with` block"
  - "Read a file all at once or line by line, and handle the new-line characters correctly"
  - "Build and inspect paths with `pathlib`, and always state the encoding"
  - "Save data safely, so that a crash never leaves a half-written file"
---

Write a to-do list program, add five tasks, close it, open it again: the list is empty.
Everything a program stores in variables lives in the computer's **memory** (RAM), and
memory is wiped when the program ends. Yet your phone remembers your photos, your editor
remembers your documents and a game remembers your progress. They all do it the same
way: they write to **files**, which survive when the program, or the whole computer, is
switched off. In this lesson your programs learn to remember.

## Files, paths and the working directory

A **file** is a named sequence of bytes stored on a disk (or an SSD, or a memory card).
The operating system keeps track of where those bytes are; your program only needs the
file's name. A **text file** is a file whose bytes represent characters, arranged in
**lines** separated by an invisible **new-line character**, written `"\n"` in Python.
Program code, notes, CSV and JSON files are all text files. Pictures and music are
**binary files**: their bytes mean something other than characters.

Files live in **folders** (also called **directories**), and a file's full address is its
**path**. A path can be:

* **absolute**, starting from the top of the file system: `/home/amina/notes.txt` on
  Linux and macOS, `C:\Users\Amina\notes.txt` on Windows;
* **relative**, like `notes.txt` or `data/scores.txt`, which is understood relative to
  the program's **current working directory** (often shortened to **cwd**): the folder the
  program is "standing in".

```python run
import os
print("I am standing in:", os.getcwd())
```

:::note The practice folder
Every code box in this lesson that works with files begins with these two lines:

```python
import os, tempfile
os.chdir(tempfile.mkdtemp())    # move into a brand-new, empty practice folder
```

`tempfile.mkdtemp()` creates a new, empty temporary folder, and `os.chdir` makes it the
current working directory. That way, each example starts clean, examples never trip over
each other's files, and if you copy one onto your own computer it can't overwrite anything
of yours. In the browser, these files live in a pretend file system that vanishes when you
close the page. In your own programs you leave these two lines out.
:::

## Writing a file

The built-in function **`open`** connects your program to a file and returns a **file
object**, through which you read or write. It takes the path, a **mode** saying what you
intend to do, and the **encoding** (more on that later; for now, always `"utf-8"`):

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())

f = open("todo.txt", "w", encoding="utf-8")
f.write("Buy milk\n")
f.write("Call the bank\n")
count = f.write("Finish lesson 3\n")
f.close()
print("the last write stored", count, "characters")

f = open("todo.txt", encoding="utf-8")   # mode "r" (read) is the default
print(f.read())
f.close()
```

Three things to notice:

1. `write` writes exactly the text you give it and returns the number of characters
   written. It does **not** add a new line, unlike `print`, so you add `"\n"` yourself.
2. `close` finishes the job. Until then, some of the text may still be waiting in a
   **buffer** in memory: writing to a disk is slow, so the file object collects text and
   writes it in large chunks.
3. Reading the file back gives one string, new lines included.

You can also send `print`'s output to a file with its `file` argument, which adds the
spaces and the new line for you: `print("Total:", 42, file=f)`.

These are the modes you need:

| Mode | Meaning | If the file exists | If it doesn't |
|---|---|---|---|
| `"r"` | read (the default) | reads it | `FileNotFoundError` |
| `"w"` | write | **erases it** the moment it's opened | creates it |
| `"a"` | append: write at the end | keeps it, adds to the end | creates it |
| `"x"` | exclusive create | `FileExistsError` | creates it |

Adding `b` (as in `"rb"` or `"wb"`) opens a file in **binary mode**, which reads and writes
raw `bytes` instead of text; you'd use it for pictures and other non-text files.

:::warning `"w"` erases first
Opening an existing file with `"w"` empties it *immediately*, before you have written
anything. If you meant to add to it, use `"a"`; if you must not overwrite something, use
`"x"`, which refuses.
:::

## `with`: files that always get closed

Forgetting `close` is easy, and its effects are nasty: text stuck in a buffer may never
reach the disk, and a program that opens thousands of files without closing them runs out
of the operating system's limit. Worse, if an error happens between `open` and `close`,
the `close` line is never reached at all.

The **`with` statement** solves all of this. It opens the file, runs the indented block,
and then closes the file *however the block ends*, even if an error occurs inside it:

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())

with open("todo.txt", "w", encoding="utf-8") as f:
    f.write("Buy milk\n")
    f.write("Call the bank\n")
print("closed after the block?", f.closed)

with open("todo.txt", "a", encoding="utf-8") as f:    # append one more task
    print("Water the plants", file=f)

with open("todo.txt", encoding="utf-8") as f:
    print(f.read())
```

An object that `with` can manage is called a **context manager**; files are the most
common one. From now on, open every file with `with`. You will see the plain
`open`/`close` style in older code, but there's no reason to write it.

## Reading a file

There are four ways to read, and choosing well matters once files get big:

| Code | Gives you | Good for |
|---|---|---|
| `f.read()` | the whole file as one string | small files you want in one piece |
| `for line in f:` | one line at a time, each ending in `"\n"` | almost everything else |
| `f.readlines()` | a list of all lines, each ending in `"\n"` | small files you need to index |
| `f.readline()` | the next single line (`""` at the end) | reading a header, then the rest |

A file object is **iterable**: a `for` loop hands you one line at a time, reading from the
disk as it goes, so even a 50 GB log file can be processed with very little memory. Each
line keeps its new-line character at the end (except possibly the last line), which is
why printing lines directly gives double spacing:

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())

with open("poem.txt", "w", encoding="utf-8") as f:
    f.write("Tyger Tyger, burning bright,\nIn the forests of the night;\n")

with open("poem.txt", encoding="utf-8") as f:
    for line in f:
        print(repr(line))

with open("poem.txt", encoding="utf-8") as f:
    for number, line in enumerate(f, start=1):
        print(f"{number:>3}: {line.rstrip(chr(10))}")
```

`line.rstrip("\n")` removes just the new line (here written `chr(10)`, the character with
code 10, which is the same thing). Use `line.strip()` instead if you also want to drop
spaces at both ends, which is usual for data. And `enumerate(f, start=1)` numbers the lines
from 1, as editors do.

Reading a file that doesn't exist raises **`FileNotFoundError`**. This box raises it on
purpose:

```python run expect-error
import os, tempfile
os.chdir(tempfile.mkdtemp())

with open("no_such_file.txt", encoding="utf-8") as f:
    print(f.read())
```

Lesson 5 shows how to catch that error and respond with a helpful message instead.

:::example A word counter
**Problem.** The Unix command `wc` reports the number of lines, words and characters in a
file. Write `wc(path)` that returns these three counts as a tuple, reading the file one
line at a time.

**Plan.** Keep three counters. For each line: add 1 line, add the number of words from
`line.split()`, and add `len(line)` characters (the new line is a character too, as `wc`
counts it).

**Solution.**

1. Open the file with `with`.
2. Loop over the lines, updating the three counters.
3. Return them as a tuple.

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())

def wc(path):
    lines = words = chars = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            lines += 1
            words += len(line.split())
            chars += len(line)
    return lines, words, chars

with open("sample.txt", "w", encoding="utf-8") as f:
    f.write("one two three\n\nfour five\n")

print(wc("sample.txt"))
```

**Check.** The file has three lines (the middle one empty), five words, and
`14 + 1 + 10 = 25` characters: `"one two three\n"` is 14 characters, the empty line is just
`"\n"`, and `"four five\n"` is 10. The function prints `(3, 5, 25)`. Because it reads line
by line, it would work on a file far bigger than memory.
:::

## Paths with `pathlib`

Building paths by gluing strings, like `folder + "/" + name`, breaks on Windows (which
uses `\`) and invites mistakes such as doubled or missing slashes. The standard module
**`pathlib`** represents a path as a **`Path` object**, and the `/` operator joins paths
correctly on every system:

```python run
from pathlib import Path

p = Path("data") / "2026" / "scores.final.csv"
print(p)
print("name:  ", p.name)
print("stem:  ", p.stem)        # the name without the last suffix
print("suffix:", p.suffix)
print("parent:", p.parent)
print("exists?", p.exists())
```

A `Path` can also do whole-file jobs in one call, create folders, and list what's in a
folder:

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())
from pathlib import Path

folder = Path("notes")
folder.mkdir(parents=True, exist_ok=True)    # no error if it already exists
(folder / "monday.txt").write_text("Gym\nGroceries\n", encoding="utf-8")
(folder / "tuesday.txt").write_text("Dentist\n", encoding="utf-8")
(folder / "ideas.md").write_text("# Ideas\n", encoding="utf-8")

for path in sorted(folder.glob("*.txt")):    # every .txt file in the folder
    text = path.read_text(encoding="utf-8")
    print(f"{path.name:<12} {len(text.splitlines())} line(s)")
```

`glob("*.txt")` finds the names that match a **pattern**, where `*` stands for any run of
characters; `glob` returns them in no particular order, so we sort them.
`read_text` and `write_text` open, read or write, and close the file for you: perfect for
small files. `open` accepts `Path` objects as well as strings, so you can mix both styles.

## Text, bytes and encodings

A disk stores bytes, numbers from 0 to 255, but a string holds characters, and there are
far more than 256 characters in the world's languages. An **encoding** is the rule that
turns characters into bytes and back. The universal choice today is **UTF-8**, which
stores the English letters in one byte each and other characters in two to four bytes:

```python run
for ch in ["A", "é", "ع", "€", "😀"]:
    data = ch.encode("utf-8")
    print(f"{ch!r}: {len(data)} byte(s): {list(data)}")
```

When a file is read with the *wrong* encoding, you get either an error
(`UnicodeDecodeError`) or **mojibake**, garbled text like `cafÃ©` instead of `café`:

```python run
data = "café".encode("utf-8")
print(data.decode("utf-8"))      # right
print(data.decode("latin-1"))    # wrong encoding: mojibake
```

If you leave out `encoding=`, Python uses a default that depends on the computer: often
UTF-8, but on many Windows machines something else. The same program can then work on
your laptop and garble text on a colleague's. That's why every `open` in this course says
`encoding="utf-8"`. Make it a habit.

One more translation happens in **text mode**: Windows ends lines with two characters,
`"\r\n"`, while Linux and macOS use `"\n"`. When reading, Python turns any of these into
`"\n"`, so your code only ever sees `"\n"`; when writing, it uses the system's convention.
This is called **universal newlines**, and it's why a file's size in bytes can differ from
its length in characters.

## Patterns for real programs

Three patterns cover most file work.

**Read, transform, write.** Read one file line by line and write a changed version to
another. Never read and write the *same* file at once: opening it with `"w"` would erase
it before you've read it.

**Append a log.** Mode `"a"` adds to the end, which is how log files and diaries grow.

**Save safely.** Suppose your program is saving a user's data, and the computer loses
power halfway through the write. With `"w"`, the old version was erased the moment the
file was opened, and the new one is incomplete: both are lost. The professional pattern
is to write the new version to a *temporary* file next to the real one, and only when that
has finished, swap it into place with **`os.replace`**, which the operating system performs
as a single, indivisible step (an **atomic** operation). At every instant the real file is
either the complete old version or the complete new one.

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())

def save_text(path, text):
    """Write text to path so that a crash can never leave a half-written file."""
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(temp, path)        # atomic: old file -> new file in one step

save_text("settings.txt", "theme=dark\n")
save_text("settings.txt", "theme=light\nfont=14\n")
print(open("settings.txt", encoding="utf-8").read())
print(sorted(os.listdir(".")))    # no .tmp file left behind
```

You'll use exactly this function in the module project, so that the contact book can
never be corrupted by a crash in the middle of a save.

:::example Cleaning a configuration file
**Problem.** A configuration file contains comments (lines whose first non-space character
is `#`), blank lines and settings with stray spaces. Write `clean_config(src, dest)` that
writes only the settings, stripped, to a new file, and returns how many it kept.

**Plan.** Read `src` line by line. Strip each line. Skip it if it's empty or starts with
`#`. Otherwise write it, with a new line, to `dest`. Open both files in one `with`
statement, separated by a comma.

**Solution.**

```python run
import os, tempfile
os.chdir(tempfile.mkdtemp())

def clean_config(src, dest):
    kept = 0
    with open(src, encoding="utf-8") as fin, open(dest, "w", encoding="utf-8") as fout:
        for line in fin:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fout.write(line + "\n")
            kept += 1
    return kept

with open("app.conf", "w", encoding="utf-8") as f:
    f.write("# Settings for the app\n\n  width = 80\n   # old: width = 72\ntheme = dark  \n\n")

print("kept", clean_config("app.conf", "app.clean.conf"), "settings")
print(open("app.clean.conf", encoding="utf-8").read(), end="")
```

**Check.** The source has six lines: a comment, a blank, `width`, an indented comment, `theme`
and another blank. Stripping first means the indented comment is recognised by
`startswith("#")`. Two settings are kept, each without stray spaces. The `end=""` in the
last `print` avoids an extra empty line, since the file's text already ends with `"\n"`.
:::

## Common mistakes

:::warning File traps
1. **Opening with `"w"` when you meant `"a"`.** `"w"` erases the file immediately.
2. **Forgetting the new line.** `f.write("a")` then `f.write("b")` gives `ab` on one line.
3. **Double-spaced output.** Lines read from a file end with `"\n"`, and `print` adds
   another. Use `line.rstrip("\n")` or `line.strip()`.
4. **Leaving out `encoding="utf-8"`.** It may work on your computer and fail, or garble
   accents, on someone else's.
5. **Reading a file twice from one file object.** After a loop or `read()`, the file
   object is at the end, and a second loop gets nothing. Open it again.
6. **Relative paths that depend on where you ran the program.** `open("data.txt")` looks in
   the *current working directory*, which is not necessarily the folder your script is in.
   Print `os.getcwd()` when a file "isn't there".
7. **Building paths with `+`.** Use `Path(folder) / name` or `os.path.join(folder, name)`.
:::

:::quiz Quick check
- q: "A file `log.txt` contains `old\\n`. After running the code below, what does it contain?"
  code: |
    with open("log.txt", "w", encoding="utf-8") as f:
        f.write("new")
  options: ["`old\\nnew`", "`new`", "`newold\\n`", "`new\\n`"]
  answer: B
  solution: |
    1. Mode `"w"` empties the file as soon as it is opened, so `old\n` is gone.
    2. `write("new")` writes exactly three characters and adds no new line.
    3. So the file contains **`new`** (B). A is what mode `"a"` would give; C never happens; D would need `"new\n"` or `print(..., file=f)`.
- q: "Why does this loop print a blank line after every line of the file?"
  code: |
    with open("poem.txt", encoding="utf-8") as f:
        for line in f:
            print(line)
  options: ["Each `line` ends with a new-line character and `print` adds another", "The file was written with Windows line endings", "`for` reads each line twice", "`print` always prints a blank line first"]
  answer: A
  solution: |
    1. Iterating over a file gives lines that keep their `\n` at the end.
    2. `print` adds its own `\n` after its argument, so each line is followed by two new lines, which looks like a blank line.
    3. The answer is **A**. B is wrong because universal newlines turn `\r\n` into `\n` when reading in text mode; C and D are simply false. The fix is `print(line.rstrip("\n"))`.
- q: "Which statements about `with open(...) as f:` are true? Select all that apply."
  type: multi
  options: ["The file is closed when the block ends", "The file is closed even if an error happens inside the block", "It makes the file read-only", "It can open two files at once, separated by a comma"]
  answer: [A, B, D]
  solution: |
    1. A: closing the file at the end of the block is the whole point of `with`. True.
    2. B: the file is closed however the block ends, including by an error. True.
    3. C: the mode argument decides read or write, not `with`. False.
    4. D: `with open(a) as fin, open(b, "w") as fout:` manages both files. True.
    5. So the answer is **A, B and D**.
- q: "What is `(Path(\"data\") / \"report.tar.gz\").suffix`?"
  options: ["`'.gz'`", "`'.tar.gz'`", "`'gz'`", "`'report'`"]
  answer: A
  solution: |
    1. `.suffix` is the part of the file name from the *last* dot onwards, dot included.
    2. For `report.tar.gz` that is `.gz`.
    3. So the answer is **A**. B is the full list of suffixes (available as `.suffixes`, as a list); C lacks the dot; D is close to the stem, which is actually `report.tar`.
:::

## Exercises

In these exercises the tests create the files they need in a practice folder. Your
functions only need to take a path and do their job.

:::exercise [easy] Write the lines
Write `write_lines(path, lines)` that writes each string in the list `lines` to the file
at `path`, one per line, each followed by a new line. It returns nothing.

```python starter
def write_lines(path, lines):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
write_lines("out.txt", ["alpha", "beta", "gamma"])
with open("out.txt", encoding="utf-8") as f:
    assert f.read() == "alpha\nbeta\ngamma\n"
write_lines("empty.txt", [])
with open("empty.txt", encoding="utf-8") as f:
    assert f.read() == "", "no lines means an empty file"
write_lines("out.txt", ["only"])
with open("out.txt", encoding="utf-8") as f:
    assert f.read() == "only\n", "writing again must replace the old contents"
```

:::solution
```python
def write_lines(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(line + "\n")
```
Mode `"w"` creates the file or replaces its contents, which the last test checks. Each
`write` adds the `"\n"` that `write` never adds by itself. An empty list writes nothing,
but the file is still created, empty. An equivalent one-liner is
`f.write("".join(line + "\n" for line in lines))`.
:::
:::

:::exercise [easy] Count the real lines
Write `count_nonblank(path)` that returns how many lines of the file contain something
other than whitespace.

```python starter
def count_nonblank(path):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
with open("t.txt", "w", encoding="utf-8") as f:
    f.write("first\n\n   \n\tsecond\nthird")
assert count_nonblank("t.txt") == 3, count_nonblank("t.txt")
with open("e.txt", "w", encoding="utf-8") as f:
    f.write("")
assert count_nonblank("e.txt") == 0
```

:::solution
```python
def count_nonblank(path):
    count = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                count += 1
    return count
```
`line.strip()` is the empty string, which counts as false, exactly when the line holds
only whitespace (spaces, tabs and the new line). The last line, `third`, has no new line
at the end, and is still counted. A compact version is
`sum(1 for line in f if line.strip())`.
:::
:::

:::exercise [medium] Search a file
Write `find_lines(path, word)` that returns a list of `(line_number, line)` tuples for
every line containing `word`, ignoring case. Line numbers start at 1, and each returned
line has its new line removed (but other spaces kept).

```python starter
def find_lines(path, word):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
with open("notes.txt", "w", encoding="utf-8") as f:
    f.write("Python is fun\nI like tea\n  python rocks  \nPYTHONIC\n")
assert find_lines("notes.txt", "python") == [
    (1, "Python is fun"), (3, "  python rocks  "), (4, "PYTHONIC")
], find_lines("notes.txt", "python")
assert find_lines("notes.txt", "coffee") == []
```

:::hint
`enumerate(f, start=1)` gives the numbers. Compare `word.casefold()` with
`line.casefold()`, and keep `line.rstrip("\n")`.
:::

:::solution
```python
def find_lines(path, word):
    target = word.casefold()
    found = []
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            if target in line.casefold():
                found.append((number, line.rstrip("\n")))
    return found
```
This is a tiny version of the Unix tool `grep -in`. We case-fold the search word once,
outside the loop, and each line as we test it. `rstrip("\n")` removes only the new line,
so the leading and trailing spaces of line 3 survive, as the specification demands.
:::
:::

:::exercise [medium] High scores
A game keeps its scores in a file, one `name:score` per line. Write two functions:
`add_score(path, name, score)` appends a line (creating the file if needed), and
`best(path)` returns the `(name, score)` with the highest score as a tuple with an `int`
score, or `None` if the file doesn't exist yet or has no scores. On a tie, the earlier
line wins.

```python starter
def add_score(path, name, score):
    # your code here
    pass

def best(path):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
assert best("scores.txt") is None, "no file yet"
add_score("scores.txt", "Amina", 120)
add_score("scores.txt", "Sam", 340)
add_score("scores.txt", "Lin", 340)
add_score("scores.txt", "Omar", 95)
assert best("scores.txt") == ("Sam", 340), best("scores.txt")
with open("scores.txt", encoding="utf-8") as f:
    assert f.read().splitlines()[0] == "Amina:120"
```

:::hint
For `best`, check `os.path.exists(path)` first (or `Path(path).exists()`). Then split
each stripped line with `rpartition(":")`, so that a name containing `:` still works, and
keep the best so far, replacing it only when a score is strictly greater.
:::

:::solution
```python
import os

def add_score(path, name, score):
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{name}:{score}\n")

def best(path):
    if not os.path.exists(path):
        return None
    top = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            name, _, score_text = line.rpartition(":")
            score = int(score_text)
            if top is None or score > top[1]:
                top = (name, score)
    return top
```
Mode `"a"` creates the file the first time and adds to the end afterwards, which is what
a score log needs. `best` is the best-so-far pattern from *Loop patterns*, with `None` as
the "nothing yet" value; the strict `>` keeps the earlier of two equal scores. Checking
that the file exists first is called "look before you leap"; in lesson 5 you'll meet the
alternative, trying to open it and catching `FileNotFoundError`.
:::
:::

:::exercise [hard] The last lines
Write `tail(path, n)` that returns the last `n` lines of a file as a list of strings
without their new lines (fewer if the file is shorter). It must read the file **line by
line** and never hold more than `n` lines in memory, so that it would work on a huge log.

```python starter
def tail(path, n):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
with open("log.txt", "w", encoding="utf-8") as f:
    for i in range(1, 1001):
        f.write(f"entry {i}\n")
assert tail("log.txt", 3) == ["entry 998", "entry 999", "entry 1000"], tail("log.txt", 3)
assert tail("log.txt", 1) == ["entry 1000"]
with open("short.txt", "w", encoding="utf-8") as f:
    f.write("a\nb\n")
assert tail("short.txt", 5) == ["a", "b"]
assert tail("short.txt", 0) == []
```

:::hint
Keep a list `last` of at most `n` lines. Append each new line; if the list is now longer
than `n`, remove its first item with `pop(0)`. Watch the case `n == 0`.
:::

:::solution
```python
def tail(path, n):
    last = []
    if n <= 0:
        return last
    with open(path, encoding="utf-8") as f:
        for line in f:
            last.append(line.rstrip("\n"))
            if len(last) > n:
                last.pop(0)
    return last
```
The list acts as a **sliding window** over the file: it always holds the most recent `n`
lines seen so far, so when the loop ends it holds the last `n`. Memory stays at `n` lines
however long the file is. `pop(0)` has to shift the whole list, which is fine for small
`n`; the standard library's `collections.deque(f, maxlen=n)` does the same job with a
structure built for removing from the front, which you'll meet in the data structures
track. Without the `n <= 0` guard, `n == 0` would append a line and then try to keep zero
of them, which works by accident here but is clearer stated outright.
:::
:::

:::exercise [hard] Merge two sorted files
Two files each contain whole numbers, one per line, in ascending order. Write
`merge_files(path_a, path_b, out_path)` that writes all the numbers from both files to
`out_path`, one per line, in ascending order. Read both input files **one line at a time**
(with `readline`), never loading a whole file, so it works even when the files are far
bigger than memory.

```python starter
def merge_files(path_a, path_b, out_path):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
def put(name, nums):
    with open(name, "w", encoding="utf-8") as f:
        f.write("".join(f"{x}\n" for x in nums))
def get(name):
    with open(name, encoding="utf-8") as f:
        return [int(x) for x in f]
put("a.txt", [1, 4, 4, 9, 20])
put("b.txt", [2, 3, 4, 30])
merge_files("a.txt", "b.txt", "m.txt")
assert get("m.txt") == [1, 2, 3, 4, 4, 4, 9, 20, 30], get("m.txt")
put("empty.txt", [])
merge_files("empty.txt", "b.txt", "m2.txt")
assert get("m2.txt") == [2, 3, 4, 30]
merge_files("a.txt", "empty.txt", "m3.txt")
assert get("m3.txt") == [1, 4, 4, 9, 20]
```

:::hint
`readline()` returns `""` at the end of a file. Write a helper `next_number(f)` that
returns the next number, or `None` at the end. Keep the "current" number from each file;
repeatedly write the smaller one and read the next number from *that* file, until both
are `None`.
:::

:::solution
```python
def merge_files(path_a, path_b, out_path):
    def next_number(f):
        line = f.readline()
        return int(line) if line else None

    with open(path_a, encoding="utf-8") as fa, \
         open(path_b, encoding="utf-8") as fb, \
         open(out_path, "w", encoding="utf-8") as out:
        a = next_number(fa)
        b = next_number(fb)
        while a is not None or b is not None:
            if b is None or (a is not None and a <= b):
                out.write(f"{a}\n")
                a = next_number(fa)
            else:
                out.write(f"{b}\n")
                b = next_number(fb)
```
At every moment we hold just one number from each file: the smallest one not yet
written. The smaller of the two must be the next number of the whole output, because
everything after it in either file is at least as big. This **merge** step is the heart
of *merge sort*, and of **external sorting**, the way databases sort data too large for
memory: sort chunks that fit, write them to files, then merge the files exactly like this.
`int(line)` ignores the trailing new line, and the backslashes let one `with` statement
continue over several lines.
:::
:::

:::summary
- Variables vanish when a program ends; **files** persist. A **path** is absolute or relative to the **current working directory** (`os.getcwd()`).
- `open(path, mode, encoding="utf-8")` gives a file object. Modes: `"r"` read, `"w"` write (erases first!), `"a"` append, `"x"` create only; add `b` for binary.
- Always use `with open(...) as f:`, which closes the file however the block ends.
- Read with `f.read()` (one string), `for line in f:` (line by line, memory-friendly) or `readline()`; lines keep their `"\n"`, so strip it. `write` adds no new line.
- Use `pathlib.Path` and `/` to build paths; `read_text`, `write_text`, `exists`, `mkdir` and `glob` handle common jobs.
- Always state `encoding="utf-8"`: a wrong encoding gives `UnicodeDecodeError` or mojibake.
- Save important data atomically: write a temporary file, then `os.replace` it over the real one.
:::
