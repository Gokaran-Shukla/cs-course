---
title: "Dataclasses"
minutes: 55
objectives:
  - "Define record types with `@dataclass` and say which methods it writes for you"
  - "Give fields defaults safely, using `field(default_factory=...)` for mutable ones"
  - "Make dataclasses ordered with `order=True` and immutable and hashable with `frozen=True`"
  - "Validate fields and compute derived ones in `__post_init__`"
  - "Choose between a dataclass, a plain class, a tuple and a dictionary for a given job"
---

Count how many times the word `title` appears in this perfectly ordinary class:

```python run
class Book:
    def __init__(self, title, author, year):
        self.title = title
        self.author = author
        self.year = year

    def __repr__(self):
        return f"Book(title={self.title!r}, author={self.author!r}, year={self.year!r})"

    def __eq__(self, other):
        if not isinstance(other, Book):
            return NotImplemented
        return (self.title, self.author, self.year) == (other.title, other.author, other.year)

print(Book("Dune", "Frank Herbert", 1965))
print(Book("Dune", "Frank Herbert", 1965) == Book("Dune", "Frank Herbert", 1965))
```

Five times, and the same for `author` and `year`. Fifteen lines, and all they say is "a
book has a title, an author and a year". Add a field, say `pages`, and you must edit four
places; forget one (say, `__eq__`) and two books with different page counts are silently
"equal". Classes like this, mostly data with a little behaviour, are extremely common,
and Python's standard library can write all of that code for you from a three-line
description. This lesson shows how, and when you shouldn't.

## `@dataclass`: say what the fields are

The `dataclasses` module (in the standard library since Python 3.7) provides a
**decorator**, `@dataclass`, which you put on the line above a class. You list the
class's **fields** in the class body, each with a **type annotation**, and the decorator
generates `__init__`, `__repr__` and `__eq__` from them:

```python run
from dataclasses import dataclass

@dataclass
class Book:
    title: str
    author: str
    year: int

b = Book("Dune", "Frank Herbert", 1965)
print(b)
print(b.title, b.year)
print(b == Book("Dune", "Frank Herbert", 1965))
print(Book(year=1813, author="Jane Austen", title="Pride and Prejudice"))
```

That is the same class as before, in a third of the space, and adding `pages: int` is
now a one-line change that updates all three methods at once.

A **type annotation** is the `: str` after a name. It says what type of value the field
is meant to hold. Python itself does **not** check it: `Book(42, None, "nineteen")` runs
without complaint. Annotations are documentation for people, and for separate checking
tools like *mypy* (you'll meet them in *Python in depth*). For a dataclass the annotation
is also what marks a line as a field: a name *without* an annotation is an ordinary class
attribute, not a field.

Here is what `@dataclass` writes for you, by default:

| Method | Generated behaviour |
|---|---|
| `__init__` | takes the fields in order, as positional or keyword arguments, and stores them |
| `__repr__` | `Book(title='Dune', author='Frank Herbert', year=1965)` |
| `__eq__` | equal when same class and all fields equal (compared as a tuple) |

A dataclass is still an ordinary class. You can add methods, class attributes,
properties and special methods, and use it with inheritance and composition like any
other:

```python run
from dataclasses import dataclass

@dataclass
class Rectangle:
    width: float
    height: float

    def area(self):
        return self.width * self.height

    def scaled(self, k):
        return Rectangle(self.width * k, self.height * k)

r = Rectangle(3, 2)
print(r, r.area(), r.scaled(10))
r.width = 5               # ordinary attributes: you can still change them
print(r)
```

:::note Where does `@` come from?
`@dataclass` above a class means "build the class, then pass it to the function
`dataclass`, and use whatever it returns". `dataclass` reads the annotations and adds
the methods. You used `@functools.total_ordering` the same way in lesson 3. Writing your
own decorators is covered in *Python in depth*.
:::

## Defaults, and the mutable default trap again

A field can have a default value, written like an assignment. Fields with defaults must
come **after** fields without them, just as with function parameters:

```python run
from dataclasses import dataclass

@dataclass
class Task:
    title: str
    priority: int = 3
    done: bool = False

print(Task("write report"))
print(Task("fix bug", priority=1))
```

Now try giving a list field a default of `[]`:

```python run expect-error
from dataclasses import dataclass

@dataclass
class Team:
    name: str
    members: list = []          # refused when the class is created
```

Python refuses with `ValueError: mutable default <class 'list'> for field members is not
allowed: use default_factory`. It's protecting you from the bug you met twice already
(the mutable default argument, and the shared class attribute): a single `[]` created
once would be shared by every team. The fix is `field(default_factory=list)`, which says
"call `list()` to make a **new** empty list for each object":

```python run
from dataclasses import dataclass, field

@dataclass
class Team:
    name: str
    members: list = field(default_factory=list)

    def add(self, person):
        self.members.append(person)

red = Team("red")
blue = Team("blue")
red.add("Ada")
print(red, blue)
print(red.members is blue.members)
```

`default_factory` takes any function with no arguments: `list`, `dict`, `set`, or your
own, such as a function returning today's date.

`field(...)` has other options too. The most useful are `compare=False` (leave this field
out of `==` and ordering), `repr=False` (leave it out of the printed form, handy for long
or private data) and `init=False` (don't take it as an argument; it will be set some
other way, see below).

## Ordering and immutability

Two flags on the decorator add more behaviour.

**`order=True`** generates `__lt__`, `__le__`, `__gt__` and `__ge__`. Objects compare as
tuples of their fields **in the order the fields are written**, so put the most
important field first:

```python run
from dataclasses import dataclass, field

@dataclass(order=True)
class Student:
    surname: str
    first_name: str
    email: str = field(compare=False)    # not part of the order or of ==

people = [
    Student("Okafor", "Chidi", "c.okafor@uni.example"),
    Student("Ito", "Yuki", "yito@uni.example"),
    Student("Okafor", "Amara", "amara.o@uni.example"),
]
for s in sorted(people):
    print(s.surname, s.first_name)
print(Student("Ito", "Yuki", "one@x") == Student("Ito", "Yuki", "other@x"))
```

Students sort by surname, then first name. Because `email` has `compare=False`, two
records for the same person with different emails count as equal.

**`frozen=True`** makes instances **immutable**: assigning to a field after creation
raises `dataclasses.FrozenInstanceError`. A frozen dataclass also gets a `__hash__`
consistent with its `__eq__`, so its objects can be set members and dictionary keys,
which, as you saw in lesson 3, is only safe for objects that can't change.

```python run
from dataclasses import dataclass, replace, FrozenInstanceError

@dataclass(frozen=True)
class Point:
    x: float
    y: float

p = Point(1, 2)
try:
    p.x = 10
except FrozenInstanceError as e:
    print("refused:", e)

q = replace(p, x=10)          # a NEW point with x changed
print(p, q)
visited = {Point(0, 0), Point(1, 2), Point(1, 2)}
print(visited)
print({Point(0, 0): "origin"}[Point(0, 0)])
```

To "change" a frozen object you make a modified copy, and `dataclasses.replace(obj,
field=value, ...)` does exactly that. It is the frozen equivalent of the "return a new
object" methods (`scaled`, `sorted`) you've written before.

| Decorator | `==` | `<` and sorting | Can change fields | Hashable (set, dict key) |
|---|---|---|---|---|
| `@dataclass` | yes | no | yes | **no** |
| `@dataclass(order=True)` | yes | yes | yes | no |
| `@dataclass(frozen=True)` | yes | no | **no** | **yes** |
| `@dataclass(order=True, frozen=True)` | yes | yes | no | yes |

:::tip Prefer frozen for values
If an object represents a **value** (a point, a date, an amount of money, a transaction
that has happened), make it frozen. Nobody can change it behind your back, it is safe to
share between lists and functions without copying, and it works in sets and as a
dictionary key. Leave it unfrozen when it represents a **thing whose state changes** (an
account balance, a game character).
:::

:::example A deck of cards
**Problem.** Build a 52-card deck as data. Cards must print readably, sort by rank and
then suit, and be usable in sets (for example, "which cards have been played?").

**Plan.** A card is a value, so it is a frozen, ordered dataclass. Store the rank as a
number from 2 to 14 (ace high) so that ordering by rank is ordering by number; put
`rank` before `suit` so it is compared first. Add a `__str__` for players.

**Solution.**

1. Define `Card(rank: int, suit: str)` with `order=True, frozen=True`.
2. Write `__str__` that maps 11 to 14 to J, Q, K, A.
3. Build the deck with a comprehension over suits and ranks.
4. Deal a hand with `random.sample`, sort it and show it; use a set for the played cards.

```python run
import random
from dataclasses import dataclass

@dataclass(order=True, frozen=True)
class Card:
    rank: int        # 2..14
    suit: str        # one of "♣♦♥♠"

    def __str__(self):
        names = {11: "J", 12: "Q", 13: "K", 14: "A"}
        return names.get(self.rank, str(self.rank)) + self.suit

deck = [Card(r, s) for s in "♣♦♥♠" for r in range(2, 15)]
print(len(deck), len(set(deck)))

random.seed(7)
hand = sorted(random.sample(deck, 5))
print(" ".join(str(c) for c in hand))
print(repr(hand[0]))

played = {Card(14, "♠"), Card(2, "♣")}
print(Card(14, "♠") in played, max(deck))
```

**Check.** The deck has 52 cards, all different (the set also has 52). The sorted hand is
in rising rank, with suits breaking ties in the order of the suit characters. `max(deck)`
is the ace of diamonds, `Card(rank=14, suit='♦')`: rank 14 is highest, and among the
four suit characters `'♦'` happens to have the largest Unicode code (U+2666; `'♠'` is
U+2660, the smallest). That tie-break is an accident of character codes; if a game needs
a particular suit order, store the suit as a number too, with the order you choose. Notice how little code this took:
the decorator wrote `__init__`, `__repr__`, `__eq__`, the four comparisons and `__hash__`.
:::

## Validation and derived fields: `__post_init__`

The generated `__init__` stores whatever it is given. To check values, or to compute a
field from the others, define **`__post_init__`**: the generated `__init__` calls it
automatically, right after storing the fields.

```python run
from dataclasses import dataclass, field

@dataclass
class Reading:
    sensor: str
    celsius: float
    fahrenheit: float = field(init=False)     # computed, not passed in

    def __post_init__(self):
        if self.celsius < -273.15:
            raise ValueError(f"{self.celsius} C is below absolute zero")
        self.fahrenheit = self.celsius * 9 / 5 + 32

print(Reading("roof", 21.5))
try:
    Reading("lab", -300)
except ValueError as e:
    print("refused:", e)
```

`field(init=False)` keeps `fahrenheit` out of the initialiser's parameters, but it is
still a field, so it appears in the `repr` and takes part in `==`.

For a **frozen** dataclass, `__post_init__` can validate in the same way, but it can't
set a computed field with `self.x = ...`, because the object is already frozen. In that
case it's usually simpler to make the derived value a method (`def fahrenheit(self):`),
which also follows the rule from the last lesson: don't store what you can compute.

:::example A ledger of transactions
**Problem.** A transaction records a date, an amount (positive for money in, negative for
money out) and a description. Once made, a transaction must never change. A ledger holds
transactions, reports the balance, and totals them by month.

**Plan.** `Transaction` is a frozen dataclass with validation (a zero amount makes no
sense) and dates as ISO strings like `"2026-03-14"`, whose first seven characters are the
month. `Ledger` is a normal class (its state changes as transactions are added) that
**has** a list of transactions: composition. The balance is computed, not stored.

**Solution.**

1. `Transaction(date: str, amount: int, description: str = "")`, frozen; amounts are in
   cents to avoid floating-point rounding; `__post_init__` rejects 0.
2. `Ledger` holds `self._items`, with `add`, `balance`, `by_month` and `history`.
3. `by_month` uses the dictionary grouping pattern from the module *Collections*.

```python run
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Transaction:
    date: str            # "YYYY-MM-DD"
    amount: int          # cents; negative means money out
    description: str = ""

    def __post_init__(self):
        if self.amount == 0:
            raise ValueError("a transaction must move some money")


class Ledger:
    def __init__(self):
        self._items = []

    def add(self, t):
        self._items.append(t)

    def balance(self):
        return sum(t.amount for t in self._items)

    def by_month(self):
        totals = {}
        for t in self._items:
            month = t.date[:7]
            totals[month] = totals.get(month, 0) + t.amount
        return totals

    def history(self):
        return sorted(self._items, key=lambda t: t.date)


book = Ledger()
book.add(Transaction("2026-01-31", 250000, "salary"))
book.add(Transaction("2026-01-05", -4599, "books"))
book.add(Transaction("2026-02-01", -120000, "rent"))
book.add(Transaction("2026-02-28", 250000, "salary"))
print("balance:", book.balance() / 100)
print(book.by_month())
for t in book.history():
    print(t.date, f"{t.amount / 100:>10.2f}", t.description)
print(asdict(book.history()[0]))
```

**Check.** Money in: 2 × 2500.00 = 5000.00; money out: 45.99 + 1200.00 = 1245.99; balance
3754.01. January's total is 2500.00 − 45.99 = 2454.01, i.e. `245401` cents; February's is
1300.00. `asdict` turns a dataclass into a plain dictionary, ready to be saved as JSON
(module *Strings, files and errors*). This is the heart of this module's project.
:::

## Dataclass, plain class, tuple or dictionary?

You now have four ways to represent "a thing with some fields". Choose by what the data
needs to *do*:

| Use | When | Example |
|---|---|---|
| **tuple** | a small, fixed group of values whose positions are obvious, often temporary | `(x, y)`, a function returning `(quotient, remainder)` |
| **dictionary** | the keys aren't known in advance, or vary from record to record; data straight from JSON | word counts; settings loaded from a file |
| **dataclass** | a record with known, named fields and little behaviour; you want `repr`, `==`, maybe ordering or hashing, for free | `Book`, `Card`, `Transaction`, `Point` |
| **plain class** | an object with real behaviour and invariants to protect, where `__init__` does more than store arguments | `Account`, `Inventory`, `Calendar`, `Ledger` |

The borders are soft. A dataclass with methods and a `__post_init__` is a full class; a
plain class can hold a few dataclass records. In this lesson's ledger, the *values*
(`Transaction`) are frozen dataclasses and the *thing with state and rules* (`Ledger`) is
a plain class that composes them: a very common and healthy combination.

:::aside Going deeper: more options and relatives
`@dataclass` has more switches: `kw_only=True` makes every field keyword-only (good for
records with many fields), and `slots=True` makes instances smaller and faster and
refuses attributes that aren't fields (both from Python 3.10). The standard library also
has `typing.NamedTuple`, a tuple whose positions have names (immutable, and unpacks like
a tuple), and the third-party libraries *attrs* (which inspired dataclasses) and
*pydantic* (which actually checks types and converts input data). Dataclasses were added
to Python by PEP 557, written by Eric V. Smith.
:::

:::warning Common mistakes with dataclasses
1. **Forgetting the annotation.** `title = "x"` without `: str` is a class attribute,
   not a field: it is missing from `__init__`, `repr` and `==`.
2. **Thinking annotations are checked.** `Book(year="soon")` is accepted. Validate in
   `__post_init__` if it matters.
3. **Using `= []` or `= {}` as a default.** Python refuses it; use
   `field(default_factory=list)`.
4. **A field without a default after one with a default.** `TypeError: non-default
   argument 'y' follows default argument`. Reorder the fields, or give the later one a
   default too.
5. **Expecting a normal dataclass in a set.** `@dataclass` with the default `eq=True`
   makes instances unhashable. Use `frozen=True` for values you want to hash.
6. **Writing your own `__init__` in a dataclass.** It replaces the generated one, so the
   fields may not be set. Use `__post_init__` for extra work.
7. **Putting fields in the wrong order with `order=True`.** Comparison follows the order
   the fields are written; the first field is compared first.
:::

:::quiz Quick check
- q: "Which methods does a plain `@dataclass` (no options) generate? Select all that apply."
  type: multi
  options: ["`__init__`", "`__repr__`", "`__eq__`", "`__lt__`", "`__hash__` (making instances usable in sets)"]
  answer: [A, B, C]
  solution: |
    1. By default `@dataclass` writes `__init__`, `__repr__` and `__eq__` (A, B, C).
    2. Ordering methods like `__lt__` (D) need `order=True`.
    3. With `eq=True` and no `frozen=True`, the dataclass sets `__hash__` to `None`, so instances are unhashable (E is wrong). `frozen=True` adds a hash.
- q: "What happens when this class is defined?"
  code: |
    from dataclasses import dataclass

    @dataclass
    class Basket:
        owner: str
        items: list = []
  options: ["Every basket shares one list", "Python raises `ValueError` when the class is created, suggesting `default_factory`", "Each basket gets its own empty list", "`items` becomes a class attribute, not a field"]
  answer: B
  solution: |
    1. `dataclass` checks each default when it builds the class.
    2. A mutable default like `[]` would be shared by every instance, so it refuses with `ValueError: mutable default <class 'list'> for field items is not allowed: use default_factory`.
    3. A describes the bug Python is protecting you from; C is what `field(default_factory=list)` gives; D is wrong because the annotation `: list` makes it a field.
- q: "With `@dataclass(order=True)` and fields written in the order `year: int`, `title: str`, how are two objects compared by `<`?"
  options: ["By title, then year", "By year, then title", "By memory address", "They can't be compared"]
  answer: B
  solution: |
    1. `order=True` compares the tuples of fields in the order they are written: `(year, title)`.
    2. So the years are compared first, and titles only break ties.
    3. A reverses the order; C is the default identity behaviour of plain classes for `is`; D would be true without `order=True`.
- q: "`p = Point(1, 2)` is a `@dataclass(frozen=True)`. Which lines run without an error? Select all that apply."
  type: multi
  options: ["`p.x = 5`", "`q = replace(p, x=5)` (with `replace` from `dataclasses`)", "`s = {p, Point(1, 2)}`", "`print(p.x + p.y)`"]
  answer: [B, C, D]
  solution: |
    1. A assigns to a field of a frozen instance, which raises `FrozenInstanceError`.
    2. B makes a new `Point(5, 2)` and leaves `p` alone: allowed.
    3. C works because frozen dataclasses are hashable; the set has one element, since the two points are equal.
    4. D only reads fields, which is always allowed.
:::

## Exercises

:::exercise [easy] A book record
Write a dataclass `Book` with fields `title: str`, `author: str` and `year: int`, and a
method `age(now)` returning `now - year`.

```python starter
from dataclasses import dataclass

# your class here
```

```python tests
b = Book("Dune", "Frank Herbert", 1965)
assert repr(b) == "Book(title='Dune', author='Frank Herbert', year=1965)", repr(b)
assert b == Book("Dune", "Frank Herbert", 1965) and b != Book("Dune", "Frank Herbert", 1966)
assert b.age(2026) == 61
assert Book(year=1, author="a", title="t").title == "t"
```

:::solution
```python
from dataclasses import dataclass

@dataclass
class Book:
    title: str
    author: str
    year: int

    def age(self, now):
        return now - self.year
```
The decorator writes `__init__`, `__repr__` and `__eq__` from the three annotated fields,
in the order written. The method is ordinary; a dataclass is a normal class with some
methods written for you.
:::
:::

:::exercise [easy] Fix the shared shopping list
This dataclass doesn't even get created. Fix it so that each `Shopper` gets its own,
initially empty, list of items.

```python starter
from dataclasses import dataclass

@dataclass
class Shopper:
    name: str
    items: list = []

    def buy(self, item):
        self.items.append(item)
```

```python tests
a, b = Shopper("Ada"), Shopper("Bo")
a.buy("tea")
assert a.items == ["tea"] and b.items == [], "each shopper needs a separate list"
assert Shopper("Cy", ["milk"]).items == ["milk"]
assert repr(Shopper("Di")) == "Shopper(name='Di', items=[])"
```

:::solution
```python
from dataclasses import dataclass, field

@dataclass
class Shopper:
    name: str
    items: list = field(default_factory=list)

    def buy(self, item):
        self.items.append(item)
```
`field(default_factory=list)` calls `list()` once **per new object**, so every shopper
starts with a fresh empty list. A literal `[]` would be created once and shared, which is
why the dataclass machinery refuses it.
:::
:::

:::exercise [medium] A sortable class list
Write an ordered dataclass `Pupil` with fields `year_group: int`, `surname: str`,
`first_name: str` and `email: str`, so that sorting puts pupils by year group, then
surname, then first name, and so that `email` takes no part in sorting or equality.
Then write `register(pupils)` returning a list of strings `"Y<year> <surname>, <first>"`
in sorted order.

```python starter
from dataclasses import dataclass, field

# your code here
```

```python tests
ps = [Pupil(8, "Diaz", "Leo", "l@x"), Pupil(7, "Zhou", "Mei", "m@x"),
      Pupil(8, "Diaz", "Ana", "a@x"), Pupil(7, "Abbas", "Omar", "o@x")]
assert register(ps) == ["Y7 Abbas, Omar", "Y7 Zhou, Mei", "Y8 Diaz, Ana", "Y8 Diaz, Leo"], register(ps)
assert Pupil(7, "Zhou", "Mei", "one@x") == Pupil(7, "Zhou", "Mei", "two@x"), "email must not affect =="
assert Pupil(7, "Zhou", "Mei", "z") < Pupil(8, "Abbas", "Omar", "a"), "year group is compared first"
assert ps[0].surname == "Diaz", "register must not reorder the caller's list"
```

:::hint
Use `@dataclass(order=True)` and write the fields in the order they should be compared.
`email: str = field(compare=False)` leaves it out of both `==` and `<`. Use `sorted`, not
`.sort()`, so you don't change the caller's list.
:::

:::solution
```python
from dataclasses import dataclass, field

@dataclass(order=True)
class Pupil:
    year_group: int
    surname: str
    first_name: str
    email: str = field(compare=False)

def register(pupils):
    return [f"Y{p.year_group} {p.surname}, {p.first_name}" for p in sorted(pupils)]
```
`order=True` compares `(year_group, surname, first_name)` tuples, because those are the
fields with `compare=True`, in the order written. `field(compare=False)` without a default
is allowed: `email` is still a required argument; it is simply ignored when comparing.
:::
:::

:::exercise [medium] Frozen grid positions
Write a frozen dataclass `Pos(row: int, col: int)` with a method `moved(drow, dcol)`
returning a new position (use `dataclasses.replace` or the constructor) and a method
`neighbours()` returning the **set** of the four positions up, down, left and right.
Then write `reachable(start, walls, steps)`: the set of positions you can reach from
`start` in at most `steps` moves without entering a position in the set `walls`.

```python starter
from dataclasses import dataclass, replace

# your code here
```

```python tests
from dataclasses import FrozenInstanceError
p = Pos(2, 3)
assert p.moved(1, -1) == Pos(3, 2) and p == Pos(2, 3)
try:
    p.row = 9
    assert False, "Pos must be frozen"
except FrozenInstanceError:
    pass
assert p.neighbours() == {Pos(1, 3), Pos(3, 3), Pos(2, 2), Pos(2, 4)}
assert reachable(Pos(0, 0), set(), 0) == {Pos(0, 0)}
assert len(reachable(Pos(0, 0), set(), 2)) == 13
walls = {Pos(0, 1), Pos(1, 0), Pos(-1, 0)}
assert reachable(Pos(0, 0), walls, 3) == {Pos(0, 0), Pos(0, -1), Pos(1, -1), Pos(-1, -1),
                                         Pos(0, -2), Pos(1, -2), Pos(-1, -2), Pos(0, -3),
                                         Pos(2, -1), Pos(-2, -1)}
```

:::hint
Because `Pos` is frozen, it is hashable, so positions can go in sets. For `reachable`,
start with `seen = {start}` and a `frontier = {start}`; repeat `steps` times: the new
frontier is every neighbour of the frontier that isn't a wall and isn't already seen.
:::

:::solution
```python
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Pos:
    row: int
    col: int

    def moved(self, drow, dcol):
        return replace(self, row=self.row + drow, col=self.col + dcol)

    def neighbours(self):
        return {self.moved(-1, 0), self.moved(1, 0), self.moved(0, -1), self.moved(0, 1)}


def reachable(start, walls, steps):
    seen = {start}
    frontier = {start}
    for _ in range(steps):
        frontier = {n for p in frontier for n in p.neighbours()
                    if n not in walls and n not in seen}
        seen |= frontier
    return seen
```
The whole algorithm leans on hashing: sets of positions, `in` tests and set union all
need `Pos` to be hashable, which `frozen=True` provides. Each round expands the frontier
by one step, so after `steps` rounds `seen` holds everything within that many moves.
With no walls and 2 steps that is 1 + 4 + 8 = 13 positions. (This step-by-step expansion
is **breadth-first search**, which you'll study properly in the Algorithms track.)
:::
:::

:::exercise [hard] Validated readings
Write a dataclass `Reading` with fields `station: str`, `celsius: float` and a computed
field `kelvin: float` that is **not** passed to the initialiser. In `__post_init__`:
strip surrounding spaces from the station name and turn it to upper case, raise
`ValueError` if the station name is then empty or the temperature is below
−273.15 °C, and set `kelvin` to `celsius + 273.15` rounded to 2 decimal places. Then
write `coldest(readings)` returning the station name of the coldest reading.

```python starter
from dataclasses import dataclass, field

# your code here
```

```python tests
r = Reading("  thuwal ", 31.5)
assert r.station == "THUWAL" and r.kelvin == 304.65, r
assert repr(Reading("x", 0)) == "Reading(station='X', celsius=0, kelvin=273.15)", repr(Reading("x", 0))
for bad in [("   ", 10), ("lab", -300)]:
    try:
        Reading(*bad)
        assert False, f"Reading{bad} should raise ValueError"
    except ValueError:
        pass
assert coldest([Reading("a", 3), Reading("b", -7.5), Reading("c", 0)]) == "B"
try:
    Reading("a", 1, 2)
    assert False, "kelvin must not be an __init__ argument"
except TypeError:
    pass
```

:::hint
`kelvin: float = field(init=False)` keeps it out of `__init__` but keeps it in `repr`
and `==`. Inside `__post_init__`, assign `self.station = self.station.strip().upper()`
first, then validate, then set `self.kelvin`.
:::

:::solution
```python
from dataclasses import dataclass, field

@dataclass
class Reading:
    station: str
    celsius: float
    kelvin: float = field(init=False)

    def __post_init__(self):
        self.station = self.station.strip().upper()
        if not self.station:
            raise ValueError("station name cannot be empty")
        if self.celsius < -273.15:
            raise ValueError("below absolute zero")
        self.kelvin = round(self.celsius + 273.15, 2)


def coldest(readings):
    return min(readings, key=lambda r: r.celsius).station
```
`__post_init__` runs right after the generated `__init__` stores `station` and
`celsius`, so it can tidy, check and compute. **Normalising** the name (stripping and
capitalising) before checking means `"  thuwal "` and `"THUWAL"` become the same station.
Passing three arguments fails with `TypeError` because `init=False` removed `kelvin` from
the generated initialiser. The rounding matters: `31.5 + 273.15` is
`304.65000000000003` in floating point.
:::
:::

:::exercise [hard] Monthly statement
Using a frozen dataclass `Txn(date: str, amount: int, note: str = "")` (dates
`"YYYY-MM-DD"`, amounts in cents, zero amounts refused with `ValueError`), write a class
`Statement` that **has** a list of transactions, with:

* `add(txn)`;
* `balance()`: the sum of all amounts;
* `month(ym)`: a list of the transactions in month `ym` (such as `"2026-02"`), sorted by
  date;
* `summary()`: a dictionary from each month to a tuple `(money_in, money_out)`, both
  non-negative, with months in sorted order.

```python starter
from dataclasses import dataclass

# your code here
```

```python tests
s = Statement()
for t in [Txn("2026-02-14", -2500, "flowers"), Txn("2026-01-31", 300000, "salary"),
          Txn("2026-02-01", -95000, "rent"), Txn("2026-01-03", -1250, "coffee"),
          Txn("2026-02-28", 300000, "salary")]:
    s.add(t)
assert s.balance() == 501250
assert [t.note for t in s.month("2026-02")] == ["rent", "flowers", "salary"]
assert s.month("2025-12") == []
assert s.summary() == {"2026-01": (300000, 1250), "2026-02": (300000, 97500)}, s.summary()
assert list(s.summary()) == ["2026-01", "2026-02"], "months in sorted order"
try:
    Txn("2026-03-01", 0)
    assert False, "zero amounts should be refused"
except ValueError:
    pass
assert len({Txn("2026-01-01", 5), Txn("2026-01-01", 5)}) == 1, "Txn must be hashable"
```

:::hint
`t.date[:7]` is the month. ISO dates sort correctly as strings. For `summary`, build a
dictionary of `[in, out]` lists, then make a new dictionary of tuples by looping over
`sorted(...)` of its keys. Money out should be reported as a positive number: subtract
negative amounts.
:::

:::solution
```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Txn:
    date: str
    amount: int
    note: str = ""

    def __post_init__(self):
        if self.amount == 0:
            raise ValueError("a transaction must move some money")


class Statement:
    def __init__(self):
        self._txns = []

    def add(self, txn):
        self._txns.append(txn)

    def balance(self):
        return sum(t.amount for t in self._txns)

    def month(self, ym):
        return sorted((t for t in self._txns if t.date[:7] == ym), key=lambda t: t.date)

    def summary(self):
        totals = {}
        for t in self._txns:
            pair = totals.setdefault(t.date[:7], [0, 0])
            if t.amount > 0:
                pair[0] += t.amount
            else:
                pair[1] -= t.amount
        return {m: tuple(totals[m]) for m in sorted(totals)}
```
The design splits the work in the way this module has argued for: each transaction is an
unchangeable **value** (a frozen dataclass that validates itself), and the statement is
the **thing with state** that composes them and computes everything else from them on
demand. Because ISO dates (`YYYY-MM-DD`) sort correctly as plain strings, `sorted` by date
needs no date parsing. `setdefault(key, [0, 0])` returns the existing pair or inserts a
new one, a compact form of the grouping pattern; each month gets its own new list
because `[0, 0]` is evaluated on each call.
:::
:::

:::summary
- `@dataclass` turns a class body of annotated **fields** (`name: str`) into a class with a generated `__init__`, `__repr__` and `__eq__`. Annotations are not checked at run time.
- Defaults come after required fields; mutable defaults need `field(default_factory=list)`. `field()` also offers `compare=False`, `repr=False` and `init=False`.
- `order=True` adds `<`, `<=`, `>`, `>=`, comparing fields as a tuple in the order written. `frozen=True` makes instances immutable and hashable; use `dataclasses.replace` to make modified copies.
- `__post_init__` runs after the generated `__init__`: use it to validate, normalise and compute derived fields.
- `asdict` converts a dataclass to a dictionary (for example, to save as JSON).
- Use tuples for tiny anonymous groups, dicts for open-ended keys, dataclasses for records and values, and plain classes for objects with behaviour and invariants; frozen dataclass values composed into a stateful class is a strong, common design.
:::
