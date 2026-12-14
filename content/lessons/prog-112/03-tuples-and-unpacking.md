---
title: "Tuples and unpacking"
minutes: 45
objectives:
  - "Create tuples, including the one-item tuple, and explain what immutability means for them"
  - "Unpack sequences into names, including swaps and starred targets"
  - "Return several values from a function and loop with `enumerate` and `zip`"
  - "Compare and sort tuples, and decide when a tuple suits a job better than a list"
---

A point on a map is a latitude and a longitude. A date is a year, a month and a day.
An RGB colour is three numbers. In each case the values belong together, there is a
fixed number of them, and each position *means* something: you would never append a
fourth coordinate to a point or sort a date's parts. Python has a collection made for
exactly this, the **tuple**. Tuples also unlock one of Python's most elegant features,
**unpacking**, which lets you write `a, b = b, a` to swap two variables and lets a
function hand back several results at once.

## Tuples: fixed, ordered groups of values

A **tuple** is an ordered sequence of values, like a list, but it is **immutable**: once
created it can't be changed. You write a tuple with commas, usually inside round
brackets:

```python run
point = (24.5, 39.6)          # latitude, longitude
date = (2026, 12, 14)
colour = (255, 128, 0)
print(point, date, colour)
print(type(point))
print(len(date), date[0], date[-1])
```

Everything you learned about reading lists works on tuples: indexing, negative indices,
`len`, slicing (which gives a new tuple), `in`, `for` loops, `count` and `index`:

```python run
date = (2026, 12, 14)
print(date[1:])          # a slice of a tuple is a tuple
print(12 in date)
for part in date:
    print(part)
```

What you can't do is change it. There is no `append`, no `sort`, and item assignment
fails:

```python run expect-error
date = (2026, 12, 14)
date[2] = 15
```

```text
TypeError: 'tuple' object does not support item assignment
```

### It's the comma that makes a tuple

The brackets are mostly for readability; the **comma** is what makes a tuple. That has
one surprising consequence: a tuple with one item needs a trailing comma.

```python run
a = (5)       # just the number 5 in brackets
b = (5,)      # a one-item tuple
c = 5,        # also a one-item tuple
d = ()        # the empty tuple: the one case that needs only brackets
print(type(a), type(b), type(c), type(d))
print(len(b), len(d))
```

Without the comma, `(5)` is an ordinary bracketed expression, like `(2 + 3)`. You can
convert any sequence to a tuple with `tuple(...)`: `tuple([1, 2])` is `(1, 2)` and
`tuple("hi")` is `('h', 'i')`.

### Why have an immutable list at all?

Immutability sounds like a restriction, but it is a promise, and promises are useful:

* **Safety.** If you pass a tuple to a function, you know the function can't change it.
  A list could be modified behind your back (lesson 7 shows how).
* **Meaning.** A tuple says "this is one record with a fixed shape". A list says "this is
  a collection of similar things that may grow". Choosing well documents your intent.
* **Dictionary keys and set items.** Only values that can't change can be dictionary keys
  or set members (lessons 4 and 5). A `(row, column)` tuple can be a key; a list can't.

A useful rule of thumb: use a **list** for many items of the *same kind* (all the
temperatures, all the students), and a **tuple** for a small, fixed group of *different
roles* (one student's name and grade, one point's x and y).

## Unpacking

**Unpacking** assigns the items of a sequence to several names in one statement. The
number of names on the left must equal the number of items on the right:

```python run
point = (24.5, 39.6)
lat, lon = point
print("latitude", lat, "longitude", lon)

year, month, day = (2026, 12, 14)
print(day, month, year)

first, second, third = "abc"    # any sequence can be unpacked
print(first, third)
```

The mismatch errors are worth seeing once, so you recognise them:

```python run expect-error
year, month = (2026, 12, 14)
```

```text
ValueError: too many values to unpack (expected 2)
```

### Packing, and the swap

The right-hand side of `x = 1, 2` builds a tuple: that's **packing**. Combine packing on
the right with unpacking on the left and you get Python's famous swap:

```python run
a = "left"
b = "right"
a, b = b, a
print(a, b)
```

Here is exactly what happens:

1. Python evaluates the whole right-hand side first, packing the *current* values into a
   tuple: `("right", "left")`.
2. Then it unpacks that tuple into `a` and `b`, left to right.

Because the right side is finished before any assignment happens, nothing is overwritten
too early. In many other languages you need a temporary variable: `t = a; a = b; b = t`.

The same idea updates several variables "simultaneously", which is perfect for
sequences like Fibonacci:

```python run
a, b = 0, 1
for _ in range(10):
    print(a, end=" ")
    a, b = b, a + b      # both new values computed from the old ones
print()
```

The name `_` is a convention for "a value I don't need". Here we don't use the loop
counter.

### Starred unpacking

Put a `*` before one name to collect "all the rest" into a **list**:

```python run
first, *rest = [10, 20, 30, 40]
print(first, rest)

*init, last = [10, 20, 30, 40]
print(init, last)

head, *middle, tail = "abcdef"
print(head, middle, tail)

only, *others = [99]
print(only, others)       # the starred name can be empty
```

At most one name may be starred. Starred unpacking is handy for "the first line is a
header, the rest are data" and similar shapes.

### Unpacking in `for` loops

When the items of a list are themselves pairs (or triples), a `for` loop can unpack each
one as it goes. This is what you've been doing with `enumerate` since lesson 1:

```python run
cities = [("Turaif", 22.3), ("Dublin", 53.3), ("Kanpur", 26.4)]
for name, lat in cities:
    print(name, "is at latitude", lat)

print(list(enumerate(["a", "b", "c"])))   # enumerate produces (index, item) tuples
```

`list(...)` is needed to *see* what `enumerate` produces, because `enumerate` hands out
its pairs one at a time rather than building a list. Objects like that are called
**iterators**; you can loop over them, and `list()` collects everything they produce.

## Functions that return several values

A function returns one object, but that object can be a tuple. Write the values with
commas after `return`, and the caller unpacks them:

```python run
def min_max(xs):
    smallest = xs[0]
    largest = xs[0]
    for x in xs:
        if x < smallest:
            smallest = x
        if x > largest:
            largest = x
    return smallest, largest        # packs a tuple

lo, hi = min_max([4, 8, 1, 9, 3])   # unpacks it
print("range:", lo, "to", hi)

result = min_max([5, 2])
print(result, type(result))
```

This is far cleaner than returning a list and indexing it, and the names `lo, hi` at
the call site say what each value means. The built-in `divmod(a, b)` works the same way:
`q, r = divmod(17, 5)` gives the quotient 3 and the remainder 2.

:::example Statistics in one pass
**Problem.** Write `stats(xs)` returning the count, the mean and the population standard
deviation of a non-empty list of numbers, then use it on some measurements.

**Plan.** The population standard deviation is
$$\sigma = \sqrt{\frac{1}{n}\sum_{i=1}^{n} x_i^2 - \bar{x}^2},$$
so we need $n$, $\sum x_i$ and $\sum x_i^2$. One loop gathers both sums; then we return a
3-tuple.

**Solution.**

1. Accumulate `total` and `total_sq` in a loop.
2. Compute `mean = total / n` and the variance `total_sq / n - mean ** 2`.
3. Return `n, mean, variance ** 0.5`.

```python run
def stats(xs):
    total = 0
    total_sq = 0
    for x in xs:
        total += x
        total_sq += x * x
    n = len(xs)
    mean = total / n
    variance = total_sq / n - mean ** 2
    return n, mean, variance ** 0.5

n, mean, sd = stats([2, 4, 4, 4, 5, 5, 7, 9])
print("n =", n, " mean =", mean, " sd =", sd)
```

**Check.** For the classic data set 2, 4, 4, 4, 5, 5, 7, 9: the sum is 40 so the mean is 5;
the squares sum to 232, so the variance is 232/8 − 25 = 4 and the standard deviation is 2.
The program prints `n = 8  mean = 5.0  sd = 2.0`.

(For large data this shortcut formula can lose precision to rounding; the Numerical
methods track shows a more stable one-pass method. For everyday numbers it is fine.)
:::

## `zip`: walking several sequences together

Often you have parallel lists, like `names` and `marks` in lesson 1, where position `i`
of one belongs with position `i` of the other. The built-in `zip` pairs them up,
producing tuples:

```python run
names = ["Reem", "Omar", "Lina"]
marks = [78, 92, 65]
for name, mark in zip(names, marks):
    print(name, "scored", mark)

print(list(zip(names, marks)))
```

`zip` can take any number of sequences, and it stops at the **shortest** one, silently
ignoring leftovers:

```python run
xs = [1, 2, 3, 4]
ys = ["a", "b", "c"]
zs = [True, False, True, False, True]
print(list(zip(xs, ys, zs)))     # only 3 triples: ys runs out first
```

That silence can hide bugs: if two lists that *should* have the same length don't, `zip`
won't tell you. (In Python 3.10 and later you can write `zip(xs, ys, strict=True)` to
get an error instead.)

A neat trick combines `zip` with slicing to walk over **neighbouring pairs**:

```python run
temps = [29, 31, 30, 34, 33]
for today, tomorrow in zip(temps, temps[1:]):
    print(today, "->", tomorrow, "change", tomorrow - today)
```

`zip(xs, xs[1:])` pairs each item with the next one; the shorter second list makes it
stop at the right place automatically.

:::example Biggest jump in a stock price
**Problem.** Given daily closing prices, find the largest single-day rise and the day
numbers (counting from 1) on which it started and ended.

**Plan.** Pair each day with the next using `zip(prices, prices[1:])`, and number the
pairs with `enumerate`. Track the best rise so far as a tuple `(rise, start_day)`.

**Solution.**

1. `enumerate(zip(prices, prices[1:]), start=1)` produces `(day, (today, tomorrow))`.
   Unpacking can be nested to match: `for day, (a, b) in ...`.
2. Compute `rise = b - a` and keep it if it beats the best.
3. Report the day and the next day.

```python run
prices = [100, 104, 101, 110, 108, 115]
best_rise = None
best_day = None
for day, (a, b) in enumerate(zip(prices, prices[1:]), start=1):
    rise = b - a
    if best_rise is None or rise > best_rise:
        best_rise, best_day = rise, day
print("Largest rise:", best_rise, "from day", best_day, "to day", best_day + 1)
```

**Check.** The daily changes are +4, −3, +9, −2, +7. The largest is +9, from day 3 (101)
to day 4 (110), which matches. Notice the nested unpacking `day, (a, b)`: the pattern on
the left mirrors the shape of the data, `(1, (100, 104))`.
:::

## Comparing and sorting tuples

Tuples (and lists) compare **lexicographically**: Python compares the first items; if
they differ, that decides it. If they're equal, it moves on to the second items, and so on.
A shorter sequence that matches the start of a longer one counts as smaller.

```python run
print((1, 9) < (2, 0))         # first items decide: 1 < 2
print((2, 1) < (2, 5))         # first items tie, second decides
print((2026, 3, 1) < (2026, 12, 14))   # dates as (year, month, day) compare correctly!
print((1, 2) < (1, 2, 0))      # a prefix is smaller
```

This is why `(year, month, day)` tuples sort into date order, and why the key
`(-score, name)` in lesson 2 sorted by score first and name second. Sorting a list of
tuples with no key sorts by first item, then second, and so on:

```python run
results = [("Omar", 92), ("Reem", 78), ("Lina", 92), ("Sami", 65)]
print(sorted(results))                                   # by name
print(sorted(results, key=lambda r: r[1]))               # by mark
print(sorted(results, key=lambda r: (-r[1], r[0])))      # mark high-low, then name
```

:::note Records with names: a look ahead
Writing `r[1]` for "the mark" is a little cryptic. The standard library's
`collections.namedtuple` makes tuples whose fields have names (`r.mark`), and in the
*Objects and classes* module you'll meet **dataclasses**, the modern way to define record
types. Plain tuples remain perfect for small, short-lived groups like a function's
return values.
:::

:::warning Common mistakes with tuples and unpacking
1. **Forgetting the comma in a one-item tuple.** `("solo")` is a string; `("solo",)` is a
   tuple. Loops over the first go through characters, not one item.
2. **Unpacking the wrong number of values.** `a, b = [1, 2, 3]` raises `ValueError`. Check
   the shape of the data, or use a starred name to soak up the rest.
3. **Trying to change a tuple.** `t[0] = 1` and `t.append(1)` fail. Build a new tuple
   instead (`t = (1,) + t[1:]`), or use a list if the data really does change.
4. **Trusting `zip` with unequal lengths.** Extra items are dropped without warning.
5. **Swapping in two steps.** `a = b` then `b = a` leaves both equal to the old `b`. Use
   `a, b = b, a`.
6. **Thinking a tuple's contents can never change.** A tuple can't be rebound item by item,
   but if it *contains* a list, that list can still be modified. Lesson 7 explains this.
:::

:::quiz Quick check
- q: "What is `type((7))`?"
  options: ["`tuple`", "`int`", "`list`", "An error"]
  answer: B
  solution: |
    1. Brackets alone don't make a tuple; the comma does.
    2. `(7)` is just the expression `7` in brackets, an `int`.
    3. A one-item tuple would be written `(7,)`. Answer **B**.
- q: "After `a, b = 1, 2` and then `a, b = b, a + b`, what are `a` and `b`?"
  options: ["`a = 2, b = 3`", "`a = 2, b = 4`", "`a = 1, b = 3`", "`a = 2, b = 2`"]
  answer: A
  solution: |
    1. Before the second line, `a = 1` and `b = 2`.
    2. The right side is evaluated first, with the old values: `b` is 2 and `a + b` is 3, giving the tuple `(2, 3)`.
    3. Then `a = 2` and `b = 3`. Answer **A**.
    4. B would happen if `a` were updated before `a + b` was computed (2 + 2); simultaneous assignment prevents that.
- q: "Which statements run without error? Select all that apply."
  type: multi
  options: ["`x, y = (1, 2)`", "`x, y = [1, 2, 3]`", "`x, *y = [1, 2, 3]`", "`*x, *y = [1, 2]`", "`x, y = 'ab'`"]
  answer: [A, C, E]
  solution: |
    1. A: two names, two values: fine.
    2. B: two names but three values: `ValueError: too many values to unpack`.
    3. C: `x = 1` and the starred `y` collects `[2, 3]`: fine.
    4. D: only one starred name is allowed: `SyntaxError`.
    5. E: a string is a sequence of two characters: `x = 'a'`, `y = 'b'`.
    6. Correct set: **A, C, E**.
- q: "What is `list(zip([1, 2, 3], 'ab'))`?"
  options: ["`[(1, 'a'), (2, 'b')]`", "`[(1, 'a'), (2, 'b'), (3, None)]`", "`[(1, 2, 3), ('a', 'b')]`", "An error, because the lengths differ"]
  answer: A
  solution: |
    1. `zip` pairs the first items, then the second items, and so on.
    2. The string `'ab'` has only two characters, so `zip` stops after two pairs.
    3. Leftover items are silently ignored, not padded with `None` and not an error.
    4. Answer **A**.
:::

## Exercises

:::exercise [easy] Swap the pair
Write `swap_pair(p)` that takes a 2-tuple `(a, b)` and returns `(b, a)`. Use unpacking.

```python starter
def swap_pair(p):
    # your code here
    pass
```
```python tests
assert swap_pair((1, 2)) == (2, 1)
assert swap_pair(("x", "y")) == ("y", "x")
assert isinstance(swap_pair((1, 2)), tuple), "return a tuple, not a list"
```

:::solution
```python
def swap_pair(p):
    a, b = p
    return b, a
```
Unpacking names the two parts; `return b, a` packs them back in the other order. The
comma in the `return` builds a tuple, so the result really is a tuple, as the last test
checks.
:::
:::

:::exercise [easy] Dot product with zip
Write `dot(u, v)` that returns the dot product $\sum_i u_i v_i$ of two equal-length lists
of numbers. Use `zip`.

```python starter
def dot(u, v):
    # your code here
    pass
```
```python tests
assert dot([1, 2, 3], [4, 5, 6]) == 32, "1*4 + 2*5 + 3*6 = 32"
assert dot([], []) == 0
assert dot([2], [-3]) == -6
assert dot([1, 0], [0, 1]) == 0, "perpendicular vectors"
```

:::solution
```python
def dot(u, v):
    total = 0
    for a, b in zip(u, v):
        total += a * b
    return total
```
`zip(u, v)` yields the pairs `(u[0], v[0])`, `(u[1], v[1])`, … and the loop unpacks each
pair into `a` and `b`. Multiplying and accumulating gives the dot product. With empty
lists the loop never runs and the neutral value 0 is returned.
:::
:::

:::exercise [medium] Minimum with its position
Write `min_with_index(xs)` that returns a tuple `(value, index)` for the smallest item of
a non-empty list. On ties, return the first index. Use `enumerate` and tuple comparison:
the smallest `(value, index)` pair is exactly what you want.

```python starter
def min_with_index(xs):
    # your code here
    pass
```
```python tests
assert min_with_index([5, 3, 8, 3]) == (3, 1), "first of the tied minima"
assert min_with_index([7]) == (7, 0)
assert min_with_index([-1, -4, 0]) == (-4, 1)
```

:::hint
Build a list of `(value, index)` tuples from `enumerate` (which gives `(index, value)`, so
swap them), then call `min` on it. Tuple comparison breaks ties on the index.
:::

:::solution
```python
def min_with_index(xs):
    pairs = []
    for i, x in enumerate(xs):
        pairs.append((x, i))
    return min(pairs)
```
`min` compares tuples lexicographically: first by value, and among equal values by
index. So the smallest pair is the smallest value with the lowest index, which is the
tie rule we want. For `[5, 3, 8, 3]` the pairs are `(5,0), (3,1), (8,2), (3,3)` and the
minimum is `(3, 1)`.
:::
:::

:::exercise [medium] Split header and rows
A table arrives as a list of rows, where the first row is a header. Write
`split_table(rows)` that returns a tuple `(header, data)`, where `header` is the first row
and `data` is a list of the remaining rows. Use starred unpacking. If `rows` is empty,
return `(None, [])`.

```python starter
def split_table(rows):
    # your code here
    pass
```
```python tests
rows = [("name", "age"), ("Ada", 36), ("Alan", 41)]
assert split_table(rows) == (("name", "age"), [("Ada", 36), ("Alan", 41)])
assert split_table([("only",)]) == (("only",), [])
assert split_table([]) == (None, [])
```

:::solution
```python
def split_table(rows):
    if not rows:
        return None, []
    header, *data = rows
    return header, data
```
`header, *data = rows` puts the first row in `header` and collects the rest into a list
`data`, which may be empty. Starred unpacking needs at least one item for `header`, so
the empty table is handled first: `not rows` is true for an empty list.
:::
:::

:::exercise [hard] Run-length encoding
**Run-length encoding** compresses a sequence by replacing each run of equal items with a
pair `(item, count)`. Write `rle(xs)` that returns a list of such tuples, and
`unrle(pairs)` that turns them back into the original list. For example
`"aaabccdddd"` encodes to `[('a', 3), ('b', 1), ('c', 2), ('d', 4)]`.

```python starter
def rle(xs):
    # your code here
    pass

def unrle(pairs):
    # your code here
    pass
```
```python tests
assert rle("aaabccdddd") == [("a", 3), ("b", 1), ("c", 2), ("d", 4)]
assert rle([]) == []
assert rle([7]) == [(7, 1)]
assert rle([1, 1, 2, 1]) == [(1, 2), (2, 1), (1, 1)], "a value can come back in a later run"
assert unrle([("a", 3), ("b", 1)]) == ["a", "a", "a", "b"]
data = [0, 0, 0, 5, 5, 0]
assert unrle(rle(data)) == data, "decoding an encoding gives the original"
```

:::hint
Keep the current item and its count. When the next item is the same, increase the count;
when it differs, append `(current, count)` and start a new run. Don't forget the final run
after the loop. For decoding, `[item] * count` builds a run.
:::

:::solution
```python
def rle(xs):
    pairs = []
    if len(xs) == 0:
        return pairs
    current = xs[0]
    count = 0
    for x in xs:
        if x == current:
            count += 1
        else:
            pairs.append((current, count))
            current, count = x, 1
    pairs.append((current, count))
    return pairs

def unrle(pairs):
    out = []
    for item, count in pairs:
        out.extend([item] * count)
    return out
```
The encoder holds one run "open" at a time. Each item either extends the open run or
closes it (recording a tuple) and opens a new one. The run that is open when the loop
ends has not been recorded yet, which is why there is one more `append` after the loop;
forgetting it is the classic bug here. The decoder unpacks each pair and extends the
output with `count` copies of `item`. Because each item belongs to exactly one run,
`unrle(rle(xs))` rebuilds the list (as a list, even if `xs` was a string).
:::
:::

:::exercise [hard] Sort dates given as strings
Dates arrive as strings in the form `"DD/MM/YYYY"`. Write `sort_dates(dates)` that returns
them sorted in chronological order (as the original strings). Sorting the strings directly
is wrong, because `"02/01/2027"` would come before `"15/12/2026"`.

```python starter
def sort_dates(dates):
    # your code here
    pass
```
```python tests
ds = ["15/12/2026", "02/01/2027", "01/12/2026", "15/11/2026"]
assert sort_dates(ds) == ["15/11/2026", "01/12/2026", "15/12/2026", "02/01/2027"]
assert sort_dates([]) == []
assert sort_dates(["09/09/1999", "10/09/1999"]) == ["09/09/1999", "10/09/1999"]
```

:::hint
Write a key function that splits a date string on `"/"` (with `s.split("/")`), unpacks the
three parts, and returns the tuple `(year, month, day)` as integers. Tuples compare in
exactly the order you need.
:::

:::solution
```python
def date_key(s):
    day, month, year = s.split("/")
    return (int(year), int(month), int(day))

def sort_dates(dates):
    return sorted(dates, key=date_key)
```
`"15/12/2026".split("/")` gives `['15', '12', '2026']`, which we unpack into three names.
The key reorders them as `(2026, 12, 15)`, most significant first, and converts to `int`
so that, for example, month 9 sorts before month 10 (as strings, `"9" > "10"`). Tuple
comparison then compares years, then months, then days, which is chronological order.
`sorted` returns the original strings, ordered by their keys.
:::
:::

:::summary
- A **tuple** is an ordered, **immutable** sequence: `(a, b, c)`. Indexing, slicing, `len`, `in` and loops work as for lists; item assignment and `append` don't.
- The **comma** makes a tuple: `(5,)` is a one-item tuple, `(5)` is just `5`, and `()` is empty.
- Use lists for many items of one kind that may change; tuples for a small fixed record whose positions have meanings, and for dictionary keys.
- **Unpacking** assigns items to names: `x, y = point`. The counts must match unless one name is **starred** (`first, *rest = xs`), which collects a list.
- `a, b = b, a` swaps, because the right side is packed into a tuple before anything is assigned.
- `return a, b` returns a tuple; the caller unpacks it. `enumerate` and `zip` produce tuples that `for` loops unpack; `zip` stops at the shortest input.
- Tuples compare **lexicographically**, item by item, which makes `(year, month, day)` and multi-part sort keys work.
:::
