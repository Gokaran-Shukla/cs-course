---
title: "pandas basics"
minutes: 60
objectives:
  - "Create a Series and a DataFrame, and explain the role of the index"
  - "Load CSV data with `pd.read_csv` and inspect it with `head`, `shape`, `dtypes`, `info` and `describe`"
  - "Select columns and rows by label with `.loc` and by position with `.iloc`"
  - "Add new columns with vectorised arithmetic and string methods instead of loops"
---

In the last lesson, computing a mean temperature for each weather station took about ten
lines of careful Python: two dictionaries, a loop, a `continue` for missing values and a
final division. With **pandas**, Python's standard library for tables, it is one line:
`df.groupby("station")["temp_c"].mean()`. pandas was started by Wes McKinney in 2008 and
is now used everywhere from physics labs to newsrooms. This lesson gives you its two
building blocks, the **Series** and the **DataFrame**, and the everyday moves: load,
look, select and compute.

## The Series: a column with labels

A **Series** is a one-dimensional array of values with a **label** for each one. The
labels form the **index**. Think of it as a single column of a table, with row names
down the side.

```python run
import pandas as pd

temps = pd.Series([34.1, 35.0, 17.2, 15.9],
                  index=["Jed-1", "Jed-2", "Dub-1", "Dub-2"],
                  name="temp_c")
print(temps)
print()
print("Value at label 'Dub-1':", temps["Dub-1"])
print("Mean:", temps.mean())
print("Largest:", temps.max(), "at", temps.idxmax())
```

If you leave out `index`, pandas numbers the rows `0, 1, 2, ...`. The line at the bottom
of the printout gives the Series's **name** and its **dtype** (data type): `float64`
means 64-bit floating-point numbers. All values in a Series share one dtype, which is
what lets pandas (through the numerical library **NumPy** underneath) work on a whole
column at C speed.

The big idea is **vectorised** operations: arithmetic on a Series applies to every value
at once, with no loop.

```python run
import pandas as pd

celsius = pd.Series([34.1, 35.0, 17.2, 15.9])
fahrenheit = celsius * 9 / 5 + 32       # applied to every element
print(fahrenheit)
print()
print(celsius > 20)                     # a comparison gives a Series of booleans
print("How many above 20?", (celsius > 20).sum())
```

`True` counts as 1 and `False` as 0, so `.sum()` of a boolean Series counts the `True`
values. You will use this trick constantly.

:::note Alignment by label
When you combine two Series, pandas matches values by **label**, not by position. If
`a` has labels `x, y` and `b` has labels `y, z`, then `a + b` has labels `x, y, z`, and
only `y` gets a number; `x` and `z` get `NaN` ("not a number"), pandas's marker for a
missing value. This protects you from adding the wrong rows together, but it surprises
people who expect position-by-position arithmetic.
:::

## The DataFrame: a table of Series

A **DataFrame** is a two-dimensional table: a collection of Series (the columns) that
share one index (the row labels). The quickest way to make one by hand is from a
dictionary of columns, exactly the column-oriented layout of the previous lesson.

Our running example is the eight planets, with rounded values for their mean distance
from the Sun (`a_au`, in astronomical units, where 1 AU is Earth's mean distance) and
orbital period (`period_yr`, in Earth years):

```python run
import pandas as pd

planets = pd.DataFrame({
    "name":      ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"],
    "kind":      ["rocky", "rocky", "rocky", "rocky", "gas giant", "gas giant", "ice giant", "ice giant"],
    "a_au":      [0.387, 0.723, 1.000, 1.524, 5.204, 9.583, 19.19, 30.07],
    "period_yr": [0.241, 0.615, 1.000, 1.881, 11.86, 29.45, 84.02, 164.8],
    "diam_km":   [4879, 12104, 12756, 6792, 142984, 120536, 51118, 49528],
})
print(planets)
print()
print("Shape:", planets.shape)
print("Columns:", list(planets.columns))
print(planets.dtypes)
```

Each column has its own dtype: `float64` for decimals, `int64` for whole numbers, and a
text type for strings (shown as `object` in pandas 2 and as `str` in pandas 3; both mean
"text" for our purposes).

## Loading and looking

Real tables come from files. `pd.read_csv` reads a CSV file into a DataFrame,
converting numbers automatically. As in the previous lesson, we give it an `io.StringIO`
so the "file" lives on this page; on your own computer you write
`pd.read_csv("sales.csv")`.

Here is a small, invented table of a café's sales over two days:

```python run
import io
import pandas as pd

csv_text = """date,branch,item,qty,unit_price
2026-03-02,North,espresso,14,9.0
2026-03-02,North,latte,22,14.0
2026-03-02,North,croissant,9,7.5
2026-03-02,South,espresso,8,9.0
2026-03-02,South,latte,17,14.0
2026-03-03,North,espresso,11,9.0
2026-03-03,North,latte,25,14.0
2026-03-03,South,croissant,12,7.5
2026-03-03,South,latte,19,14.0
2026-03-03,South,tea,6,
"""
sales = pd.read_csv(io.StringIO(csv_text))
print(sales.head(3))          # the first 3 rows (default 5)
print()
print("Shape:", sales.shape)
print()
sales.info()                  # columns, non-null counts, dtypes
```

`info()` is the first thing to run on any new table. It shows each column's dtype and how
many values are **non-null** (present). `unit_price` has 9 non-null values out of 10:
the tea price is missing, and pandas has stored it as `NaN`. Notice that `qty` became
integers and `unit_price` became floats without any work from you.

Next, `describe()` summarises every numeric column:

```python run
import io
import pandas as pd

csv_text = """date,branch,item,qty,unit_price
2026-03-02,North,espresso,14,9.0
2026-03-02,North,latte,22,14.0
2026-03-02,North,croissant,9,7.5
2026-03-02,South,espresso,8,9.0
2026-03-02,South,latte,17,14.0
2026-03-03,North,espresso,11,9.0
2026-03-03,North,latte,25,14.0
2026-03-03,South,croissant,12,7.5
2026-03-03,South,latte,19,14.0
2026-03-03,South,tea,6,
"""
sales = pd.read_csv(io.StringIO(csv_text))
print(sales.describe().round(2))
print()
print(sales["item"].value_counts())
print()
print("Distinct branches:", list(sales["branch"].unique()), " count:", sales["branch"].nunique())
```

| Method | What it tells you |
|---|---|
| `df.head(n)`, `df.tail(n)` | the first or last `n` rows |
| `df.shape` | `(rows, columns)`; an attribute, so no brackets |
| `df.dtypes`, `df.info()` | each column's type and count of present values |
| `df.describe()` | count, mean, std, min, quartiles, max of numeric columns |
| `s.value_counts()` | how often each value occurs in a Series, most common first |
| `s.unique()`, `s.nunique()` | the distinct values, and how many there are |

`describe()` reports the **quartiles**: `25%`, `50%` and `75%` are the values below which
a quarter, half and three quarters of the data lie. The `50%` row is the **median**. If
the mean is far from the median, the data are skewed, or something odd is hiding in them.

## Selecting columns and rows

Square brackets with one name give a column (a Series); with a **list** of names they
give a smaller DataFrame:

```python run
import pandas as pd

planets = pd.DataFrame({
    "name":      ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"],
    "kind":      ["rocky", "rocky", "rocky", "rocky", "gas giant", "gas giant", "ice giant", "ice giant"],
    "a_au":      [0.387, 0.723, 1.000, 1.524, 5.204, 9.583, 19.19, 30.07],
    "period_yr": [0.241, 0.615, 1.000, 1.881, 11.86, 29.45, 84.02, 164.8],
})
print(type(planets["name"]))
print(planets[["name", "a_au"]].head(3))
```

For rows there are two tools, and the difference between them matters:

* **`.loc[rows, columns]`** selects by **label** (the index values and column names).
* **`.iloc[rows, columns]`** selects by **integer position**, like list indexing.

They look the same until the index stops being `0, 1, 2, ...`. Making the `name` column
the index with `set_index` shows the difference:

```python run
import pandas as pd

planets = pd.DataFrame({
    "name":      ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"],
    "kind":      ["rocky", "rocky", "rocky", "rocky", "gas giant", "gas giant", "ice giant", "ice giant"],
    "a_au":      [0.387, 0.723, 1.000, 1.524, 5.204, 9.583, 19.19, 30.07],
    "period_yr": [0.241, 0.615, 1.000, 1.881, 11.86, 29.45, 84.02, 164.8],
}).set_index("name")

print(planets.loc["Mars", "period_yr"])          # one cell, by labels
print(planets.loc["Earth":"Jupiter", "a_au"])    # a label slice INCLUDES the end
print()
print(planets.iloc[0])                           # first row, by position
print()
print(planets.iloc[-2:, :2])                     # last two rows, first two columns
```

Two details trip people up. A **label slice** with `.loc` includes its end point
(`"Earth":"Jupiter"` gives Earth, Mars and Jupiter), while a **position slice** with
`.iloc` excludes it, like ordinary Python slices. And after `set_index("name")`, `name`
is no longer a column: it is the index. `reset_index()` turns it back into a column.

## New columns without loops

You add a column by assigning to a new name. Because the arithmetic is vectorised, the
right-hand side is computed for every row at once:

```python run
import io
import pandas as pd

csv_text = """date,branch,item,qty,unit_price
2026-03-02,North,espresso,14,9.0
2026-03-02,North,latte,22,14.0
2026-03-02,South,espresso,8,9.0
2026-03-03,South,tea,6,
"""
sales = pd.read_csv(io.StringIO(csv_text))
sales["revenue"] = sales["qty"] * sales["unit_price"]
sales["item_upper"] = sales["item"].str.upper()        # string methods via .str
sales["big_order"] = sales["qty"] >= 10
print(sales)
print()
print("Total revenue:", sales["revenue"].sum())
```

Three things to see here. The tea row's revenue is `NaN`, because a missing price times a
quantity is still unknown: missing values **propagate** through arithmetic. Yet
`sum()` still gives a number, because pandas's summaries **skip** missing values by
default. And string methods live under the `.str` accessor (`.str.upper()`,
`.str.strip()`, `.str.contains("x")`, `.str.len()`), applied to every value at once.

:::tip Why not a loop?
You *could* write `for i in range(len(df)): ...`, but it is slower (often 100 times
slower on large tables), longer and easier to get wrong. If you find yourself looping over
the rows of a DataFrame, there is almost always a vectorised way. `iterrows()` exists, but
treat it as a last resort.
:::

Sometimes a column comes in with the wrong type, for example numbers read as text. Use
`astype` to convert a clean column, or `pd.to_numeric` for one that may contain junk
(you will see more of this in the lesson on cleaning):

```python run
import pandas as pd

s = pd.Series(["3", "14", "15"])
print(s.sum())                 # strings: concatenated!
n = s.astype(int)
print(n.sum())                 # numbers: added
print(pd.to_numeric(pd.Series(["7", "eight", "9"]), errors="coerce"))
```

Finally, a DataFrame can be written back to CSV text (or a file) with `to_csv`.
`index=False` leaves out the row numbers, which are usually not data:

```python run
import pandas as pd

df = pd.DataFrame({"x": [1, 2], "y": [3.5, None]})
print(df.to_csv(index=False))
```

:::example Checking Kepler's third law
**Problem.** Kepler's third law says that, for planets orbiting the Sun, the square of
the orbital period (in years) equals the cube of the mean distance (in AU): $T^2 = a^3$.
Use the planets table to check it.

**Plan.** Add a column with the ratio $T^2 / a^3$. If the law holds, every value is close
to 1. Then summarise the column.

**Solution.**

1. Build the table.
2. Compute `ratio = period_yr**2 / a_au**3`, vectorised.
3. Print the names and ratios, and the smallest and largest ratio.

```python run
import pandas as pd

planets = pd.DataFrame({
    "name":      ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"],
    "a_au":      [0.387, 0.723, 1.000, 1.524, 5.204, 9.583, 19.19, 30.07],
    "period_yr": [0.241, 0.615, 1.000, 1.881, 11.86, 29.45, 84.02, 164.8],
})
planets["ratio"] = planets["period_yr"] ** 2 / planets["a_au"] ** 3
print(planets.round(3))
print()
print("Ratio ranges from", round(planets["ratio"].min(), 3),
      "to", round(planets["ratio"].max(), 3))
```

**Check.** Every ratio lies within 1.5% of 1 (Saturn's, 0.986, is the furthest off),
across distances that differ by a factor of nearly 80. The small differences come from rounding in our table (a three-digit
distance cubed amplifies rounding) and from the planets tugging on each other. Earth's
ratio is exactly 1 because the units are defined by Earth's orbit.
:::

:::example Revenue per row and the best-selling item
**Problem.** For the café table, compute each row's revenue, the total revenue, and the
item with the most units sold in total.

**Plan.** Revenue is a vectorised product. For units per item we need a total per
group; we will meet `groupby` properly in the next lesson, but it reads naturally.

**Solution.**

1. Load the CSV and add `revenue = qty * unit_price`.
2. Sum the revenue column (missing values are skipped).
3. Group by `item`, sum `qty`, and use `idxmax()` to get the label of the largest total.

```python run
import io
import pandas as pd

csv_text = """date,branch,item,qty,unit_price
2026-03-02,North,espresso,14,9.0
2026-03-02,North,latte,22,14.0
2026-03-02,North,croissant,9,7.5
2026-03-02,South,espresso,8,9.0
2026-03-02,South,latte,17,14.0
2026-03-03,North,espresso,11,9.0
2026-03-03,North,latte,25,14.0
2026-03-03,South,croissant,12,7.5
2026-03-03,South,latte,19,14.0
2026-03-03,South,tea,6,
"""
sales = pd.read_csv(io.StringIO(csv_text))
sales["revenue"] = sales["qty"] * sales["unit_price"]
print("Total revenue:", sales["revenue"].sum())
units = sales.groupby("item")["qty"].sum()
print(units)
print("Best seller:", units.idxmax(), "with", units.max(), "units")
```

**Check.** Lattes: 22 + 17 + 25 + 19 = 83 units, more than espresso's 14 + 8 + 11 = 33.
The total revenue, 1616.5, excludes the tea row, whose price is unknown. A report should
say so: "revenue excludes 6 teas with no recorded price".
:::

:::warning Common mistakes
1. **`df["a", "b"]` instead of `df[["a", "b"]]`.** Selecting several columns needs a
   *list* inside the brackets: two pairs of brackets.
2. **Mixing up `.loc` and `.iloc`.** `.loc` uses labels and includes the end of a slice;
   `.iloc` uses positions and excludes it. After sorting or filtering, labels and positions
   no longer agree.
3. **Writing `df.shape()`.** `shape` is an attribute, not a method: `df.shape`.
4. **Expecting a new column to update itself.** `df["revenue"] = df["qty"] * df["price"]`
   computes the values once. If you later fix a price, recompute the column.
5. **Using `and`, `or` or `if` on a whole Series.** `if df["qty"] > 10:` raises
   `ValueError: The truth value of a Series is ambiguous`, because a Series holds many
   booleans. The next lesson shows how to combine conditions with `&` and `|`.
6. **Forgetting that a method returns a new object.** `df.set_index("name")` does not
   change `df`; write `df = df.set_index("name")`.
:::

:::quiz Quick check
- q: "`s = pd.Series([2, 4, 6])`. What is `(s > 3).sum()`?"
  options: ["`2`", "`10`", "`12`", "`True`"]
  answer: A
  solution: |
    1. `s > 3` compares every element: `[False, True, True]`.
    2. `sum()` counts `True` as 1 and `False` as 0.
    3. So the result is **2**. B adds the values above 3 (that would be `s[s > 3].sum()`); C adds all values; D confuses the count with a single boolean.
- q: "A DataFrame `df` has index `['a', 'b', 'c', 'd']`. Which rows does `df.loc['b':'c']` return?"
  options: ["Only `b`", "`b` and `c`", "`b`, `c` and `d`", "An error, because labels cannot be sliced"]
  answer: B
  solution: |
    1. `.loc` slices by label.
    2. Label slices include both ends.
    3. So you get rows **b and c**. A is what a position-style slice would suggest by mistake; C goes past the end label; D is wrong because label slicing is allowed when the index is ordered as you expect.
- q: "Which expressions give a DataFrame (not a Series)? Select all that apply."
  type: multi
  options: ["`df['qty']`", "`df[['qty']]`", "`df[['qty', 'item']]`", "`df.head()`", "`df['qty'] * 2`"]
  answer: [B, C, D]
  solution: |
    1. A single name in single brackets gives one column: a Series.
    2. A list of names, even a list of one, gives a DataFrame: B and C.
    3. `head()` returns the first rows of the table: a DataFrame.
    4. Arithmetic on a Series gives a Series, so E is a Series.
    5. So the answer is **B, C and D**.
- q: "A column `price` has the values 10.0, NaN and 20.0. What is `df['price'].mean()`?"
  options: ["`10.0`", "`15.0`", "`NaN`", "An error"]
  answer: B
  solution: |
    1. pandas summaries skip missing values by default.
    2. The mean is taken over 10.0 and 20.0 only: (10 + 20) / 2 = **15.0**.
    3. A divides by 3 as if NaN were 0; C is what plain arithmetic with NaN would give; D is wrong because missing values are expected and handled.
:::

## Exercises

:::exercise [easy] Build a DataFrame
Write `make_table()` that returns a DataFrame with two columns, `city` (`"Riyadh"`,
`"Jeddah"`, `"Turaif"`) and `temp_c` (`41.0`, `36.5`, `35.2`), in that order.

```python starter
import pandas as pd

def make_table():
    pass
```

```python tests
import pandas as pd
df = make_table()
assert isinstance(df, pd.DataFrame), "return a DataFrame"
assert list(df.columns) == ["city", "temp_c"], f"columns should be city, temp_c; got {list(df.columns)}"
assert df.shape == (3, 2)
assert list(df["city"]) == ["Riyadh", "Jeddah", "Turaif"]
assert abs(df["temp_c"].sum() - 112.7) < 1e-9
```

:::solution
```python
import pandas as pd

def make_table():
    return pd.DataFrame({
        "city": ["Riyadh", "Jeddah", "Turaif"],
        "temp_c": [41.0, 36.5, 35.2],
    })
```
A dictionary of equal-length lists becomes a DataFrame with one column per key, in the
order the keys were written.
:::
:::

:::exercise [easy] Count and summarise
Write `summary(df)` for a DataFrame with a numeric column `score`. Return a tuple
`(n_present, mean, maximum)`: the number of non-missing scores, their mean rounded to 1
decimal place, and the largest score.

```python starter
import pandas as pd

def summary(df):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({"score": [70, None, 85, 91, None]})
n, m, mx = summary(df)
assert n == 3, "count() counts only present values"
assert m == 82.0, f"mean of 70, 85, 91 is 82.0; got {m}"
assert mx == 91
```

:::solution
```python
import pandas as pd

def summary(df):
    s = df["score"]
    return (int(s.count()), round(s.mean(), 1), s.max())
```
`count()` counts non-missing values (unlike `len`, which counts rows), and `mean()` and
`max()` skip missing values. `int(...)` turns pandas's integer type into a plain Python
`int`, which is tidy but not essential.
:::
:::

:::exercise [medium] Add computed columns
Write `add_columns(df)` for a DataFrame with columns `qty` and `unit_price`. It should
return the DataFrame with two new columns: `revenue` (quantity times price) and
`size` (the string `"large"` when `qty` is at least 20, otherwise `"small"`). Do not loop
over the rows.

```python starter
import pandas as pd

def add_columns(df):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({"qty": [5, 20, 31], "unit_price": [2.0, 1.5, 3.0]})
out = add_columns(df)
assert list(out["revenue"]) == [10.0, 30.0, 93.0], f"got {list(out['revenue'])}"
assert list(out["size"]) == ["small", "large", "large"], f"got {list(out['size'])}"
```

:::hint
For the text column, start with a column full of `"small"` and then overwrite some rows
with `.loc[condition, "size"] = "large"`. (NumPy's `np.where(condition, a, b)` is another
way.)
:::

:::solution
```python
import pandas as pd

def add_columns(df):
    df = df.copy()
    df["revenue"] = df["qty"] * df["unit_price"]
    df["size"] = "small"
    df.loc[df["qty"] >= 20, "size"] = "large"
    return df
```
`df.copy()` means we do not change the caller's table behind their back. Assigning a
single string to a column fills every row with it; `.loc[mask, "size"]` then changes only
the rows where the condition is `True`. You will see boolean masks like this in detail in
the next lesson.
:::
:::

:::exercise [medium] Labels or positions?
Write `pick(df)` for a DataFrame indexed by planet name (like the lesson's table after
`set_index("name")`) with a column `a_au`. Return a tuple of three things:

1. the `a_au` value of `"Mars"`, selected by label;
2. the `a_au` value of the **third** row, selected by position;
3. a list of the index labels from `"Venus"` to `"Jupiter"` inclusive.

```python starter
import pandas as pd

def pick(df):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({
    "name": ["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn"],
    "a_au": [0.387, 0.723, 1.000, 1.524, 5.204, 9.583],
}).set_index("name")
mars, third, span = pick(df)
assert mars == 1.524
assert third == 1.000, "the third row is position 2"
assert span == ["Venus", "Earth", "Mars", "Jupiter"], f"got {span}"
shuffled = df.iloc[[5, 4, 3, 2, 1, 0]]
m2, t2, _ = pick(shuffled)
assert m2 == 1.524, "a label lookup does not depend on row order"
assert t2 == 1.524, "after reversing, the third row is Mars"
```

:::solution
```python
import pandas as pd

def pick(df):
    mars = df.loc["Mars", "a_au"]
    third = df["a_au"].iloc[2]
    span = list(df.loc["Venus":"Jupiter"].index)
    return mars, third, span
```
`.loc` follows labels wherever the row sits, which is why it still finds Mars in the
reversed table, while `.iloc[2]` always takes whatever row is third. The `.loc` slice
includes its end, `"Jupiter"`. (The tests only slice the original order, because a label
slice runs from the start label to the end label *in the current row order*.)
:::
:::

:::exercise [hard] Read, compute, report
Write `report(csv_text)` that reads CSV text with columns `item`, `qty` and `unit_price`
(some prices may be missing) and returns a dictionary with:

* `"rows"`: the number of rows;
* `"missing_prices"`: how many prices are missing;
* `"revenue"`: total revenue from rows with a known price, as a float;
* `"top_item"`: the item with the largest total revenue.

```python starter
import io
import pandas as pd

def report(csv_text):
    pass
```

```python tests
text = """item,qty,unit_price
tea,10,5.0
coffee,4,12.0
tea,3,5.0
cake,2,
coffee,1,12.0
cake,5,8.0
"""
r = report(text)
assert r["rows"] == 6
assert r["missing_prices"] == 1, "one cake row has no price"
assert r["revenue"] == 165.0, f"10*5 + 4*12 + 3*5 + 1*12 + 5*8 = 165; got {r['revenue']}"
assert r["top_item"] == "tea", "tea: 65, coffee: 60, cake: 40"
assert isinstance(r["revenue"], float)
```

:::hint
`df["unit_price"].isna().sum()` counts missing prices. Make a `revenue` column; its
`sum()` skips the missing ones. For the top item, group by `item`, sum `revenue` and use
`idxmax()`.
:::

:::solution
```python
import io
import pandas as pd

def report(csv_text):
    df = pd.read_csv(io.StringIO(csv_text))
    df["revenue"] = df["qty"] * df["unit_price"]
    by_item = df.groupby("item")["revenue"].sum()
    return {
        "rows": len(df),
        "missing_prices": int(df["unit_price"].isna().sum()),
        "revenue": float(df["revenue"].sum()),
        "top_item": by_item.idxmax(),
    }
```
`isna()` gives a boolean Series that is `True` for missing values, and its sum counts
them. The revenue of the price-less cake row is `NaN`, which both `sum()`s skip. Tea
earns 50 + 15 = 65, coffee 48 + 12 = 60 and cake 40, so `idxmax()` returns `"tea"`.
:::
:::

:::exercise [hard] Kepler in reverse
Kepler's third law, $T^2 = a^3$ (with $T$ in years and $a$ in AU), lets you predict an
orbital period from a distance. Write `predict_periods(df)` for a DataFrame with columns
`name`, `a_au` and `period_yr`. Return a new DataFrame with the columns `name`,
`predicted` ($a^{3/2}$, rounded to 2 decimals) and `error_pct` (the percentage error
$100 \times (\text{predicted} - T)/T$ computed from the *unrounded* prediction, rounded to 1
decimal), sorted from the largest absolute error to the smallest.

```python starter
import pandas as pd

def predict_periods(df):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({
    "name": ["Earth", "Mars", "Jupiter"],
    "a_au": [1.000, 1.524, 5.204],
    "period_yr": [1.000, 1.881, 11.86],
})
out = predict_periods(df)
assert list(out.columns) == ["name", "predicted", "error_pct"], f"got {list(out.columns)}"
assert list(out["name"]) == ["Jupiter", "Mars", "Earth"], f"got {list(out['name'])}"
assert list(out["predicted"]) == [11.87, 1.88, 1.0], f"got {list(out['predicted'])}"
assert list(out["error_pct"]) == [0.1, -0.0, 0.0] or list(out["error_pct"]) == [0.1, 0.0, 0.0], f"got {list(out['error_pct'])}"
assert len(df.columns) == 3, "do not change the input DataFrame"
```

:::hint
`df["a_au"] ** 1.5` is vectorised. To sort by absolute error, make a temporary column
`abs_err` with `.abs()`, sort with `sort_values("abs_err", ascending=False)`, then keep
only the three columns you need.
:::

:::solution
```python
import pandas as pd

def predict_periods(df):
    out = pd.DataFrame({"name": df["name"]})
    raw = df["a_au"] ** 1.5
    err = 100 * (raw - df["period_yr"]) / df["period_yr"]
    out["predicted"] = raw.round(2)
    out["error_pct"] = err.round(1)
    out["abs_err"] = err.abs()
    out = out.sort_values("abs_err", ascending=False)
    return out[["name", "predicted", "error_pct"]]
```
Building a fresh DataFrame leaves the input untouched. The error uses the unrounded
prediction `raw`, so rounding does not distort it. Sorting by a helper column and then
selecting the final columns is a very common pattern; the `abs_err` helper never leaves
the function.
:::
:::

:::summary
- A **Series** is a column of values sharing one **dtype**, with a label for each value (the **index**). A **DataFrame** is a table of Series that share an index.
- Operations are **vectorised**: `s * 2`, `s > 3` and `s.str.upper()` act on every value at once. Avoid looping over rows.
- `pd.read_csv` loads a table and converts numbers; inspect with `head`, `shape`, `info`, `describe` and `value_counts`.
- `df["col"]` gives a Series, `df[["a", "b"]]` a DataFrame. `.loc` selects by **label** (slices include the end); `.iloc` by **position** (slices exclude it).
- Missing values are `NaN`: they **propagate** through arithmetic but are **skipped** by summaries such as `sum`, `mean` and `count`.
- Most methods return a **new** object; assign the result back.
:::
