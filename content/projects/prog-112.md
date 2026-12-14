---
title: "Project: A word-frequency analyser"
lead: "Turn any text into numbers: its most common words, its longest words and the shape of its alphabet, using every collection from this module."
---

Which words does an author lean on? Is a speech full of "I" or "we"? Is a passage
English or Spanish, judging only by its letters? Questions like these are the starting
point of real fields: **stylometry** (identifying authors by their word habits), search
engines (which rank documents partly by word frequencies), and classical code-breaking
(which starts from letter frequencies). In this project you'll build the core of such a
tool from scratch, and you'll use lists, tuples, dictionaries, sets, comprehensions and
careful copying, all in one program.

## What you'll build

A small library of functions plus a `report(text)` function that prints an analysis of
any text you give it. For the opening of Charles Dickens's *A Tale of Two Cities*, the
finished report might begin like this:

```text
Words: 119   Distinct: 58   Lexical diversity: 0.49

Top 5 words (ignoring stop words):
  1. age          2
  2. before       2
  3. direct       2
  4. epoch        2
  5. going        2

Longest words:
  authorities (11), foolishness (11), incredulity (11), superlative (11), comparison (10)

Letter histogram:
  a  ################                           28
  b  ###                                         5
  c  ####                                        7
  d  ########                                   14
  e  ########################################   69
  ...
```

(These are the real numbers for that passage with the stop-word list from milestone 2. Your
layout may differ; designing a clear one is part of the job.)

## Specification

Write these functions. Each one does a single job and is tested on its own.

| Function | Returns |
|---|---|
| `words(text)` | a list of the words in `text`, lower-cased, with punctuation removed. An apostrophe *inside* a word is kept (`"don't"`), so is a hyphen inside a word (`"well-known"`); digits are dropped. |
| `word_counts(ws)` | a dict mapping each word to how often it occurs. |
| `top_words(counts, n, stop=frozenset())` | a list of the `n` most frequent `(word, count)` tuples, highest count first, ties broken alphabetically, leaving out any word in the set `stop`. |
| `longest_words(ws, n)` | the `n` longest **distinct** words, longest first, ties broken alphabetically. |
| `letter_histogram(text)` | a dict with exactly the 26 keys `"a"` to `"z"` in order, each mapped to how many times that letter (either case) appears. |
| `report(text, n=10)` | `None`; prints the analysis: totals, lexical diversity, top words, longest words and the histogram as a bar chart. |

Rules that make the project a real test of this module:

* No function may **mutate** its arguments. `report` must leave `text` and any list it is
  given exactly as they were.
* No mutable default arguments (look at the signature of `top_words`: why is its default a
  `frozenset`?).
* Use the right collection for each job: a dict for counting, a set for stop words and
  distinct words, tuples for `(word, count)` pairs, and comprehensions where they read well.

**Lexical diversity** is the number of distinct words divided by the total number of
words: 1.0 means no word repeats; a long, repetitive text scores low.

## Leads

**First step.** Before writing any function, look at the problem with your own eyes. Run
this, and notice what goes wrong with a plain `split()`:

```python run
TEXT = """It was the best of times, it was the worst of times, it was the age of
wisdom, it was the age of foolishness, it was the epoch of belief, it was the epoch
of incredulity, it was the season of Light, it was the season of Darkness, it was the
spring of hope, it was the winter of despair, we had everything before us, we had
nothing before us, we were all going direct to Heaven, we were all going direct the
other way - in short, the period was so far like the present period, that some of its
noisiest authorities insisted on its being received, for good or for evil, in the
superlative degree of comparison only."""

raw = TEXT.split()
print(raw[:12])
print("'times,' and 'times' would be counted as different words:", "times," in raw, "times" in raw)
print("'It' and 'it' would also differ:", "It" in raw, "it" in raw)
```

Your `words` function must fix both problems: case and punctuation. Then build upward,
one milestone at a time, testing each function before starting the next.

**Useful tools from this module and before:** `str.lower`, `str.split`, `ch.isalpha()`,
`"".join(...)`, `dict.get`, `sorted(..., key=...)`, slicing, `set`, `enumerate`, `zip`,
comprehensions, and `max`.

**Readings.** Allen B. Downey's *Think Python* (3rd edition), chapters 9 to 12, build a
similar analyser step by step, and chapter 2 of Luciano Ramalho's *Fluent Python*
(2nd edition) shows the idioms an experienced Pythonista would use. Try the project
yourself first, then compare.

## Milestones

### Milestone 1: clean words

Write `words(text)`. Lower-case the text, split it on whitespace, then clean each piece:
keep letters, and keep an apostrophe or hyphen only if it has a letter on both sides.
Throw away pieces that end up empty (such as the lone `-` in the Dickens text).

:::hint
Clean one token at a time with a helper. Strip unwanted characters from the *ends* first
(punctuation is almost always at the ends: `"times,"`, `"(hope"`), then check the middle.
A simple approach: build the cleaned word character by character with a loop over
`enumerate(token)`, keeping `ch` if `ch.isalpha()`, or if `ch` is `'` or `-` and both
`token[i-1]` and `token[i+1]` exist and are letters. Watch out for index `-1` at the
start: in Python it means the *last* character, not "nothing", so test `i > 0` yourself.
:::

### Milestone 2: count and rank

Write `word_counts` with the counting pattern, then `top_words`. Remove stop words with a
set, then sort the `(word, count)` items with a key that puts high counts first and
breaks ties alphabetically, then slice off `n`.

:::hint
The key `lambda wc: (-wc[1], wc[0])` sorts by count descending, then word ascending. A
small starter list of English stop words: `the, of, and, a, to, in, it, was, is, that, for,
on, we, he, she, they, i, you, so, as, with, had, all, its, or`. Keep it in a
`frozenset` so no one can change it by accident. Test the tie rule on a tiny input where
you know the answer, like `["b", "a", "b", "a", "c"]`.
:::

### Milestone 3: longest words

Write `longest_words(ws, n)`. Distinct words only, so "superlative" appears once even if
it occurs ten times.

:::hint
`set(ws)` removes repeats; `sorted(..., key=lambda w: (-len(w), w))` orders longest first
with alphabetical ties; a slice takes `n`. Returning the lengths too, as tuples, makes the
report easier to print: `[(w, len(w)) for w in ...]`.
:::

### Milestone 4: letter histogram

Write `letter_histogram(text)`. Every letter `a` to `z` must be a key, even if its count
is 0, and the keys must be in alphabetical order.

:::hint
Start with a dict comprehension that creates all 26 keys with value 0. The string
`"abcdefghijklmnopqrstuvwxyz"` is a fine source of keys (the standard library also has it
as `string.ascii_lowercase`). Then loop over `text.lower()` and increase the count only
for characters that are keys: `if ch in hist:`. Accented letters such as `é` are not
counted; mention that in your report or handle it as a stretch goal.
:::

### Milestone 5: the bar chart and the report

Write `report(text, n=10)`. Print the totals and lexical diversity, the top `n` words with
ranks, the five longest words, and a horizontal bar chart of the histogram whose longest
bar is 40 characters.

:::hint
Scale each bar: `bar = "#" * round(40 * count / biggest)`, where `biggest` is the largest
count (guard against an empty text, where it is 0). Use `enumerate(..., start=1)` for
ranks. f-strings such as `f"{word:<12}{count:>4}"` line up columns; you'll study them
properly in the next module, but they work now.
:::

### Milestone 6: prove it doesn't mutate

Add tests that call every function and then check that the inputs are unchanged (compare
with a copy you took before the call). Run `report` twice on the same text and check the
outputs are identical.

:::hint
`before = list(ws)` then call the function, then `assert ws == before`. To capture what
`report` prints without reading it by eye, you can temporarily make it build a list of
lines and print them at the end, and test a `report_lines(text)` function that returns the
list. Splitting "compute" from "print" like this is a design habit worth keeping.
:::

## How to test

Write small tests with `assert` for each function on inputs small enough that you know
the answer by hand, exactly as in the module's exercises. For example:

```python
assert words("It's a well-known fact - 42 cats!") == ["it's", "a", "well-known", "fact", "cats"]
assert words("") == []
assert word_counts(["b", "a", "b"]) == {"b": 2, "a": 1}
assert top_words({"b": 2, "a": 2, "c": 1}, 2) == [("a", 2), ("b", 2)]
assert top_words({"the": 9, "cat": 1}, 1, frozenset({"the"})) == [("cat", 1)]
assert longest_words(["ox", "zebra", "ant", "zebra", "camel"], 2) == [("camel", 5), ("zebra", 5)]
h = letter_histogram("Abba!")
assert len(h) == 26 and list(h)[:3] == ["a", "b", "c"]
assert h["a"] == 2 and h["b"] == 2 and h["z"] == 0
```

Then test edge cases on purpose: an empty text, a text with only punctuation, a text
with one word repeated, `n` larger than the number of distinct words, and text in capital
letters. A good analyser never crashes; at worst it reports zeros.

Finally, run it on something long. Paste a few paragraphs of a public-domain novel (the
works of Dickens, Austen and Shelley are out of copyright) and see whether the results
match your intuition about the author.

## Stretch goals

* **Compare two texts.** Write `compare(text_a, text_b)` that reports the words common to
  both top-50 lists, and the words that are frequent in one but absent from the other
  (set algebra).
* **Bigrams.** Count pairs of neighbouring words with `zip(ws, ws[1:])` and tuples as dict
  keys. What are the most common two-word phrases?
* **Guess the language.** Store the typical letter frequencies of English and one other
  language as dicts of percentages, and decide which a text is closer to by summing the
  absolute differences.
* **Read from a file.** After the next module (*Strings, files and errors*), add a function
  that loads the text from a file, with a clear message if the file doesn't exist.
* **Zipf's law.** In most texts the $k$-th most common word appears roughly $1/k$ times as
  often as the most common one. Print `rank * count` for the top 20 words; is it roughly
  constant? (With matplotlib you can plot count against rank on log-log axes.)

:::challenge Build your own
Use the same toolkit on a problem you care about. Three ideas, each with a lead:

1. **A league table.** Read match results like `("Al-Ittihad", 2, "Al-Nassr", 1)` and
   print a sorted table of played, won, drawn, lost, goal difference and points.
   *Lead:* keep a dict from team name to a dict of statistics, update both teams for each
   match, then sort the teams with a key of `(-points, -goal_difference, name)`.
2. **A recipe shopping-list merger.** Each recipe is a dict of ingredient to
   `(quantity, unit)`. Given a week of meals and the number of servings for each, produce
   one combined shopping list, scaling quantities and adding up equal ingredients.
   *Lead:* start with two recipes that share "onion" in the same unit, and make the merge
   correct for that case. Decide what to do when units differ (grams and kilograms) before
   you write more code; tuples of `(ingredient, unit)` as keys are one clean answer.
3. **A who-knows-whom explorer.** Store a friendship network as a dict of sets and answer:
   mutual friends of two people, friend suggestions, the most connected person, and
   whether two people are connected through any chain of friends.
   *Lead:* the first three are one-liners with set operations. For the chain question,
   keep a set of people reached so far and a list of people to visit next, and keep
   adding unvisited friends until the list is empty: you'll have invented
   **breadth-first search**, which you'll meet properly in the algorithms track.
:::
