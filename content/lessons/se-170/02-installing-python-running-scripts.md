---
title: "Installing Python and running scripts"
minutes: 60
objectives:
  - "Install Python on your own computer and check which version and which copy you are running"
  - "Explain how the shell finds programs through the `PATH` variable"
  - "Run Python three ways: the interactive prompt, a script file and an editor"
  - "Write scripts that read command-line arguments and report success or failure with an exit status"
  - "Create a virtual environment, install packages into it and record them in `requirements.txt`"
---

So far your Python has run inside this web page. That is perfect for learning, but real
programs need more: they read files on your disk, run for hours, use libraries such as
NumPy, and are run by other people on other machines. The moment you install Python
yourself, you meet a famous message from a teammate: *"It works on my machine."* Their
code runs for them and crashes for you, because you have a different version of Python,
or a different copy of a library, or you ran it a different way. This lesson shows you
how to set up Python so that never happens to you, and how to turn your code into a
proper script that anyone can run from the command line.

## What "installing Python" means

Python code is run by a program called the **Python interpreter** (you met it in
found-101). Installing Python means putting that program, plus its **standard library**
of modules such as `math` and `random`, on your computer. Python is free and open source.

Python has **versions** such as 3.12 and 3.13. The first number is the major version: all
modern code is Python **3**. Python 2 reached its end of life in 2020, so ignore old
tutorials that write `print "hi"`. The second number is the minor version; a new one comes
out every October, and code written for 3.10 almost always runs on 3.13 but not always
the other way round. Use any supported version, ideally a recent one.

| System | Recommended way to install |
|---|---|
| **Windows** | The official installer from the Python website. On its first screen, **tick "Add python.exe to PATH"**. Alternatively, `winget install Python.Python.3.13` in a terminal, or the Microsoft Store. |
| **macOS** | The official installer from the Python website, or, if you use the Homebrew package manager, `brew install python`. |
| **Linux** | Python 3 is usually already there. On Ubuntu or Debian, add the extras with `sudo apt install python3 python3-pip python3-venv`. |

Then open a **new** terminal (an old one won't see the new installation) and check:

```text
$ python3 --version
Python 3.13.1
```

Your number will differ; that is fine. On Windows the command is often `python` or the
**Python launcher** `py` instead of `python3`:

```text
> py --version
Python 3.13.1
```

:::note Other ways you will hear about
Scientists often use **conda** (from the Anaconda or Miniforge distributions), which
installs Python together with compiled scientific libraries. A newer tool, **uv**, installs
Python versions and packages very quickly. Both are good; they are different routes to the
same place. In this course we stick to plain Python with `venv` and `pip`, which work
everywhere and which every other tool builds on.
:::

## How the shell finds programs: `PATH`

When you type `python3`, how does the shell know which program to run? It reads an
**environment variable**: a named setting that every program started from the shell can
see. The important one here is **`PATH`**, a list of directories separated by `:`
(`;` on Windows). The shell looks in each directory in order and runs the **first**
matching program it finds.

```text
$ echo $PATH
/usr/local/bin:/usr/bin:/bin
$ which python3
/usr/local/bin/python3
$ which -a python3
/usr/local/bin/python3
/usr/bin/python3
```

`which` tells you which file the shell will run; `which -a` lists every match on `PATH`.
Here there are **two** copies of Python, and the one in `/usr/local/bin` wins because its
directory comes first. (On Windows, `where python` does the same job.) Many computers have
several Pythons, which is the root of most "but I installed it!" problems. Python can tell
you exactly which copy is running:

```python run
import sys
print("This interpreter is:", sys.executable or "(inside the browser, there is no file)")
print("Version:", sys.version.split()[0])
print("Version as a tuple:", sys.version_info[:3])
```

Here is the shell's search, modelled in Python. Each directory maps to the set of
programs in it:

```python run
PATH = "/usr/local/bin:/usr/bin:/bin"
disk = {
    "/usr/local/bin": {"python3", "pip3"},
    "/usr/bin": {"python3", "git", "ls"},
    "/bin": {"ls", "cat", "bash"},
}

def which(program):
    for directory in PATH.split(":"):
        if program in disk.get(directory, set()):
            return directory + "/" + program
    return None                      # the shell would say: command not found

for p in ["python3", "git", "cat", "rustc"]:
    print(f"{p:8} -> {which(p)}")
```

:::example "I installed it, but Python can't find it"
**Problem.** Lin types `pip install requests`, sees `Successfully installed requests`, then
runs `python3 fetch.py` and gets `ModuleNotFoundError: No module named 'requests'`.
What went wrong, and how should Lin install packages so it cannot happen?

**Plan.** A package is installed *into one particular Python*. Find out which Python
`pip` belongs to and which Python ran the script.

**Solution.**

1. Ask each command where it lives:

```text
$ which pip
/usr/bin/pip
$ pip --version
pip 24.0 from /usr/lib/python3/dist-packages/pip (python 3.12)
$ which python3
/usr/local/bin/python3
$ python3 --version
Python 3.13.1
```

2. The `pip` on `PATH` belongs to Python 3.12 in `/usr/bin`, but `python3` is the 3.13 in
   `/usr/local/bin`. The package went into 3.12; the script ran on 3.13, which has never
   heard of it.
3. The cure is to run pip *through* the Python you mean, with `-m` ("run this module"):

```text
$ python3 -m pip install requests
```

**Check.** `python3 -m pip --version` now names the same Python as `python3 --version`,
and the import works. Make `python3 -m pip` (or `py -m pip` on Windows) a habit. Even
better, use a virtual environment (below), where `python` and `pip` always match.
:::

## Three ways to run Python

**1. The interactive prompt.** Type `python3` on its own and you get Python's
**REPL** (Read, Evaluate, Print, Loop), with the prompt `>>>`. It runs each line as soon
as you press <kbd>Enter</kbd> and shows the value of expressions automatically, which makes
it a superb calculator and experiment pad. Leave with `exit()` or
<kbd>Ctrl</kbd>+<kbd>D</kbd> (<kbd>Ctrl</kbd>+<kbd>Z</kbd> then <kbd>Enter</kbd> on Windows).

```text
$ python3
Python 3.13.1 (main, Dec  3 2024, 17:59:52) [Clang 16.0.0] on darwin
Type "help", "copyright", "credits" or "license" for more information.
>>> 2 ** 10
1024
>>> name = "Ada"
>>> name.upper()
'ADA'
>>> exit()
$
```

**2. A script.** A **script** is a file of Python code, by convention ending in `.py`.
Write it in an editor, save it, and run it from the shell by giving its path to Python:

```text
$ python3 hello.py
Hello, world!
```

The script runs from top to bottom and then Python exits. Nothing is shown automatically:
in a script you need `print` to see values. Variables vanish when the script ends.

**3. An editor or IDE.** A **code editor** is a text editor built for code: it colours the
syntax, shows errors as you type and completes names. An **IDE** (integrated development
environment) adds a debugger, test runner and terminal in one window. Popular choices are
**VS Code** (free, any language, add the Python extension), **PyCharm** (a Python-specific
IDE; the Community edition is free) and terminal editors such as **nano** (simple) and
**Vim** (powerful, steep to learn; to quit, press <kbd>Esc</kbd> then type `:q` and
<kbd>Enter</kbd>). When you press an editor's **Run** button, it simply runs
`python your_file.py` in a terminal for you, using whichever interpreter you selected; in
VS Code, check it with the "Python: Select Interpreter" command.

| You see the prompt | You are talking to | Type things like |
|---|---|---|
| `$`, `%` or `>` | the **shell** | `ls`, `cd data`, `python3 hello.py` |
| `>>>` | **Python** | `2 + 3`, `import math`, `print("hi")` |

## Scripts that take arguments

A good script does not make you edit its code to change its input. Instead, it reads
**command-line arguments**: the words you type after the script's name. Python puts them in
the list `sys.argv` (argument vector). `sys.argv[0]` is the script's own name; the
arguments start at `sys.argv[1]`, and **every one is a string**.

```python
# greet.py
import sys

print("sys.argv is", sys.argv)
name = sys.argv[1]
times = int(sys.argv[2])          # arguments are strings: convert numbers yourself
for _ in range(times):
    print("Hello,", name)
```

```text
$ python3 greet.py Ada 2
sys.argv is ['greet.py', 'Ada', '2']
Hello, Ada
Hello, Ada
$ python3 greet.py
sys.argv is ['greet.py']
Traceback (most recent call last):
  File "greet.py", line 4, in <module>
    name = sys.argv[1]
           ~~~~~~~~^^^
IndexError: list index out of range
$ echo $?
1
```

The crash also set the exit status to 1, so the shell (and any script that ran this one)
knows it failed. A friendlier script checks its arguments, prints a **usage** message to
**standard error** (`sys.stderr`, the second output stream, meant for messages rather than
results, so that `>` does not capture them) and exits with a non-zero status of its own
choosing through `sys.exit`.

### The `main` function and `__name__`

Professional scripts put their work in a function, usually called `main`, and end with
two lines that every Python programmer recognises:

```python run
import sys

def main(argv):
    if len(argv) != 2:
        print("usage: square.py NUMBER", file=sys.stderr)
        return 2                      # 2 is the usual status for "used wrongly"
    x = float(argv[1])
    print(x * x)
    return 0                          # 0 means success

if __name__ == "__main__":
    # In a real script this line would be:  sys.exit(main(sys.argv))
    # Here in the browser we call main with lists that imitate sys.argv:
    print("status:", main(["square.py", "7"]))
    print("status:", main(["square.py"]))
```

Python sets the variable `__name__` to `"__main__"` in the file you run directly, but to
the module's name when the file is **imported** by another file. So the `if` block runs
only when the file is used as a script, and a test file (lesson 6) can `import` the
file's functions without starting the program. Passing `argv` into `main` instead of
reading `sys.argv` inside it also makes `main` easy to test, as you just saw.

For anything beyond one or two arguments, use the standard library's **`argparse`**. You
describe the arguments; it parses them, converts types, writes the `--help` text and
reports mistakes:

:::example A temperature converter with `argparse`
**Problem.** Write `convert.py` so that `python3 convert.py 100` prints the temperature in
Fahrenheit, `python3 convert.py 98.6 --to c` converts the other way, and bad input gives
a helpful message instead of a traceback.

**Plan.** One **positional** argument (the value, a float) and one **optional** argument,
`--to`, limited to `c` or `f`. Let `argparse` handle the errors.

**Solution.**

```python run
import argparse

def c_to_f(c):
    return c * 9 / 5 + 32

def f_to_c(f):
    return (f - 32) * 5 / 9

def main(argv=None):
    parser = argparse.ArgumentParser(prog="convert.py", description="Convert a temperature.")
    parser.add_argument("value", type=float, help="the temperature to convert")
    parser.add_argument("--to", choices=["c", "f"], default="f",
                        help="the scale to convert to (default: f)")
    args = parser.parse_args(argv)    # argv=None means: read sys.argv[1:]
    if args.to == "f":
        print(f"{args.value} C = {c_to_f(args.value):.1f} F")
    else:
        print(f"{args.value} F = {f_to_c(args.value):.1f} C")

# Imitate three command lines (in a real file: if __name__ == "__main__": main())
main(["100"])
main(["98.6", "--to", "c"])
main(["-40", "--to", "f"])
```

Saved as a file and run in a terminal, it behaves like this:

```text
$ python3 convert.py --help
usage: convert.py [-h] [--to {c,f}] value

Convert a temperature.

positional arguments:
  value       the temperature to convert

options:
  -h, --help  show this help message and exit
  --to {c,f}  the scale to convert to (default: f)
$ python3 convert.py hot
usage: convert.py [-h] [--to {c,f}] value
convert.py: error: argument value: invalid float value: 'hot'
$ echo $?
2
```

**Check.** 100 °C is 212 °F, 98.6 °F is 37 °C and −40 is the same on both scales, all as
printed. We wrote no `--help` text and no error handling ourselves, yet both are there.
:::

## Virtual environments and packages

Python's standard library is large, but most projects also use **packages** written by
others, such as `numpy` or `requests`, downloaded from the **Python Package Index (PyPI)**
with **pip**, Python's package installer. If every project installs into the same Python,
they soon clash: project A needs version 1 of a library, project B needs version 2.

A **virtual environment** solves this. It is a folder, by convention named `.venv` inside
your project, holding a private copy of the `python` command and its own empty set of
packages. Each project gets its own.

```text
$ cd weather
$ python3 -m venv .venv               # create it (once per project)
$ source .venv/bin/activate           # activate it (macOS and Linux)
(.venv) $ which python
/home/ada/weather/.venv/bin/python
(.venv) $ python -m pip install requests
Successfully installed certifi-2024.8.30 charset-normalizer-3.4.0 idna-3.10 requests-2.32.3 urllib3-2.2.3
(.venv) $ python -m pip freeze > requirements.txt
(.venv) $ cat requirements.txt
certifi==2024.8.30
charset-normalizer==3.4.0
idna==3.10
requests==2.32.3
urllib3==2.2.3
(.venv) $ deactivate
$
```

On Windows, activate with `.venv\Scripts\activate` instead. While the environment is
active, the prompt starts with `(.venv)` and `python` and `pip` mean the environment's own
copies, so the mismatch in the worked example above cannot happen. Installing `requests`
also pulled in the four packages it depends on: its **dependencies**.

`pip freeze` lists every installed package with its exact version, and the file
`requirements.txt` records them. Someone else (or you, on a new laptop) rebuilds the
same environment with:

```text
$ python3 -m venv .venv
$ source .venv/bin/activate
(.venv) $ python -m pip install -r requirements.txt
```

That is the cure for "it works on my machine": the *recipe* for the environment travels
with the code, while the `.venv` folder itself is never shared or put in version control,
because it is large and specific to one computer.

```python run
import sys
# Inside a virtual environment, sys.prefix points at the .venv folder
# while sys.base_prefix still points at the Python it was made from.
print("prefix:     ", sys.prefix)
print("base_prefix:", sys.base_prefix)
print("in a virtual environment?", sys.prefix != sys.base_prefix)
```

:::warning Common mistakes
1. **Typing shell commands at `>>>`.** `pip install numpy` or `python3 hello.py` inside the
   Python prompt gives `SyntaxError`. Leave the REPL with `exit()` first. The reverse,
   typing Python at `$`, gives shell errors such as `bash: syntax error near unexpected token`.
2. **Two Pythons, one pip.** Use `python3 -m pip` (or `py -m pip`), or work in an
   activated virtual environment, so packages go where your code runs.
3. **Forgetting to activate.** A new terminal window starts with no environment active.
   If an import that worked yesterday fails today, look for `(.venv)` in the prompt.
4. **Using `sudo pip install`.** Installing into the system's Python with administrator
   rights can break tools your operating system depends on. Use a virtual environment.
5. **Naming your script after a module.** A file called `random.py` or `math.py` in your
   folder is imported *instead of* the standard module, with baffling errors. Choose
   names like `dice_game.py`.
6. **Forgetting that arguments are strings.** `sys.argv[2] * 2` with the argument `3`
   gives `"33"`, not `6`. Convert with `int` or `float`, or let `argparse` do it with
   `type=`.
7. **Committing `.venv`.** It holds thousands of files that only work on your machine.
   Commit `requirements.txt` instead (lesson 3 shows how to make Git ignore `.venv`).
:::

:::quiz Quick check
- q: "You type `python3 report.py data.csv --verbose`. What is `sys.argv`?"
  options: ["`['data.csv', '--verbose']`", "`['python3', 'report.py', 'data.csv', '--verbose']`", "`['report.py', 'data.csv', '--verbose']`", "`'report.py data.csv --verbose'`"]
  answer: C
  solution: |
    1. `sys.argv[0]` is the script's path, `report.py`. The name of the interpreter, `python3`, is not included (so B is wrong).
    2. Every following word becomes one string in the list: `'data.csv'` and `'--verbose'`.
    3. A forgets element 0, and D is a single string rather than a list. So **C**.
- q: "`which -a python3` prints `/opt/py/bin/python3` and then `/usr/bin/python3`. Which one runs when you type `python3`?"
  options: ["`/usr/bin/python3`, because system programs always win", "`/opt/py/bin/python3`, because its directory comes first on `PATH`", "Whichever is the newer version", "Both, one after the other"]
  answer: B
  solution: |
    1. The shell searches the directories on `PATH` in order and runs the **first** match.
    2. `which -a` lists matches in that same order, so the first line is what runs.
    3. The shell does not prefer system folders (A) or compare versions (C), and runs one program (D). So **B**.
- q: "Why do scripts end with `if __name__ == \"__main__\": main()`?"
  options: ["Because Python cannot run a file without a `main` function", "To make the script run faster", "To activate the virtual environment", "So the program runs when the file is executed directly, but not when it is imported"]
  answer: D
  solution: |
    1. Python sets `__name__` to `"__main__"` only in the file being run directly.
    2. When another file (such as a test file) imports it, `__name__` is the module name, so `main()` is not called and the import has no side effects.
    3. Python needs no `main` function at all (A is false), the check has no effect on speed (B), and environments are activated in the shell (C). So **D**.
- q: "Which of these are good reasons to use a virtual environment? Select all that apply."
  type: multi
  options: ["It makes your code run faster", "Two projects can depend on different versions of the same package", "`python` and `pip` are guaranteed to refer to the same interpreter while it is active", "Together with `requirements.txt`, it lets others rebuild the same set of packages"]
  answer: [B, C, D]
  solution: |
    1. A: the interpreter is the same program; there is no speed benefit. False.
    2. B: each environment has its own packages, so versions cannot clash. True.
    3. C: activating it puts its own `python` and `pip` first on `PATH`. True.
    4. D: `pip freeze > requirements.txt` records versions and `pip install -r` reinstalls them. True.
    5. So **B, C and D**.
:::

## Exercises

:::exercise [easy] Shell or Python?
For each line, decide whether you should type it at the **shell** prompt (`$`) or at the
**Python** prompt (`>>>`), and store `"shell"` or `"python"`.

1. `w1`: `python3 -m venv .venv`
2. `w2`: `import math`
3. `w3`: `pip install numpy`
4. `w4`: `len("hello")`
5. `w5`: `cd projects`
6. `w6`: `print(sys.argv)`

```python starter
w1 = ""
w2 = ""
w3 = ""
w4 = ""
w5 = ""
w6 = ""
```

```python tests
_ans = {"w1": (w1, "shell"), "w2": (w2, "python"), "w3": (w3, "shell"),
        "w4": (w4, "python"), "w5": (w5, "shell"), "w6": (w6, "python")}
for _k, (_got, _want) in _ans.items():
    assert _got.strip().lower() == _want, f"{_k}: this line belongs at the {_want} prompt, you wrote {_got!r}"
```

:::solution
```python
w1 = "shell"
w2 = "python"
w3 = "shell"
w4 = "python"
w5 = "shell"
w6 = "python"
```
`python3 ...`, `pip ...` and `cd` are **programs** (or shell commands) that the shell
runs. `import`, `len(...)` and `print(...)` are **Python** code, which only the
interpreter understands. A useful test: if the line starts with the name of a program on
your disk, it is for the shell.
:::
:::

:::exercise [easy] Reading `sys.argv`
A script is run as `python3 greet.py Ada 3 --loud`. Fill in:

1. `a1`: the value of `len(sys.argv)`
2. `a2`: the value of `sys.argv[0]`
3. `a3`: the value of `sys.argv[2]`
4. `a4`: the type of `sys.argv[2]`, written as `"int"`, `"float"` or `"str"`

```python starter
a1 = 0
a2 = ""
a3 = ""
a4 = ""
```

```python tests
_argv = ["greet.py", "Ada", "3", "--loud"]
assert a1 == len(_argv), f"a1: the list holds the script name plus 3 arguments; you wrote {a1}"
assert a2 == _argv[0], f"a2: element 0 is the script's name, you wrote {a2!r}"
assert a3 == _argv[2], f"a3: element 2 is the third word after python3, written as a string; you wrote {a3!r}"
assert a4 == "str", f"a4: every element of sys.argv is a string; you wrote {a4!r}"
```

:::solution
```python
a1 = 4
a2 = "greet.py"
a3 = "3"
a4 = "str"
```
`sys.argv` is `['greet.py', 'Ada', '3', '--loud']`: the script name followed by one string
per word. Even `3` arrives as the string `"3"`; to do arithmetic you must write
`int(sys.argv[2])`.
:::
:::

:::exercise [medium] An adding script
Write `main(argv)` for a script `add.py` that adds up the numbers given on its command
line. `argv` imitates `sys.argv`, so `argv[0]` is the script name.

* With at least one number, print the sum (as a `float`) and return `0`.
* With no numbers, print `usage: add.py NUMBER...` and return `2`.
* If any argument is not a number, print `error: not a number: X` (with the bad
  argument in place of `X`) and return `1`.

```python starter
def main(argv):
    # your code here
    pass
```

```python tests
import io, contextlib
def _run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, buf.getvalue().strip()
assert _run(["add.py", "2", "3.5"]) == (0, "5.5"), f"2 + 3.5 should print 5.5 and return 0, got {_run(['add.py', '2', '3.5'])}"
assert _run(["add.py", "7"]) == (0, "7.0"), "one number: print it as a float"
assert _run(["add.py", "-1", "1", "10"]) == (0, "10.0")
code, out = _run(["add.py"])
assert code == 2 and out.startswith("usage"), f"no numbers: print a usage line and return 2, got {(code, out)}"
code, out = _run(["add.py", "4", "four"])
assert code == 1 and out == "error: not a number: four", f"bad input: got {(code, out)}"
```

:::hint
Loop over `argv[1:]` (everything after the script name). Inside the loop, `try:
float(arg)` and catch `ValueError` to detect a bad argument. Check for "no numbers" before
the loop with `len(argv) < 2`.
:::

:::solution
```python
def main(argv):
    if len(argv) < 2:
        print("usage: add.py NUMBER...")
        return 2
    total = 0.0
    for arg in argv[1:]:
        try:
            total += float(arg)
        except ValueError:
            print(f"error: not a number: {arg}")
            return 1
    print(total)
    return 0
```
The script name is `argv[0]`, so the numbers are `argv[1:]`. Returning a status instead
of calling `sys.exit` inside `main` keeps the function testable; the real file would end
with `if __name__ == "__main__": sys.exit(main(sys.argv))`. In a real tool, the usage and
error messages would go to `sys.stderr`.
:::
:::

:::exercise [medium] Read a `requirements.txt`
Write `parse_requirements(text)` that turns the text of a `requirements.txt` file into a
dictionary from package name to version. Lines look like `numpy==2.1.3`. Ignore blank
lines and comments (anything from `#` to the end of a line), and strip spaces.

```python starter
def parse_requirements(text):
    # your code here
    pass
```

```python tests
_text = """# packages for the weather project
numpy==2.1.3
requests == 2.32.3   # for downloading

pandas==2.2.3
"""
_got = parse_requirements(_text)
assert _got == {"numpy": "2.1.3", "requests": "2.32.3", "pandas": "2.2.3"}, f"got {_got}"
assert parse_requirements("") == {}, "an empty file has no requirements"
assert parse_requirements("# only a comment\n\n") == {}
```

:::hint
For each line: cut off any comment with `line.split("#")[0]`, then `.strip()`. Skip the
line if nothing is left. Otherwise `name, version = line.split("==")` and strip both.
:::

:::solution
```python
def parse_requirements(text):
    result = {}
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        name, version = line.split("==")
        result[name.strip()] = version.strip()
    return result
```
Removing the comment *before* stripping handles both whole-line comments and comments at
the end of a line. Real requirement files allow more forms, such as `numpy>=2.0` or no
version at all, which is why pip uses a proper parser; this exercise handles the `==`
form that `pip freeze` writes.
:::
:::

:::exercise [hard] Is this Python new enough?
A project needs Python 3.10 or later. Write two functions:

* `parse_version(s)`: turn a version string such as `"3.10.4"` or `"3.9"` into a tuple of
  integers, `(3, 10, 4)` or `(3, 9)`.
* `at_least(version, minimum)`: given two version **strings**, return `True` if
  `version` is the same as or newer than `minimum`.

Beware: comparing the strings directly says `"3.9" > "3.10"`, which is wrong.

```python starter
def parse_version(s):
    pass

def at_least(version, minimum):
    pass
```

```python tests
assert parse_version("3.10.4") == (3, 10, 4)
assert parse_version("3.9") == (3, 9)
assert "3.9" > "3.10", "(this line just shows why strings are the wrong tool)"
assert at_least("3.10", "3.9") is True, "3.10 is newer than 3.9, even though '3.10' < '3.9' as strings"
assert at_least("3.9.18", "3.10") is False
assert at_least("3.13.1", "3.13") is True, "3.13.1 is at least 3.13"
assert at_least("3.12", "3.12.0") is True, "3.12 and 3.12.0 are the same version"
assert at_least("4.0", "3.99") is True
```

:::hint
`tuple(int(part) for part in s.split("."))` converts each part to a number. Tuples
compare element by element, like words in a dictionary, so `(3, 10) > (3, 9)`. For the
`"3.12"` versus `"3.12.0"` case, pad the shorter tuple with zeros before comparing.
:::

:::solution
```python
def parse_version(s):
    return tuple(int(part) for part in s.strip().split("."))

def at_least(version, minimum):
    v = parse_version(version)
    m = parse_version(minimum)
    width = max(len(v), len(m))
    v = v + (0,) * (width - len(v))
    m = m + (0,) * (width - len(m))
    return v >= m
```
Strings compare character by character: `"3.9"` versus `"3.10"` compares `"9"` with
`"1"`, and `"9"` is larger, so string comparison gets versions wrong as soon as a part
reaches two digits. Converting to integers fixes that, and tuples compare part by part.
Padding with zeros makes `(3, 12)` and `(3, 12, 0)` equal. Python itself does this:
`sys.version_info >= (3, 10)` is how real code checks its interpreter.
:::
:::

:::exercise [hard] A command-line tool with `argparse`
Write `main(argv)` for a script `stats.py` that uses `argparse` and **returns** a string:

* positional arguments: one or more numbers (`nargs="+"`, `type=float`);
* option `--stat` with choices `mean`, `min` and `max`, default `mean`;
* the result is formatted as `mean = 2.0` (the statistic's name, ` = `, the value).

When the arguments are wrong, `argparse` itself prints a message and raises `SystemExit`;
let it.

```python starter
import argparse

def main(argv):
    parser = argparse.ArgumentParser(prog="stats.py")
    # add the arguments here
    args = parser.parse_args(argv)
    # compute and return the result string
```

```python tests
import io, contextlib
assert main(["1", "2", "3"]) == "mean = 2.0", f"got {main(['1', '2', '3'])!r}"
assert main(["4", "-1", "7", "--stat", "min"]) == "min = -1.0"
assert main(["--stat", "max", "4", "9", "2"]) == "max = 9.0", "options may come before positional arguments"
for _bad in (["--stat", "median", "1"], [], ["one"]):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            main(_bad)
    except SystemExit as _e:
        assert _e.code == 2, "argparse exits with status 2 for bad usage"
    else:
        raise AssertionError(f"main({_bad}) should make argparse exit with an error")
```

:::hint
`parser.add_argument("numbers", nargs="+", type=float)` collects one or more numbers into
a list `args.numbers`. Add `--stat` with `choices=["mean", "min", "max"]` and
`default="mean"`. Then compute with `sum(...) / len(...)`, `min(...)` or `max(...)`.
:::

:::solution
```python
import argparse

def main(argv):
    parser = argparse.ArgumentParser(prog="stats.py")
    parser.add_argument("numbers", nargs="+", type=float, help="the numbers to summarise")
    parser.add_argument("--stat", choices=["mean", "min", "max"], default="mean")
    args = parser.parse_args(argv)
    if args.stat == "mean":
        value = sum(args.numbers) / len(args.numbers)
    elif args.stat == "min":
        value = min(args.numbers)
    else:
        value = max(args.numbers)
    return f"{args.stat} = {value}"
```
`argparse` does three jobs we would otherwise write by hand: it converts each number with
`float` (rejecting `one`), enforces `nargs="+"` (rejecting no numbers at all) and checks
`--stat` against its `choices` (rejecting `median`). For each error it prints the usage
line and exits with status 2, the convention for "used wrongly". The real script would
end with `if __name__ == "__main__": print(main(None))`, where `None` tells `argparse` to
read `sys.argv[1:]`.
:::
:::

:::summary
- Installing Python puts the **interpreter** and the **standard library** on your computer. Check with `python3 --version` (`py --version` on Windows); use a recent Python 3.
- The shell finds programs by searching the directories on **`PATH`** in order. `which -a python3` shows every copy; `sys.executable` tells a running program which one it is.
- Run Python interactively (`python3`, prompt `>>>`), as a **script** (`python3 file.py`), or from an **editor/IDE** such as VS Code or PyCharm, which runs the same command for you.
- Scripts read **command-line arguments** from `sys.argv` (all strings; `argv[0]` is the script) or, better, with `argparse`. Put the work in `main()`, guard it with `if __name__ == "__main__":`, and report success (0) or failure (non-zero) with an **exit status**.
- Give each project a **virtual environment** (`python3 -m venv .venv`, then activate), install with `python -m pip`, and record versions with `pip freeze > requirements.txt` so anyone can rebuild the same setup.
:::
