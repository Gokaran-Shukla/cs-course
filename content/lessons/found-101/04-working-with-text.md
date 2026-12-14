---
title: "Working with text"
minutes: 50
objectives:
  - "Write strings containing quotes, new lines and tabs"
  - "Join, repeat and measure strings with `+`, `*` and `len`"
  - "Pick out characters and pieces of a string with indexing and slicing"
  - "Transform text with string methods such as `strip`, `lower`, `replace` and `find`"
  - "Build messages with f-strings"
---

Someone signs up to a website and types their email as `  Ada.Lovelace@Example.COM `,
with stray spaces and random capitals. Next week they log in as
`ada.lovelace@example.com`. Are these the same person? To a computer, not unless a
program cleans the text first. Names, messages, search terms, passwords, web addresses,
DNA sequences: an enormous share of real programming is working with text. In this lesson
you'll learn to take text apart, clean it up, and put it back together however you like.

## Strings, quotes and special characters

You met **strings** in lesson 1: text between quotes. Python accepts single or double
quotes, and they mean exactly the same thing:

```python run
print("Hello")
print('Hello')
```

Having both is handy when the text itself contains a quote. Use the *other* kind on the
outside:

```python run
print("It's raining")
print('She said "hi" to me')
```

What if you need both kinds, or characters you can't easily type, like a line break? Use
an **escape sequence**: a backslash `\` followed by a character, which together stand for
one special character.

| Escape | Means |
|---|---|
| `\n` | new line |
| `\t` | tab (jump to the next column, handy for lining up text) |
| `\'` | a single quote |
| `\"` | a double quote |
| `\\` | a backslash itself |

```python run
print("Line one\nLine two")
print("Name:\tAda")
print("Score:\t95")
print('It\'s "fine"')
print("A folder path: C:\\Users\\Ada")
```

For text that spans several lines, Python offers **triple-quoted strings**, written with
three quotes at each end. Line breaks inside them are kept exactly:

```python run
poem = """Roses are red,
Violets are blue,
Python is fun,
And so are you."""
print(poem)
```

Finally, a string can be **empty**: `""` is a string with no characters at all. It's the
text equivalent of the number zero, and it's surprisingly useful as a starting point.

## Joining, repeating and measuring

You saw in lesson 2 that `+` **concatenates** (joins) strings. There's also `*`, which
repeats a string a whole number of times, and the built-in function `len`, which gives
the **length** of a string: how many characters it contains.

```python run
first = "Ada"
last = "Lovelace"
full = first + " " + last
print(full)
print(len(full))        # spaces count as characters
print("ha" * 3)
print("-" * 20)
print(len(""))          # the empty string has length 0
```

Remember the banner from lesson 1, where you counted dashes by hand? Now Python can count
for you:

```python run
message = "Hello, Ada!"
border = "+" + "-" * (len(message) + 4) + "+"
print(border)
print("|  " + message + "  |")
print(border)
```

The middle line is `"|  "` (3 characters) plus the message plus `"  |"` (3 more), so it's
`len(message) + 6` wide. The border has a `+` at each end, so it needs
`len(message) + 4` dashes. Change the message to anything you like: the box always fits.

## Indexing: one character at a time

A string is a **sequence**: an ordered row of characters. Picture a row of numbered
lockers, each holding one character. Each position has a number called its **index**,
and, importantly, **the first index is 0, not 1**.

```text
  string:    P    y    t    h    o    n
  index:     0    1    2    3    4    5
  negative: -6   -5   -4   -3   -2   -1
```

To get one character, write the index in square brackets after the string. This is
called **indexing**:

```python run
word = "Python"
print(word[0])     # first character
print(word[1])
print(word[5])     # last character: index is length - 1
print(word[-1])    # also the last character
print(word[-2])    # second from the end
```

Why start at 0? Think of the index as "how many steps from the start". The first
character is zero steps from the start. This convention is used by almost every
programming language, so it's worth getting comfortable with now.

**Negative indices** count from the end: `-1` is the last character, `-2` the one before.
They save you from writing `word[len(word) - 1]`.

If you ask for a locker that doesn't exist, Python stops with an error:

```python run expect-error
word = "Python"
print(word[6])
```

`IndexError: string index out of range`. A six-character string has indices 0 to 5, so
6 is one too far. Mistakes like this, being out by exactly one, are so common they have a
name: **off-by-one errors**.

## Slicing: taking a piece

Often you want several characters, not one: the first three letters, or everything after
the `@` in an email. A **slice** takes a piece of a string: `s[start:stop]` gives the
characters from index `start` **up to but not including** index `stop`.

```python run
word = "Python"
print(word[0:2])   # Py: indices 0 and 1
print(word[2:6])   # thon: indices 2, 3, 4, 5
print(word[1:4])   # yth
```

The "not including" rule makes sense if you imagine the indices sitting *between* the
characters, like the marks on a ruler. A slice cuts at two marks:

```text
     +---+---+---+---+---+---+
     | P | y | t | h | o | n |
     +---+---+---+---+---+---+
     0   1   2   3   4   5   6
         ^           ^
         word[1:4] = "yth"
```

A nice consequence: the length of `s[a:b]` is simply `b - a`. And `word[0:2] +
word[2:6]` gives back the whole word with no overlap and no gap.

You can leave out either end. A missing start means "from the beginning"; a missing stop
means "to the end":

```python run
word = "Python"
print(word[:3])    # first three characters
print(word[3:])    # everything from index 3 on
print(word[-3:])   # last three characters
print(word[:])     # a copy of the whole thing
```

A slice can take a third number, the **step**: `s[start:stop:step]` takes every
`step`-th character. A step of `-1` walks backwards, which gives a neat way to reverse a
string:

```python run
word = "Python"
print(word[::2])    # every second character: Pto
print(word[::-1])   # reversed: nohtyP
```

Unlike indexing, slicing never raises an error for positions past the end; it just stops
at the end. `"Python"[3:100]` is `"hon"`.

## Strings can't be changed

Try to change one letter of a string:

```python run expect-error
word = "Python"
word[0] = "J"
```

`TypeError: 'str' object does not support item assignment`. Strings are **immutable**:
once made, a string can never be changed. Instead, you build a *new* string and point
the name at it:

```python run
word = "Python"
word = "J" + word[1:]
print(word)
```

This feels restrictive at first, but it's a safety feature. If two variables refer to the
same string, you never have to worry that changing one secretly changes the other,
because nothing can change it.

## String methods

Strings come with dozens of built-in tools called **methods**. A method is a function
that belongs to a value. You call it by writing the value, a dot, the method's name and
parentheses: `text.upper()`. Read the dot as "'s": "text's upper".

```python run
text = "  Hello, World!  "
print(text.upper())
print(text.lower())
print(text.strip())                    # remove spaces at both ends
print(text.replace("World", "Python"))
print(text.count("l"))                 # how many times "l" appears
print(text.find("World"))              # index where "World" starts
print(text.find("xyz"))                # -1 means "not found"
```

Here are the most useful ones. All of them **return a new string** (or a number), and
none of them changes the original, because strings are immutable.

| Method | Returns | Example | Result |
|---|---|---|---|
| `s.upper()` | all capitals | `"Hi".upper()` | `"HI"` |
| `s.lower()` | all lower case | `"Hi".lower()` | `"hi"` |
| `s.title()` | each word capitalised | `"ada lovelace".title()` | `"Ada Lovelace"` |
| `s.capitalize()` | first letter capital, rest lower | `"hELLO".capitalize()` | `"Hello"` |
| `s.strip()` | spaces (and tabs, new lines) removed from both ends | `"  hi ".strip()` | `"hi"` |
| `s.replace(old, new)` | every `old` replaced by `new` | `"a-b-c".replace("-", "+")` | `"a+b+c"` |
| `s.count(sub)` | how many times `sub` appears | `"banana".count("a")` | `3` |
| `s.find(sub)` | index of the first `sub`, or `-1` | `"banana".find("n")` | `2` |
| `s.startswith(sub)` | `True` or `False` | `"banana".startswith("ba")` | `True` |
| `s.endswith(sub)` | `True` or `False` | `"photo.jpg".endswith(".png")` | `False` |

The words in brackets, like `old` and `new`, are the method's arguments, just as with
`print`. Python also has an operator, `in`, that asks whether one string appears inside
another and answers `True` or `False`:

```python run
print("cat" in "concatenate")
print("dog" in "concatenate")
```

Because each method returns a string, you can **chain** methods, applying one after
another from left to right:

```python run
raw = "   hELLo WoRLD   "
print(raw.strip().lower().replace("world", "there"))
```

Python works through it step by step: `raw.strip()` is `"hELLo WoRLD"`, `.lower()` of
that is `"hello world"`, and `.replace(...)` of that is `"hello there"`.

:::warning Methods don't change the string
This is the most common string mistake of all:

```python run
name = "ada"
name.upper()        # makes "ADA"... and throws it away
print(name)         # still "ada"
name = name.upper() # keep the result by assigning it
print(name)
```

`name.upper()` *returns* a new string; it can't change `name`, because strings are
immutable. If you want to keep the result, assign it.
:::

:::example Cleaning up an email address
**Problem.** A user typed their email as `"  Ada.Lovelace@Example.COM "`. Produce a clean,
lower-case version with no surrounding spaces, then split it into the username (before
the `@`) and the domain (after it).

**Plan.** `strip` removes the spaces and `lower` fixes the capitals. Then `find("@")`
tells us where the `@` is, and slices take the parts before and after it.

**Solution.**

1. `raw.strip().lower()` gives `"ada.lovelace@example.com"`.
2. `email.find("@")` gives the index of the `@`. Counting from 0, it's 12.
3. The username is everything *before* the `@`: `email[:at]`, which stops just before
   index 12.
4. The domain is everything *after* it: `email[at + 1:]`. We add 1 to skip the `@` itself.

```python run
raw = "  Ada.Lovelace@Example.COM "
email = raw.strip().lower()
at = email.find("@")
username = email[:at]
domain = email[at + 1:]

print("Clean:", email)
print("@ is at index", at)
print("Username:", username)
print("Domain:", domain)
```

**Check.** `ada.lovelace` has 12 characters (indices 0 to 11), so the `@` is at 12. The
username slice `[:12]` takes indices 0 to 11, and the domain slice `[13:]` starts just
after the `@`. Joining `username + "@" + domain` gives back the clean email exactly.

Real websites do this kind of **normalisation** before comparing emails, so that
`Ada@Example.com` and `ada@example.com` count as one account.
:::

## f-strings: building text from values

So far you've combined text and values in two ways: `print`'s commas (which add a space
between items) and `+` with `str()` (which is fiddly). Python has a third way that's
neater than both, called an **f-string** (short for *formatted string*). Put the letter
`f` just before the opening quote, and inside the string write any expression in curly
braces `{ }`. Python replaces each `{...}` with the expression's value:

```python run
name = "Ada"
age = 36
print(f"{name} is {age} years old.")
print(f"Next year {name} will be {age + 1}.")
print(f"{name.upper()} has {len(name)} letters.")
```

Compare the three ways of making the same line:

```python run
item = "pens"
count = 3
print("I bought", count, item + ".")
print("I bought " + str(count) + " " + item + ".")
print(f"I bought {count} {item}.")
```

The f-string reads almost exactly like the output, it handles numbers without `str()`,
and you control every space yourself. Most Python programmers use f-strings for nearly all
their messages. In lesson 5 you'll see how they can also round numbers and line up
columns.

:::example Initials and a formal name
**Problem.** Given `full_name = "alan turing"`, produce the initials `"A.T."` and the
formal version `"Turing, Alan"`.

**Plan.** Find the space that separates the two names. The first name is the slice
before it, the last name the slice after it. Each initial is the first character of a
name, in capitals. For the formal version, capitalise each name and put them together
with an f-string.

**Solution.**

1. `space = full_name.find(" ")` gives 4.
2. `first = full_name[:space]` is `"alan"`; `last = full_name[space + 1:]` is `"turing"`.
3. Initials: `first[0].upper()` is `"A"` and `last[0].upper()` is `"T"`; join them with dots.
4. Formal name: `last.title()` and `first.title()` with `", "` between.

```python run
full_name = "alan turing"

space = full_name.find(" ")
first = full_name[:space]
last = full_name[space + 1:]

initials = f"{first[0].upper()}.{last[0].upper()}."
formal = f"{last.title()}, {first.title()}"

print(initials)
print(formal)
```

**Check.** The output is `A.T.` and `Turing, Alan`. Try another name, such as
`"grace hopper"`; it works because nothing depends on the exact lengths. (A name with
three parts, like `"ada king lovelace"`, would put `"king lovelace"` in `last`. Handling
any number of parts needs loops and lists, which come in later modules.)
:::

:::warning Common mistakes with strings
1. **Counting from 1.** The first character is `s[0]`, and the last is `s[-1]` or
   `s[len(s) - 1]`, never `s[len(s)]`, which gives `IndexError`.
2. **Off-by-one slices.** `s[2:5]` has 3 characters (indices 2, 3, 4), not 4. The stop
   index is never included.
3. **Expecting methods to change a string.** `s.strip()` on its own line does nothing
   useful. Write `s = s.strip()`.
4. **Forgetting the brackets on a method.** `print(s.upper)` prints something like
   `<built-in method upper of str object at 0x...>`, which is the method itself, not its
   result. Add `()` to *call* it.
5. **Forgetting the `f`.** `print("{name} is here")` prints the braces literally. It needs
   to be `f"{name} is here"`.
6. **Joining text and numbers with `+`.** `"Age: " + 36` is a `TypeError`. Use an
   f-string, or `str(36)`.
7. **Case.** `"Ada" == "ada"` is `False`, and `"a" in "ABC"` is `False`. Use `lower()` on
   both sides to compare text regardless of case.
:::

:::quiz Quick check
- q: "Given `s = \"computer\"`, what is `s[1:4]`?"
  options: ["`\"com\"`", "`\"omp\"`", "`\"ompu\"`", "`\"comp\"`"]
  answer: B
  solution: |
    1. Number the characters from 0: c=0, o=1, m=2, p=3, u=4, ...
    2. `s[1:4]` takes indices 1, 2 and 3, stopping *before* 4.
    3. Those are o, m, p, so the slice is **"omp"**.
    4. A starts at 0 instead of 1; C wrongly includes index 4; D is `s[0:4]`.
- q: "What does this program print?"
  code: |
    word = "hello"
    word.upper()
    print(word + "!")
  options: ["`HELLO!`", "`hello!`", "`Hello!`", "An error"]
  answer: B
  solution: |
    1. Line 1: `word` refers to `"hello"`.
    2. Line 2: `word.upper()` creates the new string `"HELLO"`, but nothing stores it, so it is thrown away. Strings are immutable, so `word` is unchanged.
    3. Line 3: `"hello" + "!"` is `"hello!"`, so the output is **hello!**.
    4. A would need `word = word.upper()`; C would need `title()` or `capitalize()`.
- q: "Which expressions give the last character of `s = \"banana\"`? Select all that apply."
  type: multi
  options: ["`s[-1]`", "`s[6]`", "`s[len(s) - 1]`", "`s[5]`", "`s[len(s)]`"]
  answer: [A, C, D]
  solution: |
    1. `"banana"` has 6 characters, at indices 0 to 5.
    2. A: `-1` counts from the end, so it's the last character. Correct.
    3. B: index 6 doesn't exist: `IndexError`.
    4. C: `len(s) - 1` is 5, the last index. Correct.
    5. D: index 5 is the last character. Correct.
    6. E: `len(s)` is 6, which is out of range, the classic off-by-one error.
    7. So the answer is **A, C and D**.
- q: "What is printed by `print(f\"{3 * 4} items\")`?"
  options: ["`{3 * 4} items`", "`12 items`", "`3 * 4 items`", "`f12 items`"]
  answer: B
  solution: |
    1. The `f` before the quote makes this an f-string.
    2. Python evaluates the expression inside the braces, `3 * 4`, which is 12, and puts its value in the text.
    3. The output is **12 items**. A is what you'd get without the `f`; the `f` itself is never printed (D).
- q: "Which of these are `True`? Select all that apply."
  type: multi
  options: ["`\"lo\" in \"hello\"`", "`\"Hello\".lower() == \"hello\"`", "`len(\"a b\") == 2`", "`\"banana\".find(\"z\") == -1`"]
  answer: [A, B, D]
  solution: |
    1. A: the characters `lo` appear in `hello` (at indices 3 and 4). True.
    2. B: `"Hello".lower()` is `"hello"`, which equals `"hello"`. True.
    3. C: `"a b"` has three characters: `a`, a space and `b`. Spaces count, so its length is 3, not 2. False.
    4. D: `find` returns `-1` when the text isn't found, and there's no `z` in `banana`. True.
    5. So the answer is **A, B and D**.
:::

## Going deeper: characters are numbers

:::aside How a computer stores text
A computer's memory can only hold numbers, so every character is stored as a number
called its **code point**, according to a worldwide standard called **Unicode**. The
function `ord` gives a character's code point, and `chr` turns a code point back into a
character:

```python run
print(ord("A"), ord("B"), ord("a"))
print(chr(65), chr(97))
print(ord("é"), ord("€"), ord("अ"))
```

Capital letters run from 65 (`A`) to 90 (`Z`) and lower-case letters from 97 to 122, which
is why `"Z" < "a"` is `True` in Python: text is compared by code point. Unicode covers
about 150,000 characters, from every modern writing system to mathematical symbols and
emoji, which is why Python can handle text in Arabic, Hindi or Chinese as easily as
English. The Foundations module on how computers work explains how these numbers become
bytes in memory.
:::

## Exercises

:::exercise [easy] Shout it
Given `word = "hello"`, create `shout`, which should be the word in capitals followed by
an exclamation mark: `"HELLO!"`.

```python starter
word = "hello"

```
```python tests
assert shout == "HELLO!", f"shout should be 'HELLO!', got {shout!r}"
assert word == "hello", "don't change word itself; build a new string in shout"
```

:::solution
```python
word = "hello"
shout = word.upper() + "!"
print(shout)
```
`word.upper()` returns a new string, `"HELLO"`, and `+` joins `"!"` onto it. The original
`word` is unchanged. An f-string works equally well: `shout = f"{word.upper()}!"`.
:::
:::

:::exercise [easy] First, last and length
Given `word = "Python"`, create `first` (its first character), `last` (its last
character) and `length` (how many characters it has). Use indexing and `len`, not typed
letters.

```python starter
word = "Python"

```
```python tests
assert first == "P", f"first should be 'P', got {first!r}"
assert last == "n", f"last should be 'n', got {last!r}"
assert length == 6, f"length should be 6, got {length!r}"
```

:::solution
```python
word = "Python"
first = word[0]
last = word[-1]
length = len(word)
print(first, last, length)
```
Indices start at 0, so the first character is `word[0]`. Negative indices count from the
end, so `word[-1]` is the last character, however long the word. `word[len(word) - 1]`
would also work, but `-1` is shorter and clearer.
:::
:::

:::exercise [easy] Underline a heading
Given `heading = "Chapter One"`, create `underline`: a string of `=` signs exactly as long
as the heading. Print both lines to see the effect.

```python starter
heading = "Chapter One"

```
```python tests
assert underline == "=" * 11, f"underline should be 11 '=' signs, got {underline!r} ({len(underline)} characters)"
```

:::solution
```python
heading = "Chapter One"
underline = "=" * len(heading)
print(heading)
print(underline)
```
`len(heading)` is 11 (the space counts), and `"=" * 11` repeats the `=` eleven times.
Because the length is calculated, the underline still fits if you change the heading.
:::
:::

:::exercise [medium] Hide a phone number
Apps often show only the last four digits of a phone number. Given
`phone = "0501234567"`, create `masked`: the same number with every digit except the last
four replaced by `*`, so `"******4567"`. Your code should work for a phone number of any
length (test it by changing `phone`).

```python starter
phone = "0501234567"

```
```python tests
assert masked == "******4567", f"masked should be '******4567', got {masked!r}"
assert len(masked) == len(phone), "masked should be the same length as phone"
```

:::hint
How many stars do you need? The length of the phone number minus 4. And the last four
characters are a slice with a negative start.
:::

:::solution
```python
phone = "0501234567"
masked = "*" * (len(phone) - 4) + phone[-4:]
print(masked)
```
`len(phone) - 4` is 6, so we make six stars. `phone[-4:]` is the slice from the
fourth-last character to the end, `"4567"`. The brackets around `len(phone) - 4` matter:
without them, `"*" * len(phone) - 4` would try to subtract 4 from a string, which is a
`TypeError`.
:::
:::

:::exercise [medium] Clean the sign-up form
A user typed `raw = "   Grace.Hopper@NAVY.mil  "`. Create `email` (no surrounding spaces,
all lower case), `username` (the part before the `@`) and `domain` (the part after the
`@`).

```python starter
raw = "   Grace.Hopper@NAVY.mil  "

```
```python tests
assert email == "grace.hopper@navy.mil", f"email should be 'grace.hopper@navy.mil', got {email!r}"
assert username == "grace.hopper", f"username should be 'grace.hopper', got {username!r}"
assert domain == "navy.mil", f"domain should be 'navy.mil', got {domain!r}. Did you skip the @?"
```

:::hint
Clean first with `strip()` and `lower()`, then use `find("@")` and two slices. Remember
the slice after the `@` must start one position later.
:::

:::solution
```python
raw = "   Grace.Hopper@NAVY.mil  "
email = raw.strip().lower()
at = email.find("@")
username = email[:at]
domain = email[at + 1:]
print(email, username, domain)
```
The order matters: clean the text *before* finding the `@`, or the index would be
counted in the messy version. `email[:at]` stops just before the `@`, and
`email[at + 1:]` starts just after it, so the `@` itself is in neither part.
:::
:::

:::exercise [medium] Palindromes
A **palindrome** reads the same forwards and backwards, like "level" or "Racecar"
(ignoring capitals). Given `word = "Racecar"`, create `cleaned` (the word in lower case),
`backwards` (`cleaned` reversed) and `is_palindrome` (`True` or `False`, computed with
`==`, which compares two values).

```python starter
word = "Racecar"

```
```python tests
assert cleaned == "racecar", f"cleaned should be 'racecar', got {cleaned!r}"
assert backwards == "racecar", f"backwards should be 'racecar', got {backwards!r}"
assert is_palindrome is True, "is_palindrome should be True for 'Racecar'"
```

:::hint
A slice with a step of `-1` reverses a string: `s[::-1]`. Then `cleaned == backwards`
gives `True` or `False`.
:::

:::solution
```python
word = "Racecar"
cleaned = word.lower()
backwards = cleaned[::-1]
is_palindrome = cleaned == backwards
print(is_palindrome)
```
Without `lower()`, `"Racecar"[::-1]` would be `"racecaR"`, which isn't equal to
`"Racecar"` because capital and small letters are different characters. Notice that
`is_palindrome = cleaned == backwards` has two different operators: `==` *compares* and
produces `True`, then `=` *assigns* that value to the name. Try `word = "Python"` and you'll
get `False`.
:::
:::

:::exercise [hard] A banner that always fits
Given `name = "Ada"`, create three strings, `top`, `middle` and `bottom`, that make a
banner like the one in lesson 1:

```text
+---------------+
|  Hello, Ada!  |
+---------------+
```

The border must be exactly the same width as the middle line, whatever the name. The
middle line is `"|  "`, then the message `Hello, <name>!`, then `"  |"`. The top and bottom lines are a `+`, some dashes, and a
`+`. Your code must work for any name.

```python starter
name = "Ada"

```
```python tests
assert middle == "|  Hello, Ada!  |", f"middle should be '|  Hello, Ada!  |', got {middle!r}"
assert top == bottom, "top and bottom should be identical"
assert len(top) == len(middle), f"top is {len(top)} characters but middle is {len(middle)}; they must match"
assert top == "+" + "-" * 15 + "+", f"top should be '+', 15 dashes, '+', got {top!r}"
```

:::hint
Build the message first with an f-string, then the middle line. The border's total width
must equal `len(middle)`, and two of those characters are the `+` signs.
:::

:::solution
```python
name = "Ada"
message = f"Hello, {name}!"
middle = f"|  {message}  |"
top = "+" + "-" * (len(middle) - 2) + "+"
bottom = top

print(top)
print(middle)
print(bottom)
```
Rather than working out the widths by hand, we let Python measure: whatever the middle
line's length is, the border uses two characters for the `+` signs and fills the rest with
dashes. For `"Ada"` the middle line is 17 characters, so 15 dashes. This is the same
banner you counted by hand in lesson 1, now correct for every name automatically.
:::
:::

:::exercise [hard] Tidy a messy name
A spreadsheet stores names as `"surname, first name"`, inconsistently typed, for example
`messy = "  lovelace,   ADA "`. Create `tidy`, the name as `"Ada Lovelace"`: first name
first, a single space between, each name capitalised, no extra spaces. Your code should
also work for `"  TURING ,alan"` (which should give `"Alan Turing"`).

```python starter
messy = "  lovelace,   ADA "

```
```python tests
assert tidy == "Ada Lovelace", f"tidy should be 'Ada Lovelace', got {tidy!r}"
```

:::hint
Find the comma. The part before it is the surname, the part after it the first name.
Each part may have spaces round it, so `strip()` each part separately, then use
`title()`.
:::

:::solution
```python
messy = "  lovelace,   ADA "

comma = messy.find(",")
surname = messy[:comma].strip().title()
first = messy[comma + 1:].strip().title()
tidy = f"{first} {surname}"

print(tidy)
```
Trace it for `"  lovelace,   ADA "`: the comma is at index 10. `messy[:10]` is
`"  lovelace"`, which strips to `"lovelace"` and title-cases to `"Lovelace"`.
`messy[11:]` is `"   ADA "`, which strips to `"ADA"` and becomes `"Ada"`. Finally the
f-string puts them in the right order with one space. For `"  TURING ,alan"`, the
surname part is `"  TURING "`, which strips to `"TURING"`, then `"Turing"`; it works
because we strip each piece *after* splitting, so spaces on either side of the comma don't
matter. Cleaning real-world data like this is a large part of many programming jobs.
:::
:::

:::summary
- Strings can use `'...'` or `"..."`; **escape sequences** like `\n`, `\t` and `\"` stand for special characters, and triple quotes allow multi-line text.
- `+` joins strings, `*` repeats them, and `len(s)` counts their characters (spaces included).
- **Indexing** `s[i]` picks one character, starting from **0**; negative indices count from the end, and `s[-1]` is the last character. Going past the end is an `IndexError`.
- **Slicing** `s[start:stop:step]` takes a piece; the stop index is *not* included; missing ends mean "from the start" or "to the end"; `s[::-1]` reverses.
- Strings are **immutable**: methods such as `upper`, `lower`, `title`, `strip`, `replace`, `find` and `count` return new values, so assign the result if you want to keep it.
- `in` tests whether one string appears inside another.
- **f-strings**, like `f"{name} is {age}"`, put the value of any expression into text and are the clearest way to build messages.
:::
