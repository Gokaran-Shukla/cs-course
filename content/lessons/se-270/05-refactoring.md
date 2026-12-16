---
title: "Refactoring"
minutes: 85
objectives:
  - "Define refactoring as a behaviour-preserving change made in small, verified steps, and say when to do it"
  - "Protect untested code with characterisation (golden master) tests before changing it"
  - "Apply the core refactorings: extract function, rename, guard clauses, replace conditional with a table or polymorphism, split phase and introduce parameter object"
  - "Change a public interface without breaking its users, using a deprecation path"
---

You are asked to add one small feature to an invoicing function: a new VAT rate for medicine.
The function is sixty lines long, its variables are called `t`, `s`, `v` and `a`, it reads
items as tuples like `i[3]`, and the VAT rules are tangled up with the string formatting. You
could squeeze one more `elif` into the middle. Or you could spend half an hour first making the
code *easy to change* (without changing what it does) and then add the feature in two minutes.
Kent Beck put it this way: "make the change easy (warning: this may be hard), then make the
easy change." The first half of that is **refactoring**, and doing it without breaking anything
is a skill with a precise method.

## What refactoring is

Martin Fowler's book *Refactoring* defines it as *a change made to the internal structure of
software to make it easier to understand and cheaper to modify without changing its observable
behaviour*. Two words in that definition carry all the weight.

* **Without changing observable behaviour.** For every input, the refactored code gives the
  same output, raises the same errors and has the same effects as before. Adding a feature is
  not refactoring. Neither is fixing a bug, even a small one; that changes behaviour, and it
  should be its own, separate step.
* **Small steps.** A refactoring is a sequence of tiny transformations (rename one variable,
  extract one function), each of which keeps the program working. You run the tests after
  every step. If one fails, you undo that one step, which is cheap because it is small. Large
  "restructurings" that leave the code broken for days are not refactoring, and they are where
  most rewrites go wrong.

Kent Beck describes **two hats**: while you wear the *adding features* hat you do not change
structure, and while you wear the *refactoring* hat you do not change behaviour. You may swap
hats every few minutes, but you always know which one you are wearing, and your commits say so
("Extract VAT calculation into a function" is a separate commit from "Add VAT rate for
medicine").

When should you refactor? Some good moments:

| Moment | Why |
|---|---|
| **preparatory**: just before adding a feature | make the change easy, then make the easy change |
| **comprehension**: while reading code to understand it | rename what you have just worked out, so the next reader need not work it out again |
| **the rule of three**: the third time you write similar code | twice may be coincidence; three times is a pattern worth one function |
| **litter-pickup**: you pass something messy | leave the code a little better than you found it (strategic programming, lesson 1) |

And some moments to *leave it*: code that works and will not need to change, code that is about
to be deleted, and code with no tests and no time to add them (the next section is about that).

## The safety net: tests, and characterisation tests

Refactoring is only safe if you can tell, quickly, that behaviour did not change. Normally the
unit tests do this (lessons 2 and 3). But the code that most needs refactoring is often the code
with no tests at all. Michael Feathers, in *Working Effectively with Legacy Code*, defines
**legacy code** simply as *code without tests*, and his answer is the **characterisation test**:
a test that records what the code *does now*, not what it *should* do.

A quick way to write many characterisation tests at once is a **golden master** (also called
**approval** or **snapshot** testing): run the old code on a large, varied, reproducible set of
inputs, save the outputs, and after every refactoring step check that the new code produces
exactly the same outputs. You do not need to understand the code to do this, which is exactly
the point.

```python run
import random

def golden_master(func, cases):
    """Record the output (or the exception type) of func for every case."""
    results = []
    for args in cases:
        try:
            results.append(("ok", func(*args)))
        except Exception as e:
            results.append(("error", type(e).__name__))
    return results

def differences(func, cases, golden):
    now = golden_master(func, cases)
    return [(args, want, got) for args, want, got in zip(cases, golden, now) if want != got]

# Legacy code we do not fully understand yet:
def f(a, b):
    if a > b:
        a, b = b, a
    r = []
    while a <= b:
        if a % 3 == 0 and a % 5 != 0:
            r.append(a)
        a += 1
    return sum(r)

rng = random.Random(42)
cases = [(rng.randint(-50, 50), rng.randint(-50, 50)) for _ in range(500)]
golden = golden_master(f, cases)

# A refactored version: clearer names, no list, a generator expression.
def sum_of_threes_not_fives(low, high):
    low, high = min(low, high), max(low, high)
    return sum(n for n in range(low, high + 1) if n % 3 == 0 and n % 5 != 0)

print("differences:", differences(sum_of_threes_not_fives, cases, golden))
```

Characterisation tests freeze *bugs* as well as features. If you notice that the old code is
wrong, do not fix it in the middle of a refactoring: write it down, finish the refactoring with
the golden master still passing, then fix the bug as a separate, deliberate change with its own
test (and update the golden master on purpose).

:::warning Floating point and "the same behaviour"
Rearranging arithmetic on floats can change the last bits of a result: `(a + b) + c` and
`a + (b + c)` may differ, and even replacing a loop of `total += x` by `sum(xs)` can change the
answer, because from Python 3.12 `sum` adds floats with extra precision. Run this to see what
your Python does:

```python run
import sys
values = [0.1] * 10
total = 0
for v in values:
    total += v
print(sys.version.split()[0], "loop:", total, " sum():", sum(values))
```

When a golden master compares floats or formatted money, either keep the operations in the same
order while refactoring, or decide explicitly that the change is acceptable. (For money, the
real fix is to stop using floats: use integer cents or `decimal.Decimal`.)
:::

## A catalogue of refactorings

Fowler's catalogue names over sixty refactorings. A handful do most of the work. Each comes with
a **before** and an **after**; the behaviour is identical.

### Extract function, and rename

The most common refactoring. When a block of code needs a comment to say what it does, move it
into a function whose *name* says what it does, and pass in what it needs.

```python
# Before
def report(scores):
    # work out the mean, ignoring missing scores
    present = [s for s in scores if s is not None]
    m = sum(present) / len(present) if present else 0.0
    print(f"Mean: {m:.1f}")

# After
def mean_of_present(scores):
    present = [s for s in scores if s is not None]
    return sum(present) / len(present) if present else 0.0

def report(scores):
    print(f"Mean: {mean_of_present(scores):.1f}")
```

Its inverse, **inline function**, removes a function whose body is as clear as its name.
**Rename** (variables, functions, classes, modules) is the cheapest refactoring of all and,
with a good editor, fully automatic.

### Replace nested conditionals with guard clauses

Deep nesting hides the main path. A **guard clause** handles a special case at the top and
returns at once, so the rest of the function is the normal case at one level of indentation.

```python run
# Before
def pay_amount_before(employee):
    if employee["is_separated"]:
        result = 0
    else:
        if employee["is_retired"]:
            result = 0
        else:
            if employee["on_leave"]:
                result = employee["salary"] / 2
            else:
                result = employee["salary"]
    return result

# After
def pay_amount(employee):
    if employee["is_separated"] or employee["is_retired"]:
        return 0
    if employee["on_leave"]:
        return employee["salary"] / 2
    return employee["salary"]

# Check every combination of the three flags.
from itertools import product
for sep, ret, leave in product([False, True], repeat=3):
    e = {"is_separated": sep, "is_retired": ret, "on_leave": leave, "salary": 9000}
    assert pay_amount_before(e) == pay_amount(e)
print("same result for all 8 combinations")
```

With three boolean flags there are only eight cases, so we can check them *all*: a refactoring
of a small, finite input space can be verified exhaustively.

### Replace conditional with a table, or with polymorphism

A chain of `if`/`elif` that switches on a kind of thing (`"book"`, `"food"`) tends to be copied
into every function that cares about kinds: shotgun surgery (lesson 1). When each branch only
picks a *value*, replace the chain by a **table** (a dictionary). When each branch picks a whole
*behaviour*, and several functions switch on the same kinds, give each kind a class with its own
method: **replace conditional with polymorphism**.

```python
# Before
def shipping_cost(order):
    if order.method == "standard":
        return 5.0
    elif order.method == "express":
        return 12.0 + 0.5 * order.weight_kg
    elif order.method == "pickup":
        return 0.0
    raise ValueError(order.method)

# After: one small class per method; adding a method touches no existing code.
class Standard:
    def cost(self, order):
        return 5.0

class Express:
    def cost(self, order):
        return 12.0 + 0.5 * order.weight_kg

class Pickup:
    def cost(self, order):
        return 0.0

SHIPPING = {"standard": Standard(), "express": Express(), "pickup": Pickup()}

def shipping_cost(order):
    return SHIPPING[order.method].cost(order)   # KeyError for an unknown method
```

Note one small behaviour change hidden here: an unknown method used to raise `ValueError` and now
raises `KeyError`. A golden master that records exception types would catch it. Either keep the
old exception (`if order.method not in SHIPPING: raise ValueError(...)`) or decide, deliberately
and separately, that the change is acceptable.

### Split phase

When one piece of code does two different jobs one after the other, such as *parsing* text and
then *calculating* with the result, split it into two phases connected by a simple data
structure. Each phase can then be understood, tested and changed alone. The first lesson's
"functional core, imperative shell" exercise was a split phase.

```python
# Before: parsing and pricing interleaved
def order_total(text, prices):
    total = 0
    for line in text.splitlines():
        product, qty = line.split(":")
        total += prices[product.strip()] * int(qty)
    return total

# After: parse into data, then compute from data
def parse_order(text):
    items = []
    for line in text.splitlines():
        product, qty = line.split(":")
        items.append((product.strip(), int(qty)))
    return items

def price_order(items, prices):
    return sum(prices[product] * qty for product, qty in items)

def order_total(text, prices):
    return price_order(parse_order(text), prices)
```

### Introduce parameter object

When the same group of values travels together through many functions
(`start_day, start_month, end_day, end_month, year`), they are a concept waiting for a name.
Group them into one object, and behaviour that belongs to the group (how many nights? do two
ranges overlap?) has a natural home.

```python
# Before
def nights(start_day, start_month, end_day, end_month, year): ...
def overlaps(s1d, s1m, e1d, e1m, s2d, s2m, e2d, e2m, year): ...

# After
from dataclasses import dataclass
from datetime import date

@dataclass(frozen=True)
class Stay:
    start: date
    end: date

    def nights(self):
        return (self.end - self.start).days

    def overlaps(self, other):
        return self.start < other.end and other.start < self.end
```

Other refactorings you will use weekly: **replace magic number with named constant** (lesson 1),
**slide statements** (move related lines next to each other before extracting them),
**split loop** (a loop that does two things becomes two loops, each easy to extract), **remove
flag argument** (`report(data, True)` becomes `html_report(data)` and `text_report(data)`), and
**encapsulate variable** (replace direct access to shared data with functions, so you can later
change its representation; this leads into lesson 6).

## A refactoring session

:::example Refactor the invoice, one safe step at a time
**Problem.** Here is the invoicing function from the start of the lesson, in miniature. Items
are tuples `(name, unit_price, quantity, kind)`. Books have no VAT, food has 5% and everything
else 15%; gold customers get 10% off a total above 100. Refactor it so that adding a new VAT
rate is a one-line change, without changing its output for any input.

```python
def invoice(items, cust):
    s = "INVOICE\n"
    t = 0
    for i in items:
        if i[3] == "book":
            v = 0
        elif i[3] == "food":
            v = 0.05
        else:
            v = 0.15
        a = i[1] * i[2] * (1 + v)
        t = t + a
        s = s + i[0] + " x" + str(i[2]) + ": " + format(a, ".2f") + "\n"
    if cust == "gold" and t > 100:
        t = t - t * 0.1
    s = s + "TOTAL: " + format(t, ".2f")
    return s
```

**Plan.** There are no tests, so first build a golden master over 1,000 random invoices. Then
take small steps, rerunning the golden master after each:

1. Unpack the tuple into named variables: `for name, unit_price, quantity, kind in items`.
2. Rename `t`, `a`, `cust` to `total`, `amount`, `customer`.
3. Replace the VAT conditional with a table, `VAT_RATES`, and a default for "everything else".
4. Extract `line_amount(unit_price, quantity, kind)`.
5. Replace the discount's magic numbers with constants and extract `apply_discount`.
6. Split phase: compute the lines first, then format them, building the text with a list and
   `"\n".join`.

**Solution.** After all six steps (each one checked), the code reads like the specification:

```python run
import random

def invoice(items, cust):                     # the original, kept for the golden master
    s = "INVOICE\n"
    t = 0
    for i in items:
        if i[3] == "book":
            v = 0
        elif i[3] == "food":
            v = 0.05
        else:
            v = 0.15
        a = i[1] * i[2] * (1 + v)
        t = t + a
        s = s + i[0] + " x" + str(i[2]) + ": " + format(a, ".2f") + "\n"
    if cust == "gold" and t > 100:
        t = t - t * 0.1
    s = s + "TOTAL: " + format(t, ".2f")
    return s

# ---------------- after refactoring ----------------
VAT_RATES = {"book": 0.0, "food": 0.05}
STANDARD_VAT = 0.15
GOLD_THRESHOLD = 100
GOLD_DISCOUNT = 0.10

def line_amount(unit_price, quantity, kind):
    return unit_price * quantity * (1 + VAT_RATES.get(kind, STANDARD_VAT))

def apply_discount(total, customer):
    if customer == "gold" and total > GOLD_THRESHOLD:
        return total - total * GOLD_DISCOUNT
    return total

def invoice_text(items, customer):
    lines = [(name, quantity, line_amount(price, quantity, kind))
             for name, price, quantity, kind in items]
    total = 0
    for _name, _quantity, amount in lines:     # same order of additions as before
        total += amount
    total = apply_discount(total, customer)
    text = ["INVOICE"]
    text += [f"{name} x{quantity}: {amount:.2f}" for name, quantity, amount in lines]
    text.append(f"TOTAL: {total:.2f}")
    return "\n".join(text)

# ---------------- the golden master ----------------
def random_invoice(rng):
    items = [(rng.choice(["atlas", "dates", "kite", "ink"]), round(rng.uniform(0.5, 80), 2),
              rng.randint(1, 5), rng.choice(["book", "food", "toy", "pen"]))
             for _ in range(rng.randint(0, 6))]
    return items, rng.choice(["gold", "basic"])

rng = random.Random(0)
cases = [random_invoice(rng) for _ in range(1000)]
golden = [invoice(*case) for case in cases]
mismatches = [case for case, want in zip(cases, golden) if invoice_text(*case) != want]
print("mismatches:", len(mismatches))
print(invoice_text([("atlas", 45.0, 2, "book"), ("dates", 12.5, 4, "food")], "gold"))
```

**Check.** No mismatches on 1,000 random invoices, including empty ones and gold customers on
both sides of the threshold. Now the feature: medicine at 0% VAT is the single line
`VAT_RATES = {"book": 0.0, "food": 0.05, "medicine": 0.0}`, made with the *feature* hat on, in its
own commit, with its own test. Notice the comment on the `total` loop: using `sum` there would be
neater, but on Python 3.12 and later it can round differently in the last digit, and the golden
master would (rightly) flag it.
:::

## Refactoring at scale, and changing public interfaces

**Tools.** Editors such as VS Code and PyCharm perform common refactorings (rename, extract
function or variable, move) automatically, updating every reference in the project. They
understand the code's structure, so they do not rename the word `total` inside a string or a
comment by mistake, as search-and-replace would. For changes across hundreds of files, teams
write **codemods**: programs that parse code into a syntax tree, transform it and print it back.
LibCST and the standard library's `ast` module are the usual starting points in Python.

**Public interfaces.** Inside your own code, a rename updates every caller in one commit. But
when other people's code calls yours (a library, a shared module, a web API), you cannot change
their code. Then you need a **deprecation path**: add the new name, keep the old one working
for a while as a thin wrapper that warns its users, and remove it only in a later version,
announced in advance.

:::example Rename a public function without breaking its users
**Problem.** Your library exposes `calc(p, d)` (lesson 1's discounted price). You want to rename it
`discounted_price(price, days_before_travel)`, but other teams call `calc`. Make the change so that
old code keeps working and its authors are told to update.

**Plan.** Move the real code to the new name. Keep `calc` as a one-line wrapper that issues a
`DeprecationWarning` (the standard category for this) and calls the new function. Test both
names, and test that the warning is issued.

**Solution.**

1. Write `discounted_price` with good names (a refactoring of the body).
2. Turn `calc` into a wrapper with `warnings.warn(..., DeprecationWarning, stacklevel=2)`.
   `stacklevel=2` makes the warning point at the *caller's* line, which is the line that needs
   changing.
3. Check with `warnings.catch_warnings(record=True)`.

```python run
import warnings

def discounted_price(price, days_before_travel):
    """Price after the short-notice discount."""
    if days_before_travel > 7:
        return price
    return price * 0.8 if price > 50 else price

def calc(p, d):
    """Deprecated since version 2.4; use discounted_price. Will be removed in 3.0."""
    warnings.warn("calc() is deprecated; use discounted_price()", DeprecationWarning, stacklevel=2)
    return discounted_price(p, d)

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    old = calc(80, 3)
    new = discounted_price(80, 3)

print("old name:", old, " new name:", new)
print("warnings:", [(w.category.__name__, str(w.message)) for w in caught])
assert old == new and len(caught) == 1
```

**Check.** Both names give the same result; only the old one warns. Python hides
`DeprecationWarning` by default except in code run directly as `__main__` and in test runs
(pytest shows them in its summary), so library users see it exactly where it helps: while
developing and testing. After the announced number of releases, delete `calc`.
:::

**Refactor or rewrite?** When code is very bad, rewriting it from scratch is tempting. It is
usually a mistake: the old code embodies years of bug fixes and special cases that nobody wrote
down, and a rewrite must rediscover them all while delivering nothing new. The safer path is the
**strangler fig** pattern (named by Martin Fowler after a vine that slowly grows round a tree):
build the new structure alongside the old, move callers over one at a time, and remove the old
code when nothing uses it, with tests and golden masters checking each step.

:::warning Common mistakes
1. **Refactoring and changing behaviour in the same step.** If the tests fail, you cannot tell
   whether the refactoring or the "small fix" broke them. Wear one hat at a time and commit
   separately.
2. **Big-bang refactoring.** Changing everything and running the tests at the end produces a
   hundred failures and no idea where they came from. Take steps small enough that you could
   undo the last one without thinking.
3. **Refactoring without a safety net.** No tests means no refactoring. Write characterisation
   tests (or a golden master) first, even if you do not yet know what the code should do.
4. **"Fixing" bugs during a golden-master refactoring.** The master will (correctly) fail.
   Finish the refactoring, then fix the bug separately and update the master deliberately.
5. **Search-and-replace renames.** Replacing `total` everywhere also changes `subtotal`, strings
   and comments. Use the editor's rename, which understands scopes.
6. **Breaking a public interface.** Renaming a function other people call breaks their code.
   Add the new name, deprecate the old one, remove it later.
7. **Refactoring code that does not need it.** Code that works and will not change is not worth
   the risk. Refactor where you are about to work.
:::

:::quiz Quick check
- q: "Which of these changes is a refactoring?"
  options: ["Making `mean([])` raise `ValueError` instead of `ZeroDivisionError`", "Renaming a local variable `t` to `total` everywhere in a function", "Adding a VAT rate for medicine", "Making a slow function twice as fast by caching, which also changes its output for one input"]
  answer: B
  solution: |
    1. A refactoring changes structure without changing observable behaviour.
    2. Renaming a local variable consistently changes nothing a caller can observe: **B**.
    3. A changes which exception is raised, which callers can see. C adds a feature. D changes an output, so it is not behaviour-preserving even though speed-ups alone could be.
- q: "Legacy code has no tests and you do not fully understand it. What should you do before refactoring it?"
  options: ["Rewrite it from scratch", "Write characterisation tests that record what it does now", "Fix every bug you can see first", "Refactor it in one large step so the tests only run once"]
  answer: B
  solution: |
    1. Without a safety net you cannot tell whether a change preserved behaviour.
    2. Characterisation (golden master) tests record current behaviour, without needing to know if it is right: **B**.
    3. A throws away years of embedded knowledge. C mixes behaviour changes into the work. D is the big-bang approach, which leaves you unable to locate failures.
- q: "A function `discount(customer)` contains an `if`/`elif` chain on `customer.tier`, and five other functions have the same chain. Which refactoring fits best?"
  options: ["Inline function", "Replace conditional with polymorphism (or a table)", "Introduce parameter object", "Split loop"]
  answer: B
  solution: |
    1. Several functions switching on the same kinds is the shotgun-surgery smell: adding a tier means editing six places.
    2. Giving each tier one object that knows its own behaviour (or one table) puts the knowledge in one place: **B**.
    3. A removes a function; C groups parameters that travel together; D separates a loop doing two jobs. None of them addresses the repeated switch.
- q: "You rename a library function that other teams call. Which steps belong to a good deprecation path? Select all that apply."
  type: multi
  options: ["Keep the old name as a wrapper that calls the new function", "Issue a `DeprecationWarning` from the old name", "Delete the old name in the same release", "Announce when the old name will be removed"]
  answer: [A, B, D]
  solution: |
    1. A keeps existing callers working.
    2. B tells them, at the line that needs changing (with `stacklevel=2`), that they should update.
    3. D gives them time to do it.
    4. C breaks every caller at once, which is exactly what the path avoids.
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Guard clauses
Rewrite `ticket_label` as `ticket_label_clean` using guard clauses instead of nesting. It must give
the same result as the original for every combination of its inputs (the tests check all of them).

```python starter
def ticket_label(age, is_member, is_cancelled):
    if not is_cancelled:
        if age >= 0:
            if age < 18:
                label = "child"
            else:
                if is_member:
                    label = "member"
                else:
                    label = "adult"
        else:
            label = "invalid"
    else:
        label = "cancelled"
    return label

def ticket_label_clean(age, is_member, is_cancelled):
    # your code here
    pass
```

```python tests
for age in [-1, 0, 17, 18, 40]:
    for member in (False, True):
        for cancelled in (False, True):
            want = ticket_label(age, member, cancelled)
            got = ticket_label_clean(age, member, cancelled)
            assert got == want, f"{(age, member, cancelled)}: expected {want}, got {got}"
```

:::solution
```python
def ticket_label(age, is_member, is_cancelled):
    if not is_cancelled:
        if age >= 0:
            if age < 18:
                label = "child"
            else:
                if is_member:
                    label = "member"
                else:
                    label = "adult"
        else:
            label = "invalid"
    else:
        label = "cancelled"
    return label

def ticket_label_clean(age, is_member, is_cancelled):
    if is_cancelled:
        return "cancelled"
    if age < 0:
        return "invalid"
    if age < 18:
        return "child"
    return "member" if is_member else "adult"
```
The order of the guards matters: in the original, cancellation is checked first, so a cancelled
ticket with a negative age is `"cancelled"`, not `"invalid"`. Guard clauses handle the special
cases first and leave the normal case at the bottom, with no nesting. The tests compare against
the original on every combination, a tiny golden master.
:::
:::

:::exercise [easy] Extract a function
`grade_report` repeats the same "clamp to the range 0 to 100" logic three times. Extract it into
`clamp(value, low=0, high=100)` and use it, keeping the behaviour of `grade_report` identical.

```python starter
def grade_report(coursework, exam, bonus):
    if coursework < 0:
        coursework = 0
    elif coursework > 100:
        coursework = 100
    if exam < 0:
        exam = 0
    elif exam > 100:
        exam = 100
    final = 0.4 * coursework + 0.6 * exam + bonus
    if final < 0:
        final = 0
    elif final > 100:
        final = 100
    return round(final, 1)

# write clamp and a new grade_report here
```

```python tests
assert clamp(-5) == 0 and clamp(105) == 100 and clamp(42) == 42
assert clamp(7, low=10, high=20) == 10 and clamp(25, low=10, high=20) == 20
def original(coursework, exam, bonus):
    coursework = min(max(coursework, 0), 100)
    exam = min(max(exam, 0), 100)
    return round(min(max(0.4 * coursework + 0.6 * exam + bonus, 0), 100), 1)
for cw in [-10, 0, 55, 100, 120]:
    for ex in [-3, 0, 70, 100, 140]:
        for b in [-50, 0, 5, 30]:
            assert grade_report(cw, ex, b) == original(cw, ex, b), (cw, ex, b)
```

:::solution
```python
def clamp(value, low=0, high=100):
    """Return value limited to the range low..high."""
    if value < low:
        return low
    if value > high:
        return high
    return value

def grade_report(coursework, exam, bonus):
    final = 0.4 * clamp(coursework) + 0.6 * clamp(exam) + bonus
    return round(clamp(final), 1)
```
Three copies of the same rule become one function with a name that says what it does, and
`grade_report` now reads as one line of arithmetic. If the rule ever changes (say, marks may go to
110), it changes in one place. The default arguments keep the common call short while the general
version stays available.
:::
:::

:::exercise [medium] Replace a conditional with a table
Refactor `area(shape)` so that the formulas live in a dictionary `AREA_FORMULAS` that maps each
kind to a function of the shape's dictionary. `area` must keep raising `ValueError` for an unknown
kind. Adding a new shape should then need only a new entry in the table.

```python starter
import math

def area(shape):
    kind = shape["kind"]
    if kind == "circle":
        return math.pi * shape["r"] ** 2
    elif kind == "rectangle":
        return shape["w"] * shape["h"]
    elif kind == "triangle":
        return 0.5 * shape["base"] * shape["height"]
    else:
        raise ValueError(f"unknown shape {kind!r}")

# write AREA_FORMULAS and a new area here
```

```python tests
import math
assert math.isclose(area({"kind": "circle", "r": 2}), 4 * math.pi)
assert area({"kind": "rectangle", "w": 3, "h": 4}) == 12
assert area({"kind": "triangle", "base": 6, "height": 5}) == 15
try:
    area({"kind": "hexagon"})
except ValueError:
    pass
else:
    raise AssertionError("unknown kinds must still raise ValueError")
assert set(AREA_FORMULAS) == {"circle", "rectangle", "triangle"}
AREA_FORMULAS["square"] = lambda s: s["side"] ** 2
assert area({"kind": "square", "side": 3}) == 9, "a new table entry should just work"
```

:::solution
```python
import math

AREA_FORMULAS = {
    "circle": lambda s: math.pi * s["r"] ** 2,
    "rectangle": lambda s: s["w"] * s["h"],
    "triangle": lambda s: 0.5 * s["base"] * s["height"],
}

def area(shape):
    kind = shape["kind"]
    if kind not in AREA_FORMULAS:
        raise ValueError(f"unknown shape {kind!r}")
    return AREA_FORMULAS[kind](shape)
```
Functions are values (prog-210), so a dictionary can map each kind to its formula. The explicit
membership check preserves the old `ValueError`: without it, an unknown kind would raise
`KeyError`, a behaviour change that a careful golden master would catch. New shapes now need one
line and no edits to `area`.
:::
:::

:::exercise [medium] A golden master helper
Write `record(func, cases)`, which returns a list with one entry per case (each case is a tuple
of arguments): `("ok", result)` if the call returns, or `("error", exception class name)` if it
raises. Then write `regressions(func, cases, golden)`, which returns the list of cases whose
current entry differs from the one in `golden`.

```python starter
def record(func, cases):
    # your code here
    pass

def regressions(func, cases, golden):
    # your code here
    pass
```

```python tests
def old(a, b):
    return a // b

def different(a, b):
    return int(a / b)

cases = [(7, 2), (-7, 2), (7, -2), (0, 5), (1, 0), (9, 3)]
golden = record(old, cases)
assert golden[0] == ("ok", 3) and golden[1] == ("ok", -4)
assert golden[4] == ("error", "ZeroDivisionError")
assert regressions(old, cases, golden) == []
assert regressions(different, cases, golden) == [(-7, 2), (7, -2)], regressions(different, cases, golden)
```

:::solution
```python
def record(func, cases):
    results = []
    for args in cases:
        try:
            results.append(("ok", func(*args)))
        except Exception as e:
            results.append(("error", type(e).__name__))
    return results

def regressions(func, cases, golden):
    now = record(func, cases)
    return [case for case, want, got in zip(cases, golden, now) if want != got]
```
Recording exceptions as well as results matters: a refactoring that turns a crash into a quiet
wrong answer (or a `ValueError` into a `KeyError`) is a behaviour change too. The example shows a
classic trap: `int(a / b)` rounds towards zero, while `//` rounds down, so the two disagree on
negative numbers, exactly the cases a few hand-picked positive tests would miss.
:::
:::

:::exercise [hard] Introduce a parameter object
Two functions take the same five values describing a stay in a hotel. Introduce a frozen
dataclass `Stay(start, end)` holding two `datetime.date` objects, with methods `nights()` and
`overlaps(other)` (two stays overlap if they share at least one night: a stay ending on the day
another starts does not overlap it). Raise `ValueError` from `Stay` if `end` is not after `start`.
Then rewrite `price(stay, nightly_rate)` to use it: nightly rate times nights, with every 7th
night free.

```python starter
from dataclasses import dataclass
from datetime import date

def nights_old(start_day, start_month, end_day, end_month, year):
    return (date(year, end_month, end_day) - date(year, start_month, start_day)).days

def price_old(start_day, start_month, end_day, end_month, year, nightly_rate):
    n = nights_old(start_day, start_month, end_day, end_month, year)
    return (n - n // 7) * nightly_rate

# write Stay and price(stay, nightly_rate) here
```

```python tests
from datetime import date
s = Stay(date(2026, 12, 20), date(2026, 12, 27))
assert s.nights() == 7
assert price(s, 100) == price_old(20, 12, 27, 12, 2026, 100) == 600
assert price(Stay(date(2026, 1, 1), date(2026, 1, 3)), 80) == 160
assert s.overlaps(Stay(date(2026, 12, 26), date(2026, 12, 30)))
assert not s.overlaps(Stay(date(2026, 12, 27), date(2026, 12, 29))), "checking out the day another checks in is fine"
assert not Stay(date(2026, 12, 27), date(2026, 12, 29)).overlaps(s)
for bad in [(date(2026, 5, 2), date(2026, 5, 2)), (date(2026, 5, 3), date(2026, 5, 1))]:
    try:
        Stay(*bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"Stay{bad} should raise ValueError")
try:
    s.start = date(2026, 1, 1)
except Exception:
    pass
else:
    raise AssertionError("Stay should be frozen")
```

:::hint
A frozen dataclass can still validate in `__post_init__`, which runs after the generated
`__init__`. Two half-open intervals `[start, end)` overlap exactly when
`self.start < other.end and other.start < self.end`.
:::

:::solution
```python
from dataclasses import dataclass
from datetime import date

def nights_old(start_day, start_month, end_day, end_month, year):
    return (date(year, end_month, end_day) - date(year, start_month, start_day)).days

def price_old(start_day, start_month, end_day, end_month, year, nightly_rate):
    n = nights_old(start_day, start_month, end_day, end_month, year)
    return (n - n // 7) * nightly_rate

FREE_EVERY = 7

@dataclass(frozen=True)
class Stay:
    start: date
    end: date

    def __post_init__(self):
        if self.end <= self.start:
            raise ValueError(f"a stay must end after it starts: {self.start} to {self.end}")

    def nights(self):
        return (self.end - self.start).days

    def overlaps(self, other):
        return self.start < other.end and other.start < self.end

def price(stay, nightly_rate):
    n = stay.nights()
    return (n - n // FREE_EVERY) * nightly_rate
```
The five loose values become one concept with a name, an invariant (end after start, checked
once in `__post_init__` instead of in every function) and behaviour of its own. Using `date`
objects also fixes a hidden limitation of the old interface: a single `year` parameter could not
describe a stay over New Year. Making it frozen means a `Stay` can never be changed into an invalid
one after it is checked (lesson 1: make illegal states unrepresentable).
:::
:::

:::exercise [hard] Split phase
`summary` parses lines like `"2026-12-03,Jeddah,120.50"` and totals the amounts per city in
one tangled loop, skipping blank lines and lines starting with `#`. Split it into
`parse_sales(lines)`, returning a list of `(day, city, amount)` tuples, and
`totals_by_city(sales)`, returning a dictionary; then write `summary_new(lines)` that combines
them and returns exactly what `summary` returns, for any input (including raising the same
exception type for a malformed line).

```python starter
def summary(lines):
    out = {}
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        d, c, a = ln.split(",")
        c = c.strip().title()
        out[c] = round(out.get(c, 0) + float(a), 2)
    return out

# write parse_sales, totals_by_city and summary_new here
```

```python tests
import random
lines = ["# December sales", "2026-12-03,Jeddah,120.50", "", "2026-12-03, turaif ,30",
         "2026-12-04,jeddah,9.75"]
assert parse_sales(lines) == [("2026-12-03", "Jeddah", 120.5), ("2026-12-03", "Turaif", 30.0),
                              ("2026-12-04", "Jeddah", 9.75)]
assert totals_by_city(parse_sales(lines)) == {"Jeddah": 130.25, "Turaif": 30.0}
rng = random.Random(5)
for _ in range(300):
    case = []
    for _ in range(rng.randint(0, 8)):
        kind = rng.random()
        if kind < 0.1:
            case.append("")
        elif kind < 0.2:
            case.append("# note")
        else:
            case.append(f"2026-12-{rng.randint(1, 31):02d},{rng.choice(['jeddah', ' Turaif', 'RIYADH '])},{rng.randint(0, 9999) / 100}")
    assert summary_new(case) == summary(case), case
for bad in [["2026-12-01,Jeddah"], ["x,y,z"]]:
    try:
        summary(bad)
    except Exception as e:
        expected = type(e)
    try:
        summary_new(bad)
    except Exception as e:
        assert type(e) is expected, f"{bad}: expected {expected.__name__}, got {type(e).__name__}"
    else:
        raise AssertionError(f"{bad} should raise {expected.__name__}")
```

:::hint
`parse_sales` does everything that only looks at one line: stripping, skipping, splitting,
tidying the city name and converting the amount with `float`. `totals_by_city` keeps the
accumulation, including the `round(..., 2)` after *each* addition, because rounding once at the
end can give a different answer.
:::

:::solution
```python
def summary(lines):
    out = {}
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        d, c, a = ln.split(",")
        c = c.strip().title()
        out[c] = round(out.get(c, 0) + float(a), 2)
    return out

def parse_sales(lines):
    """Turn raw lines into (day, city, amount) tuples, skipping blanks and comments."""
    sales = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        day, city, amount = line.split(",")
        sales.append((day, city.strip().title(), float(amount)))
    return sales

def totals_by_city(sales):
    totals = {}
    for _day, city, amount in sales:
        totals[city] = round(totals.get(city, 0) + amount, 2)
    return totals

def summary_new(lines):
    return totals_by_city(parse_sales(lines))
```
The first phase knows about text; the second only about data. Each can now be tested alone,
and a new input format (say, JSON) needs only a new parser. Two details keep the behaviour
identical: errors still come from the same operations (`split` unpacking raises `ValueError` for
a missing field, `float("z")` raises `ValueError`), and the rounding still happens after every
addition. The random comparison against `summary` is a golden master in miniature.
:::
:::

:::summary
- **Refactoring** changes a program's structure without changing its observable behaviour, in small steps, testing after each. Adding features and fixing bugs are separate steps: wear one hat at a time.
- Refactor to prepare for a change, to record what you have understood, and when duplication reaches three; leave alone code that works and will not change.
- Untested code needs **characterisation tests** first; a **golden master** records current outputs (and exceptions) on many reproducible inputs. Beware float arithmetic, where reordering changes results.
- Core refactorings: **extract function** and **rename**, **guard clauses** for nested conditionals, **replace conditional with a table or polymorphism**, **split phase**, **introduce parameter object**, named constants.
- Use your editor's automatic refactorings, and codemods for large changes. Change public interfaces through a **deprecation path**: new name, old name warning with `DeprecationWarning`, removal later.
- Prefer gradual replacement (the strangler fig) to a big rewrite.
:::
