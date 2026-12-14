---
title: "Dictionaries"
minutes: 55
objectives:
  - "Create dictionaries, look up values with `[]` and `get`, and add, change and delete entries"
  - "Loop over keys, values and items, and use the counting and grouping patterns"
  - "Model structured data with nested dictionaries and lists"
  - "Explain why keys must be hashable and why dictionary lookup is fast"
---

A phone's contact list doesn't make you remember that your mother is contact number
37. You type a **name** and get the number. A list can only answer "what is at position
37?", but most real questions are of the form "what goes with *this*?": the price of
*this* product, the capital of *this* country, the number of times *this* word appears in
a book. Python's answer is the **dictionary**, probably the single most useful data
structure in the language. By the end of this lesson you'll count the words of a whole
text in five lines.

## Keys and values

A **dictionary** (type `dict`) stores **key–value pairs**. Each **key** maps to one
**value**, and you look values up by key rather than by position. You write a dictionary
with braces, with a colon between each key and its value:

```python run
capitals = {"France": "Paris", "Japan": "Tokyo", "Saudi Arabia": "Riyadh"}
ages = {"Ada": 36, "Alan": 41}
empty = {}

print(capitals)
print(capitals["Japan"])      # look up by key
print(len(capitals))          # number of pairs
print(type(empty))
```

A dictionary is like a two-column table where the left column (keys) has no repeats:

```text
   key              value
 +----------------+----------+
 | "France"       | "Paris"  |
 | "Japan"        | "Tokyo"  |
 | "Saudi Arabia" | "Riyadh" |
 +----------------+----------+
```

Keys are **unique**: if you write the same key twice, the later value wins. Values can be
anything and may repeat. Dictionaries keep their pairs in the order they were first
inserted (guaranteed since Python 3.7), which makes printed output predictable.

You can also build a dictionary from a list of pairs, or from two parallel lists with
`zip`:

```python run
pairs = [("H", 1), ("He", 2), ("Li", 3)]
atomic = dict(pairs)
print(atomic)

symbols = ["C", "N", "O"]
numbers = [6, 7, 8]
print(dict(zip(symbols, numbers)))
```

### Looking up, safely

Looking up a key that isn't there raises a `KeyError`:

```python run expect-error
capitals = {"France": "Paris", "Japan": "Tokyo"}
print(capitals["Italy"])
```

There are two standard ways to avoid it. Test first with `in`, which checks the **keys**
(not the values):

```python run
capitals = {"France": "Paris", "Japan": "Tokyo"}
print("Japan" in capitals)
print("Tokyo" in capitals)       # False: in looks at keys only

country = "Italy"
if country in capitals:
    print(capitals[country])
else:
    print("Unknown country:", country)
```

Or use the `get` method, which returns a default instead of failing. With one argument
the default is `None`:

```python run
capitals = {"France": "Paris", "Japan": "Tokyo"}
print(capitals.get("Japan"))
print(capitals.get("Italy"))
print(capitals.get("Italy", "not known"))
```

Use `d[key]` when a missing key would be a bug you want to hear about loudly, and
`d.get(key, default)` when a missing key is normal.

## Changing a dictionary

Dictionaries are mutable. Assigning to a key **adds** the pair if the key is new, or
**replaces** the value if it already exists. (This is different from lists, where you
can't assign past the end.)

```python run
stock = {"apples": 10, "pears": 4}
stock["kiwis"] = 7        # new key: added
stock["apples"] = 12      # existing key: replaced
stock["pears"] -= 1       # read, change, write back
print(stock)

del stock["kiwis"]        # remove a pair (KeyError if missing)
print(stock)

n = stock.pop("pears")    # remove and return the value
print(n, stock)
print(stock.pop("plums", 0))   # pop with a default never raises

stock.update({"figs": 3, "apples": 20})   # merge another dict in
print(stock)
```

| Operation | Effect |
|---|---|
| `d[k] = v` | add or replace |
| `d[k]` | value for `k`; `KeyError` if missing |
| `d.get(k, default)` | value for `k`, or `default` |
| `k in d` | is `k` a key? |
| `del d[k]` | remove; `KeyError` if missing |
| `d.pop(k, default)` | remove and return value (or `default`) |
| `d.update(other)` | copy all pairs from `other` in |
| `d.setdefault(k, v)` | if `k` is missing, set it to `v`; return `d[k]` |
| `len(d)` | number of pairs |

## Looping over a dictionary

A `for` loop over a dictionary gives you its **keys**, in insertion order:

```python run
prices = {"tea": 2.5, "coffee": 3.0, "juice": 4.0}
for item in prices:
    print(item, "costs", prices[item])
```

Three methods give **views** of the dictionary's contents: `keys()`, `values()` and
`items()`. The most useful is `items()`, which gives `(key, value)` tuples that you
unpack in the loop:

```python run
prices = {"tea": 2.5, "coffee": 3.0, "juice": 4.0}
for item, price in prices.items():
    print(f"{item:>8}: {price:.2f}")

print(list(prices.keys()))
print(list(prices.values()))
print("total:", sum(prices.values()))
print("most expensive:", max(prices, key=prices.get))
```

The last line is a gem: `max` over a dict looks at the keys, and `key=prices.get` tells it
to compare each key by its *value*. (The `f"..."` strings with `{...}` are **f-strings**,
which insert values into text with formatting; the next module covers them fully.)

To get the pairs sorted by value, sort the items with a key:

```python run
prices = {"tea": 2.5, "coffee": 3.0, "juice": 4.0, "water": 1.0}
cheap_first = sorted(prices.items(), key=lambda pair: pair[1])
print(cheap_first)
for item, price in cheap_first[:2]:
    print("bargain:", item)
```

:::warning Don't change a dictionary's size while looping over it
Adding or deleting keys inside `for k in d:` raises
`RuntimeError: dictionary changed size during iteration`. Changing the *values* of
existing keys is fine. To delete as you go, loop over a copy of the keys:
`for k in list(d):`.
:::

## The counting pattern

Here is the most important dictionary idiom of all. To count how many times each thing
occurs, use the things as keys and the counts as values:

```python run
words = "the cat sat on the mat the end".split()
counts = {}
for w in words:
    if w in counts:
        counts[w] += 1
    else:
        counts[w] = 1
print(counts)
```

Using `get` with a default of 0 shortens the loop body to one line, and you'll see this
form everywhere:

```python run
words = "the cat sat on the mat the end".split()
counts = {}
for w in words:
    counts[w] = counts.get(w, 0) + 1
print(counts)
print("'the' appears", counts["the"], "times")
```

Read the key line as: "the new count for `w` is its old count (or 0 if we've never seen
it) plus one". The standard library also offers `collections.Counter`, a dictionary made
for counting, which does all this for you:

```python run
from collections import Counter
words = "the cat sat on the mat the end".split()
c = Counter(words)
print(c.most_common(2))
```

Learn the hand-written pattern first, because the same shape solves many other problems.

:::example Letter frequencies
**Problem.** Find the three most common letters in a sentence, ignoring case and
ignoring anything that isn't a letter.

**Plan.** Count with a dictionary, keeping only characters for which `ch.isalpha()` is
true, after lower-casing. Then sort the items by count, highest first, and slice.

**Solution.**

1. Lower-case the text and loop over its characters.
2. Skip non-letters; count the rest with `get(ch, 0) + 1`.
3. Sort the `(letter, count)` items by `-count`, breaking ties alphabetically, and take three.

```python run
text = "Better late than never, but never late is better."
counts = {}
for ch in text.lower():
    if ch.isalpha():
        counts[ch] = counts.get(ch, 0) + 1

top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
for letter, n in top:
    print(letter, n)
```

**Check.** Count `r` by hand: bette**r**, neve**r**, neve**r**, bette**r**, so 4. The
program prints `e 10`, `t 8`, `r 4`. The next letters (`a`, `b` and `n`, three each) are
all below 4, so the top three can't be anything else. When a hand check gets fiddly,
`print(counts)` shows every count at once, and it is worth doing before you trust a result.
:::

### Grouping

A close cousin of counting is **grouping**: the values are lists that collect everything
belonging to each key.

```python run
words = ["apple", "avocado", "banana", "blueberry", "cherry", "apricot"]
by_letter = {}
for w in words:
    first = w[0]
    if first not in by_letter:
        by_letter[first] = []
    by_letter[first].append(w)
print(by_letter)
```

`setdefault` does the "create an empty list if needed, then give me the list" step in one
call: `by_letter.setdefault(first, []).append(w)`. The standard library's
`collections.defaultdict(list)` goes one step further and creates the empty list
automatically on first access.

## Nested data

Values can be lists or other dictionaries, so you can describe richly structured data.
This is exactly the shape of JSON, the format most web services use to exchange data
(you'll read JSON files in the next module).

```python run
students = {
    "s001": {"name": "Reem", "marks": [80, 90, 85], "year": 2},
    "s002": {"name": "Omar", "marks": [70, 75, 95], "year": 1},
}

print(students["s001"]["name"])          # outer key, then inner key
print(students["s002"]["marks"][-1])     # then a list index

students["s002"]["marks"].append(88)     # change something deep inside
students["s003"] = {"name": "Lina", "marks": [], "year": 1}

for sid, info in students.items():
    marks = info["marks"]
    avg = sum(marks) / len(marks) if marks else 0
    print(sid, info["name"], "year", info["year"], "average", round(avg, 1))
```

Read a chain like `students["s002"]["marks"][-1]` left to right, one step at a time:
`students["s002"]` is a dict; its `"marks"` is a list; `[-1]` is that list's last item.

:::example Inverting a dictionary
**Problem.** A dictionary maps each student to their tutor group. Produce the reverse
mapping: each group to a sorted list of its students.

**Plan.** Several students share a group, so the inverse can't map group → one student;
it must map group → list of students. That's the grouping pattern, with the old values as
the new keys.

**Solution.**

1. Loop over `items()` to get `student, group`.
2. Append `student` to the list stored under `group`, creating it if needed.
3. Sort each list at the end.

```python run
group_of = {"Reem": "A", "Omar": "B", "Lina": "A", "Sami": "C", "Hana": "B"}

members = {}
for student, group in group_of.items():
    members.setdefault(group, []).append(student)
for group in members:
    members[group].sort()

print(members)
```

**Check.** Group A should hold Lina and Reem, B Hana and Omar, C only Sami. The output
is `{'A': ['Lina', 'Reem'], 'B': ['Hana', 'Omar'], 'C': ['Sami']}`. Every student appears
exactly once, and the total number of names (5) is unchanged, a quick sanity test for any
inversion. Note that sorting the lists in the second loop changes values, not keys, so it
is safe to do while looping over the dictionary.
:::

## Keys must be hashable, and why lookup is fast

Not every value can be a key. Try a list:

```python run expect-error
d = {}
d[[1, 2]] = "pair"
```

```text
TypeError: unhashable type: 'list'
```

To understand why, you need a rough idea of how a dictionary finds things so quickly.

When you store a key, Python computes the key's **hash**: an integer derived from the
key's contents by the built-in `hash` function. Equal values always have equal hashes. The
dictionary uses that number to choose a slot in an internal table, like the number on a
locker. To look the key up later, Python hashes it again, goes straight to that slot, and
checks the key with `==`. It doesn't search through the other keys at all.

```python run
print(hash("France"))
print(hash("France") == hash("Fran" + "ce"))   # equal values, equal hashes
print(hash((1, 2)))                            # tuples of hashable things are hashable
print(hash(42))
```

(String hashes change from one run of Python to the next, for security reasons, so your
numbers will differ. They are stable within one run, which is all a dictionary needs.)

Now imagine a list key `[1, 2]` was stored in the locker chosen by its hash, and then
someone appended `3` to that list. Its contents, and therefore its hash, would change, and
the dictionary would look in the wrong locker forever. So Python only allows **hashable**
keys: values whose hash can never change. In practice:

| Can be a key (hashable) | Can't be a key (unhashable) |
|---|---|
| `int`, `float`, `bool`, `str` | `list` |
| `tuple` (if all its items are hashable) | `dict` |
| `None` | `set` |

Need a list-like key, such as a grid position? Use a tuple: `board[(2, 3)] = "X"`.
(Python lets you drop the brackets: `board[2, 3]` means the same.)

:::aside How fast is "fast"?
For a list, `x in xs` may compare `x` against every item, so the time grows in proportion
to the length $n$: we say it takes $O(n)$ time. A dictionary lookup, `k in d` or `d[k]`,
hashes the key and jumps to one slot, so on average it takes about the same time whether
the dictionary holds ten keys or ten million: $O(1)$, or **constant time** on average.
The "on average" hides some details (two keys can land in the same slot, and the table
occasionally grows), which the Data structures track explains properly under the name
**hash table**. For now, the intuition is enough: if you look things up by a key many
times, a dictionary beats searching a list, often by a factor of thousands.
:::

:::warning Common mistakes with dictionaries
1. **`KeyError` on a missing key.** Use `in` or `get` when a key might not be there.
2. **Expecting `in` to search values.** `"Tokyo" in capitals` is `False`; use
   `"Tokyo" in capitals.values()` (which is a slow, linear search).
3. **Indexing by position.** `d[0]` looks for the *key* `0`, not "the first pair". Use
   `list(d)[0]` if you really need the first key.
4. **Using a list as a key.** `TypeError: unhashable type: 'list'`. Convert it to a tuple.
5. **Changing the dict's size while looping over it.** Loop over `list(d)` instead.
6. **Forgetting to initialise in the counting pattern.** `counts[w] += 1` on a new word is
   a `KeyError`; write `counts[w] = counts.get(w, 0) + 1`.
7. **Writing `{}` for an empty set.** `{}` is an empty *dictionary*; the empty set is
   `set()` (next lesson).
:::

:::quiz Quick check
- q: "What does `d.get('x', 0)` return when `d = {'x': 5, 'y': 7}`?"
  options: ["`0`", "`5`", "`('x', 5)`", "A `KeyError`"]
  answer: B
  solution: |
    1. `get` looks up the key `'x'`, which exists.
    2. Its value is 5, so `get` returns **5**. The default 0 is used only when the key is missing.
    3. `get` never raises `KeyError`, and it returns the value, not the pair.
- q: "After `d = {'a': 1}`, `d['b'] = 2` and `d['a'] = 3`, what is `d`?"
  options: ["`{'a': 3, 'b': 2}`", "`{'a': 1, 'b': 2, 'a': 3}`", "`{'b': 2, 'a': 3}`", "A `KeyError`, because `'b'` was not there"]
  answer: A
  solution: |
    1. `d['b'] = 2` adds a new key, at the end: `{'a': 1, 'b': 2}`.
    2. `d['a'] = 3` replaces the value of the existing key; keys are unique and the key keeps its original position.
    3. Result: `{'a': 3, 'b': 2}`, **A**. Assigning to a new key adds it rather than raising an error.
- q: "Which of these can be used as dictionary keys? Select all that apply."
  type: multi
  options: ["`'name'`", "`(1, 2)`", "`[1, 2]`", "`3.5`", "`{'a': 1}`"]
  answer: [A, B, D]
  solution: |
    1. Strings, tuples of hashable items and floats are immutable and hashable: A, B, D.
    2. Lists and dicts are mutable, so they are unhashable; using them raises `TypeError`.
    3. Correct set: **A, B, D**.
- q: "What is printed? `counts = {}`; for each `c` in `'abca'`: `counts[c] = counts.get(c, 0) + 1`; then `print(counts)`"
  options: ["`{'a': 2, 'b': 1, 'c': 1}`", "`{'a': 1, 'b': 1, 'c': 1}`", "`{'abca': 1}`", "A `KeyError` on the first character"]
  answer: A
  solution: |
    1. `a`: not present, so `get` gives 0 and `counts['a'] = 1`.
    2. `b`: `counts['b'] = 1`. `c`: `counts['c'] = 1`.
    3. `a` again: `get` gives 1, so `counts['a'] = 2`.
    4. The dict is `{'a': 2, 'b': 1, 'c': 1}`, in first-seen order: **A**. `get` prevents the `KeyError`.
:::

## Exercises

:::exercise [easy] Price lookup with a default
Write `price_of(menu, item)` that returns the price of `item` from the dictionary `menu`,
or `None` if it isn't on the menu. Don't let it raise an error.

```python starter
def price_of(menu, item):
    # your code here
    pass
```
```python tests
menu = {"tea": 2.5, "coffee": 3.0}
assert price_of(menu, "tea") == 2.5
assert price_of(menu, "cake") is None, "missing items give None"
assert price_of({}, "tea") is None
```

:::solution
```python
def price_of(menu, item):
    return menu.get(item)
```
`get` with one argument returns the value if the key exists and `None` otherwise, which is
exactly the specification. `menu[item]` would raise `KeyError` for `"cake"`.
:::
:::

:::exercise [easy] Count the votes
Write `tally(votes)` that takes a list of candidate names and returns a dictionary from
each name to the number of votes it got.

```python starter
def tally(votes):
    # your code here
    pass
```
```python tests
assert tally(["A", "B", "A", "C", "A"]) == {"A": 3, "B": 1, "C": 1}
assert tally([]) == {}
assert tally(["Z"]) == {"Z": 1}
```

:::solution
```python
def tally(votes):
    counts = {}
    for v in votes:
        counts[v] = counts.get(v, 0) + 1
    return counts
```
This is the counting pattern. For each vote, the new count is the old count (0 if the name
is new) plus one. Two dictionaries are equal when they have the same pairs, whatever
the order, so the tests compare cleanly.
:::
:::

:::exercise [medium] The winner
Write `winner(votes)` that returns the name with the most votes. If several names tie
for the most, return the one that comes first **alphabetically**. Return `None` for no
votes.

```python starter
def winner(votes):
    # your code here
    pass
```
```python tests
assert winner(["A", "B", "A"]) == "A"
assert winner(["Zed", "Amy", "Zed", "Amy"]) == "Amy", "tie: alphabetical first"
assert winner([]) is None
assert winner(["solo"]) == "solo"
```

:::hint
Count first. Then you want the name with the largest count, breaking ties by the smallest
name. A key of `(-count, name)` with `min` does both at once.
:::

:::solution
```python
def winner(votes):
    if not votes:
        return None
    counts = {}
    for v in votes:
        counts[v] = counts.get(v, 0) + 1
    return min(counts, key=lambda name: (-counts[name], name))
```
`min` over a dictionary considers its keys. Each name is compared by the tuple
`(-count, name)`: the most votes gives the most negative first part, so it is smallest,
and among equal counts the alphabetically first name is smaller. Using `max` with
`key=counts.get` would find a top scorer but break ties by insertion order, not
alphabetically.
:::
:::

:::exercise [medium] Group words by length
Write `group_by_length(words)` that returns a dictionary mapping each word length to the
list of words with that length, in the order they appear.

```python starter
def group_by_length(words):
    # your code here
    pass
```
```python tests
assert group_by_length(["hi", "cat", "to", "dog", "a"]) == {2: ["hi", "to"], 3: ["cat", "dog"], 1: ["a"]}
assert group_by_length([]) == {}
assert group_by_length(["same", "size"]) == {4: ["same", "size"]}
```

:::solution
```python
def group_by_length(words):
    groups = {}
    for w in words:
        groups.setdefault(len(w), []).append(w)
    return groups
```
`setdefault(len(w), [])` returns the list already stored for that length, or stores and
returns a brand-new empty list if there isn't one. Appending to the returned list changes
the list inside the dictionary, because it *is* that list. Words keep their original order
within each group because we append in order.
:::
:::

:::exercise [hard] Inventory update
An inventory is a dict `{item: quantity}`. Write `apply_orders(stock, orders)` where
`orders` is a list of `(item, change)` tuples (positive for deliveries, negative for
sales). Return a **new** dictionary after applying all orders, in which items whose
quantity reaches 0 are removed. If a sale would make a quantity negative, raise a
`ValueError`. The original `stock` must not change.

```python starter
def apply_orders(stock, orders):
    # your code here
    pass
```
```python tests
s = {"apples": 5, "pears": 2}
assert apply_orders(s, [("apples", -2), ("kiwis", 4)]) == {"apples": 3, "pears": 2, "kiwis": 4}
assert apply_orders(s, [("pears", -2)]) == {"apples": 5}, "zero stock is removed"
assert s == {"apples": 5, "pears": 2}, "the original must not change"
try:
    apply_orders(s, [("apples", -9)])
    assert False, "overselling should raise ValueError"
except ValueError:
    pass
```

:::hint
Start with `new = dict(stock)` (a copy). For each order, compute the new quantity with
`get(item, 0) + change`. Check for negative, then either store it or delete the key.
Raising an error is written `raise ValueError("message")`; `pass` means "do nothing".
:::

:::solution
```python
def apply_orders(stock, orders):
    new = dict(stock)
    for item, change in orders:
        qty = new.get(item, 0) + change
        if qty < 0:
            raise ValueError("not enough " + item)
        if qty == 0:
            new.pop(item, None)
        else:
            new[item] = qty
    return new
```
`dict(stock)` makes a new dictionary with the same pairs, so changes to `new` don't touch
the caller's `stock` (the values are numbers, so a shallow copy is enough). `get(item, 0)`
treats unknown items as having zero stock, which makes deliveries of new items work. We
check for a negative result *before* storing anything, and `pop(item, None)` removes a
key without failing even if the item was never in stock (for example a delivery of 0).
:::
:::

:::exercise [hard] Nested report
`grades` is a dict mapping student names to dicts of `{subject: mark}`. Write
`subject_averages(grades)` that returns a dict mapping each subject to the average mark
(a float) of the students who took it. Different students may take different subjects.

```python starter
def subject_averages(grades):
    # your code here
    pass
```
```python tests
g = {
    "Reem": {"maths": 90, "physics": 80},
    "Omar": {"maths": 70},
    "Lina": {"physics": 100, "chemistry": 60},
}
assert subject_averages(g) == {"maths": 80.0, "physics": 90.0, "chemistry": 60.0}
assert subject_averages({}) == {}
```

:::hint
Use two accumulator dictionaries keyed by subject, `totals` and `counts`, filled by a
nested loop: over students' `items()`, then over each student's subject dict `items()`.
Then build the result in a final loop.
:::

:::solution
```python
def subject_averages(grades):
    totals = {}
    counts = {}
    for student, marks in grades.items():
        for subject, mark in marks.items():
            totals[subject] = totals.get(subject, 0) + mark
            counts[subject] = counts.get(subject, 0) + 1
    averages = {}
    for subject in totals:
        averages[subject] = totals[subject] / counts[subject]
    return averages
```
The outer loop walks the students and the inner loop walks each student's own subjects,
so a subject only contributes when a student actually took it. Two counting-style
accumulators keep the running sum and the number of marks per subject; dividing at the
end gives the averages. Maths: (90 + 70)/2 = 80; physics: (80 + 100)/2 = 90; chemistry:
60/1 = 60.
:::
:::

:::summary
- A **dictionary** maps unique, **hashable** keys to values: `{"Japan": "Tokyo"}`. Look up with `d[k]` (raises `KeyError` if missing) or `d.get(k, default)`.
- `d[k] = v` adds or replaces; `del d[k]` and `d.pop(k, default)` remove; `k in d` tests **keys**.
- Looping over a dict gives keys in insertion order; `d.items()` gives `(key, value)` pairs to unpack; `d.values()` gives values.
- The **counting pattern** `counts[x] = counts.get(x, 0) + 1` and the **grouping pattern** `groups.setdefault(k, []).append(x)` solve a huge range of problems.
- Dicts and lists nest to describe structured, JSON-like data; read chains like `d["a"]["b"][0]` one step at a time.
- Keys must be **hashable** (immutable): strings, numbers, tuples yes; lists, dicts, sets no.
- Hashing makes lookup take about the same time however big the dictionary is ($O(1)$ on average), unlike searching a list ($O(n)$).
:::
