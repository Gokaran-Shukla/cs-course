---
title: "Pure functions and immutability"
minutes: 60
objectives:
  - "Decide whether a function is pure by looking for hidden inputs and side effects"
  - "Explain referential transparency and why it makes code easier to test, cache and reason about"
  - "Use Python's immutable types (tuples, frozensets, frozen dataclasses) and build new values instead of changing old ones"
  - "Spot aliasing bugs caused by shared mutable data"
  - "Structure a program as a pure core inside a thin imperative shell"
---

A teacher keeps quiz scores in a dictionary and writes a helper that adds a bonus. Run
it and look at the last line:

```python run
def add_bonus(scores, bonus):
    for name in scores:
        scores[name] += bonus
    return scores

week1 = {"ana": 10, "ben": 7}
week2 = add_bonus(week1, 5)
print("week 2 with bonus:", week2)
print("week 1 as recorded:", week1)
```

The function returned the right answer, and quietly destroyed the week 1 records on the
way. Call it twice and the bonus is added twice. Nothing in the call `add_bonus(week1, 5)`
warns you; you have to read the body to find out. Mathematics never does this to you:
$\sqrt{16}$ is 4 today, tomorrow and after you have computed $\sqrt{25}$. **Functional
programming** is the style of building programs from functions that behave like
mathematical ones, and from data that never changes behind your back. This lesson shows
what that means in Python, what it buys you, and where its limits are.

## What makes a function pure

A function is **pure** when two things hold:

1. **Same inputs, same output.** Its result depends only on its arguments: not on global
   variables, the clock, a random number generator, a file or the keyboard.
2. **No side effects.** Calling it does nothing observable except return a value. A
   **side effect** is any change to the world outside the function that someone could
   notice: changing an argument, assigning a global, printing, writing a file, sending a
   network message, or raising an exception that depends on hidden state.

Anything a function reads that is not an argument is a **hidden input**; anything it
changes that is not its return value is a **hidden output**. A pure function has neither.

| Function | Pure? | Why |
|---|---|---|
| `len(xs)` | yes | result depends only on `xs`, changes nothing |
| `sorted(xs)` | yes | returns a *new* sorted list; `xs` is untouched |
| `xs.sort()` | no | rearranges `xs` in place (and returns `None`) |
| `math.sqrt(x)` | yes | a mathematical function |
| `random.random()` | no | hidden input: the generator's internal state, which it also changes |
| `time.time()` | no | hidden input: the clock |
| `print(x)` | no | side effect: output appears on the screen |
| `input()` | no | hidden input: whatever the user types |
| `d.get(k)` | yes | as long as nobody changes `d` meanwhile |

The hidden input is the sneakier of the two, because the function *looks* innocent:

```python run
rate = 0.20

def tax(amount):
    return amount * rate        # reads a global: a hidden input

print(tax(100))
rate = 0.25                     # someone, somewhere, changes the global
print(tax(100))                 # same call, different answer

def tax_pure(amount, rate):
    return amount * rate        # everything it needs arrives as an argument

print(tax_pure(100, 0.20), tax_pure(100, 0.25))
```

The fix is almost always the same: **make the hidden input an argument, and make the
hidden output part of the return value.** `tax_pure` cannot surprise you, because its
whole dependence on the world is written in its signature.

:::note Purity is about what can be observed
A pure function may use local variables, loops and even mutate a list it created itself.
What matters is the view from outside: if no caller can tell that anything changed, the
function is pure. This is why `sorted` is pure even though, inside, it builds and
rearranges a list.
:::

## Referential transparency

Because a pure function's call always produces the same value, you can replace the call by
that value anywhere in the program without changing what the program does. An expression
with this property is **referentially transparent**. It is what lets you reason about code
with ordinary algebra, which is called **equational reasoning**: if `f` is pure, then
`f(x) + f(x)` can be rewritten as `2 * f(x)`, and `y = f(x); g(y, y)` is the same as
`g(f(x), f(x))`.

With an impure function the algebra breaks:

```python run
calls = 0

def next_ticket(x):
    global calls
    calls += 1              # side effect: changes a global
    return x + calls        # hidden input: reads it back

calls = 0
print("f(x) + f(x) =", next_ticket(10) + next_ticket(10))
calls = 0
print("2 * f(x)    =", 2 * next_ticket(10))

def square(x):
    return x * x

print(square(10) + square(10) == 2 * square(10))   # always True for a pure function
```

That might look like a puzzle for its own sake, but every optimisation and every
refactoring you do relies on it. Moving a call out of a loop, computing it once and storing
it in a variable, running two calls in a different order or at the same time: each of
these is safe for pure functions and potentially wrong for impure ones.

## Why purity pays

Pure functions are easier to work with in four concrete ways.

**Testing.** A pure function's test is one line: call it, compare the result. No setup of
global state, no fake clock, no temporary files, no cleaning up afterwards.

**Caching.** If a call always gives the same answer, you can remember answers instead of
recomputing them. This is **memoisation**, and Python ships it as the decorator
`functools.lru_cache` (you met decorators in prog-210). It is only correct for pure
functions.

**Reordering and parallelism.** Two pure calls cannot interfere with each other, so they can
run in either order, or simultaneously on different processor cores.

**Local reasoning.** To understand what a pure call does, you read the function and its
arguments. To understand an impure call, you may have to read the whole program to find
out who else touches the same data.

:::example Memoising a pure function, and why it fails for an impure one
**Problem.** Counting the ways to climb a staircase of $n$ steps taking 1 or 2 steps at a
time is slow when done naively, because the same sub-problems are solved again and again.
Speed it up with `lru_cache`, then see what goes wrong if the function is impure.

**Plan.** `ways(n) = ways(n-1) + ways(n-2)`, with `ways(0) = ways(1) = 1`. The function is
pure, so caching is safe. Count calls to see the difference.

**Solution.**

1. Write the plain recursive version and count its calls.
2. Add `@lru_cache` and count again.
3. Cache an impure function (a price lookup that reads a global table) and change the table.

```python run
from functools import lru_cache

calls = 0
def ways(n):
    global calls; calls += 1          # counting calls is our only side effect, for the demo
    return 1 if n < 2 else ways(n - 1) + ways(n - 2)

print("ways(25) =", ways(25), "using", calls, "calls")

calls = 0
@lru_cache(maxsize=None)
def ways_fast(n):
    global calls; calls += 1
    return 1 if n < 2 else ways_fast(n - 1) + ways_fast(n - 2)

print("ways_fast(25) =", ways_fast(25), "using", calls, "calls")

prices = {"tea": 3}
@lru_cache(maxsize=None)
def price(item):                       # impure: reads the global table
    return prices[item]

print("tea costs", price("tea"))
prices["tea"] = 5                      # the price changes...
print("tea costs", price("tea"), "(stale! the cache never noticed)")
```

**Check.** Both versions agree on 121393, but the cached one makes 26 calls instead of
242785. The price example prints 3 twice, which is wrong: the cache assumed that the
same argument means the same answer. (The counter is a side effect we added on purpose to
watch the cache work; the *results* of `ways_fast` still depend only on `n`.)
:::

## Immutable data and the aliasing trap

The `add_bonus` bug had a second ingredient besides impurity: a **mutable** object, one
whose contents can change after it is created. Python names are labels attached to
objects (prog-210's data model), so two names can label the same object. This is called
**aliasing**, and with mutable objects it means a change through one name is visible
through the other:

```python run
a = [1, 2, 3]
b = a                 # b is another name for the SAME list
b.append(4)
print("a =", a, " b =", b, " same object?", a is b)

t = (1, 2, 3)
u = t
u = u + (4,)          # builds a NEW tuple; t is untouched
print("t =", t, " u =", u, " same object?", t is u)
```

An **immutable** object cannot be changed once made, so aliasing it is harmless: nobody can
alter it under you. Python's built-in types split cleanly:

| Immutable | Mutable |
|---|---|
| `int`, `float`, `bool`, `str`, `bytes` | `list` |
| `tuple` | `dict` |
| `frozenset` | `set` |
| `@dataclass(frozen=True)`, `typing.NamedTuple` | ordinary classes, plain `@dataclass` |

Immutability has a bonus: immutable values can be **hashed**, so they can be dictionary keys
and set members. That is why `{(1, 2): "point"}` works and `{[1, 2]: "point"}` does not.

For records, use a frozen dataclass (prog-114). Instead of assigning to a field, you ask for
a copy with some fields changed, using `dataclasses.replace`:

```python run expect-error
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Point:
    x: float
    y: float

p = Point(1, 2)
q = replace(p, y=5)          # a new Point; p is unchanged
print(p, q)
print({p: "start", q: "end"})  # frozen dataclasses are hashable
p.x = 10                       # this line raises FrozenInstanceError on purpose
```

:::warning Shallow immutability
A tuple cannot change *which* objects it holds, but if one of them is a list, that list can
still change: `t = ([1], 2); t[0].append(9)` succeeds and `t` becomes `([1, 9], 2)`. Such a
tuple is also unhashable. The same applies to a frozen dataclass with a list field. For
data that is immutable all the way down, use tuples, frozensets and frozen dataclasses at
every level.
:::

## Building new values instead of changing old ones

If you never change a value, how does anything happen? You **build a new value** that
differs from the old one, and return it. Each mutating idiom has a non-mutating partner:

| Mutating (changes `xs` or `d`) | Non-mutating (returns a new value) |
|---|---|
| `xs.append(x)` | `xs + [x]`, or for tuples `t + (x,)` |
| `xs.sort()` | `sorted(xs)` |
| `xs.reverse()` | `xs[::-1]`, `tuple(reversed(t))` |
| `d[k] = v` | `{**d, k: v}` or `d | {k: v}` |
| `del d[k]` | `{key: val for key, val in d.items() if key != k}` |
| `s.add(x)` | `s | {x}` (works for `frozenset` too) |
| `obj.field = v` | `dataclasses.replace(obj, field=v)` |

Here is `add_bonus` rewritten in this style. It is one expression, and it cannot hurt its
caller:

```python run
def add_bonus(scores, bonus):
    return {name: s + bonus for name, s in scores.items()}

week1 = {"ana": 10, "ben": 7}
week2 = add_bonus(week1, 5)
print("week 2:", week2)
print("week 1:", week1)        # untouched
print("again: ", add_bonus(week1, 5))   # same input, same output
```

**Is copying not slow?** Copying a list of $n$ items costs $O(n)$ time, so appending to an
immutable sequence by copying it each time makes a loop of $n$ appends cost $O(n^2)$.
Functional languages avoid this with **persistent data structures**: immutable structures
where a "modified" version shares most of its memory with the original. This is called
**structural sharing**. The simplest one is a linked list built from pairs: a list is either
empty (`None`) or a pair `(head, tail)` whose tail is another list. Putting a new item at the
front creates one new pair and shares the whole old list as its tail, in $O(1)$:

```python run
EMPTY = None

def cons(head, tail):
    return (head, tail)          # one new pair; the tail is shared, not copied

def to_list(lst):
    out = []
    while lst is not None:
        head, lst = lst
        out.append(head)
    return out

base = cons(2, cons(3, EMPTY))   # 2 -> 3
a = cons(1, base)                # 1 -> 2 -> 3
b = cons(9, base)                # 9 -> 2 -> 3
print(to_list(a), to_list(b), to_list(base))
print("a and b share their tail:", a[1] is b[1])
```

```text
 a:  (1, *)--.
              \
               (2, *)--(3, None)      <- base, shared by a and b
              /
 b:  (9, *)--'
```

Nobody can change `base`, so sharing it is perfectly safe. This exact structure is Haskell's
list type, which you will meet in lesson 4. Haskell, Clojure and Scala also provide
persistent maps and vectors built from trees, which make "change one key" cost
$O(\log n)$ instead of $O(n)$ (Phil Bagwell's paper *Ideal Hash Trees* describes the design).
For Python there is a third-party library called `pyrsistent`.

## A pure core inside an imperative shell

A program with no side effects at all would be useless: it could not read input or show
results. Functional programmers do not banish effects; they **push them to the edges**. The
design is often called **functional core, imperative shell** (after a 2012 talk by Gary
Bernhardt called *Boundaries*):

```text
   input  ──►  [ imperative shell: reads, prints, saves ]  ──►  output
                         │                   ▲
                    data │                   │ data
                         ▼                   │
               [ functional core: pure functions only ]
```

The core makes every decision; the shell only moves data in and out. You test the core
with plain function calls and keep the shell so thin that there is little left to go wrong.

:::example A pure core for a bank account
**Problem.** A command-line bank account accepts `deposit 50`, `withdraw 20` and `balance`.
Overdrafts must be refused. Design it so that all the logic is testable without typing
anything.

**Plan.** Represent the account as an immutable value. Write one pure function
`step(state, command) -> (new_state, message)`. The shell's only jobs are to read a command,
call `step`, print the message and remember the new state.

**Solution.**

1. Define the state as a frozen dataclass with a balance and a tuple of past transactions.
2. Write `step` as a pure function: it never prints and never changes `state`.
3. Write the shell as a short loop. Here we feed it a list of commands instead of `input()`,
   so it runs on this page; a real shell would read lines from the user.

```python run
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Account:
    balance: int = 0
    history: tuple = ()

def step(state, command):
    """Pure: returns (new_state, message). Never prints, never mutates."""
    words = command.split()
    if words == ["balance"]:
        return state, f"Balance: {state.balance}"
    if len(words) == 2 and words[0] in ("deposit", "withdraw") and words[1].isdigit():
        action, amount = words[0], int(words[1])
        if action == "withdraw" and amount > state.balance:
            return state, f"Refused: only {state.balance} available"
        delta = amount if action == "deposit" else -amount
        new = replace(state, balance=state.balance + delta,
                      history=state.history + ((action, amount),))
        return new, f"OK, balance now {new.balance}"
    return state, f"Unknown command: {command!r}"

# The core is trivial to test: no input, no printing, no setup.
s0 = Account()
s1, msg = step(s0, "deposit 50")
assert (s1.balance, msg) == (50, "OK, balance now 50")
assert step(s1, "withdraw 80")[0] is s1          # refused: state unchanged
assert s0.balance == 0                           # old states survive

# The imperative shell: the only place with side effects.
state = Account()
for line in ["deposit 50", "withdraw 20", "withdraw 100", "balance", "dance"]:
    state, message = step(state, line)
    print(">", line, "\n ", message)
print("history:", state.history)
```

**Check.** The balance goes 50, then 30; the withdrawal of 100 is refused; `balance` reports
30. Because every old state is kept intact, an "undo" feature would be trivial: keep the
list of states and step back one. That is a real benefit of immutability, not a toy one:
editors, databases and version-control systems are built on the same idea.
:::

Python does not *enforce* any of this. It is a discipline you choose, and in Python you
will usually mix styles: pure functions for logic, mutation inside a function where it is
invisible and faster, effects at the edges. In lesson 4 you will meet Haskell, a language
that enforces purity through its type system, and in lesson 6 you will see how it still
manages to print to the screen.

:::warning Common mistakes
1. **"It returns a value, so it's pure."** `add_bonus` returned the right dictionary *and*
   mutated its argument. Check what a function changes, not just what it returns.
2. **Mutable default arguments.** `def f(x, seen=[])` creates one list when the function is
   defined and shares it across all calls, so state leaks from one call to the next. Use
   `None` as the default, or an immutable default like `()`.
3. **Forgetting hidden inputs.** A function that never prints can still be impure if it reads
   a global, the clock, `random`, a file or an environment variable.
4. **`xs = xs.sort()`.** `list.sort` sorts in place and returns `None`, so `xs` becomes `None`.
   Use `xs = sorted(xs)` if you want a new list.
5. **Shallow copies of nested data.** `list(rows)` or `d.copy()` copies only the outer
   container; inner lists and dictionaries are still shared. Build new inner values too, or
   use immutable inner values.
6. **Caching impure functions.** `lru_cache` on a function that reads changing data returns
   stale answers silently.
:::

:::quiz Quick check
- q: "Which of these functions are pure? Select all that apply."
  type: multi
  code: |
    import random
    def a(xs): return sorted(xs)[0]
    def b(xs): xs.sort(); return xs[0]
    def c(n): return random.randint(1, n)
    def d(name): return "Hello, " + name.strip()
  options: ["`a`", "`b`", "`c`", "`d`"]
  answer: [A, D]
  solution: |
    1. `a` builds a new sorted list with `sorted`, takes its first element and changes nothing outside: pure.
    2. `b` calls `xs.sort()`, which rearranges the caller's list in place: a side effect, so impure.
    3. `c` depends on the random generator's hidden state (and advances it), so the same `n` can give different answers: impure.
    4. `d` uses only its argument; `strip` returns a new string (strings are immutable): pure.
    5. So the pure ones are **A and D**.
- q: "After running this code, what is `a`?"
  code: |
    a = [3, 1, 2]
    b = a
    b = b + [0]
    b.sort()
  options: ["`[3, 1, 2]`", "`[0, 1, 2, 3]`", "`[1, 2, 3]`", "`[3, 1, 2, 0]`"]
  answer: A
  solution: |
    1. `b = a` makes `b` a second name for the same list.
    2. `b = b + [0]` builds a **new** list `[3, 1, 2, 0]` and points `b` at it; `a` still names the old list.
    3. `b.sort()` sorts the new list in place. The old list is never touched.
    4. So `a` is still **`[3, 1, 2]`**. B and D would be right only if `b` still aliased `a`; C forgets that nothing was sorted in `a`.
- q: "Why is `functools.lru_cache` safe for a pure function but risky for an impure one?"
  options: ["It only works on functions with one argument", "It returns a stored result for repeated arguments, which is correct only if the same arguments always give the same result", "It makes the function run in parallel", "It copies the arguments so they cannot be mutated"]
  answer: B
  solution: |
    1. A memoising cache maps arguments to the result computed the first time.
    2. On a repeated call it skips the function and returns the stored result.
    3. That is correct exactly when the result depends only on the arguments, the first condition for purity, so **B**.
    4. A is false (it handles any hashable arguments), C is false (it adds no parallelism), D is false (it does not copy anything; it needs hashable arguments).
- q: "Which of these can be used as a dictionary key? Select all that apply."
  type: multi
  options: ["`(1, 2)`", "`[1, 2]`", "`frozenset({1, 2})`", "`(1, [2])`"]
  answer: [A, C]
  solution: |
    1. A tuple of immutable values is hashable: A works.
    2. A list is mutable and unhashable: B raises `TypeError`.
    3. A frozenset is immutable and hashable: C works.
    4. A tuple is hashable only if everything inside is; `(1, [2])` contains a list, so D raises `TypeError`.
    5. The answer is **A and C**.
:::

## Exercises

:::exercise [easy] Pure or impure?
For each function, say whether it is pure. If not, name the hidden input or the side effect,
and say how you would make it pure.

```python
import time
counter = 0

def f1(x, y): return x * y + 1
def f2(items): items.append(0); return len(items)
def f3(): return time.strftime("%H:%M")
def f4(name): print("Hi", name); return len(name)
def f5(x):
    global counter
    counter += x
    return counter
def f6(xs):
    total = 0
    for x in xs:
        total += x
    return total
```

:::solution
- `f1`: **pure**; depends only on `x` and `y`.
- `f2`: **impure**; side effect: appends to the caller's list. Pure version: `return len(items) + 1`.
- `f3`: **impure**; hidden input: the clock. Pure version: pass the time in, `def f3(t): return time.strftime("%H:%M", t)`.
- `f4`: **impure**; side effect: printing. Pure version: return the greeting as a string and let the caller print it.
- `f5`: **impure**; both a hidden input and a side effect (it reads and writes `counter`). Pure version: `def f5(counter, x): return counter + x`, returning the new total for the caller to keep.
- `f6`: **pure**; it mutates only the local variable `total`, which no caller can see.

The pattern in every fix: hidden inputs become arguments, hidden outputs become return values.
:::
:::

:::exercise [easy] Add to cart without mutating
A cart is a tuple of item names. Write `add_item(cart, item)` that returns a new cart with
`item` at the end, and `remove_item(cart, item)` that returns a new cart without the
**first** occurrence of `item` (unchanged if it is absent). Neither may change its argument.

```python starter
def add_item(cart, item):
    pass

def remove_item(cart, item):
    pass
```

```python tests
c0 = ()
c1 = add_item(c0, "tea")
c2 = add_item(c1, "milk")
c3 = add_item(c2, "tea")
assert c0 == () and c1 == ("tea",), "the old cart must not change"
assert c3 == ("tea", "milk", "tea")
assert remove_item(c3, "tea") == ("milk", "tea"), "remove only the first 'tea'"
assert remove_item(c3, "jam") == c3, "absent item: same contents"
assert c3 == ("tea", "milk", "tea"), "remove_item must not change its argument"
assert isinstance(add_item(c0, "x"), tuple), "return a tuple"
```

:::solution
```python
def add_item(cart, item):
    return cart + (item,)

def remove_item(cart, item):
    if item not in cart:
        return cart
    i = cart.index(item)
    return cart[:i] + cart[i + 1:]
```
`cart + (item,)` builds a new tuple (note the comma: `(item)` is just `item` in brackets).
Removing uses two slices, each a new tuple, joined around the unwanted position. Returning
`cart` itself when the item is absent is safe precisely because tuples are immutable: sharing
an immutable value can never cause a surprise.
:::
:::

:::exercise [medium] Updating a scoreboard
Scores are a dictionary from name to points. Write `add_points(scores, name, points)` that
returns a new dictionary in which `name` has `points` more (a new name starts at 0), and
`top(scores, n)` that returns a list of the `n` best `(name, points)` pairs, highest first,
breaking ties alphabetically by name. Neither function may change `scores`.

```python starter
def add_points(scores, name, points):
    pass

def top(scores, n):
    pass
```

```python tests
s = {"ana": 10, "ben": 7}
s2 = add_points(s, "ben", 5)
s3 = add_points(s2, "cai", 12)
assert s == {"ana": 10, "ben": 7}, "the original scoreboard must not change"
assert s2 == {"ana": 10, "ben": 12}
assert s3 == {"ana": 10, "ben": 12, "cai": 12}
assert top(s3, 2) == [("ben", 12), ("cai", 12)], "ties broken alphabetically"
assert top(s3, 10) == [("ben", 12), ("cai", 12), ("ana", 10)]
assert s3 == {"ana": 10, "ben": 12, "cai": 12}, "top must not change scores"
```

:::hint
`{**scores, name: ...}` copies the dictionary and overrides one key; `scores.get(name, 0)`
gives a default. For `top`, sort the items with a key that makes higher points come first:
negate the points.
:::

:::solution
```python
def add_points(scores, name, points):
    return {**scores, name: scores.get(name, 0) + points}

def top(scores, n):
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:n]
```
`{**scores, ...}` unpacks the old dictionary into a new one, and the later `name: ...` entry
wins. `sorted` returns a new list, so `scores` is never touched. The key `(-points, name)`
sorts by points descending (because larger points give smaller negatives) and then by name
ascending, so ties come out alphabetically.
:::
:::

:::exercise [medium] Make it pure
This report function works, but it has a hidden input, a side effect on its argument and a
side effect on the screen. Write a pure `report(readings, unit)` that returns the same text
as a single string (lines joined by `"\n"`) and leaves `readings` unchanged.

```python starter
UNIT = "C"

def print_report(readings):
    readings.sort()
    print("min:", readings[0], UNIT)
    print("max:", readings[-1], UNIT)
    print("median:", readings[len(readings) // 2], UNIT)

def report(readings, unit):
    pass
```

```python tests
data = [21, 19, 25, 23, 20]
r = report(data, "C")
assert r == "min: 19 C\nmax: 25 C\nmedian: 21 C", r
assert data == [21, 19, 25, 23, 20], "report must not sort the caller's list"
assert report((3, 1, 2), "K") == "min: 1 K\nmax: 3 K\nmedian: 2 K", "should work on tuples too"
```

:::hint
Sort a copy with `sorted`. Build the three lines as strings in a list and join them.
:::

:::solution
```python
def report(readings, unit):
    xs = sorted(readings)
    lines = [
        f"min: {xs[0]} {unit}",
        f"max: {xs[-1]} {unit}",
        f"median: {xs[len(xs) // 2]} {unit}",
    ]
    return "\n".join(lines)
```
Three changes make it pure: the unit becomes an argument (no hidden input), `sorted` replaces
`.sort()` (no mutation), and the text is returned instead of printed (no screen output). The
caller can now print it, save it, or test it with one `assert`. As a side benefit it works on
tuples, which `.sort()` never could.
:::
:::

:::exercise [hard] A persistent stack
Using the pair representation from the lesson (`None` is the empty stack, `(top, rest)` a
non-empty one), write `push(stack, x)`, `pop(stack)` returning the pair `(x, rest)` and
raising `IndexError` on an empty stack, `from_list(xs)` that builds a stack whose top is
`xs[0]`, and `to_list(stack)`. Then explain in a comment why `pop(push(s, 1))[1] is s` is
`True`.

```python starter
EMPTY = None

def push(stack, x):
    pass

def pop(stack):
    pass

def from_list(xs):
    pass

def to_list(stack):
    pass
```

```python tests
s = from_list([1, 2, 3])
assert to_list(s) == [1, 2, 3], to_list(s)
assert to_list(EMPTY) == []
top, rest = pop(s)
assert top == 1 and to_list(rest) == [2, 3]
assert to_list(s) == [1, 2, 3], "pop must not change the original stack"
t = push(s, 0)
assert to_list(t) == [0, 1, 2, 3]
assert pop(push(s, 1))[1] is s, "push then pop must give back the very same stack (sharing)"
assert t[1] is s, "push must share the old stack, not copy it"
try:
    pop(EMPTY)
    assert False, "pop on an empty stack must raise IndexError"
except IndexError:
    pass
big = from_list(list(range(5000)))
assert to_list(big)[:3] == [0, 1, 2], "from_list/to_list should not use deep recursion"
```

:::hint
`from_list` should push the items in reverse order, so that `xs[0]` ends up on top. Write
`to_list` and `from_list` with loops, not recursion: a stack of 5000 items would exceed
Python's recursion limit.
:::

:::solution
```python
EMPTY = None

def push(stack, x):
    return (x, stack)

def pop(stack):
    if stack is None:
        raise IndexError("pop from an empty stack")
    return stack[0], stack[1]

def from_list(xs):
    stack = EMPTY
    for x in reversed(xs):
        stack = push(stack, x)
    return stack

def to_list(stack):
    out = []
    while stack is not None:
        x, stack = stack
        out.append(x)
    return out

# pop(push(s, 1))[1] is s: push builds ONE new pair (1, s) whose second component
# is the old stack object itself, not a copy; pop hands that component back.
```
Each operation is $O(1)$ and pure: `push` makes one new pair and shares the rest, `pop` makes
nothing new at all. Old versions remain valid forever, which is the definition of a
**persistent** data structure. The local variable `stack` in `from_list` and `to_list` is
reassigned, but that is invisible from outside, so both functions are still pure.
:::
:::

:::exercise [hard] The Game of Life, purely
Conway's Game of Life is played on an infinite grid of cells, each alive or dead. In each
generation, a live cell with 2 or 3 live neighbours (out of its 8 surrounding cells) stays
alive; a dead cell with exactly 3 live neighbours becomes alive; every other cell is dead in
the next generation. Represent a generation as a `frozenset` of `(row, col)` pairs of live
cells and write a pure `step(live)` returning the next generation as a new `frozenset`.

```python starter
def step(live):
    pass
```

```python tests
blinker = frozenset({(1, 0), (1, 1), (1, 2)})
assert step(blinker) == frozenset({(0, 1), (1, 1), (2, 1)}), "a blinker turns vertical"
assert step(step(blinker)) == blinker, "and back again"
block = frozenset({(0, 0), (0, 1), (1, 0), (1, 1)})
assert step(block) == block, "a block never changes"
assert step(frozenset()) == frozenset()
assert isinstance(step(block), frozenset), "return a frozenset"
glider = frozenset({(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)})
g = glider
for _ in range(4):
    g = step(g)
assert g == frozenset((r + 1, c + 1) for r, c in glider), "a glider moves one cell diagonally every 4 steps"
assert glider == frozenset({(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)}), "the input must not change"
```

:::hint
Only cells that are live or next to a live cell can be alive next time. Count, for every
such candidate cell, how many of its neighbours are in `live`. A helper
`neighbours(cell)` that returns the 8 surrounding cells keeps the code readable.
:::

:::solution
```python
def neighbours(cell):
    r, c = cell
    return [(r + dr, c + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1)
            if (dr, dc) != (0, 0)]

def step(live):
    candidates = live | {n for cell in live for n in neighbours(cell)}

    def alive_next(cell):
        count = sum(1 for n in neighbours(cell) if n in live)
        return count == 3 or (count == 2 and cell in live)

    return frozenset(cell for cell in candidates if alive_next(cell))
```
A set of live cells makes the grid effectively infinite: we never store dead cells. The
rule "3 neighbours, or 2 and already alive" covers both survival and birth in one
expression. Because each generation is a new `frozenset`, you can keep a whole history of
generations, compare any two for equality, or use them as dictionary keys to detect a pattern
that repeats, none of which is safe if one grid object is updated in place.
:::
:::

:::summary
- A **pure function**'s result depends only on its arguments, and calling it has no **side effects**. Hidden inputs (globals, the clock, randomness, files) and hidden outputs (mutation, printing) make a function impure.
- Pure expressions are **referentially transparent**: a call can be replaced by its value, which makes testing, **memoisation** (`functools.lru_cache`), reordering and reasoning safe.
- To purify a function, turn hidden inputs into arguments and hidden outputs into return values.
- **Immutable** values (numbers, strings, tuples, frozensets, frozen dataclasses) cannot change, so **aliasing** them is harmless and they are hashable. Immutability is shallow: a tuple holding a list is not immutable all the way down.
- Instead of mutating, **build new values**: `sorted`, `t + (x,)`, `{**d, k: v}`, `dataclasses.replace`.
- **Persistent data structures** use **structural sharing** to make new versions cheap; a linked list of `(head, tail)` pairs is the simplest.
- Real programs keep a **functional core** of pure functions inside a thin **imperative shell** that does the input and output.
:::
