---
title: "Arithmetic and expressions"
minutes: 45
objectives:
  - "Use Python's seven arithmetic operators, including `//`, `%` and `**`"
  - "Predict the value of an expression using the order of operations"
  - "Explain when a result is an `int` or a `float`, and why `0.1 + 0.2` isn't exactly `0.3`"
  - "Use `round`, `abs`, `min`, `max` and the `math` module"
  - "Update variables with augmented assignment such as `+=`"
---

A video on your laptop is 7,385 seconds long. How long is that in hours, minutes and
seconds? You could reach for a calculator and do some careful juggling, but there's a
neater way: two little operators, `//` and `%`, that most people have never heard of and
that programmers use every single day. In this lesson you'll learn all of Python's
arithmetic, the rules that decide the order calculations happen in, and one genuinely
surprising fact about how computers store decimals.

## The arithmetic operators

An **operator** is a symbol that combines values to make a new value. The values it
works on are called its **operands**: in `7 + 5`, the operator is `+` and the operands
are `7` and `5`. Python has seven arithmetic operators:

| Operator | Name | Example | Result |
|---|---|---|---|
| `+` | addition | `7 + 2` | `9` |
| `-` | subtraction | `7 - 2` | `5` |
| `*` | multiplication | `7 * 2` | `14` |
| `/` | division | `7 / 2` | `3.5` |
| `//` | floor division | `7 // 2` | `3` |
| `%` | remainder (modulo) | `7 % 2` | `1` |
| `**` | power (exponent) | `7 ** 2` | `49` |

Run them all:

```python run
print(7 + 2)
print(7 - 2)
print(7 * 2)
print(7 / 2)
print(7 // 2)
print(7 % 2)
print(7 ** 2)
```

An **expression** is any piece of code that Python can work out to get a value: `7`, `x`,
`7 + 2`, `price * quantity + 3`. Working it out is called **evaluating** the expression.
Every expression has a value, and every value has a type.

The first four operators behave like school arithmetic. The next three deserve a closer
look.

## Two kinds of division

Imagine sharing 17 sweets among 5 children, fairly, without cutting any sweets in half.
Each child gets 3, and 2 sweets are left over. Python can answer both halves of that
question:

```python run
sweets = 17
children = 5
print("Exact share:", sweets / children)
print("Each child gets:", sweets // children)
print("Left over:", sweets % children)
```

- `/` is **true division**: the exact answer, `3.4`. It *always* gives a `float`, even
  when the numbers divide exactly: `10 / 2` is `5.0`, not `5`.
- `//` is **floor division**: divide, then round *down* to a whole number. `17 // 5` is
  `3`. (The *floor* of a number is the nearest whole number at or below it.)
- `%` is the **remainder** or **modulo** operator: what's left over after floor
  division. `17 % 5` is `2`. It has nothing to do with percentages, despite the symbol.

The two always fit together: for whole numbers,

$$ a = (a \mathbin{//} b) \times b + (a \mathbin{\%} b) $$

For our sweets: $17 = 3 \times 5 + 2$. That's just the "long division with remainder"
you did at primary school.

### Why `%` is so useful

The remainder operator looks humble, but it answers a surprising number of questions:

```python run
print(14 % 2)      # 0: an even number leaves no remainder when divided by 2
print(15 % 2)      # 1: odd
print(4729 % 10)   # 9: the last digit of a number
print(4729 // 10)  # 472: the number with its last digit chopped off
print((22 + 5) % 24)  # 3: five hours after 22:00 is 03:00
```

The last line is **clock arithmetic**. Clock hours go 0 to 23 and then wrap round to 0.
Taking `% 24` does exactly that wrapping. In the same way, `% 7` wraps days of the week
and `% 60` wraps minutes.

:::example How long is that video?
**Problem.** A video is 7,385 seconds long. Express that as hours, minutes and seconds.

**Plan.** An hour has 60 × 60 = 3,600 seconds. Floor-divide by 3,600 to get whole hours;
the remainder is the seconds left over. Then do the same with 60 to split those leftover
seconds into minutes and seconds.

**Solution.**

1. `hours = 7385 // 3600` gives 2 (that's 7,200 seconds).
2. `rest = 7385 % 3600` gives the 185 seconds that don't make a full hour.
3. `minutes = rest // 60` gives 3; `seconds = rest % 60` gives 5.

```python run
total_seconds = 7385

hours = total_seconds // 3600
rest = total_seconds % 3600
minutes = rest // 60
seconds = rest % 60

print(total_seconds, "seconds is", hours, "h", minutes, "min", seconds, "s")
```

**Check.** Convert back: 2 × 3,600 + 3 × 60 + 5 = 7,200 + 180 + 5 = 7,385. Correct.

This *divide, keep the remainder, divide again* pattern converts between any mixed units:
weeks and days, metres and centimetres, pounds and pence, feet and inches.
:::

## Powers

`**` raises a number to a power: `2 ** 3` means $2^3 = 2 \times 2 \times 2 = 8$.
A power of `0.5` is a square root, because $\sqrt{x} = x^{1/2}$:

```python run
print(2 ** 3)
print(10 ** 6)       # a million
print(9 ** 0.5)      # square root of 9
print(2 ** -1)       # a negative power means 1 divided by: 0.5
print(2 ** 100)      # Python's ints can be as big as you like
```

That last line prints a 31-digit number exactly. In many languages whole numbers have a
maximum size, and going past it gives nonsense. Python's `int`s grow as large as your
computer's memory allows, which makes Python popular for exact calculations.

## The order of operations

What is `2 + 3 * 4`? If you work left to right, it's 20. Python, like school maths, says
it's 14: multiplication happens before addition. The rules that decide which operator goes
first are called **operator precedence**.

| Precedence | Operators | Notes |
|---|---|---|
| highest | `( )` | anything in brackets is worked out first |
| | `**` | power |
| | `-x` | a minus sign in front of a single value (**unary minus**) |
| | `*` `/` `//` `%` | multiply and the three divisions, equal rank |
| lowest | `+` `-` | add and subtract, equal rank |

When operators have equal rank, Python works **left to right**: `10 - 4 - 3` is
`(10 - 4) - 3`, which is 3. The one exception is `**`, which works right to left:
`2 ** 3 ** 2` is `2 ** 9`, which is 512.

You can picture how Python sees an expression as a tree, with the operator that's applied
*last* at the top. For `2 + 3 * 4`:

```text
        +            evaluated last
       / \
      2   *          evaluated first: 3 * 4 = 12
         / \
        3   4
```

Python evaluates from the bottom of the tree upwards: `3 * 4` is 12, then `2 + 12` is 14.
Brackets change the shape of the tree: in `(2 + 3) * 4`, the `+` sits lower down and
happens first, giving 20.

Let's evaluate a longer one step by step, the way Python does:

```text
  10 - 2 ** 3 // 3 + 1
= 10 - 8 // 3 + 1        ** first: 2 ** 3 is 8
= 10 - 2 + 1             then //: 8 // 3 is 2
= 8 + 1                  then + and - from left to right: 10 - 2 is 8
= 9
```

```python run
print(10 - 2 ** 3 // 3 + 1)
print(2 + 3 * 4)
print((2 + 3) * 4)
print(-2 ** 2)     # careful: ** beats unary minus, so this is -(2 ** 2)
print((-2) ** 2)
```

:::tip When in doubt, add brackets
You don't win prizes for remembering the precedence table. Brackets cost nothing and make
your intention obvious to every reader. `(a * b) + c` and `a * b + c` mean the same, and
many programmers prefer the first for clarity.
:::

:::example The average that wasn't
**Problem.** A student scored 70, 80 and 90 in three tests. This program should print
their average, 80, but prints something else. Find and fix the bug.

```python run
a = 70
b = 80
c = 90
average = a + b + c / 3
print(average)
```

**Plan.** The program runs without an error, so this is a **logic error**: the code is
legal but doesn't do what we meant. Let's evaluate it the way Python does.

**Solution.**

1. Division beats addition, so Python first works out `c / 3`, which is 30.0.
2. Then it adds from left to right: `70 + 80 + 30.0` is 180.0.
3. So the program computes $a + b + \frac{c}{3}$, not $\frac{a + b + c}{3}$.
4. Fix: bracket the sum so it happens first.

```python run
a = 70
b = 80
c = 90
average = (a + b + c) / 3
print(average)
```

**Check.** $(70 + 80 + 90) / 3 = 240 / 3 = 80$. The program prints `80.0`. It's a `float`
because `/` always gives one.

The lesson: a program that runs isn't necessarily a program that's right. Always check
a result against an answer you can work out another way.
:::

## Integers, floats, and a surprise

When an operator combines two values, the type of the result follows simple rules:

- `int` with `int` gives an `int`, for `+`, `-`, `*`, `//`, `%` and `**` (with a
  non-negative power).
- `/` always gives a `float`.
- If either operand is a `float`, the result is a `float`: `3 * 2.0` is `6.0`.

```python run
print(3 * 2, type(3 * 2))
print(3 * 2.0, type(3 * 2.0))
print(6 / 3, type(6 / 3))
print(7.5 // 2, type(7.5 // 2))
```

Now for the surprise. Run this:

```python run
print(0.1 + 0.2)
print(0.1 + 0.2 == 0.3)
```

You get `0.30000000000000004`, and Python says the sum isn't equal to `0.3` (the `==`
operator asks "are these equal?" and answers `True` or `False`; you'll study it in the
*Control flow* module). Is Python broken? No. Every language does this, because of how
computers store decimals.

Try writing $\frac{1}{3}$ as a decimal: `0.333333…`. However many 3s you write, you
never get there exactly. Computers store numbers in **binary** (base 2), and in binary the
humble $0.1$ is just like $\frac{1}{3}$ in decimal: it goes on forever,
`0.000110011001100…`. A `float` keeps only about 16 significant digits, so `0.1` is stored
as a value *extremely* close to 0.1, but not exactly 0.1. Usually the tiny error is
invisible; occasionally, as here, it shows.

Three practical consequences:

1. **Floats are approximations.** For scientific measurements that's fine, because the
   measurement itself is far less precise than 16 digits.
2. **Round when you display.** `round(0.1 + 0.2, 2)` gives `0.3`.
3. **Count money in whole units where you can.** Banks and shops often store amounts as
   whole numbers of cents or pence (`int`s are exact) and only convert for display. Python
   also offers a `decimal` module for exact decimal arithmetic, which you'll meet later.

You can also write very large or very small floats in **scientific notation**: `1.5e3`
means $1.5 \times 10^3 = 1500.0$, and `6.02e23` is Avogadro's number. The `e` stands for
"times ten to the power".

## Handy built-in functions and the `math` module

Python comes with some arithmetic functions built in:

| Function | What it does | Example | Result |
|---|---|---|---|
| `abs(x)` | **absolute value**: distance from zero, dropping any minus sign | `abs(-7)` | `7` |
| `round(x)` | round to the nearest whole number | `round(3.7)` | `4` |
| `round(x, n)` | round to `n` decimal places | `round(3.14159, 2)` | `3.14` |
| `min(a, b, ...)` | the smallest of its arguments | `min(4, 9, 2)` | `2` |
| `max(a, b, ...)` | the largest of its arguments | `max(4, 9, 2)` | `9` |

```python run
print(abs(-7), abs(7))
print(round(3.7), round(3.14159, 2))
print(min(4, 9, 2), max(4, 9, 2))
print(round(2.5), round(3.5))
```

Look at the last line: `round(2.5)` is `2` but `round(3.5)` is `4`! When a number is
exactly halfway, Python rounds to the nearest **even** number. This is called
**banker's rounding**, and it's deliberate: always rounding halves *up* would make the
total of many rounded numbers creep upwards, which matters to banks and statisticians.

For more maths, Python has a **module** called `math`: a ready-made collection of extra
functions and constants. You load it with an `import` statement, usually at the top of the
program, and then use its contents by writing `math.` in front of their names:

```python run
import math

print(math.pi)            # the constant pi
print(math.sqrt(2))       # square root
print(math.floor(3.7))    # round down: 3
print(math.ceil(3.2))     # round up: 4
print(math.hypot(3, 4))   # length of the hypotenuse of a 3-4-5 triangle
```

`math.ceil` ("ceiling") is the partner of floor: it rounds *up*. It's perfect for
questions like "how many buses do I need for 130 people if each takes 50?": you can't hire
2.6 buses, so `math.ceil(130 / 50)` is 3.

:::example Splitting a restaurant bill
**Problem.** Seven friends share a bill of 1,000. How much should each person pay,
rounded to the nearest cent? If everyone pays that amount, how far off is the total?

**Plan.** Divide the bill by 7, round to 2 decimal places, then multiply back by 7 and
compare with the bill.

**Solution.**

1. The exact share is `1000 / 7`, which is 142.857142…
2. Rounded to cents, `round(1000 / 7, 2)` is 142.86.
3. Seven people paying 142.86 hand over 7 × 142.86 = 1,000.02.
4. The difference is 0.02 too much. Rounding each share introduced a small error that
   multiplied by seven.

```python run
bill = 1000
people = 7

exact_share = bill / people
share = round(exact_share, 2)
collected = share * people

print("Exact share:", exact_share)
print("Each pays:", share)
print("Collected:", round(collected, 2))
print("Difference:", round(collected - bill, 2))
```

**Check.** 142.86 × 7: 142 × 7 = 994 and 0.86 × 7 = 6.02, so 1,000.02. The program agrees.
We rounded `collected` before printing because multiplying a float can show a tiny binary
wobble like `1000.0200000000001`.

Real bill-splitting apps handle this by working in whole cents: `100000 // 7` is 14285
cents each, with `100000 % 7`, which is 5 cents, left over for someone to cover.
:::

## Augmented assignment: `+=` and friends

Lesson 2 showed the update pattern `score = score + 10`. It's so common that Python has a
shorthand, called **augmented assignment**:

| Shorthand | Means |
|---|---|
| `x += 5` | `x = x + 5` |
| `x -= 5` | `x = x - 5` |
| `x *= 5` | `x = x * 5` |
| `x /= 5` | `x = x / 5` |
| `x //= 5` | `x = x // 5` |
| `x %= 5` | `x = x % 5` |
| `x **= 5` | `x = x ** 5` |

```python run
balance = 100
balance += 50      # deposit
balance -= 30      # withdrawal
balance *= 1.02    # 2% interest
print(round(balance, 2))
```

Read `balance += 50` as "add 50 to balance". Both forms do the same thing; the short form
is quicker to type and harder to get wrong (you can't misspell the variable name on one
side). Note that `x += 1` only works if `x` already exists, because it needs an old value.

:::warning Common mistakes with arithmetic
1. **Forgetting precedence.** `a + b / 2` divides only `b`. Bracket the part you mean:
   `(a + b) / 2`.
2. **Using `/` when you want a whole number.** `10 / 2` is `5.0`, a `float`. If you need
   an `int` (to count things, say), use `//`.
3. **Reading `%` as "percent".** `50 % 10` is `0` (the remainder), not five. To take 10%
   of 50, write `50 * 10 / 100` or `50 * 0.10`.
4. **Using `^` for powers.** In Python `^` is a completely different operator (it works on
   binary digits), so `2 ^ 3` is `1`, not 8, and no error warns you. Powers use `**`.
5. **Comparing floats exactly.** `0.1 + 0.2 == 0.3` is `False`. Round both sides, or check
   whether the difference is tiny.
6. **Dividing by zero.** `5 / 0`, `5 // 0` and `5 % 0` all stop the program with
   `ZeroDivisionError`. Lesson 6 shows how to read that error.
7. **Forgetting `import math`.** Using `math.sqrt` without importing gives
   `NameError: name 'math' is not defined`.
:::

:::quiz Quick check
- q: "What does `print(17 // 5, 17 % 5)` display?"
  options: ["`3.4 2`", "`3 2`", "`3 3`", "`2 3`"]
  answer: B
  solution: |
    1. `17 // 5` is floor division: 17 ÷ 5 = 3.4, rounded down to **3**.
    2. `17 % 5` is the remainder: 5 × 3 = 15, and 17 − 15 = **2**.
    3. So the output is `3 2`. Option A uses `/` instead of `//`; option D swaps the two results.
- q: "What is the value of `2 + 3 * 2 ** 2`?"
  options: ["`14`", "`100`", "`38`", "`20`"]
  answer: A
  solution: |
    1. `**` first: `2 ** 2` is 4. The expression becomes `2 + 3 * 4`.
    2. `*` next: `3 * 4` is 12. The expression becomes `2 + 12`.
    3. Finally `+`: **14**.
    4. Option B works strictly left to right: ((2 + 3) × 2)² = 100. Option C computes (3 × 2)² = 36 and adds 2. Option D computes (2 + 3) × 4.
- q: "Which of these expressions give a `float`? Select all that apply."
  type: multi
  options: ["`8 / 2`", "`8 // 2`", "`8 * 2.0`", "`8 % 3`", "`2 ** 3`"]
  answer: [A, C]
  solution: |
    1. A: `/` always gives a float, so `8 / 2` is `4.0`. Float.
    2. B: `//` between two ints gives an int: `4`.
    3. C: one operand is a float (`2.0`), so the result is the float `16.0`.
    4. D: `%` between two ints gives an int: `2`.
    5. E: an int to a non-negative int power is an int: `8`.
    6. So the floats are **A and C**.
- q: "After `x = 10`, then `x += 5`, then `x //= 4`, what is `x`?"
  options: ["`3`", "`3.75`", "`4`", "`15`"]
  answer: A
  solution: |
    1. `x = 10`.
    2. `x += 5` means `x = x + 5`, so `x` becomes 15.
    3. `x //= 4` means `x = x // 4`: 15 ÷ 4 = 3.75, floored to **3**.
    4. Option B uses `/` instead of `//`; option C rounds instead of flooring; option D forgets the last line.
- q: "Which expressions are equal to `5`? Select all that apply."
  type: multi
  options: ["`round(4.5)`", "`abs(-5)`", "`max(2, 5, 3)`", "`int(5.9)`", "`round(5.5)`"]
  answer: [B, C, D]
  solution: |
    1. A: `round(4.5)` uses banker's rounding: halfway cases go to the even neighbour, **4**. Not 5.
    2. B: the absolute value of −5 is `5`. Yes.
    3. C: the largest of 2, 5 and 3 is `5`. Yes.
    4. D: `int()` truncates 5.9 to `5`. Yes.
    5. E: `round(5.5)` is exactly halfway between 5 and 6, so banker's rounding picks the even one, **6**. Not 5.
    6. So the answer is **B, C and D**.
:::

## Exercises

As in lesson 2, the tests check your variables, so use the names each exercise asks for.

:::exercise [easy] Celsius to Fahrenheit
The formula to convert a temperature from Celsius to Fahrenheit is
$F = C \times \frac{9}{5} + 32$. Given `celsius = 25`, create `fahrenheit` holding the
converted temperature, then print it.

```python starter
celsius = 25
# fahrenheit = ...

```
```python tests
assert fahrenheit == 77.0, f"fahrenheit should be 77.0 for 25 °C, but it is {fahrenheit}"
```

:::solution
```python
celsius = 25
fahrenheit = celsius * 9 / 5 + 32
print(fahrenheit)
```
Python evaluates `celsius * 9` (225), then `/ 5` (45.0, a float because of `/`), then
`+ 32`, giving `77.0`. Multiplication and division have equal rank and go left to right,
so no brackets are needed, though `celsius * (9 / 5) + 32` would also work.
:::
:::

:::exercise [easy] Eggs in boxes
A farm has collected `eggs = 100` eggs. They're packed into boxes of `box_size = 12`.
Create `full_boxes`, the number of completely full boxes, and `left_over`, the number of
eggs that don't fill a box.

```python starter
eggs = 100
box_size = 12

```
```python tests
assert full_boxes == 8, f"full_boxes should be 8, got {full_boxes}"
assert type(full_boxes) == int, "full_boxes should be an int. Which division operator gives a whole number?"
assert left_over == 4, f"left_over should be 4, got {left_over}"
```

:::solution
```python
eggs = 100
box_size = 12
full_boxes = eggs // box_size
left_over = eggs % box_size
print(full_boxes, "full boxes,", left_over, "eggs left over")
```
`100 // 12` is 8 (8 × 12 = 96) and `100 % 12` is the remaining 4. Using `/` would give
8.333…, which isn't a number of boxes.
:::
:::

:::exercise [easy] Fix the average
This program should store the average of three heights in `average`, but it gives the
wrong answer. Fix it.

```python starter
h1 = 150
h2 = 162
h3 = 171
average = h1 + h2 + h3 / 3
print(average)
```
```python tests
assert average == 161.0, f"average should be 161.0, but it is {average}. Which operation is Python doing first?"
```

:::solution
```python
h1 = 150
h2 = 162
h3 = 171
average = (h1 + h2 + h3) / 3
print(average)
```
Without brackets, `/` happens before `+`, so only `h3` was divided by 3, giving
150 + 162 + 57 = 369. Brackets force the sum first: 483 / 3 = 161.0.
:::
:::

:::exercise [medium] Minutes to days, hours and minutes
A long download took `total_minutes = 10000` minutes. Split that into `days`, `hours`
and `minutes`, where `hours` is less than 24 and `minutes` is less than 60. All three
should be `int`s.

```python starter
total_minutes = 10000

```
```python tests
assert days == 6, f"days should be 6, got {days}"
assert hours == 22, f"hours should be 22, got {hours}"
assert minutes == 40, f"minutes should be 40, got {minutes}"
assert days * 1440 + hours * 60 + minutes == total_minutes, "your parts don't add back up to total_minutes"
```

:::hint
A day has 24 × 60 = 1,440 minutes. Find the whole days with `//`, keep the leftover
minutes with `%`, then split the leftover into hours and minutes the same way.
:::

:::solution
```python
total_minutes = 10000

days = total_minutes // 1440        # 6
rest = total_minutes % 1440         # 1360
hours = rest // 60                  # 22
minutes = rest % 60                 # 40

print(days, "days,", hours, "hours,", minutes, "minutes")
```
Check: 6 × 1,440 + 22 × 60 + 40 = 8,640 + 1,320 + 40 = 10,000. This is exactly the
pattern from the video example: divide by the biggest unit, keep the remainder, repeat.
:::
:::

:::exercise [medium] Taking a number apart
Given `n = 4729`, use `//` and `%` (not text tricks) to create `ones`, `tens`,
`hundreds` and `thousands`, the four digits of `n`, and `digit_sum`, their total.

```python starter
n = 4729

```
```python tests
assert ones == 9, f"ones should be 9, got {ones}"
assert tens == 2, f"tens should be 2, got {tens}"
assert hundreds == 7, f"hundreds should be 7, got {hundreds}"
assert thousands == 4, f"thousands should be 4, got {thousands}"
assert digit_sum == 22, f"digit_sum should be 22, got {digit_sum}"
```

:::hint
`n % 10` gives the last digit. `n // 10` chops off the last digit, giving 472, whose last
digit is the tens digit. How would you get the hundreds digit?
:::

:::solution
```python
n = 4729
ones = n % 10                 # 9
tens = n // 10 % 10           # 472 % 10 = 2
hundreds = n // 100 % 10      # 47 % 10 = 7
thousands = n // 1000 % 10    # 4 % 10 = 4
digit_sum = ones + tens + hundreds + thousands
print(ones, tens, hundreds, thousands, digit_sum)
```
`//` and `%` have equal precedence and go left to right, so `n // 10 % 10` means
`(n // 10) % 10`: first shift the number one place right, then take its last digit.
Dividing by 10 in base 10 is like sliding the digits along; the remainder is the digit
that falls off the end. Checksums on barcodes and bank cards are built from exactly this
kind of digit arithmetic.
:::
:::

:::exercise [medium] Is the big pizza a better deal?
Pizzas are measured by diameter. Is one 30 cm pizza more pizza than two 20 cm pizzas?
Using `math.pi` and the circle area formula $A = \pi r^2$ (where the radius $r$ is half
the diameter), create `area_large` (one 30 cm pizza), `area_two_small` (two 20 cm pizzas
together) and `difference` (`area_large - area_two_small`), all in cm².

```python starter
import math

```
```python tests
import math as _m
assert round(area_large, 2) == 706.86, f"area_large should be about 706.86, got {area_large}. Did you use the radius (15), not the diameter?"
assert round(area_two_small, 2) == 628.32, f"area_two_small should be about 628.32, got {area_two_small}"
assert round(difference, 2) == 78.54, f"difference should be about 78.54, got {difference}"
```

:::solution
```python
import math

area_large = math.pi * (30 / 2) ** 2
area_two_small = 2 * math.pi * (20 / 2) ** 2
difference = area_large - area_two_small

print("One large:", round(area_large, 2))
print("Two small:", round(area_two_small, 2))
print("Large is bigger by:", round(difference, 2))
```
The radius is half the diameter, and `**` binds tighter than `*`, so
`math.pi * (30 / 2) ** 2` squares only the radius, as the formula says. One large pizza is
about 707 cm² against about 628 cm² for two small ones. Area grows with the *square* of
the size, so making a pizza 1.5 times wider gives 2.25 times as much pizza.
:::
:::

:::exercise [hard] Making change
A vending machine must give `change = 287` cents in as few coins as possible, using coins
worth 100, 50, 20, 10, 5, 2 and 1 cents. Using `//` and `%`, create `c100`, `c50`, `c20`,
`c10`, `c5`, `c2` and `c1`, the number of each coin, and `total_coins`.

```python starter
change = 287

```
```python tests
assert (c100, c50, c20, c10, c5, c2, c1) == (2, 1, 1, 1, 1, 1, 0), f"coin counts are wrong: got {(c100, c50, c20, c10, c5, c2, c1)}"
assert c100*100 + c50*50 + c20*20 + c10*10 + c5*5 + c2*2 + c1 == 287, "your coins don't add up to 287"
assert total_coins == 7, f"total_coins should be 7, got {total_coins}"
```

:::hint
Start with the biggest coin. `change // 100` coins of 100, then the amount still to pay is
`change % 100`. Keep a variable called `remaining` and update it after each coin, e.g.
`remaining = remaining % 50` (or `remaining %= 50`).
:::

:::solution
```python
change = 287
remaining = change

c100 = remaining // 100
remaining %= 100        # 87
c50 = remaining // 50
remaining %= 50         # 37
c20 = remaining // 20
remaining %= 20         # 17
c10 = remaining // 10
remaining %= 10         # 7
c5 = remaining // 5
remaining %= 5          # 2
c2 = remaining // 2
remaining %= 2          # 0
c1 = remaining

total_coins = c100 + c50 + c20 + c10 + c5 + c2 + c1
print(c100, c50, c20, c10, c5, c2, c1, "=", total_coins, "coins")
```
At each step, `//` says how many of the current coin fit, and `%=` keeps the amount
still owed. This strategy, always taking the biggest coin that fits, is called a
**greedy algorithm**. It gives the fewest coins for this set of coins, but not for every
possible set: with coins of 1, 3 and 4, greedy pays 6 as 4 + 1 + 1 (three coins) while
3 + 3 is only two. You'll meet greedy algorithms properly in the algorithms track. Notice
the seven near-identical pairs of lines: loops (next module) will shorten this a lot.
:::
:::

:::exercise [hard] Clock arithmetic
It's `hour = 22`, `minute = 45` on day `day = 5` of the week (days are numbered 0 =
Monday up to 6 = Sunday, so 5 is Saturday). A train journey takes `journey = 1575`
minutes. Create `arrive_hour`, `arrive_minute` and `arrive_day`: the time and the day
number when the train arrives.

```python starter
hour = 22
minute = 45
day = 5
journey = 1575

```
```python tests
assert arrive_hour == 1, f"arrive_hour should be 1, got {arrive_hour}"
assert arrive_minute == 0, f"arrive_minute should be 0, got {arrive_minute}"
assert arrive_day == 0, f"arrive_day should be 0 (Monday), got {arrive_day}"
```

:::hint
Turn the start time into "minutes since the start of the week": `day * 1440 + hour * 60 +
minute`. Add the journey. Then take it apart again with `//` and `%`, and use `% 7` so
the day wraps from Sunday back to Monday.
:::

:::solution
```python
hour = 22
minute = 45
day = 5
journey = 1575

start = day * 1440 + hour * 60 + minute    # 8565 minutes into the week
end = start + journey                      # 10140

arrive_day = end // 1440 % 7               # 7 % 7 = 0, Monday
rest = end % 1440                          # 60 minutes into that day
arrive_hour = rest // 60                   # 1
arrive_minute = rest % 60                  # 0

print("Arrives on day", arrive_day, "at hour", arrive_hour, "minute", arrive_minute)
```
Converting everything to a single unit (minutes) turns a messy problem, carrying minutes
into hours into days into weeks, into one addition followed by the familiar
divide-and-remainder pattern.

**Check by hand.** The journey is 1,575 minutes, which is 26 h 15 min. Saturday 22:45
plus 1 h 15 min is midnight at the start of Sunday; the remaining 25 h take us through
Sunday and one more hour into Monday. So the train arrives on Monday (day 0) at 01:00,
exactly what the program says. Without `% 7`, the day would come out as 7, a day number
that doesn't exist.
:::
:::

:::summary
- Python's arithmetic operators are `+ - * /` plus `//` (floor division), `%` (remainder) and `**` (power).
- `/` always gives a `float`; `//` and `%` split a division into a whole part and a remainder. Together they convert mixed units and do clock arithmetic.
- **Precedence**: brackets, then `**`, then unary minus, then `* / // %`, then `+ -`; equal ranks go left to right (except `**`). When in doubt, use brackets.
- `int` with `int` gives an `int` (except `/`); anything with a `float` gives a `float`. Python's `int`s never overflow.
- Floats are binary approximations: `0.1 + 0.2` isn't exactly `0.3`. Round for display, and count money in whole cents where you can.
- `abs`, `round` (banker's rounding at halves), `min` and `max` are built in; `import math` gives `math.pi`, `math.sqrt`, `math.floor`, `math.ceil` and more.
- Augmented assignment `x += 5` is short for `x = x + 5`, and works for every operator.
:::
