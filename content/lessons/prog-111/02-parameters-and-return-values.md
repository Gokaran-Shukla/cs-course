---
title: "Parameters and return values"
minutes: 50
objectives:
  - "Distinguish parameters from arguments and explain how arguments are matched to parameters"
  - "Use `return` to hand a value back, and explain why `return` ends a function"
  - "Explain the difference between returning a value and printing it, and choose the right one"
  - "Recognise `None` as the result of a function with no `return`, and use it deliberately"
  - "Return several values at once as a tuple and unpack them"
---

Here is a function a student wrote to work out the area of a rectangle. It looks fine, and
when they call `area(3, 4)` it prints `12`. Then they try to add the areas of two rooms:

```python run expect-error
def area(width, height):
    print(width * height)

total = area(3, 4) + area(5, 2)
```

Python prints `12`, then `10`, and then crashes with
`TypeError: unsupported operand type(s) for +: 'NoneType' and 'NoneType'`. The function
clearly *knows* the area. So why can't the program add the two areas together, and what on
earth is a `NoneType`? By the end of this lesson you will be able to answer that in one
sentence, and you will never make this mistake again.

## Parameters and arguments

Two words get mixed up all the time, so let's pin them down.

* A **parameter** is a variable name written in the function's **header**. It is a
  placeholder: "whoever calls me will give me a value, and inside my body I'll call it
  `width`."
* An **argument** is the actual value written in the **call**. It fills the placeholder.

```text
         parameters
          v      v
def area(width, height):        <- definition: names the slots
    return width * height

area(3, 4)                      <- call: fills the slots
     ^  ^
     arguments
```

When the call `area(3, 4)` runs, Python does something very simple before the body starts:
it **assigns** each argument to its parameter, as if you had written

```text
width = 3
height = 4
```

at the top of the body. Then the body runs. The next call starts fresh with new values.
Arguments are matched to parameters **by position**: first to first, second to second.
They are therefore called **positional arguments**. (Lesson 5 shows how to match them by
name instead.)

```python run
def describe(name, age):
    print(name, "is", age, "years old")

describe("Mina", 12)
describe(12, "Mina")     # positions swapped: legal, but nonsense
```

The second call shows that Python matches by position, not by meaning. It cannot know that
`12` was meant to be an age.

### Arguments can be any expression

An argument does not have to be a literal value like `3`. It can be a variable, a
calculation, or even another function call. Python **evaluates** each argument first, and
passes the resulting value:

```python run
def area(width, height):
    return width * height

w = 5
print(area(w, 2))           # w is evaluated to 5
print(area(w + 1, w * 2))   # 6 and 10 are passed
print(area(area(2, 3), 2))  # the inner call gives 6, then area(6, 2)
```

Notice something important in the first call: the caller's variable is called `w`, but
inside the function the value is called `width`. **The names don't have to match.** The
function only receives the value; it never sees the caller's variable name. This is what
lets one function be called from anywhere, with any variables.

### The wrong number of arguments

Every positional parameter must receive exactly one argument. Too few or too many is a
`TypeError`, and the message tells you exactly what went wrong:

```python run expect-error
def area(width, height):
    return width * height

area(3)
```

```text
TypeError: area() missing 1 required positional argument: 'height'
```

Calling `area(3, 4, 5)` gives `area() takes 2 positional arguments but 3 were given`.

## The `return` statement

The **`return`** statement does two things at once:

1. it sets the **return value**: the value the call expression will be replaced by;
2. it **ends** the function immediately, sending the flow of execution back to the caller.

```python run
def absolute(x):
    if x < 0:
        return -x
    return x

print(absolute(-7))
print(absolute(3))
print(absolute(-2) + absolute(5))
```

Trace `absolute(-7)`: `x` is `-7`; the condition `x < 0` is true; `return -x` sends back
`7` and the function stops there. The second `return` is never reached. For `absolute(3)`,
the condition is false, so the flow skips to `return x`, which sends back `3`.

Because `return` ends the function, any code after it in the same block can never run.
Such code is called **unreachable**:

```python run
def f():
    return 1
    print("This line is never printed")

print(f())
```

### Returning early from a loop

`return` ends the *whole function*, even from deep inside a loop. This makes "search"
functions very clean: as soon as you find the answer, return it.

```python run
def first_multiple_of_7(start):
    n = start
    while True:
        if n % 7 == 0:
            return n          # leaves the loop AND the function
        n = n + 1

print(first_multiple_of_7(30))
print(first_multiple_of_7(49))
```

`while True` would loop forever on its own, but the `return` inside is a guaranteed exit.

## Return versus print: the big one

This is the single most common confusion for people learning functions, so let's go slowly.

* **`print`** sends text to the **screen**, for a **human** to read. The program itself
  gets nothing back that it can use.
* **`return`** sends a value back to the **code that called the function**, for the
  **program** to use: store it, compare it, add it, pass it to another function.

Here are two versions of the same function, side by side:

```python run
def double_print(x):
    print(x * 2)

def double_return(x):
    return x * 2

a = double_print(5)     # prints 10 on the screen...
b = double_return(5)    # prints nothing...

print("a is", a)        # ...but a holds None
print("b is", b)        # ...and b holds 10
```

Both functions "show 10" in some sense, but only `double_return` gives the program a value.
`double_print` displays 10 and then hands back nothing at all, which Python represents
with the special value `None` (more on that below). That is exactly what went wrong in the
opening example: `area(3, 4) + area(5, 2)` became `None + None`.

An analogy may help. You ask a colleague to add up some invoices. **Printing** is like them
shouting the total across the office: you heard it, but you have nothing written down to
put in your spreadsheet. **Returning** is like them handing you a note with the total on
it: now you can put it in a cell, add it to other totals, or read it aloud yourself.

| | `print(value)` | `return value` |
|---|---|---|
| Who receives it? | a human, on the screen | the calling code |
| Can the program use it afterwards? | no | yes |
| Does the function stop? | no, it carries on | yes, immediately |
| What does the call evaluate to? | (unrelated: print is a separate action) | the returned value |
| Typical use | showing final results, debugging | computing answers |

### Why it looks the same at first

If you ever use Python's interactive mode (the `>>>` prompt), returned values are
displayed automatically:

```text
>>> double_return(5)
10
>>> double_print(5)
10
```

They *look* identical, which is why so many people get confused. The interactive prompt is
being helpful: after each expression it shows you its value. In a program, nobody does that
for you. If you want to see a returned value, *you* must print it: `print(double_return(5))`.

### The rule of thumb

> **Compute with `return`; print at the edges.**

Most functions should calculate and **return**. Printing should happen in only a few
places, usually the top level of the program (or a `main` function), where results are
finally shown to the user. Functions that return are reusable (you can use them inside
other calculations), testable (you can check their result with code, as you'll do in
lesson 4) and flexible (the caller decides whether to print, save or combine the result).

A function that only prints is a dead end: its result reaches the screen and nothing else.

:::note What if a function does both?
It's fine for a function whose *job* is to display something, such as `print_table` or
`print_receipt`, to print. Just ask yourself, "would any other code ever want to *use* this
result?" If the answer is yes, return it, and let a separate function or the caller do the
printing.
:::

## `None`: the value of nothing

Every function call evaluates to *some* value. If a function ends without reaching a
`return` statement, or uses a bare `return` with no value, it returns the special value
**`None`**. `None` is Python's way of saying "no value here". Its type is called
`NoneType`, and it is the only value of that type.

```python run
def no_return():
    x = 1 + 1           # works something out, then just ends

def bare_return():
    return

print(no_return())
print(bare_return())
print(type(None))
print(print("hi"))      # print itself returns None!
```

The last line is a nice puzzle. The inner `print("hi")` runs first and displays `hi`. Its
return value is `None`. The outer `print` then displays that `None`.

### Using `None` deliberately

`None` is not only a symptom of bugs. It is a good way to say "there is no answer". For
example, a search that finds nothing can return `None`:

```python run
def find_first_digit(text):
    for ch in text:
        if ch in "0123456789":
            return ch
    return None          # searched everything, found nothing

print(find_first_digit("room 42b"))
print(find_first_digit("no digits here"))

result = find_first_digit("hello")
if result is None:
    print("No digit found")
```

To test for `None`, write `x is None` (or `x is not None`). The keyword `is` checks whether
two names refer to the very same object; since there is only one `None`, this is the
standard, recommended test.

## Returning several values

Sometimes a calculation naturally produces more than one answer. Dividing 17 by 5 gives a
quotient (3) *and* a remainder (2). A function can return both, separated by a comma:

```python run
def divide(a, b):
    quotient = a // b
    remainder = a % b
    return quotient, remainder

q, r = divide(17, 5)
print("quotient:", q, "remainder:", r)

both = divide(17, 5)
print(both)
```

What really happens is that `return quotient, remainder` packs the two values into a single
**tuple**: an ordered, fixed group of values, written with parentheses, like `(3, 2)`.
(You'll study tuples properly in the next module.) The line `q, r = divide(17, 5)` then
**unpacks** the tuple: its first item goes into `q` and its second into `r`. The number of
names on the left must match the number of values, or you get a `ValueError`.

Python even has a built-in function that does exactly this: `divmod(17, 5)` returns
`(3, 2)`.

:::example Hours, minutes and seconds
**Problem.** A race timer records a time in seconds, such as 4,000. Write
`to_hms(total_seconds)` that returns the time as hours, minutes and seconds, and use it to
print `1 h 6 min 40 s`.

**Plan.** There are 3,600 seconds in an hour and 60 in a minute. Integer division `//`
counts whole units; `%` gives what's left over.

**Solution.**

1. Hours: `total_seconds // 3600`. For 4,000 this is 1.
2. Seconds left after removing the hours: `total_seconds % 3600`, which is 400.
3. Minutes: `400 // 60`, which is 6. Seconds: `400 % 60`, which is 40.
4. Return all three as a tuple; let the caller do the printing.

```python run
def to_hms(total_seconds):
    hours = total_seconds // 3600
    rest = total_seconds % 3600
    minutes = rest // 60
    seconds = rest % 60
    return hours, minutes, seconds

h, m, s = to_hms(4000)
print(h, "h", m, "min", s, "s")
print(to_hms(59))
print(to_hms(3600))
```

**Check.** Convert back: $1 \times 3600 + 6 \times 60 + 40 = 3600 + 360 + 40 = 4000$. ✓.
Edge cases: 59 seconds gives `(0, 0, 59)` and exactly one hour gives `(1, 0, 0)`.

**Why return rather than print?** Because now the caller can format the time however it
likes: `1:06:40`, `1 h 6 min 40 s`, or in a table. And a different function could add two
times together using the numbers. Printing inside `to_hms` would lock in one format.
:::

## Composing functions

Because a call that returns a value can be used anywhere a value can, you can feed one
function's result straight into another. This is called **composition**, and it's how
small functions become powerful ones.

```python run
import math

def square(x):
    return x * x

def hypotenuse(a, b):
    return math.sqrt(square(a) + square(b))

def perimeter_of_right_triangle(a, b):
    return a + b + hypotenuse(a, b)

print(hypotenuse(3, 4))
print(perimeter_of_right_triangle(3, 4))
```

`import math` gives you Python's maths module; `math.sqrt` is its square root function.
Each function here is tiny and obviously correct, and the composition is correct because
its pieces are. None of this would be possible if `square` printed instead of returning.

:::aside Pure functions and side effects
A function whose only effect is to compute and return a value, and which always returns
the same result for the same arguments, is called a **pure function**. `square` and
`hypotenuse` are pure. Anything else a function does that the outside world can notice,
such as printing, reading input or changing a global variable, is called a **side
effect**. Side effects are necessary (a program that never prints is useless!), but pure
functions are far easier to test and reason about. A good design pushes side effects to
the edges and keeps the core pure. You'll meet this idea again, in its strongest form, in
the functional programming module.
:::

:::example Finding a bug: return inside the loop
**Problem.** A student wrote this prime test. It says 9 is prime. Find and fix the bug.

```text
def is_prime(n):
    if n < 2:
        return False
    for d in range(2, n):
        if n % d == 0:
            return False
        else:
            return True
```

**Plan.** Trace the call `is_prime(9)` line by line and watch where it returns.

**Solution.**

1. `n = 9`. The test `9 < 2` is false, so we continue.
2. The loop starts with `d = 2`. `9 % 2` is `1`, not 0, so we go to the `else`.
3. The `else` runs `return True`. The function **ends**, on the very first divisor tried.
   The loop never gets to `d = 3`, which would have shown that 9 is not prime.

The mistake is deciding "prime" too early. We can only say `True` once **every** divisor
has failed, that is, **after** the loop finishes. Move `return True` out of the loop:

```python run
def is_prime(n):
    if n < 2:
        return False
    for d in range(2, n):
        if n % d == 0:
            return False
    return True

print(is_prime(9), is_prime(7), is_prime(2), is_prime(1))
```

**Check.** `is_prime(9)` now tries `d = 2` (no), `d = 3` (yes, return `False`). For 7 all of
2 to 6 fail, the loop ends, and we return `True`. Output: `False True True False`. ✓

**Lesson.** In a search, `return` the "found it" answer inside the loop, but the "never
found it" answer only after the loop.
:::

:::warning Common mistakes
1. **Printing instead of returning.** The function shows the right answer, but its caller
   receives `None`. Symptom: `TypeError ... 'NoneType'` or `None` appearing in output. Fix:
   replace `print(result)` with `return result`, and print at the call site if needed.
2. **Forgetting `return` altogether.** The function computes a value into a variable and
   then just ends. Same symptom: `None`.
3. **Returning too early inside a loop**, as in the `is_prime` example above. The
   "not found" `return` belongs after the loop, not in an `else` inside it.
4. **Unreachable code after `return`.** Lines below a `return` in the same block never run.
   If a "missing" print never appears, check whether a `return` comes before it.
5. **Overwriting parameters with `input()`.** Writing `x = int(input())` as the first line of
   `def square(x):` throws away the argument the caller passed. Parameters already *have*
   their values when the body starts.
6. **Mismatched unpacking.** `a, b = to_hms(4000)` fails with
   `ValueError: too many values to unpack` because `to_hms` returns three values.
:::

:::quiz Quick check
- q: "In `def power(base, exp):` and the call `power(2, 10)`, which are the arguments?"
  options: ["`base` and `exp`", "`2` and `10`", "`power`", "`base = 2` and `exp = 10`"]
  answer: B
  solution: |
    1. Parameters are the names in the definition's header: `base`, `exp` (option A).
    2. Arguments are the values in the call: **`2` and `10`**.
    3. `power` is the function's name (C). D describes the assignment Python performs when the call starts, which joins the two, but the arguments themselves are just the values.
- q: "What does this program print?"
  code: |
    def f(x):
        print(x + 1)

    y = f(4)
    print(y)
  options: ["`5` then `5`", "`5` then `None`", "`None` then `5`", "Only `5`"]
  answer: B
  solution: |
    1. `f(4)` runs the body with `x = 4` and prints `5`.
    2. `f` has no `return`, so the call returns `None`, and `y = None`.
    3. `print(y)` prints `None`. Output: **5, then None**.
    4. A assumes `print` also returns the value; it doesn't. D forgets the second print, which still runs and prints None.
- q: "Which of these functions return `None` when called as `g(5)`? Select all that apply."
  type: multi
  options: ["`def g(n): n * 2`", "`def g(n): return n * 2`", "`def g(n): print(n * 2)`", "`def g(n): return`"]
  answer: [A, C, D]
  solution: |
    1. A computes `n * 2` and throws it away: no `return`, so `None`.
    2. B returns `10`.
    3. C prints `10` but returns nothing: `None`.
    4. D has a bare `return` with no value, which returns `None`.
    5. So the answer is **A, C and D**.
- q: "What is printed?"
  code: |
    def check(n):
        for k in range(n):
            if k == 2:
                return k * 10
        return -1

    print(check(5), check(2))
  options: ["`20 -1`", "`20 20`", "`-1 -1`", "`20 2`"]
  answer: A
  solution: |
    1. `check(5)`: the loop runs k = 0, 1, 2. At k = 2 it returns `20` immediately.
    2. `check(2)`: `range(2)` gives only 0 and 1, so `k == 2` never happens; the loop ends and the function returns `-1`.
    3. Output: **20 -1**.
- q: "After `q, r = divmod(23, 4)`, what are `q` and `r`?"
  options: ["`q = 5`, `r = 3`", "`q = 5.75`, `r = 0`", "`q = 3`, `r = 5`", "`q = (5, 3)`, `r` is unset"]
  answer: A
  solution: |
    1. `divmod(23, 4)` returns the tuple `(23 // 4, 23 % 4)`.
    2. `23 // 4 = 5` because 4 fits into 23 five whole times (20).
    3. `23 % 4 = 3`, the remainder 23 − 20.
    4. Unpacking puts 5 in `q` and 3 in `r`: **A**. C swaps them; B is ordinary division; D would need a single name on the left.
:::

## Exercises

:::exercise [easy] Rectangle area, done right
Fix the opening example: write `area(width, height)` so that it **returns** the area, and
`total_area(w1, h1, w2, h2)` that returns the sum of two rectangles' areas by calling `area`.

```python starter
def area(width, height):
    print(width * height)

def total_area(w1, h1, w2, h2):
    pass
```
```python tests
assert area(3, 4) == 12, "area(3, 4) should return 12 (are you printing instead of returning?)"
assert area(0, 9) == 0
assert total_area(3, 4, 5, 2) == 22
assert total_area(1, 1, 1, 1) == 2
```

:::solution
```python
def area(width, height):
    return width * height

def total_area(w1, h1, w2, h2):
    return area(w1, h1) + area(w2, h2)
```
With `return`, `area(3, 4)` *is* `12`, so `area(3, 4) + area(5, 2)` is `12 + 10 = 22`. With
`print`, both calls would be `None` and the addition would crash.
:::
:::

:::exercise [easy] Bigger of two
Write `bigger(a, b)` that returns the larger of two numbers (either one if they are equal).
Don't use the built-in `max`.

```python starter
def bigger(a, b):
    pass
```
```python tests
assert bigger(3, 8) == 8
assert bigger(8, 3) == 8
assert bigger(-1, -5) == -1
assert bigger(4, 4) == 4
assert bigger(2.5, 2) == 2.5
```

:::solution
```python
def bigger(a, b):
    if a >= b:
        return a
    return b
```
If `a` is at least as big as `b`, we return it and the function ends. Otherwise the flow
reaches the second `return`. No `else` is needed, because the first `return` already left
the function.
:::
:::

:::exercise [easy] Average of three
Write `average3(a, b, c)` that returns the mean of three numbers.

```python starter
def average3(a, b, c):
    pass
```
```python tests
assert average3(1, 2, 3) == 2
assert average3(10, 20, 60) == 30
assert average3(1, 2, 2) == 5 / 3
assert average3(-3, 0, 3) == 0
```

:::solution
```python
def average3(a, b, c):
    return (a + b + c) / 3
```
The parentheses matter: `a + b + c / 3` would divide only `c` by 3, because division binds
more tightly than addition.
:::
:::

:::exercise [medium] Letter grade
Write `grade(score)` that returns a letter for a score from 0 to 100: `"A"` for 90 and
above, `"B"` for 80 to 89, `"C"` for 70 to 79, `"D"` for 60 to 69 and `"F"` below 60. Use a
chain of early `return`s.

```python starter
def grade(score):
    pass
```
```python tests
assert grade(95) == "A"
assert grade(90) == "A", "90 is the lowest A"
assert grade(89) == "B"
assert grade(80) == "B"
assert grade(75) == "C"
assert grade(60) == "D"
assert grade(59) == "F"
assert grade(0) == "F"
```

:::hint
Check the highest band first. If `score >= 90` return `"A"`. If you get past that line, you
already know the score is below 90, so the next test only needs to be `score >= 80`.
:::

:::solution
```python
def grade(score):
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"
```
Each `return` ends the function, so later tests only run when all earlier ones were false.
That's why `score >= 80` is enough for a B: anything 90 or over has already returned. The
boundaries 90, 80 and 60 are tested explicitly, because off-by-one mistakes at the edges are
the most common bug in code like this.
:::
:::

:::exercise [medium] Find the position
Write `index_of(text, target)` that returns the position (0-based) of the first occurrence
of the single character `target` in `text`, or `None` if it does not occur. Don't use the
string methods `find` or `index`.

```python starter
def index_of(text, target):
    pass
```
```python tests
assert index_of("hello", "l") == 2
assert index_of("hello", "h") == 0
assert index_of("hello", "o") == 4
assert index_of("hello", "z") is None, "return None when not found"
assert index_of("", "a") is None
```

:::hint
Loop over positions with `for i in range(len(text)):` and compare `text[i]` with `target`.
Return as soon as you find it. Where does the "not found" `return` go?
:::

:::solution
```python
def index_of(text, target):
    for i in range(len(text)):
        if text[i] == target:
            return i
    return None
```
The "found" answer is returned inside the loop; the "not found" answer only after the loop
has checked every position. Returning `None` (rather than, say, `-1`) makes the caller's
check read naturally: `if index_of(s, "x") is None:`. Note that `0` is a valid answer, so a
caller must test `is None`, not `if not result`, which would wrongly treat position 0 as
"not found".
:::
:::

:::exercise [medium] Minimum and maximum together
Write `min_max(a, b, c)` that returns a tuple `(smallest, largest)` of three numbers, without
using the built-ins `min` or `max`.

```python starter
def min_max(a, b, c):
    pass
```
```python tests
assert min_max(3, 1, 2) == (1, 3)
assert min_max(5, 5, 5) == (5, 5)
assert min_max(-1, 10, 4) == (-1, 10)
lo, hi = min_max(7, 2, 9)
assert lo == 2 and hi == 9, "should unpack into two values"
```

:::solution
```python
def min_max(a, b, c):
    smallest = a
    if b < smallest:
        smallest = b
    if c < smallest:
        smallest = c
    largest = a
    if b > largest:
        largest = b
    if c > largest:
        largest = c
    return smallest, largest
```
We use the "best so far" pattern twice: start with `a`, and replace it whenever a better
candidate appears. `return smallest, largest` packs both into a tuple, which the caller can
unpack with `lo, hi = min_max(...)`.
:::
:::

:::exercise [hard] Collatz steps
Take any positive whole number $n$. If it is even, halve it; if it is odd, replace it with
$3n + 1$. Repeat until you reach 1. The famous **Collatz conjecture** says you always reach
1, but nobody has ever proved it. Write `collatz_steps(n)` that returns how many steps it
takes to reach 1, and `longest_collatz(limit)` that returns a tuple `(start, steps)` for the
starting value from 1 to `limit` inclusive that takes the most steps (the smallest such start
if there is a tie).

```python starter
def collatz_steps(n):
    pass

def longest_collatz(limit):
    pass
```
```python tests
assert collatz_steps(1) == 0, "1 needs no steps"
assert collatz_steps(2) == 1
assert collatz_steps(6) == 8, "6 3 10 5 16 8 4 2 1"
assert collatz_steps(27) == 111
assert longest_collatz(10) == (9, 19)
assert longest_collatz(1) == (1, 0)
assert longest_collatz(100) == (97, 118)
```

:::hint
`collatz_steps` is a `while n != 1:` loop with a step counter. `longest_collatz` calls it for
every start and keeps the "best so far" start and step count. Use `>` (not `>=`) when
comparing, so that ties keep the smaller start.
:::

:::solution
```python
def collatz_steps(n):
    steps = 0
    while n != 1:
        if n % 2 == 0:
            n = n // 2
        else:
            n = 3 * n + 1
        steps = steps + 1
    return steps

def longest_collatz(limit):
    best_start = 1
    best_steps = collatz_steps(1)
    for start in range(2, limit + 1):
        s = collatz_steps(start)
        if s > best_steps:
            best_start = start
            best_steps = s
    return best_start, best_steps
```
`collatz_steps` changes its parameter `n`, which is fine: it is the function's own variable
and the caller's value is unaffected. `longest_collatz` composes it with the "best so far"
pattern and returns two values as a tuple. We use `n // 2` rather than `n / 2` so that `n`
stays a whole number.
:::
:::

:::exercise [hard] Solving quadratics
Write `solve_quadratic(a, b, c)` that returns the real solutions of $ax^2 + bx + c = 0$
(with $a \neq 0$), using the formula $x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$:

* if the **discriminant** $b^2 - 4ac$ is negative, return `None` (no real solutions);
* otherwise return a tuple `(x1, x2)` with `x1 <= x2` (when there is one repeated root, both
  are the same).

```python starter
import math

def solve_quadratic(a, b, c):
    pass
```
```python tests
assert solve_quadratic(1, -3, 2) == (1.0, 2.0), "x^2 - 3x + 2 = (x-1)(x-2)"
assert solve_quadratic(1, 2, 1) == (-1.0, -1.0), "one repeated root"
assert solve_quadratic(1, 0, 1) is None, "x^2 + 1 has no real roots"
assert solve_quadratic(-1, 0, 4) == (-2.0, 2.0), "smaller root first, even when a < 0"
assert solve_quadratic(2, 0, -8) == (-2.0, 2.0)
```

:::hint
Compute the discriminant first and return `None` early if it is negative. With a negative
`a`, the `+` root can be the *smaller* one, so compare the two roots before returning.
:::

:::solution
```python
import math

def solve_quadratic(a, b, c):
    disc = b * b - 4 * a * c
    if disc < 0:
        return None
    root = math.sqrt(disc)
    x1 = (-b - root) / (2 * a)
    x2 = (-b + root) / (2 * a)
    if x1 > x2:
        x1, x2 = x2, x1
    return x1, x2
```
The early `return None` handles the "no answer" case and keeps the rest of the function
simple. `x1, x2 = x2, x1` swaps two variables in one line (it builds a tuple on the right
and unpacks it on the left). Note the parentheses in `(2 * a)`: without them,
`/ 2 * a` would divide by 2 and then *multiply* by `a`.
:::
:::

:::summary
- A **parameter** is a name in the function header; an **argument** is the value in the call. Positional arguments are assigned to parameters in order, and the names need not match the caller's variables.
- `return value` sets the call's value **and** ends the function at once. Code after it in the same block is unreachable.
- **Return vs print:** `print` shows text to a human; `return` gives a value to the program. Compute with `return`, print at the edges.
- A function with no `return`, or a bare `return`, returns **`None`**. Test for it with `is None`. `None` is also a good deliberate "no answer" result.
- `return a, b` returns a **tuple**; unpack it with `x, y = f(...)`.
- Functions that return can be **composed**: `hypotenuse(a, b)` built from `square` and `math.sqrt`.
- In a search, return "found" inside the loop and "not found" after it.
:::
