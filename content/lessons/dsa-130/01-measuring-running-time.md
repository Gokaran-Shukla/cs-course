---
title: "Measuring running time"
minutes: 55
objectives:
  - "Time a piece of Python code honestly with `time.perf_counter`, repeating runs and keeping the minimum"
  - "Explain where timing noise comes from and why tiny inputs give misleading numbers"
  - "Count the basic operations an algorithm performs as a function of the input size $n$"
  - "Compare how $1$, $\\log n$, $n$, $n \\log n$, $n^2$ and $2^n$ grow, and predict what doubling $n$ does to each"
---

A website has 100,000 registered usernames and you must check whether any name appears
twice. Your first program compares every name with every other name. A colleague's
program puts the names into a set. On a test file of 1,000 names both finish in the blink
of an eye, so they look equally good. On the real file, the colleague's program finishes in
a few hundredths of a second, and yours runs for minutes. Could you have known that
*before* waiting? Yes. In this lesson you will learn two ways to answer the question
"how fast is this code?": measuring it with a stopwatch, and counting the steps it takes.
The second way is the foundation of the whole of algorithm analysis.

## Timing code with a stopwatch

The simplest way to find out how long code takes is to run it and look at a clock before
and after. Python's best clock for this is `time.perf_counter()`. It returns a number of
seconds, as a `float`, from a **high-resolution, monotonic** clock: high-resolution because
it can measure tiny intervals (well under a microsecond on most machines), and
**monotonic** because it never runs backwards. The number itself means nothing (it counts
from some arbitrary moment); only the *difference* between two readings is useful.

```python run
import time

def total(numbers):
    s = 0
    for x in numbers:
        s += x
    return s

data = list(range(100_000))       # setup: NOT part of what we time

start = time.perf_counter()
result = total(data)
elapsed = time.perf_counter() - start

print("result:", result)
print(f"elapsed: {elapsed:.6f} seconds  ({elapsed * 1000:.3f} ms)")
```

Notice that the list is built *before* the first clock reading. We want to time `total`,
not the work of creating its input.

:::note Why not `time.time()`?
`time.time()` reads the wall clock, the time of day. Your operating system adjusts that
clock now and then to keep it in step with internet time servers, so it can jump forwards
or even backwards in the middle of a measurement, and on some systems it only ticks every
few milliseconds. `time.perf_counter()` exists precisely for measuring short intervals. Use
it for all timing.
:::

Run the block above three or four times. You will get a slightly different number each
time. That is the first lesson of timing: **a single measurement is not a fact**.

## Timing honestly: noise, repetition and the minimum

Your program does not have the computer to itself. While it runs, the operating system
switches between dozens of other programs, the processor changes its clock speed to save
power, data may or may not already be in the fast **cache** memory near the processor, and
Python's garbage collector may wake up to tidy memory. In a browser, the page itself is
busy too. All of these add **noise**: random extra time that has nothing to do with your
algorithm.

Noise can only make a run *slower*, never faster than the code really allows. So the
standard technique is:

1. **Repeat** the measurement several times.
2. Keep the **minimum**. The fastest run is the one with the least interference, so it is
   the best estimate of what the code itself costs. (If you care about what users will
   typically experience, report the **median** as well.)

```python run
import time

def best_time(f, arg, repeat=5):
    """Run f(arg) `repeat` times; return the fastest time and all the times."""
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        f(arg)
        times.append(time.perf_counter() - start)
    return min(times), times

data = list(range(50_000))
best, all_times = best_time(sum, data)
for t in all_times:
    print(f"{t * 1000:8.3f} ms")
print(f"best:  {best * 1000:.3f} ms")
```

Often the first run is the slowest: memory has to be fetched and caches warmed up. That is
another reason to repeat.

A second trap is timing something **too small**. Reading the clock itself costs time, and
the clock has a limited resolution. If one call takes 200 nanoseconds, a single measurement
is mostly measuring the clock. The cure is to run the code many times inside one
measurement and divide. Python's standard **`timeit`** module does exactly this, and it also
switches off the garbage collector while timing:

```python run
import timeit

data = list(range(10_000))
# run sum(data) 100 times per measurement, and take 5 measurements
times = timeit.repeat(lambda: sum(data), number=100, repeat=5)
print("each measurement (s):", [round(t, 5) for t in times])
print(f"per call: {min(times) / 100 * 1e6:.1f} microseconds")
```

:::definition Honest timing, in five rules
1. Use `time.perf_counter()` (or `timeit`), never `time.time()`.
2. Keep setup (building the input) **outside** the timed region.
3. Repeat, and keep the minimum (report the median too if you want typical behaviour).
4. If one run takes less than about a millisecond, time many runs together and divide.
5. Only compare timings taken on the same machine, under the same conditions, with the
   same inputs.
:::

## The doubling experiment

One timing tells you how long the code took on *one* input. What you usually want to know
is how the time **grows** as the input grows. The **input size**, written $n$, is the
quantity that measures how big the problem is: the length of a list, the number of names,
the number of digits.

A beautifully simple experiment answers the growth question: time the code at size $n$,
then at $2n$, then $4n$, and look at the **ratio** between consecutive times.

| If doubling $n$ multiplies the time by about… | …the time grows like |
|---|---|
| 1 | a constant |
| 2 | $n$ (linear) |
| a bit more than 2 | $n \log n$ |
| 4 | $n^2$ (quadratic) |
| 8 | $n^3$ (cubic) |

Let's try it on two functions: one adds up a list, the other compares every pair of
elements.

```python run
import time

def total(a):
    s = 0
    for x in a:
        s += x
    return s

def count_equal_pairs(a):
    count = 0
    n = len(a)
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] == a[j]:
                count += 1
    return count

def best_time(f, arg, repeat=3):
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        f(arg)
        best = min(best, time.perf_counter() - start)
    return best

for f, sizes in [(total, [20_000, 40_000, 80_000, 160_000]),
                 (count_equal_pairs, [200, 400, 800, 1600])]:
    print(f.__name__)
    previous = None
    for n in sizes:
        t = best_time(f, list(range(n)))
        ratio = "" if previous is None else f"ratio {t / previous:4.1f}"
        print(f"  n = {n:>7}: {t * 1000:8.2f} ms  {ratio}")
        previous = t
```

You should see ratios near 2 for `total` and near 4 for `count_equal_pairs`. The exact
numbers wobble because of noise, which is why you look at several doublings, not one.

If the ratio is $r$, the time grows roughly like $n^b$ with $b = \log_2 r$, because
doubling $n$ multiplies $n^b$ by $2^b$. A ratio of 4 gives $b = 2$; a ratio of 8 gives
$b = 3$.

:::example Predicting a long run from short ones
**Problem.** A colleague timed a function on three input sizes and got these results.
Estimate how long it will take on $n = 64{,}000$.

| $n$ | time (s) |
|---|---|
| 1,000 | 0.012 |
| 2,000 | 0.047 |
| 4,000 | 0.190 |

**Plan.** Compute the doubling ratios, decide the growth rate, then scale up.

**Solution.**

1. Ratios: $0.047 / 0.012 \approx 3.9$ and $0.190 / 0.047 \approx 4.0$. Both are close to 4.
2. A ratio of 4 means $b = \log_2 4 = 2$: the time grows like $n^2$.
3. From 4,000 to 64,000 is four doublings ($4000 \to 8000 \to 16000 \to 32000 \to 64000$).
4. Each doubling multiplies the time by 4, so the total factor is $4^4 = 256$.
5. Estimate: $0.190 \times 256 \approx 48.6$ seconds.

**Check.** Directly: $(64000/4000)^2 = 16^2 = 256$, the same factor. So the 64,000-item run
needs about 49 seconds, even though the 4,000-item run took a fifth of a second. This is how
quadratic code ambushes people: it looks fine on test data.
:::

## Counting steps instead of seconds

Seconds have a big drawback: they depend on the machine, the language, what else is
running and even the room temperature. An algorithm that takes 2 seconds on your laptop
might take 0.5 seconds on a server. We want a measure of the **algorithm itself**.

The idea is to count **basic operations**: steps that each take a fixed, small amount of
time no matter how big the input is. Comparing two numbers, adding them, assigning a
variable and reading `a[i]` are all basic operations. Then we describe the cost as a
function $T(n)$, the number of basic operations performed on an input of size $n$.

Usually we pick one operation that dominates the work, such as "comparisons between
elements", and count just that. To count, you can **instrument** the code: add a counter
that goes up every time the operation happens.

```python run
def total_steps(a):
    steps = 0
    s = 0
    for x in a:
        s += x
        steps += 1          # one addition per element
    return steps

def pair_steps(a):
    steps = 0
    n = len(a)
    for i in range(n):
        for j in range(i + 1, n):
            steps += 1      # one comparison a[i] == a[j]
    return steps

def halving_steps(n):
    steps = 0
    while n > 1:
        n = n // 2
        steps += 1          # one halving
    return steps

print(f"{'n':>6} {'total':>8} {'pairs':>10} {'halving':>8}")
for n in [10, 100, 1000]:
    a = list(range(n))
    print(f"{n:>6} {total_steps(a):>8} {pair_steps(a):>10} {halving_steps(n):>8}")
```

These counts never change from run to run, and they are the same on every computer. Now
let's find a formula for each.

**Adding up a list.** The loop body runs once per element, so $T(n) = n$.

**Comparing all pairs.** When $i = 0$ the inner loop runs $n-1$ times, when $i = 1$ it
runs $n-2$ times, and so on down to 0. The total is

$$
T(n) = (n-1) + (n-2) + \dots + 1 + 0 = \frac{n(n-1)}{2}.
$$

(Pair the first term with the last, the second with the second-to-last, and so on: each
pair sums to $n-1$, and there are $n/2$ pairs.) For $n = 1000$ that is
$1000 \times 999 / 2 = 499{,}500$, exactly what the program printed.

**Halving.** Each step cuts $n$ in half. After $k$ steps, $n$ has become about $n/2^k$, and
the loop stops when that reaches 1, that is when $2^k = n$. The number $k$ with $2^k = n$ is
called the **base-2 logarithm** of $n$, written $\log_2 n$. With whole-number halving the
loop runs $\lfloor \log_2 n \rfloor$ times (the brackets $\lfloor \, \rfloor$ mean "round
down"). For $n = 1000$, $2^9 = 512 \le 1000 < 1024 = 2^{10}$, so the count is 9.

:::tip Logarithms in one sentence
$\log_2 n$ answers "how many times can I halve $n$ before I reach 1?", or equivalently
"how many bits do I need to write $n$ in binary?". It grows *very* slowly:
$\log_2 1000 \approx 10$, $\log_2 10^6 \approx 20$, $\log_2 10^9 \approx 30$.
:::

:::example How long will the duplicate check take on 100,000 names?
**Problem.** The pair-comparing duplicate checker from the opening question compares
every pair of names. Measure it on 1,000 names and predict its time on 100,000.

**Plan.** In the worst case (no duplicates) it makes $n(n-1)/2$ comparisons. Measure the
time for $n = 1000$, find the time per comparison, and multiply by the count for
$n = 100{,}000$.

**Solution.**

1. Comparisons for $n = 1000$: $1000 \times 999 / 2 = 499{,}500$.
2. Comparisons for $n = 100{,}000$: $100000 \times 99999 / 2 = 4{,}999{,}950{,}000$, about
   10,010 times as many.
3. Measure and scale:

```python run
import time

def has_duplicate_pairs(names):
    n = len(names)
    for i in range(n):
        for j in range(i + 1, n):
            if names[i] == names[j]:
                return True
    return False

names = [f"user{k}" for k in range(1000)]     # no duplicates: the worst case
best = float("inf")
for _ in range(3):
    start = time.perf_counter()
    has_duplicate_pairs(names)
    best = min(best, time.perf_counter() - start)

comparisons_small = 1000 * 999 // 2
comparisons_big = 100_000 * 99_999 // 2
per_comparison = best / comparisons_small
print(f"n = 1,000: {best * 1000:.1f} ms, {per_comparison * 1e9:.0f} ns per comparison")
print(f"predicted for n = 100,000: {per_comparison * comparisons_big:.0f} seconds")

start = time.perf_counter()
print("set version says duplicates:", len(set(names)) != len(names))
print(f"set version: {(time.perf_counter() - start) * 1000:.3f} ms")
```

**Check.** On a typical laptop the prediction is a few minutes; in a browser it may be
longer. The set-based check, which you will understand fully in later modules, does
roughly one step per name, so it scales by a factor of only 100 rather than 10,000. The
counting argument told us this without running the slow version at full size.
:::

## How step counts grow: the table everyone should know

A handful of functions describe the running time of almost every algorithm you will meet.
Here they are side by side. Memorise the shape of this table; it will guide your intuition
for the rest of your career.

| $n$ | $1$ | $\log_2 n$ | $n$ | $n \log_2 n$ | $n^2$ | $2^n$ |
|---|---|---|---|---|---|---|
| 10 | 1 | 3.3 | 10 | 33 | 100 | 1,024 |
| 100 | 1 | 6.6 | 100 | 664 | 10,000 | $1.3 \times 10^{30}$ |
| 1,000 | 1 | 10.0 | 1,000 | 9,966 | $10^6$ | $1.1 \times 10^{301}$ |
| $10^6$ | 1 | 19.9 | $10^6$ | $2 \times 10^7$ | $10^{12}$ | about $10^{301030}$ |

The names: $1$ is **constant**, $\log n$ **logarithmic**, $n$ **linear**, $n \log n$
**linearithmic** (or "n log n"), $n^2$ **quadratic**, $2^n$ **exponential**.

Steps only become time when you multiply by the cost of a step. Suppose a fast computer
does $10^9$ simple steps per second (1 nanosecond each). For $n = 10^6$:

| Growth | Steps | Time at 1 ns per step |
|---|---|---|
| $\log_2 n$ | 20 | 20 nanoseconds |
| $n$ | $10^6$ | 1 millisecond |
| $n \log_2 n$ | $2 \times 10^7$ | 20 milliseconds |
| $n^2$ | $10^{12}$ | about 17 minutes |
| $2^n$ | $10^{301030}$ | far longer than the age of the universe |

Even at $n = 100$, an exponential algorithm needs $1.3 \times 10^{30}$ nanoseconds, about
40 trillion years. No hardware will ever rescue an exponential algorithm on large inputs.

You can print the table yourself and plot the curves. The plot uses a **logarithmic
y-axis**, where each grid line is 10 times the one below; otherwise $2^n$ would squash every
other curve flat against the bottom.

```python run
import math
import matplotlib.pyplot as plt

growth = {
    "1": lambda n: 1,
    "log n": lambda n: math.log2(n),
    "n": lambda n: n,
    "n log n": lambda n: n * math.log2(n),
    "n^2": lambda n: n ** 2,
    "2^n": lambda n: 2 ** n,
}

print(f"{'n':>5}" + "".join(f"{name:>12}" for name in growth))
for n in [10, 20, 40, 80]:
    print(f"{n:>5}" + "".join(f"{f(n):>12.3g}" for f in growth.values()))

ns = list(range(2, 41))
for name, f in growth.items():
    plt.plot(ns, [f(n) for n in ns], label=name)
plt.yscale("log")
plt.xlabel("input size n")
plt.ylabel("steps (log scale)")
plt.title("How common step counts grow")
plt.legend()
plt.show()
```

The most useful single question about any of these functions is: **what happens when $n$
doubles?**

| Growth | When $n$ doubles, the steps… |
|---|---|
| $1$ | stay the same |
| $\log_2 n$ | go up by just 1 |
| $n$ | double |
| $n \log_2 n$ | slightly more than double |
| $n^2$ | quadruple |
| $2^n$ | are squared ($2^{2n} = (2^n)^2$); even adding 1 to $n$ doubles them |

This is the same table as the doubling experiment, read in the other direction. Timing
tells you the ratio; counting tells you *why*.

:::warning Common mistakes when measuring
1. **Timing once.** One number includes random noise. Repeat and keep the minimum.
2. **Timing the setup.** Building a big input list, reading a file or generating random
   data inside the timed region makes every algorithm look slow and alike.
3. **Printing inside the timed code.** Printing is very slow compared with arithmetic, so
   you end up timing `print`.
4. **Timing tiny inputs.** At $n = 10$ almost every algorithm takes a few microseconds, and
   the differences are lost in overhead. Growth only shows at large $n$.
5. **Trusting one doubling.** A single ratio of 3.1 could be noise around 2 or around 4.
   Look at several doublings.
6. **Comparing timings from different machines** (or from a laptop on battery and on
   mains power). Only compare measurements taken under the same conditions.
7. **Forgetting the early exit.** A duplicate checker that finds a match at position 2 stops
   at once. Its *worst* case (no duplicates) is what makes it slow, so test with that.
:::

:::quiz Quick check
- q: "You time `f(data)` five times and get 4.1 ms, 3.8 ms, 7.9 ms, 3.9 ms and 3.8 ms. Which number best estimates the cost of the code itself?"
  options: ["7.9 ms, the largest", "3.8 ms, the smallest", "4.7 ms, the mean", "4.1 ms, the first"]
  answer: B
  solution: |
    1. Noise (other programs, the garbage collector, cold caches) only ever *adds* time.
    2. So the fastest run is the one with the least interference: **3.8 ms**.
    3. The largest (A) is the most disturbed run. The mean (C) is pulled up by the 7.9 ms outlier. The first run (D) is often slow because caches are cold.
- q: "Doubling the input size multiplies a program's running time by about 4 each time. How does its time grow?"
  options: ["Like $n$", "Like $n \\log n$", "Like $n^2$", "Like $2^n$"]
  answer: C
  solution: |
    1. If $T(n) \approx c\,n^b$, then $T(2n)/T(n) = 2^b$.
    2. A ratio of 4 means $2^b = 4$, so $b = 2$: quadratic, **C**.
    3. Linear (A) gives ratio 2; $n \log n$ (B) gives slightly more than 2; for $2^n$ (D) the ratio itself keeps growing as $n$ grows.
- q: "How many times does the body of `while n > 1: n = n // 2` run when `n` starts at 64?"
  options: ["5", "6", "7", "32"]
  answer: B
  solution: |
    1. Trace: 64 → 32 → 16 → 8 → 4 → 2 → 1. Count the arrows: **6** halvings.
    2. This matches $\log_2 64 = 6$, because $2^6 = 64$.
    3. 5 (A) stops one step early; 7 (C) counts the values instead of the steps; 32 (D) is $n/2$, not $\log_2 n$.
- q: "Which of these are good practice when timing code? Select all that apply."
  type: multi
  options: ["Build the input before reading the clock", "Use `time.perf_counter()`", "Print progress messages inside the timed loop", "Run several times and keep the minimum", "Compare a timing from your laptop with one from a friend's server"]
  answer: [A, B, D]
  solution: |
    1. A is right: setup inside the timed region inflates the result.
    2. B is right: `perf_counter` is the high-resolution, monotonic clock made for this.
    3. C is wrong: printing is slow and you end up timing `print`.
    4. D is right: repeating and keeping the minimum filters out noise.
    5. E is wrong: different machines run at different speeds, so the comparison says nothing about the algorithm.
:::

## Exercises

:::exercise [easy] Time a call
Write a function `time_call(f, arg)` that calls `f(arg)` once and returns a pair
`(result, seconds)`: the value `f` returned and the elapsed time measured with
`time.perf_counter()`.

```python starter
import time

def time_call(f, arg):
    # your code here
    pass
```
```python tests
r, t = time_call(sum, [1, 2, 3])
assert r == 6, "the first item of the pair should be what f returned"
assert isinstance(t, float), "the time should be a float number of seconds"
assert t >= 0, "elapsed time can never be negative"
r, t = time_call(len, "hello")
assert r == 5
r, t = time_call(sorted, [3, 1, 2])
assert r == [1, 2, 3]
```

:::solution
```python
import time

def time_call(f, arg):
    start = time.perf_counter()
    result = f(arg)
    elapsed = time.perf_counter() - start
    return result, elapsed
```
We read the clock immediately before and after the call, so only `f(arg)` is timed.
Keeping the result matters: you usually want to check that the code you timed gave the
right answer, otherwise you may be timing a bug.
:::
:::

:::exercise [easy] Count the halvings
Write `halvings(n)` that returns how many times you can replace `n` by `n // 2` before it
becomes 1 (or less). For example `halvings(8)` is 3 (8 → 4 → 2 → 1) and `halvings(1)` is 0.

```python starter
def halvings(n):
    # your code here
    pass
```
```python tests
assert halvings(1) == 0, "1 is already 1: no halvings"
assert halvings(2) == 1
assert halvings(8) == 3, "8 -> 4 -> 2 -> 1"
assert halvings(9) == 3, "9 -> 4 -> 2 -> 1"
assert halvings(1000) == 9
assert halvings(10**6) == 19
assert halvings(2**40) == 40
```

:::solution
```python
def halvings(n):
    count = 0
    while n > 1:
        n //= 2
        count += 1
    return count
```
This is $\lfloor \log_2 n \rfloor$. Notice how small the answers are: a million can only be
halved 19 times. Any algorithm that halves its problem at each step (like binary search in
lesson 3) is therefore extraordinarily fast.
:::
:::

:::exercise [medium] Best of several runs
Write `best_of(f, arg, repeat=5)` that calls `f(arg)` exactly `repeat` times, timing each
call separately with `time.perf_counter()`, and returns the **smallest** of the times.

```python starter
import time

def best_of(f, arg, repeat=5):
    # your code here
    pass
```
```python tests
calls = []
def spy(x):
    calls.append(x)
    return sum(range(x))

t = best_of(spy, 1000, repeat=7)
assert len(calls) == 7, f"f should be called exactly 7 times, it was called {len(calls)} times"
assert isinstance(t, float) and t >= 0, "should return a non-negative float"
calls.clear()
best_of(spy, 10)
assert len(calls) == 5, "the default repeat should be 5"
calls.clear()
best_of(spy, 10, repeat=1)
assert len(calls) == 1
```

:::hint
Keep a list of times (or a running minimum starting at `float("inf")`), and put the two
clock readings tightly around the call.
:::

:::solution
```python
import time

def best_of(f, arg, repeat=5):
    best = float("inf")
    for _ in range(repeat):
        start = time.perf_counter()
        f(arg)
        elapsed = time.perf_counter() - start
        if elapsed < best:
            best = elapsed
    return best
```
Each call is timed on its own, so a single disturbed run cannot spoil the result. We keep
the minimum because noise only adds time. Starting `best` at infinity means the first
measurement always replaces it.
:::
:::

:::exercise [medium] Counting comparisons in a duplicate check
Write `dup_check_count(items)` that checks for duplicates by comparing pairs in the order
`(0,1), (0,2), …, (0,n-1), (1,2), …` and **stops as soon as it finds a match**. Return a
pair `(found, comparisons)` where `found` is `True` or `False` and `comparisons` is how many
times you compared two items.

```python starter
def dup_check_count(items):
    # your code here
    pass
```
```python tests
assert dup_check_count([]) == (False, 0)
assert dup_check_count([7]) == (False, 0)
assert dup_check_count([1, 2, 3, 4]) == (False, 6), "no duplicates: all 4*3/2 = 6 pairs"
assert dup_check_count([1, 1, 2]) == (True, 1), "the very first comparison matches"
assert dup_check_count([1, 2, 3, 1]) == (True, 3), "(0,1), (0,2), (0,3) and it matches"
assert dup_check_count(list(range(100))) == (False, 4950)
```

:::hint
Increase the counter just before each `==` test, then `return` straight away when the test
succeeds.
:::

:::solution
```python
def dup_check_count(items):
    n = len(items)
    comparisons = 0
    for i in range(n):
        for j in range(i + 1, n):
            comparisons += 1
            if items[i] == items[j]:
                return True, comparisons
    return False, comparisons
```
With no duplicates the function makes all $n(n-1)/2$ comparisons: 4,950 for 100 items. With
a duplicate near the front it can stop after one. That is why we judge such code by its
**worst case**: the input that makes it work hardest.
:::
:::

:::exercise [medium] Estimate the exponent
If a program takes time $t_1$ on size $n_1$ and $t_2$ on size $n_2$, and its time grows like
$n^b$, then $t_2 / t_1 = (n_2/n_1)^b$, so $b = \log(t_2/t_1) / \log(n_2/n_1)$. Write
`estimate_exponent(n1, t1, n2, t2)` that returns $b$ as a float.

```python starter
import math

def estimate_exponent(n1, t1, n2, t2):
    # your code here
    pass
```
```python tests
assert abs(estimate_exponent(1000, 0.01, 2000, 0.02) - 1) < 1e-9, "doubling time with doubling n: b = 1"
assert abs(estimate_exponent(1000, 0.01, 2000, 0.04) - 2) < 1e-9, "x4 when n doubles: b = 2"
assert abs(estimate_exponent(100, 1.0, 1000, 1000.0) - 3) < 1e-9, "x1000 when n grows x10: b = 3"
assert abs(estimate_exponent(1000, 0.012, 4000, 0.19) - 1.99) < 0.01
```

:::solution
```python
import math

def estimate_exponent(n1, t1, n2, t2):
    return math.log(t2 / t1) / math.log(n2 / n1)
```
Taking logarithms of $t_2/t_1 = (n_2/n_1)^b$ gives $\log(t_2/t_1) = b \log(n_2/n_1)$; divide
to get $b$. The base of the logarithm does not matter, because it cancels in the ratio. For
the worked example's data (1,000 items in 0.012 s, 4,000 in 0.19 s) we get $b \approx 1.99$:
quadratic.
:::
:::

:::exercise [hard] Counting triples
This loop runs its body once for every choice of three positions $i < j < k$:

```python
for i in range(n):
    for j in range(i + 1, n):
        for k in range(j + 1, n):
            ...  # body
```

Write `count_triples(n)` that counts the body executions by running the loops, and
`triples_formula(n)` that computes the same number with a formula, no loops. Then say how
the count grows when $n$ doubles.

```python starter
def count_triples(n):
    # your code here
    pass

def triples_formula(n):
    # your code here
    pass
```
```python tests
for n in range(0, 31):
    assert count_triples(n) == triples_formula(n), f"mismatch at n = {n}"
assert triples_formula(3) == 1
assert triples_formula(4) == 4
assert triples_formula(100) == 161700
assert isinstance(triples_formula(10), int), "return an int (use // for exact division)"
```

:::hint
The body runs once per *set* of three different positions. How many ways are there to
choose 3 things out of $n$? If you don't know the combinations formula, print
`count_triples(n)` for small `n` and compare with $n(n-1)(n-2)$.
:::

:::solution
```python
def count_triples(n):
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                count += 1
    return count

def triples_formula(n):
    return n * (n - 1) * (n - 2) // 6
```
There are $n(n-1)(n-2)$ ordered ways to pick three different positions, and each set of
three positions appears in $3! = 6$ orders, of which the loops visit exactly one (the
increasing order). So the count is $\binom{n}{3} = n(n-1)(n-2)/6$. For large $n$ this is
about $n^3/6$, so doubling $n$ multiplies the work by about 8: the loop is **cubic**.
The product $n(n-1)(n-2)$ is always divisible by 6 (among three consecutive integers one is
divisible by 3 and at least one by 2), so `//` is exact.
:::
:::

:::exercise [hard] The largest input you can afford
Suppose an algorithm needs `f(n)` steps on input size `n`, where `f` never decreases as `n`
grows, and `f(0) <= budget`. Write `largest_n(f, budget)` that returns the largest whole
number `n >= 0` with `f(n) <= budget`. Your function must be fast even when the answer is
huge (the last test has an answer of $10^{12}$, so trying `n = 0, 1, 2, …` one by one is
hopeless).

```python starter
def largest_n(f, budget):
    # your code here
    pass
```
```python tests
import math
assert largest_n(lambda n: n * n, 10**6) == 1000, "n^2 <= 10^6 up to n = 1000"
assert largest_n(lambda n: 2 ** n, 10**6) == 19, "2^19 = 524288 <= 10^6 < 2^20"
assert largest_n(lambda n: n, 10**12) == 10**12, "linear: the budget itself"
assert largest_n(lambda n: n ** 3, 10**9) == 1000
nlogn = lambda n: n * math.log2(n) if n > 1 else 0
m = largest_n(nlogn, 10**6)
assert nlogn(m) <= 10**6 < nlogn(m + 1), f"{m} is not the largest n for n log n"
assert largest_n(lambda n: n * n, 0) == 0
```

:::hint
Two phases. First find an `n` that is too big by doubling: try 1, 2, 4, 8, … until
`f(n) > budget`. Now the answer lies between `n // 2` and `n - 1`. Then narrow that range
by repeatedly testing its middle point and throwing away the half that cannot contain the
answer. Each test halves the range, so this takes about $\log_2$ of the answer steps.
:::

:::solution
```python
def largest_n(f, budget):
    # Phase 1: find hi with f(hi) > budget by doubling.
    hi = 1
    while f(hi) <= budget:
        hi *= 2
    lo = hi // 2            # f(lo) <= budget (lo is 0 or the last good power of 2)
    # Phase 2: keep f(lo) <= budget < f(hi) and shrink the gap.
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if f(mid) <= budget:
            lo = mid
        else:
            hi = mid
    return lo
```
Phase 1 needs about $\log_2(\text{answer})$ doublings; phase 2 halves the gap
`hi - lo` each time, which takes about as many steps again. For an answer of $10^{12}$ that is
roughly 40 + 40 calls to `f`, instead of a trillion. The key to correctness is the
**invariant** in phase 2: `f(lo) <= budget < f(hi)` is true before every iteration, so when
the gap is 1, `lo` is the largest good value. You have just invented binary search, the star
of lesson 3.
:::
:::

:::summary
- Time code with `time.perf_counter()` (or the `timeit` module), with setup outside the timed region.
- Timings are noisy: repeat, keep the **minimum**, time enough work, and compare only like with like.
- The **doubling experiment** reveals growth: a time ratio of about 2 means linear, about 4 quadratic, about 8 cubic; in general the exponent is $\log_2(\text{ratio})$.
- **Counting basic operations** gives a machine-independent cost $T(n)$: $n$ for one loop, $n(n-1)/2$ for all pairs, $\lfloor\log_2 n\rfloor$ for repeated halving.
- The key growth rates, from slowest to fastest: $1 < \log n < n < n \log n < n^2 < 2^n$. At $n = 10^6$ the gap between them is the gap between nanoseconds and the age of the universe.
- Judge code by its **worst case**, and test with inputs large enough for growth to show.
:::
