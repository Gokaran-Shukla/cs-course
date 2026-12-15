---
title: "Formatting output with f-strings"
minutes: 50
objectives:
  - "Read and write the full format specification: fill, alignment, sign, width, grouping, precision and type"
  - "Show numbers as fixed-point, scientific, percentages, and in binary, octal and hexadecimal"
  - "Use `!r`, `=` and nested braces for debugging output and widths chosen at run time"
  - "Build tables whose column widths are computed from the data"
  - "Know when to use `str.format` instead of an f-string, and recognise old `%` formatting"
---

Here is the output of a real program, a small results table, printed the lazy way:

```text
Amina 91.5 A
Sam 78.25 C
Maximilian 84.0 B
```

And here is the same data printed by a program whose author knew f-strings properly:

```text
Name        Score  Grade
----------  -----  -----
Amina        91.5    A
Sam          78.2    C
Maximilian   84.0    B
```

The data is identical; only the **formatting** differs. Yet the second version is the one
a person can read at a glance, check, and trust. Output is the face of your program. In
*Input, output and simple programs* you learnt the everyday format codes such as `:.2f`
and `:>10`. This lesson shows you the whole system behind them, so you can produce any
layout you need, including tables that size themselves to their data.

## The anatomy of a replacement field

An **f-string** is a string literal with an `f` before the opening quote. Each pair of
curly braces inside it is a **replacement field**, and has up to three parts:

```text
f"Total: {total!s:>10}"
          ───── ── ───
          │     │  └─ format specification, after a colon (optional)
          │     └──── conversion (optional: !s, !r or !a)
          └────────── expression
```

1. The **expression** can be any Python expression: a variable, arithmetic, a function
   call, an indexing like `scores[0]`, a method call like `name.upper()`.
2. The optional **conversion** chooses how the value is turned into text before formatting:
   `!s` uses `str()` (the default), `!r` uses `repr()`.
3. The optional **format specification**, after a colon, controls the layout. Python calls
   its grammar the **format specification mini-language**.

The format specification has a fixed order. Every part is optional, but the parts that are
present must come in this order:

```text
[[fill]align][sign][#][0][width][grouping][.precision][type]
```

| Part | Choices | Example | Result |
|---|---|---|---|
| fill | any one character, before an alignment | `f"{7:*>4}"` | `***7` |
| align | `<` left, `>` right, `^` centre, `=` pad after the sign | `f"{-7:=5}"` | `-   7` |
| sign | `+` always, `-` only negatives (default), space for a space | `f"{7:+}"` | `+7` |
| `#` | add a prefix for other bases | `f"{255:#x}"` | `0xff` |
| `0` | pad with zeros after the sign | `f"{-7:05}"` | `-0007` |
| width | minimum total width | `f"{7:4}"` | `   7` |
| grouping | `,` or `_` thousands separator | `f"{10**6:_}"` | `1_000_000` |
| .precision | digits after the point (or max characters for text) | `f"{3.14159:.3f}"` | `3.142` |
| type | `d b o x X f e g %` for numbers, `s` for text | `f"{0.25:%}"` | `25.000000%` |

You don't need to memorise the table. You need to recognise that `{x:*^+12,.2f}` is just
"fill `*`, centred, always show the sign, 12 wide, commas, 2 decimals, fixed-point", read
left to right.

```python run
x = 1234.5678
print(f"[{x:*^+16,.2f}]")
print(f"[{x:<12.1f}]  [{x:>12.1f}]  [{x:^12.1f}]")
print(f"[{x:012.2f}]  [{-x:012.2f}]")
print(f"[{42:+}] [{-42:+}] [{42: }] [{-42: }]")
```

The square brackets in these examples are ordinary text, there only so you can see the
padding. The last line shows the three sign options: `+` always shows a sign, and a space
puts a space where a plus would go, which keeps positive and negative numbers lined up.

### Default alignment

If you give a width but no alignment, **numbers are right-aligned and text is
left-aligned**, because that's how they read best in columns:

```python run
print(f"[{42:8}] [{'42':8}]")
```

## Numbers in every shape

The **type** letter, at the end of the specification, chooses how a number is written:

| Type | Meaning | `f"{x:...}"` for x = 1234.5678 |
|---|---|---|
| `f` | fixed-point, 6 decimals unless a precision is given | `.2f` gives `1234.57` |
| `e` | scientific notation | `.3e` gives `1.235e+03` |
| `g` | "general": fixed or scientific, whichever is shorter, no trailing zeros | `.4g` gives `1235` |
| `%` | multiply by 100, fixed-point, add `%` | for 0.256, `.1%` gives `25.6%` |

and for whole numbers:

| Type | Meaning | `f"{255:...}"` |
|---|---|---|
| `d` | decimal (the default) | `d` gives `255` |
| `b` | binary | `b` gives `11111111`, `#010b` gives `0b11111111` |
| `o` | octal | `o` gives `377`, `#o` gives `0o377` |
| `x`, `X` | hexadecimal, lower or upper case | `x` gives `ff`, `#X` gives `0XFF` |

```python run
avogadro = 6.02214076e23
print(f"{avogadro:.3e}  {avogadro:.4g}  {avogadro:,.0f}")
print(f"{0.000123:g}  {123456789.0:g}  {3.0:g}")
for n in [5, 10, 255]:
    print(f"{n:>4d} = {n:08b} (binary) = {n:#o} (octal) = {n:#04x} (hex)")
```

The `g` type is the right choice when you don't know in advance how big a number will
be, as with results of a scientific calculation: it shows `0.000123` and `3` as they are
but switches to `1.23457e+08` for huge values.

### How rounding really works

A format specifier rounds for display. It rounds to the *nearest* representable result,
and exact ties go to the even digit. But most decimal fractions are not stored exactly in
binary, so some apparent ties aren't ties at all:

```python run
print(f"{0.125:.2f}  {0.375:.2f}")   # exact ties: round to even, 0.12 and 0.38
print(f"{2.675:.2f}")                # 2.675 is really 2.67499999..., so 2.67
print(f"{2.675:.20f}")               # show what's actually stored
```

This is not a bug in Python; it's how binary floating point works in every language (you
will study why in the Computer Systems track). For money, the professional solution is to
count in whole cents with integers, or to use Python's `decimal` module, and only format at
the end.

## Conversions, debugging and nested braces

The **`!r` conversion** shows a value's `repr`, the way you'd type it in code. For
strings, that means with quotes, and with invisible characters made visible:

```python run
name = " Ada\t"
print(f"Hello {name}!")      # where do the spaces end?
print(f"Hello {name!r}!")    # now you can see the space and the tab
```

The **`=` specifier**, written right after the expression, prints the expression's text
*and* its value. It's the quickest debugging tool in Python:

```python run
width, height = 7, 3
area = width * height
print(f"{width=}, {height=}, {area=}")
print(f"{width * height = }")      # spaces around = are kept in the output
print(f"{area / 4 = :.2f}")        # and it combines with a format spec
```

Writing `print(f"{x=}")` instead of `print("x is", x)` saves typing, can't print the wrong
label, and shows strings with quotes, so blank-looking values stop being mysterious.

**Nested braces** let any part of the format specification come from a variable. Inside
the specification, `{width}` is replaced by the value of `width` before formatting happens:

```python run
for width in [6, 10, 14]:
    print(f"[{'Ada':>{width}}]")

decimals = 3
print(f"{3.14159265:.{decimals}f}")
```

This is how you print a table whose column widths are not known until the program runs,
which is the next section's job.

Finally, to put a literal brace in an f-string, **double it**: `{{` gives `{` and `}}`
gives `}`.

```python run
key, value = "x", 42
print(f"{{{key}: {value}}}")    # {{ is a brace, {key} is a field, }} is a brace
```

:::note Quotes inside f-strings
Inside the braces you may need a string, as in `f"{'Ada':>10}"` or
`f"{row['name']}"`. Use the *other* kind of quote from the one around the f-string.
Python 3.12 and later also allow the same kind, but older versions don't, and code
that runs everywhere is kinder to your readers.
:::

## Tables that size themselves

A table is a header line, a separator line, and one line per row, all using the *same*
column widths. If you hard-code the widths, a long name eventually breaks the layout. The
fix is to compute each width from the data, with `max` and `len`, and then use nested
braces.

:::example A self-sizing results table
**Problem.** Print the results below as the neat table from the start of this lesson:
names left-aligned, scores right-aligned with one decimal, grades centred. Each column
must be exactly as wide as its widest entry, header included.

```python
results = [("Amina", 91.5, "A"), ("Sam", 78.25, "C"), ("Maximilian", 84.0, "B")]
```

**Plan.**

1. Work out the text that will appear in each cell first (the scores as `f"{s:.1f}"`),
   because widths must be measured on the *displayed* text.
2. Each column's width is the maximum length over its header and its cells.
3. Print the header, a line of dashes for each column, then each row, all with the same
   widths and two spaces between columns.

**Solution.**

```python run
results = [("Amina", 91.5, "A"), ("Sam", 78.25, "C"), ("Maximilian", 84.0, "B")]
headers = ("Name", "Score", "Grade")

cells = [(name, f"{score:.1f}", grade) for name, score, grade in results]
widths = [max(len(h), *(len(row[i]) for row in cells)) for i, h in enumerate(headers)]
w1, w2, w3 = widths

print(f"{headers[0]:<{w1}}  {headers[1]:>{w2}}  {headers[2]:^{w3}}")
print(f"{'-' * w1}  {'-' * w2}  {'-' * w3}")
for name, score, grade in cells:
    print(f"{name:<{w1}}  {score:>{w2}}  {grade:^{w3}}")
```

**Check.** The widths come out as `[10, 5, 5]`: `"Maximilian"` has 10 letters, `"Score"`
and `"Grade"` have 5 each, which beat their cells. Add a student called
`"Bartholomew-Jones"` and run it again: the first column grows to fit and everything
still lines up. Note that `78.25` displays as `78.2`, not `78.3`: `78.25` is stored
exactly in binary, so it is a true tie and rounds to the even digit.
:::

:::example A progress bar
**Problem.** Show progress through a long job as a bar such as
`[##########----------]  50.0%  (5/10)`, 20 characters wide.

**Plan.** The number of `#` characters is `round(20 * done / total)`. Build the bar
with string repetition, then `ljust` it to 20 with `-` as the fill character. The
percentage uses the `%` type, right-aligned in 6 characters so the line doesn't wobble
as it changes from `5.0%` to `100.0%`.

**Solution.**

```python run
def progress_bar(done, total, width=20):
    filled = round(width * done / total)
    bar = ("#" * filled).ljust(width, "-")
    return f"[{bar}] {done / total:>6.1%}  ({done}/{total})"

for done in [0, 1, 5, 9, 10]:
    print(progress_bar(done, 10))
```

**Check.** At 5 of 10, `round(20 * 0.5)` is 10 hashes and 10 dashes. At 10 of 10, 20
hashes and `100.0%`, which is exactly 6 characters, so the width of 6 holds it with no
shifting. Every line has the same length, which is the point of fixed widths.
:::

## Other ways to format, and when you need them

An f-string is evaluated *where it is written*, using the variables that exist at that
moment. Sometimes you want to write a **template** first and fill it in later, perhaps
many times, or keep it in a settings file. That's the job of the **`str.format`** method,
which uses exactly the same mini-language:

```python run
template = "{name:<10} owes {amount:>8,.2f} SAR"
print(template.format(name="Amina", amount=1250))
print(template.format(name="Sam", amount=3.5))

row = {"name": "Maximilian", "amount": 99999.999}
print(template.format(**row))       # ** passes a dict's items as keyword arguments
```

There's also the built-in function **`format(value, spec)`**, which applies one
specification to one value: `format(255, "08b")` is `"11111111"`.

You'll also meet a much older style in existing code, using `%`:

```python run
print("Name: %s, age %d, height %.2f m" % ("Ada", 36, 1.651))
```

Here `%s`, `%d` and `%.2f` play the roles of `{}`, `{:d}` and `{:.2f}`. Python keeps it
for backward compatibility, and you'll see it in logging code, but write f-strings in new
code.

### Formatting dates

Some values define their own format codes. Dates and times from the `datetime` module
accept `strftime` codes such as `%Y` (year), `%m` (month number), `%d` (day), `%B` (month
name) and `%A` (weekday):

```python run
import datetime
d = datetime.date(2026, 12, 15)
print(f"{d:%Y-%m-%d}")          # the international standard order, which sorts correctly
print(f"{d:%A %d %B %Y}")
```

The `%Y-%m-%d` form (from the standard ISO 8601) is the one to use in file names and data
files, because sorting such text alphabetically also sorts it by date.

## Common mistakes

:::warning Formatting traps
1. **Precision on text truncates it.** `f"{'Maximilian':.3}"` is `'Max'`: for strings,
   precision means "at most this many characters". Useful on purpose, baffling by accident.
2. **Width is a minimum, not a maximum.** A value wider than its field is printed in full
   and pushes the rest of the line to the right. Compute widths from the data, or
   truncate deliberately.
3. **Measuring the wrong text.** Compute column widths from the *formatted* cells
   (`f"{score:.1f}"`), not from the raw values: `len(str(78.25))` is 5 but the cell `78.2` is 4.
4. **Format specs that don't fit the type.** `f"{'42':d}"` raises `ValueError` because a
   string is not a whole number; `f"{None:>6}"` raises `TypeError`. Convert first, or use
   `!s` (`f"{None!s:>6}"`).
5. **Booleans formatted as numbers.** `bool` is a kind of `int`, so `f"{True:>6}"` prints
   `     1`. Write `f"{flag!s:>6}"` to get `  True`.
6. **Forgetting the `f`.** `"Total: {total}"` prints the braces literally. If you see
   braces in your output, check the prefix.
:::

:::quiz Quick check
- q: "What does `f\"[{'cat':*^7}]\"` produce?"
  options: ["`[**cat**]`", "`[cat****]`", "`[****cat]`", "`[*cat*]`"]
  answer: A
  solution: |
    1. The specification is: fill `*`, align `^` (centre), width `7`.
    2. `cat` has 3 characters, so 4 fill characters are needed, split 2 and 2.
    3. The result is **`[**cat**]`** (A). B is left-aligned (`<`), C right-aligned (`>`), and D has width 5, not 7.
- q: "What does `f\"{3.14159:.2f}|{'Maximilian':.3}\"` produce?"
  options: ["`3.14|Max`", "`3.14|Maximilian`", "`3.142|Max`", "An error, because precision can't be used on text"]
  answer: A
  solution: |
    1. For a float, `.2f` means fixed-point with 2 decimals: `3.14`.
    2. For a string, precision means at most that many characters, so `.3` truncates `Maximilian` to `Max`.
    3. The result is **`3.14|Max`** (A). B ignores the truncation; C uses 3 decimals instead of 2; D is wrong because precision on strings is allowed.
- q: "Which of these produce exactly `00ff`? Select all that apply."
  type: multi
  options: ["`f\"{255:04x}\"`", "`f\"{255:#04x}\"`", "`f\"{255:>04x}\"`", "`format(255, '04x')`", "`f\"{'ff':0>4}\"`"]
  answer: [A, C, D, E]
  solution: |
    1. A: hexadecimal `ff`, zero-padded to width 4: `00ff`. Correct.
    2. B: `#` adds the prefix `0x`, giving `0xff`, which is already 4 characters. Not `00ff`.
    3. C: the `0` in front of the width is a fill of zeros with `>` alignment, which for a positive number gives `00ff` too. Correct.
    4. D: `format(value, spec)` applies the same specification as A: `00ff`. Correct.
    5. E: the string `'ff'` right-aligned in width 4 with fill `0`: `00ff`. Correct.
    6. So the answer is **A, C, D and E**.
- q: "With `x = 7`, what does `print(f\"{x * 2 = }\")` print?"
  options: ["`14`", "`x * 2 = 14`", "`x*2=14`", "`{x * 2 = }`"]
  answer: B
  solution: |
    1. A trailing `=` in a replacement field prints the expression's text, then its value.
    2. The spaces around `=` are kept exactly as written.
    3. So it prints **`x * 2 = 14`** (B). A omits the expression text; C drops the spaces you wrote; D would need the `f` to be missing.
:::

## Exercises

:::exercise [easy] Riyals
Write `money(amount)` that returns an amount as text like `"SAR 1,234.50"`: the currency
code, a space, thousands separators and exactly two decimals. Negative amounts look like
`"SAR -12.00"`.

```python starter
def money(amount):
    # your code here
    pass
```

```python tests
assert money(1234.5) == "SAR 1,234.50", money(1234.5)
assert money(0) == "SAR 0.00"
assert money(-12) == "SAR -12.00"
assert money(1000000) == "SAR 1,000,000.00"
```

:::solution
```python
def money(amount):
    return f"SAR {amount:,.2f}"
```
`,` adds the thousands separators and `.2f` gives exactly two decimals, rounding if
needed. The two parts must appear in that order in the specification: grouping before
precision. Ints and floats both accept the `f` type.
:::
:::

:::exercise [easy] Debug line
Write `debug_line(name, value)` that returns text like `name='Ada' (str, 3 chars)` for a
string and `age=36 (int)` for anything else. Use `!r` so strings show their quotes, and
`type(value).__name__` for the type's name.

```python starter
def debug_line(name, value):
    # your code here
    pass
```

```python tests
assert debug_line("name", "Ada") == "name='Ada' (str, 3 chars)", debug_line("name", "Ada")
assert debug_line("age", 36) == "age=36 (int)"
assert debug_line("ok", True) == "ok=True (bool)"
assert debug_line("blank", " ") == "blank=' ' (str, 1 chars)"
```

:::solution
```python
def debug_line(name, value):
    kind = type(value).__name__
    if isinstance(value, str):
        return f"{name}={value!r} ({kind}, {len(value)} chars)"
    return f"{name}={value!r} ({kind})"
```
`!r` shows `'Ada'` with quotes and makes a lone space visible as `' '`. We can't use the
`=` specifier here because the *name* is in a variable, not written in the code: `{name=}`
would print `name='name'`. `isinstance(value, str)` asks whether the value is a string.
:::
:::

:::exercise [medium] Format a table
Write `format_table(headers, rows)` that returns the table as **one string** of lines
joined by `"\n"` (no trailing new line). Every cell is already a string. Columns are
left-aligned, as wide as their widest entry, separated by `" | "`, and the header is
followed by a line of dashes joined by `"-+-"`, as in the tests. Pad every column, the
last one included, so that all the lines have the same length.

```python starter
def format_table(headers, rows):
    # your code here
    pass
```

```python tests
t = format_table(["Name", "City"], [["Amina", "Jeddah"], ["Sam", "Abha"]])
expected = (
    "Name  | City  \n"
    "------+-------\n"
    "Amina | Jeddah\n"
    "Sam   | Abha  "
)
assert t == expected, "\n" + t
assert format_table(["A"], []) == "A\n-"
```

:::hint
First compute `widths`: for each column index `i`, the maximum of `len(headers[i])` and
`len(row[i])` over all rows (`max(..., default=0)` copes with no rows). Then write a small
helper that formats one list of cells with `" | ".join(f"{c:<{w}}" for c, w in zip(cells, widths))`.
:::

:::solution
```python
def format_table(headers, rows):
    widths = [max([len(h)] + [len(row[i]) for row in rows]) for i, h in enumerate(headers)]

    def line(cells):
        return " | ".join(f"{c:<{w}}" for c, w in zip(cells, widths))

    lines = [line(headers), "-+-".join("-" * w for w in widths)]
    lines += [line(row) for row in rows]
    return "\n".join(lines)
```
Putting the header's length first in the list means the maximum always has at least one
value, even with no rows. The helper `line` is defined inside the function so it can use
`widths`. Building a list of lines and joining once is the `join` habit from lesson 1.
The separator uses `"-+-"` so that it lines up with `" | "`: both are three characters.
:::
:::

:::exercise [medium] Number bases
Write `bases(n)` that returns one line showing `n` in decimal, binary (8 digits at least,
zero-padded), octal and hexadecimal (upper case, at least 2 digits), each with its
prefix, exactly as in the tests.

```python starter
def bases(n):
    # your code here
    pass
```

```python tests
assert bases(10) == "10 = 0b00001010 = 0o12 = 0x0A", bases(10)
assert bases(255) == "255 = 0b11111111 = 0o377 = 0xFF"
assert bases(1000) == "1000 = 0b1111101000 = 0o1750 = 0x3E8"
assert bases(0) == "0 = 0b00000000 = 0o0 = 0x00"
```

:::hint
With `#`, the width includes the prefix: `0b` plus 8 digits is 10 characters, so the
binary field is `#010b`. Hexadecimal upper case is type `X`, but its prefix would then be
`0X`; write the `0x` yourself and format the digits with `02X`.
:::

:::solution
```python
def bases(n):
    return f"{n} = {n:#010b} = {n:#o} = 0x{n:02X}"
```
`#010b` means: prefix, zero-padding, total width 10, binary. Because the width counts the
`0b` prefix, 10 leaves room for 8 digits; numbers that need more digits simply print in
full, since width is a minimum. For the hexadecimal part, `#X` would print the prefix as
`0X`, so we write the lower-case prefix as plain text and format only the digits.
:::
:::

:::exercise [hard] A receipt
Write `receipt(items, width=32)` where `items` is a list of `(name, quantity, unit_price)`
tuples. Return the receipt as a string of lines joined by `"\n"`. Every line is exactly
`width` characters. Each item line is the quantity right-aligned in 3 characters, `" x "`,
the name, and the line price (quantity times unit price) right-aligned at the end with two
decimals. If the name is too long to fit with at least one space before the price, cut
it and end it with `"…"`. After the items comes a line of `=` and then a total line,
`"TOTAL"` on the left and the sum on the right.

```python starter
def receipt(items, width=32):
    # your code here
    pass
```

```python tests
r = receipt([("Tea", 2, 3.5), ("Notebook, A5, squared paper, 80 sheets", 1, 12.0), ("Pen", 10, 0.99)])
lines = r.split("\n")
assert all(len(line) == 32 for line in lines), [len(l) for l in lines]
assert lines[0] == "  2 x Tea                   7.00", repr(lines[0])
assert lines[1] == "  1 x Notebook, A5, squar… 12.00", repr(lines[1])
assert lines[2] == " 10 x Pen                   9.90", repr(lines[2])
assert lines[3] == "=" * 32
assert lines[4] == "TOTAL                      28.90", repr(lines[4])
```

:::hint
Format the price first, as text: `price = f"{qty * unit:.2f}"`. The space left for the
name is `width - 6 - len(price) - 1` (6 for the quantity and `" x "`, 1 for the gap).
If the name is longer than that, keep `room - 1` characters and add `"…"`. Then
`f"{qty:>3} x {name:<{room}} {price}"`.
:::

:::solution
```python
def receipt(items, width=32):
    lines = []
    total = 0
    for name, qty, unit in items:
        cost = qty * unit
        total += cost
        price = f"{cost:.2f}"
        room = width - 6 - len(price) - 1
        if len(name) > room:
            name = name[:room - 1] + "…"
        lines.append(f"{qty:>3} x {name:<{room}} {price}")
    lines.append("=" * width)
    total_text = f"{total:.2f}"
    lines.append(f"{'TOTAL':<{width - len(total_text)}}{total_text}")
    return "\n".join(lines)
```
The key idea is to work backwards from the fixed total width: format the price, then give
the name whatever room is left. Cutting to `room - 1` characters and adding the single
character `"…"` makes the name exactly `room` long, so the line is exactly `width`. The
total line is the same trick with one field: pad `"TOTAL"` to whatever the total's text
doesn't use. (In a real till you would add the prices as whole halalas, as integers, to
avoid binary rounding surprises.)
:::
:::

:::exercise [hard] A month calendar
Write `month_grid(first_weekday, days)` that returns a month calendar as lines joined by
`"\n"`. The header is `"Mo Tu We Th Fr Sa Su"`. `first_weekday` is 0 for Monday up to 6
for Sunday, the weekday of day 1. Each day number is right-aligned in 2 characters and
days are separated by one space. Blank cells before day 1 are two spaces. Lines have no
trailing spaces.

```python starter
def month_grid(first_weekday, days):
    # your code here
    pass
```

```python tests
g = month_grid(1, 31)   # December 2026 starts on a Tuesday
expected = """Mo Tu We Th Fr Sa Su
    1  2  3  4  5  6
 7  8  9 10 11 12 13
14 15 16 17 18 19 20
21 22 23 24 25 26 27
28 29 30 31"""
assert g == expected, "\n" + g
assert month_grid(0, 28).split("\n")[-1] == "22 23 24 25 26 27 28"
assert month_grid(6, 1) == "Mo Tu We Th Fr Sa Su\n                   1"
```

:::hint
Build one list of cells: `first_weekday` blank cells (`"  "`) followed by
`f"{d:>2}"` for each day. Then take the list in slices of 7, join each slice with `" "`,
and remove trailing spaces with `rstrip()`... but careful: in the last test the only line
*starts* with blanks, which must stay.
:::

:::solution
```python
def month_grid(first_weekday, days):
    cells = ["  "] * first_weekday + [f"{d:>2}" for d in range(1, days + 1)]
    lines = ["Mo Tu We Th Fr Sa Su"]
    for start in range(0, len(cells), 7):
        lines.append(" ".join(cells[start:start + 7]).rstrip())
    return "\n".join(lines)
```
Treating the blanks as ordinary two-character cells means every week, including the
first, is built the same way. Slicing the list in steps of 7 gives the weeks. `rstrip()`
removes spaces only from the *right* end, so the leading blanks of the first week are
safe, while a short last week has no trailing spaces anyway. Python's `calendar` module
prints calendars like this (`calendar.month(2026, 12)`), and now you know how it works.
:::
:::

:::summary
- A replacement field is `{expression!conversion:spec}`; the spec follows the order fill, align, sign, `#`, `0`, width, grouping, precision, type.
- Numbers right-align and text left-aligns by default. Width is a minimum; precision means decimals for numbers and a maximum length for text.
- Types: `f` fixed, `e` scientific, `g` general, `%` percentage; `d b o x X` for whole numbers, with `#` for prefixes. Display rounding goes to the nearest stored value, ties to even.
- `!r` shows the `repr` (quotes and hidden characters); `{expr=}` prints the expression and its value, the quickest debugging aid; `{x:>{w}}` takes the width from a variable; `{{` and `}}` are literal braces.
- Build tables by formatting the cells first, computing each column's width with `max(len(...))`, and using the same widths for every line.
- Use `str.format` for templates filled in later, `format(value, spec)` for one value, and recognise the old `%` style in existing code. Dates format with codes such as `%Y-%m-%d`.
:::
