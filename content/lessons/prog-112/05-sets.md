---
title: "Sets"
minutes: 45
objectives:
  - "Create sets, remove duplicates with them, and explain why they are unordered"
  - "Add and remove items and test membership, knowing why it is fast"
  - "Combine sets with union, intersection, difference and symmetric difference, and test subsets"
  - "Choose between a list, a set and a dictionary for a task"
---

Two friends compare their music libraries: which artists do they both like? Which does
only one of them have? A university checks which students registered for a course but
never submitted coursework. A spell-checker asks, ten thousand times a second, "is this
word in my dictionary of 100,000 words?" All of these are questions about **sets** in
the mathematical sense, and Python has a collection that answers them directly and fast.
You'll compare two libraries in one line and see, with a stopwatch, why the spell-checker
must not use a list.

## A set is a collection of distinct items, without order

A **set** is an unordered collection of **distinct** (no repeats) hashable items. You
write a set with braces, like a dictionary without the colons:

```python run
primes = {2, 3, 5, 7}
vowels = {"a", "e", "i", "o", "u"}
print(primes, len(primes))
print(type(vowels))

repeats = {1, 2, 2, 3, 3, 3}
print(repeats)          # duplicates simply disappear
```

Two properties define a set:

* **No duplicates.** Adding an item that's already there does nothing.
* **No order.** A set has no "first" item and no index. `primes[0]` is a `TypeError`.
  When you print a set, Python shows the items in some internal order that you shouldn't
  rely on. (Small integers often appear sorted, which fools people into thinking sets are
  ordered. Strings won't be.)

Because they have no order, two sets are equal when they contain the same items:

```python run
print({1, 2, 3} == {3, 2, 1})
print([1, 2, 3] == [3, 2, 1])    # lists care about order
```

:::warning `{}` is not an empty set
Braces with nothing inside make an empty **dictionary**, because dictionaries came first.
The empty set is written `set()`:

```python run
a = {}
b = set()
print(type(a), type(b))
```
:::

### Building sets from other collections

`set(...)` turns any collection into a set, dropping duplicates. That makes it the
standard way to **deduplicate**:

```python run
visitors = ["ana", "ben", "ana", "cai", "ben", "ana"]
unique = set(visitors)
print(unique)
print("distinct visitors:", len(unique))

print(set("mississippi"))          # the distinct letters
print(sorted(set("mississippi")))  # sorted() gives an ordered list back
```

`sorted(set(xs))` is the idiom for "the distinct values, in order". If you need to remove
duplicates **and keep the original order**, a set alone can't do it, because it forgets
order. Use a set to remember what you've seen while you build a list:

```python run
def dedupe_keep_order(xs):
    seen = set()
    result = []
    for x in xs:
        if x not in seen:
            seen.add(x)
            result.append(x)
    return result

print(dedupe_keep_order(["ana", "ben", "ana", "cai", "ben"]))
```

This "seen set" pattern is one of the most useful tricks in programming. (Another neat
way: `list(dict.fromkeys(xs))`, which uses the fact that dictionaries keep insertion order
and have unique keys.)

Items must be **hashable**, for exactly the reason keys of a dictionary must be: a set
is built on a hash table. So a set can hold numbers, strings and tuples, but not lists,
dicts or other sets.

```python run expect-error
s = {(0, 0), (1, 2)}     # tuples are fine
print(s)
t = {[0, 0], [1, 2]}     # lists are not
```

## Adding, removing and membership

Sets are mutable, though their items are not:

```python run
tags = {"python", "beginner"}
tags.add("tutorial")
tags.add("python")          # already there: no change
print(tags)

tags.remove("beginner")     # KeyError if missing
tags.discard("advanced")    # no error if missing
print(tags)

print("python" in tags)
print("java" not in tags)
```

The difference between `remove` and `discard` mirrors `d[k]` versus `d.get(k)`: `remove`
complains loudly about a missing item; `discard` quietly does nothing. `pop()` removes and
returns an arbitrary item, and `clear()` empties the set.

### Why membership is fast

The main reason to use a set is the speed of `in`. A list checks `x in xs` by comparing
`x` with each item in turn, so on average it looks at half the list, and at all of it when
the answer is "no". A set hashes `x` and jumps straight to the one place it could be.
Let's measure it. This builds a list and a set of the same 200,000 numbers, then asks
2,000 membership questions of each:

```python run
import time

n = 200_000
as_list = list(range(n))
as_set = set(as_list)
queries = list(range(n - 2000, n))   # near the end: the worst case for a list

start = time.perf_counter()
hits = 0
for q in queries:
    if q in as_list:
        hits += 1
list_time = time.perf_counter() - start

start = time.perf_counter()
hits = 0
for q in queries:
    if q in as_set:
        hits += 1
set_time = time.perf_counter() - start

print(f"list: {list_time:.4f} s")
print(f"set:  {set_time:.6f} s")
print(f"the set was about {list_time / set_time:,.0f} times faster")
```

On a typical machine the set wins by a factor of thousands, and the gap grows with $n$.
In the language you'll learn properly in the Algorithms track: membership in a list takes
time proportional to its length, $O(n)$; membership in a set takes, on average, the same
time whatever its size, $O(1)$.

| Question | List | Set |
|---|---|---|
| Is `x` in it? | slow for big collections ($O(n)$) | fast ($O(1)$ on average) |
| Keeps order? | yes | no |
| Allows duplicates? | yes | no |
| Indexing `c[i]`? | yes | no |
| Items must be hashable? | no | yes |

So if your program asks "have I seen this before?" or "is this allowed?" many times, keep
the reference collection in a set. Building the set costs one pass over the data, and
then every question is cheap.

:::example Finding the first repeated word
**Problem.** Find the first word in a text that appears a second time (the first word
whose *second* occurrence comes earliest). For "it was the best of times it was the worst",
the answer is `it`.

**Plan.** Walk through the words with a set of words seen so far. The first word that is
already in the set is the answer. This is one pass, and each check is a fast set lookup.

**Solution.**

1. Start with an empty set `seen`.
2. For each word: if it's in `seen`, return it; otherwise add it.
3. If the loop ends, there was no repeat: return `None`.

```python run
def first_repeat(text):
    seen = set()
    for word in text.lower().split():
        if word in seen:
            return word
        seen.add(word)
    return None

print(first_repeat("it was the best of times it was the worst of times"))
print(first_repeat("all words differ here"))
```

**Check.** The words are `it, was, the, best, of, times, it, …`. The seventh word, `it`, is
the first one already in the set, so the function returns `it`. With a list instead of a
set the answer would be the same, but each check would scan the list; for a book of
100,000 words that is the difference between milliseconds and minutes.
:::

## Set algebra: union, intersection, difference

Sets support the operations you may know from maths, with operators and with equivalent
methods. Picture two overlapping circles:

```text
        A                   B
    .-------.          .-------.
   /         \        /         \
  |  only A   |  both  |  only B  |
   \         / \      / \        /
    '-------'   '----'   '------'

  A | B   union                 everything in either
  A & B   intersection          only the overlap
  A - B   difference            in A but not in B
  A ^ B   symmetric difference  in exactly one of them
```

```python run
alice = {"Bach", "Coltrane", "Fairuz", "Radiohead"}
bilal = {"Fairuz", "Radiohead", "Umm Kulthum", "Bjork"}

print("both like:   ", alice & bilal)
print("either likes:", alice | bilal)
print("only Alice:  ", alice - bilal)
print("only Bilal:  ", bilal - alice)
print("not shared:  ", alice ^ bilal)
```

| Operator | Method | Meaning | Maths |
|---|---|---|---|
| `A | B` | `A.union(B)` | in A or B (or both) | $A \cup B$ |
| `A & B` | `A.intersection(B)` | in both | $A \cap B$ |
| `A - B` | `A.difference(B)` | in A, not in B | $A \setminus B$ |
| `A ^ B` | `A.symmetric_difference(B)` | in exactly one | $A \,\triangle\, B$ |
| `A <= B` | `A.issubset(B)` | every item of A is in B | $A \subseteq B$ |
| `A < B` | | subset and not equal | $A \subset B$ |
| `A >= B` | `A.issuperset(B)` | every item of B is in A | $A \supseteq B$ |
| | `A.isdisjoint(B)` | no items in common | $A \cap B = \emptyset$ |

Note that difference is not symmetric: `A - B` and `B - A` are different sets. The
operators need **both** sides to be sets; the methods accept any collection, so
`A.union(["x", "y"])` works while `A | ["x", "y"]` raises `TypeError`.

Each operator also has an in-place form that changes the left set: `A |= B` adds B's
items to A, `A &= B` keeps only the common items, `A -= B` removes B's items.

```python run
required = {"maths", "physics", "programming"}
taken = {"maths", "programming", "art"}

print("taken everything required?", required <= taken)
print("still missing:", required - taken)
print("extras:", taken - required)

taken |= {"physics"}           # take physics too
print("now complete?", required <= taken)
```

:::example Coursework audit
**Problem.** You have the list of students registered on a course and the list of
students who submitted coursework (some submitted twice, and one person submitted who
isn't registered). Report: who registered but didn't submit; who submitted without being
registered; and how many registered students submitted.

**Plan.** Turn both lists into sets (which also removes double submissions), then each
question is one set operation.

**Solution.**

1. `reg = set(registered)` and `sub = set(submitted)`.
2. Missing: `reg - sub`. Unexpected: `sub - reg`. Count: `len(reg & sub)`.
3. Sort the results for a tidy report.

```python run
registered = ["ana", "ben", "cai", "dee", "eli"]
submitted = ["ben", "eli", "ana", "ben", "zoe"]

reg = set(registered)
sub = set(submitted)

print("missing:   ", sorted(reg - sub))
print("unexpected:", sorted(sub - reg))
print("submitted: ", len(reg & sub), "of", len(reg))
```

**Check.** Registered students who submitted: ana, ben, eli (3 of 5). Missing: cai and dee.
Unexpected: zoe. Ben's double submission doesn't inflate the count, because the set holds
him once. The three lines of output match.
:::

## Frozen sets, and choosing the right collection

A **frozenset** is an immutable set. Because it can't change, it is hashable, so it can be
a dictionary key or an item of another set, which an ordinary set can't:

```python run
pair = frozenset({"ana", "ben"})
same_pair = frozenset({"ben", "ana"})
friendships = {pair: "since 2019"}
print(friendships[same_pair])     # order doesn't matter: the same key
```

Frozen sets are handy for unordered pairs, like "these two people are friends", where
`("ana", "ben")` and `("ben", "ana")` should mean the same thing.

You now know four built-in collections. Choosing well is half of writing a clear program:

| You need… | Use |
|---|---|
| items in order, possibly repeated, that you'll change | **list** |
| a small fixed record, or a key made of several parts | **tuple** |
| to look up a value by a key, or to count | **dict** |
| distinct items and fast "is it in there?", or set algebra | **set** |

:::warning Common mistakes with sets
1. **`{}` for an empty set.** It's an empty dict; use `set()`.
2. **Relying on order.** Sets have none. Sort (`sorted(s)`) whenever you need a
   predictable order, for example before printing or comparing output in a test.
3. **Indexing a set.** `s[0]` is a `TypeError`. Loop over it, or convert with `list(s)`.
4. **Deduplicating when order matters.** `list(set(xs))` loses the original order. Use the
   seen-set pattern.
5. **Putting unhashable things in a set.** Lists and dicts can't go in; use tuples or
   frozensets.
6. **Mixing up `remove` and `discard`.** `remove` raises `KeyError` for a missing item.
7. **`set("hello")` versus `{"hello"}`.** The first makes a set of the letters
   `{'h', 'e', 'l', 'o'}`; the second makes a set with one string in it.
:::

:::quiz Quick check
- q: "What is `len({3, 1, 3, 2, 1})`?"
  options: ["`5`", "`3`", "`2`", "An error"]
  answer: B
  solution: |
    1. A set keeps each distinct item once.
    2. The distinct items are 1, 2 and 3.
    3. So the length is **3**. Five counts duplicates; there is no error because ints are hashable.
- q: "For `A = {1, 2, 3, 4}` and `B = {3, 4, 5}`, what is `A - B`?"
  options: ["`{1, 2}`", "`{5}`", "`{1, 2, 5}`", "`{3, 4}`"]
  answer: A
  solution: |
    1. `A - B` keeps the items of A that are not in B.
    2. 3 and 4 are in B, so they are removed; 1 and 2 remain.
    3. Answer **A**. B is `B - A`, C is `A ^ B`, and D is `A & B`.
- q: "Which expressions are `True`? Select all that apply."
  type: multi
  options: ["`{1, 2} <= {1, 2, 3}`", "`{1, 2} == {2, 1}`", "`type({}) == set`", "`'a' in set('cat')`", "`{1, 2} < {1, 2}`"]
  answer: [A, B, D]
  solution: |
    1. A: every item of `{1, 2}` is in `{1, 2, 3}`, so it is a subset: `True`.
    2. B: sets ignore order, so they are equal: `True`.
    3. C: `{}` is an empty **dict**, so `type({})` is `dict`: `False`.
    4. D: `set('cat')` is `{'c', 'a', 't'}`, which contains `'a'`: `True`.
    5. E: `<` means a *proper* subset, which excludes equal sets: `False`.
    6. Correct set: **A, B, D**.
- q: "Why does `x in s` for a set usually run much faster than `x in xs` for a list of the same size?"
  options: ["Sets are sorted, so Python uses binary search", "Sets hash `x` and go straight to the one place it could be", "Sets store fewer items because they remove duplicates", "Lists are stored on disk and sets in memory"]
  answer: B
  solution: |
    1. A set is a hash table: Python computes `hash(x)` and checks only the slot it points to, so the time hardly depends on the size.
    2. A list must compare `x` with items one at a time.
    3. A is wrong: sets aren't sorted. C is irrelevant: with distinct items the sizes are equal and the set is still faster. D is false. Answer **B**.
:::

## Exercises

:::exercise [easy] Count distinct
Write `count_distinct(xs)` that returns how many different values appear in the list.

```python starter
def count_distinct(xs):
    # your code here
    pass
```
```python tests
assert count_distinct([1, 2, 2, 3, 3, 3]) == 3
assert count_distinct([]) == 0
assert count_distinct(["a", "A", "a"]) == 2, "'a' and 'A' are different strings"
```

:::solution
```python
def count_distinct(xs):
    return len(set(xs))
```
Converting to a set keeps one copy of each value; its length is the number of distinct
values. Strings are compared exactly, so `"a"` and `"A"` count separately.
:::
:::

:::exercise [easy] Common letters
Write `common_letters(a, b)` that returns a **sorted list** of the letters that appear in
both words, each listed once. Ignore case.

```python starter
def common_letters(a, b):
    # your code here
    pass
```
```python tests
assert common_letters("Python", "typhoon") == ["h", "n", "o", "p", "t", "y"]
assert common_letters("abc", "xyz") == []
assert common_letters("Aa", "a") == ["a"]
```

:::solution
```python
def common_letters(a, b):
    return sorted(set(a.lower()) & set(b.lower()))
```
`set(a.lower())` is the set of distinct lower-case letters of `a`. The intersection keeps
those in both words. Sets have no order, so `sorted` turns the result into a list in
alphabetical order, which also makes the output predictable for testing.
:::
:::

:::exercise [medium] Has duplicates?
Write `has_duplicates(xs)` that returns `True` if any value occurs more than once. Then
write `first_duplicate(xs)` that returns the first value that is seen for a second time,
or `None`. Both should make a single pass, using a set for fast lookups.

```python starter
def has_duplicates(xs):
    # your code here
    pass

def first_duplicate(xs):
    # your code here
    pass
```
```python tests
assert has_duplicates([1, 2, 3, 2])
assert not has_duplicates([1, 2, 3])
assert not has_duplicates([])
assert first_duplicate([5, 1, 7, 1, 5]) == 1, "1 repeats before 5 does"
assert first_duplicate([1, 2, 3]) is None
```

:::hint
For `has_duplicates` there's a one-liner comparing two lengths. For `first_duplicate`,
use the seen-set pattern and return as soon as you meet a value already in the set.
:::

:::solution
```python
def has_duplicates(xs):
    return len(set(xs)) < len(xs)

def first_duplicate(xs):
    seen = set()
    for x in xs:
        if x in seen:
            return x
        seen.add(x)
    return None
```
If the set is smaller than the list, something was dropped as a duplicate. For the first
duplicate, the seen-set remembers everything before the current position, so the first
`x` found in it is the earliest second occurrence. In `[5, 1, 7, 1, 5]` the second `1`
(index 3) comes before the second `5` (index 4). Each `in` and `add` on a set is fast, so
the whole function takes one quick pass.
:::
:::

:::exercise [medium] Pairs that sum to a target
Write `has_pair_with_sum(xs, target)` that returns `True` if two items at **different
positions** in `xs` add up to `target`. Do it in one pass with a set (not two nested loops).

```python starter
def has_pair_with_sum(xs, target):
    # your code here
    pass
```
```python tests
assert has_pair_with_sum([3, 8, 1, 5], 9), "8 + 1"
assert not has_pair_with_sum([3, 8, 1, 5], 20)
assert not has_pair_with_sum([5], 10), "one item can't be used twice"
assert has_pair_with_sum([5, 5], 10), "two equal items at different positions are fine"
assert not has_pair_with_sum([], 0)
```

:::hint
As you walk through the list, ask: "have I already seen the number that would complete
this one?", i.e. is `target - x` in the set of earlier items? Only then add `x`.
:::

:::solution
```python
def has_pair_with_sum(xs, target):
    seen = set()
    for x in xs:
        if target - x in seen:
            return True
        seen.add(x)
    return False
```
For each `x`, its partner must be `target - x`. If that partner appeared *earlier*, it's in
`seen` and we have a pair at two different positions. Checking before adding `x` is what
stops a single `5` from pairing with itself for target 10, while `[5, 5]` works because
the first 5 is in `seen` when the second arrives. The nested-loop version compares about
$n^2/2$ pairs; this does $n$ fast set operations.
:::
:::

:::exercise [hard] Friends of friends
A social network is a dict mapping each person to the **set** of their friends (friendship
goes both ways). Write `suggestions(network, person)` that returns the set of people who
are friends of `person`'s friends but are neither `person` nor already their friend.

```python starter
def suggestions(network, person):
    # your code here
    pass
```
```python tests
net = {
    "ana": {"ben", "cai"},
    "ben": {"ana", "dee"},
    "cai": {"ana", "dee", "eli"},
    "dee": {"ben", "cai"},
    "eli": {"cai"},
}
assert suggestions(net, "ana") == {"dee", "eli"}
assert suggestions(net, "eli") == {"ana", "dee"}
assert suggestions({"solo": set()}, "solo") == set()
```

:::hint
Union together the friend sets of each friend (`result |= network[f]`), then subtract the
person's own friends and the person themselves.
:::

:::solution
```python
def suggestions(network, person):
    friends = network[person]
    candidates = set()
    for f in friends:
        candidates |= network[f]
    return candidates - friends - {person}
```
For `ana`, the friends are `ben` and `cai`. Their friends are `{ana, dee}` and
`{ana, dee, eli}`; the union is `{ana, dee, eli}`. Removing ana's existing friends
(`ben`, `cai`, which happen not to be there) and `ana` itself leaves `{dee, eli}`. Note
`{person}` (a one-item set) rather than `person`, since `-` needs a set on both sides. The
union also removes duplicates automatically: `dee` is reached twice but listed once.
:::
:::

:::exercise [hard] Anagram groups
Two words are **anagrams** if one's letters can be rearranged into the other ("listen",
"silent"). Write `anagram_groups(words)` that returns a **list of sets**, one for each
group of two or more words that are anagrams of each other, ignoring case. Order the
groups by the first appearance of any of their words.

```python starter
def anagram_groups(words):
    # your code here
    pass
```
```python tests
ws = ["listen", "google", "Silent", "enlist", "banana", "gogole", "cat"]
assert anagram_groups(ws) == [{"listen", "Silent", "enlist"}, {"google", "gogole"}]
assert anagram_groups(["a", "b"]) == []
assert anagram_groups([]) == []
```

:::hint
Words are anagrams exactly when their **sorted lower-case letters** are equal. Turn that
into a hashable signature with `tuple(sorted(w.lower()))` (or `"".join(...)`), and group
the words in a dict keyed by signature. Dicts remember insertion order, which handles the
ordering requirement.
:::

:::solution
```python
def anagram_groups(words):
    groups = {}
    for w in words:
        signature = tuple(sorted(w.lower()))
        groups.setdefault(signature, set()).add(w)
    result = []
    for g in groups.values():
        if len(g) >= 2:
            result.append(g)
    return result
```
`sorted("Silent".lower())` is `['e', 'i', 'l', 'n', 's', 't']`, the same as for "listen"
and "enlist". A list can't be a dict key, so we convert it to a tuple. The grouping pattern
collects each word into the set for its signature. Because a dict keeps keys in the order
they were first inserted, the groups come out in order of first appearance ("listen"
before "google"). Finally we keep only groups with at least two words. Sets are the right
value type here because the order *within* a group doesn't matter, and equal sets compare
equal in the tests regardless of order.
:::
:::

:::summary
- A **set** holds distinct, hashable items with no order: `{1, 2, 3}`. The empty set is `set()`, because `{}` is an empty dict.
- `set(xs)` removes duplicates; `sorted(set(xs))` gives distinct values in order; the **seen-set** pattern removes duplicates while keeping order.
- `add`, `remove` (raises if missing), `discard` (doesn't) change a set; there is no indexing.
- `x in s` is fast, about $O(1)$ on average, because sets are hash tables; `x in list` is $O(n)$. Use a set for repeated membership tests.
- Set algebra: `|` union, `&` intersection, `-` difference, `^` symmetric difference, `<=` subset, `isdisjoint`.
- A **frozenset** is an immutable, hashable set, usable as a dict key.
- Pick the collection by the job: list (ordered, changing), tuple (fixed record), dict (lookup by key), set (distinct items, membership).
:::
