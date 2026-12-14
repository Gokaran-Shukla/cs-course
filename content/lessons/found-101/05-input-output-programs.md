---
title: "Input, output and simple programs"
minutes: 50
objectives:
  - "Read text from the user with `input()` and convert it to numbers"
  - "Control how `print` separates and ends its output with `sep` and `end`"
  - "Format numbers with f-strings: decimal places, thousands separators, percentages and widths"
  - "Plan and write a complete input–process–output program, and test it with known answers"
---

Every program you've written so far does exactly the same thing every time you run it.
A cash machine doesn't: it asks how much you want, and then does something different for
£20 than for £200. A program that asks the user questions and responds to the answers
stops being a fixed script and becomes a *tool* that anyone can use. In this lesson you'll
write your first interactive programs, and learn to make their output look professional:
neatly rounded money, lined-up columns, proper percentages.

## Asking the user a question

The built-in function `input` lets a program ask the person running it for some text.
Run this. Your browser will pop up a box asking you to type something:

```python run
name = input("What is your name? ")
print(f"Nice to meet you, {name}!")
```

Here's what happens, step by step:

1. `input` displays its argument, `"What is your name? "`, called the **prompt**, so the
   user knows what to type.
2. The program **pauses** and waits while the user types and presses Enter.
3. `input` **returns** whatever they typed, as a string, and the assignment stores it in
   `name`. (The Enter key itself isn't included.)
4. The program carries on with the next line.

It's like a waiter taking your order: they ask a question, wait for your answer, write it
down on their pad (the variable), and then go off to do something with it.

:::tip End the prompt with a space
Notice the space after the question mark in `"What is your name? "`. In a terminal, the
user's typing appears straight after the prompt; without the space, it would be squashed
against it: `What is your name?Ada`.
:::

A program can ask as many questions as it needs:

```python run
city = input("Which city do you live in? ")
food = input("What's your favourite food? ")
print(f"The best {food} in {city} is just round the corner.")
```

## Input is always a string

Here's a program with a bug. Run it and type a number:

```python run expect-error
age = input("How old are you? ")
print("Next year you will be", age + 1)
```

It crashes with `TypeError: can only concatenate str (not "int") to str`. Even though you
typed digits, `input` **always** returns a string. To Python, `age` is the text `"30"`,
not the number 30, and text plus a number makes no sense (lesson 2). Keyboards produce
characters, not numbers; it's your program's job to decide what those characters mean.

The fix is to convert the text, using `int()` or `float()` from lesson 2:

```python run
age_text = input("How old are you? ")
age = int(age_text)
print("Next year you will be", age + 1)
```

Programmers usually do it in one line, by putting one function call inside another:

```python run
age = int(input("How old are you? "))
print("Next year you will be", age + 1)
```

Python evaluates **nested** calls from the inside out, like opening Russian dolls:
first `input(...)` runs and returns, say, `"30"`; then `int("30")` turns that into `30`;
finally the assignment stores `30` in `age`.

Which conversion should you use?

| The user types... | Use | Because |
|---|---|---|
| a count: people, items, years | `int(input(...))` | counts are whole numbers |
| a measurement or money: 1.75 m, 4.99 | `float(input(...))` | it may have a decimal point |
| a name, a word, a yes/no answer | `input(...)` alone | it's text already |

If the user types something that can't be converted, such as `ten` or `2.5` into
`int()`, the program stops with a `ValueError`. For now, that's acceptable: you'll learn to
read that error in lesson 6, and to handle it gracefully, asking again politely, in the
module on control flow and later on errors.

## More control over `print`

Lesson 1 showed that `print` puts a space between its arguments and starts a new line at
the end. You can change both, using two optional extras called `sep` and `end`:

```python run
print("2026", "12", "14", sep="-")
print("a", "b", "c", sep="")
print("Loading", end="")
print("...", end="")
print("done!")
```

- `sep` (for *separator*) is the text put **between** the arguments. Normally it's
  `" "`.
- `end` is the text put **after** the last argument. Normally it's `"\n"`, the new line
  character from lesson 4. Setting `end=""` makes the next `print` carry on from the same
  line.

Arguments written as `name=value` like this are called **keyword arguments**: the name
says which setting the value is for, so they can be given in any order after the ordinary
arguments.

## Formatting numbers with f-strings

Run this, which works out a price including 15% tax:

```python run
price = 19.99
with_tax = price * 1.15
print(f"Total: {with_tax}")
```

You get `Total: 22.988499999999995`. Nobody wants a receipt like that! An f-string can
**format** a value as it inserts it. After the expression, put a colon and a
**format specifier**, a short code that says how to display it:

```python run
price = 19.99
with_tax = price * 1.15
print(f"Total: {with_tax:.2f}")
```

`:.2f` means "as a fixed-point number with exactly 2 digits after the decimal point",
rounding as needed. Now you get `Total: 22.99`. The value of `with_tax` hasn't changed;
only its display has.

Here are the most useful format specifiers:

| Specifier | Meaning | Example | Shows |
|---|---|---|---|
| `:.2f` | 2 decimal places | `f"{3.14159:.2f}"` | `3.14` |
| `:.0f` | no decimal places (rounded) | `f"{2.7:.0f}"` | `3` |
| `:,` | thousands separators | `f"{1234567:,}"` | `1,234,567` |
| `:,.2f` | both together | `f"{1234.5:,.2f}"` | `1,234.50` |
| `:.1%` | as a percentage, 1 decimal place | `f"{0.256:.1%}"` | `25.6%` |
| `:03d` | whole number, at least 3 digits, padded with zeros | `f"{7:03d}"` | `007` |
| `:10` | at least 10 characters wide | `f"{'hi':10}"` | `hi        ` |
| `:<10` | left-aligned in 10 characters | `f"{'hi':<10}"` | `hi        ` |
| `:>10` | right-aligned in 10 characters | `f"{'hi':>10}"` | `        hi` |
| `:^10` | centred in 10 characters | `f"{'hi':^10}"` | `    hi    ` |

```python run
population = 8100000000
print(f"World population: {population:,}")
print(f"Pi to 4 places: {3.14159265:.4f}")
print(f"Battery: {0.634:.0%}")
print(f"Ticket number: {42:05d}")
print(f"[{'left':<8}] [{'right':>8}] [{'mid':^8}]")
```

The pieces combine in a fixed order: alignment, then width, then the comma, then the
precision and type. So `{x:>12,.2f}` means "right-aligned, 12 wide, with thousands
separators, 2 decimal places". The square brackets in the last line above aren't part of
the formatting; they just let you see where the padding spaces are.

:::note `round()` or `:.2f`?
`round(x, 2)` makes a new *number*; `f"{x:.2f}"` makes *text* for display. Use the
f-string for output: it always shows exactly two digits, so `5.0` appears as `5.00`, as
money should, whereas `round(5.0, 2)` prints as `5.0`. Use `round()` when you need the
rounded number for more calculation.
:::

### Lining up columns

Widths are how you make tables that line up. Numbers are usually right-aligned so that
the units, tens and hundreds line up, and text left-aligned:

```python run
print(f"{'Item':<12}{'Qty':>5}{'Price':>10}")
print(f"{'Notebook':<12}{3:>5}{4.5:>10.2f}")
print(f"{'Pen':<12}{10:>5}{0.99:>10.2f}")
print(f"{'Backpack':<12}{1:>5}{39.0:>10.2f}")
```

Every row uses the same widths (12, 5 and 10), so the columns line up perfectly whatever
the values are, as long as they fit.

## The shape of a simple program

Almost every program in this module has the same three-part shape, called
**input–process–output**, or **IPO**:

```text
   INPUT              PROCESS                 OUTPUT
 ask the user  ─►  convert and calculate  ─►  print the results neatly
```

It's like cooking: gather the ingredients, follow the method, serve the dish. Keeping the
three parts separate makes programs easier to write, read and fix. A good habit is to
plan the program as comments *before* writing any code:

```python
# INPUT: ask for the length and width of the room in metres
# PROCESS: area = length * width
# OUTPUT: print the area to 2 decimal places
```

Then fill in the code under each comment. The comments stay, explaining the program to the
next reader.

:::example A personal greeting card
**Problem.** Ask the user for their name and the year they were born. Print a greeting
with their name in capitals and how old they'll be at the end of this year.

**Plan.**

- *Input:* name (text, so no conversion) and birth year (a whole number, so `int`).
- *Process:* age at the end of this year = current year − birth year.
- *Output:* one f-string line.

**Solution.**

```python run
# INPUT
name = input("What's your name? ")
birth_year = int(input("What year were you born? "))

# PROCESS
this_year = 2026
age = this_year - birth_year

# OUTPUT
print(f"Hello, {name.upper()}! By the end of {this_year} you'll be {age}.")
```

**Check.** Run it with a birth year you can work out in your head, say 2000: you should
see 26. Then try 2026 itself: 0, which is correct for a baby born this year.

Storing `this_year` in a variable instead of typing 2026 inside the calculation means
there's just one place to update next year. (Python can read the date from the
computer's clock; you'll see how in a later module.)
:::

:::example How many tins of paint?
**Problem.** A room's four walls are to be painted. Ask for the room's length, width and
height in metres. One litre of paint covers 10 m², the walls need two coats, and paint
comes in 2.5-litre tins. How many tins must you buy?

**Plan.**

- *Input:* length, width and height, all measurements, so `float`.
- *Process:*
  1. The four walls form a long strip: its length is the room's perimeter,
     $2 \times (\text{length} + \text{width})$, and its height is the room's height.
     So wall area $= 2(l + w)h$.
  2. Two coats: litres $= \text{area} \times 2 / 10$.
  3. Tins $= \lceil \text{litres} / 2.5 \rceil$, rounded **up**, since you can't buy
     part of a tin. That's `math.ceil` from lesson 3.
- *Output:* the area, the litres and the number of tins, neatly formatted.

**Solution.**

```python run
import math

# INPUT
length = float(input("Room length (m): "))
width = float(input("Room width (m): "))
height = float(input("Room height (m): "))

# PROCESS
wall_area = 2 * (length + width) * height
litres = wall_area * 2 / 10
tins = math.ceil(litres / 2.5)

# OUTPUT
print(f"Wall area: {wall_area:.1f} m²")
print(f"Paint needed: {litres:.2f} litres")
print(f"Buy {tins} tin(s) of 2.5 litres")
```

**Check.** Test with numbers you can do by hand: a 4 m × 3 m room, 2.5 m high. Wall area
$= 2 \times 7 \times 2.5 = 35$ m². Two coats need $35 \times 2 / 10 = 7$ litres.
$7 / 2.5 = 2.8$, so 3 tins. Type those numbers in and compare.

Also test an **edge case**, an extreme or unusual input: a tiny cupboard that's
1 m × 1 m × 1 m needs 0.8 litres, and the program correctly says 1 tin, not 0. That's
exactly the case where using `round` or `int` instead of `math.ceil` would have been
wrong.
:::

### Testing your programs

How do you know a program is right? Running it once and seeing *a* number isn't enough;
the average-score bug in lesson 3 printed a number too. Good programmers **test**:

1. **Pick inputs whose answer you already know**, worked out by hand, and compare.
2. **Try edge cases**: zero, one, very large values, values that land exactly on a
   boundary (exactly 2.5 litres: 1 tin, not 2).
3. **Try bad input on purpose**, such as letters where a number belongs, to see what
   happens. For now it will crash with a `ValueError`; at least you'll know.

:::warning Common mistakes with input and output
1. **Forgetting to convert.** `input` always returns a string. `input("Age? ") + 1` is a
   `TypeError`, and `input("Price? ") * 2` silently gives `"4.994.99"` (the text twice)!
2. **Converting with the wrong type.** `int(input(...))` crashes if the user types `2.5`.
   Use `float` for anything that might have a decimal point.
3. **Rounding with `int`.** `int(2.99)` is 2. For display, use `:.2f`; for "round up",
   use `math.ceil`.
4. **Forgetting the `f` in a format.** `f"{x:.2}"` means 2 *significant figures*, not 2
   decimal places: `f"{123.456:.2}"` shows `1.2e+02`. You want `:.2f`.
5. **Putting the format in the wrong place.** The format goes inside the braces, after a
   colon: `f"{price:.2f}"`, not `f"{price}:.2f"`.
6. **Missing space at the end of the prompt**, so the answer is squashed against the
   question.
7. **Testing only once.** Check against a hand-worked answer and at least one edge case.
:::

:::quiz Quick check
- q: "The user types `7` at this prompt. What is printed?"
  code: |
    n = input("Number? ")
    print(n * 3)
  options: ["`21`", "`777`", "`7 7 7`", "A `TypeError`"]
  answer: B
  solution: |
    1. `input` always returns a string, so `n` is `"7"`, not the number 7.
    2. For a string, `*` means repetition: `"7" * 3` is `"777"`.
    3. So the output is **777**. A would need `int(input(...))`; C would need spaces; D doesn't happen because string times int is allowed (it's string *plus* int that fails).
- q: "What does `print(\"a\", \"b\", \"c\", sep=\"/\", end=\"!\")` display?"
  options: ["`a b c/!`", "`a/b/c!`", "`a/b/c/!`", "`/a/b/c!`"]
  answer: B
  solution: |
    1. `sep="/"` goes **between** the arguments: `a/b/c`.
    2. `end="!"` goes **after** the last argument, replacing the usual new line: `a/b/c!`.
    3. So **B**. C puts a separator after the last item too, but `sep` only goes between items.
- q: "What does `f\"{1234.5678:,.2f}\"` produce?"
  options: ["`1234.57`", "`1,234.57`", "`1,234.56`", "`1,234.5678`"]
  answer: B
  solution: |
    1. `,` asks for thousands separators: `1,234`.
    2. `.2f` asks for exactly 2 decimal places, rounding: .5678 rounds to .57.
    3. Together: **1,234.57**. A has no separator; C truncates instead of rounding; D ignores the `.2f`.
- q: "Which lines would crash if the user types `2.5`? Select all that apply."
  type: multi
  options: ["`x = int(input(\"? \"))`", "`x = float(input(\"? \"))`", "`x = input(\"? \")`", "`x = input(\"? \") + 1`"]
  answer: [A, D]
  solution: |
    1. A: `int("2.5")` raises `ValueError`, because `"2.5"` doesn't look like a whole number. Crashes.
    2. B: `float("2.5")` is `2.5`. Fine.
    3. C: keeps the text `"2.5"`. Fine.
    4. D: `"2.5" + 1` adds a number to a string: `TypeError`. Crashes.
    5. So **A and D**.
- q: "Which f-strings display exactly `  42` (two spaces, then 42)? Select all that apply."
  type: multi
  options: ["`f\"{42:>4}\"`", "`f\"{42:4}\"`", "`f\"{42:<4}\"`", "`f\"{42:04d}\"`"]
  answer: [A, B]
  solution: |
    1. A: right-aligned in a width of 4: two spaces then `42`. Yes.
    2. B: a width of 4 with no alignment given; **numbers are right-aligned by default** (text is left-aligned by default). So also `  42`. Yes.
    3. C: left-aligned: `42` followed by two spaces. No.
    4. D: pads with zeros: `0042`. No.
    5. So **A and B**.
:::

## Exercises

In these exercises the starter code uses fixed values, such as `age_text = "29"`, in place
of `input()`, so the automatic tests can check your work. They're written as text, exactly
as `input()` would return them. Once your code passes, try replacing the fixed value with
a real `input(...)` call and running it.

:::exercise [easy] Next year
The user's answer to "How old are you?" arrived as `age_text = "29"`. Create `age`, the
age as an `int`, and `message`, the string `"Next year you will be 30."`, built with an
f-string from `age` (don't type 30).

```python starter
age_text = "29"   # in a real program: age_text = input("How old are you? ")

```
```python tests
assert age == 29 and type(age) == int, f"age should be the int 29, got {age!r}"
assert message == "Next year you will be 30.", f"message is {message!r}; expected 'Next year you will be 30.'"
```

:::solution
```python
age_text = "29"
age = int(age_text)
message = f"Next year you will be {age + 1}."
print(message)
```
`int("29")` converts the text to a number, so `age + 1` can be calculated inside the
f-string's braces. Without the conversion, `age_text + 1` would be a `TypeError`.
:::
:::

:::exercise [easy] Money, formatted
Given `balance = 1234567.891`, create `shown`, a string showing the balance with
thousands separators and exactly 2 decimal places: `"1,234,567.89"`.

```python starter
balance = 1234567.891

```
```python tests
assert shown == "1,234,567.89", f"shown should be '1,234,567.89', got {shown!r}"
```

:::solution
```python
balance = 1234567.891
shown = f"{balance:,.2f}"
print(shown)
```
The specifier `,.2f` combines a thousands separator (`,`) with fixed-point formatting to
2 places (`.2f`). The comma comes first, before the precision.
:::
:::

:::exercise [easy] Fix the area calculator
This program should work out the area of a rectangle from two typed measurements, but it
crashes. Fix it so that `area` is the number `9.0`.

```python starter
width_text = "4.5"    # in a real program: input("Width (m)? ")
height_text = "2"     # in a real program: input("Height (m)? ")
area = width_text * height_text
print(f"Area: {area} m²")
```
```python tests
assert area == 9.0, f"area should be 9.0, got {area!r}"
```

:::hint
Both values are strings. Which conversion function accepts `"4.5"`?
:::

:::solution
```python
width_text = "4.5"
height_text = "2"
area = float(width_text) * float(height_text)
print(f"Area: {area} m²")
```
You can't multiply a string by a string (`TypeError`). Both are measurements that might
have a decimal point, so `float` is the right conversion for both; `int("4.5")` would
raise a `ValueError`.
:::
:::

:::exercise [medium] A line of a receipt
Given `item = "Tea"`, `qty = 3` and `price = 2.5`, create `line`: the item name
left-aligned in 10 characters, the quantity right-aligned in 5, and the line total
(`qty * price`) right-aligned in 10 with 2 decimal places. The result should be exactly
`"Tea           3      7.50"`.

```python starter
item = "Tea"
qty = 3
price = 2.5

```
```python tests
assert line == "Tea           3      7.50", f"line is {line!r} ({len(line)} characters); expected 'Tea           3      7.50' (25 characters)"
```

:::hint
Use three pairs of braces in one f-string: `{item:<10}`, then the quantity with `>5`, then
`{qty * price:>10.2f}`.
:::

:::solution
```python
item = "Tea"
qty = 3
price = 2.5
line = f"{item:<10}{qty:>5}{qty * price:>10.2f}"
print(line)
```
`"Tea"` plus 7 padding spaces fills 10 characters; `3` is padded to `    3` (5 wide);
`7.5` is formatted as `7.50` and padded to 10 wide. That's 25 characters in total. Using
the same widths on every line of a receipt makes the columns line up.
:::
:::

:::exercise [medium] Pizza party
`people_text = "13"` people are coming to a party. Each person eats 3 slices, and a pizza
has 8 slices. Create `pizzas` (how many whole pizzas to order, an `int`), `spare` (how
many slices will be left over) and `summary`, the string
`"Order 5 pizzas for 13 people (1 spare slice(s))."`, built from your variables.

```python starter
import math

people_text = "13"   # in a real program: input("How many people? ")

```
```python tests
assert pizzas == 5, f"pizzas should be 5, got {pizzas!r}. 13 people x 3 slices = 39 slices."
assert spare == 1, f"spare should be 1, got {spare!r}"
assert summary == "Order 5 pizzas for 13 people (1 spare slice(s)).", f"summary is {summary!r}"
```

:::hint
Total slices needed is people × 3. Divide by 8 and round *up* with `math.ceil`. The
spare slices are the slices you ordered minus the slices you need.
:::

:::solution
```python
import math

people_text = "13"
people = int(people_text)

slices_needed = people * 3                 # 39
pizzas = math.ceil(slices_needed / 8)      # 4.875 rounds up to 5
spare = pizzas * 8 - slices_needed         # 40 - 39 = 1

summary = f"Order {pizzas} pizzas for {people} people ({spare} spare slice(s))."
print(summary)
```
Rounding up is essential: 4 pizzas would leave 7 people a slice short. Testing an edge
case shows the formula is right: with 8 people, 24 slices is exactly 3 pizzas and 0 spare.
:::
:::

:::exercise [medium] Test score as a percentage
A student typed their score, `score_text = "42"`, and the maximum, `out_of_text = "50"`.
Create `fraction` (the score divided by the maximum, a `float`) and `report`, exactly
`"42 out of 50 is 84.0%"`, using a percentage format specifier (don't multiply by 100
yourself).

```python starter
score_text = "42"
out_of_text = "50"

```
```python tests
assert abs(fraction - 0.84) < 1e-9, f"fraction should be 0.84, got {fraction!r}"
assert report == "42 out of 50 is 84.0%", f"report is {report!r}"
```

:::solution
```python
score_text = "42"
out_of_text = "50"
score = int(score_text)
out_of = int(out_of_text)
fraction = score / out_of
report = f"{score} out of {out_of} is {fraction:.1%}"
print(report)
```
The `%` format specifier multiplies by 100 and adds the `%` sign for you, so `0.84` with
`.1%` shows as `84.0%`. Converting to `int` first means the score prints as `42`, not
`42.0`.
:::
:::

:::exercise [hard] Digital clock display
A stopwatch app has a time of `seconds_text = "3725"` seconds. Create `clock`, the time as
a digital display `"01:02:05"`: hours, minutes and seconds, each shown with exactly two
digits, separated by colons.

```python starter
seconds_text = "3725"

```
```python tests
assert clock == "01:02:05", f"clock should be '01:02:05', got {clock!r}"
```

:::hint
Convert to an `int`, split it into hours, minutes and seconds with `//` and `%` (lesson 3),
then format each part with `:02d`, which pads a whole number with zeros to 2 digits.
:::

:::solution
```python
seconds_text = "3725"
total = int(seconds_text)

hours = total // 3600            # 1
minutes = total % 3600 // 60     # 125 // 60 = 2
seconds = total % 60             # 5

clock = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
print(clock)
```
This combines three earlier ideas: conversion (lesson 2), the divide-and-remainder
pattern (lesson 3), and formatting. `total % 60` works directly for the seconds because
whole hours and whole minutes are both multiples of 60. `:02d` turns `1` into `01`;
without it the display would read `1:2:5`.
:::
:::

:::exercise [hard] Savings planner
Someone wants to save up for a goal. They typed the goal, `goal_text = "5000"`, and how
much they can save each month, `monthly_text = "350"`. Create `months` (whole months
needed, rounded up), and `summary`, exactly:

`"Saving 350.00 a month, you reach 5,000.00 in 15 months (1 year(s) and 3 month(s))."`

Treat both amounts as `float`s (money can have pence/cents), show both with thousands
separators and 2 decimal places, and work out the years and leftover months from `months`.

```python starter
import math

goal_text = "5000"
monthly_text = "350"

```
```python tests
assert months == 15, f"months should be 15, got {months!r}. 5000 / 350 = 14.29, rounded up."
expected = "Saving 350.00 a month, you reach 5,000.00 in 15 months (1 year(s) and 3 month(s))."
assert summary == expected, f"summary is\n{summary!r}\nexpected\n{expected!r}"
```

:::hint
Plan it in IPO comments first. *Process:* `months = math.ceil(goal / monthly)`, then
`years = months // 12` and `extra = months % 12`. *Output:* one f-string using `:,.2f`
for the two amounts. Compare your string with the expected one character by character.
:::

:::solution
```python
import math

# INPUT
goal_text = "5000"
monthly_text = "350"
goal = float(goal_text)
monthly = float(monthly_text)

# PROCESS
months = math.ceil(goal / monthly)   # 14.2857... -> 15
years = months // 12                 # 1
extra = months % 12                  # 3

# OUTPUT
summary = (f"Saving {monthly:,.2f} a month, you reach {goal:,.2f} "
           f"in {months} months ({years} year(s) and {extra} month(s)).")
print(summary)
```
After 14 months the saver has 4,900, still short, so they need a 15th month: rounding
**up** again. 15 months is 1 year (12 months) and 3 more. A long f-string can be split
across lines by putting two f-strings side by side inside brackets: Python joins
neighbouring strings automatically. Check the edge case: a goal of 4,200 at 350 a month is
exactly 12 months, giving "1 year(s) and 0 month(s)".
:::
:::

:::summary
- `input(prompt)` shows the prompt, waits for the user, and **returns what they typed as a string**, always.
- Convert input before doing arithmetic: `int(input(...))` for counts, `float(input(...))` for measurements and money. Nested calls run from the inside out.
- `print`'s keyword arguments `sep` (between items, normally a space) and `end` (after the last item, normally a new line) control its layout.
- f-string **format specifiers** go after a colon: `:.2f` (2 decimal places), `:,` (thousands), `:.1%` (percentage), `:03d` (zero-padded), `:<10`, `:>10`, `:^10` (alignment and width).
- Use the same widths on every line to make columns line up; right-align numbers.
- Structure programs as **input → process → output**, plan them in comments first, and **test** with hand-worked answers and edge cases.
:::
