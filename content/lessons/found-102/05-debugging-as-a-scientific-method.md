---
title: "Debugging as a scientific method"
minutes: 55
objectives:
  - "Classify a bug as a syntax error, a runtime error or a logic error"
  - "Debug with the scientific method: observe, hypothesise, predict, experiment, conclude"
  - "Make a bug reproducible, shrink it, and locate it by divide and conquer"
  - "Use rubber-duck explanation to find mistakes in your own code"
  - "Keep a debugging log and confirm a fix with tests before calling it done"
---

A student writes a program to average three exam marks: 70, 80 and 90. It runs without
a single error message and announces that the average is **180.0**. The student stares
at the code, changes a line at random, runs it, gets a different wrong answer, changes
another line, and twenty minutes later has a program that's broken in three places
instead of one. Every programmer has been that student. The way out is not to be cleverer
or to stare harder; it's to stop guessing and start **experimenting**. Debugging is a
small, fast version of the scientific method, and once you treat it that way, bugs stop
being frightening and start being puzzles with a reliable way to solve them.

## Three kinds of bugs

A **bug** is any way in which a program behaves differently from what was intended.
**Debugging** is the process of finding and removing bugs. The word is older than
computers: nineteenth-century engineers, Thomas Edison among them, already called
mysterious faults "bugs". The famous story belongs to September 1947, when operators of
the Harvard Mark II computer found a moth trapped in a relay and taped it into their
logbook with the note "First actual case of bug being found". Grace Hopper, a pioneer of
programming languages who worked on that machine, loved telling the story, and it made
the word stick.

Bugs come in three kinds, and recognising which kind you have tells you where to look.

| Kind | When it shows up | What you see | Example |
|---|---|---|---|
| **Syntax error** | Before anything runs | `SyntaxError` and a caret pointing near the problem | `print("hi)` |
| **Runtime error** (an **exception**) | When the faulty line is reached | An error type such as `NameError`, `TypeError`, `ValueError` or `ZeroDivisionError`, with a line number | `"age: " + 5` |
| **Logic error** | Never announced | The program runs happily and gives the **wrong answer** | `a + b + c / 3` |

Syntax and runtime errors are the friendly kind: Python tells you the line and the type
of problem, and you learned to read those messages in the last module. Here's a runtime
error for revision:

```python run expect-error
age_text = "29"           # imagine this came from input()
print(age_text + 1)
```

The last line of the message, `TypeError: can only concatenate str (not "int") to str`,
says it all: you can't add a number to a piece of text. Convert first: `int(age_text) + 1`.

Logic errors are the hard kind, because the computer can't know what you *meant*. Nothing
crashes; you only find them if you **check the output**. Most of this lesson is about
logic errors, but the method works for all three.

## The scientific method, applied to code

Scientists don't find out how the world works by changing things at random. They observe
carefully, propose an explanation, work out what that explanation predicts, and run an
experiment that could prove it wrong. Debugging works the same way.

```text
   +-------------------+
   |  1. OBSERVE       |   What exactly happens? What should happen instead?
   +---------+---------+   On which input? Every time?
             |
             v
   +-------------------+
   |  2. HYPOTHESISE   |   One specific, testable guess at the cause.
   +---------+---------+   "Line 3 divides only c by 3."
             |
             v
   +-------------------+
   |  3. PREDICT       |   "If that's right, then printing X will show Y."
   +---------+---------+
             |
             v
   +-------------------+
   |  4. EXPERIMENT    |   Add ONE print, or change ONE thing, and run.
   +---------+---------+
             |
             v
   +-------------------+     prediction wrong:
   |  5. CONCLUDE      |---> the hypothesis is rejected. Go back to 2,
   +---------+---------+     knowing more than before.
             | prediction right
             v
     Fix the cause, then re-run the original failing case AND the other tests.
```

The important word in step 2 is **testable**. "Something's wrong with the maths" is not a
hypothesis: no experiment could prove it false. "The division happens before the
addition" is: it predicts a specific number you can check. And the important word in
step 4 is **one**. If you change three things at once and the bug disappears, you've
learned nothing about which change mattered, and you may have added two new bugs.

:::example The average that wasn't
**Problem.** This program should print 80.0, the average of 70, 80 and 90. It prints
180.0. Debug it scientifically.

```python run
a = 70
b = 80
c = 90
average = a + b + c / 3
print("Average:", average)
```

**1. Observe.** Input 70, 80, 90. Expected 80.0. Actual 180.0. Reproducible: every run
gives 180.0. The answer is 100 too big.

**2. Hypothesise.** First hypothesis: "the program adds the numbers wrongly." Let's test
that first, because it's cheap.

**3. Predict.** If the sum is wrong, printing `a + b + c` will show something other than
240.

**4. Experiment.**

```python run
a = 70
b = 80
c = 90
print("sum:", a + b + c)
print("c / 3:", c / 3)
```

**5. Conclude.** The sum is 240, correct, so the first hypothesis is **rejected**. But
the experiment shows something else: `c / 3` is 30.0, and $70 + 80 + 30 = 180$. That
gives a new, sharper hypothesis: *only `c` is being divided by 3*, because division has
higher precedence than addition. Prediction: adding brackets, `(a + b + c) / 3`, will
give 80.0.

```python run
a = 70
b = 80
c = 90
average = (a + b + c) / 3
print("Average:", average)
```

Prediction confirmed: 80.0. Now re-test with other inputs (try 0, 0, 0 and 1, 2, 4) to
be sure the fix is right in general, not just for this case.

**Reflection.** The first hypothesis was wrong, and that was fine: rejecting it narrowed
the search and its experiment revealed the real cause. A rejected hypothesis is progress,
not failure.
:::

## Make it fail, then make it small

Two steps come before any hypothesis.

**Make it fail on demand.** You can't experiment on a bug you can't trigger. Find the
exact input and steps that produce it every time. A bug that appears "sometimes" usually
depends on something you haven't noticed yet: a particular input, an empty string, a
number that is exactly on a boundary. Write the failing case down.

**Make it small.** A **minimal failing example** is the smallest program and input that
still shows the bug. Remove lines, and simplify inputs, as long as the bug survives.
Shrinking does two things: it rules out everything you removed as the cause, and very
often the bug becomes obvious once there's nothing else to look at.

:::example "12 plus 30 is 1230"
**Problem.** A program asks for two numbers and prints their sum. Given 12 and 30, it
prints `1230`. (Here the inputs are written into the code so that the example runs the
same way every time; in the real program they came from `input()`.)

```python run
first = "12"     # what input() returned when the user typed 12
second = "30"    # what input() returned when the user typed 30
total = first + second
print("Total:", total)
```

**Make it small.** The full program also printed a greeting and a goodbye; we removed
them and the bug survived, so they're innocent. Now we have three lines.

**Observe and hypothesise.** `1230` is "12" followed by "30". Hypothesis: the values are
**strings**, so `+` joins them instead of adding.

**Predict and experiment.** If so, `type(first)` will report `str`.

```python run
first = "12"
second = "30"
print(type(first), type(second))
print("Fixed total:", int(first) + int(second))
```

**Conclude.** Both are `str`. `input()` always returns text, even when the user types
digits. Converting with `int()` fixes it: 42. This is one of the most common bugs in
beginner programs, and now that you've seen it, you'll recognise the symptom
("numbers stuck together") instantly. That's **pattern recognition** again.
:::

## Divide and conquer

When a long program gives a wrong final answer, the bug could be on any line. Checking
every line one by one is slow. Instead, put a **checkpoint** (a `print` of the important
values) **halfway** through and compare it with what you expect at that point:

* If the values at the halfway point are **already wrong**, the bug is in the first half.
* If they're **right**, the bug is in the second half.

Either way you've thrown away half the program. Repeat on the half that's left. This is
the same idea as guessing a number between 1 and 100 by always asking "higher or
lower?" about the middle: with 100 lines you need only about 7 checkpoints
($2^7 = 128 > 100$), not 100. This strategy is called **binary search**, and you'll meet it
again as one of the most important algorithms in computer science.

:::example A shopping total that's too small
**Problem.** An online shop sells 4 items at 25.00 riyals each, with 10% off the
merchandise, then 5.00 for delivery, then 15% VAT on everything. By hand: $100 - 10 = 90$,
$+5 = 95$, $+15\% = 109.25$. The program prints 74.75.

```python run
price = 25.00
qty = 4
subtotal = price * qty
discount = subtotal * 10 / 100
after_discount = subtotal - discount * qty
delivery = 5.00
before_vat = after_discount + delivery
vat = before_vat * 15 / 100
total = before_vat + vat
print(f"Total: {total:.2f}")
```

**Plan.** Work out the expected value at each stage *first* (subtotal 100, discount 10,
after discount 90, before VAT 95, VAT 14.25, total 109.25). Then put one checkpoint near
the middle.

**Step 1.** Checkpoint after `before_vat`. Expected 95. Add
`print("before_vat:", before_vat)` after that line and run: it shows **65.0**. Already
wrong, so the bug is in the first seven lines. The last three lines are cleared.

**Step 2.** Checkpoint in the middle of what's left, after `discount`: expected 10.
It shows 10.0. Correct, so the first four lines are cleared.

**Step 3.** Only `after_discount` and `delivery` remain. Checkpoint `after_discount`:
expected 90, shows **60.0**. Found it: `subtotal - discount * qty` subtracts the
discount four times. The discount was already calculated on the whole subtotal.

**Fix and check.** Change it to `after_discount = subtotal - discount` and the total is
109.25. Three experiments located the bug among ten lines, and with the expected values
written down beforehand, each experiment gave a clear yes or no.
:::

## Rubber-duck debugging

In their book *The Pragmatic Programmer*, Andrew Hunt and David Thomas tell of a
programmer who kept a rubber duck on the desk and, when stuck, explained the code to it,
line by line, out loud. Surprisingly often, the explanation itself reveals the bug:
saying *what a line actually does* forces you to read what you wrote instead of what you
meant. This is **rubber-duck debugging**, and it works with a duck, a pet, a patient friend
or an empty chair. The rules: explain **every** line, say what each variable holds at that
point, and never say "and this part obviously works".

:::example Explaining a countdown to a duck
**Problem.** This should print 3, 2, 1 and then "Lift off!". It prints 2, 1, 0.

```python run
count = 3
while count > 0:
    count = count - 1
    print(count)
print("Lift off!")
```

**Explanation to the duck.** "First I set `count` to 3. Then, while `count` is more than
0, I... take one off `count`, so it's 2, and then I print it. So the first thing printed
is 2. Oh."

That "oh" is the whole technique. Saying the order of the two lines out loud makes it
clear that the subtraction happens **before** the print. The fix is to swap them:

```python run
count = 3
while count > 0:
    print(count)
    count = count - 1
print("Lift off!")
```

**Check.** Trace it: prints 3 (count becomes 2), 2 (count 1), 1 (count 0), then the
condition `0 > 0` is false and the loop ends. Output 3, 2, 1, Lift off!. Rubber-ducking is
really tracing (lesson 4) done out loud, which is why it works.
:::

## Agans' nine rules

David J. Agans spent a career debugging hardware and software, and distilled it into
*Debugging: The 9 Indispensable Rules for Finding Even the Most Elusive Software and
Hardware Problems*. The rules apply as well to a ten-line exercise as to a space probe:

| Rule | What it means for you |
|---|---|
| 1. **Understand the system** | Know what each line *should* do. Read the error message; read the documentation of any function you use. |
| 2. **Make it fail** | Find the input that triggers the bug every time. |
| 3. **Quit thinking and look** | Don't theorise for twenty minutes; add a `print` and *see* the values. |
| 4. **Divide and conquer** | Halve the search space with checkpoints. |
| 5. **Change one thing at a time** | Otherwise you can't tell which change mattered. |
| 6. **Keep an audit trail** | Write down what you tried and what happened: a debugging log. |
| 7. **Check the plug** | Question the obvious: did you save the file? run the right one? is the input what you think? |
| 8. **Get a fresh view** | Explain it to someone else (or a duck), or take a break. |
| 9. **If you didn't fix it, it ain't fixed** | A bug that vanished without you understanding why will be back. Confirm the cause, then re-test. |

A **debugging log** (rule 6) can be very simple:

| # | Hypothesis | Prediction | Experiment | Result | Conclusion |
|---|---|---|---|---|---|
| 1 | The sum is wrong | `a + b + c` ≠ 240 | printed the sum | 240 | rejected |
| 2 | Only `c` is divided | `(a + b + c) / 3` gives 80 | added brackets | 80.0 | confirmed: fixed |

It feels slow for small bugs. For a bug that takes an hour, it stops you repeating
experiments, and it makes asking for help easy, because you can show exactly what you've
already ruled out.

## Did you really fix it?

A fix isn't finished until you've checked three things:

1. The **original failing case** now gives the right answer.
2. **Other cases still work**: normal, boundary and unusual inputs, as in lesson 4. A fix
   that breaks something else is called a **regression**.
3. You can **explain why** the fix works (Agans' rule 9).

Python has a statement made for checking: `assert condition, "message"`. If the condition
is `True`, nothing happens; if it's `False`, the program stops with an `AssertionError`
showing your message. Writing a few asserts after a fix turns "I think it works" into
"it is checked". You'll use them heavily in the *Functions* module; here's a taste:

```python run
a = 70
b = 80
c = 90
average = (a + b + c) / 3
assert average == 80, "average of 70, 80, 90 should be 80"
assert (0 + 0 + 0) / 3 == 0, "average of zeros should be 0"
print("All checks passed. Average:", average)
```

That's exactly what the **Run tests** button on the exercises does: it runs a set of
`assert` lines after your code.

:::warning Common mistakes when debugging
1. **Changing code at random** ("shotgun debugging"). Every change should test a
   hypothesis.
2. **Changing several things at once.** You can't tell which change fixed it, or which
   broke something new.
3. **Not reading the error message,** or reading only the first line. The last line names
   the problem; the line number says where.
4. **Assuming instead of looking.** "`total` must be 100 at this point." Print it.
5. **Not knowing the expected values.** A checkpoint is useless unless you've worked out
   beforehand what it *should* show.
6. **Stopping when the symptom disappears.** If you can't explain why the fix works,
   you probably haven't found the real cause.
7. **Fixing the symptom, not the cause.** Writing `print(average - 100)` makes this test
   pass and is wrong for every other input.
:::

:::quiz Quick check
- q: "A program runs without any error message but prints the wrong total. What kind of bug is this?"
  options: ["A syntax error", "A runtime error", "A logic error", "Not a bug, since nothing crashed"]
  answer: C
  solution: |
    1. A syntax error would stop the program before it ran, with a `SyntaxError`.
    2. A runtime error would stop it with an exception such as `TypeError`.
    3. A program that runs to the end but gives the wrong answer has a **logic error** (C).
    4. D is wrong: a bug is any difference from the intended behaviour, crash or not.
- q: "Which of these is a **testable** hypothesis?"
  options: ["The program is broken somewhere", "Python is not working properly today", "`discount` is subtracted four times, so `after_discount` will print 60 instead of 90", "The code is too complicated"]
  answer: C
  solution: |
    1. A testable hypothesis makes a specific prediction that an experiment could prove false.
    2. A, B and D predict nothing in particular; no single run could confirm or refute them.
    3. C predicts an exact value at an exact point, which one `print` can check: **C**.
- q: "A 64-line program gives a wrong answer. Using divide and conquer with checkpoints, about how many checkpoints do you need at most to narrow the bug to a single line?"
  options: ["2", "6", "32", "64"]
  answer: B
  solution: |
    1. Each checkpoint halves the number of lines that could hold the bug.
    2. 64 → 32 → 16 → 8 → 4 → 2 → 1: that's 6 halvings.
    3. Equivalently, $2^6 = 64$. The answer is **6** (B). D is what checking every line one by one would take.
- q: "After fixing a bug, which steps should you take before calling it fixed? Select all that apply."
  type: multi
  options: ["Re-run the original failing case", "Re-test normal, boundary and unusual inputs", "Delete the debugging log", "Make sure you can explain why the fix works"]
  answer: [A, B, D]
  solution: |
    1. A confirms the symptom is gone.
    2. B checks you haven't caused a **regression** elsewhere.
    3. D is Agans' rule 9: if you can't explain it, the real cause may still be there.
    4. C isn't a step to take: the log is useful later, for similar bugs or for explaining to others.
    5. The answer is **A, B and D**.
- q: "Why does explaining code line by line to a rubber duck help? Select all that apply."
  type: multi
  options: ["It forces you to read what each line actually does, not what you meant", "The duck can spot syntax errors", "It slows you down enough to notice the order of steps and the values of variables", "It is a form of tracing done out loud"]
  answer: [A, C, D]
  solution: |
    1. A: saying what a line does exposes the gap between intention and code.
    2. C: going line by line, with values, reveals ordering bugs like the countdown.
    3. D: it is essentially a spoken trace (lesson 4).
    4. B is the joke: the duck understands nothing. The listener's job is only to make you explain.
    5. The answer is **A, C and D**.
:::

## Exercises

:::exercise [easy] Name that bug
Classify each bug as a **syntax**, **runtime** or **logic** error, and give the error
name Python would show where there is one.

```text
1. print("Total: " + 5)
2. print("hello)
3. area = 3.14 * r * 2          # meant to be the area of a circle of radius r
4. x = 10 / 0
5. if x > 5 print("big")
6. minutes = hours * 100         # convert hours to minutes
```

:::solution
1. **Runtime**, `TypeError`: you can't join a string and an int with `+`.
2. **Syntax**, `SyntaxError`: the string is never closed.
3. **Logic**: it runs, but computes $2\pi r$ (the circumference) instead of
   $\pi r^2$ (should be `r * r` or `r ** 2`).
4. **Runtime**, `ZeroDivisionError`.
5. **Syntax**, `SyntaxError`: an `if` line needs a colon (and the print on its own
   indented line, by convention).
6. **Logic**: an hour has 60 minutes, not 100. No error is shown; only checking the output
   against a known case (1 hour = 60 minutes) catches it.

Only the logic errors (3 and 6) need the scientific method to find; Python points
straight at the others.
:::
:::

:::exercise [easy] Next year's age
This code should set `next_year` to 30. It crashes. Read the error, form a hypothesis,
and fix it so that `next_year` is the **number** 30.

```python starter
age_text = "29"          # as if it came from input()
next_year = age_text + 1
print("Next year you will be", next_year)
```
```python tests
assert next_year == 30, f"next_year should be 30, got {next_year!r}"
assert isinstance(next_year, int), "next_year should be a whole number (int), not text"
```

:::hint
The last line of the error says `can only concatenate str (not "int") to str`. Which
value is a `str`? How do you turn text into a whole number?
:::

:::solution
```python
age_text = "29"          # as if it came from input()
next_year = int(age_text) + 1
print("Next year you will be", next_year)
```
`age_text` is the text `"29"`, and Python won't add a number to text. Converting it with
`int()` gives the number 29, and 29 + 1 is 30. Note that `str(1)` would also stop the
crash, but would give the text `"291"`: a crash turned into a logic error. Fix the
*cause*, not the symptom.
:::
:::

:::exercise [medium] Four marks, two bugs
This should print the average of four marks, 62, 75, 88 and 91, which is 79.0. Write
down the expected and actual output, form a hypothesis, test it, and fix the code so
that `average` is correct. There are **two** separate bugs on one line.

```python starter
a = 62
b = 75
c = 88
d = 91
average = (a + b + c + d) // 3
print("Average:", average)
```
```python tests
assert abs(average - 79.0) < 1e-9, f"average should be 79.0, got {average}"
assert isinstance(average, float), "use / so the average can have a decimal part"
```

:::hint
Print the sum first: is it right? Then ask: how many marks are there? And what is the
difference between `/` and `//`?
:::

:::solution
```python
a = 62
b = 75
c = 88
d = 91
average = (a + b + c + d) / 4
print("Average:", average)
```
Debugging log:

| # | Hypothesis | Experiment | Result |
|---|---|---|---|
| 1 | The sum is wrong | `print(a + b + c + d)` | 316: correct, rejected |
| 2 | Wrong divisor | count the marks | 4 marks, but code divides by 3 |
| 3 | `//` throws away the decimal part | `print(316 / 3, 316 // 3)` | 105.33 vs 105: confirmed |

Both fixes are needed: dividing by 4, and using `/`. With only the first fix the answer
happens to be right here (316 // 4 is 79), but marks of 62, 75, 88 and 90 would give 78
instead of 78.75. That's why you re-test with other inputs.
:::
:::

:::exercise [medium] A temperature converter
`c_to_f(c)` should convert Celsius to Fahrenheit with $F = C \times \tfrac{9}{5} + 32$.
It gives absurd answers. Test it on a value you know (water boils at 100 °C = 212 °F),
form a hypothesis, and fix it.

```python starter
def c_to_f(c):
    f = c * (9 / 5 + 32)
    return f

print(c_to_f(100))
```
```python tests
assert abs(c_to_f(0) - 32) < 1e-9, f"0 °C is 32 °F, got {c_to_f(0)}"
assert abs(c_to_f(100) - 212) < 1e-9, f"100 °C is 212 °F, got {c_to_f(100)}"
assert abs(c_to_f(-40) - (-40)) < 1e-9, "-40 °C is also -40 °F"
assert abs(c_to_f(37) - 98.6) < 1e-9, "37 °C is 98.6 °F"
```

:::hint
For `c = 0` the answer should be 32. What does the buggy version give for 0, and what does
that tell you about where the `+ 32` is?
:::

:::solution
```python
def c_to_f(c):
    f = c * 9 / 5 + 32
    return f

print(c_to_f(100))
```
**Observe:** `c_to_f(100)` gives about 3380 (Python shows `3379.9999999999995`), not 212. **Hypothesise:** the brackets make `32`
part of what is multiplied by `c`. **Predict:** then `c_to_f(0)` gives 0 instead of 32,
because everything is multiplied by 0. **Experiment:** it does give 0.0, confirmed.
Removing the brackets lets precedence do the right thing: multiply, divide, then add 32.
The test value 0 was a clever choice: it isolates the `+ 32` part completely. Choosing
inputs that make one part of a formula vanish is a powerful experimental trick.
:::
:::

:::exercise [medium] Keep a debugging log
This program should print the length of a shift from 09:45 to 17:20 (455 minutes). It
prints 995. **Without fixing it first**, write a debugging log with at least two
hypotheses, each with a prediction and the experiment (which `print` you'd add) that tests
it. Then give the fix.

```text
start = "09:45"
end = "17:20"
start_total = int(start[:1]) * 60 + int(start[3:])
end_total = int(end[:2]) * 60 + int(end[3:])
print(end_total - start_total)
```

:::hint
$995 - 455 = 540$, which is exactly 9 hours. What does that suggest about how the start
time was read?
:::

:::solution
| # | Hypothesis | Prediction | Experiment | Result | Conclusion |
|---|---|---|---|---|---|
| 1 | `end_total` is wrong | `end_total` ≠ 1040 ($17 \times 60 + 20$) | `print(end_total)` | 1040 | rejected |
| 2 | `start_total` is wrong | `start_total` ≠ 585 | `print(start_total)` | 45 | confirmed: start is 540 too small |
| 3 | The hours of `start` are read wrongly | `int(start[:1])` ≠ 9 | `print(start[:1])` | `0` | confirmed |

`start[:1]` takes only the **first** character, `"0"`, so the start hour reads as 0
instead of 9, losing exactly 540 minutes. The fix is `int(start[:2])`, matching the end
time's line. Comparing the two near-identical lines side by side ("why is one `[:1]` and
the other `[:2]`?") is often the fastest way to spot this kind of copy-and-edit slip.
:::
:::

:::exercise [hard] Divide and conquer
This program converts 2 days, 3 hours, 4 minutes and 5 seconds into seconds. The right
answer is 183845. Work out the expected value of every intermediate variable **first**,
then use checkpoints (halving each time) to locate the bug, and fix it.

```python starter
days = 2
hours = 3
minutes = 4
seconds = 5
total_hours = days + 24 * hours
total_minutes = total_hours * 60 + minutes
total_seconds = total_minutes * 60 + seconds
print("Total seconds:", total_seconds)
```
```python tests
assert total_hours == 51, f"total_hours should be 2 * 24 + 3 = 51, got {total_hours}"
assert total_minutes == 3064, f"total_minutes should be 3064, got {total_minutes}"
assert total_seconds == 183845, f"total_seconds should be 183845, got {total_seconds}"
```

:::hint
Expected values: `total_hours` 51, `total_minutes` 3064, `total_seconds` 183845. Put
your first checkpoint after `total_minutes`, the middle of the calculation.
:::

:::solution
```python
days = 2
hours = 3
minutes = 4
seconds = 5
total_hours = days * 24 + hours
total_minutes = total_hours * 60 + minutes
total_seconds = total_minutes * 60 + seconds
print("Total seconds:", total_seconds)
```
1. Checkpoint 1, `total_minutes`: expected 3064, actual 4444. Already wrong, so the bug
   is at or before that line.
2. Checkpoint 2, `total_hours`: expected 51, actual 74. Wrong, so the bug is on the
   `total_hours` line (the inputs above it are just numbers).
3. That line computes `2 + 24 * 3` = 74: it multiplies the **hours** by 24 instead of the
   **days**. Fix: `days * 24 + hours`.

Re-running gives 183845. Two checkpoints were enough, because each one ruled out half of
what was left. Writing the expected values down beforehand is what made each checkpoint
give a clear verdict.
:::
:::

:::exercise [hard] Off by one
`count_multiples(k, limit)` should count the positive multiples of `k` that are
**strictly less than** `limit`. For example, the multiples of 7 below 100 are 7, 14, …,
98: there are 14. The function returns 15. Trace it on a **small** case you can check by
eye (such as `k = 5, limit = 10`), find the bug, and fix it.

```python starter
def count_multiples(k, limit):
    count = 0
    m = 0
    while m < limit:
        count = count + 1
        m = m + k
    return count

print(count_multiples(7, 100))
```
```python tests
assert count_multiples(7, 100) == 14, f"7, 14, ..., 98: expected 14, got {count_multiples(7, 100)}"
assert count_multiples(5, 10) == 1, "only 5 is a positive multiple of 5 below 10"
assert count_multiples(3, 3) == 0, "3 is not strictly less than 3"
assert count_multiples(1, 1) == 0
assert count_multiples(4, 13) == 3, "4, 8, 12"
assert count_multiples(10, 101) == 10
```

:::hint
For `k = 5, limit = 10` the answer is 1 (just 5). Trace: which values of `m` get counted?
Is 0 a *positive* multiple?
:::

:::solution
```python
def count_multiples(k, limit):
    count = 0
    m = k
    while m < limit:
        count = count + 1
        m = m + k
    return count

print(count_multiples(7, 100))
```
Tracing the buggy version with `k = 5, limit = 10`: `m` = 0 is counted (count 1), then
`m` = 5 is counted (count 2), then `m` = 10 fails `10 < 10`. It returns 2, because it
counts **0**, which is not a positive multiple. Starting `m` at `k` fixes it. Shrinking the
input from (7, 100) to (5, 10) made the bug visible in three rows instead of fifteen:
that's "make it small" in action. The test `count_multiples(3, 3)` guards the other
boundary: a multiple equal to the limit must not be counted.
:::
:::

:::exercise [hard] The leap year that wasn't
This function claims 1900 was a leap year (it wasn't). First, without running anything,
form a hypothesis about **which inputs** it gets wrong. Predict the smallest year from
1800 onwards for which it's wrong, then test your prediction and fix the function.

```python starter
def is_leap(year):
    leap = False
    if year % 4 == 0:
        leap = True
    elif year % 100 == 0:
        leap = False
    elif year % 400 == 0:
        leap = True
    return leap

print(is_leap(1900))
```
```python tests
assert is_leap(2000) == True, "2000 was a leap year (divisible by 400)"
assert is_leap(1900) == False, "1900 was not (divisible by 100 but not 400)"
assert is_leap(2024) == True
assert is_leap(2023) == False
assert is_leap(1800) == False
assert is_leap(2100) == False
assert is_leap(2400) == True
```

:::hint
In an `if/elif` chain only the first true branch runs. Which years reach the
`year % 100 == 0` test? Can any year divisible by 100 get past the first test?
:::

:::solution
```python
def is_leap(year):
    leap = False
    if year % 400 == 0:
        leap = True
    elif year % 100 == 0:
        leap = False
    elif year % 4 == 0:
        leap = True
    return leap

print(is_leap(1900))
```
**Hypothesis:** every year divisible by 100 is also divisible by 4, so it is caught by the
first test and called a leap year; the century rule can never be reached. **Prediction:**
the function is wrong for exactly the century years *not* divisible by 400, so the
smallest from 1800 onwards is **1800** itself. **Experiment:** `is_leap(1800)` returns
`True`, but 1800 was not a leap year. Confirmed. (Century years divisible by 400, such as
2000, come out right by luck, which is why testing only 2000 would have hidden the bug.)

**Fix:** order the tests from most specific to least, as in lesson 3's flowchart. The
tests then cover one year for every path through the chain, plus the boundaries 1800,
1900, 2100 and 2400.
:::
:::

:::summary
- Bugs come in three kinds: **syntax errors** (caught before running), **runtime errors** or exceptions (crash at a line, with a named error), and **logic errors** (wrong answers, no message).
- Debug with the **scientific method**: observe exactly, form one **testable hypothesis**, predict what an experiment will show, change or print **one** thing, conclude, repeat.
- First **make it fail** reliably, then **make it small**: a minimal failing example often reveals the bug by itself.
- **Divide and conquer** with checkpoints: work out expected values first, then halve the search space each time.
- **Rubber-duck debugging**: explain every line out loud; it's tracing in disguise.
- Agans' rules: understand the system, make it fail, quit thinking and look, divide and conquer, change one thing at a time, keep an audit trail, check the plug, get a fresh view, and if you didn't fix it, it ain't fixed.
- A fix is finished only when the original case passes, other cases still pass (no **regression**), and you can explain why. `assert` turns those checks into code.
:::
