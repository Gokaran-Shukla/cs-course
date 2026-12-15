---
title: "Iterators and the iteration protocol"
minutes: 75
objectives:
  - "Distinguish an iterable from an iterator and use `iter` and `next` by hand"
  - "Rewrite a `for` loop as the `while` loop Python actually runs"
  - "Write iterator classes with `__iter__` and `__next__`, and containers that can be iterated many times"
  - "Use the built-in and `itertools` tools that consume and produce iterators lazily"
---

The same two-word statement, `for x in ...`, walks through a list, the characters of a
string, the keys of a dictionary, the lines of a file, the numbers of
`range(10**12)` and the rows of a database query. A trillion-element range does not
build a trillion numbers first: the loop starts instantly. A file of 50 GB does not have to
fit in memory. How can one statement handle such different things, and how does it get away
with not building everything in advance?

The answer is a tiny contract of two special methods, the **iteration protocol**. In this
lesson you will take the `for` loop apart, rebuild it by hand, write objects that plug into
it, and meet the toolkit that makes iteration one of Python's great strengths. The next
lesson turns this into generators and lazy pipelines.

## Iterables and iterators

Two words sound alike but mean different things:

* An **iterable** is any object you can loop over: something that can *give you* an
  iterator. Lists, strings, tuples, dicts, sets, ranges and files are iterables. In data
  model terms: its type has `__iter__` (or the older `__getitem__` fallback from lesson 1).
* An **iterator** is the object that does the actual stepping. It remembers where it is,
  and each time you ask, it hands over the next item. Its type has `__next__`, which
  returns the next item or raises the exception **`StopIteration`** when there are no
  more.

The built-in `iter(x)` asks an iterable for a fresh iterator; the built-in `next(it)`
asks an iterator for its next item.

```python run
colours = ["red", "green", "blue"]
it = iter(colours)          # ask the list for an iterator
print(type(it).__name__)    # list_iterator: a separate object
print(next(it))
print(next(it))
print(next(it))
try:
    next(it)                # nothing left
except StopIteration:
    print("StopIteration: the iterator is exhausted")
print("the list is unchanged:", colours)
```

The list did not change. The list is the *data*; the iterator is a *bookmark* in it. You can
have several independent bookmarks into one list:

```python run
letters = "abc"
it1 = iter(letters)
it2 = iter(letters)
print(next(it1), next(it1), next(it2))   # a b a: independent positions
```

`next` also takes a default, returned instead of raising `StopIteration`:

```python run
it = iter([10])
print(next(it, "done"), next(it, "done"))
```

Finally, an iterator is itself iterable: calling `iter` on an iterator returns **the same
iterator**. That rule lets you pass an iterator anywhere an iterable is expected.

```python run
it = iter([1, 2, 3])
print(iter(it) is it)      # True: iter(iterator) gives back the iterator itself
```

## What `for` really does

Every `for` loop is shorthand for a `while` loop with the protocol inside it. This loop

```python run
for c in "hey":
    print(c.upper())
```

runs as if you had written:

```python run
_it = iter("hey")               # 1. get an iterator from the iterable
while True:
    try:
        c = next(_it)           # 2. ask for the next item
    except StopIteration:
        break                   # 3. StopIteration ends the loop quietly
    print(c.upper())            # 4. run the body with the item
```

Everything that loops in Python goes through these same steps: `for`, comprehensions,
`list(x)`, `tuple(x)`, `sum`, `max`, `sorted`, `"".join(x)`, tuple unpacking `a, b = x`,
`in` (when there is no `__contains__`), `zip`, `enumerate`... That is why they all accept
the same wide range of objects: they only need something that answers `iter()`.

:::example Looping with two iterators at once
**Problem.** You have the scores of a quiz in order, and you want to print each score
together with the change from the previous one, without indexing and without building a
second list.

**Plan.** Take one iterator. Use `next` once by hand to get the first score, then let a
`for` loop consume the *same* iterator for the rest, remembering the previous value.

**Solution.**

1. Get an iterator with `iter(scores)`.
2. Call `next` once to read the first score (with a default in case the list is empty).
3. Loop over the rest of the same iterator, printing the change, and update `previous`.

```python run
scores = [55, 61, 58, 70, 70]
it = iter(scores)
previous = next(it, None)
if previous is not None:
    print(f"{previous:3}")
for score in it:                    # continues where next() left off
    change = score - previous
    print(f"{score:3}  ({change:+d})")
    previous = score
```

**Check.** The changes are +6, -3, +12 and +0, matching the data. The `for` loop called
`iter(it)`, got `it` itself back (an iterator is its own iterator), and carried on from the
second item. If you had written `for score in scores:` instead, the loop would have started
again from 55.
:::

## Writing an iterator class

To write your own iterator, define two methods:

* `__next__(self)`: return the next item, or `raise StopIteration` when finished.
* `__iter__(self)`: return `self`, so that the iterator can be used in a `for` loop.

```python run
class Countdown:
    """Counts down from start to 1."""
    def __init__(self, start):
        self.current = start

    def __iter__(self):
        return self

    def __next__(self):
        if self.current <= 0:
            raise StopIteration
        value = self.current
        self.current -= 1
        return value

for n in Countdown(3):
    print(n)
print(list(Countdown(5)))
print(sum(Countdown(100)))     # 5050: works with every iteration tool
```

An iterator produces each value only when asked. Nothing stops it from being **infinite**,
as long as whoever consumes it stops at some point:

```python run
class Fibonacci:
    """The Fibonacci numbers 0, 1, 1, 2, 3, 5, ... forever."""
    def __init__(self):
        self.a, self.b = 0, 1
    def __iter__(self):
        return self
    def __next__(self):
        value = self.a
        self.a, self.b = self.b, self.a + self.b
        return value

for i, f in enumerate(Fibonacci()):
    if f > 100:
        break
    print(f, end=" ")
print()
```

This is the meaning of **lazy**: values are computed on demand, one at a time, instead of
**eagerly** all at once. Lazy iteration is how `range(10**12)` and a 50 GB file can be looped
over without exhausting memory: only the current item exists at any moment.

## Iterables versus iterators: the one-shot trap

An iterator is a bookmark that only moves forwards. Once it reaches the end, it stays
**exhausted**, and looping over it again silently gives nothing:

```python run
squares = map(lambda x: x * x, [1, 2, 3])   # map returns an iterator
print(list(squares))
print(list(squares))                        # [] - already used up
print(sum(squares))                         # 0
```

This is the most common iterator bug, because nothing goes wrong loudly. A list, by contrast,
can be looped over any number of times, because each loop calls `iter(list)` and gets a
**fresh** iterator.

The lesson for your own classes: a **container** (something that holds data and should be
re-iterable) should not be its own iterator. Its `__iter__` should return a *new* iterator
object each time. Compare:

```python run
class BadRange:
    """Its own iterator: works once only."""
    def __init__(self, n):
        self.n, self.i = n, 0
    def __iter__(self):
        return self
    def __next__(self):
        if self.i >= self.n:
            raise StopIteration
        self.i += 1
        return self.i - 1

class RangeIterator:
    def __init__(self, n):
        self.n, self.i = n, 0
    def __iter__(self):
        return self
    def __next__(self):
        if self.i >= self.n:
            raise StopIteration
        self.i += 1
        return self.i - 1

class GoodRange:
    """A container: each loop gets a fresh RangeIterator."""
    def __init__(self, n):
        self.n = n
    def __iter__(self):
        return RangeIterator(self.n)

bad, good = BadRange(3), GoodRange(3)
print(list(bad), list(bad))       # [0, 1, 2] []
print(list(good), list(good))     # [0, 1, 2] [0, 1, 2]
pairs = [(x, y) for x in good for y in good]   # nested loops need two fresh iterators
print(len(pairs), "pairs")
print(len([(x, y) for x in bad for y in bad]), "pairs from bad")
```

`BadRange` also breaks nested loops: both loops share one bookmark. (Writing a whole second
class is tedious; the next lesson shows that a generator method does the same job in three
lines.)

| | Iterable (container) | Iterator |
|---|---|---|
| Has | `__iter__` returning a **new** iterator | `__next__`, and `__iter__` returning `self` |
| Can be looped over | many times | once |
| Examples | `list`, `str`, `dict`, `range`, `GoodRange` | `iter([1, 2])`, `map(...)`, `zip(...)`, `enumerate(...)`, an open file |
| Knows its length? | often (`len`) | usually not |

:::note Files are iterators
An open file is its own iterator over lines. That is why reading a file twice with two `for`
loops finds nothing the second time, unless you call `f.seek(0)` to rewind it.
:::

## The iteration toolkit

Because the protocol is universal, Python's standard library is full of tools that take
any iterable and many that return lazy iterators. Knowing them saves you from writing loops.

**Built-ins that return lazy iterators**: `enumerate`, `zip`, `map`, `filter`, `reversed`.
**Built-ins that consume an iterable**: `list`, `tuple`, `set`, `dict`, `sum`, `min`, `max`,
`sorted`, `any`, `all`, `str.join`.

```python run
names = ["Ada", "Alan", "Grace"]
years = [1815, 1912, 1906]
for i, (name, year) in enumerate(zip(names, years), start=1):
    print(i, name, year)

print(any(y < 1900 for y in years), all(len(n) > 2 for n in names))
print(max(zip(years, names)))                 # compares tuples: latest birth year
print(list(zip("abc", [1, 2])))               # zip stops at the shortest input
```

The module **`itertools`** holds the rest of the toolkit. A few of the most useful:

| Tool | Produces |
|---|---|
| `count(start, step)` | start, start+step, ... forever |
| `islice(it, stop)` / `islice(it, start, stop, step)` | a slice of any iterator, lazily |
| `takewhile(pred, it)` / `dropwhile(pred, it)` | items while the condition holds / after it fails |
| `chain(a, b, ...)` | all items of `a`, then of `b`, ... |
| `accumulate(it)` | running totals (or running results of any function) |
| `groupby(it, key)` | runs of consecutive items with the same key |
| `pairwise(it)` | overlapping pairs `(a, b), (b, c), ...` (Python 3.10+) |
| `product`, `permutations`, `combinations` | combinatorial iterators |
| `tee(it, n)` | `n` independent iterators from one |

```python run
from itertools import count, islice, takewhile, chain, accumulate, groupby, pairwise

print(list(islice(count(10, 5), 4)))                  # first 4 of 10, 15, 20, ...
print(list(takewhile(lambda x: x * x < 50, count(1))))
print(list(chain("ab", [1, 2], range(3))))
print(list(accumulate([3, 1, 4, 1, 5])))              # running totals
print(list(pairwise([1, 4, 9, 16])))
data = "aaabccdddd"
print([(key, len(list(group))) for key, group in groupby(data)])   # run-length encoding
```

`islice` deserves special attention: it is how you take "the first *n*" items of something
infinite or something you do not want to read in full.

There is one more form of `iter` worth knowing: `iter(func, sentinel)` calls `func()` again
and again, yielding the results, until a result equals `sentinel`. It turns a "call until
done" API into an iterator:

```python run
import random
random.seed(4)
roll = lambda: random.randint(1, 6)
print("rolls until the first six:", list(iter(roll, 6)))
```

:::example A sliding window over readings, lazily
**Problem.** A sensor produces readings as an iterator (you cannot index it, and it may be
long). Print every reading that is more than 20% above the previous one, with its position.

**Plan.** We need consecutive pairs, so `pairwise` from `itertools`; positions come from
`enumerate`. Everything stays lazy: no list is built.

**Solution.**

1. Pair each reading with the next using `pairwise`.
2. Number the pairs with `enumerate(..., start=1)`: pair *k* ends at reading *k*.
3. Keep the pairs where `b > 1.2 * a`.

```python run
from itertools import pairwise

def readings():
    return iter([10.0, 10.5, 13.0, 12.0, 15.1, 15.0, 30.0])

for pos, (a, b) in enumerate(pairwise(readings()), start=1):
    if b > 1.2 * a:
        print(f"reading {pos}: {a} -> {b} (+{(b - a) / a:.0%})")
```

**Check.** $13.0 / 10.5 \approx 1.24$, $15.1 / 12.0 \approx 1.26$ and $30.0 / 15.0 = 2$: three
jumps, at positions 2, 4 and 6 (counting from 0). The program would work the same on a
billion readings, holding only two at a time.
:::

:::warning Common mistakes with iterators
1. **Reusing an exhausted iterator.** The second `list(m)` of a `map`, `filter`, `zip` or
   file gives `[]` without any error. If you need the data twice, store it in a list once:
   `items = list(m)`.
2. **Making a container its own iterator.** Return a new iterator from `__iter__` if your
   object should be looped over more than once or in nested loops.
3. **Forgetting `raise StopIteration`.** A `__next__` that just falls off the end returns
   `None` forever, giving an infinite loop of `None`s.
4. **Calling `len` on an iterator.** `len(map(...))` raises `TypeError`: iterators usually do
   not know how many items are left. Count with `sum(1 for _ in it)`, which uses it up.
5. **Changing a list while iterating over it.** Removing items from a list inside
   `for x in that_list:` makes the iterator skip items, because its index keeps moving. Loop
   over a copy (`for x in list(items):`) or build a new list. Changing a dict's size during
   iteration raises `RuntimeError`.
6. **Looping infinite iterators eagerly.** `list(count())` never finishes. Use `islice` or
   `takewhile` to bound it.
:::

:::quiz Quick check
- q: "What does this print? `it = iter([1, 2, 3]); next(it); print(list(it), list(it))`"
  options: ["`[1, 2, 3] [1, 2, 3]`", "`[2, 3] [2, 3]`", "`[2, 3] []`", "`[1, 2, 3] []`"]
  answer: C
  solution: |
    1. `next(it)` consumes the first item, 1.
    2. The first `list(it)` takes the rest: `[2, 3]`. Now the iterator is exhausted.
    3. The second `list(it)` gets nothing: `[]`.
    4. So the output is **`[2, 3] []`**. A and D forget the `next`; B forgets that iterators are one-shot.
- q: "Which of these are iterators (not just iterables)? Select all that apply."
  type: multi
  options: ["`[1, 2, 3]`", "`iter([1, 2, 3])`", "`zip('ab', 'cd')`", "`range(5)`", "`enumerate('xyz')`"]
  answer: [B, C, E]
  solution: |
    1. A list is iterable but not an iterator: it has no `__next__`, and `iter(list)` builds a new `list_iterator` each time.
    2. `iter([1, 2, 3])` is a `list_iterator`: an iterator.
    3. `zip` and `enumerate` return lazy iterator objects: `next` works on them directly.
    4. `range(5)` is a re-iterable sequence (it has `len` and indexing) but not an iterator: `next(range(5))` raises `TypeError`.
    5. So the iterators are **B, C and E**.
- q: "Inside a `for` loop, what ends the loop when the data runs out?"
  options: ["`next` returns `None`", "`next` raises `StopIteration`, which the loop catches", "The loop checks `len` before each step", "`__iter__` returns `False`"]
  answer: B
  solution: |
    1. The loop calls `next` on its iterator each time round.
    2. When there is nothing left, `__next__` raises `StopIteration`; the `for` statement catches it and stops quietly.
    3. So **B**. A is wrong because `None` is a perfectly good item; C is wrong because iterators need not have a length; D is not part of the protocol.
- q: "A class's `__iter__` returns `self`, and its `__next__` produces 0, 1, 2 and then stops. How many pairs does `[(a, b) for a in obj for b in obj]` contain?"
  options: ["9", "3", "2", "0"]
  answer: C
  solution: |
    1. Both loops call `iter(obj)` and get the **same** iterator, because `__iter__` returns `self`.
    2. The outer loop takes `a = 0`.
    3. The inner loop then takes 1 and 2 from that same iterator, giving `(0, 1)` and `(0, 2)`, and exhausts it.
    4. The outer loop asks for its next item, finds the iterator exhausted, and stops.
    5. So there are **2** pairs. A (9) is what a re-iterable container would give; B and D come from guessing that the inner loop runs once per item or not at all.
:::

## Exercises

:::exercise [easy] First item or a default
Write `first(iterable, default=None)` that returns the first item of any iterable (list,
string, generator, iterator...) or `default` if it is empty. Do not use indexing, because
iterators cannot be indexed.

```python starter
def first(iterable, default=None):
    # your code here
    pass
```

```python tests
assert first([7, 8, 9]) == 7
assert first("hello") == "h"
assert first([]) is None
assert first([], default=0) == 0
assert first(x * x for x in range(3, 10)) == 9, "generators cannot be indexed"
assert first(iter({"only"})) == "only"
```

:::solution
```python
def first(iterable, default=None):
    return next(iter(iterable), default)
```
`iter` turns any iterable into an iterator (an iterator gives back itself), and `next` with a
second argument returns that default instead of raising `StopIteration`.
:::
:::

:::exercise [easy] A for loop without for
Write `total(iterable)` that adds up the items of any iterable using `iter`, `next` and a
`while` loop, **without** using `for`, `sum` or a comprehension.

```python starter
def total(iterable):
    # your code here
    pass
```

```python tests
assert total([1, 2, 3]) == 6
assert total([]) == 0
assert total(range(101)) == 5050
assert total(iter([0.5, 0.25])) == 0.75
```

:::solution
```python
def total(iterable):
    it = iter(iterable)
    result = 0
    while True:
        try:
            item = next(it)
        except StopIteration:
            return result
        result += item
```
This is exactly what `for` does for you: get an iterator, call `next` until
`StopIteration`, and stop quietly at that point.
:::
:::

:::exercise [medium] A stepping iterator
Write an iterator class `Step(start, stop, step)` that produces `start`, `start + step`,
`start + 2*step`, ... while the value is **less than** `stop`. It must work with floats
(unlike `range`) and be a proper iterator: `iter(s) is s`.

```python starter
class Step:
    def __init__(self, start, stop, step):
        pass
```

```python tests
assert list(Step(0, 5, 2)) == [0, 2, 4]
assert list(Step(0, 1, 0.25)) == [0, 0.25, 0.5, 0.75]
s = Step(1, 3, 1)
assert iter(s) is s, "an iterator's __iter__ must return self"
assert next(s) == 1 and next(s) == 2
try:
    next(s)
    assert False, "should raise StopIteration at the end"
except StopIteration:
    pass
assert list(Step(5, 1, 1)) == []
```

:::hint
Keep the current value as state. In `__next__`, check whether it has reached `stop` first,
then save it, advance it, and return the saved value. To avoid rounding drift with floats,
you can count steps: value number `k` is `start + k * step`.
:::

:::solution
```python
class Step:
    def __init__(self, start, stop, step):
        self.start, self.stop, self.step = start, stop, step
        self.k = 0

    def __iter__(self):
        return self

    def __next__(self):
        value = self.start + self.k * self.step
        if value >= self.stop:
            raise StopIteration
        self.k += 1
        return value
```
Computing `start + k * step` instead of repeatedly adding `step` keeps float errors from
accumulating: adding 0.1 ten times does not give exactly 1.0, but `10 * 0.1` happens to.
The class returns `self` from `__iter__`, so it is a one-shot iterator, like `map`.
:::
:::

:::exercise [medium] Chunks
Write `chunked(iterable, n)` that returns a **list** of lists, each holding `n` consecutive
items (the last one may be shorter). It must work for any iterable, including iterators that
cannot be indexed or measured with `len`. Use `itertools.islice`.

```python starter
from itertools import islice

def chunked(iterable, n):
    # your code here
    pass
```

```python tests
assert chunked([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
assert chunked("abcdef", 3) == [["a", "b", "c"], ["d", "e", "f"]]
assert chunked([], 4) == []
assert chunked(iter(range(7)), 3) == [[0, 1, 2], [3, 4, 5], [6]]
assert chunked((x for x in range(4)), 10) == [[0, 1, 2, 3]]
```

:::hint
Make **one** iterator with `iter(iterable)` first. Then, repeatedly, take
`list(islice(it, n))`; because it is the same iterator each time, each chunk continues where
the last one stopped. An empty chunk means you are finished.
:::

:::solution
```python
from itertools import islice

def chunked(iterable, n):
    it = iter(iterable)
    chunks = []
    while True:
        chunk = list(islice(it, n))
        if not chunk:
            return chunks
        chunks.append(chunk)
```
The key step is `it = iter(iterable)`. If you called `islice(iterable, n)` on a *list*
every time, each call would start again from the beginning and loop forever. Sharing one
iterator is the "bookmark" idea: each `islice` advances the same bookmark. (Python 3.12
added `itertools.batched`, which does this lazily and yields tuples.)
:::
:::

:::exercise [hard] Peek ahead
Parsers often need to look at the next item without consuming it. Write a class
`Peekable(iterable)` that is an iterator over the same items, with an extra method
`peek(default=...)` that returns the next item without advancing. If there is no next item,
`peek()` returns the default if one was given and raises `StopIteration` otherwise. Also make
`bool(p)` true exactly when there is at least one more item.

```python starter
class Peekable:
    def __init__(self, iterable):
        pass
```

```python tests
p = Peekable([1, 2, 3])
assert p.peek() == 1 and p.peek() == 1, "peek must not advance"
assert next(p) == 1
assert p.peek() == 2 and next(p) == 2
assert bool(p)
assert list(p) == [3]
assert not p
assert p.peek("end") == "end"
try:
    p.peek()
    assert False, "peek with no default must raise StopIteration at the end"
except StopIteration:
    pass
q = Peekable(x for x in "ab")
assert q.peek() == "a" and list(q) == ["a", "b"]
assert iter(q) is q
```

:::hint
Keep a one-item buffer. `peek` fills the buffer from the underlying iterator if it is empty;
`__next__` returns the buffered item if there is one, otherwise takes the next item from the
underlying iterator. You need a way to say "the buffer is empty" that cannot be confused
with a real item such as `None`: a private sentinel object, `_EMPTY = object()`, works.
To accept an optional default, use another sentinel as the parameter's default value.
:::

:::solution
```python
_EMPTY = object()        # marks an empty buffer: no real item can be this object
_NO_DEFAULT = object()   # marks "peek was called without a default"

class Peekable:
    def __init__(self, iterable):
        self._it = iter(iterable)
        self._buffer = _EMPTY

    def __iter__(self):
        return self

    def __next__(self):
        if self._buffer is not _EMPTY:
            item, self._buffer = self._buffer, _EMPTY
            return item
        return next(self._it)          # raises StopIteration at the end

    def peek(self, default=_NO_DEFAULT):
        if self._buffer is _EMPTY:
            try:
                self._buffer = next(self._it)
            except StopIteration:
                if default is _NO_DEFAULT:
                    raise
                return default
        return self._buffer

    def __bool__(self):
        return self.peek(_EMPTY) is not _EMPTY
```
A fresh `object()` is a **sentinel**: compared with `is`, it can never be mistaken for a
real item, even `None` or `False`. We need two of them. `_NO_DEFAULT` lets `peek` tell "no
default given" from "default=None". `_EMPTY` marks an empty buffer, and `__bool__` asks "is
there another item?" by peeking with `_EMPTY` as the default: getting `_EMPTY` back can only
mean the iterator is exhausted. (Using one sentinel for both jobs is a real bug: `__bool__`
would then look like "no default given" and raise at the end.) `__next__` lets the underlying `StopIteration` propagate, so a
`for` loop ends normally.
:::
:::

:::exercise [hard] Round robin
Write an iterator class `RoundRobin(*iterables)` that takes one item from each iterable in
turn, skipping iterables that have run out, until all are exhausted. For example
`RoundRobin("ABC", "D", "EF")` produces `A D E B F C`.

```python starter
class RoundRobin:
    def __init__(self, *iterables):
        pass
```

```python tests
assert "".join(RoundRobin("ABC", "D", "EF")) == "ADEBFC"
assert list(RoundRobin([1, 2], [], [3])) == [1, 3, 2]
assert list(RoundRobin()) == []
assert list(RoundRobin(iter(range(3)), (x * 10 for x in range(2)))) == [0, 0, 1, 10, 2]
r = RoundRobin("ab")
assert iter(r) is r
```

:::hint
Keep a list of *iterators* (call `iter` on each input) and an index of whose turn it is. In
`__next__`, loop: if the list is empty, raise `StopIteration`; otherwise try `next` on the
current iterator. If it is exhausted, remove it from the list (do not advance the index,
because the next iterator has slid into its place). If it gave an item, advance the index
(wrapping round) and return the item.
:::

:::solution
```python
class RoundRobin:
    def __init__(self, *iterables):
        self._its = [iter(x) for x in iterables]
        self._i = 0

    def __iter__(self):
        return self

    def __next__(self):
        while self._its:
            self._i %= len(self._its)          # wrap round after removals
            it = self._its[self._i]
            try:
                item = next(it)
            except StopIteration:
                del self._its[self._i]         # drop it; the next one moves into slot i
                continue
            self._i += 1
            return item
        raise StopIteration
```
The `while` loop is needed because one call to `__next__` may meet several exhausted
iterators in a row before finding an item. Removing an exhausted iterator shifts the later
ones down by one, so the index already points at "the next one"; the `%=` handles wrapping
both after a normal step and after removing the last iterator in the list.
:::
:::

:::summary
- An **iterable** can produce an iterator (`__iter__`); an **iterator** produces items one at a time (`__next__`) and raises **`StopIteration`** at the end. `iter(x)` and `next(it, default)` use the protocol by hand.
- `for x in obj:` means: `it = iter(obj)`, then call `next(it)` until `StopIteration`. Comprehensions, `list`, `sum`, `zip`, unpacking and `in` all use the same protocol.
- An iterator's `__iter__` returns `self`. A re-iterable container's `__iter__` returns a **new** iterator each time.
- Iterators are **lazy** and **one-shot**: they compute values on demand, can be infinite, and once exhausted silently give nothing.
- `enumerate`, `zip`, `map`, `filter` and `reversed` return lazy iterators; `itertools` adds `count`, `islice`, `takewhile`, `chain`, `accumulate`, `groupby`, `pairwise` and more. `iter(func, sentinel)` turns repeated calls into an iterator.
:::
