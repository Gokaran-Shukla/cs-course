---
title: "Why research code fails"
minutes: 80
objectives:
  - "Distinguish repeatability, reproducibility and replicability, and say which one a given failure breaks"
  - "Find the hidden inputs of a computation: file order, random state, reduction order, library versions and the environment"
  - "Recognise silent numerical failures (overflow, cancellation, order-dependent sums) and choose a robust alternative"
  - "Write a provenance record that lets you and others tell exactly what produced a result"
---

In 2019 a group of chemists noticed that a widely used set of Python scripts for predicting
NMR chemical shifts gave different answers on different computers. The scripts came from a
2014 protocol paper and had been used in many studies. The cause was one line: the scripts read
their input files with `glob`, which returns file names in whatever order the operating system
happens to store them, and then paired the files up *by position*. On the authors' machines the
order was alphabetical and the pairing was right; on other systems it was not, and the
predicted shifts were quietly wrong. Nothing crashed. Every number looked plausible. This
lesson is about that kind of failure: why code written to answer a scientific question so often
gives an answer that nobody, including its author a year later, can trust or recreate, and the
small set of habits that prevent most of it.

## Three words for "it worked again"

Before you can fix irreproducible research you need words for what exactly failed. The
terminology differs between fields; this course uses the definitions of a widely cited 2019
consensus report on reproducibility and replicability in science, which most computational fields
have since adopted:

| Term | Who reruns it | With what | Question it answers |
|---|---|---|---|
| **Repeatability** | the same person, same set-up | same code, same data, same machine | Do I get the same number twice? |
| **Reproducibility** | anyone | the authors' code and data | Does the published computation give the published result? |
| **Replicability** | an independent team | new data, or an independent method or code | Is the scientific *claim* true? |

Reproducibility is the floor: if the authors' own code on the authors' own data cannot give
the published figure, nobody can even begin to ask whether the science replicates. It is also
the level that software engineering controls. Replicability depends on nature; reproducibility
depends on you.

There is a fourth, quieter property: being **correct**. A computation can be perfectly
reproducible and wrong. In 2006 a structural biologist retracted five papers, including three
in a leading general-science journal, because a home-grown data-processing program swapped two
columns of data, so the published protein structures were mirror images of the real ones. The
program gave the same wrong answer every time. In 2013 three economists reran the spreadsheet
behind an influential paper on public debt and growth and found that an averaging formula
skipped five of the countries in its range. Reproducing the computation was what exposed both
errors.

Research code fails in four broad ways:

1. **Wrong**: the code does not compute what the paper says (bugs, wrong units, wrong formula).
2. **Irreproducible**: the code gives different results in different runs or places, because
   the result depends on something nobody recorded.
3. **Unrunnable**: the code no longer runs at all, because its dependencies moved on, it
   assumes the author's folders, or a step was done by hand.
4. **Unknowable**: the result exists, but nobody can say which version of the code, which
   parameters and which input files produced it.

Studies that try to rerun published code find all four, in large numbers. One large study
re-executed thousands of R scripts deposited alongside published datasets and found that
roughly three in four failed on the first attempt, and more than half still failed after
automatic fixes for the commonest problems (missing packages and hard-coded paths). This module
gives you the tools for each failure: this lesson finds the causes; lesson 2 fixes environments,
lesson 3 tests for wrongness, lesson 4 makes code installable, lesson 5 automates and records the
whole pipeline, and lesson 6 makes it understandable and citable.

## Hidden inputs

A function's **explicit inputs** are its arguments. Its **hidden inputs** are everything else
that can change its output: the order in which the operating system lists files, the state of a
global random number generator, the number of threads a library uses, the version of that
library, the current directory, the locale, the clock. A computation is reproducible only when
every input that matters is either fixed or recorded. Most reproducibility bugs are a hidden
input that nobody noticed.

The NMR bug is the classic hidden input: **directory order**. Functions such as `os.listdir` and
`glob.glob` promise no order at all. Many file systems return names in the order they were
created, or in the order of an internal hash table, which differs between machines.

The most surprising hidden input is **the order of a floating-point sum**. Floating-point
addition is not associative, $(a + b) + c \ne a + (b + c)$ in general, because every addition
rounds. So the same numbers added in a different order give a slightly different total. Parallel
code changes the order whenever the number of threads changes, because each thread sums its own
chunk and the partial sums are then combined:

```python run
import math
import random

rng = random.Random(0)
xs = [rng.uniform(-1, 1) * 10 ** rng.randint(-8, 8) for _ in range(10_000)]

def naive_sum(values):
    """Add left to right, rounding after every addition, as a plain C or Fortran loop does.
    (Python 3.12 and later make the built-in sum() compensate for rounding, so we write the loop.)"""
    total = 0.0
    for v in values:
        total += v
    return total

forward = naive_sum(xs)
backward = naive_sum(reversed(xs))
by_size = naive_sum(sorted(xs, key=abs))

def chunked(values, threads):
    """Sum the way a parallel reduction does: one partial sum per thread."""
    size = math.ceil(len(values) / threads)
    return naive_sum(naive_sum(values[i:i + size]) for i in range(0, len(values), size))

print(f"left to right : {forward!r}")
print(f"right to left : {backward!r}")
print(f"smallest first: {by_size!r}")
for t in (2, 4, 8):
    print(f"{t} 'threads'     : {chunked(xs, t)!r}")
print(f"correctly rounded (math.fsum): {math.fsum(xs)!r}")
```

The differences are in the last few digits, which sounds harmless. It is not, for two reasons.
First, a chaotic or iterative computation (a molecular dynamics run, a self-consistent field
loop, a Markov chain) amplifies a difference in the last digit until two runs disagree in the
first digit after a few thousand steps. Both runs are equally valid samples, but they are
different, and a test that compares them bit for bit fails. Second, it means "the same code on a
different number of cores" is a different computation. The cure is not to forbid parallelism but
to know which outputs should agree exactly, which should agree within a tolerance, and which
should only agree statistically. Lesson 3 is about writing those tests.

`math.fsum` computes the correctly rounded sum whatever the order, at a modest cost. Where an
exact reduction is too slow, the next best thing is a *fixed* reduction order: the same chunking
regardless of thread count. Some numerical libraries offer such a mode for exactly this reason.

Here are the hidden inputs you will meet most often:

| Hidden input | How it leaks in | Fix |
|---|---|---|
| File order | `os.listdir`, `glob`, `Path.iterdir` | `sorted(...)`, and pair files by name, never by position |
| Random state | `random.random()`, `np.random.rand()` with a global seed set somewhere else, or no seed | pass an explicit generator `np.random.default_rng(seed)` and record the seed |
| Set and hash order | iterating over a `set` of strings; Python randomises string hashes per process | sort before iterating; never let set order reach the output |
| Reduction order | thread count of BLAS, OpenMP, MPI reductions | fix the thread count and record it; test with tolerances |
| Library versions | `pip install --upgrade`, a different cluster module | pin and record versions (lesson 2) |
| Working directory and paths | `open("data.csv")`, `/home/ada/run3/...` | paths relative to a project root, passed in as arguments |
| Time and locale | `datetime.now()` in a file name; `,` versus `.` as decimal separator | pass times in; fix the locale; use ISO formats |
| Manual steps | "then I deleted the outliers in a spreadsheet" | put every step in code (lesson 5) |

:::example The pairing bug, reproduced and fixed
**Problem.** A conformer search produces, for each conformer, one file with its energy and one
with its predicted chemical shift. The script Boltzmann-weights the shifts by the energies. Show
that pairing by position makes the answer depend on directory order, and fix it.

**Plan.** Simulate the directory listing in different orders, run the position-based pairing on
each, and compare. Then pair by the conformer's name instead.

**Solution.**

1. Represent each file by its name and value. The Boltzmann weight of a conformer with energy
   $E$ is $e^{-E/RT}$.
2. The buggy script filters the listing into energy files and shift files, then zips the two
   lists together, so the $k$-th energy meets the $k$-th shift.
3. The fixed script extracts the conformer name from each file name and joins on it, refusing to
   continue if some conformer has only one of the two files.

```python run
import math
import random

energies = {"conf_a_energy.out": 0.00, "conf_b_energy.out": 1.20, "conf_c_energy.out": 4.00}  # kJ/mol
shifts = {"conf_a_nmr.out": 171.2, "conf_b_nmr.out": 168.4, "conf_c_nmr.out": 175.9}           # ppm
R = 8.314462618e-3   # kJ/(mol K)

def boltzmann_average(pairs, T=298.15):
    w = [math.exp(-e / (R * T)) for e, _ in pairs]
    return sum(wi * s for wi, (_, s) in zip(w, pairs)) / sum(w)

def buggy(listing):
    e = [energies[f] for f in listing if f.endswith("_energy.out")]
    s = [shifts[f] for f in listing if f.endswith("_nmr.out")]
    return boltzmann_average(list(zip(e, s)))            # pairs by POSITION

def conformer(name):
    return name.rsplit("_", 1)[0]                        # "conf_a_energy.out" -> "conf_a"

def fixed(listing):
    e = {conformer(f): energies[f] for f in listing if f.endswith("_energy.out")}
    s = {conformer(f): shifts[f] for f in listing if f.endswith("_nmr.out")}
    if e.keys() != s.keys():
        raise ValueError(f"unmatched conformers: {sorted(e.keys() ^ s.keys())}")
    return boltzmann_average([(e[c], s[c]) for c in sorted(e)])   # pairs by NAME

files = list(energies) + list(shifts)
for seed in range(4):
    listing = files[:]
    random.Random(seed).shuffle(listing)                 # a different "machine"
    print(f"order {seed}: buggy = {buggy(listing):.3f} ppm   fixed = {fixed(listing):.3f} ppm")
```

**Check.** The fixed result is the same for every listing order; the buggy one changes with the
order and is right only by luck. Note what the fix does *besides* sorting: it pairs by a key and
checks that the keys match. Sorting alone would have hidden a missing file by silently pairing
the wrong neighbours.
:::

## Silent numerical failures

The worst failures do not crash. A Python program that divides by zero stops with an error; a
NumPy program that overflows a fixed-size integer carries on with a wrong number. Three silent
failures are common enough that you should recognise them on sight.

**Integer overflow.** NumPy integers have a fixed width. An `int32` holds values up to
$2^{31} - 1 \approx 2.1 \times 10^9$; one more wraps round to a large negative number, and NumPy
arrays do this *without a warning*. Index arithmetic in a large simulation (a grid of
$2000^3 = 8 \times 10^9$ cells) or a sum of squares of counts overflows easily:

```python run
import numpy as np

counts = np.arange(100_000, dtype=np.int32)          # e.g. photon counts per pixel
print("sum of squares (int32 products):", (counts * counts).sum())
print("sum of squares (int64 products):", (counts.astype(np.int64) ** 2).sum())
print("exact, with Python integers    :", sum(int(c) * int(c) for c in counts))
print("int32 range:", np.iinfo(np.int32).min, "to", np.iinfo(np.int32).max)
```

The first answer is wrong by an order of magnitude, and nothing said so. The squares above
$46\,340^2 > 2^{31}$ wrapped round before the sum (which NumPy happens to accumulate in 64 bits)
ever saw them.

**Catastrophic cancellation.** Subtracting two nearly equal floating-point numbers leaves only
the digits in which they differ, and those are mostly rounding error. The textbook formula for
the variance, $\overline{x^2} - \bar{x}^2$, subtracts two huge, nearly equal numbers when the data
have a large mean and a small spread, which is exactly what a timestamp, a total energy or a
position in a long simulation looks like:

```python run
import numpy as np

x = 1e9 + np.array([4.0, 7.0, 13.0, 16.0])           # true variance (ddof=0) is 22.5
naive = np.mean(x**2) - np.mean(x) ** 2
two_pass = np.mean((x - np.mean(x)) ** 2)
print("naive formula :", naive)
print("two-pass      :", two_pass)
print("np.var        :", np.var(x))
```

A *negative* variance is at least obviously wrong; a variance that is merely 30% off is not.
You met conditioning in sci-300; the fix here is a better algorithm (subtract the mean first, or
use Welford's one-pass update, which you will write in the exercises).

**Order-dependent reductions** you have already seen. A fourth kind, **silent type
conversion**, deserves a mention: a CSV column with one stray `"n/a"` becomes a column of
strings, and `"10" < "9"` is `True` for strings. Pandas will happily sort it.

The common thread: **numerical code needs checks that a human would do by eye**. Is the
variance non-negative? Does the energy stay roughly constant? Does the result converge as the
grid is refined? Lesson 3 turns these into automated tests.

## Bit rot, software collapse and "works on my machine"

Code that is never changed still stops working, because the world around it changes: the
interpreter is upgraded, a library renames a function, a compiler becomes stricter, a web
service closes, the cluster's module system replaces an MPI build. This is **bit rot**. Konrad
Hinsen calls the same thing **software collapse**: your code sits on top of a stack of
dependencies, and when a layer below moves, everything above it falls unless someone does
maintenance.

A typical research script shows its age in predictable places:

```python
# analyse.py  (a composite of real scripts)
import sys
sys.path.append("/home/ada/old_project/utils")      # only exists on one laptop
from helpers import *                               # which names? from which version?
import numpy as np

data = np.loadtxt("run3_final_FINAL2.dat")          # which file produced the paper's figure?
np.random.seed()                                    # seeded from the clock: never the same twice
noise = np.random.rand(len(data))
cut = 0.37                                          # why 0.37? changed by hand between runs
...
```

Every line is a failure waiting to happen: a path that exists on one machine, a star import that
hides where names come from, a file name that encodes a history nobody remembers, a seed from the
clock, a magic number that was edited between runs. None of it is unusual; the 2017 paper *Good
Enough Practices in Scientific Computing* by Greg Wilson and colleagues was written because these
patterns are everywhere, and its advice fits on a page: keep raw data read-only, put every step in
a script, give each script one job, record the environment, use version control, and write down
what you did.

The underlying problem is that a research script is usually written for one run, by one person,
on one machine, and then becomes the basis for years of work. The economically sensible fix is
not to write production-quality software for every exploratory plot. It is to know which
habits are cheap and pay off immediately (no absolute paths, explicit seeds, sorted listings,
version control, a record of what ran) and which are worth the investment only once code is
shared or a result is going into a paper (tests, packaging, documentation, archiving).

## Provenance: making a result knowable

The fourth failure, *unknowable*, is the easiest to prevent. **Provenance** is the record of
where a result came from: which code (and which version of it), which inputs, which parameters,
which environment, run by whom and when. If every output file carries its provenance, any figure
in a paper can be traced back to the exact computation that made it.

The key idea is to identify things by **content**, not by name. A file name says nothing reliable
about the file; `run3_final_FINAL2.dat` may have been overwritten twice. A **cryptographic hash**
such as SHA-256 maps any sequence of bytes to a 256-bit fingerprint; change a single byte and the
fingerprint changes completely, and nobody can find two different files with the same
fingerprint. So "the input whose SHA-256 is `9f86d0...`" names exactly one file, forever.

Parameters need the same treatment, with one subtlety: two dictionaries with the same entries in
a different order are equal, so their fingerprint should be equal too. Serialise them
**canonically** (sorted keys, fixed separators) before hashing:

```python run
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone

import numpy as np

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def canonical(obj) -> bytes:
    """One byte string per value, whatever the key order."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()

def run_analysis(raw: bytes, params: dict, seed: int):
    rng = np.random.default_rng(seed)                   # explicit generator, recorded seed
    values = np.array([float(v) for v in raw.decode().split()])
    noise = rng.normal(0, params["sigma"], size=values.size)
    return float(np.mean(values + noise))

raw = b"1.0 2.0 3.5 4.25"
params = {"sigma": 0.1, "cut": 0.37}
seed = 20261222
result = run_analysis(raw, params, seed)

record = {
    "result": result,
    "inputs": {"data.txt": sha256_bytes(raw)},
    "params": params,
    "params_sha256": sha256_bytes(canonical(params)),
    "seed": seed,
    "code_version": "0.3.1+g4e1a9c2",                   # in real life: from git describe
    "environment": {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": sys.platform,
    },
    "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
}
print(json.dumps(record, indent=2))

same = {"cut": 0.37, "sigma": 0.1}                       # same params, different order
print("same fingerprint for reordered params:",
      sha256_bytes(canonical(same)) == record["params_sha256"])
```

Write a record like this next to every result file (as `result.json` beside `result.npy`, or in
the metadata of an HDF5 file). It costs a dozen lines. Lesson 5 builds whole pipelines on the same
idea, using the hashes to decide what needs recomputing.

:::example Auditing a script for hidden inputs
**Problem.** A student's script estimates a diffusion coefficient. It lists `traj_*.npy` files
with `glob`, draws bootstrap samples with `np.random.choice` after `np.random.seed()`, runs on a
cluster node with whatever BLAS thread count the node defaults to, and writes `D.txt`. Two runs
give $D = 2.31$ and $D = 2.29$. Is that a bug? Make the script reproducible.

**Plan.** List every input that is not an argument, decide for each whether to fix it or record
it, then decide what level of agreement to expect.

**Solution.**

1. *File order*: `glob` order varies. Fix: `sorted(glob(...))`. Since each trajectory is used on
   its own here, order affects only the order of a sum, but it also changes which trajectory the
   bootstrap's index 0 refers to, so it changes the resampling.
2. *Random state*: `np.random.seed()` with no argument seeds from the operating system, so every
   run differs. Fix: `rng = np.random.default_rng(seed)` with the seed a command-line argument,
   and write it into the provenance record.
3. *Thread count*: BLAS reductions depend on it. Fix: set `OPENBLAS_NUM_THREADS` (or
   `OMP_NUM_THREADS`) explicitly in the job script and record it.
4. *Versions*: record Python, NumPy and the script's own version (lesson 2 pins them).
5. *Output*: write `D.json` with the value, the bootstrap standard error and the provenance,
   instead of a bare number in `D.txt`.
6. *What to expect*: with all of the above fixed, two runs on the same machine give identical
   bits (repeatability). With a different seed they give a different estimate, and the right
   question is whether $2.31 - 2.29$ is within the bootstrap uncertainty. If the standard error
   is $0.03$, the two runs agree and there was never a bug, only an unrecorded hidden input that
   made it impossible to tell.

**Check.** Run twice with the same seed: identical output files (compare their hashes). Run with
ten seeds: the spread of $D$ should match the reported standard error.
:::

:::warning Common mistakes
1. **Seeding once, globally, and thinking you are done.** `np.random.seed(42)` at the top of a
   script makes it repeatable only until someone imports a module that also draws random numbers,
   or reorders two function calls. Pass a `Generator` object explicitly to every function that
   needs randomness.
2. **Sorting to "fix" a pairing bug.** Sorting hides the symptom while one file is missing, and
   then silently pairs the wrong files. Join on a key and assert that the keys match.
3. **Expecting bit-for-bit equality across machines.** Different thread counts, BLAS builds and
   CPU instruction sets (fused multiply-add) legitimately change the last bits. Decide what
   tolerance the science needs and test with it.
4. **Trusting a plausible number.** Overflow and cancellation produce numbers that look fine.
   Check invariants (a variance is non-negative, a probability is in $[0, 1]$, mass is conserved)
   in the code, not just by eye.
5. **Recording the file name instead of the content.** Names change and files get overwritten.
   Record hashes.
6. **Putting the timestamp into the fingerprint.** Provenance should include when a run
   happened, but a hash meant to identify *what* was computed must not include it, or no two runs
   ever match.
:::

:::quiz Quick check
- q: "A referee downloads your code and data, runs them, and gets your published table exactly. In the terminology of this lesson, what has been shown?"
  options: ["Repeatability", "Reproducibility", "Replicability", "Correctness"]
  answer: B
  solution: |
    1. Someone other than you reran *your* code on *your* data and got your result: that is **reproducibility**, **B**.
    2. A would be you rerunning it yourself on the same set-up. C needs new data or an independent method.
    3. D is not shown at all: a reproducible computation can still be wrong, as the mirror-image protein structures were.
- q: "Which of these are hidden inputs that can change a script's output between runs? Select all that apply."
  type: multi
  options: ["The order in which `glob.glob` returns file names", "The number of threads the BLAS library uses", "A seed passed as a command-line argument and written to the output", "The iteration order of a `set` of strings"]
  answer: [A, B, D]
  solution: |
    1. A: `glob` promises no order, so the listing can differ between machines.
    2. B: the thread count changes the order of floating-point reductions, and so the last bits.
    3. C is an *explicit*, recorded input: exactly what you want.
    4. D: Python randomises string hashes per process, so a set's iteration order can change from run to run.
    5. So **A, B and D**.
- q: "What does `np.array([50000], dtype=np.int32) ** 2` give?"
  options: ["`array([2500000000])`", "`array([-1794967296])`", "An `OverflowError`", "`array([inf])`"]
  answer: B
  solution: |
    1. $50000^2 = 2\,500\,000\,000$, which is larger than the `int32` maximum $2^{31} - 1 = 2\,147\,483\,647$.
    2. NumPy array arithmetic wraps round modulo $2^{32}$ without raising: $2\,500\,000\,000 - 4\,294\,967\,296 = -1\,794\,967\,296$, so **B**.
    3. A would need a 64-bit integer. C is what you might hope for, but arrays do not raise. D is a floating-point concept; integers have no `inf`.
- q: "Why should a provenance record store the SHA-256 of each input file rather than only its name?"
  options: ["Hashes are shorter than file names", "A name does not identify the content: the file may have been edited or replaced, while the hash changes with any change to the bytes", "Hashes make the computation faster", "File names cannot be stored in JSON"]
  answer: B
  solution: |
    1. The point of provenance is to identify *exactly* which data produced a result.
    2. A file name can stay the same while its content changes; a cryptographic hash changes completely if one byte changes: **B**.
    3. A is often false (a SHA-256 is 64 hex characters) and irrelevant. C is wrong: hashing costs a little time. D is false.
:::

## Exercises

:::exercise [easy] Pair by name
Write `pair_by_name(energy_files, nmr_files)`. Both arguments are dictionaries from a file name
such as `"conf_b_energy.out"` or `"conf_b_nmr.out"` to a number. Return a dictionary from the
conformer name (the file name without its last `_...` part, here `"conf_b"`) to the tuple
`(energy, shift)`. Raise `ValueError` if some conformer appears in one dictionary but not the
other.

```python starter
def pair_by_name(energy_files, nmr_files):
    # your code here
    pass
```

```python tests
e = {"conf_b_energy.out": 1.2, "conf_a_energy.out": 0.0}
s = {"conf_a_nmr.out": 171.2, "conf_b_nmr.out": 168.4}
assert pair_by_name(e, s) == {"conf_a": (0.0, 171.2), "conf_b": (1.2, 168.4)}, "pair on the conformer name"
e2 = {"my_mol_x_energy.out": 2.0}
s2 = {"my_mol_x_nmr.out": 150.0}
assert pair_by_name(e2, s2) == {"my_mol_x": (2.0, 150.0)}, "only the LAST underscore part is dropped"
try:
    pair_by_name(e, {"conf_a_nmr.out": 171.2})
    assert False, "a missing nmr file must raise ValueError"
except ValueError:
    pass
```

:::solution
```python
def pair_by_name(energy_files, nmr_files):
    def key(name):
        return name.rsplit("_", 1)[0]
    energies = {key(f): v for f, v in energy_files.items()}
    shifts = {key(f): v for f, v in nmr_files.items()}
    if energies.keys() != shifts.keys():
        missing = sorted(energies.keys() ^ shifts.keys())
        raise ValueError(f"conformers without a partner file: {missing}")
    return {c: (energies[c], shifts[c]) for c in sorted(energies)}
```
`rsplit("_", 1)` splits once, from the right, so names that themselves contain underscores keep
them. The symmetric difference `^` of the two key sets is exactly the conformers that have only one
file; raising on it turns a silent mispairing into a loud error, which is the whole point.
:::
:::

:::exercise [easy] An order-independent mean
Write `stable_mean(xs)` that returns the mean of a non-empty list of floats and gives *exactly*
the same result whatever the order of `xs`.

```python starter
def stable_mean(xs):
    # your code here
    pass
```

```python tests
import random
data = [1e16, 1.0, -1e16]
assert stable_mean(data) == 1.0 / 3.0, f"expected 1/3, got {stable_mean(data)}"
rng = random.Random(3)
xs = [rng.uniform(-1, 1) * 10 ** rng.randint(-10, 10) for _ in range(2000)]
ref = stable_mean(xs)
for seed in range(5):
    ys = xs[:]
    random.Random(seed).shuffle(ys)
    assert stable_mean(ys) == ref, "the result must not depend on the order"
```

:::hint
A plain `+=` loop rounds after every addition, so its result depends on the order (the built-in
`sum` only compensates for this on Python 3.12 and later). The standard library has a function
that returns the correctly rounded sum on every version.
:::

:::solution
```python
import math

def stable_mean(xs):
    return math.fsum(xs) / len(xs)
```
`math.fsum` keeps track of the rounding error of every partial sum and returns the exactly
rounded value of the true sum. A correctly rounded result is unique, so it cannot depend on the
order of the terms. On `[1e16, 1.0, -1e16]`, a plain `+=` loop loses the `1.0` (it is below the
spacing of floats near $10^{16}$) and returns a mean of `0.0`. The built-in `sum` gets this case
right on Python 3.12 and later, but you should not rely on that in numerical code.
:::
:::

:::exercise [medium] Welford's variance
Write `welford(xs)` that returns `(mean, variance)` with the sample variance (divide by
$n - 1$) computed in **one pass** with Welford's update: for each new value $x_k$,
$\delta = x_k - m_{k-1}$, $m_k = m_{k-1} + \delta / k$, $M_k = M_{k-1} + \delta\,(x_k - m_k)$,
and finally variance $= M_n / (n - 1)$. Raise `ValueError` if there are fewer than two values.

```python starter
def welford(xs):
    # your code here
    pass
```

```python tests
import numpy as np
m, v = welford([4.0, 7.0, 13.0, 16.0])
assert abs(m - 10.0) < 1e-12 and abs(v - 30.0) < 1e-12, f"got {(m, v)}"
m, v = welford([1e9 + d for d in [4.0, 7.0, 13.0, 16.0]])
assert abs(m - (1e9 + 10.0)) < 1e-6, "mean with a large offset"
assert abs(v - 30.0) < 1e-6, f"variance with a large offset should still be 30, got {v}"
rng = np.random.default_rng(1)
x = rng.normal(5, 2, 1000)
m, v = welford(list(x))
assert np.isclose(m, x.mean()) and np.isclose(v, x.var(ddof=1)), "agree with NumPy on ordinary data"
try:
    welford([1.0])
    assert False, "one value must raise ValueError"
except ValueError:
    pass
```

:::hint
Keep three running quantities: the count `k`, the mean `m` and the sum of squared deviations
`M`. The update uses the *old* mean for `delta` and the *new* mean in the second factor.
:::

:::solution
```python
def welford(xs):
    k, m, M = 0, 0.0, 0.0
    for x in xs:
        k += 1
        delta = x - m
        m += delta / k
        M += delta * (x - m)
    if k < 2:
        raise ValueError("need at least two values for a sample variance")
    return m, M / (k - 1)
```
Welford's method never forms $x^2$, so it never subtracts two huge, nearly equal numbers. Each
update works with deviations from the running mean, which are as small as the spread of the data.
With the offset $10^9$ the naive formula loses about nine of its sixteen significant digits;
Welford loses almost nothing. It also needs only one pass, so it works on a stream of data too
large to keep in memory.
:::
:::

:::exercise [medium] A provenance record
Write `make_record(params, raw, seed)` returning a dictionary with these keys:
`"params"` (the dictionary itself), `"params_sha256"` (the SHA-256 hex digest of the canonical
JSON of `params`: `json.dumps(params, sort_keys=True, separators=(",", ":"))` encoded as UTF-8),
`"input_sha256"` (the hex digest of the bytes `raw`), `"seed"`, `"python"`
(`platform.python_version()`) and `"numpy"` (`numpy.__version__`).

```python starter
import hashlib
import json
import platform
import numpy as np

def make_record(params, raw, seed):
    # your code here
    pass
```

```python tests
import hashlib, platform
import numpy as np
r1 = make_record({"dt": 0.01, "n": 100}, b"abc", 7)
r2 = make_record({"n": 100, "dt": 0.01}, b"abc", 7)
assert r1["params_sha256"] == r2["params_sha256"], "key order must not change the fingerprint"
assert r1["params_sha256"] == hashlib.sha256(b'{"dt":0.01,"n":100}').hexdigest(), "canonical JSON, then SHA-256"
assert r1["input_sha256"] == hashlib.sha256(b"abc").hexdigest()
assert r1["seed"] == 7 and r1["python"] == platform.python_version() and r1["numpy"] == np.__version__
r3 = make_record({"dt": 0.02, "n": 100}, b"abc", 7)
assert r3["params_sha256"] != r1["params_sha256"], "different parameters, different fingerprint"
assert set(r1) == {"params", "params_sha256", "input_sha256", "seed", "python", "numpy"}
```

:::solution
```python
import hashlib
import json
import platform
import numpy as np

def make_record(params, raw, seed):
    canon = json.dumps(params, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "params": params,
        "params_sha256": hashlib.sha256(canon).hexdigest(),
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "seed": seed,
        "python": platform.python_version(),
        "numpy": np.__version__,
    }
```
Sorting keys and fixing the separators makes the JSON text a function of the *content* of the
dictionary alone, so equal parameter sets hash equally. Without `sort_keys`, two scripts that
build the same parameters in a different order would look like different runs.
:::
:::

:::exercise [hard] A hidden-input detector
Write `find_hidden_inputs(func, data)` that runs `func` on copies of the list `data` under
controlled changes and returns the set of hidden inputs that changed the result (compared with
`==`):

* the baseline: `random.seed(0)`, then `func(list(data))`;
* `"order"`: `random.seed(0)`, then `func` on the reversed list, and also `random.seed(0)` then
  `func` on a copy shuffled with `random.Random(1)`. If either result differs from the
  baseline, include `"order"`;
* `"global_rng"`: `random.seed(1)`, then `func(list(data))`. If it differs from the baseline,
  include `"global_rng"`.

```python starter
import random

def find_hidden_inputs(func, data):
    # your code here
    pass
```

```python tests
import math, random
def first(d): return d[0] * 2
def noisy(d): return sum(d) + random.random()
def both(d): return d[0] + random.random()
def clean(d): return math.fsum(sorted(d))
data = [3, 1, 2, 5]
assert find_hidden_inputs(first, data) == {"order"}, "first() depends on order only"
assert find_hidden_inputs(noisy, data) == {"global_rng"}, "noisy() depends on the global RNG only"
assert find_hidden_inputs(both, data) == {"order", "global_rng"}
assert find_hidden_inputs(clean, data) == set(), "clean() has no hidden inputs"
def mutating(d):
    d.sort()
    return d[0]
assert find_hidden_inputs(mutating, data) == set() and data == [3, 1, 2, 5], "work on copies, never the caller's list"
```

:::hint
Write a small helper `run(seed, values)` that seeds the global generator and calls `func` on a
fresh copy. Then the three experiments are three calls each.
:::

:::solution
```python
import random

def find_hidden_inputs(func, data):
    def run(seed, values):
        random.seed(seed)
        return func(list(values))

    baseline = run(0, data)
    found = set()

    shuffled = list(data)
    random.Random(1).shuffle(shuffled)
    if run(0, list(reversed(data))) != baseline or run(0, shuffled) != baseline:
        found.add("order")

    if run(1, data) != baseline:
        found.add("global_rng")
    return found
```
The detector changes **one** hidden input at a time and holds the others fixed, which is a
controlled experiment on your own code. Reversal alone can miss order dependence (a function of a
palindromic list, say), so a shuffle is added. Passing `list(values)` protects the caller's data
from functions that sort or modify their argument in place, which is itself a classic hidden
coupling between steps of a script. Real tools apply the same idea at a larger scale: run a
pipeline with different thread counts, different file system orders or different locales, and
compare the outputs.
:::
:::

:::exercise [hard] What changed between two runs?
Two runs gave different answers, and each wrote a provenance record (nested dictionaries).
Write `diff_records(a, b, ignore=())` returning the sorted list of dotted keys whose values
differ, such as `"libs.numpy"`. Recurse into values that are dictionaries in *both* records; a key
present in only one record counts as different; and any dotted key in `ignore` is skipped together
with everything below it.

```python starter
def diff_records(a, b, ignore=()):
    # your code here
    pass
```

```python tests
a = {"python": "3.12.1", "params": {"dt": 0.01, "n": 100}, "time": "t1",
     "libs": {"numpy": "1.26.4"}, "env": {"threads": 1}}
b = {"python": "3.12.1", "params": {"dt": 0.02, "n": 100}, "time": "t2",
     "libs": {"numpy": "2.0.0", "scipy": "1.13.0"}, "env": 4}
assert diff_records(a, b) == ["env", "libs.numpy", "libs.scipy", "params.dt", "time"], diff_records(a, b)
assert diff_records(a, b, ignore={"time"}) == ["env", "libs.numpy", "libs.scipy", "params.dt"]
assert diff_records(a, b, ignore={"time", "libs"}) == ["env", "params.dt"]
assert diff_records(a, b, ignore={"libs.scipy", "time", "env"}) == ["libs.numpy", "params.dt"]
assert diff_records(a, a) == [], "a record does not differ from itself"
```

:::hint
Write a recursive helper that takes a prefix. At each level, loop over the union of the two
key sets. Build the dotted name first, check it against `ignore`, then decide: both values are
dictionaries, so recurse; otherwise compare.
:::

:::solution
```python
def diff_records(a, b, ignore=()):
    ignore = set(ignore)
    out = []

    def walk(x, y, prefix):
        for key in set(x) | set(y):
            name = f"{prefix}.{key}" if prefix else str(key)
            if name in ignore:
                continue
            if key not in x or key not in y:
                out.append(name)
            elif isinstance(x[key], dict) and isinstance(y[key], dict):
                walk(x[key], y[key], name)
            elif x[key] != y[key]:
                out.append(name)

    walk(a, b, "")
    return sorted(out)
```
Because ignored names are checked *before* recursing, ignoring `"libs"` skips the whole subtree.
When one side is a dictionary and the other is not (`env` above), the values simply differ, so the
key is reported at that level. This is the first thing to run when two results disagree: the diff
usually names the culprit (a NumPy upgrade, a changed time step) in seconds.
:::
:::

:::summary
- **Repeatability** is you getting the same result again; **reproducibility** is anyone getting
  your result from your code and data; **replicability** is an independent study confirming the
  claim. Software engineering controls reproducibility, and reproducing a computation is how
  errors get caught.
- Research code fails by being wrong, irreproducible, unrunnable or unknowable.
- Most irreproducibility comes from **hidden inputs**: file order, global random state, hash
  order, floating-point reduction order (thread counts), library versions, paths, time and manual
  steps. Fix them or record them.
- Pair files by a key, never by position; pass explicit random generators with recorded seeds.
- Numerical code fails **silently**: integer overflow wraps in NumPy arrays, the textbook variance
  formula cancels catastrophically, and parallel sums change in the last bits. Check invariants in
  code.
- Code rots as its dependencies move (**software collapse**); cheap habits (no absolute paths,
  scripts for every step, version control) pay off at once.
- A **provenance record** (content hashes of inputs, canonical hash of parameters, seed, code
  version, environment) makes every result traceable.
:::
