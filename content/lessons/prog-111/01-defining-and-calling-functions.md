---
title: "Defining and calling functions"
minutes: 45
objectives:
  - "Explain why programmers package code into functions: abstraction, reuse and testing"
  - "Define a function with `def` and call it, with and without a parameter"
  - "Trace the flow of execution as a program jumps into a function and back"
  - "Build bigger functions out of smaller ones, defining each before it is called"
  - "Recognise and fix the most common errors when defining and calling functions"
---

In the last module you wrote a loop that decides whether a number is prime. Suppose your
program now needs that check in five different places: when the user types a number, when
you print a table, when you search for twin primes, and so on. Do you paste the same eight
lines five times? And when you discover a bug in them (say, the loop forgot that 1 is not
prime), do you fix it five times and hope you found every copy? Every working programmer
has met this problem, and they all solve it the same way: they give the eight lines a
**name**, write them once, and use the name everywhere. That named, reusable piece of code
is a **function**, and it is the most important tool in this whole course.

## Why functions?

You have been using functions since your very first program. `print`, `len`, `input`,
`int` and `range` are all functions that someone else wrote. When you type
`len("hello")` you do not know, or care, how Python counts the characters. You only know
*what* `len` does: give it a string and it tells you the length.

A **function** is a named block of code that performs one job. You can run it whenever
you like by writing its name followed by parentheses. Functions give you three big
benefits:

| Benefit | What it means | Example |
|---|---|---|
| **Abstraction** | You can use a piece of code by knowing *what* it does, without thinking about *how* it does it. | You call `len(s)` without reading its source code. |
| **Reuse** | Write the code once, use it many times. Fix a bug once and every use is fixed. | One `is_prime` function, called from five places. |
| **Testing** | A small function with a clear job can be checked on its own, separately from the rest of the program. | Check `is_prime(2)`, `is_prime(9)`, `is_prime(1)` in three lines. |

**Abstraction** is the big idea here, and it is the idea behind all of computer science:
hiding details behind a simple name so that your brain can think at a higher level. A
program that says

```text
if is_prime(n):
    print_celebration()
```

is far easier to read than one where those two lines are buried inside thirty lines of
loops and conditions. Functions let you build a program out of pieces that each fit in
your head.

:::note A useful rule of thumb
If you find yourself copying and pasting code, or writing a comment like
`# now work out the tax`, that block of code probably wants to be a function. Programmers
call this the **DRY principle**: *Don't Repeat Yourself*.
:::

## Defining a function

To create your own function you write a **function definition**. Here is the smallest
useful one:

```python run
def say_hello():
    print("Hello!")
    print("Welcome to the course.")

say_hello()
```

Let's take the definition apart:

| Part | Name | Meaning |
|---|---|---|
| `def` | keyword | short for *define*: "I am about to create a function" |
| `say_hello` | the function's **name** | follows the same rules as variable names: letters, digits, underscores, no spaces, cannot start with a digit |
| `()` | parentheses | hold the function's parameters (none here; you'll add some soon) |
| `:` | colon | ends the **header** line, just like `if` and `for` |
| indented lines | the **body** | the instructions that run each time the function is used |

The first line, `def say_hello():`, is called the **header**. Everything indented under it
is the **body**. The body ends at the first line that is *not* indented, exactly as with
`if`, `while` and `for` blocks you met in the previous module. The standard indent is four
spaces.

Now the crucial point. **Defining a function does not run it.** The `def` statement only
*teaches* Python a new word. To actually run the body you must **call** the function by
writing its name followed by parentheses: `say_hello()`. Try deleting the last line of the
program above and pressing **Run**: nothing is printed at all, because the function was
defined but never called.

Once a function exists you can call it as often as you like:

```python run
def draw_line():
    print("-" * 30)

draw_line()
print("MONTHLY REPORT")
draw_line()
print("Sales went up by 12%")
draw_line()
```

If you later decide the lines should be made of `=` instead of `-`, or be 40 characters
wide, you change **one** line of code and all three lines in the output change. That is
reuse in action.

## The flow of execution

A program normally runs from top to bottom. Functions bend that rule. When Python reaches a
call, it **jumps** into the function's body, runs it from top to bottom, and then **jumps
back** to just after the call and carries on. This order in which lines actually run is
called the **flow of execution**.

```python run
def chorus():
    print("  la la la")
    print("  la la la")

print("Verse 1")
chorus()
print("Verse 2")
chorus()
print("The end")
```

Here is the flow as a diagram. The numbers show the order in which lines run:

```text
   def chorus():                    (A) Python reads the definition and remembers it.
       print("  la la la")    <--+       Nothing is printed yet.
       print("  la la la")    <--+--+
                                  |  |
   print("Verse 1")         (1)   |  |
   chorus()  ------------- (2) ---+  |   jump in, run both lines (3)(4), jump back
   print("Verse 2")         (5)      |
   chorus()  ------------- (6) ------+   jump in again (7)(8), jump back
   print("The end")         (9)
```

When you read code that has functions, don't read it like a novel from top to bottom.
Follow the flow: when you meet a call, put your finger on it, go and read the body, then
come back to your finger. This is exactly the **tracing** skill you practised in the
algorithms module, with one new move.

:::tip Tracing tools
Your eyes and a pencil are the best tracer. For bigger programs, *Python Tutor*
(an online visualiser by Philip Guo) draws every step of the flow of execution, including
jumps into functions. Search for it by name.
:::

## Giving a function information: a first parameter

`draw_line()` always draws exactly 30 dashes. Most useful functions need some information
to work with. You already know how this looks from the outside: `len("hello")` gives `len`
a string to measure. To write your own function that receives information, put a variable
name inside the parentheses of the header:

```python run
def greet(name):
    print("Hello,", name + "!")
    print("Nice to meet you.")

greet("Aisha")
greet("Ravi")
```

The variable `name` in the header is called a **parameter**. Each time you call `greet`,
the value inside the call's parentheses (here `"Aisha"`, then `"Ravi"`) is given to the
parameter before the body runs. That value is called an **argument**. So during the first
call `name` holds `"Aisha"`, and during the second it holds `"Ravi"`.

You can have several parameters, separated by commas:

```python run
def draw_line(length, symbol):
    print(symbol * length)

draw_line(10, "-")
draw_line(20, "=")
draw_line(5, "*")
```

The first argument goes to the first parameter, the second to the second. The next lesson
is all about parameters, so this is enough to get you started.

## Getting an answer back: a first look at `return`

`greet` and `draw_line` *do* something you can see: they print. But many functions are
more like `len`: they work something out and hand the answer **back** to whoever called
them, so that the caller can store it, print it, or use it in a calculation. A function
hands back a value with the **`return`** statement:

```python run
def square(x):
    return x * x

area = square(7)
print("The area is", area)
print(square(3) + square(4))
```

When Python runs `square(7)`, it jumps into the body with `x = 7`, works out `7 * 7`, and
`return` sends `49` back. The whole expression `square(7)` is then replaced by `49`, so the
line becomes `area = 49`. In the last line, `square(3) + square(4)` becomes `9 + 16`, which
is `25`.

The value a function hands back is called its **return value**. Notice that `square` itself
prints nothing. That is deliberate. A function that *returns* its answer is far more useful
than one that *prints* it, because the caller decides what to do with the answer. Lesson 2
explains this difference properly, because it confuses almost every beginner.

## Functions that use other functions

Once you have a function, you can use it inside another function. This is how real
programs are built: small, trusted pieces combined into bigger ones.

```python run
def square(x):
    return x * x

def sum_of_squares(a, b):
    return square(a) + square(b)

print(sum_of_squares(3, 4))
print(sum_of_squares(5, 12))
```

`sum_of_squares` doesn't need to know how squaring works; it just trusts `square`. That is
abstraction again, and it means that if you ever improved `square`, `sum_of_squares` would
benefit automatically.

### Define before you call

Python reads your program from top to bottom. A `def` statement creates the function at
the moment Python reaches it. So you must **define a function before the line that calls
it runs**. This program fails:

```python run expect-error
print(cube(3))

def cube(x):
    return x * x * x
```

```text
NameError: name 'cube' is not defined
```

On line 1, Python has not yet seen the `def`, so it has never heard of `cube`. Move the
call below the definition and it works.

There is one subtlety worth understanding. Inside a function *body*, you may mention a
function that is defined later in the file, as long as it exists by the time the body
actually **runs**:

```python run
def main():
    print(double(21))     # double is not defined yet when main is *defined*...

def double(x):
    return 2 * x

main()                    # ...but it is by the time main is *called*
```

This works because the body of `main` does not run when `main` is defined; it runs when
`main()` is called on the last line, and by then `double` exists. Many programmers organise
their files exactly like this: helper functions anywhere, and a single call to `main()` at
the very bottom.

:::example Refactoring repeated code into a function
**Problem.** A friend's program prints the 3, 7 and 9 times tables, each up to 5, by
repeating the same loop three times:

```text
for i in range(1, 6):
    print(3, "x", i, "=", 3 * i)
print()
for i in range(1, 6):
    print(7, "x", i, "=", 7 * i)
print()
for i in range(1, 6):
    print(9, "x", i, "=", 9 * i)
print()
```

Rewrite it with a function so that the loop appears only once.

**Plan.** The three blocks are identical except for one number. Whatever *changes* between
copies becomes a **parameter**; whatever stays the same becomes the **body**.

**Solution.**

1. Choose a name that says what the code does: `print_table`.
2. The changing number becomes the parameter `n`.
3. Copy one block into the body and replace the fixed number with `n` everywhere.
4. Call the function three times.

```python run
def print_table(n):
    for i in range(1, 6):
        print(n, "x", i, "=", n * i)
    print()

print_table(3)
print_table(7)
print_table(9)
```

**Check.** The output is the same 18 lines as before. The program went from 9 lines to 7,
but the real win is elsewhere: if you now want tables up to 10, you change `range(1, 6)` to
`range(1, 11)` in *one* place. Printing all tables from 2 to 12 is now just
`for n in range(2, 13): print_table(n)`.
:::

:::example A reusable prime test
**Problem.** Write a function `is_prime(n)` that returns `True` if `n` is a prime number
and `False` otherwise, then use it to print every prime below 30.

**Plan.** A **prime** is a whole number greater than 1 whose only divisors are 1 and
itself. So:

* numbers below 2 are not prime;
* otherwise, try every possible divisor `d` from 2 up to `n - 1`; if any divides `n` exactly
  (`n % d == 0`), then `n` is not prime;
* if no divisor is found, `n` is prime.

**Solution.**

1. Handle the small cases first: `if n < 2: return False`.
2. Loop over the candidate divisors. As soon as one divides `n`, we know the answer, so we
   `return False` immediately (`return` ends the function at once, even in the middle of a
   loop).
3. If the loop finishes without returning, no divisor exists: `return True`.

```python run
def is_prime(n):
    if n < 2:
        return False
    for d in range(2, n):
        if n % d == 0:
            return False
    return True

for k in range(30):
    if is_prime(k):
        print(k, end=" ")
print()
```

**Check.** The output is `2 3 5 7 11 13 17 19 23 29`. Spot-check a few by hand: 9 is
missing because `9 % 3 == 0`; 2 is present because `range(2, 2)` is empty, so the loop
never runs and we reach `return True`; 1 and 0 are missing because of the first `if`.

**Reflection.** Look how readable the last four lines are: *for each k, if k is prime,
print it*. The messy details live inside `is_prime`, out of sight. (You can make `is_prime`
much faster by only trying divisors up to $\sqrt{n}$; you'll do exactly that in this
module's project.)
:::

## Naming and designing good functions

A function's name is a promise about what it does, so choose it with care.

* Use **lower case with underscores** (called *snake_case*): `print_table`, `is_prime`,
  `celsius_to_fahrenheit`. This is the convention in Python's official style guide,
  *PEP 8*.
* Name functions that **do** something with a verb: `draw_line`, `send_email`, `print_table`.
* Name functions that **answer a yes/no question** with `is_`, `has_` or `can_`: `is_prime`,
  `has_digit`.
* Name functions that **compute a value** after the value: `square`, `area`, `average`.
* **One function, one job.** If you need the word "and" to describe a function
  ("reads the file *and* computes the total *and* prints a report"), it probably wants to
  be split into several functions.
* **Keep functions short.** Many programmers aim for bodies that fit on one screen. Short
  functions are easier to read, test and reuse.

:::warning Common mistakes
1. **Forgetting the parentheses when calling.** Writing `say_hello` instead of
   `say_hello()` does not call the function. In a program it silently does nothing; if you
   `print(say_hello)` you see something like `<function say_hello at 0x7f...>`, which is
   Python describing the function itself rather than running it.
2. **Forgetting the colon** at the end of the `def` line, or **forgetting to indent** the
   body. Both give a `SyntaxError` or `IndentationError` pointing at the header.
3. **Calling a function before its `def` has run.** This gives
   `NameError: name '...' is not defined`. Move the definition higher up.
4. **Defining but never calling.** The program runs without error and prints nothing.
   If a function "does nothing", check that something actually calls it.
5. **Wrong number of arguments.** `greet()` when `greet` needs a name gives
   `TypeError: greet() missing 1 required positional argument: 'name'`. Read the message:
   it tells you exactly which parameter is missing.
6. **Using the same name for a variable and a function.** After `square = 5`, the name
   `square` no longer refers to your function, and `square(3)` fails with
   `TypeError: 'int' object is not callable`.
:::

Here is the first mistake in action. Run it and compare the two lines of output:

```python run
def say_hello():
    print("Hello!")

print(say_hello)   # describes the function, does not run it
say_hello()        # runs it
```

And here is the wrong-number-of-arguments error, so you will recognise it:

```python run expect-error
def greet(name):
    print("Hello,", name)

greet()
```

:::quiz Quick check
- q: "How many lines does this program print?"
  code: |
    def tick():
        print("tick")
        print("tock")

    tick()
    tick()
    print("done")
  options: ["3", "4", "5", "7"]
  answer: C
  solution: |
    1. The `def` creates `tick` but prints nothing.
    2. The first `tick()` runs the body: `tick`, `tock` (2 lines).
    3. The second `tick()` prints `tick`, `tock` again (2 more, 4 in total).
    4. `print("done")` adds one more: **5** lines.
    5. 3 would be the count if only one call ran the body; 7 would double-count the definition as if it printed.
- q: "What does this program print?"
  code: |
    def show():
        print("inside")

    print("before")
    show
    print("after")
  options: ["`before`, `inside`, `after`", "`before`, `after`", "`inside`, `before`, `after`", "A `NameError`"]
  answer: B
  solution: |
    1. Line by line: the `def` defines `show` and prints nothing.
    2. `print("before")` prints `before`.
    3. `show` without parentheses only *mentions* the function; it does not call it, so nothing is printed.
    4. `print("after")` prints `after`. Output: **before, after**.
    5. A would need `show()` with parentheses. There is no `NameError` because `show` was defined.
- q: "Which statements about functions are true? Select all that apply."
  type: multi
  options: ["A `def` statement runs the function's body immediately", "A function can be called many times", "A function must be defined before a call to it is executed", "A function body ends at the first line that is no longer indented"]
  answer: [B, C, D]
  solution: |
    1. A is false: `def` only creates the function; the body runs when the function is called.
    2. B is true: that is the whole point of reuse.
    3. C is true: calling before the `def` has run gives a `NameError`.
    4. D is true: indentation marks the body, as for `if` and loops.
    5. So the answer is **B, C and D**.
- q: "What does `print(square(2) + square(3))` print, if `square` is defined as `def square(x): return x * x`?"
  options: ["`13`", "`25`", "`4 9`", "`None`"]
  answer: A
  solution: |
    1. `square(2)` returns `4`, so it is replaced by `4`.
    2. `square(3)` returns `9`.
    3. The expression becomes `4 + 9`, which is `13`, and `print` shows **13**.
    4. 25 would be `square(2 + 3)`; `4 9` would be `print(square(2), square(3))`.
:::

## Exercises

:::exercise [easy] Your first function
Define a function `say_hello()` that prints exactly one line: `Hello, world!`. Do not call
it yourself; the tests will call it and check what it prints.

```python starter
def say_hello():
    # your code here
    pass
```
```python tests
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    say_hello()
assert buf.getvalue() == "Hello, world!\n", "say_hello() should print exactly: Hello, world!"
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    say_hello()
    say_hello()
assert buf.getvalue() == "Hello, world!\n" * 2, "each call should print the line once"
```

:::solution
```python
def say_hello():
    print("Hello, world!")
```
The body is the single indented `print`. The word `pass` in the starter is a placeholder
that does nothing; it is only there because a body cannot be empty. Replace it with your
code.
:::
:::

:::exercise [easy] Square it
Write a function `square(x)` that **returns** `x` multiplied by itself.

```python starter
def square(x):
    # your code here
    pass
```
```python tests
assert square(3) == 9, "square(3) should be 9"
assert square(0) == 0
assert square(-4) == 16, "a negative number squared is positive"
assert square(1.5) == 2.25
```

:::solution
```python
def square(x):
    return x * x
```
`return` hands the value back to the caller. If you wrote `print(x * x)` instead, you would
*see* 9, but `square(3)` would not *be* 9, so `square(3) == 9` would be false. Lesson 2 is
all about this difference.
:::
:::

:::exercise [easy] Temperature converter
Write `celsius_to_fahrenheit(c)` that returns the temperature in Fahrenheit, using
$F = \frac{9}{5}C + 32$.

```python starter
def celsius_to_fahrenheit(c):
    pass
```
```python tests
assert celsius_to_fahrenheit(0) == 32, "water freezes at 32 F"
assert celsius_to_fahrenheit(100) == 212, "water boils at 212 F"
assert celsius_to_fahrenheit(-40) == -40, "-40 is the same on both scales"
assert abs(celsius_to_fahrenheit(37) - 98.6) < 1e-9, "body temperature is about 98.6 F"
```

:::solution
```python
def celsius_to_fahrenheit(c):
    return c * 9 / 5 + 32
```
We translate the formula directly. Multiplying before dividing (`c * 9 / 5`) keeps the
arithmetic clear. The test for 37 uses `abs(... - 98.6) < 1e-9` because decimals like 98.6
cannot be stored exactly in a computer; lesson 4 explains this.
:::
:::

:::exercise [medium] Even or odd
Write `is_even(n)` that returns `True` if the whole number `n` is even and `False` if it is
odd. Then write `parity(n)` that returns the string `"even"` or `"odd"`, and that **uses**
`is_even` rather than repeating its logic.

```python starter
def is_even(n):
    pass

def parity(n):
    pass
```
```python tests
assert is_even(4) is True
assert is_even(7) is False
assert is_even(0) is True, "0 is even"
assert is_even(-3) is False, "-3 is odd"
assert parity(10) == "even"
assert parity(11) == "odd"
assert parity(-2) == "even"
```

:::hint
A number is even when the remainder after dividing by 2 is 0: `n % 2 == 0`. That comparison
is already `True` or `False`, so you can return it directly.
:::

:::solution
```python
def is_even(n):
    return n % 2 == 0

def parity(n):
    if is_even(n):
        return "even"
    return "odd"
```
`n % 2 == 0` is a Boolean expression, so `return n % 2 == 0` returns `True` or `False`
without needing an `if`. In `parity`, the second `return` only runs when the `if` was false,
so no `else` is needed. In Python, `-3 % 2` is `1`, so negative numbers work too.
:::
:::

:::exercise [medium] Count the vowels
Write `count_vowels(text)` that returns how many vowels (`a e i o u`, upper or lower case)
are in the string `text`.

```python starter
def count_vowels(text):
    pass
```
```python tests
assert count_vowels("hello") == 2
assert count_vowels("HELLO") == 2, "capital vowels count too"
assert count_vowels("rhythm") == 0
assert count_vowels("") == 0, "the empty string has no vowels"
assert count_vowels("Computer Science") == 6
```

:::hint
Loop over the characters with `for ch in text:` and keep a counter, as in the loop patterns
of the previous module. `ch in "aeiouAEIOU"` is `True` when `ch` is one of those letters.
:::

:::solution
```python
def count_vowels(text):
    count = 0
    for ch in text:
        if ch in "aeiouAEIOU":
            count = count + 1
    return count
```
This is the *counting* loop pattern wrapped in a function. The `return` comes **after** the
loop (not indented inside it), so it runs once, when every character has been checked.
"Computer Science" has o, u, e, i, e, e: 6 vowels.
:::
:::

:::exercise [medium] Draw a box
Write `print_box(width, height)` that prints a filled rectangle of `#` characters, `width`
characters wide and `height` lines tall. For example, `print_box(4, 2)` prints:

```text
####
####
```

```python starter
def print_box(width, height):
    pass
```
```python tests
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    print_box(4, 2)
assert buf.getvalue() == "####\n####\n", "print_box(4, 2) should print two lines of 4 #"
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    print_box(1, 3)
assert buf.getvalue() == "#\n#\n#\n"
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    print_box(5, 0)
assert buf.getvalue() == "", "a box of height 0 prints nothing"
```

:::solution
```python
def print_box(width, height):
    for row in range(height):
        print("#" * width)
```
The loop runs `height` times; each time it prints one row made by repeating `#` `width`
times. With height 0, `range(0)` is empty, so nothing is printed, which is the sensible
behaviour.
:::
:::

:::exercise [hard] The next prime
Write `is_prime(n)` (as in the worked example) and then `next_prime(n)`, which returns the
smallest prime number that is **strictly greater** than `n`. `next_prime` must call
`is_prime`.

```python starter
def is_prime(n):
    pass

def next_prime(n):
    pass
```
```python tests
assert is_prime(2) and is_prime(13) and not is_prime(1) and not is_prime(15)
assert next_prime(1) == 2
assert next_prime(2) == 3, "strictly greater: next_prime(2) is 3, not 2"
assert next_prime(13) == 17
assert next_prime(-10) == 2
assert next_prime(100) == 101
assert next_prime(113) == 127
```

:::hint
Start a candidate at `n + 1`. While the candidate is not prime, add 1 to it. When the loop
stops, the candidate is prime.
:::

:::solution
```python
def is_prime(n):
    if n < 2:
        return False
    for d in range(2, n):
        if n % d == 0:
            return False
    return True

def next_prime(n):
    candidate = n + 1
    while not is_prime(candidate):
        candidate = candidate + 1
    return candidate
```
`next_prime` is short and readable precisely because `is_prime` hides the details. The
`while` loop is the *search* pattern: keep going until the condition you want holds. It
always stops because there are infinitely many primes (a theorem proved by Euclid over two
thousand years ago).
:::
:::

:::exercise [hard] Perfect numbers
A **perfect number** equals the sum of its proper divisors (all divisors except itself).
6 is perfect because $1 + 2 + 3 = 6$. Write two functions:

* `sum_of_divisors(n)`: the sum of all divisors of `n` that are less than `n`
  (for `n = 1` this is 0);
* `is_perfect(n)`: `True` when `n` is a positive perfect number, using `sum_of_divisors`.

```python starter
def sum_of_divisors(n):
    pass

def is_perfect(n):
    pass
```
```python tests
assert sum_of_divisors(6) == 6
assert sum_of_divisors(12) == 16, "1+2+3+4+6 = 16"
assert sum_of_divisors(1) == 0
assert sum_of_divisors(7) == 1, "a prime's only proper divisor is 1"
assert is_perfect(6) and is_perfect(28) and is_perfect(496)
assert not is_perfect(12)
assert not is_perfect(1), "1 is not perfect: its proper divisors add up to 0"
assert not is_perfect(0)
```

:::hint
`sum_of_divisors` is the *accumulator* pattern: start a total at 0 and add each `d` in
`range(1, n)` that divides `n`. In `is_perfect`, guard against `n < 1` first.
:::

:::solution
```python
def sum_of_divisors(n):
    total = 0
    for d in range(1, n):
        if n % d == 0:
            total = total + d
    return total

def is_perfect(n):
    if n < 1:
        return False
    return sum_of_divisors(n) == n
```
Splitting the job in two makes each half easy to check on its own: you can test
`sum_of_divisors(12) == 16` before you ever think about perfection. For `n = 1`,
`range(1, 1)` is empty, so the total is 0, which is not equal to 1. The only perfect
numbers below 10,000 are 6, 28, 496 and 8128; whether an odd perfect number exists is one
of the oldest unsolved problems in mathematics.
:::
:::

:::summary
- A **function** is a named block of code that does one job. Functions give you **abstraction** (use it without thinking about how it works), **reuse** (write once, fix once) and easy **testing**.
- `def name(parameters):` followed by an indented **body** defines a function. Defining does **not** run it; **calling** it with `name(arguments)` does.
- When a function is called, the **flow of execution** jumps into its body, runs it, and jumps back to just after the call.
- A **parameter** is a variable in the header that receives a value; the value given in the call is the **argument**.
- `return value` hands a value back to the caller; the call is then replaced by that value. `return` also ends the function immediately.
- Functions can call other functions. A function must be defined before a call to it actually runs, otherwise you get a `NameError`.
- Name functions in snake_case with verbs or `is_` questions, and give each one a single job.
:::
