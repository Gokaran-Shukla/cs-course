---
title: "Values, variables and types"
minutes: 45
objectives:
  - "Name the four basic types of value in Python: `int`, `float`, `str` and `bool`"
  - "Create variables with assignment and explain what `=` really means"
  - "Change a variable's value and trace a program line by line"
  - "Choose good, legal variable names"
  - "Convert between types with `int()`, `float()` and `str()`"
---

Open any game on your phone and watch the score in the corner: 0, then 10, then 35.
Somewhere inside the program, something is *remembering* that score and updating it
every time you win a point. In lesson 1, every number you calculated vanished the moment
it was printed. This lesson gives your programs a memory. By the end you'll be able to
store values, give them names, change them, and understand why Python treats `5` and
`"5"` as completely different things.

## Values and their types

Every piece of data a program works with is called a **value**: `42`, `3.14`,
`"Hello"`. You've already used values in lesson 1. What you may not have noticed is that
Python sorts every value into a kind, called its **type**. The type decides what you can
do with the value. You can multiply two numbers, but what would it mean to multiply two
names?

Think of a kitchen. Flour, eggs and milk are all "ingredients", but you whisk eggs and
sift flour, not the other way round. Types are Python's way of knowing which actions
make sense for which values.

Here are the four basic types you'll use all the time:

| Type | Short for | What it holds | Examples |
|---|---|---|---|
| `int` | **integer** | whole numbers, positive, negative or zero | `7`, `-3`, `0`, `2026` |
| `float` | **floating-point number** | numbers with a decimal point | `3.14`, `-0.5`, `2.0` |
| `str` | **string** | text, written inside quotes | `"cat"`, `'42'`, `"Hello, world!"` |
| `bool` | **Boolean** | one of exactly two values: true or false | `True`, `False` |

Python has a built-in function, `type`, that tells you the type of any value. Run this:

```python run
print(type(7))
print(type(3.14))
print(type("cat"))
print(type(True))
```

You'll see `<class 'int'>`, `<class 'float'>`, `<class 'str'>` and `<class 'bool'>`.
(The word *class* is Python's technical word for a type; you can read it as "type".)

Two details trip people up, so look closely:

```python run
print(type(2))
print(type(2.0))
print(type("2"))
```

The number `2` is an `int`. Add a decimal point, `2.0`, and it becomes a `float`, even
though it has the same size. Put it in quotes, `"2"`, and it isn't a number at all: it's
a string containing the character *2*, just as `"cat"` contains the characters *c*,
*a* and *t*.

:::note About `bool`
`True` and `False` (with capital letters, and no quotes) are the only two `bool`
values. They're how programs answer yes-or-no questions such as "is the password
correct?". You'll use them a lot in the *Control flow* module. For now, just recognise
them as a type of their own.
:::

## Variables: giving values a name

A **variable** is a name that refers to a value. You create one with an
**assignment statement**: a name, an equals sign, and a value.

```python run
score = 0
player = "Ada"
print(player)
print(score)
```

The first line says: *make the name `score` refer to the value `0`*. From then on,
whenever Python sees `score`, it looks up the value it refers to and uses that instead.
Notice the last two lines: `print(player)` prints `Ada`, not the word `player`. No
quotes means "a name: go and look it up". Quotes would mean "this exact text".

A helpful picture is a **name tag**. The value `0` sits somewhere in the computer's
memory, and the assignment sticks a label saying `score` on it:

```text
   score ──────►  0
   player ─────►  "Ada"
```

You may also hear variables described as "boxes that hold a value". That picture works
for most beginner programs too. The name-tag picture is closer to how Python really
works, and it will help you later in the course.

### `=` does not mean "equals"

This is the single most important idea in the lesson. In maths, `x = 5` is a statement
of fact: *x and 5 are the same*. In Python, `=` is an **instruction**: *work out the
value on the right, then attach the name on the left to it*. Programmers read
`score = 0` aloud as "score **gets** 0" or "set score to 0".

Because the right-hand side is worked out first, it can be any expression, including a
calculation:

```python run
minutes_per_day = 24 * 60
print(minutes_per_day)
```

Python calculates `24 * 60`, gets `1440`, and attaches the name `minutes_per_day` to
`1440`. The variable remembers the *result*, not the calculation.

:::definition Assignment
`name = expression` means: (1) evaluate the expression on the right, then (2) make `name`
refer to the result. The left side must be a single name; `5 = x` is a `SyntaxError`.
:::

Once a variable exists, you can use it anywhere you could use a value, including in
other calculations:

```python run
price = 4
quantity = 3
total = price * quantity
print("Total:", total)
```

## Changing a variable

Variables are called *variable* because they can vary. Assigning to a name that already
exists simply moves its name tag to a new value:

```python run
score = 0
print("Start:", score)
score = 10
print("After first point:", score)
score = 35
print("After bonus:", score)
```

The old value isn't changed; the name just stops pointing at it.

Now here's a line that looks impossible to a mathematician:

```python run
score = 35
score = score + 5
print(score)
```

In maths, `score = score + 5` would be nonsense (no number equals itself plus 5). In
Python it's perfectly sensible, because `=` is an instruction carried out in two steps:

1. Evaluate the right side, `score + 5`. Right now `score` refers to `35`, so this is `40`.
2. Make `score` refer to the result, `40`.

This pattern, *update a variable using its own old value*, is everywhere: adding points
to a score, adding money to a balance, counting how many times something happened.

### Tracing a program

To understand a program, programmers **trace** it: they go through it line by line, like
the computer would, and write down the value of every variable after each line. A table
for this is called a **trace table**. Here's a short program:

```python run
a = 3
b = a + 2
a = 10
b = b * 2
print(a, b)
```

And its trace:

| After line | `a` | `b` | What happened |
|---|---|---|---|
| 1 | 3 | — | `a` gets 3 |
| 2 | 3 | 5 | `a + 2` is 5, so `b` gets 5 |
| 3 | 10 | 5 | `a` gets 10; **`b` does not change** |
| 4 | 10 | 10 | `b * 2` is 10, so `b` gets 10 |

Look carefully at line 3. Changing `a` doesn't go back and change `b`. When line 2 ran,
Python worked out `a + 2` *at that moment* and stored the answer, 5. The variable `b`
has no memory of where its value came from. A variable is not a spreadsheet formula
that recalculates itself.

:::tip Trace before you run
Whenever a program surprises you, trace it on paper. It's the most reliable debugging
technique there is, and you'll practise it a lot in the module *Thinking like a programmer*.
:::

### You can't use a name before it exists

Programs run from top to bottom, so a variable only exists *after* the line that creates
it has run. Using it earlier is an error:

```python run expect-error
print(total)
total = 100
```

This stops with `NameError: name 'total' is not defined`: on line 1 Python has never
heard of `total`, because line 2 hasn't happened yet. Swap the lines and it works.

:::example A trip calculator you only have to change once
**Problem.** You're driving 340 km. Your car uses 6.5 litres of fuel per 100 km, and fuel
costs 2.3 per litre. How much fuel do you need, and what will it cost? Write the program
so that if the distance changes, you only need to edit one number.

**Plan.** Store each fact in a well-named variable. Compute the fuel from the distance
and the consumption, then the cost from the fuel and the price. Print both.

**Solution.**

1. Put the three facts at the top, each in its own variable.
2. Fuel needed is distance divided by 100, times litres per 100 km.
3. Cost is fuel times price per litre.
4. Print the results with labels.

```python run
distance_km = 340
litres_per_100km = 6.5
price_per_litre = 2.3

fuel_litres = distance_km / 100 * litres_per_100km
cost = fuel_litres * price_per_litre

print("Fuel needed (litres):", fuel_litres)
print("Cost:", cost)
```

**Check.** 340 km is 3.4 hundreds of km, and 3.4 × 6.5 = 22.1 litres. Then 22.1 × 2.3
= 50.83. The program prints `22.1` and `50.83` (perhaps with a tiny rounding wobble in
the last digits; lesson 3 explains why, and lesson 5 shows how to print neatly rounded
money).

**Why variables help.** Change `distance_km` to `500` and run again. Every result updates,
because every calculation uses the *name*, not a typed-in number. Compare that with
lesson 1's receipt, where changing one price meant editing several lines. Numbers given
names like this are much easier to read and to change than "magic numbers" scattered
through the code.
:::

## Naming variables

You choose the names. Python has a few hard **rules**, and programmers share some
**conventions** (habits that make code easy to read).

**Rules (break these and you get an error):**

- A name may contain letters, digits and the underscore `_`, and nothing else: no spaces,
  no hyphens, no `£`, `$` or `!`.
- A name must not start with a digit.
- A name must not be one of Python's **keywords**, the 35 or so words that are part of the
  language itself, such as `if`, `for`, `class`, `True`, `None` and `import`.
- Names are **case-sensitive**: `score`, `Score` and `SCORE` are three different variables.

| Name | Legal? | Why |
|---|---|---|
| `total_price` | yes | letters and underscore |
| `player2` | yes | digits are fine after the first character |
| `_hidden` | yes | may start with an underscore |
| `2nd_place` | **no** | starts with a digit |
| `total price` | **no** | contains a space |
| `total-price` | **no** | Python reads `-` as minus: `total` minus `price` |
| `class` | **no** | a keyword |

**Conventions (follow these and others will thank you):**

- Use lower-case words joined with underscores, like `price_per_litre`. This style is
  called **snake_case**, and it's the standard in Python.
- Choose names that say what the value *means*: `seconds_per_day` rather than `x` or `spd`.
  Code is read far more often than it is written.
- Include units when there are units: `distance_km`, `temperature_c`, `mass_kg`. In 1999
  a NASA spacecraft, the Mars Climate Orbiter, was lost because one team's software used
  pound-force seconds and another's expected newton-seconds. A name with a unit in it
  makes that kind of mismatch much easier to spot.
- Avoid names Python already uses for built-in functions, such as `print`, `type`,
  `int`, `str` or `len`. It's legal, but after `print = 5` the `print` function stops
  working until you restart.

## Types matter: `5` versus `"5"`

The same operator can do different things depending on the types of its values. Run
this and compare the two lines:

```python run
print(5 + 5)
print("5" + "5")
```

For two `int`s, `+` means addition: `10`. For two strings, `+` means **concatenation**,
which is a fancy word for *joining end to end*: `"5" + "5"` is `"55"`. It's like
gluing two strips of paper together; the result is a longer strip, not a sum.

What happens if you mix them?

```python run expect-error
print(5 + "5")
```

Python refuses, with a `TypeError: unsupported operand type(s) for +: 'int' and 'str'`.
Should the answer be `10` or `"55"`? Python won't guess. It makes you say which one you
mean, by **converting** one of the values to the other type.

### Converting between types

Each type's name doubles as a function that converts a value to that type:

| Function | Converts to | Example | Result |
|---|---|---|---|
| `int(...)` | whole number | `int("42")` | `42` |
| `float(...)` | decimal number | `float("2.5")` | `2.5` |
| `str(...)` | text | `str(42)` | `"42"` |

```python run
age_text = "30"
age = int(age_text)
print(age + 1)            # now it's a number, so + adds

year = 2026
label = "Year " + str(year)
print(label)              # now both are strings, so + joins

print(float("2.5") * 2)
print(int(3.99))          # int() chops off the decimal part, it doesn't round
print(float(7))
```

Two things to notice:

- `int(3.99)` gives `3`, not `4`. Converting a `float` to an `int` simply **truncates**:
  it throws the decimal part away. (Lesson 3 shows how to round properly.)
- `str(year)` doesn't change `year`. Conversion functions make a *new* value; the
  original variable still refers to the `int` 2026.

Conversion only works when the text actually looks like a number of the right kind:

```python run expect-error
print(int("hello"))
```

That's a `ValueError: invalid literal for int() with base 10: 'hello'`. The type was
fine (a string is allowed), but this particular *value* can't be turned into a whole
number. Interestingly, `int("3.5")` fails too, because `"3.5"` doesn't look like a whole
number. To get from `"3.5"` to `3` you'd go via `float`: `int(float("3.5"))`.

Why does all this matter so much? Because in lesson 5 you'll read what the user types on
the keyboard, and **keyboard input always arrives as a string**, even when the user types
digits. Converting it will be your first job.

:::example Swapping two values
**Problem.** Two variables hold drinks: `left = "tea"` and `right = "coffee"`. Swap them,
so that `left` is `"coffee"` and `right` is `"tea"`, without typing the words again.

**Plan.** A first attempt might be `left = right` then `right = left`. Let's trace it
before trusting it.

| After | `left` | `right` |
|---|---|---|
| `left = right` | `"coffee"` | `"coffee"` |
| `right = left` | `"coffee"` | `"coffee"` |

The tea is gone! The first line moved the `left` tag onto `"coffee"`, and nothing refers
to `"tea"` any more. This is just like trying to swap the drinks in two full glasses: you
need a third, empty glass to hold one drink for a moment.

**Solution.**

1. Save `left`'s value in a temporary variable.
2. Copy `right` into `left`.
3. Copy the saved value into `right`.

```python run
left = "tea"
right = "coffee"

temp = left      # 1. temp refers to "tea"
left = right     # 2. left refers to "coffee"
right = temp     # 3. right refers to "tea"

print("left:", left)
print("right:", right)
```

**Check.** The trace is: `temp="tea"`; `left="coffee"`; `right="tea"`. Correct.

**The Python shortcut.** Python lets you assign several names at once, separated by
commas. The whole right side is evaluated *first*, then the names are attached, so a swap
needs no temporary variable:

```python run
left = "tea"
right = "coffee"
left, right = right, left
print(left, right)
```

This is called **multiple assignment**. `x, y = 1, 2` sets `x` to 1 and `y` to 2 in one
line. Most other languages don't have it, so understanding the three-step version
matters too.
:::

:::warning Common mistakes with variables and types
1. **Quotes around a variable name.** `print("score")` prints the word *score*;
   `print(score)` prints the variable's value. Quotes mean literal text.
2. **Reading `=` as "equals".** `score + 5` on its own line calculates a value and
   throws it away; it does not change `score`. You need `score = score + 5`.
3. **Using a variable before it's assigned**, or misspelling it: `Score` instead of
   `score`. Both give `NameError: name '...' is not defined`. Check spelling and capitals.
4. **Expecting variables to update themselves.** After `b = a + 2`, changing `a` does not
   change `b`. Recalculate `b` if you need it.
5. **Mixing strings and numbers with `+`.** `"Age: " + 30` is a `TypeError`. Convert with
   `str(30)`, or use `print("Age:", 30)`, which accepts any types.
6. **Expecting `int()` to round.** `int(2.9)` is `2`. It truncates.
:::

:::quiz Quick check
- q: "What is printed by this program?"
  code: |
    x = 4
    y = x * 2
    x = 1
    print(y)
  options: ["`2`", "`8`", "`4`", "An error"]
  answer: B
  solution: |
    1. Line 1: `x` gets 4.
    2. Line 2: Python evaluates `x * 2` using the current value of `x`: 4 × 2 = 8. So `y` gets 8.
    3. Line 3: `x` gets 1. This does **not** affect `y`, which stored the number 8, not the formula.
    4. Line 4 prints **8**. Option A would only be right if `y` recalculated itself (it doesn't); option C confuses `y` with the old `x`.
- q: "Which of these are legal Python variable names? Select all that apply."
  type: multi
  options: ["`price_2`", "`2price`", "`price total`", "`_price`", "`for`"]
  answer: [A, D]
  solution: |
    1. A `price_2`: letters, an underscore and a digit not at the start. Legal.
    2. B `2price`: starts with a digit. Illegal.
    3. C `price total`: contains a space. Illegal; Python would see two separate names.
    4. D `_price`: may start with an underscore. Legal.
    5. E `for`: a keyword, reserved by the language. Illegal.
    6. So the legal ones are **A and D**.
- q: "What is the type of the value `\"3.0\"` (with the quotes)?"
  options: ["`int`", "`float`", "`str`", "`bool`"]
  answer: C
  solution: |
    1. The quotes make it a string, whatever characters are inside.
    2. So its type is **`str`**. Without the quotes, `3.0` would be a `float` (option B); `3` would be an `int` (option A).
- q: "What does `print(\"7\" + \"3\")` display?"
  options: ["`10`", "`73`", "`7 3`", "A `TypeError`"]
  answer: B
  solution: |
    1. Both values are strings, because of the quotes.
    2. For strings, `+` means concatenation: join them end to end.
    3. `"7" + "3"` is `"73"`, and `print` shows **73** without quotes.
    4. A would need numbers; C would come from `print("7", "3")`, where commas add a space; D only happens when you mix a string with a number.
- q: "After `n = 5` and then `n = n * 2 + 1`, what is `n`?"
  options: ["`5`", "`10`", "`11`", "`15`"]
  answer: C
  solution: |
    1. The right side is evaluated first, using the current value of `n`, which is 5.
    2. `5 * 2 + 1`: multiply first, 10, then add 1, giving 11.
    3. `n` now refers to **11**. Option D wrongly adds before multiplying: 5 × (2 + 1) = 15.
:::

## Going deeper: names and values

:::aside Two names, one value
Because a variable is a name tag, two names can point at the same value:

```python run
a = 500
b = a          # b now points at the same value as a
a = 600        # move a's tag to a new value
print(a, b)    # b still points at 500
```

`b = a` doesn't link `b` to `a` forever; it makes `b` point at *whatever `a` points at
right now*. Moving `a`'s tag later doesn't move `b`'s. For numbers and strings this
always behaves exactly like the "box" picture. In the module on lists you'll meet values
that can be **changed in place**, and there the name-tag picture becomes essential: if two
names point at one list and you change the list, both names see the change.
:::

## Exercises

These exercises are checked automatically. Write your code, press **Run tests**, and read
any failure message: it tells you what to fix. The tests look at the values of your
variables, so use exactly the variable names the exercise asks for.

:::exercise [easy] Describe a city
Create three variables: `city`, a string holding the name of any city; `population`, an
`int` holding its population (any whole number above 0); and `area_km2`, a `float`
holding its area in square kilometres. Then print all three on one line.

```python starter
# Create city, population and area_km2 here


```
```python tests
assert type(city) == str, "city should be a string (put the name in quotes)"
assert type(population) == int, "population should be an int: a whole number with no quotes and no decimal point"
assert population > 0, "population should be greater than 0"
assert type(area_km2) == float, "area_km2 should be a float: include a decimal point, e.g. 1572.0"
```

:::solution
```python
city = "Nairobi"
population = 4397073
area_km2 = 696.0
print(city, population, area_km2)
```
Any values of the right types pass. The type comes from how you *write* the value: quotes
make a `str`, digits alone make an `int`, and digits with a decimal point make a `float`.
That's why the area is written `696.0` and not `696`.
:::
:::

:::exercise [easy] Fix the names
This program uses three illegal variable names, so it won't even start. Rename the
variables to `second_place`, `my_score` and `class_name`, keeping their values, so that
it runs and prints `Bo 87 Physics`.

```python starter
2nd_place = "Bo"
my score = 87
class = "Physics"
print(2nd_place, my score, class)
```
```python tests
assert second_place == "Bo", "second_place should be 'Bo'"
assert my_score == 87, "my_score should be 87"
assert class_name == "Physics", "class_name should be 'Physics'"
```

:::hint
Three different rules are broken: a name may not start with a digit, may not contain a
space, and may not be a keyword. Remember to change the names in the `print` line too.
:::

:::solution
```python
second_place = "Bo"
my_score = 87
class_name = "Physics"
print(second_place, my_score, class_name)
```
`2nd_place` starts with a digit, `my score` contains a space, and `class` is a Python
keyword. All three are `SyntaxError`s, which is why nothing ran at all: Python checks the
grammar of the whole program before running any of it.
:::
:::

:::exercise [easy] Predict the trace
Trace this program by hand (don't run it yet!). Then set `prediction_x` and
`prediction_y` to the values you think `x` and `y` hold at the end. Run the tests to see
if you were right.

```python starter
x = 2
y = x + 3
x = y * 2
y = y - x

# Your predictions (replace the 0s):
prediction_x = 0
prediction_y = 0
```
```python tests
assert prediction_x == x, "Your prediction for x is not right. Trace again, one line at a time."
assert prediction_y == y, "Your prediction for y is not right. Remember: use the CURRENT values on each line."
```

:::solution
```python
x = 2
y = x + 3
x = y * 2
y = y - x

prediction_x = 10
prediction_y = -5
```
| After line | `x` | `y` |
|---|---|---|
| 1 | 2 | — |
| 2 | 2 | 5 |
| 3 | 10 | 5 |
| 4 | 10 | -5 |

On line 4, `y - x` is `5 - 10`, which is `-5`. The trap is line 3: `x` changes, but `y`
keeps its value of 5 until line 4 changes it.
:::
:::

:::exercise [medium] Keep score
A player starts with a `score` of 0. Then, in order: they win 10 points, win 25 points,
lose 5 points, and finally their score is doubled by a bonus. Write the program using one
variable, `score`, updated one step at a time with lines like `score = score + 10`.
(Don't just write `score = 60`!)

```python starter
score = 0
# update score four times below

print("Final score:", score)
```
```python tests
assert score == 60, f"score should end at 60, but it is {score}. Check each step: +10, +25, -5, then double."
```

:::hint
After the first three steps the score is 30. Doubling means `score = score * 2`.
:::

:::solution
```python
score = 0
score = score + 10   # 10
score = score + 25   # 35
score = score - 5    # 30
score = score * 2    # 60
print("Final score:", score)
```
Each line reads the current value of `score`, calculates a new one and moves the name
`score` onto it. The comments show the value after each line: a tiny trace table.
:::
:::

:::exercise [medium] Numbers that arrived as text
A shopping app has received two values as strings: `price_text = "2.5"` and
`quantity_text = "4"`. Convert them, then create `total`, a `float` holding the price
times the quantity, and `message`, a string exactly equal to `"Total: 10.0"`, built with
`+` and `str()` from `total` (don't type the number yourself).

```python starter
price_text = "2.5"
quantity_text = "4"

# your code here

print(message)
```
```python tests
assert total == 10.0, f"total should be 10.0 but it is {total!r}. Did you convert both strings to numbers?"
assert type(total) == float, "total should be a float"
assert message == "Total: 10.0", f"message should be 'Total: 10.0' but it is {message!r}. Note the space after the colon."
```

:::hint
The price has a decimal point, so convert it with `float(...)`; the quantity with
`int(...)`. To join the label and the number, the number must first become a string:
`"Total: " + str(total)`.
:::

:::solution
```python
price_text = "2.5"
quantity_text = "4"

price = float(price_text)
quantity = int(quantity_text)
total = price * quantity
message = "Total: " + str(total)

print(message)
```
`price_text * quantity_text` would be a `TypeError`: you can't multiply two strings. After
converting, `2.5 * 4` is `10.0`. It's a `float` because one of the two numbers was a
`float`. To glue it onto text with `+`, it has to become a string again with `str()`.
:::
:::

:::exercise [medium] Swap the drinks
Swap the values of `left` and `right` **without typing either word again**. Use the
three-step method with a temporary variable called `temp` (you can try the one-line
method afterwards).

```python starter
left = "juice"
right = "water"

# swap here

print(left, right)
```
```python tests
assert left == "water", f"left should now be 'water', but it is {left!r}"
assert right == "juice", f"right should now be 'juice', but it is {right!r}"
assert temp == "juice", "use a temporary variable called temp to hold the original left value"
```

:::solution
```python
left = "juice"
right = "water"

temp = left
left = right
right = temp

print(left, right)
```
`temp` keeps a second name on `"juice"` so that it isn't lost when `left` moves to
`"water"`. Without it, after `left = right` both names would point at `"water"`.
:::
:::

:::exercise [hard] Rotate three values
Three people are in a queue: `first = "Ana"`, `second = "Ben"`, `third = "Cho"`. The
person at the front goes to the back, so the queue becomes Ben, Cho, Ana: `first` should
become `"Ben"`, `second` should become `"Cho"` and `third` should become `"Ana"`. Do it
without typing any of the names again, using **one** temporary variable. Then, in a
comment, write the one-line version using multiple assignment.

```python starter
first = "Ana"
second = "Ben"
third = "Cho"

# rotate here

print(first, second, third)
```
```python tests
assert first == "Ben", f"first should be 'Ben', got {first!r}"
assert second == "Cho", f"second should be 'Cho', got {second!r}"
assert third == "Ana", f"third should be 'Ana', got {third!r}"
```

:::hint
Which value would be lost first? `first` gets overwritten first, so save it in `temp`.
Then move everyone else one place forward, and finally put `temp` at the back.
:::

:::solution
```python
first = "Ana"
second = "Ben"
third = "Cho"

temp = first      # temp: Ana
first = second    # first: Ben
second = third    # second: Cho
third = temp      # third: Ana

# One-line version:
# first, second, third = second, third, first

print(first, second, third)
```
The order of the middle two lines matters. Each line overwrites one variable, so before
you overwrite a variable its value must either be saved (`temp`) or already copied
somewhere else. Writing `second = third` *before* `first = second` would lose `"Ben"`.
In the one-line version, Python evaluates the whole right side (`"Ben", "Cho", "Ana"`)
before assigning anything, so nothing is lost.
:::
:::

:::exercise [hard] Type detective
For each expression below, work out its **type**, without running it. Store your answer
as a string, `"int"`, `"float"`, `"str"` or `"bool"`, in `t1` to `t6`. Then check your
answers by running `print(type(...))` on each expression in the editor.

1. `10 / 2`
2. `"10" + "2"`
3. `int("10") * 2`
4. `float(10)`
5. `str(10.5)`
6. `False`

```python starter
t1 = ""
t2 = ""
t3 = ""
t4 = ""
t5 = ""
t6 = ""
```
```python tests
assert t1 == type(10 / 2).__name__, "t1 is wrong. Hint: what does / give? Try print(10 / 2)."
assert t2 == type("10" + "2").__name__, "t2 is wrong. What does + do to two strings?"
assert t3 == type(int("10") * 2).__name__, "t3 is wrong. What type does int() produce?"
assert t4 == type(float(10)).__name__, "t4 is wrong."
assert t5 == type(str(10.5)).__name__, "t5 is wrong. str() always produces...?"
assert t6 == type(False).__name__, "t6 is wrong. Is False in quotes?"
```

:::hint
Number 1 is the surprise: in Python, dividing with `/` always gives a `float`, even when
the answer is a whole number. Run `print(10 / 2)` and look for a decimal point.
:::

:::solution
```python
t1 = "float"
t2 = "str"
t3 = "int"
t4 = "float"
t5 = "str"
t6 = "bool"
```
1. `10 / 2` is `5.0`: the `/` operator always produces a `float` (lesson 3 explains why).
2. `"10" + "2"` joins two strings, giving the string `"102"`.
3. `int("10")` is the `int` 10; times 2 is the `int` 20.
4. `float(10)` converts to the `float` 10.0.
5. `str(10.5)` makes the string `"10.5"`. It looks like a number but it's text.
6. `False`, with a capital F and no quotes, is one of the two `bool` values.

The lesson: a value's type is decided by how it was *made*, not by what it looks like when
printed. `print("5")` and `print(5)` show the same thing, but they are different types.
:::
:::

:::summary
- Every value has a **type**: `int` (whole numbers), `float` (decimals), `str` (text in quotes) and `bool` (`True`/`False`). `type(value)` tells you which.
- A **variable** is a name that refers to a value. `name = expression` evaluates the right side first, then attaches the name to the result. Read `=` as "gets", not "equals".
- Reassigning moves the name to a new value. `x = x + 1` uses the old value to compute the new one. Variables never recalculate themselves.
- **Trace tables** record every variable after every line, and are the surest way to understand a program.
- Names may use letters, digits and `_`, must not start with a digit or be a keyword, and are case-sensitive. Use descriptive **snake_case** names, with units where relevant.
- `+` adds numbers but **concatenates** strings; mixing the two is a `TypeError`. Convert with `int()`, `float()` and `str()`; `int()` truncates rather than rounds.
:::
