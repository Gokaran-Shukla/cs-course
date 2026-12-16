---
title: "What makes code good?"
minutes: 75
objectives:
  - "Describe code quality as correctness, clarity and changeability, and recognise complexity by its three symptoms"
  - "Write a function's specification as preconditions and postconditions, and check it at run time with assertions and contract decorators"
  - "Keep a class consistent with an invariant that every public method preserves"
  - "Improve names, constants and structure so that code shows its intent, and name the code smells that hide it"
---

Here are two functions that pass exactly the same tests. Both turn an exam mark into a
letter grade.

```python
def g(m):
    if m >= 0:
        if m <= 100:
            if m >= 70:
                return "A"
            else:
                if m >= 60:
                    return "B"
                else:
                    if m >= 50:
                        return "C"
                    else:
                        return "F"
    return None
```

```python
GRADE_BOUNDARIES = [(70, "A"), (60, "B"), (50, "C"), (0, "F")]

def letter_grade(mark):
    """Return the letter grade for a mark from 0 to 100."""
    if not 0 <= mark <= 100:
        raise ValueError(f"mark must be between 0 and 100, got {mark}")
    for lowest_mark, grade in GRADE_BOUNDARIES:
        if mark >= lowest_mark:
            return grade
```

A computer cannot tell them apart. But next term the department adds a grade D for marks of
40 to 49 and moves the pass mark. Which function would you rather change, at the end of a
long day, knowing that a mistake puts the wrong grade on 300 transcripts? This lesson is
about what makes the second one better, how to say precisely what a function *should* do,
and how to make the computer check it. It opens a module about **software construction**:
the craft of writing code that is correct, readable and easy to change.

## Correct, clear and changeable

Code is read far more often than it is written, and most of the cost of software comes
after the first version works: fixing it, extending it, and explaining it to the next
person. So "good" means three things, in this order:

1. **Correct**: it does what it is supposed to do, for every input it is supposed to
   accept, and fails clearly for the rest.
2. **Clear**: a competent reader can tell what it does and why, quickly.
3. **Changeable**: a likely change to the requirements needs a small, local change to the
   code.

The enemy of all three is **complexity**. John Ousterhout, in *A Philosophy of Software
Design*, defines it as anything about the structure of a system that makes it hard to
understand and modify, and names its three symptoms:

| Symptom | What it feels like | In the grade example |
|---|---|---|
| **Change amplification** | a simple change needs edits in many places | adding grade D means rewriting the nested `if`s |
| **Cognitive load** | you must hold a lot in your head to change anything safely | tracking five levels of nesting and which `else` belongs to which `if` |
| **Unknown unknowns** | you cannot tell what you need to change, or what you might break | `g` quietly returns `None` for 150; callers may print "None" on a transcript |

He also names its two causes. **Dependencies** are pieces of code that cannot be
understood or changed in isolation: change one and you must change the other.
**Obscurity** is important information that is not obvious: a name that says nothing, a
rule hidden in a number, a behaviour nobody wrote down. Almost every technique in this
module attacks one of the two. Tests (lessons 2 and 3) make it safe to change code that
depends on other code. Refactoring (lesson 5) reshapes code without changing what it does.
Modules (lesson 6) limit dependencies. Documentation (lesson 7) removes obscurity.

:::note Complexity is incremental
No single shortcut makes a program unmaintainable. It is the hundredth small one: one more
flag argument, one more copy of a formula, one more variable called `tmp2`. Ousterhout
calls the habit of only making the code work **tactical programming**, and the habit of
also leaving the design a little better each time **strategic programming**. The second
costs perhaps 10 to 20 percent more time today and pays it back many times over.
:::

## Names, constants and intent

The cheapest way to remove obscurity is to choose good names. A good name says what a
value *means*, not how it is stored, and it is precise enough that a reader can guess what
it is without looking at its definition.

| Instead of | Write | Why |
|---|---|---|
| `d`, `tmp`, `data2` | `days_overdue`, `pending_orders` | say what it is |
| `l` (looks like `1`) | `lengths` | readable in any font |
| `flag`, `check` | `is_overdue`, `has_paid` | a boolean reads as a yes/no question |
| `process(x)` | `normalise_email(address)` | a function name is a verb phrase saying what it does |
| `if t > 86400:` | `if elapsed > SECONDS_PER_DAY:` | a **magic number** becomes a named constant |
| `get_list_of_users_dict()` | `users_by_id()` | describe the meaning, not the type |

A **magic number** is a literal value whose meaning is not obvious from the code. Giving
it a name in capital letters (Python's convention for constants) explains it *and* puts it
in one place, so a change of rule is a change of one line. Here is a small function before
and after naming. Both give the same answers; only one explains itself.

```python run
# Before: what are 0.2, 50 and 7?
def calc(p, d):
    if d > 7:
        return p
    return p - p * 0.2 if p > 50 else p

# After: the same rules, now with their meaning written down.
EARLY_BOOKING_DAYS = 7          # discount only for bookings this many days ahead or less
DISCOUNT_THRESHOLD = 50         # only orders above this price are discounted
DISCOUNT_RATE = 0.20

def discounted_price(price, days_before_travel):
    if days_before_travel > EARLY_BOOKING_DAYS:
        return price
    if price > DISCOUNT_THRESHOLD:
        return price * (1 - DISCOUNT_RATE)
    return price

for price, days in [(40, 3), (80, 3), (80, 10), (50, 0)]:
    print(price, days, "->", calc(price, days), discounted_price(price, days))
```

Notice what naming revealed: the constant `EARLY_BOOKING_DAYS` says "discount for bookings
made *within a week*", which sounds backwards for an "early booking" discount. Was the
original rule a bug? Nobody could ask that question about `d > 7`. Good names make wrong
code *look* wrong.

## Specifications: saying what a function should do

"Correct" only means something relative to a **specification** (or **spec**): a precise
statement of what a piece of code should do. For a function, the standard form is a
contract between the function and whoever calls it, an idea Bertrand Meyer called
**design by contract** and built into his language Eiffel:

* A **precondition** is what must be true when the function is called. It is the *caller's*
  obligation. Example: `isqrt(n)` requires `n` to be a whole number with `n >= 0`.
* A **postcondition** is what the function promises will be true when it returns, provided
  the precondition held. It is the *function's* obligation. Example: `isqrt(n)` returns
  `r` with $r^2 \le n < (r+1)^2$.

The postcondition says *what* the answer is without saying *how* to compute it. That makes
it a perfect test: it can check any answer, however it was found. Here is an integer square
root by bisection, with its contract checked by `assert` statements:

```python run
def isqrt(n):
    """Return the largest whole number r with r*r <= n."""
    assert isinstance(n, int) and n >= 0, f"precondition: n must be an int >= 0, got {n!r}"
    low, high = 0, n + 1             # the answer lies in [low, high)
    while high - low > 1:
        mid = (low + high) // 2
        if mid * mid <= n:
            low = mid
        else:
            high = mid
    r = low
    assert r * r <= n < (r + 1) * (r + 1), f"postcondition failed for n={n}: r={r}"
    return r

for n in [0, 1, 2, 15, 16, 17, 10**12 + 7]:
    print(n, isqrt(n))
```

The comment `# the answer lies in [low, high)` is a **loop invariant**: a statement that is
true before the loop starts and stays true after every iteration. When the loop ends,
`high - low == 1`, so the invariant tells you the answer is exactly `low`. Writing the
invariant down is how you convince yourself (and a reader) that a loop is right.

### Assertions or exceptions?

Python offers two ways to reject a bad situation, and they mean different things.

* `raise ValueError(...)` (or `TypeError`) is for **bad input from outside**: a user typed
  nonsense, a file is malformed. It is part of the function's documented behaviour, and
  callers may catch it.
* `assert` is for **programmer errors**: something that can only happen if there is a bug.
  A failing assertion means "the code is wrong, stop now". Assertions can be switched off
  with `python -O`, so never put a check that *must* happen, or code with side effects,
  inside an `assert`.

In the grade example, `letter_grade(150)` raises `ValueError` because marks come from
spreadsheets that people type into. The postcondition in `isqrt` is an `assert` because if
it ever fails, the bug is in `isqrt` itself.

### Contracts as decorators

Checking contracts inside the body mixes them with the logic. With a decorator (prog-210)
you can attach them from outside, which keeps the body clean and puts the spec right above
the `def` where a reader looks first:

```python run
import functools

def contract(pre=None, post=None):
    """Check pre(*args) before the call and post(result, *args) after it."""
    def decorate(func):
        @functools.wraps(func)
        def wrapper(*args):
            if pre is not None:
                assert pre(*args), f"{func.__name__}: precondition failed for {args}"
            result = func(*args)
            if post is not None:
                assert post(result, *args), f"{func.__name__}: postcondition failed: {args} -> {result!r}"
            return result
        return wrapper
    return decorate

@contract(pre=lambda xs: len(xs) > 0,
          post=lambda m, xs: m in xs and all(m >= x for x in xs))
def largest(xs):
    best = xs[0]
    for x in xs[1:]:
        if x > best:
            best = x
    return best

print(largest([3, 9, 2]))
try:
    largest([])
except AssertionError as e:
    print("caught:", e)
```

Notice how complete the postcondition is: `m in xs` *and* `m` is at least every element.
`all(m >= x for x in xs)` alone would accept `10**9` as the largest of `[3, 9, 2]`. A
postcondition that is too weak is a common and sneaky mistake.

:::example Specify, then catch a bug with the spec
**Problem.** A teammate wrote `merge_sorted(a, b)`, which should combine two sorted lists
into one sorted list. Write its spec, check it on many inputs, and find out whether the
code is right.

```python
def merge_sorted(a, b):
    result = []
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            result.append(a[i]); i += 1
        else:
            result.append(b[j]); j += 1
    return result + a[i:]
```

**Plan.** The precondition is that `a` and `b` are each sorted. The postcondition has two
parts, and both matter: the result is sorted, and it contains *exactly* the elements of
`a` and `b`, each as many times as it appears there. "Same elements with the same counts"
is what `collections.Counter` compares. Then we check the spec on every small input.

**Solution.**

1. Write the spec as two small functions.
2. Generate all pairs of short sorted lists from a small alphabet and check each result.
3. Report the first failure.

```python run
from collections import Counter
from itertools import combinations_with_replacement as cwr

def merge_sorted(a, b):
    result = []
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            result.append(a[i]); i += 1
        else:
            result.append(b[j]); j += 1
    return result + a[i:]

def is_sorted(xs):
    return all(x <= y for x, y in zip(xs, xs[1:]))

def meets_spec(result, a, b):
    return is_sorted(result) and Counter(result) == Counter(a) + Counter(b)

# every sorted list of length 0..3 drawn from 1, 2, 3
small_sorted = [list(c) for n in range(4) for c in cwr([1, 2, 3], n)]
failures = [(a, b) for a in small_sorted for b in small_sorted
            if not meets_spec(merge_sorted(a, b), a, b)]
print(len(small_sorted) ** 2, "pairs checked,", len(failures), "failures")
print("first failure:", failures[0], "->", merge_sorted(*failures[0]))
```

4. The first failure is `([], [1])`, which gives `[]`: when `a` runs out first, the rest of
   `b` is lost. The last line must be `return result + a[i:] + b[j:]`.

**Check.** With the fix, all 400 pairs meet the spec. Note that the bug appears only when
`b` still has items after `a` runs out. A hand-picked test such as
`merge_sorted([2, 4], [1, 3])` gives the right answer `[1, 2, 3, 4]`, because there the
leftover is in `a`; whether a few chosen examples find the bug is luck. Checking a full spec
on many inputs finds what a few examples miss; lesson 3 turns this idea into
**property-based testing**.
:::

## Invariants: keeping objects consistent

A **class invariant** is a condition on an object's attributes that must be true whenever
no method is running: after `__init__` finishes, and after every public method returns.
For a bank account it might be "the balance is never negative"; for a sorted collection,
"the items are in order". An invariant is the precondition of every method and the
postcondition of every method, all at once, so it is the most important thing to write
down about a class.

A simple and effective pattern is a private method `_check()` that asserts the invariant,
called at the end of `__init__` and every method that changes the object:

```python run
class TimeRange:
    """A span of minutes within one day. Invariant: 0 <= start <= end <= 1440."""
    MINUTES_PER_DAY = 24 * 60

    def __init__(self, start, end):
        self.start, self.end = start, end
        self._check()

    def _check(self):
        assert 0 <= self.start <= self.end <= self.MINUTES_PER_DAY, \
            f"invariant broken: start={self.start}, end={self.end}"

    def length(self):
        return self.end - self.start

    def extend(self, minutes):
        self.end += minutes
        self._check()

meeting = TimeRange(9 * 60, 10 * 60)
meeting.extend(30)
print("length:", meeting.length())
try:
    meeting.extend(24 * 60)            # would run past midnight
except AssertionError as e:
    print("caught:", e)
```

The assertion fires at the moment the invariant breaks, inside the method that broke it,
rather than hours later when some report divides by a negative length. That is the real
value of checking contracts: **a bug is cheapest to find close to where it happens**.

:::tip Make illegal states unrepresentable
Even better than checking an invariant is choosing a representation in which it cannot
break. A `TimeRange` stored as `(start, length)` with a non-negative `length` can never
have `end < start`. A status stored as a `Literal["draft", "sent", "paid"]` (prog-210,
lesson 7) can never be `"payed"`. Every invariant that the type system or the data layout
enforces is one you no longer need to test.
:::

## Smells and principles

A **code smell**, a term popularised by Kent Beck and Martin Fowler, is a surface sign
that usually points to a deeper design problem. A smell is not a bug, but it makes bugs
likely and changes expensive. Learn to recognise these by sight:

| Smell | Sign | Usual cure (lesson 5) |
|---|---|---|
| **Long function** | you scroll to read it; comments divide it into sections | extract functions, one per section |
| **Duplicated code** | the same formula or block in several places | extract one function or constant |
| **Long parameter list** | five or more parameters, often passed along unchanged | group them into an object |
| **Flag argument** | `report(data, True)`: a boolean that switches between two behaviours | two functions with clear names |
| **Deep nesting** | the code drifts to the right, like `g` above | guard clauses, early returns, a table |
| **Primitive obsession** | dates as strings, money as floats, coordinates as bare tuples | a small class or a well-chosen type |
| **Shotgun surgery** | one change of rule needs edits in many files | gather the rule into one place |
| **Comment explaining *what*** | `# loop over the users and add up their ages` | a better name; comments should say *why* |

Behind the smells sit a handful of principles worth knowing by name:

* **DRY** (Don't Repeat Yourself, from Hunt and Thomas's *The Pragmatic Programmer*): every
  piece of knowledge should have one authoritative place in the code. Careful: two pieces of
  code that *look* alike but encode different rules are not duplication; merging them couples
  rules that will change for different reasons.
* **Single responsibility**: a function or class should have one reason to change.
* **Functional core, imperative shell**: keep calculation in pure functions that take
  arguments and return values, and keep input and output (files, printing, the network) in a
  thin outer layer. Pure functions are trivial to test and reuse.
* **YAGNI** (You Aren't Gonna Need It): do not build for requirements you only imagine.
  Generality has a cost in complexity today; pay it when the need is real.
* **Least astonishment**: code should do what a reader expects from its name and its
  context. A function called `get_total` that also emails the customer astonishes.

:::example Clean up the grade function
**Problem.** Rewrite `g` from the start of the lesson so that it is clear and changeable,
and prove that the new version gives the same grades for every legal mark.

**Plan.** The smells are deep nesting, magic numbers and an unclear name. A table of
boundaries, checked from the top down, captures the rule in one place. Because we are
changing *structure*, not *behaviour*, we compare old and new on every input from 0 to 100,
the whole legal range. Marks outside it are the one deliberate change: `None` becomes a
`ValueError`.

**Solution.**

1. Keep the old function as a reference, unchanged.
2. Write the new one with a table and a guard clause for bad input.
3. Compare on every legal mark, and check that a bad mark is now rejected loudly.

```python run
def g(m):
    if m >= 0:
        if m <= 100:
            if m >= 70:
                return "A"
            else:
                if m >= 60:
                    return "B"
                else:
                    if m >= 50:
                        return "C"
                    else:
                        return "F"
    return None

GRADE_BOUNDARIES = [(70, "A"), (60, "B"), (50, "C"), (0, "F")]

def letter_grade(mark):
    """Return the letter grade for a mark from 0 to 100."""
    if not 0 <= mark <= 100:
        raise ValueError(f"mark must be between 0 and 100, got {mark}")
    for lowest_mark, grade in GRADE_BOUNDARIES:
        if mark >= lowest_mark:
            return grade

mismatches = [m for m in range(0, 101) if g(m) != letter_grade(m)]
print("mismatches on 0..100:", mismatches)
try:
    letter_grade(150)
except ValueError as e:
    print("rejected:", e)
```

**Check.** No mismatches on the 101 legal marks. Adding a grade D for 40 to 49 is now one
new row, `(40, "D")`, placed before `(0, "F")`: no nesting to untangle. Comparing old and
new code on many inputs before trusting a rewrite is the heart of safe refactoring, and
lesson 5 builds on it.
:::

:::warning Common mistakes
1. **Postconditions that are too weak.** "The result is sorted" is met by `[]`. A full spec
   for sorting also says the result is a rearrangement of the input. Ask: what wrong answer
   would this check still accept?
2. **Using `assert` to validate user input.** Assertions vanish under `python -O`, and an
   `AssertionError` tells the user nothing useful. Raise `ValueError` or `TypeError` for
   bad input; keep `assert` for "this cannot happen unless the code has a bug".
3. **Side effects inside `assert`.** `assert items.pop() == 3` removes an item only when
   assertions are on, so the program behaves differently under `-O`.
4. **Forgetting to re-check an invariant** in one method, often a new one added later. Every
   method that changes the object must leave the invariant true.
5. **DRY taken too far.** Merging two similar-looking functions that serve different rules
   creates a function full of flags that both callers fight over. Remove duplication of
   *knowledge*, not of characters.
6. **Names that lie.** A function called `validate` that also fixes the data, or a variable
   called `total` that holds an average. A wrong name is worse than a vague one.
:::

:::quiz Quick check
- q: "Adding a new grade means editing six `if` statements in four files. Which symptom of complexity is this?"
  options: ["Cognitive load", "Change amplification", "Unknown unknowns", "Obscurity"]
  answer: B
  solution: |
    1. A simple change of requirement needing edits in many places is **change amplification**: **B**.
    2. Cognitive load (A) is how much you must hold in your head; unknown unknowns (C) is not knowing what to change at all. Here you do know, there is just a lot of it.
    3. Obscurity (D) is a *cause* of complexity in Ousterhout's account, not one of its symptoms.
- q: "`isqrt(n)` documents that it needs `n >= 0`. Whose obligation is that, and what is it called?"
  options: ["The function's; a postcondition", "The caller's; a precondition", "The class's; an invariant", "The test's; an assertion"]
  answer: B
  solution: |
    1. A condition that must hold *when the function is called* is a **precondition**.
    2. It is the caller's job to meet it; the function promises nothing if it does not: **B**.
    3. A postcondition (A) is what the function promises on return; an invariant (C) is about an object's state between method calls; D mixes up the tool with the idea.
- q: "Which postcondition fully specifies `sort(xs)`?"
  options: ["The result is sorted", "The result has the same length as `xs`", "The result is sorted and has the same elements as `xs` with the same counts", "Every element of the result is in `xs`"]
  answer: C
  solution: |
    1. A spec must reject every wrong answer. `[]` is sorted, so A accepts a function that throws the data away.
    2. B accepts `[0, 0, 0]` for any three numbers; D accepts `[1, 1, 1]` for `[1, 2, 3]`.
    3. Only **C**, sorted *and* a permutation of the input, pins down the answer exactly.
- q: "Which of these are good uses of `assert`? Select all that apply."
  type: multi
  options: ["Checking that a loop invariant still holds", "Checking that a user typed a valid date", "Checking a class invariant at the end of a method", "`assert queue.pop() is not None`"]
  answer: [A, C]
  solution: |
    1. A and C check facts that can only be false if the code itself has a bug: exactly what `assert` is for.
    2. B is bad input from outside; it needs a real exception such as `ValueError`, which still works under `python -O`.
    3. D has a side effect (`pop`) inside the assert, so under `-O` the item is never removed and the program changes behaviour.
    4. So **A and C**.
:::

## Going deeper

:::aside Technical debt
Ward Cunningham coined the metaphor of **technical debt** in 1992: shipping code you know is
not quite right is like borrowing money. It can be wise, to meet a deadline or to learn
whether a feature is wanted, but you pay *interest* on every later change that has to work
around it, until you repay the principal by cleaning it up. The metaphor is useful because
it makes a cost that only programmers feel visible to everyone else, and because it reminds
you that the debt is fine only if you intend to repay it. Studies of large code bases, such
as those summarised in *Accelerate* by Forsgren, Humble and Kim, consistently link code that
is easy to change with teams that deliver faster and more reliably, not slower.
:::

## Exercises

:::exercise [easy] Name the magic numbers
This function computes the cost of posting a parcel. Rewrite it as `postage(weight_kg)` with
named constants for every magic number, keeping exactly the same results: a base charge of
5.0 covers up to 2 kg, and each whole or part kilogram above that costs 1.5 more.

```python starter
import math

def p(w):
    if w <= 2:
        return 5.0
    return 5.0 + math.ceil(w - 2) * 1.5

# write postage(weight_kg) here
```

```python tests
import math
for w in [0.1, 1, 2, 2.01, 3, 3.5, 10]:
    expected = 5.0 if w <= 2 else 5.0 + math.ceil(w - 2) * 1.5
    assert abs(postage(w) - expected) < 1e-9, f"postage({w}) should be {expected}, got {postage(w)}"
assert BASE_CHARGE == 5.0, "name the base charge BASE_CHARGE"
assert INCLUDED_KG == 2, "name the included weight INCLUDED_KG"
assert RATE_PER_EXTRA_KG == 1.5, "name the extra rate RATE_PER_EXTRA_KG"
```

:::solution
```python
import math

BASE_CHARGE = 5.0          # covers the first INCLUDED_KG kilograms
INCLUDED_KG = 2
RATE_PER_EXTRA_KG = 1.5    # for each whole or part kilogram above INCLUDED_KG

def postage(weight_kg):
    if weight_kg <= INCLUDED_KG:
        return BASE_CHARGE
    extra_kg = math.ceil(weight_kg - INCLUDED_KG)
    return BASE_CHARGE + extra_kg * RATE_PER_EXTRA_KG
```
Each number now has a name that explains it, the parameter's name gives its unit, and the
intermediate `extra_kg` names the "whole or part kilogram" rule. When the post office changes
its prices, one line changes.
:::
:::

:::exercise [easy] Reject bad input
Write `percentage(part, whole)` that returns `100 * part / whole`. Its precondition is
`whole > 0` and `0 <= part <= whole`. Because these values come from users, break the
precondition with a `ValueError` (not an `assert`) whose message says what was wrong.

```python starter
def percentage(part, whole):
    # your code here
    pass
```

```python tests
assert percentage(1, 4) == 25
assert percentage(0, 7) == 0
assert percentage(7, 7) == 100
for bad in [(1, 0), (1, -2), (-1, 5), (6, 5)]:
    try:
        percentage(*bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"percentage{bad} should raise ValueError")
```

:::solution
```python
def percentage(part, whole):
    if whole <= 0:
        raise ValueError(f"whole must be positive, got {whole}")
    if not 0 <= part <= whole:
        raise ValueError(f"part must be between 0 and {whole}, got {part}")
    return 100 * part / whole
```
Two separate checks give two precise messages, so the user learns *which* value was wrong.
`ValueError` is right because the values come from outside the program and the check must
still run under `python -O`.
:::
:::

:::exercise [medium] An `ensures` decorator
Write a decorator factory `ensures(post)` that checks a postcondition after every call: it
calls `post(result, *args)` and raises `AssertionError` (with a message naming the function)
if that returns false. Keep the wrapped function's name with `functools.wraps`.

```python starter
import functools

def ensures(post):
    # your code here
    pass
```

```python tests
@ensures(lambda r, x: r >= 0)
def absolute(x):
    return x if x > 0 else -x

@ensures(lambda r, x: r >= 0)
def broken_absolute(x):
    return x

assert absolute(-3) == 3 and absolute(4) == 4
assert absolute.__name__ == "absolute", "use functools.wraps"
try:
    broken_absolute(-2)
except AssertionError as e:
    assert "broken_absolute" in str(e), "the message should name the function"
else:
    raise AssertionError("broken_absolute(-2) should fail its postcondition")
assert broken_absolute(5) == 5
```

:::hint
It has the same three layers as `contract` in the lesson: `ensures(post)` returns
`decorate(func)`, which returns `wrapper(*args)`. Call the function, test the result, then
return it.
:::

:::solution
```python
import functools

def ensures(post):
    def decorate(func):
        @functools.wraps(func)
        def wrapper(*args):
            result = func(*args)
            if not post(result, *args):
                raise AssertionError(f"{func.__name__}: postcondition failed for {args} -> {result!r}")
            return result
        return wrapper
    return decorate
```
The outer function captures `post` in a closure, `decorate` captures `func`, and `wrapper`
runs on every call. We raise `AssertionError` explicitly (rather than `assert`) so the check
also runs under `python -O`; either is acceptable for a development-time contract.
:::
:::

:::exercise [medium] A class that keeps its invariant
Write a class `Account` with an `owner` and a `balance` (starting at 0) and methods
`deposit(amount)` and `withdraw(amount)`. Its invariant is `balance >= 0`. Amounts must be
positive: a non-positive amount raises `ValueError`, and a withdrawal larger than the
balance raises `ValueError` *without changing the balance*. Also write `_check()` that
asserts the invariant, and call it after every change.

```python starter
class Account:
    def __init__(self, owner):
        self.owner = owner
        self.balance = 0
    # add _check, deposit and withdraw
```

```python tests
a = Account("Reem")
a.deposit(100)
a.withdraw(30)
assert a.balance == 70
for bad in [0, -5]:
    try:
        a.deposit(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"deposit({bad}) should raise ValueError")
try:
    a.withdraw(71)
except ValueError:
    pass
else:
    raise AssertionError("withdrawing more than the balance should raise ValueError")
assert a.balance == 70, "a refused withdrawal must not change the balance"
a.balance = -1
try:
    a._check()
except AssertionError:
    pass
else:
    raise AssertionError("_check should assert balance >= 0")
```

:::hint
Validate **before** you change anything. If you subtract first and check afterwards, a
refused withdrawal leaves the account broken.
:::

:::solution
```python
class Account:
    def __init__(self, owner):
        self.owner = owner
        self.balance = 0
        self._check()

    def _check(self):
        assert self.balance >= 0, f"invariant broken: balance {self.balance}"

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError(f"deposit must be positive, got {amount}")
        self.balance += amount
        self._check()

    def withdraw(self, amount):
        if amount <= 0:
            raise ValueError(f"withdrawal must be positive, got {amount}")
        if amount > self.balance:
            raise ValueError(f"insufficient funds: balance {self.balance}, asked for {amount}")
        self.balance -= amount
        self._check()
```
The `ValueError`s guard against bad requests from callers; the `assert` in `_check` guards
against bugs in the class itself. Checking before changing means a refused operation leaves
the object exactly as it was, which is called being **exception-safe**.
:::
:::

:::exercise [hard] Judge three implementations by their spec
Three candidate functions are meant to return the list of distinct items in `xs` in order
of first appearance (so `[3, 1, 3, 2, 1]` gives `[3, 1, 2]`). Write
`meets_spec(result, xs)` that checks the full specification, then write `wrong_ones`, the
sorted list of names of the candidates that fail it on at least one list built from the
values 1 to 3 of length up to 4.

```python starter
from itertools import product

def unique_a(xs):
    return list(set(xs))

def unique_b(xs):
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out

def unique_c(xs):
    return [x for i, x in enumerate(xs) if x not in xs[i + 1:]]

def meets_spec(result, xs):
    # your code here
    pass

wrong_ones = []   # fill this in by checking every candidate
```

```python tests
assert meets_spec([3, 1, 2], [3, 1, 3, 2, 1])
assert not meets_spec([1, 2, 3], [3, 1, 3, 2, 1]), "order of first appearance matters"
assert not meets_spec([3, 1], [3, 1, 3, 2, 1]), "every distinct item must appear"
assert not meets_spec([3, 1, 1, 2], [3, 1, 3, 2, 1]), "no repeats allowed"
assert meets_spec([], [])
assert wrong_ones == ["unique_a", "unique_c"], f"got {wrong_ones}"
```

:::hint
Build the expected answer from the spec in the simplest possible way and compare? That works,
but a spec is stronger when it is stated as properties: (1) no repeats, (2) the same *set* of
items as `xs`, (3) in order of first appearance, which you can check with
`sorted(result, key=xs.index) == result`. For the search, `product([1, 2, 3], repeat=n)` gives
every list of length `n`.
:::

:::solution
```python
from itertools import product

def unique_a(xs):
    return list(set(xs))

def unique_b(xs):
    seen, out = set(), []
    for x in xs:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out

def unique_c(xs):
    return [x for i, x in enumerate(xs) if x not in xs[i + 1:]]

def meets_spec(result, xs):
    no_repeats = len(result) == len(set(result))
    same_items = set(result) == set(xs)
    first_appearance_order = result == sorted(result, key=xs.index)
    return no_repeats and same_items and first_appearance_order

inputs = [list(t) for n in range(5) for t in product([1, 2, 3], repeat=n)]
wrong_ones = sorted(f.__name__ for f in (unique_a, unique_b, unique_c)
                    if any(not meets_spec(f(xs), xs) for xs in inputs))
```
`unique_a` loses the order (a set has none), so `[2, 1]` comes back as `[1, 2]`. `unique_c`
keeps the *last* appearance of each item, so `[1, 2, 1]` gives `[2, 1]`. Both look right on
inputs with no repeats, which is exactly why a precise spec checked on every small input is
so effective. Each property in `meets_spec` rules out a different family of wrong answers.
:::
:::

:::exercise [hard] Functional core, imperative shell
The function below reads temperature lines such as `"Turaif,31.5"`, skips blank lines, and
prints a summary. It mixes calculation with printing, so it cannot be tested without
capturing output. Split it into a pure function `summarise(lines)` that returns a dictionary
`{"count": ..., "mean": ..., "hottest": (city, temp)}` and a function
`format_summary(summary)` that returns the exact text the original printed (lines joined by
`"\n"`). Raise `ValueError` if there are no readings.

```python starter
def report(lines):
    n = 0
    t = 0
    best = None
    for line in lines:
        if line.strip() == "":
            continue
        city, temp = line.split(",")
        temp = float(temp)
        n += 1
        t += temp
        if best is None or temp > best[1]:
            best = (city.strip(), temp)
    print("Readings:", n)
    print("Mean:", round(t / n, 1))
    print("Hottest:", best[0], best[1])

# write summarise(lines) and format_summary(summary) here
```

```python tests
lines = ["Turaif,31.5", "", "Dublin, 12.0", "Kanpur,29"]
s = summarise(lines)
assert s["count"] == 3
assert abs(s["mean"] - (31.5 + 12.0 + 29) / 3) < 1e-9
assert s["hottest"] == ("Turaif", 31.5)
text = format_summary(s)
assert text == "Readings: 3\nMean: 24.2\nHottest: Turaif 31.5", repr(text)
try:
    summarise(["", "  "])
except ValueError:
    pass
else:
    raise AssertionError("no readings should raise ValueError")
```

:::hint
`summarise` keeps the loop but returns instead of printing. `format_summary` builds the three
lines with f-strings that match what `print` with commas produced: one space between items,
and `round(mean, 1)`.
:::

:::solution
```python
def summarise(lines):
    """Return count, mean and hottest (city, temp) of the readings in lines."""
    readings = []
    for line in lines:
        if not line.strip():
            continue
        city, temp = line.split(",")
        readings.append((city.strip(), float(temp)))
    if not readings:
        raise ValueError("no readings")
    temps = [t for _, t in readings]
    return {
        "count": len(readings),
        "mean": sum(temps) / len(temps),
        "hottest": max(readings, key=lambda r: r[1]),
    }

def format_summary(summary):
    city, temp = summary["hottest"]
    return "\n".join([
        f"Readings: {summary['count']}",
        f"Mean: {round(summary['mean'], 1)}",
        f"Hottest: {city} {temp}",
    ])
```
The calculation now has a contract you can test with plain values, and the formatting is a
separate, equally testable step. The old `report` becomes one line,
`print(format_summary(summarise(lines)))`: a thin imperative shell around a functional core.
The empty case, which used to crash with `ZeroDivisionError`, now fails with a clear message.
:::
:::

:::summary
- Good code is **correct**, **clear** and **changeable**. Its enemy is **complexity**, which shows up as change amplification, cognitive load and unknown unknowns, and is caused by dependencies and obscurity.
- Precise names and named constants remove obscurity and make wrong code look wrong.
- A **specification** is a contract: **preconditions** are the caller's obligation, **postconditions** the function's promise. A postcondition says *what*, not *how*, so it can check any answer; make it strong enough to reject every wrong one.
- Use exceptions such as `ValueError` for bad input from outside, and `assert` for conditions that only a bug could break. Contracts can be attached with decorators.
- A **class invariant** must hold after `__init__` and after every public method; checking it catches bugs where they happen. Better still, choose a representation in which it cannot break.
- **Code smells** (long functions, duplication, flag arguments, deep nesting, magic numbers) point to design problems; principles such as DRY, single responsibility and functional core with an imperative shell point to the cure.
:::
