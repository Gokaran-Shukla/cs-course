---
title: "The shell and the command line"
minutes: 60
objectives:
  - "Explain what a terminal, a shell and a command are, and read the parts of a command"
  - "Move around the file system with `pwd`, `ls` and `cd`, using absolute and relative paths"
  - "Create, copy, move, view and delete files and folders from the command line"
  - "Combine small commands with pipes and redirection to answer real questions about data"
  - "Get help, work quickly and avoid the mistakes that destroy files"
---

You have just downloaded a folder of weather readings: 2,000 CSV files, one per station.
Your supervisor asks a simple question: *how many readings are there in total, and which
city appears most often?* With a mouse you would open files one by one for an afternoon.
In a terminal you type one line, press <kbd>Enter</kbd>, and have the answer in under a
second. And when you log in to a remote server or a supercomputer, there is no mouse and
no windows at all: the command line is the *only* way in. This lesson teaches you to use
it with confidence.

:::note What you need for this lesson
The shell is a program on your own computer, so the shell commands on this page are shown
in plain grey boxes with the output they really produce; type them into your own terminal
to try them. The green **Run** boxes are Python, which runs here in the browser; we use it
to *model* what the shell does, so you can experiment safely. A few harder exercises use
`def`, `if` and `for` from the modules *Control flow* and *Functions*; if you have not met
them yet, do the easy exercises now and come back.
:::

## Terminal, shell and command

Three words are often used as if they meant the same thing. They don't:

* A **terminal** (or *terminal emulator*) is the window that shows text and takes your
  typing: Terminal on macOS, Windows Terminal on Windows, GNOME Terminal or Konsole on Linux.
* A **shell** is the program running *inside* the terminal that reads what you type,
  works out what it means and runs it. The most common shells are **bash** (most Linux
  systems and servers), **zsh** (the default on macOS) and **PowerShell** (Windows).
* The **command line** is the line where you type, and by extension this whole way of
  working.

The shell shows a **prompt** to say it is ready, usually ending in `$` (or `%` in zsh,
`>` in PowerShell). In this course a `$` at the start of a line means "type what follows";
don't type the `$` itself. Lines without `$` are output.

```text
$ echo Hello from the shell
Hello from the shell
```

:::tip Which shell should I use?
Everything in this lesson works in bash and zsh, so on **macOS** and **Linux** just open
the terminal. On **Windows**, PowerShell uses different commands for many tasks, so
install either **WSL** (the Windows Subsystem for Linux, which gives you a real Linux
shell) or **Git Bash** (which comes with Git for Windows). Both are free and are what
most programmers on Windows use.
:::

### The anatomy of a command

A **command** is a line you give the shell. Its first word names a **program** to run;
the remaining words are **arguments** passed to that program. Arguments that start with
`-` are usually **options** (also called *flags*): they change *how* the program behaves.

```text
$ ls -l projects
   │   │    └── argument: what to work on
   │   └─────── option: "long" listing
   └─────────── program name
```

Single-letter options can usually be combined: `ls -l -a` and `ls -la` mean the same.
Many programs also have long options with two dashes, like `ls --all`. Words are
separated by spaces, which is why a file named `my notes.txt` must be quoted:
`cat "my notes.txt"`. Without quotes the shell would pass two arguments, `my` and
`notes.txt`.

## The file system is a tree

Your files are organised as a **tree** of **directories** (the command-line word for
folders). At the very top is the **root directory**, written `/`. Each user has a **home
directory**, written `~` for short, such as `/home/ada` on Linux or `/Users/ada` on macOS.

```text
/                         the root
├── bin/                  programs such as ls and cat
├── tmp/
└── home/
    └── ada/              ~ (Ada's home directory)
        ├── music/
        └── projects/
            └── weather/
                ├── README.md
                ├── report.py
                └── data/
                    └── temps.csv
```

A **path** names a place in the tree, with `/` between the steps. At every moment the
shell has a **working directory**: the folder you are "standing in". Three commands move
you around:

| Command | Meaning | Example |
|---|---|---|
| `pwd` | **p**rint **w**orking **d**irectory | `pwd` shows `/home/ada` |
| `ls` | **l**i**s**t what is in a directory | `ls projects` |
| `cd` | **c**hange **d**irectory | `cd projects/weather` |

```text
$ pwd
/home/ada
$ ls
music  projects
$ cd projects/weather
$ pwd
/home/ada/projects/weather
$ ls
README.md  data  report.py
```

### Absolute and relative paths

An **absolute path** starts with `/` and is read from the root, so it means the same thing
wherever you are: `/home/ada/projects/weather/data`. A **relative path** does not start
with `/` and is read from the working directory: if you are in `/home/ada/projects`, then
`weather/data` means `/home/ada/projects/weather/data`.

Three special names help:

| Name | Means |
|---|---|
| `.` | this directory |
| `..` | the parent directory, one level up |
| `~` | your home directory |

So from `/home/ada/projects/weather`, the path `../../music` goes up twice (to `/home/ada`)
and then into `music`. `cd ..` goes up one level; `cd` on its own, or `cd ~`, takes you
home from anywhere.

Python's `posixpath` module resolves paths with exactly the shell's rules, so you can
check your reasoning here. `join` glues a relative path onto a directory, and `normpath`
tidies away `.` and `..`:

```python run
import posixpath

cwd = "/home/ada/projects/weather"
for path in ["data", "./data/temps.csv", "..", "../../music", "/tmp", "../weather/../weather/data"]:
    full = posixpath.normpath(posixpath.join(cwd, path))
    print(f"{path:28} -> {full}")
```

Notice the `/tmp` line: joining an absolute path throws the working directory away,
because an absolute path never depends on where you are.

:::example Finding your way
**Problem.** You are in `/home/ada/projects/weather/data` and want to open
`/home/ada/music/playlist.txt`. Write the shortest relative path to it, then check it.

**Plan.** Count how many levels you must climb to reach a directory that contains both
places, then walk down.

**Solution.**

1. The two paths share `/home/ada`. From `.../weather/data` that is three levels up:
   `data` → `weather` → `projects` → `ada`. So start with `../../../`.
2. From `/home/ada`, go down into `music/playlist.txt`.
3. The relative path is `../../../music/playlist.txt`.

```python run
import posixpath
cwd = "/home/ada/projects/weather/data"
print(posixpath.normpath(posixpath.join(cwd, "../../../music/playlist.txt")))
print(posixpath.relpath("/home/ada/music/playlist.txt", cwd))   # Python can work it out too
```

**Check.** Both lines agree with our answer. The absolute path
`/home/ada/music/playlist.txt` would also work; it is longer but works from anywhere,
which is why scripts often prefer absolute paths.
:::

## Making, copying, moving and deleting

These commands create and change files. Learn them as a set:

| Command | What it does |
|---|---|
| `mkdir data` | make a new directory `data` |
| `mkdir -p a/b/c` | make a whole chain of directories (no error if they exist) |
| `touch notes.txt` | create an empty file (or update the time of an existing one) |
| `cp a.txt b.txt` | copy a file; `cp -r dir1 dir2` copies a whole directory |
| `mv a.txt b.txt` | move a file, which is also how you **rename** it |
| `mv a.txt data/` | move a file into a directory, keeping its name |
| `rm a.txt` | remove a file; `rm -r dir` removes a directory and everything in it |
| `cat file` | print a whole file |
| `head -n 5 file` | print the first 5 lines (`tail` prints the last ones) |
| `less file` | page through a long file: <kbd>Space</kbd> for the next page, <kbd>q</kbd> to quit |
| `echo text` | print the text you give it |

Here is a real session that builds a small project:

```text
$ mkdir -p weather/data
$ touch weather/report.py
$ echo "# Weather notes" > weather/README.md
$ ls -l weather
total 8
-rw-r--r-- 1 ada ada   16 Dec 15 14:38 README.md
drwxr-xr-x 2 ada ada 4096 Dec 15 14:38 data
-rw-r--r-- 1 ada ada    0 Dec 15 14:38 report.py
```

The long listing shows, from the left: the **permissions** (`d` at the very start marks a
directory; `r`, `w` and `x` mean read, write and execute), the owner, the size in bytes,
the date and the name. `report.py` has size 0 because `touch` made it empty.

Names that begin with a dot, like `.git` or `.gitignore`, are **hidden files**: plain
`ls` skips them, and `ls -a` shows them. You will meet several in the Git lessons.

:::warning `rm` is forever
There is no recycle bin on the command line. `rm` deletes immediately and permanently, and
`rm -r` deletes a whole tree without asking. Before any `rm -r`, run `pwd` and `ls` to be
sure where you are, and never type `rm -rf` followed by a path you have not read twice.
Many people use `rm -i`, which asks before each deletion. Version control (lesson 3) is
your real safety net: a file you have committed can always be brought back.
:::

You can model these operations with Python's `os` module, which asks the operating system
to do the same jobs. This block builds the project in a temporary folder and draws it as
a tree:

```python run
import os, tempfile

root = tempfile.mkdtemp()                    # a fresh, empty temporary directory
os.chdir(root)                               # like: cd root
os.makedirs("weather/data")                  # like: mkdir -p weather/data
open("weather/report.py", "w").close()       # like: touch weather/report.py
with open("weather/README.md", "w") as f:    # like: echo "# Weather notes" > weather/README.md
    f.write("# Weather notes\n")
os.rename("weather/report.py", "weather/summary.py")   # like: mv report.py summary.py

def tree(path, indent=""):
    for name in sorted(os.listdir(path)):
        full = os.path.join(path, name)
        print(indent + name + ("/" if os.path.isdir(full) else ""))
        if os.path.isdir(full):
            tree(full, indent + "    ")

print("working directory:", os.getcwd())
tree(".")
```

## Getting help and working fast

Nobody remembers every option. Professionals look things up constantly:

* `man ls` opens the **manual page** for `ls` (scroll with the arrow keys, quit with
  <kbd>q</kbd>, search with `/word`).
* `ls --help` prints a shorter summary for most programs.
* <kbd>Tab</kbd> **completes** a command or file name: type `cd pro` and press
  <kbd>Tab</kbd>, and the shell fills in `projects/`. Press it twice to see all choices.
  Tab completion saves typing *and* prevents typos.
* <kbd>↑</kbd> and <kbd>↓</kbd> walk through your **history** of earlier commands;
  <kbd>Ctrl</kbd>+<kbd>R</kbd> searches it.
* <kbd>Ctrl</kbd>+<kbd>C</kbd> stops the program that is running (useful when something
  hangs or prints forever). `clear` (or <kbd>Ctrl</kbd>+<kbd>L</kbd>) clears the screen.

When a command fails, it prints a message and sets an **exit status**: a number that is
`0` for success and anything else for failure. `echo $?` shows the status of the last
command. Scripts and tools such as Git and pytest use exit statuses to decide whether
something worked.

```text
$ ls nope
ls: cannot access 'nope': No such file or directory
$ echo $?
2
```

## Pipes and redirection

Here is the idea that makes the shell powerful. Every program has a **standard input**
(**stdin**), where it reads text, and a **standard output** (**stdout**), where it writes
text. Normally stdin is your keyboard and stdout is the screen, but the shell can
reconnect them:

| Syntax | Meaning |
|---|---|
| `cmd > file` | send stdout to `file`, **replacing** what was there |
| `cmd >> file` | send stdout to `file`, **adding** to the end |
| `cmd < file` | read stdin from `file` |

and, most important of all, the **pipe**, written with the vertical bar: in
`cmd1 | cmd2`, the stdout of `cmd1` becomes the stdin of `cmd2`.

With pipes you build big answers from small tools, each of which does one job well:

| Tool | Job |
|---|---|
| `grep word` | keep only lines containing `word` (`-c` counts them, `-i` ignores case) |
| `wc -l` | count lines (`wc -w` words, `wc -c` bytes) |
| `sort` | sort lines (`-n` numerically, `-r` in reverse) |
| `uniq -c` | collapse *adjacent* repeated lines, counting them |
| `cut -d, -f1` | keep field 1 of each line, with `,` as the separator |
| `head`, `tail` | keep the first or last lines |

:::example Which city appears most often?
**Problem.** `data/temps.csv` holds one reading per line in the form `city,temperature`.
Which city has the most readings, and what was the hottest reading?

**Plan.** Look at the data, then grow a pipeline one stage at a time, checking the output
after each stage.

**Solution.**

1. Look before you compute:

```text
$ cat data/temps.csv
Thuwal,31
Dublin,12
Kanpur,29
Dublin,14
Thuwal,33
Kanpur,30
Thuwal,31
$ wc -l data/temps.csv
7 data/temps.csv
```

2. Keep only the city column, then sort it so that equal names sit next to each other
   (`uniq` only merges *adjacent* duplicates):

```text
$ cut -d, -f1 data/temps.csv | sort
Dublin
Dublin
Kanpur
Kanpur
Thuwal
Thuwal
Thuwal
```

3. Count each run of equal lines, then sort the counts numerically, largest first:

```text
$ cut -d, -f1 data/temps.csv | sort | uniq -c | sort -rn
      3 Thuwal
      2 Kanpur
      2 Dublin
```

4. For the hottest reading, sort numerically on field 2 (`-t,` sets the separator,
   `-k2` picks the field) and keep the last line:

```text
$ sort -t, -k2 -n data/temps.csv | tail -n 1
Thuwal,33
```

**Check.** Counting by eye in the file: Thuwal appears 3 times, Dublin and Kanpur twice
each, and the largest number is 33. The same pipeline works unchanged on a file of ten
million lines, which is the point.
:::

You can model a pipeline in Python: each stage takes a list of lines and returns a new
list, and the "pipe" is just feeding one stage's result into the next.

```python run
lines = ["Thuwal,31", "Dublin,12", "Kanpur,29", "Dublin,14", "Thuwal,33", "Kanpur,30", "Thuwal,31"]

def cut_field1(lines):            # cut -d, -f1
    return [line.split(",")[0] for line in lines]

def uniq_c(lines):                # uniq -c : count runs of ADJACENT equal lines
    out = []
    for line in lines:
        if out and out[-1][1] == line:
            out[-1][0] += 1
        else:
            out.append([1, line])
    return out

print("uniq -c without sort:", uniq_c(cut_field1(lines)))
print("uniq -c after sort:  ", uniq_c(sorted(cut_field1(lines))))
```

The first line shows why `sort` comes before `uniq -c`: without it, `uniq` only merges
neighbours, and every city looks like it appears once.

:::warning Common mistakes
1. **`>` when you meant `>>`.** `echo note > log.txt` wipes `log.txt` first. Worse,
   `sort data.csv > data.csv` empties `data.csv` *before* `sort` reads it, because the
   shell opens the output file first. Write to a new file instead.
2. **Spaces in names.** `cd My Documents` passes two arguments. Quote it,
   `cd "My Documents"`, or press <kbd>Tab</kbd> and let the shell add the quoting. Better
   still, never put spaces in file names you create: use `my_documents`.
3. **Forgetting where you are.** Most "No such file or directory" errors are relative paths
   read from the wrong working directory. Run `pwd` and `ls` and read the path again.
4. **Typing Python into the shell, or shell into Python.** `print("hi")` at a `$` prompt
   gives a shell syntax error; `ls` at Python's `>>>` prompt gives `NameError`. Look at the
   prompt before you type. Lesson 2 has more on this.
5. **`uniq` without `sort`.** It merges only adjacent lines, so the counts come out wrong
   with no error message.
6. **Case.** On Linux, `Data.csv` and `data.csv` are different files, just as `print` and
   `Print` are different in Python. (macOS and Windows usually ignore case in file names,
   which causes surprises when code moves to a Linux server.)
:::

## Going deeper

:::aside The Unix philosophy and shell scripts
The shell's design goes back to the Unix operating system built at Bell Labs in the 1970s.
Doug McIlroy, who proposed the pipe, summarised the philosophy as: write programs that do
one thing and do it well, write programs that work together, and use text as the universal
interface. That is why `sort` knows nothing about cities and `uniq` knows nothing about
sorting, yet together they answer questions their authors never imagined.

A file of shell commands is a **shell script**. Save these lines as `count.sh`, then run
`bash count.sh`, and you have a reusable tool:

```bash
#!/bin/bash
# Count readings per city in every CSV file in the data directory.
cat data/*.csv | cut -d, -f1 | sort | uniq -c | sort -rn
```

The `*` is a **glob**: the shell replaces `data/*.csv` with every matching file name before
`cat` runs. The first line, called a **shebang**, says which program runs the script.
Shell scripts are wonderful for gluing commands together; once one grows past a screenful
or needs real logic, rewrite it in Python. MIT's *The Missing Semester of Your CS
Education* lecture notes are an excellent next step.
:::

:::quiz Quick check
- q: "You are in `/home/ada/projects`. Which directory does `cd ../music` take you to?"
  options: ["`/home/ada/projects/music`", "`/home/ada/music`", "`/home/music`", "`/music`"]
  answer: B
  solution: |
    1. `..` means the parent of the working directory: the parent of `/home/ada/projects` is `/home/ada`.
    2. Then `music` goes down into `/home/ada/music`.
    3. A forgets the `..`; C goes up two levels; D treats the path as absolute, but it does not start with `/`. So **B**.
- q: "What does `ls -l data` do?"
  options: ["Lists the directory `data` in long format", "Lists a directory called `-l`", "Deletes `data`", "Shows the line count of `data`"]
  answer: A
  solution: |
    1. The program is `ls` (list). `-l` starts with a dash, so it is an option: long format.
    2. `data` is the argument: what to list.
    3. So **A**. B would need `ls -- -l`; nothing here deletes (C), and counting lines is `wc -l` (D).
- q: "A file `log.txt` holds 10 lines. You run `echo done > log.txt`. How many lines does it hold now?"
  options: ["11", "10", "1", "0"]
  answer: C
  solution: |
    1. A single `>` **replaces** the file's contents with the command's output.
    2. `echo done` outputs one line, `done`.
    3. So the file now holds **1** line. To add a line and get 11, use `>>`.
- q: "Which pipelines print how many lines of `temps.csv` contain `Dublin`? Select all that apply."
  type: multi
  options: ["`grep Dublin temps.csv | wc -l`", "`grep -c Dublin temps.csv`", "`wc -l temps.csv | grep Dublin`", "`cat temps.csv | grep Dublin | wc -l`"]
  answer: [A, B, D]
  solution: |
    1. A: `grep` keeps the Dublin lines, `wc -l` counts them. Correct.
    2. B: `grep -c` counts the matching lines itself. Correct.
    3. C: `wc -l` outputs one line such as `7 temps.csv`, and searching that for `Dublin` finds nothing. Wrong order.
    4. D: `cat` sends the file into the pipe; then the same as A. Correct (the `cat` is unnecessary but harmless).
    5. So **A, B and D**.
- q: "Why does `cut -d, -f1 temps.csv | uniq -c` give wrong counts for unsorted data?"
  options: ["`uniq` only merges repeated lines that are next to each other", "`cut` loses the first field", "`uniq -c` counts characters, not lines", "Pipes reorder lines at random"]
  answer: A
  solution: |
    1. `uniq` compares each line only with the one before it.
    2. In unsorted data, equal city names are scattered, so each run has length 1 and is counted separately.
    3. Sorting first puts equal lines together. So **A**. `cut -f1` keeps field 1 (B is false), `uniq -c` counts lines (C is false), and pipes preserve order (D is false).
:::

## Exercises

:::exercise [easy] Name the command
Write the command (as a string) that does each job. Use the commands from this lesson.

1. `c1`: show the full path of the directory you are in.
2. `c2`: list the files in the current directory, including hidden ones.
3. `c3`: make a directory called `results`.
4. `c4`: count the lines in `temps.csv`.
5. `c5`: rename `draft.txt` to `final.txt`.

```python starter
c1 = ""
c2 = ""
c3 = ""
c4 = ""
c5 = ""
```

```python tests
def _norm(s):
    return " ".join(s.split())
assert _norm(c1) == "pwd", f"c1: the command that prints the working directory is 'pwd', you wrote {c1!r}"
assert _norm(c2) in {"ls -a", "ls -la", "ls -al", "ls -A", "ls --all", "ls -l -a", "ls -a -l"}, f"c2: list with hidden files needs ls with the -a option, you wrote {c2!r}"
assert _norm(c3) in {"mkdir results", "mkdir -p results"}, f"c3: you wrote {c3!r}"
assert _norm(c4) in {"wc -l temps.csv", "wc -l < temps.csv", "cat temps.csv | wc -l"}, f"c4: you wrote {c4!r}"
assert _norm(c5) == "mv draft.txt final.txt", f"c5: renaming is moving: mv OLD NEW. You wrote {c5!r}"
```

:::solution
```python
c1 = "pwd"
c2 = "ls -a"
c3 = "mkdir results"
c4 = "wc -l temps.csv"
c5 = "mv draft.txt final.txt"
```
`pwd` prints the working directory. Hidden files start with a dot and need `ls -a`
(`ls -la` adds the long format). `mkdir` makes directories. `wc -l` counts lines.
There is no separate "rename" command: `mv` moves a file to a new name, and moving within
the same directory is renaming.
:::
:::

:::exercise [easy] Where does it lead?
You are in `/home/ada/projects/weather`. Write the **absolute** path that each relative
path refers to, working it out by hand.

1. `p1`: `data/temps.csv`
2. `p2`: `..`
3. `p3`: `../../music`
4. `p4`: `./data/../report.py`

```python starter
p1 = ""
p2 = ""
p3 = ""
p4 = ""
```

```python tests
import posixpath as _pp
_cwd = "/home/ada/projects/weather"
for _name, _rel, _ans in [("p1", "data/temps.csv", p1), ("p2", "..", p2), ("p3", "../../music", p3), ("p4", "./data/../report.py", p4)]:
    _want = _pp.normpath(_pp.join(_cwd, _rel))
    assert _ans.rstrip("/") == _want, f"{_name}: {_rel!r} from {_cwd} is {_want}, you wrote {_ans!r}"
```

:::solution
```python
p1 = "/home/ada/projects/weather/data/temps.csv"
p2 = "/home/ada/projects"
p3 = "/home/ada/music"
p4 = "/home/ada/projects/weather/report.py"
```
1. A relative path is glued onto the working directory.
2. `..` removes the last step.
3. Two `..` remove two steps, reaching `/home/ada`, then `music` is added.
4. `.` changes nothing; `data/..` goes into `data` and straight back out, so the path is
   just `report.py` in the working directory.
:::
:::

:::exercise [medium] Predict the pipeline
`scores.txt` contains these six lines:

```text
ana 72
ben 90
ana 85
cai 64
ben 90
dev 77
```

Predict the output of each command **as a number or string**, without running anything.

1. `n1`: the number printed by `wc -l < scores.txt`
2. `n2`: the number printed by `grep -c ben scores.txt`
3. `s3`: the single line printed by `sort -k2 -n scores.txt | head -n 1`
4. `n4`: the number printed by `cut -d' ' -f1 scores.txt | sort | uniq | wc -l`

```python starter
n1 = 0
n2 = 0
s3 = ""
n4 = 0
```

```python tests
_lines = ["ana 72", "ben 90", "ana 85", "cai 64", "ben 90", "dev 77"]
assert n1 == len(_lines), f"n1: wc -l counts lines; the file has {len(_lines)}, you wrote {n1}"
assert n2 == sum("ben" in l for l in _lines), f"n2: grep -c counts matching lines, you wrote {n2}"
assert s3.strip() == min(_lines, key=lambda l: int(l.split()[1])), f"s3: sorting numerically on field 2 puts the smallest score first, you wrote {s3!r}"
assert n4 == len(set(l.split()[0] for l in _lines)), f"n4: sort | uniq keeps one copy of each name; how many different names are there? You wrote {n4}"
```

:::hint
For `n4`, follow the data through each stage: `cut` keeps the names, `sort` groups equal
names, `uniq` (without `-c`) keeps one copy of each, and `wc -l` counts what is left.
:::

:::solution
```python
n1 = 6
n2 = 2
s3 = "cai 64"
n4 = 4
```
1. Six lines in the file, so `wc -l` prints 6.
2. Two lines contain `ben`.
3. Sorting numerically on the second field puts 64 first: `cai 64`.
4. The names are ana, ben, ana, cai, ben, dev; sorted and de-duplicated they are ana, ben,
   cai, dev: four lines. This `sort | uniq | wc -l` pipeline is the classic way to count
   distinct values.
:::
:::

:::exercise [medium] A path resolver
Write a function `resolve(cwd, path, home)` that returns the absolute path the shell would
use for `path` when the working directory is `cwd` and the home directory is `home`. It
must handle absolute paths, relative paths, `.`, `..` and a leading `~`. Use `posixpath`.

```python starter
import posixpath

def resolve(cwd, path, home):
    # your code here
    pass
```

```python tests
assert resolve("/home/ada", "projects", "/home/ada") == "/home/ada/projects"
assert resolve("/home/ada/projects", "../music", "/home/ada") == "/home/ada/music"
assert resolve("/home/ada/projects", "/tmp/x", "/home/ada") == "/tmp/x", "an absolute path ignores the working directory"
assert resolve("/var/log", "~", "/home/ada") == "/home/ada", "~ alone is the home directory"
assert resolve("/var/log", "~/notes/./todo.txt", "/home/ada") == "/home/ada/notes/todo.txt", "~/... starts from home"
assert resolve("/", "..", "/home/ada") == "/", "the root has no parent: .. at / stays at /"
assert resolve("/a/b", "c/../../d", "/home/ada") == "/a/d"
```

:::hint
Deal with `~` first: if `path` is exactly `"~"` or starts with `"~/"`, replace the `~`
with `home`. After that, `posixpath.join(cwd, path)` followed by `posixpath.normpath`
does the rest, including absolute paths.
:::

:::solution
```python
import posixpath

def resolve(cwd, path, home):
    if path == "~" or path.startswith("~/"):
        path = home + path[1:]
    return posixpath.normpath(posixpath.join(cwd, path))
```
`home + path[1:]` swaps the leading `~` for the home directory: `"~/notes"` becomes
`"/home/ada/notes"`. That result is absolute, and `posixpath.join` discards `cwd` whenever
the second part is absolute, exactly like the shell. `normpath` then removes `.` and
collapses `x/..`; at the root, `..` stays at `/`, as it does in a real shell.
:::
:::

:::exercise [hard] Follow a sequence of `cd` commands
Write `final_dir(start, commands, home)`. `start` is the starting working directory and
`commands` is a list of strings, each one of:

* `"cd"` on its own: go to `home`;
* `"cd -"`: go back to the previous working directory (the one before the last `cd`);
* `"cd PATH"`: go to `PATH`, which may be absolute, relative or start with `~`.

Return the working directory after all the commands. You may reuse `resolve` from the
previous exercise (it is repeated in the starter).

```python starter
import posixpath

def resolve(cwd, path, home):
    if path == "~" or path.startswith("~/"):
        path = home + path[1:]
    return posixpath.normpath(posixpath.join(cwd, path))

def final_dir(start, commands, home):
    # your code here
    pass
```

```python tests
H = "/home/ada"
assert final_dir("/tmp", [], H) == "/tmp", "no commands: stay where you started"
assert final_dir("/tmp", ["cd"], H) == H, "plain cd goes home"
assert final_dir(H, ["cd projects", "cd weather", "cd ../.."], H) == H
assert final_dir(H, ["cd /etc", "cd -"], H) == H, "cd - returns to where you were before"
assert final_dir(H, ["cd /etc", "cd /var", "cd -", "cd -"], H) == "/var", "cd - twice swaps back and forth"
assert final_dir("/var/log", ["cd ~/music", "cd ../projects"], H) == "/home/ada/projects"
```

:::hint
Keep two variables: `cwd` and `previous`. For every command, first work out the new
directory, then set `previous = cwd` and `cwd = new`. For `cd -`, the new directory is
`previous`. Split each command with `.split(maxsplit=1)` to separate `cd` from its argument.
:::

:::solution
```python
import posixpath

def resolve(cwd, path, home):
    if path == "~" or path.startswith("~/"):
        path = home + path[1:]
    return posixpath.normpath(posixpath.join(cwd, path))

def final_dir(start, commands, home):
    cwd = start
    previous = start
    for command in commands:
        parts = command.split(maxsplit=1)
        if len(parts) == 1:              # plain "cd"
            new = home
        elif parts[1] == "-":            # "cd -"
            new = previous
        else:
            new = resolve(cwd, parts[1], home)
        previous, cwd = cwd, new
    return cwd
```
The key detail is the order of updates: `previous` must take the *old* `cwd` before `cwd`
changes, which the tuple assignment `previous, cwd = cwd, new` does in one step. That is
also why two `cd -` in a row swap back and forth, as they do in bash.
:::
:::

:::exercise [hard] Counting, the `uniq -c` way
Write `count_values(lines)` that returns what
`sort | uniq -c | sort -rn` reports, as a list of `(count, value)` tuples: largest count
first, and, for equal counts, values in **alphabetical** order (this makes the answer
predictable; real `sort -rn` breaks ties in *reverse* order, which is why the shell
example above printed Kanpur before Dublin). Do it the way the shell does: sort the lines,
then count runs of equal neighbours. Don't use `collections.Counter`.

```python starter
def count_values(lines):
    # 1. sort the lines
    # 2. count runs of equal adjacent lines (uniq -c)
    # 3. sort by count, largest first, ties alphabetical
    pass
```

```python tests
assert count_values([]) == [], "no lines, no counts"
assert count_values(["a"]) == [(1, "a")]
cities = ["Thuwal", "Dublin", "Kanpur", "Dublin", "Thuwal", "Kanpur", "Thuwal"]
assert count_values(cities) == [(3, "Thuwal"), (2, "Dublin"), (2, "Kanpur")], f"got {count_values(cities)}"
assert count_values(["b", "a", "b", "a", "c"]) == [(2, "a"), (2, "b"), (1, "c")]
assert count_values(["x", "y", "x"]) == [(2, "x"), (1, "y")], "equal lines that are not adjacent must still be counted together"
```

:::hint
After sorting, walk through the lines keeping a list of `[count, value]` pairs: if the
line equals the value of the last pair, add one to its count; otherwise start a new pair
with count 1. For the final sort, `sorted(pairs, key=lambda p: (-p[0], p[1]))` puts the
largest counts first and breaks ties alphabetically.
:::

:::solution
```python
def count_values(lines):
    runs = []
    for line in sorted(lines):
        if runs and runs[-1][1] == line:
            runs[-1][0] += 1
        else:
            runs.append([1, line])
    return [(c, v) for c, v in sorted(runs, key=lambda p: (-p[0], p[1]))]
```
Sorting first puts equal lines next to each other, so one pass that compares each line
with the previous run is enough: that is exactly how `uniq` works, and why `uniq` needs
sorted input. Negating the count in the sort key gives "largest first" while the value
still sorts alphabetically.
:::
:::

:::exercise [hard] Model `>` and `>>`
Model a tiny file system as a dictionary from file names to their contents. Write
`run(fs, command)` that handles two command shapes and changes `fs` in place:

* `echo TEXT > FILE` sets `FILE`'s contents to `TEXT` followed by a newline;
* `echo TEXT >> FILE` adds `TEXT` and a newline to the end of `FILE` (creating it if needed).

`TEXT` is everything between `echo ` and the redirection, with surrounding spaces removed.

```python starter
def run(fs, command):
    # your code here
    pass
```

```python tests
fs = {}
run(fs, "echo first > log.txt")
assert fs == {"log.txt": "first\n"}, f"got {fs}"
run(fs, "echo second >> log.txt")
assert fs["log.txt"] == "first\nsecond\n", "'>>' appends"
run(fs, "echo fresh start > log.txt")
assert fs["log.txt"] == "fresh start\n", "'>' replaces the whole file"
run(fs, "echo new >> other.txt")
assert fs["other.txt"] == "new\n", "'>>' creates a missing file"
assert fs["log.txt"] == "fresh start\n", "other files are unchanged"
```

:::hint
Check for `">>"` **before** `">"`, because a string containing `>>` also contains `>`.
`command.split(">>", 1)` gives the part before and after the redirection; strip both
parts, and remove the leading `echo` from the first.
:::

:::solution
```python
def run(fs, command):
    if ">>" in command:
        left, name = command.split(">>", 1)
        append = True
    else:
        left, name = command.split(">", 1)
        append = False
    text = left.strip()[len("echo"):].strip()
    name = name.strip()
    if append:
        fs[name] = fs.get(name, "") + text + "\n"
    else:
        fs[name] = text + "\n"
```
The order of the checks matters: testing for `>` first would split `a >> b` at the first
`>` and treat the second `>` as part of the file name. `fs.get(name, "")` gives an empty
file when appending to one that does not exist yet, just as the shell creates it.
:::
:::

:::summary
- A **terminal** shows text; the **shell** (bash, zsh) reads and runs your commands. A command is a program name followed by **arguments**; arguments starting with `-` are **options**.
- Files form a **tree** from the root `/`. `pwd` shows where you are, `ls` lists, `cd` moves. **Absolute** paths start with `/`; **relative** paths start from the working directory; `.` is here, `..` is the parent and `~` is home.
- `mkdir`, `touch`, `cp`, `mv` (also renames), `rm`, `cat`, `head`, `less` and `echo` create, change and view files. `rm` is permanent.
- `man` and `--help` explain commands; <kbd>Tab</kbd> completes, <kbd>↑</kbd> recalls history, <kbd>Ctrl</kbd>+<kbd>C</kbd> stops a program. Exit status 0 means success.
- `>` replaces a file, `>>` appends, and `|` pipes one program's output into the next. Small tools such as `grep`, `cut`, `sort`, `uniq -c` and `wc -l` combine into powerful one-line answers.
:::
