---
title: "Composition and design"
minutes: 60
objectives:
  - "Build objects out of other objects (composition) and delegate work to them"
  - "Choose between inheritance (\"is a\") and composition (\"has a\") and justify the choice"
  - "Make behaviour swappable by passing in objects or functions (the strategy pattern)"
  - "Assign responsibilities to classes so that each has one clear job, with low coupling and high cohesion"
  - "Keep related objects consistent by funnelling every change through one method"
---

A programmer needs a stack and thinks: "a stack is basically a list, so I'll inherit
from `list` and get `append` and `pop` for free." It works, at first:

```python run
class Stack(list):
    def push(self, item):
        self.append(item)

s = Stack()
s.push("first")
s.push("second")
s.insert(0, "sneaky")      # inherited from list: nothing stops this
s.sort()                   # also inherited
print(s.pop())             # the "top" of the stack is now... whatever sort put last
print(s)
```

Because `Stack` *is a* `list`, it inherited all forty-odd list methods, including
`insert`, `sort` and `s[0] = ...`, each of which breaks the one rule a stack exists to
keep: last in, first out. The stack doesn't need to *be* a list; it needs to *have* one.
This lesson is about building objects out of other objects, and about the design
decisions that turn a pile of classes into a program that is easy to change.

## "Has a": objects made of objects

**Composition** means building an object out of other objects that it holds in its
attributes. The outer object **has a** (or *has several*) inner objects, and does its
work by asking them to do parts of it. Passing a request on to an inner object is called
**delegation**.

You've been doing this all along: an `Account` with a `_history` list is composed of a
list; the `Playlist` from lesson 3 delegated `len`, `in` and indexing to the list it held.
Here is the stack, done by composition:

```python run
class Stack:
    def __init__(self):
        self._items = []            # the stack HAS a list

    def push(self, item):
        self._items.append(item)    # delegate to the list

    def pop(self):
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self):
        if not self._items:
            raise IndexError("peek at empty stack")
        return self._items[-1]

    def __len__(self):
        return len(self._items)

    def __repr__(self):
        return f"Stack({self._items!r})"

s = Stack()
s.push("first")
s.push("second")
print(s, len(s))
print(s.pop(), s)
print(hasattr(s, "insert"), hasattr(s, "sort"))
```

The `Stack` offers exactly five operations, and every one of them keeps the stack's
rule. The list is an internal detail. If you later found a faster way to store the items,
you could replace the list and no user of `Stack` would notice.

Composition shines when a thing is made of parts. A car *has* an engine and four wheels;
an order *has* line items; a bank *has* accounts; a game *has* a board and players:

```text
   Car                         Order
   +-------------------+       +-----------------------+
   | engine  *---------+--> Engine(power=110)          |
   | wheels  *---------+--> [Wheel, Wheel, Wheel, Wheel]
   | start():          |       | items  *--------------+--> [LineItem, LineItem, ...]
   |   engine.start()  |       | total():              |
   +-------------------+       |   sum of item totals  |
                               +-----------------------+
```

```python run
class Engine:
    def __init__(self, power):
        self.power = power
        self.running = False

    def start(self):
        self.running = True
        return f"engine ({self.power} kW) started"


class Car:
    def __init__(self, name, engine):
        self.name = name
        self.engine = engine          # a Car HAS an Engine

    def start(self):
        return f"{self.name}: " + self.engine.start()   # delegation


car = Car("Runabout", Engine(power=110))
print(car.start())
print(car.engine.running)
car.engine = Engine(power=150)        # parts can be swapped while the program runs
print(car.start())
```

The last lines show an advantage inheritance cannot give: the parts of a composed object
can be **replaced at run time**. A `Car` that inherited from `Engine` would be stuck with
one engine forever.

## Inheritance or composition?

Both are ways to reuse code, and both have a place. The test is the relationship:

| Ask | If yes | Example |
|---|---|---|
| Is a B a kind of A, keeping **all** of A's promises? | B **inherits** from A | `SavingsAccount(Account)`, `Circle(Shape)` |
| Does a B **contain** or **use** an A? | B **has** an A attribute | a `Car` has an `Engine`; a `Stack` has a list |
| Would B inherit methods that make no sense for it? | use composition | `Stack(list)` gets `insert` |
| Might B's part need swapping, or might B need several? | use composition | a car's engine; an order's line items |

The authors of the influential book *Design Patterns* (Gamma, Helm, Johnson and
Vlissides, 1994, often called the "Gang of Four") summed up decades of experience in one
rule: **favour object composition over class inheritance.** Inheritance ties the child to
every detail of the parent, forever; composition ties an object only to the *public
interface* of its parts. When unsure, choose composition. Inheritance is best kept for
genuine "is a" families, especially where polymorphism matters (shapes, employees,
account types).

:::example A stack done both ways, and why it matters
**Problem.** A web browser's "Back" button uses a stack of visited pages. A tester reports
that after some sequence of actions, Back goes to the wrong page. The history class was
written as `class History(list)`. What could have gone wrong, and how does composition
prevent it?

**Plan.** List what the inheriting version allows that a stack shouldn't, then rewrite it
with composition and see which mistakes become impossible.

**Solution.**

1. `History(list)` inherits `insert`, `remove`, `sort`, `reverse`, `extend`, item
   assignment and slicing. Any of them, called by any part of the browser's code, can
   reorder the history.
2. For example, a "remove duplicate pages" feature calling `history.remove(url)` deletes
   the **first** (oldest) occurrence, not the latest, shifting what Back returns.
3. The composed version offers only `visit(url)` and `back()`, so no other code *can*
   reorder the history:

```python run
class History:
    def __init__(self):
        self._pages = []

    def visit(self, url):
        if not self._pages or self._pages[-1] != url:   # reloading isn't a new visit
            self._pages.append(url)

    def back(self):
        if len(self._pages) < 2:
            return None                  # nowhere to go back to
        self._pages.pop()
        return self._pages[-1]

    def current(self):
        return self._pages[-1] if self._pages else None

h = History()
for url in ["home", "news", "news", "sport", "weather"]:
    h.visit(url)
print(h.back(), h.back(), h.back(), h.back())
print(h.current())
```

**Check.** Visits: home, news (the second news is a reload and is ignored), sport,
weather. Back goes to sport, news, home, then `None` because there's nowhere left. The
rule "only the most recent page can be removed" is now enforced by the class itself
rather than by everyone's good behaviour.
:::

## Swappable behaviour: the strategy pattern

Composition is not only for *data* parts. You can also give an object a part that decides
**how** it behaves. Suppose a bank has several interest schemes: none, a flat rate, or a
tiered rate that pays more on balances above a threshold. One option is a subclass per
scheme. But then a customer who switches scheme must become a different kind of account,
and a savings account with tiered interest needs yet another subclass. Instead, give the
account an **interest policy** object:

```python run
class NoInterest:
    def interest(self, balance):
        return 0

class FlatRate:
    def __init__(self, rate):
        self.rate = rate
    def interest(self, balance):
        return balance * self.rate

class Tiered:
    """rate1 on the first `threshold`, rate2 on anything above it."""
    def __init__(self, threshold, rate1, rate2):
        self.threshold, self.rate1, self.rate2 = threshold, rate1, rate2
    def interest(self, balance):
        low = min(balance, self.threshold)
        high = max(balance - self.threshold, 0)
        return low * self.rate1 + high * self.rate2


class Account:
    def __init__(self, owner, balance, policy):
        self.owner = owner
        self.balance = balance
        self.policy = policy             # HAS an interest policy

    def month_end(self):
        earned = round(self.policy.interest(self.balance), 2)
        self.balance += earned
        return earned


acct = Account("Ada", 15000, FlatRate(0.01))
print(acct.month_end(), acct.balance)
acct.policy = Tiered(10000, 0.005, 0.02)   # switch scheme: same account object
print(acct.month_end(), acct.balance)
acct.policy = NoInterest()
print(acct.month_end(), acct.balance)
```

Each policy class has the same method, `interest(balance)`, so the account can use any
of them without knowing which (polymorphism again, this time through composition). A
new scheme is a new small class; `Account` never changes. This design is known as the
**strategy pattern**: an object delegates one decision to a replaceable "strategy"
object.

In Python a strategy can even be a plain **function**, because functions are objects you
can store and pass around. You already know this: `sorted(words, key=len)` passes the
function `len` as the strategy for comparing. For a strategy with no settings of its own,
a function is the simplest choice; for one with settings (a rate, a threshold), a small
class keeps them together.

## Who should do what? Responsibilities

The hardest part of object-oriented design is not syntax; it is deciding **which class
should do which job**. A few guidelines help.

**Give each job to the object that has the information.** If an order needs its total,
the order holds the line items, and each line item knows its price and quantity, so
`LineItem.total()` and `Order.total()` are the natural places. Code like this, outside
both classes, is a warning sign:

```python
# reaching into objects to do their work for them
total = 0
for item in order.items:
    total += item.product.price * item.quantity
```

It knows too much about how orders and items are built. Move the work to where the data
lives, and the outside code just says `order.total()`. This principle is often put as
**"tell, don't ask"**: tell an object what you want done, instead of asking for its data
and doing the work yourself.

**Aim for high cohesion and low coupling.** These two words come up in every software
design book:

* **Cohesion** is how closely the parts of one class belong together. A class with high
  cohesion has one clear job (`Inventory` tracks stock), and all its methods serve it. A
  class called `Manager` or `Utils` with thirty unrelated methods has low cohesion.
* **Coupling** is how much one class depends on the details of another. Low coupling means
  a class uses only the public methods of its parts, so you can change one class without
  breaking others. Code like `bank.accounts[3]._history[-1].amount` couples the caller to
  four classes' insides at once.

A practical rule against coupling is the **Law of Demeter**, sometimes summarised as
"only talk to your immediate friends": a method should call methods of `self`, its
parameters, objects it creates and its own attributes, not of objects returned by *their*
methods. A long chain of dots is a hint that a method is missing somewhere.

:::tip CRC cards
A low-tech design tool from Kent Beck and Ward Cunningham (1989): for each candidate class
take an index card and write its **C**lass name, its **R**esponsibilities (what it knows
and does) and its **C**ollaborators (which other classes it works with). Walk through
a scenario ("a customer orders two books") by moving the cards around. If one card
overflows with responsibilities, split it; if a card has none, merge it into another.
:::

**Don't store what you can compute.** If an order stored `self.total` *and* the line
items, every change to an item would have to remember to update the total, and one day
someone would forget. Computing `total()` from the items when asked means the two can
never disagree. Store a computed value only when computing it is genuinely too slow, and
then update it in exactly one place.

:::example A shopping cart
**Problem.** Design and build a cart for an online shop. Products have a name and a unit
price. A cart holds line items (a product and a quantity); adding a product already in
the cart increases its quantity; the cart can report its total, optionally with a
discount; and the discount rules may change (none, a percentage off, or "buy 3 pay for
2" on one product).

**Plan.** Use CRC thinking.

| Class | Responsibilities | Collaborators |
|---|---|---|
| `Product` | know name and price | (none) |
| `LineItem` | know product and quantity; compute its own total | `Product` |
| `Cart` | add and remove products; compute the total; apply the discount | `LineItem`, discount |
| discount (a strategy) | given the cart's items, say how much to take off | `LineItem` |

**Solution.**

1. `Product` and `LineItem` are small; `LineItem.total()` is price times quantity.
2. `Cart` keeps a dictionary from product name to `LineItem`, so adding merges.
3. `Cart.total()` sums the items and subtracts what the discount strategy returns.
4. Discounts are functions taking the list of items and returning an amount off.

```python run
class Product:
    def __init__(self, name, price):
        self.name, self.price = name, price


class LineItem:
    def __init__(self, product, quantity):
        self.product, self.quantity = product, quantity

    def total(self):
        return self.product.price * self.quantity


def no_discount(items):
    return 0

def percent_off(p):
    def discount(items):
        return sum(i.total() for i in items) * p / 100
    return discount

def three_for_two(name):
    def discount(items):
        for i in items:
            if i.product.name == name:
                return (i.quantity // 3) * i.product.price
        return 0
    return discount


class Cart:
    def __init__(self, discount=no_discount):
        self._items = {}
        self.discount = discount

    def add(self, product, quantity=1):
        if product.name in self._items:
            self._items[product.name].quantity += quantity
        else:
            self._items[product.name] = LineItem(product, quantity)

    def remove(self, name):
        del self._items[name]

    def subtotal(self):
        return sum(i.total() for i in self._items.values())

    def total(self):
        return self.subtotal() - self.discount(list(self._items.values()))


tea = Product("tea", 4.0)
mug = Product("mug", 9.0)
cart = Cart()
cart.add(tea, 2)
cart.add(mug)
cart.add(tea)                          # merges: tea quantity becomes 3
print(cart.subtotal(), cart.total())
cart.discount = percent_off(10)
print(cart.total())
cart.discount = three_for_two("tea")
print(cart.total())
```

**Check.** Three teas at 4 and one mug at 9 cost 21. Ten per cent off gives 18.9.
"Three for two" on tea takes off one tea, 4, giving 17. The outside code never reaches
into the items; it tells the cart what to do. `percent_off(10)` is a function that
*returns* a discount function remembering `p`; such remembered-value functions
(**closures**) are covered in *Python in depth*, and here you only need to use them.
:::

## Keeping several objects consistent

Composition creates relationships between objects, and some relationships go **both
ways**. In a library, a member holds a list of books, and each book records who holds
it. These two facts must always agree. If one method updates the member and a different
method updates the book, sooner or later one of them is called without the other.

The cure is to make **one** object responsible for the relationship, and to change both
sides in one method, after checking everything first:

```python run
class Book:
    def __init__(self, title):
        self.title = title
        self.holder = None              # None means "on the shelf"


class Member:
    def __init__(self, name, limit=2):
        self.name, self.limit = name, limit
        self.books = []


class Library:
    """The only code that changes Book.holder or Member.books."""
    def __init__(self):
        self.books = {}
        self.members = {}

    def add_book(self, title):
        self.books[title] = Book(title)

    def join(self, name):
        self.members[name] = Member(name)

    def lend(self, title, name):
        book, member = self.books[title], self.members[name]
        if book.holder is not None:
            raise ValueError(f"{title} is on loan to {book.holder.name}")
        if len(member.books) >= member.limit:
            raise ValueError(f"{name} has reached the limit")
        book.holder = member            # update both sides, together
        member.books.append(book)

    def give_back(self, title):
        book = self.books[title]
        if book.holder is None:
            raise ValueError(f"{title} is not on loan")
        book.holder.books.remove(book)
        book.holder = None

    def check(self):
        """Verify the two-way invariant; useful in tests."""
        for b in self.books.values():
            if b.holder is not None:
                assert b in b.holder.books
        for m in self.members.values():
            for b in m.books:
                assert b.holder is m
        return True


lib = Library()
for t in ["Dune", "Emma", "Ulysses"]:
    lib.add_book(t)
lib.join("Ada"); lib.join("Bo")
lib.lend("Dune", "Ada")
lib.lend("Emma", "Ada")
for attempt in [("Dune", "Bo"), ("Ulysses", "Ada")]:
    try:
        lib.lend(*attempt)
    except ValueError as e:
        print("refused:", e)
lib.give_back("Dune")
lib.lend("Dune", "Bo")
print({m.name: [b.title for b in m.books] for m in lib.members.values()})
print("consistent:", lib.check())
```

The `check` method is worth copying into your own designs: a method that tests every
invariant lets your tests call it after each operation and catch an inconsistency the
moment it appears, instead of three steps later.

:::warning Common mistakes in object design
1. **Inheriting to reuse code** where the relationship is "has a" (`Stack(list)`,
   `Car(Engine)`, `Bank(dict)`). The child inherits operations that break its rules.
2. **Reaching through objects**: `order.items[0].product.price` from outside. Add a method
   to the class that owns the data and *tell* it what you want.
3. **God classes**: one class that does everything (`Game` with a hundred methods for
   drawing, scoring, saving and networking). Split it by responsibility.
4. **Storing derived data** (a total, a count) next to the data it comes from, then
   forgetting to update it. Compute it on demand.
5. **Updating two-sided relationships in two places.** Make one method change both sides,
   after all its checks.
6. **Exposing the parts**: returning an internal list lets callers change it behind the
   object's back. Return a copy, or offer methods instead.
7. **Making a subclass for every variation** (`TieredSavingsAccount`,
   `FlatSavingsAccount`, `TieredCurrentAccount`, ...). When behaviours vary independently,
   compose them as strategies instead of multiplying subclasses.
:::

:::quiz Quick check
- q: "Which relationships are better modelled with composition than inheritance? Select all that apply."
  type: multi
  options: ["A `Car` and its `Engine`", "A `Playlist` and the list of songs it keeps", "A `Circle` and `Shape`", "An `Order` and its `LineItem`s"]
  answer: [A, B, D]
  solution: |
    1. A car **has** an engine (A); a playlist **has** a list of songs (B); an order **has** line items (D). These are "has a" relationships, so composition fits.
    2. A circle **is a** shape and keeps all of a shape's promises (C), the classic case for inheritance with polymorphism.
- q: "Why is `class Stack(list)` a poor design?"
  options: ["Subclassing built-in types is a `SyntaxError`", "The stack inherits methods such as `insert` and `sort` that break last-in, first-out", "It makes `push` slower", "Lists cannot be used inside classes"]
  answer: B
  solution: |
    1. Inheriting from `list` gives the stack every list method, and any code can call them.
    2. `insert(0, x)`, `sort()` or `s[0] = x` change the order or the bottom of the stack, breaking the rule the class exists to keep.
    3. A is false: subclassing `list` is legal. C is false: speed is the same. D is false: the composed version keeps a list inside.
- q: "In the strategy pattern, what does the account hold?"
  options: ["A subclass for every interest scheme", "An object (or function) that computes the interest, which can be replaced", "A copy of every interest formula", "A flag `scheme = \"tiered\"` checked with `if`/`elif`"]
  answer: B
  solution: |
    1. The strategy pattern delegates one decision to a replaceable part.
    2. The account stores a policy object with an `interest(balance)` method and calls it, without knowing which policy it is.
    3. A is the subclass explosion the pattern avoids; C and D put every scheme inside the account, so adding a scheme means editing `Account`.
- q: "Which line most clearly breaks the Law of Demeter (\"only talk to your immediate friends\")?"
  options: ["`self.engine.start()` inside `Car`", "`cart.total()`", "`bank.accounts[\"ada\"].history[-1].amount` in a report function", "`len(self._items)` inside `Stack`"]
  answer: C
  solution: |
    1. A method may call methods of its own attributes (A: the car's engine), of objects it is given (B) and of built-ins on its own data (D).
    2. C reaches from the bank, into its accounts, into one account's history, into one transaction: it depends on the insides of three classes. If any of them changes, the report breaks.
    3. Better: ask the bank or account a question directly, such as `bank.last_amount("ada")`.
:::

## Exercises

:::exercise [easy] A queue by composition
Write a class `Queue` (first in, first out) that **has** a list rather than inheriting
from one. It needs `enqueue(item)`, `dequeue()` (remove and return the oldest item; raise
`IndexError` if empty), `__len__` and `__repr__` giving `Queue(['a', 'b'])`. It must not
offer list methods such as `insert`.

```python starter
class Queue:
    # your code here
    pass
```

```python tests
q = Queue()
q.enqueue("a"); q.enqueue("b"); q.enqueue("c")
assert len(q) == 3 and repr(q) == "Queue(['a', 'b', 'c'])", repr(q)
assert q.dequeue() == "a" and q.dequeue() == "b" and len(q) == 1
assert not hasattr(q, "insert") and not hasattr(q, "sort"), "Queue must not inherit from list"
q.dequeue()
try:
    q.dequeue()
    assert False, "dequeue from an empty queue should raise IndexError"
except IndexError:
    pass
assert not isinstance(Queue(), list)
```

:::solution
```python
class Queue:
    def __init__(self):
        self._items = []

    def enqueue(self, item):
        self._items.append(item)

    def dequeue(self):
        if not self._items:
            raise IndexError("dequeue from empty queue")
        return self._items.pop(0)

    def __len__(self):
        return len(self._items)

    def __repr__(self):
        return f"Queue({self._items!r})"
```
Only the four operations a queue needs are public. `pop(0)` removes from the front of
the list; for very long queues it gets slow, because every remaining item shifts along.
Because the list is hidden, you could later switch to the standard library's
`collections.deque` (fast at both ends) without changing any code that uses `Queue`.
:::
:::

:::exercise [easy] A torch with a battery
A `Battery(charge)` has a `charge` from 0 to 100 and a method `drain(n)` that reduces it
by `n` but never below 0. Write a class `Torch` that **has** a battery (passed to its
initialiser) and a method `shine()` that drains 10 from the battery and returns `"on"`,
or returns `"flat"` without draining if the charge is already 0. Add `replace_battery(b)`.

```python starter
class Battery:
    def __init__(self, charge=100):
        self.charge = charge

    def drain(self, n):
        self.charge = max(0, self.charge - n)

class Torch:
    # your code here
    pass
```

```python tests
t = Torch(Battery(25))
assert [t.shine(), t.shine(), t.shine(), t.shine()] == ["on", "on", "on", "flat"]
assert t.battery.charge == 0
t.replace_battery(Battery())
assert t.shine() == "on" and t.battery.charge == 90
b = Battery(50)
t1, t2 = Torch(b), Torch(Battery(50))
t1.shine()
assert b.charge == 40 and t2.battery.charge == 50
```

:::solution
```python
class Battery:
    def __init__(self, charge=100):
        self.charge = charge

    def drain(self, n):
        self.charge = max(0, self.charge - n)

class Torch:
    def __init__(self, battery):
        self.battery = battery

    def shine(self):
        if self.battery.charge == 0:
            return "flat"
        self.battery.drain(10)
        return "on"

    def replace_battery(self, battery):
        self.battery = battery
```
The torch delegates "how much charge is left" and "use some charge" to its battery, and
the battery enforces its own rule (never below 0). Swapping the battery is just
rebinding an attribute, which inheritance could not offer. The third shine drains the
last 5 (25 → 15 → 5 → 0), and the fourth finds it flat.
:::
:::

:::exercise [medium] Interest strategies
Write three strategy classes, each with a method `interest(balance)`:
`NoInterest` (always 0), `FlatRate(rate)` (`balance * rate`) and
`Capped(rate, cap)` (`balance * rate`, but never more than `cap`). Then write
`Account(balance, policy)` with `month_end()`, which adds the interest (rounded to 2
decimal places) to the balance and returns the amount added.

```python starter
# your strategy classes here

class Account:
    pass
```

```python tests
a = Account(1000, FlatRate(0.01))
assert a.month_end() == 10 and a.balance == 1010
a.policy = Capped(0.05, 20)
assert a.month_end() == 20 and a.balance == 1030, "capped at 20"
a.policy = NoInterest()
assert a.month_end() == 0 and a.balance == 1030
b = Account(100, Capped(0.05, 20))
assert b.month_end() == 5 and b.balance == 105
assert Account(333.33, FlatRate(0.001)).month_end() == 0.33
```

:::hint
`Account.month_end` should only say `self.policy.interest(self.balance)`; it must not
check which kind of policy it has. `min(...)` handles the cap.
:::

:::solution
```python
class NoInterest:
    def interest(self, balance):
        return 0

class FlatRate:
    def __init__(self, rate):
        self.rate = rate
    def interest(self, balance):
        return balance * self.rate

class Capped:
    def __init__(self, rate, cap):
        self.rate, self.cap = rate, cap
    def interest(self, balance):
        return min(balance * self.rate, self.cap)

class Account:
    def __init__(self, balance, policy):
        self.balance = balance
        self.policy = policy

    def month_end(self):
        earned = round(self.policy.interest(self.balance), 2)
        self.balance += earned
        return earned
```
`Account` depends only on the method name `interest`, so any object with that method
works, including ones written years later. Changing a customer's scheme is one
assignment, with no need to create a new kind of account.
:::
:::

:::exercise [medium] Choose the relationship
For each pair, say whether the first should **inherit from** the second, **have** one
(or several), or neither, and give a one-line reason.

1. `Teacher` and `Person`
2. `Classroom` and `Student`
3. `Matrix` and `list`
4. `ElectricCar` and `Car`
5. `Logger` and `File`
6. `Penguin` and `Bird`, where `Bird` has a method `fly()`

:::solution
1. **Inherit.** A teacher is a person and can be used wherever a person is expected.
2. **Has several.** A classroom contains students; a classroom is not a student.
3. **Has.** A matrix stores its numbers in lists, but inheriting from `list` would offer
   `append`, `insert` and `sort`, which make no sense for a fixed-shape matrix.
4. **Inherit** (probably). An electric car is a car. But if cars differ in several
   independent ways (power source, gearbox, body), composing a `Car` from an `Engine`
   strategy avoids a subclass for every combination.
5. **Has.** A logger writes to a file (or the screen, or the network); making it a part
   lets you swap the destination.
6. **Careful.** In biology a penguin is a bird, but if `Bird` promises `fly()`, a
   `Penguin` subclass can't keep that promise (Liskov again). Either move `fly` out of
   `Bird` into a `FlyingBird` subclass, or give birds a movement strategy.

The pattern: "is a, and keeps every promise" means inherit; "contains, uses, or might be
swapped" means compose.
:::
:::

:::exercise [hard] A cart with line items
Write `Product(name, price)`, `LineItem(product, quantity)` with `total()`, and
`Cart` with:

* `add(product, quantity=1)`: adds, merging with an existing line for the same product
  name;
* `remove(name, quantity)`: lowers the quantity, deleting the line if it reaches 0;
  raise `ValueError` if the product is not in the cart or `quantity` is larger than the
  amount in the cart;
* `total()`: the sum of the line totals, **computed** each time (not stored);
* `items()`: a list of `(name, quantity)` pairs in the order products were first added.

```python starter
class Product:
    def __init__(self, name, price):
        self.name, self.price = name, price

# your classes here
```

```python tests
tea, mug = Product("tea", 4.0), Product("mug", 9.5)
c = Cart()
c.add(tea, 2); c.add(mug); c.add(tea)
assert c.items() == [("tea", 3), ("mug", 1)], c.items()
assert c.total() == 21.5
c.remove("tea", 2)
assert c.items() == [("tea", 1), ("mug", 1)] and c.total() == 13.5
c.remove("tea", 1)
assert c.items() == [("mug", 1)]
for bad in [lambda: c.remove("tea", 1), lambda: c.remove("mug", 2)]:
    try:
        bad()
        assert False, "should raise ValueError"
    except ValueError:
        pass
assert c.items() == [("mug", 1)]
mug.price = 10.0
assert c.total() == 10.0, "total must be computed from current prices, not stored"
assert Cart().total() == 0 and Cart().items() == []
```

:::hint
Keep a dictionary from name to `LineItem`; Python dictionaries remember insertion
order, which gives `items()` the right order. `Cart.total()` sums `line.total()` over the
lines, and `LineItem.total()` multiplies its product's price by its quantity.
:::

:::solution
```python
class Product:
    def __init__(self, name, price):
        self.name, self.price = name, price


class LineItem:
    def __init__(self, product, quantity):
        self.product, self.quantity = product, quantity

    def total(self):
        return self.product.price * self.quantity


class Cart:
    def __init__(self):
        self._lines = {}

    def add(self, product, quantity=1):
        if product.name in self._lines:
            self._lines[product.name].quantity += quantity
        else:
            self._lines[product.name] = LineItem(product, quantity)

    def remove(self, name, quantity):
        line = self._lines.get(name)
        if line is None:
            raise ValueError(f"{name} is not in the cart")
        if quantity > line.quantity:
            raise ValueError(f"only {line.quantity} {name} in the cart")
        line.quantity -= quantity
        if line.quantity == 0:
            del self._lines[name]

    def total(self):
        return sum(line.total() for line in self._lines.values())

    def items(self):
        return [(name, line.quantity) for name, line in self._lines.items()]
```
Each class does the job it has the data for: a line item knows its own total; the cart
adds them up. Because the total is computed on demand from the current products, the
price change in the last test is reflected immediately; a stored total would have been
stale. The line items hold a **reference** to the product, not a copy of its price, which
is why the change shows. (A real shop would usually copy the price into the line item
when the item is ordered, precisely so that later price changes *don't* affect it: a
design decision worth making on purpose.)
:::
:::

:::exercise [hard] A calendar that refuses clashes
Write `Event(name, start, end)` (times are minutes since midnight, `start < end`, else
`ValueError`) with a method `overlaps(other)`, and a `Calendar` that **has** a list of
events with:

* `add(event)`: add it, or raise `ValueError` if it overlaps any existing event (events
  that merely touch, one ending at 600 and the next starting at 600, do not overlap);
* `events()`: the event names sorted by start time;
* `free(day_start, day_end)`: a list of `(start, end)` gaps between `day_start` and
  `day_end` not covered by any event, in order.

```python starter
class Event:
    pass

class Calendar:
    pass
```

```python tests
cal = Calendar()
cal.add(Event("lunch", 720, 780))
cal.add(Event("standup", 540, 555))
cal.add(Event("review", 600, 660))
assert cal.events() == ["standup", "review", "lunch"], cal.events()
try:
    cal.add(Event("clash", 650, 700))
    assert False, "650-700 overlaps review 600-660"
except ValueError:
    pass
cal.add(Event("touching", 660, 720))          # touches review and lunch: allowed
assert cal.free(480, 1020) == [(480, 540), (555, 600), (780, 1020)], cal.free(480, 1020)
assert Calendar().free(480, 1020) == [(480, 1020)]
try:
    Event("backwards", 700, 600)
    assert False, "start must be before end"
except ValueError:
    pass
assert Event("a", 0, 10).overlaps(Event("b", 9, 20)) and not Event("a", 0, 10).overlaps(Event("b", 10, 20))
```

:::hint
Two intervals overlap exactly when each starts before the other ends:
`self.start < other.end and other.start < self.end`. For `free`, walk the events in
start order, keeping a cursor that starts at `day_start`; whenever the next event
starts after the cursor, the gap from cursor to that start is free; then move the cursor
to the event's end.
:::

:::solution
```python
class Event:
    def __init__(self, name, start, end):
        if not start < end:
            raise ValueError("an event must start before it ends")
        self.name, self.start, self.end = name, start, end

    def overlaps(self, other):
        return self.start < other.end and other.start < self.end


class Calendar:
    def __init__(self):
        self._events = []

    def add(self, event):
        for e in self._events:
            if e.overlaps(event):
                raise ValueError(f"{event.name} clashes with {e.name}")
        self._events.append(event)

    def _sorted(self):
        return sorted(self._events, key=lambda e: e.start)

    def events(self):
        return [e.name for e in self._sorted()]

    def free(self, day_start, day_end):
        gaps = []
        cursor = day_start
        for e in self._sorted():
            if e.start > cursor:
                gaps.append((cursor, min(e.start, day_end)))
            cursor = max(cursor, e.end)
        if cursor < day_end:
            gaps.append((cursor, day_end))
        return [(a, b) for a, b in gaps if a < b]
```
The overlap test belongs to `Event`, because it is a question about two events' own
data, and `Calendar.add` uses it to keep its invariant "no two events overlap". With
strict `<` in `overlaps`, touching events are allowed. `free` is the classic **sweep**:
after sorting by start, a single pass with a cursor finds every gap. The final filter
drops empty or out-of-range gaps when events lie partly outside the day.
:::
:::

:::summary
- **Composition**: an object **has** other objects as attributes and **delegates** work to them. Parts can be swapped at run time.
- Use inheritance only for genuine "**is a**" relationships that keep all the parent's promises; otherwise compose. "Favour composition over inheritance" (*Design Patterns*, 1994).
- The **strategy pattern** makes behaviour swappable: hold an object (or function) that makes one decision, and call it without checking its type.
- Give each job to the object that **has the data** ("tell, don't ask"); aim for **high cohesion** (one job per class) and **low coupling** (use only public interfaces; avoid long chains of dots).
- **Compute derived values** instead of storing them, so they cannot go stale.
- Keep **two-sided relationships** consistent by changing both sides in one method, after all checks; a `check()` method that asserts the invariants makes testing easy.
:::
