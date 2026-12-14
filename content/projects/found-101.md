---
title: "Project: Tip calculator and unit converter"
---

You've learnt to print, store values, calculate, work with text, ask the user questions
and read error messages. That's enough to build real, useful tools, and this project puts
all six lessons to work. You'll write two small programs that people genuinely use every
day: a **tip calculator** for splitting a restaurant bill, and a **unit converter**. Each
one asks the user for input, does some careful arithmetic, and prints a neat,
professional-looking result.

There's no single right answer here, and nobody will hand you the finished code. That's
the point: building it yourself, getting stuck, reading the error, and getting unstuck is
how programmers are made. The leads below will keep you moving.

## What you'll build

**Part A: the tip calculator.** The program asks for the bill, the tip percentage and the
number of people, then prints a receipt like this (your design can differ):

```text
==============================
         TIP CALCULATOR
==============================
Bill                    184.50
Tip (12.5%)              23.06
Total                   207.56
------------------------------
People                       4
Each pays                51.89
==============================
```

**Part B: the unit converter.** The program asks for a length in centimetres and prints
it in several other units, including a "mixed" unit such as feet *and* inches:

```text
Length: 180.0 cm
------------------------------
Metres                    1.80
Inches                   70.87
Feet                      5.91
Feet and inches     5 ft 11 in
Football pitches         0.017
```

## The specification

A **specification** (or **spec**) is a precise description of what a program must do.
Professional programmers work from specs, and checking your program against one is how
you know you've finished.

**Tip calculator. Your program must:**

1. Ask for the bill amount, the tip percentage and the number of people, with clear
   prompts that end in a space.
2. Accept decimal amounts for the bill and the percentage (e.g. `184.50` and `12.5`) and a
   whole number of people.
3. Calculate the tip, the total, and the amount each person pays.
4. Print every amount of money with exactly 2 decimal places, and amounts of 1,000 or more
   with thousands separators.
5. Line up the labels on the left and the numbers on the right, in columns.
6. Show the tip percentage in the receipt, as in `Tip (12.5%)`.

**Unit converter. Your program must:**

1. Ask for a length in centimetres (decimals allowed).
2. Print the length in at least four other units, each correctly labelled and neatly
   aligned with a sensible number of decimal places.
3. Include one mixed-unit conversion, such as feet and inches, using `//` and `%`.
4. Keep every conversion factor in a well-named variable (for example
   `cm_per_inch = 2.54`) rather than typing numbers into the formulas.

**Both programs must** follow the input–process–output shape, with a comment heading each
part, and must be tested against at least three inputs whose answers you've worked out by
hand.

:::note You can't do everything yet, and that's fine
You haven't learnt `if` statements, so your program can't yet say "please type a
number" when someone types `ten`, or refuse a party of 0 people. In those cases it will
stop with a `ValueError` or a `ZeroDivisionError`. That's acceptable for this project.
Write down which inputs break it: in the *Control flow* module you'll come back and fix
exactly these cases.
:::

## Leads

### First step: plan before you code

Don't open the editor yet. On paper, or as comments, write the three IPO headings for the
tip calculator and fill in what goes under each in plain English. Then work out one
example completely by hand: for a bill of 100, a 15% tip and 4 people, what should
every line of the receipt say? (Tip 15.00, total 115.00, each 28.75.) This hand-worked
example becomes your first test.

Here's a skeleton to start from. It runs, but it doesn't do anything useful yet: every
`TODO` is yours to fill in.

```python run
# ---------- TIP CALCULATOR ----------

# INPUT
# TODO: ask for the bill (float), the tip percentage (float) and people (int)

# PROCESS
# TODO: work out the tip, the total and each person's share

# OUTPUT
width = 30
print("=" * width)
print(f"{'TIP CALCULATOR':^{width}}")
print("=" * width)
# TODO: print each line of the receipt, label on the left, number on the right
```

(Notice `{width}` *inside* the format specifier in the second `print`: f-strings let you
use a variable for the width, so one number controls the whole layout.)

### Milestone 1: ask, convert, echo

Get the three inputs into variables of the right types, then simply print them back to
confirm. No calculations yet.

:::hint
`input` always returns a string (lesson 5). Which of the three values can have a decimal
point? Use `float(input(...))` for those and `int(input(...))` for the count. Echoing the
values with `print(f"{bill=} {tip_percent=} {people=}")` is a quick way to check what you
really have (lesson 6).
:::

**Test it:** type `100`, `15` and `4`. You should see the numbers, not text. Then type
`ten` for the bill and read the error: you've just found your first known limitation.

### Milestone 2: the arithmetic

Calculate the tip, the total and the share per person.

:::hint
A percentage is "out of a hundred", so the tip is the bill times the percentage divided by
100 (lesson 3). Watch your brackets and the order of operations. Use `/`, not `//`, for
the share, or you'll lose the pence.
:::

**Test it:** with 100, 15 and 4 you must get 15.0, 115.0 and 28.75. Then try 184.50, 12.5
and 4: by hand, the tip is 23.0625, the total 207.5625, and each share 51.890625.
Print the raw values before you format anything, so you can see they're right.

### Milestone 3: a receipt that lines up

Now replace the raw prints with the formatted receipt.

:::hint
Pick one total width (say 30) and use it everywhere. For each line, left-align the label
in one column and right-align the number in the other so they add up to the full width:
`f"{'Bill':<20}{bill:>10,.2f}"`. The border lines are `"=" * width` (lesson 4). For the tip
line, build the label first with its own f-string, e.g. `f"Tip ({tip_percent}%)"`, then
left-align that label like the others.
:::

**Test it:** count the characters of every line. They should all be the same width, so
the right-hand edge is perfectly straight. Try a huge bill such as `12345.678` to check
the thousands separator and that nothing spills out of its column.

### Milestone 4: the converter's table

Start Part B in a fresh program. Ask for a length in centimetres and print it in metres,
inches, feet and one fun unit of your choice.

:::hint
Store each factor in a named variable with its unit in the name, for example
`cm_per_inch = 2.54` and `cm_per_foot = 30.48` (lesson 2). Converting *to* inches means
dividing the centimetres by `cm_per_inch`. A full-size football pitch is about 105 m long,
so `pitch_cm = 10500`; a marathon is 42,195 m. Choose decimal places that make sense: two
for metres, three for tiny fractions.
:::

**Test it:** 254 cm must be exactly 100 inches; 30.48 cm must be exactly 1 foot; 100 cm
must be 1.00 metre. These are your known answers.

### Milestone 5: feet and inches

Add the mixed-unit line, such as `5 ft 11 in`.

:::hint
Use the divide-and-remainder pattern from lesson 3. First convert everything to the
*smaller* unit, inches, and round it to a whole number with `round()`. Then `// 12` gives
the feet and `% 12` the inches left over. Rounding *before* splitting avoids answers like
`5 ft 12 in`.
:::

**Test it:** 180 cm is 70.87 inches, which rounds to 71, and 71 inches is 5 ft 11 in.
182.88 cm is exactly 72 inches, which must show as `6 ft 0 in`, not `5 ft 12 in`. 30 cm
should be `1 ft 0 in` (11.81 inches rounds to 12).

### Milestone 6: polish and test properly

Read through both programs as if you were someone else. Are the prompts clear? Are all
the names descriptive? Does every part have its IPO comment? Then fill in a **test
table** like this one, running each case and writing what actually happened:

| Input | Expected (worked by hand) | Actual | Pass? |
|---|---|---|---|
| bill 100, tip 15, people 4 | each pays 28.75 | | |
| bill 184.50, tip 12.5, people 4 | each pays 51.89 | | |
| bill 0, tip 15, people 3 | each pays 0.00 | | |
| bill 50, tip 10, people 0 | crashes: `ZeroDivisionError` (known limitation) | | |
| length 180 cm | 5 ft 11 in | | |
| length 182.88 cm | 6 ft 0 in | | |

If a row fails, that's not bad news: it's a bug you found before your users did. Debug it
calmly, one change at a time (lesson 6).

### Tools

- **The runnable boxes on these pages** are all you need. Each lesson's boxes run real
  Python in your browser.
- **Python on your own computer**, if you'd like to save your programs as files. The
  standard Python installer includes a simple editor called *IDLE*, and *Thonny* is a free
  editor designed for beginners. Save the file with a name ending in `.py` and run it.
- **A calculator and paper**, for working out the expected answers independently. A test
  is only useful if its answer doesn't come from the program you're testing.

## Stretch goals

Finished? Try some of these. Each one uses only what you already know.

1. **Round up to something sensible.** Nobody pays 51.89 exactly. Use `math.ceil` to round
   each person's share *up* to a whole unit of money, then print how much extra the group
   pays in total and suggest it goes to the waiter.
2. **Tip as a percentage of the total.** Add a line showing what fraction of the total
   the tip is, using the `%` format specifier: 23.06 of 207.56 is `11.1%`.
3. **More converters.** Add a second section that asks for a temperature in Celsius and
   prints it in Fahrenheit and Kelvin, or one that asks for a mass in kilograms and prints
   stones and pounds (14 pounds to a stone: the same `//` and `%` pattern as feet and
   inches).
4. **One program, one banner.** Combine both parts into a single program with a title
   banner that's always as wide as its text, measured with `len` (lesson 4).
5. **Print the receipt to a fixed width chosen by one variable.** Change `width = 30` to
   `width = 40` and make *everything*, borders and columns, adjust automatically.

:::challenge Build your own
You now have everything you need to invent your own small tools. Choose one of these
ideas, or better still your own, and build it from a blank page. Plan it with IPO
comments first, work out one example by hand, and test it against that example.

**1. Recipe scaler.** A recipe serves 4, but you're cooking for 7. Ask how many people
the recipe was written for and how many you're feeding, then print a scaled ingredient
list for four or five ingredients.
*Lead:* everything hinges on one number, `scale = people_wanted / people_in_recipe`.
Store each original amount in a named variable (`flour_g = 250`), multiply by `scale`,
and print with a sensible number of decimal places, with the ingredient names
left-aligned in a column.

**2. Your life in numbers.** Ask for someone's name and age in years, and print
surprising facts: roughly how many days they've lived, hours slept (about a third of
their life), heartbeats (about 70 a minute), and breaths (about 15 a minute).
*Lead:* build the big numbers step by step from small, named facts
(`minutes_per_day = 24 * 60`), exactly like the fuel example in lesson 2. Python's
whole numbers never overflow, so even billions of heartbeats are exact; format them with
`:,` so they're readable, and print the name in capitals with `.upper()`.

**3. Story generator.** Ask the user for a name, a place, an animal, a number and an
adjective, then print a short, silly story that uses their words.
*Lead:* write the story as a triple-quoted f-string (lessons 4 and 5) with `{...}`
gaps, and use string methods to tidy the input: `.strip()` to remove stray spaces,
`.title()` for the name, `.lower()` for the animal. Use the number in a calculation inside
the story, like `{int(number) * 2}`, to make it feel alive.

Whatever you build, show it to someone and watch them use it. The questions they ask
and the inputs they type that you never expected are the best ideas for your next
version.
:::
