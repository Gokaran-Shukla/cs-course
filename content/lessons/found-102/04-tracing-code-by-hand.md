---
title: "Tracing code by hand"
minutes: 50
objectives:
  - "Explain exactly what an assignment does, using a simple model of the computer"
  - "Build a trace table that records every variable after every step"
  - "Predict the output of programs with assignments, decisions and loops"
  - "Choose test values (normal, boundary, unusual) that expose mistakes"
  - "Use print statements to make the computer show its own trace, and compare"
---

Here are four lines of Python. Before you read on, decide what they print.

```text
a = 5
b = 3
a = b
b = a
print(a, b)
```

Most people new to programming answer `3 5`: "the values were swapped". The program
actually prints `3 3`. If you got it wrong, you're in excellent company, and this lesson
is for you; if you got it right, this lesson will make sure you get it right for programs
a hundred times more complicated. The skill is called **tracing**: running a program in
your head, or on paper, exactly as the computer would, one line at a time. It is how you
check an algorithm before trusting it, how you understand code someone else wrote, and
how you find bugs. Exam boards test it, interviewers test it, and you'll use it every
day.

## A model of the machine

To trace code you need a precise picture of what the computer does. Programmers call
such a picture a **notional machine**. Ours has just three rules.

1. **Variables are labelled boxes.** Each box holds exactly **one** value at a time.
2. **Assignment** (`name = expression`) happens in two stages: first, **work out the
   right-hand side** using the values currently in the boxes; then **put the result in
   the box** on the left, throwing away whatever was there before.
3. **Lines run in order**, top to bottom, unless an `if` or a loop says otherwise.

Rule 2 is the one that matters. `=` in Python is not the `=` of mathematics. In maths,
$x = x + 1$ is a contradiction; in Python, `x = x + 1` is a perfectly sensible
instruction: "take the value in box `x`, add 1, and put the result back in box `x`".
Some languages and most pseudocode write assignment as an arrow, `x ← x + 1`, precisely
to avoid this confusion. Read Python's `=` as "becomes" or "gets": "x gets x plus 1".

Applying the rules to the opening puzzle:

| After line | Code | Box `a` | Box `b` | Why |
|---|---|---|---|---|
| 1 | `a = 5` | 5 | | `a` gets 5 |
| 2 | `b = 3` | 5 | 3 | `b` gets 3 |
| 3 | `a = b` | **3** | 3 | right side is `b`, currently 3; the 5 in `a` is thrown away |
| 4 | `b = a` | 3 | **3** | right side is `a`, which is *now* 3 |
| 5 | `print(a, b)` | 3 | 3 | output: `3 3` |

The 5 was destroyed on line 3, and nothing remembered it. That's the bug.

```python run
a = 5
b = 3
a = b
b = a
print(a, b)
```

## Trace tables

The table above is a **trace table**: one column per variable, one row per step, and a
column for the output. It's the single most useful tool in this lesson. Rules for
drawing one:

* One column for **each variable**, plus one for **output**. Add a column for each
  **condition** when there are `if`s or loops.
* One row for **each step** (each line run, or each pass of a loop).
* Write a value only when it **changes**; a blank means "same as above". (Some people
  copy every value down every row; either is fine, as long as you're consistent.)
* Never skip a row "because it's obvious". The obvious rows are where the bugs hide.

:::example Fixing the swap
**Problem.** Write code that really swaps the values of `a` and `b`, and prove it works
with a trace table.

**Plan.** The trace showed the problem: assigning to `a` destroys its old value before
`b` can copy it. So save `a`'s value in a third box first. (Think of swapping the drinks in
two full glasses: you need an empty third glass.)

**Solution.**

```python run
a = 5
b = 3
temp = a     # save a's value before overwriting it
a = b
b = temp
print(a, b)
```

| After line | Code | `a` | `b` | `temp` | Output |
|---|---|---|---|---|---|
| 1 | `a = 5` | 5 | | | |
| 2 | `b = 3` | | 3 | | |
| 3 | `temp = a` | | | 5 | |
| 4 | `a = b` | 3 | | | |
| 5 | `b = temp` | | 5 | | |
| 6 | `print(a, b)` | | | | `3 5` |

**Check.** The table ends with `a` = 3 and `b` = 5: swapped. Every row followed rule 2:
evaluate the right side with current values, then store.

**Going further.** Python also has a shortcut, `a, b = b, a`. It works because Python
evaluates the *whole* right-hand side, `(3, 5)`, before storing anything, so no value is
destroyed too early. Most other languages don't have it, which is why the `temp` pattern is
worth knowing.
:::

## Tracing expressions carefully

Inside one assignment there's often a whole calculation, and the order matters. When
tracing, work the right-hand side out **step by step**, following the precedence rules
from the last module: brackets first, then `**`, then `*`, `/`, `//` and `%` from left to
right, then `+` and `-` from left to right.

```python run
price = 4
qty = 3
total = 10 + price * qty // 2
print(total)
```

Trace the right side of line 3 with `price` = 4 and `qty` = 3:

```text
10 + price * qty // 2
10 +   4   *  3  // 2      substitute the current values
10 +      12     // 2      * and // have equal precedence: left to right, so * first
10 +          6            12 // 2 = 6
16                         finally the +
```

Strings follow the same rules with their own operators: `+` joins strings and `*`
repeats them.

```python run
s = "ab"
s = s * 2 + "c"     # "abab" + "c"
print(s, len(s))
```

When a trace gets a value wrong, it's usually in one of three places: precedence (doing
`+` before `*`), the difference between `/` (always a decimal) and `//` (whole number),
or forgetting that a variable has changed since you last looked at it.

## Tracing decisions

When there's an `if`, add a column for the **condition** and write down whether it was
`True` or `False`. That tells you which branch ran, which is exactly the information you
lose if you trace in your head.

```python run
age = 17
if age < 5:
    price = 0
elif age < 18:
    price = 6
elif age >= 65:
    price = 7
else:
    price = 12
print("Ticket:", price)
```

| Step | Condition checked | Result | Action |
|---|---|---|---|
| 1 | `age < 5` (17 < 5) | False | skip |
| 2 | `age < 18` (17 < 18) | True | `price = 6`; skip the rest of the chain |
| 3 | `print` | | output `Ticket: 6` |

Notice that `age >= 65` is **never checked** for a 17-year-old: once a branch of an
`if/elif` chain runs, the rest are skipped. A good trace table makes that visible.

## Tracing loops

A loop repeats, so its trace table gets **one row per pass**, and you check the loop's
condition at the start of each pass. The row where the condition is `False` is the last
row: that's where the loop stops.

:::example The sum of the digits of 4096
**Problem.** Trace this program, which adds up the digits of a number, and predict its
output.

```python run
n = 4096
total = 0
while n > 0:
    digit = n % 10
    total = total + digit
    n = n // 10
print("Digit sum:", total)
```

**Plan.** Columns for `n`, `digit`, `total`, the condition `n > 0`, and output. One row
per pass of the loop.

**Solution.**

| Pass | `n > 0`? | `digit = n % 10` | `total` | `n = n // 10` | Output |
|---|---|---|---|---|---|
| (start) | | | 0 | 4096 | |
| 1 | 4096 > 0: True | 6 | 6 | 409 | |
| 2 | 409 > 0: True | 9 | 15 | 40 | |
| 3 | 40 > 0: True | 0 | 15 | 4 | |
| 4 | 4 > 0: True | 4 | 19 | 0 | |
| 5 | 0 > 0: **False** | | | | `Digit sum: 19` |

**Check.** $4 + 0 + 9 + 6 = 19$. The loop ran 4 times, once per digit, which makes sense:
each pass chops one digit off the end of `n` with `// 10`.

**Look back.** The trace also answers questions the code doesn't state. What happens for
`n = 0`? The condition is false straight away, the loop body never runs, and the output
is `Digit sum: 0`. Is that right? Yes. What about a negative `n`? Also 0, which is wrong
(the digits of -42 sum to 6). Tracing an unusual input just discovered a limitation.
:::

:::example Russian peasant multiplication
**Problem.** This ancient method multiplies two numbers using only halving, doubling and
adding. It was used by Egyptian scribes and by farmers in Russia well into the twentieth
century, and it is essentially how computer hardware multiplies. Trace it for 13 × 18.

```python run
a = 13
b = 18
total = 0
while a > 0:
    if a % 2 == 1:          # a is odd
        total = total + b
    a = a // 2              # halve a, dropping any remainder
    b = b * 2               # double b
print("Product:", total)
```

**Plan.** Columns for the values of `a` and `b` at the start of each pass, the test
`a % 2 == 1`, then `total`, `a` and `b` after the pass.

**Solution.**

| Pass | `a` | `b` | `a` odd? | `total` after | `a` after | `b` after |
|---|---|---|---|---|---|---|
| (start) | 13 | 18 | | 0 | | |
| 1 | 13 | 18 | yes | 18 | 6 | 36 |
| 2 | 6 | 36 | no | 18 | 3 | 72 |
| 3 | 3 | 72 | yes | 90 | 1 | 144 |
| 4 | 1 | 144 | yes | 234 | 0 | 288 |
| 5 | 0 | | `a > 0` is False: stop | | | |

Output: `Product: 234`.

**Check.** $13 \times 18 = 234$. Correct.

**Why it works.** The trace shows which values of `b` were added: 18, 72 and 144, which
are $18 \times 1$, $18 \times 4$ and $18 \times 8$. And $1 + 4 + 8 = 13$. The "is `a`
odd?" tests are reading off 13 in **binary** ($13 = 1101_2 = 8 + 4 + 1$). You'll see
binary properly in the *Computer Systems* track; here, the trace table let you *discover*
why the algorithm works, which is far more convincing than being told.
:::

## Choosing test values

A trace is only as good as the inputs you trace with. Professional testers sort test
values into three kinds:

| Kind | What it is | Examples for "ticket price by age" |
|---|---|---|
| **Normal** | Typical values the program expects. | 30, 10, 70 |
| **Boundary** | Values exactly at, or just either side of, a point where behaviour changes. | 4, 5, 17, 18, 64, 65 |
| **Unusual** (extreme or invalid) | Values at the edge of what's possible, or that shouldn't happen. | 0, 120, -3 |

Boundary values catch the most bugs, because the classic mistake of writing `<` instead
of `<=` (or the reverse) changes the output **only** at the boundary. Tracing the ticket
program at age 17 *and* 18 tests the `age < 18` line from both sides.

Tracing an algorithm on paper with chosen test values, before or instead of running it,
is called a **desk check** (from the days when programmers checked their code at their
desks before booking precious time on the computer). It's still the fastest way to check
a short algorithm.

:::example A bug found by tracing
**Problem.** This program is meant to add up $1 + 2 + \dots + n$. For $n = 4$ it should
print 10. It prints 6. Find the bug by tracing.

```python run
n = 4
total = 0
i = 1
while i < n:
    total = total + i
    i = i + 1
print("Sum of 1 to", n, "is", total)
```

**Plan.** Trace with $n = 4$, watching the loop condition closely.

| Pass | `i < n`? | `total` after | `i` after |
|---|---|---|---|
| (start) | | 0 | 1 |
| 1 | 1 < 4: True | 1 | 2 |
| 2 | 2 < 4: True | 3 | 3 |
| 3 | 3 < 4: True | 6 | 4 |
| 4 | 4 < 4: **False** | | |

**Diagnosis.** The loop stops when `i` is 4, *before* adding 4. It adds 1, 2 and 3 only.
The condition should let `i` reach `n`: `while i <= n:`.

**Check the fix.** With `<=`, pass 4 has `4 <= 4` True, adds 4 (total 10), makes `i` 5,
and pass 5 stops. Output 10. Also check a boundary: $n = 1$ should give 1; the buggy
version gave 0 and the fixed one gives 1.

This is an **off-by-one error**: a loop that runs one time too few or too many. It is so
common that programmers joke that the two hardest problems in computing are naming
things, cache invalidation, and off-by-one errors. Tracing the last pass of a loop is the
cure.
:::

## Let the computer trace with you

Once you've predicted a trace, you can ask the program to show you its real one by adding
**print statements** at the points you care about. This is called **instrumenting** the
code.

```python run
n = 4096
total = 0
print("start:   n =", n, " total =", total)
while n > 0:
    digit = n % 10
    total = total + digit
    n = n // 10
    print("pass:    digit =", digit, " total =", total, " n =", n)
print("end:     total =", total)
```

The output is your trace table, printed by the computer. Compare it with your hand trace
row by row; the first row where they disagree is exactly where your understanding (or the
code) went wrong. Remove or comment out the extra prints when you're done.

Two tools go further. **Python Tutor**, a free online visualiser created by Philip Guo,
draws every variable as a box and lets you step forwards and backwards through a program.
A **debugger**, which you'll meet in the *Developer tools* module, lets you pause a running
program at any line and inspect its variables. Both are wonderful, but neither replaces
the ability to trace in your head: you can't use a debugger to read code in a book, in an
exam, or in a colleague's pull request.

:::warning Common mistakes when tracing
1. **Using an old value.** After `x = x + 1`, the old `x` is gone. Always read the
   *current* row of your table.
2. **Treating `=` as "equal".** `a = b` copies `b` into `a`; it doesn't link them, and it
   doesn't make `b` equal to `a`.
3. **Precedence slips.** `10 + 4 * 3` is 22, not 42. Write out the evaluation steps.
4. **`/` versus `//`.** `7 / 2` is `3.5`; `7 // 2` is `3`. A trace that writes 3.5 where
   the code says `//` will go wrong from then on.
5. **Skipping the last loop check.** Always write the row where the condition becomes
   `False`; that's where off-by-one errors show.
6. **Tracing what you meant, not what you wrote.** Your brain autocorrects. Read each line
   as if a stranger wrote it.
:::

:::quiz Quick check
- q: "What does this print?"
  code: |
    x = 2
    y = x + 3
    x = y * 2
    y = y - x
    print(x, y)
  options: ["`10 -5`", "`4 1`", "`10 5`", "`5 -5`"]
  answer: A
  solution: |
    1. `x = 2`: x is 2.
    2. `y = x + 3`: 2 + 3 = 5, so y is 5.
    3. `x = y * 2`: 5 * 2 = 10, so x is 10 (the old 2 is gone).
    4. `y = y - x`: 5 - 10 = -5, so y is -5.
    5. Output: **10 -5** (A). B uses the starting x throughout; C forgets the minus sign; D mixes up which variable changed.
- q: "What is the value of `total` after this code runs?"
  code: |
    total = 1
    k = 1
    while k <= 3:
        total = total * 2
        k = k + 1
  options: ["`6`", "`8`", "`16`", "`4`"]
  answer: B
  solution: |
    1. Start: total 1, k 1.
    2. Pass 1 (1 <= 3): total 2, k 2.
    3. Pass 2 (2 <= 3): total 4, k 3.
    4. Pass 3 (3 <= 3): total 8, k 4.
    5. Check 4 <= 3: False, stop. total is **8** (B). D stops one pass early (an off-by-one); C does one pass too many.
- q: "What does `10 + 6 // 4 * 2` evaluate to?"
  options: ["`12`", "`13`", "`8`", "`10`"]
  answer: A
  solution: |
    1. `//` and `*` have equal precedence and go left to right, before `+`.
    2. `6 // 4` is 1 (whole-number division).
    3. `1 * 2` is 2.
    4. `10 + 2` is **12** (A). B comes from using `/` instead of `//` (`6 / 4 * 2` is 3.0); C from doing `10 + 6` first (`16 // 4 * 2` is 8); D from doing `4 * 2` first (`6 // 8` is 0).
- q: "To test `if score >= 50:` most thoroughly, which values should you trace? Select all that apply."
  type: multi
  options: ["49", "50", "75", "51"]
  answer: [A, B, D]
  solution: |
    1. The behaviour changes at 50, so the boundary values are 49, 50 and 51.
    2. 49 must fail, 50 must pass (this is the value that tells `>=` apart from `>`), 51 must pass.
    3. 75 is a normal value; it's a fine extra test but it can't distinguish `>=` from `>`, so it isn't one of the boundary tests the question asks for.
    4. The answer is **A, B and D**.
:::

## Exercises

:::exercise [easy] Four assignments
Trace this code **on paper first**, then set `x_final` and `y_final` to the values `x`
and `y` have at the end. Only then run your answer to check.

```text
x = 4
y = x * 2
x = y - 1
y = x + y
```

```python starter
x_final = 0
y_final = 0
```
```python tests
x = 4
y = x * 2
x = y - 1
y = x + y
assert x_final == x, f"x_final is not right: trace line 3 again (you wrote {x_final})"
assert y_final == y, f"y_final is not right: which value of x does line 4 use? (you wrote {y_final})"
```

:::solution
```python
x_final = 7
y_final = 15
```
| Line | `x` | `y` |
|---|---|---|
| `x = 4` | 4 | |
| `y = x * 2` | | 8 |
| `x = y - 1` | 7 | |
| `y = x + y` | | 15 |

Line 4 uses the *new* `x` (7) and the current `y` (8): $7 + 8 = 15$.
:::
:::

:::exercise [easy] Strings in a trace
Trace this code and set `s_final` to the final value of `s` and `n_final` to the value of
`n`.

```text
s = "ab"
t = s * 3
s = t + s
n = len(s)
```

```python starter
s_final = ""
n_final = 0
```
```python tests
s = "ab"
t = s * 3
s = t + s
n = len(s)
assert s_final == s, f"s_final should be what s holds at the end; you wrote {s_final!r}"
assert n_final == n, f"n_final should be the length of the final s; you wrote {n_final}"
```

:::solution
```python
s_final = "abababab"
n_final = 8
```
`t` is `"ab"` repeated 3 times, `"ababab"`. Then `s` becomes `"ababab" + "ab"`, which
is `"abababab"`, 8 characters long. Note that line 3 reads the *old* `s` (`"ab"`) on the
right before storing the new one.
:::
:::

:::exercise [medium] Odd squares
Trace this loop with a table (columns `i`, the condition, `total`) and set
`total_final`, `i_final` and `passes` (how many times the loop body ran).

```text
n = 5
total = 0
i = 1
while i <= n:
    total = total + i * i
    i = i + 2
```

```python starter
total_final = 0
i_final = 0
passes = 0
```
```python tests
n = 5
total = 0
i = 1
count = 0
while i <= n:
    total = total + i * i
    i = i + 2
    count = count + 1
assert total_final == total, f"total_final is not right (you wrote {total_final})"
assert i_final == i, f"i_final is not right: what is i when the loop stops? (you wrote {i_final})"
assert passes == count, f"passes is not right (you wrote {passes})"
```

:::hint
`i` goes 1, 3, 5, … The loop adds `i * i` each time. Don't forget the final check, when
`i` is too big.
:::

:::solution
```python
total_final = 35
i_final = 7
passes = 3
```
| Pass | `i <= 5`? | `total` | `i` after |
|---|---|---|---|
| (start) | | 0 | 1 |
| 1 | 1 <= 5: True | 1 | 3 |
| 2 | 3 <= 5: True | 1 + 9 = 10 | 5 |
| 3 | 5 <= 5: True | 10 + 25 = 35 | 7 |
| 4 | 7 <= 5: False | | |

The body ran 3 times. `i` finishes at 7, not 5: the loop variable always ends one step
*past* the last value used, a fact worth remembering.
:::
:::

:::exercise [medium] Boundary tickets
Using the ticket program from the "Tracing decisions" section, trace each of these ages
and set the variables to the price it prints: `p4`, `p5`, `p17`, `p18`, `p64`, `p65`.
Which of these are boundary values, and for which rule?

```python starter
p4 = 0
p5 = 0
p17 = 0
p18 = 0
p64 = 0
p65 = 0
```
```python tests
def ticket(age):
    if age < 5:
        return 0
    elif age < 18:
        return 6
    elif age >= 65:
        return 7
    else:
        return 12
assert p4 == ticket(4), "trace age 4 again"
assert p5 == ticket(5), "trace age 5 again: is 5 < 5?"
assert p17 == ticket(17), "trace age 17 again"
assert p18 == ticket(18), "trace age 18 again: is 18 < 18?"
assert p64 == ticket(64), "trace age 64 again"
assert p65 == ticket(65), "trace age 65 again"
```

:::solution
```python
p4 = 0
p5 = 6
p17 = 6
p18 = 12
p64 = 12
p65 = 7
```
All six are boundary values: 4/5 sit on either side of the `age < 5` rule, 17/18 on
either side of `age < 18`, and 64/65 on either side of `age >= 65`. For 18: `18 < 5` is
False, `18 < 18` is False, `18 >= 65` is False, so the `else` gives 12. For 65: the
first two tests fail and `65 >= 65` is True, giving 7.
:::
:::

:::exercise [medium] Fix the factorial
The **factorial** of $n$, written $n!$, is $1 \times 2 \times \dots \times n$, so
$5! = 120$; by convention $0! = 1$. This code always returns 0. Trace it for $n = 3$ to see
why, then fix it.

```python starter
def factorial(n):
    result = 0
    k = 1
    while k <= n:
        result = result * k
        k = k + 1
    return result

print(factorial(5))
```
```python tests
assert factorial(5) == 120, f"factorial(5) should be 120, got {factorial(5)}"
assert factorial(1) == 1, "factorial(1) should be 1"
assert factorial(0) == 1, "factorial(0) should be 1: the loop doesn't run, so what must result start as?"
assert factorial(6) == 720
```

:::hint
Look at the first row of your trace: what is `result` after the first pass? Anything
multiplied by 0 stays 0. What starting value leaves a product unchanged?
:::

:::solution
```python
def factorial(n):
    result = 1
    k = 1
    while k <= n:
        result = result * k
        k = k + 1
    return result

print(factorial(5))
```
Tracing the buggy version for $n = 3$: `result` is 0, then $0 \times 1 = 0$,
$0 \times 2 = 0$, $0 \times 3 = 0$. It can never escape 0. A running **sum** starts at 0
(adding 0 changes nothing); a running **product** must start at 1 (multiplying by 1
changes nothing). Starting at 1 also makes `factorial(0)` correct: the loop never runs and
1 is returned.
:::
:::

:::exercise [hard] Euclid's algorithm, traced
Trace this program for `a = 1071` and `b = 462`. Set `gcd_final` to what it prints and
`passes` to the number of times the loop body runs.

```text
a = 1071
b = 462
while b != 0:
    r = a % b
    a = b
    b = r
print(a)
```

```python starter
gcd_final = 0
passes = 0
```
```python tests
a = 1071
b = 462
count = 0
while b != 0:
    r = a % b
    a = b
    b = r
    count = count + 1
assert gcd_final == a, f"gcd_final is not right (you wrote {gcd_final})"
assert passes == count, f"passes is not right (you wrote {passes})"
```

:::hint
$1071 = 2 \times 462 + 147$, so the first `r` is 147. After the pass, `a` is 462 and `b` is
147.
:::

:::solution
```python
gcd_final = 21
passes = 3
```
| Pass | `b != 0`? | `r = a % b` | `a` after | `b` after |
|---|---|---|---|---|
| (start) | | | 1071 | 462 |
| 1 | True | 1071 % 462 = 147 | 462 | 147 |
| 2 | True | 462 % 147 = 21 | 147 | 21 |
| 3 | True | 147 % 21 = 0 | 21 | 0 |
| 4 | False | | | |

The program prints 21 after 3 passes. Notice the order inside the loop: `r` must be
computed *before* `a` is overwritten, the same lesson as the swap.
:::
:::

:::exercise [hard] Peaks and steps
Trace this Collatz program for `n = 7`. Set `steps_final` to the number of steps and
`peak_final` to the highest value `n` reaches. (Expect a longish table; that's the point.)

```text
n = 7
steps = 0
peak = n
while n != 1:
    if n % 2 == 0:
        n = n // 2
    else:
        n = 3 * n + 1
    if n > peak:
        peak = n
    steps = steps + 1
print(steps, peak)
```

```python starter
steps_final = 0
peak_final = 0
```
```python tests
n = 7
steps = 0
peak = n
while n != 1:
    if n % 2 == 0:
        n = n // 2
    else:
        n = 3 * n + 1
    if n > peak:
        peak = n
    steps = steps + 1
assert steps_final == steps, f"steps_final is not right (you wrote {steps_final})"
assert peak_final == peak, f"peak_final is not right (you wrote {peak_final})"
```

:::hint
The sequence starts 7, 22, 11, 34, 17, … Keep a separate column for `peak` and update it
only when the new `n` is bigger.
:::

:::solution
```python
steps_final = 16
peak_final = 52
```
The values of `n` after each step are:
22, 11, 34, 17, 52, 26, 13, 40, 20, 10, 5, 16, 8, 4, 2, 1. That is 16 steps, and the
largest value is 52 (reached at step 5). `peak` changes at steps 1 (22), 3 (34) and 5 (52)
and never again. A trace table with a `peak` column makes this "running maximum" pattern
(the same "best so far" idea as the largest of three) easy to follow.
:::
:::

:::exercise [hard] What does this program do?
Trace this mystery program for `n = 1234`, then **describe in one sentence what it does
for any positive whole number**. Set `pred_1234`, `pred_9050` and `pred_0` to what it
prints for `n` = 1234, 9050 and 0.

```text
r = 0
while n > 0:
    r = r * 10 + n % 10
    n = n // 10
print(r)
```

```python starter
pred_1234 = 0
pred_9050 = 0
pred_0 = 0
```
```python tests
def mystery(n):
    r = 0
    while n > 0:
        r = r * 10 + n % 10
        n = n // 10
    return r
assert pred_1234 == mystery(1234), "trace n = 1234 again"
assert pred_9050 == mystery(9050), "trace n = 9050 again: what happens to the zero at the end?"
assert pred_0 == mystery(0), "for n = 0, does the loop run at all?"
```

:::hint
Each pass takes the last digit of `n` (`n % 10`) and sticks it on the right-hand end of
`r` (`r * 10 + ...`).
:::

:::solution
```python
pred_1234 = 4321
pred_9050 = 509
pred_0 = 0
```
| Pass | `n % 10` | `r` after | `n` after |
|---|---|---|---|
| (start) | | 0 | 1234 |
| 1 | 4 | 4 | 123 |
| 2 | 3 | 43 | 12 |
| 3 | 2 | 432 | 1 |
| 4 | 1 | 4321 | 0 |

**It reverses the digits of the number.** For 9050 the reversal is "0509", but as a
number that is 509: the leading zero disappears, because `0 * 10 + 0` is still 0. For
`n = 0` the loop never runs and it prints 0. Working out *what* code does from a few traces
is called **reverse engineering**, and the unusual inputs (a trailing zero, zero itself)
are what reveal its exact behaviour.
:::
:::

:::summary
- Tracing means running code by hand exactly as the computer would. Use the **notional machine**: variables are boxes holding one value; assignment evaluates the right side with *current* values, then overwrites the box on the left.
- A **trace table** has a column per variable (plus conditions and output) and a row per step or loop pass. Write the row where a loop's condition becomes `False`.
- Swapping two variables needs a temporary (`temp = a; a = b; b = temp`) or Python's `a, b = b, a`.
- Evaluate expressions step by step with the precedence rules; watch `/` versus `//`.
- Trace with **normal**, **boundary** and **unusual** values. Boundaries expose `<` versus `<=` and **off-by-one** errors.
- **Instrument** code with `print` to make the computer show its trace, then compare with yours: the first disagreement is where the problem is.
:::
