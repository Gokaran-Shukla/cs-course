---
title: "Errors and how to read them"
minutes: 50
objectives:
  - "Tell apart syntax errors, runtime errors and logic errors"
  - "Read a traceback from the bottom up and find the line that failed"
  - "Recognise the eight most common Python errors and know the usual fix for each"
  - "Find logic errors by testing and by printing intermediate values"
  - "Debug calmly: one change at a time, checking each fix"
---

In 1947, engineers working on the Harvard Mark II computer traced a fault to a moth
trapped in one of its relays. They taped it into the logbook with the note "First actual
case of bug being found", and Grace Hopper, a pioneer of programming languages, loved to
tell the story. Engineers had called faults "bugs" for decades before that, but the moth
made the word famous. Today's bugs are usually typing slips or muddled logic rather than
insects, and your programs will have them: everyone's do. The difference between a
frustrated beginner and a calm professional isn't the number of bugs. It's that the
professional *reads the error message*, which is Python handing you a free, instant bug
report. This lesson teaches you to read it.

## Three kinds of error

Imagine following a recipe. Three different things can go wrong:

1. A sentence is garbled: "Mix the flour and the until." You can't even start; you stop
   and say "this doesn't make sense".
2. Every sentence is fine, but halfway through it says "add three eggs" and the fridge
   is empty. You start, then have to stop.
3. The recipe is perfectly clear and you follow every step, but it says *salt* where it
   meant *sugar*. Nothing stops you, and the cake comes out of the oven looking lovely.
   It's only when you taste it that you find out.

Programs fail in the same three ways:

| Kind | When it shows up | Example | Python's reaction |
|---|---|---|---|
| **Syntax error** | before anything runs | `print("hi"` | refuses to start: `SyntaxError` |
| **Runtime error** (also called an **exception**) | while running, at the faulty line | `10 / 0` | runs the earlier lines, then stops with an error |
| **Logic error** | only when you check the answer | `average = a + b / 2` | no message at all: just a wrong result |

Syntax errors are the easiest: Python tells you before anything happens. Logic errors
are the hardest, because Python can't know what you *meant*. Most of this lesson is about
the first two, which come with messages, and then about hunting the third kind, which
doesn't.

You can see the difference between syntax and runtime errors by running these two
programs. In the first, the error is a runtime error on line 2, so line 1 runs:

```python run expect-error
print("Line 1 runs")
print(10 / 0)
print("Line 3 never runs")
```

In the second, the error is a syntax error on line 2, so **nothing** runs, not even
line 1, because Python checks the grammar of the whole program first:

```python run expect-error
print("Line 1 does not run")
print("oops"
print("Line 3")
```

## Anatomy of a traceback

When a runtime error stops a program, Python prints a **traceback**: a report of where
the program was and what went wrong. Run this program, which contains a typo:

```python run expect-error
price = 4
quantity = 3
total = price * quantity
print("Total:", totl)
```

You'll see something like this (the exact layout varies slightly between Python versions):

```text
Traceback (most recent call last):
  File "<exec>", line 4, in <module>
    print("Total:", totl)
                    ^^^^
NameError: name 'totl' is not defined. Did you mean: 'total'?
```

Read a traceback **from the bottom up**:

| Part | What it tells you |
|---|---|
| `NameError` | the **error type**: what *kind* of problem. Learn the common ones below. |
| `name 'totl' is not defined...` | the **message**: the details of this particular problem |
| `Did you mean: 'total'?` | a **suggestion**: recent versions of Python often guess the fix |
| `^^^^` | markers under the exact part of the line that failed |
| `print("Total:", totl)` | a copy of the line that failed |
| `line 4` | the **line number**: where to look |
| `File "<exec>"` | which file. On this page your code has no file name, so it's called `<exec>`; on your own computer you'll see your file's name. |
| `Traceback (most recent call last):` | the heading. "Most recent call last" will make sense once you write functions: when one function calls another, the traceback lists each step, and the step that failed is last. |

So the error says, in plain English: *on line 4, you used the name `totl`, and I don't
know any variable called that; perhaps you meant `total`?* That's the whole diagnosis.
The fix takes two seconds.

:::tip Read the last line first, every time
Beginners often see a block of red text, feel a jolt of panic and skim past it. Train
yourself to do the opposite: go straight to the **last line** and read it slowly, word by
word. Then look at the line number. Nine times out of ten you'll know what's wrong before
you've finished reading.
:::

## A field guide to common errors

You'll meet the same few errors again and again. Here they are, with a typical cause
and fix for each. Run each example to see the real message.

### `SyntaxError`: broken grammar

The code doesn't follow Python's grammar: a missing bracket or quote, a stray symbol, an
operator with nothing after it.

```python run expect-error
total = 10 +
print(total)
```

`10 +` is missing the number to add. Python shows a caret `^` where it gave up. For an
unclosed bracket or quote, recent versions say exactly that, e.g.
`SyntaxError: '(' was never closed`. **Fix:** look at the line shown *and the line
before it*, and check every bracket and quote has a partner.

### `IndentationError`: unexpected spaces at the start of a line

In Python, spaces at the start of a line, called **indentation**, have meaning. You'll use
them deliberately in the next module, for `if` statements and loops. Until then, every
line must start at the very left:

```python run expect-error
x = 5
  y = 6
```

`IndentationError: unexpected indent`. **Fix:** remove the spaces before `y`. This often
happens after copying and pasting code.

### `NameError`: a name Python doesn't know

You used a variable or function that doesn't exist (yet): a typo, a capital letter, a
missing quote, or a variable used before the line that creates it.

```python run expect-error
message = "hi"
print(mesage)
```

**Fix:** check spelling and capitals; check the variable is assigned *above* where it's
used. A missing pair of quotes causes this too: `print(hello)` looks for a variable called
`hello`, whereas you meant the text `"hello"`.

### `TypeError`: the wrong type for this operation

You tried to do something with a value of a type that doesn't support it: adding a
string to a number, asking for the length of a number, calling something that isn't a
function.

```python run expect-error
age = 30
print("Age: " + age)
```

`TypeError: can only concatenate str (not "int") to str`. Python can't add text and a
number. **Fix:** convert (`str(age)`), or use an f-string: `f"Age: {age}"`. When you see
`TypeError`, ask: *what type is each value on this line, and what type did I think it
was?*

### `ValueError`: right type, impossible value

The type is acceptable, but this particular value isn't. The classic case is converting
text that doesn't look like a number:

```python run expect-error
quantity = int("three")
```

`ValueError: invalid literal for int() with base 10: 'three'`. `int` happily takes
strings, just not this one. It's the error you get when a user types letters at a prompt
that wanted a number. **Fix:** check what the value actually is (print it!) and convert
appropriately, e.g. `float` for `"2.5"`.

### `ZeroDivisionError`: dividing by zero

```python run expect-error
people = 0
share = 100 / people
```

Division by zero has no answer in maths, so Python stops. `//` and `%` by zero do the same.
**Fix:** find out why the divisor is zero. Often it's an input you didn't expect,
such as nobody signing up. You'll learn to check for this with `if` in the next module.

### `IndexError`: no such position

```python run expect-error
word = "cat"
print(word[3])
```

`IndexError: string index out of range`. `"cat"` has indices 0, 1 and 2. **Fix:**
remember indices start at 0, so the last one is `len(word) - 1`, or `-1`.

### `AttributeError`: no such method

```python run expect-error
name = "ada"
print(name.uppr())
```

`AttributeError: 'str' object has no attribute 'uppr'. Did you mean: 'upper'?`. The
value has no method (or other **attribute**, meaning anything you reach with a dot)
of that name. **Fix:** usually a spelling mistake; the suggestion often names the right
one. It can also mean the value isn't the type you think: numbers have no `upper` method.

Here's the whole field guide on one card:

| Error | Plain-English meaning | First thing to check |
|---|---|---|
| `SyntaxError` | "I can't read this." | brackets, quotes, operators, on this line and the one before |
| `IndentationError` | "Why does this line start with spaces?" | spaces at the start of the line |
| `NameError` | "I don't know that name." | spelling, capitals, quotes, order of lines |
| `TypeError` | "I can't do that with this type." | the type of every value on the line |
| `ValueError` | "I can't do that with this value." | the actual value (print it) |
| `ZeroDivisionError` | "You divided by zero." | where the divisor came from |
| `IndexError` | "That position doesn't exist." | the length, and counting from 0 |
| `AttributeError` | "This value has no such method." | spelling of the method; the value's type |

## Where the error appears isn't always where the bug is

Python reports the line where it *noticed* the problem. Usually that's the line with the
mistake, but not always. Consider:

```python run expect-error
age = input("How old are you? ")
months = age * 12
print("You are about", months + 6, "months old")
```

Whatever number you type, the crash is a `TypeError` on **line 3**. But line 3 is fine.
The real mistake is on **line 1**, which forgot to convert the input to a number. Then line
2 did something legal but unintended: it repeated the *text* twelve times (`"5" * 12` is
`"555555555555"`), and only on line 3, adding a number to that text, did Python notice.

So when the reported line looks correct, ask: *where did these values come from?* Trace
each variable on the failing line back to where it was last assigned, as in the trace
tables of lesson 2. Bugs are found by working backwards from the symptom to the cause.

## Logic errors and debugging with `print`

A logic error produces no message, so the first challenge is noticing it at all. That's
why lesson 5's habit matters: **test with inputs whose answers you know**. Once you know
an answer is wrong, you need to find *where* it goes wrong. The simplest and most widely
used tool is to **print the intermediate values** and see which one first goes astray.

Here's a program meant to convert a running time of 1 hour 30 minutes into hours, to
work out a speed. It runs, but the speed is wrong:

```python run
distance_km = 15
hours = 1
minutes = 30
total_hours = hours + minutes / 100
speed = distance_km / total_hours
print("Speed (km/h):", speed)
```

15 km in an hour and a half should be 10 km/h, but it prints about 11.5. Let's look
inside. A handy trick: inside an f-string, writing `{x=}` prints both the expression and
its value, which is perfect for debugging:

```python run
distance_km = 15
hours = 1
minutes = 30
total_hours = hours + minutes / 100
print(f"DEBUG {total_hours=}")
speed = distance_km / total_hours
print("Speed (km/h):", speed)
```

`total_hours=1.3`. An hour and a half is 1.5 hours, so the bug is on line 4: an hour has
60 minutes, not 100. Change it to `minutes / 60` and the speed becomes `10.0`. Then delete
the debug line.

This is the scientific method in miniature:

1. **Observe**: the output is wrong (we knew because we tested with an answer we could check).
2. **Hypothesise**: "maybe `total_hours` is wrong".
3. **Experiment**: print it.
4. **Conclude** and fix, then **test again** to confirm.

:::tip Rubber duck debugging
Many programmers keep a rubber duck on their desk. When stuck, they explain their code
to the duck, line by line, out loud: "this line takes the minutes and divides by 100,
because there are 100... oh." Saying exactly what each line does forces you to notice
the step where what you *meant* and what you *wrote* differ. A friend, a pet or a notebook
works just as well.
:::

:::example Fixing a program with several bugs
**Problem.** This program should ask for a price and a quantity and print the total
with 10% discount. It has three bugs. Fix them one at a time.

```python run expect-error
price = float(input("Price: ")
qty = int(input("Quantity: "))
total = price * qty
discount = total * 10 / 100
print(f"You pay {total + discount:.2f}")
```

**Plan.** Run it, read the error, fix only that, run again. Repeat until it runs, then
test the answer by hand.

**Solution.**

1. **First run:** `SyntaxError: '(' was never closed`, pointing at line 1. Count the
   brackets on line 1: `float(` and `input(` open two, but only one `)` closes. Add a
   second `)`.
2. **Second run:** the program now runs. Typing a price of `5` and a quantity of `2`
   gives `You pay 11.00`. No error message, but is it right? By hand: 5 × 2 = 10, minus
   10% is 9.00. So there's a **logic error**.
3. **Locate it:** the discount is 1.00, which is correct. But the last line *adds* it:
   `total + discount`. A discount should be subtracted. Change `+` to `-`.
4. **Third run:** `You pay 9.00`. Correct.

But the problem said *three* bugs. Test an edge case: a quantity of `1.5` (perhaps
1.5 kg of cheese). `ValueError: invalid literal for int() with base 10: '1.5'`. If
fractional quantities are allowed, `int` is the wrong conversion: use `float`.

```python run
price = float(input("Price: "))
qty = float(input("Quantity: "))
total = price * qty
discount = total * 10 / 100
print(f"You pay {total - discount:.2f}")
```

**Check.** Price 5, quantity 2: 9.00. Price 4, quantity 1.5: 6 minus 0.60 is 5.40. Both
correct by hand.

Notice how each fix revealed the next problem. **A new error message after a fix is
progress**, not failure: it means Python got further through your program.
:::

:::example Decoding an unfamiliar error
**Problem.** You run this and get an error you've never seen. Work out what it means
without searching the web.

```python run expect-error
word = "hello"
count = len(word)
print(count.upper())
```

**Plan.** Read the last line, word by word; then look at the line it points to; then
think about the types involved.

**Solution.**

1. The last line reads: `AttributeError: 'int' object has no attribute 'upper'`.
2. Word by word: an **`int`** value was asked for an **attribute** (something after a dot)
   called **`upper`**, and it doesn't have one.
3. The line is `print(count.upper())`. So `count` is an `int`. Of course it is: `len`
   returns a number, 5.
4. `upper` is a *string* method. Numbers have no capital letters! The programmer probably
   meant `word.upper()`.

**Check.** Change it to `print(word.upper())` and it prints `HELLO`. The general lesson:
when an error names a type you didn't expect (here `'int'`), the bug is often that a
variable holds a different type from what you think. Print `type(count)` to be sure.
:::

## Habits of calm debuggers

1. **Read the whole last line** of the traceback, then the line number and the markers.
2. **Look at the reported line and the lines just before it.**
3. **Change one thing at a time**, and run again after each change. If you change five
   things at once and it works (or breaks differently), you won't know which change did
   it.
4. **Never assume a program is right because it runs.** Test with known answers and edge
   cases.
5. **Print to see**, don't guess. A few well-placed `print`s beat an hour of staring.
6. **Make the smallest program that shows the bug.** If a long program fails, copy the
   suspicious lines into a fresh box and experiment with them alone.
7. **Take a break.** A surprising number of bugs are found on the walk back from making a
   cup of tea.

:::warning Common mistakes when dealing with errors
1. **Reading only the first line of the traceback.** The useful information is at the
   **bottom**.
2. **Assuming the bug is on the reported line.** It's where Python *noticed*; the cause
   may be earlier, such as a missing conversion or a bracket left open on the line above.
3. **Fixing symptoms instead of causes.** Wrapping a value in `str()` to make a
   `TypeError` go away may hide the real bug (a number that should never have been text).
4. **Changing several things at once**, then not knowing which change mattered.
5. **Copying a fix you don't understand.** If you can't explain why it works, you haven't
   finished debugging.
6. **Treating "no error" as "correct".** Logic errors are silent. Check the answer.
:::

:::quiz Quick check
- q: "A program has a `SyntaxError` on line 5. How many of lines 1 to 4 run?"
  options: ["None of them", "All four", "Only line 4", "It depends on what lines 1 to 4 do"]
  answer: A
  solution: |
    1. Python checks the grammar of the *whole* program before running any of it.
    2. A syntax error anywhere means the program never starts.
    3. So **none** of the lines run. Options B and C describe a *runtime* error, where the lines before the faulty one do run.
- q: "Which error does `print(\"Score: \" + 10)` raise?"
  options: ["`SyntaxError`", "`NameError`", "`TypeError`", "`ValueError`"]
  answer: C
  solution: |
    1. The grammar is fine (two values joined by `+`), so it isn't a `SyntaxError`.
    2. There are no unknown names, so it isn't a `NameError`.
    3. `+` between a `str` and an `int` is not supported: that's a problem with the **types**, so **`TypeError`**.
    4. `ValueError` is for a right type with an impossible value, such as `int("abc")`.
- q: "Which of these are logic errors rather than syntax or runtime errors? Select all that apply."
  type: multi
  options: ["`hours = minutes / 100` when converting minutes to hours", "`print(\"total\"` with no closing bracket", "`area = length + width` for a rectangle's area", "`x = int(\"2.5\")`"]
  answer: [A, C]
  solution: |
    1. A runs without complaint but uses 100 instead of 60 minutes per hour: a wrong answer, no message. **Logic error.**
    2. B breaks the grammar: `SyntaxError`, caught before running.
    3. C runs fine but adds instead of multiplying: **logic error**.
    4. D stops the program with a `ValueError` while running: a runtime error.
    5. So **A and C**.
- q: "You see `IndexError: string index out of range` on the line `print(code[8])`. What is the most likely cause?"
  options: ["`code` has 8 or fewer characters", "`code` is not defined", "`code` is a number", "`print` is misspelled"]
  answer: A
  solution: |
    1. `IndexError` means the position asked for doesn't exist.
    2. Index 8 exists only if the string has at least 9 characters (indices 0 to 8).
    3. So `code` has **8 or fewer characters**. If `code` were undefined we'd get `NameError` (B); if it were a number, indexing would give a `TypeError` (C); a misspelled `print` gives `NameError` (D).
- q: "Which are good debugging habits? Select all that apply."
  type: multi
  options: ["Read the last line of the traceback first", "Change several lines at once to save time", "Print intermediate values to see where they go wrong", "Assume the program is correct once it runs without errors", "Test with an input whose answer you already know"]
  answer: [A, C, E]
  solution: |
    1. A: the last line names the error type and the details. Good habit.
    2. B: changing several things at once hides which change mattered. Bad habit.
    3. C: printing values replaces guessing with evidence. Good habit.
    4. D: logic errors produce no message, so running isn't proof of correctness. Bad habit.
    5. E: a known answer is how you detect logic errors. Good habit.
    6. So **A, C and E**.
:::

## Going deeper: catching errors

:::aside A first look at `try` and `except`
Sometimes an error isn't a bug in your code but something you can expect, like a user
typing `ten` where you asked for a number. Python lets you **catch** such an error and
respond to it instead of crashing:

```python run
text = "ten"
try:
    number = int(text)
    print("You typed", number)
except ValueError:
    print("That wasn't a whole number. Please type digits, like 10.")
```

Python tries the indented lines under `try:`. If one of them raises a `ValueError`, it
jumps to the lines under `except ValueError:` instead of stopping. The indentation (the
spaces at the start of those lines) shows which lines belong to which part; you'll learn
the rules for it properly in the *Control flow* module, where you'll also learn to ask the
user again until they type something valid. For now, the point is that error types like
`ValueError` aren't just labels in messages: programs can recognise them and react.
:::

## Exercises

Every exercise here is a broken program for you to repair, which is exactly what
debugging is. Run the starter first and read the error before you change anything.

:::exercise [easy] The vanishing total
Fix this program so it runs and `total` is 17.

```python starter
apples = 5
pears = 12
Total = apples + pears
print("Total fruit:", total)
```
```python tests
assert total == 17, f"total should be 17, got {total!r}"
```

:::solution
```python
apples = 5
pears = 12
total = apples + pears
print("Total fruit:", total)
```
The error is `NameError: name 'total' is not defined` (perhaps with "Did you mean:
'Total'?"). Python is case-sensitive, so `Total` and `total` are different names. Using
lower case in both places follows the snake_case convention from lesson 2.
:::
:::

:::exercise [easy] Mixing text and numbers
This program crashes. Fix it so that `label` is exactly `"Items in basket: 3"`.

```python starter
count = 3
label = "Items in basket: " + count
print(label)
```
```python tests
assert label == "Items in basket: 3", f"label should be 'Items in basket: 3', got {label!r}"
assert count == 3, "keep count as the number 3"
```

:::solution
```python
count = 3
label = f"Items in basket: {count}"
print(label)
```
The error is `TypeError: can only concatenate str (not "int") to str`. You can't `+` a
string and a number. An f-string converts the number for you; `"Items in basket: " +
str(count)` also works. We keep `count` a number in case the program needs to do maths
with it later.
:::
:::

:::exercise [easy] Name that error
For each line below, predict which error it raises, and store the error's name as a
string (for example `"NameError"`) in `e1` to `e6`. Predict first, then check by running
each line on its own in the editor.

1. `print("hello"`
2. `print(hello)`
3. `5 + "5"`
4. `int("5.5")`
5. `"abc"[3]`
6. `7 // 0`

```python starter
e1 = ""
e2 = ""
e3 = ""
e4 = ""
e5 = ""
e6 = ""
```
```python tests
_cases = ['print("hello"', 'print(hello)', '5 + "5"', 'int("5.5")', '"abc"[3]', '7 // 0']
_answers = [e1, e2, e3, e4, e5, e6]
for _i in range(6):
    try:
        exec(compile(_cases[_i], "<case>", "exec"), {})
        _real = "no error"
    except Exception as _err:
        _real = type(_err).__name__
    assert _answers[_i] == _real, f"e{_i + 1} is wrong: {_cases[_i]} does not raise {_answers[_i]!r}. Run it and read the last line."
```

:::solution
```python
e1 = "SyntaxError"
e2 = "NameError"
e3 = "TypeError"
e4 = "ValueError"
e5 = "IndexError"
e6 = "ZeroDivisionError"
```
1. The bracket is never closed: broken grammar, `SyntaxError`.
2. Without quotes, `hello` is a variable name, and there's no such variable: `NameError`.
3. An `int` plus a `str` isn't supported: `TypeError`.
4. `int` accepts strings, but `"5.5"` isn't a whole number: `ValueError`.
5. `"abc"` has indices 0 to 2, so 3 is out of range: `IndexError`.
6. Floor division by zero: `ZeroDivisionError`.
:::
:::

:::exercise [medium] Average speed
This program runs without any error message, but prints the wrong speed. A cyclist rode
150 km in 2 hours 30 minutes, so the speed should be 60 km/h. Find and fix the logic error
so that `speed` is `60.0`. Use a debugging `print` to find it.

```python starter
distance_km = 150
hours = 2
minutes = 30
total_hours = hours + minutes / 100
speed = distance_km / total_hours
print(f"Average speed: {speed:.1f} km/h")
```
```python tests
assert total_hours == 2.5, f"total_hours should be 2.5, got {total_hours!r}"
assert speed == 60.0, f"speed should be 60.0, got {speed!r}"
```

:::hint
Add `print(f"{total_hours=}")` after line 4. Is 2 hours 30 minutes really 2.3 hours?
:::

:::solution
```python
distance_km = 150
hours = 2
minutes = 30
total_hours = hours + minutes / 60
speed = distance_km / total_hours
print(f"Average speed: {speed:.1f} km/h")
```
Printing `total_hours` shows `2.3`, but half an hour is 0.5 hours, because an hour has 60
minutes, not 100. With `/ 60` it becomes 2.5, and 150 / 2.5 = 60.0. This is the bug from
the lesson in a new setting, and it's very common: time is one of the few everyday
quantities that isn't counted in tens.
:::
:::

:::exercise [medium] Price with a currency sign
A program receives prices as text with a currency sign in front, like
`price_text = "£4.50"`. The program below crashes. Fix it so that `price` is the number
`4.5` and `total` (for `qty = 3`) is `13.5`. Your fix should still work for other prices
like `"£12.99"`.

```python starter
price_text = "£4.50"
qty = 3
price = float(price_text)
total = price * qty
print(f"Total: £{total:.2f}")
```
```python tests
assert price == 4.5, f"price should be 4.5, got {price!r}"
assert total == 13.5, f"total should be 13.5, got {total!r}"
```

:::hint
The error is a `ValueError`: `float` can't read the `£`. Use a slice from lesson 4 to drop
the first character before converting.
:::

:::solution
```python
price_text = "£4.50"
qty = 3
price = float(price_text[1:])
total = price * qty
print(f"Total: £{total:.2f}")
```
`float("£4.50")` fails because `£` isn't part of a number. `price_text[1:]` is the slice
from index 1 to the end, `"4.50"`, which converts cleanly. `price_text.replace("£", "")`
works too, and would also cope with a sign that isn't at the very start. The type was
right (a string) but the value wasn't convertible: the definition of a `ValueError`.
:::
:::

:::exercise [medium] Three bugs in a receipt
This receipt program has three bugs: one syntax error, one runtime error and one logic
error. Fix them so that `subtotal` is `12.0`, `tax` is `1.8` (15% of the subtotal), and
`total` is `13.8`.

```python starter
pen_price = 1.5
pens = "4"
book_price = 6.0
subtotal = pen_price * pens + book_price
tax = subtotal * 15 / 100
total = subtotal - tax
print(f"Subtotal: {subtotal:.2f}"
print(f"Tax: {tax:.2f}")
print(f"Total: {total:.2f}")
```
```python tests
assert subtotal == 12.0, f"subtotal should be 12.0, got {subtotal!r}"
assert abs(tax - 1.8) < 1e-9, f"tax should be 1.8, got {tax!r}"
assert abs(total - 13.8) < 1e-9, f"total should be 13.8, got {total!r}. Should tax be added or subtracted?"
```

:::hint
Run it: the syntax error shows first (count the brackets on each `print` line). After
fixing that, the runtime error appears: what type is `pens`? Once it runs, check the
total by hand: does tax make the price go up or down?
:::

:::solution
```python
pen_price = 1.5
pens = 4
book_price = 6.0
subtotal = pen_price * pens + book_price
tax = subtotal * 15 / 100
total = subtotal + tax
print(f"Subtotal: {subtotal:.2f}")
print(f"Tax: {tax:.2f}")
print(f"Total: {total:.2f}")
```
1. **Syntax error:** the first `print` is missing its closing `)`. Python reports this
   before running anything, even though it's on line 7.
2. **Runtime error:** `pens` was the string `"4"`, so `pen_price * pens` is a float times
   a string: `TypeError`. Make it the number `4` (or convert with `int(pens)`).
3. **Logic error:** tax is added to a price, not subtracted. With `-`, the program ran
   happily and printed 10.20, a wrong answer with no warning.

Notice the order in which they appeared: syntax first (before running), runtime next
(when the line was reached), logic last (only when we checked the answer by hand).
:::
:::

:::exercise [hard] Broken initials
This program should turn `full_name = "grace hopper"` into the initials `"G.H."`. It has
several bugs, of different kinds. Fix them all so that `initials` is `"G.H."`, and make
sure your fix also works for `"alan turing"` (giving `"A.T."`).

```python starter
full_name = "grace hopper"
space = full_name.find(" ")
first = full_name[:space]
last = full_name[space:]
initials = first[1].upper + "." + last[0].upper() + "."
print(initials)
```
```python tests
assert initials == "G.H.", f"initials should be 'G.H.', got {initials!r}"
assert first == "grace", f"first should be 'grace', got {first!r}"
assert last == "hopper", f"last should be 'hopper', got {last!r}. Does your slice include the space?"
```

:::hint
Run it and read the error. The `TypeError` mentions a method: what's missing after
`upper`? Then print `first`, `last` and their first characters to find the remaining
problems. Remember indices start at 0, and a slice includes its start index.
:::

:::solution
```python
full_name = "grace hopper"
space = full_name.find(" ")
first = full_name[:space]
last = full_name[space + 1:]
initials = first[0].upper() + "." + last[0].upper() + "."
print(initials)
```
There are three bugs:

1. `first[1].upper` is missing its brackets, so it's the *method itself*, not its result.
   Adding it to a string gives a `TypeError` (a "builtin_function_or_method" can't be
   added to a `str`). Add `()` to call it.
2. `first[1]` is the *second* letter, `r`: an off-by-one logic error. The first letter is
   `first[0]`.
3. `full_name[space:]` starts *at* the space, so `last` is `" hopper"` and `last[0]` is
   a space. The result would be `"G. ."` with no error message. Start one character
   later: `space + 1`.

Bugs 2 and 3 only showed up once bug 1 was fixed, and only because we checked the result.
Printing `first`, `last`, `first[0]` and `last[0]` is the quickest way to see them.
:::
:::

:::exercise [hard] Time stamp to seconds
A sports timer records times as text in the form `"HH:MM:SS"`. This program should
convert `stamp = "01:05:30"` into `total_seconds = 3930`, but it has bugs. Fix them. Your
fix must work for any time in this format, such as `"00:00:59"` (59) or `"10:00:00"`
(36000).

```python starter
stamp = "01:05:30"
hours = int(stamp[0:2])
minutes = int(stamp[2:4])
seconds = int(stamp[6:9])
total_seconds = hours * 3600 + minutes * 360 + seconds
print(stamp, "is", total_seconds, "seconds")
```
```python tests
assert hours == 1, f"hours should be 1, got {hours!r}"
assert minutes == 5, f"minutes should be 5, got {minutes!r}"
assert seconds == 30, f"seconds should be 30, got {seconds!r}"
assert total_seconds == 3930, f"total_seconds should be 3930, got {total_seconds!r}"
```

:::hint
Draw the string with its indices underneath, as in lesson 4: `0 1 : 0 5 : 3 0` is at
indices 0 to 7. Which indices hold the minutes? Then check the conversion factor for
minutes: how many seconds in a minute?
:::

:::solution
```python
stamp = "01:05:30"
hours = int(stamp[0:2])
minutes = int(stamp[3:5])
seconds = int(stamp[6:8])
total_seconds = hours * 3600 + minutes * 60 + seconds
print(stamp, "is", total_seconds, "seconds")
```
Drawing the indices settles the slices:

```text
 0   1   2   3   4   5   6   7
 0   1   :   0   5   :   3   0
```

1. `stamp[2:4]` is `":0"`, and `int(":0")` raises a `ValueError`. That's the crash you see
   first. The minutes are at indices 3 and 4, so the slice is `[3:5]`.
2. `stamp[6:9]` happens to work, because slicing past the end is allowed, but `[6:8]`
   says exactly what we mean. (Not every bug crashes; this one was only untidy.)
3. `minutes * 360` is a logic error: a minute has 60 seconds. With 360 the program would
   run and give 5,430 for this input, a wrong answer with no message.

Check by hand: 1 × 3,600 + 5 × 60 + 30 = 3,600 + 300 + 30 = 3,930. Also try `"00:00:59"`
and `"10:00:00"` to test the edge cases.
:::
:::

:::summary
- There are three kinds of error: **syntax errors** (broken grammar, nothing runs), **runtime errors** or **exceptions** (the program stops at the faulty line), and **logic errors** (no message, wrong answer).
- Read a **traceback** from the bottom: the error type and message, then the markers, the line and the line number.
- Know the common errors: `SyntaxError`, `IndentationError`, `NameError`, `TypeError`, `ValueError`, `ZeroDivisionError`, `IndexError`, `AttributeError`, and what each usually means.
- The line where Python notices a problem isn't always where the mistake is: trace the values on that line back to where they came from.
- Find logic errors by **testing** with known answers, and locate them by **printing intermediate values** (`print(f"{x=}")`).
- Debug calmly and scientifically: one change at a time, run after each change, and treat each new error as progress.
:::
