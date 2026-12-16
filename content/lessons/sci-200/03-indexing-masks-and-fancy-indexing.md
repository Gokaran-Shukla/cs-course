---
title: "Indexing, masks and fancy indexing"
minutes: 75
objectives:
  - "Slice multi-dimensional arrays by row, column, block and step"
  - "Select and modify elements with boolean masks built from comparisons combined with `&`, `|` and `~`"
  - "Use integer index arrays (fancy indexing) to pick, reorder, sort and gather elements"
  - "Predict which indexing operations return views and which return copies"
  - "Accumulate into repeated indices correctly with `np.add.at` and `np.bincount`"
---

A particle detector records a million collision events. For each one you have the energy
deposited, the angle of the track and a quality flag. The physics question is narrow: how many
events above 50 GeV, within 30° of the beam axis, with a good quality flag, and what is their
mean energy? In a spreadsheet you would filter rows. In Python with lists you would write a
loop with an `if`. In NumPy you write **one line**, and it runs a hundred times faster than the
loop. The tool is the **boolean mask**, and together with its partner, the **index array**, it
is how scientists select, clean, sort and reorganise data without loops.

## Slicing in more than one dimension

You know slicing from lists: `a[start:stop:step]`, with `stop` excluded and negative indices
counting from the end. An array with several axes takes one slice (or index) **per axis**,
separated by commas.

```python run
import numpy as np

m = np.arange(20).reshape(4, 5)
print(m)
print("m[1, 3]   =", m[1, 3])            # one element: row 1, column 3
print("m[1]      =", m[1])               # a whole row (same as m[1, :])
print("m[:, 2]   =", m[:, 2])            # a whole column
print("m[1:3, 1:4] =\n", m[1:3, 1:4])    # a block: rows 1-2, columns 1-3
print("m[::2, ::-1] =\n", m[::2, ::-1])  # every second row, columns reversed
print("m[-1, -1] =", m[-1, -1])          # last element
```

Two details matter.

**An integer index removes an axis; a slice keeps it.** `m[:, 2]` has shape `(4,)`, a 1D array,
but `m[:, 2:3]` has shape `(4, 1)`, a column. Both hold the same numbers, but they broadcast
differently (lesson 2).

**Basic slicing gives a view.** Everything in this section (integers and slices) returns a
view into the original memory. Assigning to a slice writes into the original array, which is
often exactly what you want:

```python run
import numpy as np

T = np.zeros((5, 6))          # a temperature grid
T[0, :] = 100.0               # hot top edge
T[:, 0] = 50.0                # warm left edge
T[2:4, 2:4] = -10.0           # a cold block in the middle
print(T)
```

Setting boundary values on a grid like this is the first line of every finite-difference
solver, including the heat equation in this module's project. The ellipsis `...` stands for
"all remaining axes", so `a[..., 0]` is the first component along the *last* axis of an
array of any dimension, handy for arrays of vectors such as `pos[..., 0]` for all
$x$-coordinates.

## Boolean masks

A comparison on an array gives an array of `True`/`False` values of the same shape: a
**boolean mask**. Indexing with a mask, `a[mask]`, picks out the elements where the mask is
`True`, as a 1D array.

```python run
import numpy as np

E = np.array([12.0, 75.5, 48.2, 103.1, 51.0, 7.7])   # energies in GeV
mask = E > 50
print(mask)
print(E[mask])                 # only the selected energies
print("how many:", mask.sum()) # True counts as 1, False as 0
print("fraction:", mask.mean())
```

`mask.sum()` counts the `True` values and `mask.mean()` gives the fraction: two idioms you will
use constantly.

To combine conditions use the element-wise operators **`&` (and), `|` (or), `~` (not)**, and
**always put each comparison in parentheses**, because `&` binds more tightly than `>`:

```python run
import numpy as np

E = np.array([12.0, 75.5, 48.2, 103.1, 51.0, 7.7])
angle = np.array([5.0, 25.0, 10.0, 40.0, 12.0, 3.0])   # degrees from the beam
good = np.array([True, True, True, True, False, True])

sel = (E > 50) & (angle < 30) & good
print("selected events:", np.nonzero(sel)[0])
print("their energies :", E[sel], " mean:", E[sel].mean())
print("outside the cuts:", E[~sel])
```

Python's `and`, `or` and `not` do **not** work here: they ask whether a whole array is true,
which is ambiguous, and raise `ValueError: The truth value of an array with more than one
element is ambiguous`. To ask about a whole mask, use `mask.any()` ("is at least one true?")
or `mask.all()` ("are all true?").

**Assigning through a mask** changes exactly the selected elements in place. This is the
standard way to clean data:

```python run
import numpy as np

signal = np.array([0.2, -0.1, 3.5, 0.4, -7.0, 0.3])
signal[signal < 0] = 0.0          # clip negative readings to zero
print(signal)

x = np.array([1.0, np.nan, 3.0, np.nan, 5.0])
print("mean with NaN:", x.mean())               # NaN spreads through arithmetic
print("mask of NaN  :", np.isnan(x))
print("mean of good :", x[~np.isnan(x)].mean(), " or np.nanmean:", np.nanmean(x))
```

**NaN** ("not a number") is the floating-point value for undefined or missing results, such as
`0/0`, or a sensor that recorded nothing. Any arithmetic with NaN gives NaN, and `NaN == NaN` is
`False`, so you cannot find NaNs with `==`; use `np.isnan`. NumPy's `nanmean`, `nansum`,
`nanmax` and friends skip NaNs for you.

On a 2D array, a 2D mask selects elements and returns a 1D array. A 1D mask along one axis
selects whole rows or columns and keeps the other axis:

```python run
import numpy as np
data = np.array([[1.0, 200.0], [2.0, 180.0], [3.0, 950.0], [4.0, 210.0]])   # time, reading
keep = data[:, 1] < 500             # one True/False per row
print(data[keep])                   # whole rows where the reading is sensible
```

:::example Cleaning a noisy sensor record
**Problem.** A pressure sensor logs one value per second for an hour. Sometimes it drops out
(NaN) and sometimes it spikes (a reading more than 5 standard deviations from the median).
Report how many readings are bad, replace each bad reading by the median of the good ones,
and give the mean before and after cleaning.

**Plan.** Build one mask per problem and combine them with `|`. Use robust statistics (the
median) to define a spike, since the spikes themselves would inflate a mean.

**Solution.**

1. Simulate the data: 1013 hPa plus noise, then plant some NaNs and spikes.
2. `nan = np.isnan(p)`.
3. Median and standard deviation of the non-NaN values: `np.nanmedian`, `np.nanstd`.
4. `spike = np.abs(p - med) > 5 * sd`. A comparison with NaN gives `False`, so NaNs are never
   counted as spikes.
5. `bad = nan | spike`; replace with `p[bad] = med`.

```python run
import numpy as np

rng = np.random.default_rng(7)
p = 1013 + rng.normal(0, 0.8, 3600)
p[rng.choice(3600, 25, replace=False)] = np.nan          # dropouts
p[rng.choice(3600, 10, replace=False)] += 60             # spikes

nan = np.isnan(p)
med, sd = np.nanmedian(p), np.nanstd(p)
with np.errstate(invalid="ignore"):                      # silence NaN comparison warnings
    spike = np.abs(p - med) > 5 * sd
bad = nan | spike
print("NaN:", nan.sum(), " spikes:", spike.sum(), " bad total:", bad.sum())
print("mean before (ignoring NaN):", round(np.nanmean(p), 3))
clean = p.copy()
clean[bad] = med
print("mean after cleaning       :", round(clean.mean(), 3))
```

**Check.** We planted 25 NaNs and 10 spikes, so we expect about 35 bad readings (a spike that
landed on a NaN would remain NaN, so occasionally fewer spikes are found). The cleaned mean
is close to 1013, while the raw mean is pulled up by the spikes: ten spikes of 60 hPa in 3,575
values add about $600/3575 \approx 0.17$ hPa. Replacing bad points by the median is the
simplest repair; interpolating between neighbours (`np.interp`) is often better for smooth
signals.
:::

## Fancy indexing with integer arrays

Indexing with a **list or array of integers** picks out the elements at those positions, in
that order. NumPy calls this **fancy indexing** (or advanced indexing). Indices may repeat and
come in any order.

```python run
import numpy as np

a = np.array([10, 20, 30, 40, 50])
idx = np.array([4, 0, 0, 2])
print(a[idx])                    # [50 10 10 30]: picks, reorders, repeats

m = np.arange(12).reshape(3, 4)
print(m[[2, 0]])                 # rows 2 and 0
print(m[:, [3, 1]])              # columns 3 and 1
print(m[[0, 1, 2], [3, 2, 1]])   # pairs (0,3), (1,2), (2,1): one element each
```

The last line shows the rule for two index arrays: they are paired up element by element (and
broadcast together, lesson 2), giving one element per pair, **not** a block. To get the block
of rows `[0, 2]` and columns `[1, 3]`, use `np.ix_`: `m[np.ix_([0, 2], [1, 3])]`.

The functions that *return* index arrays are where fancy indexing earns its keep:

| Function | Returns |
|---|---|
| `np.argsort(a)` | the indices that would sort `a` |
| `np.nonzero(mask)` / `np.where(mask)` | the indices where `mask` is true (one array per axis) |
| `np.argmax`, `np.argmin` | the index of the largest / smallest |
| `np.argpartition(a, k)` | indices with the `k` smallest first (unsorted), fast |
| `np.searchsorted(sorted_a, v)` | where `v` would be inserted to keep order |

The great use of `argsort` is sorting one array **by another**. Sorting the energies alone
would scramble their link to the angles; sorting with the same index array keeps every event
together:

```python run
import numpy as np

E = np.array([12.0, 75.5, 48.2, 103.1, 51.0])
angle = np.array([5.0, 25.0, 10.0, 40.0, 12.0])
order = np.argsort(E)[::-1]          # largest energy first
print("order :", order)
print("E     :", E[order])
print("angle :", angle[order])       # angles follow their events

# A table with one row per event: sort the rows by column 0
table = np.column_stack([E, angle])
print(table[np.argsort(table[:, 0])])
```

:::important Fancy indexing copies
Unlike slicing, indexing with a mask or an integer array always makes a **copy**. So
`b = a[a > 0]; b[:] = 0` leaves `a` unchanged. But **assigning** through fancy indexing,
`a[a > 0] = 0` or `a[[1, 3]] = 7`, writes into `a` directly, because Python turns it into a
single "set these elements" call on `a`. The trap is chaining: `a[mask][0] = 99` makes a copy
with `a[mask]` and then changes the copy, so `a` is untouched.
:::

## Repeated indices: `np.add.at` and `bincount`

Suppose you want to add up the energy deposited in each of 5 detector cells. Each event tells
you its cell number and its energy. The obvious line is wrong:

```python run
import numpy as np

cell = np.array([0, 2, 2, 4, 2, 0])
energy = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])

total = np.zeros(5)
total[cell] += energy            # looks right, isn't
print("wrong :", total)          # cell 2 should get 2+3+5 = 10, cell 0 gets 1+6 = 7

total = np.zeros(5)
np.add.at(total, cell, energy)   # unbuffered: every repeat is added
print("add.at:", total)
print("bincount:", np.bincount(cell, weights=energy, minlength=5))
```

`total[cell] += energy` is evaluated as `total[cell] = total[cell] + energy`. The right side
reads the old values, adds, and then the assignment writes cell 2 three times: the last write
wins and two of the deposits are lost. `np.add.at(target, idx, values)` adds every value,
repeats included. For integer labels, `np.bincount(idx, weights=w)` does the same job and is
faster; without weights it simply counts how often each label occurs. This is how you build
histograms, charge-density grids in particle-in-cell codes and sparse-matrix assembly in finite
elements.

:::example A histogram of particle positions on a grid
**Problem.** 100,000 particles are scattered around the centre of a $1 \times 1$ box with a
Gaussian spread of 0.15. Count how many fall in each cell of a $10 \times 10$ grid, discarding
particles outside the box, and check the count against `np.histogram2d`.

**Plan.** Convert each position to integer cell coordinates with `floor(x * 10)`; use a mask
to keep only particles inside; turn the 2D cell coordinate into one integer label
`label = 10 * i + j`; count with `bincount` and reshape to `(10, 10)`.

**Solution.**

1. Draw positions: `pos = rng.normal(0.5, 0.15, size=(N, 2))`.
2. `inside = np.all((pos >= 0) & (pos < 1), axis=1)`: a row is kept if both coordinates are in range.
3. `ij = np.floor(pos[inside] * 10).astype(int)`, shape `(M, 2)`.
4. `label = ij[:, 0] * 10 + ij[:, 1]`; `counts = np.bincount(label, minlength=100).reshape(10, 10)`.

```python run
import numpy as np

rng = np.random.default_rng(0)
N, n = 100_000, 10
pos = rng.normal(0.5, 0.15, size=(N, 2))

inside = np.all((pos >= 0) & (pos < 1), axis=1)
ij = np.floor(pos[inside] * n).astype(int)
label = ij[:, 0] * n + ij[:, 1]
counts = np.bincount(label, minlength=n * n).reshape(n, n)

print("kept", inside.sum(), "of", N, "particles")
print("counts in the middle row:", counts[5])
H, _, _ = np.histogram2d(pos[:, 0], pos[:, 1], bins=n, range=[[0, 1], [0, 1]])
print("same as histogram2d:", np.array_equal(counts, H.astype(int)))
r, c = np.unravel_index(counts.argmax(), counts.shape)
print("busiest cell: row", int(r), "column", int(c))
```

**Check.** The counts sum to the number kept, they peak in the four central cells (indices 4
and 5 in each direction), and they match NumPy's own `histogram2d`. A spread of 0.15 means
the box edges are $0.5/0.15 \approx 3.3$ standard deviations away in each direction, so about
0.2% of particles fall outside: roughly 99,800 kept. `np.unravel_index` converts a position in
the flattened array back to `(row, column)`.
:::

## Views or copies? A summary

| Operation | Result | Writing to the result changes the original? |
|---|---|---|
| `a[3]`, `a[1:5]`, `a[::2]`, `a[:, 0]`, `a[..., 1]` | view (or a scalar) | yes |
| `a.reshape(...)`, `a.T`, `a[None]` | view (when possible) | yes |
| `a[mask]`, `a[[0, 2]]`, `a[idx_array]` | copy | no |
| `a + 1`, `np.sort(a)`, `a.copy()` | new array | no |
| `a[mask] = v`, `a[[0, 2]] = v`, `a[1:5] = v` | (assignment) | writes into `a` |

When in doubt, `np.shares_memory(a, b)` tells you.

:::warning Common mistakes
1. **Missing parentheses with `&` and `|`.** `E > 50 & angle < 30` is parsed as
   `E > (50 & angle) < 30` and fails or gives nonsense. Write `(E > 50) & (angle < 30)`.
2. **Using `and`/`or`/`not` on arrays.** They raise "truth value ... is ambiguous". Use `&`,
   `|`, `~`, or `.any()`/`.all()`.
3. **Testing for NaN with `==`.** `x == np.nan` is always `False`. Use `np.isnan(x)`.
4. **Expecting `a[[0, 1], [2, 3]]` to be a 2x2 block.** It gives two elements, `a[0, 2]` and
   `a[1, 3]`. Use `np.ix_` or slices for blocks.
5. **`total[idx] += w` with repeated indices.** Repeats are lost. Use `np.add.at` or
   `np.bincount`.
6. **Chained indexing for assignment.** `a[mask][0] = 1` changes a temporary copy. Combine the
   selection into one index, or find the positions with `np.nonzero(mask)[0]` first.
7. **Sorting one column on its own.** `np.sort(table[:, 0])` breaks the link to the other
   columns; sort rows with `table[np.argsort(table[:, 0])]`.
:::

:::quiz Quick check
- q: "`a = np.array([3, -1, 4, -1, 5])`. What is `a[a < 0].size` and what is `a` after `a[a < 0] = 0`?"
  options: ["`2` and `[3 0 4 0 5]`", "`2` and `[3 -1 4 -1 5]`", "`3` and `[3 0 4 0 5]`", "`5` and `[0 0 0 0 0]`"]
  answer: A
  solution: |
    1. `a < 0` is `[False True False True False]`: two `True` values.
    2. `a[a < 0]` is `[-1 -1]`, size **2**.
    3. Assigning through the mask writes into `a` itself, so the two -1s become 0: `[3 0 4 0 5]`. The answer is **A**. B forgets that mask assignment writes in place; C miscounts; D confuses the mask with the whole array.
- q: "With `m = np.arange(12).reshape(3, 4)`, which expressions give a result of shape `(3, 1)`? Select all that apply."
  type: multi
  options: ["`m[:, 1]`", "`m[:, 1:2]`", "`m[:, [1]]`", "`m[:, 1][:, None]`"]
  answer: [B, C, D]
  solution: |
    1. A: an integer index removes the axis, so `m[:, 1]` has shape `(3,)`.
    2. B: a slice keeps the axis: `(3, 1)`.
    3. C: a list with one index keeps the axis with length 1: `(3, 1)` (a copy rather than a view).
    4. D: `(3,)` with a new axis inserted at the end is `(3, 1)`.
    5. So **B, C and D**.
- q: "What does this print?"
  code: |
    import numpy as np
    t = np.zeros(3)
    t[[0, 0, 2]] += 1
    print(t)
  options: ["`[2. 0. 1.]`", "`[1. 0. 1.]`", "`[1. 1. 1.]`", "An error"]
  answer: B
  solution: |
    1. `t[[0, 0, 2]] += 1` means `t[[0, 0, 2]] = t[[0, 0, 2]] + 1`.
    2. The right side reads `[0, 0, 0]` and adds 1: `[1, 1, 1]`.
    3. The assignment writes 1 to index 0 (twice) and 1 to index 2. The last write wins, so index 0 is 1, not 2.
    4. Result `[1. 0. 1.]`: **B**. A is what `np.add.at(t, [0, 0, 2], 1)` would give.
- q: "Which selects the rows of the `(N, 3)` array `pos` whose distance from the origin is below 1?"
  options: ["`pos[np.linalg.norm(pos, axis=1) < 1]`", "`pos[pos < 1]`", "`pos[np.linalg.norm(pos) < 1]`", "`pos[(pos**2).sum() < 1]`"]
  answer: A
  solution: |
    1. We need one True/False per row, shape `(N,)`.
    2. A: `np.linalg.norm(pos, axis=1)` gives the length of each row, shape `(N,)`; comparing gives a row mask. Correct.
    3. B: `pos < 1` is an `(N, 3)` mask comparing each coordinate, and `pos[...]` returns a flat 1D array of coordinates, not rows.
    4. C and D compute a single number for the whole array, so the mask is a single bool, not one per row.
    5. The answer is **A**.
:::

## Exercises

:::exercise [easy] Count and average above a threshold
Write `above(x, c)` returning a tuple `(count, mean)`: how many elements of the 1D array `x`
are strictly greater than `c`, and their mean (use `np.nan` for the mean if there are none).

```python starter
import numpy as np

def above(x, c):
    pass
```

```python tests
import numpy as np
n, m = above(np.array([1.0, 5.0, 7.0, 2.0]), 3)
assert n == 2 and abs(m - 6.0) < 1e-12, f"got {(n, m)}"
n, m = above(np.array([1.0, 2.0]), 10)
assert n == 0 and np.isnan(m), "no elements above: count 0 and mean NaN"
n, m = above(np.arange(100.0), 89.5)
assert n == 10 and abs(m - 94.5) < 1e-12
```

:::solution
```python
import numpy as np

def above(x, c):
    x = np.asarray(x, dtype=float)
    sel = x[x > c]
    if sel.size == 0:
        return 0, np.nan
    return int(sel.size), sel.mean()
```
The mask `x > c` selects the elements; the size of the selection is the count. The mean of an
empty array is NaN anyway but comes with a warning, so we handle that case explicitly.
:::
:::

:::exercise [easy] Edges of a grid
Write `set_boundary(T, top, bottom, left, right)` that sets the four edges of the 2D array `T`
**in place** to the given values (corners take the value of `left` or `right`, set last) and
returns nothing. Then `interior_mean(T)` returns the mean of everything except the edges.

```python starter
import numpy as np

def set_boundary(T, top, bottom, left, right):
    pass

def interior_mean(T):
    pass
```

```python tests
import numpy as np
T = np.zeros((4, 5))
r = set_boundary(T, 1.0, 2.0, 3.0, 4.0)
assert r is None, "modify T in place and return nothing"
assert np.allclose(T[0, 1:-1], 1) and np.allclose(T[-1, 1:-1], 2)
assert np.allclose(T[:, 0], 3) and np.allclose(T[:, -1], 4), "left/right set last, including corners"
assert interior_mean(T) == 0.0
T[1:-1, 1:-1] = 7.0
assert interior_mean(T) == 7.0
```

:::solution
```python
import numpy as np

def set_boundary(T, top, bottom, left, right):
    T[0, :] = top
    T[-1, :] = bottom
    T[:, 0] = left
    T[:, -1] = right

def interior_mean(T):
    return T[1:-1, 1:-1].mean()
```
Each slice is a view, so assigning to it writes into `T`, the caller's array. Setting left and
right last makes them win at the corners. `T[1:-1, 1:-1]` drops the first and last row and
column, leaving the interior.
:::
:::

:::exercise [medium] Top k events
Write `top_k(E, k)` returning the indices of the `k` largest values of the 1D array `E`,
ordered from largest to smallest. Then `sort_rows(table, col)` returns the rows of the 2D
array `table` sorted by column `col`, increasing.

```python starter
import numpy as np

def top_k(E, k):
    pass

def sort_rows(table, col):
    pass
```

```python tests
import numpy as np
E = np.array([5.0, 1.0, 9.0, 3.0, 7.0])
assert list(top_k(E, 3)) == [2, 4, 0], f"got {top_k(E, 3)}"
assert list(top_k(E, 1)) == [2]
t = np.array([[3.0, 30], [1.0, 10], [2.0, 20]])
assert np.allclose(sort_rows(t, 0), [[1, 10], [2, 20], [3, 30]])
assert np.allclose(sort_rows(t, 1)[:, 0], [1, 2, 3]), "rows must stay together"
assert np.allclose(t, [[3.0, 30], [1.0, 10], [2.0, 20]]), "do not change the input"
```

:::hint
`np.argsort(E)` sorts increasing; reverse it with `[::-1]` and take the first `k`. For the
table, find the order from one column and use it to index the rows.
:::

:::solution
```python
import numpy as np

def top_k(E, k):
    return np.argsort(E)[::-1][:k]

def sort_rows(table, col):
    table = np.asarray(table)
    return table[np.argsort(table[:, col])]
```
`argsort` returns positions, not values, which is what lets us carry other information along.
Indexing the rows with an integer array makes a copy, so the input is untouched. For very large
arrays where only a few top values are needed, `np.argpartition(E, -k)[-k:]` finds them in
linear time, and only those `k` need sorting.
:::
:::

:::exercise [medium] Particles in a periodic box
In a simulation with **periodic boundary conditions**, a particle that leaves a box of side
`L` through one face re-enters through the opposite face. Write `wrap(pos, L)` returning new
positions all in $[0, L)$, and `crossed(old, new, L)` returning a boolean mask, one value per
particle, that is `True` for particles with at least one coordinate outside $[0, L)$ in the
unwrapped `new`. `pos` has shape `(N, d)`.

```python starter
import numpy as np

def wrap(pos, L):
    pass

def crossed(old, new, L):
    pass
```

```python tests
import numpy as np
p = np.array([[0.5, 1.2], [-0.25, 0.5], [2.1, -1.5]])
w = wrap(p, 1.0)
assert np.allclose(w, [[0.5, 0.2], [0.75, 0.5], [0.1, 0.5]]), f"got {w}"
assert np.all((w >= 0) & (w < 1))
old = np.array([[0.5, 0.5], [0.9, 0.5], [0.5, 0.5]])
new = np.array([[0.6, 0.5], [1.1, 0.5], [0.5, -0.01]])
assert list(crossed(old, new, 1.0)) == [False, True, True]
assert crossed(old, new, 1.0).shape == (3,)
```

:::hint
`np.mod(x, L)` (or `x % L`) maps any real number into $[0, L)$, negative ones included. For
`crossed`, build an `(N, d)` mask of "outside" and ask whether any value in each row is true.
:::

:::solution
```python
import numpy as np

def wrap(pos, L):
    return np.mod(np.asarray(pos, dtype=float), L)

def crossed(old, new, L):
    new = np.asarray(new, dtype=float)
    outside = (new < 0) | (new >= L)        # (N, d)
    return outside.any(axis=1)              # (N,)
```
NumPy's `mod` follows the sign of the divisor, so `np.mod(-0.25, 1) = 0.75`, exactly the
periodic image. `outside` has one value per coordinate; `.any(axis=1)` collapses the coordinate
axis to give one answer per particle. (`old` is not needed for this test, but a real code would
use it, for example to count crossings in each direction.)
:::
:::

:::exercise [hard] Energy deposited per detector cell
A calorimeter has `n_cells` cells. Event `k` deposits energy `E[k]` in cell `cell[k]`. Write
`deposits(cell, E, n_cells, e_min)` returning an array of length `n_cells` with the total energy
in each cell, counting only events with `E >= e_min`, and with **no Python loop**. Cells that
receive nothing get 0. Then write `hottest(cell, E, n_cells, e_min)` returning the index of the
cell with the largest total.

```python starter
import numpy as np

def deposits(cell, E, n_cells, e_min):
    pass

def hottest(cell, E, n_cells, e_min):
    pass
```

```python tests
import numpy as np
cell = np.array([0, 2, 2, 4, 2, 0])
E = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
assert np.allclose(deposits(cell, E, 5, 0.0), [7, 0, 10, 0, 4]), "repeated cells must accumulate"
assert np.allclose(deposits(cell, E, 5, 3.0), [6, 0, 8, 0, 4]), "events below e_min ignored"
assert np.allclose(deposits(cell, E, 7, 100.0), np.zeros(7)), "nothing passes"
assert hottest(cell, E, 5, 0.0) == 2 and hottest(cell, E, 5, 5.5) == 0
rng = np.random.default_rng(2)
c = rng.integers(0, 50, 10_000); e = rng.exponential(10, 10_000)
slow = np.zeros(50)
for ci, ei in zip(c, e):
    if ei >= 5:
        slow[ci] += ei
assert np.allclose(deposits(c, e, 50, 5.0), slow)
```

:::hint
First keep only the events that pass the cut (a mask applied to both arrays). Then accumulate
with `np.bincount(..., weights=..., minlength=n_cells)` or `np.add.at`. Remember that
`total[cell] += E` loses repeated cells.
:::

:::solution
```python
import numpy as np

def deposits(cell, E, n_cells, e_min):
    cell = np.asarray(cell)
    E = np.asarray(E, dtype=float)
    keep = E >= e_min
    return np.bincount(cell[keep], weights=E[keep], minlength=n_cells).astype(float)

def hottest(cell, E, n_cells, e_min):
    return int(deposits(cell, E, n_cells, e_min).argmax())
```
Applying the same mask to `cell` and `E` keeps the events paired. `bincount` adds each weight
into the bin named by its label, repeats included; `minlength` makes sure the result has a slot
for every cell even if the last cells are empty. `np.add.at(total, cell[keep], E[keep])` on a
zero array gives the same answer and also works for multi-dimensional targets.
:::
:::

:::exercise [hard] Nearest-grid-point interpolation and its inverse
On a 1D grid of `n` cells covering $[0, 1)$, a particle at position $x$ belongs to cell
$\lfloor n x \rfloor$. Write `density(x, q, n)` that returns the charge in each cell divided by
the cell width $1/n$ (the **charge density** in a particle-in-cell code), for particle positions
`x` in $[0, 1)$ and charges `q`. Then `gather(field, x)` returns, for each particle, the value
of the grid array `field` (length `n`) in that particle's cell, using fancy indexing.

```python starter
import numpy as np

def density(x, q, n):
    pass

def gather(field, x):
    pass
```

```python tests
import numpy as np
x = np.array([0.05, 0.12, 0.95, 0.11])
q = np.array([1.0, 2.0, 3.0, -1.0])
rho = density(x, q, 10)
assert rho.shape == (10,)
assert np.allclose(rho, [10, 10, 0, 0, 0, 0, 0, 0, 0, 30]), f"got {rho}"
assert abs(rho.sum() / 10 - q.sum()) < 1e-12, "total charge is conserved"
field = np.arange(10.0) * 100
assert np.allclose(gather(field, x), [0, 100, 900, 100])
rng = np.random.default_rng(4)
xs = rng.uniform(0, 1, 5000); qs = rng.normal(size=5000)
assert abs(density(xs, qs, 64).sum() / 64 - qs.sum()) < 1e-9
```

:::hint
Cell indices: `np.floor(x * n).astype(int)`, or `(x * n).astype(int)` for non-negative `x`.
Then `np.bincount(idx, weights=q, minlength=n)` gives charge per cell; multiply by `n` to divide
by the width. For `gather`, `len(field)` gives `n`, and `field[idx]` does the rest.
:::

:::solution
```python
import numpy as np

def density(x, q, n):
    idx = np.floor(np.asarray(x) * n).astype(int)
    return np.bincount(idx, weights=np.asarray(q, dtype=float), minlength=n) * n

def gather(field, x):
    field = np.asarray(field)
    idx = np.floor(np.asarray(x) * len(field)).astype(int)
    return field[idx]
```
`density` **scatters** particle charges onto the grid (a repeated-index accumulation);
`gather` reads grid values back to the particles (fancy indexing, repeats allowed). This
scatter-gather pair is the core of particle-in-cell plasma codes: deposit charge, solve for the
field on the grid, gather the field back to push the particles. Conservation of total charge,
$\sum_\text{cells} \rho \,\Delta x = \sum_i q_i$, is the natural test.
:::
:::

:::summary
- Index each axis separately: `m[i, j]`, `m[1:3, ::2]`, `m[:, 0]`, `a[..., k]`. An integer index removes an axis; a slice keeps it. Slices are views, so assigning to one writes into the original.
- A comparison gives a **boolean mask**; `a[mask]` selects, `a[mask] = v` modifies in place, `mask.sum()` counts and `mask.mean()` gives a fraction.
- Combine masks with `&`, `|`, `~` and **parenthesise each comparison**; use `.any()`/`.all()` for whole-array questions and `np.isnan` (never `==`) for NaNs.
- **Fancy indexing** with integer arrays picks, reorders and repeats elements; `argsort` lets you sort one array, or table rows, by another. Mask and fancy indexing return **copies**.
- Accumulating into repeated indices needs `np.add.at` or `np.bincount`; `a[idx] += w` silently loses repeats.
:::
