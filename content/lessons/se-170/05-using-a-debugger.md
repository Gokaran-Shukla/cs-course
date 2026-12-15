---
title: "Using a debugger"
minutes: 70
objectives:
  - "Explain what a debugger does: breakpoints, stepping, inspecting variables and the call stack"
  - "Find a bug with Python's built-in debugger, `pdb`, using `breakpoint()`, `n`, `s`, `c`, `p` and `w`"
  - "Use conditional breakpoints and post-mortem debugging to reach the moment that matters"
  - "Use the graphical debugger in an editor such as VS Code"
  - "Follow a systematic method for finding bugs, and explain how a debugger works inside"
---

In found-101 you learnt to find bugs by printing values. That works well, until the bug
appears only on the 7,342nd time round a loop, or deep inside a function called from a
function called from a function. Then you add a print, run, scroll through ten thousand
lines, add another print, run again... A **debugger** lets you do something far more
powerful: freeze your program at any line, look at every variable, then move forward one
line at a time and watch what happens. It is like a video of your program that you can
pause, rewind to the right scene and inspect frame by frame. This lesson shows you how.

:::note Where to try this
Debuggers are interactive, so they run on your own computer: `pdb` comes with every Python,
and editors such as VS Code and PyCharm have a graphical debugger built in. The `pdb`
sessions below are real; the commands you type follow each `(Pdb)` prompt. The green
**Run** boxes show, in Python, how a debugger works underneath.
:::

## What a debugger does

A **debugger** is a program that runs your program under its control. Every debugger,
from `pdb` to the ones in professional IDEs, offers the same handful of ideas:

| Idea | Meaning |
|---|---|
| **breakpoint** | a line where the program should pause before running it |
| **pause** | the program is frozen; nothing changes until you say so |
| **inspect** | look at (and even change) the values of variables while paused |
| **step** | run exactly one more line, then pause again |
| **continue** | run normally until the next breakpoint (or the end) |
| **call stack** | the chain of function calls that led to the current line |

The **call stack** deserves a closer look. When `main` calls `average`, which calls
`sum`, Python keeps a **frame** for each call that has not finished yet: its local
variables and the line it has reached. The frames stack up like plates, newest on top:

```text
   ┌──────────────────────────────┐
   │ average(values)   line 4     │  ◄── top: where the program is paused
   ├──────────────────────────────┤
   │ <module>          line 9     │  ◄── the caller, waiting for average to return
   └──────────────────────────────┘
```

A traceback (found-101, lesson 6) is a printout of this stack at the moment of a crash. A
debugger lets you see the stack *while the program is alive*, and move up and down it to
look at each frame's variables.

## A first session with `pdb`

Here is a program that should print the average of three temperatures, 24. It prints
`9.666666666666666` instead.

```python
# average.py
def average(values):
    total = 0
    for v in values:
        total = v
    return total / len(values)


temps = [31, 12, 29]
result = average(temps)
print("average:", result)
```

There are two ways to start Python's debugger, **`pdb`**:

* run the whole script under it: `python3 -m pdb average.py`, which pauses before the first
  line; or
* put the line `breakpoint()` in your code where you want to stop, and run the script
  normally. When Python reaches that line, it pauses there and starts `pdb`.

At the `(Pdb)` prompt you type short commands:

| Command | Name | What it does |
|---|---|---|
| `l` / `ll` | list / long list | show the code around the current line / the whole current function |
| `n` | next | run the current line, *stepping over* any function it calls |
| `s` | step | run the current line, *stepping into* a function it calls |
| `r` | return | keep going until the current function returns (*step out*) |
| `c` | continue | run until the next breakpoint |
| `p expr` | print | show the value of any expression, such as `p total` or `p len(values)` |
| `pp expr` | pretty-print | the same, laid out neatly for big lists and dictionaries |
| `w` | where | print the call stack |
| `u` / `d` | up / down | move to the caller's frame / back down, to inspect its variables |
| `b 4` | break | set a breakpoint at line 4 (`b` alone lists breakpoints) |
| `display x` | display | show `x` automatically whenever it changes |
| `q` | quit | stop the program and leave the debugger |
| `h` | help | list commands; `h n` explains one |

The arrow `->` shows the line that will run **next**; it has not run yet. Here is a real
session, stepping from the top:

```text
$ python3 -m pdb average.py
> /home/ada/average.py(1)<module>()
-> def average(values):
(Pdb) n
> /home/ada/average.py(8)<module>()
-> temps = [31, 12, 29]
(Pdb) n
> /home/ada/average.py(9)<module>()
-> result = average(temps)
(Pdb) s
--Call--
> /home/ada/average.py(1)average()
-> def average(values):
(Pdb) n
> /home/ada/average.py(2)average()
-> total = 0
(Pdb) n
> /home/ada/average.py(3)average()
-> for v in values:
(Pdb) n
> /home/ada/average.py(4)average()
-> total = v
(Pdb) p total, v
(0, 31)
(Pdb) n
> /home/ada/average.py(3)average()
-> for v in values:
(Pdb) n
> /home/ada/average.py(4)average()
-> total = v
(Pdb) p total, v
(31, 12)
```

The first `n` jumped from line 1 to line 8: running a `def` line just *defines* the
function, so its body is skipped until the function is called. At line 9 we used `s` to
step *into* `average`; `n` would have run the whole call in one go and paused at line 10.
Inside, after the first time round the loop, `total` is 31, which is fine. But on the
second visit, about to add 12, `total` is **still** 31 and will become 12, not 43. The
loop is *replacing* the total instead of adding to it. Line 4 should be
`total = total + v` (or `total += v`).

### Step over, step into, step out

These three are the heart of debugging, so be precise about them:

* **Step over** (`n`) runs the current line completely, including any functions it calls,
  and pauses at the next line *of the same function*. Use it when you trust the functions
  being called.
* **Step into** (`s`) goes *inside* a function called on the current line and pauses at
  its first line. Use it when you suspect that function.
* **Step out** (`r`) runs the rest of the current function and pauses when it returns to
  its caller. Use it when you have seen enough of a function.

Stepping one line at a time through a long loop is slow. The art is to get the program to
the interesting moment quickly, with **breakpoints** and **continue**, and only then step.

:::example Jumping straight to the loop
**Problem.** Find the same bug without stepping through the start of the program: stop
only at line 4, each time round the loop.

**Plan.** Set a breakpoint on line 4, then use `c` to run from one stop to the next,
printing the two variables each time.

**Solution.**

```text
$ python3 -m pdb average.py
> /home/ada/average.py(1)<module>()
-> def average(values):
(Pdb) b 4
Breakpoint 1 at /home/ada/average.py:4
(Pdb) c
> /home/ada/average.py(4)average()
-> total = v
(Pdb) p total, v
(0, 31)
(Pdb) c
> /home/ada/average.py(4)average()
-> total = v
(Pdb) p total, v
(31, 12)
(Pdb) w
  /home/ada/average.py(9)<module>()
-> result = average(temps)
> /home/ada/average.py(4)average()
-> total = v
(Pdb) q
```

1. `b 4` sets the breakpoint; `c` runs until it is hit.
2. The first stop shows `total` 0 and `v` 31: correct so far.
3. The second stop should show `total` 31 and then, after line 4 runs, 43. We can predict
   that line 4 will make `total` equal to 12: the bug.
4. `w` (where) shows the call stack: `average` at line 4, called from line 9 of the main
   program. (pdb prints a line or two of its own internals at the top of the stack too;
   ignore them.)

**Check.** Fix line 4 to `total += v` and run the script: it prints `average: 24.0`.
Three readings in, one command per readout: far quicker than scattering prints.
:::

## Getting to the right moment

**Conditional breakpoints.** Suppose the loop runs 10,000 times and goes wrong only when
`v` is negative. `b 4, v < 0` sets a breakpoint that pauses only when the condition is
true, so `c` takes you straight to the interesting iteration. Every graphical debugger has
the same feature (in VS Code, right-click a breakpoint and choose "Edit Condition").

**Display and watch.** `display total` makes pdb print `total` every time it changes:

```text
(Pdb) display total
display total: 31
(Pdb) n
> /home/ada/average.py(3)average()
-> for v in values:
display total: 12  [old: 31]
```

Graphical debuggers call this a **watch expression**.

**Post-mortem debugging.** When a program crashes, the most interesting moment is the
crash itself. Starting the script with `python3 -m pdb -c continue script.py` runs it
normally, and if it raises an exception, pauses **at the line that failed**, with all
variables still there to inspect. This is called **post-mortem** debugging (examining
the program after it has died).

:::example Inspecting a crash after it happens
**Problem.** `readings.py` parses lines such as `Turaif,31`. On real data it crashes with
`ValueError: not enough values to unpack (expected 2, got 1)`. Which line of the input is
at fault?

```python
# readings.py
def parse(line):
    city, temp = line.split(",")
    return city, int(temp)


lines = ["Turaif,31", "Dublin,12", "Kanpur 29"]
for line in lines:
    print(parse(line))
```

**Plan.** Run it under `pdb` in post-mortem mode, look at `line` in the failing frame, then
go *up* to the caller to see the context.

**Solution.**

```text
$ python3 -m pdb -c continue readings.py
('Turaif', 31)
('Dublin', 12)
Traceback (most recent call last):
  ...
  File "/home/ada/readings.py", line 2, in parse
    city, temp = line.split(",")
    ^^^^^^^^^^
ValueError: not enough values to unpack (expected 2, got 1)
Uncaught exception. Entering post mortem debugging
Running 'cont' or 'step' will restart the program
> /home/ada/readings.py(2)parse()
-> city, temp = line.split(",")
(Pdb) p line
'Kanpur 29'
(Pdb) p line.split(",")
['Kanpur 29']
(Pdb) u
> /home/ada/readings.py(8)<module>()
-> print(parse(line))
(Pdb) p lines
['Turaif,31', 'Dublin,12', 'Kanpur 29']
(Pdb) q
```

1. pdb stops exactly at the failing line, inside `parse`.
2. `p line` shows the culprit: `'Kanpur 29'` uses a space, not a comma.
3. `p line.split(",")` confirms the diagnosis: one piece, but two names to unpack into.
   You can evaluate *any* expression at the prompt, not just variable names.
4. `u` moves up to the caller's frame, where `lines` shows the whole input.

**Check.** The bad data is in the input, not the code. A good fix depends on what the
program should do with bad lines: here, perhaps report `bad line: 'Kanpur 29'` and skip it.
In Jupyter notebooks, the magic command `%debug` in the next cell does the same post-mortem
inspection.
:::

## Debuggers in your editor

Graphical debuggers in editors do exactly what `pdb` does, with buttons. In **VS Code**
(with the Python extension):

1. Click in the margin to the left of a line number: a red dot appears. That is a
   breakpoint.
2. Press <kbd>F5</kbd> (or **Run → Start Debugging**) and choose "Python File".
3. The program stops at the red dot. The **Variables** panel shows every local and global
   variable, the **Watch** panel shows expressions you add, and the **Call Stack** panel
   shows the frames; click one to inspect it.
4. A toolbar appears: **Continue** (<kbd>F5</kbd>), **Step Over** (<kbd>F10</kbd>),
   **Step Into** (<kbd>F11</kbd>), **Step Out** (<kbd>Shift</kbd>+<kbd>F11</kbd>),
   **Restart** and **Stop**. The **Debug Console** is the equivalent of `p`: type any
   expression to evaluate it in the paused frame.

PyCharm works the same way (its default keys are <kbd>F8</kbd> to step over and
<kbd>F7</kbd> to step into). The names differ, the ideas are identical, which is why it is
worth learning them once with `pdb`: `pdb` also works on a remote server over SSH, where no
graphical editor is available.

## How a debugger works

There is no magic in a debugger. Python lets any program register a **trace function**
with `sys.settrace`; the interpreter then calls it before every line it runs, passing the
current **frame**, which holds the line number and the local variables. A debugger is
a trace function that *waits for your command* when the line is a breakpoint. Here is a
tiny tracer that, instead of waiting, prints each line of `average` and its variables:

```python run
import sys

SOURCE = """def average(values):
    total = 0
    for v in values:
        total = v
    return total / len(values)

result = average([31, 12, 29])
"""
lines = SOURCE.splitlines()

def tracer(frame, event, arg):
    if frame.f_code.co_filename != "average.py":
        return None                          # don't trace anything else
    if event == "line" and frame.f_code.co_name == "average":
        here = {k: v for k, v in frame.f_locals.items() if k != "values"}
        print(f"line {frame.f_lineno}: {lines[frame.f_lineno - 1].strip():30} {here}")
    return tracer                            # keep tracing inside this frame

sys.settrace(tracer)
namespace = {}
exec(compile(SOURCE, "average.py", "exec"), namespace)
sys.settrace(None)
print("result:", namespace["result"])
```

Read the output as a film of the function. Each row shows a line *about to run* and the
variables at that moment, so you can watch `total` jump from 31 to 12 to 29: replaced,
not accumulated. Every debugger is this loop, plus a prompt.

The post-mortem trick works the same way. A caught exception carries its **traceback** in
`e.__traceback__`: a linked list of the frames that were active, from the outermost to the
one that failed. Each node's `tb_frame.f_locals` still holds that frame's variables:

```python run
def parse(line):
    city, temp = line.split(",")
    return city, int(temp)

try:
    for line in ["Turaif,31", "Kanpur 29"]:
        parse(line)
except ValueError as e:
    tb = e.__traceback__
    while tb.tb_next is not None:            # walk to the innermost frame
        tb = tb.tb_next
    frame = tb.tb_frame
    print("crashed in:", frame.f_code.co_name, "at line", tb.tb_lineno)
    print("its variables:", dict(frame.f_locals))
```

## A method for finding bugs

A debugger is a microscope; you still need to know where to point it. This method works
on bugs of every size:

1. **Reproduce** the bug reliably. Find an input that makes it happen every time. A bug you
   cannot reproduce, you cannot confirm you have fixed.
2. **Minimise** the input. If 10,000 lines of data trigger it, try the first half, then a
   quarter... until a tiny example still fails. Small examples make the cause obvious.
3. **Form a hypothesis**: "I think `total` is wrong after the first iteration."
4. **Test it** with the debugger: set a breakpoint before the suspect code and inspect.
   Confirmed? Find where the value first goes wrong. Refuted? Good, you have narrowed the
   search; make a new hypothesis.
5. **Fix** the cause, not the symptom, then **rerun** the reproducing example, and keep it
   as an automated test (lesson 6) so the bug can never silently return.

**Binary search** is the secret weapon behind step 2, and it also finds *when* a bug
appeared. If version 1 of your project worked and version 100 does not, test version 50;
whichever half the change lies in, test its middle; seven tests find the first bad
version among 100. Git automates this with `git bisect`: you mark a good and a bad commit,
and Git checks out the commits in between for you to test, halving the range each time.

:::warning Common mistakes
1. **Confusing "about to run" with "has run".** The line marked `->` has *not* executed yet.
   To see a variable's new value, step once with `n`, then print it.
2. **Stepping into everything.** `s` on a line that calls `print` or a library function
   drags you into code you did not write. Use `n` for trusted calls, and `r` to climb out if
   you stepped in by accident.
3. **Naming a variable like a pdb command.** If your program has a variable `n` or `c`,
   typing `n` at the prompt runs the *command*. Use `p n` to print the variable.
4. **Leaving `breakpoint()` in your code.** The program will freeze for whoever runs it next,
   waiting for input that never comes. Search for `breakpoint()` before committing (a
   `git diff --staged` would show it).
5. **Stepping without a hypothesis.** Pressing `n` a hundred times hoping to spot something
   wastes time. Decide what you expect to see first, then check it.
6. **Fixing the symptom.** If `average` returned 9.67, changing it to multiply the result by
   2.48 makes this test pass and every other input wrong. Find the line where the value
   *first* goes wrong.
:::

:::quiz Quick check
- q: "The program is paused at `-> result = average(temps)`. You type `n`. What happens?"
  options: ["The program pauses at the first line inside `average`", "The whole call to `average` runs, and the program pauses at the next line of the current code", "The program runs to the end", "Nothing: `n` only prints the next line"]
  answer: B
  solution: |
    1. `n` (next) **steps over**: it runs the current line completely, including any functions it calls.
    2. So `average` runs to completion and the program pauses at the following line: **B**.
    3. A describes `s` (step into); C describes `c` with no more breakpoints; `n` does run code, so D is wrong.
- q: "You want to pause at line 12 only when `count` is greater than 100. Which pdb command sets that up?"
  options: ["`p count > 100`", "`display count`", "`b 12, count > 100`", "`c 12`"]
  answer: C
  solution: |
    1. A **conditional breakpoint** is `b LINE, CONDITION`: **C**.
    2. `p` only prints the condition's value now (A); `display` shows a value when it changes but never pauses (B); `c` takes no line number (D).
- q: "In post-mortem debugging, what are you inspecting?"
  options: ["The source code before it was run", "Only the error message", "A new run of the program from the start", "The variables at the moment the program crashed, in the frame that raised the exception"]
  answer: D
  solution: |
    1. Post-mortem means "after death": the debugger opens at the frame where the uncaught exception happened, with its variables still intact.
    2. You can print them and move up the stack to the callers: **D**.
    3. It is not about unrun source (A), it shows far more than the message (B), and it inspects the crashed run rather than starting a new one (C).
- q: "Which of these are good debugging practices? Select all that apply."
  type: multi
  options: ["Find a small input that reproduces the bug every time", "Change the output until it matches the expected answer", "Form a hypothesis before stepping, and check it", "Keep the failing example as an automated test after fixing it"]
  answer: [A, C, D]
  solution: |
    1. A: a reliable, minimal reproduction is the foundation of debugging. Good.
    2. B: adjusting the output hides the cause; other inputs stay wrong. Bad.
    3. C: a hypothesis tells you where to look and what to expect. Good.
    4. D: a regression test stops the same bug from returning unnoticed. Good.
    5. So **A, C and D**.
:::

## Exercises

:::exercise [easy] Which command?
Store the `pdb` command (the short form) for each job.

1. `k1`: run until the next breakpoint.
2. `k2`: run the current line, without going inside the functions it calls.
3. `k3`: go inside the function called on the current line.
4. `k4`: finish the current function and pause in its caller.
5. `k5`: show the call stack.
6. `k6`: show the value of the variable `total`.

```python starter
k1 = ""
k2 = ""
k3 = ""
k4 = ""
k5 = ""
k6 = ""
```

```python tests
_ok = {
    "k1": ({"c", "cont", "continue"}, k1),
    "k2": ({"n", "next"}, k2),
    "k3": ({"s", "step"}, k3),
    "k4": ({"r", "return"}, k4),
    "k5": ({"w", "where", "bt"}, k5),
    "k6": ({"p total", "pp total", "print(total)", "p(total)"}, k6),
}
for _name, (_accept, _got) in _ok.items():
    assert " ".join(_got.split()) in _accept, f"{_name}: {_got!r} is not right; one correct answer is {sorted(_accept, key=len)[0]!r}"
```

:::solution
```python
k1 = "c"
k2 = "n"
k3 = "s"
k4 = "r"
k5 = "w"
k6 = "p total"
```
`c`ontinue, `n`ext (step over), `s`tep (into), `r`eturn (step out), `w`here and `p`rint.
The longer spellings (`continue`, `next`, `where`, ...) work too. In VS Code the same
actions are Continue, Step Over, Step Into, Step Out, the Call Stack panel and the
Variables panel.
:::
:::

:::exercise [easy] Read the session
This is a real session on the buggy `average.py`, with a breakpoint on line 4
(`total = v`), stopping three times:

```text
(Pdb) b 4
Breakpoint 1 at /home/ada/average.py:4
(Pdb) c
-> total = v
(Pdb) p total, v
(0, 31)
(Pdb) c
-> total = v
(Pdb) p total, v
(31, 12)
(Pdb) c
-> total = v
(Pdb) p total, v
```

1. `r1`: what will the last `p total, v` print? Write it as a tuple, such as `(1, 2)`.
2. `r2`: what is `total` when the function reaches `return total / len(values)`?
3. `r3`: what does `average([31, 12, 29])` return?
4. `r4`: how many times is the breakpoint on line 4 hit in total for this input?

```python starter
r1 = ()
r2 = 0
r3 = 0
r4 = 0
```

```python tests
assert r1 == (12, 29), f"r1: before the third run of line 4, total holds the previous v and v is the next value; you wrote {r1}"
assert r2 == 29, f"r2: the last assignment was total = 29; you wrote {r2}"
assert abs(r3 - 29 / 3) < 1e-9, f"r3: 29 / 3 is about 9.667; you wrote {r3}"
assert r4 == 3, f"r4: the loop body runs once per value; you wrote {r4}"
```

:::solution
```python
r1 = (12, 29)
r2 = 29
r3 = 29 / 3
r4 = 3
```
Each stop happens **before** line 4 runs. At the third stop, `total` holds the value given
at the second visit (12) and `v` is the third value (29). After the loop, `total` is just
the last value, 29, so the function returns 29 / 3 ≈ 9.667, the very output that started
the hunt. A loop over three values runs its body three times, so the breakpoint is hit three
times.
:::
:::

:::exercise [medium] Fix what the debugger found
`count_above(values, limit)` should return how many values are greater than `limit`.
Stepping through it in a debugger, you notice `count` goes back to zero on every
iteration, and the function stops after the first value. Fix it.

```python starter
def count_above(values, limit):
    for v in values:
        count = 0
        if v > limit:
            count += 1
        return count
```

```python tests
assert count_above([31, 12, 29, 35], 30) == 2, f"got {count_above([31, 12, 29, 35], 30)}"
assert count_above([], 30) == 0, "an empty list has no values above the limit (and must not crash)"
assert count_above([5, 5, 5], 5) == 0, "'greater than' is strict"
assert count_above([1, 2, 3], 0) == 3
```

:::hint
Two lines are in the wrong place. Which line should run once, *before* the loop? Which line
should run once, *after* it? The empty-list test fails with `UnboundLocalError` if `count`
is only ever created inside the loop.
:::

:::solution
```python
def count_above(values, limit):
    count = 0
    for v in values:
        if v > limit:
            count += 1
    return count
```
Initialising `count = 0` *inside* the loop reset it each time round (the "initialised in
the wrong place" bug), and `return` inside the loop ended the function after the first value.
In a debugger you would see both at once: `display count` showing 0 at every iteration, and
`n` leaving the function after one pass. Indentation is the whole bug here.
:::
:::

:::exercise [medium] Your own post-mortem
Write `crash_report(func, *args)`. It calls `func(*args)`. If the call succeeds, return
`None`. If it raises an exception, return a dictionary with three keys:

* `"error"`: the exception's type name, such as `"ValueError"`;
* `"function"`: the name of the function in which the exception was raised (the innermost
  frame);
* `"locals"`: a plain `dict` of that frame's local variables.

```python starter
def crash_report(func, *args):
    # your code here
    pass
```

```python tests
def _parse(line):
    city, temp = line.split(",")
    return city, int(temp)

def _parse_all(lines):
    out = []
    for line in lines:
        out.append(_parse(line))
    return out

assert crash_report(_parse, "Dublin,12") is None, "no exception: return None"
_r = crash_report(_parse_all, ["Dublin,12", "Kanpur 29"])
assert _r is not None, "this call raises, so return a report"
assert _r["error"] == "ValueError", f"got {_r['error']!r}"
assert _r["function"] == "_parse", f"report the innermost function, where the error happened, not {_r['function']!r}"
assert _r["locals"]["line"] == "Kanpur 29", f"the failing frame's variables should include line='Kanpur 29', got {_r['locals']}"
_r2 = crash_report(_parse, "Dublin,cold")
assert _r2["error"] == "ValueError" and _r2["locals"]["temp"] == "cold", f"got {_r2}"
assert isinstance(_r2["locals"], dict)
```

:::hint
Use `try: func(*args)` and `except Exception as e:`. The traceback starts at the outermost
frame, which is *your* `crash_report` call: walk `tb = e.__traceback__` along `tb.tb_next`
until it is `None`. The last node's `tb_frame` gives `f_code.co_name` and `f_locals`; wrap
the latter in `dict(...)`.
:::

:::solution
```python
def crash_report(func, *args):
    try:
        func(*args)
    except Exception as e:
        tb = e.__traceback__
        while tb.tb_next is not None:
            tb = tb.tb_next
        frame = tb.tb_frame
        return {
            "error": type(e).__name__,
            "function": frame.f_code.co_name,
            "locals": dict(frame.f_locals),
        }
    return None
```
A traceback is a linked list of frames ordered from the outside in, so the frame that
raised is at the end. Frames stay alive as long as the traceback refers to them, which is
exactly what makes post-mortem debugging possible: `pdb.post_mortem(e.__traceback__)` opens
the real debugger on such a traceback. `dict(...)` takes a snapshot of the variables, so the
report does not change later.
:::
:::

:::exercise [hard] Watch a variable
Write `watch(func, args, name)` that runs `func(*args)` with a trace function and returns
the list of values that the local variable `name` takes inside `func`, in order, recording a
value only when it differs from the previously recorded one (or is the first). Check the
frame's variables at every `"line"` event and at the `"return"` event, and only for frames
running `func`'s own code (`frame.f_code is func.__code__`). Always switch tracing off
again, even if `func` raises.

```python starter
import sys

def watch(func, args, name):
    history = []
    # write a tracer, install it with sys.settrace, call func, remove the tracer
    return history
```

```python tests
def _average(values):
    total = 0
    for v in values:
        total = v
    return total / len(values)

def _fixed(values):
    total = 0
    for v in values:
        total += v
    return total / len(values)

assert watch(_average, ([31, 12, 29],), "total") == [0, 31, 12, 29], f"got {watch(_average, ([31, 12, 29],), 'total')}"
assert watch(_fixed, ([31, 12, 29],), "total") == [0, 31, 43, 72], "the fixed version accumulates"
assert watch(_fixed, ([5, 0, 5],), "total") == [0, 5, 10], "adding 0 changes nothing, so no new entry"
assert watch(_fixed, ([1, 2],), "nothing") == [], "a name that never exists gives an empty history"
def _boom(x):
    y = x * 2
    raise RuntimeError("stop")
try:
    watch(_boom, (4,), "y")
except RuntimeError:
    pass
assert sys.gettrace() is None, "tracing must be switched off even when func raises (use try/finally)"
```

:::hint
Inside `watch`, define `tracer(frame, event, arg)`. Return `None` for frames whose
`f_code` is not `func.__code__` (so other functions are not traced), otherwise return
`tracer` itself. On `"line"` or `"return"`, if `name in frame.f_locals`, compare its value
with `history[-1]` and append if different. Wrap the call in `try: ... finally:
sys.settrace(None)`.
:::

:::solution
```python
import sys

def watch(func, args, name):
    history = []

    def tracer(frame, event, arg):
        if frame.f_code is not func.__code__:
            return None
        if event in ("line", "return") and name in frame.f_locals:
            value = frame.f_locals[name]
            if not history or history[-1] != value:
                history.append(value)
        return tracer

    sys.settrace(tracer)
    try:
        func(*args)
    finally:
        sys.settrace(None)
    return history
```
The interpreter calls `tracer` with a `"call"` event for every new frame; returning `None`
there means "don't trace this frame", which keeps us out of other functions. Inside `func`,
a `"line"` event arrives before each line, so a value assigned on one line is seen at the
next event; the `"return"` event catches the last assignment before the function ends.
`finally` guarantees the tracer is removed even when `func` raises, otherwise every later
line of the program would be traced (and slowed down). This is a **watchpoint**, a feature
of real debuggers, built from scratch.
:::
:::

:::exercise [hard] Bisect: find the first bad version
Versions of a program are numbered `0` to `n - 1`. Version 0 is known to be good and version
`n - 1` known to be bad; once a version is bad, every later one is bad too. Write
`first_bad(n, is_bad)` that returns the number of the first bad version, calling the
(slow) function `is_bad(version)` as few times as possible: at most about $\log_2 n$ times.
This is what `git bisect` does with commits.

```python starter
def first_bad(n, is_bad):
    # your code here
    pass
```

```python tests
import math
def _make(first, n):
    calls = []
    def is_bad(v):
        assert 0 <= v < n, f"is_bad was called with {v}, outside 0..{n - 1}"
        calls.append(v)
        return v >= first
    return is_bad, calls

for _n, _first in [(2, 1), (10, 7), (100, 1), (100, 99), (1000, 500), (1000, 123), (1_000_000, 765_432)]:
    _f, _calls = _make(_first, _n)
    _got = first_bad(_n, _f)
    assert _got == _first, f"n={_n}: the first bad version is {_first}, got {_got}"
    assert len(_calls) <= math.ceil(math.log2(_n)) + 1, f"n={_n}: {len(_calls)} calls is too many; halve the range each time"
```

:::hint
Keep two numbers: `good` (a version known good, starting at 0) and `bad` (known bad, starting
at `n - 1`). While they are more than 1 apart, test the middle, `mid = (good + bad) // 2`;
if it is bad, it becomes the new `bad`, otherwise the new `good`. When they are adjacent,
`bad` is the answer.
:::

:::solution
```python
def first_bad(n, is_bad):
    good, bad = 0, n - 1
    while bad - good > 1:
        mid = (good + bad) // 2
        if is_bad(mid):
            bad = mid
        else:
            good = mid
    return bad
```
The loop keeps the **invariant** "`good` is good and `bad` is bad", and each test halves the
gap between them, so a million versions need only about 20 tests: one each time you rebuild
and check. With Git, the same search is `git bisect start`, `git bisect bad` (the current
commit), `git bisect good <hash>` (an old commit that worked), then answering `good` or `bad`
for each commit Git checks out; `git bisect run python -m pytest` even automates the answers
with your test suite.
:::
:::

:::summary
- A **debugger** runs your program under control: it **pauses** at **breakpoints**, lets you **inspect** variables, **step** one line at a time and **continue**. The **call stack** shows the chain of **frames** that led to the current line.
- Start `pdb` with `breakpoint()` in your code or `python3 -m pdb script.py`. Key commands: `n` (step over), `s` (step into), `r` (step out), `c` (continue), `p expr`, `w`, `u`/`d`, `b LINE`, `q`. The `->` line has not run yet.
- Reach the right moment fast with **conditional breakpoints** (`b 12, x < 0`), **display/watch** expressions, and **post-mortem** debugging (`python3 -m pdb -c continue script.py`).
- Editors such as VS Code and PyCharm offer the same features with buttons and panels (Variables, Watch, Call Stack).
- Debuggers are built on `sys.settrace`, which calls a function before every line with the current frame.
- Debug methodically: **reproduce**, **minimise**, **hypothesise**, **test**, fix the cause, keep a regression test. **Binary search** (`git bisect`) finds when a bug appeared.
:::
