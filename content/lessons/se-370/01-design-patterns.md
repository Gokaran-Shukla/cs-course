---
title: "Design patterns"
minutes: 85
objectives:
  - "Explain what a design pattern is: a named problem, a solution shape and its consequences"
  - "Apply Strategy, Observer, Adapter, Decorator, Factory/Registry, Command and State in Python, using functions where a class adds nothing"
  - "Recognise the forces that call for a pattern, and the cost a pattern adds"
  - "Refactor a growing conditional into a pattern in small, test-protected steps"
---

A notification service started life sending e-mail. Then someone added SMS, and fourteen
functions grew a branch `elif channel == "sms":`. Then came push notifications, and the
pull request touched fourteen places, missed two, and sent a customer's one-time code to
nobody. Every experienced engineer has seen this shape of problem, and so have the
generations before them. Rather than rediscover the solution each time, the profession has
given the recurring ones **names**: say "make each channel a Strategy and look them up in a
Registry" and a colleague knows the whole design in one sentence. This lesson teaches the
patterns you will meet most often in large codebases, how they look in Python, and, just as
important, when to leave them out.

## What a design pattern is

A **design pattern** is a reusable description of a solution to a problem that recurs in a
particular context. The idea comes from the architect Christopher Alexander, who catalogued
patterns for towns and buildings; in 1994 Erich Gamma, Richard Helm, Ralph Johnson and John
Vlissides (the "Gang of Four", **GoF**) published *Design Patterns*, a catalogue of 23
patterns for object-oriented software, one of this module's readings.

Each pattern in the book has four parts, and all four matter:

| Part | Question it answers |
|---|---|
| **name** | What do we call it, so we can talk about it? |
| **problem** | When does it apply? What forces pull against each other? |
| **solution** | What shape do the classes, objects or functions take? |
| **consequences** | What does it cost, and what does it buy? |

The GoF patterns fall into three families:

* **creational** patterns decide how objects are made (Factory Method, Abstract Factory,
  Builder, Prototype, Singleton);
* **structural** patterns decide how objects are composed (Adapter, Decorator, Facade,
  Composite, Proxy, Bridge, Flyweight);
* **behavioural** patterns decide how objects share work (Strategy, Observer, Command, State,
  Iterator, Template Method, Visitor, and others).

A pattern is not a piece of code you copy. It is a *design* you adapt. The book was written
for C++ and Smalltalk, and some of its machinery exists only to work around missing language
features. Peter Norvig pointed out in a 1996 talk that in languages with first-class
functions, most of the 23 patterns either become much simpler or disappear into the
language. Python's `for` loop *is* the Iterator pattern, a function *is* a one-method
Strategy, and `@functools.cache` *is* a Decorator. You will see both forms below: the class
form, because that is what large codebases and other languages use, and the lighter Python
form, which is often all you need.

Most patterns are applications of principles you met in se-270: **encapsulate what varies**
(information hiding, lesson 6), **program to an interface, not an implementation**
(dependency inversion, lesson 6), and **prefer composition to inheritance**.

## Strategy: interchangeable algorithms

**Problem.** A piece of code must perform one step in several different ways, and the set of
ways grows over time. A chain of `if`/`elif` on a "kind" string couples the caller to every
variant.

**Solution.** Put each variant behind one common interface and let the caller receive the
variant it should use. The variants are **strategies**; the code that uses one is the
**context**.

```python run
from typing import Protocol
from dataclasses import dataclass

@dataclass
class Order:
    subtotal: float
    items: int

class Pricing(Protocol):
    def total(self, order: Order) -> float: ...

class Regular:
    def total(self, order):
        return order.subtotal

class Percentage:
    def __init__(self, pct):
        self.pct = pct
    def total(self, order):
        return round(order.subtotal * (1 - self.pct / 100), 2)

class BulkDiscount:
    """10 or more items: 15 riyals off each item beyond the ninth."""
    def total(self, order):
        extra = max(0, order.items - 9)
        return order.subtotal - 15 * extra

def checkout(order: Order, pricing: Pricing) -> str:     # the context
    return f"{order.items} items, pay {pricing.total(order):.2f}"

order = Order(subtotal=600.0, items=12)
for strategy in (Regular(), Percentage(10), BulkDiscount()):
    print(type(strategy).__name__.ljust(12), checkout(order, strategy))
```

`checkout` never asks *which* pricing it has; a new rule is a new class, and nothing else
changes. That is the **open/closed principle**: open for extension, closed for modification.

In Python a strategy with a single method is just a function, and you can pass functions
around like any other value:

```python run
def regular(subtotal):
    return subtotal

def percentage(pct):
    return lambda subtotal: round(subtotal * (1 - pct / 100), 2)   # a closure remembers pct

def checkout(subtotal, pricing=regular):
    return pricing(subtotal)

print(checkout(200))
print(checkout(200, percentage(25)))
print(sorted(["pear", "Fig", "apple"], key=str.lower))   # key= is a Strategy too
```

Use the class form when a strategy has several methods, needs configuration you want to
inspect, or must be chosen by name from configuration; use a function otherwise.

## Observer: telling others that something happened

**Problem.** When something happens in one part of the system (an order is paid), several
other parts must react (send a receipt, update stock, record analytics), and the list keeps
growing. If the payment code calls each of them directly, it depends on all of them.

**Solution.** The **subject** keeps a list of **observers** (also called subscribers or
listeners) and notifies each one when an event happens. The subject knows only that
observers are callables; it does not know what they do. A shared **event bus** is the same
idea with event names, so publishers and subscribers do not even know about each other.

```python run
from collections import defaultdict

class EventBus:
    def __init__(self):
        self._handlers = defaultdict(list)

    def subscribe(self, event, handler):
        self._handlers[event].append(handler)
        return lambda: self._handlers[event].remove(handler)   # call this to unsubscribe

    def publish(self, event, **data):
        errors = []
        for handler in list(self._handlers[event]):            # copy: handlers may unsubscribe
            try:
                handler(**data)
            except Exception as e:                             # one bad observer must not stop the rest
                errors.append((handler.__name__, e))
        return errors

bus = EventBus()
stock = {"lamp": 5}

def send_receipt(order_id, item):
    print(f"receipt for order {order_id}")

def reduce_stock(order_id, item):
    stock[item] -= 1
    print(f"stock of {item} now {stock[item]}")

def flaky_analytics(order_id, item):
    raise ConnectionError("analytics service down")

bus.subscribe("order_paid", send_receipt)
bus.subscribe("order_paid", reduce_stock)
stop = bus.subscribe("order_paid", flaky_analytics)

print("errors:", bus.publish("order_paid", order_id=17, item="lamp"))
stop()                                                          # unsubscribe analytics
print("errors:", bus.publish("order_paid", order_id=18, item="lamp"))
```

Observer decouples the publisher from its consumers, which is why it underlies GUI toolkits,
spreadsheet recalculation and, at a larger scale, the event-driven architectures of the next
lesson. Its consequences are real, though:

* **Control flow becomes invisible.** Reading `publish("order_paid")` does not tell you what
  runs. Good naming and a way to list subscribers help.
* **Order and failure must be decided.** Should a failing observer stop the others? Above,
  it does not, but its error is reported, not swallowed.
* **Forgotten subscriptions leak.** An observer that is never unsubscribed keeps its object
  alive and keeps reacting after it should have stopped (the "lapsed listener" problem).

## Adapter and Decorator: wrapping objects

Both patterns wrap one object in another. They differ in *why*.

An **Adapter** converts the interface a class *has* into the interface its client *expects*.
You need one whenever you plug a third-party library into code that depends on your own
abstraction, which is exactly what se-270's dependency inversion asks you to do.

```python run
# Your code depends on this interface: charge(amount_in_riyals) -> receipt id (str)
class LegacyGateway:
    """A vendor library you cannot change: amounts in halalas, returns a dict."""
    def make_payment(self, halalas, currency_code):
        return {"status": "OK", "ref": f"TX-{halalas}-{currency_code}"}

class GatewayAdapter:
    def __init__(self, gateway):
        self._gateway = gateway
    def charge(self, riyals):
        result = self._gateway.make_payment(round(riyals * 100), "SAR")
        if result["status"] != "OK":
            raise RuntimeError(f"payment failed: {result}")
        return result["ref"]

def pay_invoice(payments, amount):            # client code: knows only .charge()
    return "paid, receipt " + payments.charge(amount)

print(pay_invoice(GatewayAdapter(LegacyGateway()), 49.95))
```

The adapter is the only place that knows about halalas and status dictionaries. If you
change vendor, you write a new adapter; `pay_invoice` and its tests stay as they are.

A **Decorator** keeps the *same* interface and adds behaviour around it: caching, logging,
retrying, timing, access control. Because the wrapper has the same interface, decorators
**stack**.

```python run
class SlowWeather:
    def __init__(self):
        self.calls = 0
    def temperature(self, city):
        self.calls += 1                        # imagine a 2-second network call
        return {"Riyadh": 31, "Dublin": 9}[city]

class Cached:
    def __init__(self, inner):
        self.inner, self.cache = inner, {}
    def temperature(self, city):
        if city not in self.cache:
            self.cache[city] = self.inner.temperature(city)
        return self.cache[city]

class Logged:
    def __init__(self, inner, log):
        self.inner, self.log = inner, log
    def temperature(self, city):
        value = self.inner.temperature(city)
        self.log.append(f"temperature({city!r}) -> {value}")
        return value

source, log = SlowWeather(), []
weather = Logged(Cached(source), log)          # stack: logging outside, caching inside
for city in ["Riyadh", "Dublin", "Riyadh", "Riyadh"]:
    weather.temperature(city)
print("real calls:", source.calls)
print("\n".join(log))
```

Python's `@decorator` syntax is the function-level version of the same idea: a function that
takes a function and returns a wrapped one with the same signature.

```python run
import functools

def retry(times):
    def wrap(func):
        @functools.wraps(func)                 # keep the name and docstring of func
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return func(*args, **kwargs)
                except ConnectionError as e:
                    print(f"  attempt {attempt} failed: {e}")
            raise ConnectionError(f"{func.__name__} failed {times} times")
        return wrapper
    return wrap

failures = iter([True, True, False])
@retry(times=3)
def fetch(key):
    if next(failures):
        raise ConnectionError("timeout")
    return f"value of {key}"

print(fetch("x"), "| name kept:", fetch.__name__)
```

## Creating objects: Factory, Registry and dependency injection

Somewhere, code must choose and build the concrete class. If that choice is scattered across
the codebase (`if kind == "sms": SmsSender(...)`), you are back to the fourteen-branch problem.
Creational patterns give it one home.

A **Factory** is a function or method whose job is to create objects, so callers do not name
concrete classes. A **Registry** is a factory that looks classes up by name in a dictionary,
and a decorator lets each class register itself. This is how plug-in systems work: test
runners find plug-ins, web frameworks find route handlers, and serialisation libraries find
formats this way.

```python run
SENDERS = {}

def register(name):
    def deco(cls):
        if name in SENDERS:
            raise ValueError(f"duplicate sender {name!r}")
        SENDERS[name] = cls
        return cls
    return deco

@register("email")
class EmailSender:
    def send(self, to, text):
        return f"mail to {to}: {text}"

@register("sms")
class SmsSender:
    def send(self, to, text):
        return f"SMS to {to}: {text[:20]}"

def make_sender(name):                          # the factory
    try:
        return SENDERS[name]()
    except KeyError:
        raise ValueError(f"unknown channel {name!r}; known: {sorted(SENDERS)}") from None

for channel in ["email", "sms"]:
    print(make_sender(channel).send("+966 5x", "Your code is 482193, valid 5 min"))
try:
    make_sender("fax")
except ValueError as e:
    print(e)
```

Adding push notifications is now one new class with `@register("push")`, and the rest of the
code is untouched.

The simplest creational technique of all is **dependency injection**: instead of a class
constructing its collaborators, it *receives* them, usually as constructor arguments. You
used it in se-270 when `make_booking` took a `store`. Injection is what makes the Strategy,
Adapter and Decorator examples above testable, because a test can pass a fake. Large
frameworks automate injection with containers; in most Python code, passing arguments is
enough.

:::aside Why the Singleton has a bad name
**Singleton** ensures a class has exactly one instance with a global access point. It is the
most criticised GoF pattern because it is a global variable in disguise: any code can reach
it, so dependencies become hidden, tests interfere with each other through shared state, and
"exactly one" often stops being true (two databases, one per test). In Python a module is
already a single instance; if you need one shared object, create it once at start-up and
inject it.
:::

:::example Untangle the notification service
**Problem.** Here is a small version of the service from the hook. Adding a channel means
editing both functions. Restructure it so a new channel is one new piece of code, without
changing behaviour.

```python
def format_message(channel, text):
    if channel == "email":
        return f"<p>{text}</p>"
    elif channel == "sms":
        return text[:160]

def cost(channel, text):
    if channel == "email":
        return 0.0
    elif channel == "sms":
        return 0.05 * (len(text) // 160 + 1)
```

**Plan.** The thing that varies is the channel, and two operations vary with it, so each
channel becomes a Strategy object with two methods. A Registry replaces the string tests. As
in se-270's refactoring lesson, pin the current behaviour with a characterisation test first.

**Solution.**

1. Record the old outputs for a few inputs (a long and a short text, both channels).
2. Create one class per channel with `format` and `cost` methods, copying each branch's body.
3. Register the classes by name and replace both functions by look-ups.
4. Run the characterisation test.

```python run
def old_format(channel, text):
    if channel == "email":
        return f"<p>{text}</p>"
    elif channel == "sms":
        return text[:160]

def old_cost(channel, text):
    if channel == "email":
        return 0.0
    elif channel == "sms":
        return 0.05 * (len(text) // 160 + 1)

CHANNELS = {}
def channel(name):
    def deco(cls):
        CHANNELS[name] = cls()
        return cls
    return deco

@channel("email")
class Email:
    def format(self, text): return f"<p>{text}</p>"
    def cost(self, text): return 0.0

@channel("sms")
class Sms:
    def format(self, text): return text[:160]
    def cost(self, text): return 0.05 * (len(text) // 160 + 1)

def format_message(name, text): return CHANNELS[name].format(text)
def cost(name, text): return CHANNELS[name].cost(text)

samples = ["hi", "x" * 400]
for name in ["email", "sms"]:
    for t in samples:
        assert format_message(name, t) == old_format(name, t)
        assert cost(name, t) == old_cost(name, t)
print("behaviour unchanged for", len(samples) * 2, "cases")

@channel("push")                                   # the new feature: one class, no edits elsewhere
class Push:
    def format(self, text): return text[:100]
    def cost(self, text): return 0.01
print(format_message("push", "Your parcel is out for delivery"), cost("push", "x"))
```

**Check.** The characterisation assertions pass, and the push channel was added without
touching `format_message` or `cost`. One improvement remains: the old functions silently
returned `None` for an unknown channel; the new ones raise `KeyError`. That is a behaviour
change, and a good one, but it should be a deliberate decision recorded in the pull request,
not an accident.
:::

## Command and State: behaviour as objects

**Command** turns a request into an object. Once an action is a value, you can queue it, log
it, send it to another machine, and, most famously, **undo** it: each command knows how to
apply itself and how to reverse itself. Editors, drawing programs and database migration
tools (lesson 4) are built on it.

**State** lets an object change its behaviour when its internal state changes, by delegating
to a state object or, in its lightest form, by consulting a **transition table**. It replaces
scattered checks such as `if self.status == "shipped" and ...` with one explicit description
of which transitions are legal. That table is also a specification you can review and test,
an idea lesson 3 develops.

```python run
TRANSITIONS = {                     # state -> {event: next state}
    "created":   {"pay": "paid", "cancel": "cancelled"},
    "paid":      {"ship": "shipped", "refund": "refunded"},
    "shipped":   {"deliver": "delivered"},
    "delivered": {}, "cancelled": {}, "refunded": {},
}

class Order:
    def __init__(self):
        self.state, self.history = "created", ["created"]
    def handle(self, event):
        allowed = TRANSITIONS[self.state]
        if event not in allowed:
            raise ValueError(f"cannot {event!r} an order that is {self.state!r}; "
                             f"allowed: {sorted(allowed)}")
        self.state = allowed[event]
        self.history.append(self.state)

o = Order()
for e in ["pay", "ship", "deliver"]:
    o.handle(e)
print(" -> ".join(o.history))
try:
    o.handle("refund")
except ValueError as err:
    print(err)
```

:::example Undo and redo with Command
**Problem.** A tiny text editor supports `insert(pos, text)` and `delete(pos, n)`. Users want
unlimited undo and redo.

**Plan.** Make each edit a command object with `do(doc)` and `undo(doc)`. Keep two stacks:
executing a new command pushes it on the undo stack and clears the redo stack; undo pops
from one stack to the other. Delete must remember the text it removed, or it cannot be
undone.

**Solution.**

1. `Insert.undo` deletes the same number of characters at the same position.
2. `Delete.do` saves the removed slice before removing it; `Delete.undo` puts it back.
3. The editor manages the stacks and never edits the document directly.

```python run
class Insert:
    def __init__(self, pos, text): self.pos, self.text = pos, text
    def do(self, doc): return doc[:self.pos] + self.text + doc[self.pos:]
    def undo(self, doc): return doc[:self.pos] + doc[self.pos + len(self.text):]

class Delete:
    def __init__(self, pos, n): self.pos, self.n, self.removed = pos, n, None
    def do(self, doc):
        self.removed = doc[self.pos:self.pos + self.n]
        return doc[:self.pos] + doc[self.pos + self.n:]
    def undo(self, doc): return doc[:self.pos] + self.removed + doc[self.pos:]

class Editor:
    def __init__(self): self.doc, self.undo_stack, self.redo_stack = "", [], []
    def run(self, cmd):
        self.doc = cmd.do(self.doc)
        self.undo_stack.append(cmd)
        self.redo_stack.clear()          # a new edit makes the old "future" invalid
    def undo(self):
        cmd = self.undo_stack.pop()
        self.doc = cmd.undo(self.doc)
        self.redo_stack.append(cmd)
    def redo(self):
        cmd = self.redo_stack.pop()
        self.doc = cmd.do(self.doc)
        self.undo_stack.append(cmd)

ed = Editor()
ed.run(Insert(0, "Hello world"))
ed.run(Insert(5, ","))
ed.run(Delete(6, 6))
print(repr(ed.doc))
ed.undo(); print(repr(ed.doc))
ed.undo(); print(repr(ed.doc))
ed.redo(); print(repr(ed.doc))
```

**Check.** The edits give `'Hello,'`; undoing the delete restores `'Hello, world'`; undoing
the comma gives `'Hello world'`; redo brings the comma back. Each undo exactly reverses its
command because each command stores what it needs to reverse itself.
:::

## When not to use a pattern

Patterns solve problems; without the problem, they are only cost. Each one adds names,
indirection and files that every future reader must understand. The se-270 smell of
**speculative generality** applies: a `PricingStrategyFactory` with one strategy, written
"in case we need more", makes the code harder to read today for a benefit that may never
arrive.

A good working rule is to let patterns **emerge through refactoring**: write the direct
code; when the second or third variant arrives and the conditional starts to repeat,
refactor towards the pattern with tests protecting you, as in the notification example.
Joshua Kerievsky's book *Refactoring to Patterns* is built on that idea.

| Symptom in the code | Pattern that usually helps |
|---|---|
| the same `if kind == ...` chain in several places | Strategy + Registry |
| one event must trigger a growing list of reactions | Observer / event bus |
| a third-party interface does not match yours | Adapter |
| caching, logging or retries tangled into business logic | Decorator |
| `status` checks scattered everywhere, illegal transitions possible | State / transition table |
| actions must be undone, queued, logged or replayed | Command |
| constructors calling `new` on concrete collaborators, untestable | dependency injection |

The opposite of a pattern is an **anti-pattern**: a common response to a problem that looks
attractive but has bad consequences. Examples you will meet: the **god object** (one class
that knows everything), **big ball of mud** (no visible structure at all), **golden hammer**
(using the pattern you just learnt for everything), and the **distributed monolith** of the
next lesson.

:::warning Common mistakes
1. **Pattern-first design.** Choosing patterns before understanding the problem produces
   layers of interfaces with one implementation each. Start from the forces, not the catalogue.
2. **Classes where a function would do.** In Python, a one-method Strategy or Command without
   state is usually just a function or a closure.
3. **Confusing Adapter and Decorator.** An adapter *changes* the interface; a decorator
   *keeps* it and adds behaviour. If your "decorator" has different method names, it is an
   adapter (or a Facade).
4. **Observers that fail silently, or stop the others.** Decide the policy, and report errors.
5. **Forgetting to unsubscribe.** Long-lived subjects keep short-lived observers alive.
6. **Mutable state in commands without saving what undo needs.** A `Delete` that does not
   record the deleted text cannot be undone.
7. **Singletons as a convenience.** Hidden global state makes tests order-dependent. Inject
   shared objects instead.
:::

:::quiz Quick check
- q: "A function computes shipping with an `if carrier == ...` chain, and the same chain appears in three other functions. Which pattern most directly removes the duplication?"
  options: ["Singleton", "Strategy, with the strategies looked up in a registry", "Observer", "Adapter"]
  answer: B
  solution: |
    1. What varies is the carrier, and several operations vary with it.
    2. Strategy puts each variant behind one interface; a registry replaces the string tests: **B**.
    3. A only controls the number of instances. C is for notifying many parties of an event. D converts an existing interface to a different one; nothing here has the wrong interface.
- q: "You wrap a data source in a class with the *same* methods that adds caching. Which pattern is this?"
  options: ["Adapter", "Decorator", "Factory", "Command"]
  answer: B
  solution: |
    1. Same interface, added behaviour, and it can be stacked with other wrappers: that is a **Decorator** (**B**).
    2. A Adapter changes the interface. C creates objects. D turns a request into an object.
- q: "Which are genuine costs of the Observer pattern? Select all that apply."
  type: multi
  options: ["It is harder to see what runs when an event is published", "Subscribers that are never removed can keep objects alive", "The publisher must import every subscriber's module", "A failing subscriber needs an explicit policy"]
  answer: [A, B, D]
  solution: |
    1. A: the call `publish("x")` does not reveal its handlers, so control flow is less visible.
    2. B: the lapsed-listener problem; a subject's list keeps references alive.
    3. D: you must decide whether one failure stops the rest and where errors go.
    4. C is false: removing that dependency is the whole point of the pattern.
    5. So **A, B and D**.
- q: "Why does a `Delete` command in an undo system store the text it removed?"
  options: ["To make `do` faster", "Because `undo` must put exactly that text back, and it cannot be recomputed from the document afterwards", "To support the Observer pattern", "It does not need to; undo can re-read the file"]
  answer: B
  solution: |
    1. After the deletion the removed characters are gone from the document.
    2. To reverse the command, it must remember them: **B**.
    3. A is unrelated to speed; C is unrelated; D is wrong because the document no longer contains the text.
:::

## Exercises

:::exercise [easy] Shipping strategies
Write three strategy *functions*, each taking a parcel weight in kilograms and returning a
cost: `standard(w)` costs `10 + 2 * w`; `express(w)` costs twice `standard(w)`; and
`free_over(limit)` returns a strategy that costs 0 when `w >= limit` and `standard(w)`
otherwise. Then write `quote(weight, strategy)` returning the cost rounded to 2 decimals.

```python starter
def standard(w):
    pass

def express(w):
    pass

def free_over(limit):
    pass

def quote(weight, strategy):
    pass
```

```python tests
assert quote(3, standard) == 16.0
assert quote(3, express) == 32.0
assert quote(5, free_over(5)) == 0, "at the limit, shipping is free"
assert quote(4.5, free_over(5)) == 19.0
assert quote(1.234, standard) == 12.47
assert callable(free_over(10)), "free_over must return a function"
```

:::solution
```python
def standard(w):
    return 10 + 2 * w

def express(w):
    return 2 * standard(w)

def free_over(limit):
    def strategy(w):
        return 0 if w >= limit else standard(w)
    return strategy

def quote(weight, strategy):
    return round(strategy(weight), 2)
```
Each strategy is a function with the same signature, so `quote` (the context) can use any of
them. `free_over` is a *factory of strategies*: it returns a closure that remembers `limit`.
No class is needed because each strategy has one operation and no state to inspect.
:::
:::

:::exercise [easy] An event bus
Write a class `Bus` with `subscribe(event, handler)`, `unsubscribe(event, handler)` and
`publish(event, payload)`. `publish` calls every handler of that event in subscription order
with `payload`, and returns the number of handlers called. Publishing an event nobody
subscribed to returns 0. Unsubscribing a handler that is not subscribed does nothing.

```python starter
class Bus:
    def __init__(self):
        pass
    def subscribe(self, event, handler):
        pass
    def unsubscribe(self, event, handler):
        pass
    def publish(self, event, payload):
        pass
```

```python tests
seen = []
b = Bus()
a = lambda p: seen.append(("a", p))
c = lambda p: seen.append(("c", p))
b.subscribe("paid", a)
b.subscribe("paid", c)
assert b.publish("paid", 1) == 2
assert seen == [("a", 1), ("c", 1)], "handlers run in subscription order"
b.unsubscribe("paid", a)
assert b.publish("paid", 2) == 1
assert seen[-1] == ("c", 2)
assert b.publish("nobody", 0) == 0
b.unsubscribe("paid", a)        # not subscribed any more: no error
b.unsubscribe("other", a)
```

:::solution
```python
class Bus:
    def __init__(self):
        self.handlers = {}
    def subscribe(self, event, handler):
        self.handlers.setdefault(event, []).append(handler)
    def unsubscribe(self, event, handler):
        hs = self.handlers.get(event, [])
        if handler in hs:
            hs.remove(handler)
    def publish(self, event, payload):
        hs = list(self.handlers.get(event, []))   # copy: a handler may unsubscribe itself
        for h in hs:
            h(payload)
        return len(hs)
```
A dictionary from event names to lists keeps the order of subscription. `publish` iterates
over a *copy* so that a handler that unsubscribes during the call does not make the loop skip
the next handler, a classic bug when you modify a list while iterating over it.
:::
:::

:::exercise [medium] Adapt three sensors
Your monitoring code expects objects with a method `celsius()` returning a float. You have
three vendor classes (given in the starter) with different interfaces. Write adapters
`FahrenheitAdapter`, `KelvinAdapter` and `TextAdapter` so that each wrapped sensor offers
`celsius()`, and a function `average(sensors)` that returns the mean Celsius reading rounded
to 1 decimal.

```python starter
class FahrenheitProbe:
    def __init__(self, f): self.f = f
    def read_f(self): return self.f

class KelvinChip:
    def __init__(self, k): self.k = k
    def get(self): return {"unit": "K", "value": self.k}

class SerialSensor:
    def __init__(self, line): self.line = line
    def readline(self): return self.line          # e.g. "TEMP=21.5C"

class FahrenheitAdapter:
    pass

class KelvinAdapter:
    pass

class TextAdapter:
    pass

def average(sensors):
    pass
```

```python tests
f = FahrenheitAdapter(FahrenheitProbe(212))
k = KelvinAdapter(KelvinChip(273.15))
t = TextAdapter(SerialSensor("TEMP=21.5C"))
assert abs(f.celsius() - 100) < 1e-9
assert abs(k.celsius()) < 1e-9
assert t.celsius() == 21.5
assert average([f, k, t]) == 40.5
assert TextAdapter(SerialSensor("TEMP=-3C")).celsius() == -3.0
```

:::hint
Each adapter stores the wrapped object in `__init__` and implements `celsius()` by calling
the vendor method and converting. For the text sensor, strip the `TEMP=` prefix and the `C`
suffix before `float`.
:::

:::solution
```python
class FahrenheitProbe:
    def __init__(self, f): self.f = f
    def read_f(self): return self.f

class KelvinChip:
    def __init__(self, k): self.k = k
    def get(self): return {"unit": "K", "value": self.k}

class SerialSensor:
    def __init__(self, line): self.line = line
    def readline(self): return self.line

class FahrenheitAdapter:
    def __init__(self, probe): self.probe = probe
    def celsius(self): return (self.probe.read_f() - 32) * 5 / 9

class KelvinAdapter:
    def __init__(self, chip): self.chip = chip
    def celsius(self):
        reading = self.chip.get()
        if reading["unit"] != "K":
            raise ValueError(f"unexpected unit {reading['unit']}")
        return reading["value"] - 273.15

class TextAdapter:
    def __init__(self, sensor): self.sensor = sensor
    def celsius(self):
        line = self.sensor.readline().strip()
        if not (line.startswith("TEMP=") and line.endswith("C")):
            raise ValueError(f"cannot parse {line!r}")
        return float(line[len("TEMP="):-1])

def average(sensors):
    values = [s.celsius() for s in sensors]
    return round(sum(values) / len(values), 1)
```
`average` depends only on `celsius()`, so it works with any present or future sensor once an
adapter exists. Each adapter also checks its vendor's data (unit, line format) and fails
loudly; an adapter is the natural place for that validation, because it is the one place that
knows the foreign format.
:::
:::

:::exercise [medium] A memoising decorator that counts
Write a function decorator `memo` that caches results by positional arguments and adds two
attributes to the wrapped function: `hits` and `misses`, the number of cached and uncached
calls. The wrapped function must keep its original `__name__`. Also give it a method-like
attribute `clear()` that empties the cache and resets both counters.

```python starter
import functools

def memo(func):
    pass
```

```python tests
@memo
def square(x):
    """Return x squared."""
    return x * x

assert square(3) == 9 and square(3) == 9 and square(4) == 16
assert (square.hits, square.misses) == (1, 2)
assert square.__name__ == "square" and square.__doc__ == "Return x squared."
square.clear()
assert (square.hits, square.misses) == (0, 0)
square(3)
assert square.misses == 1

calls = []
@memo
def fib(n):
    calls.append(n)
    return n if n < 2 else fib(n - 1) + fib(n - 2)
assert fib(30) == 832040
assert len(calls) == 31, "each n from 0 to 30 should be computed once"
```

:::hint
Inside `memo`, create a dictionary `cache` and a wrapper decorated with
`@functools.wraps(func)`. Function objects can carry attributes: set `wrapper.hits = 0`
after defining it, and update them inside the wrapper with `wrapper.hits += 1`.
:::

:::solution
```python
import functools

def memo(func):
    cache = {}

    @functools.wraps(func)
    def wrapper(*args):
        if args in cache:
            wrapper.hits += 1
            return cache[args]
        wrapper.misses += 1
        result = func(*args)
        cache[args] = result
        return result

    def clear():
        cache.clear()
        wrapper.hits = wrapper.misses = 0

    wrapper.hits = wrapper.misses = 0
    wrapper.clear = clear
    return wrapper
```
The cache lives in the enclosing function's scope, so each decorated function gets its own.
`functools.wraps` copies `__name__`, `__doc__` and other metadata, so tools and error
messages still show the real function. Recursive calls in `fib` go through the module-level
name `fib`, which is now the wrapper, so every sub-result is cached and each `n` is computed
once. The standard library's `functools.lru_cache` does the same with a size limit and a
`cache_info()` method.
:::
:::

:::exercise [hard] Undo, redo and macros
Build a bank-account command system. `Deposit(amount)` and `Withdraw(amount)` are commands
with `do(account)` and `undo(account)`, where `account` is a dict with key `"balance"`.
`Withdraw.do` raises `ValueError` if the balance would go negative (and changes nothing).
`Macro(commands)` is a command that runs several commands in order and undoes them in
reverse; if one of them fails, the macro undoes the ones already done and re-raises, so the
account is unchanged. Finally `History` has `run(cmd)`, `undo()` and `redo()`, where `run`
clears the redo stack and `undo`/`redo` raise `IndexError` when there is nothing to undo or
redo.

```python starter
class Deposit:
    pass

class Withdraw:
    pass

class Macro:
    pass

class History:
    def __init__(self, account):
        self.account = account
```

```python tests
acc = {"balance": 100}
h = History(acc)
h.run(Deposit(50))
h.run(Withdraw(30))
assert acc["balance"] == 120
h.undo(); assert acc["balance"] == 150
h.redo(); assert acc["balance"] == 120
try:
    h.run(Macro([Withdraw(100), Withdraw(100)]))
    assert False, "the macro should fail"
except ValueError:
    pass
assert acc["balance"] == 120, "a failed macro must leave the account unchanged"
h.run(Macro([Deposit(10), Withdraw(5)]))
assert acc["balance"] == 125
h.undo(); assert acc["balance"] == 120
h.undo(); h.undo()
assert acc["balance"] == 100
try:
    h.undo(); assert False
except IndexError:
    pass
h.redo(); assert acc["balance"] == 150
h.run(Deposit(1))
try:
    h.redo(); assert False, "run() must clear the redo stack"
except IndexError:
    pass
```

:::hint
In `Macro.do`, keep a list of commands that succeeded. Wrap each `do` in `try`; on failure,
undo the succeeded ones in reverse order and `raise`. `History.run` should push the command
only if `do` succeeded, so let the exception propagate *before* pushing.
:::

:::solution
```python
class Deposit:
    def __init__(self, amount): self.amount = amount
    def do(self, account): account["balance"] += self.amount
    def undo(self, account): account["balance"] -= self.amount

class Withdraw:
    def __init__(self, amount): self.amount = amount
    def do(self, account):
        if account["balance"] < self.amount:
            raise ValueError("insufficient funds")
        account["balance"] -= self.amount
    def undo(self, account): account["balance"] += self.amount

class Macro:
    def __init__(self, commands): self.commands = list(commands)
    def do(self, account):
        done = []
        try:
            for cmd in self.commands:
                cmd.do(account)
                done.append(cmd)
        except Exception:
            for cmd in reversed(done):
                cmd.undo(account)
            raise
    def undo(self, account):
        for cmd in reversed(self.commands):
            cmd.undo(account)

class History:
    def __init__(self, account):
        self.account, self.undo_stack, self.redo_stack = account, [], []
    def run(self, cmd):
        cmd.do(self.account)              # if this raises, nothing is recorded
        self.undo_stack.append(cmd)
        self.redo_stack.clear()
    def undo(self):
        if not self.undo_stack:
            raise IndexError("nothing to undo")
        cmd = self.undo_stack.pop()
        cmd.undo(self.account)
        self.redo_stack.append(cmd)
    def redo(self):
        if not self.redo_stack:
            raise IndexError("nothing to redo")
        cmd = self.redo_stack.pop()
        cmd.do(self.account)
        self.undo_stack.append(cmd)
```
`Macro` is the **Composite** pattern applied to commands: a group of commands is itself a
command, so `History` treats it like any other. Its all-or-nothing `do` is a tiny
**transaction**: on failure it compensates by undoing completed steps in reverse order. That
"compensating action" idea reappears at the scale of whole services as the *saga* pattern in
distributed systems.
:::
:::

:::exercise [hard] A checked state machine
Write a class `Machine(transitions, start)` where `transitions` is a dict `state -> {event:
next_state}`. It has `fire(event)` (raises `ValueError` naming the state and event if not
allowed), a property-like attribute `state`, and `on_enter(state, callback)` registering an
observer called with `(old_state, new_state)` whenever the machine *enters* that state.
Also write a function `unreachable(transitions, start)` returning the sorted list of states
that can never be reached from `start`, and `dead_ends(transitions)` returning the sorted
list of states that have no outgoing events (the final states).

```python starter
class Machine:
    def __init__(self, transitions, start):
        pass

def unreachable(transitions, start):
    pass

def dead_ends(transitions):
    pass
```

```python tests
T = {"draft": {"submit": "review"},
     "review": {"approve": "published", "reject": "draft"},
     "published": {"archive": "archived"},
     "archived": {},
     "orphan": {"x": "draft"}}
m = Machine(T, "draft")
log = []
m.on_enter("published", lambda old, new: log.append((old, new)))
m.fire("submit"); m.fire("reject"); m.fire("submit"); m.fire("approve")
assert m.state == "published"
assert log == [("review", "published")]
try:
    m.fire("submit"); assert False
except ValueError as e:
    assert "published" in str(e) and "submit" in str(e)
assert m.state == "published", "a refused event must not change the state"
assert unreachable(T, "draft") == ["orphan"]
assert dead_ends(T) == ["archived"]
```

:::hint
Reachability is a graph search: start with `{start}`, and repeatedly add the targets of the
events of states you have reached (breadth-first search with a queue, or depth-first with a
stack). Keep observers in a dict `state -> list of callbacks`.
:::

:::solution
```python
from collections import deque

class Machine:
    def __init__(self, transitions, start):
        self.transitions = transitions
        self.state = start
        self.observers = {}
    def on_enter(self, state, callback):
        self.observers.setdefault(state, []).append(callback)
    def fire(self, event):
        allowed = self.transitions.get(self.state, {})
        if event not in allowed:
            raise ValueError(f"event {event!r} not allowed in state {self.state!r}")
        old, self.state = self.state, allowed[event]
        for cb in self.observers.get(self.state, []):
            cb(old, self.state)

def unreachable(transitions, start):
    seen, queue = {start}, deque([start])
    while queue:
        s = queue.popleft()
        for nxt in transitions.get(s, {}).values():
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return sorted(set(transitions) - seen)

def dead_ends(transitions):
    return sorted(s for s, events in transitions.items() if not events)
```
Because the behaviour lives in a *table*, you can analyse it as data: an unreachable state is
dead code (or a missing transition), and a dead end that is not meant to be final is a bug
where an order gets stuck forever. Checking a design by exploring its states is the core of
model checking, which lesson 3 develops. The observer hook shows how patterns combine: State
decides *what* happens, Observer tells others *that* it happened.
:::
:::

:::summary
- A **design pattern** is a named, reusable solution to a recurring problem, described by its
  problem, solution shape and consequences; the GoF catalogue groups 23 into creational,
  structural and behavioural families.
- **Strategy** puts interchangeable algorithms behind one interface; in Python a one-method
  strategy is often just a function.
- **Observer** lets a subject notify a changing set of subscribers; decide the failure policy
  and remember to unsubscribe.
- **Adapter** changes an interface to the one clients expect; **Decorator** keeps the interface
  and adds behaviour, and decorators stack.
- **Factory/Registry** gives object creation one home; **dependency injection** passes
  collaborators in, which makes code testable.
- **Command** turns actions into objects that can be undone, queued and logged; **State**
  replaces scattered status checks with an explicit transition table.
- Patterns cost indirection. Let them emerge by refactoring when the forces appear, and avoid
  Singletons and pattern-first design.
:::
