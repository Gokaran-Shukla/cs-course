---
title: "Default, keyword and variable arguments"
minutes: 50
objectives:
  - "Give parameters default values and call functions with fewer arguments"
  - "Pass arguments by keyword, and follow the rules for mixing positional and keyword arguments"
  - "Explain when default values are evaluated and avoid the mutable-default trap"
  - "Write functions that accept any number of arguments with `*args` and `**kwargs`"
  - "Design clear function signatures for other programmers"
---

You have been calling `print` since your first program, and it has quietly been doing things
your own functions can't. It accepts *any* number of arguments: `print(1)`,
`print(1, 2, 3, 4, 5)`, `print()`. And it accepts named options that you can leave out:

```python run
print("2026", "12", "14", sep="-")
print("Loading", end="...")
print("done")
```

How does one function take one argument or a hundred? How does it know that `"-"` is the
separator and not something to print? And why do you never have to write `sep=" "` yourself?
The answers are three features you'll learn in this lesson: **default values**, **keyword
arguments** and **variable-length arguments**. Together they let you design functions that
are as pleasant to call as Python's own.

## Default parameter values

A **default value** is a value a parameter gets automatically when the caller doesn't supply
one. You write it in the header with `=`:

```python run
def greet(name, greeting="Hello"):
    return greeting + ", " + name + "!"

print(greet("Ada"))                 # greeting not given: uses "Hello"
print(greet("Ada", "Good morning"))  # greeting given: overrides the default
```

A parameter with a default is **optional**; one without is **required**. Defaults are
perfect for settings that are usually the same but occasionally need to change. You've
already met one: `round(3.14159)` gives `3`, while `round(3.14159, 2)` gives `3.14`. The number
of decimal places defaults to "none".

```python run
def power(base, exponent=2):
    return base ** exponent

print(power(5))       # 25: squares by default
print(power(2, 10))   # 1024
```

### Required parameters come first

In the header, every parameter with a default must come **after** all the parameters
without one. Otherwise Python couldn't tell which argument goes where:

```python run expect-error
def greet(greeting="Hello", name):
    return greeting + ", " + name
```

```text
SyntaxError: parameter without a default follows parameter with a default
```

## Keyword arguments

So far, arguments have been matched to parameters by **position**. You can also match them
by **name**, writing `parameter=value` in the call. This is a **keyword argument**:

```python run
def describe_pet(name, animal, age):
    return name + " is a " + str(age) + "-year-old " + animal

print(describe_pet("Rex", "dog", 3))                   # positional
print(describe_pet(animal="cat", age=5, name="Tom"))   # keyword: any order
print(describe_pet("Polly", age=40, animal="parrot"))   # mixed
```

Keyword arguments have two big benefits:

1. **Readability.** Compare `make_box(5, 3, True)` with
   `make_box(width=5, height=3, filled=True)`. The second needs no explanation. This matters
   most when arguments are bare numbers or `True`/`False`, whose meaning is invisible at
   the call site.
2. **Skipping defaults.** With several optional parameters, keywords let you set just the
   one you want and leave the others at their defaults.

```python run
def format_number(x, decimals=2, prefix="", suffix=""):
    return prefix + str(round(x, decimals)) + suffix

print(format_number(3.14159))
print(format_number(3.14159, suffix=" m"))          # skip decimals and prefix
print(format_number(0.5, decimals=0, suffix="%"))
print(format_number(1234.5, prefix="SAR "))
```

### The rules for mixing

Python's rules are few and logical:

| Rule | Bad example | Error |
|---|---|---|
| Positional arguments come before keyword arguments | `greet(greeting="Hi", "Ada")` | `SyntaxError: positional argument follows keyword argument` |
| Each parameter gets exactly one value | `greet("Ada", name="Bob")` | `TypeError: greet() got multiple values for argument 'name'` |
| Keywords must be real parameter names | `greet("Ada", greting="Hi")` | `TypeError: greet() got an unexpected keyword argument 'greting'` |
| Every required parameter must be given | `greet(greeting="Hi")` | `TypeError: greet() missing 1 required positional argument: 'name'` |

Here is the second rule in action. Python assigns positional arguments first, so `"Ada"`
fills `name`, and then the keyword tries to fill `name` again:

```python run expect-error
def greet(name, greeting="Hello"):
    return greeting + ", " + name + "!"

greet("Ada", name="Bob")
```

:::example Formatting prices
**Problem.** A shop needs prices displayed in different ways: usually in riyals with two
decimals (`SAR 12.50`), sometimes in another currency, sometimes rounded to whole numbers,
and sometimes with the currency symbol after the number (`12.50 €`). Write one function that
handles all of these.

**Plan.** The amount is always needed, so it is a required parameter. Everything else is a
setting with a sensible default: `currency="SAR"`, `decimals=2`, `symbol_first=True`.

**Solution.**

1. Round the amount and turn it into text with the right number of decimals. An f-string
   such as `f"{amount:.2f}"` formats a number with exactly 2 decimals; `f"{amount:.{decimals}f}"`
   lets the number of decimals come from a variable. (You'll learn f-strings in depth in the
   module *Strings, files and errors*.)
2. Put the currency before or after, depending on `symbol_first`.

```python run
def format_price(amount, currency="SAR", decimals=2, symbol_first=True):
    """Return amount as a price string such as 'SAR 12.50'."""
    number = f"{amount:.{decimals}f}"
    if symbol_first:
        return currency + " " + number
    return number + " " + currency

print(format_price(12.5))
print(format_price(12.5, "USD"))
print(format_price(1999.99, decimals=0))
print(format_price(12.5, currency="€", symbol_first=False))
```

**Check.** The four lines are `SAR 12.50`, `USD 12.50`, `SAR 2000` and `12.50 €`. The common
case needs only the amount, while every unusual case is one readable keyword away. Notice
how `decimals=0` and `symbol_first=False` explain themselves; `format_price(12.5, "€", 2,
False)` would not.
:::

## When are defaults evaluated? The classic trap

A default value is worked out **once**, at the moment the `def` statement runs, not each time
the function is called. Usually this makes no difference, but watch:

```python run
rate = 5

def add_tax(price, percent=rate):
    return price * (1 + percent / 100)

rate = 20                 # change the variable later...
print(add_tax(100))       # ...but the default was fixed at 5 when def ran
```

The answer is `105.0`, not `120.0`. When `def` ran, `rate` was 5, so the default became 5.
Changing the variable afterwards has no effect on the default.

This "evaluated once" rule causes one of the most famous bugs in Python, when the default is
a **list**. (A **list** is a sequence of values in square brackets, like `[3, 1, 4]`, that
can grow: `basket.append(x)` adds `x` to the end. You'll study lists in the next module.)

```python run
def add_item(item, basket=[]):
    basket.append(item)
    return basket

print(add_item("apple"))
print(add_item("bread"))    # expected ['bread'] ...
```

The second call prints `['apple', 'bread']`! There is only **one** default list, created when
`def` ran, and every call that uses the default adds to that same list. Lists can change
(they are **mutable**), so the "default" quietly fills up between calls.

The standard fix is to use `None` as the default, and create a fresh list inside the body:

```python run
def add_item(item, basket=None):
    if basket is None:
        basket = []          # a brand-new list on every call that needs one
    basket.append(item)
    return basket

print(add_item("apple"))
print(add_item("bread"))
```

> **Rule:** never use a mutable value (a list, dictionary or set) as a default. Use `None`
> and create the value inside the function.

Numbers, strings, `True`/`False` and `None` can't be changed, so they are always safe
defaults.

## Any number of positional arguments: `*args`

Sometimes you don't know how many values the caller will pass. Put a `*` in front of a
parameter name and it collects **all the remaining positional arguments** into a single
tuple:

```python run
def total(*numbers):
    print("numbers is", numbers)
    result = 0
    for n in numbers:
        result = result + n
    return result

print(total(1, 2, 3))
print(total(10))
print(total())
```

Inside the body, `numbers` is a **tuple** (the ordered group of values you met when
returning several values), so you can loop over it, take its `len`, or index it. With no
arguments it is the empty tuple `()`. The name `args` is the traditional choice
(`def f(*args)`), but any name works, and a descriptive one like `numbers` is often better.
This is how `print` accepts any number of things to print.

You can combine ordinary parameters with `*args`. The ordinary ones are filled first, and
`*args` sweeps up the rest:

```python run
def tag_all(label, *items):
    for item in items:
        print(label + ":", item)

tag_all("fruit", "apple", "mango", "fig")
```

### Unpacking with `*` in a call

The star also works in the other direction. In a **call**, `*` in front of a tuple (or list)
**unpacks** it into separate positional arguments:

```python run
def volume(length, width, height):
    return length * width * height

dimensions = (2, 3, 4)
print(volume(*dimensions))     # same as volume(2, 3, 4)
```

:::example An average of any amount of numbers
**Problem.** Write `average(*values)` that returns the mean of however many numbers are
passed, and `None` if none are passed (there is no sensible average of nothing).

**Plan.** `values` will be a tuple. Its length tells us how many numbers there are, and the
built-in `sum` adds them up. Handle the empty case first, with an early return.

**Solution.**

1. If `len(values) == 0`, return `None`. Without this guard we would divide by zero and crash
   with `ZeroDivisionError`.
2. Otherwise return `sum(values) / len(values)`.

```python run
def average(*values):
    """Return the mean of the arguments, or None if there are none."""
    if len(values) == 0:
        return None
    return sum(values) / len(values)

print(average(4, 8, 6))
print(average(7))
print(average())
scores = (70, 85, 90, 55)
print(average(*scores))
```

**Check.** $(4 + 8 + 6)/3 = 6$, the average of one value is itself, no values give `None`, and
$(70 + 85 + 90 + 55)/4 = 75$. The output is `6.0`, `7.0`, `None`, `75.0`. ✓ The last line shows
unpacking: the tuple's four values become four separate arguments.
:::

## Any number of keyword arguments: `**kwargs`

Two stars in front of a parameter collect **all the remaining keyword arguments**. They
arrive as a **dictionary**: a collection that pairs each keyword (as a string) with its
value. Dictionaries get a whole lesson in the next module; for now you need only two things:
`for key in kwargs:` loops over the keywords, and `kwargs[key]` gives the value for one of
them.

```python run
def show_settings(**options):
    print("options is", options)
    for key in options:
        print(" ", key, "=", options[key])

show_settings(colour="blue", size=12, bold=True)
show_settings()
```

The traditional name is `kwargs` ("keyword arguments"). A function with `**kwargs` accepts
keywords it has never heard of, which is useful when passing options on to something else,
or when the set of possible names is open-ended, like the attributes of a web page element.

### Keyword-only parameters

Any parameter written **after** `*args` in the header can only be given by keyword, because
`*args` swallows all remaining positional arguments. These are called **keyword-only**
parameters, and this is exactly how `print`'s `sep` and `end` work:

```python run
def join_all(*words, sep=" "):
    result = ""
    for i in range(len(words)):
        if i > 0:
            result = result + sep
        result = result + words[i]
    return result

print(join_all("a", "b", "c"))
print(join_all("a", "b", "c", sep="-"))
```

If you want keyword-only parameters without collecting extra positional ones, write a bare
`*` in the header: `def connect(host, *, timeout=10, retries=3)`. Now `timeout` and
`retries` *must* be named in the call, which keeps calls such as
`connect("example.org", timeout=5)` self-explanatory.

### The full order

When you combine everything, the header must follow this order:

```text
def f(required, optional=default, *args, keyword_only=default, **kwargs):
      ---------  ----------------  -----  ---------------------  --------
      1. plain   2. with default   3.     4. keyword-only        5. the rest
                                   extra     (after *args)          of the keywords
                                   positional
```

You will rarely need all five at once. Here they are together so you can see how Python
sorts the arguments:

```python run
def demo(a, b=2, *args, c=3, **kwargs):
    print("a =", a, "| b =", b, "| args =", args, "| c =", c, "| kwargs =", kwargs)

demo(1)
demo(1, 5, 6, 7)
demo(1, c=9, colour="red")
```

:::example Building a description from any facts
**Problem.** Write `describe(name, **facts)` that returns a sentence such as
`"Mars: moons=2, type=planet"`, listing whatever facts are passed, or just `"Mars"` if there
are none.

**Plan.** `name` is required. `facts` is a dictionary of whatever keywords were given. Build
the string with the accumulator pattern, putting `", "` between facts but not before the
first.

**Solution.**

1. Start with `result = name`.
2. If there are no facts (`len(facts) == 0`), return the name alone.
3. Otherwise add `": "` and then, for each key, `key=value`, with a comma before every fact
   except the first. Use a Boolean `first` flag to know.

```python run
def describe(name, **facts):
    """Return 'name: key=value, ...' for any keyword facts given."""
    if len(facts) == 0:
        return name
    result = name + ": "
    first = True
    for key in facts:
        if not first:
            result = result + ", "
        result = result + key + "=" + str(facts[key])
        first = False
    return result

print(describe("Mars", moons=2, type="planet"))
print(describe("Pluto"))
print(describe("Earth", moons=1, radius_km=6371, life=True))
```

**Check.** `Mars: moons=2, type=planet`, `Pluto`, `Earth: moons=1, radius_km=6371, life=True`.
The keywords come out in the order they were written in the call, because Python
dictionaries remember insertion order. `str(...)` turns numbers and Booleans into text
before joining.
:::

## Designing good signatures

The header of a function (its name, parameters and defaults) is called its **signature**. It
is the part other programmers see most, so it deserves design. Some guidelines:

* **Put the essential inputs first, as required parameters.** The thing the function is
  *about* (the amount to format, the text to search) goes first.
* **Give settings sensible defaults** so that the common call is short.
* **Make confusing arguments keyword-only.** Booleans and numbers with unclear meaning
  (`True`, `3`, `0.5`) read far better as `strict=True`, `retries=3`, `ratio=0.5`.
* **Prefer explicit parameters to `**kwargs`.** Named parameters document themselves and are
  checked by Python (a typo is an error). Use `**kwargs` only when the names really are
  open-ended.
* **Keep the number of parameters small.** If a function needs eight arguments, it is
  probably doing too many jobs.

:::warning Common mistakes
1. **A parameter without a default after one with a default.** `def f(a=1, b):` is a
   `SyntaxError`. Put required parameters first.
2. **A positional argument after a keyword argument in a call.** `f(x=1, 2)` is a
   `SyntaxError`.
3. **Giving the same parameter twice.** `f(5, a=6)` when `a` is the first parameter: `TypeError:
   got multiple values for argument 'a'`.
4. **A mutable default value.** `def f(items=[]):` shares one list between all calls. Use
   `items=None` and `if items is None: items = []`.
5. **Expecting a default to track a variable.** Defaults are fixed when `def` runs; later
   changes to the variable don't affect them.
6. **Forgetting the star when passing a tuple.** `volume(dimensions)` passes *one* argument
   (the whole tuple), giving `TypeError: missing 2 required positional arguments`. Write
   `volume(*dimensions)`.
7. **Forgetting that `*args` is a tuple.** `args + 1` fails; loop over it, or use `sum(args)`,
   `len(args)` and `args[0]`.
:::

:::quiz Quick check
- q: "Given `def f(a, b=10): return a + b`, what is `f(1)`?"
  options: ["`1`", "`11`", "`10`", "A `TypeError`"]
  answer: B
  solution: |
    1. `a` is required and receives `1`.
    2. `b` is not given, so it takes its default, `10`.
    3. `f(1)` returns `1 + 10 = 11`: **B**. A would need `b` to be 0; D would need `b` to be required.
- q: "Given `def g(x, y=2, z=3): return x * 100 + y * 10 + z`, which calls return `123`? Select all that apply."
  type: multi
  options: ["`g(1)`", "`g(1, 2, 3)`", "`g(z=3, x=1)`", "`g(1, z=3, y=2)`", "`g(3, 2, 1)`"]
  answer: [A, B, C, D]
  solution: |
    1. A: `x=1`, defaults `y=2`, `z=3`, giving 100 + 20 + 3 = 123. ✓
    2. B: all positional, the same values. ✓
    3. C: keywords in any order: `x=1`, `z=3`, and `y` defaults to 2. ✓
    4. D: `x=1` by position, then `z` and `y` by keyword. ✓
    5. E: `x=3`, `y=2`, `z=1` gives 300 + 20 + 1 = 321. ✗
    6. So the answer is **A, B, C and D**.
- q: "Inside `def f(*args):`, what is `args` after the call `f(4, 5, 6)`?"
  options: ["`4`", "`(4, 5, 6)`", "`[4, 5, 6]`", "`{4, 5, 6}`"]
  answer: B
  solution: |
    1. A starred parameter collects all remaining positional arguments.
    2. It collects them into a **tuple**, written with round brackets: `(4, 5, 6)`, option **B**.
    3. Square brackets (C) would be a list and curly braces (D) a set; neither is what `*args` produces. A ignores the other two arguments.
- q: "What does this print?"
  code: |
    def add(item, box=[]):
        box.append(item)
        return len(box)

    add("a")
    add("b")
    print(add("c"))
  options: ["`1`", "`3`", "`0`", "An error"]
  answer: B
  solution: |
    1. The default list `[]` is created once, when `def` runs.
    2. `add("a")` appends to that list: it holds 1 item.
    3. `add("b")` appends to the **same** list: 2 items.
    4. `add("c")` makes it 3 items and returns `len(box)`, so the output is **3**.
    5. 1 would be the answer only if each call had a fresh list, which is what the `None` idiom achieves.
:::

## Exercises

:::exercise [easy] Power with a default
Write `power(base, exponent=2)` that returns `base` raised to `exponent`, squaring by default.

```python starter
def power(base, exponent=2):
    pass
```
```python tests
assert power(5) == 25, "squares by default"
assert power(2, 10) == 1024
assert power(3, exponent=3) == 27, "exponent can be given by keyword"
assert power(exponent=0, base=9) == 1
assert power(-2) == 4
```

:::solution
```python
def power(base, exponent=2):
    return base ** exponent
```
The default lives in the header, so the body doesn't need to know whether the caller gave an
exponent or not. Keyword calls work in any order because the parameters have names.
:::
:::

:::exercise [easy] A flexible greeting
Write `greet(name, greeting="Hello", punctuation="!")` that returns a string like
`"Hello, Ada!"`.

```python starter
def greet(name, greeting="Hello", punctuation="!"):
    pass
```
```python tests
assert greet("Ada") == "Hello, Ada!"
assert greet("Ada", "Hi") == "Hi, Ada!"
assert greet("Ada", punctuation=".") == "Hello, Ada.", "change only the punctuation"
assert greet(greeting="Welcome", name="Alan", punctuation="!!") == "Welcome, Alan!!"
```

:::solution
```python
def greet(name, greeting="Hello", punctuation="!"):
    return greeting + ", " + name + punctuation
```
The third test is the reason keyword arguments exist: it changes the last setting without
having to repeat the middle one.
:::
:::

:::exercise [easy] Call it right
Using the function in the starter, set each variable to a **call** of `describe_pet` that
produces the text in the comment. Use keyword arguments where they make the call clearer,
and don't pass values equal to the defaults.

```python starter
def describe_pet(name, animal="dog", age=1):
    return name + " is a " + str(age) + "-year-old " + animal

# "Rex is a 1-year-old dog"
r1 = None
# "Tom is a 5-year-old cat"
r2 = None
# "Fido is a 7-year-old dog"
r3 = None
```
```python tests
assert r1 == "Rex is a 1-year-old dog"
assert r2 == "Tom is a 5-year-old cat"
assert r3 == "Fido is a 7-year-old dog"
```

:::solution
```python
def describe_pet(name, animal="dog", age=1):
    return name + " is a " + str(age) + "-year-old " + animal

r1 = describe_pet("Rex")
r2 = describe_pet("Tom", animal="cat", age=5)
r3 = describe_pet("Fido", age=7)
```
`r1` uses both defaults. `r3` is the interesting one: to change `age` but keep the default
`animal`, you must name `age`, because positionally the second argument would go to `animal`.
:::
:::

:::exercise [medium] Maximum of any number
Write `my_max(*numbers)` that returns the largest of its arguments, or `None` if it gets
none. Don't use the built-in `max`.

```python starter
def my_max(*numbers):
    pass
```
```python tests
assert my_max(3, 9, 2) == 9
assert my_max(-5, -1, -9) == -1, "works for all-negative numbers"
assert my_max(42) == 42
assert my_max() is None, "no arguments: None"
values = (4, 8, 15, 16, 23, 42)
assert my_max(*values) == 42
```

:::hint
Handle the empty case first. Then start "best so far" at the **first** argument,
`numbers[0]`, not at 0 (why would 0 be wrong for all-negative numbers?).
:::

:::solution
```python
def my_max(*numbers):
    if len(numbers) == 0:
        return None
    best = numbers[0]
    for n in numbers:
        if n > best:
            best = n
    return best
```
Starting at `numbers[0]` rather than 0 matters: with `my_max(-5, -1, -9)`, a start of 0 would
never be beaten and the function would wrongly return 0. The guard for no arguments both
avoids an `IndexError` on `numbers[0]` and gives a sensible answer.
:::
:::

:::exercise [medium] Join with a separator
Write `join_words(*words, sep=" ")` that returns all the words joined into one string, with
`sep` between neighbouring words. `sep` should be keyword-only. Don't use the string method
`join`.

```python starter
def join_words(*words, sep=" "):
    pass
```
```python tests
assert join_words("to", "be", "or", "not") == "to be or not"
assert join_words("2026", "12", "14", sep="-") == "2026-12-14"
assert join_words("solo") == "solo", "one word: no separator"
assert join_words() == "", "no words: empty string"
assert join_words("a", "b", sep="") == "ab"
```

:::solution
```python
def join_words(*words, sep=" "):
    result = ""
    for i in range(len(words)):
        if i > 0:
            result = result + sep
        result = result + words[i]
    return result
```
The separator goes *between* words, so we add it before every word except the first
(`i > 0`). Because `sep` comes after `*words`, the only way to set it is by keyword, so
`join_words("a", "-")` joins two words rather than setting the separator.
:::
:::

:::exercise [medium] Splitting the bill
Write `bill_total(*prices, tip_percent=10, discount=0)` that adds up any number of prices,
subtracts a fixed `discount` amount, then adds a tip of `tip_percent` percent of the
discounted amount. Return the result rounded to 2 decimal places.

```python starter
def bill_total(*prices, tip_percent=10, discount=0):
    pass
```
```python tests
assert bill_total(20, 30) == 55.0, "50 plus a 10% tip"
assert bill_total(20, 30, tip_percent=0) == 50.0
assert bill_total(100, discount=20) == 88.0, "80 after discount, plus 8 tip"
assert bill_total(12.5, 7.25, tip_percent=15) == 22.71
assert bill_total() == 0.0
```

:::solution
```python
def bill_total(*prices, tip_percent=10, discount=0):
    subtotal = sum(prices) - discount
    total = subtotal * (1 + tip_percent / 100)
    return round(total, 2)
```
`sum(prices)` adds up the tuple (and gives 0 for an empty one). The settings are
keyword-only because they come after `*prices`, so a call like `bill_total(20, 30, 15)` can
never be misread: 15 is a third price, not a tip.
:::
:::

:::exercise [hard] The shared default
This function is meant to return a new list containing `count` copies of `item`, optionally
added to an existing list `into`. It passes its first test, then fails mysteriously. Explain
the bug and fix it, keeping the same signature apart from the default.

```python starter
def repeat_into(item, count, into=[]):
    for i in range(count):
        into.append(item)
    return into
```
```python tests
assert repeat_into("x", 2) == ["x", "x"]
assert repeat_into("y", 1) == ["y"], "a second call must not see the first call's items"
assert repeat_into("z", 0) == []
existing = ["a"]
assert repeat_into("b", 2, existing) == ["a", "b", "b"], "adds to a list you pass in"
assert repeat_into("q", 1) == ["q"]
```

:::hint
How many times is the default `[]` created: once per call, or once in total? Use `None` as
the default and make the list inside the body.
:::

:::solution
```python
def repeat_into(item, count, into=None):
    if into is None:
        into = []
    for i in range(count):
        into.append(item)
    return into
```
The default `[]` is created **once**, when `def` runs, and every call that relies on the
default appends to that one shared list. So the second call returned `["x", "x", "y"]`. With
`None` as the default, each call that doesn't supply a list creates a fresh one, while
callers who pass their own list still get it extended.
:::
:::

:::exercise [hard] Building tags
Web pages are made of HTML tags like `<a href="home.html">Home</a>`. Write
`make_tag(name, *children, **attributes)` that returns such a string:

* each keyword becomes an attribute `key="value"`, in the order given, each preceded by a
  space;
* the children (strings) are joined with no separator between the opening and closing tag.

```python starter
def make_tag(name, *children, **attributes):
    pass
```
```python tests
assert make_tag("p", "Hello") == "<p>Hello</p>"
assert make_tag("br") == "<br></br>"
assert make_tag("a", "Home", href="home.html") == '<a href="home.html">Home</a>'
assert make_tag("p", "a", "b", "c") == "<p>abc</p>"
assert make_tag("img", src="cat.png", alt="A cat") == '<img src="cat.png" alt="A cat"></img>'
inner = make_tag("b", "bold")
assert make_tag("p", "This is ", inner, "!") == "<p>This is <b>bold</b>!</p>", "tags nest"
```

:::hint
Build the opening tag first: start with `"<" + name`, then for each `key` in `attributes`
add `" " + key + '="' + str(attributes[key]) + '"'`, then `">"`. Then add each child, then
`"</" + name + ">"`.
:::

:::solution
```python
def make_tag(name, *children, **attributes):
    opening = "<" + name
    for key in attributes:
        opening = opening + " " + key + '="' + str(attributes[key]) + '"'
    opening = opening + ">"
    body = ""
    for child in children:
        body = body + child
    return opening + body + "</" + name + ">"
```
This function uses all three kinds of parameter: a required `name`, any number of children,
and any set of attributes, which really is open-ended (HTML has dozens of possible
attributes), so `**attributes` is the right tool. Because the result is a string, calls can
be **nested**: one tag's result can be another tag's child, which is exactly how web
frameworks generate pages.
:::
:::

:::summary
- `def f(x, y=10):` gives `y` a **default value**; callers may leave it out. Parameters with defaults must come after required ones.
- **Keyword arguments** (`f(y=3, x=1)`) match by name, in any order. Positional arguments must come before keyword arguments in a call, and each parameter gets exactly one value.
- Defaults are evaluated **once**, when `def` runs. Never use a mutable default like `[]`; use `None` and create the value in the body.
- `*args` collects extra positional arguments into a **tuple**; `**kwargs` collects extra keyword arguments into a **dictionary**.
- In a call, `*t` unpacks a tuple into positional arguments.
- Parameters after `*args` (or a bare `*`) are **keyword-only**, like `print`'s `sep` and `end`.
- Header order: required, defaults, `*args`, keyword-only, `**kwargs`. Design signatures so the common call is short and every call is readable.
:::
