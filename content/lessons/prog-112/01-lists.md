---
title: "Lists"
minutes: 45
objectives:
  - "Create lists and read items with positive and negative indices"
  - "Change, add and test for items with assignment, `append` and `in`"
  - "Loop over a list, with and without `enumerate`, and build new lists in a loop"
  - "Use `len`, `sum`, `min` and `max`, and recognise an `IndexError` and how to avoid it"
---

Suppose you record the temperature in Turaif every day for a year. With what you know
so far you would need 365 variables, `t1`, `t2`, … `t365`, and a program to find the
hottest day would be 365 lines of `if`. That is absurd, and yet every real program
handles thousands or millions of values: the pixels of a photo, the songs in a
playlist, the atoms in a simulation. The answer is to keep many values under **one**
name. In Python the everyday tool for that is the **list**, and after this lesson the
hottest-day program will be one line long.

## A list is an ordered sequence of values

A **list** is a value that holds other values, called its **items** (or **elements**),
in a fixed order. You write a list as items separated by commas inside square brackets:

```python run
temps = [31.5, 33.0, 29.8, 35.2, 34.1]
names = ["Ada", "Alan", "Grace"]
mixed = [1, "two", 3.0, True]
empty = []

print(temps)
print(names)
print(mixed)
print(empty)
print(type(temps))
```

A few things to notice:

* A list can hold any kind of value, and the kinds can be mixed. In practice most
  lists hold one kind of thing (all temperatures, all names), and your code will be
  clearer if yours do too.
* `[]` is the **empty list**: a list with no items. It is perfectly valid and very common,
  usually as the starting point for a list you build up.
* `print` shows a list with its brackets and commas, and shows strings inside it
  with quotes, so you can tell `[1, 2]` from `['1', '2']`.

The number of items is the list's **length**, given by the built-in function `len`:

```python run
temps = [31.5, 33.0, 29.8, 35.2, 34.1]
print(len(temps))
print(len([]))
print(len([[1, 2, 3]]))   # one item, which happens to be a list
```

The last line is worth a second look: `[[1, 2, 3]]` is a list with **one** item, and
that item is itself a list. Lists can contain lists; we'll use that at the end of
the lesson.

## Indexing: getting one item by its position

Each item has a position number called its **index**. Python, like most programming
languages, counts from **zero**: the first item has index 0, the second index 1, and
the last index `len(list) - 1`. You get an item by writing the index in square
brackets after the list, which is called **indexing**:

```python run
names = ["Ada", "Alan", "Grace", "Linus"]
print(names[0])   # first
print(names[1])   # second
print(names[3])   # last, because len(names) is 4
```

Python also lets you count from the end with **negative indices**: `-1` is the last
item, `-2` the one before it, and so on. Here is the whole picture for a four-item list:

```text
            +-------+-------+---------+---------+
 items      | "Ada" | "Alan"| "Grace" | "Linus" |
            +-------+-------+---------+---------+
 index        0       1       2         3
 negative    -4      -3      -2        -1
```

```python run
names = ["Ada", "Alan", "Grace", "Linus"]
print(names[-1])  # last item, whatever the length
print(names[-2])  # second from the end
print(names[-4])  # same as names[0]
```

A negative index `-k` means exactly the same as `len(names) - k`. So `names[-1]` is
`names[4 - 1]`, which is `names[3]`. Negative indices save you from writing
`names[len(names) - 1]` every time you want the last item.

Why start at zero? Think of the index as "how many items to skip from the start".
To reach the first item you skip none. This choice makes a lot of arithmetic simpler,
as you'll see with slicing in the next lesson.

### Going past the end: `IndexError`

Ask for a position that doesn't exist and Python stops with an error:

```python run expect-error
names = ["Ada", "Alan", "Grace", "Linus"]
print(names[4])
```

```text
IndexError: list index out of range
```

The valid indices for a list of length $n$ are $0, 1, \dots, n-1$ and
$-n, \dots, -1$. Index `n` is **one past the end**, the most common off-by-one mistake
in all of programming. When you see `IndexError`, print the length of the list and the
index you used; one of them is not what you thought.

## Lists can change: assignment, `append` and `in`

Unlike numbers and strings, lists are **mutable**: you can change a list after creating
it, and it stays the same list. To replace one item, assign to its index:

```python run
scores = [70, 85, 90]
scores[0] = 75          # replace the first item
scores[-1] += 5         # the last item becomes 95
print(scores)
```

To add an item at the end, call the list's `append` **method**. A **method** is a
function that belongs to a value and is called with a dot: `value.method(arguments)`.
Methods usually work on the value before the dot.

```python run
shopping = []
shopping.append("milk")
shopping.append("bread")
shopping.append("dates")
print(shopping)
print(len(shopping))
```

Note that `shopping.append("milk")` changes `shopping` **in place** and gives back
nothing useful (it returns `None`). You never write `shopping = shopping.append(...)`;
that would throw your list away. Lesson 7 of this module explains exactly what "in place"
means; for now, remember that `append` changes the list itself.

You can't add an item by assigning past the end: `shopping[3] = "tea"` on a three-item
list raises `IndexError`. Assignment only *replaces* existing items; `append` *grows*
the list.

To test whether a value is in a list, use the **membership operator** `in`. It gives a
bool, so it fits naturally in an `if`:

```python run
allergens = ["peanut", "sesame", "milk"]
print("milk" in allergens)
print("egg" in allergens)
print("egg" not in allergens)

if "sesame" in allergens:
    print("Check the hummus!")
```

`in` compares items with `==`, one by one from the start, until it finds a match or
reaches the end. For a short list that is instant. For a list of ten million items that
may mean ten million comparisons. Keep that in mind: in lesson 5 you'll meet **sets**,
which answer the same question almost instantly however large they are.

## Looping over a list

The `for` loop you met in *Control flow* works on any list. The loop variable takes each
item in turn, from first to last:

```python run
temps = [31.5, 33.0, 29.8, 35.2, 34.1]
for t in temps:
    print(t, "degrees")
```

Read it aloud as "for each `t` in `temps`". You don't need to manage an index or check
the length; the loop does it for you, and it can't go out of range.

Often you want the position **and** the item. You could loop over `range(len(temps))`
and index, but Python has a neater tool, `enumerate`, which hands you both at once:

```python run
temps = [31.5, 33.0, 29.8, 35.2, 34.1]

# The clumsy way: loop over positions
for i in range(len(temps)):
    print("Day", i, "->", temps[i])

print()

# The Pythonic way: enumerate gives (index, item) pairs
for i, t in enumerate(temps):
    print("Day", i, "->", t)

print()

# Start counting at 1 for humans
for day, t in enumerate(temps, start=1):
    print("Day", day, "->", t)
```

The line `for i, t in enumerate(temps)` takes each pair that `enumerate` produces and
splits it into two names, `i` and `t`. That splitting is called **unpacking**, and it is
the subject of lesson 3. For now, use the pattern as written.

### The accumulator pattern with lists

In *Control flow* you used an **accumulator**: a variable that starts at a neutral value
and is updated on each pass of a loop. Lists bring two classic accumulators:

* a running **total** or **best-so-far** computed from a list;
* a **new list** built up with `append`, starting from `[]`.

```python run
temps = [31.5, 33.0, 29.8, 35.2, 34.1]

# accumulate a number
total = 0
for t in temps:
    total += t
print("mean:", total / len(temps))

# accumulate a new list (this pattern is called a filter)
hot_days = []
for t in temps:
    if t > 33:
        hot_days.append(t)
print("hot days:", hot_days)

# accumulate a transformed list (this pattern is called a map)
fahrenheit = []
for t in temps:
    fahrenheit.append(t * 9 / 5 + 32)
print("in F:", fahrenheit)
```

These three loops (**reduce** to one value, **filter** to some items, **map** each item
to a new one) cover a large share of all list processing. Learn to spot them; in lesson 6
you'll write the last two in a single line.

### Built-ins that work on lists

Python already provides the most common reductions:

| Call | Result | For `[3, 1, 4, 1, 5]` |
|---|---|---|
| `len(xs)` | number of items | `5` |
| `sum(xs)` | total of numbers | `14` |
| `min(xs)` | smallest item | `1` |
| `max(xs)` | largest item | `5` |
| `xs.count(v)` | how many items equal `v` | `xs.count(1)` is `2` |
| `xs.index(v)` | index of the first item equal to `v` | `xs.index(4)` is `2` |

So the hottest-day program from the introduction is:

```python run
temps = [31.5, 33.0, 29.8, 35.2, 34.1]
print("hottest:", max(temps), "on day", temps.index(max(temps)))
```

`min` and `max` of an **empty** list raise `ValueError`, because there is no smallest
item of nothing. `sum([])` is `0`. Also, `xs.index(v)` raises `ValueError` if `v` isn't
in the list, so check with `in` first when you aren't sure.

:::example The best and worst student
**Problem.** You have a list of names and a matching list of marks, where `marks[i]`
belongs to `names[i]`. Print who scored highest and who scored lowest, without using
`max`/`min` (so you see how they work inside).

**Plan.** Walk through the marks with `enumerate`, keeping the index of the best mark so
far and the index of the worst so far. Start both at index 0, the first student.

**Solution.**

1. Set `best = 0` and `worst = 0`: before looking at anyone else, student 0 is both.
2. For every index `i` and mark `m`, if `m` beats `marks[best]`, remember `i` as the new best.
3. Likewise for the worst.
4. At the end, look up the names at those indices.

```python run
names = ["Reem", "Omar", "Lina", "Sami", "Hana"]
marks = [78, 92, 65, 92, 88]

best = 0
worst = 0
for i, m in enumerate(marks):
    if m > marks[best]:
        best = i
    if m < marks[worst]:
        worst = i

print("Top:", names[best], marks[best])
print("Bottom:", names[worst], marks[worst])
```

**Check.** The marks are 78, 92, 65, 92, 88. The highest is 92, first reached by Omar at
index 1, and the lowest is 65, Lina's. The program prints `Top: Omar 92` and
`Bottom: Lina 65`. Notice the tie: Sami also has 92, but because we used `>` rather
than `>=`, the *first* top scorer wins. Changing `>` to `>=` would report Sami. Ties are
the kind of edge case you should always decide on purpose.
:::

## Lists of lists

Because a list can hold any value, it can hold lists. A list of lists is the natural
way to store a **table** or **grid**: each inner list is one row.

```python run
grid = [
    [1, 2, 3],
    [4, 5, 6],
    [7, 8, 9],
]
print(grid[0])       # the first row, a list
print(grid[1][2])    # row 1, then item 2 of that row
print(grid[-1][-1])  # bottom-right corner

for row in grid:
    print(row, "sum =", sum(row))
```

Read `grid[1][2]` from left to right: `grid[1]` is the row `[4, 5, 6]`, and then `[2]`
picks the item at index 2 of that row, which is `6`. To visit every cell, nest two loops:

```python run
grid = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
total = 0
for row in grid:
    for cell in row:
        total += cell
print("total of all cells:", total)
```

:::example A tiny gradebook
**Problem.** Each row of `book` is `[name, mark1, mark2, mark3]`. Print each student's
average to one decimal place, and the name of the student with the best average.

**Plan.** For each row, the name is `row[0]` and the marks are the remaining three
items. We'll add them with an inner loop over the indices 1 to 3, and keep a best-so-far.

**Solution.**

1. Loop over the rows.
2. For each row, sum `row[1]`, `row[2]`, `row[3]` and divide by 3.
3. Track the best average and its owner.

```python run
book = [
    ["Reem", 80, 90, 85],
    ["Omar", 70, 75, 95],
    ["Lina", 88, 92, 91],
]

best_name = ""
best_avg = -1
for row in book:
    total = 0
    for i in range(1, 4):
        total += row[i]
    avg = total / 3
    print(row[0], round(avg, 1))
    if avg > best_avg:
        best_avg = avg
        best_name = row[0]

print("Best:", best_name)
```

**Check.** Reem: 255/3 = 85.0; Omar: 240/3 = 80.0; Lina: 271/3 ≈ 90.3. Lina has the best
average, which matches the output. Starting `best_avg` at `-1` works because marks
can't be negative. (In the next lesson, slicing will let you write `sum(row[1:])`
instead of the inner loop.)
:::

:::warning Common mistakes with lists
1. **Off by one at the end.** The last index is `len(xs) - 1`, not `len(xs)`. Prefer
   `xs[-1]` for the last item, and prefer `for x in xs` to index arithmetic.
2. **Writing `xs = xs.append(v)`.** `append` changes the list and returns `None`, so this
   line replaces your list with `None`. The next line then fails with
   `AttributeError: 'NoneType' object has no attribute ...`. Just write `xs.append(v)`.
3. **Assigning past the end to grow a list.** `xs[len(xs)] = v` is an `IndexError`. Use
   `append`.
4. **Calling `min`, `max` or `xs.index(v)` when the answer might not exist.** Empty lists
   and missing values raise `ValueError`. Guard with `if xs:` (an empty list counts as
   false) or `if v in xs:`.
5. **Confusing the index with the item.** In `for x in xs`, `x` is an item, not a
   position, so `xs[x]` is usually a bug. If you need positions, use `enumerate`.
6. **Changing a list while looping over it.** Removing items from the list you are
   iterating over makes the loop skip items. Build a new list instead (lesson 2 shows
   why).
:::

:::quiz Quick check
- q: "Given `xs = [10, 20, 30, 40]`, what is `xs[-2]`?"
  options: ["`20`", "`30`", "`40`", "An `IndexError`"]
  answer: B
  solution: |
    1. `len(xs)` is 4, so `xs[-2]` means `xs[4 - 2]`, which is `xs[2]`.
    2. Counting from 0, index 2 holds `30`.
    3. So the answer is **B**. A would be `xs[1]` (or `xs[-3]`); C is `xs[-1]`; negative indices down to `-4` are valid, so there is no error.
- q: "What does this print? `xs = [1, 2]`, then `xs.append(3)`, then `print(len(xs), xs[-1])`"
  options: ["`2 2`", "`3 3`", "`3 2`", "`2 3`"]
  answer: B
  solution: |
    1. `xs` starts as `[1, 2]`.
    2. `append(3)` adds `3` at the end in place: `xs` is now `[1, 2, 3]`.
    3. `len(xs)` is 3 and `xs[-1]` is the last item, 3.
    4. So it prints **3 3**. The other options forget that `append` changes the list itself.
- q: "Which expressions are `True` for `xs = [3, 1, 4, 1, 5]`? Select all that apply."
  type: multi
  options: ["`4 in xs`", "`xs[1] == xs[3]`", "`xs.index(1) == 3`", "`len(xs) == 5`", "`xs[5] == 5`"]
  answer: [A, B, D]
  solution: |
    1. A: 4 is the item at index 2, so `4 in xs` is `True`.
    2. B: `xs[1]` is 1 and `xs[3]` is 1, so they are equal: `True`.
    3. C: `index` returns the **first** match. The first 1 is at index 1, so `xs.index(1)` is 1, not 3: `False`.
    4. D: there are five items: `True`.
    5. E: the valid indices are 0 to 4, so `xs[5]` raises `IndexError`; it isn't `True`.
    6. Correct set: **A, B, D**.
- q: "After `xs = [5, 6, 7]` and `xs = xs.append(8)`, what is `xs`?"
  options: ["`[5, 6, 7, 8]`", "`[5, 6, 7]`", "`None`", "`8`"]
  answer: C
  solution: |
    1. `xs.append(8)` adds 8 to the list in place, and the call itself evaluates to `None`.
    2. The assignment then makes the name `xs` refer to that `None`.
    3. So `xs` is **None**: the list still exists briefly but you have lost your only way to reach it. That is why you write `xs.append(8)` on its own line.
:::

## Exercises

:::exercise [easy] First, last and middle
Write a function `ends(xs)` that returns a list `[first, last]` of the first and last
items of a non-empty list `xs`. For a one-item list both are the same item.

```python starter
def ends(xs):
    # your code here
    pass
```
```python tests
assert ends([1, 2, 3]) == [1, 3], "ends([1, 2, 3]) should be [1, 3]"
assert ends(["a"]) == ["a", "a"], "a one-item list: first and last are the same"
assert ends([7, 8]) == [7, 8]
assert ends(["x", "y", "z", "w"]) == ["x", "w"]
```

:::solution
```python
def ends(xs):
    return [xs[0], xs[-1]]
```
Index 0 is always the first item and index -1 always the last, whatever the length, so
no `len` arithmetic is needed. For a one-item list, `xs[0]` and `xs[-1]` are the same
position, which is exactly what the specification asks for.
:::
:::

:::exercise [easy] Count the passes
Write `count_passes(marks, pass_mark)` that returns how many marks are at least
`pass_mark`. Use a loop and a counter (don't use `len` on a filtered list yet).

```python starter
def count_passes(marks, pass_mark):
    # your code here
    pass
```
```python tests
assert count_passes([40, 55, 70, 39], 40) == 3, "40, 55 and 70 pass"
assert count_passes([], 50) == 0, "no marks, no passes"
assert count_passes([10, 20], 50) == 0
assert count_passes([50, 50, 50], 50) == 3, "a mark equal to pass_mark passes"
```

:::solution
```python
def count_passes(marks, pass_mark):
    count = 0
    for m in marks:
        if m >= pass_mark:
            count += 1
    return count
```
This is the accumulator pattern: start at the neutral value 0 and add 1 for each item
that meets the condition. Using `>=` makes a mark exactly equal to the pass mark count as
a pass, as the last test demands. An empty list never enters the loop, so 0 is returned.
:::
:::

:::exercise [medium] Running totals
Write `running_totals(xs)` that returns a **new** list where item `i` is the sum of
`xs[0]` up to and including `xs[i]`. For example `[1, 2, 3, 4]` gives `[1, 3, 6, 10]`.
Your function must not change `xs`.

```python starter
def running_totals(xs):
    # your code here
    pass
```
```python tests
assert running_totals([1, 2, 3, 4]) == [1, 3, 6, 10]
assert running_totals([]) == [], "empty in, empty out"
assert running_totals([5]) == [5]
assert running_totals([2, -2, 2, -2]) == [2, 0, 2, 0]
data = [1, 1, 1]
running_totals(data)
assert data == [1, 1, 1], "the input list must not be changed"
```

:::hint
Keep two accumulators at once: a number `total` and a list `result`. Each pass, update
`total`, then append it.
:::

:::solution
```python
def running_totals(xs):
    result = []
    total = 0
    for x in xs:
        total += x
        result.append(total)
    return result
```
`total` carries the sum so far; after adding each `x` we record the current total in
`result`. We only read from `xs` and only append to `result`, a list we created, so the
caller's list is untouched. This takes one pass over the list. A version that recomputes
`sum` of the first `i` items for every `i` would also be correct but does about
$n^2/2$ additions instead of $n$.
:::
:::

:::exercise [medium] Position of the largest
Write `argmax(xs)` that returns the **index** of the largest item of a non-empty list.
If the largest value appears more than once, return the **first** index. Do it in one
loop with `enumerate`, without calling `max` or `index`.

```python starter
def argmax(xs):
    # your code here
    pass
```
```python tests
assert argmax([3, 9, 2]) == 1
assert argmax([5]) == 0
assert argmax([1, 7, 7, 3]) == 1, "ties: the first index wins"
assert argmax([-5, -2, -9]) == 1, "works with negative numbers"
assert argmax([4, 3, 2, 1]) == 0
```

:::hint
Start with `best = 0`. Compare each item with `xs[best]`. Which comparison, `>` or `>=`,
keeps the first of several equal maxima?
:::

:::solution
```python
def argmax(xs):
    best = 0
    for i, x in enumerate(xs):
        if x > xs[best]:
            best = i
    return best
```
We store the *index* of the best item rather than its value, so we can return it. Starting
at 0 (not at some value like 0 or -1) makes the function correct for all-negative lists,
as the fourth test checks. Strict `>` means a later equal value never replaces the first,
so ties go to the earliest index.
:::
:::

:::exercise [hard] Second largest
Write `second_largest(xs)` that returns the second-largest **distinct** value in a list
of numbers, or `None` if there are fewer than two distinct values. Do it in a single pass
without sorting. Examples: `[4, 1, 7, 7, 3]` gives `4`; `[5, 5]` gives `None`.

```python starter
def second_largest(xs):
    # your code here
    pass
```
```python tests
assert second_largest([4, 1, 7, 7, 3]) == 4, "7 is largest, 4 is next"
assert second_largest([5, 5]) is None, "only one distinct value"
assert second_largest([]) is None
assert second_largest([2]) is None
assert second_largest([1, 2]) == 1
assert second_largest([-1, -5, -3]) == -3
assert second_largest([10, 9, 10, 8]) == 9
```

:::hint
Keep two variables, `first` and `second`, both starting as `None`. For each `x`: if it
beats `first`, the old `first` becomes `second`. Otherwise, if it is strictly between
them (and not equal to `first`), it becomes the new `second`. Handle `None` with `is None`.
:::

:::solution
```python
def second_largest(xs):
    first = None
    second = None
    for x in xs:
        if first is None or x > first:
            second = first       # the old champion drops to second place
            first = x
        elif x != first and (second is None or x > second):
            second = x
    return second
```
Trace `[4, 1, 7, 7, 3]`:

1. `x=4`: `first` is `None`, so `second=None`, `first=4`.
2. `x=1`: not above 4; 1 ≠ 4 and `second` is `None`, so `second=1`.
3. `x=7`: above 4, so `second=4`, `first=7`.
4. `x=7`: not above 7, and `x == first`, so it's skipped. This is what makes the values *distinct*.
5. `x=3`: not above 7, but 3 is not above `second=4`, so nothing changes.

Result: 4. Using `None` as "nothing yet" (rather than 0) keeps the function correct for
negative numbers, and it naturally returns `None` when no second distinct value appears.
:::
:::

:::exercise [hard] Transpose a grid
Write `transpose(grid)` that takes a rectangular list of lists (every row the same length)
and returns a **new** grid whose rows are the columns of the original. For example
`[[1, 2, 3], [4, 5, 6]]` becomes `[[1, 4], [2, 5], [3, 6]]`.

```python starter
def transpose(grid):
    # your code here
    pass
```
```python tests
assert transpose([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]
assert transpose([[1]]) == [[1]]
assert transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]]
assert transpose([[1, 2, 3]]) == [[1], [2], [3]], "one row becomes one column"
g = [[1, 2], [3, 4]]
transpose(g)
assert g == [[1, 2], [3, 4]], "the original grid must not change"
```

:::hint
The result has `len(grid[0])` rows. Row `c` of the result collects `grid[r][c]` for
every row `r`. Build each new row in an inner loop, then append it to the result.
:::

:::solution
```python
def transpose(grid):
    n_rows = len(grid)
    n_cols = len(grid[0])
    result = []
    for c in range(n_cols):
        new_row = []
        for r in range(n_rows):
            new_row.append(grid[r][c])
        result.append(new_row)
    return result
```
The outer loop runs over the original **columns**, because each column becomes one new
row. The inner loop walks down that column, collecting `grid[r][c]`. A fresh `new_row`
list is created on every outer pass; if you created it once before the loop, every row of
the result would be the same list (lesson 7 explains why that is a trap). Because we only
read `grid`, the original is unchanged.
:::
:::

:::summary
- A **list** holds items in order: `[a, b, c]`. `len(xs)` gives the number of items; `[]` is the empty list.
- **Indices** start at 0 and end at `len(xs) - 1`; **negative indices** count from the end, with `xs[-1]` the last item. A bad index raises `IndexError`.
- Lists are **mutable**: `xs[i] = v` replaces an item and `xs.append(v)` adds one at the end, in place. `append` returns `None`, so never write `xs = xs.append(v)`.
- `v in xs` tests membership by checking items one by one, which is slow for very long lists.
- `for x in xs` visits items; `for i, x in enumerate(xs)` gives positions and items together.
- Build new lists with the accumulator pattern: start with `[]` and `append` inside a loop (map and filter); reduce with `sum`, `min`, `max`, `len`.
- A **list of lists** stores a table: `grid[r][c]` is row `r`, column `c`.
:::
