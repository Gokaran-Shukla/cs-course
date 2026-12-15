---
title: "CSV and JSON"
minutes: 60
objectives:
  - "Explain why splitting on commas is not enough to read CSV, and what quoting fixes"
  - "Read and write CSV files with `csv.reader`, `csv.writer`, `DictReader` and `DictWriter`"
  - "Convert between Python values and JSON text with `json.dumps`, `json.loads`, `json.dump` and `json.load`"
  - "Predict what changes in a JSON round trip: string keys, lists for tuples, no sets"
  - "Choose between CSV and JSON for a given kind of data"
---

Export your bank statement and you get a **CSV** file. Ask a weather service for
tomorrow's forecast and it answers in **JSON**. Save a game's settings and, very likely,
they go into a JSON file too. These two plain-text formats carry a huge share of the
world's data between programs, because almost every language and tool can read and
write them. In the last lesson you learnt to move text in and out of files; in this one
you learn to move *structured data*, tables and nested records, so that what one
program writes, another program (or the same one tomorrow) can read back exactly.

## Why not just split on commas?

**CSV** stands for **comma-separated values**: a table stored as text, one row per line,
with the cells separated by commas. The first line is usually a **header** naming the
columns:

```text
name,city,score
Amina,Jeddah,91
Sam,Abha,78
```

It looks as if `line.strip().split(",")` would read it. It does, until a cell contains a
comma:

```python run
line = '"Al-Amri, Fatima",Riyadh,88'
print(line.split(","))     # four pieces for three cells!
```

The CSV rules handle this with **quoting**: a cell containing a comma, a quote or a new
line is wrapped in double quotes, and a double quote inside such a cell is written twice
(`""`). So `say "hi", then go` is stored as `"say ""hi"", then go"`. Writing a correct
parser for these rules by hand is fiddly; Python's standard **`csv` module** already has
one, and it agrees with spreadsheet programs such as Excel and LibreOffice Calc.

```python run
import csv
lines = ["name,city,score", '"Al-Amri, Fatima",Riyadh,88', 'Sam,"Abha",78']
for row in csv.reader(lines):
    print(row)
```

`csv.reader` accepts anything that produces lines, a list here and an open file in real
programs, and produces each row as a **list of strings**. The quotes are gone and the
comma inside the name stayed inside the name.

## Reading and writing CSV files

To read a CSV file, open it with `newline=""` and give the file object to `csv.reader`:

```python run
import csv, os, tempfile
os.chdir(tempfile.mkdtemp())   # practice folder, as in lesson 3

with open("scores.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["name", "city", "score"])
    writer.writerow(["Al-Amri, Fatima", "Riyadh", 88])
    writer.writerows([["Sam", "Abha", 78], ["Lin", 'The "Big" City', 95]])

print(open("scores.csv", encoding="utf-8").read())

with open("scores.csv", encoding="utf-8", newline="") as f:
    reader = csv.reader(f)
    header = next(reader)          # the first row
    for row in reader:             # the remaining rows
        print(row)
```

Look at the file the writer produced: it quoted the cell with a comma, doubled the quotes
in `The "Big" City`, and wrote `88` as text. Three rules to remember:

1. **Open CSV files with `newline=""`.** The `csv` module handles line endings itself,
   including new lines inside quoted cells. Without `newline=""`, on Windows you get a
   blank line between every pair of rows.
2. **Everything you read is a string.** CSV has no types: `"88"` comes back as text, so
   convert with `int` or `float` before doing arithmetic.
3. **`next(reader)`** takes one row from the reader; it is how you consume the header
   before looping over the data.

### Rows as dictionaries

Remembering that the score is `row[2]` is error-prone, and breaks if someone adds a
column. **`csv.DictReader`** reads the header for you and gives each row as a dictionary
from column name to cell. **`csv.DictWriter`** writes dictionaries, given the column names
in order:

```python run
import csv, os, tempfile
os.chdir(tempfile.mkdtemp())

students = [
    {"name": "Amina", "score": 91, "city": "Jeddah"},
    {"name": "Sam", "score": 78, "city": "Abha"},
]
with open("students.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["name", "city", "score"])
    writer.writeheader()
    writer.writerows(students)       # key order in the dicts doesn't matter

with open("students.csv", encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        print(row["name"], "scored", int(row["score"]))
```

Prefer the dictionary versions whenever the file has a header: the code says
`row["score"]` instead of `row[2]`, and keeps working when columns are added or reordered.

:::example A grade report
**Problem.** `marks.csv` has a header `name,test1,test2,test3` and one row per student.
Write `grade_report(src, dest)` that writes a new CSV with columns `name,average,grade`:
the average to one decimal place, and grade `A` for 85 and above, `B` for 70 and above,
`C` otherwise.

**Plan.** Read rows with `DictReader`. For each, convert the three marks with `float`,
average them, pick the grade with `if`/`elif`, and write a dict with `DictWriter`. Both
files can be open at once in one `with`.

**Solution.**

```python run
import csv, os, tempfile
os.chdir(tempfile.mkdtemp())

def letter(avg):
    if avg >= 85:
        return "A"
    elif avg >= 70:
        return "B"
    return "C"

def grade_report(src, dest):
    with open(src, encoding="utf-8", newline="") as fin, \
         open(dest, "w", encoding="utf-8", newline="") as fout:
        writer = csv.DictWriter(fout, fieldnames=["name", "average", "grade"])
        writer.writeheader()
        for row in csv.DictReader(fin):
            marks = [float(row[k]) for k in ("test1", "test2", "test3")]
            avg = sum(marks) / len(marks)
            writer.writerow({"name": row["name"], "average": f"{avg:.1f}", "grade": letter(avg)})

with open("marks.csv", "w", encoding="utf-8") as f:
    f.write("name,test1,test2,test3\nAmina,90,85,95\nSam,70,65,80\nLin,60,72,58\n")

grade_report("marks.csv", "report.csv")
print(open("report.csv", encoding="utf-8").read())
```

**Check.** Amina: `(90 + 85 + 95) / 3 = 90.0`, an A. Sam: `215 / 3 = 71.67`, shown as
`71.7`, a B. Lin: `190 / 3 = 63.33`, shown as `63.3`, a C. The output file opens straight
into any spreadsheet program. The writer ends lines with `"\r\n"`, the CSV standard's line
ending, which every reader understands.
:::

## JSON: nested data as text

A table is the wrong shape for many things. A contact has *several* phone numbers; an
order has a list of items, each with its own fields. **JSON** (JavaScript Object
Notation) stores nested data, and its text looks almost exactly like Python's literals:

```json
{
  "name": "Amina",
  "age": 30,
  "phones": ["+966 55 123 4567", "+966 12 555 0000"],
  "address": {"city": "Jeddah", "postcode": null},
  "verified": true
}
```

JSON has six kinds of value, each with a Python twin:

| JSON | Python | Notes |
|---|---|---|
| object `{"k": v}` | `dict` | keys must be **strings** |
| array `[...]` | `list` | a Python **tuple** is also written as an array |
| string `"..."` | `str` | always **double** quotes |
| number `42`, `2.5` | `int`, `float` | |
| `true`, `false` | `True`, `False` | lower case |
| `null` | `None` | |

The standard **`json` module** converts in both directions. Converting Python values to
text is called **serialising** (or encoding); converting text back is **deserialising**
(or parsing). Four functions do it, and the names follow a pattern: the ones ending in
`s` work with **s**trings, the others with files.

| Function | From | To |
|---|---|---|
| `json.dumps(value)` | Python value | JSON string |
| `json.loads(text)` | JSON string | Python value |
| `json.dump(value, f)` | Python value | JSON written to file `f` |
| `json.load(f)` | JSON read from file `f` | Python value |

```python run
import json

contact = {"name": "Amina", "age": 30, "phones": ["+966 55 123 4567"],
           "address": {"city": "Jeddah", "postcode": None}, "verified": True}

text = json.dumps(contact)
print(text)
print(json.dumps(contact, indent=2))        # pretty-printed for humans

back = json.loads(text)
print(back == contact, back["address"]["city"])
```

`indent=2` makes the output readable, one item per line, indented two spaces per level.
For files people might open and read, always use it. Two more useful options:
`sort_keys=True` sorts the keys, which keeps the file stable when you save it repeatedly,
and `ensure_ascii=False` writes letters such as `é` or `ع` as themselves instead of as
escape codes like `\u00e9`.

### Saving and loading a file

```python run
import json, os, tempfile
os.chdir(tempfile.mkdtemp())

settings = {"theme": "dark", "font_size": 14, "recent": ["notes.txt", "café.md"]}
with open("settings.json", "w", encoding="utf-8") as f:
    json.dump(settings, f, indent=2, ensure_ascii=False)

print(open("settings.json", encoding="utf-8").read())

with open("settings.json", encoding="utf-8") as f:
    loaded = json.load(f)
loaded["font_size"] += 2
print(loaded)
```

This load, change, save cycle is the whole persistence layer of many small programs,
including the contact book you'll build in this module's project.

## What changes in a round trip

Saving a Python value as JSON and loading it again is a **round trip**. For dicts of
strings, numbers, booleans, `None` and lists it gives back an equal value. But JSON has
fewer types than Python, so some values come back *changed*, and some can't be saved at
all:

```python run
import json

data = {1: "one", "point": (3, 4)}
back = json.loads(json.dumps(data))
print(back)
print(back == data)
```

1. **Keys become strings.** JSON object keys must be strings, so the `int` key `1` comes
   back as `"1"`, and `back[1]` would now raise a `KeyError`.
2. **Tuples become lists.** `(3, 4)` comes back as `[3, 4]`.
3. **Sets can't be saved at all.** `json.dumps({1, 2})` raises
   `TypeError: Object of type set is not JSON serializable`. Convert to a sorted list
   first, and back to a set after loading.

And if the *text* is not valid JSON, `json.loads` raises **`json.JSONDecodeError`**, with
the line and column of the problem. The commonest causes are single quotes (Python style,
not JSON), a trailing comma, and `True` or `None` written the Python way. This box
deliberately fails:

```python run expect-error
import json
json.loads("{'name': 'Amina'}")      # single quotes are not JSON
```

You'll learn to catch such errors in lesson 5. A program that loads a file a human might
have edited by hand must expect them.

:::example Grouping a CSV into JSON
**Problem.** A shop exports its orders as CSV, one row per item:
`order,customer,item,qty`. Turn them into JSON with one object per order, holding the
customer and a list of items, so that a web page can show each order as a whole.

**Plan.** Read rows with `DictReader`. Keep a dictionary from order number to the order's
dict. The first time an order number appears, create its dict with an empty item list;
every time, append the item. Then dump the dictionary's values as a list.

**Solution.**

```python run
import csv, json

rows = """order,customer,item,qty
1001,Amina,Notebook,3
1001,Amina,Pen,10
1002,Sam,Backpack,1
1001,Amina,Ruler,1""".splitlines()

orders = {}
for row in csv.DictReader(rows):
    number = int(row["order"])
    if number not in orders:
        orders[number] = {"order": number, "customer": row["customer"], "items": []}
    orders[number]["items"].append({"item": row["item"], "qty": int(row["qty"])})

print(json.dumps(list(orders.values()), indent=2))
```

**Check.** Order 1001 appears three times in the CSV, not all together, and still ends
up as one object with three items in their original order; order 1002 has one. Quantities
were converted with `int`, so the JSON says `3`, a number, rather than `"3"`, a string.
We dumped a *list* of orders rather than the dictionary itself, because its `int` keys
would have turned into strings anyway, and the order number is already inside each object.
:::

## CSV or JSON?

| | CSV | JSON |
|---|---|---|
| Shape | a flat table: rows and columns | anything nested: objects in lists in objects |
| Types | none: every cell is text | strings, numbers, booleans, null, lists, objects |
| Opens in a spreadsheet | yes | no |
| Typical use | exports, measurements, logs, data science | settings, web APIs, saved program state |
| Size | compact: the column names appear once | repeats every key in every object |

A good rule: if the data is naturally a table and people will look at it in a
spreadsheet, use CSV. If it is nested, has types that matter, or is your program's own
saved state, use JSON.

## Common mistakes

:::warning CSV and JSON traps
1. **Splitting CSV lines by hand.** `line.split(",")` breaks on the first quoted comma.
   Use the `csv` module.
2. **Forgetting `newline=""`** when opening CSV files: blank lines between rows on Windows,
   and broken cells containing new lines.
3. **Doing maths on CSV cells without converting.** `row["score"] + 5` is a `TypeError`,
   and `row["a"] + row["b"]` silently glues `"9"` and `"1"` into `"91"`.
4. **Mixing up `dump`/`load` and `dumps`/`loads`.** The `s` versions work with strings;
   passing a file object to `json.loads` is a `TypeError`.
5. **Expecting `int` keys or tuples back from JSON.** They return as strings and lists.
6. **Trying to save a set** (or a date, or your own object). Convert it to a list, a string
   or a dict first.
7. **Writing JSON by hand with f-strings.** Quotes and backslashes inside values break it.
   Build the Python value and let `json.dumps` write the text.
:::

:::quiz Quick check
- q: "What does `next(csv.reader(['\"a,b\",c']))` return?"
  options: ["`['\"a', 'b\"', 'c']`", "`['a,b', 'c']`", "`['a', 'b', 'c']`", "`'a,b,c'`"]
  answer: B
  solution: |
    1. The line is `"a,b",c`: the first cell is quoted, so its comma belongs to the cell.
    2. `csv.reader` removes the quotes and returns the row as a list of strings.
    3. So the row is **`['a,b', 'c']`** (B). A is what a naive `split(",")` gives; C ignores the quoting; D is not a list at all.
- q: "What is `json.loads(json.dumps({2: (1, 2)}))`?"
  options: ["`{2: (1, 2)}`", "`{'2': [1, 2]}`", "`{2: [1, 2]}`", "A `TypeError`"]
  answer: B
  solution: |
    1. `json.dumps` writes the dict as a JSON object. JSON keys must be strings, so the key `2` is written as `"2"`.
    2. The tuple `(1, 2)` is written as the JSON array `[1, 2]`.
    3. `json.loads` reads the object back as a dict with key `'2'` and the array as the list `[1, 2]`.
    4. So the result is **`{'2': [1, 2]}`** (B). A and C assume the types survive; D is wrong, because ints and tuples are allowed (it's sets that raise `TypeError`).
- q: "Which of these are valid JSON texts? Select all that apply."
  type: multi
  options: ["`{\"a\": [1, 2.5, null]}`", "`{'a': 1}`", "`[true, false]`", "`{\"a\": None}`", "`\"just a string\"`"]
  answer: [A, C, E]
  solution: |
    1. A: double-quoted key, an array of numbers and `null`. Valid.
    2. B: single quotes are not allowed in JSON. Invalid.
    3. C: an array of the JSON booleans, which are lower case. Valid.
    4. D: `None` is Python; JSON spells it `null`. Invalid.
    5. E: a JSON text may be any single value, including a string. Valid.
    6. So the valid ones are **A, C and E**.
- q: "A `DictReader` row is `{'name': 'Sam', 'score': '78'}`. What does `row['score'] * 2` give?"
  options: ["`156`", "`'7878'`", "`'156'`", "A `TypeError`"]
  answer: B
  solution: |
    1. CSV cells are always strings, so `row['score']` is the string `'78'`.
    2. Multiplying a string by an int repeats it: `'78' * 2` is `'7878'`.
    3. So the answer is **B**. A needs `int(row['score']) * 2` first; C would need the number converted back to text; D is wrong because `str * int` is allowed (it's `str + int` that fails).
:::

## Exercises

As in lesson 3, the tests make their own files in a practice folder.

:::exercise [easy] Pretty JSON
Write `pretty(value)` that returns the JSON text of `value`, indented by 2 spaces, with
keys sorted, and with non-English letters kept as they are (not as `\u` escapes).

```python starter
import json

def pretty(value):
    # your code here
    pass
```

```python tests
assert pretty({"b": 1, "a": "é"}) == '{\n  "a": "é",\n  "b": 1\n}', pretty({"b": 1, "a": "é"})
assert pretty([1, None, True]) == "[\n  1,\n  null,\n  true\n]"
assert pretty("x") == '"x"'
```

:::solution
```python
import json

def pretty(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False)
```
Three keyword arguments do all the work: `indent=2` for layout, `sort_keys=True` for a
stable key order, and `ensure_ascii=False` so that `é` is written as itself. Note how
`None` and `True` become `null` and `true`, and a plain string becomes a quoted JSON string.
:::
:::

:::exercise [easy] Total a column
Write `column_total(path, column)` that returns the sum of a numeric column of a CSV file
with a header row, as a `float`.

```python starter
import csv

def column_total(path, column):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
with open("sales.csv", "w", encoding="utf-8", newline="") as f:
    f.write('region,amount\n"North, upper",10.5\nSouth,20\nEast,0.25\n')
assert column_total("sales.csv", "amount") == 30.75, column_total("sales.csv", "amount")
with open("none.csv", "w", encoding="utf-8", newline="") as f:
    f.write("region,amount\n")
assert column_total("none.csv", "amount") == 0.0
```

:::solution
```python
import csv

def column_total(path, column):
    total = 0.0
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            total += float(row[column])
    return total
```
`DictReader` lets us find the column by name, and handles the quoted region containing a
comma, which would have shifted the columns with a naive `split`. Each cell is text, so
`float` converts it before adding. Starting from `0.0` makes the empty file give `0.0`.
:::
:::

:::exercise [medium] Typed rows
CSV loses types. Write `load_typed(path, types)` that reads a CSV with a header and returns
a list of dicts, converting each column with the function given for it in the dict
`types` (for example `{"age": int, "height": float}`). Columns not in `types` stay strings.
An **empty** cell becomes `None` whatever its column.

```python starter
import csv

def load_typed(path, types):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
with open("people.csv", "w", encoding="utf-8", newline="") as f:
    f.write("name,age,height\nAmina,30,1.62\nSam,,1.80\nLin,41,\n")
rows = load_typed("people.csv", {"age": int, "height": float})
assert rows == [
    {"name": "Amina", "age": 30, "height": 1.62},
    {"name": "Sam", "age": None, "height": 1.8},
    {"name": "Lin", "age": 41, "height": None},
], rows
```

:::hint
Functions are values, so `types.get(column, str)` gives you the right converter, or `str`
when the column has none. Build each new row with a dict comprehension over
`row.items()`.
:::

:::solution
```python
import csv

def load_typed(path, types):
    result = []
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            result.append({
                col: (None if cell == "" else types.get(col, str)(cell))
                for col, cell in row.items()
            })
    return result
```
`types.get(col, str)` returns a *function*: `int`, `float`, or `str` as the default, and
we call it on the cell. Passing functions around like this is a powerful idea you met
with `key=` in sorting. Testing for `""` first matters, because `int("")` would raise a
`ValueError`: missing values are common in real data, and `None` is the honest way to
represent them.
:::
:::

:::exercise [medium] Save and load a set
JSON can't store sets. Write `save_tags(path, tags)` that saves a dict mapping names to
**sets** of tags as JSON (each set as a **sorted** list, so the file is stable), and
`load_tags(path)` that loads it back as a dict of sets.

```python starter
import json

def save_tags(path, tags):
    # your code here
    pass

def load_tags(path):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
tags = {"Amina": {"friend", "work"}, "Sam": set(), "Lin": {"family"}}
save_tags("tags.json", tags)
with open("tags.json", encoding="utf-8") as f:
    raw = json.load(f)
assert raw["Amina"] == ["friend", "work"], "sets must be saved as sorted lists"
assert load_tags("tags.json") == tags
```

:::hint
Convert on the way out and on the way in: a dict comprehension with `sorted(s)` before
`json.dump`, and one with `set(lst)` after `json.load`.
:::

:::solution
```python
import json

def save_tags(path, tags):
    plain = {name: sorted(s) for name, s in tags.items()}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plain, f, indent=2)

def load_tags(path):
    with open(path, encoding="utf-8") as f:
        plain = json.load(f)
    return {name: set(lst) for name, lst in plain.items()}
```
The pattern is general: before saving, convert values JSON doesn't know into ones it
does; after loading, convert them back. `sorted` both turns a set into a list and fixes
its order, so saving the same data twice produces the same file, which matters when
files are compared or kept under version control.
:::
:::

:::exercise [hard] Flatten nested JSON
To put nested data into a CSV, each nested key becomes a column with a dotted name.
Write `flatten(d)` that turns nested dicts into one flat dict: `{"a": {"b": 1}, "c": 2}`
becomes `{"a.b": 1, "c": 2}`. Lists are left as they are (they're values, not dicts).
Then write `unflatten(flat)` that reverses it.

```python starter
def flatten(d, prefix=""):
    # your code here
    pass

def unflatten(flat):
    # your code here
    pass
```

```python tests
nested = {"name": "Amina", "address": {"city": "Jeddah", "geo": {"lat": 21.5, "lon": 39.2}},
          "phones": ["1", "2"], "empty": {}}
flat = flatten(nested)
assert flat == {"name": "Amina", "address.city": "Jeddah", "address.geo.lat": 21.5,
                "address.geo.lon": 39.2, "phones": ["1", "2"]}, flat
assert unflatten(flat) == {"name": "Amina", "address": {"city": "Jeddah", "geo": {"lat": 21.5, "lon": 39.2}},
                           "phones": ["1", "2"]}
assert flatten({}) == {} and unflatten({}) == {}
```

:::hint
`flatten` is naturally **recursive** (from *Recursion*): for each key, if the value is a
dict, flatten it with the prefix `prefix + key + "."` and merge the result in; otherwise
store it under `prefix + key`. For `unflatten`, split each key on `"."` and walk down,
creating dicts with `setdefault(part, {})` for every part but the last.
:::

:::solution
```python
def flatten(d, prefix=""):
    flat = {}
    for key, value in d.items():
        if isinstance(value, dict):
            flat.update(flatten(value, prefix + key + "."))
        else:
            flat[prefix + key] = value
    return flat

def unflatten(flat):
    nested = {}
    for dotted, value in flat.items():
        parts = dotted.split(".")
        node = nested
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    return nested
```
The recursion matches the shape of the data: a dict inside a dict is flattened by the same
function with a longer prefix. An empty nested dict produces no keys at all, which is why
`"empty"` disappears: flattening loses information in that one case, and the round trip is
exact for everything else. In `unflatten`, `setdefault(part, {})` returns the existing
inner dict or creates and returns a new one, so `node` walks down a level at a time. (A
key that itself contains a dot would confuse both functions; real tools let you choose
the separator for that reason.)
:::
:::

:::exercise [hard] CSV to grouped JSON
Write `group_csv(csv_path, json_path, key)` that reads a CSV with a header and writes a JSON
object mapping each distinct value of column `key` to the list of its rows (as dicts,
**without** the `key` column), in file order. Write the JSON with `indent=2`. Return the
number of groups.

```python starter
import csv, json

def group_csv(csv_path, json_path, key):
    # your code here
    pass
```

```python tests
import os, tempfile
os.chdir(tempfile.mkdtemp())
with open("pets.csv", "w", encoding="utf-8", newline="") as f:
    f.write("owner,pet,age\nAmina,cat,3\nSam,dog,5\nAmina,fish,1\n")
assert group_csv("pets.csv", "pets.json", "owner") == 2
with open("pets.json", encoding="utf-8") as f:
    data = json.load(f)
assert data == {"Amina": [{"pet": "cat", "age": "3"}, {"pet": "fish", "age": "1"}],
                "Sam": [{"pet": "dog", "age": "5"}]}, data
assert list(data) == ["Amina", "Sam"], "groups in order of first appearance"
```

:::hint
`groups.setdefault(row[key], [])` gives the list for a group, creating it the first time.
Build the row without the key column with a dict comprehension that skips `key`.
:::

:::solution
```python
import csv, json

def group_csv(csv_path, json_path, key):
    groups = {}
    with open(csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rest = {col: cell for col, cell in row.items() if col != key}
            groups.setdefault(row[key], []).append(rest)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(groups, f, indent=2, ensure_ascii=False)
    return len(groups)
```
This is the **grouping pattern** from *Dictionaries*, applied to file data:
`setdefault` makes a group's list on first sight, and `append` adds to it. Dicts keep their
insertion order, and so does `json.dump`, so groups appear in the order their first row
appeared. The keys here are already strings (CSV cells), so the JSON round trip gives back
exactly the same dict.
:::
:::

:::summary
- CSV is a table as text; quoted cells may contain commas, quotes and new lines, so always use the `csv` module rather than `split(",")`.
- Open CSV files with `newline=""` and `encoding="utf-8"`. `csv.reader`/`csv.writer` work with lists; `DictReader`/`DictWriter` work with dicts keyed by the header, which is clearer and more robust.
- Every CSV cell is a string: convert with `int`, `float`, and decide what an empty cell means.
- JSON stores nested data: objects, arrays, strings, numbers, `true`/`false`, `null`, mapping to dict, list, str, int/float, bool, `None`.
- `dumps`/`loads` work with strings, `dump`/`load` with files. Use `indent=2`, and `ensure_ascii=False` for readable non-English text.
- In a round trip, keys become strings and tuples become lists; sets can't be saved directly. Invalid JSON text raises `json.JSONDecodeError`.
- Use CSV for flat tables people open in spreadsheets, JSON for nested data and a program's saved state.
:::
