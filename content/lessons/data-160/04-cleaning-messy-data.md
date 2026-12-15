---
title: "Cleaning messy data"
minutes: 65
objectives:
  - "Inspect a new table systematically for missing values, bad types, inconsistent labels, impossible values and duplicates"
  - "Detect, count, drop and fill missing values, and explain how each choice changes the results"
  - "Standardise text, convert numbers stored as text and parse dates with pandas"
  - "Write a reusable cleaning function that leaves the raw data untouched and checks its own output"
---

Here is a sentence data scientists repeat so often it has become a cliché: *most of the
work is cleaning the data*. It is a cliché because it is true. Real tables are typed by
tired people, exported from old systems and merged from sources that disagree. A city is
`Jeddah`, `jeddah `, `JEDDAH` and `Jedda`; a price is `1,200.50` or `SAR 45` or `n/a`; a
rating of 9 appears on a scale from 1 to 5. Feed that to `groupby` and you get four
Jeddahs, a price column made of text and averages that are quietly wrong. This lesson
teaches you to find these problems systematically and fix them in a way you can repeat,
check and explain.

Our example is a small, invented export of online orders with typical problems:

```python run
import io
import pandas as pd

raw_text = """order_id,date,customer,city,amount,rating
1001,2026-03-02, Amal Hassan ,Jeddah,"1,200.50",5
1002,2026-03-02,ben o'neill,jeddah ,85.00,4
1003,2026-03-03,Sara Ali,JEDDAH,n/a,
1004,2026-03-03,Lee Jo,Riyadh,240,3
1005,2026-03-04,Omar Said,Riyadh ,-15,4
1006,2026-03-04,Nora K,Thuwal,99.90,9
1004,2026-03-03,Lee Jo,Riyadh,240,3
1007,2026-13-05,Hana M,Jedda,60,5
1008,2026-03-06,Yusuf,thuwal,SAR 45,2
"""
raw = pd.read_csv(io.StringIO(raw_text), na_values=["n/a"])
print(raw)
```

Look before you read on. How many problems can you spot? There are at least eight.

## A first look: the inspection checklist

Do not start fixing things at random. Run the same short checklist on every new table,
and write down what you find:

| Check | Code | Looks for |
|---|---|---|
| Size and first rows | `df.shape`, `df.head()` | did the whole file load? do the columns line up? |
| Types and gaps | `df.info()` | numbers read as text; how many values are missing |
| Missing per column | `df.isna().sum()` | where the gaps are |
| Labels in each category | `df["col"].value_counts()` | spelling and case variants |
| Ranges | `df.describe()` | impossible values: negative prices, ages of 250 |
| Duplicates | `df.duplicated().sum()` | repeated rows or keys |

```python run
import io
import pandas as pd

raw_text = """order_id,date,customer,city,amount,rating
1001,2026-03-02, Amal Hassan ,Jeddah,"1,200.50",5
1002,2026-03-02,ben o'neill,jeddah ,85.00,4
1003,2026-03-03,Sara Ali,JEDDAH,n/a,
1004,2026-03-03,Lee Jo,Riyadh,240,3
1005,2026-03-04,Omar Said,Riyadh ,-15,4
1006,2026-03-04,Nora K,Thuwal,99.90,9
1004,2026-03-03,Lee Jo,Riyadh,240,3
1007,2026-13-05,Hana M,Jedda,60,5
1008,2026-03-06,Yusuf,thuwal,SAR 45,2
"""
raw = pd.read_csv(io.StringIO(raw_text), na_values=["n/a"])
raw.info()
print()
print("Missing per column:")
print(raw.isna().sum())
print()
print(raw["city"].value_counts())
print()
print("Rating range:", raw["rating"].min(), "to", raw["rating"].max())
print("Fully duplicated rows:", raw.duplicated().sum())
print("Repeated order_ids:", raw["order_id"].duplicated().sum())
```

The checklist finds everything:

1. `amount` has a text dtype, not a number, because of `"1,200.50"` and `"SAR 45"`.
2. `date` is text too, and one date has month 13.
3. `city` has eight different spellings of three cities, including stray spaces.
4. `customer` names have stray spaces and inconsistent capitals.
5. One `amount` is missing and one is negative.
6. One rating is missing and one is 9, outside the 1 to 5 scale.
7. Order 1004 appears twice.

Note the `na_values=["n/a"]` argument. By default `read_csv` already treats empty cells and a
handful of standard spellings (`NA`, `N/A`, `n/a`, `NaN`, `null` and a few others) as missing,
so here the argument only makes the intent plain to the next reader. Anything else that people
type to mean "unknown", such as `-`, `unknown` or `999`, you must list yourself; otherwise it
stays a string and forces the whole column to be text.

## Missing values

pandas marks a missing number as **`NaN`** ("not a number", a special floating-point
value) and a missing date as **`NaT`** ("not a time"). `isna()` and `notna()` detect
them. Never test with `==`: by the rules of floating-point arithmetic, `NaN` is not equal
to anything, not even to itself.

```python run
import numpy as np
import pandas as pd

s = pd.Series([4.0, np.nan, 5.0, np.nan, 3.0])
print("NaN == NaN is", np.nan == np.nan)        # False!
print("Missing:", s.isna().sum(), " present:", s.notna().sum())
print("mean skipping NaN:", s.mean())
print("mean if NaN were 0:", s.fillna(0).mean())
print("rows left after dropna:", len(s.dropna()))
print(pd.Series([1, 2, None]).dtype)            # an int column with a gap becomes float
```

There are three things you can do with a missing value, and each changes your results:

* **Leave it.** pandas's summaries skip `NaN`, so the mean above is 4.0, computed over
  the three known values. This is usually the honest default. Report how many values
  each statistic was computed from.
* **Drop the row**: `df.dropna(subset=["amount"])`. Fine when only a few rows are
  affected *and* the gaps are random. But if, say, the missing incomes in a survey are
  mostly high earners who declined to answer, dropping them biases every average.
* **Fill it in** (**imputation**): `df["x"].fillna(value)`. Filling with 0 is almost
  always wrong for measurements: the mean above drops from 4.0 to 2.4. Filling with the
  median, or the median of the row's group, keeps averages sensible but makes the data
  look more certain than it is. If you impute, add a column recording which values you
  filled.

:::important Missing is information
Ask *why* a value is missing before deciding what to do. "The sensor was switched off"
(drop or leave), "the customer did not rate the order" (leave: "no rating" is not a
rating of zero), "the form did not ask this question until March" (the gap has a pattern
you must report). The decision belongs in your write-up, not only in your code.
:::

## Fixing text: whitespace, case and spelling

Text columns need three repairs, in this order:

1. **Strip** surrounding whitespace: `.str.strip()`.
2. **Normalise case**: `.str.lower()`, `.str.upper()` or `.str.title()` (capitalise
   each word).
3. **Map synonyms and typos** to one spelling: `.replace({"Jedda": "Jeddah"})`.

```python run
import pandas as pd

city = pd.Series(["Jeddah", "jeddah ", "JEDDAH", "Riyadh", "Riyadh ", "Thuwal", "Jedda", "thuwal"])
print("Before:", city.nunique(), "distinct values")

clean = city.str.strip().str.title()
print("After strip + title:", sorted(clean.unique()))

clean = clean.replace({"Jedda": "Jeddah"})
print("After mapping typos:", clean.value_counts().to_dict())

names = pd.Series([" Amal Hassan ", "ben o'neill", "SARA ALI"])
print(list(names.str.strip().str.title()))
```

After stripping and normalising case, `value_counts()` shows the remaining variants
side by side, which is how you find typos like `Jedda`. With hundreds of categories, sort
the distinct values and read them: variants usually sit next to each other.

`.replace(dict)` replaces **whole values** only; values not in the dictionary are left
alone. To replace a **part** of each string, use `.str.replace(old, new, regex=False)`,
which you need next.

## Numbers stored as text

A single non-numeric entry turns a whole column into text. The fix is to remove the
decoration (currency symbols, thousands separators, units, spaces) and then convert with
**`pd.to_numeric(..., errors="coerce")`**, which turns anything still unconvertible into
`NaN` instead of crashing:

```python run
import pandas as pd

amount = pd.Series(["1,200.50", "85.00", None, "240", "-15", "99.90", "60", "SAR 45"])
cleaned = (amount.str.replace("SAR", "", regex=False)
                 .str.replace(",", "", regex=False)
                 .str.strip())
numbers = pd.to_numeric(cleaned, errors="coerce")
print(numbers)
print("dtype:", numbers.dtype, " total:", numbers.sum())
```

Writing `regex=False` says "treat the pattern as plain text". Some characters, such as
`.`, `$` and `(`, have special meanings in **regular expressions** (a pattern language
for text), so being explicit avoids surprises.

Once a column is numeric, check its **range**. A negative order amount, a rating of 9 on a
1 to 5 scale and an age of 250 are **impossible values**: they cannot be right, so they
must be fixed at the source or marked missing. `Series.where(condition)` keeps the values
where the condition holds and puts `NaN` everywhere else:

```python run
import pandas as pd

rating = pd.Series([5, 4, None, 3, 4, 9, 5, 2])
valid = rating.where(rating.between(1, 5))
print(valid.tolist())
print("Mean before:", round(rating.mean(), 2), " after:", round(valid.mean(), 2))
```

Be careful to separate *impossible* from merely *unusual*. A single 1,200.50 order among
orders of about 100 is an **outlier**, but it may be perfectly real: a big customer. Never
delete a value just because it is far from the others. Investigate it, and if it stays,
consider reporting the median (which outliers barely move) alongside the mean.

:::example Cleaning a price column
**Problem.** A column of prices arrives as `["SAR 1,050", " 99.5", "free", "12,000.00",
"75 SAR", "-3"]`. Convert it to numbers. Treat `"free"` as 0 (it is a real price of
zero, not an unknown one) and negative prices as missing.

**Plan.** Handle the special word first, then strip decoration, then convert, then apply
the range rule. Print the intermediate results to check each step.

**Solution.**

1. Strip spaces and lower-case, so `"free"`, `"Free "` and `"FREE"` all match.
2. Replace the whole value `"free"` by `"0"`.
3. Remove `"sar"` and `","`, then strip again.
4. Convert with `to_numeric(errors="coerce")`.
5. Keep only values `>= 0`.

```python run
import pandas as pd

price = pd.Series(["SAR 1,050", " 99.5", "free", "12,000.00", "75 SAR", "-3"])
step = price.str.strip().str.lower().replace({"free": "0"})
step = step.str.replace("sar", "", regex=False).str.replace(",", "", regex=False).str.strip()
print(step.tolist())
value = pd.to_numeric(step, errors="coerce")
value = value.where(value >= 0)
print(value.tolist())
```

**Check.** The results are 1050, 99.5, 0, 12000, 75 and `NaN`: six inputs, six outputs,
in the same order, all numeric. The currency could appear before *or* after the number,
which is why we removed it rather than slicing off the first four characters. Deciding
that `"free"` means 0 but `-3` means unknown is a judgement; write it down.
:::

## Dates

Dates stored as text sort and compare as text, and you cannot ask for their month or
weekday. **`pd.to_datetime`** converts them. Always pass the **`format`** you expect:
without it pandas guesses, and `03/04/2026` means 3 April in most of the world but
March 4 in the United States. Format codes include `%Y` (four-digit year), `%m` (month),
`%d` (day), `%H` and `%M` (hour and minute). Add `errors="coerce"` to turn invalid dates
into `NaT`:

```python run
import pandas as pd

d = pd.Series(["2026-03-02", "2026-03-04", "2026-13-05", "2026-03-06"])
dates = pd.to_datetime(d, format="%Y-%m-%d", errors="coerce")
print(dates)
print()
print("Weekdays:", dates.dt.day_name().tolist())
print("Months:", dates.dt.month.tolist())
print("Days between first and last:", (dates.max() - dates.min()).days)
```

The **`.dt` accessor** works like `.str`: `.dt.year`, `.dt.month`, `.dt.day`,
`.dt.day_name()` and so on, for every value at once. Subtracting two dates gives a
**timedelta** (a length of time). Real datetime columns also sort correctly, which is
the proper fix for the `Mon`/`Tue`/`Wed` alphabetical-order problem of the last lesson.

## Duplicates and a reusable cleaning pipeline

`df.duplicated()` marks rows that repeat an earlier row exactly; `drop_duplicates()`
removes them. Often the question is not "is the whole row repeated?" but "is the **key**
repeated?". Pass `subset=` to compare only some columns, and `keep="first"` or
`keep="last"` to choose which copy survives. An order exported twice is a true duplicate;
two different orders by the same customer on the same day are not. Decide which columns
make a row unique before you drop anything.

Now put everything together. The professional habits are:

* **Never edit the raw data.** Read it, and produce a *new* cleaned table. You can always
  rerun the cleaning; you cannot un-delete a value.
* **Clean in a function**, so the same steps run identically on next month's file.
* **Check the result with `assert`s.** These are tests for your data: types, ranges,
  uniqueness. If next month's file breaks an assumption, you find out at once.

:::example A cleaning pipeline for the orders
**Problem.** Clean the orders table: drop the duplicated row, tidy names and cities, make
`amount` numeric and non-negative, keep ratings in 1 to 5, parse dates. Then report
orders, revenue and average rating per city.

**Plan.** One function, `clean_orders(raw)`, that works on a copy and ends with
assertions. Then a `groupby` with named aggregation.

**Solution.**

```python run
import io
import pandas as pd

raw_text = """order_id,date,customer,city,amount,rating
1001,2026-03-02, Amal Hassan ,Jeddah,"1,200.50",5
1002,2026-03-02,ben o'neill,jeddah ,85.00,4
1003,2026-03-03,Sara Ali,JEDDAH,n/a,
1004,2026-03-03,Lee Jo,Riyadh,240,3
1005,2026-03-04,Omar Said,Riyadh ,-15,4
1006,2026-03-04,Nora K,Thuwal,99.90,9
1004,2026-03-03,Lee Jo,Riyadh,240,3
1007,2026-13-05,Hana M,Jedda,60,5
1008,2026-03-06,Yusuf,thuwal,SAR 45,2
"""
CITY_FIXES = {"Jedda": "Jeddah"}

def clean_orders(raw):
    df = raw.drop_duplicates().copy()
    df["customer"] = df["customer"].str.strip().str.title()
    df["city"] = df["city"].str.strip().str.title().replace(CITY_FIXES)
    amount = (df["amount"].astype("string")
                .str.replace("SAR", "", regex=False)
                .str.replace(",", "", regex=False)
                .str.strip())
    df["amount"] = pd.to_numeric(amount, errors="coerce").astype(float)
    df["amount"] = df["amount"].where(df["amount"] >= 0)
    df["rating"] = df["rating"].where(df["rating"].between(1, 5))
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    df = df.reset_index(drop=True)

    # data tests: stop at once if an assumption is broken
    assert df["order_id"].is_unique, "order_id should be unique after cleaning"
    assert (df["amount"].dropna() >= 0).all()
    assert df["rating"].dropna().between(1, 5).all()
    assert set(df["city"]) <= {"Jeddah", "Riyadh", "Thuwal"}, sorted(set(df["city"]))
    return df

raw = pd.read_csv(io.StringIO(raw_text), na_values=["n/a"])
orders = clean_orders(raw)
print(orders)
print()
print(orders.groupby("city").agg(
    orders=("order_id", "size"),
    revenue=("amount", "sum"),
    priced=("amount", "count"),
    avg_rating=("rating", "mean"),
).round(2))
print()
print("Raw table unchanged:", raw.shape, " cleaned:", orders.shape)
```

1. `drop_duplicates()` removes the second copy of order 1004 (8 rows remain).
2. Names and cities are stripped and title-cased; the typo map turns `Jedda` into `Jeddah`.
3. `astype("string")` makes sure the `.str` methods work even if, in some future file,
   every amount happens to be numeric already.
4. The amount and rating rules turn −15 and 9 into `NaN`; the month-13 date becomes `NaT`.
5. Four assertions check the assumptions every later step depends on.

**Check.** Jeddah has 4 orders, but only 3 have a usable amount (the `priced` column
shows it): 1200.50 + 85 + 60 = 1345.50. Riyadh's revenue is 240, from 1 priced order out
of 2, and Thuwal's 99.90 + 45 = 144.90. Showing `priced` next to `orders` tells the reader
how complete each total is. The single large Jeddah order dominates its revenue, which is
worth a sentence in any report.
:::

:::warning Common mistakes
1. **Testing for missing values with `==`.** `df[df["x"] == np.nan]` is always empty,
   because `NaN` equals nothing. Use `isna()`.
2. **Filling gaps with 0 by reflex.** Zero is a value, not "unknown". It drags means
   down and invents data. Leave, drop or impute deliberately, and say which.
3. **Changing a filtered copy.** `df[df["amount"] < 0]["amount"] = None` does not change
   `df` (pandas warns about "chained assignment"). Use one `.loc`:
   `df.loc[df["amount"] < 0, "amount"] = None`, or `where` as above.
4. **Converting with `astype(float)` on dirty text.** It crashes on the first `"n/a"`.
   Strip the decoration and use `pd.to_numeric(..., errors="coerce")`, then count the new
   `NaN`s to see how many values failed.
5. **Letting pandas guess date formats.** `01/02/2026` is ambiguous. Always pass `format=`.
6. **Deleting outliers because they are inconvenient.** Remove only *impossible* values,
   and record every rule you applied.
7. **Cleaning by hand in a spreadsheet and keeping no record.** Nobody, including you,
   can repeat or check it. Clean in code, from the raw file, every time.
:::

:::quiz Quick check
- q: "`s = pd.Series([2.0, None, 4.0])`. What is `s.fillna(0).mean()`?"
  options: ["`3.0`", "`2.0`", "`NaN`", "`6.0`"]
  answer: B
  solution: |
    1. `fillna(0)` replaces the missing value with 0: `[2.0, 0.0, 4.0]`.
    2. The mean of three values is (2 + 0 + 4) / 3 = **2.0**.
    3. A is `s.mean()`, which skips the gap; C would need the gap to be kept and not skipped; D is the sum. The drop from 3.0 to 2.0 is exactly the bias that filling with zero introduces.
- q: "A column holds `\"12\"`, `\"7.5\"`, `\"unknown\"` (all text). What does `pd.to_numeric(col, errors='coerce')` return?"
  options: ["An error", "`[12.0, 7.5, NaN]`", "`[12, 7, 0]`", "`[\"12\", \"7.5\", NaN]`"]
  answer: B
  solution: |
    1. `to_numeric` converts each string it can: 12.0 and 7.5 (as floats, because one is a decimal).
    2. `errors='coerce'` turns failures into `NaN` instead of raising: so A is wrong.
    3. The result is numeric, so it is **B**. C truncates and invents a 0; D leaves strings.
- q: "Which lines correctly count the missing values in column `x`? Select all that apply."
  type: multi
  options: ["`df['x'].isna().sum()`", "`(df['x'] == np.nan).sum()`", "`len(df) - df['x'].count()`", "`df['x'].notna().sum()`"]
  answer: [A, C]
  solution: |
    1. A: `isna()` is `True` for missing values and the sum counts them. Correct.
    2. B: `NaN` is never equal to anything, so this is always 0. Wrong.
    3. C: `count()` counts present values, so rows minus present gives missing. Correct.
    4. D counts the **present** values. Wrong.
    5. So **A and C**.
- q: "Why should you pass `format=\"%d/%m/%Y\"` to `pd.to_datetime` for dates like `03/04/2026`?"
  options:
    - "Because `to_datetime` cannot parse dates without a format"
    - "Because the string is ambiguous: it could mean 3 April or March 4, and the format says which"
    - "Because it makes the column text"
    - "Because otherwise the year is read as 20"
  answer: B
  solution: |
    1. Without a format, pandas guesses, and both day-first and month-first readings are valid here.
    2. The format removes the ambiguity: `%d/%m` means day first, so this is 3 April. Answer **B**.
    3. A is false: pandas can often guess. C is backwards: it makes the column datetimes. D is not what happens with four-digit years.
:::

## Exercises

:::exercise [easy] Tidy a text column
Write `tidy_text(s)` that takes a Series of strings and returns a new Series with
surrounding spaces removed and everything in lower case. Missing values stay missing.

```python starter
import pandas as pd

def tidy_text(s):
    pass
```

```python tests
import pandas as pd
s = pd.Series([" Latte", "TEA ", "  Espresso  ", None])
out = tidy_text(s)
assert list(out[:3]) == ["latte", "tea", "espresso"], f"got {list(out[:3])}"
assert out.isna().iloc[3], "a missing value should stay missing"
assert list(s[:3]) == [" Latte", "TEA ", "  Espresso  "], "do not change the input"
```

:::solution
```python
import pandas as pd

def tidy_text(s):
    return s.str.strip().str.lower()
```
The `.str` methods apply to every value and skip missing ones, which stay `NaN`. Each
method returns a new Series, so the input is unchanged.
:::
:::

:::exercise [easy] A missing-value report
Write `missing_report(df)` that returns a dictionary mapping each column that has at
least one missing value to its number of missing values, as plain `int`s. Columns with no
missing values are left out.

```python starter
import pandas as pd

def missing_report(df):
    pass
```

```python tests
import pandas as pd
import numpy as np
df = pd.DataFrame({"a": [1, np.nan, 3], "b": ["x", "y", "z"], "c": [None, None, 2.0]})
assert missing_report(df) == {"a": 1, "c": 2}, f"got {missing_report(df)}"
assert missing_report(pd.DataFrame({"x": [1, 2]})) == {}
```

:::solution
```python
import pandas as pd

def missing_report(df):
    counts = df.isna().sum()
    return {col: int(n) for col, n in counts.items() if n > 0}
```
`df.isna()` is a table of booleans; `.sum()` adds each column, giving a Series indexed by
column name. The comprehension keeps the non-zero counts and converts them to `int`.
:::
:::

:::exercise [medium] Parse messy amounts
Write `parse_amounts(s)` that turns a Series of text amounts into floats. Remove the
currency markers `"SAR"` and `"$"`, thousands separators (`,`) and spaces. Anything that
still is not a number becomes `NaN`. Missing values stay missing.

```python starter
import pandas as pd

def parse_amounts(s):
    pass
```

```python tests
import pandas as pd
import math
s = pd.Series(["SAR 1,200.50", "$85", " 240 ", "about 10", None, "3,000,000"])
out = parse_amounts(s)
assert list(out[[0, 1, 2, 5]]) == [1200.5, 85.0, 240.0, 3000000.0], f"got {list(out)}"
assert math.isnan(out[3]), "text that is not a number becomes NaN"
assert math.isnan(out[4]), "missing stays missing"
assert out.dtype == float
```

:::hint
Chain `.str.replace(..., "", regex=False)` once for each thing to remove, then `.str.strip()`,
then `pd.to_numeric(..., errors="coerce")`. A final `.astype(float)` makes the dtype
certain.
:::

:::solution
```python
import pandas as pd

def parse_amounts(s):
    text = s.astype("string")
    for junk in ["SAR", "$", ","]:
        text = text.str.replace(junk, "", regex=False)
    text = text.str.strip()
    return pd.to_numeric(text, errors="coerce").astype(float)
```
`regex=False` matters for `$`, which in a regular expression means "end of the string"
and would remove nothing. `errors="coerce"` turns `"about 10"` into `NaN` rather than
guessing. `astype("string")` first makes the `.str` methods safe even when some values are
already numbers or missing.
:::
:::

:::exercise [medium] Standardise categories
Write `standardise(s, aliases)` that strips each value, converts it to title case and
then maps any value found in the dictionary `aliases` to its official spelling. Return the
new Series.

```python starter
import pandas as pd

def standardise(s, aliases):
    pass
```

```python tests
import pandas as pd
s = pd.Series(["jeddah ", "JEDDA", "Riyad", " riyadh", "Thuwal", "makkah"])
aliases = {"Jedda": "Jeddah", "Riyad": "Riyadh", "Makkah": "Mecca"}
out = standardise(s, aliases)
assert list(out) == ["Jeddah", "Jeddah", "Riyadh", "Riyadh", "Thuwal", "Mecca"], f"got {list(out)}"
assert out.nunique() == 4
```

:::solution
```python
import pandas as pd

def standardise(s, aliases):
    return s.str.strip().str.title().replace(aliases)
```
The order matters: after `strip` and `title`, `"JEDDA"` has become `"Jedda"`, which is the
form the alias dictionary uses. Writing the aliases in the normalised form keeps the
dictionary short: one entry per misspelling, not one per misspelling *and* case variant.
:::
:::

:::exercise [medium] Fill gaps from the group
Write `fill_with_group_median(df, group, col)` that returns a copy of `df` in which each
missing value of `col` is replaced by the **median** of `col` within the same `group`,
plus a boolean column `col + "_imputed"` that is `True` exactly where a value was filled.

```python starter
import pandas as pd

def fill_with_group_median(df, group, col):
    pass
```

```python tests
import pandas as pd
import numpy as np
df = pd.DataFrame({"city": ["A", "A", "A", "B", "B"],
                   "temp": [10.0, np.nan, 14.0, 30.0, np.nan]})
out = fill_with_group_median(df, "city", "temp")
assert list(out["temp"]) == [10.0, 12.0, 14.0, 30.0, 30.0], f"got {list(out['temp'])}"
assert list(out["temp_imputed"]) == [False, True, False, False, True]
assert df["temp"].isna().sum() == 2, "do not change the input"
```

:::hint
`df.groupby(group)[col].transform("median")` gives every row its group's median.
`fillna` accepts a Series and fills each gap with the value in the same row.
:::

:::solution
```python
import pandas as pd

def fill_with_group_median(df, group, col):
    out = df.copy()
    out[col + "_imputed"] = out[col].isna()
    medians = out.groupby(group)[col].transform("median")
    out[col] = out[col].fillna(medians)
    return out
```
The flag column must be computed *before* filling, while the gaps are still visible.
Filling from the group (city A's median is 12, B's is 30) is far better than one overall
median, because the cities differ. The flag lets a reader, or a later analysis, treat
imputed values with suspicion.
:::
:::

:::exercise [hard] Keep each customer's latest record
A customer table was exported several times, so customers appear more than once with
different `updated` dates (text in the form `YYYY-MM-DD`). Write `latest_per_customer(df)`
that keeps only the most recent row for each `customer_id`, with `updated` converted to
datetime, sorted by `customer_id`, with a fresh index.

```python starter
import pandas as pd

def latest_per_customer(df):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({
    "customer_id": [3, 1, 3, 2, 1],
    "email": ["c@old", "a@new", "c@new", "b@x", "a@old"],
    "updated": ["2026-01-05", "2026-02-10", "2026-03-01", "2026-01-01", "2025-12-31"],
})
out = latest_per_customer(df)
assert list(out["customer_id"]) == [1, 2, 3], f"got {list(out['customer_id'])}"
assert list(out["email"]) == ["a@new", "b@x", "c@new"], f"got {list(out['email'])}"
assert pd.api.types.is_datetime64_any_dtype(out["updated"]), "convert updated to datetime"
assert list(out.index) == [0, 1, 2]
```

:::hint
Convert the dates first. Then sort by `updated`, so the latest row of each customer comes
last, and use `drop_duplicates(subset="customer_id", keep="last")`.
:::

:::solution
```python
import pandas as pd

def latest_per_customer(df):
    out = df.copy()
    out["updated"] = pd.to_datetime(out["updated"], format="%Y-%m-%d")
    out = out.sort_values("updated").drop_duplicates(subset="customer_id", keep="last")
    return out.sort_values("customer_id").reset_index(drop=True)
```
`drop_duplicates` with `subset` compares only the key, and `keep="last"` keeps the last
copy in the current order, which after sorting by date is the newest. Converting the dates
first is not just tidiness: these ISO-format strings happen to sort correctly as text, but
dates like `"5/1/2026"` would not.
:::
:::

:::exercise [hard] A complete cleaning function
Write `clean_survey(text)` for CSV text with columns `id`, `name`, `age` and `country`.
Return a cleaned DataFrame that:

* treats `"n/a"`, `"-"` and empty cells as missing;
* strips names and puts them in title case;
* makes `age` numeric, and sets ages outside 0 to 120 to missing;
* strips `country` and upper-cases it (so `"sa"` and `" SA "` both become `"SA"`);
* drops rows whose `id` repeats an earlier row's `id`;
* has a fresh index.

```python starter
import io
import pandas as pd

def clean_survey(text):
    pass
```

```python tests
import math
text = """id,name,age,country
1, amal ,34,sa
2,BEN,n/a,IE
3,sara,250, SA
2,BEN,n/a,IE
4,lee jo,-,kr
5,omar,41.0,
"""
out = clean_survey(text)
assert list(out["id"]) == [1, 2, 3, 4, 5], f"duplicate id 2 should be dropped; got {list(out['id'])}"
assert list(out["name"]) == ["Amal", "Ben", "Sara", "Lee Jo", "Omar"], f"got {list(out['name'])}"
assert out["age"].iloc[0] == 34 and out["age"].iloc[4] == 41
assert out["age"].isna().tolist() == [False, True, True, True, False], "n/a, 250 and - become missing"
assert list(out["country"][:4]) == ["SA", "IE", "SA", "KR"]
assert out["country"].isna().iloc[4]
assert list(out.index) == [0, 1, 2, 3, 4]
```

:::hint
`pd.read_csv(io.StringIO(text), na_values=["n/a", "-"])` handles the missing-value
spellings. Use `drop_duplicates(subset="id")`. For the age, `pd.to_numeric` followed by
`.where(age.between(0, 120))`.
:::

:::solution
```python
import io
import pandas as pd

def clean_survey(text):
    df = pd.read_csv(io.StringIO(text), na_values=["n/a", "-"])
    df = df.drop_duplicates(subset="id").copy()
    df["name"] = df["name"].str.strip().str.title()
    age = pd.to_numeric(df["age"], errors="coerce")
    df["age"] = age.where(age.between(0, 120))
    df["country"] = df["country"].str.strip().str.upper()
    return df.reset_index(drop=True)
```
Declaring the missing spellings at load time means `age` arrives as numbers wherever
possible; `to_numeric` is still there as a safety net. Dropping duplicate ids early means
later steps do less work. `between(0, 120)` is the range rule: 250 is impossible, so it
becomes missing rather than distorting the mean age. Every rule is one visible line, so a
reader can check, and argue with, each decision.
:::
:::

:::summary
- Inspect before you fix: `shape`, `head`, `info`, `isna().sum()`, `value_counts`, `describe` and `duplicated` reveal almost every problem. Tell `read_csv` about extra missing-value spellings with `na_values`.
- Missing values are `NaN`/`NaT`; detect them with `isna()`, never `==`. Leaving, dropping and filling each change your results; **zero is not "unknown"**. Record what you imputed.
- Clean text in three steps: `.str.strip()`, normalise case, then `.replace({...})` typos and synonyms.
- Turn decorated numbers into numbers with `.str.replace(..., regex=False)` and `pd.to_numeric(errors="coerce")`; mark impossible values missing with `.where(...)`, but keep genuine outliers.
- Parse dates with `pd.to_datetime(format=..., errors="coerce")` and use the `.dt` accessor.
- Remove duplicates with `drop_duplicates(subset=..., keep=...)` after deciding what makes a row unique.
- Never edit raw data: clean in a function that returns a new table and ends with `assert`s on types, ranges and keys.
:::
