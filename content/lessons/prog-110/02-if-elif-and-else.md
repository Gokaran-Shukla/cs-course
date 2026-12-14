---
title: "If, elif and else"
minutes: 45
objectives:
  - "Write `if`, `if`/`else` and `if`/`elif`/`else` statements with correct indentation"
  - "Order the branches of an `elif` chain so that the right one wins"
  - "Choose between nested conditions and combined conditions, and flatten deep nesting"
  - "Use the conditional expression `a if condition else b` where it helps"
  - "Test a branching program systematically, including the boundary values"
---

A parcel service charges 5 riyals for parcels up to 1 kg, 9 riyals up to 5 kg, 15 up
to 20 kg, and refuses anything heavier. A program that prices parcels cannot run the same
instructions for every parcel: it must **choose** which instructions to run, depending on
the data. In found-101 every program ran straight from top to bottom. In this lesson your
programs learn to take different paths. This is the second building block of all
programs, called **selection**.

## The `if` statement

An **`if` statement** runs a block of code only when a condition is true:

```python run
temperature = 38
if temperature > 37.5:
    print("You have a fever.")
    print("Drink water and rest.")
print("Check finished.")
```

Change `temperature` to `36` and run it again: the two indented lines are skipped, but
`Check finished.` still prints. The anatomy:

```text
if temperature > 37.5:          <- the keyword if, a condition, and a colon
    print("You have a fever.")  <- the BODY: every line indented by 4 spaces
    print("Drink water...")     <-
print("Check finished.")        <- back at the left margin: after the if, always runs
```

A group of lines at the same indentation that belong together is called a **block**.
Python uses **indentation** (the spaces at the start of a line) to know which lines are
inside the `if`. Many other languages use braces `{ }` for this; Python makes the layout
itself carry the meaning. The standard is **4 spaces** per level. The editor on this page
inserts them when you press <kbd>Tab</kbd>.

As a flowchart (from found-102):

```text
          +-----------------------+
          |  temperature > 37.5 ? |
          +-----------------------+
             | yes            | no
             v                |
   +--------------------+     |
   | print fever advice |     |
   +--------------------+     |
             |                |
             v                v
          +-----------------------+
          | print "Check finished"|
          +-----------------------+
```

The condition can be any expression from lesson 1: a comparison, a combination with
`and`/`or`/`not`, or any value at all, which Python then judges by its truthiness.

```python run
name = ""
if not name:
    print("You did not type a name.")
items = 3
if items:
    print("Your basket has", items, "items.")
```

## `else`: one path or the other

Often you want to do one thing if the condition is true and *something else* if it is
false. Add an **`else`** block, at the same indentation as its `if`:

```python run
n = 7
if n % 2 == 0:
    print(n, "is even")
else:
    print(n, "is odd")
print("Done")
```

Exactly one of the two blocks runs, never both, never neither. The `else` has no
condition of its own: it simply catches every case the `if` did not.

## `elif`: choosing between many paths

For more than two cases, use **`elif`** (short for "else if"). Python tests the
conditions from top to bottom and runs the block of the **first** one that is true; then
it jumps past the rest of the chain. The final `else` (optional) runs only if none of
the conditions was true.

```python run
weight = 3.2   # kg
if weight <= 1:
    price = 5
elif weight <= 5:
    price = 9
elif weight <= 20:
    price = 15
else:
    price = None
print("Weight", weight, "kg costs", price)
```

Look at the second condition, `weight <= 5`. It does **not** need to say
`weight > 1 and weight <= 5`, because we only reach it if the first condition was
false, so we already know `weight > 1`. Each `elif` inherits the knowledge "all the
conditions above me were false". This is what makes `elif` chains short and clear, and
it is also why **the order of the branches matters**.

:::example Exam grades, and why order matters
**Problem.** A university gives grade A for 90 and above, B for 80 to 89, C for 70 to 79,
D for 60 to 69 and F below 60. Write the chain, and see what goes wrong if the branches
are in the wrong order.

**Plan.** Test the highest band first. Because each `elif` knows the conditions above it
failed, each test only needs a lower limit.

**Solution.**

```python run
score = 84
if score >= 90:
    grade = "A"
elif score >= 80:
    grade = "B"
elif score >= 70:
    grade = "C"
elif score >= 60:
    grade = "D"
else:
    grade = "F"
print(score, "->", grade)
```

**Trace.** For `score = 84`, the trace table shows each condition Python actually tests:

| Step | Condition tested | Value | Action |
|---|---|---|---|
| 1 | `84 >= 90` | `False` | go to next branch |
| 2 | `84 >= 80` | `True` | `grade = "B"`; skip the rest |
| 3 | `print` | | prints `84 -> B` |

Conditions 3 and 4 are never even tested.

**What if the order is wrong?** Here the lowest band comes first:

```python run
score = 84
if score >= 60:
    grade = "D"
elif score >= 70:
    grade = "C"
elif score >= 80:
    grade = "B"
elif score >= 90:
    grade = "A"
else:
    grade = "F"
print(score, "->", grade)   # wrong!
```

It prints `84 -> D`: the first true condition wins, and `84 >= 60` is true. The later
branches can never run for any score of 60 or more; they are **dead code**. When
conditions overlap, put the most specific (here: the highest) first.

**Check.** Test one score in each band and on each boundary: 100, 90, 89, 80, 79, 70, 69,
60, 59, 0. Boundaries such as 90 and 89 are where `>` vs `>=` mistakes show up.
:::

### `elif` versus several `if`s

An `elif` chain picks **at most one** branch. A sequence of separate `if` statements tests
**every** condition, and may run several blocks. Compare:

```python run
score = 95
print("With elif:")
if score >= 90:
    print("  A")
elif score >= 80:
    print("  B")

print("With separate ifs:")
if score >= 90:
    print("  A")
if score >= 80:
    print("  B")
```

The second version prints both `A` and `B`, because 95 is also at least 80. Use separate
`if`s only when the cases really are independent ("add a fee if express; add a fee if
fragile": both may apply), and `elif` when they are mutually exclusive alternatives.

## Nested conditions

The body of an `if` can contain another `if`. This is called **nesting**:

```python run
age = 15
with_adult = True
if age >= 12:
    if with_adult:
        print("You may watch the film.")
    else:
        print("You need an adult with you.")
else:
    print("This film is not for children under 12.")
```

Each `else` belongs to the `if` at **the same indentation**. Here the inner `else` pairs
with `if with_adult`, the outer with `if age >= 12`. Indentation is the only thing that
tells Python which is which, so it must be exact.

Nesting is natural when the second question only makes sense after the first ("is there
a seat? then: is it a window seat?"). But two nested `if`s with no `else` say the same as
one `if` with `and`, and the flat version is easier to read:

```python run
age, member = 30, True
# nested
if age >= 18:
    if member:
        print("Discount applies")
# flat: the same logic
if age >= 18 and member:
    print("Discount applies")
```

:::tip Flatten deep nesting
Code nested four or five levels deep is hard to follow; programmers call the shape an
"arrow" because it drifts to the right. Two cures: combine conditions with `and`, or turn
the nesting into an `elif` chain that handles the special cases first. Each `elif`
already knows that the earlier conditions failed.
:::

:::example Solving a quadratic equation
**Problem.** Find the real solutions of $ax^2 + bx + c = 0$ for given numbers
`a`, `b`, `c`, handling every case, including $a = 0$.

**Plan.** If $a \ne 0$, the **discriminant** $D = b^2 - 4ac$ decides: two real roots if
$D > 0$, one if $D = 0$, none if $D < 0$. The roots are
$$x = \frac{-b \pm \sqrt{D}}{2a}.$$
If $a = 0$ the equation is really $bx + c = 0$: one root $-c/b$ if $b \ne 0$; if $b = 0$
too, it is either true for every $x$ (when $c = 0$) or never true. That gives a nested
structure: first split on $a$, then on $D$ or on $b$ and $c$.

**Solution.** `** 0.5` takes a square root.

```python run
a, b, c = 1, -3, 2
if a != 0:
    D = b * b - 4 * a * c
    if D > 0:
        x1 = (-b + D ** 0.5) / (2 * a)
        x2 = (-b - D ** 0.5) / (2 * a)
        print("Two roots:", x1, x2)
    elif D == 0:
        print("One root:", -b / (2 * a))
    else:
        print("No real roots")
elif b != 0:
    print("Linear equation, one root:", -c / b)
elif c == 0:
    print("Every x is a solution")
else:
    print("No solution")
```

**Trace** for `a, b, c = 1, -3, 2`:

| Step | Line | Values | Decision |
|---|---|---|---|
| 1 | `if a != 0` | `a = 1` | `True`: enter the outer block |
| 2 | `D = b*b - 4*a*c` | `9 - 8` | `D = 1` |
| 3 | `if D > 0` | `1 > 0` | `True` |
| 4 | `x1 = (3 + 1) / 2` | | `x1 = 2.0` |
| 5 | `x2 = (3 - 1) / 2` | | `x2 = 1.0` |
| 6 | `print` | | `Two roots: 2.0 1.0` |

**Check.** $x^2 - 3x + 2 = (x-1)(x-2)$, so the roots are 1 and 2. Now test every
branch: `1, 2, 1` (one root, -1), `1, 0, 1` (no real roots), `0, 2, -4` (linear, root 2),
`0, 0, 0` (every x), `0, 0, 5` (no solution). A program with six branches needs at least
six tests, one per branch.
:::

## The conditional expression

Sometimes an `if`/`else` exists only to choose between two values:

```python run
n = -4
if n >= 0:
    sign = "non-negative"
else:
    sign = "negative"
print(sign)
```

Python has a one-line form for this, the **conditional expression** (other languages call
it the "ternary operator"):

```python run
n = -4
sign = "non-negative" if n >= 0 else "negative"
print(sign)
count = 1
print("You have", count, "item" if count == 1 else "items")
```

Read it as English: "*this* if the condition holds, else *that*". It is an **expression**:
it produces a value you can store or print. Use it for short, simple choices like the
plural above. For anything with more than two outcomes, or with side effects such as
printing, a normal `if` statement is clearer.

## `pass`, and testing your branches

A block cannot be empty. If you want an `if` that does nothing yet (while you are still
writing the program), use **`pass`**, a statement that does nothing:

```python run
level = 3
if level > 5:
    pass        # TODO: handle experts later
else:
    print("Beginner or intermediate")
```

### How to test branching code

A program with branches has several paths through it, and a bug can hide in a path your
tests never take. Professional testers use two ideas:

1. **Branch coverage**: choose inputs so that *every* block runs at least once.
2. **Boundary values**: for every comparison like `weight <= 5`, test the value on the
   boundary (5), just inside (4.99) and just outside (5.01). Off-by-one errors, such as
   writing `<` where you meant `<=`, only show up at boundaries.

For the parcel prices this means testing about ten weights, for example 0.5, 1, 1.01, 3,
5, 5.01, 12, 20, 20.01 and 100, and comparing each with what the price list says.

:::aside Going deeper: `match`
Python 3.10 added a `match` statement for choosing among many *exact values*:

```python run
command = "stop"
match command:
    case "go":
        print("Moving")
    case "stop":
        print("Stopping")
    case _:
        print("Unknown command")
```

`case _` catches everything else, like `else`. `match` can do much more (it can take
apart structured data), and you will meet it again later. For ranges like `score >= 90`,
`if`/`elif` remains the right tool.
:::

## Common mistakes

:::warning What goes wrong with `if`
1. **Missing colon.** `if x > 3` without `:` is a `SyntaxError`. So is `else` without `:`.
2. **Wrong or inconsistent indentation.** An indented line with no `if` above it gives
   `IndentationError: unexpected indent`; a body that is not indented gives
   `IndentationError: expected an indented block`. Mixing tabs and spaces causes
   errors that are invisible on screen; let your editor insert spaces.
3. **A line that should be inside the block is not** (or vice versa). Python cannot
   catch this; the program runs, but does the wrong thing. Check which lines are
   indented under each `if`.
4. **Overlapping `elif` conditions in the wrong order**, making later branches dead code.
5. **Separate `if`s where you meant `elif`**, so several branches run.
6. **Comparing a string from `input()` with a number**: `if answer == 5` is never true
   when `answer` is `"5"`. Convert first.
7. **`else` with a condition.** `else x > 5:` is a `SyntaxError`; you mean `elif x > 5:`.
8. **Using a variable that only some branches create.** If only the `if` branch sets
   `price`, then `print(price)` crashes with `NameError` whenever that branch did not
   run. Make every branch set it, or set a default before the `if`.
:::

Here is mistake 8 in action; run it and read the error:

```python run expect-error
weight = 50
if weight <= 20:
    price = 15
print(price)
```

:::quiz Quick check
- q: "What does this print?"
  code: |
    x = 10
    if x > 5:
        print("big")
    elif x > 8:
        print("bigger")
    else:
        print("small")
  options: ["`big`", "`bigger`", "`big` then `bigger`", "`small`"]
  answer: A
  solution: |
    1. `x > 5` is `10 > 5`, which is `True`, so the first block runs and prints `big`.
    2. After a branch of an `if`/`elif` chain runs, Python skips the rest of the chain, so `x > 8` is never tested.
    3. So only **big** is printed. C would need separate `if` statements; D would need both conditions to be false.
- q: "What does this print?"
  code: |
    a = 3
    if a > 1:
        if a > 5:
            print("X")
        else:
            print("Y")
    print("Z")
  options: ["`X` then `Z`", "`Y` then `Z`", "`Z` only", "`Y` only"]
  answer: B
  solution: |
    1. `a > 1` is `True`, so we enter the outer block.
    2. Inside, `a > 5` is `False`, so the inner `else` runs and prints `Y`. That `else` belongs to `if a > 5` because they have the same indentation.
    3. `print("Z")` is at the left margin, outside both `if`s, so it always runs.
    4. Output: `Y`, then `Z`: **B**.
- q: "Which lines set `fee` to `2` when `n = 0`? Select all that apply."
  type: multi
  options: ["`fee = 2 if n == 0 else 5`", "`fee = 2 if n else 5`", "`fee = 5 if n else 2`", "`fee = 5 if n == 0 else 2`"]
  answer: [A, C]
  solution: |
    1. A: `n == 0` is `True`, so the value before `if` is chosen: `2`. Correct.
    2. B: `n` is `0`, which is falsy, so the value after `else` is chosen: `5`. Wrong.
    3. C: `n` is falsy, so the value after `else` is chosen: `2`. Correct.
    4. D: `n == 0` is `True`, so `5` is chosen. Wrong.
- q: "A program has `if t < 0:` ... `elif t < 20:` ... `else:` ... Which set of test values runs every branch **and** tests both sides of both boundaries?"
  options: ["`-5, 10, 30`", "`-1, 0, 19, 20`", "`0, 19, 20`", "`0, 20`"]
  answer: B
  solution: |
    1. Branch coverage needs a value below 0, one from 0 to 19, and one of 20 or more.
    2. Boundary testing needs the values on both sides of each boundary: -1 and 0 for `t < 0`, and 19 and 20 for `t < 20`.
    3. B contains all four boundary values, and between them they run all three branches (-1 the first; 0 and 19 the second; 20 the third).
    4. A runs every branch but tests no boundary; C never runs the first branch and misses -1; D misses the first branch and the value 19. So the answer is **B**.
:::

## Exercises

:::exercise [easy] Absolute value
Set `result` to the absolute value of `x` (its distance from zero: 7 for both 7 and -7)
using an `if` statement. Do not use the built-in `abs`.

```python starter
x = -7
# your code here
print(result)
```
```python tests
assert result == 7, "the absolute value of -7 is 7"
```

:::solution
```python
x = -7
if x < 0:
    result = -x
else:
    result = x
print(result)
```
When `x` is negative, `-x` is positive; otherwise `x` is already the answer. Both branches
set `result`, so the `print` is safe whichever one runs. The one-line version is
`result = -x if x < 0 else x`.
:::
:::

:::exercise [easy] Fix the bugs
This program should set `message` to `"teen"` for ages 13 to 19 and to `"not a teen"`
otherwise. It has three bugs. Fix them.

```python starter
age = 15
if 13 <= age <= 19
    message = "teen"
else age > 19:
message = "not a teen"
print(message)
```
```python tests
assert message == "teen", "15 is a teen"
```

:::hint
Look for a missing colon, an `else` that has a condition, and a line that is not indented.
:::

:::solution
```python
age = 15
if 13 <= age <= 19:
    message = "teen"
else:
    message = "not a teen"
print(message)
```
1. The `if` line needs a colon at the end.
2. `else` takes no condition. The original also tested only `age > 19`, forgetting ages
   under 13; a plain `else` catches both.
3. The body of `else` must be indented.
:::
:::

:::exercise [easy] Ticket price
A museum charges 0 riyals for children under 5, 10 for ages 5 to 17, 25 for ages 18 to
64, and 12 for ages 65 and over. Set `price` for the given `age` with an `if`/`elif`/`else`
chain.

```python starter
age = 65
# your code here
print(price)
```
```python tests
assert price == 12, "age 65 should pay 12 (65 and over)"
```

:::solution
```python
age = 65
if age < 5:
    price = 0
elif age < 18:
    price = 10
elif age < 65:
    price = 25
else:
    price = 12
print(price)
```
Each `elif` knows that the conditions above were false, so `age < 18` really means
"5 to 17". Testing age 65 checks a boundary: if you had written `age <= 65` in the third
branch, a 65-year-old would wrongly pay 25.
:::
:::

:::exercise [medium] Largest of three
Set `largest` to the largest of `a`, `b` and `c`, using `if` statements (do not use the
built-in `max`). Make sure it works when two or all three numbers are equal.

```python starter
a, b, c = 4, 9, 9
# your code here
print(largest)
```
```python tests
assert largest == 9, "the largest of 4, 9, 9 is 9"
```

:::hint
Start by assuming `largest = a`. Then, if `b` is bigger than what you have, update it.
Then do the same with `c`. This "keep the best so far" idea returns in lesson 5.
:::

:::solution
```python
a, b, c = 4, 9, 9
largest = a
if b > largest:
    largest = b
if c > largest:
    largest = c
print(largest)
```
These are deliberately two *separate* `if`s, not an `elif`: we want to compare with `c`
whether or not `b` replaced the first guess. An alternative is
`if a >= b and a >= c: ... elif b >= c: ... else: ...`, but it needs care with `>=` to
handle ties, and grows badly for more numbers. The "best so far" version scales to any
number of values.
:::
:::

:::exercise [medium] Parcel prices
Set `price` for a parcel of `weight` kg: 5 up to and including 1 kg, 9 up to 5 kg, 15 up
to 20 kg; heavier parcels are refused, so set `price = None`. A weight of 0 or less is an
error: also set `price = None`. Then test your chain with at least eight weights,
including every boundary.

```python starter
weight = 5
# your code here
print(price)
```
```python tests
assert price == 9, "a 5 kg parcel costs 9 (up to and including 5 kg)"
```

:::solution
```python
weight = 5
if weight <= 0:
    price = None
elif weight <= 1:
    price = 5
elif weight <= 5:
    price = 9
elif weight <= 20:
    price = 15
else:
    price = None
print(price)
```
The invalid case comes first so that the later branches can assume a positive weight.
Good tests: -1 and 0 (None), 0.5 and 1 (5), 1.01 and 5 (9), 5.01 and 20 (15), 20.01
(None). The tests run on this page check the boundary 5 kg, where using `<` instead of
`<=` would give the wrong price.
:::
:::

:::exercise [medium] Which quadrant?
A point has coordinates `x` and `y`. Set `where` to `"origin"`, `"x-axis"`, `"y-axis"`,
or `"Q1"`, `"Q2"`, `"Q3"`, `"Q4"` for the four quadrants (Q1 is x > 0, y > 0; Q2 is
x < 0, y > 0; Q3 is x < 0, y < 0; Q4 is x > 0, y < 0).

```python starter
x, y = -2, 0
# your code here
print(where)
```
```python tests
assert where == "x-axis", "(-2, 0) lies on the x-axis"
```

:::hint
Handle the special cases (zeros) first, in the right order: the origin is on both axes,
so test it before the axes.
:::

:::solution
```python
x, y = -2, 0
if x == 0 and y == 0:
    where = "origin"
elif y == 0:
    where = "x-axis"
elif x == 0:
    where = "y-axis"
elif x > 0 and y > 0:
    where = "Q1"
elif x < 0 and y > 0:
    where = "Q2"
elif x < 0:
    where = "Q3"
else:
    where = "Q4"
print(where)
```
Once the zero cases are out of the way, neither coordinate is 0. In the `Q3` branch we
already know it is not Q1 or Q2, so `y < 0` must hold and `x < 0` is enough. A point
with `y == 0` lies *on* the x-axis (the horizontal axis), which surprises people who
think "y is zero, so y-axis".
:::
:::

:::exercise [hard] Rock, paper, scissors
`player` and `computer` each hold `"rock"`, `"paper"` or `"scissors"`. Rock beats
scissors, scissors beats paper, paper beats rock. Set `result` to `"draw"`,
`"player wins"` or `"computer wins"`. Aim for as few branches as possible.

```python starter
player = "paper"
computer = "scissors"
# your code here
print(result)
```
```python tests
assert result == "computer wins", "scissors beats paper"
```

:::hint
There are 9 combinations, but you do not need 9 branches. Handle the draw first. Then
write one condition, with three alternatives joined by `or`, for "the player wins".
Everything else is a computer win.
:::

:::solution
```python
player = "paper"
computer = "scissors"
if player == computer:
    result = "draw"
elif ((player == "rock" and computer == "scissors")
      or (player == "scissors" and computer == "paper")
      or (player == "paper" and computer == "rock")):
    result = "player wins"
else:
    result = "computer wins"
print(result)
```
After removing the 3 draws, 6 combinations remain: 3 where the player wins and 3 where
the computer wins. Listing the player's three winning pairs is enough, because `else`
catches the other three. This works only if both values are valid; a robust game would
first check the input (you will write validation loops in the next lesson).
:::
:::

:::exercise [hard] Days in a month
Set `days` to the number of days in `month` (1 to 12) of `year`, using the Gregorian
leap-year rule. Then set `next_day`, `next_month` and `next_year` to tomorrow's date for
the date `day`/`month`/`year`.

```python starter
day, month, year = 28, 2, 2024
# your code here
print(days, next_day, next_month, next_year)
```
```python tests
assert days == 29, "February 2024 has 29 days (2024 is a leap year)"
assert (next_day, next_month, next_year) == (29, 2, 2024), "the day after 28/2/2024 is 29/2/2024"
```

:::hint
First compute `days` with an `if`/`elif`/`else` (February; April, June, September,
November; the rest). Then: if `day < days`, tomorrow is in the same month. Otherwise it is
day 1 of the next month, and if the month was 12, of January of the next year.
:::

:::solution
```python
day, month, year = 28, 2, 2024
leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
if month == 2:
    days = 29 if leap else 28
elif month == 4 or month == 6 or month == 9 or month == 11:
    days = 30
else:
    days = 31

if day < days:
    next_day, next_month, next_year = day + 1, month, year
elif month < 12:
    next_day, next_month, next_year = 1, month + 1, year
else:
    next_day, next_month, next_year = 1, 1, year + 1
print(days, next_day, next_month, next_year)
```
The two decisions are separate, so they are separate `if` chains. Test the interesting
dates: 28/2/2024 (to 29/2), 29/2/2024 (to 1/3), 28/2/2023 (to 1/3), 30/4/2025 (to 1/5),
31/12/2025 (to 1/1/2026), and 28/2/1900 (to 1/3, since 1900 was not a leap year).
:::
:::

:::summary
- `if condition:` runs its indented **block** only when the condition is truthy. The colon and the 4-space indentation are required.
- `else:` runs when the `if` condition was false; exactly one of the two blocks runs.
- In an `if`/`elif`/`else` chain, Python runs the block of the **first** true condition and skips the rest. Each `elif` can assume all earlier conditions were false, so order overlapping conditions from most to least specific.
- Separate `if`s may run several blocks; `elif` runs at most one.
- Nest `if`s when a question only makes sense after another; otherwise prefer `and` or an `elif` chain to keep code flat. Each `else` pairs with the `if` at the same indentation.
- `a if condition else b` is an expression that picks one of two values.
- Test every branch and every boundary (on, just inside, just outside); make sure every path sets the variables used afterwards.
:::
