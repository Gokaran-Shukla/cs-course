---
title: "Comprehensions"
minutes: 45
objectives:
  - "Rewrite map-and-filter loops as list comprehensions, and read comprehensions back as loops"
  - "Use a condition to filter and a conditional expression to transform"
  - "Write nested comprehensions for grids and flattening, in the right order"
  - "Build dictionaries and sets with comprehensions, use generator expressions with `sum`, `any` and `all`, and know when a plain loop is clearer"
---

Look back at the loops you've written in this module. A huge number of them have the
same four-line shape: make an empty list, loop, maybe test something, append. Python
lets you write that whole shape as one readable expression, so that "the squares of the
even numbers below 20" is literally
`[n * n for n in range(20) if n % 2 == 0]`. This lesson teaches you to write these
**comprehensions** for lists, dictionaries and sets, to read other people's, and,
just as important, to recognise when a plain loop is the better choice.

## From loop to list comprehension

Here is the map pattern from lesson 1, and the same thing as a comprehension:

```python run
temps_c = [31.5, 33.0, 29.8, 35.2]

# the loop
temps_f = []
for t in temps_c:
    temps_f.append(t * 9 / 5 + 32)
print(temps_f)

# the comprehension
temps_f = [t * 9 / 5 + 32 for t in temps_c]
print(temps_f)
```

A **list comprehension** is an expression in square brackets that builds a new list. Its
basic form is

```text
[ expression   for name in iterable ]
    |                |
    |                +-- the loop: where the items come from
    +-- what to put in the new list for each item
```

You can turn any comprehension back into a loop mechanically, and that is the best way to
read one you don't understand:

```text
[EXPR for x in XS]          result = []
                    ==>     for x in XS:
                                result.append(EXPR)
```

The `for` part is exactly a `for` loop header, so anything you can loop over works:
lists, tuples, strings, ranges, dicts (giving keys), sets, `enumerate`, `zip`, and unpacking
works too:

```python run
print([c.upper() for c in "hello"])
print([n ** 2 for n in range(1, 6)])
print([len(w) for w in ["a", "list", "of", "words"]])

names = ["Reem", "Omar"]
marks = [78, 92]
print([name + ": " + str(m) for name, m in zip(names, marks)])
print([i * x for i, x in enumerate([10, 10, 10])])
```

## Filtering with `if`

Add an `if` clause at the end to keep only some items. This is the filter pattern:

```text
[EXPR for x in XS if COND]          result = []
                            ==>     for x in XS:
                                        if COND:
                                            result.append(EXPR)
```

```python run
nums = [7, -2, 0, 15, -8, 3]
print([n for n in nums if n > 0])                 # filter only
print([n * n for n in nums if n % 2 == 0])        # filter, then map
words = ["sky", "Apple", "tree", "orange", "Umbrella"]
print([w for w in words if w[0].lower() in "aeiou"])
```

### Choosing, not filtering: the conditional expression

Sometimes you want to keep *every* item but transform it differently depending on a
condition. That's not a filter; it's a choice inside the expression, made with Python's
**conditional expression** `A if COND else B`, which evaluates to `A` when the condition
is true and `B` otherwise:

```python run
x = -5
label = "negative" if x < 0 else "non-negative"
print(label)

nums = [7, -2, 0, 15, -8, 3]
print([n if n >= 0 else 0 for n in nums])          # clip negatives to 0: same length
print(["even" if n % 2 == 0 else "odd" for n in nums])
```

The two kinds of `if` go in different places, and mixing them up is the most common
comprehension error:

| Where | Form | Effect | Result length |
|---|---|---|---|
| at the **end** | `[x for x in xs if cond]` | **filter**: drop some items | may be shorter |
| at the **front** | `[a if cond else b for x in xs]` | **choose** a value for every item | same length |

A filter `if` can't have an `else` (there's nothing to put in the list for the dropped
items), and a conditional expression must have one.

:::example Cleaning survey data
**Problem.** Ages typed into a survey form arrive as strings: some blank, some with
spaces, some not numbers at all. Produce a list of the valid ages as integers between 0
and 120, then report how many responses were unusable.

**Plan.** Two filters and a map: strip the spaces, keep only strings made of digits,
convert to `int`, keep only sensible values. We can split this into two readable
comprehensions rather than one long one.

**Solution.**

1. `cleaned = [s.strip() for s in raw]` removes surrounding spaces.
2. `numbers = [int(s) for s in cleaned if s.isdigit()]` keeps digit-only strings and
   converts them. (`"".isdigit()` is `False`, so blanks drop out too.)
3. `ages = [a for a in numbers if a <= 120]` removes impossible ages. Digit strings can't
   be negative, so we only need the upper bound.

```python run
raw = ["34", " 27 ", "", "abc", "150", "8", "45.5", "61"]
cleaned = [s.strip() for s in raw]
numbers = [int(s) for s in cleaned if s.isdigit()]
ages = [a for a in numbers if a <= 120]
print("valid ages:", ages)
print("unusable responses:", len(raw) - len(ages))
```

**Check.** Valid: 34, 27, 8, 61. Rejected: `""`, `"abc"`, `"45.5"` (the dot isn't a digit)
and 150. That's 4 valid and 4 unusable, matching the output. Note the order of operations
inside step 2: Python checks the `if` **before** evaluating `int(s)`, so `int("abc")` is
never attempted. That's what the loop translation tells you, too.
:::

## Nested comprehensions

A comprehension may have several `for` clauses (and `if`s). They are nested **in the
same order as you'd write the loops**: the first `for` is the outer loop.

```text
[EXPR for a in AS for b in BS]          result = []
                                ==>     for a in AS:
                                            for b in BS:
                                                result.append(EXPR)
```

```python run
pairs = [(a, b) for a in "xy" for b in [1, 2, 3]]
print(pairs)

grid = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
flat = [cell for row in grid for cell in row]      # flatten: row loop is outer
print(flat)
```

To remember the order for flattening, read it aloud: "cell, **for each row in grid, for
each cell in that row**". The `row` must exist before you can loop over it, so the row
loop comes first.

A *comprehension inside the expression* of another is different: it makes a list of
lists. This is how you build a grid:

```python run
rows, cols = 3, 4
table = [[r * c for c in range(cols)] for r in range(rows)]
for row in table:
    print(row)

grid = [[1, 2, 3], [4, 5, 6]]
transposed = [[row[c] for row in grid] for c in range(len(grid[0]))]
print(transposed)
```

Compare the two shapes:

* `[x for row in grid for x in row]`: **one** list (flat).
* `[[x for x in row] for row in grid]`: a list **of lists** (one inner list per row).

:::example Coordinates of every cell that matches
**Problem.** In a small map, `#` is a wall and `.` is floor. List the `(row, column)`
coordinates of every wall, and count the floor cells.

**Plan.** Two `for` clauses (rows, then columns) with a filter. `enumerate` gives the
indices we need for coordinates.

**Solution.**

```python run
level = [
    "#####",
    "#..##",
    "#...#",
    "#####",
]
walls = [(r, c) for r, line in enumerate(level)
                for c, ch in enumerate(line)
                if ch == "#"]
floor = sum(1 for line in level for ch in line if ch == ".")
print("walls:", len(walls), "first few:", walls[:6])
print("floor cells:", floor)
```

**Check.** The map has 4 × 5 = 20 cells. Row 1 has 2 floor cells and row 2 has 3, so
there are 5 floor cells and 15 walls, which matches the output. The first walls are along
the top row: `(0, 0)` to `(0, 4)`, then `(1, 0)`. A comprehension may be split over lines
inside its brackets, which helps readability when it has several clauses. The `sum(1 for
...)` line is a generator expression, explained below.
:::

## Dictionary and set comprehensions

The same syntax with braces builds dictionaries and sets.

A **dict comprehension** has `key: value` before the `for`:

```python run
words = ["apple", "fig", "banana"]
lengths = {w: len(w) for w in words}
print(lengths)

squares = {n: n * n for n in range(1, 6)}
print(squares)

prices = {"tea": 2.5, "coffee": 3.0, "juice": 4.0}
with_vat = {item: round(p * 1.15, 2) for item, p in prices.items()}
cheap = {item: p for item, p in prices.items() if p < 3.5}
print(with_vat)
print(cheap)

capitals = {"France": "Paris", "Japan": "Tokyo"}
print({city: country for country, city in capitals.items()})   # invert
```

A **set comprehension** has a single expression in braces, and removes duplicates as it
goes:

```python run
words = ["Apple", "avocado", "Banana", "blueberry", "cherry"]
initials = {w[0].lower() for w in words}
print(sorted(initials))

print({n % 5 for n in range(20)})
```

Note that `{x for x in xs}` is a set but `{}` is still an empty dict, and there's no
tuple comprehension: `(x for x in xs)` means something else, as you're about to see.

## Generator expressions, `any` and `all`

If you only need to feed the values to a function like `sum`, `max`, `min`, `any` or `all`,
you don't need to build a list at all. Drop the square brackets:

```python run
nums = [3, 8, 1, 9, 4]
print(sum(n * n for n in nums))               # sum of squares
print(max(len(w) for w in ["a", "abc", "ab"]))
print(sum(1 for n in nums if n > 3))          # count the matches
```

`(n * n for n in nums)` is a **generator expression**. It produces its values one at a
time, on demand, rather than storing them all, which saves memory for big data. When it's
the only argument of a function call, its own brackets can be dropped.

Two built-ins pair beautifully with generator expressions:

* `any(...)` is `True` if **at least one** value is true (and `False` for nothing at all).
* `all(...)` is `True` if **every** value is true (and `True` for nothing at all).

```python run
marks = [72, 45, 88, 91]
print(any(m < 50 for m in marks))      # did anyone fail?
print(all(m >= 40 for m in marks))     # did everyone get at least 40?
print(any([]), all([]))                # the empty cases
```

Both stop as soon as the answer is known, so `any` over a million items may look at only
the first one. The empty-case values follow logic: "every item of nothing is true" has no
counterexample, so it's true.

## When not to use a comprehension

Comprehensions are for **building a collection** from another. They are not a
compressed way to write any loop. Use a plain loop when:

* **You want side effects, not a list.** `[print(x) for x in xs]` works but builds a
  useless list of `None`s. Write `for x in xs: print(x)`.
* **The logic needs several steps** or statements (`try`, several variables, early `break`).
* **It stops being readable.** A good rule: if a comprehension doesn't fit comfortably on
  one or two lines, or needs more than two `for` clauses, rewrite it as a loop or split it
  into steps with good names, as in the survey example.

```python run
# Too clever: hard to read and check
r = [(a, b, c) for a in range(1, 30) for b in range(a, 30) for c in range(b, 30) if a*a + b*b == c*c]
print(r[:4])

# Clearer: the same search with named steps
triples = []
for a in range(1, 30):
    for b in range(a, 30):
        for c in range(b, 30):
            if a * a + b * b == c * c:
                triples.append((a, b, c))
print(triples == r)
```

Both are correct; the second is easier to modify and debug. Readable code is correct code
more often.

:::aside Comprehension variables don't leak
In Python 3, the loop variable of a comprehension exists only inside it. After
`squares = [k * k for k in range(3)]`, a variable `k` defined before is untouched, and if
there was none, `k` is still undefined. A plain `for` loop, by contrast, leaves its
variable set to the last value. Comprehensions behave like a small function with its own
local scope, much like the functions you met in the previous module.
:::

:::warning Common mistakes with comprehensions
1. **Putting `else` on a filter.** `[x for x in xs if x > 0 else 0]` is a `SyntaxError`.
   To keep every item, move the choice to the front: `[x if x > 0 else 0 for x in xs]`.
2. **Getting nested `for`s backwards.** `[x for x in row for row in grid]` fails (or
   silently uses an old `row`). The outer loop comes first: `[x for row in grid for x in row]`.
3. **Expecting a tuple from `(x for x in xs)`.** That's a generator. Use `tuple(x for x in xs)`.
4. **Using a comprehension for side effects** such as printing or appending elsewhere.
5. **Cramming.** Three `for`s and two `if`s on one line is a puzzle, not a program.
6. **Calling an expensive function twice**, as in `[f(x) for x in xs if f(x) > 0]`. That
   runs `f` twice per kept item. If `f` is slow, use a loop, or first compute
   `ys = [f(x) for x in xs]` and then filter `ys`.
:::

:::quiz Quick check
- q: "What is `[n * 2 for n in range(5) if n % 2 == 1]`?"
  options: ["`[2, 6]`", "`[0, 4, 8]`", "`[1, 3]`", "`[0, 2, 4, 6, 8]`"]
  answer: A
  solution: |
    1. `range(5)` gives 0, 1, 2, 3, 4.
    2. The filter keeps the odd ones: 1 and 3.
    3. The expression doubles each kept value: 2 and 6.
    4. Answer **A**. B doubles the even numbers; C forgets to double; D ignores the filter.
- q: "Which comprehensions produce a list with the same length as `xs`? Select all that apply."
  type: multi
  options: ["`[x for x in xs if x]`", "`[x if x else 0 for x in xs]`", "`[str(x) for x in xs]`", "`[y for x in xs for y in [x, x]]`", "`[(i, x) for i, x in enumerate(xs)]`"]
  answer: [B, C, E]
  solution: |
    1. A has a filter, which can drop items, so it may be shorter.
    2. B uses a conditional expression: one value for every item, same length.
    3. C maps every item: same length.
    4. D has an inner loop that produces two values per item: twice the length (for non-empty `xs`).
    5. E produces one pair per item: same length.
    6. Correct set: **B, C, E**.
- q: "What is `[c for row in ['ab', 'cd'] for c in row]`?"
  options: ["`['a', 'b', 'c', 'd']`", "`[['a', 'b'], ['c', 'd']]`", "`['ab', 'cd']`", "`['a', 'c', 'b', 'd']`"]
  answer: A
  solution: |
    1. Translate: `for row in ['ab', 'cd']:` then `for c in row:` then append `c`.
    2. The first row gives `'a'`, `'b'`; the second gives `'c'`, `'d'`.
    3. The result is flat: `['a', 'b', 'c', 'd']`, **A**. B would need a nested comprehension `[[c for c in row] for row in ...]`; D would need the loops swapped.
- q: "What does `{w[0] for w in ['ant', 'ape', 'bee']}` produce?"
  options: ["A set `{'a', 'b'}`", "A list `['a', 'a', 'b']`", "A dict `{'a': 'ape', 'b': 'bee'}`", "A tuple `('a', 'a', 'b')`"]
  answer: A
  solution: |
    1. Braces with a single expression (no colon) make a **set** comprehension.
    2. The first letters are 'a', 'a', 'b'; a set keeps distinct values, so `{'a', 'b'}`.
    3. Answer **A**. A dict comprehension needs `key: value`; lists use square brackets; there is no tuple comprehension.
:::

## Exercises

:::exercise [easy] Squares of the odds
Write `odd_squares(n)` that returns the list of squares of the odd numbers from 1 up to
and including `n`, using one list comprehension.

```python starter
def odd_squares(n):
    # your code here
    pass
```
```python tests
assert odd_squares(7) == [1, 9, 25, 49]
assert odd_squares(0) == []
assert odd_squares(1) == [1]
assert odd_squares(6) == [1, 9, 25]
```

:::solution
```python
def odd_squares(n):
    return [k * k for k in range(1, n + 1) if k % 2 == 1]
```
`range(1, n + 1)` includes `n`; the filter keeps odd `k`; the expression squares them.
(An equivalent without a filter is `[k * k for k in range(1, n + 1, 2)]`, using the range
step.)
:::
:::

:::exercise [easy] Word lengths dictionary
Write `length_map(words)` that returns a dict mapping each word, in lower case, to its
length, using a dict comprehension.

```python starter
def length_map(words):
    # your code here
    pass
```
```python tests
assert length_map(["Hi", "there"]) == {"hi": 2, "there": 5}
assert length_map([]) == {}
assert length_map(["A", "a"]) == {"a": 1}, "duplicate keys collapse into one"
```

:::solution
```python
def length_map(words):
    return {w.lower(): len(w) for w in words}
```
Each word contributes the pair `w.lower(): len(w)`. When two words lower-case to the same
key, the later pair overwrites the earlier, just as with `d[k] = v`, so `"A"` and `"a"`
give a single entry.
:::
:::

:::exercise [medium] Clip and label
Write two functions using comprehensions. `clip(xs, lo, hi)` returns a list where each
number below `lo` becomes `lo`, each above `hi` becomes `hi`, and others are kept.
`labels(xs)` returns a list of `"pos"`, `"neg"` or `"zero"` for each number.

```python starter
def clip(xs, lo, hi):
    # your code here
    pass

def labels(xs):
    # your code here
    pass
```
```python tests
assert clip([-5, 0, 5, 10, 15], 0, 10) == [0, 0, 5, 10, 10]
assert clip([], 0, 1) == []
assert labels([3, -1, 0]) == ["pos", "neg", "zero"]
assert labels([]) == []
```

:::hint
These keep every item, so they need conditional expressions at the front, not filters.
Conditional expressions can be chained: `a if c1 else b if c2 else c`. For `clip`, the
built-ins `min` and `max` give an even neater answer.
:::

:::solution
```python
def clip(xs, lo, hi):
    return [min(max(x, lo), hi) for x in xs]

def labels(xs):
    return ["pos" if x > 0 else "neg" if x < 0 else "zero" for x in xs]
```
`max(x, lo)` lifts anything below `lo` up to `lo`; `min(..., hi)` then caps it at `hi`.
For the labels, the chained conditional reads "pos if x > 0, otherwise (neg if x < 0,
otherwise zero)". Both results have the same length as the input, which is the signature
of a conditional expression rather than a filter.
:::
:::

:::exercise [medium] Flatten and filter
Write `positive_cells(grid)` that returns a flat list of all positive numbers in a list of
lists, in row order, using a single comprehension. Then write `row_sums(grid)` returning a
list of each row's sum.

```python starter
def positive_cells(grid):
    # your code here
    pass

def row_sums(grid):
    # your code here
    pass
```
```python tests
g = [[1, -2, 3], [-4, 5, 0], []]
assert positive_cells(g) == [1, 3, 5]
assert row_sums(g) == [2, 1, 0]
assert positive_cells([]) == []
```

:::solution
```python
def positive_cells(grid):
    return [x for row in grid for x in row if x > 0]

def row_sums(grid):
    return [sum(row) for row in grid]
```
In `positive_cells`, the clauses read as nested loops, outer first: for each row, for each
`x` in it, if positive, keep it. The `if` belongs to the innermost loop. `row_sums` is a
plain map: one sum per row, and an empty row sums to 0.
:::
:::

:::exercise [hard] Matrix multiplication
Write `matmul(A, B)` that multiplies two matrices given as lists of rows, where `A` is
$m \times n$ and `B` is $n \times p$. The result $C$ is $m \times p$ with
$C_{ij} = \sum_{k} A_{ik} B_{kj}$. Use a nested comprehension and a generator expression
with `sum`.

```python starter
def matmul(A, B):
    # your code here
    pass
```
```python tests
A = [[1, 2], [3, 4]]
B = [[5, 6], [7, 8]]
assert matmul(A, B) == [[19, 22], [43, 50]]
assert matmul([[1, 0], [0, 1]], B) == B, "identity times B is B"
assert matmul([[1, 2, 3]], [[1], [2], [3]]) == [[14]], "1x3 times 3x1 is 1x1"
assert matmul([[2], [3]], [[4, 5]]) == [[8, 10], [12, 15]], "2x1 times 1x2 is 2x2"
```

:::hint
The outer comprehension makes one row per `i` in `range(len(A))`; the inner makes one
entry per `j` in `range(len(B[0]))`; each entry is
`sum(A[i][k] * B[k][j] for k in range(len(B)))`.
:::

:::solution
```python
def matmul(A, B):
    n = len(B)
    p = len(B[0])
    return [[sum(A[i][k] * B[k][j] for k in range(n)) for j in range(p)]
            for i in range(len(A))]
```
The structure mirrors the formula. The outer comprehension produces row `i` of the result;
inside it, the inner comprehension produces entry `j` of that row; and the generator
expression adds up the products along index `k`. Check the first test by hand:
$C_{00} = 1\cdot5 + 2\cdot7 = 19$ and $C_{11} = 3\cdot6 + 4\cdot8 = 50$. (Real numerical
code uses NumPy, which does this thousands of times faster; you'll meet it in the
scientific computing modules.)
:::
:::

:::exercise [hard] Pythagorean triples and an index
Write `triples(n)` returning a list of all tuples `(a, b, c)` with
`1 <= a < b < c <= n` and $a^2 + b^2 = c^2$, in increasing order of `a`, then `b`. Then
write `by_hypotenuse(ts)` that returns a dict mapping each `c` to the **set** of `a`
values of the triples with that hypotenuse, using a dict comprehension whose values are set
comprehensions.

```python starter
def triples(n):
    # your code here
    pass

def by_hypotenuse(ts):
    # your code here
    pass
```
```python tests
assert triples(13) == [(3, 4, 5), (5, 12, 13), (6, 8, 10)]
assert triples(4) == []
t = triples(25)
assert (7, 24, 25) in t and (15, 20, 25) in t
assert by_hypotenuse(t)[25] == {7, 15}
assert by_hypotenuse([]) == {}
```

:::hint
Three `for` clauses with ranges that start just above the previous variable keep
`a < b < c` automatically. For the index: the keys are `{c for (a, b, c) in ts}`; for each
such `c`, the value is the set of `a` from triples whose third part equals that `c`.
:::

:::solution
```python
def triples(n):
    return [(a, b, c)
            for a in range(1, n + 1)
            for b in range(a + 1, n + 1)
            for c in range(b + 1, n + 1)
            if a * a + b * b == c * c]

def by_hypotenuse(ts):
    hyps = {c for (a, b, c) in ts}
    return {h: {a for (a, b, c) in ts if c == h} for h in hyps}
```
Starting `b` at `a + 1` and `c` at `b + 1` generates each candidate once, already in the
required order, so no sorting is needed: `(5, 12, 13)` comes before `(6, 8, 10)` because
`a = 5 < 6`. The loops check roughly $n^3/6$ candidates, which is fine for small `n`.
For the index, we first collect the distinct hypotenuses with a set comprehension, then
for each one build the set of matching `a` values. That inner comprehension scans every
triple for every key, which is wasteful for large inputs; a single grouping loop with
`setdefault(c, set()).add(a)` would scan once. That trade-off, clarity versus speed, is
one you'll make often.
:::
:::

:::summary
- `[EXPR for x in XS]` builds a list by mapping; read it as the loop `for x in XS: result.append(EXPR)`.
- A trailing `if COND` **filters** (may shorten the list); a leading `A if COND else B` **chooses** a value for every item (same length). Filters have no `else`.
- Multiple `for` clauses nest **outer first**, like the loops they stand for: `[x for row in grid for x in row]` flattens; `[[...] for row in grid]` builds a list of lists.
- `{k: v for ...}` is a **dict** comprehension and `{x for ...}` a **set** comprehension; `{}` is still an empty dict.
- `sum(x for x in xs)` uses a **generator expression**, which produces values on demand without building a list; `any` and `all` test whether some or every value is true and stop early.
- Comprehensions are for building collections. Use a loop for side effects, multi-step logic, or anything that stops reading clearly.
:::
