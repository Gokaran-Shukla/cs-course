---
title: "Raising your own errors"
minutes: 55
objectives:
  - "Raise exceptions with `raise`, choosing a fitting built-in type and writing a helpful message"
  - "Validate a function's arguments with guard clauses, so that bad data fails fast"
  - "Define your own exception types and organise them into a small hierarchy"
  - "Re-raise exceptions and chain them with `raise ... from ...`"
  - "Decide between raising, returning a special value and `assert`, and test that code raises"
---

What should `withdraw(balance, amount)` do when `amount` is `-500`? If it quietly computes
`balance - (-500)`, a "withdrawal" has just *added* 500 riyals to the account, and nobody
will notice until an auditor does. Returning `None` isn't much better: the caller may not
check, and the `None` resurfaces ten functions later as a baffling `TypeError`. The
honest answer is for the function to refuse, **loudly**, at once, with a message that says
exactly what was wrong. In the last lesson you learnt to *catch* exceptions. In this one
you learn to *raise* them, so that your own functions can say "no" as clearly as Python's
built-in ones do.

## The `raise` statement

**`raise`** creates an exception and throws it, exactly as Python does when you divide by
zero. You write the exception type, called like a function with a message:

```python run expect-error
def withdraw(balance, amount):
    if amount <= 0:
        raise ValueError(f"withdrawal amount must be positive, got {amount}")
    if amount > balance:
        raise ValueError(f"cannot withdraw {amount}: balance is only {balance}")
    return balance - amount

print(withdraw(1000, 300))
print(withdraw(1000, -500))     # this line raises, on purpose
```

A raised exception behaves just like a built-in one: it stops the function, propagates to
the caller, and can be caught with `try`/`except`:

```python run
def withdraw(balance, amount):
    if amount <= 0:
        raise ValueError(f"withdrawal amount must be positive, got {amount}")
    if amount > balance:
        raise ValueError(f"cannot withdraw {amount}: balance is only {balance}")
    return balance - amount

for amount in [300, -500, 5000]:
    try:
        print("new balance:", withdraw(1000, amount))
    except ValueError as e:
        print("refused:", e)
```

Why raise rather than return some special value such as `None` or `-1`? Because a special
value relies on every caller remembering to check for it, forever. An exception *can't*
be ignored by accident: either somebody handles it on purpose, or the program stops and
points at the problem. Python's design guide, *The Zen of Python* by Tim Peters (type
`import this` to read it), puts it in two lines: "Errors should never pass silently.
Unless explicitly silenced."

### Choosing the type

Use a built-in type when one fits; other programmers already know what it means and how
to catch it:

| Raise | When | Example message |
|---|---|---|
| `ValueError` | the argument has the right type but an unacceptable value | `"age must be between 0 and 130, got 200"` |
| `TypeError` | the argument has the wrong type altogether | `"amount must be a number, got 'ten' (str)"` |
| `KeyError` / `LookupError` | a requested key or name doesn't exist | `"no contact called 'Sam'"` |
| `IndexError` | a position is out of range | `"page 9 requested, but there are 4 pages"` |
| `FileNotFoundError` | a needed file is missing (usually Python raises this for you) | |
| `NotImplementedError` | a feature isn't written yet | `"export to PDF is not implemented yet"` |
| `RuntimeError` | something went wrong that fits no other category | |

### Writing the message

A good error message answers three questions: **what** was wrong, **which value** caused
it, and **what was expected**. Compare:

```text
ValueError: invalid input
ValueError: phone number must contain 8 to 15 digits, got '05512' (5 digits)
```

The second one lets the reader fix the problem without opening your code. Putting the bad
value in with `!r` shows its quotes, so an empty string or a stray space is visible.

## Validating arguments: fail fast

The usual place to raise is at the **start** of a function, in a few **guard clauses**
that check the arguments before any real work happens. If the arguments are bad, the
function refuses immediately. This is called **failing fast**: the error appears right
where the bad value entered, not three functions later where it finally caused damage.

:::example Validating a percentage
**Problem.** Write `apply_discount(price, percent)` that returns the price after a
discount. It should refuse prices and percentages that aren't numbers, negative prices,
and percentages outside 0 to 100.

**Plan.** Two guard clauses for the types (`TypeError`), two for the values
(`ValueError`), then the one line of real work. One trap: `bool` is a kind of `int` in
Python (`isinstance(True, int)` is `True`), so a careless check would accept
`apply_discount(100, True)`. We reject booleans explicitly.

**Solution.**

```python run
def apply_discount(price, percent):
    """Return price reduced by percent per cent.

    Raises TypeError if either argument is not a number,
    and ValueError if price < 0 or percent is outside 0..100.
    """
    for name, value in [("price", price), ("percent", percent)]:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number, got {value!r} ({type(value).__name__})")
    if price < 0:
        raise ValueError(f"price can't be negative, got {price}")
    if not 0 <= percent <= 100:
        raise ValueError(f"percent must be between 0 and 100, got {percent}")
    return price * (1 - percent / 100)

print(apply_discount(80, 25))
for args in [(80, 125), (-5, 10), ("80", 10), (80, True)]:
    try:
        apply_discount(*args)
    except (TypeError, ValueError) as e:
        print(f"{type(e).__name__}: {e}")
```

**Check.** `80` with 25% off is `60.0`. The four bad calls each give a different, precise
message: 125 is out of range; `-5` is a negative price; `'80'` is a string, shown with its
quotes; and `True` is rejected as a `bool` rather than slipping through as the number 1.
The docstring says which exceptions the function raises and when: that's part of a
function's contract, as important as what it returns.
:::

Where should you validate? At the **boundaries**: the places where data enters your
program from outside (user input, files, the network) and the public functions other code
calls. Inside a module, once data has been checked, you don't need to re-check it in
every helper.

## Your own exception types

Built-in types say *what kind* of problem happened, but not *which part of your program*
is complaining. A contact-book program might want to distinguish "that phone number is
malformed" from "that contact already exists", and to let callers catch *all* contact-book
problems at once, without also catching unrelated `ValueError`s from elsewhere.

You make a new exception type with a **class** statement. You will learn classes properly
in *Objects and classes*; for exceptions, all you need is this pattern:

```python run
class ContactError(Exception):
    """Base class for every error in the contact book."""

class InvalidPhoneError(ContactError):
    """A phone number is malformed."""

class DuplicateContactError(ContactError):
    """A contact with that name already exists."""

print(issubclass(InvalidPhoneError, ContactError))
print(issubclass(ContactError, Exception))
```

Read `class InvalidPhoneError(ContactError):` as "a new exception type called
`InvalidPhoneError`, which is a kind of `ContactError`". The docstring is the whole body;
the new type inherits everything else, including the ability to carry a message. By
convention, exception type names end in `Error`. Now your types slot into the family tree
from lesson 5:

```text
Exception
 └── ContactError
      ├── InvalidPhoneError
      └── DuplicateContactError
```

Raising and catching them works exactly like the built-in ones, and catching the base
class catches every descendant:

```python run
class ContactError(Exception):
    """Base class for every error in the contact book."""

class InvalidPhoneError(ContactError):
    """A phone number is malformed."""

class DuplicateContactError(ContactError):
    """A contact with that name already exists."""

def add_contact(book, name, phone):
    digits = phone.replace(" ", "").removeprefix("+")
    if not digits.isdecimal() or not 8 <= len(digits) <= 15:
        raise InvalidPhoneError(f"{phone!r} is not a valid phone number")
    if name.casefold() in (n.casefold() for n in book):
        raise DuplicateContactError(f"there is already a contact called {name!r}")
    book[name] = phone

book = {}
for name, phone in [("Amina", "+966 55 123 4567"), ("Sam", "12-34"), ("amina", "0551234567")]:
    try:
        add_contact(book, name, phone)
        print("added", name)
    except ContactError as e:              # catches both kinds
        print(f"{type(e).__name__}: {e}")
print(book)
```

The loop catches `ContactError`, so it handles every contact-book problem in one place,
while still being able to print *which* problem it was. A caller that cares only about
duplicates could catch `DuplicateContactError` alone. That flexibility is the reason to
build a small hierarchy rather than one type.

:::aside Exceptions that carry data
An exception can carry more than a message. Because exception types are classes, you can
give them extra attributes by writing an `__init__` method, which the next module
explains. For example, an `InsufficientFundsError` could store `.balance` and `.amount`, so
that the code catching it can offer "you can withdraw at most 1,000". Until then, put the
important values in the message.
:::

## Re-raising and chaining

Sometimes you want to catch an exception, do something, and then let it continue. A bare
**`raise`**, on its own inside an `except` block, re-raises the exception being handled,
unchanged:

```python run
def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        print(f"(note for the log: failed to read {path!r})")
        raise                    # pass the same exception on to the caller

try:
    load("missing.txt")
except FileNotFoundError as e:
    print("the caller still sees:", type(e).__name__)
```

Other times, a low-level error should be **translated** into one that makes sense at a
higher level. A program reading its settings shouldn't bother its caller with
`JSONDecodeError: Expecting ',' delimiter: line 3 column 5`; it should say "the settings
file is damaged". But throwing away the original error would also throw away the clue to
*where* it's damaged. **Exception chaining** keeps both: `raise NewError(...) from e`
raises the new exception and records the original as its **cause**.

:::example Loading settings, with chaining
**Problem.** Write `load_settings(path)` that returns the settings dictionary from a JSON
file, raising a `SettingsError` with a clear message if the file is missing, isn't valid
JSON, or doesn't contain a JSON object, and keeping the original error as the cause.

**Plan.** Define `SettingsError`. Catch `FileNotFoundError` and `json.JSONDecodeError`
separately so each gets its own message, and raise `SettingsError(...) from e`. After a
successful load, check the type of the result with a guard clause; there's no original
error to chain there.

**Solution.**

```python run
import json, os, tempfile
os.chdir(tempfile.mkdtemp())   # practice folder, as in lesson 3

class SettingsError(Exception):
    """The settings file can't be used."""

def load_settings(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError as e:
        raise SettingsError(f"settings file {path!r} not found") from e
    except json.JSONDecodeError as e:
        raise SettingsError(f"settings file {path!r} is damaged (line {e.lineno})") from e
    if not isinstance(data, dict):
        raise SettingsError(f"settings file {path!r} must hold a JSON object, not {type(data).__name__}")
    return data

with open("good.json", "w", encoding="utf-8") as f:
    f.write('{"theme": "dark"}')
with open("broken.json", "w", encoding="utf-8") as f:
    f.write('{\n  "theme": "dark"\n  "font": 12\n}')
with open("list.json", "w", encoding="utf-8") as f:
    f.write("[1, 2]")

for path in ["good.json", "broken.json", "list.json", "nope.json"]:
    try:
        print(load_settings(path))
    except SettingsError as e:
        print("SettingsError:", e)
        print("   caused by:", repr(e.__cause__))
```

**Check.** The good file loads. The broken one is missing a comma at the end of line 2,
which the JSON parser notices on line 3 where it expected a comma; our message reports
that line, and the original `JSONDecodeError` is kept in `e.__cause__`. The list file is
valid JSON but the wrong shape, and its cause is `None` because nothing was chained. If a
`SettingsError` is never caught, the traceback shows *both* errors, joined by the line
"The above exception was the direct cause of the following exception", so whoever
debugs it sees the full story.
:::

If you deliberately want to hide the original error (because it would only confuse),
write `raise NewError(...) from None`.

## `assert` or `raise`? And how to test for errors

You met **`assert`** in *Docstrings and testing with assert*. It looks similar to a guard
clause, but it has a different job:

* **`raise`** is for problems that *can happen* when the program is used correctly: bad
  user input, a missing file, a caller passing a negative amount. Such checks must always
  run.
* **`assert`** is for things that *can't happen* unless the program itself has a bug: an
  internal promise, such as "this list is sorted here". Python can be run with
  assertions switched off (the `-O` option), so an `assert` must never be the only
  thing standing between bad input and your data.

The rule: **never validate input with `assert`**.

To test that a function *does* raise when it should, call it in a `try` block and fail the
test if no exception arrives. The `else` block of lesson 5 says exactly that:

```python run
def apply_discount(price, percent):
    if not 0 <= percent <= 100:
        raise ValueError(f"percent must be between 0 and 100, got {percent}")
    return price * (1 - percent / 100)

try:
    apply_discount(100, 150)
except ValueError as e:
    assert "between 0 and 100" in str(e), "the message should explain the range"
    print("test passed: raised", repr(e))
else:
    assert False, "apply_discount(100, 150) should have raised ValueError"
```

Testing the message too, not just the type, makes sure the error stays helpful. Testing
frameworks such as **pytest** (which you'll use in *Tools of the trade*) package this
pattern as `with pytest.raises(ValueError):`.

## Common mistakes

:::warning Raising traps
1. **Returning a special value instead of raising.** `return -1` or `return None` for
   "failed" relies on every caller checking; exceptions can't be ignored by accident.
2. **Vague messages.** `raise ValueError("bad")` helps nobody. Say what, show the value
   with `!r`, say what was expected.
3. **The wrong type.** A wrong *type* of argument is a `TypeError`; a right type with a bad
   *value* is a `ValueError`. Callers catch by type, so the choice matters.
4. **`raise ValueError` without a message, or `raise "message"`.** The second is not even
   allowed: you can only raise exception objects. Always pass a message.
5. **Validating with `assert`.** Assertions can be switched off. Use `if ...: raise`.
6. **Forgetting `from e` when translating errors.** Without it, the original clue is only
   loosely attached; with it, the traceback says plainly what caused what.
7. **Catching your own exception too early.** If a function raises and then catches its
   own error, nobody else ever learns about it. Raise in the function that detects the
   problem; catch in the code that can decide what to do.
:::

:::quiz Quick check
- q: "A function receives `age = \"forty\"` where it needs a number. Which exception should it raise?"
  options: ["`TypeError`", "`ValueError`", "`KeyError`", "`RuntimeError`"]
  answer: A
  solution: |
    1. The problem is the *type*: a string was given where a number was needed.
    2. Wrong type is `TypeError`; right type with an unacceptable value (like `-5`) would be `ValueError`.
    3. So the answer is **A**. C is for missing keys; D is a last resort for problems that fit no category.
- q: "With the classes below, which `except` clauses catch `raise InvalidPhoneError(\"x\")`? Select all that apply."
  type: multi
  code: |
    class ContactError(Exception):
        pass
    class InvalidPhoneError(ContactError):
        pass
    class DuplicateContactError(ContactError):
        pass
  options: ["`except InvalidPhoneError:`", "`except ContactError:`", "`except DuplicateContactError:`", "`except Exception:`", "`except ValueError:`"]
  answer: [A, B, D]
  solution: |
    1. An `except` clause matches the exception's own type and all its ancestors.
    2. The ancestors of `InvalidPhoneError` are `ContactError`, `Exception` and `BaseException`.
    3. A matches its own type; B and D match ancestors.
    4. C is a sibling, not an ancestor, so it doesn't match; E is unrelated, since `ContactError` derives from `Exception`, not `ValueError`.
    5. So the answer is **A, B and D**.
- q: "What is the main difference between `raise SettingsError(\"damaged\") from e` and plain `raise SettingsError(\"damaged\")` inside `except ... as e`?"
  options: ["`from e` records `e` as the explicit cause, shown as the direct cause in the traceback", "`from e` re-raises `e` instead of the new error", "Without `from e`, the new error can't be caught", "`from e` hides the original error"]
  answer: A
  solution: |
    1. `raise X from e` sets `X.__cause__ = e`, and the traceback then says the original was "the direct cause" of the new one.
    2. Without `from`, Python still attaches the original loosely (as the context, "during handling... another exception occurred"), which reads like a second, accidental error.
    3. So the answer is **A**. B is what a bare `raise` does; C is false, both can be caught; D is what `from None` does.
- q: "Why must input validation use `if ...: raise` rather than `assert`?"
  options: ["Assertions can be switched off with Python's `-O` option", "`assert` can only check numbers", "`assert` raises a `ValueError`, which is the wrong type", "`assert` runs only inside tests"]
  answer: A
  solution: |
    1. Running Python with `-O` removes all `assert` statements, so checks written with `assert` would silently vanish.
    2. Input validation must always run, so it needs a real `raise`.
    3. So the answer is **A**. B is false, `assert` takes any condition; C is false, it raises `AssertionError`; D is false, it runs wherever it's written unless optimisation is on.
:::

## Exercises

:::exercise [easy] A checked percentage
Write `check_percentage(p)` that returns `p` unchanged if it's a number (an `int` or a
`float`, but not a `bool`) from 0 to 100 inclusive. Otherwise raise `TypeError` for a
non-number and `ValueError` for a number out of range.

```python starter
def check_percentage(p):
    # your code here
    pass
```

```python tests
assert check_percentage(0) == 0 and check_percentage(100) == 100 and check_percentage(42.5) == 42.5
for bad, kind in [(101, ValueError), (-0.1, ValueError), ("50", TypeError), (None, TypeError), (True, TypeError)]:
    try:
        check_percentage(bad)
    except kind:
        pass
    else:
        assert False, f"check_percentage({bad!r}) should raise {kind.__name__}"
```

:::solution
```python
def check_percentage(p):
    if isinstance(p, bool) or not isinstance(p, (int, float)):
        raise TypeError(f"percentage must be a number, got {p!r}")
    if not 0 <= p <= 100:
        raise ValueError(f"percentage must be between 0 and 100, got {p}")
    return p
```
The type check comes first: comparing `"50"` with numbers would itself raise a confusing
`TypeError` from inside the comparison. The `bool` test must come before the `int` test
because `True` *is* an `int` to Python. The tests use the `try`/`except`/`else` pattern
to check that the right exception type is raised.
:::
:::

:::exercise [easy] Your first exception type
Define an exception type `EmptyNameError` that is a kind of `ValueError`, then write
`clean_name(name)` that returns the name with surrounding spaces removed, or raises
`EmptyNameError` with the message `"name must not be empty"` if nothing is left.

```python starter
# define EmptyNameError here

def clean_name(name):
    # your code here
    pass
```

```python tests
assert issubclass(EmptyNameError, ValueError), "EmptyNameError should be a kind of ValueError"
assert clean_name("  Amina ") == "Amina"
try:
    clean_name("   ")
except EmptyNameError as e:
    assert str(e) == "name must not be empty", str(e)
else:
    assert False, "blank names must raise EmptyNameError"
try:
    clean_name("")
except ValueError:
    pass          # callers that only know ValueError can still catch it
else:
    assert False
```

:::solution
```python
class EmptyNameError(ValueError):
    """A name was empty or only whitespace."""

def clean_name(name):
    name = name.strip()
    if not name:
        raise EmptyNameError("name must not be empty")
    return name
```
Making `EmptyNameError` a kind of `ValueError` (by writing `ValueError` in the brackets)
gives callers a choice: code that knows about your type can catch it precisely, and
code that only expects the usual `ValueError` still works, as the last test shows.
:::
:::

:::exercise [medium] Parse a time
Write `parse_time(text)` that turns `"HH:MM"` (24-hour clock, surrounding spaces allowed)
into a tuple `(hours, minutes)` of ints. Raise `ValueError` with a message containing:

* `"HH:MM"` if the text doesn't have exactly one `:` with digits on both sides,
* `"hour"` if the hour isn't 0 to 23,
* `"minute"` if the minute isn't 0 to 59.

```python starter
def parse_time(text):
    # your code here
    pass
```

```python tests
assert parse_time("09:30") == (9, 30)
assert parse_time(" 23:59 ") == (23, 59)
assert parse_time("0:05") == (0, 5)
for bad, word in [("930", "HH:MM"), ("9:3:0", "HH:MM"), ("ab:cd", "HH:MM"), (":30", "HH:MM"),
                  ("24:00", "hour"), ("12:60", "minute")]:
    try:
        parse_time(bad)
    except ValueError as e:
        assert word in str(e), f"message for {bad!r} should mention {word!r}: {e}"
    else:
        assert False, f"parse_time({bad!r}) should raise ValueError"
```

:::hint
`text.strip().split(":")` must give exactly two parts, each non-empty and `isdecimal()`.
Check that first, then convert and check each range separately so the message can say
which part is wrong.
:::

:::solution
```python
def parse_time(text):
    parts = text.strip().split(":")
    if len(parts) != 2 or not all(p.isdecimal() for p in parts):
        raise ValueError(f"time must look like HH:MM, got {text!r}")
    hours, minutes = int(parts[0]), int(parts[1])
    if not 0 <= hours <= 23:
        raise ValueError(f"hour must be 0 to 23, got {hours}")
    if not 0 <= minutes <= 59:
        raise ValueError(f"minute must be 0 to 59, got {minutes}")
    return hours, minutes
```
Checking the shape first means `int` can't fail with its own, less helpful message.
`isdecimal()` is `False` for empty strings, so `":30"` is caught by the same test. Each
range has its own message, so a user typing `24:00` learns that the *hour* is the problem,
not just that "the time" is wrong.
:::
:::

:::exercise [medium] A test helper for errors
Write `raises(exc_type, func, *args)` that calls `func(*args)` and returns `True` if it
raises `exc_type` (or a subclass of it), and `False` if it returns normally. Any other
exception must propagate.

```python starter
def raises(exc_type, func, *args):
    # your code here
    pass
```

```python tests
assert raises(ZeroDivisionError, lambda: 1 / 0)
assert raises(ValueError, int, "ten")
assert not raises(ValueError, int, "10")
assert raises(LookupError, lambda d: d["x"], {}), "KeyError is a kind of LookupError"
try:
    raises(KeyError, int, "ten")
    assert False, "the ValueError should propagate"
except ValueError:
    pass
```

:::hint
`try: func(*args)`, `except exc_type: return True`, `else: return False`. Anything else
isn't caught, so it propagates by itself.
:::

:::solution
```python
def raises(exc_type, func, *args):
    try:
        func(*args)
    except exc_type:
        return True
    else:
        return False
```
`except exc_type` uses a type stored in a variable, and like any `except` it matches
subclasses too. `*args` (from *Default, keyword and variable arguments*) passes the
remaining arguments on. This is a small version of `pytest.raises`: test frameworks are
built from exactly these pieces.
:::
:::

:::exercise [hard] Validate a whole contact
Define `ContactError(Exception)`. Write `validate_contact(contact)` that takes a dict with
keys `"name"`, `"phone"` and `"email"`, and returns a **cleaned** copy, or raises **one**
`ContactError` whose message lists **every** problem found, joined by `"; "`, in this order:

1. `"name is empty"` if the name is blank after stripping;
2. `"phone must have 8 to 15 digits"` unless the phone, after removing spaces, `-` and one
   leading `+`, is 8 to 15 decimal digits;
3. `"email must contain one @ with text on both sides"` unless the stripped email has
   exactly one `@` with something before and after it.

The cleaned copy has the stripped name, the phone with spaces and dashes removed (leading
`+` kept), and the email stripped and lower-cased. The input dict must not be changed.

```python starter
class ContactError(Exception):
    pass

def validate_contact(contact):
    # your code here
    pass
```

```python tests
c = {"name": " Amina ", "phone": "+966 55-123-4567", "email": " Amina@Example.COM "}
assert validate_contact(c) == {"name": "Amina", "phone": "+966551234567", "email": "amina@example.com"}
assert c["name"] == " Amina ", "the input must not be mutated"
try:
    validate_contact({"name": "  ", "phone": "12", "email": "a@@b"})
except ContactError as e:
    assert str(e) == ("name is empty; phone must have 8 to 15 digits; "
                      "email must contain one @ with text on both sides"), str(e)
else:
    assert False, "should raise ContactError"
try:
    validate_contact({"name": "Sam", "phone": "0551234567", "email": "sam@"})
except ContactError as e:
    assert str(e) == "email must contain one @ with text on both sides", str(e)
else:
    assert False
```

:::hint
Collect problems in a list, as in the username checker of lesson 1, and raise once at the
end if the list isn't empty: `raise ContactError("; ".join(problems))`. For the email,
`email.split("@")` must give exactly two non-empty parts.
:::

:::solution
```python
class ContactError(Exception):
    pass

def validate_contact(contact):
    problems = []
    name = contact["name"].strip()
    if not name:
        problems.append("name is empty")

    phone = contact["phone"].replace(" ", "").replace("-", "")
    digits = phone.removeprefix("+")
    if not (digits.isdecimal() and 8 <= len(digits) <= 15):
        problems.append("phone must have 8 to 15 digits")

    email = contact["email"].strip().lower()
    parts = email.split("@")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        problems.append("email must contain one @ with text on both sides")

    if problems:
        raise ContactError("; ".join(problems))
    return {"name": name, "phone": phone, "email": email}
```
Reporting every problem in one exception is kinder to users than making them fix one
field, resubmit, and discover the next. The function never assigns into `contact`; it
builds a brand-new dict, so the caller's data is untouched. This is close to the
validation you'll write for the module project, where the message goes straight to the
person typing.
:::
:::

:::exercise [hard] A configuration loader
Define `ConfigError(Exception)`. Write `load_config(path, required)` that loads a JSON
object from `path` and returns it, raising `ConfigError`:

* chained `from` the original error, if the file is missing (message contains `"not found"`)
  or isn't valid JSON (message contains `"invalid JSON"`);
* if the JSON isn't an object (message contains `"object"`);
* if any key in the list `required` is missing (message contains `"missing"` and every
  missing key, sorted, like `"missing keys: host, port"`).

```python starter
import json

class ConfigError(Exception):
    pass

def load_config(path, required):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
def write(name, text):
    with open(name, "w", encoding="utf-8") as f:
        f.write(text)
write("ok.json", '{"host": "example", "port": 8080, "debug": false}')
write("bad.json", '{"host": "example",}')
write("list.json", '["host"]')
write("partial.json", '{"debug": true}')

assert load_config("ok.json", ["host", "port"])["port"] == 8080

def error_for(path):
    try:
        load_config(path, ["port", "host"])
    except ConfigError as e:
        return e
    assert False, f"{path} should raise ConfigError"

e = error_for("missing.json")
assert "not found" in str(e) and isinstance(e.__cause__, FileNotFoundError), (e, e.__cause__)
e = error_for("bad.json")
assert "invalid JSON" in str(e) and isinstance(e.__cause__, json.JSONDecodeError)
e = error_for("list.json")
assert "object" in str(e)
e = error_for("partial.json")
assert "missing keys: host, port" in str(e), str(e)
```

:::hint
Catch `FileNotFoundError` and `json.JSONDecodeError` in two separate `except` blocks,
each ending in `raise ConfigError(...) from e`. After loading, use guard clauses: an
`isinstance(config, dict)` check, then `missing = sorted(k for k in required if k not in config)`.
:::

:::solution
```python
import json

class ConfigError(Exception):
    pass

def load_config(path, required):
    try:
        with open(path, encoding="utf-8") as f:
            config = json.load(f)
    except FileNotFoundError as e:
        raise ConfigError(f"config file {path!r} not found") from e
    except json.JSONDecodeError as e:
        raise ConfigError(f"config file {path!r} contains invalid JSON: {e}") from e
    if not isinstance(config, dict):
        raise ConfigError(f"config file {path!r} must contain a JSON object")
    missing = sorted(key for key in required if key not in config)
    if missing:
        raise ConfigError(f"config file {path!r} is missing keys: {', '.join(missing)}")
    return config
```
The callers of `load_config` need to know only one exception type, `ConfigError`,
whatever went wrong underneath, yet nothing is lost: `__cause__` keeps the original
`FileNotFoundError` or `JSONDecodeError` for anyone debugging. Including the parser's own
message (`{e}`) in ours tells a human exactly where the JSON broke. Sorting the missing
keys makes the message predictable, which the test relies on and users appreciate.
:::
:::

:::summary
- `raise SomeError("message")` stops the function and propagates like a built-in exception. Raise instead of returning special values: exceptions can't be ignored by accident.
- Choose the type carefully (`TypeError` for the wrong type, `ValueError` for a bad value, `LookupError` and friends for missing items) and write messages that say what was wrong, show the value with `!r` and say what was expected.
- Validate arguments with **guard clauses** at the top of a function, especially at the program's boundaries, so that errors **fail fast**. Remember that `bool` is a kind of `int`.
- Define your own types with `class MyError(BaseType): """docstring"""`, and group them under one base class so callers can catch them all at once.
- A bare `raise` inside `except` re-raises the current exception; `raise New(...) from e` translates it while keeping the original as `__cause__`.
- Use `assert` only for internal "can't happen" checks, never for input. Test that code raises with `try`/`except`/`else` (or `pytest.raises`).
:::
