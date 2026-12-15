---
title: "String methods in depth"
minutes: 55
objectives:
  - "Split text into pieces and join pieces back together with `split`, `partition`, `splitlines` and `join`"
  - "Clean text with `strip` and its relatives, `removeprefix`, `replace` and `casefold`, and avoid their traps"
  - "Search text with `in`, `find`, `index`, `count`, `startswith` and `endswith`"
  - "Test what kind of characters a string holds, and know exactly what `isdigit` and friends accept"
  - "Pad, align and translate text with `ljust`, `rjust`, `center`, `zfill` and `translate`"
---

A sign-up form hands your program this line, typed by a real person in a hurry:

```text
  AL-AMRI, fatima ;  Fatima.AlAmri@Example.COM;+966 55 123 4567
```

You need a clean record: the first name `Fatima`, the surname `Al-Amri`, the email in
lower case and the phone number as digits only. Nothing here needs a loop over characters
or any clever algorithm. Python's strings already know how to split themselves, trim
themselves, search themselves and test themselves; you only need to know which method
does what, and where each one bites. By the end of this lesson you will clean that line
in six short statements.

## A tour of the toolbox

You met your first string methods in *Working with text*: `upper`, `lower`, `strip`,
`replace`, `find` and `count`. A **method** is a function that belongs to a value and is
called with a dot: `text.upper()`. Strings have 47 public methods, and nobody remembers
them all. What experienced programmers remember is the **families**, so that they know
what to look for:

| Family | Methods | Question it answers |
|---|---|---|
| Split and join | `split`, `rsplit`, `splitlines`, `partition`, `rpartition`, `join` | How do I cut text into pieces, or glue pieces together? |
| Clean | `strip`, `lstrip`, `rstrip`, `removeprefix`, `removesuffix`, `replace` | How do I remove the bits I don't want? |
| Change case | `lower`, `upper`, `casefold`, `title`, `capitalize`, `swapcase` | How do I compare or display text regardless of capitals? |
| Search | `find`, `rfind`, `index`, `rindex`, `count`, `startswith`, `endswith` | Where is something, and how often? |
| Test | `isdigit`, `isdecimal`, `isalpha`, `isalnum`, `isspace`, `isupper`, `islower` | What kind of characters does this hold? |
| Align | `ljust`, `rjust`, `center`, `zfill` | How do I pad text to a width? |
| Translate | `maketrans`, `translate` | How do I swap or delete many characters at once? |

One rule covers every one of them: **strings are immutable**, so no method changes the
string it is called on. Each method *returns* a new string (or a list, a number, or a
bool). If you want to keep the result, assign it.

You can always ask Python itself. `help(str.split)` prints the official description of a
method, and this lists every method name:

```python run
names = [m for m in dir(str) if not m.startswith("_")]
print(len(names), "methods:")
print(", ".join(names))
```

That last line already used one of the most important methods, `join`. Let's start there.

## Splitting and joining

**`split`** cuts a string into a list of pieces. Called with no argument, it splits on
any run of **whitespace** (spaces, tabs, new lines) and ignores whitespace at the ends.
Called with a **separator**, it cuts at exactly that separator, every time:

```python run
print("  the   cat sat\n".split())      # any whitespace, ends ignored
print("2026-12-15".split("-"))          # exactly at each "-"
print("a,b,,c".split(","))              # two commas in a row give an empty piece
print("a b".split(" "), " a b ".split(" "))   # an explicit " " keeps empty pieces
print("k=v=w".split("=", 1))            # maxsplit: cut at most once
print("path/to/file.txt".rsplit("/", 1))      # rsplit cuts from the right
```

Notice the difference between `split()` and `split(" ")`. With no argument Python is
forgiving about how much whitespace there is; with `" "` it is literal, so two spaces give
an empty string between them. For words in ordinary text, you almost always want `split()`.

**`splitlines`** splits text into lines. Unlike `split("\n")`, it understands every
line-ending convention (`"\n"` on Linux and macOS, `"\r\n"` on Windows) and does not
produce an empty last piece when the text ends with a new line:

```python run
text = "first\r\nsecond\nthird\n"
print(text.split("\n"))
print(text.splitlines())
```

**`partition(sep)`** splits at the *first* `sep` only, and always returns a tuple of
exactly three parts: before, the separator itself, and after. If `sep` is missing, the
second and third parts are empty. Because the shape never changes, you can unpack it
safely (tuples and unpacking were in *Tuples and unpacking*). **`rpartition`** does the
same at the *last* occurrence, which is exactly what you want for file extensions:

```python run
key, sep, value = "colour = dark blue".partition("=")
print(repr(key.strip()), repr(sep), repr(value.strip()))

print("no equals sign here".partition("="))
print("archive.tar.gz".rpartition("."))      # the extension is after the LAST dot
```

`repr(...)` shows a value the way you would type it in code, with quotes, so you can see
exactly where spaces begin and end. It's a useful habit whenever you debug text.

**`join`** is the reverse of `split`. Read `sep.join(pieces)` as "glue these pieces
together, putting `sep` between each pair". The method belongs to the *separator*, which
looks odd at first, but it means any separator works, from `""` to `", "` to `"\n"`:

```python run
words = ["string", "methods", "are", "handy"]
print(" ".join(words))
print("-".join(words))
print("".join(words))
print("\n".join(words))
print(", ".join(str(n) for n in [1, 2, 3]))   # join only accepts strings
```

The last line matters: `join` refuses numbers. `", ".join([1, 2, 3])` raises
`TypeError: sequence item 0: expected str instance, int found`, so convert first.

:::note Why `join` instead of `+=` in a loop?
You *can* build a long string with `result += piece` inside a loop. But because strings
are immutable, each `+=` may copy everything built so far into a brand-new string, so
the work can grow with the square of the length. `join` measures all the pieces first and
copies each character once. For a handful of pieces it makes no difference; for a
million lines it is the difference between instant and painfully slow. Collect the
pieces in a list, then `join` once at the end.
:::

:::example Reading a settings line
**Problem.** A program stores its settings on one line:
`"width=80; theme = dark ;font=Fira Code;  "`. Turn it into a dictionary
`{"width": "80", "theme": "dark", "font": "Fira Code"}`.

**Plan.** Split on `";"` to get one piece per setting. Skip pieces that are empty after
stripping (the trailing `"  "`). Partition each piece at the first `"="`, and strip the
key and the value. A setting's value might itself contain `=`, which is why `partition`
(first `=` only) is better than `split("=")`.

**Solution.**

1. `line.split(";")` gives `["width=80", " theme = dark ", "font=Fira Code", "  "]`.
2. For each piece, `piece.strip()`; if that's empty, skip it.
3. `key, _, value = piece.partition("=")`. The underscore is a conventional name for a
   value we don't need.
4. Store `settings[key.strip()] = value.strip()`.

```python run
line = "width=80; theme = dark ;font=Fira Code;  "
settings = {}
for piece in line.split(";"):
    piece = piece.strip()
    if not piece:
        continue
    key, _, value = piece.partition("=")
    settings[key.strip()] = value.strip()
print(settings)
```

**Check.** Three settings come out, with no stray spaces: `'Fira Code'` keeps its inner
space because `strip` only touches the ends. The empty last piece was skipped rather than
producing a bogus `""` key.
:::

## Cleaning: strip, removeprefix and replace

`strip()` with no argument removes whitespace from both ends. `lstrip()` cleans only the
left end and `rstrip()` only the right. All three can take an argument, and this is where
the most famous string trap lives. The argument is a **set of characters** to remove, not
a word:

```python run
print("xxhixx".strip("x"))
print("--==title==--".strip("-="))       # any mix of - and = at the ends
print("report.txt".rstrip(".txt"))       # surprise!
print("report.txt".removesuffix(".txt")) # what was actually meant
print("Mr. Smith".removeprefix("Mr. "))
print("Smith".removeprefix("Mr. "))      # not there: returned unchanged
```

`"report.txt".rstrip(".txt")` removes characters from the right end as long as each one is
`.`, `t` or `x`, in any order. It eats `t`, `x`, `t`, `.` and then the `t` of `report`, and
stops at `r`, giving `"repor"`. **`removeprefix`** and **`removesuffix`** remove one exact
piece of text, once, and only if it is really there. Use them whenever you mean "this
word", and save `strip(chars)` for "any of these characters".

**`replace(old, new)`** replaces every occurrence. An optional third argument limits how
many, counting from the left:

```python run
print("1,234,567".replace(",", ""))
print("a-b-c-d".replace("-", "+", 2))
print("banana".replace("an", "AN"))
```

### Comparing text regardless of case

To compare text without caring about capitals, compare lower-cased versions. Python also
has **`casefold`**, a stronger version of `lower` made for exactly this job. It knows rules
that `lower` doesn't, such as the German `ß` matching `ss`:

```python run
a, b = "STRASSE", "straße"
print(a.lower() == b.lower())        # False: 'strasse' vs 'straße'
print(a.casefold() == b.casefold())  # True: both become 'strasse'
```

Use `lower` when you want to *display* lower-case text, and `casefold` when you want to
*compare* text.

`title()` capitalises the first letter after every non-letter, which goes wrong with
apostrophes: `"they're here".title()` gives `"They'Re Here"`. For names and headings,
splitting into words and calling `capitalize()` on each word is usually safer.

## Searching

You know `in` and `find` already. Here is the whole family, and the one real difference
between its members:

| Expression | Result for `s = "banana"` | When the text is missing |
|---|---|---|
| `"nan" in s` | `True` | `False` |
| `s.find("an")` | `1` (first position) | `-1` |
| `s.rfind("an")` | `3` (last position) | `-1` |
| `s.index("an")` | `1` | raises `ValueError` |
| `s.count("an")` | `2` (non-overlapping) | `0` |
| `s.startswith("ba")` | `True` | `False` |
| `s.endswith(("na", "ne"))` | `True` (any of a tuple) | `False` |

`find` and `index` do the same search. The difference is what happens on failure: `find`
returns `-1` quietly, while `index` raises an error. That sounds like a point for `find`,
but `-1` is a valid index in Python (the last character), so a forgotten check turns into
a silent bug:

```python run
email = "no-at-sign.example.com"
at = email.find("@")
print("user part:", email[:at])   # at is -1, so this quietly drops the last character
```

With `index`, the same mistake stops the program with a clear `ValueError` at the right
line. In lesson 5 you'll learn to catch such errors. A good rule: use `in` when you only
need yes or no, `find` when "missing" is normal and you check for `-1`, and `index` when
the text *must* be there.

`count` counts **non-overlapping** occurrences, scanning from left to right:
`"aaaa".count("aa")` is `2`, not `3`. And `startswith` and `endswith` accept a tuple of
options, which beats a chain of `or`:

```python run
for name in ["photo.JPG", "notes.txt", "scan.png", "clip.mp4"]:
    if name.lower().endswith((".jpg", ".jpeg", ".png", ".gif")):
        print(name, "is a picture")
```

## Testing what characters a string holds

The `is...` methods return `True` only if the string is **non-empty** and **every**
character passes the test. They are how programs check input before trusting it:

```python run
tests = ["42", "-42", "4.2", "", "abc", "abc123", "  ", "ABC", "²", "٣"]
print(f"{'text':>8} {'isdigit':>8} {'isdecimal':>9} {'isalpha':>8} {'isalnum':>8} {'isspace':>8}")
for t in tests:
    print(f"{t!r:>8} {t.isdigit()!s:>8} {t.isdecimal()!s:>9} {t.isalpha()!s:>8} {t.isalnum()!s:>8} {t.isspace()!s:>8}")
```

(The `!r` and `!s` inside the f-string choose how each value is shown; lesson 2 explains
them.) Read the table carefully, because three results surprise almost everybody:

1. `"-42".isdigit()` and `"4.2".isdigit()` are both `False`. A minus sign and a decimal
   point are not digits. `isdigit` answers "is every character a digit?", not "is this a
   number?". The reliable way to ask "is this a number?" is to *try* `int(text)` or
   `float(text)`, which lesson 5 shows you how to do safely.
2. The empty string is `False` for every test, even though it contains no "bad"
   characters. That is deliberate and convenient: an empty answer is never a valid number.
3. Python strings are **Unicode**, so "digit" means a digit in *any* writing system. The
   Arabic-Indic digit `"٣"` (three) passes `isdigit` and `isdecimal`, and `int("٣")` really
   is `3`. The superscript `"²"` passes `isdigit` but not `isdecimal`, and `int("²")` fails.
   If you will convert with `int`, test with **`isdecimal`**, which accepts exactly the
   characters `int` understands.

The case tests `isupper()` and `islower()` look only at letters: `"ABC-1".isupper()` is
`True`, because `-` and `1` have no case.

## Aligning and translating

`ljust`, `rjust` and `center` pad a string with spaces (or any single character you
choose) to a given width. `zfill` pads a number-like string with zeros, and is clever
enough to keep a sign at the front. None of them ever cuts a string that is already too
long:

```python run
print("[" + "left".ljust(10) + "]")
print("[" + "right".rjust(10) + "]")
print("[" + "mid".center(11, "*") + "]")
print("42".zfill(5), "-42".zfill(5))
print("[" + "far too long".ljust(4) + "]")   # never truncated
```

In lesson 2 you'll do all of this, and more, inside f-strings. These methods remain
useful when you already have a string and a width stored in variables.

Finally, **`translate`** changes or deletes many single characters in one pass. You first
build a **translation table** with `str.maketrans`: two strings of equal length say
"replace each character of the first with the matching character of the second", and an
optional third string lists characters to delete:

```python run
table = str.maketrans("aeiou", "AEIOU", "!?")
print("hello, is anybody there?!".translate(table))

remove_punct = str.maketrans("", "", ",.;:!?\"'()")
print('"Wait," she said. "Really?!"'.translate(remove_punct))
```

:::example Cleaning the sign-up line
**Problem.** Turn `"  AL-AMRI, fatima ;  Fatima.AlAmri@Example.COM;+966 55 123 4567"`
into a dictionary with `first`, `last`, `email` and `phone`, where names are capitalised
properly (keeping the hyphen in `Al-Amri`), the email is lower-case, and the phone is
`+` followed by digits only.

**Plan.**

1. Split the line on `";"` into three fields and strip each.
2. The name field is `"SURNAME, first"`: `partition(",")` separates the two.
3. Capitalise each part of a hyphenated surname separately: split on `"-"`, `capitalize`
   each piece, join with `"-"`.
4. The email only needs `strip().lower()`.
5. For the phone, keep the characters that pass `isdecimal()`, and put back a leading
   `+` if there was one.

**Solution.**

```python run
raw = "  AL-AMRI, fatima ;  Fatima.AlAmri@Example.COM;+966 55 123 4567"

name_field, email_field, phone_field = [f.strip() for f in raw.split(";")]
surname, _, first = name_field.partition(",")

def nice(name):
    """Capitalise each hyphen-separated part: 'AL-AMRI' -> 'Al-Amri'."""
    return "-".join(part.capitalize() for part in name.strip().split("-"))

digits = "".join(ch for ch in phone_field if ch.isdecimal())
record = {
    "first": nice(first),
    "last": nice(surname),
    "email": email_field.lower(),
    "phone": ("+" if phone_field.startswith("+") else "") + digits,
}
print(record)
```

**Check.** `nice("AL-AMRI")` splits into `["AL", "AMRI"]`, capitalises each to
`["Al", "Amri"]` and joins to `"Al-Amri"`. Plain `title()` would also have worked for this
name, but it turns `"they're"` into `"They'Re"`, so the explicit version is safer to reuse. The phone `"+966 55 123 4567"` becomes `"+966551234567"`: 12 digits after
the plus, the same 12 digits as the input. Unpacking the three fields would raise an error
if a line had more or fewer than two semicolons; that's a good thing, since such a line is
malformed, and lesson 5 shows how to report it nicely.
:::

## Common mistakes

:::warning Traps with string methods
1. **Forgetting to keep the result.** `name.strip()` on its own line does nothing useful.
   Write `name = name.strip()`.
2. **Treating `strip`'s argument as a word.** `strip("abc")` removes any of the characters
   `a`, `b`, `c` from the ends. To remove a word, use `removeprefix` or `removesuffix`.
3. **`split(" ")` when you meant `split()`.** The explicit space gives empty strings for
   double spaces and leading spaces.
4. **Using `find` without checking for `-1`.** `s[:s.find("@")]` quietly drops the last
   character when there's no `@`. Use `in` first, or `index` so a failure is loud.
5. **`isdigit` as a number test.** It rejects `"-5"` and `"2.5"` and accepts `"²"`. Use
   `isdecimal` before `int`, or try the conversion (lesson 5).
6. **`join` with numbers.** `", ".join([1, 2])` is a `TypeError`; convert with
   `str(n)` first.
7. **Comparing with `lower()` and wondering about `ß`.** For case-insensitive comparison,
   `casefold()` is the correct tool.
:::

:::quiz Quick check
- q: "What does `\"a  b\".split(\" \")` return?"
  options: ["`['a', 'b']`", "`['a', '', 'b']`", "`['a', ' ', 'b']`", "`['a  b']`"]
  answer: B
  solution: |
    1. With an explicit separator `" "`, `split` cuts at *every* single space.
    2. The text `a`, space, space, `b` has two cut points, so there are three pieces: `'a'`, the empty string between the two spaces, and `'b'`.
    3. So the answer is **B**. A is what `split()` with no argument gives; C would need the space to be kept, but separators are never kept; D would need no cut at all.
- q: "What is `\"report.txt\".rstrip(\".txt\")`?"
  options: ["`'report'`", "`'repor'`", "`'report.txt'`", "`'rep'`"]
  answer: B
  solution: |
    1. `rstrip(".txt")` removes characters from the right end while each is one of `.`, `t` or `x`.
    2. From the right: `t` (removed), `x` (removed), `t` (removed), `.` (removed), `t` (removed, it's the last letter of `report`), then `r` is not in the set, so it stops.
    3. The result is **`'repor'`** (B). A is what `removesuffix(".txt")` gives. C would mean nothing was removed; D would mean it also removed `o` and `r`, which are not in the set.
- q: "Which of these expressions are `True`? Select all that apply."
  type: multi
  options: ["`\"-7\".isdigit()`", "`\"007\".isdecimal()`", "`\"\".isalpha()`", "`\"ABC-1\".isupper()`", "`\"two words\".isalpha()`"]
  answer: [B, D]
  solution: |
    1. A: `-` is not a digit, so `False`.
    2. B: `0`, `0`, `7` are all decimal digits, and the string is non-empty: `True`.
    3. C: every `is...` test is `False` for the empty string.
    4. D: `isupper` only looks at cased characters; `A`, `B`, `C` are all upper case, and `-` and `1` have no case: `True`.
    5. E: the space is not a letter, so `False`.
    6. The true ones are **B and D**.
- q: "What does `\"-\".join(\"abc\")` return?"
  options: ["`'a-b-c'`", "`'-abc-'`", "`'abc'`", "A `TypeError`"]
  answer: A
  solution: |
    1. `join` accepts any iterable of strings. Iterating over the string `"abc"` gives `"a"`, `"b"`, `"c"`.
    2. It puts `"-"` *between* neighbouring pieces, never at the ends.
    3. So the result is **`'a-b-c'`** (A). There's no error, because the pieces are strings.
:::

## Exercises

:::exercise [easy] Initials
Write `initials(full_name)` that returns the initials of a name, in capitals, each
followed by a full stop. Extra spaces anywhere must not matter:
`initials("  ada   king lovelace ")` is `"A.K.L."`.

```python starter
def initials(full_name):
    # your code here
    pass
```

```python tests
assert initials("Ada Lovelace") == "A.L.", initials("Ada Lovelace")
assert initials("  ada   king lovelace ") == "A.K.L."
assert initials("alan") == "A."
assert initials("") == "", "no words, no initials"
```

:::solution
```python
def initials(full_name):
    return "".join(word[0].upper() + "." for word in full_name.split())
```
`split()` with no argument handles any amount of whitespace and ignores it at the ends,
so we get exactly the words. Each word contributes its first letter in capitals plus a
full stop, and `"".join` glues the pieces with nothing between them. For an empty name,
`split()` gives an empty list, and joining nothing gives `""`.
:::
:::

:::exercise [easy] File extensions
Write `extension(filename)` that returns the extension of a file name in lower case,
without the dot: `"Photo.JPG"` gives `"jpg"` and `"archive.tar.gz"` gives `"gz"`. If
there's no dot, return `""`. A name that *starts* with a dot and has no other dot, like
`".bashrc"`, is a hidden file with no extension, so also return `""`.

```python starter
def extension(filename):
    # your code here
    pass
```

```python tests
assert extension("Photo.JPG") == "jpg"
assert extension("archive.tar.gz") == "gz"
assert extension("README") == ""
assert extension(".bashrc") == "", "a leading dot is not an extension"
assert extension("notes.txt") == "txt"
```

:::hint
`rpartition(".")` splits at the last dot. Look at what the "before" part is in the two
tricky cases: no dot at all, and a name like `".bashrc"`.
:::

:::solution
```python
def extension(filename):
    before, dot, after = filename.rpartition(".")
    if not before:          # no dot at all, or only a leading dot
        return ""
    return after.lower()
```
`rpartition` splits at the *last* dot, which is what makes `"archive.tar.gz"` give `"gz"`.
When there is no dot, Python puts the whole name in the *last* part and leaves `before`
and `dot` empty. For `".bashrc"`, `before` is also empty, because the only dot is at
position 0. So one test, "is `before` empty?", handles both special cases.
:::
:::

:::exercise [medium] Parse a query string
Web addresses carry data after a `?` in the form `name=value&name=value`. Write
`parse_query(q)` that returns a dictionary of the pairs. Ignore empty pieces (from `&&`
or a trailing `&`). A piece with no `=` maps to the empty string. Only the first `=`
separates name and value, so `"eq=a=b"` maps `"eq"` to `"a=b"`.

```python starter
def parse_query(q):
    # your code here
    pass
```

```python tests
assert parse_query("page=2&sort=name") == {"page": "2", "sort": "name"}
assert parse_query("a=1&&b=2&") == {"a": "1", "b": "2"}
assert parse_query("debug&x=5") == {"debug": "", "x": "5"}
assert parse_query("eq=a=b") == {"eq": "a=b"}
assert parse_query("") == {}
```

:::hint
`split("&")`, skip empty pieces, then `partition("=")` each piece. What does `partition`
return for a piece with no `=`?
:::

:::solution
```python
def parse_query(q):
    result = {}
    for piece in q.split("&"):
        if not piece:
            continue
        name, _, value = piece.partition("=")
        result[name] = value
    return result
```
`partition` always gives three parts, so unpacking never fails. With no `=`, the value
part is `""`, which is exactly the rule we want. Because `partition` stops at the *first*
`=`, the rest of the piece, other `=` signs included, stays in the value.
:::
:::

:::exercise [medium] A username checker
Write `username_problems(name)` that returns a **list** of problems (empty if the name is
fine), checking these rules in this order and using these exact messages:

1. `"too short"` if it has fewer than 3 characters, `"too long"` if more than 15;
2. `"must start with a letter"` if the first character is not a letter (skip this rule
   for an empty name);
3. `"only letters, digits and _ allowed"` if any character is not a letter, a digit or `_`.

```python starter
def username_problems(name):
    # your code here
    pass
```

```python tests
assert username_problems("ada_99") == []
assert username_problems("ab") == ["too short"]
assert username_problems("9lives") == ["must start with a letter"]
assert username_problems("a b!") == ["only letters, digits and _ allowed"]
assert username_problems("_x") == ["too short", "must start with a letter"]
assert username_problems("") == ["too short"]
assert username_problems("a" * 16) == ["too long"]
```

:::hint
`ch.isalnum() or ch == "_"` tests one character. `all(...)` with a generator expression
(from *Comprehensions*) tests every character at once.
:::

:::solution
```python
def username_problems(name):
    problems = []
    if len(name) < 3:
        problems.append("too short")
    elif len(name) > 15:
        problems.append("too long")
    if name and not name[0].isalpha():
        problems.append("must start with a letter")
    if not all(ch.isalnum() or ch == "_" for ch in name):
        problems.append("only letters, digits and _ allowed")
    return problems
```
Collecting *all* the problems in a list, instead of returning at the first, lets a form
show the user everything to fix at once. The `name and ...` check uses short-circuiting
so that `name[0]` is never evaluated for an empty string, where it would raise an
`IndexError`. For `""`, `all(...)` over no characters is `True`, so only "too short" is
reported.
:::
:::

:::exercise [hard] Word wrap
Write `wrap(text, width)` that returns a list of lines, each at most `width` characters,
by putting as many whole words on each line as fit, separated by single spaces. Words are
separated by any whitespace in the input. A single word longer than `width` goes on a
line of its own (unbroken).

```python starter
def wrap(text, width):
    # your code here
    pass
```

```python tests
t = "the quick brown fox jumps over the lazy dog"
assert wrap(t, 10) == ["the quick", "brown fox", "jumps over", "the lazy", "dog"], wrap(t, 10)
assert wrap(t, 100) == [t]
assert wrap("a  supercalifragilistic word", 8) == ["a", "supercalifragilistic", "word"]
assert wrap("   ", 5) == []
assert all(len(line) <= 15 for line in wrap(t * 3, 15))
```

:::hint
Keep a list `current` of the words on the line you're building, and its length so far.
Before adding a word, ask: would `" ".join(current + [word])` still fit? If not, finish
the current line (if it has any words) and start a new one with this word.
:::

:::solution
```python
def wrap(text, width):
    lines = []
    current = []          # words on the line being built
    length = 0            # length of " ".join(current)
    for word in text.split():
        extra = len(word) if not current else len(word) + 1   # +1 for the space
        if current and length + extra > width:
            lines.append(" ".join(current))
            current, length = [word], len(word)
        else:
            current.append(word)
            length += extra
    if current:
        lines.append(" ".join(current))
    return lines
```
This is the **greedy** algorithm used by most text editors: fill each line as full as it
will go, then move on. We track the length instead of re-joining the line for every word,
so each word costs constant work. A too-long word arrives with `current` empty or causes
the current line to be finished, and then sits alone on its line, as required. At the end
we must not forget the last, partly filled line. Python's own `textwrap` module does this
job (and more) with `textwrap.wrap(text, width)`; writing it yourself shows what's inside.
:::
:::

:::exercise [hard] Headline case
Newspapers capitalise headlines with a rule: capitalise every word, **except** the small
words `a, an, the, and, but, or, of, in, on, at, to, for` stay lower case, **unless** they
are the first or last word. Hyphenated words capitalise each part (`"well-known"` becomes
`"Well-Known"`). Write `headline(text)`, normalising whitespace to single spaces.

```python starter
SMALL = {"a", "an", "the", "and", "but", "or", "of", "in", "on", "at", "to", "for"}

def headline(text):
    # your code here
    pass
```

```python tests
assert headline("the lord of the rings") == "The Lord of the Rings"
assert headline("a   tale of two cities") == "A Tale of Two Cities"
assert headline("what are you looking AT") == "What Are You Looking At"
assert headline("a well-known story of the sea") == "A Well-Known Story of the Sea"
assert headline("") == ""
```

:::hint
`enumerate(words)` tells you whether a word is first (`i == 0`) or last
(`i == len(words) - 1`). Compare the lower-cased word with `SMALL`. For hyphens, split
the word on `"-"` and `capitalize` each part.
:::

:::solution
```python
SMALL = {"a", "an", "the", "and", "but", "or", "of", "in", "on", "at", "to", "for"}

def headline(text):
    words = text.lower().split()
    out = []
    for i, word in enumerate(words):
        if word in SMALL and 0 < i < len(words) - 1:
            out.append(word)
        else:
            out.append("-".join(part.capitalize() for part in word.split("-")))
    return " ".join(out)
```
Lower-casing everything first means `"AT"` and `"at"` are treated alike, so the set test
works. The chained comparison `0 < i < len(words) - 1` is true exactly for words that are
neither first nor last. `capitalize` on each hyphen-separated part handles `"well-known"`,
and joining with single spaces normalises the whitespace. `str.title()` would not do:
it capitalises every small word and breaks words with apostrophes.
:::
:::

:::summary
- Strings are immutable: every method returns a new value, so assign the result to keep it.
- `split()` splits on any whitespace; `split(sep)` splits at every exact `sep`; `partition` and `rpartition` always give three parts; `splitlines` handles all line endings. `sep.join(pieces)` is the reverse, and needs strings.
- `strip(chars)` removes any of a *set* of characters from the ends; `removeprefix` and `removesuffix` remove one exact piece of text.
- `find` returns `-1` when the text is missing (a valid index, so check it); `index` raises `ValueError`. `count` counts non-overlapping matches; `startswith` and `endswith` take a tuple of options.
- The `is...` tests are `False` for `""` and need *every* character to pass. `isdigit` is not a number test; use `isdecimal` before `int`, or try the conversion.
- Use `casefold()` to compare text regardless of case, `ljust`/`rjust`/`center`/`zfill` to pad, and `str.maketrans` with `translate` to swap or delete many characters at once.
:::
