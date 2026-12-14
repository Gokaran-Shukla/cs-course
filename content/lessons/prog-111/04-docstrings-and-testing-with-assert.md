---
title: "Docstrings and testing with assert"
minutes: 50
objectives:
  - "Write a clear docstring and read one with `help`"
  - "Use `assert` to check that a condition holds, with a helpful message"
  - "Choose good test cases: typical, boundary and edge cases"
  - "Write tests before the code (test-first) and use them to find and fix bugs"
  - "Compare floating-point results safely with a tolerance"
---

You've written a function, called it with 5, and got the right answer. Is it correct? What
about 0? A negative number? A huge number? And next week, when you speed it up, how will you
know you haven't broken something that used to work? Professional programmers do not answer
these questions by staring at the code and hoping. They write down, once, what the function
is supposed to do (its **documentation**) and a set of small checks that prove it does it
(its **tests**). Then a computer re-checks everything in a fraction of a second, every
time anything changes. This lesson shows you how to do both, with nothing more than a
string and one keyword.

## Docstrings: documentation that lives in the code

A **docstring** is a string written as the very first statement of a function's body. It
describes what the function does. By convention it uses triple double quotes, `"""`, which
let a string span several lines:

```python run
def rectangle_area(width, height):
    """Return the area of a rectangle with the given side lengths."""
    return width * height

print(rectangle_area(3, 4))
help(rectangle_area)
```

Because the docstring is part of the function, Python keeps it. The built-in `help`
function displays it, and so does every code editor when you hover over a call. You can
also read it directly as the function's `__doc__` attribute:

```python run
def rectangle_area(width, height):
    """Return the area of a rectangle with the given side lengths."""
    return width * height

print(rectangle_area.__doc__)
```

### Docstrings versus comments

| | Comment (`# ...`) | Docstring (`"""..."""`) |
|---|---|---|
| Audience | someone reading *the code* | someone *using* the function |
| Explains | *how* or *why* a line works | *what* the function does and how to call it |
| Kept by Python? | no, thrown away | yes, available through `help` and `__doc__` |
| Where | anywhere | first statement of a function (also modules and classes) |

A user of your function should be able to call it correctly after reading only the
docstring, without reading the body. That is abstraction again: the docstring is the
function's *promise*, its public face.

### What to put in a docstring

For a one-line function, a single sentence is enough. Python's docstring conventions
(written up in *PEP 257*) recommend a summary line in the imperative ("Return ...",
"Compute ...", not "Returns ..." or "This function ..."), ending with a full stop. For
anything more complex, add a blank line and then the details. This course uses this
layout:

```python run
def bmi(mass_kg, height_m):
    """Return the body-mass index for a mass and a height.

    Args:
        mass_kg: body mass in kilograms (a positive number).
        height_m: height in metres (a positive number).

    Returns:
        The BMI, mass divided by height squared, as a float.

    Example:
        >>> round(bmi(70, 1.75), 1)
        22.9
    """
    return mass_kg / height_m ** 2

print(round(bmi(70, 1.75), 1))
```

The parts:

* **Summary line**: what it does, in one sentence.
* **Args**: each parameter, what it means, its type and units, and any limits.
* **Returns**: what comes back (including special values such as `None`).
* **Example**: a call and its result, written as if typed at the `>>>` prompt.

Units deserve a special mention. In 1999 NASA lost the *Mars Climate Orbiter* because one
piece of software produced results in pound-force seconds and another expected newton
seconds. A docstring that says "in metres" is cheap insurance.

## The `assert` statement

The **`assert`** statement checks that something you believe is true really is true:

```text
assert condition, "message shown if it is false"
```

* If the condition is `True`, nothing happens at all, and the program carries on.
* If it is `False`, Python stops with an **`AssertionError`**, showing your message.

```python run
def rectangle_area(width, height):
    """Return the area of a rectangle with the given side lengths."""
    return width * height

assert rectangle_area(3, 4) == 12, "3 by 4 should be 12"
assert rectangle_area(0, 5) == 0, "a zero side gives zero area"
print("All checks passed")
```

Now watch what happens when a check fails. Suppose someone "simplifies" the function and
breaks it:

```python run expect-error
def rectangle_area(width, height):
    return width + height        # oops: + instead of *

assert rectangle_area(0, 5) == 0, "a zero side gives zero area"
assert rectangle_area(3, 4) == 12, "3 by 4 should be 12"
print("All checks passed")
```

```text
AssertionError: a zero side gives zero area
```

The failing assertion tells you *which* expectation was broken, and its message tells you
*why it matters*. Always write a message: "a zero side gives zero area" is far more useful
at midnight than a bare `AssertionError`.

A line of the form `assert f(input) == expected` is a **test case**: one input together
with the output you expect. A collection of test cases is a **test suite**.

## Writing good tests

A common habit is to group the tests for one function inside a **test function** whose name
starts with `test_`, and call it:

```python run
def is_even(n):
    """Return True if the whole number n is even."""
    return n % 2 == 0

def test_is_even():
    assert is_even(4) is True, "typical even"
    assert is_even(7) is False, "typical odd"
    assert is_even(0) is True, "zero is even"
    assert is_even(-2) is True, "negative even"
    assert is_even(-3) is False, "negative odd"

test_is_even()
print("test_is_even passed")
```

(Professional tools such as *pytest* find and run every function named `test_...`
automatically and print a tidy report. You'll use pytest in the module *Tools of the
trade*; the tests you write now will work there unchanged.)

### Choosing test cases

The art of testing is choosing *which* inputs to try. Testing `is_even(4)`, `is_even(6)` and
`is_even(8)` gives three tests but almost no extra confidence: they all exercise the same
path. Aim for variety:

| Kind of case | What it means | Examples for `is_even(n)` |
|---|---|---|
| **Typical** | ordinary inputs, the "happy path" | `4`, `7` |
| **Boundary** | exactly at the edge where behaviour changes | `0`, `1`, `-1` |
| **Edge / special** | unusual but legal inputs | very large `10**18`, negatives |
| **Every branch** | at least one input that takes each path through `if`s | one even, one odd |

**Boundary** cases are where most bugs hide. If a rule says "90 and above is an A", test 89,
90 and 91. If a loop runs `range(1, n)`, test with `n` equal to 0, 1 and 2. The reason is
that the commonest mistakes are **off-by-one errors**: `<` instead of `<=`, `range(n)`
instead of `range(n + 1)`. A test exactly at the boundary catches them; a test in the middle
never will.

:::example Test-first: leap years
**Problem.** Write `is_leap_year(year)` for the Gregorian calendar. The rule: a year is a
leap year if it is divisible by 4, **except** years divisible by 100, which are not leap
years, **except** years divisible by 400, which are.

**Plan.** We'll work **test-first**: write the tests *before* the function. Writing tests
first forces you to understand the problem exactly, and gives you an instant way to know
when you're done. This habit is the heart of **test-driven development** (TDD), whose cycle
is often summarised as *red* (write a failing test), *green* (write just enough code to
pass), *refactor* (tidy the code while the tests keep you safe).

**Solution.**

1. Turn each clause of the rule into at least one test case, and pick real years so they
   are easy to check:

   | Year | Divisible by | Leap? | Why |
   |---|---|---|---|
   | 2024 | 4 | yes | ordinary leap year |
   | 2023 | none | no | ordinary year |
   | 1900 | 4 and 100 | no | century exception |
   | 2000 | 4, 100 and 400 | yes | exception to the exception |
   | 2100 | 4 and 100 | no | another century |

2. Write the tests as a function:

   ```text
   def test_is_leap_year():
       assert is_leap_year(2024) is True, "divisible by 4"
       assert is_leap_year(2023) is False, "not divisible by 4"
       assert is_leap_year(1900) is False, "century: not leap"
       assert is_leap_year(2000) is True, "divisible by 400: leap"
       assert is_leap_year(2100) is False, "century: not leap"
   ```

3. A first attempt that only knows about "divisible by 4" passes 2024 and 2023 but fails at
   1900. The test tells us exactly which rule is missing.
4. Write the function so that the most specific rule is checked first:

```python run
def is_leap_year(year):
    """Return True if year is a leap year in the Gregorian calendar."""
    if year % 400 == 0:
        return True
    if year % 100 == 0:
        return False
    return year % 4 == 0

def test_is_leap_year():
    assert is_leap_year(2024) is True, "divisible by 4"
    assert is_leap_year(2023) is False, "not divisible by 4"
    assert is_leap_year(1900) is False, "century: not leap"
    assert is_leap_year(2000) is True, "divisible by 400: leap"
    assert is_leap_year(2100) is False, "century: not leap"

test_is_leap_year()
print("All leap-year tests pass")
```

**Check.** All five pass. Trace 1900: not divisible by 400, divisible by 100, so `False`. ✓
Trace 2000: divisible by 400, so `True` immediately. ✓ The order of the `if`s matters: if
you tested `% 100` first, 2000 would wrongly come out `False`, and the test for 2000 would
catch it.
:::

:::example Tests that expose a hidden bug
**Problem.** `middle(a, b, c)` should return the median of three numbers (the one in the
middle when sorted). This version looks right and works for `middle(1, 2, 3)`:

```text
def middle(a, b, c):
    if a < b < c or c < b < a:
        return b
    if b < a < c or c < a < b:
        return a
    return c
```

Design a test suite that would find any bug, then fix the function.

**Plan.** Think systematically. Three *different* numbers can arrive in 6 orders; and
numbers can be **equal**, which is a classic boundary case.

**Solution.**

1. All six orders of 1, 2, 3 should give 2.
2. Pairs of equal values in each position: `(2, 2, 1)`, `(1, 2, 2)`, `(2, 1, 2)`.
3. All three equal: `(5, 5, 5)`.
4. Run the tests against the original. The orders all pass, but `middle(2, 2, 1)` returns
   `1`: none of the strict `<` comparisons is true when two values are equal, so the code
   falls through to `return c`. The test has found a real bug.
5. Fix: use `<=`, so ties count as "in order".

```python run
def middle(a, b, c):
    """Return the median of three numbers."""
    if a <= b <= c or c <= b <= a:
        return b
    if b <= a <= c or c <= a <= b:
        return a
    return c

def test_middle():
    for order in [(1, 2, 3), (1, 3, 2), (2, 1, 3), (2, 3, 1), (3, 1, 2), (3, 2, 1)]:
        a, b, c = order
        assert middle(a, b, c) == 2, "order " + str(order)
    assert middle(2, 2, 1) == 2, "two equal, first and second"
    assert middle(1, 2, 2) == 2, "two equal, second and third"
    assert middle(2, 1, 2) == 2, "two equal, first and third"
    assert middle(5, 5, 5) == 5, "all equal"

test_middle()
print("All median tests pass")
```

(The square brackets make a **list**, a sequence of values that a `for` loop can step
through. You'll study lists in the next module.)

**Check.** Every test now passes. The lesson: the obvious tests passed against buggy code.
Only a *systematic* choice of cases, including equal values, revealed the problem.
:::

## Testing with decimals: use a tolerance

Try this:

```python run
print(0.1 + 0.2)
print(0.1 + 0.2 == 0.3)
```

Computers store decimal fractions in binary, and most of them (like 0.1) cannot be stored
exactly, just as 1/3 cannot be written exactly in decimal. So tiny **rounding errors**
appear, and two calculations that "should" be equal can differ in the 17th digit. You'll see
exactly why in the module *Digital logic and data representation*. For testing, the rule is simple:

> **Never test floats with `==`. Test that they are close enough.**

```python run
import math

def average(a, b):
    """Return the mean of a and b."""
    return (a + b) / 2

assert abs(average(0.1, 0.2) - 0.15) < 1e-9, "within a tiny tolerance"
assert math.isclose(average(0.1, 0.2), 0.15), "math.isclose does the same job"
print("float tests pass")
```

`1e-9` is scientific notation for $10^{-9}$, one billionth. `math.isclose(x, y)` checks that
`x` and `y` agree to about 9 significant digits, which is the right choice for most tests.

## What tests can and cannot do

Tests are powerful, but they have limits. Keep these in mind:

* **Tests show the presence of bugs, not their absence.** This famous remark is due to the
  computer scientist Edsger Dijkstra. Passing five tests means the function is right for
  those five inputs. Good test *choice* is what turns that into real confidence.
* **Tests are code, and code can be wrong.** If a test fails, check the test as well as the
  function. Work out expected answers by hand or from a trusted source, never by copying
  whatever the function printed.
* **`assert` is for checking your own logic, not for checking user input.** Python can be
  run with assertions switched off (the `-O` "optimise" flag), and then every `assert` is
  skipped. So never write `assert age > 0` to reject bad input from a user; use an `if` and
  report the problem (you'll learn to **raise** proper errors in the module *Strings, files
  and errors*).
* **Fast tests get run.** A test suite that takes a second is run after every change. That
  is the habit you are building: change something, run the tests, see green.

:::aside Going deeper: doctests
The `Example` section in a docstring is not just decoration. Python's `doctest` module can
find every `>>>` line in a docstring, run it, and compare the output with the line below it.
Your documentation then *is* a test, so it can never silently go out of date:

```python run
import doctest

def square(x):
    """Return x times x.

    >>> square(3)
    9
    >>> square(-4)
    16
    """
    return x * x

doctest.run_docstring_examples(square, globals(), verbose=True)
```

The output reports each example and whether it passed. Try changing `9` to `10` in the
docstring and running again.
:::

:::warning Common mistakes
1. **Testing only the easy case.** `assert f(5) == 25` and nothing else. Add boundary cases
   (0, 1, -1, equal values, the exact cut-off) and at least one case for every branch.
2. **Copying the expected answer from the function's own output.** Then the test just checks
   that the function agrees with itself. Work the answer out independently.
3. **Writing `assert(x == 1, "msg")`** with parentheses around both parts. That asserts a
   *tuple*, which is always true, so the check never fails. Python even warns you. Write
   `assert x == 1, "msg"` with no parentheses.
4. **Comparing floats with `==`.** Use `math.isclose` or `abs(a - b) < tolerance`.
5. **Testing printed output instead of returned values.** A function that returns its result
   can be tested with one `assert`; one that prints needs complicated machinery. Another
   reason to compute with `return`.
6. **A docstring that repeats the name.** `"""Area function."""` tells the reader nothing.
   Say what it returns, what the parameters mean, and their units.
:::

:::quiz Quick check
- q: "What happens when Python runs `assert 2 + 2 == 4, \"maths is broken\"`?"
  options: ["It prints `True`", "Nothing visible happens; the program continues", "It prints `maths is broken`", "It raises `AssertionError`"]
  answer: B
  solution: |
    1. Python evaluates the condition `2 + 2 == 4`, which is `True`.
    2. When an assert's condition is true, it does nothing at all: **B**.
    3. The message is shown only if the condition is false (C, D). `assert` never prints `True` (A).
- q: "Which test cases are boundary cases for `grade(score)`, where 70 and above passes? Select all that apply."
  type: multi
  options: ["`grade(69)`", "`grade(70)`", "`grade(85)`", "`grade(71)`", "`grade(20)`"]
  answer: [A, B, D]
  solution: |
    1. The behaviour changes between 69 and 70, so values at and immediately around 70 are boundary cases.
    2. 69 is the last fail, 70 the first pass, 71 just above: **A, B and D**.
    3. 85 and 20 are typical cases, well away from the edge. Useful, but they would not catch a `>` written instead of `>=`.
- q: "Where must a docstring be placed for `help(f)` to show it?"
  options: ["As a comment above the `def` line", "As the first statement inside the function body", "Anywhere inside the function body", "After the `return` statement"]
  answer: B
  solution: |
    1. Python treats a string literal as the docstring only if it is the **first statement** of the body: **B**.
    2. A comment above the `def` (A) is discarded by Python.
    3. A string elsewhere in the body (C, D) is just an unused expression, not a docstring.
- q: "Why is `assert 0.1 + 0.2 == 0.3` a bad test?"
  options: ["Because `assert` cannot compare floats", "Because `0.1 + 0.2` is stored as a value very slightly different from `0.3`, so the test fails even though the arithmetic is 'right'", "Because floats must be converted to strings first", "Because the message is missing, so it is a syntax error"]
  answer: B
  solution: |
    1. 0.1, 0.2 and 0.3 cannot be stored exactly in binary, so `0.1 + 0.2` evaluates to `0.30000000000000004`.
    2. That is not exactly equal to the stored `0.3`, so `==` gives `False` and the assertion fails: **B**.
    3. `assert` can compare anything (A is wrong); strings would make things worse (C); the message is optional (D).
:::

## Exercises

:::exercise [easy] Document it
Write `rectangle_perimeter(width, height)` that returns the perimeter of a rectangle, with a
docstring that has a summary line and describes both parameters and the return value.

```python starter
def rectangle_perimeter(width, height):
    pass
```
```python tests
assert rectangle_perimeter(3, 4) == 14
assert rectangle_perimeter(0, 0) == 0
assert rectangle_perimeter.__doc__ is not None, "add a docstring as the first statement of the body"
assert len(rectangle_perimeter.__doc__.strip()) >= 20, "make the docstring say something useful"
assert "width" in rectangle_perimeter.__doc__, "describe the width parameter"
```

:::solution
```python
def rectangle_perimeter(width, height):
    """Return the perimeter of a rectangle.

    Args:
        width: length of one side (a number, >= 0).
        height: length of the adjacent side (a number, >= 0).

    Returns:
        The distance all the way round, 2 * (width + height).
    """
    return 2 * (width + height)
```
The docstring must be the very first statement inside the body, which is why the tests can
read it through `__doc__`. A reader now knows what the function does, what to pass, and what
comes back, without reading the code.
:::
:::

:::exercise [easy] FizzBuzz, one number at a time
Write `fizzbuzz_word(n)` that returns `"Fizz"` if `n` is divisible by 3, `"Buzz"` if
divisible by 5, `"FizzBuzz"` if divisible by both, and otherwise the number as a string
(for example `"7"`). The tests are written for you: make them pass.

```python starter
def fizzbuzz_word(n):
    pass
```
```python tests
assert fizzbuzz_word(3) == "Fizz"
assert fizzbuzz_word(5) == "Buzz"
assert fizzbuzz_word(15) == "FizzBuzz", "divisible by both"
assert fizzbuzz_word(30) == "FizzBuzz"
assert fizzbuzz_word(7) == "7", "return the number as a string"
assert fizzbuzz_word(1) == "1"
```

:::hint
Check "divisible by both" first: if you test for 3 first, 15 will return `"Fizz"` and never
reach the other cases. `str(n)` turns a number into a string.
:::

:::solution
```python
def fizzbuzz_word(n):
    if n % 15 == 0:
        return "FizzBuzz"
    if n % 3 == 0:
        return "Fizz"
    if n % 5 == 0:
        return "Buzz"
    return str(n)
```
Most specific case first, as with leap years. Divisible by both 3 and 5 is the same as
divisible by 15. Returning a string in every branch means the caller always gets the same
type back, which keeps code that uses the function simple.
:::
:::

:::exercise [easy] Fix it until the tests pass
`count_digits(n)` should return how many digits the whole number `n` has. It works for
`count_digits(12345)`, but two of the tests fail. Run them, read the messages, and fix the
function.

```python starter
def count_digits(n):
    """Return the number of decimal digits in the whole number n."""
    count = 0
    while n > 0:
        n = n // 10
        count = count + 1
    return count
```
```python tests
assert count_digits(12345) == 5, "typical"
assert count_digits(7) == 1, "one digit"
assert count_digits(10) == 2, "boundary: smallest two-digit number"
assert count_digits(0) == 1, "0 is written with one digit"
assert count_digits(-42) == 2, "the minus sign is not a digit"
```

:::hint
For 0 the loop never runs. For a negative number the loop never runs either. Handle 0 as a
special case, and work with `abs(n)`, the size of the number without its sign.
:::

:::solution
```python
def count_digits(n):
    """Return the number of decimal digits in the whole number n."""
    if n == 0:
        return 1
    n = abs(n)
    count = 0
    while n > 0:
        n = n // 10
        count = count + 1
    return count
```
Both bugs live at the edges of the input: 0 and negatives. The "typical" test passed all
along, which is exactly why boundary tests matter.
:::
:::

:::exercise [medium] Clamp, test-first
Write `clamp(x, low, high)` that returns `x` limited to the range from `low` to `high`:
`low` if `x` is below it, `high` if `x` is above it, and `x` itself otherwise. Before writing
the body, add at least five of your own `assert` lines to `test_clamp` (below, above, inside,
exactly at each end), then make them pass.

```python starter
def clamp(x, low, high):
    """Return x limited to the closed interval [low, high]."""
    pass

def test_clamp():
    # write your asserts here first
    pass

test_clamp()
```
```python tests
assert clamp(5, 0, 10) == 5, "inside the range"
assert clamp(-3, 0, 10) == 0, "below the range"
assert clamp(42, 0, 10) == 10, "above the range"
assert clamp(0, 0, 10) == 0, "exactly at low"
assert clamp(10, 0, 10) == 10, "exactly at high"
assert clamp(2.5, 1.5, 2.0) == 2.0, "works for decimals"
test_clamp()
```

:::solution
```python
def clamp(x, low, high):
    """Return x limited to the closed interval [low, high]."""
    if x < low:
        return low
    if x > high:
        return high
    return x

def test_clamp():
    assert clamp(5, 0, 10) == 5, "inside"
    assert clamp(-3, 0, 10) == 0, "below"
    assert clamp(42, 0, 10) == 10, "above"
    assert clamp(0, 0, 10) == 0, "at low"
    assert clamp(10, 0, 10) == 10, "at high"

test_clamp()
```
The five tests cover each branch (below, above, inside) and both boundaries. Writing them
first made the meaning of "limited to" precise before any code existed. (Python can also
write this as `max(low, min(x, high))`; your tests would confirm the two versions agree.)
:::
:::

:::exercise [medium] Close enough
Write `approx_equal(a, b, tolerance)` that returns `True` when `a` and `b` differ by at most
`tolerance` (in either direction), and `False` otherwise.

```python starter
def approx_equal(a, b, tolerance):
    pass
```
```python tests
assert approx_equal(0.1 + 0.2, 0.3, 1e-9) is True, "the classic float case"
assert approx_equal(1.0, 1.1, 0.01) is False
assert approx_equal(5, 3, 2) is True, "a difference exactly equal to the tolerance counts"
assert approx_equal(3, 5, 2) is True, "order of a and b doesn't matter"
assert approx_equal(-1, 1, 1.5) is False
```

:::solution
```python
def approx_equal(a, b, tolerance):
    """Return True if a and b differ by at most tolerance."""
    return abs(a - b) <= tolerance
```
`abs(a - b)` is the distance between the two numbers whichever is bigger, so the order of
the arguments doesn't matter. Using `<=` makes "exactly at the tolerance" count as equal, as
the boundary test requires.
:::
:::

:::exercise [medium] Password rules
Write `is_strong_password(pw)` that returns `True` only if the password has **at least 8
characters**, contains **at least one digit**, and contains **at least one capital letter**
(A to Z). Then write `test_is_strong_password()` with tests that each break exactly one rule.

```python starter
def is_strong_password(pw):
    pass

def test_is_strong_password():
    pass

test_is_strong_password()
```
```python tests
assert is_strong_password("Secret123") is True
assert is_strong_password("Abcdefg1") is True, "exactly 8 characters is enough"
assert is_strong_password("Abcdef1") is False, "7 characters is too short"
assert is_strong_password("secret123") is False, "no capital letter"
assert is_strong_password("SecretWord") is False, "no digit"
assert is_strong_password("") is False
test_is_strong_password()
```

:::hint
Use two Boolean "found" flags, `has_digit` and `has_upper`, both starting `False`, and one
loop over the characters. `ch.isdigit()` and `ch.isupper()` are handy string methods.
:::

:::solution
```python
def is_strong_password(pw):
    """Return True if pw has 8+ characters, a digit and a capital letter."""
    if len(pw) < 8:
        return False
    has_digit = False
    has_upper = False
    for ch in pw:
        if ch.isdigit():
            has_digit = True
        if ch.isupper():
            has_upper = True
    return has_digit and has_upper

def test_is_strong_password():
    assert is_strong_password("Secret123") is True, "meets every rule"
    assert is_strong_password("Abcdefg1") is True, "exactly 8"
    assert is_strong_password("Abcdef1") is False, "too short"
    assert is_strong_password("secret123") is False, "no capital"
    assert is_strong_password("SecretWord") is False, "no digit"

test_is_strong_password()
```
Tests that each break exactly one rule tell you precisely which rule's code is wrong when one
fails. The length test at the boundary (7 versus 8) catches a `<=` written instead of `<`.
:::
:::

:::exercise [hard] Tests that catch bugs
A test suite is only as good as the bugs it can catch. Write `check_is_even(f)`: it receives
a function `f` that claims to test evenness, and uses `assert` to check `f` thoroughly.
(Functions are values in Python, so you can pass one as an argument and call it as `f(4)`.)
The tests will run your checker on one correct version, which must pass, and on four buggy
versions, each of which your checker must **reject** by raising `AssertionError`.

```python starter
def check_is_even(f):
    """Raise AssertionError if f is not a correct evenness test."""
    pass
```
```python tests
def correct(n):
    return n % 2 == 0
def inverted(n):
    return n % 2 == 1
def wrong_at_zero(n):
    return n > 0 and n % 2 == 0
def wrong_for_negatives(n):
    return n >= 0 and n % 2 == 0
def only_small(n):
    return n == 0 or n == 2 or n == 4 or n == -2

check_is_even(correct)   # must not raise
for bug in (inverted, wrong_at_zero, wrong_for_negatives, only_small):
    caught = False
    try:
        check_is_even(bug)
    except AssertionError:
        caught = True
    assert caught, "your checker did not catch the buggy version: " + bug.__name__
```

:::hint
Think about what each kind of bug could be: wrong in general, wrong at a boundary (0), wrong
for negative numbers, or only right for a few memorised values. Include a test case that
would expose each one: typical even and odd, zero, a negative even and a negative odd, and a
larger number.
:::

:::solution
```python
def check_is_even(f):
    """Raise AssertionError if f is not a correct evenness test."""
    assert f(4) is True, "typical even"
    assert f(7) is False, "typical odd"
    assert f(0) is True, "zero is even"
    assert f(-6) is True, "negative even"
    assert f(-3) is False, "negative odd"
    assert f(1000) is True, "a larger even number"
```
Each assertion targets a different way of being wrong: `inverted` fails at `f(4)`,
`wrong_at_zero` at `f(0)`, `wrong_for_negatives` at `f(-6)`, and `only_small` (which has
memorised a few answers) at `f(-6)` and `f(1000)`. This way of judging tests, by deliberately
planting bugs and checking the tests catch them, is a real technique called **mutation
testing**.
:::
:::

:::exercise [hard] Day of the year
Write two documented, tested functions:

* `days_in_month(month, year)`: the number of days in month 1 to 12 of `year`, taking leap
  years into account;
* `day_of_year(day, month, year)`: which day of the year a date is (1 January is day 1,
  31 December is day 365 or 366). It must use `days_in_month`.

You may include `is_leap_year` from the worked example.

```python starter
def is_leap_year(year):
    """Return True if year is a leap year in the Gregorian calendar."""
    if year % 400 == 0:
        return True
    if year % 100 == 0:
        return False
    return year % 4 == 0

def days_in_month(month, year):
    pass

def day_of_year(day, month, year):
    pass
```
```python tests
assert days_in_month(1, 2023) == 31
assert days_in_month(4, 2023) == 30
assert days_in_month(2, 2023) == 28
assert days_in_month(2, 2024) == 29, "leap year February"
assert days_in_month(2, 1900) == 28, "1900 was not a leap year"
assert days_in_month(12, 2023) == 31
assert day_of_year(1, 1, 2023) == 1
assert day_of_year(1, 2, 2023) == 32
assert day_of_year(1, 3, 2023) == 60
assert day_of_year(1, 3, 2024) == 61, "leap day pushes March back by one"
assert day_of_year(31, 12, 2023) == 365
assert day_of_year(31, 12, 2024) == 366
```

:::hint
For `days_in_month`: February depends on the year; April, June, September and November have
30; the rest have 31. For `day_of_year`: add up `days_in_month(m, year)` for every month `m`
**before** the given month, then add `day`.
:::

:::solution
```python
def is_leap_year(year):
    """Return True if year is a leap year in the Gregorian calendar."""
    if year % 400 == 0:
        return True
    if year % 100 == 0:
        return False
    return year % 4 == 0

def days_in_month(month, year):
    """Return the number of days in a month.

    Args:
        month: 1 (January) to 12 (December).
        year: the year, needed for February in leap years.
    """
    if month == 2:
        if is_leap_year(year):
            return 29
        return 28
    if month == 4 or month == 6 or month == 9 or month == 11:
        return 30
    return 31

def day_of_year(day, month, year):
    """Return the position of a date in its year, 1 January being day 1."""
    total = 0
    for m in range(1, month):
        total = total + days_in_month(m, year)
    return total + day
```
`range(1, month)` covers the months **before** the given one, so for January it is empty and
the answer is just `day`. The boundary tests (1 January, 1 March either side of a leap year,
31 December) are precisely the places where an off-by-one error in that `range` would show.
:::
:::

:::summary
- A **docstring** is a string that is the first statement of a function. It documents *what* the function does, its parameters and its return value. Read it with `help(f)` or `f.__doc__`.
- `assert condition, "message"` does nothing if the condition is true, and raises `AssertionError` with the message if it is false.
- A **test case** pairs an input with its expected output; group them in a `test_...` function and run it after every change.
- Choose tests for variety: **typical**, **boundary** (where most bugs are), **edge** cases, and one for every branch.
- **Test-first**: write the tests before the code. They pin down the problem and tell you when you're done.
- Never compare floats with `==` in tests; use `math.isclose` or `abs(a - b) < tolerance`.
- Tests show the presence of bugs, not their absence. Don't use `assert` to validate user input.
:::
