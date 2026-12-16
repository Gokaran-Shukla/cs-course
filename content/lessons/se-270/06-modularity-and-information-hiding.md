---
title: "Modularity and information hiding"
minutes: 85
objectives:
  - "Decompose a program by information hiding: give each module a secret, a design decision likely to change"
  - "Judge a design by cohesion, coupling and depth, and spot information leakage and shallow modules"
  - "Change a module's internal representation without changing its users, and invert dependencies with interfaces"
  - "Organise Python code into modules and packages with a deliberate public interface, and find and break import cycles"
---

A company's booking system stores every date as a string like `"16/12/2026"`. Over five years,
forty files have learnt to pull the year out with `d[6:10]`, compare dates by rearranging the
pieces, and add a day by hand. Now the company opens an office in the United States, where
`"12/16/2026"` means the same day, and the database team wants ISO dates (`"2026-12-16"`). The
change touches forty files, and the team finds the last few only when customers complain. The
mistake was not choosing a bad date format; formats change. The mistake was letting forty files
*know* the format. This lesson is about the most important idea in software design: deciding
what each part of a program is allowed to know.

## Information hiding

In 1972 David Parnas published a short paper, *On the Criteria To Be Used in Decomposing Systems
into Modules*. He compared two designs for the same small program (it built an index of the
words in a list of titles). The first design had one module per *step* of the processing, the
way a flowchart would draw it: read the input, shift the words, sort, print. The second had one
module per **design decision likely to change**: how lines are stored, how the shifted versions
are represented, how sorting is done. Both worked. But almost any change to the first (say,
storing the lines in a different way) touched every module, because every step knew the format;
in the second, the same change touched exactly one.

Parnas called the principle **information hiding**: each module hides a **secret**, a design
decision that other modules do not need to know, behind an **interface**, the set of operations
and assumptions that other modules may rely on.

```text
            what other modules may rely on        what only this module knows
        +-------------------------------------+------------------------------------+
  Day   | Day.from_text(s), d.year, d.month,  | dates stored as "DD/MM/YYYY"       |
        | d + 3, d1 < d2, str(d)              | strings (or as integers, or ...)   |
        +-------------------------------------+------------------------------------+
```

A good secret is a decision that is **likely to change** or **complicated**: a data format, a
storage location, an algorithm, a hardware or service detail, the order in which things happen.
The interface should be **stable**: it describes *what* the module does in terms of the problem
(a day, a booking), not *how*.

This is the same idea as the **abstract data type**, formalised by Barbara Liskov and Stephen
Zilles in 1974: a type defined only by its operations and their contracts, with the
representation hidden. You already use many. A Python `dict` hides a hash table; you have never
needed to know how it resizes, and the CPython developers changed its layout completely in
version 3.6 without breaking your code.

:::example Change a representation behind an interface
**Problem.** Write a `Day` class whose users never see how it stores the date. Give it two
implementations, one storing the original `"DD/MM/YYYY"` text and one storing a single integer
(days since a fixed starting day), and show that the *same* tests pass for both.

**Plan.** The interface is: `from_text("16/12/2026")`, the attributes `year`, `month` and `day`
(read-only, through properties), adding a whole number of days with `+`, comparison with `<` and
`==`, and `str()` in the original format. Python's `datetime.date` can convert between a date and
its **ordinal** (day number counted from 1 January of year 1), so it does the calendar arithmetic
for the second version. Then write one test function that uses only the interface, and run it on
both classes.

**Solution.**

```python run
from datetime import date

class TextDay:
    """A calendar day. Secret: stored as the text 'DD/MM/YYYY'."""
    def __init__(self, text):
        self._text = text

    @classmethod
    def from_text(cls, text):
        date(int(text[6:10]), int(text[3:5]), int(text[0:2]))     # validate
        return cls(text)

    @property
    def year(self):  return int(self._text[6:10])
    @property
    def month(self): return int(self._text[3:5])
    @property
    def day(self):   return int(self._text[0:2])

    def _as_date(self):
        return date(self.year, self.month, self.day)

    def __add__(self, days):
        d = date.fromordinal(self._as_date().toordinal() + days)
        return TextDay(f"{d.day:02d}/{d.month:02d}/{d.year}")

    def __lt__(self, other): return self._as_date() < other._as_date()
    def __eq__(self, other): return self._as_date() == other._as_date()
    def __str__(self):       return self._text


class OrdinalDay:
    """A calendar day. Secret: stored as one integer, the date's ordinal."""
    def __init__(self, ordinal):
        self._n = ordinal

    @classmethod
    def from_text(cls, text):
        dd, mm, yyyy = (int(part) for part in text.split("/"))
        return cls(date(yyyy, mm, dd).toordinal())

    @property
    def year(self):  return date.fromordinal(self._n).year
    @property
    def month(self): return date.fromordinal(self._n).month
    @property
    def day(self):   return date.fromordinal(self._n).day

    def __add__(self, days): return OrdinalDay(self._n + days)
    def __lt__(self, other): return self._n < other._n
    def __eq__(self, other): return self._n == other._n
    def __str__(self):
        d = date.fromordinal(self._n)
        return f"{d.day:02d}/{d.month:02d}/{d.year}"


def check_day_interface(Day):
    """Tests that use only the interface, so they apply to any implementation."""
    d = Day.from_text("30/12/2026")
    assert (d.year, d.month, d.day) == (2026, 12, 30)
    assert str(d + 3) == "02/01/2027", str(d + 3)
    assert Day.from_text("28/02/2028") + 1 == Day.from_text("29/02/2028")     # leap year
    assert Day.from_text("01/01/2026") < d
    try:
        Day.from_text("31/02/2026")
    except ValueError:
        pass
    else:
        raise AssertionError("31 February must be rejected")
    return f"{Day.__name__}: all interface tests pass"

print(check_day_interface(TextDay))
print(check_day_interface(OrdinalDay))
```

**Check.** Both pass the same tests, so any user who touches only the interface can switch from
one to the other by changing a single name. The two make different trade-offs: `TextDay` is
cheap to create from text and to print, while `OrdinalDay` makes adding days and comparing nearly
free. That choice is exactly the kind of decision information hiding lets you change later. Note
also the leading underscores on `_text` and `_n`: Python's convention for "internal: not part
of the interface".
:::

## Deep modules and information leakage

John Ousterhout adds a way to *measure* a module. Picture it as a rectangle: the top edge is the
interface, which every user must learn (its cost), and the area is the functionality it provides
(its benefit).

```text
   deep module                         shallow module
   +------+   small interface          +--------------------------------+  big interface
   |      |                            |                                |
   |      |   lots of functionality    +--------------------------------+  little inside
   |      |   hidden inside
   |      |
   +------+
```

A **deep module** has a simple interface that hides a lot. Python's `open(path)` is deep: one
call hides buffering, encodings, newline translation, operating-system file handles and error
codes. A **shallow module** has an interface nearly as complicated as its implementation. A
class whose methods each wrap one line (`get_name`, `set_name`, `add_to_list`) costs its users
as much to learn as the code it hides, and so it adds complexity instead of removing it.
Ousterhout calls a design full of tiny shallow classes **classitis**.

The opposite of information hiding is **information leakage**: one design decision known in
several modules. Leakage is the root of change amplification (lesson 1). It is not always
obvious:

* **Shared formats.** A writer and a reader that both know the layout of a file leak the
  format between them. Put both in one module, and the format is a secret again.
* **Temporal decomposition.** Splitting code by *when* things happen ("read", "process",
  "write") rather than by *what knowledge* they need, Parnas's first design, spreads the
  knowledge of a format over every stage.
* **Pass-through methods and variables.** A method that only forwards its arguments to another,
  or a parameter passed down through five layers just so the bottom one can use it, couples all
  the layers to something only one cares about.
* **Exposed internals.** Returning a module's internal list lets callers depend on (and modify)
  its representation; return a copy, a tuple or an iterator instead.

A useful rule from Ousterhout: make modules **somewhat general-purpose**. Design the interface
for the current need, but in terms general enough that it would serve related needs too:
`text.insert(position, string)` rather than `text.handle_backspace_key()`. General interfaces
tend to be simpler and deeper, because they do not mirror every special case of today's user
interface.

## Cohesion and coupling

Two older measures, from Larry Constantine and Edward Yourdon's *Structured Design* (1979),
describe the same forces from another angle.

**Cohesion** is how strongly the parts *inside* a module belong together. **Coupling** is how
strongly *different* modules depend on each other. The goal is **high cohesion and low
coupling**: each module about one thing, and modules connected by few, simple, explicit
interfaces.

| Coupling, from loosest to tightest | Example |
|---|---|
| **data**: pass the values needed | `vat(amount, rate)` |
| **stamp**: pass a whole structure when part is used | `vat(order)` that only reads `order.amount` |
| **control**: pass a flag that steers the other's logic | `report(data, as_html=True)` |
| **common** (global): share global mutable state | both modules read and write `config.CURRENT_USER` |
| **content**: reach into another's internals | `account._balance -= 10` from outside `Account` |

| Cohesion, from strongest to weakest | Example |
|---|---|
| **functional**: everything serves one task | `dates.py`: parsing, arithmetic and formatting of dates |
| **sequential**: one part's output is the next one's input | a parse-then-validate module |
| **temporal**: things that happen at the same time | `startup.py` that opens the log, loads config and warms a cache |
| **logical**: things of a similar *kind* | `utils.py` holding every "helper" anyone wrote |
| **coincidental**: no relation at all | `misc.py` |

You can measure coupling between modules from their imports. Robert C. Martin's **instability**
metric for a module is

$$ I = \frac{C_e}{C_a + C_e} $$

where $C_e$ (efferent coupling, fan-out) counts the modules it depends on, and $C_a$ (afferent
coupling, fan-in) counts the modules that depend on it. $I = 0$ means *stable*: many depend on it
and it depends on nothing, so changing it is risky and should be rare. $I = 1$ means *unstable*:
nothing depends on it, so it is free to change. A healthy design has dependencies pointing
**towards stability**: volatile code (user interface, reports) depends on stable code (the core
data types), never the other way round.

```python run
import networkx as nx

# module -> the modules it imports
deps = {
    "app":       ["reports", "bookings", "config"],
    "reports":   ["bookings", "dates", "money"],
    "bookings":  ["dates", "money", "storage"],
    "storage":   ["config", "bookings"],          # suspicious: storage imports bookings
    "dates":     [],
    "money":     [],
    "config":    [],
}

graph = nx.DiGraph([(a, b) for a, targets in deps.items() for b in targets])
graph.add_nodes_from(deps)
print(f"{'module':10} {'Ca':>3} {'Ce':>3} {'I':>5}")
for m in sorted(graph, key=lambda m: graph.out_degree(m)):
    ca, ce = graph.in_degree(m), graph.out_degree(m)
    print(f"{m:10} {ca:3d} {ce:3d} {ce / (ca + ce) if ca + ce else 0:5.2f}")

try:
    print("import cycle:", nx.find_cycle(graph))
except nx.NetworkXNoCycle:
    print("no import cycles")
```

The core types `dates` and `money` are fully stable and `app` is fully unstable, as they should
be. But there is a **cycle**: `bookings` imports `storage`, and `storage` imports `bookings`.
Modules in a cycle cannot be understood, tested or reused separately; in effect they are one big
module.

:::example Break an import cycle
**Problem.** `storage` imports `bookings` only to call `Booking.from_row(row)` when loading;
`bookings` imports `storage` to save. Break the cycle so that the dependencies point one way.

**Plan.** Ask which module is more stable, and make the other depend on it. Booking rules are the
core of the business; storage is a detail that may change (files today, a database tomorrow). So
`bookings` should not depend on `storage`. Two standard moves achieve this:

1. **Move the shared knowledge**: the conversion from a row to a `Booking` belongs with the
   format, so `storage` keeps it and `bookings` no longer needs storage to create objects.
2. **Invert the dependency**: instead of `bookings` importing the concrete `storage` module to
   save, it accepts any object with a `save(booking)` method, passed in by `app`. The interface
   belongs to `bookings`; `storage` implements it.

**Solution.** After the change, the graph is acyclic:

```python run
import networkx as nx

after = {
    "app":       ["reports", "bookings", "storage", "config"],   # app wires the parts together
    "reports":   ["bookings", "dates", "money"],
    "bookings":  ["dates", "money"],                             # no longer imports storage
    "storage":   ["config", "bookings"],                         # implements bookings' interface
    "dates": [], "money": [], "config": [],
}
g = nx.DiGraph([(a, b) for a, ts in after.items() for b in ts])
print("acyclic:", nx.is_directed_acyclic_graph(g))
print("a valid build order:", list(reversed(list(nx.topological_sort(g)))))
```

**Check.** No cycle remains, so there is an order in which every module can be built and tested
using only modules before it (the printed order is one; it starts with the modules that import
nothing). `bookings` can now be
tested with a fake store (lesson 2) and no files at all. The next section shows what "accepts any
object with a `save` method" looks like in code.
:::

## Depending on abstractions

The second move in that example is the **dependency inversion principle**, one of Robert
Martin's design principles: *high-level policy should not depend on low-level detail; both should
depend on an abstraction*, and the abstraction belongs to the high-level side. In Python the
abstraction is usually a `Protocol` (prog-210, lesson 7): a description of the methods needed,
which any class can satisfy without inheriting from it.

```python run
from typing import Protocol
from dataclasses import dataclass

@dataclass(frozen=True)
class Booking:
    guest: str
    nights: int

class BookingStore(Protocol):
    """What the booking rules need from storage. Owned by the bookings module."""
    def save(self, booking: Booking) -> None: ...
    def count_for(self, guest: str) -> int: ...

MAX_BOOKINGS_PER_GUEST = 2

def make_booking(guest: str, nights: int, store: BookingStore) -> Booking:
    """Business rule: a guest may hold at most two bookings."""
    if store.count_for(guest) >= MAX_BOOKINGS_PER_GUEST:
        raise ValueError(f"{guest} already has {MAX_BOOKINGS_PER_GUEST} bookings")
    booking = Booking(guest, nights)
    store.save(booking)
    return booking

class MemoryStore:                       # a fake for tests; a database store would be another
    def __init__(self):
        self.saved = []
    def save(self, booking):
        self.saved.append(booking)
    def count_for(self, guest):
        return sum(b.guest == guest for b in self.saved)

store = MemoryStore()
make_booking("Reem", 3, store)
make_booking("Reem", 1, store)
try:
    make_booking("Reem", 2, store)
except ValueError as e:
    print("refused:", e)
print("saved:", store.saved)
```

`make_booking` knows nothing about files, SQL or networks, so the rule can be tested in
microseconds and the storage can change without touching it. This arrangement, with the core
logic in the middle and adapters for each outside technology around it, is called
**hexagonal architecture** or **ports and adapters** (Alistair Cockburn); se-370 returns to it.

:::tip Do not invert everything
Every interface is a cost: one more thing to name, read and keep in step. Invert a dependency
when the detail is likely to change, when you need a test double for it, or when it creates a
cycle. A module that calls `math.sqrt` does not need a `SquareRootProvider` protocol.
:::

## Modules and packages in Python

In Python, a **module** is a `.py` file and a **package** is a folder of modules containing an
`__init__.py` file. Python gives you three tools to draw the line between interface and secret:

* **A leading underscore** (`_parse_row`, `_cache`) marks a name as internal. Nothing enforces
  it, but every Python programmer reads it as "do not use from outside".
* **`__all__`**, a list of strings in a module, declares its public names. `from module import *`
  imports only those, and documentation tools and editors treat them as the interface.
* **The package's `__init__.py`** can import the public pieces from inner modules, so users write
  `from bookings import make_booking` without knowing which file it lives in. You can then move
  code between the inner files freely: that layout is the package's secret.

This block builds a small package in a temporary folder and imports it:

```python run
import os, sys, tempfile, textwrap

root = tempfile.mkdtemp()
pkg = os.path.join(root, "money")
os.makedirs(pkg)
files = {
    "__init__.py": """
        from .amounts import Money
        __all__ = ["Money"]
    """,
    "amounts.py": """
        from ._parsing import _to_cents

        class Money:
            def __init__(self, text):
                self._cents = _to_cents(text)
            def __add__(self, other):
                result = Money("0")
                result._cents = self._cents + other._cents
                return result
            def __str__(self):
                return f"{self._cents // 100}.{self._cents % 100:02d}"
    """,
    "_parsing.py": """
        def _to_cents(text):
            whole, _, frac = text.strip().partition(".")
            return int(whole) * 100 + int((frac + "00")[:2])
    """,
}
for name, body in files.items():
    with open(os.path.join(pkg, name), "w") as f:
        f.write(textwrap.dedent(body))

sys.path.insert(0, root)
from money import Money
import money

print(Money("12.30") + Money("0.75"))
print("public interface:", money.__all__)
print("the package's files are its secret:", sorted(f for f in os.listdir(pkg) if f.endswith(".py")))
```

The user sees one name, `Money`. That amounts are stored in whole cents, that parsing lives in a
private module, and how the files are arranged, are all secrets that can change in the next
version.

For a real project, the usual layout puts the package under `src/`, with the tests beside it and
the project's metadata in `pyproject.toml`, the standard configuration file read by `pip` and
other tools:

```text
booking-system/
    pyproject.toml          name, version, dependencies, tool settings
    README.md
    src/
        bookings/
            __init__.py     the public interface: imports and __all__
            rules.py
            _storage.py
    tests/
        test_rules.py
```

```text
# pyproject.toml (minimal)
[project]
name = "bookings"
version = "0.1.0"
requires-python = ">=3.10"

[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"
```

With this in place, `python -m pip install -e .` installs the package in **editable** mode into
the virtual environment (se-170), so tests import it exactly as users will, and changes to the
source take effect at once. The `src/` folder stops tests from accidentally importing the code
from the current directory instead of the installed package.

**Circular imports** are the Python symptom of an import cycle: `a` imports `b` while `b` is
still importing `a`, so one of them sees a half-initialised module and fails with an
`ImportError` mentioning "partially initialized module", or an `AttributeError`. Moving an import
inside a function hides the symptom; the cure is the one in the worked example: move the shared
piece to its own module, or invert the dependency.

:::warning Common mistakes
1. **Decomposing by steps instead of by secrets.** Modules called `read`, `process` and `write`
   that all know the same file format. Ask "what decision does this module hide?"; if the answer
   is "nothing", reconsider the split.
2. **Shallow modules and classitis.** Many tiny classes with one-line methods make the reader
   learn many interfaces for little benefit. Prefer fewer, deeper modules.
3. **Leaking the representation.** Returning internal lists, exposing attributes that other code
   then modifies, or documenting "the result is a dict with keys...": every such leak becomes part
   of the interface that you can no longer change.
4. **The `utils.py` dumping ground.** A module with logical or coincidental cohesion grows forever
   and is imported by everything, tying the whole program together. Put each helper with the
   concept it serves.
5. **Import cycles patched with local imports.** The cycle is still there; fix the dependency
   direction.
6. **Global mutable state** (common coupling). Any module can change it, so every module that
   reads it depends on every module that writes it. Pass values in, or keep the state inside one
   object with an interface.
7. **Inverting every dependency.** Interfaces cost something too. Add one where change, testing
   or a cycle demands it.
:::

:::quiz Quick check
- q: "According to Parnas, what should a module hide?"
  options: ["Its function names", "A design decision that is likely to change", "Its test suite", "Every variable, by making them all private"]
  answer: B
  solution: |
    1. Parnas's criterion is to give each module a **secret**: a design decision, such as a data format or algorithm, that other modules need not know and that is likely to change: **B**.
    2. Function names (A) form the interface, which must be visible. Tests (C) are not what the principle is about. D confuses the mechanism (privacy) with the goal; hiding everything that is not a design decision achieves nothing.
- q: "Module `ui` imports `orders`, `orders` imports `money` and `money` imports nothing. Which has instability $I = 0$?"
  options: ["`ui`", "`orders`", "`money`", "None of them"]
  answer: C
  solution: |
    1. $I = C_e / (C_a + C_e)$. For `money`: $C_e = 0$ (it imports nothing) and $C_a = 1$, so $I = 0$: **C**.
    2. `ui`: $C_e = 1$, $C_a = 0$, so $I = 1$. `orders`: $C_e = 1$, $C_a = 1$, so $I = 0.5$.
    3. Dependencies point towards the stable module, as they should.
- q: "`print_report(data, as_html)` uses the boolean to choose between two completely different outputs. Which kind of coupling does this create between caller and function?"
  options: ["Data coupling", "Control coupling", "Content coupling", "Temporal cohesion"]
  answer: B
  solution: |
    1. Passing a flag that steers the callee's internal logic is **control coupling**: **B**. The caller must know how the function is organised inside.
    2. Data coupling (A) passes only values needed for a computation. Content coupling (C) reaches into another module's internals. D is a kind of cohesion, not coupling.
    3. The usual cure is two functions, `html_report` and `text_report` (lesson 5's "remove flag argument").
- q: "Which of these are signs of information leakage? Select all that apply."
  options: ["A reader module and a writer module both know the byte layout of the same file", "A class returns its internal list so callers can append to it", "A module exposes one function, `load(path)`, that hides the file format", "A parameter is passed through four layers so the fifth can use it"]
  type: multi
  answer: [A, B, D]
  solution: |
    1. A: the file format is known in two places; changing it means changing both.
    2. B: callers now depend on (and can corrupt) the representation.
    3. D: a pass-through variable couples every layer to a detail only one needs.
    4. C is the opposite: a deep module hiding the format behind a simple interface.
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Hide the representation of money
Write a class `Money` that stores an amount as a whole number of cents in a private attribute
`_cents`. It has a class method `from_text("12.34")` (two decimal places; also accept `"7"` and
`"0.5"`, meaning 7.00 and 0.50), a read-only property `cents`, `__add__` returning a new `Money`,
`__eq__`, and `__str__` giving `"12.34"`.

```python starter
class Money:
    # your code here
    pass
```

```python tests
a = Money.from_text("12.34")
b = Money.from_text("0.5")
assert a.cents == 1234 and b.cents == 50
assert str(a + b) == "12.84"
assert str(Money.from_text("7")) == "7.00"
assert Money.from_text("0.10") + Money.from_text("0.20") == Money.from_text("0.30"), "no float rounding errors"
try:
    a.cents = 5
except AttributeError:
    pass
else:
    raise AssertionError("cents should be read-only")
```

:::solution
```python
class Money:
    def __init__(self, cents):
        self._cents = cents

    @classmethod
    def from_text(cls, text):
        whole, _, frac = text.strip().partition(".")
        return cls(int(whole) * 100 + int((frac + "00")[:2]))

    @property
    def cents(self):
        return self._cents

    def __add__(self, other):
        return Money(self._cents + other._cents)

    def __eq__(self, other):
        return isinstance(other, Money) and self._cents == other._cents

    def __str__(self):
        return f"{self._cents // 100}.{self._cents % 100:02d}"
```
Users work with `from_text`, `+`, `==` and `str`; whole cents are the secret. Integers make
`0.10 + 0.20` exactly `0.30`, which floats cannot. A property without a setter is read-only,
so outside code cannot put the object into an inconsistent state. (This simple version handles
non-negative amounts; negative ones would need care with `//` and `%`.)
:::
:::

:::exercise [easy] A module's public names
Write `public_names(namespace)`, where `namespace` is a module's dictionary of names. If it
contains `"__all__"`, return that list sorted. Otherwise return the sorted list of names that
do not start with an underscore.

```python starter
def public_names(namespace):
    # your code here
    pass
```

```python tests
ns = {"load": 1, "save": 2, "_cache": 3, "__name__": "store"}
assert public_names(ns) == ["load", "save"]
ns["__all__"] = ["save"]
assert public_names(ns) == ["save"], "__all__ wins when present"
import math
assert "sqrt" in public_names(vars(math)) and "__doc__" not in public_names(vars(math))
```

:::solution
```python
def public_names(namespace):
    if "__all__" in namespace:
        return sorted(namespace["__all__"])
    return sorted(name for name in namespace if not name.startswith("_"))
```
This is the rule Python itself uses for `from module import *`: `__all__` if the module defines
it, otherwise every name without a leading underscore. Defining `__all__` makes the interface an
explicit, deliberate list rather than an accident of naming.
:::
:::

:::exercise [medium] Two implementations, one interface
`check_queue(cls)` tests a first-in, first-out queue using only its interface: `push(x)`,
`pop()` (raising `IndexError` when empty) and `len()`. `ListQueue` passes. Write
`TwoStackQueue`, which keeps two Python lists used only as stacks (`append` and `pop()` from the
end), so that every operation is fast on average: push onto an "in" stack; to pop, if the "out"
stack is empty, move everything from "in" to "out" (which reverses it), then pop from "out".

```python starter
class ListQueue:
    def __init__(self):
        self._items = []
    def push(self, x):
        self._items.append(x)
    def pop(self):
        if not self._items:
            raise IndexError("pop from empty queue")
        return self._items.pop(0)
    def __len__(self):
        return len(self._items)

class TwoStackQueue:
    # your code here
    pass
```

```python tests
def check_queue(cls):
    q = cls()
    assert len(q) == 0
    for x in [1, 2, 3]:
        q.push(x)
    assert q.pop() == 1 and len(q) == 2
    q.push(4)
    assert [q.pop(), q.pop(), q.pop()] == [2, 3, 4]
    try:
        q.pop()
    except IndexError:
        pass
    else:
        raise AssertionError("empty pop should raise IndexError")
    import random
    rng, model, q = random.Random(1), [], cls()
    for _ in range(2000):
        if model and rng.random() < 0.45:
            assert q.pop() == model.pop(0)
        else:
            v = rng.randint(0, 99)
            q.push(v)
            model.append(v)
        assert len(q) == len(model)

check_queue(ListQueue)
check_queue(TwoStackQueue)
```

:::hint
Keep `self._in = []` and `self._out = []`. In `pop`, refill only when `_out` is empty:
`while self._in: self._out.append(self._in.pop())`. The length is the sum of both lengths.
:::

:::solution
```python
class ListQueue:
    def __init__(self):
        self._items = []
    def push(self, x):
        self._items.append(x)
    def pop(self):
        if not self._items:
            raise IndexError("pop from empty queue")
        return self._items.pop(0)
    def __len__(self):
        return len(self._items)

class TwoStackQueue:
    def __init__(self):
        self._in = []
        self._out = []

    def push(self, x):
        self._in.append(x)

    def pop(self):
        if not self._out:
            while self._in:
                self._out.append(self._in.pop())
        if not self._out:
            raise IndexError("pop from empty queue")
        return self._out.pop()

    def __len__(self):
        return len(self._in) + len(self._out)
```
`ListQueue.pop(0)` shifts every remaining item, so it takes time proportional to the queue's
length; each item in `TwoStackQueue` is moved at most once, so pops are constant time on average
(amortised). Because both hide their representation behind the same interface, the same test
function, which includes a model-based random test from lesson 3, checks them both, and a program
can switch between them by changing one name.
:::
:::

:::exercise [medium] Instability metrics
Write `instability(deps)`, where `deps` maps each module name to the list of modules it imports
(every imported module also appears as a key). Return a dictionary mapping each module to
$I = C_e / (C_a + C_e)$, rounded to 2 decimal places, with $I = 0$ for a module with no
dependencies in either direction.

```python starter
def instability(deps):
    # your code here
    pass
```

```python tests
deps = {"ui": ["orders", "money"], "orders": ["money"], "money": [], "tools": []}
assert instability(deps) == {"ui": 1.0, "orders": 0.5, "money": 0.0, "tools": 0.0}
deps2 = {"a": ["b", "c"], "b": ["c"], "c": ["a"]}
assert instability(deps2) == {"a": 0.67, "b": 0.5, "c": 0.33}
```

:::solution
```python
def instability(deps):
    fan_in = {m: 0 for m in deps}
    for module, targets in deps.items():
        for t in set(targets):
            fan_in[t] += 1
    result = {}
    for module, targets in deps.items():
        ce, ca = len(set(targets)), fan_in[module]
        result[module] = round(ce / (ca + ce), 2) if ca + ce else 0.0
    return result
```
Fan-out ($C_e$) is just the length of a module's own import list; fan-in ($C_a$) needs one pass
over everyone else's lists. Using `set` stops a module that imports the same thing twice from being
counted twice. In `deps2`, `a` depends on two modules and one depends on it: $2/3$. Tools such as
pydeps and import-linter compute graphs like this from real code.
:::
:::

:::exercise [hard] Find an import cycle
Write `find_cycle(deps)` that returns a list of module names forming a cycle, in import order and
starting and ending with the same module (for example `["bookings", "storage", "bookings"]`), or
`None` if the dependency graph has no cycle. Use depth-first search, without networkx.

```python starter
def find_cycle(deps):
    # your code here
    pass
```

```python tests
def valid(cycle, deps):
    return (cycle[0] == cycle[-1] and len(cycle) >= 2
            and all(b in deps[a] for a, b in zip(cycle, cycle[1:])))

deps = {"app": ["bookings"], "bookings": ["storage", "dates"], "storage": ["bookings"], "dates": []}
c = find_cycle(deps)
assert c is not None and valid(c, deps), c
assert set(c) == {"bookings", "storage"}
assert find_cycle({"a": ["b"], "b": ["c"], "c": []}) is None
assert find_cycle({"a": ["a"]}) == ["a", "a"], "a module importing itself is a cycle"
big = {f"m{i}": [f"m{i + 1}"] for i in range(50)}
big["m50"] = ["m10"]
c = find_cycle(big)
assert valid(c, big) and len(c) == 42, len(c)
assert find_cycle({"x": ["y", "z"], "y": ["z"], "z": []}) is None, "two paths to z are not a cycle"
```

:::hint
Colour the modules: white (not visited), grey (on the current search path) and black (finished).
Keep the current path as a list. When the search from a module meets a **grey** neighbour, the
cycle is the part of the path from that neighbour to the end, plus the neighbour again. Meeting a
black neighbour is not a cycle (that is the "two paths to z" case).
:::

:::solution
```python
def find_cycle(deps):
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {m: WHITE for m in deps}
    path = []

    def visit(module):
        colour[module] = GREY
        path.append(module)
        for nxt in deps[module]:
            if colour[nxt] == GREY:
                start = path.index(nxt)
                return path[start:] + [nxt]
            if colour[nxt] == WHITE:
                found = visit(nxt)
                if found:
                    return found
        path.pop()
        colour[module] = BLACK
        return None

    for module in deps:
        if colour[module] == WHITE:
            found = visit(module)
            if found:
                return found
    return None
```
A grey module is an ancestor on the current path, so an edge back to it closes a loop; a black
module was fully explored earlier and cannot lead back to the current path (if it could, we would
have found that cycle then). This three-colour depth-first search runs in time proportional to the
number of modules plus imports. It is what `networkx.find_cycle` and Python's own import machinery
effectively face when they meet a circular import.
:::
:::

:::exercise [hard] Design a deep settings module
Write a class `Settings` with a deep interface: `Settings.from_text(text, env)` and one method,
`get(name, default=None)`. The secrets it hides: `text` has lines `name = value`, with blank lines
and lines starting with `#` ignored; `env` is a dictionary of environment variables, and an entry
`APP_NAME` (the prefix `APP_` plus the name in capitals) overrides `name` from the text; values are
converted automatically: `"true"`/`"false"` (any case) to `bool`, whole numbers to `int`, anything
else stays a `str` (with surrounding spaces removed). A missing name returns `default`.

```python starter
class Settings:
    # your code here
    pass
```

```python tests
text = """
# server settings
host = example.org
port = 8080
debug = False
"""
s = Settings.from_text(text, env={"APP_PORT": "9090", "HOME": "/home/reem"})
assert s.get("host") == "example.org"
assert s.get("port") == 9090, "the environment overrides the file, and values become ints"
assert s.get("debug") is False
assert s.get("timeout", 30) == 30
assert s.get("missing") is None
s2 = Settings.from_text("name = Ghaith\nretries=3", env={"APP_DEBUG": "TRUE"})
assert s2.get("name") == "Ghaith" and s2.get("retries") == 3
assert s2.get("debug") is True, "a setting can come only from the environment"
assert [m for m in dir(Settings) if not m.startswith("_")] == ["from_text", "get"], "keep the interface small"
```

:::hint
Do all the work once, in `from_text`: parse the lines into a dictionary of raw strings, then
apply every `APP_` entry of `env` (lower-casing what follows the prefix), then convert each value
with a private helper `_convert`. `get` is then a dictionary lookup. Name every helper with a
leading underscore so the public interface stays two names.
:::

:::solution
```python
class Settings:
    _PREFIX = "APP_"

    def __init__(self, values):
        self._values = values

    @classmethod
    def from_text(cls, text, env):
        raw = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name, _, value = line.partition("=")
            raw[name.strip()] = value.strip()
        for key, value in env.items():
            if key.startswith(cls._PREFIX):
                raw[key[len(cls._PREFIX):].lower()] = value.strip()
        return cls({name: cls._convert(value) for name, value in raw.items()})

    @staticmethod
    def _convert(value):
        if value.lower() in ("true", "false"):
            return value.lower() == "true"
        try:
            return int(value)
        except ValueError:
            return value

    def get(self, name, default=None):
        return self._values.get(name, default)
```
Callers learn two names and get parsing, comments, environment overrides and type conversion for
free: a deep module. Every one of those details can change (a new file format, a new prefix, float
support) without touching a single caller. Compare a shallow design with `parse_line`,
`strip_comment`, `apply_env`, `to_bool` and `to_int` all public: the same code, but every caller
would have to know the order in which to call them, leaking the secret everywhere.
:::
:::

:::summary
- **Information hiding** (Parnas, 1972): decompose a system so that each module hides a **secret**, a design decision likely to change, behind a stable **interface**. Decomposing by processing steps instead leaks the same knowledge into every step.
- A **deep module** hides much behind a small interface; shallow modules and classitis add complexity. **Information leakage** (shared formats, exposed internals, pass-through values) causes change amplification.
- Aim for **high cohesion** inside modules and **low coupling** between them (prefer data coupling; avoid control, global and content coupling). **Instability** $I = C_e/(C_a + C_e)$ helps check that dependencies point towards stable modules.
- Import **cycles** fuse modules together; break them by moving shared knowledge or by **dependency inversion**: the high-level module owns an interface (a `Protocol`) and the detail implements it.
- In Python, mark internals with a leading underscore, declare the interface with `__all__`, re-export it from `__init__.py`, and use a `src/` layout with `pyproject.toml`.
- When a representation is hidden, it can change without changing its users: the same interface tests pass on every implementation.
:::
