---
title: "Filtering, sorting and grouping"
minutes: 65
objectives:
  - "Filter rows with boolean masks, combining conditions with `&`, `|`, `~`, `isin` and `between`"
  - "Sort by one or more columns and pick the top rows with `sort_values` and `nlargest`"
  - "Summarise groups with `groupby` and `agg` (the split-apply-combine pattern)"
  - "Make two-way summaries with `pivot_table`, per-group shares with `transform`, and join tables with `merge`"
---

A café owner with two branches sends you a week's sales and three questions: *Which
branch earns more? What sells best at each branch? On which days do lattes make up most
of the takings?* None of these needs anything fancier than three moves: **filter** (keep
only the rows you care about), **sort** (put them in order) and **group** (summarise
each group with a number). Almost every question asked of a table, from "which
experiment had the lowest noise?" to "which region's sales fell?", is some combination
of these three. By the end of this lesson each one will be a line of pandas.

Every example on this page uses the same small, invented table: sixteen rows, one per
item, per branch, per day.

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]
print(sales)
```

`pd.DataFrame(rows, columns=[...])` builds a table from a list of tuples, one tuple per
row: the row-oriented layout from the first lesson.

## Filtering with boolean masks

Comparing a column with a value gives a Series of `True`/`False` values, one per row.
That Series is called a **boolean mask**. Putting a mask inside square brackets keeps
exactly the rows where it is `True`:

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

mask = sales["item"] == "latte"
print(mask.head(4))                     # True/False per row
lattes = sales[mask]
print(lattes)
print()
print("Latte rows:", mask.sum(), " share of rows:", mask.mean())
```

Two neat facts follow from `True` being 1 and `False` being 0: `mask.sum()` **counts**
the matching rows, and `mask.mean()` gives the **proportion** of rows that match (here
6 of 16, or 0.375).

Notice that the filtered table keeps its original index labels (1, 4, 7, ...). That is
deliberate: each row remembers where it came from. If you want fresh labels
`0, 1, 2, ...`, call `.reset_index(drop=True)`.

## Combining conditions

To combine masks, use the operators `&` (and), `|` (or) and `~` (not). Python's words
`and`, `or` and `not` do **not** work on Series, because they need a single `True` or
`False`, and a Series holds many. And because `&` and `|` bind more tightly than `==` and
`>`, **each condition needs its own parentheses**:

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

north_big = sales[(sales["branch"] == "North") & (sales["qty"] >= 15)]
print(north_big)
print()
drinks = sales[sales["item"].isin(["espresso", "latte", "tea"])]
print("Drink rows:", len(drinks))
print("Not drinks:", len(sales[~sales["item"].isin(["espresso", "latte", "tea"])]))
mid = sales[sales["qty"].between(10, 15)]          # inclusive at both ends
print("Rows with 10 to 15 sold:", len(mid))
print("Items containing 'e':", sorted(sales.loc[sales["item"].str.contains("e"), "item"].unique()))
```

| You want rows where... | Write |
|---|---|
| a column equals a value | `df[df["c"] == v]` |
| both conditions hold | `df[(cond1) & (cond2)]` |
| either holds | `df[(cond1) | (cond2)]` |
| a condition does not hold | `df[~(cond)]` |
| the value is one of several | `df[df["c"].isin([a, b, c])]` |
| the value is in a range (inclusive) | `df[df["c"].between(lo, hi)]` |
| a text column contains a pattern | `df[df["c"].str.contains("x")]` |

To filter rows **and** pick columns in one step, use `.loc[mask, columns]`. This is also
the right way to change values in the selected rows, as you did in the last lesson's
exercises with `df.loc[mask, "size"] = "large"`.

## Sorting

`sort_values` returns the table sorted by one or more columns. Give a list of columns to
break ties, and a list of `ascending` flags to choose the direction of each:

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

print(sales.sort_values("revenue", ascending=False).head(3))
print()
by_branch = sales.sort_values(["branch", "revenue"], ascending=[True, False])
print(by_branch[["branch", "item", "day", "revenue"]].head(5))
print()
print(sales.nlargest(3, "qty")[["day", "branch", "item", "qty"]])
```

The second sort puts branches in alphabetical order and, *within* each branch, the
biggest revenue first. `nlargest(n, col)` and `nsmallest(n, col)` are shortcuts for
"sort and take the first `n`".

Text sorts alphabetically, which here happens to put `Mon`, `Tue`, `Wed` in the right
order; it would put `Fri` before `Mon`. For a real calendar order, use proper dates
(lesson 4) or an ordered categorical column.

## Grouping: split, apply, combine

"Total revenue per branch" means: **split** the rows into groups by branch, **apply** a
summary (sum) to each group's revenue, and **combine** the results into a new table.
This pattern is called **split-apply-combine**, and `groupby` does all three steps:

```text
   split by branch          apply sum         combine
 ┌ North rows ─────┐      ┌───────────┐
 │ 126, 308, 67.5, │ ───► │  1339.0   │ ─┐    branch  revenue
 │ 99, 350, 24,... │      └───────────┘  ├──► North   1339.0
 ├ South rows ─────┤      ┌───────────┐  │    South   1134.0
 │ 72, 238, 30,... │ ───► │  1134.0   │ ─┘
 └─────────────────┘      └───────────┘
```

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

print(sales.groupby("branch")["revenue"].sum())
print()
print(sales.groupby("item")["qty"].agg(["sum", "mean", "max"]))
print()
summary = sales.groupby("branch").agg(
    revenue=("revenue", "sum"),
    rows=("revenue", "size"),
    avg_qty=("qty", "mean"),
)
print(summary)
```

Read `sales.groupby("branch")["revenue"].sum()` left to right: *group the sales by
branch, take the revenue column, sum it per group*. The group keys become the **index**
of the result.

The last form is **named aggregation**: each keyword names an output column and gives a
pair `(input column, function)`. Useful functions include `"sum"`, `"mean"`,
`"median"`, `"min"`, `"max"`, `"count"` (non-missing values), `"size"` (all rows,
missing or not), `"nunique"` (distinct values) and `"first"`.

You can group by several columns at once. The result then has one row per *combination*,
and a two-level index. `reset_index()` turns the keys back into ordinary columns, which is
usually what you want before printing, plotting or saving:

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

per_branch_item = sales.groupby(["branch", "item"])["revenue"].sum().reset_index()
print(per_branch_item)
```

## Two-way tables and per-group shares

A long table of `(branch, item, revenue)` is tidy, but people read a **two-way table**
more easily: items down the side, branches across the top. `pivot_table` makes one,
grouping by two keys and spreading one of them across the columns:

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

table = pd.pivot_table(sales, index="item", columns="branch",
                       values="revenue", aggfunc="sum", fill_value=0)
print(table)
print()
sales["branch_total"] = sales.groupby("branch")["revenue"].transform("sum")
sales["share"] = (sales["revenue"] / sales["branch_total"]).round(3)
print(sales[["branch", "day", "item", "revenue", "branch_total", "share"]].head(6))
```

`fill_value=0` writes 0 where a combination never occurs. Be sure that 0 is the honest
answer: "no croissant rows" means zero croissant revenue, but "no temperature readings"
would not mean a temperature of zero.

The second half shows `transform`. Where `sum()` gives **one number per group**,
`transform("sum")` gives the group's number **on every row of that group**, so the
result lines up with the original table. That makes "what share of its branch's revenue
is this row?" a single division.

## Joining tables with merge

Real data rarely arrives in one table. Prices might live in a menu table and sales in
another, linked by the item name, a **key** shared by both. `merge` joins them, like
looking each sale up in the menu:

```python run
import pandas as pd

orders = pd.DataFrame({"item": ["latte", "tea", "scone", "latte"], "qty": [3, 1, 2, 5]})
menu = pd.DataFrame({"item": ["espresso", "latte", "tea"], "price": [9.0, 14.0, 6.0]})

inner = orders.merge(menu, on="item")                 # only items in both tables
left = orders.merge(menu, on="item", how="left")      # keep every order
print(inner)
print()
print(left)
print()
print("Orders with no price:", left["price"].isna().sum())
```

The default **inner join** silently drops the scone order, because scones are not on the
menu. A **left join** (`how="left"`) keeps every row of the left table and fills `NaN`
where nothing matched, so you can see and count the gap. Always check the number of rows
before and after a merge: if it drops, rows failed to match; if it grows, a key was
repeated in the right-hand table and rows were duplicated.

:::example Which branch earns more from lattes, and how much does it depend on them?
**Problem.** For each branch, find the total latte revenue, the branch's total revenue,
and the share of the branch's revenue that comes from lattes.

**Plan.** Total per branch is a `groupby`. Latte revenue per branch is a filter followed
by the same `groupby`. Two Series with the same index (branch) divide label by label.

**Solution.**

1. Group all rows by branch and sum revenue: `total`.
2. Filter to latte rows, group by branch, sum revenue: `latte`.
3. Divide `latte / total`; pandas lines the branches up by label.
4. Put the three Series side by side in a DataFrame.

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

total = sales.groupby("branch")["revenue"].sum()
latte = sales[sales["item"] == "latte"].groupby("branch")["revenue"].sum()
result = pd.DataFrame({"latte": latte, "total": total, "latte_share": (latte / total).round(3)})
print(result)
```

**Check.** North sold 22 + 25 + 18 = 65 lattes at 14, which is 910; its total is 1339,
so the share is 910 / 1339 ≈ 0.680. South sold 17 + 19 + 21 = 57 lattes, 798 out of
1134, a share of about 0.704. So North earns more from lattes in absolute terms, but
South depends on them slightly more. Both statements are true, and a good report gives
both.
:::

:::example The best-selling item at each branch
**Problem.** For each branch, name the item with the highest total revenue over the
week, and give that revenue.

**Plan.** First reduce the table to one row per `(branch, item)` with its total revenue.
Then, within each branch, keep the row with the largest revenue. Sorting and then taking
the first row of each group does exactly that.

**Solution.**

1. `groupby(["branch", "item"])["revenue"].sum().reset_index()` gives one row per pair.
2. Sort by revenue, largest first.
3. `groupby("branch").head(1)` keeps the first (largest) row of each branch.
4. As a cross-check, `idxmax` on the two-way table gives the same answer.

```python run
import pandas as pd

rows = [
    ("Mon", "North", "espresso", 14, 9.0), ("Mon", "North", "latte", 22, 14.0),
    ("Mon", "North", "croissant", 9, 7.5), ("Mon", "South", "espresso", 8, 9.0),
    ("Mon", "South", "latte", 17, 14.0),   ("Mon", "South", "tea", 5, 6.0),
    ("Tue", "North", "espresso", 11, 9.0), ("Tue", "North", "latte", 25, 14.0),
    ("Tue", "North", "tea", 4, 6.0),       ("Tue", "South", "croissant", 12, 7.5),
    ("Tue", "South", "latte", 19, 14.0),   ("Tue", "South", "espresso", 10, 9.0),
    ("Wed", "North", "latte", 18, 14.0),   ("Wed", "North", "croissant", 15, 7.5),
    ("Wed", "South", "latte", 21, 14.0),   ("Wed", "South", "tea", 9, 6.0),
]
sales = pd.DataFrame(rows, columns=["day", "branch", "item", "qty", "price"])
sales["revenue"] = sales["qty"] * sales["price"]

pairs = sales.groupby(["branch", "item"])["revenue"].sum().reset_index()
best = pairs.sort_values("revenue", ascending=False).groupby("branch").head(1)
print(best.sort_values("branch"))
print()
wide = pairs.pivot(index="item", columns="branch", values="revenue")
print("Cross-check:", dict(wide.idxmax()))
```

**Check.** Lattes win at both branches (910 and 798), far ahead of espresso in second
place (225 and 162). The two-way table also shows a contrast the "best item" answer hides:
tea earns only 24 at North but 84 at South, nearly as much as South's croissants (90).
Such contrasts are easy to spot in a two-way table. (`pivot` is `pivot_table` without aggregation, for when each combination occurs
once.)
:::

:::warning Common mistakes
1. **`and`/`or` instead of `&`/`|`.** `df[(a > 1) and (b < 2)]` raises
   `ValueError: The truth value of a Series is ambiguous`. Use `&`, `|` and `~`.
2. **Missing parentheses.** `df[df["a"] > 1 & df["b"] < 2]` is parsed as
   `df["a"] > (1 & df["b"]) < 2` and gives nonsense or an error. Bracket every condition.
3. **`=` instead of `==`.** `df[df["item"] = "latte"]` is a `SyntaxError`.
4. **Forgetting that sorting and filtering return new tables.** `sales.sort_values("qty")`
   on its own line changes nothing; assign the result.
5. **Confusing `count` and `size`.** `count` skips missing values; `size` counts every row.
   If they differ, you have missing data.
6. **Averaging averages.** The mean of per-day means is not the overall mean when days
   have different numbers of rows. Compute from the raw rows, or weight by the counts.
7. **Unchecked merges.** An inner join drops unmatched rows silently, and a repeated key
   duplicates rows. Compare `len()` before and after every merge.
:::

:::quiz Quick check
- q: "Which expression keeps the rows where `qty` is above 10 **and** `branch` is `\"South\"`?"
  options:
    - "`df[df['qty'] > 10 and df['branch'] == 'South']`"
    - "`df[(df['qty'] > 10) & (df['branch'] == 'South')]`"
    - "`df[df['qty'] > 10 & df['branch'] == 'South']`"
    - "`df[(df['qty'] > 10) | (df['branch'] == 'South')]`"
  answer: B
  solution: |
    1. Element-wise "and" on Series is `&`, and each condition must be in parentheses because `&` binds more tightly than `>` and `==`.
    2. **B** does both.
    3. A uses `and`, which raises "truth value of a Series is ambiguous".
    4. C has no parentheses, so Python first computes `10 & df['branch']`, which fails.
    5. D uses `|`, which keeps rows matching either condition.
- q: "`s = pd.Series([3, 8, 12, 15])`. What is `s.between(8, 12).sum()`?"
  options: ["`1`", "`2`", "`20`", "`3`"]
  answer: B
  solution: |
    1. `between` is inclusive at both ends by default.
    2. The mask is `[False, True, True, False]`.
    3. Its sum counts the `True`s: **2**. A treats the ends as exclusive; C adds the values 8 and 12; D wrongly includes 15.
- q: "A column `score` in a 10-row table has 2 missing values. In `df.groupby('team').agg(a=('score', 'count'), b=('score', 'size'))`, what are the column totals of `a` and `b`?"
  options: ["`a` = 10, `b` = 8", "`a` = 8, `b` = 10", "both 10", "both 8"]
  answer: B
  solution: |
    1. `count` counts non-missing values: 10 − 2 = 8 in total.
    2. `size` counts rows, missing or not: 10 in total.
    3. So **B**. A swaps them; C and D ignore the difference between the two.
- q: "Which statements about `groupby(...)['x'].transform('mean')` are true? Select all that apply."
  type: multi
  options:
    - "It returns one value per row of the original table"
    - "It returns one value per group"
    - "Each row gets the mean of its own group"
    - "It changes the original table in place"
  answer: [A, C]
  solution: |
    1. `transform` broadcasts each group's result back onto the group's rows, so the output has the same length as the original table: A is true and B is false (B describes `.mean()`).
    2. Each row receives its own group's mean: C is true.
    3. Like most pandas methods, it returns a new Series; you must assign it to a column yourself, so D is false.
    4. The answer is **A and C**.
:::

## Exercises

:::exercise [easy] Cheap items
Write `cheap_items(df, max_price)` that returns a sorted list of the **distinct** item
names whose `price` is at most `max_price`.

```python starter
import pandas as pd

def cheap_items(df, max_price):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({"item": ["tea", "latte", "tea", "croissant", "espresso"],
                   "price": [6.0, 14.0, 6.0, 7.5, 9.0]})
assert cheap_items(df, 8) == ["croissant", "tea"], f"got {cheap_items(df, 8)}"
assert cheap_items(df, 9) == ["croissant", "espresso", "tea"], "the limit is inclusive"
assert cheap_items(df, 1) == []
```

:::solution
```python
import pandas as pd

def cheap_items(df, max_price):
    return sorted(df.loc[df["price"] <= max_price, "item"].unique())
```
`.loc[mask, "item"]` filters rows and picks the column in one step; `unique()` removes the
repeated tea; `sorted` turns the result into an ordered Python list.
:::
:::

:::exercise [easy] Counting with a mask
Write `count_busy(df, branch, min_qty)` that returns how many rows belong to `branch`
**and** have `qty` of at least `min_qty`, as a plain `int`.

```python starter
import pandas as pd

def count_busy(df, branch, min_qty):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({"branch": ["North", "North", "South", "North", "South"],
                   "qty": [14, 22, 30, 9, 8]})
assert count_busy(df, "North", 10) == 2, f"got {count_busy(df, 'North', 10)}"
assert count_busy(df, "South", 10) == 1
assert count_busy(df, "North", 100) == 0
assert isinstance(count_busy(df, "North", 10), int)
```

:::solution
```python
import pandas as pd

def count_busy(df, branch, min_qty):
    mask = (df["branch"] == branch) & (df["qty"] >= min_qty)
    return int(mask.sum())
```
The two conditions are combined with `&`, each in parentheses. Summing a boolean mask
counts its `True` values; there is no need to build the filtered table at all.
:::
:::

:::exercise [medium] Top rows with a tie-breaker
Write `top_rows(df, n)` that returns the `n` rows with the largest `revenue`. Break ties
by `item` in alphabetical order. The result must have a fresh index `0, 1, 2, ...`.

```python starter
import pandas as pd

def top_rows(df, n):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({"item": ["tea", "latte", "cake", "espresso", "bun"],
                   "revenue": [60.0, 140.0, 60.0, 90.0, 20.0]})
out = top_rows(df, 3)
assert list(out["item"]) == ["latte", "espresso", "cake"], f"got {list(out['item'])}"
assert list(out.index) == [0, 1, 2], "reset the index"
assert len(top_rows(df, 10)) == 5, "asking for more rows than exist returns them all"
assert list(df["item"]) == ["tea", "latte", "cake", "espresso", "bun"], "do not change the input"
```

:::hint
Sort by two columns, `["revenue", "item"]`, with `ascending=[False, True]`. Then
`head(n)` and `reset_index(drop=True)`.
:::

:::solution
```python
import pandas as pd

def top_rows(df, n):
    out = df.sort_values(["revenue", "item"], ascending=[False, True])
    return out.head(n).reset_index(drop=True)
```
Tea and cake both have revenue 60; the second sort key puts `cake` first. `drop=True`
discards the old labels instead of keeping them as a column. `nlargest` would not do here,
because it cannot break ties on a second column in a chosen direction.
:::
:::

:::exercise [medium] Revenue per branch and day
Write `branch_day(df)` for a table with columns `branch`, `day` and `revenue`. Return a
DataFrame with **columns** `branch`, `day` and `revenue` (the total per pair), sorted by
branch and then day, with a fresh index.

```python starter
import pandas as pd

def branch_day(df):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({
    "branch": ["S", "N", "N", "S", "N"],
    "day": ["Tue", "Mon", "Mon", "Mon", "Tue"],
    "revenue": [5.0, 10.0, 2.5, 4.0, 1.0],
})
out = branch_day(df)
assert list(out.columns) == ["branch", "day", "revenue"], f"got {list(out.columns)}"
assert out.values.tolist() == [["N", "Mon", 12.5], ["N", "Tue", 1.0], ["S", "Mon", 4.0], ["S", "Tue", 5.0]], f"got {out.values.tolist()}"
assert list(out.index) == [0, 1, 2, 3]
```

:::solution
```python
import pandas as pd

def branch_day(df):
    return df.groupby(["branch", "day"])["revenue"].sum().reset_index()
```
Grouping by two keys gives one row per combination, and `groupby` sorts the keys by
default, so the order is already branch then day. `reset_index()` moves the two keys from
the index back into columns and numbers the rows from 0.
:::
:::

:::exercise [hard] Share of the branch
Write `add_share(df)` for a table with columns `branch` and `revenue`. Return a copy with
a new column `share`: each row's revenue divided by the total revenue of its branch,
rounded to 3 decimals. Within each branch the shares must add up to (about) 1.

```python starter
import pandas as pd

def add_share(df):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({"branch": ["N", "S", "N", "N", "S"],
                   "revenue": [50.0, 30.0, 25.0, 25.0, 90.0]})
out = add_share(df)
assert list(out["share"]) == [0.5, 0.25, 0.25, 0.25, 0.75], f"got {list(out['share'])}"
assert "share" not in df.columns, "return a copy; do not change the input"
assert abs(out.groupby("branch")["share"].sum() - 1).max() < 0.01
```

:::hint
`df.groupby("branch")["revenue"].transform("sum")` gives each row its branch total, lined
up with the original rows.
:::

:::solution
```python
import pandas as pd

def add_share(df):
    out = df.copy()
    total = out.groupby("branch")["revenue"].transform("sum")
    out["share"] = (out["revenue"] / total).round(3)
    return out
```
Branch N totals 100 and S totals 120. `transform` puts 100 on every N row and 120 on
every S row, so a single vectorised division gives the shares. With `.sum()` instead of
`.transform("sum")` you would get a two-row Series indexed by branch, which does not line
up with the five rows.
:::
:::

:::exercise [hard] The best item in each group
Write `best_per_group(df, group, item, value)` that returns a dictionary mapping each
value of column `group` to the `item` with the largest **total** `value` in that group.
If two items tie, choose the one that comes first alphabetically.

```python starter
import pandas as pd

def best_per_group(df, group, item, value):
    pass
```

```python tests
import pandas as pd
df = pd.DataFrame({
    "branch": ["N", "N", "N", "S", "S", "S", "S"],
    "item":   ["tea", "latte", "tea", "bun", "cake", "bun", "cake"],
    "revenue": [30, 50, 30, 10, 15, 10, 5],
})
got = best_per_group(df, "branch", "item", "revenue")
assert got == {"N": "tea", "S": "bun"}, f"N: tea 60 beats latte 50; S: bun 20 ties cake 20, bun first; got {got}"
df2 = pd.DataFrame({"g": ["x"], "i": ["only"], "v": [1]})
assert best_per_group(df2, "g", "i", "v") == {"x": "only"}
```

:::hint
Total first: `groupby([group, item])[value].sum().reset_index()`. Then sort by
`[group, value, item]` with `ascending=[True, False, True]`, and keep the first row of
each group with `groupby(group).head(1)`. Finally build the dictionary with `zip`.
:::

:::solution
```python
import pandas as pd

def best_per_group(df, group, item, value):
    totals = df.groupby([group, item])[value].sum().reset_index()
    ordered = totals.sort_values([group, value, item], ascending=[True, False, True])
    best = ordered.groupby(group).head(1)
    return dict(zip(best[group], best[item]))
```
The common mistake is to look for the single largest *row* (latte's 50) rather than the
largest *total* (tea's 30 + 30 = 60), which is why we group by `(group, item)` first.
Sorting by value descending and then by item ascending puts the winner, with ties broken
alphabetically, at the top of each group, and `head(1)` keeps it.
:::
:::

:::exercise [hard] A checked merge
Write `price_orders(orders, menu)`. `orders` has columns `item` and `qty`; `menu` has
`item` and `price`. Return a tuple `(table, unmatched)` where `table` is every order with
its price and a `cost` column (`qty * price`; missing where there is no price), in the
original order of `orders`, and `unmatched` is the sorted list of distinct ordered items
missing from the menu. Raise a `ValueError` if the menu lists any item more than once,
because then the merge would duplicate orders.

```python starter
import pandas as pd

def price_orders(orders, menu):
    pass
```

```python tests
import pandas as pd
orders = pd.DataFrame({"item": ["latte", "scone", "tea", "scone", "muffin"], "qty": [2, 1, 3, 2, 1]})
menu = pd.DataFrame({"item": ["latte", "tea", "espresso"], "price": [14.0, 6.0, 9.0]})
table, missing = price_orders(orders, menu)
assert len(table) == len(orders), "a left join keeps every order"
assert list(table["item"]) == ["latte", "scone", "tea", "scone", "muffin"]
assert table["cost"].iloc[0] == 28.0 and table["cost"].iloc[2] == 18.0
assert table["cost"].isna().sum() == 3
assert missing == ["muffin", "scone"], f"got {missing}"
bad_menu = pd.DataFrame({"item": ["latte", "latte"], "price": [14.0, 15.0]})
try:
    price_orders(orders, bad_menu)
    assert False, "a duplicated menu item should raise ValueError"
except ValueError:
    pass
```

:::hint
`menu["item"].duplicated().any()` tells you whether any item repeats. Use
`merge(..., how="left")`. The unmatched items are the rows whose `price` is missing after
the merge.
:::

:::solution
```python
import pandas as pd

def price_orders(orders, menu):
    if menu["item"].duplicated().any():
        raise ValueError("menu lists an item more than once")
    table = orders.merge(menu, on="item", how="left")
    table["cost"] = table["qty"] * table["price"]
    unmatched = sorted(table.loc[table["price"].isna(), "item"].unique())
    return table, unmatched
```
A left join keeps every order, in order, and leaves `NaN` where the menu has no match;
`NaN` times a quantity stays `NaN`, so the missing costs are visible rather than silently
zero. Checking the key for duplicates *before* merging stops one order from turning into
two. pandas can do this check for you: `merge(..., validate="many_to_one")` raises an error
if the right-hand key repeats.
:::
:::

:::summary
- A **boolean mask** is a Series of `True`/`False`; `df[mask]` keeps the `True` rows. `mask.sum()` counts matches and `mask.mean()` gives their proportion.
- Combine conditions with `&`, `|` and `~`, with **every condition in parentheses**; `isin`, `between` and `.str.contains` cover common cases. Use `.loc[mask, cols]` to filter and select (or change) in one step.
- `sort_values` sorts by one or more columns with per-column directions; `nlargest`/`nsmallest` take the top rows; `reset_index(drop=True)` renumbers.
- `groupby` performs **split-apply-combine**; named aggregation (`agg(new=("col", "func"))`) builds tidy summaries; `reset_index()` turns group keys back into columns.
- `pivot_table` makes two-way tables; `transform` returns a per-group result on every row, which makes shares and comparisons with the group easy.
- `merge` joins tables on a key. Prefer `how="left"` when you must keep every row, and check row counts and key uniqueness around every merge.
:::
