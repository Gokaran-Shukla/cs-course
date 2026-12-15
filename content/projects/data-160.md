---
title: "Project: Analyse a dataset and report what you find"
---

In this module you learnt the whole everyday workflow of data analysis: get a table into
pandas, inspect it, clean it, ask it questions with filters and groups, and show the
answers in clear, honest plots. This project puts all of it together on a dataset you
choose, and ends with the part that makes analysis useful to anyone else: a short written
report. It takes a few evenings. If you cannot get a dataset onto your machine, a
practice dataset built into this page works for every step. A reference analysis of the
practice data is at the very end, folded away.

## What you'll build

A **reproducible analysis** of one dataset, made of two parts:

1. **Code** (a Python script or a Jupyter notebook) that loads the raw data, cleans it
   with a function that checks its own output, answers three or more questions, and makes
   **three plots** of different kinds.
2. **A short report** (400 to 800 words, plus the three plots) that a reader who has never
   seen the data can follow: what the data are, what you cleaned, what you found, and what
   the data cannot tell you.

A finished report might open like this:

```text
Who rides when? A year of bike hires (simulated data)

Data. 365 days of hires from one bike-share scheme, with the day's mean temperature and
rainfall. One row is one day. 5 rows were exported twice and removed; 11 temperatures
(8 blank, 3 error codes of -99) and 2 hire counts are missing and were left out of the
statistics that need them.

Finding 1. Hires follow the seasons: the July average (about 1,860 a day) is roughly
twice the February average (about 900)...
```

## Specification

Your project must:

1. Use a dataset with **at least 200 rows** and **at least 4 columns**, including at least
   one categorical (or date) column and at least one numerical column. Record where it
   came from, who published it, and its licence or terms of use.
2. State the **unit of observation** (what one row is) in the first lines of the report.
3. Run the **inspection checklist** from the cleaning lesson and record what you found:
   shape, types, missing values per column, category spellings, ranges, duplicates.
4. Clean the data in a **function** that takes the raw table and returns a new one, never
   editing the raw data, and ends with at least **three `assert`s** about the result
   (types, ranges, uniqueness of a key, number of rows).
5. Ask **at least three questions** and answer each with filtering, sorting or grouping.
   At least one answer must use `groupby` and one must compare groups.
6. Make **three plots of different kinds** (for example a line chart, a bar chart and a
   histogram or scatter plot). Each must have labelled axes with units, a title that says
   what to notice, and an honest scale.
7. Write the **report** with four parts: *Data*, *Cleaning*, *Findings* (one paragraph and
   one plot per finding, quoting the numbers your code computed) and *Limitations*.
8. Be **reproducible**: running your code from the top on the raw file must regenerate
   every number and plot in the report.

### The practice dataset

If you are working in the browser, or want to try the steps before choosing your own
data, this function builds a realistic practice table: a year of daily hires for a
city's bike-share scheme, **simulated** from a simple model of temperature, rain and
weekends, with deliberate mess added: blank and error-coded temperatures, failed counts,
numbers formatted as text and duplicated rows. Run it and look:

```python run
import numpy as np
import pandas as pd

def make_bike_data(seed=160):
    """Simulated daily bike hires for one year, with realistic mess."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    n = len(dates)
    doy = np.asarray(dates.dayofyear)
    temp = 17 + 9 * np.cos(2 * np.pi * (doy - 200) / 365) + rng.normal(0, 2.5, n)
    rain = np.where(rng.random(n) < 0.3, rng.gamma(2.0, 4.0, n), 0.0)
    weekend = np.asarray(dates.dayofweek) >= 5
    expected = (600 + 55 * temp - 30 * rain) * np.where(weekend, 0.75, 1.0)
    hires = rng.poisson(np.clip(expected, 30, None))
    df = pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "temp_c": temp.round(1),
        "rain_mm": rain.round(1),
        "hires": [f"{h:,}" for h in hires],
    })
    df.loc[rng.choice(n, 8, replace=False), "temp_c"] = np.nan   # sensor gaps
    df.loc[rng.choice(n, 3, replace=False), "temp_c"] = -99.0    # sensor error code
    df.loc[rng.choice(n, 2, replace=False), "hires"] = "n/a"     # counter failed
    df = pd.concat([df, df.sample(5, random_state=seed)])         # rows exported twice
    return df.reset_index(drop=True)

raw = make_bike_data()
print(raw.head(8))
print()
raw.info()
```

Because the data are simulated, your findings describe the model that generated them,
not a real city. That is fine for practice. Say so in the report's title.

## Leads

**First step.** Choose your dataset and load it, then do nothing else until you can say
in one sentence what a row is and print `df.shape`, `df.head()` and `df.info()`. Every
later step depends on that sentence.

Work in short cycles: one step, run, look at the output, then the next step. Keep the raw
table in a variable you never change (`raw`) and build everything from it.

### Lead 1: choosing a dataset

Pick data you are curious about: the questions come more easily. Good sources publish a
description of every column (a **data dictionary**) and a clear licence. Start small: a
few thousand rows is plenty.

:::hint
Well-documented public datasets that suit this project, all findable by name: the
**Palmer Penguins** data (three penguin species, measured by Kristen Gorman's team at
Palmer Station, Antarctica; 344 rows), the **Bike Sharing Dataset** in the UCI Machine
Learning Repository (two years of real hires from Washington, D.C.'s Capital Bikeshare,
the real-world cousin of the practice data), **Our World in Data**'s CO₂ and energy
datasets, the **World Bank World Development Indicators**, **Gapminder** country data,
your national weather service's historic station data (for example the UK **Met Office**
historic station data or the US **NOAA GHCN-Daily** records), or your city's open-data
portal (transport, air quality, libraries). Check the licence and note it in the report.
Avoid data about identifiable people.
:::

### Lead 2: loading it

On your own computer, `pd.read_csv("file.csv")` is all you need. In the browser you cannot
open files from your disk, so either use the practice data or paste a few hundred lines
of CSV into a string and read it with `io.StringIO`, as in the lessons.

:::hint
If `read_csv` fails or the columns look wrong, open the file in a text editor and look at
the first lines. Common fixes: `sep=";"` for semicolon-separated files (common in
countries that write decimals with a comma, which then also needs `decimal=","`),
`skiprows=n` for notes above the header, `encoding="latin-1"` for old files with accented
letters, and `na_values=[...]` for the dataset's own spellings of "missing". The data
dictionary often lists them. A browser-based alternative to installing Python is
**JupyterLite**, a Jupyter notebook that runs entirely in the browser and can open files
you upload to it.
:::

### Lead 3: inspecting and cleaning

Run the inspection checklist from the cleaning lesson and write each finding down as one
line of a *cleaning log*; it becomes the Cleaning section of your report. Then write
`clean(raw)` one fix at a time, rerunning the checklist on its output after each fix.

:::hint
For the practice data the checklist finds: `hires` is text (thousands separators and
`"n/a"`), `date` is text, `temp_c` has blanks and the error code `-99.0`, and some rows
are exact duplicates. Each needs one line in `clean`. End the function with assertions
that would catch a broken file next time, for example `assert df["date"].is_unique` and
`assert len(df) == 365`. A good test of your function: call it twice and check that the
second result equals the first (`clean(raw).equals(clean(raw))`), and that `raw` still has
its original shape afterwards.
:::

### Lead 4: asking questions

A good question can be answered from the table and the answer could surprise you. "Do
people hire more bikes on warm days?" is good; "Is cycling good?" is not answerable from a
table. Write three questions down *before* computing anything, so you are not tempted to
keep only the questions whose answers look exciting.

:::hint
Templates that almost always work: **over time** ("how does X change across the
year?": group by month or year), **between groups** ("is X higher for group A than B?":
group by a category and compare means *and* medians and sizes), **relationship** ("does X
rise with Y?": a scatter plot and `df["x"].corr(df["y"])`), **extremes** ("which are the
top 10, and what do they have in common?": `nlargest`). For each answer, print the
numbers that support it, with how many rows each was computed from.
:::

### Lead 5: three plots

Each plot answers one question. Decide the question first, then the chart: line for
change over time, bar for comparing categories, histogram for a distribution, scatter for
a relationship. Draw a rough version quickly, look at it, then polish.

:::hint
Use `fig, ax = plt.subplots()` and finish every plot with `set_xlabel`, `set_ylabel`
(with units) and a title that states the finding. For days of the week or months, put
the categories in their natural order: group, then `.reindex(["Monday", ..., "Sunday"])`.
For a scatter plot with two groups, call `ax.scatter` once per group with a `label=` and
add a legend. Save each figure with `fig.savefig("plot1.png", dpi=200,
bbox_inches="tight")` so you can put it in the report.
:::

### Lead 6: writing the report

Write for a busy, intelligent reader who has not seen the data. Lead with findings, not
with what you did. Every number in the text must come from your code; copy it from the
output, never retype it from memory.

:::hint
Use the four headings from the specification. A finding paragraph has three sentences:
the claim ("Hires fall by about a quarter at weekends"), the evidence with numbers and the
plot, and a caveat or an explanation ("this suggests most trips are commutes, though the
data cannot show trip purpose"). In *Limitations*, cover missing data, how the data were
collected, and the difference between **correlation and causation**: warm days have more
hires, but warmth also comes with longer days and holidays, so the data alone cannot show
that temperature *causes* the rise.
:::

## How to test

Data analysis has no single right output, but it has plenty of ways to be wrong. Check:

| Test | How | Catches |
|---|---|---|
| Cleaning assertions pass | run `clean(raw)` | broken assumptions, bad new files |
| Raw data untouched | `raw.shape` before and after cleaning | accidental in-place edits |
| Row accounting | rows in = rows out + rows removed (log each removal) | silent drops in merges or `dropna` |
| Totals agree | the sum of a grouped total equals the overall total | lost or double-counted rows |
| Two routes, one answer | compute one result two ways, e.g. a mask and a `groupby` | logic slips |
| Missing data reported | each statistic says how many rows it used | averages over a hidden subset |
| Plot checklist | labels, units, title, zero-based bars, shared scales | unreadable or misleading plots |
| Fresh run | restart Python and run everything from the top | results that depend on old variables |
| Reader test | give the report to a friend; ask them to state the three findings | unclear writing |

The fresh run catches the most common problem in notebooks: a result that only worked
because of a cell you ran earlier and later deleted.

## Stretch goals

* **Smoothing.** Daily data are noisy. Add a 7-day **rolling mean** with
  `series.rolling(7, center=True).mean()` to your line chart, and explain in the report
  what it hides as well as what it shows.
* **How sure are you?** Estimate the uncertainty of a difference between two group means
  with the **bootstrap**: resample the rows with replacement 1,000 times
  (`df.sample(frac=1, replace=True)`), recompute the difference each time and report the
  middle 95% of the results.
* **Join a second table.** Merge your data with a second source on a shared key (dates,
  country codes), checking row counts before and after, and answer a question that neither
  table could answer alone.
* **A reusable report.** Turn your code into functions so that running it on next year's
  file regenerates the whole report, plots included.
* **Show the uncertainty in a plot**: error bars with `ax.errorbar`, or a box plot of each
  group with `ax.boxplot` alongside the bar chart of means.

:::challenge Build your own
You now have the skills to work with almost any table. Here are directions that go
further, from projects you can start tonight to questions researchers are still working
on. Each has a lead.

1. **Same stats, different graphs.** In 2017 Justin Matejka and George Fitzmaurice showed
   (in *Same Stats, Different Graphs*) how to generate datasets with identical summary
   statistics but completely different shapes, including a dinosaur: the **Datasaurus
   Dozen**. *Lead:* start from one Anscombe dataset. Repeatedly nudge a random point by a
   tiny random amount and keep the move only if the mean, standard deviation and
   correlation are unchanged to two decimal places and the point moved closer to a target
   shape (say, a circle). First milestone: turn Anscombe's set I into a ring while keeping
   its statistics.
2. **Missing data, done properly.** Statisticians distinguish values *missing completely
   at random*, *missing at random* and *missing not at random* (Donald Rubin's 1976 paper
   *Inference and Missing Data*; Stef van Buuren's book *Flexible Imputation of Missing
   Data* is a readable guide). *Lead:* take a complete simulated column, delete values
   under each mechanism (for example, delete high incomes more often for "not at
   random"), and measure how far `dropna().mean()` and median filling are from the true
   mean. Plot the bias for each mechanism.
3. **How do people read charts?** William Cleveland and Robert McGill's 1984 paper
   *Graphical Perception* ranked how accurately people judge position, length, angle and
   area. *Lead:* build a small replication: generate 20 random pairs of values, draw each
   pair as two bars and as two pie slices, ask friends to estimate the ratio, and compare
   the errors. Tamara Munzner's book *Visualization Analysis and Design* explains the
   theory.
4. **Data that test themselves.** Professional pipelines declare a **schema** (columns,
   types, allowed ranges) and validate every new file against it. *Lead:* read Hadley
   Wickham's paper *Tidy Data* (2014), then look at the Python libraries **pandera** and
   **Great Expectations**. First milestone: write your own `validate(df, schema)` function,
   where `schema` is a dictionary like `{"temp_c": (float, -40, 55)}`, and use it in place
   of your assertions.
5. **Bigger data, faster tools.** pandas keeps the whole table in memory and runs one
   operation at a time. Newer tools such as **Polars** (dataframes on the **Apache Arrow**
   columnar format) and **DuckDB** (an in-process SQL database) are built for tables of
   hundreds of millions of rows. *Lead:* the **NYC Taxi and Limousine Commission (TLC) Trip
   Record Data** are published as large monthly files. Time the same `groupby` (mean fare
   per pickup hour) in pandas, Polars and DuckDB on one month, then on several, and plot
   time against rows.
6. **A climate anomaly chart.** Climate scientists plot temperature as an **anomaly**, the
   difference from a fixed baseline period such as 1961 to 1990, so stations with
   different climates can be compared. *Lead:* download one long-running station's monthly
   record from your national weather service or NOAA GHCN, compute each year's mean anomaly
   against the baseline, and draw it as a bar chart coloured by sign. Compare your chart
   with the Met Office **HadCRUT5** global series and discuss why one station is noisier.
:::

## Reference solution

Only open this after you have made a serious attempt of your own. It analyses the
practice dataset; your project will ask different questions of different data, so
compare the *structure* (load, inspect, clean with checks, question, plot, report) rather
than the details.

:::solution Show a reference analysis of the practice data
```python
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

def make_bike_data(seed=160):
    """Simulated daily bike hires for one year, with realistic mess."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    n = len(dates)
    doy = np.asarray(dates.dayofyear)
    temp = 17 + 9 * np.cos(2 * np.pi * (doy - 200) / 365) + rng.normal(0, 2.5, n)
    rain = np.where(rng.random(n) < 0.3, rng.gamma(2.0, 4.0, n), 0.0)
    weekend = np.asarray(dates.dayofweek) >= 5
    expected = (600 + 55 * temp - 30 * rain) * np.where(weekend, 0.75, 1.0)
    hires = rng.poisson(np.clip(expected, 30, None))
    df = pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "temp_c": temp.round(1),
        "rain_mm": rain.round(1),
        "hires": [f"{h:,}" for h in hires],
    })
    df.loc[rng.choice(n, 8, replace=False), "temp_c"] = np.nan
    df.loc[rng.choice(n, 3, replace=False), "temp_c"] = -99.0
    df.loc[rng.choice(n, 2, replace=False), "hires"] = "n/a"
    df = pd.concat([df, df.sample(5, random_state=seed)])
    return df.reset_index(drop=True)

# ---------------------------------------------------------------- 1. load and inspect
raw = make_bike_data()
print("Raw shape:", raw.shape)
print("Missing per column:", raw.isna().sum().to_dict())
print("Exact duplicate rows:", int(raw.duplicated().sum()))
print("Temperatures below -40:", int((raw["temp_c"] < -40).sum()))

# ---------------------------------------------------------------- 2. clean, with checks
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

def clean(raw):
    df = raw.drop_duplicates().copy()
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    hires = df["hires"].astype("string").str.replace(",", "", regex=False)
    df["hires"] = pd.to_numeric(hires, errors="coerce").astype(float)
    df["temp_c"] = df["temp_c"].where(df["temp_c"].between(-40, 55))  # -99 is an error code
    df = df.sort_values("date").reset_index(drop=True)
    df["month"] = df["date"].dt.month
    df["weekday"] = df["date"].dt.day_name()
    df["weekend"] = df["weekday"].isin(["Saturday", "Sunday"])
    df["wet"] = df["rain_mm"] > 0

    assert df["date"].is_unique, "one row per day"
    assert len(df) == 365, f"expected 365 days, got {len(df)}"
    assert (df["hires"].dropna() >= 0).all(), "hires cannot be negative"
    assert df["temp_c"].dropna().between(-40, 55).all()
    return df

bikes = clean(raw)
assert raw.shape == (370, 4), "the raw table must not change"
print("Clean shape:", bikes.shape,
      "| missing temps:", int(bikes["temp_c"].isna().sum()),
      "| missing hires:", int(bikes["hires"].isna().sum()))

# ---------------------------------------------------------------- 3. questions
# Q1: how do hires change through the year?
monthly = bikes.groupby("month")["hires"].mean()
# Q2: do weekends differ from weekdays?
by_day = bikes.groupby("weekday")["hires"].mean().reindex(DAYS)
weekend_mean = bikes.loc[bikes["weekend"], "hires"].mean()
weekday_mean = bikes.loc[~bikes["weekend"], "hires"].mean()
# Q3: how do temperature and rain relate to hires?
r = bikes["hires"].corr(bikes["temp_c"])
wet = bikes.groupby("wet")["hires"].agg(["mean", "median", "size"])

# ---------------------------------------------------------------- 4. three plots
names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
fig1, ax = plt.subplots(figsize=(8, 4))
ax.plot(bikes["date"], bikes["hires"], linewidth=0.6, color="lightgrey", label="Daily hires")
mid_month = pd.to_datetime([f"2025-{m:02d}-15" for m in monthly.index])
ax.plot(mid_month, monthly.values, marker="o", label="Monthly mean")
ax.set_ylim(bottom=0)
ax.set_xlabel("Date (2025)")
ax.set_ylabel("Bikes hired per day")
ax.set_title("Hires peak in July at about twice the February level")
ax.legend()

fig2, ax = plt.subplots(figsize=(7, 4))
ax.bar([d[:3] for d in DAYS], by_day.values,
       color=["tab:blue"] * 5 + ["tab:orange"] * 2)
ax.set_ylabel("Mean bikes hired per day")
ax.set_xlabel("Day of the week")
ax.set_title("Weekends are about a quarter quieter")

fig3, ax = plt.subplots(figsize=(7, 4))
for is_wet, g in bikes.groupby("wet"):
    ax.scatter(g["temp_c"], g["hires"], s=12, alpha=0.7,
               label="Rain" if is_wet else "Dry")
ax.set_xlabel("Mean temperature (°C)")
ax.set_ylabel("Bikes hired per day")
ax.set_title("Warmer days have more hires; rainy days fewer")
ax.legend()
plt.show()

# ---------------------------------------------------------------- 5. numbers for the report
print()
print(f"Busiest month: {names[monthly.idxmax() - 1]} ({monthly.max():.0f}/day); "
      f"quietest: {names[monthly.idxmin() - 1]} ({monthly.min():.0f}/day); "
      f"ratio {monthly.max() / monthly.min():.2f}")
print(f"Weekday mean {weekday_mean:.0f}, weekend mean {weekend_mean:.0f}: "
      f"{100 * (1 - weekend_mean / weekday_mean):.0f}% fewer at weekends")
print(f"Correlation of hires with temperature: r = {r:.2f} "
      f"(from {int(bikes[['hires', 'temp_c']].dropna().shape[0])} complete days)")
print(f"Dry days: mean {wet.loc[False, 'mean']:.0f} (n = {wet.loc[False, 'size']}); "
      f"wet days: mean {wet.loc[True, 'mean']:.0f} (n = {wet.loc[True, 'size']})")
```

The numbers it prints (your plots should look the same, since the data are generated
from a fixed seed):

```text
Busiest month: Jul (1861/day); quietest: Feb (900/day); ratio 2.07
Weekday mean 1470, weekend mean 1112: 24% fewer at weekends
Correlation of hires with temperature: r = 0.84 (from 352 complete days)
Dry days: mean 1427 (n = 263); wet days: mean 1218 (n = 102)
```

How it fits together:

* **Inspection before cleaning.** The first prints are the cleaning log: 5 duplicate
  rows, 8 blank and 3 error-coded temperatures, 2 failed counts and two text columns.
  Each becomes one line of `clean` and one sentence in the report.
* **`clean` never touches `raw`** and ends with four assertions; the `assert raw.shape`
  after the call proves the raw table survived. The error code −99 becomes missing
  instead of dragging the temperature statistics down.
* **Each question is a filter or a `groupby`**, and each printed number carries its
  sample size, so the report can say "from 352 complete days".
* **Three plot kinds for three questions**: a line chart (with the noisy daily values in
  grey behind the monthly means) for change over time, a bar chart in natural weekday
  order for comparing categories, a scatter plot split by rain for a relationship. Each
  title states the finding, the bars start at zero, and the line chart's axis does too, so
  the "twice as many" claim can be seen honestly.
* **Limitations for the report:** the data are simulated, so the findings describe the
  model; temperature and season are tangled together (summer is warm *and* has long
  evenings and holidays), so the correlation of 0.84 does not show that warmth alone
  causes the rise; and the wet-versus-dry comparison mixes seasons together, so a careful
  analysis would also compare wet and dry days *within* each month (in real data, rain is
  often more common in some seasons, which would tangle rain and temperature together).
:::
