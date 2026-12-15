---
title: "Classes, instances and methods"
minutes: 55
objectives:
  - "Define a class, create instances of it and give them attributes in `__init__`"
  - "Explain what `self` is by rewriting a method call as a function call"
  - "Tell instance attributes from class attributes and avoid the shared mutable class attribute bug"
  - "Write methods that protect an object's invariants, refusing bad input with `raise`"
  - "Use the underscore convention to mark attributes as internal"
---

Here is a class with one method. Run it and read the error carefully:

```python run expect-error
class Greeter:
    def greet(name):
        return "Hello, " + name

g = Greeter()
print(g.greet("Ada"))
```

```text
TypeError: Greeter.greet() takes 1 positional argument but 2 were given
```

Two arguments? The call `g.greet("Ada")` clearly passes **one**. The missing argument
is the key to how classes work in Python, and once you see where it comes from, the
mysterious word `self` stops being mysterious. This lesson takes the class you met in
the previous lesson apart, piece by piece, so that you can write your own with
confidence.

## Classes and instances

A **class** is a blueprint for a kind of object. You create one with a `class`
statement. By convention, class names use **CapWords** (`BankAccount`, `Point`), while
functions and variables use `lower_case_with_underscores`.

```python run
class Point:
    pass            # an empty class body: no attributes or methods yet

p = Point()         # call the class to make an instance
q = Point()
print(p)
print(type(p), isinstance(p, Point))
print(p is q)
```

Calling a class, `Point()`, creates a new object of that type, called an **instance** of
the class. Each call makes a brand-new, separate instance, so `p is q` is `False`. The
odd text `<__main__.Point object at 0x...>` is Python's default way of showing an
instance: the class name and a memory address. (Lesson 3 shows how to replace it with
something readable.) `isinstance(obj, Class)` asks whether an object is an instance of a
class, and is the usual way to check types.

An instance can hold **attributes**: named values attached to the object, reached with a
dot. You can even add them from outside:

```python run
class Point:
    pass

p = Point()
p.x = 3
p.y = 4
print(p.x, p.y, (p.x ** 2 + p.y ** 2) ** 0.5)
print(vars(p))      # an instance keeps its attributes in a dictionary
```

`vars(p)` reveals that an instance stores its attributes in a dictionary called
`p.__dict__`. So an object is, at heart, a record like the ones from the last lesson,
with a type attached. Adding attributes from outside like this works, but it is a bad
habit: nothing guarantees that every `Point` has an `x` and a `y`. The fix is `__init__`.

## `__init__`: setting up a new object

When you call `Point(3, 4)`, Python does two things:

1. it creates a new, empty instance of `Point`;
2. it calls the class's `__init__` method, passing the new instance as the first
   argument and your arguments after it, so `__init__` can fill in the attributes.

```python run
class Point:
    def __init__(self, x, y):
        print("  __init__ called with", x, y)
        self.x = x
        self.y = y

p = Point(3, 4)
q = Point(-1, 0)
print(p.x, p.y, "|", q.x, q.y)
```

`__init__` is called the **initialiser** (many people say *constructor*). The names with
two underscores on each side, like `__init__`, are **special methods** (or *dunder*
methods, for "double underscore"); Python calls them for you at particular moments.
`__init__` must not return a value; its job is only to set up `self`.

Every attribute an object should have ought to be created in `__init__`, even if it
starts empty (`self.history = []`) or unknown (`self.owner = None`). Then anyone reading
the class can see the object's complete state in one place, and every method can rely on
the attributes existing.

`__init__` is also the place to **check the arguments**, so that no object ever starts
life in an invalid state.

:::note Refusing bad input with `raise`
To stop a function because its input makes no sense, you **raise an exception**:
`raise ValueError("amount must be positive")` stops the function immediately and reports
the message as an error, exactly like the errors Python raises itself. If nobody handles
it, the program stops with that message. `ValueError` is the standard choice for "right
type, wrong value" and `TypeError` for "wrong type". The module *Strings, files and errors*
covers raising and catching exceptions in depth; here you only need to raise them.
:::

```python run expect-error
class Circle:
    def __init__(self, radius):
        if radius < 0:
            raise ValueError(f"radius must not be negative, got {radius}")
        self.radius = radius

c = Circle(2)
print("made a circle of radius", c.radius)
bad = Circle(-1)        # refused: raises ValueError
print("this line never runs")
```

## Methods and `self`

A **method** is a function defined inside a class. Here is the whole secret of `self`:

> `obj.method(a, b)` is the same as `Class.method(obj, a, b)`.

When you call a method through an instance, Python looks up the function in the
instance's class and calls it with **the instance itself as the first argument**. That
first parameter is, by universal convention, named `self`. It is not a keyword; it is an
ordinary parameter that receives the object.

```python run
class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def distance_to_origin(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5

    def move(self, dx, dy):
        self.x += dx
        self.y += dy

p = Point(3, 4)
print(p.distance_to_origin())          # the usual way
print(Point.distance_to_origin(p))     # exactly the same call, written out
p.move(1, -1)
print(p.x, p.y)
```

Now the opening error makes sense. `g.greet("Ada")` became `Greeter.greet(g, "Ada")`:
two arguments, but `greet` was defined with one parameter. The fix is to add `self`:
`def greet(self, name):`.

```text
  p.move(1, -1)                      becomes      Point.move(p, 1, -1)

  Frames                                         Objects
 +----------------------+
 | global               |                  +----------------------+
 |   p     *------------+----------------->| Point instance       |
 +----------------------+             +--->|   x: 3  ->  4        |
 | move                 |             |    |   y: 4  ->  3        |
 |   self  *------------+-------------+    +----------------------+
 |   dx    1            |
 |   dy    -1           |
 +----------------------+
```

The diagram, in the style of the lesson *Mutability, references and aliasing*, shows
why methods can change an object: `self` is just another name for the same instance that
`p` refers to, so `self.x += dx` mutates the object `p` sees.

Inside a method, you must write `self.` to reach the object's attributes **and** its other
methods. A bare `x` would be a local variable of the method, not the object's `x`.

:::example A rectangle with useful methods
**Problem.** Write a class `Rectangle` with a width and a height, methods `area()` and
`perimeter()`, a method `scale(k)` that enlarges the rectangle in place, and a method
`is_square()`.

**Plan.** `__init__` stores and checks the two sizes. The other methods read them through
`self`. `scale` *changes* the object, so it returns nothing (like `list.sort`); the others
*report* on it, so they return a value (like `len`).

**Solution.**

1. Store `width` and `height` in `__init__`, refusing sizes that are not positive.
2. `area` and `perimeter` are one-line formulas.
3. `scale` multiplies both sizes by `k`.
4. `is_square` compares the sizes, and is a method that calls no other method.

```python run
class Rectangle:
    def __init__(self, width, height):
        if width <= 0 or height <= 0:
            raise ValueError("sides must be positive")
        self.width = width
        self.height = height

    def area(self):
        return self.width * self.height

    def perimeter(self):
        return 2 * (self.width + self.height)

    def scale(self, k):
        self.width *= k
        self.height *= k

    def is_square(self):
        return self.width == self.height

r = Rectangle(3, 2)
print(r.area(), r.perimeter(), r.is_square())
r.scale(2)
print(r.width, r.height, r.area())
print(Rectangle(5, 5).is_square())
```

**Check.** A 3 by 2 rectangle has area 6 and perimeter 10. Scaling by 2 gives 6 by 4, with
area 24: four times as much, as it should be when both sides double.
:::

### Methods that call methods, and methods that return new objects

A method can call another method of the same object with `self.other(...)`, and it can
build and return a **new** instance instead of changing `self`. Compare `list.sort`
(changes the list) with `sorted` (returns a new list): classes face the same choice.

```python run
class Rectangle:
    def __init__(self, width, height):
        self.width = width
        self.height = height

    def area(self):
        return self.width * self.height

    def scaled(self, k):
        """Return a NEW rectangle k times the size; self is unchanged."""
        return Rectangle(self.width * k, self.height * k)

    def describe(self):
        return f"{self.width} x {self.height}, area {self.area()}"   # calls another method

small = Rectangle(3, 2)
big = small.scaled(10)
print(small.describe())
print(big.describe())
```

Name the two kinds so users can tell them apart: a verb (`scale`, `sort`) for a method
that changes the object and returns `None`; a past participle or noun (`scaled`,
`sorted`, `copy`) for one that returns a new object.

## Instance attributes and class attributes

Attributes set through `self` in `__init__` are **instance attributes**: each instance
has its own. A variable assigned directly in the class body is a **class attribute**:
it belongs to the class and is **shared** by all instances.

```python run
class Account:
    interest_rate = 0.02        # class attribute: one value, shared
    count = 0                   # how many accounts have been opened

    def __init__(self, owner):
        self.owner = owner      # instance attributes: one per account
        self.balance = 0
        Account.count += 1      # update the shared counter on the class

a = Account("Ada")
b = Account("Alan")
print(a.interest_rate, b.interest_rate, Account.interest_rate)
print("accounts opened:", Account.count)
```

When you read `a.interest_rate`, Python **looks up** the name in this order:

1. the instance's own attributes (`vars(a)`), and if it isn't there,
2. the class's attributes.

That rule explains a subtle effect. **Assigning** through an instance always creates or
changes an *instance* attribute; it never changes the class attribute. The instance's
new attribute then **shadows** (hides) the class one for that instance only:

```python run
class Account:
    interest_rate = 0.02
    def __init__(self, owner):
        self.owner = owner

a = Account("Ada")
b = Account("Alan")
a.interest_rate = 0.05          # creates an instance attribute on a only
print(a.interest_rate, b.interest_rate)
print(vars(a), vars(b))
Account.interest_rate = 0.03    # changing the class affects everyone without their own
print(a.interest_rate, b.interest_rate)
```

That is also why the counter above writes `Account.count += 1` rather than
`self.count += 1`: the second would read the shared value, add 1, and store the result
as a new **instance** attribute, leaving the class's count at 0 forever.

Use class attributes for constants and settings that really are the same for every
instance (`LOW = 5`, `interest_rate`), and for the occasional shared counter. Never use
them for data that should belong to each object.

:::example The shared list bug
**Problem.** Each student should have their own list of marks, but this class mixes
everybody's marks together. Explain why and fix it.

```python run
class Student:
    marks = []                     # intended: each student's marks

    def __init__(self, name):
        self.name = name

    def add_mark(self, m):
        self.marks.append(m)

ana = Student("Ana")
bo = Student("Bo")
ana.add_mark(90)
bo.add_mark(40)
print(ana.name, ana.marks)
print(bo.name, bo.marks)
print(ana.marks is bo.marks)
```

**Plan.** Apply the lookup rule and draw the objects.

**Solution.**

1. `marks = []` in the class body runs **once**, when the class is created, making one
   list stored on the class.
2. `self.marks.append(m)` *reads* `self.marks`. Neither instance has its own `marks`, so
   the lookup finds the class's list. `append` then **mutates** that single shared list.
   (No assignment happens, so no instance attribute is created to shadow it.)
3. So both students append to the same list, and `ana.marks is bo.marks` is `True`.
4. Fix: create the list in `__init__`, which runs once **per instance**.

```python run
class Student:
    def __init__(self, name):
        self.name = name
        self.marks = []            # a new list for each student

    def add_mark(self, m):
        self.marks.append(m)

ana = Student("Ana")
bo = Student("Bo")
ana.add_mark(90)
bo.add_mark(40)
print(ana.name, ana.marks)
print(bo.name, bo.marks)
```

**Check.** Ana now has `[90]` and Bo `[40]`. This is the same mistake as the mutable
default argument trap from *Mutability, references and aliasing*: one mutable object,
created once, shared by everyone who expected their own.
:::

## Protecting the state: the underscore convention

Python has no `private` keyword. Instead, programmers follow a convention: a name that
starts with **one underscore**, like `_balance`, means "internal: part of how this class
works, not part of what it offers. Use the methods instead." Code outside the class *can*
still touch it, but doing so is a clear signal that you are breaking the class's rules
and may be broken by the next version of it.

A class's **public interface** is the set of methods and attributes meant for outsiders.
Keeping the interface small, and the internals behind it, means you can change how the
class works inside without breaking anyone who uses it.

```python run
class Account:
    def __init__(self, owner, balance=0):
        if balance < 0:
            raise ValueError("opening balance cannot be negative")
        self.owner = owner
        self._balance = balance            # internal: change it only through methods
        self._history = []

    def balance(self):
        return self._balance

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("deposit must be positive")
        self._balance += amount
        self._history.append(("deposit", amount))

    def withdraw(self, amount):
        if amount <= 0:
            raise ValueError("withdrawal must be positive")
        if amount > self._balance:
            raise ValueError("insufficient funds")
        self._balance -= amount
        self._history.append(("withdraw", amount))

    def history(self):
        return list(self._history)         # a copy, so callers can't alter ours

acct = Account("Ada", 100)
acct.deposit(50)
acct.withdraw(30)
print(acct.owner, acct.balance())
h = acct.history()
h.clear()                                  # clears the copy only
print(acct.history())
```

Two details deserve attention.

* `history()` returns `list(self._history)`, a **copy**. Returning the list itself would
  let a caller do `acct.history().clear()` and silently wipe the account's records:
  aliasing again.
* This version **raises** errors rather than returning `False`. A `False` is easy to
  ignore; an exception cannot be ignored by accident. Which to use is a design choice;
  for "this request breaks the rules" most Python libraries raise.

:::aside Going deeper: double underscores and properties
A name with **two** leading underscores, `__balance`, is *mangled* by Python to
`_Account__balance`, which makes clashes in subclasses unlikely. It is not true privacy,
and most Python code just uses one underscore. Python also offers **properties**: with
`@property` above a method, `acct.balance` (no parentheses) runs the method, so you can
offer a read-only attribute that is really computed. You'll meet decorators like
`@property` properly in the module *Python in depth*.
:::

:::warning Common mistakes with classes
1. **Forgetting `self` in a method definition.** `def deposit(amount):` gives
   `TypeError: ... takes 1 positional argument but 2 were given` when called. Every method
   needs `self` first.
2. **Forgetting `self.` inside a method.** `balance += amount` refers to a local variable
   `balance` (`UnboundLocalError`), and `self.balance = 0; total = balance` gives a
   `NameError`. Attributes are always reached through `self.`.
3. **Misspelling `__init__`.** `def __int__` or `def _init_` is just an ordinary method
   that never runs, and the object ends up with no attributes; the first method that uses
   one fails with `AttributeError`. Two underscores on each side.
4. **Mutable class attributes** (`marks = []` in the class body) shared by every
   instance. Create per-object data in `__init__`.
5. **Forgetting the parentheses.** `a = Account` makes `a` another name for the *class*;
   `a = Account("Ada")` makes an account. Similarly `acct.balance` without `()` gives the
   method object, not the number.
6. **Returning a value from `__init__`.** It raises `TypeError: __init__() should return
   None`.
:::

:::quiz Quick check
- q: "`p.move(2, 3)` is the same call as which of these, if `p` is a `Point`?"
  options: ["`move(2, 3)`", "`Point.move(2, 3)`", "`Point.move(p, 2, 3)`", "`p.move(p, 2, 3)`"]
  answer: C
  solution: |
    1. A method call through an instance looks up the function on the class and passes the instance as the first argument.
    2. So `p.move(2, 3)` becomes `Point.move(p, 2, 3)`: `self` is `p`, `dx` is 2, `dy` is 3.
    3. A calls a global function `move` that doesn't exist. B forgets the instance, so `self` would be 2. D passes `p` twice: four arguments in total.
- q: "What does this print?"
  options: ["`1 1`", "`1 0`", "`0 0`", "`2 0`"]
  answer: B
  solution: |
    1. `count = 0` is a class attribute.
    2. `a.bump()` runs `self.count += 1`, which reads `self.count` (finds the class's 0), adds 1, and **assigns** to `self.count`, creating an instance attribute on `a` equal to 1.
    3. The class attribute is untouched, still 0, so `C.count` is 0.
    4. The output is `1 0`. A would need the class to change; C forgets that `a` now has its own `count`; D double-counts.
  code: |
    class C:
        count = 0
        def bump(self):
            self.count += 1
    a = C()
    a.bump()
    print(a.count, C.count)
- q: "Which of these should normally be created in `__init__` rather than in the class body? Select all that apply."
  type: multi
  options: ["Each account's list of transactions", "A constant `MAX_BALANCE = 1_000_000` shared by all accounts", "Each account's owner name", "Each account's balance"]
  answer: [A, C, D]
  solution: |
    1. Per-object data belongs in `__init__` (instance attributes): the transactions (A), the owner (C) and the balance (D) differ from account to account.
    2. A list in the class body would be shared by all accounts, the bug from the lesson's worked example.
    3. A constant that is the same for every account (B) is a good use of a class attribute.
- q: "A class has `def __init__(self, n): self.n = n` and a method `def double(self): return 2 * n`. What happens when you call `Thing(5).double()`?"
  options: ["It returns 10", "It returns 0", "`NameError`, because `n` is not defined inside `double`", "`TypeError`, because `double` takes no arguments"]
  answer: C
  solution: |
    1. Inside `double`, the bare name `n` is looked up as a local variable, then a global. Neither exists.
    2. The object's attribute is `self.n`; Python never looks up attributes without `self.`.
    3. So the call raises `NameError: name 'n' is not defined`. The fix is `return 2 * self.n`. D is wrong: `double` does take `self`, which the call supplies.
:::

## Exercises

:::exercise [easy] Temperature
Write a class `Temperature` whose initialiser takes a temperature in degrees Celsius and
stores it as the attribute `celsius`. Add methods `to_fahrenheit()` (using
$F = C \times 9/5 + 32$) and `to_kelvin()` ($K = C + 273.15$).

```python starter
class Temperature:
    # your code here
    pass
```

```python tests
t = Temperature(100)
assert t.celsius == 100
assert t.to_fahrenheit() == 212, f"100 C is 212 F, got {t.to_fahrenheit()}"
assert abs(t.to_kelvin() - 373.15) < 1e-9
assert Temperature(-40).to_fahrenheit() == -40, "-40 is the same in both scales"
assert Temperature(0).to_kelvin() == 273.15
```

:::solution
```python
class Temperature:
    def __init__(self, celsius):
        self.celsius = celsius

    def to_fahrenheit(self):
        return self.celsius * 9 / 5 + 32

    def to_kelvin(self):
        return self.celsius + 273.15
```
The object stores one number; the methods *report* different views of it, so they return
values and change nothing. Storing a single unit and converting on demand means the three
scales can never disagree, which would be a risk if you stored all three.
:::
:::

:::exercise [easy] Fix the class
This class has three bugs. Fix them so that the tests pass.

```python starter
class Book:
    def __int__(self, title, pages):
        self.title = title
        self.pages = pages

    def reading_time(minutes_per_page):
        return pages * minutes_per_page
```

```python tests
b = Book("Dune", 412)
assert b.title == "Dune" and b.pages == 412
assert b.reading_time(2) == 824
```

:::hint
Look at the spelling of the initialiser, the parameters of `reading_time`, and how
`reading_time` reaches the number of pages.
:::

:::solution
```python
class Book:
    def __init__(self, title, pages):
        self.title = title
        self.pages = pages

    def reading_time(self, minutes_per_page):
        return self.pages * minutes_per_page
```
1. `__int__` is a different special method (used by `int(obj)`); the initialiser is
   `__init__`. With the typo, `Book("Dune", 412)` fails because the default initialiser
   takes no arguments.
2. `reading_time` needs `self` as its first parameter, or the call passes one argument too
   many.
3. Inside the method, the pages are `self.pages`; a bare `pages` is an undefined name.
:::
:::

:::exercise [medium] An account that refuses bad requests
Write a class `Account` with:

* `Account(owner, balance=0)`, raising `ValueError` if the opening balance is negative;
* `deposit(amount)` and `withdraw(amount)`, raising `ValueError` if the amount is not
  positive or, for withdrawals, larger than the balance;
* `balance()`, returning the current balance;
* `statement()`, returning a list of strings like `"deposit 50"` and `"withdraw 30"`, one
  per successful operation, in order.

A refused operation must change nothing.

```python starter
class Account:
    def __init__(self, owner, balance=0):
        # your code here
        pass
```

```python tests
a = Account("Ada", 100)
a.deposit(50)
a.withdraw(30)
assert a.balance() == 120, f"expected 120, got {a.balance()}"
assert a.statement() == ["deposit 50", "withdraw 30"], f"got {a.statement()}"
for bad in [lambda: a.withdraw(1000), lambda: a.deposit(0), lambda: a.withdraw(-5)]:
    try:
        bad()
        assert False, "a bad request should raise ValueError"
    except ValueError:
        pass
assert a.balance() == 120 and len(a.statement()) == 2, "refused requests must change nothing"
try:
    Account("Bo", -1)
    assert False, "a negative opening balance should raise ValueError"
except ValueError:
    pass
b = Account("Cy")
assert b.balance() == 0 and b.statement() == [], "accounts must not share history"
```

:::hint
Do every check first, then change the state. Keep the history in a list created in
`__init__`, and return a copy from `statement()`.
:::

:::solution
```python
class Account:
    def __init__(self, owner, balance=0):
        if balance < 0:
            raise ValueError("opening balance cannot be negative")
        self.owner = owner
        self._balance = balance
        self._log = []

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("deposit must be positive")
        self._balance += amount
        self._log.append(f"deposit {amount}")

    def withdraw(self, amount):
        if amount <= 0:
            raise ValueError("withdrawal must be positive")
        if amount > self._balance:
            raise ValueError("insufficient funds")
        self._balance -= amount
        self._log.append(f"withdraw {amount}")

    def balance(self):
        return self._balance

    def statement(self):
        return list(self._log)
```
Because each method raises **before** touching `_balance` or `_log`, a refused request
leaves the object exactly as it was: there is never a half-done update. The log is created
in `__init__`, so each account has its own, and `statement` returns a copy so a caller
cannot tamper with the record.
:::
:::

:::exercise [medium] Numbered tickets
A raffle gives every ticket a unique number: the first ticket made is number 1, the
second number 2, and so on. Write a class `Ticket` whose initialiser takes the holder's
name and gives the ticket an attribute `number`, using a **class attribute** to remember
the next number. Also add a class attribute-based way to know how many tickets exist:
`Ticket.issued` must equal the number of tickets made so far.

```python starter
class Ticket:
    # your code here
    pass
```

```python tests
start = Ticket.issued
t1 = Ticket("Ana")
t2 = Ticket("Bo")
t3 = Ticket("Cy")
assert t2.number == t1.number + 1 and t3.number == t2.number + 1, "numbers go up by one"
assert Ticket.issued == start + 3, f"issued should have grown by 3, got {Ticket.issued - start}"
assert t1.holder == "Ana" and t3.holder == "Cy"
assert t1.number == start + 1
```

:::hint
Start with `issued = 0` in the class body. In `__init__`, increase it on the **class**
(`Ticket.issued += 1`), not on `self`, then copy the new value into `self.number`.
:::

:::solution
```python
class Ticket:
    issued = 0

    def __init__(self, holder):
        Ticket.issued += 1
        self.number = Ticket.issued
        self.holder = holder
```
`issued` lives on the class, so every ticket sees and updates the same counter. Writing
`self.issued += 1` would be a bug: it would read the shared 0, add 1, and store `1` as a
new instance attribute, so every ticket would get number 1 and the class counter would
never move.
:::
:::

:::exercise [hard] A stock room
Write a class `Inventory` that tracks quantities of items in a shop's stock room.

* `add(item, qty)`: add `qty` of `item` (raise `ValueError` if `qty` is not positive).
* `remove(item, qty)`: take `qty` away; raise `ValueError` if `qty` is not positive or
  there aren't enough. An item whose quantity reaches 0 disappears from the inventory.
* `quantity(item)`: how many there are (0 for an unknown item).
* `total()`: the total number of units of all items.
* `low_stock(threshold)`: a **sorted** list of the items with fewer than `threshold`
  units.

```python starter
class Inventory:
    def __init__(self):
        self._stock = {}

    # your methods here
```

```python tests
inv = Inventory()
inv.add("pens", 40); inv.add("paper", 5); inv.add("ink", 2); inv.add("pens", 10)
assert inv.quantity("pens") == 50 and inv.quantity("glue") == 0
assert inv.total() == 57
assert inv.low_stock(6) == ["ink", "paper"], f"got {inv.low_stock(6)}"
inv.remove("ink", 2)
assert inv.quantity("ink") == 0 and "ink" not in inv.low_stock(100), "an item at 0 disappears"
for bad in [lambda: inv.remove("paper", 6), lambda: inv.remove("glue", 1), lambda: inv.add("x", 0)]:
    try:
        bad()
        assert False, "should raise ValueError"
    except ValueError:
        pass
assert inv.quantity("paper") == 5 and inv.total() == 55
other = Inventory()
assert other.total() == 0, "inventories must be independent"
```

:::hint
A dictionary from item to quantity is the natural internal state. In `remove`, check
`qty > self.quantity(item)` (which handles unknown items too) before changing anything,
and `del` the key when the quantity reaches 0. `sorted` and a comprehension give
`low_stock` in one line.
:::

:::solution
```python
class Inventory:
    def __init__(self):
        self._stock = {}

    def add(self, item, qty):
        if qty <= 0:
            raise ValueError("quantity must be positive")
        self._stock[item] = self._stock.get(item, 0) + qty

    def remove(self, item, qty):
        if qty <= 0:
            raise ValueError("quantity must be positive")
        if qty > self.quantity(item):
            raise ValueError(f"only {self.quantity(item)} {item} in stock")
        self._stock[item] -= qty
        if self._stock[item] == 0:
            del self._stock[item]

    def quantity(self, item):
        return self._stock.get(item, 0)

    def total(self):
        return sum(self._stock.values())

    def low_stock(self, threshold):
        return sorted(item for item, q in self._stock.items() if q < threshold)
```
The invariant is "every stored quantity is positive", and each method preserves it: `add`
only adds positive amounts, and `remove` refuses to go below zero and deletes an item that
reaches zero. `remove` reuses `quantity`, so an unknown item counts as 0 and is refused by
the same check, with no special case. Because the dictionary is internal (`_stock`),
nobody outside can store a negative quantity and break `low_stock` or `total`.
:::
:::

:::exercise [hard] A two-dimensional vector, without and with mutation
Write a class `Vec` for 2D vectors with attributes `x` and `y` and:

* `length()`: $\sqrt{x^2 + y^2}$;
* `plus(other)`: returns a **new** `Vec`, the sum, leaving both unchanged;
* `scaled(k)`: returns a **new** `Vec` multiplied by `k`;
* `normalise()`: changes **this** vector in place so its length is 1 (raise
  `ValueError` for the zero vector), and returns nothing.

```python starter
class Vec:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    # your methods here
```

```python tests
a = Vec(3, 4)
assert a.length() == 5
b = a.plus(Vec(1, -1))
assert (b.x, b.y) == (4, 3) and (a.x, a.y) == (3, 4), "plus must not change a"
c = a.scaled(2)
assert (c.x, c.y) == (6, 8) and c is not a
assert a.normalise() is None, "normalise changes the vector and returns None"
assert abs(a.x - 0.6) < 1e-12 and abs(a.y - 0.8) < 1e-12 and abs(a.length() - 1) < 1e-12
try:
    Vec(0, 0).normalise()
    assert False, "the zero vector cannot be normalised"
except ValueError:
    pass
```

:::hint
`plus` and `scaled` end with `return Vec(...)`. In `normalise`, compute the length
**once**, before you change `x`: if you divide `x` first and then recompute the length,
the second division uses the wrong length.
:::

:::solution
```python
class Vec:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def length(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5

    def plus(self, other):
        return Vec(self.x + other.x, self.y + other.y)

    def scaled(self, k):
        return Vec(self.x * k, self.y * k)

    def normalise(self):
        n = self.length()
        if n == 0:
            raise ValueError("cannot normalise the zero vector")
        self.x /= n
        self.y /= n
```
`plus` and `scaled` follow the "return a new object" style, like `sorted`; `normalise`
follows the "change in place, return `None`" style, like `list.sort`, and its name is a
verb to say so. The trap is in `normalise`: writing `self.x /= self.length()` and then
`self.y /= self.length()` divides `y` by the length of the *half-updated* vector. Saving
the length in `n` first avoids it. Notice also that `plus` reaches into `other.x`: a
method may read the attributes of other instances of its own class.
:::
:::

:::summary
- `class Name:` defines a class; calling it, `Name(...)`, creates a new **instance**. `isinstance(obj, Name)` checks the type.
- `__init__(self, ...)` is the **initialiser**: Python creates the empty object, then calls `__init__` to set its attributes. Create *every* attribute there, and check arguments there with `raise ValueError(...)`.
- `obj.method(a)` means `Class.method(obj, a)`: **`self`** is simply the instance the method was called on. Reach attributes and other methods through `self.`.
- **Instance attributes** (set on `self`) belong to one object; **class attributes** (in the class body) are shared. Lookup checks the instance first, then the class; assigning through an instance creates an instance attribute.
- Never keep per-object mutable data (lists, dicts) as class attributes.
- A leading underscore (`_balance`) marks an attribute as internal; the methods form the **public interface**, and they should keep the object's invariants true.
:::
