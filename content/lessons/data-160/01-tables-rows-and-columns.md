---
title: "Tables, rows and columns"
minutes: 50
objectives:
  - "Name the parts of a table: rows (observations), columns (variables), cells, header and shape"
  - "Classify a variable as numerical (continuous or discrete) or categorical (nominal or ordinal)"
  - "Recognise tidy data and reshape a wide table into a long, tidy one"
  - "Store a table in plain Python as a list of rows or a dictionary of columns, and read one from CSV text"
---

A weather station records the temperature every hour: that is 8,760 readings a year.
A small shop records every sale: a few hundred a day. A hospital records every patient's
blood pressure at every visit. Someone then asks a simple question: *which month was the
warmest?*, *which product sells best on Fridays?*, *is the new treatment working?* Every
one of these questions is answered from a **table**. Before you reach for any tool, you
need a clear picture of what a table *is*, how to tell a well-organised table from a
messy one, and how to hold one in Python. That is this lesson. The next four lessons
build on it with pandas and matplotlib.

## The anatomy of a table

Here is a small table of measurements from four weather stations:

```text
            columns (variables)
      ┌──────────┬────────────┬──────────┬─────────┐
      │ station  │ date       │ temp_c   │ sky     │   <- header
      ├──────────┼────────────┼──────────┼─────────┤
row → │ Jeddah   │ 2026-07-01 │ 34.1     │ clear   │
row → │ Jeddah   │ 2026-07-02 │ 35.0     │ clear   │
row → │ Dublin   │ 2026-07-01 │ 17.2     │ cloudy  │
row → │ Dublin   │ 2026-07-02 │ 15.9     │ rain    │
      └──────────┴────────────┴──────────┴─────────┘
```

* A **row** (also called a **record** or **observation**) describes one thing that was
  measured: here, one station on one day.
* A **column** (also called a **field** or **variable**) holds one kind of measurement
  for every row: every row has a `temp_c`.
* A **cell** is one value: the `temp_c` of Dublin on 2 July is `15.9`.
* The **header** is the first line, giving each column its name.
* The **shape** of a table is its number of rows and columns, written rows × columns.
  This table's shape is 4 × 4. (The header is not a row of data.)

The most important question to ask about any table is: **what does one row stand for?**
This is called the **unit of observation**. Here it is "one station on one day". In a
shop's sales table it might be "one item sold", or "one receipt", or "one product on one
day", and each choice gives a different table that answers different questions. If you
cannot say in one sentence what a row is, you will make mistakes later when you count
and average.

## Kinds of variables

Not every column holding digits is a number you can do arithmetic with. Statisticians
sort variables into a few kinds, and the kind tells you which summaries make sense.

| Kind | Meaning | Examples | Sensible summaries |
|---|---|---|---|
| **Continuous** numerical | any value in a range | temperature, height, price | mean, median, min, max, spread |
| **Discrete** numerical | whole-number counts | number of children, items sold | as above, plus counts of each value |
| **Nominal** categorical | labels with no order | city, colour, blood type | counts, most common value |
| **Ordinal** categorical | labels with an order | small < medium < large; survey "agree" scale | counts, median, min, max |

Three other kinds of column turn up in almost every real table:

* **Identifiers**: a student number, an order number, a postcode. They are often made of
  digits, but the mean of 1,000 student numbers means nothing. Treat them as labels.
* **Dates and times**: they have an order and a difference (two dates are 3 days apart),
  so they behave partly like numbers.
* **Free text**: a comment box, a product description. You usually clean or categorise
  it before you can summarise it.

:::tip The arithmetic test
To decide whether a column is truly numerical, ask: *does adding two values give a
meaningful answer?* Two temperatures differ by 3 degrees: meaningful. Two phone numbers
added together: meaningless, so phone numbers are identifiers, even though they are
digits.
:::

## Tidy data

The same information can be laid out in many ways. Here are exam marks in a layout you
will often meet in spreadsheets:

```text
 student │ maths │ physics │ chemistry
─────────┼───────┼─────────┼──────────
 Amal    │ 78    │ 85      │ 62
 Ben     │ 91    │ 70      │ 88
```

This is a **wide** table: one variable (the subject) is spread across the column
headers. It looks compact, but try answering "what is the average mark in each
subject?" or "add a fourth subject": you have to change the *shape* of the table, not
just add rows. Here is the same data as a **long** table:

```text
 student │ subject   │ mark
─────────┼───────────┼─────
 Amal    │ maths     │ 78
 Amal    │ physics   │ 85
 Amal    │ chemistry │ 62
 Ben     │ maths     │ 91
 Ben     │ physics   │ 70
 Ben     │ chemistry │ 88
```

The long table is **tidy**. The statistician Hadley Wickham, in his 2014 paper *Tidy
Data*, gave three rules:

1. Each **variable** is a column.
2. Each **observation** is a row.
3. Each type of observational unit is a table.

In the wide table, "subject" is a variable but it has no column; its values (`maths`,
`physics`, ...) are hiding in the header. In the long table, the unit of observation is
"one student in one subject", and every variable (student, subject, mark) has its own
column. Tidy tables are longer, but every tool in this module (filter, group, plot)
works on them directly. Wide tables are good for *displaying* results to people; tidy
tables are good for *computing*.

Other common kinds of untidiness break the same rules: two values in one cell
(`"17.2C/63F"`), one variable split over two columns (`first_half_sales`,
`second_half_sales`), or several unrelated things in one table (students' home
addresses repeated on every exam row).

## Tables in plain Python

You already know enough Python to hold a table. There are two natural ways.

**A list of rows**, each row a dictionary from column name to value. This is
**row-oriented**: it is easy to add a record or loop over records.

**A dictionary of columns**, each column a list. This is **column-oriented**: it is easy
to work on one whole variable at once.

```python run
# Row-oriented: a list of dictionaries
rows = [
    {"station": "Jeddah", "date": "2026-07-01", "temp_c": 34.1, "sky": "clear"},
    {"station": "Jeddah", "date": "2026-07-02", "temp_c": 35.0, "sky": "clear"},
    {"station": "Dublin", "date": "2026-07-01", "temp_c": 17.2, "sky": "cloudy"},
    {"station": "Dublin", "date": "2026-07-02", "temp_c": 15.9, "sky": "rain"},
]
print("Number of rows:", len(rows))
print("Columns:", list(rows[0].keys()))
print("Third row:", rows[2])

# Column-oriented: a dictionary of lists
columns = {name: [row[name] for row in rows] for name in rows[0]}
print("temp_c column:", columns["temp_c"])
print("Mean temperature:", round(sum(columns["temp_c"]) / len(columns["temp_c"]), 2))
```

Notice how the dictionary comprehension turns rows into columns: for each column name,
collect that field from every row. Filtering, on the other hand, is natural with rows:

```python run
rows = [
    {"station": "Jeddah", "date": "2026-07-01", "temp_c": 34.1, "sky": "clear"},
    {"station": "Jeddah", "date": "2026-07-02", "temp_c": 35.0, "sky": "clear"},
    {"station": "Dublin", "date": "2026-07-01", "temp_c": 17.2, "sky": "cloudy"},
    {"station": "Dublin", "date": "2026-07-02", "temp_c": 15.9, "sky": "rain"},
]
warm = [r for r in rows if r["temp_c"] > 20]
print("Warm readings:", len(warm))
for r in warm:
    print(f"  {r['station']:<8} {r['date']}  {r['temp_c']:5.1f} °C")
```

pandas, which you meet in the next lesson, stores tables column by column (because
computers process a column of numbers of the same type very fast), but lets you think
in rows when you want to.

## Reading a table from CSV text

The most common file format for tables is **CSV** (comma-separated values): plain text,
one row per line, values separated by commas, usually with a header line first. You met
the `csv` module in the module *Strings, files and errors*. To keep everything on this
page, we put the file's text in a string and wrap it in `io.StringIO`, which makes a
string behave like an open file. On your own computer you would write
`open("weather.csv", newline="")` instead.

```python run
import csv
import io

text = """station,date,temp_c,sky
Jeddah,2026-07-01,34.1,clear
Jeddah,2026-07-02,35.0,clear
Dublin,2026-07-01,17.2,cloudy
Dublin,2026-07-02,,rain
"""

rows = list(csv.DictReader(io.StringIO(text)))
print(rows[0])
print(type(rows[0]["temp_c"]))     # everything read from CSV is a string!
```

Two things to notice. First, **every value comes back as a string**: CSV is just text,
and it has no idea that `34.1` is a number. You must convert. Second, Dublin's
temperature on 2 July is **missing**: the file has two commas in a row, so the value is
the empty string `""`. A real table almost always has missing values, and you must
decide what to do with them. A good habit is to turn them into `None`:

```python run
import csv
import io

text = """station,date,temp_c,sky
Jeddah,2026-07-01,34.1,clear
Jeddah,2026-07-02,35.0,clear
Dublin,2026-07-01,17.2,cloudy
Dublin,2026-07-02,,rain
"""

def to_float(s):
    """Convert CSV text to a float, or None if the cell is empty."""
    s = s.strip()
    return float(s) if s else None

rows = []
for raw in csv.DictReader(io.StringIO(text)):
    raw["temp_c"] = to_float(raw["temp_c"])
    rows.append(raw)

temps = [r["temp_c"] for r in rows if r["temp_c"] is not None]
print("Readings:", len(rows), " with a temperature:", len(temps))
print("Mean of known temperatures:", round(sum(temps) / len(temps), 2))
```

The `csv` module also handles **quoting** for you: a value containing a comma is wrapped
in double quotes in the file, as in `"Turaif, Saudi Arabia"`. Splitting each line with
`line.split(",")` would break that value in two, which is why you should never parse CSV
by hand.

:::example Average temperature per station
**Problem.** Given the rows above (with the missing value), compute the mean temperature
for each station, ignoring missing readings.

**Plan.** This is the **grouping** pattern from the lesson on dictionaries: keep a
running total and a count per station, then divide. Skip rows whose `temp_c` is `None`.

**Solution.**

1. Make two empty dictionaries, `totals` and `counts`.
2. For each row with a known temperature, add the temperature to `totals[station]` and
   1 to `counts[station]`, using `.get(station, 0)` to start new stations at zero.
3. Divide each total by its count.

```python run
rows = [
    {"station": "Jeddah", "temp_c": 34.1},
    {"station": "Jeddah", "temp_c": 35.0},
    {"station": "Dublin", "temp_c": 17.2},
    {"station": "Dublin", "temp_c": None},
]
totals, counts = {}, {}
for r in rows:
    if r["temp_c"] is None:
        continue
    s = r["station"]
    totals[s] = totals.get(s, 0) + r["temp_c"]
    counts[s] = counts.get(s, 0) + 1

for s in totals:
    print(s, round(totals[s] / counts[s], 2))
```

**Check.** Jeddah: (34.1 + 35.0) / 2 = 34.55. Dublin has only one known reading, 17.2,
so its mean is 17.2. Had we counted the missing reading as 0, Dublin's mean would have
been 8.6: a mistake that would look like a cold snap.
:::

:::example Tidying a wide table
**Problem.** Convert the wide exam table into the long, tidy form, then compute the mean
mark per subject.

**Plan.** For every student row and every subject column, emit one new row
`{"student": ..., "subject": ..., "mark": ...}`. Then group by subject.

**Solution.**

1. Loop over the wide rows.
2. Inside, loop over every column except `student`.
3. Append a long row for each.
4. Group the long rows by `subject` with the total-and-count pattern.

```python run
wide = [
    {"student": "Amal", "maths": 78, "physics": 85, "chemistry": 62},
    {"student": "Ben",  "maths": 91, "physics": 70, "chemistry": 88},
]

long = []
for row in wide:
    for col, value in row.items():
        if col != "student":
            long.append({"student": row["student"], "subject": col, "mark": value})

for r in long:
    print(r)

totals, counts = {}, {}
for r in long:
    totals[r["subject"]] = totals.get(r["subject"], 0) + r["mark"]
    counts[r["subject"]] = counts.get(r["subject"], 0) + 1
print({s: totals[s] / counts[s] for s in totals})
```

**Check.** The wide table has 2 rows × 3 subjects, so the long table has 6 rows. Maths:
(78 + 91) / 2 = 84.5; physics 77.5; chemistry 75.0. Adding a fourth subject now needs
only new rows, not a new column.
:::

## Keys, and where plain Python starts to hurt

A **key** is a column, or a combination of columns, whose values identify each row
uniquely. In the weather table neither `station` nor `date` alone is a key (both repeat),
but the pair `(station, date)` is. Checking that a key really is unique is one of the
first things to do with a new table, because duplicated rows silently double-count:

```python run
rows = [
    ("Jeddah", "2026-07-01"), ("Jeddah", "2026-07-02"),
    ("Dublin", "2026-07-01"), ("Jeddah", "2026-07-01"),   # oops: a repeat
]
seen = set()
for key in rows:
    if key in seen:
        print("Duplicate key:", key)
    seen.add(key)
print(len(rows), "rows,", len(seen), "distinct keys")
```

You can now do real work with plain Python: read CSV, convert types, filter, group,
check keys. But look at how much code a simple "mean per group" took, and imagine a
table with a million rows and thirty columns, several missing-value conventions and
three files to combine. That is the job pandas was built for, and the next lesson shows
the same operations in one line each.

:::warning Common mistakes
1. **Comparing numbers that are still strings.** `"10" < "9"` is `True`, because strings
   compare letter by letter and `"1"` comes before `"9"`. Convert with `int` or `float`
   straight after reading.
2. **Averaging identifiers or codes.** A mean postcode or mean product number is
   meaningless. Apply the arithmetic test.
3. **Treating a missing value as zero.** An empty cell means "unknown", not "0". Counting
   it as 0 drags means down; skip it or fill it deliberately.
4. **Splitting CSV lines on commas by hand.** Quoted values like `"Turaif, Saudi Arabia"`
   contain commas. Use the `csv` module (or pandas).
5. **Counting the header as a row.** A file with 101 lines usually holds 100 rows of data.
6. **Not knowing what a row is.** If rows are "items sold", the number of rows is not the
   number of customers. State the unit of observation before you count anything.
:::

:::quiz Quick check
- q: "A table has a header line and 250 lines of data, each with 6 comma-separated values. What is its shape?"
  options: ["251 × 6", "250 × 6", "6 × 250", "250 × 7"]
  answer: B
  solution: |
    1. Shape is written rows × columns.
    2. The header names the columns; it is not a row of data, so there are 250 rows.
    3. Each row has 6 values, so 6 columns.
    4. Answer **B**. A counts the header; C swaps rows and columns; D invents a column.
- q: "Which of these variables are categorical? Select all that apply."
  type: multi
  options: ["Blood type (A, B, AB, O)", "T-shirt size (S, M, L, XL)", "Height in cm", "Number of siblings", "Country of birth"]
  answer: [A, B, E]
  solution: |
    1. Blood type is a label with no order: nominal categorical.
    2. T-shirt size is a label with an order: ordinal categorical.
    3. Height is continuous numerical.
    4. Number of siblings is a whole-number count: discrete numerical.
    5. Country of birth is nominal categorical.
    6. So the categorical ones are **A, B and E**.
- q: "A sales table has columns `shop`, `jan`, `feb`, `mar`, ..., `dec` holding monthly revenue. Why is it not tidy?"
  options: ["It has too many columns to fit on a screen", "The variable 'month' is stored in the column headers instead of in its own column", "Revenue should be stored as text", "Each shop should have its own table"]
  answer: B
  solution: |
    1. The variables are shop, month and revenue.
    2. Month has no column: its values (`jan`, `feb`, ...) are the column names. That breaks rule 1, "each variable is a column".
    3. The tidy version has columns `shop`, `month`, `revenue`, with 12 rows per shop.
    4. Answer **B**. A is about display, not tidiness; C would make arithmetic impossible; D breaks rule 3 the other way, scattering one kind of observation across many tables.
- q: "What does `print(\"10\" < \"9\")` show?"
  options: ["`True`", "`False`", "An error", "`None`"]
  answer: A
  solution: |
    1. Both values are strings, so Python compares them character by character.
    2. The first characters are `"1"` and `"9"`; `"1"` comes before `"9"`.
    3. So `"10" < "9"` is **True**, which is exactly why numbers read from a CSV must be converted before you compare them.
:::

## Exercises

:::exercise [easy] The shape of a table
Write `shape(rows)` that returns a tuple `(number_of_rows, number_of_columns)` for a
table stored as a list of dictionaries. Assume every row has the same keys. An empty
list has shape `(0, 0)`.

```python starter
def shape(rows):
    # your code here
    pass
```

```python tests
t = [{"a": 1, "b": 2, "c": 3}, {"a": 4, "b": 5, "c": 6}]
assert shape(t) == (2, 3), "two rows of three columns should give (2, 3)"
assert shape([{"x": 1}]) == (1, 1)
assert shape([]) == (0, 0), "an empty table has shape (0, 0)"
```

:::solution
```python
def shape(rows):
    if not rows:
        return (0, 0)
    return (len(rows), len(rows[0]))
```
The number of rows is the length of the list; the number of columns is the number of
keys in any row (`len` of a dictionary counts its keys). The empty table needs its own
case, because `rows[0]` would raise an `IndexError`.
:::
:::

:::exercise [easy] Pull out a column
Write `column(rows, name)` that returns the list of values in column `name`, in row
order. If a row lacks that key, use `None` for it.

```python starter
def column(rows, name):
    # your code here
    pass
```

```python tests
t = [{"city": "Riyadh", "pop": 7.0}, {"city": "Jeddah", "pop": 4.7}, {"city": "Turaif"}]
assert column(t, "city") == ["Riyadh", "Jeddah", "Turaif"]
assert column(t, "pop") == [7.0, 4.7, None], "a missing key should give None"
assert column([], "city") == []
```

:::solution
```python
def column(rows, name):
    return [row.get(name) for row in rows]
```
`dict.get(key)` returns `None` when the key is absent, instead of raising a `KeyError`
as `row[name]` would. A list comprehension keeps the row order.
:::
:::

:::exercise [medium] Rows to columns and back
Write `rows_to_columns(rows)` that turns a list of dictionaries into a dictionary of
lists, and `columns_to_rows(cols)` that does the reverse. Assume all rows have the same
keys and all columns the same length. Converting one way and then back should give the
original table.

```python starter
def rows_to_columns(rows):
    pass

def columns_to_rows(cols):
    pass
```

```python tests
rows = [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}, {"a": 3, "b": "z"}]
cols = rows_to_columns(rows)
assert cols == {"a": [1, 2, 3], "b": ["x", "y", "z"]}, f"got {cols}"
assert columns_to_rows(cols) == rows, "converting back should give the original rows"
assert rows_to_columns([]) == {}
assert columns_to_rows({"a": [], "b": []}) == []
```

:::hint
For the reverse direction, the number of rows is the length of any column. For each
position `i`, build `{name: values[i] for name, values in cols.items()}`.
:::

:::solution
```python
def rows_to_columns(rows):
    if not rows:
        return {}
    return {name: [row[name] for row in rows] for name in rows[0]}

def columns_to_rows(cols):
    if not cols:
        return []
    n = len(next(iter(cols.values())))
    return [{name: values[i] for name, values in cols.items()} for i in range(n)]
```
The first function is the comprehension from the lesson. The second uses
`next(iter(cols.values()))` to get any one column (dictionaries have no "first item"
indexing) and then builds one dictionary per position. These two layouts hold exactly
the same information, which is why pandas can store columns yet show you rows.
:::
:::

:::exercise [medium] Read and convert a CSV
Write `parse_csv(text, numeric)` that reads CSV text with a header line and returns a
list of dictionaries. Columns whose names are in the list `numeric` must be converted to
`float`; an empty cell in a numeric column becomes `None`. Other columns stay as strings
with surrounding spaces removed.

```python starter
import csv
import io

def parse_csv(text, numeric):
    pass
```

```python tests
text = """name,city,score
Amal, Jeddah ,81.5
"Lee, Jo",Dublin,
Sara,Turaif,77
"""
rows = parse_csv(text, ["score"])
assert len(rows) == 3, "three data rows (the header is not a row)"
assert rows[0] == {"name": "Amal", "city": "Jeddah", "score": 81.5}, f"got {rows[0]}"
assert rows[1]["name"] == "Lee, Jo", "a quoted value may contain a comma"
assert rows[1]["score"] is None, "an empty numeric cell should be None"
assert rows[2]["score"] == 77.0 and isinstance(rows[2]["score"], float)
```

:::hint
`csv.DictReader(io.StringIO(text))` gives one dictionary per row. Loop over its items and
decide per column whether to `strip` or convert. Remember that an empty string is falsy.
:::

:::solution
```python
import csv
import io

def parse_csv(text, numeric):
    out = []
    for raw in csv.DictReader(io.StringIO(text)):
        row = {}
        for name, value in raw.items():
            value = value.strip()
            if name in numeric:
                row[name] = float(value) if value else None
            else:
                row[name] = value
        out.append(row)
    return out
```
`DictReader` handles the header and the quoted `"Lee, Jo"`. Each value is stripped
first, so `" Jeddah "` becomes `"Jeddah"`, and numeric columns are converted, with the
empty string mapped to `None` rather than to 0, because an empty cell means unknown.
:::
:::

:::exercise [hard] Wide to long
Write `wide_to_long(rows, id_col, var_name, value_name)` that converts a wide table into
a tidy long one. Every column other than `id_col` becomes a value of the new column
`var_name`, and its cell goes in the new column `value_name`. Keep the order: all of the
first row's columns, then the second row's, and so on.

```python starter
def wide_to_long(rows, id_col, var_name, value_name):
    pass
```

```python tests
wide = [
    {"shop": "North", "jan": 10, "feb": 12},
    {"shop": "South", "jan": 7,  "feb": 9},
]
long = wide_to_long(wide, "shop", "month", "sales")
assert long == [
    {"shop": "North", "month": "jan", "sales": 10},
    {"shop": "North", "month": "feb", "sales": 12},
    {"shop": "South", "month": "jan", "sales": 7},
    {"shop": "South", "month": "feb", "sales": 9},
], f"got {long}"
assert wide_to_long([], "shop", "month", "sales") == []
assert len(wide_to_long([{"id": 1, "a": 0, "b": 0, "c": 0}], "id", "k", "v")) == 3
```

:::hint
Two nested loops: over rows, and over `row.items()`. Skip the identifier column. Each
new row is a dictionary with three keys, built with the *names* you were given rather
than fixed strings.
:::

:::solution
```python
def wide_to_long(rows, id_col, var_name, value_name):
    long = []
    for row in rows:
        for col, value in row.items():
            if col == id_col:
                continue
            long.append({id_col: row[id_col], var_name: col, value_name: value})
    return long
```
A wide table with $r$ rows and $c$ value columns becomes a long table with $r \times c$
rows. The new column names come from the arguments, so the same function tidies any wide
table. pandas calls this operation `melt`.
:::
:::

:::exercise [hard] Group means with missing values
Write `group_mean(rows, key, value)` that returns a dictionary mapping each distinct
value of column `key` to the mean of column `value` in that group, **ignoring** rows
where `value` is `None`. A group whose values are all `None` maps to `None`. Round each
mean to 2 decimal places.

```python starter
def group_mean(rows, key, value):
    pass
```

```python tests
rows = [
    {"team": "red", "score": 10}, {"team": "blue", "score": 4},
    {"team": "red", "score": None}, {"team": "red", "score": 5},
    {"team": "green", "score": None},
]
got = group_mean(rows, "team", "score")
assert got["red"] == 7.5, "red: (10 + 5) / 2, the None is ignored"
assert got["blue"] == 4.0
assert got["green"] is None, "a group with no known values should be None"
assert set(got) == {"red", "blue", "green"}, "every group should appear"
assert group_mean([], "team", "score") == {}
```

:::hint
Make sure every group appears, even one with no known values: set `totals.setdefault(k, 0)`
and `counts.setdefault(k, 0)` for every row *before* deciding whether to skip it.
:::

:::solution
```python
def group_mean(rows, key, value):
    totals, counts = {}, {}
    for r in rows:
        k = r[key]
        totals.setdefault(k, 0)
        counts.setdefault(k, 0)
        if r[value] is None:
            continue
        totals[k] += r[value]
        counts[k] += 1
    return {k: (round(totals[k] / counts[k], 2) if counts[k] else None) for k in totals}
```
Registering the group before the `None` check is what keeps `green` in the result. The
final comprehension avoids dividing by zero. This is exactly what pandas does with
`df.groupby("team")["score"].mean()`: missing values are skipped, and an all-missing
group gives a missing mean.
:::
:::

:::exercise [medium] Find duplicate keys
Write `duplicate_keys(rows, key_cols)` that returns a sorted list of the key tuples that
appear more than once, where a row's key is the tuple of its values in the columns
`key_cols` (a list of names). Each duplicate key appears once in the result.

```python starter
def duplicate_keys(rows, key_cols):
    pass
```

```python tests
rows = [
    {"station": "A", "date": "d1", "t": 1}, {"station": "A", "date": "d2", "t": 2},
    {"station": "B", "date": "d1", "t": 3}, {"station": "A", "date": "d1", "t": 4},
    {"station": "A", "date": "d1", "t": 5}, {"station": "B", "date": "d2", "t": 6},
]
assert duplicate_keys(rows, ["station", "date"]) == [("A", "d1")], f"got {duplicate_keys(rows, ['station', 'date'])}"
assert duplicate_keys(rows, ["station"]) == [("A",), ("B",)]
assert duplicate_keys(rows, ["t"]) == []
```

:::solution
```python
def duplicate_keys(rows, key_cols):
    counts = {}
    for r in rows:
        k = tuple(r[c] for c in key_cols)
        counts[k] = counts.get(k, 0) + 1
    return sorted(k for k, n in counts.items() if n > 1)
```
Tuples are hashable, so they can be dictionary keys, even when they combine several
columns. Counting first and then keeping counts above 1 reports each duplicate key once,
however many times it repeats (`("A", "d1")` appears three times).
:::
:::

:::summary
- A table's **rows** are observations and its **columns** are variables; its **shape** is rows × columns. Always know the **unit of observation**: what one row stands for.
- Variables are **numerical** (continuous or discrete) or **categorical** (nominal or ordinal); identifiers, dates and free text need their own care. Only do arithmetic where adding two values means something.
- **Tidy data**: each variable a column, each observation a row, each kind of observation its own table. Wide tables are for display; long, tidy tables are for computing.
- In plain Python a table is a **list of rows** (dictionaries) or a **dictionary of columns** (lists); the two hold the same information.
- CSV values are always read as **strings**; convert them, and turn empty cells into `None`, never 0. Use the `csv` module, never `split(",")`.
- A **key** identifies each row uniquely; check it, because duplicates silently double-count.
:::
