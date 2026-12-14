---
title: "True, False and comparisons"
minutes: 40
objectives:
  - "Use the `bool` type and the six comparison operators correctly, including on strings and floats"
  - "Read and write chained comparisons such as `0 <= x < 10`"
  - "Combine conditions with `and`, `or` and `not`, and predict the result with truth tables"
  - "Explain short-circuit evaluation and use it to guard against errors"
  - "Predict the truthiness of any value, and avoid the classic truthiness traps"
---

A website asks for your age and refuses to sell you a ticket if you are under 18. A
banking app refuses a transfer if your balance is too low *or* the amount is negative.
A spacecraft aborts a landing if the fuel is low *and* the altitude is still high. Every
one of these decisions starts with a question whose answer is simply **yes** or **no**.
Before a program can choose what to do, it must be able to ask such questions and get a
clear answer. That is what this lesson is about: the values `True` and `False`, and the
operators that produce them.

## A type with only two values

In found-101 you met the types `int`, `float` and `str`. Python has another type, made
for answers to yes-or-no questions. It is called **`bool`** (short for **Boolean**, after
the 19th-century mathematician George Boole, who invented the algebra of true and false).
A `bool` has exactly two possible values: `True` and `False`.

```python run
door_open = True
raining = False
print(door_open)
print(raining)
print(type(door_open))
```

Three details matter:

1. `True` and `False` start with a capital letter. `true` is just an unknown name and gives
   a `NameError`.
2. They have no quotes. `"True"` is a four-letter string, not a Boolean.
3. You rarely type `True` or `False` yourself. Usually they are *produced* by a question
   that your program asks, which brings us to comparisons.

## Comparison operators

A **comparison operator** compares two values and produces a `bool`. Python has six:

| Operator | Meaning | Example | Result |
|---|---|---|---|
| `==` | is equal to | `7 == 7` | `True` |
| `!=` | is not equal to | `7 != 7` | `False` |
| `<` | is less than | `3 < 5` | `True` |
| `>` | is greater than | `3 > 5` | `False` |
| `<=` | is less than or equal to | `5 <= 5` | `True` |
| `>=` | is greater than or equal to | `4 >= 5` | `False` |

An expression that produces a `bool` is called a **Boolean expression** or a
**condition**. Run these and check each result against the table:

```python run
age = 17
print(age >= 18)
print(age == 17)
print(age != 17)
print(10 / 4 == 2.5)
print(7 // 2 < 4)
```

Notice the last two: arithmetic happens **before** comparison. `7 // 2 < 4` means
`(7 // 2) < 4`, which is `3 < 4`, which is `True`. You never need brackets to say
"do the sums first, then compare".

:::warning `=` is not `==`
A single `=` **assigns**: `x = 5` means "make `x` refer to 5". A double `==` **asks**:
`x == 5` means "is `x` equal to 5?" and produces `True` or `False`. Mixing them up is the
most common bug in this whole module. Python protects you in some places
(`if x = 5:` is a `SyntaxError`), but not in all of them.
:::

### Comparing strings

Strings can be compared too. `==` checks that two strings are *exactly* the same,
character for character, including capital letters and spaces:

```python run
print("cat" == "cat")
print("cat" == "Cat")
print("cat" == "cat ")
print("apple" < "banana")
print("Zebra" < "apple")
```

The last line surprises everyone the first time. Strings are compared in
**lexicographic order**: like a dictionary, letter by letter from the left, but using
each character's code number. Every capital letter has a smaller code than every
lower-case letter (`"Z"` is 90, `"a"` is 97), so `"Zebra"` comes before `"apple"`. The
built-in `ord` shows a character's code:

```python run
print(ord("A"), ord("Z"), ord("a"), ord("z"))
print("Zebra".lower() < "apple".lower())   # compare ignoring case
```

If you want a case-insensitive comparison, convert both sides with `.lower()` first.

### Comparing numbers of different types

An `int` and a `float` compare by value: `2 == 2.0` is `True`. But floats are stored in
binary with limited precision, so arithmetic on them can be very slightly off:

```python run
print(2 == 2.0)
print(0.1 + 0.2)
print(0.1 + 0.2 == 0.3)
print(abs((0.1 + 0.2) - 0.3) < 1e-9)
```

`0.1 + 0.2` is actually `0.30000000000000004`, so `== 0.3` is `False`. The safe way to
compare floats is to ask whether they are **close enough**: is the size of the difference
smaller than some small **tolerance** such as $10^{-9}$? `abs` gives the size (absolute
value) of a number. You will meet the reason for this in the Computer Systems track,
when you see how floats are stored.

Comparing a number with a string is a different story. `==` simply says they are not
equal, but `<` refuses, because there is no sensible order between `5` and `"5"`:

```python run expect-error
print(5 == "5")      # False: an int is never equal to a str
print(5 < "5")       # TypeError
```

This bites when you forget to convert `input()`, which always gives a string. The fix
is `int(input(...))`, as you learnt in found-101.

## Chaining comparisons

In maths you write $0 \le x < 10$ to say "$x$ is between 0 and 10". Python lets you write
exactly the same thing:

```python run
x = 7
print(0 <= x < 10)
x = 12
print(0 <= x < 10)
```

This is a **chained comparison**. Python reads `a < b < c` as `a < b and b < c`, with `b`
evaluated only once. Chains can be any length, and can mix operators:

```python run
a, b, c = 3, 3, 3
print(a == b == c)      # all three equal?
print(1 < 2 < 3 < 4)
print(1 < 3 > 2)        # means 1 < 3 and 3 > 2
```

The last line is legal but confusing: it does **not** compare 1 with 2. Keep chains in
one direction (all `<` / `<=`, or all `>` / `>=`) so that they read like maths.

## Combining conditions: `and`, `or`, `not`

Real decisions often depend on more than one fact. Python has three **logical
operators** to combine `bool` values:

* `A and B` is `True` only when **both** `A` and `B` are `True`.
* `A or B` is `True` when **at least one** of them is `True`.
* `not A` flips the value: `not True` is `False`, `not False` is `True`.

A **truth table** lists the result for every possible combination of inputs:

| `A` | `B` | `A and B` | `A or B` | `not A` |
|---|---|---|---|---|
| `True` | `True` | `True` | `True` | `False` |
| `True` | `False` | `False` | `True` | `False` |
| `False` | `True` | `False` | `True` | `True` |
| `False` | `False` | `False` | `False` | `True` |

Python's `or` is the **inclusive or**: `True or True` is `True`. In everyday English
"tea or coffee?" usually means one but not both; in logic and in Python it does not.

```python run
age = 20
has_ticket = True
print(age >= 18 and has_ticket)       # adult with a ticket
balance = 50
amount = -10
print(amount > balance or amount <= 0) # an invalid transfer
print(not has_ticket)
```

### Precedence: who goes first

When an expression mixes operators, Python applies them in a fixed order, from highest
**precedence** (done first) to lowest:

| Order | Operators |
|---|---|
| 1 | arithmetic: `**`, then `*` `/` `//` `%`, then `+` `-` |
| 2 | comparisons: `==` `!=` `<` `>` `<=` `>=` |
| 3 | `not` |
| 4 | `and` |
| 5 | `or` |

So `not a == b` means `not (a == b)`, and `a or b and c` means `a or (b and c)`,
because `and` binds tighter than `or`, just as `*` binds tighter than `+`.

```python run
print(True or True and False)     # True or (True and False) -> True or False -> True
print((True or True) and False)   # brackets change it: True and False -> False
```

:::tip Brackets are free
Even when you know the precedence rules, readers may not. Write
`(age >= 18 and member) or vip` rather than relying on everyone remembering that `and`
comes first.
:::

### De Morgan's laws

Two rules let you push a `not` inside brackets. They are called **De Morgan's laws**:

$$\texttt{not (A and B)} \;=\; \texttt{(not A) or (not B)}$$
$$\texttt{not (A or B)} \;=\; \texttt{(not A) and (not B)}$$

In words: "it is not the case that both are true" means "at least one is false", and
"neither is true" means "both are false". Notice how `and` turns into `or` and back.
This matters when you want the *opposite* of a condition. The opposite of
"the number is between 1 and 10", `1 <= n and n <= 10`, is `n < 1 or n > 10`, **not**
`n < 1 and n > 10` (which can never be true). You can check a law on all four
combinations:

```python run
A, B = True, True
print(not (A and B), (not A) or (not B))
A, B = True, False
print(not (A and B), (not A) or (not B))
A, B = False, True
print(not (A and B), (not A) or (not B))
A, B = False, False
print(not (A and B), (not A) or (not B))
```

Each line prints two equal values, so the two sides agree in every case. (In
lesson 6 you will make loops write such tables for you.)

:::example Is it a leap year?
**Problem.** A year is a leap year if it is divisible by 4, except that years divisible
by 100 are not, except that years divisible by 400 are. Write one Boolean expression for
"`year` is a leap year" and check it on 2024, 2023, 1900 and 2000.

**Plan.** "Divisible by 4" is `year % 4 == 0` (the remainder is zero). Turn the rule
into logic: a leap year is *either* divisible by 4 and not by 100, *or* divisible by 400.

**Solution.**

1. Divisible by 4 but not by 100: `year % 4 == 0 and year % 100 != 0`.
2. Or divisible by 400: `year % 400 == 0`.
3. Join them with `or`, using brackets to make the grouping obvious.

```python run
year = 1900
is_leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
print(year, is_leap)
```

**Check with a trace table.** A **trace table** records the value of each part of the
expression for each input, so you can check the logic by hand:

| `year` | `% 4 == 0` | `% 100 != 0` | `and` part | `% 400 == 0` | `is_leap` |
|---|---|---|---|---|---|
| 2024 | `True` | `True` | `True` | `False` | `True` |
| 2023 | `False` | `True` | `False` | `False` | `False` |
| 1900 | `True` | `False` | `False` | `False` | `False` |
| 2000 | `True` | `False` | `False` | `True` | `True` |

Change `year` in the code to each value and confirm the program agrees with the table.
1900 is the interesting case: divisible by 4, yet not a leap year. That is exactly
the kind of **edge case** a good test must include.
:::

## Short-circuit evaluation

Look again at `A and B`. If `A` is `False`, the answer is `False` whatever `B` is. Python
knows this, so it **does not evaluate `B` at all**. Likewise, if `A` is `True` in
`A or B`, the answer is already `True`, so `B` is skipped. This is called
**short-circuit evaluation**.

It is not just a speed trick. It lets you write a **guard**: a first condition that
makes the second one safe to evaluate.

```python run
count = 0
total = 50
# Without the guard, total / count would crash with ZeroDivisionError.
print(count != 0 and total / count > 10)
count = 4
print(count != 0 and total / count > 10)
```

When `count` is 0, `count != 0` is `False`, so Python never computes `total / count`.
Swap the two sides and the program crashes:

```python run expect-error
count = 0
total = 50
print(total / count > 10 and count != 0)   # ZeroDivisionError: the guard comes too late
```

**Order matters**: put the guard first.

:::aside `and` and `or` return one of their operands
Strictly, `and` and `or` do not always return `True` or `False`. They return **the last
value they had to look at**. `A and B` returns `A` if `A` is false-like, otherwise `B`.
`A or B` returns `A` if `A` is true-like, otherwise `B`. With `bool` operands this is the
same as the truth table, but with other values it gives a handy idiom for defaults:

```python run
name = ""
print(name or "Anonymous")     # name is empty, so we get the default
name = "Reem"
print(name or "Anonymous")
print(0 and 5, 3 and 5, 0 or 5, 3 or 5)
```

"False-like" and "true-like" are made precise in the next section.
:::

## Truthiness: every value can act as a condition

Python lets you use *any* value where a `bool` is expected. Each value is either
**truthy** (acts like `True`) or **falsy** (acts like `False`). The built-in function
`bool` tells you which:

```python run
print(bool(0), bool(0.0), bool(""), bool(None))
print(bool(1), bool(-3), bool(0.001), bool("hello"), bool(" "))
print(bool("0"), bool("False"))
```

The rule is short. **Falsy** values are the "empty" or "zero" ones:

* `False` and `None` (Python's "no value"),
* the number zero in any type: `0`, `0.0`,
* the empty string `""` (and, as you will see in prog-112, empty lists and other empty
  collections).

**Everything else is truthy**, including negative numbers, the string `" "` (a space is
a character), and the strings `"0"` and `"False"`.

That last point is a real trap. `input()` always returns a string, so if a user types
`0`, the value is `"0"`, which is truthy. Convert first: `int("0")` is `0`, which is falsy.

```python run
answer = "0"                 # what input() gives if the user types 0
print(bool(answer))          # True: a non-empty string
print(bool(int(answer)))     # False: the number zero
```

Truthiness makes some conditions shorter: `name != ""` can be written as just `name`,
and `count != 0` as just `count`. Use the short form when it reads naturally ("if
there is a name…"); use the explicit comparison when it is clearer.

:::example Is this a valid time of day?
**Problem.** A clock app stores `hours` and `minutes` as integers. Write one condition
that is `True` exactly when they form a valid 24-hour time (00:00 to 23:59), and test it
on several times, including the edges.

**Plan.** Hours must be from 0 to 23 inclusive; minutes from 0 to 59 inclusive. Both
must hold, so join two chained comparisons with `and`. "From 0 to 23 inclusive" for
integers is `0 <= hours < 24` (or `0 <= hours <= 23`; both are correct).

**Solution.**

```python run
hours, minutes = 23, 59
valid = 0 <= hours < 24 and 0 <= minutes < 60
print(hours, minutes, valid)
```

**Check.** A trace table over the boundary cases, the values right at and just past
each limit, which is where bugs hide:

| `hours` | `minutes` | `0 <= hours < 24` | `0 <= minutes < 60` | `valid` |
|---|---|---|---|---|
| 0 | 0 | `True` | `True` | `True` |
| 23 | 59 | `True` | `True` | `True` |
| 24 | 0 | `False` | (not evaluated) | `False` |
| 12 | 60 | `True` | `False` | `False` |
| -1 | 30 | `False` | (not evaluated) | `False` |

Notice "(not evaluated)": once the left side of `and` is `False`, short-circuiting means
the right side is never looked at. Try each row by editing the first line of the code.
:::

:::example Translating a rule from English
**Problem.** A cinema's rule: "You may watch an 18-rated film if you are at least 18,
unless you have no ID; staff may always watch." Turn it into a condition using the
variables `age`, `has_id` and `is_staff`.

**Plan.** Break the sentence into parts. The "normal" route is: age at least 18 *and*
has ID. The "staff" route is independent. Either route is enough, so join them with `or`.

**Solution.**

1. Normal route: `age >= 18 and has_id`.
2. Staff route: `is_staff`.
3. Either: `(age >= 18 and has_id) or is_staff`.

```python run
age, has_id, is_staff = 25, False, False
print((age >= 18 and has_id) or is_staff)
age, has_id, is_staff = 16, False, True
print((age >= 18 and has_id) or is_staff)
age, has_id, is_staff = 30, True, False
print((age >= 18 and has_id) or is_staff)
```

**Check.** An adult without ID is refused (`False`); a 16-year-old member of staff is
allowed (`True`); an adult with ID is allowed (`True`). All three match the rule.
The brackets are not strictly needed (`and` binds tighter than `or`), but they make the
two routes visible at a glance.
:::

## Common mistakes

:::warning Traps to watch for
1. **`=` instead of `==`.** `x = 5` assigns; `x == 5` compares.
2. **`x == 1 or 2`.** This reads like English ("x is 1 or 2") but Python groups it as
   `(x == 1) or 2`. When `x` is not 1, the result is `2`, which is truthy, so the
   condition is *always* true. Write `x == 1 or x == 2`.
3. **Comparing floats with `==`.** Use a tolerance: `abs(a - b) < 1e-9`.
4. **Forgetting that `input()` gives a string.** `"5" == 5` is `False` and `"5" < 10`
   is a `TypeError`. Convert with `int()` or `float()` first.
5. **`"0"` and `"False"` are truthy.** Only the *empty* string is falsy.
6. **Getting the opposite of a condition wrong.** The opposite of `a and b` is
   `not a or not b` (De Morgan), not `not a and not b`.
7. **Guard on the wrong side.** In `total / count > 1 and count != 0`, the division runs
   first and crashes. Put the guard first.
8. **Lower-case `true` / `false`.** Python's values are `True` and `False`.
:::

:::quiz Quick check
- q: "What is the value of `10 // 3 == 3 and 10 % 3 != 1`?"
  options: ["`True`", "`False`", "`1`", "An error"]
  answer: B
  solution: |
    1. Arithmetic first: `10 // 3` is `3`, and `10 % 3` is `1`.
    2. Comparisons: `3 == 3` is `True`; `1 != 1` is `False`.
    3. `True and False` is `False`, because `and` needs both sides true.
    4. So the answer is **B**. C is wrong because comparisons give `bool` values, not numbers; there is no error because all the operations are valid.
- q: "Which of these are falsy? Select all that apply."
  type: multi
  options: ["`0`", "`\"0\"`", "`\"\"`", "`-1`", "`0.0`"]
  answer: [A, C, E]
  solution: |
    1. The falsy values are `False`, `None`, zero of any number type and empty strings (and empty collections).
    2. `0` is zero: falsy (A).
    3. `"0"` is a string containing one character, so it is not empty: truthy. B is wrong.
    4. `""` is the empty string: falsy (C).
    5. `-1` is non-zero: truthy. D is wrong.
    6. `0.0` is zero as a float: falsy (E).
- q: "With `x = 15`, what does `0 <= x < 10 or x == 15` give?"
  options: ["`True`", "`False`", "A `TypeError`", "`15`"]
  answer: A
  solution: |
    1. The chained comparison `0 <= x < 10` means `0 <= 15 and 15 < 10`, which is `True and False`, so `False`.
    2. `x == 15` is `True`.
    3. `False or True` is `True`. So the answer is **A**.
    4. D would only happen if the right-hand operand of `or` were the number 15 itself; here it is the comparison `x == 15`, whose value is `True`.
- q: "With `count = 0`, which expressions run without an error? Select all that apply."
  type: multi
  options: ["`count != 0 and 10 / count > 1`", "`10 / count > 1 and count != 0`", "`count == 0 or 10 / count > 1`", "`not count or 10 / count > 1`"]
  answer: [A, C, D]
  solution: |
    1. A: `count != 0` is `False`, so `and` short-circuits and never divides. No error.
    2. B: the division `10 / count` is on the left, so it runs first: `ZeroDivisionError`. B is wrong.
    3. C: `count == 0` is `True`, so `or` short-circuits and never divides. No error.
    4. D: `count` is 0, which is falsy, so `not count` is `True`; `or` short-circuits. No error.
:::

## Exercises

:::exercise [easy] Even or not
The variable `n` holds a whole number. Create a variable `is_even` that is `True` when `n`
is even and `False` when it is odd. Use a comparison, not an `if` statement. Try changing
`n` to check your work.

```python starter
n = 14
is_even = ...   # replace ... with a comparison
print(is_even)
```
```python tests
assert isinstance(is_even, bool), "is_even should be True or False, not " + repr(is_even)
assert is_even == True, "14 is even, so is_even should be True"
```

:::solution
```python
n = 14
is_even = n % 2 == 0
print(is_even)
```
A number is even when it leaves remainder 0 on division by 2. `n % 2` is that remainder,
and comparing it with `0` gives a `bool` directly. There is no need for an `if`: the
comparison *is* the answer.
:::
:::

:::exercise [easy] Can they vote?
In a certain country you may vote if you are at least 18 **and** a citizen. Using the
variables below, create `can_vote` as a single Boolean expression.

```python starter
age = 19
is_citizen = True
can_vote = ...
print(can_vote)
```
```python tests
assert isinstance(can_vote, bool), "can_vote should be a bool"
assert can_vote == True, "a 19-year-old citizen can vote"
```

:::solution
```python
age = 19
is_citizen = True
can_vote = age >= 18 and is_citizen
print(can_vote)
```
"At least 18" includes 18 itself, so we need `>=`, not `>`. Both conditions must hold,
so we join them with `and`. Note that `is_citizen` is already a `bool`, so writing
`is_citizen == True` would work but adds nothing.
:::
:::

:::exercise [easy] Predict the values
Without running the code, write down what each line prints. Then run it and compare.
For each one you got wrong, find which rule you forgot.

```python starter
print(3 < 5 == True)
print("abc" < "abd")
print(not 0)
print(bool("False"))
print(2 * 3 > 5 or 1 / 0 > 1)
```

:::solution
```text
False
True
True
True
True
```
1. `3 < 5 == True` is a **chain**: `3 < 5 and 5 == True`. `5 == True` is `False`
   (`True` equals `1`, not `5`), so the whole thing is `False`. Most people expect `True`!
2. Strings are compared letter by letter: `a = a`, `b = b`, then `c < d`, so `True`.
3. `0` is falsy, so `not 0` is `True`.
4. `"False"` is a non-empty string, so it is truthy: `True`.
5. `2 * 3 > 5` is `True`, so `or` short-circuits and `1 / 0` never runs: `True`, no error.
:::
:::

:::exercise [medium] Leap years
Create `is_leap`, which is `True` when `year` is a leap year in the Gregorian calendar:
divisible by 4, but not by 100 unless also by 400. Test it by hand on 1900, 2000, 2023
and 2024 before running the tests.

```python starter
year = 1900
is_leap = ...
print(year, is_leap)
```
```python tests
assert isinstance(is_leap, bool), "is_leap should be a bool"
assert year == 1900, "leave year as 1900 for the test"
assert is_leap == False, "1900 is divisible by 100 but not by 400, so it is NOT a leap year"
```

:::hint
Two routes make a leap year: "divisible by 4 and not by 100", or "divisible by 400".
Join the routes with `or`.
:::

:::solution
```python
year = 1900
is_leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
print(year, is_leap)
```
For 1900: `1900 % 4 == 0` is `True`, `1900 % 100 != 0` is `False`, so the first route
is `False`; `1900 % 400 == 0` is `False` (remainder 300). So `is_leap` is `False`. An
equivalent form is `year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)`: every year
divisible by 400 is also divisible by 4, so the two forms agree on every year.
:::
:::

:::exercise [medium] Outside the range
A sensor reading `t` is acceptable when it is between -40 and 125 inclusive. Create
`out_of_range`, which is `True` exactly when the reading is **not** acceptable. Write it
**without** using `not`, by applying De Morgan's law.

```python starter
t = 130
out_of_range = ...
print(out_of_range)
```
```python tests
assert isinstance(out_of_range, bool), "out_of_range should be a bool"
assert out_of_range == True, "130 is above 125, so it is out of range"
```

:::hint
Acceptable is `t >= -40 and t <= 125`. Negate it: `and` becomes `or`, and each
comparison flips (`>=` becomes `<`, `<=` becomes `>`).
:::

:::solution
```python
t = 130
out_of_range = t < -40 or t > 125
print(out_of_range)
```
"Acceptable" is `-40 <= t and t <= 125`. By De Morgan, `not (A and B)` is
`(not A) or (not B)`. `not (-40 <= t)` is `t < -40`, and `not (t <= 125)` is `t > 125`.
A common wrong answer is `t < -40 and t > 125`, which is never true, because no number
is both below -40 and above 125.
:::
:::

:::exercise [medium] A safe average check
A teacher wants to know whether the class average is at least 60. `total` is the sum of
the marks and `count` is the number of students, which may be 0 for a new class. Create
`good_average` so that it is `False` when `count` is 0 and otherwise tells whether
`total / count >= 60`. It must **never** divide by zero.

```python starter
total = 0
count = 0
good_average = ...
print(good_average)
```
```python tests
assert isinstance(good_average, bool), "good_average should be a bool"
assert good_average == False, "with no students the answer should be False (and no crash)"
```

:::solution
```python
total = 0
count = 0
good_average = count != 0 and total / count >= 60
print(good_average)
```
The guard `count != 0` comes first. When it is `False`, `and` short-circuits and the
division never happens, so there is no `ZeroDivisionError`. If you wrote just `count and …`
the value would be `0` rather than `False` when count is zero, because `and` returns the
operand it stopped at; that is why the explicit comparison `count != 0` is used here.
:::
:::

:::exercise [hard] Can these sides make a triangle?
Three lengths `a`, `b` and `c` can be the sides of a (non-flat) triangle when all three
are positive and each one is less than the sum of the other two (the **triangle
inequality**). Create `is_triangle`.

```python starter
a, b, c = 3, 4, 8
is_triangle = ...
print(is_triangle)
```
```python tests
assert isinstance(is_triangle, bool), "is_triangle should be a bool"
assert is_triangle == False, "3 + 4 is less than 8, so 3, 4, 8 cannot make a triangle"
```

:::hint
You need five facts joined with `and`: `a > 0`, `b > 0`, `c > 0`, `a < b + c`, and two
more like the last one. A chained comparison can shorten the first three.
:::

:::solution
```python
a, b, c = 3, 4, 8
is_triangle = (a > 0 and b > 0 and c > 0
               and a < b + c and b < a + c and c < a + b)
print(is_triangle)
```
The brackets let the expression continue onto a second line. For 3, 4, 8 the last test
fails: `8 < 3 + 4` is `False`, so the whole `and` chain is `False`. Try 3, 4, 5 (a real
right-angled triangle: `True`) and 1, 2, 3 (`3 < 3` is `False`: the "triangle" is flat).
Why check positivity? With `a = -1, b = 5, c = 5` the three inequalities all hold, yet no
triangle has a negative side.
:::
:::

:::exercise [hard] Is this date real?
Given `day`, `month` (1 to 12) and `year`, create `valid_date`, which is `True` when the
date exists. April, June, September and November have 30 days; February has 29 in a leap
year and 28 otherwise; the rest have 31. Use only Boolean operators and comparisons (no
`if`).

```python starter
day, month, year = 29, 2, 1900
valid_date = ...
print(valid_date)
```
```python tests
assert isinstance(valid_date, bool), "valid_date should be a bool"
assert valid_date == False, "1900 was not a leap year, so 29 February 1900 did not exist"
```

:::hint
Build it in pieces: a variable `leap`, then `days_ok` made of three alternatives joined
with `or`: one for February, one for the 30-day months, one for the 31-day months. Each
alternative says "the month is one of these *and* the day is in the right range".
Finally require `1 <= month <= 12` too.
:::

:::solution
```python
day, month, year = 29, 2, 1900
leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
thirty = month == 4 or month == 6 or month == 9 or month == 11
feb_ok = month == 2 and (1 <= day <= 28 or (day == 29 and leap))
thirty_ok = thirty and 1 <= day <= 30
long_ok = 1 <= month <= 12 and month != 2 and not thirty and 1 <= day <= 31
valid_date = feb_ok or thirty_ok or long_ok
print(valid_date)
```
Breaking a big condition into named pieces is the key skill here: each line is easy to
check on its own. For 29/2/1900: `leap` is `False`; `feb_ok` is
`True and (False or (True and False))`, which is `False`; `thirty_ok` and `long_ok` are
`False` because the month is 2. So `valid_date` is `False`. Note the brackets in
`thirty`: writing `month == 4 or 6 or 9 or 11` would always be truthy (mistake 2 above).
:::
:::

:::summary
- `bool` has two values, `True` and `False` (capitalised, no quotes). Conditions produce them.
- The comparison operators are `==`, `!=`, `<`, `>`, `<=`, `>=`. Arithmetic is done before comparing. `=` assigns; `==` compares.
- Strings compare letter by letter by character code (capitals before lower case); compare floats with a tolerance, not `==`; `<` between a number and a string is a `TypeError`.
- `a < b < c` means `a < b and b < c`. Keep chains pointing one way.
- `and` needs both, `or` needs at least one (inclusive), `not` flips. Precedence: comparisons, then `not`, then `and`, then `or`. Use brackets for clarity. De Morgan: `not (A and B)` is `not A or not B`.
- `and`/`or` **short-circuit**: they skip the right side when the left decides the answer. Put guards like `count != 0` first.
- Falsy values: `False`, `None`, `0`, `0.0`, `""` (and empty collections). Everything else is truthy, including `"0"` and `"False"`.
:::
