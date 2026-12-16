---
title: "Plotting for science"
minutes: 80
objectives:
  - "Build figures with Matplotlib's object-oriented interface: `fig, ax = plt.subplots()`, several panels, labels with units and legends"
  - "Choose the right plot for the data: lines for models, markers and error bars for measurements, logarithmic axes for exponentials and power laws"
  - "Show fields on a grid with `imshow`, `contour` and a labelled colour bar, and pick a colour map that does not mislead"
  - "Compute and plot a frequency spectrum with `np.fft.rfft`"
  - "Read a convergence rate or power law off a log-log plot, and save figures ready for a paper"
---

In 1986 the engineers who knew the space shuttle's O-rings best warned that a launch on a cold
morning was dangerous. They had the data that showed it, but the charts they faxed to managers
the night before *Challenger* flew hid the pattern: the temperatures were scattered across
thirteen small sketches of rockets, and the flights with no damage were left out. Edward Tufte
later showed that a single scatter plot of O-ring damage against launch temperature, with all
flights included, makes the danger obvious at a glance. A plot is an argument. In science it is
often the *only* part of your work a busy reader looks at, so it has to be honest, readable and
precise. This lesson teaches you to make plots that are all three, with **Matplotlib**, the
plotting library that the scientific Python world is built around.

## Figures and axes

Matplotlib has two interfaces. The quick one (`plt.plot(...)`, `plt.xlabel(...)`) draws on
"the current figure". The **object-oriented interface** makes the objects explicit, and it is
the one to use for anything you keep: it scales to several panels and makes functions that
draw plots easy to write.

* A **Figure** is the whole image, the canvas.
* An **Axes** (note the *s*, even for one) is one plotting area inside it, with its own
  x-axis, y-axis, data, labels and legend. A figure can hold many.

```python run
import numpy as np
import matplotlib.pyplot as plt

t = np.linspace(0, 10, 500)                       # time in seconds
fig, ax = plt.subplots(figsize=(6, 3.5))          # width, height in inches
ax.plot(t, np.exp(-0.3 * t) * np.cos(2 * t), label="damped")
ax.plot(t, np.exp(-0.3 * t), "--", color="grey", label="envelope $e^{-0.3t}$")
ax.set_xlabel("Time $t$ (s)")
ax.set_ylabel("Displacement $x$ (m)")
ax.set_title("A damped oscillation")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
plt.show()
```

Every `ax.set_...` method has a matching `ax.get_...`, which is also how you can test a
plotting function: draw on an `ax`, then ask it what it contains (`ax.get_xlabel()`,
`ax.lines`, `ax.get_yscale()`). The exercises use exactly that.

Matplotlib understands LaTeX-style maths between dollar signs in any text, so axis labels can
say `"$E_k$ (J)"` or `"$\omega / \omega_0$"`.

:::important Every axis gets a label with units
"Time (s)", "Energy (eV)", "Temperature (K)". A dimensionless quantity says so, or says what
it is scaled by: "$\omega/\omega_0$". An unlabelled axis is the single most common flaw in
student figures and in referee reports.
:::

## Choosing the right kind of plot

The type of plot tells the reader what kind of thing they are looking at.

| You have | Use | Matplotlib |
|---|---|---|
| a smooth function or model | a line | `ax.plot(x, y)` |
| measurements | markers, no connecting line | `ax.plot(x, y, "o")` or `ax.scatter` |
| measurements with uncertainties | error bars | `ax.errorbar(x, y, yerr=s, fmt="o")` |
| a distribution of values | a histogram | `ax.hist(data, bins=...)` |
| two quantities that vary together | a scatter plot | `ax.scatter(x, y)` |
| a quantity on a 2D grid | an image or contours | `ax.imshow`, `ax.contour` (below) |

A strong convention in physics: **data as markers, theory as lines**. Joining measured points
with lines suggests you know what happens between them, which you do not.

```python run
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(3)
L = np.linspace(0.2, 1.0, 9)                        # pendulum length (m)
g = 9.81
T_true = 2 * np.pi * np.sqrt(L / g)
T_meas = T_true + rng.normal(0, 0.03, L.size)       # timed by hand: ±0.03 s
fig, ax = plt.subplots(figsize=(6, 3.5))
ax.errorbar(L, T_meas, yerr=0.03, fmt="o", capsize=3, label="measured")
Lf = np.linspace(0, 1.05, 200)
ax.plot(Lf, 2 * np.pi * np.sqrt(Lf / g), label=r"theory $2\pi\sqrt{L/g}$")
ax.set_xlabel("Length $L$ (m)")
ax.set_ylabel("Period $T$ (s)")
ax.legend()
fig.tight_layout()
plt.show()
```

(The `r` before a string makes it a **raw string**, so backslashes such as `\pi` reach
Matplotlib unchanged instead of being treated as Python escape characters.)

## Logarithmic axes

Many laws of nature are exponentials or power laws, and both become **straight lines** on the
right logarithmic axes:

| Law | Plot | Why it is straight |
|---|---|---|
| $y = A e^{-x/\tau}$ (decay, attenuation) | **semi-log**: `ax.set_yscale("log")` | $\ln y = \ln A - x/\tau$ |
| $y = C x^p$ (scaling laws, convergence) | **log-log**: both axes log | $\ln y = \ln C + p \ln x$ |

A straight line is something the eye judges precisely, and its slope is the exponent you want.
Log axes also show data that spans many orders of magnitude, which a linear axis would squash
into one corner.

:::example Reading an order of accuracy off a log-log plot
**Problem.** Lesson 2 claimed that the central difference $(f(x+h) - f(x-h))/2h$ has error
proportional to $h^2$, while the forward difference $(f(x+h) - f(x))/h$ has error proportional
to $h$. Check this for $f = \sin$ at $x = 1$ by plotting the error against $h$ and measuring
the slopes.

**Plan.** Use $h$ from $10^{-1}$ down to $10^{-5}$, spaced evenly in the logarithm with
`np.logspace`. On log-log axes, error $\approx C h^p$ is a line of slope $p$. Fit the slope
with `np.polyfit` on $\log h$ and $\log(\text{error})$.

**Solution.**

1. `h = np.logspace(-5, -1, 20)`: twenty values from $10^{-5}$ to $10^{-1}$.
2. Compute both errors against the exact derivative $\cos 1$.
3. Plot both with `ax.loglog`; fit straight lines to the logs.

```python run
import numpy as np
import matplotlib.pyplot as plt

x0 = 1.0
h = np.logspace(-5, -1, 20)
fwd = np.abs((np.sin(x0 + h) - np.sin(x0)) / h - np.cos(x0))
ctr = np.abs((np.sin(x0 + h) - np.sin(x0 - h)) / (2 * h) - np.cos(x0))

p_fwd = np.polyfit(np.log(h), np.log(fwd), 1)[0]
p_ctr = np.polyfit(np.log(h), np.log(ctr), 1)[0]
print(f"forward difference: slope {p_fwd:.2f}")
print(f"central difference: slope {p_ctr:.2f}")

fig, ax = plt.subplots(figsize=(5.5, 4))
ax.loglog(h, fwd, "o-", label=f"forward, slope {p_fwd:.2f}")
ax.loglog(h, ctr, "s-", label=f"central, slope {p_ctr:.2f}")
ax.set_xlabel("Step size $h$")
ax.set_ylabel("Absolute error")
ax.legend()
ax.grid(True, which="both", alpha=0.3)
fig.tight_layout()
plt.show()
```

**Check.** The slopes come out close to 1 and 2, confirming first- and second-order accuracy.
Notice that the fit for the central difference may deviate a little: at the smallest $h$ the
error stops falling, because rounding error, which *grows* as $h$ shrinks, starts to matter.
Lesson 6 explains that floor and how to choose $h$. A convergence plot like this is the
standard test that a numerical method is implemented correctly.
:::

## Several panels

`plt.subplots(nrows, ncols)` returns a figure and an **array of Axes**. Shared axes
(`sharex=True`) keep panels aligned and remove repeated tick labels. Panels let you show two
views of the same system side by side, which is often clearer than one crowded plot.

:::example A damped pendulum: time series and phase portrait
**Problem.** Solve the nonlinear damped pendulum $\ddot\theta = -\sin\theta - 0.25\,\dot\theta$
from $\theta = 2.5$ rad, $\dot\theta = 0$, and show $\theta(t)$ and the **phase portrait**
($\dot\theta$ against $\theta$) side by side.

**Plan.** Write the system as $\dot\theta = \omega$, $\dot\omega = -\sin\theta - 0.25\,\omega$
and integrate it with SciPy's `solve_ivp`, an adaptive Runge-Kutta solver that controls its own
error. Ask for the solution on a fine grid with `t_eval`.

**Solution.**

1. Define `rhs(t, y)` returning $[\omega, -\sin\theta - 0.25\,\omega]$ for `y = [θ, ω]`.
2. `sol = solve_ivp(rhs, (0, 40), [2.5, 0], t_eval=..., rtol=1e-8)`; `sol.y` has shape
   `(2, n)`: row 0 is $\theta$, row 1 is $\omega$.
3. Make a `(1, 2)` grid of panels: left $\theta(t)$, right $\omega$ against $\theta$.

```python run
import numpy as np
import matplotlib.pyplot as plt
from scipy.integrate import solve_ivp

def rhs(t, y):
    theta, omega = y
    return [omega, -np.sin(theta) - 0.25 * omega]

t = np.linspace(0, 40, 2000)
sol = solve_ivp(rhs, (0, 40), [2.5, 0.0], t_eval=t, rtol=1e-8, atol=1e-10)
theta, omega = sol.y

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 3.5))
ax1.plot(sol.t, theta)
ax1.axhline(0, color="grey", lw=0.8)
ax1.set_xlabel("Time $t$ (s)")
ax1.set_ylabel(r"Angle $\theta$ (rad)")
ax1.set_title("(a) time series")
ax2.plot(theta, omega)
ax2.plot(theta[0], omega[0], "o", color="C3", label="start")
ax2.set_xlabel(r"$\theta$ (rad)")
ax2.set_ylabel(r"$\dot\theta$ (rad/s)")
ax2.set_title("(b) phase portrait")
ax2.legend()
fig.tight_layout()
plt.show()
print("final angle:", theta[-1].round(5), " solver status:", sol.message)
```

**Check.** The angle oscillates with shrinking amplitude and settles towards 0 (hanging
straight down; after 40 s it is within about 0.015 rad), and the phase portrait spirals inwards to the origin, the signature of damping. The
early swings are visibly slower than later ones: for large amplitudes the pendulum's period is
longer than the small-angle value $2\pi$ s, which a linear model would miss. Labelling the
panels (a) and (b) lets a caption refer to them.
:::

## Fields on a grid and colour maps

A quantity defined on a 2D grid, such as a temperature, a potential or a probability density,
is shown as an **image** (each cell coloured by its value) or as **contours** (lines of equal
value). Two details trip everyone up with `imshow`:

* By default row 0 is drawn at the **top**, like a picture. For physics with $y$ pointing up,
  pass `origin="lower"`.
* Without `extent=[xmin, xmax, ymin, ymax]` the axes show array indices, not physical
  coordinates.

A **colour bar** is the image's axis label: always add one, with units.

The **colour map** matters more than it looks. Use a **sequential** map, such as `viridis`
(the default), `magma` or `cividis`, for quantities that run from low to high. Use a
**diverging** map, such as `RdBu_r` or `coolwarm`, for signed quantities with a meaningful zero,
and make the limits symmetric (`vmin=-m, vmax=m`) so that zero is the neutral colour. Avoid the
old rainbow map `jet`: its brightness does not change steadily, so it invents sharp boundaries
that are not in the data and it is unreadable for colour-blind readers and in greyscale print.
`viridis` and `cividis` were designed to be perceptually uniform and colour-blind friendly.

```python run
import numpy as np
import matplotlib.pyplot as plt

# Electric potential of a dipole: +1 at (0.5, 0), -1 at (-0.5, 0), units with k = 1
x = np.linspace(-2, 2, 201)
y = np.linspace(-1.5, 1.5, 151)
X, Y = np.meshgrid(x, y)                     # X, Y have shape (151, 201)
r1 = np.hypot(X - 0.5, Y) + 0.05             # small offsets avoid dividing by zero
r2 = np.hypot(X + 0.5, Y) + 0.05
V = 1 / r1 - 1 / r2

fig, ax = plt.subplots(figsize=(6.5, 4))
m = 5
im = ax.imshow(V, origin="lower", extent=[x[0], x[-1], y[0], y[-1]],
               cmap="RdBu_r", vmin=-m, vmax=m)
ax.contour(X, Y, V, levels=[-2, -1, -0.5, 0.5, 1, 2], colors="k", linewidths=0.6)
fig.colorbar(im, ax=ax, label="Potential $V$ (arb. units)")
ax.set_xlabel("$x$ (m)")
ax.set_ylabel("$y$ (m)")
ax.set_aspect("equal")
fig.tight_layout()
plt.show()
```

`np.meshgrid(x, y)` turns two 1D coordinate arrays into 2D arrays of the $x$ and $y$ of every
grid point, so the formula for $V$ can be written with broadcasting-free arithmetic. (You could
equally use `x[None, :]` and `y[:, None]` from lesson 2.) Note that the potential has shape
`(len(y), len(x))`: **rows are $y$, columns are $x$**, which is what `imshow` expects.

## Spectra with the FFT

Many signals are best understood by their **frequency content**: which frequencies are present
and how strong each is. The **discrete Fourier transform** turns $N$ samples taken every
$\Delta t$ into $N$ complex amplitudes at frequencies $k / (N\Delta t)$, and the **fast Fourier
transform** (FFT) computes it in $O(N \log N)$ operations instead of $O(N^2)$. For real
signals use `np.fft.rfft`, which returns only the non-negative frequencies, and
`np.fft.rfftfreq(N, dt)` for the matching frequency axis.

:::example Finding two tones buried in noise
**Problem.** A vibration sensor samples at 1 kHz for 2 s. The signal contains a strong
50 Hz hum, a weak 120 Hz vibration (amplitude 0.2) and random noise larger than the weak tone.
Find both frequencies from the spectrum.

**Plan.** The weak tone is invisible in the time series, but in the spectrum each sinusoid puts
its energy into one sharp peak while noise spreads thinly across all frequencies. Plot the
amplitude spectrum on a log scale so the strong and weak peaks are both visible.

**Solution.**

1. `t = np.arange(N) * dt` with `dt = 1e-3`, `N = 2000`.
2. `X = np.fft.rfft(s)`; the amplitude of a sinusoid is about `2 * |X| / N`.
3. `f = np.fft.rfftfreq(N, dt)`, from 0 to the **Nyquist frequency** $1/(2\Delta t) = 500$ Hz.
4. Find the peaks: the largest values of the amplitude.

```python run
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(0)
dt, N = 1e-3, 2000
t = np.arange(N) * dt
s = 1.0 * np.sin(2 * np.pi * 50 * t) + 0.2 * np.sin(2 * np.pi * 120 * t) + rng.normal(0, 0.5, N)

X = np.fft.rfft(s)
f = np.fft.rfftfreq(N, dt)
amp = 2 * np.abs(X) / N

top = np.argsort(amp)[::-1][:2]
for k in sorted(top):
    print(f"peak at {f[k]:.1f} Hz, amplitude {amp[k]:.3f}")

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7, 5))
ax1.plot(t[:300] * 1000, s[:300], lw=0.8)
ax1.set_xlabel("Time (ms)")
ax1.set_ylabel("Signal (V)")
ax2.semilogy(f, amp, lw=0.8)
ax2.set_xlabel("Frequency (Hz)")
ax2.set_ylabel("Amplitude (V)")
fig.tight_layout()
plt.show()
```

**Check.** The two largest peaks are at exactly 50 Hz and 120 Hz, with amplitudes close to
1.0 and 0.2. The frequency resolution is $1/(N\Delta t) = 0.5$ Hz, and both tones fall exactly
on grid frequencies, so their peaks are sharp. A tone *between* grid frequencies smears over
neighbouring bins (called **spectral leakage**); multiplying the signal by a smooth **window**
such as `np.hanning(N)` before the FFT reduces it.
:::

## Figures for publication

A figure for a paper or thesis has to survive being shrunk to a column width and printed.

1. **Size it for its final home.** A journal column is about 3.4 inches (8.6 cm) wide. Create
   the figure at that size (`figsize=(3.4, 2.6)`) and use font sizes of 8 to 10 points, rather
   than shrinking a big figure until its text is unreadable.
2. **Save in a vector format.** `fig.savefig("fig1.pdf")` (or `.svg`) stays sharp at any zoom.
   Use PNG only for images with millions of points, with `dpi=300` or more.
   `bbox_inches="tight"` trims empty margins.
3. **Make it readable without colour.** Vary line styles (`"-"`, `"--"`, `":"`) and markers as
   well as colours; use colour-blind-safe maps.
4. **Keep the ink for the data.** Light grid lines or none, no 3D effects, no shadows, and no
   more tick labels than needed.
5. **Make it reproducible.** Generate each figure from a script that reads the data and writes
   the file, so a referee's request to "change the axis label" takes one minute.

```python run
import numpy as np
import matplotlib.pyplot as plt

plt.rcParams.update({"font.size": 9, "lines.linewidth": 1.2})   # settings for every later plot
x = np.linspace(0, 4, 200)
fig, ax = plt.subplots(figsize=(3.4, 2.4))
for n, style in zip([1, 2, 3], ["-", "--", ":"]):
    ax.plot(x, np.sin(n * x) / n, style, label=f"$n = {n}$")
ax.set_xlabel("$x$ (rad)")
ax.set_ylabel(r"$\sin(nx)/n$")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig("figure1.pdf", bbox_inches="tight")
fig.savefig("figure1.png", dpi=300, bbox_inches="tight")
import os
print("saved:", [f for f in os.listdir(".") if f.startswith("figure1")])
plt.show()
plt.rcParams.update(plt.rcParamsDefault)                        # restore the defaults
```

(In this browser the files go into a temporary folder that disappears when you leave the page;
on your own computer they land next to your script.)

:::warning Common mistakes
1. **Missing labels or units.** Every axis needs a quantity and a unit; every image needs a
   labelled colour bar; every line in a multi-line plot needs a legend entry.
2. **Joining data points with lines.** Measurements are markers (with error bars when you know
   the uncertainty); models are lines.
3. **Linear axes for exponential or power-law data.** Use `semilogy` or `loglog`, and read the
   slope.
4. **`imshow` upside down and in index units.** Pass `origin="lower"` and `extent=...`, and
   remember rows are $y$.
5. **The rainbow `jet` map, or a sequential map for signed data.** Use `viridis`-type maps for
   magnitudes and a diverging map with symmetric limits for signed fields.
6. **Mixing the `plt.` and `ax.` styles.** `plt.xlabel` labels whichever Axes is "current",
   which in a multi-panel figure is usually the last one created. Use `ax.set_xlabel` on the
   Axes you mean.
7. **Reading FFT frequencies as bin numbers.** Index $k$ is frequency $k/(N\Delta t)$; use
   `np.fft.rfftfreq` and do not forget the factor `2/N` for amplitudes.
:::

:::quiz Quick check
- q: "You measure a radioactive count rate every minute for an hour. Which plot best shows whether the decay is a single exponential, and lets you read off the decay time?"
  options: ["Linear axes, points joined by lines", "Log scale on the y-axis, points as markers", "Log scale on both axes", "A histogram of the count rates"]
  answer: B
  solution: |
    1. A single exponential $R = R_0 e^{-t/\tau}$ satisfies $\ln R = \ln R_0 - t/\tau$, a straight line in $t$ when only the $y$-axis is logarithmic.
    2. So a semi-log plot (B) shows a straight line exactly when the decay is a single exponential, and the slope is $-1/\tau$.
    3. A hides the shape and joins measurements with lines. C straightens power laws, not exponentials. D throws away the time information.
- q: "Which choices are good practice for a 2D map of a signed quantity, such as a velocity that can be positive or negative? Select all that apply."
  type: multi
  options: ["A diverging colour map such as `RdBu_r`", "`vmin=-m, vmax=m` so zero sits in the middle of the colour map", "The `jet` colour map, because it has the most colours", "A colour bar with a label and units"]
  answer: [A, B, D]
  solution: |
    1. A: diverging maps have a neutral middle and two contrasting ends, matching a signed quantity. Good.
    2. B: symmetric limits put zero at the neutral colour, so positive and negative values look equally strong. Good.
    3. C: `jet` changes brightness unevenly, inventing false boundaries, and fails for colour-blind readers. Bad.
    4. D: the colour bar is the axis label of the colour dimension. Good.
    5. So **A, B and D**.
- q: "A signal is sampled with `dt = 0.01` s for `N = 500` samples. What is the spacing between the frequencies returned by `np.fft.rfftfreq(N, dt)`?"
  options: ["0.01 Hz", "0.2 Hz", "5 Hz", "50 Hz"]
  answer: B
  solution: |
    1. The frequency spacing is $1/(N\Delta t)$, one over the total duration.
    2. The duration is $500 \times 0.01 = 5$ s, so the spacing is $1/5 = 0.2$ Hz: **B**.
    3. 50 Hz is the Nyquist frequency $1/(2\Delta t)$, the largest frequency returned (D); 0.01 is the time step itself (A); 5 Hz confuses the duration with a frequency (C).
- q: "On a log-log plot of error against step size $h$, a method's points lie on a line of slope 4. What happens to the error when $h$ is halved?"
  options: ["It halves", "It falls by a factor of 4", "It falls by a factor of 16", "It doubles"]
  answer: C
  solution: |
    1. A slope of 4 on log-log axes means error $\approx C h^4$.
    2. Halving $h$ multiplies the error by $(1/2)^4 = 1/16$.
    3. So it falls by a factor of **16**, answer C. B confuses the slope with the factor.
:::

## Exercises

:::exercise [easy] A semi-log decay plot
Write `plot_decay(ax, t, N0, tau)` that draws $N(t) = N_0 e^{-t/\tau}$ on the Axes `ax` as one
line, sets a logarithmic y-axis, labels the axes `"Time (s)"` and `"Counts"`, and returns the
line object.

```python starter
import numpy as np
import matplotlib.pyplot as plt

def plot_decay(ax, t, N0, tau):
    pass
```

```python tests
import numpy as np
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
t = np.linspace(0, 10, 50)
line = plot_decay(ax, t, 1000.0, 2.0)
assert len(ax.lines) == 1, "draw exactly one line"
assert ax.get_yscale() == "log", "the y-axis should be logarithmic"
assert ax.get_xlabel() == "Time (s)" and ax.get_ylabel() == "Counts"
assert np.allclose(line.get_ydata(), 1000 * np.exp(-t / 2)), "the line must show N0 exp(-t/tau)"
plt.close(fig)
```

:::solution
```python
import numpy as np
import matplotlib.pyplot as plt

def plot_decay(ax, t, N0, tau):
    (line,) = ax.plot(t, N0 * np.exp(-t / tau))
    ax.set_yscale("log")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Counts")
    return line
```
`ax.plot` returns a list of the lines it drew; unpacking `(line,) = ...` takes the single one.
Writing plotting functions that take an `ax` (instead of creating their own figure) makes them
reusable in multi-panel figures and testable, as here.
:::
:::

:::exercise [easy] Data and model
Write `data_and_model(ax, x, y, yerr, model)` that draws the measurements `y` with error bars
`yerr` as markers (no connecting line) labelled `"data"`, and the model curve `model(xs)` as a
line labelled `"model"` on 200 points `xs` spanning `x.min()` to `x.max()`, and adds a legend.

```python starter
import numpy as np
import matplotlib.pyplot as plt

def data_and_model(ax, x, y, yerr, model):
    pass
```

```python tests
import numpy as np
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
x = np.array([1.0, 2.0, 3.0]); y = np.array([2.1, 3.9, 6.2])
data_and_model(ax, x, y, 0.2, lambda u: 2 * u)
assert len(ax.containers) == 1, "use ax.errorbar for the data"
labels = [t.get_text() for t in ax.get_legend().get_texts()]
assert sorted(labels) == ["data", "model"], f"legend labels: {labels}"
model_lines = [l for l in ax.lines if len(l.get_xdata()) == 200]
assert len(model_lines) == 1, "one model line with 200 points"
assert np.allclose(model_lines[0].get_ydata(), 2 * model_lines[0].get_xdata())
data_line = ax.containers[0].lines[0]
assert data_line.get_linestyle() in ("None", "none", ""), "data points must not be joined by lines"
plt.close(fig)
```

:::solution
```python
import numpy as np
import matplotlib.pyplot as plt

def data_and_model(ax, x, y, yerr, model):
    ax.errorbar(x, y, yerr=yerr, fmt="o", capsize=3, label="data")
    xs = np.linspace(x.min(), x.max(), 200)
    ax.plot(xs, model(xs), label="model")
    ax.legend()
```
`fmt="o"` draws markers only, so the measurements are not joined; `errorbar` stores its parts
in a container (`ax.containers`). The model is evaluated on a fine grid so it looks smooth, while
the data keep their own few $x$ values. The legend picks up both labels.
:::
:::

:::exercise [medium] The dominant frequency
Write `dominant_frequency(s, dt)` returning the frequency (in Hz) of the largest peak in the
amplitude spectrum of the real signal `s` sampled every `dt` seconds, **ignoring the zero
frequency** (the signal's mean).

```python starter
import numpy as np

def dominant_frequency(s, dt):
    pass
```

```python tests
import numpy as np
t = np.arange(1000) * 0.001
assert abs(dominant_frequency(np.sin(2 * np.pi * 40 * t), 0.001) - 40) < 1e-9
s = 5.0 + 0.3 * np.sin(2 * np.pi * 7 * t) + 0.1 * np.cos(2 * np.pi * 90 * t)
assert abs(dominant_frequency(s, 0.001) - 7) < 1e-9, "a large mean must not count as the peak"
rng = np.random.default_rng(1)
t2 = np.arange(4096) / 256.0
s2 = np.sin(2 * np.pi * 12.5 * t2) + rng.normal(0, 1, t2.size)
assert abs(dominant_frequency(s2, 1 / 256) - 12.5) < 0.1
```

:::hint
`amp = np.abs(np.fft.rfft(s))` and `f = np.fft.rfftfreq(len(s), dt)`. Skip index 0, find the
`argmax` of the rest, and remember to add 1 back to the index.
:::

:::solution
```python
import numpy as np

def dominant_frequency(s, dt):
    s = np.asarray(s, dtype=float)
    amp = np.abs(np.fft.rfft(s))
    f = np.fft.rfftfreq(len(s), dt)
    k = 1 + amp[1:].argmax()
    return f[k]
```
Bin 0 of the FFT is the sum of the samples, $N$ times the mean, so a signal with a large offset
would otherwise always "peak" at 0 Hz. Searching `amp[1:]` gives an index one too small,
hence the `1 +`. Subtracting the mean first (`s - s.mean()`) is an equally good fix. The third
test shows the FFT finding a tone whose amplitude equals the noise's standard deviation.
:::
:::

:::exercise [medium] Fit a power law
Kepler's third law says the orbital period of a planet grows as a power of its distance from
the Sun, $T = C a^p$. Write `fit_power_law(x, y)` returning `(p, C)` from a straight-line fit
to $\ln y$ against $\ln x$ (with `np.polyfit`), then use it on the data in the tests.

```python starter
import numpy as np

def fit_power_law(x, y):
    pass
```

```python tests
import numpy as np
a = np.array([0.387, 0.723, 1.000, 1.524, 5.203, 9.537])   # semi-major axis (AU)
T = np.array([0.241, 0.615, 1.000, 1.881, 11.862, 29.457]) # period (years)
p, C = fit_power_law(a, T)
assert abs(p - 1.5) < 0.01, f"Kepler's third law has p = 3/2; got {p}"
assert abs(C - 1.0) < 0.02, "with AU and years the prefactor is about 1"
x = np.logspace(0, 3, 30)
p2, C2 = fit_power_law(x, 4.0 * x ** -2.5)
assert abs(p2 + 2.5) < 1e-10 and abs(C2 - 4.0) < 1e-9
```

:::hint
`np.polyfit(np.log(x), np.log(y), 1)` returns `[slope, intercept]`. The slope is $p$; the
intercept is $\ln C$.
:::

:::solution
```python
import numpy as np

def fit_power_law(x, y):
    slope, intercept = np.polyfit(np.log(x), np.log(y), 1)
    return slope, np.exp(intercept)
```
Taking logs turns $T = C a^p$ into $\ln T = \ln C + p \ln a$, a straight line, so a degree-1
polynomial fit gives the exponent as the slope. On a log-log plot these planets lie on one
straight line of slope 1.5: Kepler's law, $T^2 \propto a^3$. (A fit in log space weights the
*relative* errors of the points equally, which is usually what you want for data spanning many
orders of magnitude.)
:::
:::

:::exercise [hard] A field map that does not mislead
Write `field_map(fig, ax, Z, extent, label)` that shows the signed 2D array `Z` with `imshow`
so that: row 0 is at the bottom; the axes show the physical coordinates in `extent`; a diverging
colour map `"RdBu_r"` is used with colour limits symmetric about zero, set by the largest
absolute value of `Z`; and a colour bar labelled `label` is added. Return the image object.

```python starter
import numpy as np
import matplotlib.pyplot as plt

def field_map(fig, ax, Z, extent, label):
    pass
```

```python tests
import numpy as np
import matplotlib.pyplot as plt
fig, ax = plt.subplots()
x = np.linspace(-1, 1, 40); y = np.linspace(0, 2, 30)
Z = x[None, :] * np.exp(-y[:, None]) * 3.0
im = field_map(fig, ax, Z, [-1, 1, 0, 2], "Velocity (m/s)")
assert ax.images and ax.images[0] is im, "use imshow on ax and return the image"
assert im.origin == "lower", "row 0 should be at the bottom"
assert np.allclose(im.get_extent(), [-1, 1, 0, 2])
assert im.get_cmap().name == "RdBu_r"
lo, hi = im.get_clim()
assert np.isclose(lo, -hi) and np.isclose(hi, np.abs(Z).max()), f"limits {lo}, {hi}"
assert len(fig.axes) == 2, "the colour bar adds a second Axes"
assert fig.axes[1].get_ylabel() == "Velocity (m/s)", "label the colour bar"
plt.close(fig)
```

:::hint
`m = np.abs(Z).max()`; then `ax.imshow(Z, origin="lower", extent=extent, cmap="RdBu_r",
vmin=-m, vmax=m)`. `fig.colorbar(im, ax=ax, label=label)` adds the bar.
:::

:::solution
```python
import numpy as np
import matplotlib.pyplot as plt

def field_map(fig, ax, Z, extent, label):
    m = np.abs(Z).max()
    im = ax.imshow(Z, origin="lower", extent=extent, cmap="RdBu_r", vmin=-m, vmax=m)
    fig.colorbar(im, ax=ax, label=label)
    return im
```
Each choice removes a way to mislead. `origin="lower"` puts $y$ increasing upwards; `extent`
replaces index numbers by coordinates; the diverging map with symmetric limits makes zero
white and lets equal positive and negative values look equally strong. If the limits were
`Z.min()` and `Z.max()` and these were unequal, zero would not sit at the neutral colour and
the reader would misjudge the sign of regions. The colour bar is the scale of the third
dimension, so it carries the units.
:::
:::

:::exercise [hard] A convergence study
The composite **trapezoidal rule** with $n$ intervals approximates $\int_a^b f\,dx$, and
**Simpson's rule** (with $n$ even) is more accurate. Write `trapezoid(f, a, b, n)` and
`simpson(f, a, b, n)` (vectorised, no loops), then `convergence(ax)` that, for $\int_0^1 e^x dx$
and $n = 2, 4, 8, \dots, 256$, plots both errors against $h = 1/n$ on log-log axes with a
legend, and returns the two fitted slopes `(p_trap, p_simp)`.

Simpson's rule is $\frac{h}{3}\bigl(f_0 + 4f_1 + 2f_2 + 4f_3 + \dots + 4f_{n-1} + f_n\bigr)$.

```python starter
import numpy as np
import matplotlib.pyplot as plt

def trapezoid(f, a, b, n):
    pass

def simpson(f, a, b, n):
    pass

def convergence(ax):
    pass
```

```python tests
import numpy as np
import matplotlib.pyplot as plt
assert abs(trapezoid(lambda x: x, 0, 1, 4) - 0.5) < 1e-14, "exact for straight lines"
assert abs(simpson(lambda x: x**3, 0, 2, 2) - 4.0) < 1e-12, "Simpson is exact for cubics"
assert abs(trapezoid(np.sin, 0, np.pi, 1000) - 2) < 1e-5
fig, ax = plt.subplots()
p_trap, p_simp = convergence(ax)
assert abs(p_trap - 2) < 0.1, f"trapezoid slope {p_trap}, expected about 2"
assert abs(p_simp - 4) < 0.2, f"Simpson slope {p_simp}, expected about 4"
assert ax.get_xscale() == "log" and ax.get_yscale() == "log"
assert len(ax.lines) >= 2 and ax.get_legend() is not None
plt.close(fig)
```

:::hint
On the grid `x = np.linspace(a, b, n + 1)`, the trapezoid is `h * (f(x).sum() - (f(a) + f(b)) / 2)`.
For Simpson, the weights are 1, 4, 2, 4, ..., 2, 4, 1: build `w = np.ones(n + 1)`, then set
`w[1:-1:2] = 4` and `w[2:-1:2] = 2`. For the slopes, `np.polyfit(np.log(h), np.log(err), 1)[0]`.
:::

:::solution
```python
import numpy as np
import matplotlib.pyplot as plt

def trapezoid(f, a, b, n):
    x = np.linspace(a, b, n + 1)
    y = f(x)
    h = (b - a) / n
    return h * (y.sum() - (y[0] + y[-1]) / 2)

def simpson(f, a, b, n):
    x = np.linspace(a, b, n + 1)
    w = np.ones(n + 1)
    w[1:-1:2] = 4
    w[2:-1:2] = 2
    h = (b - a) / n
    return h / 3 * (w * f(x)).sum()

def convergence(ax):
    exact = np.e - 1
    ns = 2 ** np.arange(1, 9)
    h = 1.0 / ns
    e_trap = np.array([abs(trapezoid(np.exp, 0, 1, n) - exact) for n in ns])
    e_simp = np.array([abs(simpson(np.exp, 0, 1, n) - exact) for n in ns])
    ax.loglog(h, e_trap, "o-", label="trapezoid")
    ax.loglog(h, e_simp, "s-", label="Simpson")
    ax.set_xlabel("Step $h$")
    ax.set_ylabel("Absolute error")
    ax.legend()
    p_trap = np.polyfit(np.log(h), np.log(e_trap), 1)[0]
    p_simp = np.polyfit(np.log(h), np.log(e_simp), 1)[0]
    return p_trap, p_simp
```
The trapezoid sum gives every interior point weight $h$ and the two ends $h/2$, which is the
total sum minus half the end values. Simpson's weights alternate 4 and 2 inside; the slices
`1:-1:2` (odd indices) and `2:-1:2` (even interior indices) set them without a loop. The
loop over `ns` is fine: it runs 8 times, and each call is vectorised. The fitted slopes come
out at 2 and 4, the orders of the two rules: halving $h$ cuts the trapezoid error by 4 and the
Simpson error by 16. (Push $n$ much higher and Simpson's error hits the rounding floor near
$10^{-15}$, bending the line flat: lesson 6.)
:::
:::

:::summary
- Use the object-oriented interface: `fig, ax = plt.subplots(...)`, then `ax.plot`, `ax.set_xlabel` and friends; write plotting functions that take an `ax`.
- Label every axis with a quantity and a unit; add a legend for several lines and a labelled colour bar for images.
- Show data as markers (with `errorbar` where you know the uncertainty) and models as lines.
- Exponentials are straight on semi-log axes and power laws on log-log axes; fit the slope with `np.polyfit` on the logs to get a decay rate, an exponent or a convergence order.
- For 2D fields use `imshow(origin="lower", extent=...)` or `contour`, sequential maps (`viridis`) for magnitudes and diverging maps with symmetric limits for signed data; avoid `jet`.
- `np.fft.rfft` and `np.fft.rfftfreq` give a real signal's spectrum; resolution is $1/(N\Delta t)$ and the highest frequency is $1/(2\Delta t)$.
- For papers: size the figure for the column, save as PDF/SVG, and make it readable in greyscale.
:::
