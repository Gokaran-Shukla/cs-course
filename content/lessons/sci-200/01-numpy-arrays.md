---
title: "NumPy arrays"
minutes: 75
objectives:
  - "Explain why a NumPy array is faster and smaller than a Python list of numbers"
  - "Create arrays with `np.array`, `zeros`, `arange`, `linspace` and friends, and choose a sensible `dtype`"
  - "Read and change an array's shape, and reduce along an axis with `sum`, `mean`, `max` and `argmax`"
  - "Tell a view from a copy, and predict when changing one array changes another"
---

A molecular-dynamics code follows a million atoms. Every femtosecond of simulated time it must
update three coordinates and three velocities for each atom: six million numbers, and then
again, a million times over. Written as Python lists and `for` loops, one step takes about a
second, so the whole run takes eleven days. Written with **NumPy**, the same step takes a few
milliseconds. NumPy (short for *Numerical Python*) is the library on which almost all of
scientific Python stands: SciPy, pandas, matplotlib, scikit-learn, PyTorch's interface,
astropy and the codes that analyse data at CERN and LIGO. Everything starts with one object,
the **array**. This lesson is about what an array is, how to make one, and the one subtle
point that trips up every newcomer: when two arrays secretly share memory.

## Why not just use lists?

A Python list can hold anything: an integer, a string and another list, side by side. That
freedom has a cost. Each element is a full Python object stored somewhere in memory, and the
list only holds **pointers** (memory addresses) to them. To add two lists of numbers element
by element, Python must, for every element, follow a pointer, check what type the object is,
look up how to add that type, build a brand-new object for the result and store a pointer to
it. The arithmetic itself is one machine instruction; the bookkeeping around it is dozens.

A NumPy **array** (its full name is `ndarray`, for *n-dimensional array*) is different in
three ways:

1. it is **homogeneous**: every element has the same type, such as a 64-bit float;
2. it is **contiguous**: the raw numbers sit next to each other in one block of memory,
   with no pointers and no per-element objects;
3. operations on it run in **compiled C loops** inside NumPy, so the type is checked once
   for the whole array instead of once per element.

```text
Python list [1.0, 2.0, 3.0]            NumPy array np.array([1.0, 2.0, 3.0])

 list ─┬─> ptr ──> [float object 1.0]   one block of 24 bytes:
       ├─> ptr ──> [float object 2.0]   ┌────────┬────────┬────────┐
       └─> ptr ──> [float object 3.0]   │  1.0   │  2.0   │  3.0   │
                                        └────────┴────────┴────────┘
   (each float object ≈ 24 bytes,          8 bytes each, side by side
    plus 8 bytes per pointer)
```

You import NumPy under the short name `np`, a convention every scientist follows. Let's
measure the difference on the sum of squares of a million numbers:

```python run
import time
import numpy as np

n = 1_000_000
xs = list(range(n))            # a Python list
a = np.arange(n)               # the same numbers as a NumPy array

t0 = time.perf_counter()
total_list = sum(x * x for x in xs)
t1 = time.perf_counter()
total_np = np.sum(a * a)
t2 = time.perf_counter()

print("list :", total_list, f"{t1 - t0:.4f} s")
print("numpy:", total_np, f"{t2 - t1:.4f} s")
print(f"numpy is about {(t1 - t0) / (t2 - t1):.0f} times faster")
```

On a typical laptop NumPy wins by a factor of 20 to 100; in the browser the exact number varies,
but the gap is always large. Memory tells the same story: a list of a million floats takes
about 32 MB, the array 8 MB.

:::note Arrays are not a replacement for every list
Arrays shine when you have **many numbers of one type** and want to do the **same thing to
all of them**. A shopping list, a list of student records or a queue of tasks should stay a
Python list or dictionary. And growing an array one element at a time with `np.append` is
slow, because each call copies the whole array: build a list first and convert it once, or
create the array at its final size and fill it.
:::

## Making arrays

There are two routes: convert existing data, or ask NumPy to generate it.

```python run
import numpy as np

a = np.array([2.0, 4.5, 7.1])                  # from a list
m = np.array([[1, 2, 3], [4, 5, 6]])           # from a list of lists: 2 rows, 3 columns
print(a)
print(m)

print(np.zeros(4))            # four 0.0s
print(np.ones((2, 3)))        # 2x3 of 1.0; note the shape is ONE tuple argument
print(np.full(3, 9.81))       # three copies of g
print(np.eye(3))              # 3x3 identity matrix
print(np.arange(0, 10, 2))    # like range: start, stop (excluded), step
print(np.linspace(0, 1, 5))   # 5 points from 0 to 1, BOTH ends included
```

The two workhorses for sampling a variable are `arange` and `linspace`:

| Call | Means | Endpoint |
|---|---|---|
| `np.arange(start, stop, step)` | start, start + step, ... while below stop | `stop` excluded |
| `np.linspace(start, stop, num)` | exactly `num` equally spaced points | `stop` included |

For a physics grid you almost always want `linspace`: you know how many points you want and
you want both ends of the interval. `arange` with a non-integer step is a trap, because the
number of points depends on rounding. `np.arange(0, 1.0, 0.1)` gives 10 points, but
`np.arange(1, 1.3, 0.1)` gives 4, not 3: the stop value $1.3$ is stored as a number a
hair above 1.3 while $1 + 3 \times 0.1$ lands a hair below it, so 1.3 sneaks in. Lesson 6
explains why.

```python run
import numpy as np
print(len(np.arange(1, 1.3, 0.1)), np.arange(1, 1.3, 0.1))   # 4 points, not 3
print(len(np.linspace(1, 1.3, 4)), np.linspace(1, 1.3, 4))   # exactly what you asked for
```

`np.zeros_like(a)` and `np.ones_like(a)` make a new array with the same shape and type as
`a`, which is the usual way to create an output array before filling it.

## Shape, dtype and the attributes of an array

Every array carries a small header that describes the block of numbers:

| Attribute | Meaning | For `np.zeros((3, 4))` |
|---|---|---|
| `ndim` | number of **axes** (dimensions) | `2` |
| `shape` | length along each axis, as a tuple | `(3, 4)` |
| `size` | total number of elements | `12` |
| `dtype` | the element type | `float64` |
| `itemsize` | bytes per element | `8` |
| `nbytes` | total bytes of data | `96` |

The **dtype** (data type) is the type shared by every element. The ones you will use most:

| dtype | Holds | Bytes | Typical use |
|---|---|---|---|
| `float64` | double-precision real numbers | 8 | almost all science (the default) |
| `float32` | single precision | 4 | GPUs, huge datasets, images |
| `int64` | whole numbers in $\pm 9.2 \times 10^{18}$ | 8 | counters, indices |
| `int8`, `uint8` | $-128..127$, $0..255$ | 1 | pixel values, compact flags |
| `complex128` | complex numbers | 16 | quantum mechanics, Fourier transforms |
| `bool` | `True`/`False` | 1 | masks (lesson 3) |

NumPy picks the dtype from the data (`[1, 2]` gives integers, `[1, 2.0]` gives floats), or
you can say what you want with `dtype=`:

```python run
import numpy as np

a = np.array([1, 2, 3])
b = np.array([1, 2, 3], dtype=float)
c = np.array([1 + 2j, 3])
print(a.dtype, b.dtype, c.dtype)

pos = np.zeros((1000, 3))         # 1000 particles, x, y, z
print(pos.ndim, pos.shape, pos.size, pos.dtype, pos.nbytes, "bytes")

# Mixing types: NumPy "upcasts" to a type that can hold both
print((a + b).dtype, (a * 0.5).dtype)

# Fixed-size integers can overflow silently
small = np.array([100, 120], dtype=np.int8)
print(small + small)              # 200 and 240 do not fit in int8: they wrap round
```

That last line shows a real danger. Python's own integers grow without limit, but NumPy
integers are fixed-size, exactly like integers in C, and they **wrap around** when they
overflow, with no error. With `int64` you rarely meet this, but with `int8` image data or
`int32` on some platforms you can.

Another silent conversion: storing a float into an **integer** array truncates it.

```python run
import numpy as np
counts = np.zeros(3, dtype=int)
counts[0] = 2.9
print(counts)                     # [2 0 0]: the .9 is thrown away without warning
```

## Axes, reshaping and reductions

A 2D array has two axes. By NumPy's convention **axis 0 runs down the rows** and **axis 1
runs across the columns**. Shape `(3, 4)` means 3 rows of 4 columns, and `m[i, j]` is row `i`,
column `j`.

```text
             axis 1 →
           col0 col1 col2 col3
axis 0  r0 [  0    1    2    3 ]
  ↓     r1 [  4    5    6    7 ]
        r2 [  8    9   10   11 ]
```

`reshape` gives the same numbers a new shape, as long as the total size is unchanged. One
length may be `-1`, meaning "work it out". `ravel` (or `flatten`) goes back to 1D, and `.T`
transposes (swaps the axes).

```python run
import numpy as np

v = np.arange(12)
m = v.reshape(3, 4)
print(m)
print(v.reshape(2, -1).shape)      # -1 becomes 6
print(m.T.shape)                    # (4, 3)
print(m.ravel())
```

The elements are laid out row by row (the last index changes fastest), called **row-major**
or **C order**. That is why `np.arange(12).reshape(3, 4)` fills the first row with 0 to 3.

A **reduction** combines many elements into fewer: `sum`, `mean`, `std`, `min`, `max`,
`prod`, and `argmin`/`argmax` (the **index** of the smallest or largest element). Without
an `axis` argument it reduces the whole array to one number. With `axis=k` it **collapses
axis `k`**, so that axis disappears from the shape:

```python run
import numpy as np
m = np.arange(12).reshape(3, 4)
print("total        :", m.sum())
print("axis=0 (down):", m.sum(axis=0), "shape", m.sum(axis=0).shape)   # one per column
print("axis=1 (across):", m.sum(axis=1), "shape", m.sum(axis=1).shape) # one per row
print("max of each row:", m.max(axis=1), " at column", m.argmax(axis=1))
```

The phrase "collapse axis $k$" is the reliable way to think about it. `m.sum(axis=0)` adds
*down* the rows, so the rows disappear and you get one number per column: shape `(3, 4)`
becomes `(4,)`. If you want to keep the collapsed axis with length 1 (handy for lesson 2's
broadcasting), pass `keepdims=True`, which gives shape `(1, 4)`.

:::example A week of temperature readings
**Problem.** A weather station logs the air temperature every hour for 7 days. Find the mean
temperature of each day, the hottest day, and the hour of the day that is warmest on average.

**Plan.** Put the 168 readings in an array of shape `(7, 24)`: one row per day, one column per
hour. Then "per day" means reducing across the hours (axis 1), and "per hour of day, averaged
over days" means reducing down the days (axis 0).

**Solution.** We generate realistic fake data: a daily cycle peaking mid-afternoon, a slow
warming trend over the week and some noise.

1. Build an hour index and the model temperatures, then reshape to `(7, 24)`.
2. Daily means: `T.mean(axis=1)`, one per day; the hottest day is its `argmax`.
3. Hourly profile: `T.mean(axis=0)`, one per hour; the warmest hour is its `argmax`.

```python run
import numpy as np

rng = np.random.default_rng(0)
hours = np.arange(7 * 24)                                    # 0..167
T = (22 + 6 * np.sin(2 * np.pi * (hours - 9) / 24)           # daily cycle, peak near 15:00
     + 0.3 * hours / 24                                      # warming 0.3 °C per day
     + rng.normal(0, 0.5, hours.size))                       # noise
T = T.reshape(7, 24)

daily = T.mean(axis=1)
profile = T.mean(axis=0)
print("daily means (°C):", np.round(daily, 2))
print("hottest day: day", daily.argmax())
print("warmest hour of day:", profile.argmax(), "h, at", round(profile.max(), 2), "°C")
```

**Check.** The sine is largest when $(h - 9)/24 = 1/4$, that is at $h = 15$, so the warmest
hour should be 15 (noise may move it by one). The trend adds 0.3 °C per day, so the last day
should be hottest and the daily means should rise by about 0.3 each day. Both are what we see.
:::

## Views and copies

Here is the point that surprises everyone. Slicing a list makes a new list. **Slicing an
array does not copy the data**: it makes a **view**, a new array header that looks into the
*same* block of memory. Change the view and the original changes too.

```python run
import numpy as np

a = np.arange(6)
b = a[1:4]          # a view of elements 1, 2, 3
b[0] = 100
print("a =", a)     # a changed!
print("shares memory?", np.shares_memory(a, b))

c = a[1:4].copy()   # an independent copy
c[0] = -1
print("a =", a)     # unchanged this time
print("shares memory?", np.shares_memory(a, c))
```

NumPy does this deliberately. Taking a slice of a 10 GB dataset should not cost 10 GB more
memory and a long copy. Views are made by slicing, `reshape` (when possible), `.T`, `ravel`
(when possible) and `.view()`. Copies are made by `.copy()`, `np.array(a)`, arithmetic like
`a + 1` (the result is always new), and the "fancy" indexing of lesson 3.

How can a view of every second element exist without copying? Each array stores
**strides**: how many bytes to jump to reach the next element along each axis.

```python run
import numpy as np
m = np.arange(12, dtype=np.int64).reshape(3, 4)
print(m.strides)          # (32, 8): 32 bytes to the next row, 8 to the next column
print(m[:, ::2].strides)  # (32, 16): every second column is a 16-byte jump
print(m.T.strides)        # (8, 32): transposing just swaps the strides, no data moves
```

So transposing a matrix with a million entries costs nothing: NumPy just swaps two numbers in
the header. You rarely need to think about strides, but knowing they exist explains why views
are free and why some operations (like `reshape` on a transposed array) must copy.

Plain assignment is different again: `b = a` copies nothing at all, not even the header. It
just gives the *same* array a second name, exactly as with lists.

:::example Projectile on a grid of times
**Problem.** A ball is launched at 20 m/s at 45° (no air resistance, $g = 9.81\ \text{m/s}^2$).
Sample its flight at 201 times from launch to landing, store the positions in one `(201, 2)`
array, and find the maximum height and the range. Compare with the formulas
$h_\text{max} = v^2 \sin^2\theta / 2g$ and $R = v^2 \sin 2\theta / g$.

**Plan.** The flight time is $t_f = 2 v \sin\theta / g$. Use `linspace` for the times (both ends
wanted), compute $x$ and $y$ for all times at once, and put them side by side as columns.

**Solution.**

1. `t = np.linspace(0, tf, 201)`.
2. $x = v\cos\theta\, t$ and $y = v \sin\theta\, t - \tfrac12 g t^2$, computed on whole arrays.
3. `np.column_stack([x, y])` makes the `(201, 2)` array; column 0 is $x$, column 1 is $y$.
4. Reduce: the maximum of column 1, and the last value of column 0.

```python run
import numpy as np

v, theta, g = 20.0, np.radians(45), 9.81
tf = 2 * v * np.sin(theta) / g
t = np.linspace(0, tf, 201)
x = v * np.cos(theta) * t
y = v * np.sin(theta) * t - 0.5 * g * t**2
pos = np.column_stack([x, y])
print("shape:", pos.shape)

ymax = pos[:, 1].max()
print(f"max height: {ymax:.4f} m   formula: {v**2 * np.sin(theta)**2 / (2 * g):.4f} m")
print(f"range     : {pos[-1, 0]:.4f} m   formula: {v**2 * np.sin(2 * theta) / g:.4f} m")
print("index of top of flight:", pos[:, 1].argmax())
```

**Check.** Both numbers match their formulas to all the digits shown. The top of the flight is
at index 100, the middle of 201 samples, as symmetry demands. Notice that no Python loop
appeared: `t` is an array, so every formula was applied to all 201 times at once. Lesson 2
turns this habit into a method.
:::

:::warning Common mistakes
1. **`np.zeros(3, 4)` instead of `np.zeros((3, 4))`.** The shape is a single tuple; the second
   positional argument is the dtype, so this raises a `TypeError`.
2. **`arange` with a float step.** The number of points depends on rounding. Use `linspace`
   when you know how many points you need.
3. **Forgetting a slice is a view.** You "save" `first = data[:10]`, later modify `data`, and
   `first` changes too. Call `.copy()` when you need a snapshot.
4. **Silent truncation and overflow.** Putting `2.9` into an `int` array stores `2`;
   `int8` arithmetic wraps round. Create float arrays (`np.zeros(n)` is float by default) for
   physical quantities.
5. **Mixing up `axis=0` and `axis=1`.** Remember "the axis you name is the one that
   disappears". If the shape of the result surprises you, print it.
6. **Ragged lists.** `np.array([[1, 2], [3]])` cannot be a 2D array, because the rows have
   different lengths. Recent NumPy raises a `ValueError`; older versions made an array of
   Python objects, which is slow and almost never what you meant.
:::

:::quiz Quick check
- q: "What is the shape of `np.arange(24).reshape(2, 3, 4).sum(axis=1)`?"
  options: ["`(2, 3)`", "`(2, 4)`", "`(3, 4)`", "`(24,)`"]
  answer: B
  solution: |
    1. The array has shape `(2, 3, 4)`, so axis 0 has length 2, axis 1 length 3, axis 2 length 4.
    2. Summing over `axis=1` collapses that axis: it disappears from the shape.
    3. What is left is `(2, 4)`, so the answer is **B**. A would come from `axis=2`, C from `axis=0`, and D is the flattened original.
- q: "After `a = np.arange(5); b = a[::2]; b[1] = 99`, what is `a`?"
  options: ["`[0 1 2 3 4]`", "`[0 1 99 3 4]`", "`[0 99 2 3 4]`", "`[99 1 2 3 4]`"]
  answer: B
  solution: |
    1. `a[::2]` is a view of elements 0, 2 and 4 of `a`, so `b` is `[0 2 4]` and shares memory with `a`.
    2. `b[1]` is the second element of the view, which is `a[2]`.
    3. Setting it to 99 changes `a[2]`, so `a` becomes `[0 1 99 3 4]`: **B**. A would be right only if slicing copied; C confuses `b[1]` with `a[1]`.
- q: "Which calls give exactly 11 points from 0 to 1 including both ends? Select all that apply."
  type: multi
  options: ["`np.linspace(0, 1, 11)`", "`np.arange(0, 1, 0.1)`", "`np.arange(11) / 10`", "`np.linspace(0, 1, 10)`"]
  answer: [A, C]
  solution: |
    1. A: `linspace` with `num=11` gives 11 equally spaced points with both ends included: 0, 0.1, ..., 1.
    2. B: `arange` excludes the stop value, so it gives 0, 0.1, ..., 0.9: 10 points, and 1 is missing.
    3. C: `np.arange(11)` is 0..10; dividing by 10 gives 0, 0.1, ..., 1.0: 11 points. Correct.
    4. D: 10 points means 9 gaps of 1/9, so the spacing is not 0.1.
    5. The correct set is **A and C**.
- q: "What does `np.array([1, 2, 3]) * 0.5` have as its dtype?"
  options: ["`int64`", "`float64`", "`int8`", "`object`"]
  answer: B
  solution: |
    1. The array starts as integers.
    2. Multiplying by the float `0.5` needs a type that can hold fractions, so NumPy upcasts the result.
    3. The result `[0.5 1.  1.5]` has dtype **float64**. Integers cannot hold 0.5, so A and C are wrong; `object` arrays only appear for mixed Python objects.
:::

## Exercises

:::exercise [easy] A grid of sample points
Write `sample(a, b, n)` that returns an array of `n` equally spaced points from `a` to `b`,
both included, and `spacing(a, b, n)` that returns the distance between neighbouring points.

```python starter
import numpy as np

def sample(a, b, n):
    pass

def spacing(a, b, n):
    pass
```

```python tests
import numpy as np
x = sample(0, 2, 5)
assert isinstance(x, np.ndarray), "return a NumPy array"
assert np.allclose(x, [0, 0.5, 1, 1.5, 2]), f"got {x}"
assert len(sample(-1, 1, 101)) == 101
assert abs(spacing(0, 2, 5) - 0.5) < 1e-12
assert abs(spacing(0, 1, 11) - 0.1) < 1e-12
```

:::solution
```python
import numpy as np

def sample(a, b, n):
    return np.linspace(a, b, n)

def spacing(a, b, n):
    return (b - a) / (n - 1)
```
`linspace` includes both ends, so `n` points make `n - 1` gaps, each of width
$(b - a)/(n - 1)$. Forgetting the "minus one" (the *fencepost* error) is the classic slip.
:::
:::

:::exercise [easy] Column statistics
A data array has one row per measurement and one column per sensor. Write
`column_means(data)` returning the mean of each column, and `best_row(data)` returning the
index of the row whose **total** is largest.

```python starter
import numpy as np

def column_means(data):
    pass

def best_row(data):
    pass
```

```python tests
import numpy as np
d = np.array([[1.0, 2.0, 3.0],
              [4.0, 5.0, 6.0],
              [0.0, 9.0, 0.0]])
assert np.allclose(column_means(d), [5/3, 16/3, 3.0]), "one mean per column"
assert column_means(d).shape == (3,)
assert best_row(d) == 1, "row 1 sums to 15"
assert best_row(np.array([[5.0], [7.0], [1.0]])) == 1
```

:::solution
```python
import numpy as np

def column_means(data):
    return np.asarray(data).mean(axis=0)

def best_row(data):
    return int(np.asarray(data).sum(axis=1).argmax())
```
"One per column" means the rows must disappear, so we collapse axis 0. Row totals collapse
the columns, axis 1, and `argmax` returns the position of the largest total.
:::
:::

:::exercise [medium] Normalise without side effects
Write `normalised(v)` that returns a copy of the 1D array `v` scaled so that its largest
absolute value is 1, **without changing `v`**. If every element is zero, return a copy of
`v` unchanged.

```python starter
import numpy as np

def normalised(v):
    pass
```

```python tests
import numpy as np
v = np.array([2.0, -4.0, 1.0])
w = normalised(v)
assert np.allclose(w, [0.5, -1.0, 0.25]), f"got {w}"
assert np.allclose(v, [2.0, -4.0, 1.0]), "the input must not change"
assert not np.shares_memory(v, w), "return a new array"
z = np.zeros(3)
assert np.allclose(normalised(z), 0) and not np.shares_memory(z, normalised(z))
assert normalised(np.array([1, 2])).dtype.kind == "f", "integer input should give floats"
```

:::hint
Find the scale with `np.abs(v).max()`. Dividing creates a new array, so `v / m` already
leaves `v` alone; but the all-zero case needs an explicit `.copy()`.
:::

:::solution
```python
import numpy as np

def normalised(v):
    v = np.asarray(v, dtype=float)
    m = np.abs(v).max()
    if m == 0:
        return v.copy()
    return v / m
```
`v / m` always builds a fresh array, so the input is safe. The trap is writing `v /= m`,
which divides **in place** and changes the caller's data. Converting with `dtype=float`
avoids integer division problems; for float input `np.asarray` returns the same array, which
is why the zero case must copy explicitly.
:::
:::

:::exercise [medium] Reshape a time series
A sensor writes one reading per minute. Write `hourly_max(readings)` that takes a 1D array
whose length is a multiple of 60 and returns the maximum of each hour, using `reshape`
(no loops).

```python starter
import numpy as np

def hourly_max(readings):
    pass
```

```python tests
import numpy as np
r = np.arange(180.0)
assert np.allclose(hourly_max(r), [59, 119, 179]), f"got {hourly_max(r)}"
r2 = np.zeros(120); r2[30] = 5; r2[61] = 7
assert np.allclose(hourly_max(r2), [5, 7])
assert hourly_max(np.ones(60)).shape == (1,)
```

:::hint
Shape `(hours, 60)` puts one hour per row. Which axis must collapse?
:::

:::solution
```python
import numpy as np

def hourly_max(readings):
    r = np.asarray(readings)
    return r.reshape(-1, 60).max(axis=1)
```
Because arrays are row-major, `reshape(-1, 60)` puts minutes 0 to 59 in row 0, 60 to 119 in
row 1, and so on: exactly one hour per row. Reducing across each row (axis 1) gives one
maximum per hour. `-1` lets NumPy work out the number of hours.
:::
:::

:::exercise [hard] Centre of mass
`pos` has shape `(N, 3)` (positions of $N$ particles) and `m` has shape `(N,)` (their
masses). Write `centre_of_mass(pos, m)` returning the 3-vector
$\mathbf{R} = \sum_i m_i \mathbf{r}_i / \sum_i m_i$, and `radius_of_gyration(pos, m)`
returning $R_g = \sqrt{\sum_i m_i |\mathbf{r}_i - \mathbf{R}|^2 / \sum_i m_i}$. No Python loops.

```python starter
import numpy as np

def centre_of_mass(pos, m):
    pass

def radius_of_gyration(pos, m):
    pass
```

```python tests
import numpy as np
pos = np.array([[0.0, 0, 0], [2.0, 0, 0]])
m = np.array([1.0, 1.0])
assert np.allclose(centre_of_mass(pos, m), [1, 0, 0])
assert abs(radius_of_gyration(pos, m) - 1.0) < 1e-12
m2 = np.array([3.0, 1.0])
assert np.allclose(centre_of_mass(pos, m2), [0.5, 0, 0]), "heavier particle pulls the centre"
rng = np.random.default_rng(1)
P = rng.normal(size=(500, 3)); M = rng.uniform(1, 2, 500)
R = centre_of_mass(P, M)
assert R.shape == (3,)
assert np.allclose(centre_of_mass(P + 5.0, M), R + 5.0), "shifting all particles shifts the centre"
assert abs(radius_of_gyration(P + 5.0, M) - radius_of_gyration(P, M)) < 1e-9, "Rg ignores shifts"
```

:::hint
`m[:, None]` has shape `(N, 1)`, so `pos * m[:, None]` multiplies each row by its own mass
(this is broadcasting, the subject of lesson 2). Then collapse the particle axis, axis 0.
For $R_g$, `((pos - R)**2).sum(axis=1)` gives the squared distance of each particle.
:::

:::solution
```python
import numpy as np

def centre_of_mass(pos, m):
    pos = np.asarray(pos, dtype=float)
    m = np.asarray(m, dtype=float)
    return (pos * m[:, None]).sum(axis=0) / m.sum()

def radius_of_gyration(pos, m):
    pos = np.asarray(pos, dtype=float)
    m = np.asarray(m, dtype=float)
    R = centre_of_mass(pos, m)
    d2 = ((pos - R) ** 2).sum(axis=1)        # squared distance of each particle, shape (N,)
    return np.sqrt((m * d2).sum() / m.sum())
```
Each step keeps track of shapes: `pos * m[:, None]` is `(N, 3)`, summing over particles
(axis 0) gives `(3,)`. `pos - R` subtracts the same 3-vector from every row; squaring and
summing over the coordinate axis (axis 1) gives one squared distance per particle. The tests
check two physical facts: moving every particle by the same vector moves the centre by that
vector, and leaves the radius of gyration unchanged.
:::
:::

:::exercise [hard] Moving average with cumsum
Write `moving_average(x, k)` returning the averages of every window of `k` consecutive
elements of the 1D array `x` (so the result has `len(x) - k + 1` elements), without a Python
loop. Use `np.cumsum`: if $S_j = x_0 + \dots + x_{j-1}$ (with $S_0 = 0$), the sum of a window
from $i$ to $i + k - 1$ is $S_{i+k} - S_i$.

```python starter
import numpy as np

def moving_average(x, k):
    pass
```

```python tests
import numpy as np
assert np.allclose(moving_average(np.array([1.0, 2, 3, 4, 5]), 2), [1.5, 2.5, 3.5, 4.5])
assert np.allclose(moving_average(np.array([1.0, 2, 3, 4, 5]), 5), [3.0])
assert np.allclose(moving_average(np.array([4.0, 8]), 1), [4, 8])
rng = np.random.default_rng(3)
x = rng.normal(size=200)
slow = np.array([x[i:i + 7].mean() for i in range(len(x) - 6)])
assert np.allclose(moving_average(x, 7), slow), "must agree with the direct calculation"
```

:::hint
Build `S = np.concatenate([[0.0], np.cumsum(x)])`, which has length `len(x) + 1`. Then
`S[k:]` and `S[:-k]` line up the right ends and left ends of every window.
:::

:::solution
```python
import numpy as np

def moving_average(x, k):
    x = np.asarray(x, dtype=float)
    S = np.concatenate([[0.0], np.cumsum(x)])
    return (S[k:] - S[:-k]) / k
```
`S` has one more element than `x`. `S[k:]` has elements $S_k, S_{k+1}, \dots$ and `S[:-k]`
has $S_0, S_1, \dots$; both have length `len(x) - k + 1`, and their difference is exactly the
window sums. The work is $O(n)$ whatever `k` is, compared with $O(nk)$ for averaging each
window separately. (For very long series of large numbers, subtracting two big running sums
loses some precision; lesson 6 shows why.)
:::
:::

:::summary
- A NumPy **array** (`ndarray`) holds many numbers of one **dtype** in one contiguous block of memory; operations run in compiled loops, typically 20 to 100 times faster than Python lists.
- Create arrays with `np.array`, `zeros`, `ones`, `full`, `eye`, `arange` (stop excluded) and `linspace` (exactly `num` points, both ends included; prefer it for float grids).
- An array's header gives its `ndim`, `shape`, `size`, `dtype` and `nbytes`. Use `float64` for physical quantities; NumPy integers are fixed-size and can overflow or truncate silently.
- `reshape`, `ravel` and `.T` change how the numbers are viewed, not the numbers. Axis 0 runs down rows, axis 1 across columns; a reduction with `axis=k` collapses axis `k`.
- Slices are **views** that share memory with the original; use `.copy()` for an independent array. Arithmetic always makes a new array.
:::
