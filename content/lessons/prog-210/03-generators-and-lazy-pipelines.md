---
title: "Generators and lazy pipelines"
minutes: 80
objectives:
  - "Write generator functions with `yield` and trace exactly when their code runs"
  - "Use generator expressions and explain their memory advantage over lists"
  - "Build lazy pipelines of small generator stages that process data of any size in constant memory"
  - "Delegate with `yield from`, write recursive generators, and clean up with `try`/`finally` and `close`"
---

A web server writes one line to its access log for every request. A busy one produces tens
of gigabytes a day. Suppose you are asked: *how many requests failed with a 5xx error
yesterday, and which paths failed most?* The obvious program reads the file into a list of
lines, parses them into a list of records, filters them into another list, and counts. On a
30 GB file it dies with a `MemoryError` before it counts anything.

The fix is not a bigger computer. It is to process the data **one line at a time**, through
a chain of small steps, so that only one line exists in memory at any moment. In the last
lesson you saw that iterators make this possible, but writing an iterator class for every
step is laborious. **Generators** let you write the same iterators as ordinary-looking
functions, and chains of them, called **pipelines**, are one of the most useful patterns in
Python.

## `yield`: functions that pause

A **generator function** is any function that contains the keyword `yield`. Calling it does
**not** run its body. It returns a **generator object**, which is an iterator. Each call of
`next` runs the body until the next `yield`, hands out the yielded value, and **pauses** there,
with all local variables kept. The following `next` resumes right after that `yield`.

```python run
def countdown(n):
    print("  (starting)")
    while n > 0:
        print(f"  (about to yield {n})")
        yield n
        print(f"  (resumed after {n})")
        n -= 1
    print("  (finished)")

gen = countdown(2)
print("created:", gen)      # nothing printed by the body yet
print("next ->", next(gen))
print("next ->", next(gen))
try:
    next(gen)
except StopIteration:
    print("StopIteration")
```

Read the output carefully, because it shows the whole mechanism:

1. `countdown(2)` printed nothing: calling a generator function only creates the generator.
2. The first `next` ran from the start to the first `yield` and paused.
3. The second `next` resumed *inside* the loop, printed "resumed after 2", went round, and
   paused at the next `yield`.
4. The third `next` resumed, left the loop, printed "finished" and fell off the end of the
   function. Falling off the end (or `return`) raises `StopIteration`.

Because a generator is an iterator, everything from the last lesson works on it: `for`,
`list`, `sum`, `zip`, `islice`. Here is the `Countdown` iterator class from lesson 2 as a
generator: the state (`n`) and the "where was I?" bookkeeping are handled by Python.

```python run
def countdown(n):
    while n > 0:
        yield n
        n -= 1

print(list(countdown(5)))
print(sum(countdown(100)))
for x in countdown(3):
    print(x, end=" ")
print()

def fibonacci():
    a, b = 0, 1
    while True:            # infinite, and that's fine: it's lazy
        yield a
        a, b = b, a + b

from itertools import islice
print(list(islice(fibonacci(), 12)))
```

Generators also fix the re-iteration problem from lesson 2 in the neatest way: make the
container's `__iter__` a generator method. Each loop calls `__iter__` and gets a **new**
generator.

```python run
class Deck:
    def __init__(self, cards):
        self.cards = list(cards)
    def __iter__(self):              # a generator method: a fresh iterator per loop
        for card in self.cards:
            yield card

d = Deck(["A", "K", "Q"])
print(list(d), list(d))
print([(a, b) for a in d for b in d if a != b][:3])
```

## Generator expressions

For simple cases there is a shorter form. A **generator expression** looks like a list
comprehension with round brackets instead of square ones:

```python run
squares_list = [x * x for x in range(5)]   # a list: all values built now
squares_gen = (x * x for x in range(5))    # a generator: values built on demand
print(squares_list)
print(squares_gen)
print(list(squares_gen))
print(sum(x * x for x in range(5)))        # brackets can be dropped as the only argument
```

The difference is memory. A list holds every element at once; a generator holds only its
current state.

```python run
import sys
n = 1_000_000
as_list = [x * x for x in range(n)]
as_gen = (x * x for x in range(n))
print(f"list:      {sys.getsizeof(as_list):>10,} bytes (plus the int objects themselves)")
print(f"generator: {sys.getsizeof(as_gen):>10,} bytes")
print(sum(as_list) == sum(as_gen))
```

The list needs several megabytes just for its table of references; the generator needs a
couple of hundred bytes, however large `n` is. When you only need to pass over the values
once, **prefer a generator expression**. When you need them several times, or need `len`,
indexing or sorting, build a list.

## Lazy pipelines

A **pipeline** is a chain of stages where each stage is a generator that consumes the
previous one. Data flows through **one item at a time**: when the final consumer asks for an
item, the request travels backwards up the chain, and a single item travels forwards through
every stage.

```text
 source ──> strip ──> skip blanks/comments ──> parse ──> keep errors ──> count
 (lines)   (lines)        (lines)            (records)    (records)     (consumer)
```

We will use an `io.StringIO` object as the file. It behaves exactly like an open text file
(iterating over it gives lines), so the same code works on a real 30 GB file opened with
`open(path)`.

```python run
import io

LOG = """\
# sample access log: ip method path status bytes
10.0.0.1 GET /index.html 200 5120
10.0.0.2 GET /api/users 500 0

10.0.0.1 POST /api/login 200 312
10.0.0.3 GET /api/users 503 0
10.0.0.2 GET /missing 404 210
10.0.0.4 GET /api/orders 500 0
"""

def stripped(lines):
    for line in lines:
        yield line.strip()

def meaningful(lines):
    for line in lines:
        if line and not line.startswith("#"):
            yield line

def parsed(lines):
    for line in lines:
        ip, method, path, status, size = line.split()
        yield {"ip": ip, "method": method, "path": path,
               "status": int(status), "bytes": int(size)}

def server_errors(records):
    return (r for r in records if r["status"] >= 500)   # a generator expression is a stage too

source = io.StringIO(LOG)                      # use open("access.log") for a real file
pipeline = server_errors(parsed(meaningful(stripped(source))))
print(pipeline)                                # nothing has been read yet
for record in pipeline:
    print(record["status"], record["path"])
```

Each stage is a few lines, does one job, and can be tested on its own with a small list.
Nothing is read until the `for` loop at the end starts pulling. To see the one-at-a-time flow
for yourself, add tracing:

```python run
def traced(name, items):
    for item in items:
        print(f"  {name} passes {item!r}")
        yield item

nums = traced("source", [1, 2, 3, 4])
doubled = traced("double", (n * 2 for n in nums))
big = traced("filter", (n for n in doubled if n > 4))
print("first result:", next(big))
```

The first result needed only three source items; item 4 was never touched. That is
**laziness**: work is done only when, and only as far as, someone asks. It means pipelines can
stop early (`next`, `any`, `islice`, `break`) without paying for the rest of the data.

:::example Which paths failed most?
**Problem.** Using the log above, report the number of 5xx errors per path, most frequent
first, reading the log only once and in constant memory (apart from the counts themselves).

**Plan.** Reuse the stages. The consumer at the end is a `collections.Counter`, which can be
fed any iterable. A generator expression extracts the paths.

**Solution.**

1. Build the same pipeline up to `server_errors`.
2. Feed `r["path"] for r in errors` to `Counter`, which consumes it item by item.
3. Print `most_common()`.

```python run
import io
from collections import Counter

LOG = """\
10.0.0.1 GET /index.html 200 5120
10.0.0.2 GET /api/users 500 0
10.0.0.1 POST /api/login 200 312
10.0.0.3 GET /api/users 503 0
10.0.0.2 GET /missing 404 210
10.0.0.4 GET /api/orders 500 0
"""

def parsed(lines):
    for line in lines:
        line = line.strip()
        if not line:
            continue
        ip, method, path, status, size = line.split()
        yield {"path": path, "status": int(status), "bytes": int(size)}

errors = (r for r in parsed(io.StringIO(LOG)) if r["status"] >= 500)
counts = Counter(r["path"] for r in errors)
for path, n in counts.most_common():
    print(f"{n}  {path}")
```

**Check.** The log has three 5xx lines: two for `/api/users` (500 and 503) and one for
`/api/orders`. The output matches. Memory use does not grow with the size of the log, only
with the number of distinct failing paths.
:::

## `yield from` and recursive generators

Sometimes a generator wants to hand out *all* the items of another iterable.
`yield from iterable` does exactly that: it is shorthand for
`for x in iterable: yield x` (and more, as the aside below explains).

```python run
def chain(*iterables):
    for it in iterables:
        yield from it

print(list(chain("ab", [1, 2], range(3))))
```

`yield from` shines in **recursive generators**, where a generator calls itself on smaller
parts of the data and passes their items up. Walking a tree is the classic case:

```python run
tree = {
    "name": "root",
    "children": [
        {"name": "docs", "children": [{"name": "intro.md", "children": []}]},
        {"name": "src", "children": [
            {"name": "main.py", "children": []},
            {"name": "util", "children": [{"name": "io.py", "children": []}]},
        ]},
    ],
}

def walk(node, depth=0):
    yield depth, node["name"]
    for child in node["children"]:
        yield from walk(child, depth + 1)     # pass up everything below this child

for depth, name in walk(tree):
    print("    " * depth + name)
```

:::example Flattening nested lists
**Problem.** Write a generator `flatten(items)` that yields every non-list value inside an
arbitrarily nested list, in order: `[1, [2, [3, 4]], [], 5]` gives 1, 2, 3, 4, 5.

**Plan.** A list is either a leaf value or a list of smaller nested lists. Recurse with
`yield from` on sub-lists; yield anything else directly.

**Solution.**

```python run
def flatten(items):
    for item in items:
        if isinstance(item, list):
            yield from flatten(item)    # 1. a sub-list: yield all of its leaves
        else:
            yield item                  # 2. a leaf: yield it

print(list(flatten([1, [2, [3, 4]], [], 5])))
print(sum(flatten([[1, 2], [3, [4, [5, [6]]]]])))
```

**Check.** The first call yields 1, then recurses into `[2, [3, 4]]`, which yields 2 and
recurses into `[3, 4]`... The empty list yields nothing. Output: `[1, 2, 3, 4, 5]`, and the
second sum is $1 + 2 + \dots + 6 = 21$.
:::

## The life of a generator: return, close and cleanup

A generator can be in one of four states: created (not started), suspended at a `yield`,
running, or closed. The standard library function `inspect.getgeneratorstate` shows which.

```python run
import inspect

def g():
    yield 1
    yield 2
    return "summary"          # return in a generator ends it; the value rides on StopIteration

gen = g()
print(inspect.getgeneratorstate(gen))
print(next(gen), inspect.getgeneratorstate(gen))
print(next(gen))
try:
    next(gen)
except StopIteration as stop:
    print("StopIteration carrying:", stop.value)
print(inspect.getgeneratorstate(gen))
```

A `for` loop ignores the return value. `yield from` is the one construct that receives it:
`result = yield from sub()` gets whatever `sub` returned.

What if a consumer stops early, say with `break`? The generator is left suspended. When it is
**closed**, either explicitly with `gen.close()` or when Python discards it, Python raises the
special exception `GeneratorExit` *at the paused `yield`*, so any `finally` block runs. That
is how a generator can clean up after itself:

```python run
def read_records(name):
    print(f"  open {name}")
    try:
        for i in range(1_000_000):
            yield f"{name}:{i}"
    finally:
        print(f"  close {name}")       # runs on exhaustion, on error and on close()

gen = read_records("big.log")
for rec in gen:
    print(rec)
    if rec.endswith(":2"):
        break
gen.close()                             # explicit: cleanup happens now
print("done")
```

In CPython a generator that nobody refers to any more is closed straight away, so the
`finally` would also have run without `close()`; but other Python implementations may delay
it. When cleanup matters (an open file, a network connection), close the generator explicitly,
or better, use a context manager, which is lesson 6. A generator that opens a file is safest
written as:

```python
def lines_of(path):
    with open(path) as f:       # the file is closed when the generator finishes or is closed
        yield from f
```

:::aside Generators that receive values: `send`
`yield` is also an expression. `x = yield value` hands out `value` and then pauses; when the
consumer calls `gen.send(data)` instead of `next(gen)`, the generator resumes and `x` becomes
`data`. This turns generators into **coroutines** that consume a stream of inputs:

```python run
def averager():
    total, count, average = 0.0, 0, None
    while True:
        x = yield average          # hand out the current average, wait for a number
        total += x
        count += 1
        average = total / count

avg = averager()
next(avg)                          # "prime" it: run to the first yield
for reading in [10, 20, 60]:
    print(avg.send(reading))
```

This idea grew into Python's `async`/`await`, which you will meet in the Systems track. For
everyday data processing, plain `next`-driven generators are all you need.
:::

:::warning Common mistakes with generators
1. **Expecting the body to run on call.** `g = gen()` runs nothing. Errors in the body (and
   prints) appear only when someone iterates. A generator that is never iterated does
   nothing at all.
2. **Iterating twice.** A generator is an iterator, so it is one-shot: a second loop over the
   same generator object is empty. Call the generator function again for a fresh one.
3. **`return` in place of `yield`.** `return x` inside a generator does not hand `x` to a
   `for` loop; it ends the generator. And a function with `yield` *anywhere* in it is a
   generator, even if that `yield` is in a branch that never runs.
4. **Raising `StopIteration` inside a generator.** To end a generator, `return`. Since Python
   3.7, a `StopIteration` that escapes from inside a generator body (for example from a bare
   `next(other)` at the end of the data) is turned into `RuntimeError`. Use
   `next(other, default)` or catch it and `return`.
5. **Holding everything anyway.** `list(stage)` or `sorted(stage)` in the middle of a
   pipeline pulls the whole stream into memory, undoing the point. Sorting genuinely needs all
   the data; counting, filtering and summing do not.
6. **Late evaluation surprises.** Only the first `for` clause of a generator expression is
   evaluated immediately; conditions and other names are looked up when items are produced.
   If you change a variable after building the generator, the generator sees the new value.
:::

:::quiz Quick check
- q: "What does this program print, line by line?"
  code: |
    def g():
        print("A")
        yield 1
        print("B")

    x = g()
    print("C")
    print(next(x))
  options: ["`A`, `C`, `1`", "`C`, `A`, `1`", "`C`, `A`, `1`, `B`", "`A`, `B`, `C`, `1`"]
  answer: B
  solution: |
    1. `x = g()` creates the generator; the body does not run, so nothing is printed.
    2. `print('C')` prints `C`.
    3. `next(x)` runs the body from the start: it prints `A`, reaches `yield 1`, and pauses, handing out 1, which is printed.
    4. `B` is never printed, because nothing asked for a second item.
    5. So the output is **C, A, 1**. A assumes the body runs at creation; C and D assume it runs past the `yield`.
- q: "Which of these use (almost) no extra memory however large `n` is? Select all that apply."
  type: multi
  options: ["`sum(x * x for x in range(n))`", "`sum([x * x for x in range(n)])`", "`max(x % 7 for x in range(n))`", "`sorted(x % 7 for x in range(n))[-1]`"]
  answer: [A, C]
  solution: |
    1. A passes a generator expression to `sum`, which consumes one value at a time: constant memory.
    2. B builds a full list of `n` squares first, then sums it: memory grows with `n`.
    3. C is lazy like A: `max` keeps only the best value so far.
    4. D gives the same answer as C, but `sorted` must hold all `n` values to sort them.
    5. So **A and C**.
- q: "A generator has a `try`/`finally` around its loop. A consumer reads two items, then calls `gen.close()`. What happens?"
  options: ["Nothing: the `finally` only runs if the generator is exhausted", "`GeneratorExit` is raised at the paused `yield`, so the `finally` block runs", "The generator restarts from the beginning", "A `RuntimeError` is raised in the consumer"]
  answer: B
  solution: |
    1. `close()` raises `GeneratorExit` inside the generator at the `yield` where it is paused.
    2. The exception unwinds the generator's body, so the `finally` block runs, then the generator is closed.
    3. `close()` itself returns normally (as long as the generator does not yield again), so **B**. A is the misconception this feature exists to fix; C and D do not happen.
- q: "What is `list(flatten([[1], [[2]], 3]))` for the recursive `flatten` from this lesson?"
  options: ["`[1, 2, 3]`", "`[[1], [[2]], 3]`", "`[1, [2], 3]`", "An error"]
  answer: A
  solution: |
    1. `[1]` is a list, so `yield from flatten([1])` yields 1.
    2. `[[2]]` is a list; its item `[2]` is a list too; recursion reaches 2 and yields it.
    3. `3` is not a list, so it is yielded directly.
    4. So the result is **`[1, 2, 3]`**. C would come from recursing only one level.
:::

## Exercises

:::exercise [easy] Squares up to n
Write a generator function `squares(n)` that yields $0^2, 1^2, \dots, (n-1)^2$.

```python starter
def squares(n):
    # your code here
    pass
```

```python tests
import inspect
assert inspect.isgeneratorfunction(squares), "use yield"
assert list(squares(5)) == [0, 1, 4, 9, 16]
assert list(squares(0)) == []
assert sum(squares(1000)) == sum(i * i for i in range(1000))
```

:::solution
```python
def squares(n):
    for i in range(n):
        yield i * i
```
The `yield` makes this a generator function: calling it returns an iterator, and each value
is computed only when the consumer asks for it.
:::
:::

:::exercise [easy] Long words, lazily
Write `long_words(words, n)` that returns a **generator expression** producing the words
longer than `n` characters, in upper case.

```python starter
def long_words(words, n):
    # your code here
    pass
```

```python tests
import types
g = long_words(["a", "tree", "elephant", "sky", "python"], 3)
assert isinstance(g, types.GeneratorType), "return a generator expression, not a list"
assert list(g) == ["TREE", "ELEPHANT", "PYTHON"]
assert list(long_words([], 1)) == []
assert next(long_words(iter(["hi", "hello"]), 2)) == "HELLO"
```

:::solution
```python
def long_words(words, n):
    return (w.upper() for w in words if len(w) > n)
```
Round brackets instead of square ones turn the comprehension into a generator expression,
which produces one word at a time. The test checks the type, because a list would give the
same values but hold them all at once.
:::
:::

:::exercise [medium] Running total
Write a generator `running_total(numbers)` that yields the running sum after each item:
`[3, 1, 4]` gives 3, 4, 8. It must work on infinite iterators (so it must not build a list).

```python starter
def running_total(numbers):
    # your code here
    pass
```

```python tests
from itertools import count, islice
assert list(running_total([3, 1, 4])) == [3, 4, 8]
assert list(running_total([])) == []
assert list(islice(running_total(count(1)), 5)) == [1, 3, 6, 10, 15], "must work lazily on infinite input"
assert list(running_total([0.5, 0.5])) == [0.5, 1.0]
```

:::hint
Keep a variable `total` that starts at 0. For each number, add it and `yield total`.
:::

:::solution
```python
def running_total(numbers):
    total = 0
    for x in numbers:
        total += x
        yield total
```
The local variable `total` survives between `yield`s because a paused generator keeps its
whole frame. The standard library's `itertools.accumulate` does the same thing.
:::
:::

:::exercise [medium] Sliding windows
Write a generator `windows(iterable, n)` that yields every run of `n` consecutive items as a
tuple: `windows([1, 2, 3, 4], 2)` yields `(1, 2)`, `(2, 3)`, `(3, 4)`. If there are fewer
than `n` items, it yields nothing. It must work on any iterator and hold at most `n` items.

```python starter
from collections import deque

def windows(iterable, n):
    # your code here
    pass
```

```python tests
assert list(windows([1, 2, 3, 4], 2)) == [(1, 2), (2, 3), (3, 4)]
assert list(windows("abcde", 3)) == [("a", "b", "c"), ("b", "c", "d"), ("c", "d", "e")]
assert list(windows([1, 2], 3)) == []
assert list(windows(iter(range(3)), 1)) == [(0,), (1,), (2,)]
from itertools import count, islice
assert list(islice(windows(count(), 2), 2)) == [(0, 1), (1, 2)]
```

:::hint
A `deque(maxlen=n)` drops its oldest item automatically when you append to a full one. Append
each item; whenever the deque holds `n` items, yield `tuple(window)` (a tuple copy, so later
changes to the deque do not affect what you already yielded).
:::

:::solution
```python
from collections import deque

def windows(iterable, n):
    window = deque(maxlen=n)
    for item in iterable:
        window.append(item)
        if len(window) == n:
            yield tuple(window)
```
Memory stays at `n` items whatever the input size. Yielding `tuple(window)` rather than the
deque itself matters: the deque keeps changing, so a consumer that stored the deque would see
every stored "window" change under it.
:::
:::

:::exercise [hard] Merge sorted streams
Write a generator `merge_sorted(*iterables)` that takes any number of iterables, each already
sorted, and yields all their items in sorted order. It must be lazy: it may hold at most one
pending item per input at a time, so `list()` of the inputs is not allowed. Do not use
`heapq.merge` or `sorted`.

```python starter
def merge_sorted(*iterables):
    # your code here
    pass
```

```python tests
assert list(merge_sorted([1, 4, 9], [2, 3, 10], [5])) == [1, 2, 3, 4, 5, 9, 10]
assert list(merge_sorted([], [1], [])) == [1]
assert list(merge_sorted()) == []
assert list(merge_sorted("adg", "beh", "cf")) == list("abcdefgh")
from itertools import count, islice
evens, odds = count(0, 2), count(1, 2)
assert list(islice(merge_sorted(evens, odds), 6)) == [0, 1, 2, 3, 4, 5], "must work on infinite inputs"
```

:::hint
Keep a list `heads` of `[current_item, iterator]` pairs, one per non-empty input (use
`next(it, sentinel)` to detect empty inputs). Repeatedly find the index of the smallest
current item, yield it, then replace it with the next item from the same iterator, or remove
the pair if that iterator is exhausted. For many inputs, the `heapq` module (but not
`heapq.merge`) makes "find the smallest" fast.
:::

:::solution
```python
def merge_sorted(*iterables):
    done = object()
    heads = []
    for iterable in iterables:
        it = iter(iterable)
        item = next(it, done)
        if item is not done:
            heads.append([item, it])
    while heads:
        i = min(range(len(heads)), key=lambda k: heads[k][0])   # index of the smallest head
        item, it = heads[i]
        yield item
        nxt = next(it, done)
        if nxt is done:
            del heads[i]
        else:
            heads[i][0] = nxt
```
Each input contributes exactly one "head" item at a time, so memory is proportional to the
number of inputs, not their lengths, which is why it works on infinite streams. Each step
costs $O(k)$ for $k$ inputs; replacing the `min` scan with a heap (the `heapq` module) brings
that to $O(\log k)$, which is what `heapq.merge` does. This is the merge step of merge sort,
and the way databases sort files too large for memory (external sorting).
:::
:::

:::exercise [hard] Records separated by blank lines
Many text formats store records as blocks of `key: value` lines separated by blank lines.
Write a generator `records(lines)` that takes an iterable of lines (with or without trailing
`"\n"`) and yields one dictionary per block. Ignore extra blank lines, strip whitespace around
keys and values, and split each line only at its first `:`.

```python starter
def records(lines):
    # your code here
    pass
```

```python tests
import io
text = """name: Ada
born: 1815

name: Alan
born: 1912
note: time: 1950s


name: Grace
"""
assert list(records(io.StringIO(text))) == [
    {"name": "Ada", "born": "1815"},
    {"name": "Alan", "born": "1912", "note": "time: 1950s"},
    {"name": "Grace"},
]
assert list(records([])) == []
assert list(records(["a: 1", "b: 2"])) == [{"a": "1", "b": "2"}], "the last block has no blank line after it"
assert list(records(["", "", "x:y", ""])) == [{"x": "y"}]
```

:::hint
Keep a `current` dictionary. On a non-blank line, split it with `line.split(":", 1)` and add
the pair. On a blank line, if `current` is not empty, yield it and start a new one. After the
loop, do not forget the last block if the input did not end with a blank line.
:::

:::solution
```python
def records(lines):
    current = {}
    for line in lines:
        line = line.strip()
        if not line:
            if current:
                yield current
                current = {}
            continue
        key, value = line.split(":", 1)
        current[key.strip()] = value.strip()
    if current:                 # the final block, if the input did not end with a blank line
        yield current
```
This "accumulate, then flush on a boundary, then flush once more at the end" shape appears
whenever a stream of lines encodes multi-line records. Forgetting the final flush is the
classic bug: the last record silently disappears. Starting a **new** dictionary after each
`yield` (rather than calling `current.clear()`) matters too, because the consumer may keep the
dictionary we handed out.
:::
:::

:::summary
- A function containing `yield` is a **generator function**; calling it returns a **generator** (an iterator) without running the body. Each `next` runs to the next `yield` and pauses, keeping local variables.
- **Generator expressions** `(expr for x in it if cond)` are lazy comprehensions; they use constant memory and suit single passes. Use a list when you need the data more than once.
- A **pipeline** chains small generator stages; items flow through one at a time, so data of any size is processed in constant memory, and stopping early skips the remaining work.
- `yield from it` yields everything from `it` (and receives its return value); it makes recursive generators such as tree walks and flatteners short.
- `return` ends a generator (its value travels on `StopIteration`). `close()` raises `GeneratorExit` at the paused `yield`, so `finally` blocks and `with` blocks inside the generator clean up.
- Generators are one-shot, run nothing until iterated, and must `return` (not raise `StopIteration`) to finish.
:::
