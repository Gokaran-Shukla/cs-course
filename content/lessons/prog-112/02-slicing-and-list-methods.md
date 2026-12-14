---
title: "Slicing and list methods"
minutes: 50
objectives:
  - "Take slices with start, stop and step, including negative steps, and predict their results"
  - "Explain why `xs[:]` makes a copy and how slice assignment and `del` change a list"
  - "Use `insert`, `pop`, `remove`, `extend`, `+` and `*` correctly, knowing which change the list"
  - "Sort with `sorted` and `.sort`, in reverse and by a key function"
---

A music app shows your ten most recent songs, a news site shows headlines 21 to 40 on
page 2, and a spreadsheet sorts customers by surname while ignoring capital letters.
Each of these is one line of Python once you know two tools: **slicing**, which cuts a
piece out of a list, and the **list methods**, which add, remove and reorder items. By
the end of this lesson "page 2 of the headlines" will be `headlines[20:40]`, and you'll
know exactly why that one expression is right.

## Slicing: taking a piece of a list

A **slice** is written `xs[start:stop]`. It gives a **new list** containing the items
from index `start` up to **but not including** index `stop`:

```python run
letters = ["a", "b", "c", "d", "e", "f"]
print(letters[1:4])   # indices 1, 2, 3
print(letters[0:2])   # the first two
print(letters[2:3])   # a one-item list, not the item itself
print(letters[2])     # compare: indexing gives the item
```

The rule "start included, stop excluded" is called a **half-open range**, written
$[\text{start}, \text{stop})$ in maths. It is the same rule `range` uses, and it has
three lovely consequences:

1. The length of `xs[a:b]` is simply `b - a` (when both are in range).
2. `xs[a:b]` and `xs[b:c]` fit together with no overlap and no gap: `xs[a:b] + xs[b:c] == xs[a:c]`.
3. `xs[:k]` is the first `k` items and `xs[k:]` is everything else.

The best mental model is to number the **gaps between items**, not the items themselves.
A slice cuts at two gaps:

```text
          +-----+-----+-----+-----+-----+-----+
          | "a" | "b" | "c" | "d" | "e" | "f" |
          +-----+-----+-----+-----+-----+-----+
 gap:     0     1     2     3     4     5     6
 negative -6    -5    -4    -3    -2    -1

 letters[1:4]  cuts at gaps 1 and 4  ->  ["b", "c", "d"]
```

### Leaving parts out

Either end may be left out. A missing `start` means "from the beginning" and a missing
`stop` means "to the end". Negative numbers count from the end, as with indexing:

```python run
letters = ["a", "b", "c", "d", "e", "f"]
print(letters[:3])    # first three
print(letters[3:])    # from index 3 to the end
print(letters[-2:])   # last two
print(letters[:-2])   # all but the last two
print(letters[:])     # everything: a full copy
```

So "the ten most recent songs" (with the newest at the end) is `songs[-10:]`, and page
`p` of headlines with 20 per page (counting pages from 1) is
`headlines[(p - 1) * 20 : p * 20]`. Page 2 is `headlines[20:40]`: 40 − 20 = 20 items.

### Slices never raise `IndexError`

Indexing past the end is an error, but slicing past the end is not: Python quietly
clips the slice to the list. This is deliberate and convenient.

```python run
xs = [1, 2, 3]
print(xs[1:100])   # clipped: [2, 3]
print(xs[5:10])    # entirely past the end: []
print(xs[2:1])     # stop before start: []
```

So `songs[-10:]` works even if you've only played three songs: you get all three.

## Steps, and going backwards

A slice can take a third number, the **step**: `xs[start:stop:step]`. A step of 2 takes
every second item, 3 every third, and so on.

```python run
nums = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
print(nums[::2])     # every second item, from the start
print(nums[1::2])    # odd positions
print(nums[1:8:3])   # 1, 4, 7
```

A **negative step** walks backwards. Then the defaults flip: a missing `start` means
"from the end" and a missing `stop` means "past the beginning". The famous idiom
`xs[::-1]` gives a reversed copy:

```python run
nums = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
print(nums[::-1])     # reversed copy
print(nums[7:2:-1])   # 7 down to 3: start included, stop excluded
print(nums[::-3])     # 9, 6, 3, 0
print(nums[2:7:-1])   # empty: you can't walk backwards from 2 to 7
```

With a negative step, `start` should be the **larger** index. Think of it as: start at
`start`, take steps of `step`, and stop *before* reaching `stop`. If the first step
already points the wrong way, the slice is empty. A step of 0 is an error
(`ValueError: slice step cannot be zero`), because you would never get anywhere.

:::note Slices work on strings too
Strings are sequences of characters, so everything in this section applies to them:
`"Python"[1:4]` is `"yth"` and `"level"[::-1]` is `"level"`, which is how one checks a
palindrome. The difference is that strings are immutable, so the slice-assignment tricks
below don't apply to them.
:::

:::example Pages of results
**Problem.** Write `page(items, number, size)` that returns page `number` (counting from 1)
of a list, with `size` items per page. The last page may be shorter; a page beyond the end
should be empty.

**Plan.** Page 1 covers indices 0 to `size - 1`, page 2 covers `size` to `2*size - 1`,
so page $p$ starts at $(p-1)\cdot\text{size}$ and stops (exclusively) at
$p\cdot\text{size}$. Slicing's clipping takes care of short and missing pages.

**Solution.**

1. Compute `start = (number - 1) * size`.
2. Compute `stop = number * size`.
3. Return `items[start:stop]`.

```python run
def page(items, number, size):
    start = (number - 1) * size
    stop = number * size
    return items[start:stop]

headlines = []
for i in range(1, 46):
    headlines.append("h" + str(i))

print(page(headlines, 1, 20)[:3], "...")
print(page(headlines, 3, 20))
print(page(headlines, 4, 20))
```

**Check.** There are 45 headlines. Page 1 begins `h1, h2, h3`. Page 3 is indices 40 to
59, clipped to 40 to 44: `h41` to `h45`, five items. Page 4 starts at index 60, past the
end, so it's `[]`. No `if` statements were needed: the half-open, clipping slice did the
work. (Ignore the odd first line building `headlines`; the loop below it is what runs.
In lesson 6 you'll learn the one-line form it hints at.)
:::

## Slices are copies, and slices can be assigned

A slice always builds a **new list**. Changing the slice doesn't change the original:

```python run
original = [1, 2, 3, 4]
part = original[1:3]
part[0] = 99
print("part:", part)
print("original:", original)   # unchanged

backup = original[:]           # the classic way to copy a whole list
backup.append(5)
print("backup:", backup)
print("original:", original)   # still unchanged
```

`original[:]` is a **shallow copy**: a new list holding the same items. "Shallow" matters
when the items are themselves lists; lesson 7 explains that subtlety with diagrams.
Other ways to make the same copy are `list(original)` and `original.copy()`.

On the *left* of `=`, a slice means something different: "replace this stretch of the
list". The replacement may even have a different length, so the list can grow or shrink.

```python run
xs = [0, 1, 2, 3, 4, 5]
xs[1:3] = ["a", "b", "c"]     # replace 2 items with 3
print(xs)
xs[:2] = []                    # replace the first two with nothing: delete them
print(xs)
xs[len(xs):] = [8, 9]          # replace the empty stretch at the end: append
print(xs)
```

The `del` statement removes an item or a slice by position:

```python run
xs = [0, 1, 2, 3, 4, 5, 6]
del xs[0]        # remove one item
print(xs)
del xs[::2]      # remove every second item
print(xs)
```

## The list methods

Here are the methods you'll use most. The column that matters most is the last one:
does the method **change the list in place** (and return `None`), or does it return
something?

| Method | What it does | Returns |
|---|---|---|
| `xs.append(v)` | add `v` at the end | `None` |
| `xs.extend(ys)` | add every item of `ys` at the end | `None` |
| `xs.insert(i, v)` | put `v` at index `i`, shifting later items right | `None` |
| `xs.pop()` | remove and return the last item | the item |
| `xs.pop(i)` | remove and return the item at index `i` | the item |
| `xs.remove(v)` | remove the **first** item equal to `v` | `None` |
| `xs.index(v)` | position of the first item equal to `v` | an int |
| `xs.count(v)` | number of items equal to `v` | an int |
| `xs.reverse()` | reverse in place | `None` |
| `xs.sort()` | sort in place | `None` |
| `xs.clear()` | remove everything | `None` |
| `xs.copy()` | shallow copy | a new list |

```python run
queue = ["Ali", "Bea", "Cai"]
queue.append("Dee")          # joins at the back
queue.insert(0, "VIP")       # pushes in at the front
print(queue)

served = queue.pop(0)        # take from the front
print("served:", served, "| queue:", queue)

last = queue.pop()           # take from the back
print("left:", last, "| queue:", queue)

queue.remove("Bea")          # remove by value, not position
print(queue)

queue.extend(["Eve", "Fay"])
print(queue)
```

Two distinctions trip people up:

* **`pop(i)` removes by position; `remove(v)` removes by value.** `remove` raises
  `ValueError` if the value isn't there, and `pop` on an empty list raises `IndexError`.
* **`append(ys)` versus `extend(ys)`.** `append` adds *one* item, even if that item is a
  list. `extend` adds each item of `ys` separately.

```python run
a = [1, 2]
a.append([3, 4])
print(a, len(a))     # [1, 2, [3, 4]]  -> 3 items

b = [1, 2]
b.extend([3, 4])
print(b, len(b))     # [1, 2, 3, 4]    -> 4 items
```

### `+` and `*` make new lists

The operators `+` (concatenate) and `*` (repeat) build **new** lists and leave their
operands alone:

```python run
a = [1, 2]
b = [3]
c = a + b
print(c, a, b)
print([0] * 5)
print(["-"] * 3 + ["|"])
```

`xs = xs + [v]` gives the same final contents as `xs.append(v)`, but it builds a whole new
list every time, copying all the old items. In a loop over a big list that is much slower.
Prefer `append` and `extend` when you are growing a list.

:::aside How fast are these operations?
A Python list stores its items in one block of memory, in order, like seats in a row.
That makes some operations fast and others slow, and the difference becomes huge for
long lists. Writing $n$ for the length:

* `xs[i]`, `xs[i] = v`, `len(xs)`, `xs.append(v)` and `xs.pop()` take about the same
  time however long the list is: **constant time**, written $O(1)$.
* `xs.insert(0, v)` and `xs.pop(0)` must shift every other item along by one seat, so
  they take time proportional to $n$: **linear time**, $O(n)$.
* `v in xs`, `xs.index(v)`, `xs.remove(v)` and `xs.count(v)` may have to look at every
  item: $O(n)$.
* A slice `xs[a:b]` copies $b - a$ items.

So a queue that serves people with `pop(0)` gets slower as it grows. The Algorithms and
Data structures tracks make this precise and show better structures (such as a
double-ended queue) for that job.
:::

## Sorting: `sorted` versus `.sort()`

Python gives you two ways to sort, and the difference between them is the same
"new list or in place?" question:

* `sorted(xs)` is a **built-in function** that returns a **new** sorted list and leaves
  `xs` alone. It works on any sequence (lists, tuples, strings, …).
* `xs.sort()` is a **method** that sorts `xs` **in place** and returns `None`. It works
  only on lists.

```python run
marks = [72, 95, 58, 81]

ranked = sorted(marks)
print("sorted copy:", ranked)
print("original:  ", marks)

marks.sort()
print("after .sort():", marks)

print(sorted("banana"))          # a string's characters, sorted, as a list
```

Both accept `reverse=True` for descending order:

```python run
marks = [72, 95, 58, 81]
print(sorted(marks, reverse=True))
print(sorted(marks, reverse=True)[:3])   # the top three
```

Strings sort **lexicographically**, character by character by their code points, like a
dictionary but with one surprise: every capital letter comes before every lower-case
letter, because `"A"`…`"Z"` have smaller codes than `"a"`…`"z"`.

```python run
names = ["bob", "Alice", "carol", "Dave"]
print(sorted(names))
```

### Key functions

To sort by something other than the items themselves, pass a **key function** with
`key=`. Python calls the function once on each item and sorts by the results, while
still returning the original items. You pass the function itself, **without
parentheses**, because `sorted` will do the calling:

```python run
names = ["bob", "Alice", "carol", "Dave"]
print(sorted(names, key=str.lower))   # ignore case
print(sorted(names, key=len))         # shortest first

def last_letter(word):
    return word[-1]

print(sorted(names, key=last_letter))
```

Sorting by `str.lower` compares `"alice"`, `"bob"`, `"carol"`, `"dave"`, but returns the
original spellings. Sorting by `len` compares 3, 5, 5, 4. Notice that `"Alice"` and
`"carol"` both have length 5 and keep their original relative order. Python's sort is
**stable**: items with equal keys stay in the order they started in. That is not a
detail; it is a guarantee you can rely on.

For a one-off key it's common to write a **lambda**, a small nameless function written
in one expression: `lambda w: w[-1]` means the same as the `last_letter` function above.

```python run
words = ["kiwi", "fig", "banana", "apple", "date"]
print(sorted(words, key=lambda w: w[-1]))
print(sorted(words, key=lambda w: (len(w), w)))   # by length, then alphabetically
```

The last line uses a *pair* as the key, so ties in length are broken alphabetically.
That works because tuples compare item by item, which lesson 3 explains.

:::example Top three, case-insensitive leaderboard
**Problem.** Players' names arrive in messy case, and you have their scores in a
matching list. Print the top three as `rank. name score`, with the highest score first.
If two players tie, list them alphabetically ignoring case.

**Plan.** Make a list of `[score, name]` pairs, sort it with a key that puts high scores
first and then names A to Z, slice off three, and print with `enumerate`.

**Solution.**

1. Build `pairs` with a loop over `range(len(names))`.
2. Key: `(-score, name.lower())`. Negating the score turns "highest first" into
   "smallest first", which lets us sort ascending on both parts at once.
3. Slice `[:3]` and print with ranks starting at 1.

```python run
names = ["zara", "Ben", "amir", "Cleo", "dan"]
scores = [88, 92, 92, 75, 88]

pairs = []
for i in range(len(names)):
    pairs.append([scores[i], names[i]])

ranked = sorted(pairs, key=lambda p: (-p[0], p[1].lower()))
for rank, p in enumerate(ranked[:3], start=1):
    print(str(rank) + ".", p[1], p[0])
```

**Check.** Scores: amir 92, Ben 92, zara 88, dan 88, Cleo 75. The two 92s are ordered
`amir` before `Ben` (ignoring case), then the 88s `dan` before `zara`, and we take three:
amir, Ben, dan. That's what the program prints. Using `reverse=True` instead of negating
would also reverse the name order, putting `Ben` before `amir`, which is wrong; the
negated key avoids that.
:::

:::warning Common mistakes with slices and methods
1. **`xs = xs.sort()`** (or `xs = xs.reverse()`, `xs = xs.append(v)`). These methods return
   `None`; the assignment throws your list away. Use `xs.sort()` alone, or
   `ys = sorted(xs)`.
2. **Expecting the stop index to be included.** `xs[1:3]` has two items, not three.
3. **Calling the key function.** `sorted(names, key=len())` is an error; write `key=len`.
4. **`append` when you meant `extend`.** `xs.append([4, 5])` adds one nested list.
5. **Removing while iterating.** In `for x in xs: if bad(x): xs.remove(x)`, each removal
   shifts the later items left, so the loop jumps over the item that slid into the gap.
   Loop over a copy (`for x in xs[:]`) or, better, build a new list of the items you keep.
6. **Negative step with the bounds the wrong way round.** `xs[2:7:-1]` is `[]`. With a
   negative step the start must be the larger index.
:::

Here is mistake 5 in action, so you'll recognise it:

```python run
xs = [1, 2, 2, 3, 2, 4]
for x in xs:
    if x == 2:
        xs.remove(x)
print("buggy:", xs)        # a 2 survives!

ys = [1, 2, 2, 3, 2, 4]
kept = []
for y in ys:
    if y != 2:
        kept.append(y)
print("correct:", kept)
```

:::quiz Quick check
- q: "For `xs = [0, 1, 2, 3, 4, 5, 6, 7]`, what is `xs[2:7:2]`?"
  options: ["`[2, 4, 6]`", "`[2, 4, 6, 8]`", "`[3, 5, 7]`", "`[2, 3, 4, 5, 6]`"]
  answer: A
  solution: |
    1. Start at index 2 (included): item 2.
    2. Step 2 gives indices 2, 4, 6, 8, …
    3. Stop before index 7, so 8 is excluded: indices 2, 4, 6.
    4. The items are `[2, 4, 6]`: **A**. B ignores the stop; C starts at 3; D ignores the step.
- q: "Which lines leave `xs` equal to `[1, 2, 3]` if it starts as `[3, 1, 2]`? Select all that apply."
  type: multi
  options: ["`xs.sort()`", "`xs = sorted(xs)`", "`xs = xs.sort()`", "`sorted(xs)`", "`xs[:] = sorted(xs)`"]
  answer: [A, B, E]
  solution: |
    1. A sorts the list in place: `[1, 2, 3]`.
    2. B builds a sorted new list and rebinds `xs` to it: `[1, 2, 3]`.
    3. C sorts in place, but then assigns the method's return value, `None`, to `xs`.
    4. D builds a sorted list and throws it away; `xs` is still `[3, 1, 2]`.
    5. E replaces the whole contents of the existing list with the sorted items: `[1, 2, 3]`.
    6. Correct set: **A, B, E**.
- q: "After `xs = [1, 2]` and `xs.append([3, 4])`, what is `len(xs)`?"
  options: ["`2`", "`3`", "`4`", "An error"]
  answer: B
  solution: |
    1. `append` adds its argument as a single item, even when that argument is a list.
    2. `xs` becomes `[1, 2, [3, 4]]`, which has three items.
    3. So the answer is **3**. Four would be the result of `extend`.
- q: "What does `sorted(['pear', 'Fig', 'apple'], key=len)` return?"
  options: ["`['Fig', 'pear', 'apple']`", "`['apple', 'Fig', 'pear']`", "`['Fig', 'apple', 'pear']`", "`[3, 4, 5]`"]
  answer: A
  solution: |
    1. The keys are the lengths: pear → 4, Fig → 3, apple → 5.
    2. Sorting by key ascending: 3, 4, 5, i.e. Fig, pear, apple.
    3. `sorted` returns the original items, not the keys, so D is wrong.
    4. Answer **A**. B is alphabetical ignoring case and C is plain alphabetical with capitals first.
:::

## Exercises

:::exercise [easy] Middle items
Write `middle(xs)` that returns a new list of all items except the first and the last.
For lists with fewer than three items, return `[]`.

```python starter
def middle(xs):
    # your code here
    pass
```
```python tests
assert middle([1, 2, 3, 4]) == [2, 3]
assert middle([1, 2, 3]) == [2]
assert middle([1, 2]) == [], "two items: nothing in the middle"
assert middle([]) == []
data = [5, 6, 7]
middle(data)
assert data == [5, 6, 7], "don't change the input"
```

:::solution
```python
def middle(xs):
    return xs[1:-1]
```
`xs[1:-1]` cuts at gap 1 (after the first item) and gap -1 (before the last). For a
two-item list those two gaps are the same place, so the slice is empty; for shorter
lists the stop comes before the start, which also gives `[]`. Slices never raise errors,
so no `if` is needed, and a slice is a new list, so the input is unchanged.
:::
:::

:::exercise [easy] Rotate left
Write `rotate_left(xs, k)` that returns a new list with the first `k` items moved to the
end. For example `rotate_left([1, 2, 3, 4, 5], 2)` is `[3, 4, 5, 1, 2]`. Assume
`0 <= k <= len(xs)`.

```python starter
def rotate_left(xs, k):
    # your code here
    pass
```
```python tests
assert rotate_left([1, 2, 3, 4, 5], 2) == [3, 4, 5, 1, 2]
assert rotate_left([1, 2, 3], 0) == [1, 2, 3]
assert rotate_left([1, 2, 3], 3) == [1, 2, 3], "rotating by the length changes nothing"
assert rotate_left(["a", "b"], 1) == ["b", "a"]
```

:::solution
```python
def rotate_left(xs, k):
    return xs[k:] + xs[:k]
```
`xs[:k]` is the first `k` items and `xs[k:]` is the rest; because the slices meet at
the same gap `k`, together they contain every item exactly once. Putting the rest first
and the front last is exactly a left rotation. `+` creates a new list.
:::
:::

:::exercise [medium] Is it a palindrome list?
Write `is_palindrome(xs)` that returns `True` if the list reads the same forwards and
backwards. Then write
`word_palindrome(s)` that returns `True` if the string `s` is a palindrome ignoring
case and ignoring spaces, e.g. `"Never odd or even"`.

```python starter
def is_palindrome(xs):
    # your code here
    pass

def word_palindrome(s):
    # your code here
    pass
```
```python tests
assert is_palindrome([1, 2, 1])
assert is_palindrome([])
assert not is_palindrome([1, 2])
assert is_palindrome(["a", "b", "b", "a"])
assert word_palindrome("Never odd or even")
assert word_palindrome("racecar")
assert not word_palindrome("Python")
```

:::hint
`xs[::-1]` is a reversed copy. For the string, first build a version that is lower-case
with spaces removed (`s.lower()` and `s.replace(" ", "")`), then compare it with its reverse.
:::

:::solution
```python
def is_palindrome(xs):
    return xs == xs[::-1]

def word_palindrome(s):
    cleaned = s.lower().replace(" ", "")
    return cleaned == cleaned[::-1]
```
A sequence is a palindrome exactly when it equals its own reverse, and `[::-1]` makes a
reversed copy of lists and strings alike. `==` on lists compares item by item. For the
sentence, we normalise first (lower-case, no spaces) so that `"N"` matches `"n"` and the
spaces don't break the symmetry. `"neveroddoreven"` reversed is itself.
:::
:::

:::exercise [medium] Remove all copies
Write `remove_all(xs, v)` that removes **every** occurrence of `v` from the list `xs`
**in place** and returns how many it removed. (This is a case where the function is meant
to change its argument.)

```python starter
def remove_all(xs, v):
    # your code here
    pass
```
```python tests
data = [1, 2, 2, 3, 2, 4]
n = remove_all(data, 2)
assert data == [1, 3, 4], "every 2 must go, including neighbouring ones"
assert n == 3
data = [5, 5, 5]
assert remove_all(data, 5) == 3 and data == []
data = [1, 2]
assert remove_all(data, 9) == 0 and data == [1, 2]
```

:::hint
Removing inside `for x in xs` skips items. Instead, build the list of items to keep and
then replace the list's **contents** with slice assignment `xs[:] = ...`, which changes
the caller's list. Plain `xs = ...` would only rebind your local name.
:::

:::solution
```python
def remove_all(xs, v):
    kept = []
    for x in xs:
        if x != v:
            kept.append(x)
    removed = len(xs) - len(kept)
    xs[:] = kept
    return removed
```
We never modify the list while looping over it, which avoids the skipping bug. The count
is the difference in lengths. The key line is `xs[:] = kept`: slice assignment replaces
the contents of the *same* list object the caller passed in. If we wrote `xs = kept`,
only the local name `xs` would point at the new list and the caller would see no change
(lesson 7 draws the diagram). An alternative is `while v in xs: xs.remove(v)`, which is
correct but slower, since each `in` and `remove` scans the list.
:::
:::

:::exercise [hard] Sort students by grade, then name
Each student is a list `[name, grade]`. Write `rank(students)` that returns a **new** list
sorted by grade from highest to lowest, with ties broken by name in alphabetical order
ignoring case. The input must not change.

```python starter
def rank(students):
    # your code here
    pass
```
```python tests
s = [["bea", 80], ["Ali", 95], ["cai", 80], ["Dee", 95], ["eve", 60]]
assert rank(s) == [["Ali", 95], ["Dee", 95], ["bea", 80], ["cai", 80], ["eve", 60]]
assert s[0] == ["bea", 80], "the input order must not change"
assert rank([]) == []
assert rank([["Zed", 50], ["amy", 50]]) == [["amy", 50], ["Zed", 50]], "ties: alphabetical ignoring case"
```

:::hint
Use `sorted` (not `.sort`) so the input is untouched. Make the key a pair whose first
part puts high grades first and whose second part is the lower-case name: `(-grade, name.lower())`.
:::

:::solution
```python
def rank(students):
    return sorted(students, key=lambda s: (-s[1], s[0].lower()))
```
`sorted` returns a new list, so `students` keeps its order. The key turns each student
into a pair. Pairs compare first by their first part, and only if those are equal by
the second part. Negating the grade makes the highest grade the smallest key, so an
ascending sort lists it first, and among equal grades the lower-cased names sort A to Z.
Using `reverse=True` instead would also reverse the names, putting `cai` before `bea`.
:::
:::

:::exercise [hard] Merge two sorted lists
Write `merge(a, b)` that takes two lists, each already sorted in ascending order, and
returns one sorted list containing all their items. Don't call `sort` or `sorted`: walk
through both lists once, with an index into each. This is the heart of *merge sort*,
which you'll meet in the algorithms track.

```python starter
def merge(a, b):
    # your code here
    pass
```
```python tests
assert merge([1, 4, 9], [2, 3, 10]) == [1, 2, 3, 4, 9, 10]
assert merge([], [1, 2]) == [1, 2]
assert merge([1, 2], []) == [1, 2]
assert merge([1, 1], [1]) == [1, 1, 1]
assert merge([5], [1, 2, 3]) == [1, 2, 3, 5]
```

:::hint
Keep `i` for `a` and `j` for `b`, both starting at 0. While both have items left, append
the smaller of `a[i]` and `b[j]` and move that index on. When one list runs out, the rest
of the other is already sorted: add it with `extend` and a slice.
:::

:::solution
```python
def merge(a, b):
    result = []
    i = 0
    j = 0
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            result.append(a[i])
            i += 1
        else:
            result.append(b[j])
            j += 1
    result.extend(a[i:])
    result.extend(b[j:])
    return result
```
At every step the smallest item not yet used must be at the front of one of the two
remaining parts, `a[i:]` or `b[j:]`, because each list is sorted. So comparing just
`a[i]` and `b[j]` is enough. When the loop ends, at least one list is used up, and the
leftover slice of the other is sorted and no smaller than anything already added, so
`extend` finishes the job (extending with an empty slice does nothing). Each item is
handled once, so this takes time proportional to `len(a) + len(b)`.
:::
:::

:::summary
- `xs[start:stop]` is a **new list** with indices from `start` up to but **not including** `stop`. Picture cutting at the gaps between items.
- Missing bounds mean "from the start" and "to the end"; negative bounds count from the end; slices **clip** instead of raising `IndexError`.
- A **step** takes every k-th item; a negative step walks backwards, and `xs[::-1]` is a reversed copy.
- `xs[:]`, `list(xs)` and `xs.copy()` make **shallow copies**. Slice assignment `xs[a:b] = ys` and `del xs[a:b]` change the list in place.
- In-place methods (`append`, `extend`, `insert`, `remove`, `sort`, `reverse`, `clear`) return `None`; `pop` returns the removed item. `+` and `*` build new lists.
- `sorted(xs)` returns a new sorted list; `xs.sort()` sorts in place. Both take `reverse=True` and `key=function`, and both are **stable**.
- Don't change a list while looping over it; build a new list or loop over a copy.
:::
