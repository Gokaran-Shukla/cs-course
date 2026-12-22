---
title: "Figures and presentations"
minutes: 85
objectives:
  - "Design a figure around one message, choosing the chart that makes the intended comparison easy"
  - "Avoid misleading axes and show uncertainty honestly, saying what error bars mean"
  - "Choose accessible colours, using perceptually uniform colour maps and checking contrast ratios"
  - "Write self-contained captions and report numbers with sensible precision"
  - "Plan, structure and deliver a research talk that makes people want to read the paper"
---

Two papers report the same result. In one, the main figure is a bar chart whose vertical
axis starts at 95, so a 2% gain looks like a doubling; the bars have no error bars, the
colours are red and green, and the caption says "Results." In the other, the figure plots
every run as a dot, marks the baseline with a dashed line, uses colours a colour-blind
reader can tell apart, and has a caption that states the finding in one sentence. Same
data; one invites trust and the other invites suspicion. Figures and talks are where most
people actually meet your research: a busy reader looks at your figures before reading
your text, and many more people hear your talk than read your paper. This lesson is about
making both honest and clear.

## One figure, one message

Before plotting, write the sentence the figure should prove. "Sieve fetches fewer bytes
than every baseline on all three traces." "Latency grows linearly with load until 80%
utilisation, then explodes." Then pick the chart that makes *that comparison* easy for the
eye. People judge positions along a common axis most accurately, lengths a little less,
and angles, areas and colour shades much less accurately (William Cleveland and Robert
McGill's experiments on graphical perception, 1984). So:

| You want to show | Good choice | Avoid |
|---|---|---|
| A few values compared | dot plot or bar chart from zero | pie charts, 3D bars |
| A trend over a continuous variable | line plot | bars for continuous data |
| A distribution, or results over many runs | box plot, violin, or all points (strip plot) | a single bar of the mean |
| Ratios (speedups, slowdowns) | log scale, with a line at 1 | linear scale, where 0.5× and 2× look unequal |
| Two variables' relationship | scatter plot | two lines on two different y-axes |
| A matrix of values | heat map with a perceptually uniform colour map | rainbow colour maps |

Edward Tufte's *The Visual Display of Quantitative Information* (1983) adds a principle:
maximise the **data-ink ratio**, the share of the ink that shows data. Heavy grid lines,
shading, 3D effects and decorations (Tufte's **chartjunk**) cost the reader attention and
carry nothing.

## Honest axes and honest uncertainty

Two decisions make most misleading figures misleading: the axis range and the error bars.

**Axes.** A bar's *length* encodes its value, so a bar chart must start at zero; a cut axis
exaggerates differences. A dot or line plot encodes values by *position*, so it may zoom in,
as long as the axis is clearly labelled. For **ratios** use a **logarithmic scale**: on a
linear scale a 2× speedup sits one unit above 1 while a 2× slowdown (0.5) sits only half a
unit below, so slowdowns look small. On a log scale they are symmetric.

```python run
import matplotlib.pyplot as plt

bench = ["parse", "sort", "graph", "json", "regex", "matmul"]
speed = [1.10, 1.05, 0.50, 1.02, 2.00, 8.0]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
ax1.bar(bench, speed, color=["red", "green", "blue", "orange", "purple", "cyan"])
ax1.set_title("Misleading: linear scale, no reference")

order = sorted(range(len(speed)), key=lambda i: speed[i])
ax2.scatter([speed[i] for i in order], [bench[i] for i in order], color="#0072B2", zorder=3)
ax2.axvline(1, color="grey", ls="--", lw=1)
ax2.set_xscale("log")
ax2.set_xticks([0.5, 1, 2, 4, 8], ["0.5×", "1×", "2×", "4×", "8×"])
ax2.set_xlabel("speedup over baseline (log scale; left of the line = slower)")
ax2.set_title("Honest: log scale, sorted, reference line")
plt.tight_layout()
plt.show()
print("On the linear plot, 'graph' (2x slower) looks like a small dip; "
      "on the log plot it is as far from 1x as 'regex' (2x faster).")
```

**Uncertainty.** Experiments in computer science are noisy: run times vary with caches,
scheduling and thermal state; model accuracy varies with the random seed. A single number
hides that. Show **variation** and say **what your error bars mean**, because three common
choices differ a lot:

* **Standard deviation** (SD): the spread of individual runs. It does not shrink with more
  runs.
* **Standard error** (SE) $= \mathrm{SD}/\sqrt{n}$: the uncertainty of the mean. It shrinks
  as you add runs.
* **95% confidence interval** (CI): roughly mean $\pm\, t \cdot \mathrm{SE}$, with $t$ from
  the t-distribution (about 2.78 for 5 runs, approaching 1.96 for many).

```python run
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt

rng = np.random.default_rng(3)
runs = {"baseline": rng.normal(100, 6, 5), "ours": rng.normal(93, 6, 5)}   # ms, 5 runs each

fig, ax = plt.subplots(figsize=(6, 4))
for k, (name, x) in enumerate(runs.items()):
    n, m, sd = len(x), x.mean(), x.std(ddof=1)
    se = sd / np.sqrt(n)
    ci = stats.t.ppf(0.975, n - 1) * se
    print(f"{name:8s} mean {m:6.1f}  SD {sd:4.1f}  SE {se:4.1f}  95% CI ±{ci:4.1f}")
    ax.scatter([k] * n, x, color="grey", alpha=0.7, label="individual runs" if k == 0 else None)
    ax.errorbar(k + 0.15, m, yerr=ci, fmt="o", color="#D55E00", capsize=5,
                label="mean ± 95% CI" if k == 0 else None)
ax.set_xticks([0, 1], list(runs))
ax.set_ylabel("latency (ms), lower is better")
ax.legend()
plt.show()
```

With five runs each, the confidence intervals overlap a lot: the data do not yet show that
"ours" is faster, whatever the means say. Plotting the individual runs next to the summary
lets the reader see that directly. (The next module, res-401, treats the statistics of
noisy measurements properly.)

:::example Redesigning a misleading figure
**Problem.** A draft's main figure is a bar chart of accuracy for five methods on a single
test set, with the y-axis from 90% to 92%. The authors' method is the tallest bar, coloured
bright red; the rest are grey. Each method was trained once. The caption reads "Accuracy of
all methods." What is wrong, and what should replace it?

**Plan.** Check the figure against the principles: message, axis, uncertainty, colour,
caption.

**Solution.**

1. **Axis.** Bars from 90% exaggerate gaps of tenths of a percent into large visual
   differences. Either start the bars at zero (and the differences vanish, which may be
   the honest picture), or switch to a dot plot that may zoom in with a clearly labelled
   axis.
2. **Uncertainty.** One training run per method shows nothing about seed-to-seed variation,
   which for many models is a few tenths of a percent, the size of the differences shown.
   Train each method with several seeds (say 5) and plot every run plus a mean with a
   confidence interval.
3. **Colour.** Highlighting your own method is fine, but red should not be the *only* cue;
   add a label or marker shape so readers who cannot see red still find it.
4. **Caption.** "Accuracy of all methods" states the content, not the finding. A better
   caption: *"Test accuracy over five seeds (dots) with mean and 95% CI. Our method is the
   most accurate on average, but its interval overlaps those of methods B and C."*

**Check.** The redesigned figure might make the result look weaker. That is the point: the
original figure claimed more than the data supported, and reviewers who notice that trust
nothing else in the paper.
:::

## Colour and accessibility

About 8% of men and 0.5% of women of Northern European ancestry have some form of red–green
colour vision deficiency, so a red-versus-green legend fails for a noticeable share of any
audience. Three rules:

1. **Use a colour-blind-safe palette.** The Okabe–Ito palette (2002) was designed for this:
   orange `#E69F00`, sky blue `#56B4E9`, bluish green `#009E73`, yellow `#F0E442`, blue
   `#0072B2`, vermillion `#D55E00`, reddish purple `#CC79A7`, and black.
2. **Never rely on colour alone.** Add marker shapes, line styles or direct labels.
3. **For continuous data, use a perceptually uniform colour map** such as `viridis`
   (matplotlib's default since version 2.0). In a perceptually uniform map, equal steps in
   the data look like equal steps in colour, and brightness rises steadily, so the map
   still works in greyscale. The old "rainbow" map `jet` goes up and down in brightness,
   which creates false boundaries in smooth data.

You can measure this. The **relative luminance** of a colour (from the WCAG accessibility
guidelines) converts each sRGB channel to linear light and weights green most, since our
eyes are most sensitive to it; the **contrast ratio** of two colours is
$(L_1 + 0.05)/(L_2 + 0.05)$ with $L_1 \ge L_2$. The guidelines ask for at least 4.5:1 for
normal text and 3:1 for large text, a useful bar for slide text and figure labels too.

```python run
import numpy as np
import matplotlib

def luminance(rgb):
    c = np.asarray(rgb, dtype=float)[:3]
    lin = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(lin @ [0.2126, 0.7152, 0.0722])

def contrast(rgb1, rgb2):
    a, b = sorted([luminance(rgb1), luminance(rgb2)], reverse=True)
    return (a + 0.05) / (b + 0.05)

def hex2rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]

white = hex2rgb("#FFFFFF")
for name, h in [("yellow text", "#F0E442"), ("light grey text", "#AAAAAA"),
                ("Okabe-Ito blue", "#0072B2"), ("black", "#000000")]:
    print(f"{name:16s} on white: {contrast(hex2rgb(h), white):5.2f} : 1")

for cmap in ["viridis", "jet"]:
    L = [luminance(matplotlib.colormaps[cmap](t)) for t in np.linspace(0, 1, 11)]
    steady = all(b >= a for a, b in zip(L, L[1:]))
    print(f"{cmap:8s} luminance: {' '.join(f'{x:.2f}' for x in L)}  rises steadily: {steady}")
```

Yellow on white is nearly invisible (well under 3:1), a classic slide mistake; the
Okabe–Ito blue passes comfortably. And the numbers confirm that `viridis` brightens
steadily from one end to the other, while `jet` brightens and then darkens again.

## Captions, tables and numbers

A reader skimming your paper looks at figures and reads their captions, often without
reading the text. So a **caption should be self-contained**: say what is plotted, what
the marks and bars mean, and the main finding. "Figure 5: Results" wastes the most-read
sentence in the section.

Tables need the same care:

* **Units in headers**, not in every cell.
* **Sensible precision.** Report a measurement with as many digits as its uncertainty
  supports. A common rule: round the uncertainty to one significant figure (two if the
  first digit is 1), then round the value to the same decimal place. So
  $12.3456 \pm 0.4321$ becomes $12.3 \pm 0.4$, and $93.271\% \pm 0.152\%$ becomes
  $93.27\% \pm 0.15\%$. Printing 93.2714% claims a precision your experiment does not have.
* **Bold the best value only when the difference is meaningful**, or bold every value whose
  interval overlaps the best one.
* **Align numbers** on the decimal point, so they can be compared by eye.

## Giving a research talk

A talk is not the paper read aloud. Peyton Jones's advice in *How to Give a Great Research
Talk* is that the purpose of a talk is to give the audience an intuitive feel for your idea
and make them want to read the paper, not to present everything in it. An audience cannot
re-read a slide, skip back or look up a definition; most of them will remember at most one
or two things. Choose those things deliberately.

A standard structure for a 15 to 25 minute conference talk:

1. **Motivation and problem** (about 20%): a concrete example of the problem, before any
   general statement.
2. **The key idea** (about 40%): explained through the example; this is the heart of the
   talk.
3. **Evidence** (about 25%): one or two results that support the main claim, shown with the
   clearest possible figure (often simplified from the paper's).
4. **Limitations and conclusion** (about 15%): what it does not do, and the one-sentence
   take-away on the final slide, which stays on screen during questions.

Practical rules: about one slide per 1 to 2 minutes; few words per slide (the audience reads
or listens, not both); large fonts; one message per slide, stated in its title; build up
complex figures step by step; rehearse aloud, with a timer, at least twice; and in
questions, repeat the question before answering, and say "I don't know" when you don't.

:::example Planning a 20-minute talk
**Problem.** You have 20 minutes, including about 3 minutes for questions. Allocate the
remaining time across the four parts using the percentages above, in whole minutes, and
estimate how many slides each part needs at about 1.5 minutes per slide.

**Plan.** Multiply each share by 17 minutes. Whole minutes must add up to exactly 17, so
use the **largest remainder method**: round every share down, then hand the leftover
minutes to the parts with the largest fractional parts.

**Solution.**

```python run
import math

def allocate(weights, total):
    raw = {k: w / sum(weights.values()) * total for k, w in weights.items()}
    out = {k: math.floor(v) for k, v in raw.items()}
    leftover = total - sum(out.values())
    by_remainder = sorted(raw, key=lambda k: -(raw[k] - out[k]))   # stable: ties keep order
    for k in by_remainder[:leftover]:
        out[k] += 1
    return raw, out

parts = {"motivation": 20, "key idea": 40, "evidence": 25, "conclusion": 15}
raw, minutes = allocate(parts, 17)
for k in parts:
    slides = max(1, round(minutes[k] / 1.5))
    print(f"{k:10s} exact {raw[k]:4.2f} min -> {minutes[k]:2d} min, about {slides} slide(s)")
print("total minutes:", sum(minutes.values()))
```

1. The exact shares are 3.4, 6.8, 4.25 and 2.55 minutes.
2. Rounding down gives 3 + 6 + 4 + 2 = 15, leaving 2 minutes.
3. The largest fractional parts are 0.8 (key idea) and 0.55 (conclusion), so they get one
   extra minute each: 3, 7, 4 and 3 minutes.
4. At 1.5 minutes per slide that is about 2, 5, 3 and 2 slides: twelve slides in all, plus
   a title slide.

**Check.** The minutes add to 17, leaving 3 for questions. Twelve content slides for 17
minutes is about right; a common beginner's draft for this talk has thirty, which forces
either rushing or running over, both of which the audience remembers longer than the idea.
:::

:::warning Common mistakes
1. **Cut bar-chart axes.** Bars must start at zero; zoom in only with dots or lines.
2. **Error bars without a definition.** Always say whether bars are SD, SE or a confidence
   interval, and over how many runs.
3. **A single run per configuration.** Noise can be as large as your effect. Repeat and
   show the spread.
4. **Colour as the only cue, or a rainbow colour map.** Use a colour-blind-safe palette,
   add shapes or labels, and use `viridis`-like maps for continuous data.
5. **Captions that say nothing.** State what is shown and the finding.
6. **Too many slides, too much text.** About one slide per 1 to 2 minutes, one message
   each. The talk advertises the paper; it does not replace it.
7. **Not rehearsing.** Run the talk aloud with a timer. Everyone underestimates their
   talk's length the first time.
:::

:::quiz Quick check
- q: "Why should speedups be plotted on a logarithmic scale?"
  options: ["Because log scales look more professional", "Because on a linear scale a 2× slowdown looks smaller than a 2× speedup", "Because it hides outliers", "Because bar charts cannot show values below 1"]
  answer: B
  solution: |
    1. A 2× speedup is 2 and a 2× slowdown is 0.5. On a linear axis they lie 1 and 0.5 units from 1, so the slowdown looks half as big.
    2. On a log axis, log 2 and log 0.5 are equal distances from log 1 = 0: they look symmetric, as they should. That is **B**.
    3. A is not a reason; C is wrong (log scales do not hide outliers, and hiding them would be a problem); D is false.
- q: "You run each configuration 5 times. As you increase to 50 runs, which quantity should shrink, on average?"
  options: ["The standard deviation of the runs", "The standard error of the mean", "The mean", "The number of outliers"]
  answer: B
  solution: |
    1. The standard deviation measures the spread of individual runs, a property of the system; more runs estimate it better but do not shrink it.
    2. The standard error is SD/√n, so it shrinks as n grows: **B**.
    3. The mean does not systematically shrink; outliers may become more numerous, not fewer.
- q: "Which practices make a figure more accessible to colour-blind readers? Select all that apply."
  type: multi
  options: ["Using red and green for the two main lines", "Adding different marker shapes or line styles", "Using a palette such as Okabe–Ito", "Using the jet colour map for a heat map"]
  answer: [B, C]
  solution: |
    1. Red versus green is exactly the pair that red–green colour vision deficiency confuses: A is bad.
    2. Shapes and styles give a second cue that does not depend on colour: B helps.
    3. Okabe–Ito was designed to be distinguishable with common colour vision deficiencies: C helps.
    4. Jet is not perceptually uniform and its brightness goes up and down, which is confusing for everyone: D is bad.
- q: "A measurement is 47.2381 ms with a standard error of 0.3172 ms. How should it be reported, using the rule from this lesson?"
  options: ["47.2381 ± 0.3172 ms", "47.2 ± 0.3 ms", "47 ± 0.3 ms", "47.24 ± 0.32 ms"]
  answer: B
  solution: |
    1. Round the uncertainty to one significant figure (its first digit is 3, not 1): 0.3172 → 0.3.
    2. Round the value to the same decimal place (tenths): 47.2381 → 47.2.
    3. Result: **47.2 ± 0.3 ms**. A claims too much precision; C rounds the value and the error to different places; D would only be right if the error's first digit were 1.
:::

## Exercises

:::exercise [easy] Contrast ratio
Write `contrast_ratio(hex1, hex2)` for colours like `"#0072B2"`, using the lesson's
relative luminance formula (linearise each channel with threshold 0.03928, weights 0.2126,
0.7152, 0.0722). Return the ratio rounded to 2 decimal places.

```python starter
def contrast_ratio(hex1, hex2):
    # your code here
    pass
```

```python tests
assert contrast_ratio("#000000", "#FFFFFF") == 21.0, "black on white is the maximum, 21:1"
assert contrast_ratio("#FFFFFF", "#000000") == 21.0, "order must not matter"
assert contrast_ratio("#777777", "#777777") == 1.0
r = contrast_ratio("#0072B2", "#FFFFFF")
assert 5.0 < r < 5.5, f"Okabe-Ito blue on white is about 5.2:1, got {r}"
assert contrast_ratio("#F0E442", "#FFFFFF") < 3, "yellow on white fails even the large-text bar"
```

:::solution
```python
def contrast_ratio(hex1, hex2):
    def lum(h):
        total = 0.0
        for i, w in zip((1, 3, 5), (0.2126, 0.7152, 0.0722)):
            c = int(h[i:i + 2], 16) / 255
            c = c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
            total += w * c
        return total
    a, b = sorted([lum(hex1), lum(hex2)], reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)
```
Linearising first matters: sRGB values are gamma-encoded, so a channel value of 0.5 emits
only about a fifth of the light of 1.0. Sorting makes the function symmetric. The 0.05 in
numerator and denominator models ambient light and keeps black from dividing by zero.
:::
:::

:::exercise [easy] Rewrite a caption
A figure plots median and 99th-percentile request latency (y-axis, ms, log scale) against
offered load (x-axis, requests per second) for three servers: the baseline, the baseline
with a new admission controller, and an existing rate limiter. With the controller, the
99th-percentile latency stays below 50 ms up to 90,000 requests per second, while the
other two exceed 200 ms beyond 60,000. Its caption is "Figure 4: Latency results."
Write a self-contained caption of two or three sentences.

:::solution
A model answer:

> *Figure 4: Median (dashed) and 99th-percentile (solid) request latency, log scale, as
> offered load increases, for the baseline server, the baseline with our admission
> controller, and an existing rate limiter. With the controller, 99th-percentile latency
> stays below 50 ms up to 90,000 requests/s; both alternatives exceed 200 ms beyond 60,000
> requests/s.*

It says what is plotted (both statistics, which line style is which, the log scale), what
is compared, and the finding with numbers, so a reader who looks only at the figure and
its caption gets the result.
:::
:::

:::exercise [medium] Report a measurement
Write `format_result(value, err)` that returns a string `"<value> ± <err>"`, rounding `err`
to one significant figure, or two if its first significant digit is 1, and rounding
`value` to the same decimal place. Show trailing zeros to that place; for tens or more,
print whole numbers. Assume `err > 0`.

```python starter
import math

def format_result(value, err):
    # your code here
    pass
```

```python tests
assert format_result(12.3456, 0.4321) == "12.3 ± 0.4"
assert format_result(12.3456, 0.1543) == "12.35 ± 0.15", "first digit 1: keep two figures"
assert format_result(47.2381, 0.3172) == "47.2 ± 0.3"
assert format_result(1234.5, 56) == "1230 ± 60"
assert format_result(2.0, 0.03) == "2.00 ± 0.03", "trailing zeros show the precision"
assert format_result(93.271, 0.152) == "93.27 ± 0.15"
```

:::hint
The position of the first significant digit of `err` is `math.floor(math.log10(err))`. The
number of decimal places to keep is minus that (plus one if the first digit is 1). Python's
`round(x, d)` accepts negative `d`, and `f"{x:.{d}f}"` formats with `d` decimals when `d >= 0`.
:::

:::solution
```python
import math

def format_result(value, err):
    e = math.floor(math.log10(err))           # position of the first significant digit
    first = int(err / 10 ** e)                # that digit
    d = -e + (1 if first == 1 else 0)         # decimal places to keep
    v, u = round(value, d), round(err, d)
    if d > 0:
        return f"{v:.{d}f} ± {u:.{d}f}"
    return f"{int(v)} ± {int(u)}"
```
`log10` gives the order of magnitude: for 0.4321 it is about −0.36, whose floor is −1, so
we keep 1 decimal place. For 56 the floor is 1, so `d = -1` and `round(…, -1)` rounds to the
nearest ten. The "two figures if it starts with 1" rule exists because rounding 0.15 to 0.1
or 0.2 would change the uncertainty by a third.
:::
:::

:::exercise [medium] Allocate talk minutes
Write `talk_plan(weights, total)` returning a dictionary part → whole minutes that sums to
`total`, using the largest remainder method: give each part the floor of its exact share,
then give one extra minute to each of the parts with the largest fractional parts until the
total is reached. Break ties in fractional part by the order of the parts in `weights`.

```python starter
import math

def talk_plan(weights, total):
    # your code here
    pass
```

```python tests
p = {"motivation": 20, "key idea": 40, "evidence": 25, "conclusion": 15}
assert talk_plan(p, 17) == {"motivation": 3, "key idea": 7, "evidence": 4, "conclusion": 3}
assert sum(talk_plan(p, 12).values()) == 12
assert talk_plan({"a": 1, "b": 1, "c": 1}, 10) == {"a": 4, "b": 3, "c": 3}, "a tie goes to the earlier part"
assert talk_plan({"a": 1, "b": 3}, 8) == {"a": 2, "b": 6}
```

:::solution
```python
import math

def talk_plan(weights, total):
    s = sum(weights.values())
    raw = {k: w / s * total for k, w in weights.items()}
    out = {k: math.floor(v) for k, v in raw.items()}
    leftover = total - sum(out.values())
    order = sorted(weights, key=lambda k: -(raw[k] - out[k]))   # sorted() is stable
    for k in order[:leftover]:
        out[k] += 1
    return out
```
Python's `sorted` is **stable**: items with equal keys keep their original order, so ties
go to the earlier part without an explicit tie-break. The same method is used to allocate
parliamentary seats, and it guarantees that each part gets within one minute of its exact
share.
:::
:::

:::exercise [hard] An honest speedup plot
Write `speedup_plot(speedups)` that takes a dictionary benchmark → speedup and returns
`(fig, ax)` for a horizontal dot plot where: benchmarks are sorted by speedup (smallest at
the bottom); the x-axis is logarithmic; there is a vertical reference line at 1; and the
x-axis label contains the word "speedup".

```python starter
import matplotlib.pyplot as plt

def speedup_plot(speedups):
    # your code here
    pass
```

```python tests
import matplotlib
matplotlib.use("Agg")
fig, ax = speedup_plot({"parse": 1.1, "graph": 0.5, "matmul": 8.0, "json": 1.02})
assert ax.get_xscale() == "log", "speedups need a log scale"
assert "speedup" in ax.get_xlabel().lower()
labels = [t.get_text() for t in ax.get_yticklabels()]
assert labels == ["graph", "json", "parse", "matmul"], f"benchmarks should be sorted by speedup, got {labels}"
assert any(list(l.get_xdata()) == [1, 1] for l in ax.get_lines()), "add a vertical reference line at 1 (axvline)"
```

:::hint
Sort the items by value. Plot with `ax.scatter(values, range(n))`, then set the y-ticks to
`range(n)` with the names as labels. `ax.axvline(1)` draws a line whose x data are `[1, 1]`.
Remember `ax.set_xscale("log")`.
:::

:::solution
```python
import matplotlib.pyplot as plt

def speedup_plot(speedups):
    items = sorted(speedups.items(), key=lambda kv: kv[1])
    names = [k for k, _ in items]
    vals = [v for _, v in items]
    fig, ax = plt.subplots(figsize=(6, 0.5 * len(items) + 1))
    ax.scatter(vals, range(len(vals)), color="#0072B2", zorder=3)
    ax.set_yticks(range(len(names)), names)
    ax.axvline(1, color="grey", linestyle="--", linewidth=1)
    ax.set_xscale("log")
    ax.set_xlabel("speedup over baseline (log scale)")
    return fig, ax
```
Sorting turns the plot into a ranking the eye reads in one sweep; the reference line
splits wins from losses; and the log scale makes 0.5× and 2× equally far from 1×. Returning
the figure and axes, instead of calling `plt.show()`, makes the function testable and lets
the caller adjust it, a good habit for every plotting helper in a paper's code.
:::
:::

:::exercise [hard] Storyboard a talk
You have 10 minutes (plus questions) to present the paper from lesson 4's last exercise:
the study of 1,340 flaky tests showing 46% are timing-related, and the Steady tool that
finds 67% of timing-flaky tests against 31% for plain reruns. Write a storyboard: for each
slide, its title (as a full-sentence message) and one line on what is shown. Aim for 6 to 8
slides, and state the single take-away.

:::hint
Open with a concrete flaky test, not with a definition. Give the key idea its own slide with
a picture. Use one result slide, not five. End on the take-away, which stays up during
questions.
:::

:::solution
A model storyboard (7 slides, about 1.4 minutes each):

1. **"This test failed on Tuesday and passed on Wednesday, with no code change."** A
   screenshot of a real-looking CI history, red and green alternating.
2. **"Flaky tests waste time and teach developers to ignore failures."** One striking number
   from the study (1,340 flaky tests in 52 projects) and the cost: reruns, lost trust.
3. **"Almost half of flakiness comes from timing."** A simple bar or dot chart of causes,
   46% timing highlighted; sleeps, timeouts and thread scheduling named.
4. **"Rerunning a test the same way rarely exposes a timing problem."** Animation: the same
   thread interleaving repeats; the bug stays hidden.
5. **"Steady varies the thread schedule on each rerun."** The key idea as a picture: two
   interleavings of the same test, one exposing the race.
6. **"Steady finds twice as many timing-flaky tests for the same time budget."** One dot plot:
   recall 67% versus 31%, false positives 9%, held-out projects.
7. **"Take-away: target the dominant cause, and detection doubles."** One sentence, the
   paper's title and where to find the tool; stays on screen for questions.

Why it works: it starts from an example, not a definition; each title is a claim the slide
supports, so someone who only reads the titles gets the talk; there is exactly one result
slide, chosen for the main claim; and the limitations (Java only, timing causes only) are
held back for questions or a short line on slide 6, since the paper has the details.
:::
:::

:::summary
- Design each figure around **one message**, and choose the chart that makes that comparison easy; maximise the data-ink ratio.
- Bars start at zero; use **log scales for ratios**, with a reference line at 1.
- Show **variation** (individual runs, distributions) and say whether error bars are **SD**, **SE** or a **confidence interval**, over how many runs.
- Use **colour-blind-safe palettes**, never colour alone, and **perceptually uniform colour maps**; check text contrast (at least 4.5:1).
- **Captions are self-contained** and state the finding; report numbers with precision matching their uncertainty.
- A **talk** advertises the paper: a concrete example first, the key idea at the centre, one or two results, a one-sentence take-away; about one slide per 1 to 2 minutes; rehearse with a timer.
:::
