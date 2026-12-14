---
title: "Mutability, references and aliasing"
minutes: 60
objectives:
  - "Draw names-and-objects diagrams that explain what assignment, `is` and `==` do"
  - "Predict when a change made through one name is visible through another (aliasing)"
  - "Explain how functions receive arguments, and avoid the mutable default argument trap"
  - "Choose between no copy, a shallow copy and a deep copy, and avoid the `[[0] * n] * m` grid bug"
---

Run this, and before you look at the output, predict what it prints:

```python run
original = [1, 2, 3]
backup = original
original.append(4)
print("backup:", backup)
```

Most people expect `backup: [1, 2, 3]`. It prints `[1, 2, 3, 4]`. The "backup" changed
even though no line mentions it after the second. This is not a bug in Python; it's the
most important thing to understand about how Python stores data, and it explains a whole
family of bugs that otherwise look like magic: functions that change lists they were only
supposed to read, defaults that "remember" earlier calls, and grids where setting one cell
changes a whole column. Once you can draw the right picture, every one of them becomes
obvious.

## Names refer to objects

Every value in a running Python program is an **object**: a thing in memory with a type
and a value. A **variable** is not a box that holds an object; it's a **name** that
**refers** to (points at) an object. Assignment `x = ...` never copies anything. It
evaluates the right-hand side to get an object and then makes the name on the left point
at that object.

We'll draw this the way the popular *Python Tutor* visualiser does: names on the left in
a **frame**, objects on the right, and arrows for references.

```python run
a = [1, 2, 3]
b = a
print(a, b)
```

```text
  Frames                 Objects
 +-------------+        +-----+-----+-----+
 | a   *-------+------->|  1  |  2  |  3  |  list
 |             |   +--->+-----+-----+-----+
 | b   *-------+---+
 +-------------+
```

There is **one** list and **two** names for it. `b = a` made `b` point at the object `a`
points at. When two names refer to the same object they are **aliases**, and this
situation is called **aliasing**. Now `a.append(4)` changes that one list, and both names
see the change, because there is only one list to see:

```python run
a = [1, 2, 3]
b = a
a.append(4)
print(a, b)
```

### `is` versus `==`

Python has two different questions about two values:

* `x == y` asks: **do they have equal values?** (Two different lists with the same items are equal.)
* `x is y` asks: **are they the very same object?** (Is there one arrow target or two?)

The built-in `id(x)` returns a number that identifies the object (in CPython, its memory
address), so `x is y` means the same as `id(x) == id(y)`.

```python run
a = [1, 2, 3]
b = a          # alias: same object
c = [1, 2, 3]  # a different list with equal contents

print(a == b, a is b)
print(a == c, a is c)
print(id(a) == id(b), id(a) == id(c))
```

```text
  Frames                 Objects
 +-------------+        +-----+-----+-----+
 | a   *-------+------->|  1  |  2  |  3  |  list #1
 | b   *-------+------->+-----+-----+-----+
 |             |
 | c   *-------+------->+-----+-----+-----+
 +-------------+        |  1  |  2  |  3  |  list #2
                        +-----+-----+-----+
```

Use `==` to compare values, which is almost always what you mean. Use `is` only to ask
about identity, and in particular for `x is None`, because there is exactly one `None`
object.

:::note Why can't I see this with numbers?
Try `x = 5`, `y = x`, `x += 1`. Afterwards `y` is still 5. Isn't `y` an alias? It was,
until `x += 1`. Integers are **immutable**: there is no way to change the object 5 into 6.
So `x += 1` computes a *new* object, 6, and moves the name `x` to point at it; `y` still
points at 5. Aliasing an immutable object can never surprise you, because nobody can
change the object through any name. That's why the surprise only appears with **mutable**
objects: lists, dicts and sets.
:::

## Mutating versus rebinding

Everything in this lesson follows from one distinction. There are two ways a line of
code can "change `x`":

* **Rebinding** makes the name point at a **different** object. Plain assignment
  `x = ...` always rebinds. Other names pointing at the old object are unaffected.
* **Mutating** changes the **object itself**, in place. Methods like `append`, `extend`,
  `sort`, `pop`, `update`, `add`, and assignments *into* an object like `x[0] = ...`,
  `x[1:3] = ...` or `d[k] = ...`, mutate. Every name pointing at that object sees the change.

```python run
a = [1, 2, 3]
b = a

a = a + [4]      # + builds a NEW list; then a is rebound to it
print("after rebinding:", a, b)

c = [1, 2, 3]
d = c
c.append(4)      # mutates the one shared list
print("after mutating: ", c, d)
```

After the first part, the picture is:

```text
  Frames                 Objects
 +-------------+        +-----+-----+-----+
 | a   *-------+---+    |  1  |  2  |  3  |  the original list
 | b   *-------+---|--->+-----+-----+-----+
 +-------------+   |
                   +--->+-----+-----+-----+-----+
                        |  1  |  2  |  3  |  4  |  the new list
                        +-----+-----+-----+-----+
```

:::important The `+=` surprise
For lists, `a += [4]` is **not** the same as `a = a + [4]`. On a mutable list, `+=`
**mutates** in place (it behaves like `a.extend([4])`), so aliases see the change. On
immutable types (numbers, strings, tuples), `+=` has no way to mutate, so it builds a new
object and rebinds.

```python run
a = [1, 2]
b = a
a += [3]          # mutates: b sees it
print(a, b, a is b)

s = (1, 2)
t = s
s += (3,)         # tuples are immutable: new object, rebinds s only
print(s, t, s is t)
```
:::

## Functions receive references, not copies

When you call a function, each **parameter** becomes a new name, in the function's own
frame, referring to the **same object** the caller passed. Nothing is copied. (This is
sometimes called *call by object reference* or *call by sharing*.) So a function can
**mutate** an object the caller can see, but **rebinding** a parameter only changes the
function's local name.

```python run
def add_bonus(scores):
    scores.append(100)        # mutates the caller's list

def reset(scores):
    scores = []               # rebinds the LOCAL name only

marks = [70, 80]
add_bonus(marks)
print("after add_bonus:", marks)
reset(marks)
print("after reset:    ", marks)
```

While `add_bonus` runs, the picture has two frames:

```text
  Frames                         Objects
 +----------------------+
 | global               |       +------+------+-------+
 |   marks   *----------+------>|  70  |  80  |  100  |
 +----------------------+   +-->+------+------+-------+
 | add_bonus            |   |
 |   scores  *----------+---+
 +----------------------+
```

Inside `reset`, `scores = []` creates a new empty list and points `reset`'s local name
at it. The global `marks` arrow never moves, so the caller sees no change. When the
function returns, its frame disappears and the empty list is thrown away.

This gives a design rule that will save you hours of debugging:

:::tip A function should either mutate its argument or return a new value, not both, and it should say which
Functions like `list.sort` mutate and return `None`; functions like `sorted` leave their
argument alone and return a new value. Follow the same convention. If a function is
meant only to *compute* something, never mutate its arguments: build and return a new
collection instead. If it is meant to mutate, say so in its name or docstring.
:::

:::example The disappearing shopping list
**Problem.** This program is meant to print the shopping list, then a "sorted for the
shop" version, then the original order again. Why is the original order lost, and how
do you fix it?

```python run
def shop_order(items):
    items.sort()
    return items

my_list = ["milk", "dates", "bread"]
print("written:", my_list)
print("in shop:", shop_order(my_list))
print("written:", my_list)
```

**Plan.** Draw the frames. `items` and `my_list` refer to the same list, and `sort`
mutates. So the caller's list is sorted too; and `shop_order` returns the same object.

**Solution.**

1. During the call, `items` is an alias of `my_list`.
2. `items.sort()` sorts that one list in place, so `my_list` is now sorted.
3. `return items` returns a reference to the same, now-sorted, list.
4. Fix: don't mutate the argument. Use `sorted`, which builds a new list.

```python run
def shop_order(items):
    return sorted(items)

my_list = ["milk", "dates", "bread"]
print("written:", my_list)
print("in shop:", shop_order(my_list))
print("written:", my_list)
```

**Check.** Now the third line prints `['milk', 'dates', 'bread']` again. You can confirm the
diagnosis with `print(shop_order(my_list) is my_list)`: `True` for the buggy version,
`False` for the fix.
:::

## The mutable default argument trap

Here's a bug that catches almost every Python programmer once. A function adds a tag to
a list of tags, starting a new list if none is given:

```python run
def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags

print(add_tag("python"))
print(add_tag("beginner"))      # expected ['beginner']
print(add_tag("x", ["a"]))      # an explicit list behaves normally
print(add_tag("again"))
```

The second call prints `['python', 'beginner']`. The calls that use the default are
sharing one list. Why?

A **default value is evaluated once, when the `def` statement runs**, not each time the
function is called. Python creates one empty list, stores it with the function, and every
call that omits `tags` gets a reference to **that same list**. `append` mutates it, so it
remembers every earlier call.

```text
  Function object add_tag                  Objects
 +--------------------------------+       +------------+------------+---------+
 | defaults:  tags  *-------------+------>|  "python"  | "beginner" | "again" |
 +--------------------------------+   +-->+------------+------------+---------+
                                      |
  Frame of the 4th call add_tag       |
 +--------------------------------+   |
 |   tag   "again"                |   |
 |   tags  *----------------------+---+
 +--------------------------------+
```

The fix is a standard idiom: use `None` as the default (it's immutable, so sharing it is
harmless) and create a fresh list **inside** the function, which runs on every call:

```python run
def add_tag(tag, tags=None):
    if tags is None:
        tags = []
    tags.append(tag)
    return tags

print(add_tag("python"))
print(add_tag("beginner"))
```

Only **mutable** defaults are dangerous: `def f(n=0)`, `def f(name="x")` and
`def f(t=())` are perfectly safe, because those objects can't change. Watch for `=[]`,
`={}` and `=set()` in a `def` line; they are almost always this bug.

## Copies: shallow and deep

When you genuinely need an independent version of a collection, you must make a copy
explicitly. For a flat list of numbers or strings, any of these works:

```python run
a = [1, 2, 3]
b = a[:]           # slice copy
c = list(a)        # constructor copy
d = a.copy()       # method copy
a.append(4)
print(a, b, c, d)
```

These are all **shallow copies**: a new outer list whose items are **references to the
same objects** as the original's items. For numbers and strings that's fine (they're
immutable). For a list of lists it isn't:

```python run
grid = [[1, 2], [3, 4]]
shallow = grid.copy()

shallow.append([5, 6])     # changes only the new outer list
shallow[0][0] = 99         # mutates an inner list that BOTH share
print("grid:   ", grid)
print("shallow:", shallow)
print(grid is shallow, grid[0] is shallow[0])
```

Here's the picture, which explains both lines of output. Containers hold references,
so the copy's slots point at the same inner lists:

```text
  Frames                Objects
 +--------------+      +-----+-----+
 | grid    *----+----->|  *  |  *  |              outer list #1
 |              |      +--|--+--|--+
 |              |         |     |
 |              |         v     v
 |              |      +----+---+   +---+---+
 |              |      | 99 | 2 |   | 3 | 4 |      inner lists: shared!
 |              |      +----+---+   +---+---+
 |              |         ^     ^
 |              |         |     |
 |              |      +--|--+--|--+-----+
 | shallow *----+----->|  *  |  *  |  *--+--> [5, 6]   outer list #2
 +--------------+      +-----+-----+-----+
```

A **deep copy** copies the outer object **and, recursively, everything inside it**, so
nothing mutable is shared. The standard library's `copy.deepcopy` does it:

```python run
import copy

grid = [[1, 2], [3, 4]]
deep = copy.deepcopy(grid)
deep[0][0] = 99
print("grid:", grid)
print("deep:", deep)
print(grid[0] is deep[0])
```

| Kind | How | Outer object | Inner objects |
|---|---|---|---|
| alias | `b = a` | shared | shared |
| shallow copy | `a[:]`, `list(a)`, `a.copy()`, `dict(d)`, `d.copy()`, `set(s)`, `copy.copy(a)` | **new** | shared |
| deep copy | `copy.deepcopy(a)` | **new** | **new** (recursively) |

Which do you need? Ask: "will anyone mutate something *inside*?" A flat list of numbers
needs only a shallow copy. A list of lists, or a dict of lists, that you intend to change
deep down needs a deep copy. Deep copies cost more time and memory, so don't use them by
reflex.

:::example The grid where one cell changes a whole column
**Problem.** A noughts-and-crosses board is made with `[[" "] * 3] * 3`. Placing an `X` in
the top-left corner puts an `X` in the whole left column. Explain and fix it.

```python run
board = [[" "] * 3] * 3
board[0][0] = "X"
for row in board:
    print(row)
print(board[0] is board[1], board[1] is board[2])
```

**Plan.** Work out what each `*` does. `[" "] * 3` makes one list of three spaces. Then
`[that_list] * 3` makes an outer list containing **three references to that one list**.
`*` copies references, not the objects they point to.

**Solution.**

1. The inner expression creates one row: `[" ", " ", " "]`.
2. The outer `* 3` creates `[row, row, row]`: three arrows to the same row.
3. `board[0][0] = "X"` mutates that single row, and since all three slots refer to it,
   every "row" shows the `X`.

```text
  board *---> +-----+-----+-----+
              |  *  |  *  |  *  |
              +--|--+--|--+--|--+
                 |     |     |
                 v     v     v
              +-----+-----+-----+
              | "X" | " " | " " |   one row, three references
              +-----+-----+-----+
```

4. Fix: create a **new** row on each pass, with a comprehension (or a loop with `append`):

```python run
board = [[" "] * 3 for _ in range(3)]
board[0][0] = "X"
for row in board:
    print(row)
print(board[0] is board[1])
```

**Check.** Now only the top-left cell shows `X`, and `board[0] is board[1]` is `False`.
The comprehension evaluates `[" "] * 3` afresh for every row, so there are three
separate row objects. The inner `* 3` is fine because it repeats references to the
immutable string `" "`, which no one can change.
:::

## Immutable containers and hashability, revisited

A tuple is immutable: you can't make its slots point at different objects. But if a slot
points at a **mutable** object, that object can still change:

```python run
record = ("Reem", [80, 90])
record[1].append(85)          # allowed: mutates the list, not the tuple
print(record)
```

```python run expect-error
record = ("Reem", [80, 90])
record[1] = [100]             # not allowed: would re-point a tuple slot
```

The tuple's own arrows are frozen; the list at the end of one of them is not. This is
also why such a tuple is **not hashable**, and can't be a dictionary key: its value could
change, and with it its hash. `hash(("a", 1))` works; `hash(("a", [1]))` raises
`TypeError`. Now the rule from lessons 4 and 5 has a complete explanation: dictionary keys
and set items must be objects whose value can never change, because the hash table filed
them under a hash of that value.

:::aside Small integers and short strings may be shared
Try `x = 256`, `y = 256`, `print(x is y)`, then the same with `1000` in a script. CPython
pre-creates small integers (−5 to 256) and reuses some strings, so `is` may say `True` for
equal immutable values, and sometimes it may not. This is an implementation detail that
you must never rely on, which is precisely why you compare values with `==`. For immutable
objects, identity is unobservable in any way that matters, apart from `is`.
:::

:::warning Common mistakes with references
1. **"Backing up" with `b = a`.** That's an alias, not a backup. Copy explicitly.
2. **Mutating an argument by accident** (`sort`, `append`, `pop`, `d[k] = ...` inside a
   function that should only compute). Build a new collection, or copy first.
3. **Expecting rebinding a parameter to change the caller's variable.** `xs = []` inside a
   function affects only the local name. To change the caller's list in place, use
   `xs.clear()` or `xs[:] = ...`, or better, return the new value.
4. **Mutable default arguments** (`=[]`, `={}`, `=set()`). Use `None` and create the
   object inside the function.
5. **Building grids with `[[x] * n] * m`.** The rows are aliases. Use
   `[[x] * n for _ in range(m)]`.
6. **Using a shallow copy for nested data you will mutate.** Inner lists are shared; use
   `copy.deepcopy`.
7. **Using `is` to compare values** (`if name is "Ada"`, `if n is 1000`). Use `==`; keep
   `is` for `None`.
:::

:::quiz Quick check
- q: "After `a = [1, 2]`, `b = a`, `a = a + [3]`, what is `b`?"
  options: ["`[1, 2]`", "`[1, 2, 3]`", "`[3]`", "`None`"]
  answer: A
  solution: |
    1. `b = a` makes `b` an alias of the list `[1, 2]`.
    2. `a + [3]` builds a **new** list `[1, 2, 3]`, and `a = ...` rebinds `a` to it.
    3. `b` still refers to the original, unchanged list: **[1, 2]**.
    4. B would be right for `a += [3]` or `a.append(3)`, which mutate the shared list.
- q: "Which lines make `b` show `[1, 2, 3]` afterwards, starting each time from `a = [1, 2]` and `b = a`? Select all that apply."
  type: multi
  options: ["`a.append(3)`", "`a += [3]`", "`a = a + [3]`", "`a[len(a):] = [3]`", "`a = [1, 2, 3]`"]
  answer: [A, B, D]
  solution: |
    1. A mutates the shared list: `b` sees `[1, 2, 3]`.
    2. B: for lists, `+=` mutates in place (like `extend`): `b` sees it.
    3. C builds a new list and rebinds `a` only: `b` stays `[1, 2]`.
    4. D is slice assignment, which mutates the shared list: `b` sees it.
    5. E rebinds `a` to a brand-new list: `b` stays `[1, 2]`.
    6. Correct set: **A, B, D**.
- q: "What does this print? `def f(x, acc=[]):` then `acc.append(x)` and `return len(acc)`; then `f(1)`; `f(2)`; `print(f(3))`"
  options: ["`1`", "`3`", "`0`", "An error"]
  answer: B
  solution: |
    1. The default list is created once, when `def` runs.
    2. `f(1)` appends to it: length 1. `f(2)`: the same list, length 2.
    3. `f(3)`: the same list again, length **3**.
    4. A is what you'd get if defaults were re-created on each call; they are not.
- q: "After `import copy`, `g = [[0], [0]]`, `h = g.copy()` and `h[1][0] = 7`, what is `g`?"
  options: ["`[[0], [0]]`", "`[[0], [7]]`", "`[[7], [7]]`", "`[[0], [0], 7]`"]
  answer: B
  solution: |
    1. `g.copy()` is a **shallow** copy: a new outer list whose slots point at the same inner lists.
    2. `h[1]` is the very same list object as `g[1]`.
    3. `h[1][0] = 7` mutates that shared inner list, so `g` shows it: `[[0], [7]]`, **B**.
    4. A would need `copy.deepcopy`. C would be the `[[0]] * 2` aliasing bug, where both inner slots share one list.
:::

## Exercises

:::exercise [easy] Append without changing
Write `with_item(xs, v)` that returns a **new** list equal to `xs` with `v` added at the
end, leaving `xs` unchanged.

```python starter
def with_item(xs, v):
    # your code here
    pass
```
```python tests
a = [1, 2]
b = with_item(a, 3)
assert b == [1, 2, 3]
assert a == [1, 2], "the original list must not change"
assert b is not a, "return a new list, not the same object"
assert with_item([], "x") == ["x"]
```

:::solution
```python
def with_item(xs, v):
    return xs + [v]
```
`+` builds a new list from the items of both operands, so `xs` is untouched and the
result is a different object. Writing `xs.append(v); return xs` would pass the first test
but fail the other two: it mutates the caller's list and returns that same object.
:::
:::

:::exercise [easy] Fix the default
This function is meant to start a fresh list of attendees whenever none is passed in,
but calls keep "remembering" earlier names. Fix it.

```python starter
def register(name, attendees=[]):
    attendees.append(name)
    return attendees
```
```python tests
assert register("Ana") == ["Ana"]
assert register("Ben") == ["Ben"], "a call without a list must start a new list"
group = ["Cai"]
assert register("Dee", group) == ["Cai", "Dee"]
assert group == ["Cai", "Dee"], "an explicit list is still appended to"
```

:::solution
```python
def register(name, attendees=None):
    if attendees is None:
        attendees = []
    attendees.append(name)
    return attendees
```
The default `[]` was created once, when `def` ran, and shared by every call that omitted
it. With `None` as the default, the body creates a new empty list on each such call.
When the caller does pass a list, we still append to it, as the specification says.
:::
:::

:::exercise [medium] A grid with independent rows
Write `make_grid(rows, cols, fill)` that returns a list of `rows` lists, each containing
`cols` copies of `fill`, where every row is a **separate** list object.

```python starter
def make_grid(rows, cols, fill):
    # your code here
    pass
```
```python tests
g = make_grid(3, 2, 0)
assert g == [[0, 0], [0, 0], [0, 0]]
g[0][0] = 5
assert g == [[5, 0], [0, 0], [0, 0]], "changing one cell must not change other rows"
assert g[1] is not g[2], "rows must be different objects"
assert make_grid(0, 4, ".") == []
```

:::hint
`[[fill] * cols] * rows` produces the right-looking value but with aliased rows. Create
a new row on each pass of a loop or comprehension.
:::

:::solution
```python
def make_grid(rows, cols, fill):
    return [[fill] * cols for _ in range(rows)]
```
The comprehension evaluates `[fill] * cols` once per row, giving `rows` distinct lists.
Inside each row, `* cols` repeats references to `fill`, which is fine for immutable fill
values like numbers or strings. (If `fill` were itself a list, every cell would share
it, a reminder that `*` never copies objects.)
:::
:::

:::exercise [medium] Normalise without side effects
This function should return the scores scaled so the largest becomes 1.0, but it also
wrecks the caller's list. Rewrite it so that the caller's list is unchanged.

```python starter
def normalise(scores):
    top = max(scores)
    for i in range(len(scores)):
        scores[i] = scores[i] / top
    return scores
```
```python tests
data = [2, 5, 10]
result = normalise(data)
assert result == [0.2, 0.5, 1.0]
assert data == [2, 5, 10], "the caller's list must be unchanged"
assert result is not data
assert normalise([4]) == [1.0]
```

:::solution
```python
def normalise(scores):
    top = max(scores)
    return [s / top for s in scores]
```
The original assigned into `scores[i]`, which mutates the caller's list through the
alias `scores`. Building a new list with a comprehension leaves the argument alone and
makes the function purely computational, which is what its name promises.
:::
:::

:::exercise [medium] Spot the shared rows
Write `has_shared_rows(grid)` that returns `True` if any two rows of a list of lists are
the **same object** (aliases), even if no row has been changed yet. Rows that are merely
equal don't count.

```python starter
def has_shared_rows(grid):
    # your code here
    pass
```
```python tests
assert has_shared_rows([[0] * 2] * 3) is True, "the * trick makes aliases"
assert has_shared_rows([[0] * 2 for _ in range(3)]) is False, "equal but separate rows"
r = [1]
assert has_shared_rows([r, [2], r]) is True
assert has_shared_rows([]) is False
```

:::hint
`id(row)` identifies the object. Collect the ids in a set and compare its size with the
number of rows, just like the duplicate check in lesson 5.
:::

:::solution
```python
def has_shared_rows(grid):
    ids = {id(row) for row in grid}
    return len(ids) < len(grid)
```
Two rows are aliases exactly when they have the same `id`. A set keeps each id once, so if
the set is smaller than the grid, some id appeared twice. Comparing with `==` (for example
`len(set(map(tuple, grid)))`) would wrongly flag rows that are equal but separate.
:::
:::

:::exercise [hard] Edit history
Write `history(doc, edits)` where `doc` is a list of lines (strings) and `edits` is a list
of `(index, new_text)` tuples. Apply the edits in order to a **working copy** of the
document and return a list of **snapshots**: the document before any edit, then after
each edit. Every snapshot must be an independent list, and `doc` must not change.

```python starter
def history(doc, edits):
    # your code here
    pass
```
```python tests
doc = ["a", "b", "c"]
h = history(doc, [(0, "A"), (2, "C")])
assert h == [["a", "b", "c"], ["A", "b", "c"], ["A", "b", "C"]], "one snapshot per state"
assert doc == ["a", "b", "c"], "the original must not change"
h[0][1] = "changed"
assert h[1][1] == "b", "snapshots must not be aliases of each other"
assert history([], []) == [[]]
```

:::hint
Keep one working list `current = doc[:]`. After each edit, append `current[:]` (a copy),
not `current` itself. Appending `current` would give you a list of aliases that all show
the final state.
:::

:::solution
```python
def history(doc, edits):
    current = doc[:]
    snapshots = [current[:]]
    for i, text in edits:
        current[i] = text
        snapshots.append(current[:])
    return snapshots
```
`current` is a copy of `doc`, so editing it never touches the caller's document. Each
snapshot is another copy taken at that moment. If we appended `current` itself, every
entry of `snapshots` would be an arrow to the same list, and they would all show the
final state, `["A", "b", "C"]`. Shallow copies are enough because the lines are strings,
which are immutable.
:::
:::

:::exercise [hard] Your own deep copy
Write `deep_copy(x)` that returns a deep copy of `x`, where `x` may be a number, string,
bool, `None`, or a list or dict whose items or values are any of these (nested to any
depth). Lists and dicts must be copied recursively; immutable values may be returned as
they are. Don't use the `copy` module.

```python starter
def deep_copy(x):
    # your code here
    pass
```
```python tests
data = {"name": "lab", "grid": [[1, 2], [3, [4, 5]]], "meta": {"tags": ["a"]}}
c = deep_copy(data)
assert c == data, "the copy must be equal"
assert c is not data
assert c["grid"] is not data["grid"]
assert c["grid"][1][1] is not data["grid"][1][1], "nested lists must be copied too"
c["grid"][1][1].append(6)
c["meta"]["tags"].append("b")
assert data["grid"][1][1] == [4, 5] and data["meta"]["tags"] == ["a"], "the original must be untouched"
assert deep_copy(7) == 7 and deep_copy("s") == "s" and deep_copy([]) == []
```

:::hint
Use recursion. Check the type with `isinstance(x, list)` and `isinstance(x, dict)`. For a
list, return a new list of the deep copies of its items; for a dict, a new dict with the
same keys (keys are immutable) and deep-copied values; anything else, return as it is.
:::

:::solution
```python
def deep_copy(x):
    if isinstance(x, list):
        return [deep_copy(item) for item in x]
    if isinstance(x, dict):
        return {k: deep_copy(v) for k, v in x.items()}
    return x
```
The structure follows the data. A list is copied into a new list whose items are
themselves deep copies, so each level gets new objects all the way down; the same holds
for dicts. The base case is any immutable value, which can be shared safely because no
one can change it. Recursion ends because each call works on a strictly smaller piece of
the structure. The real `copy.deepcopy` also handles tuples, sets, your own classes, and
structures that contain themselves (a list that holds a reference to itself would make our
version recurse forever); it tracks objects it has already copied in a dictionary keyed by
`id` to cope with that.
:::
:::

:::summary
- Variables are **names** that **refer** to objects. Assignment never copies; it points a name at an object. Draw names, objects and arrows.
- Two names for one object are **aliases**. `is` tests identity (same object); `==` tests equal values. Use `is` only for `None`.
- **Rebinding** (`x = ...`) moves one name; **mutating** (`append`, `x[i] = ...`, `d[k] = ...`, list `+=`) changes the object, so every alias sees it. Immutable objects can't be mutated, so aliasing them is always safe.
- Function parameters are new names for the caller's objects: functions can mutate them but can't rebind the caller's variables. Either mutate or return a new value, and say which.
- **Default values are evaluated once.** Never use `[]`, `{}` or `set()` as a default; use `None` and create the object inside.
- A **shallow copy** (`xs[:]`, `list(xs)`, `.copy()`) is a new outer container sharing its items; a **deep copy** (`copy.deepcopy`) copies everything recursively.
- `[[x] * n] * m` makes `m` aliases of one row; use `[[x] * n for _ in range(m)]`.
- A tuple's slots are frozen but a list inside it can still change, which is why only fully immutable values are hashable.
:::
