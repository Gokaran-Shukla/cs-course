---
title: "Compiled Python: Numba and Cython"
minutes: 90
objectives:
  - "Explain where the time goes in a Python loop, and measure the per-iteration cost of interpreted code"
  - "Recognise loops that NumPy cannot vectorise well: recurrences, sequential updates, early exits, many temporaries"
  - "Write kernels in the restricted style that Numba compiles (`@njit`, `prange`), and account for compile time correctly"
  - "Read and write simple Cython with typed memoryviews, and know what `cython -a` shows"
  - "Choose between NumPy, an existing compiled library, Numba, Cython, and C or Fortran called from Python"
---

The two-dimensional Ising model is the fruit fly of statistical physics: a grid of spins, each
$+1$ or $-1$, that line up below a critical temperature. Its standard simulation, the
**Metropolis algorithm**, visits the spins one by one, proposes to flip each, and accepts or
rejects the flip with a probability that depends on its four neighbours, *as they are at that
moment*. Each update depends on the updates before it, so the loop cannot be turned into one
NumPy expression. Written in plain Python it manages well under a million spin updates per second; a
useful study needs billions. You could rewrite the program in C. Or you could add one line,
`@njit`, above the Python function and let a compiler turn it into machine code, running about a
hundred times faster. This lesson shows when that works, why, and what to do when it does not.

## Why a Python loop is slow

When CPython runs `s += x[i] * y[i]`, it does not multiply two numbers. It executes **bytecode**,
one small instruction at a time, and each instruction works on Python **objects**: it looks up the
type of `x`, calls its `__getitem__`, creates a new float object for `x[i]`, does the same for
`y[i]`, finds the multiplication method for two floats, allocates a result object, then an
addition, then rebinds `s`, and decrements reference counts so the temporary objects can be
freed. You can see the instructions with the `dis` module:

```python run
import dis

def dot(x, y):
    s = 0.0
    for i in range(len(x)):
        s += x[i] * y[i]
    return s

dis.dis(dot)
```

About a dozen bytecode instructions per iteration, each costing several nanoseconds of
interpreter work, against the one fused multiply-add the hardware needs. That gap is the
**interpreter overhead**. Measure it:

```python run
import time
import numpy as np

def best_time(f, repeat=5):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

n = 200_000
x = np.random.default_rng(0).random(n)
y = np.random.default_rng(1).random(n)
xl, yl = x.tolist(), y.tolist()

def dot_loop(x, y):
    s = 0.0
    for i in range(len(x)):
        s += x[i] * y[i]
    return s

for name, f in [("loop over NumPy arrays", lambda: dot_loop(x, y)),
                ("loop over Python lists", lambda: dot_loop(xl, yl)),
                ("NumPy (x * y).sum()", lambda: (x * y).sum())]:
    t = best_time(f)
    print(f"{name:24}: {t / n * 1e9:7.2f} ns per element")
```

The interpreted loop costs tens of nanoseconds per element (and more over NumPy arrays than over
lists, because every `x[i]` has to box a fresh Python float); the NumPy expression costs around
a nanosecond, even though it makes a temporary array. Factors of 30 to 100 are normal. Three facts follow:

* Dynamic typing is the root cause: the interpreter cannot know that `x[i]` is a double until it
  looks, every time. A compiler that *knows* the types can emit the multiply-add directly, keep
  `s` in a register and even vectorise the loop (lesson 3).
* The overhead is per **operation**, not per byte. A loop that does a lot of work per iteration
  (calling `np.linalg.solve` on a $500 \times 500$ matrix) hardly suffers.
* So the classic advice, "move the loop into NumPy", works by paying the interpreter once per
  array operation instead of once per element.

## When NumPy is not enough

Whole-array NumPy code (sci-200) is the first tool, and often the last one you need. But some
computations do not fit it well:

| Pattern | Example | Why NumPy struggles |
|---|---|---|
| **Recurrences** | $y_i = a x_i + (1-a) y_{i-1}$, time stepping | each element depends on the previous one |
| **Sequential updates** | Metropolis sweeps, Gauss-Seidel, cellular automata in place | an update must see earlier updates of the same sweep |
| **Early exits** | first-passage times, root searches per element, ray tracing | arrays force all elements to run the longest path |
| **Many temporaries** | `0.25 * (a + b + c + d)` on big arrays | each operation writes and re-reads a full array (lesson 1) |
| **Irregular structure** | cell lists, trees, graphs, sparse patterns | needs indirect indexing and variable-length loops |
| **Many small arrays** | millions of $3 \times 3$ solves | NumPy's microsecond per-call overhead dominates |

For these you want a loop, but a compiled one. Before writing it yourself, though, check whether
a library already contains the compiled loop. SciPy is full of them: `scipy.signal.lfilter` for
linear recurrences, `scipy.ndimage` for stencils and filters, `scipy.spatial.cKDTree` for
neighbour searches, `scipy.sparse` for irregular linear algebra.

:::example A recurrence: compile it, or find it?
**Problem.** Smooth a long time series with an **exponentially weighted moving average**,
$y_0 = x_0$, $y_i = a x_i + (1 - a) y_{i-1}$, as fast as possible.

**Plan.** The recurrence defeats NumPy's element-wise operations. Time the plain loop, then look
for a library routine that computes the same recurrence, and check the answers agree.

**Solution.**

1. Write the loop in the simplest form, using only scalars and NumPy arrays (we will see in the
   next section why that style matters).
2. Recognise the recurrence as a **linear filter**: in signal-processing notation, $y_i -
   (1-a) y_{i-1} = a x_i$, with numerator coefficients `[a]` and denominator `[1, -(1-a)]`.
   `scipy.signal.lfilter` implements exactly that in C. The initial condition `zi` makes $y_0 = x_0$.

```python run
import time
import numpy as np
from scipy.signal import lfilter

def ema_loop(x, a):
    y = np.empty_like(x)
    acc = x[0]
    for i in range(len(x)):
        acc = a * x[i] + (1.0 - a) * acc
        y[i] = acc
    return y

def ema_scipy(x, a):
    y, _ = lfilter([a], [1.0, -(1.0 - a)], x, zi=[(1.0 - a) * x[0]])
    return y

x = np.random.default_rng(0).standard_normal(300_000).cumsum()   # a random walk
a = 0.01
t0 = time.perf_counter(); y1 = ema_loop(x, a); t1 = time.perf_counter() - t0
t0 = time.perf_counter(); y2 = ema_scipy(x, a); t2 = time.perf_counter() - t0
print(f"Python loop: {t1 * 1e3:8.1f} ms")
print(f"lfilter    : {t2 * 1e3:8.1f} ms   ({t1 / t2:.0f}x faster)")
print(f"largest difference: {np.abs(y1 - y2).max():.2e}")
```

3. The library call is tens of times faster and gives the same numbers.

**Check.** The two results agree to rounding. The lesson is the order of attack: understand the
mathematics of your loop first (here, a linear filter); a compiled implementation may already
exist, tested and maintained by others. Only when none does, compile your own, which is what the
rest of this lesson is about.
:::

## Numba: a just-in-time compiler for numerical Python

**Numba** is a **just-in-time** (**JIT**) compiler for a numerical subset of Python. Decorate a
function with `@njit`; the first time you call it, Numba inspects the *types* of the arguments
(say, a 2D array of `int64` and a `float64`), infers the type of every variable in the function,
translates it to the LLVM compiler's intermediate language, and compiles it to machine code. Later
calls with the same argument types jump straight to that machine code. The `n` in `njit` stands
for **nopython mode**: the compiled code never touches the Python interpreter, so every operation
must have a known machine type.

What Numba compiles well:

* loops over `range`, scalars (`int`, `float`, `complex`, `bool`), NumPy arrays and their
  indexing, slices and most array methods;
* the `math` and `cmath` modules and many NumPy functions (`np.sqrt`, `np.exp`, `np.empty`,
  `np.dot`, ...);
* tuples, and with some care typed lists and dictionaries;
* calls to other `@njit` functions.

What it does not: arbitrary Python objects, classes (except the experimental `jitclass`), most of
the standard library, pandas, string-heavy code, and functions it cannot see into. Here is the
Ising simulation from the opening, written in that style. So that it runs even where Numba is not
installed (as in your browser), we use a common fallback: if the import fails, `njit` becomes a
decorator that does nothing, and the function runs as ordinary Python.

```python run
import math, time
import numpy as np
try:
    from numba import njit                     # compiled if Numba is installed ...
except ImportError:                            # ... plain Python otherwise
    def njit(*args, **kwargs):
        if args and callable(args[0]):
            return args[0]
        return lambda f: f

@njit(cache=True)
def metropolis(s, beta, rand, sweeps):
    """Sequential Metropolis sweeps of the 2D Ising model with periodic boundaries."""
    L = s.shape[0]
    k = 0
    for _ in range(sweeps):
        for i in range(L):
            for j in range(L):
                nb = s[(i + 1) % L, j] + s[i - 1, j] + s[i, (j + 1) % L] + s[i, j - 1]
                dE = 2.0 * s[i, j] * nb                  # energy change if s[i, j] flips
                if dE <= 0.0 or rand[k] < math.exp(-beta * dE):
                    s[i, j] = -s[i, j]
                k += 1
    return s

def energy(s):
    return -float((s * np.roll(s, 1, 0)).sum() + (s * np.roll(s, 1, 1)).sum())

L, sweeps = 24, 100
rng = np.random.default_rng(42)
for T in [1.5, 2.27, 3.5]:
    s = rng.choice([-1, 1], size=(L, L)).astype(np.int64)
    rand = rng.random(sweeps * L * L)          # draw the random numbers outside the kernel
    t0 = time.perf_counter()
    metropolis(s, 1.0 / T, rand, sweeps)
    dt = time.perf_counter() - t0
    print(f"T = {T:4.2f}: |m| = {abs(s.mean()):.3f}, E/N = {energy(s) / L**2:+.3f}   ({dt:.2f} s)")
```

Below the critical temperature $T_c \approx 2.269$ the spins align ($|m|$ near 1, energy per
spin near $-2$); above it they are disordered. The kernel is written in the style Numba
compiles: only arrays, integers and floats, `range` loops, `math.exp`, and no Python objects
inside. On a typical machine with Numba installed, the compiled kernel is 50 to 200 times faster
than the same code run by CPython. A few points about the code:

* The random numbers are drawn with NumPy *outside* the kernel and passed in. Numba also supports
  `np.random` inside compiled code, but drawing outside keeps the kernel testable with fixed
  numbers.
* `s[i - 1, j]` with `i = 0` reads `s[-1, j]`, the last row: NumPy's negative indexing, which
  Numba supports, gives the periodic boundary for free on that side.
* `cache=True` stores the compiled machine code on disk, so the next run of the program does not
  pay the compile time again.

The essential Numba toolkit, in one place:

```python
from numba import njit, prange
import numpy as np

@njit                                   # compile on first call, per argument types
def f(x): ...

@njit(cache=True, fastmath=True)        # cache machine code on disk; allow reordering (lesson 3)
def g(x): ...

@njit(parallel=True)                    # multithreaded loops
def row_sums(a):
    out = np.empty(a.shape[0])
    for i in prange(a.shape[0]):        # iterations split across threads, like OpenMP
        s = 0.0
        for j in range(a.shape[1]):
            s += a[i, j]
        out[i] = s
    return out

print(row_sums.signatures)              # the type signatures compiled so far
row_sums.parallel_diagnostics(level=1)  # what was parallelised
```

`prange` is Numba's `#pragma omp parallel for` (dist-300 lesson 4), with the same rule: the
iterations must be independent, and a variable updated by all of them, such as `total += ...`,
is recognised as a **reduction**. The thread count comes from `NUMBA_NUM_THREADS` or
`numba.set_num_threads`. On a cluster, match it to the cores you asked for (lesson 7).

:::warning Measuring a JIT correctly
The first call of an `@njit` function includes the **compile time**, often 0.1 to 2 seconds.
Time it separately, then time later calls; report both. A kernel that is called once on a small
input may be *slower* with Numba than without. The break-even number of calls is roughly
$t_{\text{compile}} / (t_{\text{Python}} - t_{\text{compiled}})$, and the first exercise asks you
to compute it. `cache=True` pays the compile time once per machine instead of once per run.
:::

## Cython: Python with C types

**Cython** takes the opposite route: it is an *ahead-of-time* compiler for a superset of Python.
You write a `.pyx` file, add C type declarations where speed matters, and Cython translates it to
C, which a C compiler builds into an extension module you `import` like any other. Untyped code
still works (it calls the Python C API, and is only modestly faster); typed code becomes plain C.

```cython
# jacobi_cy.pyx
# cython: boundscheck=False, wraparound=False, cdivision=True, language_level=3
import numpy as np

def sweep(double[:, ::1] u, double[:, ::1] v):
    """One Jacobi sweep: v = average of the four neighbours of u."""
    cdef Py_ssize_t i, j
    cdef Py_ssize_t n = u.shape[0], m = u.shape[1]
    for i in range(1, n - 1):
        for j in range(1, m - 1):
            v[i, j] = 0.25 * (u[i - 1, j] + u[i + 1, j] + u[i, j - 1] + u[i, j + 1])
```

```python
# setup.py:  python setup.py build_ext --inplace
from setuptools import setup
from Cython.Build import cythonize
setup(ext_modules=cythonize("jacobi_cy.pyx", annotate=True))
```

The ingredients:

* **Typed memoryviews**: `double[:, ::1]` declares a 2D array of doubles whose last dimension is
  contiguous (C order). Indexing it compiles to a pointer calculation. Any NumPy array of the
  right type and layout can be passed.
* **`cdef`** declares C variables; `Py_ssize_t` is the C integer type for indices.
* **Compiler directives** switch off Python's safety checks inside the hot loop:
  `boundscheck=False` (no index checks: an out-of-range index now corrupts memory instead of
  raising `IndexError`), `wraparound=False` (no negative indices), `cdivision=True` (C semantics
  for `/` and `%` on integers). Turn them on only after the code is tested with them off.
* **Annotation**: `cython -a jacobi_cy.pyx` (or `annotate=True`) writes an HTML report that
  colours each line by how much it interacts with the Python interpreter. White lines are pure
  C; yellow lines call into Python. Your goal is a white inner loop.
* **Parallelism**: `from cython.parallel import prange` and `with nogil:` give OpenMP loops
  (compile with `-fopenmp`), because pure-C code can release Python's global interpreter lock.

Cython's strengths are fine control, easy calls into existing C and C++ libraries (declare their
headers with `cdef extern from`), and no run-time compiler dependency: you ship a compiled module.
Its costs are a build step and a second language. Cython's **pure Python mode**, much improved in
Cython 3, lets you write the types as annotations (`i: cython.Py_ssize_t`) in an ordinary `.py`
file that also runs, uncompiled, in plain Python.

## Other routes from Python to machine code

| Route | You write | Good for |
|---|---|---|
| NumPy / SciPy | array expressions, library calls | most code: try this first |
| **Numba** | restricted Python + a decorator | numerical loops, quick wins, CPU and GPU kernels |
| **Cython** | Python with C types (`.pyx`) | extension modules, wrapping C/C++ libraries |
| **f2py** (part of NumPy) | Fortran | reusing Fortran numerical code |
| **pybind11**, nanobind | C++ with a small binding layer | large C++ code bases with Python front ends |
| **ctypes**, cffi | plain C in a shared library | calling an existing C library, no build system |
| JAX, PyTorch (`torch.compile`) | array code traced and compiled | array programs on GPUs, automatic differentiation |
| PyPy, mypyc | ordinary Python | general Python code (PyPy has limited NumPy support) |

The lightest of these needs no extra tools at all. Write the kernel in C, build a shared library,
and call it with `ctypes`, which is part of the standard library. NumPy's `ndpointer` checks
that you pass arrays of the right type and layout:

```c
/* jacobi.c: gcc -O3 -march=native -shared -fPIC jacobi.c -o libjacobi.so */
void sweep(int n, int m, const double *u, double *v) {
    for (int i = 1; i < n - 1; i++)
        for (int j = 1; j < m - 1; j++)
            v[i * m + j] = 0.25 * (u[(i - 1) * m + j] + u[(i + 1) * m + j]
                                 + u[i * m + j - 1] + u[i * m + j + 1]);
}
```

```python
# call_jacobi.py: python3 call_jacobi.py   (after building libjacobi.so)
import ctypes, time
import numpy as np

lib = ctypes.CDLL("./libjacobi.so")
dptr = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
lib.sweep.argtypes = [ctypes.c_int, ctypes.c_int, dptr, dptr]   # check types at every call
lib.sweep.restype = None

def best_time(f, repeat=5):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

N = 1500
u = np.random.default_rng(0).random((N, N))
v_c, v_np = np.zeros_like(u), np.zeros_like(u)

def numpy_sweep():
    v_np[1:-1, 1:-1] = 0.25 * (u[:-2, 1:-1] + u[2:, 1:-1] + u[1:-1, :-2] + u[1:-1, 2:])

t_c = best_time(lambda: lib.sweep(N, N, u, v_c))
t_np = best_time(numpy_sweep)
print(f"C via ctypes: {t_c * 1e3:.2f} ms   NumPy: {t_np * 1e3:.2f} ms   same result: {np.allclose(v_c, v_np)}")
```

```text
C via ctypes: 1.36 ms   NumPy: 12.09 ms   same result: True
```

This is the stencil from lesson 1, where NumPy reached about a tenth of the memory roof because of
its temporary arrays. The fused C loop reads each value once and writes each result once, and is
about nine times faster: close to the roof. A Numba or Cython version of the same loop runs at
about the same speed. All three compiled routes reach the same machine code; they differ in how
you write it, build it and ship it.

:::example Choosing a route
**Problem.** For each situation, pick the most sensible tool.

1. A data-analysis script spends 80% of its time in `for i in range(len(df)): ...` over a pandas
   table, doing arithmetic on three columns.
2. A research group's Monte Carlo code is a 300-line Python function with nested loops over NumPy
   arrays, run for days on a cluster.
3. A 20-year-old, well-tested Fortran library computes special functions your Python code needs.
4. A new package will be installed by thousands of users on laptops without compilers; its hot
   loop is 30 lines.
5. A model needs gradients of a large array computation and should run on GPUs.

**Plan.** Prefer the least effort that removes the bottleneck; respect constraints such as
installation and existing code.

**Solution.**

1. **NumPy first**: operate on the columns as arrays (`df["a"].to_numpy()`) instead of looping
   over rows. A loop over a DataFrame's rows is the slowest construct in scientific Python.
2. **Numba**: the code is already loops over arrays, so `@njit` (and later `prange`) is a few
   lines of change. Use `cache=True` so that each cluster job does not recompile.
3. **f2py**: wrap the existing Fortran rather than rewriting it. Rewriting tested numerical code
   is how bugs are born.
4. **Cython** (or C with a binding), compiled into wheels for each platform when the package is
   released, so users need no compiler. Numba would make users install LLVM and pay compile time.
5. **JAX or PyTorch**: they provide automatic differentiation and GPU execution, which none of
   the others do.

**Check.** In each case the choice follows from what the bottleneck is and who runs the code,
not from which tool is fastest in a benchmark: compiled loops in Numba, Cython, C and Fortran
all run at essentially the same speed.
:::

:::warning Common mistakes
1. **Timing the first call of a JIT-compiled function.** It includes compilation. Warm up, then
   time; report compile time separately.
2. **Falling back to object mode or getting a typing error.** Old Numba versions silently
   compiled unsupported code in a slow "object mode"; `@njit` makes that an error. Read the error:
   it names the variable and the types it could not unify. Usually a variable changes type
   (`x = 0` then `x = 0.5`) or a Python object (list of mixed types, dict, string) sneaks in.
3. **Using global variables.** Numba treats globals as compile-time constants: if you change a
   global array after the first call, the compiled function keeps the old values. Pass
   everything as arguments.
4. **Compiling a function that calls NumPy on small arrays in a loop.** Each `np.something(...)`
   still allocates. Write the inner operations as explicit loops on scalars.
5. **Leaving Cython lines yellow.** A single untyped variable in the inner loop (a missing `cdef`)
   can make the loop as slow as Python. Check `cython -a`.
6. **Switching off bounds checks before testing.** Test with checks on; an out-of-bounds write
   with `boundscheck=False` corrupts memory silently.
7. **Parallelising with `prange` a loop that is not independent.** Numba, like OpenMP, does not
   check for data races.
:::

:::quiz Quick check
- q: "Why is a plain Python loop that adds two floats per iteration tens of times slower than the same loop in C?"
  options: ["Python floats have more precision", "The interpreter executes several bytecode instructions per operation and works on boxed objects whose types it must check every time", "Python cannot use the floating-point unit", "Python loops are not compiled to bytecode"]
  answer: B
  solution: |
    1. CPython runs bytecode; each `x[i]`, `*` and `+=` is an instruction that inspects object types, dispatches to a method and allocates result objects.
    2. That per-operation overhead is tens of nanoseconds, versus a fraction of a nanosecond for one machine instruction.
    3. A is false (both use 64-bit doubles); C is false (the arithmetic itself is done by the FPU); D is false: Python is compiled to bytecode, but bytecode is interpreted.
- q: "A Numba function takes 0.8 s to compile, and then 2 ms per call; the plain Python version takes 50 ms per call. Roughly how many calls before Numba pays off?"
  options: ["About 2", "About 17", "About 400", "Never"]
  answer: B
  solution: |
    1. Each call saves $50 - 2 = 48$ ms.
    2. The compile time is 800 ms, so break-even is at $800 / 48 \approx 16.7$ calls.
    3. From the 17th call on, Numba is ahead. 400 would be $0.8 / 0.002$, ignoring the Python time; "never" would only hold if the compiled call were not faster.
- q: "Which of these loops are better compiled (Numba, Cython, C) than written with NumPy array operations? Select all that apply."
  type: multi
  options: ["A Gauss-Seidel sweep that updates a grid in place", "Adding two large arrays elementwise", "Finding, for each of a million random walks, the first step at which it leaves an interval", "Computing `np.sin` of every element of an array"]
  answer: [A, C]
  solution: |
    1. A: Gauss-Seidel uses values updated earlier in the same sweep: a sequential dependence that whole-array operations cannot express.
    2. C: each walk stops at a different step (an early exit); arrays would compute every walk to the end.
    3. B and D are single ufunc calls: NumPy already runs them in compiled, vectorised loops; compiling them yourself gains little.
- q: "In Cython, what does the `::1` in `double[:, ::1] u` mean?"
  options: ["The array has one row", "The last dimension is contiguous in memory (C order)", "Bounds checking is disabled", "The step of the loop is 1"]
  answer: B
  solution: |
    1. In a typed memoryview declaration, `::1` marks the dimension with unit stride.
    2. Putting it last says the array is C-contiguous, so Cython can compute addresses without a stride multiplication.
    3. It says nothing about the number of rows (A), bounds checks (C, a directive), or loops (D).
:::

## Exercises

All coding exercises below ask for kernels in the "compiled style": loops over NumPy arrays using
only integers, floats and arrays, so that adding `@njit` would compile them. The tests run them as
plain Python, so keep test sizes in mind.

:::exercise [easy] When does a JIT pay off?
Write `break_even(compile_s, t_python, t_compiled)` that returns the smallest number of calls
`k` for which `compile_s + k * t_compiled < k * t_python`, or `None` if the compiled version is
not faster per call.

```python starter
def break_even(compile_s, t_python, t_compiled):
    # your code here
    pass
```

```python tests
assert break_even(0.8, 0.050, 0.002) == 17
assert break_even(1.0, 0.5, 0.0) == 3, "1 + 0 < 1.5 first holds at k = 3"
assert break_even(0.5, 0.01, 0.01) is None
assert break_even(0.5, 0.01, 0.02) is None
assert break_even(0.0, 0.1, 0.05) == 1
```

:::solution
```python
import math

def break_even(compile_s, t_python, t_compiled):
    gain = t_python - t_compiled
    if gain <= 0:
        return None
    k = math.floor(compile_s / gain) + 1     # strictly more than compile_s / gain
    return k
```
Each call saves `gain` seconds, so we need `k * gain > compile_s`, that is `k > compile_s /
gain`; the smallest such integer is `floor(compile_s / gain) + 1`. With `compile_s = 1` and
`gain = 0.5`, two calls only break even (`1.0 = 1.0`, not less), so the answer is 3. For kernels
called millions of times in a long simulation, compile time is irrelevant; for a function called
once per script run on a small input, `cache=True` or not compiling at all is better.
:::
:::

:::exercise [easy] A kernel in compiled style
Write `count_in_range(x, lo, hi)` that returns how many elements of the 1D NumPy array `x`
satisfy `lo <= x[i] < hi`, using an explicit loop and an integer counter (the style Numba
compiles), not NumPy reductions.

```python starter
import numpy as np

def count_in_range(x, lo, hi):
    # your code here
    pass
```

```python tests
import numpy as np
x = np.array([0.5, 1.0, 1.5, 2.0, 2.5])
assert count_in_range(x, 1.0, 2.0) == 2
assert count_in_range(x, 3.0, 4.0) == 0
assert count_in_range(np.array([]), 0.0, 1.0) == 0
r = np.random.default_rng(0).random(10_000)
assert count_in_range(r, 0.25, 0.5) == int(((r >= 0.25) & (r < 0.5)).sum())
```

:::solution
```python
import numpy as np

def count_in_range(x, lo, hi):
    count = 0
    for i in range(x.shape[0]):
        v = x[i]
        if lo <= v and v < hi:
            count += 1
    return count
```
Every variable has one type throughout (`count` an integer, `v` a float), the loop is over
`range`, and only array indexing is used, so Numba can type and compile it. The NumPy version
`((x >= lo) & (x < hi)).sum()` is already fast, by the way: it builds two boolean temporaries,
which the compiled loop avoids; for a single pass over big data the loop wins by about the
number of temporaries saved.
:::
:::

:::exercise [medium] The EMA kernel, with any initial value
Write `ema(x, a, y0)` in compiled style: return the array `y` with `y[0] = a * x[0] + (1 - a) *
y0` and `y[i] = a * x[i] + (1 - a) * y[i-1]`. Then write `ema_lfilter(x, a, y0)` that computes
the same thing with `scipy.signal.lfilter`.

```python starter
import numpy as np
from scipy.signal import lfilter

def ema(x, a, y0):
    # your code here
    pass

def ema_lfilter(x, a, y0):
    # your code here
    pass
```

```python tests
import numpy as np
x = np.array([1.0, 2.0, 3.0])
assert np.allclose(ema(x, 0.5, 0.0), [0.5, 1.25, 2.125])
assert np.allclose(ema(x, 1.0, 9.0), x), "a = 1: no smoothing"
assert np.allclose(ema(x, 0.0, 7.0), [7.0, 7.0, 7.0]), "a = 0: the initial value forever"
r = np.random.default_rng(2).standard_normal(5000)
for a in (0.01, 0.3):
    assert np.allclose(ema(r, a, 0.4), ema_lfilter(r, a, 0.4)), "the two must agree"
```

:::hint
For `lfilter`, the recurrence is $y_i - (1 - a) y_{i-1} = a x_i$, so `b = [a]` and
`a_coef = [1, -(1 - a)]`. The filter state `zi` that plays the role of "$y_{-1} = y_0$" is
`[(1 - a) * y0]`, and `lfilter` then returns a pair `(y, final_state)`.
:::

:::solution
```python
import numpy as np
from scipy.signal import lfilter

def ema(x, a, y0):
    y = np.empty(x.shape[0])
    acc = y0
    for i in range(x.shape[0]):
        acc = a * x[i] + (1.0 - a) * acc
        y[i] = acc
    return y

def ema_lfilter(x, a, y0):
    y, _ = lfilter([a], [1.0, -(1.0 - a)], x, zi=[(1.0 - a) * y0])
    return y
```
The loop carries one scalar, `acc`, from iteration to iteration: a loop-carried dependence
(lesson 3) that makes it impossible to vectorise across `i`, yet trivially fast when compiled,
because `acc` lives in a register. `lfilter`'s state variable `zi` holds exactly the "memory" of
the filter, here $(1-a) y_{-1}$. Checking a hand-written kernel against an independent library
implementation, as the last test does, is the best way to trust it.
:::
:::

:::exercise [medium] Many small problems
You must process `m` independent arrays of length `k`. With NumPy, each array costs a fixed
call overhead `o` seconds plus `c_np` per element; one compiled loop over all of them costs `c_c`
per element plus a single overhead `o` for its one call. Write `times(m, k, o, c_np, c_c)`
returning `(t_numpy, t_compiled)`, and `crossover_k(o, c_np, c_c)` returning the smallest integer
`k` for which NumPy is within a factor 2 of the compiled loop when `m` is large, that is
`o + k * c_np <= 2 * k * c_c`, or `None` if no `k` achieves it.

```python starter
def times(m, k, o, c_np, c_c):
    # your code here
    pass

def crossover_k(o, c_np, c_c):
    # your code here
    pass
```

```python tests
tn, tc = times(1_000_000, 3, 1e-6, 1e-9, 1e-9)
assert abs(tn - 1_000_000 * (1e-6 + 3e-9)) < 1e-9
assert abs(tc - (1e-6 + 3e6 * 1e-9)) < 1e-12
assert crossover_k(1e-6, 1e-9, 1e-9) == 1000, "k * 1e-9 >= 1e-6 needs k = 1000"
assert crossover_k(1e-6, 0.5e-9, 1e-9) == 667
assert crossover_k(1e-6, 3e-9, 1e-9) is None, "NumPy's per-element cost alone is over twice the compiled one"
assert crossover_k(1e-6, 2e-9, 1e-9) is None
```

:::hint
Rearrange to `k * (2 * c_c - c_np) >= o`. If the bracket is zero or negative, no positive `k`
works (with `o > 0`). Otherwise `k = ceil(o / (2 * c_c - c_np))`; subtract a tiny amount before
the `ceil` so that `999.9999999999999` becomes 1000, not 1001.
:::

:::solution
```python
import math

def times(m, k, o, c_np, c_c):
    return m * (o + k * c_np), o + m * k * c_c

def crossover_k(o, c_np, c_c):
    d = 2 * c_c - c_np
    if d <= 0:
        return None
    return max(1, math.ceil(o / d - 1e-9))
```
With a microsecond of call overhead and a nanosecond per element, NumPy needs arrays of about
1,000 elements before its overhead stops dominating. Millions of tiny problems (3-vectors,
$3 \times 3$ matrices, short time series) are therefore the classic case for one compiled loop over
all of them, or for reshaping the problem into one big array operation (a "batched" call, as in
`np.linalg.solve` on a stack of matrices). The same reasoning applies on GPUs, where the
overhead is a kernel launch of several microseconds (lesson 6).
:::
:::

:::exercise [hard] One Metropolis sweep, tested by energy bookkeeping
Write `sweep(s, beta, rand)` in compiled style. `s` is an `L x L` integer array of $\pm 1$ with
periodic boundaries; visit the sites in row-major order; for site `(i, j)` compute `dE = 2 *
s[i, j] * (sum of its four neighbours)` and flip the spin if `dE <= 0` or `rand[k] <
exp(-beta * dE)`, where `k = i * L + j`. Modify `s` in place and return `(accepted, dE_total)`:
the number of flips and the sum of `dE` over the accepted flips.

```python starter
import math
import numpy as np

def sweep(s, beta, rand):
    # your code here
    pass
```

```python tests
import numpy as np

def energy(s):
    return -int((s * np.roll(s, 1, 0)).sum() + (s * np.roll(s, 1, 1)).sum())

rng = np.random.default_rng(7)
s0 = rng.choice([-1, 1], size=(8, 8)).astype(np.int64)
s = s0.copy()
acc, dE = sweep(s, 0.0, rng.random(64))
assert acc == 64 and np.array_equal(s, -s0), "at beta = 0 every flip is accepted"
up = np.ones((6, 6), dtype=np.int64)
assert sweep(up, 10.0, np.full(36, 0.5)) == (0, 0.0), "aligned spins at low temperature stay put"
for beta in (0.2, 0.44, 1.0):
    s = rng.choice([-1, 1], size=(10, 10)).astype(np.int64)
    e0 = energy(s)
    acc, dE = sweep(s, beta, rng.random(100))
    assert energy(s) - e0 == dE, f"beta={beta}: energy change must equal the accepted dE"
    assert set(np.unique(s)) <= {-1, 1}
```

:::hint
Use `(i + 1) % L` for the next neighbour and `i - 1` for the previous one (index `-1` wraps
round in NumPy, and in Numba). Compute `dE` *before* flipping. The sum of the accepted `dE`s
must match the energy change because each flip changes the energy by exactly its `dE`, given the
neighbours at that moment, which is why the order of visits matters.
:::

:::solution
```python
import math
import numpy as np

def sweep(s, beta, rand):
    L = s.shape[0]
    accepted = 0
    dE_total = 0.0
    for i in range(L):
        for j in range(L):
            nb = s[(i + 1) % L, j] + s[i - 1, j] + s[i, (j + 1) % L] + s[i, j - 1]
            dE = 2.0 * s[i, j] * nb
            if dE <= 0.0 or rand[i * L + j] < math.exp(-beta * dE):
                s[i, j] = -s[i, j]
                accepted += 1
                dE_total += dE
    return accepted, dE_total
```
The energy test is a strong check because it is independent of the implementation: if any
neighbour index were wrong, or if `dE` were computed after the flip, the bookkeeping would not
balance. It also shows why the sweep is sequential: each `dE` uses neighbours that may have
flipped earlier in the same sweep. (A **checkerboard** decomposition, updating all "black" sites
and then all "white" sites, removes the dependence inside each half, which is how the Ising model
is vectorised and run on GPUs; the resulting Markov chain is slightly different but equally
valid.)
:::
:::

:::exercise [hard] Cell lists: counting close pairs in O(N)
Counting the pairs of particles closer than `rc` in a periodic square box of side `box` takes
$O(N^2)$ work by brute force. A **cell list** makes it $O(N)$: divide the box into `nc x nc`
cells of side at least `rc` (`nc = int(box // rc)`), put each particle in its cell, and compare
each particle only with those in its own and the 8 neighbouring cells. Write
`count_pairs(pos, box, rc)` in compiled style (arrays and loops only), using the
**minimum-image** distance `d - box * round(d / box)` in each coordinate. If `nc < 3`, fall back
to checking all pairs.

```python starter
import numpy as np

def count_pairs(pos, box, rc):
    # your code here
    pass
```

```python tests
import numpy as np

def brute(pos, box, rc):
    d = pos[:, None, :] - pos[None, :, :]
    d -= box * np.round(d / box)
    r2 = (d ** 2).sum(axis=2)
    iu = np.triu_indices(len(pos), 1)
    return int((r2[iu] < rc * rc).sum())

rng = np.random.default_rng(11)
for n, box, rc in [(300, 10.0, 1.0), (300, 10.0, 3.3), (200, 5.0, 2.0), (2, 4.0, 1.5)]:
    pos = rng.random((n, 2)) * box
    assert count_pairs(pos, box, rc) == brute(pos, box, rc), f"n={n}, box={box}, rc={rc}"
pos = np.array([[0.1, 0.1], [9.9, 9.9], [5.0, 5.0]])
assert count_pairs(pos, 10.0, 1.0) == 1, "the pair across the corner is close through the periodic boundary"
```

:::hint
Build a linked list per cell, the classic way in compiled codes: `head = np.full(nc * nc, -1)`
and `nxt = np.empty(n, dtype=np.int64)`; for particle `p` in cell `c`, set `nxt[p] = head[c]`,
`head[c] = p`. Then for each cell `(cx, cy)` and each offset `(dx, dy)` in `-1..1`, walk the
particles `p` in the cell and `q` in the neighbour cell `((cx + dx) % nc, (cy + dy) % nc)`, and
count the pair only if `p < q` so that each pair is counted once. With `nc >= 3` the 9 neighbour
cells are all different, so no pair is seen twice.
:::

:::solution
```python
import numpy as np

def count_pairs(pos, box, rc):
    n = pos.shape[0]
    rc2 = rc * rc
    nc = int(box // rc)
    count = 0
    if nc < 3:
        for p in range(n):
            for q in range(p + 1, n):
                dx = pos[p, 0] - pos[q, 0]; dx -= box * round(dx / box)
                dy = pos[p, 1] - pos[q, 1]; dy -= box * round(dy / box)
                if dx * dx + dy * dy < rc2:
                    count += 1
        return count
    side = box / nc
    head = np.full(nc * nc, -1, dtype=np.int64)
    nxt = np.empty(n, dtype=np.int64)
    for p in range(n):
        cx = int(pos[p, 0] / side) % nc
        cy = int(pos[p, 1] / side) % nc
        c = cx * nc + cy
        nxt[p] = head[c]
        head[c] = p
    for cx in range(nc):
        for cy in range(nc):
            for ox in range(-1, 2):
                for oy in range(-1, 2):
                    c2 = ((cx + ox) % nc) * nc + (cy + oy) % nc
                    p = head[cx * nc + cy]
                    while p != -1:
                        q = head[c2]
                        while q != -1:
                            if p < q:
                                dx = pos[p, 0] - pos[q, 0]; dx -= box * round(dx / box)
                                dy = pos[p, 1] - pos[q, 1]; dy -= box * round(dy / box)
                                if dx * dx + dy * dy < rc2:
                                    count += 1
                            q = nxt[q]
                        p = nxt[p]
    return count
```
Each particle is compared with the particles in 9 cells, about $9 N \rho\, \text{side}^2$ pairs in
total for density $\rho$: linear in $N$ at fixed density, against $N^2/2$ for brute force. The
cells have side `box / nc >= rc`, so any pair closer than `rc` lies in the same or adjacent cells,
and `p < q` counts each pair once because, with `nc >= 3`, a given pair of cells is visited from
both sides. Linked lists in two integer arrays are the idiom compiled codes use because they need
no Python objects: the function is written so that it should compile with `@njit` unchanged
(it uses only arrays, integers, floats and the built-in `round`), and it would then handle
millions of particles per second. This is the algorithmic step,
$O(N^2)$ to $O(N)$, that the module project will most likely need.
:::
:::

:::summary
- A Python loop pays tens of nanoseconds of **interpreter overhead** per operation, because it executes bytecode on boxed, dynamically typed objects. NumPy pays it once per array operation; compilers remove it.
- Whole-array NumPy struggles with **recurrences, sequential updates, early exits, many temporaries, irregular structures and many tiny arrays**. First look for a compiled library routine (SciPy has many), then compile your own loop.
- **Numba** (`@njit`) compiles a numerical subset of Python per argument type, with LLVM, on first call. Write kernels with arrays, scalars and `range` loops only; use `prange` for threads, `cache=True` to keep compiled code, and time compile and run separately.
- **Cython** compiles a typed superset of Python ahead of time; typed memoryviews (`double[:, ::1]`), `cdef` variables and directives make inner loops pure C. `cython -a` shows which lines still touch Python.
- **ctypes**, f2py and pybind11 call C, Fortran and C++ directly. All compiled routes reach about the same speed; choose by effort, existing code and who installs it.
- A fused compiled loop beats a NumPy expression on memory-bound kernels by avoiding temporaries, reaching the roofline of lesson 1.
- Always check compiled kernels against a trusted reference, and keep safety checks on until they pass.
:::
