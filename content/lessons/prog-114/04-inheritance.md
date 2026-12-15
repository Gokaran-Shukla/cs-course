---
title: "Inheritance"
minutes: 60
objectives:
  - "Define a subclass that inherits, adds and overrides methods"
  - "Use `super()` to extend a parent's `__init__` and methods instead of copying them"
  - "Explain how Python looks up an attribute through the class hierarchy"
  - "Use polymorphism to replace chains of type checks with method calls"
  - "Recognise when a subclass breaks its parent's promises, and define your own exception classes"
---

Your bank's `Account` class works. Now the bank launches a **savings account**: it is an
account in every way (an owner, a balance, deposits, withdrawals), but it also earns
interest, and only three withdrawals a month are allowed. You could copy the whole
`Account` class, rename it and edit it. But then every bug fixed in one copy must be
fixed in the other, and when a third kind of account arrives you'll have three copies.
Python offers a better way: say "a savings account is an account, **except** for these
differences", and write only the differences. That is **inheritance**.

## Subclasses: "is a"

To make a class that **inherits** from another, put the parent's name in parentheses
after the new class's name:

```python run
class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("deposit must be positive")
        self.balance += amount

    def withdraw(self, amount):
        if amount <= 0 or amount > self.balance:
            raise ValueError("invalid withdrawal")
        self.balance -= amount

    def __repr__(self):
        return f"{type(self).__name__}({self.owner!r}, {self.balance})"


class SavingsAccount(Account):     # SavingsAccount inherits from Account
    pass


s = SavingsAccount("Ada", 100)
s.deposit(50)                      # inherited: defined only in Account
print(s)
print(isinstance(s, SavingsAccount), isinstance(s, Account))
print(issubclass(SavingsAccount, Account), issubclass(Account, SavingsAccount))
```

The terminology:

* `Account` is the **parent** class, also called the **base class** or **superclass**.
* `SavingsAccount` is the **child** class, also called the **derived class** or
  **subclass**.
* The subclass **inherits** every attribute and method of its parent. With an empty
  body, `SavingsAccount` behaves exactly like `Account`.

Note that `isinstance(s, Account)` is `True`: a savings account **is an** account, and can
be used anywhere an account is expected. This "is a" relationship is the test for when
inheritance is appropriate. A savings account *is an* account; a square *is a* shape; a
dog *is an* animal. A car is **not** an engine (it *has* one), so `Car` should not
inherit from `Engine`; lesson 5 deals with that case.

The `__repr__` uses `type(self).__name__`, the name of the object's actual class, so the
same method prints `SavingsAccount(...)` for a savings account and `Account(...)` for a
plain one.

:::note Every class inherits from `object`
A class with no parent in parentheses inherits from the built-in class `object`, the root
of every class hierarchy in Python. That's where the default `__repr__` (the one with the
memory address), the default `__eq__` (identity) and many other methods come from. Try
`print(Account.__bases__)`.
:::

## Adding and overriding methods

A subclass can do two things to change its parent's behaviour:

* **add** new methods and attributes the parent doesn't have;
* **override** a parent's method by defining a method with the **same name**. The
  subclass's version is used for its instances; the parent's instances still use the
  original.

```python run
class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance

    def withdraw(self, amount):
        if amount <= 0 or amount > self.balance:
            raise ValueError("invalid withdrawal")
        self.balance -= amount

    def describe(self):
        return f"{self.owner}: {self.balance:.2f}"


class SavingsAccount(Account):
    rate = 0.03                         # added: a class attribute

    def add_interest(self):             # added: a new method
        self.balance += self.balance * self.rate

    def describe(self):                 # overridden: replaces Account.describe
        return f"{self.owner}: {self.balance:.2f} (savings at {self.rate:.0%})"


a = Account("Ben", 100)
s = SavingsAccount("Ada", 100)
s.add_interest()
print(a.describe())
print(s.describe())
s.withdraw(20)                          # still the inherited withdraw
print(s.describe())
```

How does Python decide which `describe` to run? Attribute lookup, which you met in the
last two lessons, simply continues up the family tree. For `s.describe`, Python looks:

1. in the instance `s` itself;
2. in its class, `SavingsAccount`: **found**, use it.

For `s.withdraw`, the search goes one step further:

1. in `s`: no;
2. in `SavingsAccount`: no;
3. in `Account`: **found**.

```text
            object            <- __repr__, __eq__, ... (defaults)
              ^
              |
           Account            <- __init__, withdraw, describe
              ^
              |
        SavingsAccount        <- rate, add_interest, describe (overrides)
              ^
              |  instance of
              s               <- owner, balance (instance attributes)

   lookup of s.withdraw:  s -> SavingsAccount -> Account (found) -> object
```

The order in which Python searches the classes is called the **method resolution order**
(MRO); you can print it with `SavingsAccount.__mro__`. With single inheritance it is just
"this class, its parent, its grandparent, ..., `object`".

## `super()`: extending instead of replacing

Often you don't want to replace the parent's method entirely; you want to do **what the
parent does, plus a bit more**. Copying the parent's code would bring back the duplication
we're trying to avoid. Instead, call the parent's version with **`super()`**:

```python run
class Account:
    def __init__(self, owner, balance=0):
        if balance < 0:
            raise ValueError("opening balance cannot be negative")
        self.owner = owner
        self.balance = balance

    def withdraw(self, amount):
        if amount <= 0 or amount > self.balance:
            raise ValueError("invalid withdrawal")
        self.balance -= amount


class SavingsAccount(Account):
    MAX_WITHDRAWALS = 3

    def __init__(self, owner, balance=0, rate=0.03):
        super().__init__(owner, balance)       # let Account set up owner and balance
        self.rate = rate                       # then add what is new
        self.withdrawals = 0

    def withdraw(self, amount):
        if self.withdrawals >= self.MAX_WITHDRAWALS:
            raise ValueError("withdrawal limit reached this month")
        super().withdraw(amount)               # Account's checks and update
        self.withdrawals += 1                  # only reached if that succeeded

    def new_month(self):
        self.balance += self.balance * self.rate / 12
        self.withdrawals = 0


s = SavingsAccount("Ada", 1200, rate=0.06)
for amount in [100, 100, 100]:
    s.withdraw(amount)
print(s.balance, s.withdrawals)
try:
    s.withdraw(10)
except ValueError as e:
    print("refused:", e)
s.new_month()
print(round(s.balance, 2), s.withdrawals)
s.withdraw(10)
print(round(s.balance, 2))
```

`super()` means "the next class up in the MRO", here `Account`. So
`super().__init__(owner, balance)` runs `Account.__init__` on **this** object, with all
its checks, and then `SavingsAccount.__init__` adds the new attributes. Likewise
`super().withdraw(amount)` reuses every check `Account` makes. If `Account.withdraw` is
later improved, savings accounts get the improvement automatically.

:::note Catching an exception, briefly
The program above uses `try`/`except` to keep going after an error:
`try:` runs a block, and if it raises a `ValueError`, the `except ValueError as e:` block
runs instead of the program stopping, with `e` holding the error and its message. The
module *Strings, files and errors* covers this in detail; here we use it only to show
errors without ending the program.
:::

The order of the lines in the overriding `withdraw` matters. The limit is checked first;
then the parent does its checks *and* its update; only if that succeeds (no exception)
does the counter go up. A refused withdrawal therefore doesn't use up one of the three.

:::warning The forgotten `super().__init__`
If a subclass defines its own `__init__` and forgets to call `super().__init__(...)`, the
parent's setup never happens. The object then lacks the parent's attributes, and the first
inherited method that uses one fails with `AttributeError: 'SavingsAccount' object has no
attribute 'balance'`. Whenever you override `__init__`, your first line is almost always
`super().__init__(...)`.
:::

## Polymorphism: one call, many behaviours

Here is where inheritance really pays off. Suppose a drawing program has circles,
rectangles and triangles, and needs the total area. Without classes you might write:

```python run
import math

shapes = [("circle", 1.0), ("rect", 2.0, 3.0), ("triangle", 4.0, 5.0)]

def area(shape):
    if shape[0] == "circle":
        return math.pi * shape[1] ** 2
    elif shape[0] == "rect":
        return shape[1] * shape[2]
    elif shape[0] == "triangle":
        return 0.5 * shape[1] * shape[2]
    else:
        raise ValueError("unknown shape")

print(round(sum(area(s) for s in shapes), 3))
```

Every new kind of shape means editing `area`, and `perimeter`, and `draw`, and every other
function with a chain like this. With classes, each shape knows its own area:

```python run
import math

class Shape:
    def area(self):
        raise NotImplementedError("each shape must define area()")

    def describe(self):
        return f"{type(self).__name__} with area {self.area():.2f}"


class Circle(Shape):
    def __init__(self, r):
        self.r = r
    def area(self):
        return math.pi * self.r ** 2


class Rectangle(Shape):
    def __init__(self, w, h):
        self.w, self.h = w, h
    def area(self):
        return self.w * self.h


class Triangle(Shape):
    def __init__(self, base, height):
        self.base, self.height = base, height
    def area(self):
        return 0.5 * self.base * self.height


shapes = [Circle(1.0), Rectangle(2.0, 3.0), Triangle(4.0, 5.0)]
for s in shapes:
    print(s.describe())
print(round(sum(s.area() for s in shapes), 3))
```

The loop calls `s.area()` without knowing or caring which kind of shape `s` is; each
object answers in its own way. This is **polymorphism** (Greek for "many forms"): the same
method call works on objects of different types, each doing the right thing. Adding a
`Hexagon` now means writing one new class; no existing code changes.

Look also at `describe`: it is written once, in `Shape`, and it calls `self.area()`. When
`describe` runs on a `Circle`, `self` is the circle, so `self.area()` finds
`Circle.area`. A parent method that calls methods its children fill in is a common and
useful pattern (it has a name: the **template method** pattern).

`Shape.area` raises `NotImplementedError`, the standard exception for "a subclass was
supposed to provide this". A class like `Shape`, meant only to be inherited from and
never used directly, is called an **abstract base class**.

:::aside Going deeper: `abc` and duck typing
The standard library module `abc` lets you mark methods as abstract so that Python refuses
to create an object of a class that hasn't defined them all:

```python
from abc import ABC, abstractmethod

class Shape(ABC):
    @abstractmethod
    def area(self): ...
```

Now `Shape()` raises `TypeError: Can't instantiate abstract class Shape...`, and so does a
subclass that forgets `area`. In Python, polymorphism doesn't even need a common parent:
any object with an `area()` method works in the loop above. This is called **duck
typing** ("if it walks like a duck and quacks like a duck..."). A shared base class is
still valuable as documentation and as a home for shared methods like `describe`.
:::

:::example A payroll with three kinds of staff
**Problem.** A company pays salaried staff a fixed monthly salary, hourly staff their
hours times their rate, and managers their salary plus 10% of the total pay of the people
they manage. Write classes and compute the monthly payroll.

**Plan.** All staff have a name and a `pay()` method, so put the name and a shared
`payslip()` in a base class `Employee`. `Salaried` and `Hourly` override `pay`. A
manager *is a* salaried employee who also has a team, so `Manager` inherits from
`Salaried` and **extends** its `pay` with `super()`.

**Solution.**

1. `Employee` stores the name; `pay` is abstract; `payslip` uses `self.pay()`.
2. `Salaried.pay` returns the salary; `Hourly.pay` returns hours times rate.
3. `Manager.__init__` calls `super().__init__` to set name and salary, then adds a team.
4. `Manager.pay` is `super().pay()` plus 10% of the team's pay.

```python run
class Employee:
    def __init__(self, name):
        self.name = name
    def pay(self):
        raise NotImplementedError
    def payslip(self):
        return f"{self.name:<6} {type(self).__name__:<9} {self.pay():>9.2f}"


class Salaried(Employee):
    def __init__(self, name, salary):
        super().__init__(name)
        self.salary = salary
    def pay(self):
        return self.salary


class Hourly(Employee):
    def __init__(self, name, hours, rate):
        super().__init__(name)
        self.hours, self.rate = hours, rate
    def pay(self):
        return self.hours * self.rate


class Manager(Salaried):
    def __init__(self, name, salary, team):
        super().__init__(name, salary)
        self.team = team
    def pay(self):
        return super().pay() + 0.10 * sum(e.pay() for e in self.team)


ana = Salaried("Ana", 4000)
bo = Hourly("Bo", 120, 25)
cy = Manager("Cy", 5000, [ana, bo])
staff = [ana, bo, cy]
for e in staff:
    print(e.payslip())
print("total:", sum(e.pay() for e in staff))
```

**Check.** Ana gets 4000; Bo gets 120 × 25 = 3000; Cy gets 5000 + 0.10 × (4000 + 3000)
= 5700. The total is 12700. Each `pay()` call goes to the right method, even inside
`Manager.pay`, which asks its team members for their pay without knowing their types.
:::

## Exceptions are a class hierarchy too

Python's exceptions are classes arranged by inheritance. `ZeroDivisionError` *is an*
`ArithmeticError`; `KeyError` and `IndexError` are both `LookupError`s; and all of them
are `Exception`s. An `except` clause catches the class you name **and all its
subclasses**:

```python run
print(ZeroDivisionError.__mro__)
print(issubclass(KeyError, LookupError), issubclass(IndexError, LookupError))

for bad in [lambda: [1, 2][5], lambda: {"a": 1}["b"]]:
    try:
        bad()
    except LookupError as e:          # catches IndexError and KeyError
        print("lookup failed:", type(e).__name__, e)
```

This means you can make your **own** exception types simply by subclassing `Exception`
(or a more specific built-in one). A program can then raise precise errors, and callers
can choose to catch one specific kind or a whole family:

```python run
class BankError(Exception):
    """Base class for every error this banking code raises."""

class InsufficientFunds(BankError):
    pass

class AccountFrozen(BankError):
    pass


def withdraw(balance, amount, frozen=False):
    if frozen:
        raise AccountFrozen("account is frozen")
    if amount > balance:
        raise InsufficientFunds(f"need {amount}, have {balance}")
    return balance - amount


for args in [(100, 30), (100, 300), (100, 30, True)]:
    try:
        print("new balance:", withdraw(*args))
    except InsufficientFunds as e:
        print("declined:", e)
    except BankError as e:            # any other bank error
        print("bank error:", type(e).__name__, e)
```

The body `pass` (or just a docstring) is enough: the new class inherits everything an
exception needs from `Exception`. Its value is its **name** and its place in the
hierarchy.

## When inheritance goes wrong

Inheritance is powerful, and that makes it easy to misuse. A subclass makes a promise:
**anywhere the parent can be used, the child can be used instead, without surprises.**
This rule is called the **Liskov substitution principle**, after Barbara Liskov, who
stated it in 1987. Code written for `Account` should keep working when handed a
`SavingsAccount`.

The classic violation is a square that inherits from a rectangle. Mathematically a
square *is a* rectangle, but look what happens to code that changes a rectangle's width:

```python run
class Rectangle:
    def __init__(self, w, h):
        self.w, self.h = w, h
    def set_width(self, w):
        self.w = w
    def area(self):
        return self.w * self.h

class Square(Rectangle):
    def __init__(self, side):
        super().__init__(side, side)
    def set_width(self, w):              # a square must keep its sides equal...
        self.w = self.h = w

def widen(rect):
    """Double a rectangle's width; its area should double."""
    before = rect.area()
    rect.set_width(rect.w * 2)
    return rect.area() / before

print(widen(Rectangle(2, 3)))    # 2.0, as promised
print(widen(Square(2)))          # 4.0: the promise is broken
```

`widen` was correct for every rectangle, but a `Square` breaks it, because a square
cannot keep the rectangle's promise "changing the width leaves the height alone". The
lesson: "is a" must hold for **behaviour**, not just in everyday language. Here the safer
designs are to make both classes immutable (no `set_width`), or not to relate them by
inheritance at all.

:::warning Common mistakes with inheritance
1. **Forgetting `super().__init__(...)`** in an overriding `__init__`, so parent
   attributes never get created (`AttributeError` later).
2. **Copying the parent's code into an override** instead of calling `super().method()`.
   The duplicate drifts out of date when the parent changes.
3. **Inheriting just to reuse code** when there is no "is a" relationship (`Car(Engine)`,
   `Stack(list)`). The child then exposes methods that don't make sense for it; for
   example a `Stack` that inherits from `list` also offers `insert(0, x)`, which breaks
   "last in, first out". Use composition instead (lesson 5).
4. **Breaking the parent's promises** (the square and rectangle), so code that works for
   the parent fails for the child.
5. **Checking types instead of using polymorphism.** `if isinstance(s, Circle): ... elif
   isinstance(s, Rectangle): ...` usually means the behaviour belongs in a method that
   each class overrides.
6. **Deep hierarchies.** Five levels of subclasses are very hard to follow, because a
   method's behaviour is spread over many classes. One or two levels are usually enough.
:::

:::quiz Quick check
- q: "What does this print?"
  code: |
    class A:
        def hello(self):
            return "A"
        def greet(self):
            return "hi from " + self.hello()

    class B(A):
        def hello(self):
            return "B"

    print(B().greet())
  options: ["`hi from A`", "`hi from B`", "`AttributeError`, because `B` has no `greet`", "`hi from AB`"]
  answer: B
  solution: |
    1. `B().greet()` looks for `greet` in `B`, doesn't find it, and finds `A.greet`.
    2. Inside `greet`, `self` is still the `B` instance, so `self.hello()` is looked up starting at `B` and finds `B.hello`, which returns `"B"`.
    3. So it prints `hi from B`. A is the common mistake of thinking a parent's method calls the parent's version; C ignores inheritance; D is not how lookup works.
- q: "A subclass overrides `__init__` but does not call `super().__init__(...)`. What usually happens?"
  options: ["Python calls the parent's `__init__` automatically afterwards", "The attributes set by the parent's `__init__` are missing, and inherited methods that use them fail", "A `SyntaxError`", "Nothing changes, because attributes are inherited"]
  answer: B
  solution: |
    1. Python calls only the `__init__` it finds first in the MRO: the subclass's.
    2. The parent's `__init__` never runs, so the attributes it would have set on `self` never exist.
    3. Inherited methods then raise `AttributeError`. A is false (Python never calls it for you); C is false (it's valid code); D confuses methods, which are inherited via the class, with instance attributes, which are created by running code.
- q: "Which `except` clauses would catch a `KeyError`? Select all that apply."
  type: multi
  options: ["`except KeyError:`", "`except LookupError:`", "`except Exception:`", "`except IndexError:`"]
  answer: [A, B, C]
  solution: |
    1. An `except` clause catches the named class and all its subclasses.
    2. `KeyError` is a subclass of `LookupError`, which is a subclass of `Exception`, so A, B and C all catch it.
    3. `IndexError` is a sibling of `KeyError` (both are `LookupError`s), not a parent, so D does not catch it.
- q: "Which design is the best use of inheritance?"
  options: ["`class Car(Engine)`, so the car can use the engine's methods", "`class Stack(list)`, to reuse `append` and `pop`", "`class HourlyEmployee(Employee)`, where every employee has `pay()`", "`class Square(Rectangle)` with a `set_width` that also changes the height"]
  answer: C
  solution: |
    1. Inheritance fits when the child *is a* parent and keeps all of the parent's promises.
    2. An hourly employee is an employee and provides `pay()` like every employee (C).
    3. A car *has* an engine rather than being one (A). A stack built on `list` inherits `insert` and indexing that break "last in, first out" (B). D breaks code that expects changing the width to leave the height alone (the Liskov substitution principle).
:::

## Exercises

:::exercise [easy] Animals that speak
Write a base class `Animal(name)` with a method `speak()` returning `"..."` and a method
`introduce()` returning `"<name> says <sound>"` using `self.speak()`. Then write
subclasses `Dog` and `Cat` that override **only** `speak`, returning `"Woof"` and
`"Meow"`.

```python starter
class Animal:
    # your code here
    pass
```

```python tests
assert Animal("Generic").introduce() == "Generic says ..."
assert Dog("Rex").introduce() == "Rex says Woof", f"got {Dog('Rex').introduce()}"
assert Cat("Tom").introduce() == "Tom says Meow"
assert isinstance(Dog("Rex"), Animal)
assert "introduce" not in Dog.__dict__, "Dog should inherit introduce, not redefine it"
assert "__init__" not in Cat.__dict__, "Cat can use Animal's __init__"
```

:::solution
```python
class Animal:
    def __init__(self, name):
        self.name = name

    def speak(self):
        return "..."

    def introduce(self):
        return f"{self.name} says {self.speak()}"


class Dog(Animal):
    def speak(self):
        return "Woof"


class Cat(Animal):
    def speak(self):
        return "Meow"
```
`introduce` is written once, in `Animal`. When it runs on a `Dog`, `self.speak()` finds
`Dog.speak`, so each subclass only supplies what differs: the template method pattern in
miniature. Neither subclass needs an `__init__`; they inherit `Animal`'s.
:::
:::

:::exercise [easy] Extending with `super()`
`Greeter.greet(name)` returns `"Hello, <name>."`. Write a subclass `LoudGreeter` whose
`greet` returns the parent's greeting in capital letters followed by `"!!"`, **using
`super()`** rather than repeating the parent's text.

```python starter
class Greeter:
    def greet(self, name):
        return f"Hello, {name}."

class LoudGreeter(Greeter):
    # your code here
    pass
```

```python tests
assert Greeter().greet("Ada") == "Hello, Ada."
assert LoudGreeter().greet("Ada") == "HELLO, ADA.!!", f"got {LoudGreeter().greet('Ada')!r}"
Greeter.greet = lambda self, name: f"Hi {name}"
assert LoudGreeter().greet("bo") == "HI BO!!", "LoudGreeter must reuse the parent's greet via super()"
```

:::solution
```python
class Greeter:
    def greet(self, name):
        return f"Hello, {name}."

class LoudGreeter(Greeter):
    def greet(self, name):
        return super().greet(name).upper() + "!!"
```
`super().greet(name)` runs `Greeter.greet` on this object and returns its text, which we
then transform. The last test changes `Greeter.greet` after the fact and checks that
`LoudGreeter` follows: that is exactly the benefit of calling the parent rather than
copying its code.
:::
:::

:::exercise [medium] A family of shapes
Write a base class `Shape` with an abstract `area()` and `perimeter()` (raising
`NotImplementedError`) and a method `ratio()` returning `area / perimeter`. Write
`Circle(r)`, `Rectangle(w, h)` and `Square(side)`, where `Square` inherits from
`Rectangle` and only needs an `__init__`. Finally write a function
`largest(shapes)` that returns the shape with the largest area.

```python starter
import math

class Shape:
    pass

# your classes here

def largest(shapes):
    pass
```

```python tests
import math
c, r, s = Circle(1), Rectangle(2, 5), Square(3)
assert abs(c.area() - math.pi) < 1e-12 and abs(c.perimeter() - 2 * math.pi) < 1e-12
assert r.area() == 10 and r.perimeter() == 14
assert s.area() == 9 and s.perimeter() == 12 and isinstance(s, Rectangle)
assert s.ratio() == 0.75 and abs(c.ratio() - 0.5) < 1e-12
assert largest([c, r, s]) is r
try:
    Shape().area()
    assert False, "Shape.area should raise NotImplementedError"
except NotImplementedError:
    pass
assert "area" not in Square.__dict__, "Square should inherit area from Rectangle"
```

:::hint
`Square.__init__(self, side)` is one line: `super().__init__(side, side)`. For
`largest`, `max` takes a `key`: `key=lambda sh: sh.area()`.
:::

:::solution
```python
import math

class Shape:
    def area(self):
        raise NotImplementedError("subclasses must define area()")

    def perimeter(self):
        raise NotImplementedError("subclasses must define perimeter()")

    def ratio(self):
        return self.area() / self.perimeter()


class Circle(Shape):
    def __init__(self, r):
        self.r = r
    def area(self):
        return math.pi * self.r ** 2
    def perimeter(self):
        return 2 * math.pi * self.r


class Rectangle(Shape):
    def __init__(self, w, h):
        self.w, self.h = w, h
    def area(self):
        return self.w * self.h
    def perimeter(self):
        return 2 * (self.w + self.h)


class Square(Rectangle):
    def __init__(self, side):
        super().__init__(side, side)


def largest(shapes):
    return max(shapes, key=lambda sh: sh.area())
```
`ratio` is shared by every shape because it is written in terms of the methods each shape
provides. `Square` reuses all of `Rectangle`. This is safe here because these shapes have
no method that changes one side alone, so the square can keep every promise a rectangle
makes. `largest` is polymorphic: it works for any mixture of shapes, including kinds not
yet invented.
:::
:::

:::exercise [medium] Savings with a minimum balance
Given the `Account` class below, write `SavingsAccount(owner, balance=0, minimum=100)`
whose `withdraw` refuses (raising `ValueError`) any withdrawal that would leave less than
`minimum` in the account, and otherwise behaves like `Account.withdraw`. Also add
`add_interest(rate)`, which adds `balance * rate`. Use `super()` in both `__init__` and
`withdraw`.

```python starter
class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance

    def withdraw(self, amount):
        if amount <= 0 or amount > self.balance:
            raise ValueError("invalid withdrawal")
        self.balance -= amount

class SavingsAccount(Account):
    # your code here
    pass
```

```python tests
s = SavingsAccount("Ada", 500)
assert s.owner == "Ada" and s.balance == 500 and s.minimum == 100
s.withdraw(300)
assert s.balance == 200
try:
    s.withdraw(150)
    assert False, "would leave 50, below the minimum of 100"
except ValueError:
    pass
try:
    s.withdraw(-5)
    assert False, "Account's own checks must still apply"
except ValueError:
    pass
assert s.balance == 200
s.add_interest(0.5)
assert s.balance == 300
t = SavingsAccount("Bo", 1000, minimum=0)
t.withdraw(1000)
assert t.balance == 0
assert isinstance(t, Account)
```

:::solution
```python
class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance

    def withdraw(self, amount):
        if amount <= 0 or amount > self.balance:
            raise ValueError("invalid withdrawal")
        self.balance -= amount

class SavingsAccount(Account):
    def __init__(self, owner, balance=0, minimum=100):
        super().__init__(owner, balance)
        self.minimum = minimum

    def withdraw(self, amount):
        if self.balance - amount < self.minimum:
            raise ValueError(f"must keep at least {self.minimum}")
        super().withdraw(amount)

    def add_interest(self, rate):
        self.balance += self.balance * rate
```
The override adds **one** new rule and hands everything else to the parent. The parent's
checks (positive amount, enough money) still run, so we don't duplicate them. Note the
check `self.balance - amount < self.minimum` for a negative amount: `200 - (-5) = 205`,
not below the minimum, so our check passes, but `super().withdraw(-5)` then refuses it.
Order matters only in that both checks must happen before any change, which they do.
:::
:::

:::exercise [hard] Your own exception hierarchy
Write exception classes `LibraryError(Exception)`, `NotAvailable(LibraryError)` and
`LimitReached(LibraryError)`. Then write a class `Member(name, limit=3)` with a list
attribute `books`, and a function `lend(book, member, on_loan)` where `on_loan` is a set
of titles currently lent out. `lend` raises `NotAvailable` if the book is in `on_loan`,
`LimitReached` if the member already holds `limit` books, and otherwise records the loan
in both the set and the member's list. Finally write `try_lend(book, member, on_loan)`
that calls `lend` and returns `"ok"`, or the **name of the exception class** if a
`LibraryError` was raised.

```python starter
# your exception classes here

class Member:
    pass

def lend(book, member, on_loan):
    pass

def try_lend(book, member, on_loan):
    pass
```

```python tests
assert issubclass(NotAvailable, LibraryError) and issubclass(LimitReached, LibraryError)
assert issubclass(LibraryError, Exception)
on_loan = set()
ada = Member("Ada", limit=2)
bo = Member("Bo")
assert try_lend("Dune", ada, on_loan) == "ok"
assert try_lend("Dune", bo, on_loan) == "NotAvailable"
assert try_lend("Emma", ada, on_loan) == "ok"
assert try_lend("Ulysses", ada, on_loan) == "LimitReached"
assert ada.books == ["Dune", "Emma"] and bo.books == [] and on_loan == {"Dune", "Emma"}
try:
    lend("Dune", bo, on_loan)
    assert False, "lend should raise"
except LibraryError as e:
    assert type(e) is NotAvailable
```

:::hint
Each exception class needs only `pass` as its body. In `try_lend`, write
`except LibraryError as e:` and return `type(e).__name__`: one clause catches both
subclasses. Do both checks before changing `on_loan` or `member.books`.
:::

:::solution
```python
class LibraryError(Exception):
    pass

class NotAvailable(LibraryError):
    pass

class LimitReached(LibraryError):
    pass


class Member:
    def __init__(self, name, limit=3):
        self.name = name
        self.limit = limit
        self.books = []


def lend(book, member, on_loan):
    if book in on_loan:
        raise NotAvailable(f"{book} is already on loan")
    if len(member.books) >= member.limit:
        raise LimitReached(f"{member.name} already has {member.limit} books")
    on_loan.add(book)
    member.books.append(book)


def try_lend(book, member, on_loan):
    try:
        lend(book, member, on_loan)
        return "ok"
    except LibraryError as e:
        return type(e).__name__
```
Because both specific errors inherit from `LibraryError`, a caller can catch "any library
problem" with one clause, or catch `NotAvailable` alone if it wants to handle that case
differently (for example by offering a reservation). Errors that are *not* library
problems, such as a `TypeError` from a bug, are deliberately **not** caught, so they are
not hidden. Both checks happen before either change, so a refused loan never leaves the
set and the list disagreeing.
:::
:::

:::exercise [hard] Reports from a template
Write a base class `Report(rows)`, where `rows` is a list of `(name, value)` pairs, with
a method `render()` that returns `self.header() + body + self.footer()`, where the body
is `self.line(name, value)` for each row, all joined into one string. Write two
subclasses:

* `TextReport`: header `"REPORT\n"`, each line `"name: value\n"`, footer
  `"rows: N\n"`;
* `CSVReport`: header `"name,value\n"`, each line `"name,value\n"`, footer `""`.

`render` must be written only once, in `Report`. The base `line` raises
`NotImplementedError`; the base `header` and `footer` return `""`.

```python starter
class Report:
    def __init__(self, rows):
        self.rows = rows

    # your code here
```

```python tests
rows = [("apples", 3), ("pears", 5)]
assert TextReport(rows).render() == "REPORT\napples: 3\npears: 5\nrows: 2\n", repr(TextReport(rows).render())
assert CSVReport(rows).render() == "name,value\napples,3\npears,5\n", repr(CSVReport(rows).render())
assert CSVReport([]).render() == "name,value\n"
assert "render" not in TextReport.__dict__ and "render" not in CSVReport.__dict__, "render belongs in Report only"
try:
    Report(rows).render()
    assert False, "Report.line should raise NotImplementedError"
except NotImplementedError:
    pass
```

:::solution
```python
class Report:
    def __init__(self, rows):
        self.rows = rows

    def header(self):
        return ""

    def footer(self):
        return ""

    def line(self, name, value):
        raise NotImplementedError("subclasses must define line()")

    def render(self):
        body = "".join(self.line(name, value) for name, value in self.rows)
        return self.header() + body + self.footer()


class TextReport(Report):
    def header(self):
        return "REPORT\n"

    def line(self, name, value):
        return f"{name}: {value}\n"

    def footer(self):
        return f"rows: {len(self.rows)}\n"


class CSVReport(Report):
    def header(self):
        return "name,value\n"

    def line(self, name, value):
        return f"{name},{value}\n"
```
This is the **template method** pattern: `render` fixes the overall algorithm (header,
lines, footer) and calls "hook" methods that subclasses fill in. `CSVReport` doesn't
override `footer`, so it inherits the empty default. A new format, say Markdown, is one
more small subclass, and `render` never changes. With an empty list of rows, `"".join`
of nothing is `""`, so the output is just the header.
:::
:::

:::summary
- `class Child(Parent):` makes a **subclass** that **inherits** all of the parent's methods and attributes. Use it when the child **is a** kind of parent.
- A subclass can **add** methods and **override** existing ones by reusing the name. Attribute lookup goes instance → class → parent → ... → `object` (the **MRO**).
- `super().method(...)` calls the parent's version, so an override can **extend** rather than copy. An overriding `__init__` should almost always call `super().__init__(...)` first.
- **Polymorphism**: code that calls `obj.area()` works for every class that provides `area()`, replacing `if`/`elif` chains on type. A base method can call methods subclasses fill in (the **template method** pattern); an **abstract base class** leaves them to raise `NotImplementedError`.
- Exceptions form a class hierarchy; `except Base` catches all subclasses, and you can define your own exceptions by subclassing `Exception`.
- A subclass must keep the parent's promises (the **Liskov substitution principle**): the square that breaks a rectangle's `set_width` is the classic warning.
:::
