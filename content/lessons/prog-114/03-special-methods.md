---
title: "Special methods"
minutes: 60
objectives:
  - "Explain how Python turns operators and built-in functions such as `+`, `==`, `len` and `print` into calls of special methods"
  - "Write `__repr__` and `__str__` so that objects display usefully"
  - "Define equality with `__eq__` and ordering with `__lt__`, and explain why `__eq__` affects hashing"
  - "Make objects work with arithmetic operators and return `NotImplemented` when an operation does not apply"
  - "Make a class behave like a container with `__len__`, `__getitem__`, `__contains__` and `__iter__`"
---

Make a few points with the `Point` class from the last lesson, and try to treat them
the way you treat numbers or strings:

```python run
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

p = Point(1, 2)
print(p)
print(Point(1, 2) == Point(1, 2))
try:
    print(sorted([Point(3, 1), Point(1, 5)]))
except TypeError as e:
    print("TypeError:", e)
```

The output is disappointing: a memory address instead of `(1, 2)`; two points with the
same coordinates that are "not equal"; and a list of points that cannot be sorted. Yet
`print(3)`, `3 == 3` and `sorted([3, 1])` all work. What do numbers have that our points
lack? The answer is a handful of methods with double-underscore names. Give your class
the same methods, and it joins in with `print`, `==`, `<`, `+`, `len`, `in` and `for`
just like a built-in type.

## Operators are method calls in disguise

Python translates almost every operator and many built-in functions into a call of a
**special method** (also called a *magic* or *dunder* method) on the object involved:

| You write | Python calls |
|---|---|
| `repr(x)`, and showing `x` inside a list | `x.__repr__()` |
| `str(x)`, `print(x)`, `f"{x}"` | `x.__str__()` |
| `a == b` | `a.__eq__(b)` |
| `a < b`, `sorted(...)`, `min`, `max` | `a.__lt__(b)` |
| `a + b`, `a - b`, `a * b` | `a.__add__(b)`, `a.__sub__(b)`, `a.__mul__(b)` |
| `len(x)` | `x.__len__()` |
| `x[i]` | `x.__getitem__(i)` |
| `v in x` | `x.__contains__(v)` |
| `for v in x:` | `x.__iter__()` |
| `hash(x)`, using `x` as a dict key or set item | `x.__hash__()` |

You've already met one: `__init__`, which Python calls when you create an object. The
built-in types simply define these methods; `int` has an `__add__`, `list` has a
`__len__`. You can see it for yourself:

```python run
print((3).__add__(4))            # what 3 + 4 really does
print([10, 20, 30].__len__())    # what len([10, 20, 30]) really does
print("abc".__contains__("b"))   # what "b" in "abc" really does
```

You should never *call* special methods like this in real code (write `3 + 4`). But
you can *define* them in your own classes, and then the operators work. The rules for
all of this are known as Python's **data model**; the official *Python Language
Reference*, chapter 3, "Data model", lists every special method.

## Showing objects: `__repr__` and `__str__`

There are two ways to turn an object into text, for two audiences:

* **`__repr__`** is for **programmers**: it should be unambiguous, and ideally look like
  the Python code that would recreate the object, such as `Point(1, 2)`. It is what you
  see in the interactive shell, in a debugger, and for each item when you print a list.
* **`__str__`** is for **users**: a friendly, readable form, such as `(1, 2)`. It is what
  `print` and f-strings use.

If a class defines only `__repr__`, Python uses it for `str` as well, so **always write
`__repr__` first**; add `__str__` only when users need a different form.

```python run
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return f"Point({self.x!r}, {self.y!r})"

    def __str__(self):
        return f"({self.x}, {self.y})"

p = Point(1, 2)
print(p)                 # __str__
print(repr(p))           # __repr__
print([p, Point(0, 0)])  # a list shows its items with __repr__
print(f"at {p}, debug {p!r}")
```

Inside an f-string, `!r` asks for the `repr` of a value instead of its `str`. That is why
`__repr__` uses `{self.x!r}`: if `x` were the string `"1"`, the repr would show
`Point('1', 2)`, making it obvious that something is wrong, while `str` would show a
misleading `Point(1, 2)`.

:::tip Make debugging pleasant
A good `__repr__` is the cheapest debugging tool there is. The moment you print a list of
your objects, or see one in an error message, you know exactly what is in it. Writing it
takes one line; do it for every class.
:::

## Equality: `__eq__`, and what it does to hashing

By default, `a == b` for your own class means `a is b`: two objects are equal only if
they are the very same object. That is rarely what you want for values like points or
money. Define `__eq__` to say when two objects have equal **values**:

```python run
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return f"Point({self.x}, {self.y})"

    def __eq__(self, other):
        if not isinstance(other, Point):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)

print(Point(1, 2) == Point(1, 2))
print(Point(1, 2) != Point(1, 3))       # != is worked out from __eq__ automatically
print(Point(1, 2) == "a string")
print(Point(1, 2) in [Point(0, 0), Point(1, 2)])   # `in` on a list uses ==
```

Three details matter here.

1. **Compare tuples of the attributes.** `(self.x, self.y) == (other.x, other.y)` is
   short and hard to get wrong, and extends easily to more attributes.
2. **Return `NotImplemented` for other types.** `NotImplemented` is a special value that
   tells Python "I don't know how to compare with that". Python then tries the other
   object's `__eq__`, and if that gives up too, falls back to `is`, so
   `Point(1, 2) == "a string"` is simply `False`. Without the `isinstance` check,
   `other.x` would crash with `AttributeError` on a string.
3. **You get `!=` for free.** Python works out `a != b` as "not `a == b`" when you define
   only `__eq__`.

Now for the subtle part. Sets and dictionaries find items using a **hash**: a number
computed from the value (see the lessons on dictionaries and sets). The rule that makes
them work is:

> **If `a == b`, then `hash(a) == hash(b)` must be true.**

The default hash is based on identity, which would break this rule as soon as you define
value-based equality. So Python protects you: **when a class defines `__eq__` but not
`__hash__`, its instances become unhashable.**

```python run
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y
    def __eq__(self, other):
        if not isinstance(other, Point):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)

try:
    s = {Point(1, 2)}
except TypeError as e:
    print("TypeError:", e)
```

If your objects should be usable as dictionary keys or set items, define `__hash__` from
the **same** attributes that `__eq__` compares, by hashing a tuple of them:

```python run
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y
    def __repr__(self):
        return f"Point({self.x}, {self.y})"
    def __eq__(self, other):
        if not isinstance(other, Point):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)
    def __hash__(self):
        return hash((self.x, self.y))

visited = {Point(0, 0), Point(1, 2), Point(1, 2)}
print(visited)                       # duplicates removed
print(Point(1, 2) in visited)
```

:::important Only hash objects that never change
A set files each item under its hash when the item is added. If you later **mutate** the
object, its hash changes, and the set looks for it in the wrong place: the item is "in"
the set but `in` says `False`. That's why lists are unhashable. Give a class `__hash__`
only if its objects are never changed after creation (they are **immutable**), or at
least the attributes used by `__eq__` never change. Lesson 6 shows an easy way to make
such classes with `@dataclass(frozen=True)`.
:::

## Ordering: `__lt__` and friends

`sorted`, `min`, `max` and `list.sort` compare items with `<`. To make your objects
sortable, define `__lt__` ("less than"). There are six comparison methods in all:

| Operator | `<` | `<=` | `>` | `>=` | `==` | `!=` |
|---|---|---|---|---|---|---|
| Method | `__lt__` | `__le__` | `__gt__` | `__ge__` | `__eq__` | `__ne__` |

`sorted` needs only `__lt__`. Python also uses a **reflected** method: if `a > b` is asked
and `a` has no `__gt__`, Python tries `b < a`. Still, writing all six by hand is tedious
and error-prone, so the standard library's `functools.total_ordering` **decorator**
fills in the missing ones from `__eq__` and one of the others. (A *decorator* is the
`@name` line above a class or function; it modifies what follows it. You'll learn to
write your own in the module *Python in depth*.)

```python run
from functools import total_ordering

@total_ordering
class Version:
    """A software version such as 3.12.1, compared number by number."""
    def __init__(self, text):
        self.parts = tuple(int(p) for p in text.split("."))

    def __repr__(self):
        return "Version(" + repr(".".join(str(p) for p in self.parts)) + ")"

    def __eq__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        return self.parts == other.parts

    def __lt__(self, other):
        if not isinstance(other, Version):
            return NotImplemented
        return self.parts < other.parts

vs = [Version("3.10.0"), Version("3.9.7"), Version("3.12.1"), Version("2.7.18")]
print(sorted(vs))
print(max(vs))
print(Version("3.10.0") >= Version("3.9.7"))   # supplied by total_ordering
print("3.10.0" < "3.9.7")                      # strings compare letter by letter: wrong!
```

The last line shows why the class is worth having: as *strings*, `"3.10.0"` sorts before
`"3.9.7"` because the character `1` comes before `9`. Comparing tuples of integers gives
the right answer, because tuples compare item by item, as you saw in the lesson on tuples.

:::note You don't always need `__lt__`
If you only need to sort objects one particular way, once, a `key` function is simpler:
`sorted(people, key=lambda p: p.age)`. Define `__lt__` when your objects have **one
natural order** that everyone would expect: versions, dates, playing cards, money in one
currency.
:::

:::example Money that refuses to mix currencies
**Problem.** Adding 10 dollars to 10 euros and getting "20" is a real and expensive bug.
Write a `Money` class that stores an amount and a currency code, shows itself clearly,
compares equal only to the same amount in the same currency, can be added and compared
with `<` (same currency only), and refuses to mix currencies.

**Plan.** Store the amount in **cents** as an integer, which avoids floating-point
surprises like `0.1 + 0.2 != 0.3`. Write `__repr__` and `__str__`, then `__eq__`,
`__lt__` and `__add__`. Mixing currencies is a programming error, so raise `ValueError`.

**Solution.**

1. `__init__` stores integer cents and a currency.
2. `__repr__` shows the constructor call; `__str__` shows `12.50 USD`.
3. `__eq__` compares `(cents, currency)` tuples.
4. A helper `_check(other)` raises if the currencies differ; `__add__` and `__lt__` call it.
5. `__add__` returns a **new** `Money`, like `+` on numbers.

```python run
from functools import total_ordering

@total_ordering
class Money:
    def __init__(self, cents, currency):
        self.cents = int(cents)
        self.currency = currency

    def __repr__(self):
        return f"Money({self.cents}, {self.currency!r})"

    def __str__(self):
        return f"{self.cents // 100}.{self.cents % 100:02d} {self.currency}"

    def __eq__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        return (self.cents, self.currency) == (other.cents, other.currency)

    def __hash__(self):
        return hash((self.cents, self.currency))

    def _check(self, other):
        if self.currency != other.currency:
            raise ValueError(f"cannot combine {self.currency} and {other.currency}")

    def __add__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._check(other)
        return Money(self.cents + other.cents, self.currency)

    def __lt__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        self._check(other)
        return self.cents < other.cents

lunch = Money(1250, "USD")
coffee = Money(375, "USD")
print(lunch + coffee)
print(repr(lunch + coffee))
print(coffee < lunch, max(lunch, coffee))
print(lunch == Money(1250, "USD"), lunch == Money(1250, "EUR"))
try:
    lunch + Money(1000, "EUR")
except ValueError as e:
    print("refused:", e)
```

**Check.** 12.50 + 3.75 = 16.25 USD, and the printed result is `16.25 USD`. Equal amounts
in different currencies are not equal, and adding them is refused with a clear message
instead of a silent wrong answer. The `:02d` format pads cents to two digits, so 5 cents
shows as `0.05`, not `0.5`. (This simple version assumes amounts are not negative.)
:::

## Arithmetic operators

Each arithmetic operator has a special method: `__add__` (`+`), `__sub__` (`-`),
`__mul__` (`*`), `__truediv__` (`/`), `__neg__` (unary `-x`), `__abs__` (`abs(x)`) and
more. They should **return a new object** and leave both operands unchanged, just as
`3 + 4` does not change 3.

When an operation does not make sense for the other operand's type, return
`NotImplemented`. Python then tries the **reflected** method of the right-hand operand:
for `a * b`, if `a.__mul__(b)` returns `NotImplemented`, Python tries `b.__rmul__(a)`.
That is how `2 * v` can work for a vector `v`: `int` doesn't know about vectors, so
Python asks the vector's `__rmul__`. (Python tries the reflected method only when the two
operands have **different** types; for two vectors, `v * w` uses `v.__mul__` alone.)

```python run
class Vector:
    def __init__(self, x, y):
        self.x, self.y = x, y

    def __repr__(self):
        return f"Vector({self.x}, {self.y})"

    def __add__(self, other):
        if not isinstance(other, Vector):
            return NotImplemented
        return Vector(self.x + other.x, self.y + other.y)

    def __mul__(self, k):                 # vector * number
        if not isinstance(k, (int, float)):
            return NotImplemented
        return Vector(self.x * k, self.y * k)

    def __rmul__(self, k):                # number * vector
        return self * k

    def __neg__(self):
        return Vector(-self.x, -self.y)

    def __abs__(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5

v = Vector(3, 4)
w = Vector(1, 1)
print(v + w, v * 2, 2 * v, -v, abs(v))
try:
    v * w
except TypeError as e:
    print("TypeError:", e)
```

The last line is good behaviour: multiplying two vectors with `*` is ambiguous (dot
product? cross product?), so the class refuses, and because it returned `NotImplemented`
rather than crashing, Python produced a clear standard `TypeError`.

## Containers: `__len__`, `__getitem__`, `__contains__`, `__iter__`

If your class holds a collection of things, four special methods make it feel like a
built-in collection:

* `__len__` makes `len(x)` work. It also decides truth: an object whose length is 0
  counts as false in `if x:` (unless the class defines `__bool__`).
* `__getitem__` makes `x[i]` work, and with it slicing if you pass the index on to a list.
* `__contains__` makes `v in x` work.
* `__iter__` makes `for v in x:` work. The simplest version returns `iter(...)` of an
  internal list: `iter` is the built-in that starts an iteration over any collection.

```python run
class Playlist:
    def __init__(self, name, songs=None):
        self.name = name
        self._songs = list(songs) if songs else []

    def __repr__(self):
        return f"Playlist({self.name!r}, {self._songs!r})"

    def add(self, song):
        self._songs.append(song)

    def __len__(self):
        return len(self._songs)

    def __getitem__(self, i):
        return self._songs[i]

    def __contains__(self, song):
        return song in self._songs

    def __iter__(self):
        return iter(self._songs)

road = Playlist("Road trip", ["Africa", "Hotel California"])
road.add("Bohemian Rhapsody")
print(len(road), road[0], road[-1], road[0:2])
print("Africa" in road, "Yesterday" in road)
for i, song in enumerate(road, start=1):
    print(i, song)
empty = Playlist("Empty")
print("empty is falsy:", not empty)
print(sorted(road))       # anything iterable works with sorted, list, sum...
```

This is called **delegation**: the playlist passes each request on to the list it
holds. The class decides which list operations to offer. A playlist that allowed
`road._songs.sort()` would let anyone reorder it; this one only offers what makes sense.
Lesson 5 returns to this idea.

:::warning Common mistakes with special methods
1. **Returning instead of printing, and vice versa.** `__repr__` and `__str__` must
   **return** a string. A `__str__` that calls `print` and returns `None` makes
   `print(obj)` fail with `TypeError: __str__ returned non-string`.
2. **Defining `__eq__` and then using objects in a set or as dict keys.** You get
   `TypeError: unhashable type`. Add a `__hash__` that hashes the same attributes, and only
   if the objects never change.
3. **Crashing on other types in `__eq__`.** `return self.x == other.x` raises
   `AttributeError` when compared with `None` or a string. Check `isinstance` and return
   `NotImplemented`.
4. **Raising `NotImplementedError` instead of returning `NotImplemented`.** They are
   different things: `NotImplemented` is a value meaning "try the other operand";
   `NotImplementedError` is an exception meaning "this method hasn't been written".
5. **Making arithmetic mutate.** `__add__` that does `self.x += other.x` and returns
   `self` changes the left operand, so after `c = a + b`, `a` has changed too. Return a
   new object.
6. **Inconsistent `__eq__` and `__hash__`.** Hashing an attribute that `__eq__` ignores
   (or the other way round) breaks sets and dicts in confusing ways.
:::

:::quiz Quick check
- q: "A class defines `__repr__` returning `\"Card('A', 'spades')\"` and **no** `__str__`. What does `print(card)` show?"
  options: ["`<__main__.Card object at 0x...>`", "`Card('A', 'spades')`", "Nothing; `print` needs `__str__`", "`A spades`"]
  answer: B
  solution: |
    1. `print` calls `str(card)`, which looks for `__str__`.
    2. When a class has no `__str__` of its own, `str` falls back to `__repr__`.
    3. So `print` shows `Card('A', 'spades')`. A is the output with neither method; C is wrong because of the fallback; D would need a custom `__str__`.
- q: "Which statements are true about a class that defines `__eq__` but not `__hash__`? Select all that apply."
  type: multi
  options: ["Its instances cannot be put in a set", "`a != b` still works", "`hash(a)` returns the hash of `id(a)`", "Its instances can be items of a list, and `in` on that list uses `__eq__`"]
  answer: [A, B, D]
  solution: |
    1. Defining `__eq__` without `__hash__` sets `__hash__` to `None`, so the instances are unhashable: they can't go in a set (A true) and `hash(a)` raises `TypeError` (C false).
    2. `!=` is derived from `__eq__` automatically (B true).
    3. Lists don't need hashing; `x in some_list` compares with `==`, which uses `__eq__` (D true).
- q: "For `2 * v`, where `v` is a `Vector` with `__mul__` and `__rmul__`, which method actually computes the result?"
  options: ["`int.__mul__`", "`v.__mul__(2)` directly", "`v.__rmul__(2)`, after `int.__mul__` returns `NotImplemented`", "Neither; Python raises `TypeError`"]
  answer: C
  solution: |
    1. Python first tries the left operand: `(2).__mul__(v)`. `int` doesn't know vectors, so it returns `NotImplemented`.
    2. Python then tries the right operand's reflected method, `v.__rmul__(2)`, which here returns `v * 2`.
    3. A gives up rather than computing; B is never called first because 2 is on the left (although `__rmul__` calls it internally); D would happen only without `__rmul__`.
- q: "What is wrong with this `__add__`?"
  options: ["Nothing", "It changes the left-hand operand, so after `c = a + b`, `a` has changed", "It should return `NotImplemented`", "It must be called `__plus__`"]
  answer: B
  solution: |
    1. `self.n += other.n` mutates `self`, the left operand.
    2. Returning `self` means `c` is the same object as `a`, now changed.
    3. Operators like `+` should leave their operands alone and return a new object: `return Num(self.n + other.n)`.
    4. C applies only to unsupported types; D is wrong, `+` maps to `__add__`.
  code: |
    class Num:
        def __init__(self, n):
            self.n = n
        def __add__(self, other):
            self.n += other.n
            return self
:::

## Exercises

:::exercise [easy] A point that prints and compares
Add `__repr__` and `__eq__` to `Point` so that `repr(Point(1, 2))` is exactly
`"Point(1, 2)"`, two points with the same coordinates are equal, and comparing a point
with something that isn't a point gives `False` (not an error).

```python starter
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    # your methods here
```

```python tests
assert repr(Point(1, 2)) == "Point(1, 2)", f"got {repr(Point(1, 2))}"
assert str(Point(-3, 0)) == "Point(-3, 0)", "with no __str__, str uses __repr__"
assert Point(1, 2) == Point(1, 2)
assert Point(1, 2) != Point(2, 1)
assert (Point(1, 2) == "Point(1, 2)") is False
assert (Point(0, 0) == None) is False
assert [Point(1, 1), Point(2, 2)].index(Point(2, 2)) == 1
```

:::solution
```python
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return f"Point({self.x}, {self.y})"

    def __eq__(self, other):
        if not isinstance(other, Point):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)
```
`__repr__` returns (not prints) the string. In `__eq__`, returning `NotImplemented` for a
non-point lets Python fall back to its default, which reports `False`; without the check,
`other.x` would raise `AttributeError` for a string or `None`. `list.index` finds the
item using `==`, so it works too.
:::
:::

:::exercise [easy] Two faces of a book
Write a class `Book(title, author)` whose `str` is `"Dune by Frank Herbert"` and whose
`repr` is `"Book('Dune', 'Frank Herbert')"` (with quotes around the strings, as `!r`
gives).

```python starter
class Book:
    def __init__(self, title, author):
        self.title = title
        self.author = author

    # your methods here
```

```python tests
b = Book("Dune", "Frank Herbert")
assert str(b) == "Dune by Frank Herbert", f"got {str(b)!r}"
assert repr(b) == "Book('Dune', 'Frank Herbert')", f"got {repr(b)!r}"
assert f"{b}" == "Dune by Frank Herbert"
assert repr([b]) == "[Book('Dune', 'Frank Herbert')]", "lists use repr for their items"
```

:::solution
```python
class Book:
    def __init__(self, title, author):
        self.title = title
        self.author = author

    def __str__(self):
        return f"{self.title} by {self.author}"

    def __repr__(self):
        return f"Book({self.title!r}, {self.author!r})"
```
`!r` applies `repr` to each string, which adds the quotes, so the `repr` looks like the
code that would rebuild the object. `print` and f-strings use `__str__`; a list uses
`__repr__` for each item.
:::
:::

:::exercise [medium] Sorting clock times
Write a class `Time(hours, minutes)` for times of day. Give it a `__repr__` that shows
`Time(9, 5)` as `09:05`, an `__eq__`, and a `__lt__`, and use `functools.total_ordering`
so that `<=`, `>` and `>=` work too. Then `sorted` and `max` should work on lists of
times.

```python starter
from functools import total_ordering

class Time:
    def __init__(self, hours, minutes):
        self.hours = hours
        self.minutes = minutes

    # your methods here
```

```python tests
ts = [Time(13, 30), Time(9, 5), Time(13, 5), Time(0, 0)]
assert repr(Time(9, 5)) == "09:05", f"got {repr(Time(9, 5))}"
assert sorted(ts) == [Time(0, 0), Time(9, 5), Time(13, 5), Time(13, 30)], f"got {sorted(ts)}"
assert max(ts) == Time(13, 30)
assert Time(10, 0) > Time(9, 59) and Time(10, 0) >= Time(10, 0) and Time(8, 0) <= Time(8, 1)
assert Time(7, 0) != Time(7, 1)
assert (Time(7, 0) == "07:00") is False
```

:::hint
Compare `(self.hours, self.minutes)` with `(other.hours, other.minutes)`: tuples compare
item by item. Put `@total_ordering` on the line above `class Time:`. `f"{n:02d}"` pads a
number to two digits.
:::

:::solution
```python
from functools import total_ordering

@total_ordering
class Time:
    def __init__(self, hours, minutes):
        self.hours = hours
        self.minutes = minutes

    def __repr__(self):
        return f"{self.hours:02d}:{self.minutes:02d}"

    def _key(self):
        return (self.hours, self.minutes)

    def __eq__(self, other):
        if not isinstance(other, Time):
            return NotImplemented
        return self._key() == other._key()

    def __lt__(self, other):
        if not isinstance(other, Time):
            return NotImplemented
        return self._key() < other._key()
```
A private helper `_key` returns the tuple to compare, so `__eq__` and `__lt__` cannot
disagree about what makes two times the same. `total_ordering` builds `__le__`, `__gt__`
and `__ge__` from these two. Here `__repr__` breaks the "looks like code" guideline
because the exercise asked for it; in practice `Time(9, 5)` as the `repr` and `09:05` as
the `str` would be better.
:::
:::

:::exercise [medium] A hand of cards
Write a class `Hand` that holds a list of card strings such as `"AS"` (ace of spades)
and supports `len(hand)`, `hand[i]`, `card in hand` and `for card in hand`. Add a method
`add(card)` and a `__repr__` giving `Hand(['AS', '10H'])`. An empty hand must be falsy.

```python starter
class Hand:
    def __init__(self, cards=None):
        self._cards = list(cards) if cards else []

    # your methods here
```

```python tests
h = Hand(["AS", "10H"])
h.add("QD")
assert len(h) == 3 and h[0] == "AS" and h[-1] == "QD"
assert "10H" in h and "2C" not in h
assert [c for c in h] == ["AS", "10H", "QD"]
assert repr(Hand(["AS", "10H"])) == "Hand(['AS', '10H'])", f"got {repr(Hand(['AS', '10H']))}"
assert not Hand(), "an empty hand should be falsy"
assert h[0:2] == ["AS", "10H"], "slicing passes through to the list"
cards = ["KH"]
h2 = Hand(cards)
cards.append("2C")
assert len(h2) == 1, "Hand must copy the list it is given"
```

:::solution
```python
class Hand:
    def __init__(self, cards=None):
        self._cards = list(cards) if cards else []

    def add(self, card):
        self._cards.append(card)

    def __repr__(self):
        return f"Hand({self._cards!r})"

    def __len__(self):
        return len(self._cards)

    def __getitem__(self, i):
        return self._cards[i]

    def __contains__(self, card):
        return card in self._cards

    def __iter__(self):
        return iter(self._cards)
```
Each special method **delegates** to the internal list. `__len__` gives truthiness for
free: an empty hand has length 0, so `not Hand()` is `True`. `__getitem__` passes `i`
straight to the list, so slices work too. The initialiser copies the list it is given
(`list(cards)`) so that the hand is not an alias of the caller's list; the `None`
default avoids the mutable default argument trap.
:::
:::

:::exercise [hard] Exact fractions
Write a class `Frac(num, den)` for exact fractions.

* Store them in **lowest terms** with a positive denominator: `Frac(2, -4)` becomes
  numerator `-1`, denominator `2`. Raise `ValueError` for a zero denominator.
* `repr(Frac(1, 2))` is `"Frac(1, 2)"`.
* Support `+`, `*`, `==`, `<` (and the other comparisons via `total_ordering`) and
  `hash`, so fractions can go in sets.
* `Frac(1, 2) + 1` should work too: treat an `int` as a fraction over 1.

```python starter
from functools import total_ordering
from math import gcd

class Frac:
    def __init__(self, num, den):
        # your code here
        pass
```

```python tests
assert repr(Frac(2, -4)) == "Frac(-1, 2)", f"got {repr(Frac(2, -4))}"
assert Frac(1, 2) + Frac(1, 3) == Frac(5, 6)
assert Frac(2, 3) * Frac(3, 4) == Frac(1, 2)
assert Frac(1, 2) == Frac(2, 4) and hash(Frac(1, 2)) == hash(Frac(3, 6))
assert len({Frac(1, 2), Frac(2, 4), Frac(-3, -6)}) == 1
assert Frac(1, 3) < Frac(1, 2) and Frac(-1, 2) < Frac(0, 1) and Frac(3, 4) >= Frac(3, 4)
assert Frac(1, 2) + 1 == Frac(3, 2)
assert 1 + Frac(1, 2) == Frac(3, 2), "int + Frac needs __radd__"
assert sorted([Frac(3, 4), Frac(1, 4), Frac(1, 2)]) == [Frac(1, 4), Frac(1, 2), Frac(3, 4)]
assert (Frac(1, 2) == "1/2") is False
try:
    Frac(1, 0)
    assert False, "a zero denominator should raise ValueError"
except ValueError:
    pass
```

:::hint
In `__init__`, divide both parts by `gcd(num, den)`, then flip both signs if the
denominator is negative. Write a helper that turns an `int` into a `Frac` and returns `None` for any other
type, so each operator can return `NotImplemented` when the helper gives `None`. For `a/b < c/d` with positive
denominators, compare `a*d < c*b`. `__radd__` can simply return `self + other`.
:::

:::solution
```python
from functools import total_ordering
from math import gcd

@total_ordering
class Frac:
    def __init__(self, num, den):
        if den == 0:
            raise ValueError("denominator cannot be zero")
        g = gcd(num, den)
        num, den = num // g, den // g
        if den < 0:
            num, den = -num, -den
        self.num, self.den = num, den

    def __repr__(self):
        return f"Frac({self.num}, {self.den})"

    @staticmethod
    def _coerce(x):
        if isinstance(x, Frac):
            return x
        if isinstance(x, int):
            return Frac(x, 1)
        return None

    def __add__(self, other):
        o = Frac._coerce(other)
        if o is None:
            return NotImplemented
        return Frac(self.num * o.den + o.num * self.den, self.den * o.den)

    def __radd__(self, other):
        return self + other

    def __mul__(self, other):
        o = Frac._coerce(other)
        if o is None:
            return NotImplemented
        return Frac(self.num * o.num, self.den * o.den)

    def __rmul__(self, other):
        return self * other

    def __eq__(self, other):
        o = Frac._coerce(other)
        if o is None:
            return NotImplemented
        return (self.num, self.den) == (o.num, o.den)

    def __hash__(self):
        return hash((self.num, self.den))

    def __lt__(self, other):
        o = Frac._coerce(other)
        if o is None:
            return NotImplemented
        return self.num * o.den < o.num * self.den
```
The key design decision is the **normal form**: every fraction is stored in lowest terms
with a positive denominator. Then equal fractions have identical attributes, so `__eq__`
can just compare the pair, and `__hash__` of the pair automatically satisfies "equal
objects have equal hashes" (`Frac(1, 2)` and `Frac(3, 6)` both store `(1, 2)`). Because
denominators are positive, cross-multiplying preserves the direction of `<`. `_coerce`
lets every operator accept an `int` and return `NotImplemented` for anything else.
`@staticmethod` marks a method that needs no `self`; you can read it as "a plain function
kept inside the class". Python's standard library has a full version of this class,
`fractions.Fraction`; compare yours with it.
:::
:::

:::exercise [hard] A 2D vector with operators
Write a class `Vec2` with `__repr__` (giving `Vec2(1, 2)`), `__eq__`, `__add__`,
`__sub__`, `__neg__`, `__abs__` (the length), `__mul__` and `__rmul__` for multiplication
by a number, and a method `dot(other)` for the dot product
$x_1 x_2 + y_1 y_2$. Multiplying two vectors with `*` must raise `TypeError`, and no
operator may change its operands.

```python starter
class Vec2:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    # your methods here
```

```python tests
a, b = Vec2(1, 2), Vec2(3, -1)
assert a + b == Vec2(4, 1) and a - b == Vec2(-2, 3) and -a == Vec2(-1, -2)
assert a * 3 == Vec2(3, 6) and 3 * a == Vec2(3, 6) and 0.5 * a == Vec2(0.5, 1.0)
assert abs(Vec2(3, 4)) == 5
assert a.dot(b) == 1
assert repr(a) == "Vec2(1, 2)"
assert a == Vec2(1, 2) and b == Vec2(3, -1), "operators must not change their operands"
try:
    a * b
    assert False, "vector * vector should raise TypeError"
except TypeError:
    pass
assert (a == (1, 2)) is False
```

:::hint
`__mul__` should return `NotImplemented` unless the other operand is an `int` or a
`float`. When `__mul__` returns `NotImplemented` and no other method can help, Python
raises the `TypeError` for you. `__rmul__` handles `3 * a`, where `int` gives up first.
:::

:::solution
```python
class Vec2:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return f"Vec2({self.x}, {self.y})"

    def __eq__(self, other):
        if not isinstance(other, Vec2):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)

    def __add__(self, other):
        if not isinstance(other, Vec2):
            return NotImplemented
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        if not isinstance(other, Vec2):
            return NotImplemented
        return Vec2(self.x - other.x, self.y - other.y)

    def __neg__(self):
        return Vec2(-self.x, -self.y)

    def __abs__(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5

    def __mul__(self, k):
        if not isinstance(k, (int, float)):
            return NotImplemented
        return Vec2(self.x * k, self.y * k)

    def __rmul__(self, k):
        return self.__mul__(k)

    def dot(self, other):
        return self.x * other.x + self.y * other.y
```
For `a * b` Python calls `a.__mul__(b)`, which returns `NotImplemented`. Both operands
are `Vec2`s, so Python does not try a reflected method; with nothing left to try, it
raises `TypeError: unsupported operand type(s)`. For `3 * a`, `int.__mul__` declines,
the types differ, so Python calls `a.__rmul__(3)`. The dot product
is a named method rather than `*` because a name says exactly which product you mean.
Every operator builds a new `Vec2`, so `a` and `b` are untouched.
:::
:::

:::summary
- Operators and built-ins call **special methods**: `print` → `__str__`, `repr` → `__repr__`, `==` → `__eq__`, `<` → `__lt__`, `+` → `__add__`, `len` → `__len__`, `x[i]` → `__getitem__`, `in` → `__contains__`, `for` → `__iter__`, `hash` → `__hash__`.
- Always write `__repr__` (for programmers, ideally like the constructor call); add `__str__` for a friendlier user-facing form. Both **return** strings.
- Define `__eq__` to compare values (compare tuples of attributes) and return **`NotImplemented`** for types you don't handle. Defining `__eq__` makes objects unhashable unless you also define `__hash__` from the same attributes, and only immutable objects should be hashable.
- Define `__lt__` (plus `@functools.total_ordering`) for objects with one natural order; use `key=` for one-off orders.
- Arithmetic methods return **new** objects; reflected methods like `__rmul__` handle `number * obj`.
- `__len__`, `__getitem__`, `__contains__` and `__iter__` make a class act like a collection by **delegating** to one it holds.
:::
