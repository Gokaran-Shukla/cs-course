---
title: "Why objects? Bundling data and behaviour"
minutes: 50
objectives:
  - "Explain the problems that appear when related data and the functions that use it are kept apart"
  - "Recognise that every Python value is an object with a type, data and methods"
  - "Read and write a first small class with `__init__`, attributes and methods"
  - "Describe a problem in terms of objects: their state, their behaviour and their invariants"
---

Here is a small program that keeps the bank balances of three people. Read it, run it,
and look for the bug:

```python run
names = ["Chen", "Amira", "Ben"]
balances = [300.0, 120.0, 45.5]

def withdraw(name, amount):
    i = names.index(name)
    balances[i] -= amount

names.sort()                 # someone tidies the names into order...
withdraw("Ben", 50)
print(list(zip(names, balances)))
```

Ben had 45.50 and asked to take out 50. Two things went wrong. First, nothing checks
whether Ben can afford it: without the sort, Ben's balance would simply have gone negative.
Second, and worse, `names.sort()` reordered the names but not the balances, so after the
sort they no longer line up: the program now thinks Amira has Chen's 300, and the 50 came
out of the 120 that really belonged to Amira. Nothing in the program says that `names[i]`
and `balances[i]` belong together, and nothing says a balance may not go below zero.
Every real program has data like this: pieces that belong together and rules they must
obey. This lesson is about the idea that
fixes both problems at once, **objects**: bundles of data together with the operations
that are allowed on it.

## The problem: data and rules that drift apart

The program above stores one account in two places: a name in one list and a balance at
the same position in another. These are called **parallel lists**, and they are fragile
for three reasons.

1. **The link is invisible.** Only the programmer knows that position 1 in `names` goes
   with position 1 in `balances`. Sorting, inserting or deleting in one list and not the
   other silently breaks the link.
2. **The rules are not enforced.** A bank's rule "a balance is never negative" lives only
   in the programmer's head. Any line anywhere can write `balances[2] = -1000`.
3. **The code is scattered.** Functions that work on accounts are mixed in with everything
   else. To understand what can happen to an account, you have to read the whole program.

You already know the first fix from the module *Collections*: keep each account's data
together in **one** value, such as a dictionary. A dictionary used to hold the fields
of one thing is called a **record**.

```python run
accounts = [
    {"owner": "Amira", "balance": 120.0},
    {"owner": "Ben", "balance": 45.5},
    {"owner": "Chen", "balance": 300.0},
]

def withdraw(account, amount):
    if amount <= 0 or amount > account["balance"]:
        return False                     # refuse, and report that we refused
    account["balance"] -= amount
    return True

accounts.sort(key=lambda a: a["owner"], reverse=True)   # sorting can't break anything now
ben = accounts[1]
print(withdraw(ben, 50))     # refused: not enough money
print(withdraw(ben, 20))     # allowed
print(accounts)
```

That is much better. Sorting now moves whole records, so the owner and the balance can
never come apart, and `withdraw` checks the rule. But two weaknesses remain:

```python run
acct = {"owner": "Dana", "balance": 10.0}
acct["balance"] = -500          # nothing stops anyone bypassing withdraw()
acct["balence"] = 99            # a typo silently creates a NEW key
print(acct)
```

The rule is enforced only if everyone remembers to call `withdraw` instead of changing
the dictionary directly, and a misspelt key does not cause an error; it quietly adds a
field nobody will ever read. The data and the functions that guard it are still two
separate things that happen to be used together.

## You have been using objects all along

Before building our own, notice that Python already works this way. Every value in
Python is an **object**: a thing in memory that has

* a **type**, which says what kind of thing it is (`type(x)` tells you),
* **data**, sometimes called its **state** (the characters of a string, the items of a list),
* **methods**: functions that belong to the type and work on that object's data.

You call a method with a dot: `value.method(arguments)`.

```python run
word = "objects"
print(type(word), word.upper(), word.count("o"))

scores = [70, 95, 82]
scores.append(60)
print(type(scores), scores, scores.index(95))

ages = {"Ada": 36}
print(type(ages), ages.get("Ada"), ages.get("Alan", "unknown"))
```

Look at what you never had to do. You never wrote `list_append(scores, 60)` and then
worried about passing the wrong kind of value. The list carries its own operations with
it; `append` can only be applied to a list; and you cannot reach inside a list and break
it, for example by making its length disagree with its contents. The people who wrote
`list` decided which operations exist, and those operations keep the list consistent.

That is exactly what we want for bank accounts. Python lets you create a new type of
your own, with its own methods, using a **class**.

:::note Methods are just functions attached to a type
`word.upper()` means "call the `upper` function that belongs to the `str` type, applied
to `word`". You can even write it the long way: `str.upper(word)` gives the same result.
Keep this in mind: in the next lesson it explains the mysterious `self` parameter.
:::

## A first class

Here is the bank account again, as a class. Don't worry about every detail yet; the next
lesson explains each piece carefully. Read it for its shape.

```python run
class Account:
    def __init__(self, owner, balance=0.0):
        self.owner = owner
        self.balance = balance

    def deposit(self, amount):
        if amount <= 0:
            return False
        self.balance += amount
        return True

    def withdraw(self, amount):
        if amount <= 0 or amount > self.balance:
            return False
        self.balance -= amount
        return True

ben = Account("Ben", 45.5)       # make an account object
amira = Account("Amira", 120.0)  # and another, independent one

print(ben.withdraw(50))          # refused
print(ben.deposit(30))
print(ben.withdraw(50))          # now allowed
print(ben.owner, ben.balance)
print(amira.owner, amira.balance)
print(type(ben))
```

The pieces, briefly:

| Code | What it is |
|---|---|
| `class Account:` | defines a new type called `Account` |
| `def __init__(self, ...)` | the **initialiser**: runs automatically when a new account is made, and sets up its data |
| `self.owner = owner` | stores a value in this particular account; `owner` is an **attribute** |
| `def deposit(self, amount)` | a **method**: a function that belongs to every `Account` |
| `Account("Ben", 45.5)` | calls the class to make a new object, an **instance** of `Account` |
| `ben.withdraw(50)` | calls the method on one particular account |

Inside the methods, `self` means "the account this method was called on". When you
write `ben.withdraw(50)`, `self` is `ben`; when you write `amira.withdraw(50)`, `self` is
`amira`. So one `withdraw` function serves every account, and each account keeps its own
balance.

Compare this with the dictionary version. The data (`owner`, `balance`) and the
behaviour (`deposit`, `withdraw`) are now written **together**, in one place, under one
name. If you want to know everything that can happen to an account, you read the class.
This bundling of data with the code that is allowed to change it is called
**encapsulation**, and it is the central idea of **object-oriented programming** (OOP).

:::aside Where objects came from
Object-oriented programming began with *Simula 67*, designed in Norway by Ole-Johan Dahl
and Kristen Nygaard to write simulations: of ships in a harbour, customers in a queue.
A simulation is full of *things* that each have their own state and behave in their own
way, so it was natural to give the program the same shape. Alan Kay's *Smalltalk*
(1970s) made the idea central to a whole language, and today Python, Java, C++, C#,
JavaScript and Swift all offer classes in one form or another.
:::

## State, behaviour and invariants

When you design with objects, three words do most of the work.

* An object's **state** is the data it holds right now: the values of its attributes.
  `ben`'s state is "owner Ben, balance 25.5".
* An object's **behaviour** is what it can do or have done to it: its methods. Methods
  can *report* on the state (like `len` of a list) or *change* it (like `append`).
* An **invariant** is a rule about the state that must always be true, whatever happens.
  For an account: "the balance is never negative". For a list: "the length equals the
  number of items". For a date: "the month is between 1 and 12".

The job of a class's methods is to move an object from one valid state to another,
never passing through an invalid one where someone could see it. If every way of
changing the balance goes through `deposit` and `withdraw`, and both check the rule,
then the invariant can never break. That is a strong guarantee, and it comes from a
simple discipline: **only the class's own methods change its attributes.**

```text
   valid state           method call             valid state
 +---------------+    ben.withdraw(20)      +---------------+
 | owner: "Ben"  |  --------------------->  | owner: "Ben"  |
 | balance: 75.5 |   checks 0 < 20 <= 75.5  | balance: 55.5 |
 +---------------+                          +---------------+
          |
          |   ben.withdraw(500): check fails, state unchanged, returns False
          v
 +---------------+
 | owner: "Ben"  |
 | balance: 75.5 |
 +---------------+
```

:::important Python trusts you
Python does not physically stop you writing `ben.balance = -500` from outside the class.
Languages like Java can forbid it; Python relies on convention instead. In the next
lesson you'll see the convention (a leading underscore, `_balance`, means "private, don't
touch") and in later modules a way to make an attribute read-only. The guarantee "only
the methods change the state" is a promise programmers keep, not a lock.
:::

:::example From a description to a design
**Problem.** A library wants a program to track book loans. "Each book has a title, an
author and a shelf code. A book can be lent to a member and returned. A book can only be
lent if it is on the shelf. Members can have at most three books at once." Which objects
are there, what are their state and behaviour, and what are the invariants?

**Plan.** A classic first step is to underline the **nouns** (candidate objects and
attributes) and the **verbs** (candidate methods), then ask which rules must always hold.

**Solution.**

1. Nouns: *book*, *title*, *author*, *shelf code*, *member*, *loan*. *Title*, *author* and
   *shelf code* are simple values that describe a book, so they are **attributes** of a
   `Book`. *Book* and *member* have their own state and behaviour, so they are **classes**.
2. Verbs: *lend* and *return* change a book's state, so they are **methods** of `Book` (or
   of `Member`; either is defensible, and lesson 5 discusses how to choose).
3. State of a `Book`: title, author, shelf code, and who has it now (`None` if it is on
   the shelf). State of a `Member`: name and the list of books they hold.
4. Invariants: a book is lent to at most one member at a time; a member holds at most
   three books; if a member holds a book then that book records that member as its
   borrower.

**Check.** Run through a story: Ada borrows *Dune* (book's borrower becomes Ada, Ada's list
gains *Dune*); Alan tries to borrow *Dune* (refused: it is not on the shelf); Ada returns
it (both sides updated). Every step leaves all four invariants true. The last invariant,
which links two objects, is the hardest to keep, and it is a hint that the lend and
return operations must update **both** objects together.
:::

## Objects as a way of thinking

Objects are not only a feature of Python; they are a way of breaking a problem into
parts, which you met as **decomposition** in the module *Thinking like a programmer*.
With functions, you decompose a problem into *steps*. With objects, you decompose it into
*things*, each responsible for its own data.

| Question | Procedural style (functions + data) | Object style (classes) |
|---|---|---|
| Where is the data? | in variables, lists and dicts passed around | inside objects, as attributes |
| Where are the rules? | in whichever function remembers to check | in the class's methods |
| How do you add a new kind of thing? | add more functions, often with `if kind == ...` | add a new class |
| How do you understand one thing? | search the program for every function that touches it | read one class |

Neither style is "right". Python happily mixes them, and good Python programs often have
a few classes for the important things and plain functions for everything else.

:::example A tally counter, three ways
**Problem.** A survey app needs to count votes for options such as `"tea"` and
`"coffee"`. Compare a plain dictionary, a dictionary with functions, and a class.

**Plan.** Write each version and look at what the *user* of the code has to know.

**Solution.**

1. A bare dictionary: the user must know the counting idiom and must remember it at every
   call site.
2. Functions on a dictionary: the idiom is written once, but the user must still pass the
   right dictionary every time, and nothing stops direct edits.
3. A class: the counts and the operations travel together.

```python run
# 1. bare dictionary
votes = {}
for v in ["tea", "coffee", "tea"]:
    votes[v] = votes.get(v, 0) + 1
print(votes)

# 2. functions working on a dictionary
def add_vote(tally, option):
    tally[option] = tally.get(option, 0) + 1

def winner(tally):
    return max(tally, key=tally.get)

t = {}
for v in ["tea", "coffee", "tea"]:
    add_vote(t, v)
print(winner(t))

# 3. a class
class Tally:
    def __init__(self):
        self.counts = {}

    def add(self, option):
        self.counts[option] = self.counts.get(option, 0) + 1

    def winner(self):
        return max(self.counts, key=self.counts.get)

poll = Tally()
for v in ["tea", "coffee", "tea"]:
    poll.add(v)
print(poll.winner(), poll.counts)
```

**Check.** All three find that tea wins with 2 votes. The class version reads most like
the problem itself ("add a vote to the poll", "who is the poll's winner?"), and you could
make a second, independent poll with `Tally()` without any risk of mixing up the counts.
For a ten-line script, version 1 is perfectly fine. The class earns its keep as the
program grows.
:::

## When a class is (and isn't) worth it

A class is worth writing when you have:

* **several pieces of data that belong together** and are passed around as a unit;
* **rules (invariants)** that those data must obey, which you want enforced in one place;
* **many objects of the same kind**, each with its own state (many accounts, many books);
* **operations that only make sense on that kind of data**.

A class is usually *not* worth it when you have a single operation with no state to keep
(write a function), or plain data with no behaviour and no rules (a tuple or dictionary
is fine, and lesson 6 shows *dataclasses*, a tidy middle ground). A common beginner
mistake is a class with one method and no real state, which is just a function wearing
a costume:

```python run
class Squarer:                      # a function in disguise
    def square(self, x):
        return x * x

print(Squarer().square(7))

def square(x):                      # say what you mean
    return x * x

print(square(7))
```

:::warning Common mistakes when starting with objects
1. **Keeping parallel lists** for data that belongs together. If you find yourself
   writing `names[i]`, `ages[i]` and `emails[i]` side by side, you want one record per
   person.
2. **Changing an object's data from outside** instead of calling its methods. Writing
   `acct.balance -= 50` skips every check `withdraw` makes. Treat attributes as the
   object's own business.
3. **Thinking "object" means something exotic.** It doesn't. `5`, `"hi"`, `[1, 2]` and
   `print` are all objects. A class just lets you make *new kinds* of them.
4. **Making a class for everything.** A class with no state, or with one method, is
   usually better as a plain function.
5. **Confusing the class with an instance.** `Account` is the *type* (the blueprint);
   `ben` and `amira` are *instances* (the actual accounts). There is one `Account` class
   and there can be millions of accounts.
:::

:::quiz Quick check
- q: "Which problem with parallel lists does `names.sort()` cause in the opening program?"
  options: ["It raises an error because `balances` is not sorted", "It reorders `names` but not `balances`, so names no longer line up with their balances", "It sorts both lists, losing the original order", "It makes every balance negative"]
  answer: B
  solution: |
    1. `names.sort()` mutates only the list `names`.
    2. `balances` keeps its old order, so position `i` in one list no longer matches position `i` in the other.
    3. No error is raised (A is wrong): Python has no idea the lists are related. C is wrong because only one list changes. D is wrong: sorting changes no numbers.
- q: "Which of these are objects in Python? Select all that apply."
  type: multi
  options: ["`42`", "`\"hello\"`", "`[1, 2, 3]`", "The function `len`"]
  answer: [A, B, C, D]
  solution: |
    1. Every value in Python is an object with a type: `type(42)` is `int`, `type("hello")` is `str`, `type([1, 2, 3])` is `list`.
    2. Functions are values too: `type(len)` is `builtin_function_or_method`, and you can store `len` in a variable or a list.
    3. So all four are objects.
- q: "In the `Account` class, what does `self` refer to while `amira.deposit(10)` runs?"
  options: ["The class `Account`", "The object `amira`", "The number `10`", "Every account that exists"]
  answer: B
  solution: |
    1. A method call `obj.method(arg)` runs the method with `self` set to `obj`.
    2. Here `obj` is `amira`, so `self` is `amira` and `self.balance += amount` changes Amira's balance only.
    3. A is wrong: `self` is an instance, not the class. C is wrong: `10` is passed as `amount`. D is wrong: each call works on one object.
- q: "Which is the best example of an invariant for a class `Clock` with attributes `hours` and `minutes`?"
  options: ["`hours` and `minutes` are attributes", "The clock has a method `tick`", "`0 <= hours < 24` and `0 <= minutes < 60` at all times", "A clock can be printed"]
  answer: C
  solution: |
    1. An invariant is a rule about the object's state that must always be true.
    2. C is a condition on the attribute values that every valid clock satisfies.
    3. A only lists the attributes, B describes behaviour and D describes a capability; none is a rule about the state.
:::

## Exercises

The first exercises use records (dictionaries) and functions, the style of the module
*Collections*; the later ones ask you to write small classes by copying the shape of
`Account` and `Tally` above.

:::exercise [easy] Make an account record
Write a function `make_account(owner)` that returns a new dictionary with three keys:
`"owner"` (the name given), `"balance"` (starting at `0`) and `"history"` (an empty list).
Each call must return a **separate** dictionary with its own history list.

```python starter
def make_account(owner):
    # your code here
    pass
```

```python tests
a = make_account("Ada")
assert a == {"owner": "Ada", "balance": 0, "history": []}, f"got {a}"
b = make_account("Alan")
a["history"].append("deposit 10")
assert b["history"] == [], "each account needs its own history list"
assert a is not b, "make_account must build a new dictionary each time"
```

:::solution
```python
def make_account(owner):
    return {"owner": owner, "balance": 0, "history": []}
```
The dictionary literal is evaluated afresh on every call, so each call builds a new
dictionary *and* a new empty list. (Compare the mutable default argument trap from the
lesson *Mutability, references and aliasing*: that bug appears when one list is created
once and then shared.)
:::
:::

:::exercise [easy] Deposit with a rule
Using the records from the previous exercise, write `deposit(account, amount)`. If
`amount` is not positive, change nothing and return `False`. Otherwise add it to the
balance, append the string `"deposit <amount>"` to the history (for example
`"deposit 25"`), and return `True`.

```python starter
def make_account(owner):
    return {"owner": owner, "balance": 0, "history": []}

def deposit(account, amount):
    # your code here
    pass
```

```python tests
a = make_account("Ada")
assert deposit(a, 25) is True
assert a["balance"] == 25 and a["history"] == ["deposit 25"], f"got {a}"
assert deposit(a, 0) is False, "zero is not a positive amount"
assert deposit(a, -5) is False
assert a["balance"] == 25 and len(a["history"]) == 1, "refused deposits must change nothing"
assert deposit(a, 10) is True and a["balance"] == 35
```

:::solution
```python
def make_account(owner):
    return {"owner": owner, "balance": 0, "history": []}

def deposit(account, amount):
    if amount <= 0:
        return False
    account["balance"] += amount
    account["history"].append(f"deposit {amount}")
    return True
```
The check comes **first**, before any change, so a refused deposit leaves the record
exactly as it was: the invariant "the history describes every change to the balance"
holds whether the deposit succeeds or not. The function mutates the record it is given,
which is why it does not need to return the account.
:::
:::

:::exercise [medium] From parallel lists to records
A school keeps `names = ["Ana", "Bo", "Cy"]` and `marks = [71, 64, 88]` as parallel
lists. Write `to_records(names, marks)` that returns a list of dictionaries like
`{"name": "Ana", "mark": 71}`, in the same order. Then write `top(records)` that returns
the **name** of the student with the highest mark.

```python starter
def to_records(names, marks):
    # your code here
    pass

def top(records):
    # your code here
    pass
```

```python tests
recs = to_records(["Ana", "Bo", "Cy"], [71, 64, 88])
assert recs == [{"name": "Ana", "mark": 71}, {"name": "Bo", "mark": 64},
                {"name": "Cy", "mark": 88}], f"got {recs}"
assert top(recs) == "Cy"
recs.sort(key=lambda r: r["name"], reverse=True)
assert top(recs) == "Cy", "sorting the records must not break the link"
assert to_records([], []) == []
```

:::hint
`zip(names, marks)` gives pairs `("Ana", 71)`, ... and a list comprehension can turn each
pair into a dictionary. For `top`, `max` takes a `key` function.
:::

:::solution
```python
def to_records(names, marks):
    return [{"name": n, "mark": m} for n, m in zip(names, marks)]

def top(records):
    best = max(records, key=lambda r: r["mark"])
    return best["name"]
```
`zip` walks the two lists in step, which is the only moment we rely on positions lining
up; after that each record carries its own name and mark, so sorting or filtering the
list of records can never mismatch them. `max` with a `key` compares records by their
mark and returns the whole winning record, from which we take the name.
:::
:::

:::exercise [medium] A counter class
Following the shape of `Tally` in the lesson, write a class `Counter` with:

* `__init__(self)`, which sets `self.value` to `0`;
* `increment(self)`, which adds 1;
* `reset(self)`, which sets the value back to 0.

Two counters must be independent.

```python starter
class Counter:
    # your code here
    pass
```

```python tests
c = Counter()
assert c.value == 0
c.increment(); c.increment()
assert c.value == 2, f"after two increments value should be 2, got {c.value}"
d = Counter()
d.increment()
assert c.value == 2 and d.value == 1, "two counters must not share their value"
c.reset()
assert c.value == 0 and d.value == 1
```

:::hint
Every method's first parameter is `self`, and every attribute is written `self.value`,
both when you set it and when you change it.
:::

:::solution
```python
class Counter:
    def __init__(self):
        self.value = 0

    def increment(self):
        self.value += 1

    def reset(self):
        self.value = 0
```
`__init__` gives each new counter its own `value` attribute. When you call
`c.increment()`, `self` is `c`, so only `c`'s value changes; `d` has a separate `value`.
:::
:::

:::exercise [hard] A stack class
A **stack** is a pile: you add to the top and take from the top ("last in, first out"),
like a stack of plates. Write a class `Stack` with methods:

* `push(item)`: put `item` on top;
* `pop()`: remove and return the top item, or return `None` if the stack is empty;
* `peek()`: return the top item without removing it (`None` if empty);
* `size()`: how many items it holds;
* `is_empty()`: `True` if it holds nothing.

Store the items in a list attribute.

```python starter
class Stack:
    def __init__(self):
        self.items = []

    # your methods here
```

```python tests
s = Stack()
assert s.is_empty() and s.size() == 0
assert s.pop() is None and s.peek() is None, "empty stack: pop and peek give None"
s.push(1); s.push(2); s.push(3)
assert s.size() == 3 and not s.is_empty()
assert s.peek() == 3 and s.size() == 3, "peek must not remove"
assert s.pop() == 3 and s.pop() == 2
assert s.size() == 1
t = Stack()
t.push("x")
assert s.peek() == 1 and t.peek() == "x", "stacks must be independent"
```

:::hint
Let the end of the list be the top: `append` pushes and `pop()` (with no index) removes
from the end, both quickly. Check `if not self.items` before popping or peeking.
:::

:::solution
```python
class Stack:
    def __init__(self):
        self.items = []

    def push(self, item):
        self.items.append(item)

    def pop(self):
        if not self.items:
            return None
        return self.items.pop()

    def peek(self):
        if not self.items:
            return None
        return self.items[-1]

    def size(self):
        return len(self.items)

    def is_empty(self):
        return len(self.items) == 0
```
Using the **end** of the list as the top matters: `append` and `pop()` at the end are
fast, while inserting or removing at the front shifts every other item. The class hides
that decision: users only see `push` and `pop`, so you could later change how the stack is
stored without changing any code that uses it. That freedom is one of the main payoffs of
encapsulation.
:::
:::

:::exercise [hard] A thermostat that keeps its invariant
Write a class `Thermostat` whose target temperature must always stay between 5 and 30
degrees inclusive.

* `Thermostat(target)` starts at `target`, **clamped** into range: below 5 becomes 5,
  above 30 becomes 30.
* `up()` and `down()` change the target by 1, but never leave the range.
* `set(t)` sets a new target, also clamped.

The attribute holding the target must be called `target`.

```python starter
class Thermostat:
    # your code here
    pass
```

```python tests
t = Thermostat(21)
assert t.target == 21
t.up(); t.up()
assert t.target == 23
t.set(100)
assert t.target == 30, "set must clamp to 30"
t.up()
assert t.target == 30, "up must not go above 30"
t.set(-4)
assert t.target == 5
t.down()
assert t.target == 5, "down must not go below 5"
assert Thermostat(2).target == 5 and Thermostat(31).target == 30, "the initialiser must clamp too"
```

:::hint
Write one small helper that clamps a number, and use it everywhere the target changes,
including in `__init__`. A method can call another method with `self.set(...)`.
:::

:::solution
```python
class Thermostat:
    LOW, HIGH = 5, 30

    def __init__(self, target):
        self.set(target)

    def set(self, t):
        self.target = max(self.LOW, min(self.HIGH, t))

    def up(self):
        self.set(self.target + 1)

    def down(self):
        self.set(self.target - 1)
```
There is exactly **one** place where `self.target` is assigned: `set`. The initialiser,
`up` and `down` all go through it, so the clamping rule is written once and cannot be
forgotten. `max(LOW, min(HIGH, t))` first caps `t` at 30, then raises it to at least 5.
`LOW` and `HIGH` are attributes of the class itself, shared by every thermostat; the
next lesson explains these *class attributes*.
:::
:::

:::exercise [medium] Find the objects
A cinema wants software for booking seats: "A cinema has several screens. Each screen
shows films at given times; each showing has a film and a start time. A screen has rows of
seats. A customer books one or more seats for a showing and pays. A seat can be booked
only once per showing." List the classes you would write, with two or three attributes
and methods for each, and at least two invariants.

:::solution
One reasonable design (others are fine if you can justify them):

| Class | State (attributes) | Behaviour (methods) |
|---|---|---|
| `Film` | title, length in minutes, age rating | (little behaviour: a record) |
| `Screen` | number, seat layout (rows and seats per row) | `seat_exists(row, n)` |
| `Showing` | film, screen, start time, set of booked seats | `is_free(seat)`, `book(seats, customer)`, `free_seats()` |
| `Customer` | name, email, list of bookings | `bookings_for(showing)` |
| `Booking` | customer, showing, seats, amount paid | `total_price()` |

Invariants: a seat appears at most once in a showing's booked seats; every booked seat
exists on that showing's screen; a booking's seats all belong to the same showing; two
showings on the same screen do not overlap in time.

Notice where `book` lives: on `Showing`, because "a seat can be booked only once per
showing" is a rule about a showing's state, and the object that owns the data should
enforce the rule about it. `Film` has almost no behaviour; it is a record, and lesson 6's
dataclasses are ideal for it.
:::
:::

:::summary
- Related data kept in **parallel lists** drifts apart; rules kept "in the programmer's head" get broken. Bundling solves both.
- Every Python value is an **object** with a **type**, **state** (data) and **methods** (functions belonging to the type), called as `value.method(...)`.
- A **class** defines a new type. `__init__` sets up each new **instance**'s **attributes**; methods take `self`, the object they were called on.
- **Encapsulation** means keeping data together with the only code allowed to change it, so the class can guarantee its **invariants**: rules that are always true of its state.
- Design with objects by finding the things (nouns), their state, their behaviour (verbs) and their rules.
- Use a class when data, rules and many instances go together; use a plain function or record when there is no state or no behaviour.
:::
