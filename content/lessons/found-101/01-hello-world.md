---
title: "Hello, world: running your first program"
minutes: 30
objectives:
  - "Explain what a program is and what it means to run one"
  - "Write and run a program that prints text"
  - "Use `print` with several values, numbers and empty lines"
  - "Fix the three most common beginner mistakes with `print`"
---

Every app on your phone, every website and every simulation running on a supercomputer
began the same way: someone typed instructions and asked a computer to follow them.
In the next thirty minutes you will do exactly that, right here on this page, with
nothing to install. By the end you will have written several real programs.

## What is a program?

A **program** is a list of instructions written in a language a computer can follow.
**Running** (or **executing**) a program means asking the computer to carry out
those instructions, one after another, from top to bottom.

People write programs in **programming languages**. Each language has strict rules
about what you may write, called its **syntax**, just as English has rules about
spelling and grammar. The big difference: a person can understand a sentence with a
typo in it, but a computer cannot. If one character is wrong, the computer stops and
tells you so.

This course starts with **Python**, a language used by beginners and by professionals
at places like NASA, CERN, Google and nearly every university research lab. Python's
syntax is close to plain English, which makes it a good first language. Everything you
learn here carries over to other languages later.

:::note How the code on this page runs
The grey boxes with a green **Run** button contain real Python. When you press **Run**,
your browser downloads a complete Python system (once, about 10 MB) and runs the code
on your own device. You can edit the code before you run it. **Reset** puts the
original code back. On a computer, <kbd>Ctrl</kbd>+<kbd>Enter</kbd> also runs it.
:::

## Your first program

By tradition, the first program anyone writes in a new language displays the words
*Hello, world!* Press **Run**:

```python run
print("Hello, world!")
```

Below the code you should see:

```text
Hello, world!
```

Congratulations: you are now a programmer. Let's look closely at what you ran,
because every part of it matters.

| Part | Name | What it does |
|---|---|---|
| `print` | a **function** | a built-in command that displays something |
| `( )` | parentheses | hold the thing you give to the function |
| `"Hello, world!"` | a **string** | a piece of text; the quotes mark where it starts and ends |

A **string** is how Python stores text. The quotation marks are not part of the
text; they tell Python "the text starts here and ends here". That is why the output
shows `Hello, world!` without quotes.

The thing inside the parentheses is called an **argument**: the value you pass to the
function. `print` takes its argument and displays it as **output**.

:::tip Try it now
Change the text inside the quotes to your own name and press **Run** again. Then try
a whole sentence. You cannot break anything: **Reset** always brings the original back.
:::

## Many lines: programs run from top to bottom

A program can have as many instructions as you like. Python runs them in order, from
the first line to the last. Each `print` starts a new line of output.

```python run
print("Step 1: wake up")
print("Step 2: make tea")
print("Step 3: learn computer science")
```

Now swap two of the lines and run it again. The output changes order too. This idea,
that the order of instructions is the order things happen, is called **sequence**, and
it is the first of the three building blocks of every program. (You will meet the other
two, *selection* and *repetition*, in the next modules.)

## Printing numbers and doing sums

`print` can also display numbers. Numbers are written without quotes:

```python run
print(42)
print(3.14159)
print(7 + 5)
print(7 * 6)
```

Look at the third and fourth lines. Python worked out `7 + 5` **before** printing,
and printed the result, `12`. In Python `*` means multiply (there is no `×` key on most
keyboards). Now compare these two lines:

```python run
print(7 + 5)
print("7 + 5")
```

The first prints `12`. The second prints `7 + 5`. Why? Because the quotes in the
second line make it a string: just text, which Python copies to the screen without
doing any maths. **Quotes mean "this is text, leave it alone."**

:::example A receipt
**Problem.** You buy 3 notebooks at 4 riyals each and a pen for 2 riyals. Write a
program that prints a small receipt with the total worked out by Python.

**Plan.** We need four lines of output: a heading, two item lines, and the total.
The item lines are fixed text, so they are strings. The total should be *calculated*,
so it must not be in quotes.

**Solution.**

1. Print the heading as a string.
2. Print each item as a string.
3. Print the total as an expression, `3 * 4 + 2`, with no quotes so Python calculates it.

```python run
print("RECEIPT")
print("3 notebooks at 4 each")
print("1 pen at 2")
print("Total:")
print(3 * 4 + 2)
```

**Check.** Three notebooks cost 12 and the pen 2, so the total is 14. The program prints
`14`. Note that Python multiplied before adding, just as in school maths. You will learn
the full rules in lesson 3.
:::

## Printing several things on one line

You can give `print` several arguments, separated by commas. It prints them on one line,
with a space between each:

```python run
print("Total:", 3 * 4 + 2)
print("I am", 30, "years old")
print(1, 2, 3, 4, 5)
```

This lets you mix text and calculated numbers on the same line, which is what most
programs do. The commas are not printed; they only separate the arguments.

`print` with nothing inside the parentheses prints an empty line, which is handy for
spacing out output:

```python run
print("First section")
print()
print("Second section")
```

:::example A times table
**Problem.** Print the first five lines of the 7 times table, in the form `7 x 1 = 7`.

**Plan.** Each line has some text (`7 x 1 =`) followed by a calculated value (`7 * 1`).
Using commas, we can put both on one line.

**Solution.**

```python run
print("7 x 1 =", 7 * 1)
print("7 x 2 =", 7 * 2)
print("7 x 3 =", 7 * 3)
print("7 x 4 =", 7 * 4)
print("7 x 5 =", 7 * 5)
```

**Check.** The output reads `7 x 1 = 7` up to `7 x 5 = 35`, all correct.

**Reflection.** Writing almost the same line five times is tedious. Imagine the table up
to 1,000! In module *Control flow* you'll learn **loops**, which repeat instructions for
you, and this program will shrink to two lines.
:::

## Comments: notes for humans

Anything after a `#` on a line is a **comment**. Python ignores it completely. Comments
are notes for people reading the code, including future you.

```python run
# This program greets the world.
print("Hello!")  # this part is a comment too
# print("This line does not run, because it starts with #")
```

Good comments explain *why* the code does something, not what it obviously does.
Programmers also "comment out" a line (put `#` in front) to switch it off temporarily
without deleting it.

## When things go wrong: your first errors

Errors are not failures. Every programmer, at every level, sees error messages every day.
The skill is reading them calmly. Run this program, which has a mistake in it:

```python run expect-error
print("Hello, world!)
```

You'll see something like:

```text
  File "<exec>", line 1
    print("Hello, world!)
          ^
SyntaxError: unterminated string literal (detected at line 1)
```

Read it from the bottom up:

1. **The last line names the problem**: a `SyntaxError`, meaning the code breaks
   Python's grammar rules. "Unterminated string literal" means a string was opened but
   never closed.
2. **The line number** (`line 1`) tells you where to look.
3. **The caret `^`** points at where Python noticed the problem: the opening quote, whose
   partner is missing.

The fix is to add the closing `"`. Fix it in the box above and run it again.

:::warning The three most common beginner mistakes
1. **Missing or mismatched quotes.** `print("hi)` or `print("hi')`. A string must start
   and end with the same kind of quote: `"hi"` or `'hi'`.
2. **Capital letters.** `Print("hi")` fails with `NameError: name 'Print' is not defined`.
   Python is **case-sensitive**: `print` and `Print` are different names, and only
   `print` exists.
3. **Missing parentheses.** `print "hi"` was allowed in the old Python 2, but in today's
   Python 3 it is a `SyntaxError`. You will see it in old tutorials online.

Also watch out for "smart quotes" (`“ ”`) pasted from word processors: Python only
accepts the straight quotes `"` and `'`.
:::

Here is the case-sensitivity error, so you'll recognise it:

```python run expect-error
Print("Hello")
```

`NameError` means Python met a name it doesn't know. When you see it, check the
spelling and capital letters first.

:::quiz Quick check
- q: "What does `print(10 - 4)` display?"
  options: ["`10 - 4`", "`6`", "`\"6\"`", "Nothing; it causes an error"]
  answer: B
  solution: |
    1. There are no quotes, so `10 - 4` is a calculation, not text.
    2. Python works out `10 - 4 = 6` first.
    3. `print` displays the result: **6**. Option A would need quotes around the sum; option C shows quotes, but `print` never shows the quotes of a string.
- q: "What does `print(\"10 - 4\")` display?"
  options: ["`6`", "`10 - 4`", "`\"10 - 4\"`", "An error"]
  answer: B
  solution: |
    1. The quotes make `"10 - 4"` a string: plain text.
    2. Python doesn't calculate inside strings; it copies the text as it is.
    3. `print` shows the text without its quotes: **10 - 4**.
- q: "Which of these lines run without an error? Select all that apply."
  type: multi
  options: ["`print('Hi')`", "`Print('Hi')`", "`print(\"Hi\")`", "`print(\"Hi')`"]
  answer: [A, C]
  solution: |
    1. A uses single quotes that match: fine.
    2. B uses a capital P. Python is case-sensitive, so `Print` is unknown: `NameError`.
    3. C uses double quotes that match: fine.
    4. D opens with `"` and closes with `'`. They don't match, so the string never ends: `SyntaxError`.
    5. So the correct set is **A and C**.
- q: "What is printed by `print(\"a\", 1 + 1, \"b\")`?"
  options: ["`a 2 b`", "`a1 + 1b`", "`a,2,b`", "`a 1 + 1 b`"]
  answer: A
  solution: |
    1. `print` has three arguments separated by commas: `"a"`, `1 + 1` and `"b"`.
    2. The middle one is a calculation, so it becomes `2`.
    3. `print` puts one space between arguments and does not print the commas.
    4. The output is **a 2 b**.
:::

## How Python runs your code, in a little more depth

:::aside What actually happens when you press Run
Your computer's processor cannot read Python directly; it only understands very
simple **machine instructions** (you'll meet them in the Computer Systems track).
A program called the **Python interpreter** reads your code, checks it against Python's
syntax rules, translates it into simpler instructions called **bytecode**, and then
carries those out one by one. That's why a `SyntaxError` appears *before* anything runs:
the interpreter checks the whole program's grammar first. Other kinds of error, like
`NameError`, appear only when the faulty line is reached, so the lines before it
still run. Try a program whose second line is `Print("x")`: the first line's output
still appears.
:::

## Exercises

:::exercise [easy] Introduce yourself
Write a program that prints three lines: your name, your city, and your favourite
subject. Each line should be a separate `print`.

```python starter
# Write three print statements below

```

:::solution
```python
print("Gokaran")
print("Turaif")
print("Physics")
```
Any three strings are correct. The point is one `print` per line, with each piece of
text inside matching quotes.
:::
:::

:::exercise [easy] Fix the bugs
This program has three bugs. Find and fix them so that it prints two lines.

```python starter
Print("Computers are fast)
print "and very literal"
```

:::hint
Check for: a capital letter, a missing quote, and missing parentheses.
:::

:::solution
```python
print("Computers are fast")
print("and very literal")
```
1. `Print` must be lower-case `print`.
2. The first string was missing its closing `"`.
3. The second line needed parentheses around the string: Python 3 requires them.
:::
:::

:::exercise [easy] Predict, then run
Without running it, write down exactly what this program prints. Then run it and check.

```python starter
print("2 + 2")
print(2 + 2)
print("2" , "+", 2, "=", 2 + 2)
```

:::solution
```text
2 + 2
4
2 + 2 = 4
```
Line 1 is a string, so it is printed as text. Line 2 is a calculation, so Python prints
its value, 4. Line 3 has five arguments; `print` separates them with single spaces.
:::
:::

:::exercise [medium] Seconds in a day
Use Python as a calculator to print how many seconds there are in a day, in a week, and
in a (non-leap) year. Each line should say what it is, for example
`Seconds in a day: 86400`. Let Python do all the arithmetic.

```python starter
# 60 seconds in a minute, 60 minutes in an hour, 24 hours in a day

```

:::hint
`print("Seconds in a day:", 60 * 60 * 24)`. Build the week and the year from the same idea.
:::

:::solution
```python
print("Seconds in a day:", 60 * 60 * 24)
print("Seconds in a week:", 60 * 60 * 24 * 7)
print("Seconds in a year:", 60 * 60 * 24 * 365)
```
Output: 86400, 604800 and 31536000. Writing `60 * 60 * 24` instead of typing `86400`
makes the program self-explaining: a reader can see where the number comes from.
:::
:::

:::exercise [medium] A box of stars
Print this shape exactly, using `print` only:

```text
*****
*   *
*   *
*****
```

```python starter

```

:::solution
```python
print("*****")
print("*   *")
print("*   *")
print("*****")
```
Spaces inside a string are printed exactly as you type them, so the middle rows need
three spaces between the stars.
:::
:::

:::exercise [medium] Your age in days
Write a program that prints roughly how many days old someone is who is 30 years old,
on one line like `30 years is about 10950 days`. Then add a second line that also counts
leap days (one extra day every 4 years) and prints `With leap days: 10957 days`
(30 // 4 = 7 leap days). Let Python do the arithmetic.

```python starter

```

:::hint
`//` divides and throws away the remainder: `30 // 4` is `7`. You'll learn more in lesson 3.
:::

:::solution
```python
print("30 years is about", 30 * 365, "days")
print("With leap days:", 30 * 365 + 30 // 4, "days")
```
`30 * 365` is 10950. Adding `30 // 4`, which is 7, gives 10957.
:::
:::

:::exercise [hard] A banner
Print a banner like the one below, with your own name. The border must be exactly as
wide as the middle line. Work out the widths yourself, then check them by running.

```text
+-------------------+
|  Hello, Gokaran!  |
+-------------------+
```

```python starter

```

:::hint
Count the characters in the middle line, including the `|` at each end. The top and
bottom lines must have the same number of characters: a `+` at each end and `-`
in between. In the next lesson you will see how Python can count and repeat characters
for you, so you won't have to count by hand.
:::

:::solution
```python
print("+-------------------+")
print("|  Hello, Gokaran!  |")
print("+-------------------+")
```
The middle line is 21 characters long: 2 bars, 4 spaces and the 15 characters of
`Hello, Gokaran!`. So the border needs `+`, 19 dashes, `+`. With a different name the
number of dashes changes. Counting by hand is error-prone, which is exactly the kind
of job programs are for. In lesson 4 you'll write `"-" * 19` and `len(...)` instead.
:::
:::

:::exercise [hard] Spot the difference
These two programs print the same thing. Explain in a sentence why, then write a third
version that prints the same output using a single `print` call with three arguments.

```python starter
# Program A
print("The answer is", 6 * 7)

# Program B
print("The answer is 42")
```

:::solution
Program A calculates `6 * 7 = 42` and prints it after the text, with a space added by
`print` between the two arguments; program B prints the finished text directly.
One version with three arguments:
```python
print("The answer", "is", 6 * 7)
```
`print` puts single spaces between the three arguments, giving `The answer is 42`.
:::
:::

:::summary
- A **program** is a list of instructions; **running** it makes the computer carry them out, top to bottom (**sequence**).
- `print(...)` displays its arguments. Several arguments separated by commas are printed on one line with spaces between them; `print()` prints an empty line.
- Text in quotes is a **string** and is printed as it is. Without quotes, Python **evaluates** the expression first: `print(7 + 5)` shows `12`.
- `#` starts a **comment**, which Python ignores.
- Read error messages from the bottom: the error type, the line number, the caret. `SyntaxError` means broken grammar; `NameError` means an unknown name, often a spelling or capital-letter slip.
:::
