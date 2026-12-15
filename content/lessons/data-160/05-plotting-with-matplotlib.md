---
title: "Plotting with matplotlib"
minutes: 65
objectives:
  - "Explain why summary statistics are not enough and a plot is needed"
  - "Build plots with matplotlib's Figure and Axes objects: line, bar, histogram and scatter"
  - "Choose a chart type that fits the question, and label it so it can be read on its own"
  - "Recognise and avoid misleading plots: truncated axes, mismatched scales, cherry-picked ranges and bad binning"
---

In 1973 the statistician Francis Anscombe published four small datasets of eleven
points each. All four have the same mean of $x$ (9), the same mean of $y$ (7.50), the same
variances, the same correlation (0.816) and the same best-fit line, $y = 3 + 0.5x$. If
you only look at the numbers, they are the same data. Plot them, and they could hardly be
more different: one is a cloud around a line, one a smooth curve, one a perfect line with
a single outlier, and one a vertical stack with one far-away point. **Anscombe's
quartet** is the classic argument for this lesson's message: *always look at your data*.
Here is how to make pictures of data with **matplotlib**, Python's standard plotting
library, and how to make them clear and honest.

## Why plot? Anscombe's quartet

First the numbers. The quartet is a natural tidy table: one row per point, with a
`set` column saying which dataset it belongs to. Then one `groupby` gives the summaries:

```python run
import pandas as pd

x = [10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5]
data = {
    "I":   (x, [8.04, 6.95, 7.58, 8.81, 8.33, 9.96, 7.24, 4.26, 10.84, 4.82, 5.68]),
    "II":  (x, [9.14, 8.14, 8.74, 8.77, 9.26, 8.10, 6.13, 3.10, 9.13, 7.26, 4.74]),
    "III": (x, [7.46, 6.77, 12.74, 7.11, 7.81, 8.84, 6.08, 5.39, 8.15, 6.42, 5.73]),
    "IV":  ([8, 8, 8, 8, 8, 8, 8, 19, 8, 8, 8],
            [6.58, 5.76, 7.71, 8.84, 8.47, 7.04, 5.25, 12.50, 5.56, 7.91, 6.89]),
}
rows = [(name, xi, yi) for name, (xs, ys) in data.items() for xi, yi in zip(xs, ys)]
quartet = pd.DataFrame(rows, columns=["set", "x", "y"])

summary = quartet.groupby("set").agg(mean_x=("x", "mean"), var_x=("x", "var"),
                                     mean_y=("y", "mean"), var_y=("y", "var"))
summary["corr"] = [g["x"].corr(g["y"]) for _, g in quartet.groupby("set")]
print(summary.round(3))
```

Almost identical in every column. Now the picture:

```python run
import matplotlib.pyplot as plt
import pandas as pd

x = [10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5]
data = {
    "I":   (x, [8.04, 6.95, 7.58, 8.81, 8.33, 9.96, 7.24, 4.26, 10.84, 4.82, 5.68]),
    "II":  (x, [9.14, 8.14, 8.74, 8.77, 9.26, 8.10, 6.13, 3.10, 9.13, 7.26, 4.74]),
    "III": (x, [7.46, 6.77, 12.74, 7.11, 7.81, 8.84, 6.08, 5.39, 8.15, 6.42, 5.73]),
    "IV":  ([8, 8, 8, 8, 8, 8, 8, 19, 8, 8, 8],
            [6.58, 5.76, 7.71, 8.84, 8.47, 7.04, 5.25, 12.50, 5.56, 7.91, 6.89]),
}

fig, axes = plt.subplots(2, 2, figsize=(8, 6), sharex=True, sharey=True)
for ax, (name, (xs, ys)) in zip(axes.flat, data.items()):
    ax.scatter(xs, ys)
    ax.plot([3, 20], [3 + 0.5 * 3, 3 + 0.5 * 20], color="grey", linewidth=1)  # y = 3 + 0.5x
    ax.set_title(f"Dataset {name}")
for ax in axes[1]:
    ax.set_xlabel("x")
for ax in axes[:, 0]:
    ax.set_ylabel("y")
fig.suptitle("Anscombe's quartet: same statistics, different data")
fig.tight_layout()
plt.show()
print("Each panel has the same best-fit line, y = 3 + 0.5x.")
```

A mean, a variance and a correlation each compress a dataset into one number, and many
different datasets compress to the same numbers. Only a plot shows the shape: curvature,
outliers, clusters, gaps. Plot first, summarise second.

## Figures and Axes

matplotlib draws on a **Figure** (the whole image, like a sheet of paper) that holds one
or more **Axes** (each an individual plot with its own x and y axis; note the plural-looking
name means *one* plot). You create both at once with `plt.subplots()` and then call
methods on the Axes:

```text
┌──────────────────── Figure ───────────────────┐
│          title  (ax.set_title)                │
│   ┌─────────────── Axes ──────────────────┐   │
│ y │   ╱‾‾╲          legend (ax.legend)    │   │
│ l │  ╱    ╲    ╱‾                         │   │
│ a │ ╱      ╲__╱      lines, bars, points  │   │
│ b └───────────────────────────────────────┘   │
│ e   ticks and tick labels                     │
│ l          x label  (ax.set_xlabel)           │
└───────────────────────────────────────────────┘
```

```python run
import matplotlib.pyplot as plt

months = list(range(1, 13))
rain_mm = [30, 25, 40, 55, 70, 85, 95, 90, 70, 60, 45, 35]   # invented values

fig, ax = plt.subplots(figsize=(6, 3.5))
ax.plot(months, rain_mm, marker="o", label="Station A")
ax.set_xlabel("Month")
ax.set_ylabel("Rainfall (mm)")
ax.set_title("Monthly rainfall, Station A")
ax.set_xticks(months)
ax.legend()
plt.show()
print("Lines:", len(ax.lines), " y-axis range:", [round(float(v), 1) for v in ax.get_ylim()])
```

There is an older, shorter style, `plt.plot(...)`, `plt.xlabel(...)`, which draws on
"the current Axes" that pyplot keeps track of for you. It is fine for quick one-off
plots, but as soon as a figure has more than one Axes it becomes confusing which one you
are drawing on. This course uses the **object-oriented** style, `fig, ax = plt.subplots()`
and `ax.method(...)`, everywhere: every call says which plot it changes.

The four plot types you will use most:

| Method | Draws | Use it for |
|---|---|---|
| `ax.plot(x, y)` | connected line | change over an ordered quantity, usually time |
| `ax.scatter(x, y)` | separate points | the relationship between two numerical variables |
| `ax.bar(labels, heights)` | bars | comparing a number across categories |
| `ax.hist(values, bins=...)` | bars of counts | the distribution of one numerical variable |

## Choosing the chart: start from the question

A chart is an answer to a question. Decide the question first, and the chart usually
follows:

* **"How does it change over time?"** A **line chart**. The x-axis is time, in order;
  the line's slope shows change. Several lines on one Axes compare series.
* **"How do these categories compare?"** A **bar chart**. Sort the bars by value unless
  the categories have a natural order (months, sizes), and make the bars start at zero.
* **"How are the values spread out?"** A **histogram**: divide the range into **bins**
  (intervals) and draw a bar for the count in each. It shows the centre, the spread, any
  skew and any second peak.
* **"Are two variables related?"** A **scatter plot**, one point per row. Look for trend,
  curvature, clusters and outliers, as in Anscombe's quartet.

```python run
import matplotlib.pyplot as plt
import numpy as np

rng = np.random.default_rng(7)
waits = rng.exponential(scale=4.0, size=300)        # simulated waiting times, minutes

items = ["latte", "espresso", "croissant", "tea"]   # revenue from lesson 3's café table
revenue = [1708, 387, 270, 108]

fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.5))
left.bar(items, revenue)
left.set_ylabel("Revenue (SAR)")
left.set_title("Lattes earn most")

right.hist(waits, bins=20, edgecolor="white")
right.set_xlabel("Waiting time (minutes)")
right.set_ylabel("Number of customers")
right.set_title("Most waits are short; a few are long")
fig.tight_layout()
plt.show()
print(f"Median wait {np.median(waits):.1f} min, mean {waits.mean():.1f} min")
```

The histogram is **right-skewed**: a long tail of rare, long waits pulls the mean above
the median. That is exactly the kind of fact a single "average wait" hides.

:::example Comparing two cities through the year
**Problem.** Plot the monthly mean temperature of two cities so that a reader can see
which is warmer, when each peaks, and how much each varies over the year. (The data are
simulated: a smooth seasonal cycle for a hot desert city and a mild maritime one.)

**Plan.** Change over time, two series: a line chart with two lines on one Axes, a
legend, labelled axes with units, month names on the x-axis.

**Solution.**

1. Build a tidy DataFrame: one row per city per month.
2. Loop over the cities with `groupby`, drawing one line each with a `label`.
3. Label everything, set month names as tick labels, add a legend.
4. Print the range (warmest minus coolest month) per city to support what we see.

```python run
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

month = np.arange(1, 13)
season = np.cos(2 * np.pi * (month - 7) / 12)          # peaks in July
temps = pd.DataFrame({
    "city": ["Desert city"] * 12 + ["Maritime city"] * 12,
    "month": np.concatenate([month, month]),
    "temp_c": np.concatenate([27 + 8 * season, 10 + 5 * season]).round(1),
})

fig, ax = plt.subplots(figsize=(7, 4))
for city, g in temps.groupby("city"):
    ax.plot(g["month"], g["temp_c"], marker="o", label=city)
ax.set_xticks(month, ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                      "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
ax.set_ylabel("Mean temperature (°C)")
ax.set_title("The desert city is warmer all year and swings more (simulated data)")
ax.legend()
plt.show()

rng = temps.groupby("city")["temp_c"].agg(lambda s: s.max() - s.min())
print("Annual range (°C):", rng.to_dict())
```

**Check.** Both lines peak in July (month 7), as the cosine was built to do. The desert
line lies above the maritime one in every month, and its annual range is 16 °C against
10 °C, matching the amplitudes 8 and 5 we put in. The title states the finding, so a
reader who only glances at the chart still gets the message.
:::

## Making a plot clear

A good chart can be understood without reading the surrounding text. Check yours
against this list:

1. **Label both axes, with units**: "Temperature (°C)", not "temp".
2. **Use the title to say what the reader should see** ("Lattes earn most"), or at least
   exactly what is plotted.
3. **Make comparisons easy**: sort bars, put things to be compared next to each other,
   and use the *same scale* on panels that will be compared (`sharey=True`).
4. **Label lines directly or with a legend**; never make the reader guess which is which.
5. **Use colour with purpose** and pick colour-blind-friendly schemes: matplotlib's
   default colour cycle and its `viridis` colour map are designed with this in mind. Do not
   rely on red versus green alone.
6. **Remove clutter**: no 3D effects, no heavy grid, no decoration that carries no data.

Several related plots side by side, sharing their axes, are called **small multiples**.
They are often clearer than one crowded plot with many lines:

```python run
import matplotlib.pyplot as plt
import pandas as pd

rows = [("North", "Mon", 501.5), ("North", "Tue", 473.0), ("North", "Wed", 364.5),
        ("South", "Mon", 340.0), ("South", "Tue", 446.0), ("South", "Wed", 348.0)]
daily = pd.DataFrame(rows, columns=["branch", "day", "revenue"])

fig, axes = plt.subplots(1, 2, figsize=(8, 3.2), sharey=True)
for ax, (branch, g) in zip(axes, daily.groupby("branch")):
    ax.bar(g["day"], g["revenue"])
    ax.set_title(branch)
    ax.set_xlabel("Day")
axes[0].set_ylabel("Revenue (SAR)")
fig.suptitle("Daily revenue by branch (same y-scale on both panels)")
fig.tight_layout()
plt.show()
print("Shared y-limits:", axes[0].get_ylim() == axes[1].get_ylim())
```

To save a figure, call `fig.savefig("chart.png", dpi=200)` on your own computer (or
`"chart.svg"`, `"chart.pdf"` for sharp vector images in reports). On this page we save into
memory instead of a file, which works the same way:

```python run
import io
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(4, 3))
ax.plot([1, 2, 3], [2, 4, 3])
ax.set_xlabel("x"); ax.set_ylabel("y")
buffer = io.BytesIO()
fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
print("PNG size:", len(buffer.getvalue()), "bytes")
plt.close(fig)
```

`bbox_inches="tight"` trims empty margins. `plt.close(fig)` frees the memory of a figure
you no longer need, which matters when a program makes hundreds of plots.

pandas can also draw directly: `df.plot(x="month", y="temp_c", ax=ax)` or
`series.plot(kind="bar", ax=ax)` call matplotlib for you and add some labels
automatically. Passing `ax=` lets you keep control of the figure and finish it with the
usual `ax.set_...` calls.

## Honest plots

A plot can be accurate in every number and still mislead. The most common tricks, usually
made by accident:

**Truncated bar axes.** The length of a bar *is* its value, so a bar chart whose y-axis
starts at 47 makes 52 look several times bigger than 48. Bars must start at zero. (Line
charts and scatter plots show change and position, not length, so they may zoom in, as
long as the axis is clearly labelled.)

**Mismatched scales.** Two panels with different y-limits, placed side by side, invite a
false comparison. Share the axis, or say loudly that they differ.

**Raw totals instead of rates.** A larger city has more of almost everything. Compare
per person, per day or per sale when sizes differ.

**Cherry-picked ranges.** Choosing the start and end dates that make a trend look best
(or worst). Show the full available range, or explain the choice.

**Bad binning.** A histogram's shape depends on its bins: too few hide structure, too
many turn it into noise. Try several bin counts before choosing.

**Decoration that distorts.** 3D bars and tilted pies change apparent sizes, and pie
charts in general make it hard to compare slices of similar size. A sorted bar chart is
almost always clearer.

:::example Fixing a misleading bar chart
**Problem.** A poster shows "Support for the new timetable": 48% in March and 52% in
June, as bars on an axis from 47% to 53%. Show why it misleads and draw an honest
version. (The numbers are invented.)

**Plan.** Draw both versions side by side. Compute the visual ratio of bar heights
in each, and compare with the true ratio of the values.

**Solution.**

1. Left panel: bars with `ax.set_ylim(47, 53)`.
2. Right panel: bars with `ax.set_ylim(0, 100)`, the full range of a percentage.
3. The apparent ratio is (value − axis bottom) for each bar.

```python run
import matplotlib.pyplot as plt

months = ["March", "June"]
support = [48, 52]

fig, (bad, good) = plt.subplots(1, 2, figsize=(8, 3.2))
bad.bar(months, support, color="tab:red")
bad.set_ylim(47, 53)
bad.set_title("Misleading: axis starts at 47%")
good.bar(months, support, color="tab:blue")
good.set_ylim(0, 100)
good.set_title("Honest: axis starts at 0%")
for ax in (bad, good):
    ax.set_ylabel("Support (%)")
    for i, v in enumerate(support):
        ax.text(i, v, f"{v}%", ha="center", va="bottom")
fig.tight_layout()
plt.show()

print("True ratio June/March:", round(52 / 48, 2))
print("Apparent ratio on the misleading chart:", round((52 - 47) / (48 - 47), 2))
```

**Check.** June's support is about 8% higher than March's (ratio 1.08), but on the
truncated axis its bar looks five times taller. On the honest chart the bars look nearly
equal, which is the truth: a four-point change in a figure near one half. If the small
change *is* the story, a better chart is a line or dot plot of the change with a clearly
labelled, zoomed axis, or simply the sentence "support rose from 48% to 52%".
:::

```python run
import matplotlib.pyplot as plt
import numpy as np

rng = np.random.default_rng(3)
heights = np.concatenate([rng.normal(156, 5, 400), rng.normal(178, 5, 400)])  # simulated, cm

fig, axes = plt.subplots(1, 3, figsize=(10, 3), sharey=False)
for ax, bins in zip(axes, [4, 25, 200]):
    ax.hist(heights, bins=bins, edgecolor="white")
    ax.set_title(f"{bins} bins")
    ax.set_xlabel("Height (cm)")
axes[0].set_ylabel("Count")
fig.tight_layout()
plt.show()
print("Same 800 values. Only the middle panel shows the two peaks clearly.")
```

The simulated heights come from two groups with different averages. With 4 bins the two
peaks merge into one lump; with 200 bins random noise dominates; 25 bins shows the real
structure. There is no universally correct bin count, which is why you should try a few.

:::warning Common mistakes
1. **No labels or units.** A plot with axes called `x` and `y` (or nothing) cannot be
   read on its own. Always `set_xlabel`, `set_ylabel` and `set_title`.
2. **Bar charts that do not start at zero.** Bar length encodes value; a truncated axis
   exaggerates differences.
3. **Lines joining unordered categories.** A line between "tea" and "latte" suggests a
   trend between them. Use bars for categories, lines for ordered x such as time.
4. **Mixing up `plt.` and `ax.` calls** on figures with several Axes, so labels land on
   the wrong plot. Use the object-oriented style consistently.
5. **Comparing panels with different scales.** Use `sharey=True` (or `sharex=True`).
6. **Trusting one histogram.** The shape depends on the bins; try several.
7. **Making many figures without closing them.** Call `plt.close(fig)` when done, or
   memory fills up.
:::

:::quiz Quick check
- q: "You want to show how a city's monthly rainfall changed over ten years. Which chart fits best?"
  options: ["A pie chart of rainfall per year", "A line chart with time on the x-axis", "A histogram of the monthly values", "A scatter plot of month number against year"]
  answer: B
  solution: |
    1. The question is about change over time, an ordered quantity.
    2. A **line chart** with time on the x-axis shows that change directly: B.
    3. A pie chart shows parts of a whole, not change; a histogram shows the distribution of values but loses their order in time; D plots two time variables against each other and hides the rainfall itself.
- q: "Which of these make a chart misleading or harder to read? Select all that apply."
  type: multi
  options:
    - "A bar chart whose y-axis starts at 90 when the values are 92 and 95"
    - "Two side-by-side panels with different y-axis ranges, presented for comparison"
    - "Axis labels that include units"
    - "A line joining the bars of unrelated categories"
    - "Sorting the bars from largest to smallest"
  answer: [A, B, D]
  solution: |
    1. A: truncating a bar axis exaggerates differences, because bar length encodes value.
    2. B: different scales invite a false comparison between panels.
    3. C: units make a chart clearer, not worse.
    4. D: a line suggests an order or trend between categories that have none.
    5. E: sorting makes comparison easier.
    6. So **A, B and D**.
- q: "In `fig, axes = plt.subplots(2, 3)`, what is `axes.shape`?"
  options: ["`(3, 2)`", "`(2, 3)`", "`(6,)`", "`(1, 6)`"]
  answer: B
  solution: |
    1. `plt.subplots(nrows, ncols)` returns a grid of Axes as a NumPy array with shape `(nrows, ncols)`.
    2. So the shape is **(2, 3)**: 2 rows and 3 columns.
    3. A swaps them; C is the shape of `axes.flat` turned into a list; D is not produced by this call.
- q: "Four datasets have identical means, variances and correlations. What can you conclude?"
  options:
    - "They are the same data"
    - "Their scatter plots will look the same"
    - "Nothing about their shape: you must plot them to see it"
    - "They all lie on a straight line"
  answer: C
  solution: |
    1. Anscombe's quartet shows four datasets with matching summary statistics and very different shapes.
    2. Summaries compress the data, and many different datasets give the same summaries, so A and B do not follow.
    3. D is false: only one of Anscombe's sets is close to a line with scatter, and none lies exactly on one.
    4. The answer is **C**: look at the data.
:::

## Exercises

These exercises are checked by inspecting the Figure and Axes your function returns: how
many lines or bars it has, its labels and its axis limits.

:::exercise [easy] Label an Axes
Write `label(ax, xlabel, ylabel, title)` that sets the x label, y label and title of the
Axes `ax`, and returns `ax`.

```python starter
import matplotlib.pyplot as plt

def label(ax, xlabel, ylabel, title):
    pass
```

```python tests
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
out = label(ax, "Month", "Rainfall (mm)", "Rain at Station A")
assert out is ax, "return the same Axes"
assert ax.get_xlabel() == "Month"
assert ax.get_ylabel() == "Rainfall (mm)"
assert ax.get_title() == "Rain at Station A"
plt.close("all")
```

:::solution
```python
import matplotlib.pyplot as plt

def label(ax, xlabel, ylabel, title):
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    return ax
```
Each `set_` method changes the Axes in place. Returning `ax` lets callers chain the
function into other code; small helpers like this keep every chart in a report labelled
the same way.
:::
:::

:::exercise [easy] A line for each series
Write `two_lines(x, y1, y2, name1, name2)` that makes a new figure with one Axes, draws
`y1` and `y2` against `x` as two lines labelled `name1` and `name2`, adds a legend, and
returns `(fig, ax)`.

```python starter
import matplotlib.pyplot as plt

def two_lines(x, y1, y2, name1, name2):
    pass
```

```python tests
import matplotlib.pyplot as plt
fig, ax = two_lines([1, 2, 3], [4, 5, 6], [6, 5, 4], "rising", "falling")
assert len(ax.lines) == 2, f"expected 2 lines, found {len(ax.lines)}"
assert list(ax.lines[0].get_ydata()) == [4, 5, 6]
leg = ax.get_legend()
assert leg is not None, "add a legend"
assert [t.get_text() for t in leg.get_texts()] == ["rising", "falling"]
plt.close("all")
```

:::solution
```python
import matplotlib.pyplot as plt

def two_lines(x, y1, y2, name1, name2):
    fig, ax = plt.subplots()
    ax.plot(x, y1, label=name1)
    ax.plot(x, y2, label=name2)
    ax.legend()
    return fig, ax
```
Each `ax.plot` call adds one `Line2D` object to `ax.lines`. The `label=` argument is what
`ax.legend()` displays; without labels, the legend would be empty.
:::
:::

:::exercise [medium] A sorted bar chart
Write `sorted_bars(counts, ylabel)` where `counts` is a dictionary from category to
number. Draw a bar chart with the bars sorted from largest to smallest, label the y-axis
with `ylabel`, make sure the y-axis starts at 0, and return `(fig, ax)`.

```python starter
import matplotlib.pyplot as plt

def sorted_bars(counts, ylabel):
    pass
```

```python tests
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
fig, ax = sorted_bars({"tea": 18, "latte": 122, "espresso": 43, "croissant": 36}, "Units sold")
heights = [p.get_height() for p in ax.patches]
assert heights == [122, 43, 36, 18], f"bars should be sorted, largest first; got {heights}"
FigureCanvasAgg(fig).draw()
names = [t.get_text() for t in ax.get_xticklabels()]
assert names == ["latte", "espresso", "croissant", "tea"], f"got {names}"
assert ax.get_ylim()[0] == 0, "a bar chart's y-axis must start at 0"
assert ax.get_ylabel() == "Units sold"
plt.close("all")
```

:::hint
`sorted(counts.items(), key=lambda kv: kv[1], reverse=True)` gives the pairs in order.
Unzip them into two lists with `zip(*pairs)`. `ax.set_ylim(bottom=0)` fixes the bottom of
the axis.
:::

:::solution
```python
import matplotlib.pyplot as plt

def sorted_bars(counts, ylabel):
    pairs = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
    names = [k for k, v in pairs]
    values = [v for k, v in pairs]
    fig, ax = plt.subplots()
    ax.bar(names, values)
    ax.set_ylabel(ylabel)
    ax.set_ylim(bottom=0)
    return fig, ax
```
matplotlib places string categories on the x-axis in the order they are given, so
sorting the data sorts the bars. Bars normally start at 0 anyway, but setting it
explicitly guarantees it even if someone later adds a line or text that changes the
automatic limits.
:::
:::

:::exercise [medium] A histogram with a choice of bins
Write `histogram(values, bins, xlabel)` that draws a histogram of `values` with `bins`
bins, labels the x-axis with `xlabel` and the y-axis `"Count"`, and returns `(fig, ax)`.
Then use it to compare 5 and 30 bins on the simulated data in the starter.

```python starter
import matplotlib.pyplot as plt
import numpy as np

def histogram(values, bins, xlabel):
    pass

rng = np.random.default_rng(0)
values = np.concatenate([rng.normal(10, 1, 300), rng.normal(16, 1, 300)])
# try: histogram(values, 5, "Value"); histogram(values, 30, "Value"); plt.show()
```

```python tests
import matplotlib.pyplot as plt
import numpy as np
v = np.arange(100)
fig, ax = histogram(v, 10, "Score")
assert len(ax.patches) == 10, f"expected 10 bars, got {len(ax.patches)}"
assert sum(p.get_height() for p in ax.patches) == 100, "the bar heights should add up to the number of values"
assert ax.get_xlabel() == "Score" and ax.get_ylabel() == "Count"
fig2, ax2 = histogram(v, 3, "Score")
assert len(ax2.patches) == 3
plt.close("all")
```

:::solution
```python
import matplotlib.pyplot as plt
import numpy as np

def histogram(values, bins, xlabel):
    fig, ax = plt.subplots()
    ax.hist(values, bins=bins, edgecolor="white")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Count")
    return fig, ax
```
Each bin becomes one rectangle in `ax.patches`, and every value falls in exactly one
bin, so the heights add up to the number of values. With 5 bins the two peaks of the
simulated data blur together; with 30 they separate clearly.
:::
:::

:::exercise [hard] Count into bins by hand
A histogram is just counting. Write `bin_counts(values, edges)` that returns a list of
how many values fall in each bin, where `edges` is a sorted list of bin edges. Follow
NumPy's rule: bin `i` holds values with `edges[i] <= v < edges[i+1]`, **except** the last
bin, which also includes its right edge. Values outside all bins are ignored. Do not use
`np.histogram` (the tests compare with it).

```python starter
def bin_counts(values, edges):
    pass
```

```python tests
import numpy as np
vals = [0, 1, 1.5, 2, 2.9, 3, 5, -1, 3.0001]
edges = [0, 1, 2, 3]
assert bin_counts(vals, edges) == [1, 2, 3], f"got {bin_counts(vals, edges)}"
rng = np.random.default_rng(5)
data = list(rng.normal(0, 1, 500))
e = [-3, -2, -1, 0, 1, 2, 3]
expected = list(np.histogram(data, bins=e)[0])
assert bin_counts(data, e) == expected, "should match np.histogram"
assert bin_counts([], [0, 1]) == [0]
```

:::hint
Make a list of zeros, one per bin (`len(edges) - 1`). For each value, loop over the bins
and test the half-open interval; for the last bin use `<=` on the right. Remember to
`break` once a value has been placed.
:::

:::solution
```python
def bin_counts(values, edges):
    n_bins = len(edges) - 1
    counts = [0] * n_bins
    for v in values:
        for i in range(n_bins):
            last = (i == n_bins - 1)
            if edges[i] <= v < edges[i + 1] or (last and v == edges[i + 1]):
                counts[i] += 1
                break
    return counts
```
Half-open bins $[a, b)$ make sure a value on a shared edge, such as 1 or 2, is counted
once, in the bin to its right. The last bin is closed, $[a, b]$, so the maximum value is
not lost. In the first test, 0 lands in bin 0; 1 and 1.5 in bin 1; 2, 2.9 and 3 in bin 2;
−1, 5 and 3.0001 are outside. This simple counting is all `ax.hist` does before drawing.
:::
:::

:::exercise [hard] Small multiples with a shared scale
Write `small_multiples(df, group, x, y)` that draws one line plot of `y` against `x` for
each distinct value of the column `group`, side by side in a single row of Axes that
**share the y-axis**. Each Axes's title is its group's name, the groups appear in sorted
order, and the function returns `(fig, axes)`, where `axes` is a list of the Axes.

```python starter
import matplotlib.pyplot as plt
import pandas as pd

def small_multiples(df, group, x, y):
    pass
```

```python tests
import matplotlib.pyplot as plt
import pandas as pd
df = pd.DataFrame({
    "city": ["B"] * 3 + ["A"] * 3 + ["C"] * 3,
    "month": [1, 2, 3] * 3,
    "temp": [5, 6, 7, 30, 31, 33, 12, 15, 11],
})
fig, axes = small_multiples(df, "city", "month", "temp")
axes = list(axes)
assert len(axes) == 3, "one Axes per group"
assert [a.get_title() for a in axes] == ["A", "B", "C"], f"got {[a.get_title() for a in axes]}"
assert all(len(a.lines) == 1 for a in axes), "one line per Axes"
assert list(axes[0].lines[0].get_ydata()) == [30, 31, 33], "panel A should show city A's data"
assert axes[0].get_ylim() == axes[1].get_ylim() == axes[2].get_ylim(), "the y-axis must be shared"
plt.close("all")
```

:::hint
`groups = sorted(df[group].unique())`. Create the grid with
`plt.subplots(1, len(groups), sharey=True, squeeze=False)` and take the first row,
`axes[0]`, so the code works even with a single group. Then filter the rows of each group
with a mask.
:::

:::solution
```python
import matplotlib.pyplot as plt
import pandas as pd

def small_multiples(df, group, x, y):
    groups = sorted(df[group].unique())
    fig, grid = plt.subplots(1, len(groups), figsize=(3 * len(groups), 3),
                             sharey=True, squeeze=False)
    axes = list(grid[0])
    for ax, name in zip(axes, groups):
        part = df[df[group] == name].sort_values(x)
        ax.plot(part[x], part[y], marker="o")
        ax.set_title(str(name))
        ax.set_xlabel(x)
    axes[0].set_ylabel(y)
    return fig, axes
```
`sharey=True` links the y-limits of all panels, so city B's 5 to 7 °C sits low on the
same scale as city A's 30 °C: the comparison is honest. `squeeze=False` always returns a
2D grid, avoiding a special case when there is only one group. Sorting each group by `x`
makes sure the line is drawn left to right even if the rows were shuffled.
:::
:::

:::exercise [hard] An honest, annotated bar chart
Someone drew `values` for `categories` as bars on an axis from 95 to 100. Write
`honest_bar(categories, values, ylabel)` that redraws it properly: bars sorted from
largest to smallest, the y-axis from 0 to a little above the largest value (at most 10%
above), the y label set, and each bar labelled with its value as text (formatted with
`f"{v:g}"`, placed at the top of the bar). Return `(fig, ax)`.

```python starter
import matplotlib.pyplot as plt

def honest_bar(categories, values, ylabel):
    pass
```

```python tests
import matplotlib.pyplot as plt
fig, ax = honest_bar(["A", "B", "C"], [96.5, 99.0, 97.2], "Pass rate (%)")
assert [p.get_height() for p in ax.patches] == [99.0, 97.2, 96.5], "sort the bars, largest first"
lo, hi = ax.get_ylim()
assert lo == 0, "the axis must start at 0"
assert 99.0 <= hi <= 99.0 * 1.1, f"top of axis should be just above the largest value; got {hi}"
texts = sorted(t.get_text() for t in ax.texts)
assert texts == ["96.5", "97.2", "99"], f"label every bar with its value; got {texts}"
assert ax.get_ylabel() == "Pass rate (%)"
plt.close("all")
```

:::hint
Sort the pairs with `sorted(zip(values, categories), reverse=True)`. After drawing, use
`ax.text(i, v, f"{v:g}", ha="center", va="bottom")` for bar number `i`, then
`ax.set_ylim(0, max(values) * 1.05)`. Set the limits *after* adding text.
:::

:::solution
```python
import matplotlib.pyplot as plt

def honest_bar(categories, values, ylabel):
    pairs = sorted(zip(values, categories), reverse=True)
    vals = [v for v, c in pairs]
    cats = [c for v, c in pairs]
    fig, ax = plt.subplots()
    ax.bar(cats, vals)
    for i, v in enumerate(vals):
        ax.text(i, v, f"{v:g}", ha="center", va="bottom")
    ax.set_ylim(0, max(vals) * 1.05)
    ax.set_ylabel(ylabel)
    return fig, ax
```
Categorical bars sit at x positions 0, 1, 2, ..., so `ax.text(i, v, ...)` puts each label
at the top of bar `i`. The 5% headroom leaves space for the labels. On this honest scale
the three pass rates look almost the same, because they are: the differences are under
3 percentage points. The value labels keep the exact numbers available to anyone who
needs them, without exaggerating the gaps.
:::
:::

:::summary
- Summary statistics can hide everything that matters (**Anscombe's quartet**): plot your data before you summarise it.
- matplotlib draws on a **Figure** containing one or more **Axes**. Use `fig, ax = plt.subplots()` and call methods on `ax`: `plot`, `scatter`, `bar`, `hist`, `set_xlabel`, `set_ylabel`, `set_title`, `legend`.
- Pick the chart from the question: **line** for change over time, **bar** for comparing categories, **histogram** for a distribution, **scatter** for a relationship.
- Make plots readable on their own: labelled axes with units, a title that states the point, sorted bars, legends or direct labels, colour-blind-friendly colours, and shared scales for small multiples.
- Keep plots honest: bars start at zero, compared panels share scales, use rates when sizes differ, show the full range, and try several histogram bin counts.
- Save with `fig.savefig(...)` and free memory with `plt.close(fig)`.
:::
