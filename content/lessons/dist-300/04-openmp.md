---
title: "OpenMP"
minutes: 90
objectives:
  - "Parallelise C loops with `#pragma omp parallel for`, and explain the fork-join model behind it"
  - "Decide which variables are shared and which private, and avoid the data races that wrong choices cause"
  - "Use reductions, atomics and critical sections, and know when each is appropriate"
  - "Choose a loop schedule (static, dynamic, guided) by modelling the cost of the iterations"
  - "Express recursive parallelism with OpenMP tasks and choose a sensible task granularity"
---

In the last lesson, summing an array correctly on four threads took about fifty lines of C:
creating threads, packing their arguments, computing index ranges, joining, combining partial
sums. The same parallel sum in OpenMP is one extra line:

```c
#pragma omp parallel for reduction(+:sum)
for (long i = 0; i < n; i++) sum += x[i];
```

Delete that line, or compile without OpenMP, and you have the original serial program back.
That property, parallelism added to working serial code a loop at a time, is why OpenMP has
been the standard way to use the cores of one machine for scientific code since 1997. This
lesson teaches the handful of constructs that cover most real use, and the mistakes that make
OpenMP programs silently wrong.

## The fork-join model and your first parallel region

**OpenMP** (Open Multi-Processing) is a set of compiler **directives** (`#pragma omp ...` lines
in C and C++, `!$omp` comments in Fortran), a small runtime library (`omp.h`) and a few
environment variables. A compiler that understands OpenMP turns each directive into thread
code; one that does not, or is not asked to, ignores the pragmas. With GCC or Clang you switch
it on with `-fopenmp`.

The model is **fork-join**. The program starts as one **initial thread**. At a `parallel`
directive it forks a **team** of threads that all execute the following block (the **parallel
region**); at the end of the block they meet at an implicit **barrier**, and only the initial
thread carries on.

```text
           serial        parallel region       serial      parallel region
 thread 0 ────────┬───────────────────────┬──────────────┬──────────────┬────
 thread 1         ├───────────────────────┤              ├──────────────┤
 thread 2         ├───────────────────────┤              ├──────────────┤
 thread 3         └───────────────────────┘ (barrier)    └──────────────┘
                 fork                     join
```

```c
/* hello_omp.c:  gcc -fopenmp hello_omp.c -o hello && OMP_NUM_THREADS=4 ./hello */
#include <omp.h>
#include <stdio.h>

int main(void) {
    printf("before: %d thread(s)\n", omp_get_num_threads());
    #pragma omp parallel
    {
        int id = omp_get_thread_num();          /* declared inside: private */
        int n  = omp_get_num_threads();
        printf("hello from thread %d of %d\n", id, n);
    }                                           /* implicit barrier, then join */
    printf("after: %d thread(s)\n", omp_get_num_threads());
    return 0;
}
```

```text
before: 1 thread(s)
hello from thread 3 of 4
hello from thread 1 of 4
hello from thread 2 of 4
hello from thread 0 of 4
after: 1 thread(s)
```

Run it again and the four middle lines come out in a different order: the threads run
concurrently, and `printf` calls from different threads interleave unpredictably. The number of
threads comes from the environment variable `OMP_NUM_THREADS` (by default, usually the number
of cores), or from a `num_threads(k)` clause on the directive. The library also provides
`omp_get_wtime()`, a wall-clock timer in seconds, which we will use for all timings.

## Work-sharing loops and the data-sharing rules

A `parallel` region on its own makes every thread do the *same* work. To divide a loop's
iterations among the team, use a **work-sharing** construct: `#pragma omp for` inside a
parallel region, or the combined `#pragma omp parallel for`. The loop must be in **canonical
form**: an integer (or pointer) index, a simple test against a bound, and a fixed increment, so
that the number of iterations is known before the loop starts. `while` loops and loops that
`break` early do not qualify.

Every variable used inside a parallel region is either **shared** (one copy, seen by all
threads) or **private** (each thread has its own copy). The default rules:

* variables declared **outside** the region are **shared**;
* variables declared **inside** the region (including inside the loop body) are **private**;
* the index of a work-shared loop is **private**.

You can override them with clauses:

| Clause | Meaning |
|---|---|
| `shared(a, b)` | one copy, shared by the team |
| `private(t)` | each thread gets its own **uninitialised** copy |
| `firstprivate(t)` | private, initialised from the value before the region |
| `lastprivate(t)` | private; after the loop, holds the value from the last iteration |
| `default(none)` | no defaults at all: you must list every variable (catches mistakes) |

The most common OpenMP bug comes straight from the first rule. Here is a matrix-vector product
where the inner index `j` is declared outside the loop:

```c
int j;                                   /* declared outside the parallel loop */
#pragma omp parallel for
for (int i = 0; i < N; i++) {
    y[i] = 0.0;
    for (j = 0; j < N; j++)              /* j is SHARED by all threads: a data race */
        y[i] += A[i][j] * x[j];
}
```

Only the *outer* index `i` is made private automatically; `j` is shared, so all four threads
increment and reset the same `j`. With all entries of `A` and `x` equal to 1 and $N = 2000$, the
sum of `y` should be 4,000,000. Three runs compiled with `-O0` printed 4,221,598, then 4,213,317,
then 4,092,421. Compiled with `-O2` the same code printed the right answer, because the
optimiser happened to keep `j` in a register. That is the worst kind of bug: undefined
behaviour that *looks* correct until you change the compiler flags. The fix is to declare `j`
inside the loop (`for (int j = 0; ...)`) or add `private(j)`. Making `default(none)` a habit
turns this mistake into a compile-time error.

## Reductions, atomics and critical sections

The classic first OpenMP program integrates $\int_0^1 \frac{4}{1+x^2}\,dx = \pi$ with the
midpoint rule. Every iteration adds to one total, so it is a reduction.

:::example Parallelising the pi integral
**Problem.** Parallelise the midpoint-rule integral with 200 million steps, check the answer,
and measure the speed-up on four threads.

**Plan.** Mark the loop `parallel for`. The variable `x` is declared inside the body, so it is
private; `h` is read-only, so sharing it is safe; `sum` is updated by every iteration, so it
needs a `reduction(+:sum)` clause. Time the serial loop, a deliberately racy version and the
reduction.

**Solution.**

```c
/* pi.c:  gcc -O2 -fopenmp pi.c -o pi && OMP_NUM_THREADS=4 ./pi */
#include <omp.h>
#include <stdio.h>

#define STEPS 200000000L

int main(void) {
    const double h = 1.0 / STEPS;
    double sum, t0;

    /* 1. serial */
    t0 = omp_get_wtime(); sum = 0.0;
    for (long i = 0; i < STEPS; i++) {
        double x = (i + 0.5) * h;
        sum += 4.0 / (1.0 + x * x);
    }
    printf("serial     pi = %.12f  %.3f s\n", sum * h, omp_get_wtime() - t0);

    /* 2. WRONG: every thread updates the shared sum (a data race) */
    t0 = omp_get_wtime(); sum = 0.0;
    #pragma omp parallel for
    for (long i = 0; i < STEPS; i++) {
        double x = (i + 0.5) * h;
        sum += 4.0 / (1.0 + x * x);
    }
    printf("racy       pi = %.12f  %.3f s\n", sum * h, omp_get_wtime() - t0);

    /* 3. right: a reduction gives each thread a private sum, combined at the end */
    t0 = omp_get_wtime(); sum = 0.0;
    #pragma omp parallel for reduction(+:sum)
    for (long i = 0; i < STEPS; i++) {
        double x = (i + 0.5) * h;
        sum += 4.0 / (1.0 + x * x);
    }
    printf("reduction  pi = %.12f  %.3f s\n", sum * h, omp_get_wtime() - t0);
    return 0;
}
```

```text
serial     pi = 3.141592653590  0.265 s
racy       pi = 0.567588218417  0.114 s
reduction  pi = 3.141592653590  0.122 s
```

1. The racy version is fast and badly wrong (another run printed 0.874675783496): threads
   overwrite each other's updates of `sum`, exactly the lost update from sys-241.
2. The reduction is right to all twelve printed digits.
3. With 1, 2 and 4 threads the reduction took 0.277, 0.144 and 0.116 s: speed-ups of 1.9 on 2
   threads and 2.3 on 4.

**Check.** Why only 2.3 on four threads? The loop has no serial part and almost no memory
traffic, so Amdahl and the roofline predict close to 4. The machine used here is a cloud
virtual machine whose four "cores" share physical hardware with each other and with other
users, which is common and is exactly why you must measure rather than assume. On a
dedicated four-core laptop the same program typically gets close to 4.
:::

A **reduction** clause `reduction(op:var)` gives each thread a private copy of `var`,
initialised to the **identity** of the operator (0 for `+`, 1 for `*`, the largest value for
`min`), and combines the copies into the original variable at the end. Built-in operators
include `+ * & | ^ && || min max`, and arrays can be reduced too (`reduction(+:hist[0:256])`).
Because the copies are combined in an unspecified order, a reduction over floating-point
numbers may give a slightly different result from the serial loop, and from run to run with
different thread counts, because floating-point addition is not associative:

```python run
import numpy as np

def omp_style_sum(values, p):
    """Each of p threads sums its static block privately; partials combined in order."""
    blocks = np.array_split(values, p)
    partial = [np.float32(0)] * p
    for t, block in enumerate(blocks):
        for v in block:                       # a thread's own loop, in order
            partial[t] = np.float32(partial[t] + v)
    total = np.float32(0)
    for s in partial:
        total = np.float32(total + s)
    return total

x = (1.0 / np.arange(1, 20001)).astype(np.float32)   # harmonic series, single precision
for p in [1, 2, 4, 8]:
    print(f"{p} thread(s): {omp_style_sum(x, p):.7f}")
print(f"exact (double): {np.sum(1.0 / np.arange(1, 20001)):.7f}")
```

The results differ in the sixth or seventh digit, and the parallel sums are *closer* to the
exact value than the serial one: adding small numbers to a large running total loses their low
bits, and splitting the sum into blocks keeps the running totals smaller. Different is not
wrong, but tests of parallel code must compare floating-point results with a tolerance, never
with `==`.

For updates that are not simple reductions, OpenMP offers two other tools:

* `#pragma omp atomic` before a single update statement (`x += v;`, `x++`, `x = x * v;`)
  makes it a hardware atomic operation, as in lesson 3. Use it for occasional updates of a
  shared location, such as the bins of a histogram with many bins.
* `#pragma omp critical` makes a whole block a critical section, protected by a lock: only one
  thread at a time may be inside. It is the most general and the slowest; use it for rare
  events such as adding to a shared list or printing.

Other synchronisation directives you will meet: `#pragma omp barrier` (wait until all threads
of the team arrive), `single` (the next block is run by one thread only; the others wait at its
end) and `master` / `masked` (run by thread 0 only, with no barrier). Work-sharing loops end with
an implicit barrier; a `nowait` clause removes it when the next loop does not depend on the
previous one.

## Scheduling loop iterations

How are the iterations of a `parallel for` divided among threads? The `schedule` clause
decides, and it matters whenever iterations differ in cost (lesson 1's Mandelbrot rows).

| Schedule | What it does | Good for |
|---|---|---|
| `static` | one contiguous block per thread, decided before the loop | equal-cost iterations; lowest overhead |
| `static, c` | chunks of `c` iterations dealt round-robin to threads | costs that vary smoothly |
| `dynamic, c` | a thread that finishes grabs the next chunk of `c` from a shared counter | unpredictable costs |
| `guided, c` | like `dynamic`, but chunk sizes start large (about remaining / threads) and shrink to `c` | unpredictable costs, less overhead than small dynamic chunks |
| `runtime` | taken from the `OMP_SCHEDULE` environment variable | experimenting without recompiling |

The default (when you write no `schedule` clause) is implementation-defined, and in practice
`static`. Dynamic scheduling costs an atomic operation on a shared counter per chunk, so tiny
chunks have real overhead; that is why `guided` exists.

:::example Choosing a schedule for a triangular loop
**Problem.** Iteration `i` of a loop does work proportional to `i` (as in a triangular
matrix, or comparing each particle with all particles before it). With 4 threads, which
schedule gives the best speed-up?

**Plan.** Model each schedule in Python with iteration cost `i`, simulate which thread runs
which chunk, and compute the makespan. Then check against a real measurement.

**Solution.**

```python run
import heapq
import math

def static_blocks(n, p):
    q, t = divmod(n, p)
    out = []
    for r in range(p):
        s = r * q + min(r, t)
        out.append((s, s + q + (1 if r < t else 0)))
    return out

def make_chunks(n, p, kind, chunk=None):
    """List of (start, stop, fixed_owner or None)."""
    if kind == "static" and chunk is None:
        return [(a, b, r) for r, (a, b) in enumerate(static_blocks(n, p))]
    if kind == "static":
        return [(s, min(s + chunk, n), (s // chunk) % p) for s in range(0, n, chunk)]
    if kind == "dynamic":
        return [(s, min(s + chunk, n), None) for s in range(0, n, chunk)]
    out, s, m = [], 0, chunk or 1                      # guided
    while s < n:
        c = min(max(math.ceil((n - s) / p), m), n - s)
        out.append((s, s + c, None))
        s += c
    return out

def simulate(costs, p, kind, chunk=None):
    chunks = make_chunks(len(costs), p, kind, chunk)
    if chunks[0][2] is not None:                       # static: owners fixed in advance
        loads = [0] * p
        for a, b, owner in chunks:
            loads[owner] += sum(costs[a:b])
        return max(loads), len(chunks)
    free = [(0, w) for w in range(p)]                  # dynamic/guided: first free thread
    for a, b, _ in chunks:
        t, w = heapq.heappop(free)
        heapq.heappush(free, (t + sum(costs[a:b]), w))
    return max(t for t, _ in free), len(chunks)

n, p = 4000, 4
costs = list(range(n))
work = sum(costs)
for kind, c in [("static", None), ("static", 1), ("dynamic", 16), ("guided", None)]:
    T, k = simulate(costs, p, kind, c)
    label = kind + (f",{c}" if c else "")
    print(f"{label:11} speed-up {work / T:5.2f} using {k:>4} chunks")
```

1. Plain `static` gives the last thread the most expensive quarter of the iterations, $7/16$ of
   all the work, so the speed-up is $16/7 \approx 2.29$.
2. `static,1` deals iterations round-robin, so every thread gets an even mix: almost 4.
3. `dynamic,16` and `guided` also balance almost perfectly; guided needs only 27 chunks (27
   trips to the shared counter) against dynamic's 250.

**Check.** The real program `sched.c` (iteration `i` computes `i` sines; 40,000 iterations;
`schedule(runtime)` with `omp_set_schedule` choosing each kind in turn) printed this on the
four-thread machine:

```text
static      3.107 s
static,1    2.552 s
dynamic,16  2.367 s
guided      2.260 s
```

Plain `static` is clearly worst, as predicted, and the three balanced schedules are close. All
are slower than the model's ideal ($6.0/4 = 1.5$ s from a one-thread run of 6.0 s) because of
the same shared-hardware effect as in the pi example. The model got the *ranking* right, which
is what you need to choose a schedule.
:::

## Tasks: parallelism that is not a loop

Loops cover most scientific code, but some parallelism is recursive or irregular: traversing a
tree, quicksort, processing a linked list. OpenMP **tasks** handle it. `#pragma omp task`
packages the next statement or block as a task that any thread of the team may run later;
`#pragma omp taskwait` waits for the tasks created by the current task to finish. Inside, the
runtime uses work stealing (lesson 3).

```c
/* fibtask.c:  gcc -O2 -fopenmp fibtask.c -o fib && OMP_NUM_THREADS=4 ./fib */
#include <omp.h>
#include <stdio.h>

long fib_serial(int n) { return n < 2 ? n : fib_serial(n - 1) + fib_serial(n - 2); }

long fib(int n) {
    if (n < 25) return fib_serial(n);         /* cutoff: small problems run serially */
    long a, b;
    #pragma omp task shared(a)
    a = fib(n - 1);                           /* a new task, may run on another thread */
    b = fib(n - 2);                           /* this thread keeps going */
    #pragma omp taskwait                      /* wait for the child before using a */
    return a + b;
}

int main(void) {
    double t0 = omp_get_wtime();
    long r1 = fib_serial(40);
    double t1 = omp_get_wtime();
    long r2;
    #pragma omp parallel
    #pragma omp single                         /* one thread starts the recursion */
    r2 = fib(40);
    double t2 = omp_get_wtime();
    printf("serial: fib(40) = %ld  %.3f s\n", r1, t1 - t0);
    printf("tasks : fib(40) = %ld  %.3f s\n", r2, t2 - t1);
    return 0;
}
```

```text
serial: fib(40) = 102334155  0.157 s
tasks : fib(40) = 102334155  0.059 s
```

Three details matter. First, `parallel` creates the team and `single` lets just one thread
start the recursion; the others wait at the end of `single`, ready to execute (steal) tasks.
Second, `a` must be `shared(a)` in the task: variables that are local to the function are
`firstprivate` in a task by default, so without the clause the child would write its own copy
and the parent would never see the result. Third, the **cutoff**: creating a task costs on the
order of a microsecond, far more than a small Fibonacci call, so below a size threshold the
code switches to plain recursion. Without a cutoff this program is *slower* than the serial
one. Choosing the granularity is the same trade-off as in lesson 1.

:::aside Beyond loops and tasks
OpenMP 4.0 added `#pragma omp simd` (ask the compiler to vectorise a loop with SIMD
instructions, using the data parallelism inside one core) and `target` directives that offload
regions to GPUs, which compilers such as GCC, Clang and NVIDIA's `nvc` support. `collapse(2)`
merges two nested loops into one iteration space, which helps when the outer loop is short.
The OpenMP specification is published by the OpenMP Architecture Review Board; *Using OpenMP:
The Next Step* by van der Pas, Stotzer and Terboven covers these features well.
:::

:::warning Common mistakes
1. **Variables that should be private but are shared.** Inner loop indices and temporaries
   declared outside the region are shared by default: a data race. Declare them inside the
   loop, or use `default(none)` to force yourself to decide.
2. **Forgetting the reduction.** `sum += ...` in a `parallel for` without `reduction(+:sum)`
   races and gives wrong (often wildly wrong) answers.
3. **Using `critical` where `atomic` or a reduction would do.** A `critical` section inside a
   hot loop serialises it. Reduce if you can, use `atomic` for single updates, keep `critical`
   for rare events.
4. **Expecting bit-identical floating-point results.** Reductions combine in a different
   order. Compare with a tolerance.
5. **Parallelising a loop with a carried dependence.** OpenMP does *not* check that iterations
   are independent; it does what you tell it. `a[i] = a[i-1] + x[i]` in a `parallel for` is
   simply wrong.
6. **Measuring with `clock()`.** `clock()` adds up CPU time over all threads, so a parallel
   program seems to get slower. Use `omp_get_wtime()` for wall-clock time.
7. **Tasks without a cutoff.** Millions of tiny tasks cost more than they save.
:::

:::quiz Quick check
- q: "In `#pragma omp parallel for` over `i`, which of these variables are private by default? Select all that apply."
  type: multi
  code: |
    double t;                      /* declared before the loop */
    int k;                         /* declared before the loop */
    #pragma omp parallel for
    for (int i = 0; i < n; i++) {
        double u = a[i] * 2;       /* declared in the body */
        for (k = 0; k < 3; k++) t = u + k;
        b[i] = t;
    }
  lang: c
  options: ["`i`", "`t`", "`k`", "`u`"]
  answer: [A, D]
  solution: |
    1. The index of the work-shared loop, `i`, is private automatically (A).
    2. `u` is declared inside the loop body, so each thread has its own (D).
    3. `t` and `k` are declared before the parallel region, so they are shared. Both are written by every thread: two data races. They need `private(t, k)`, or should be declared inside the body.
    4. So **A and D**.
- q: "What does `reduction(*:prod)` initialise each thread's private copy of `prod` to?"
  options: ["The value of `prod` before the loop", "0", "1", "It is left uninitialised"]
  answer: C
  solution: |
    1. Private copies in a reduction start at the identity of the operator, so that combining them does not change the result.
    2. The identity of multiplication is 1. So **C**.
    3. A: the original value is combined in once at the end, not copied to every thread (otherwise it would be multiplied in $p$ times). B is the identity of `+`, which would make the product 0. D describes `private`, not `reduction`.
- q: "Loop iterations have wildly varying, unpredictable costs. Which schedule is the best first choice?"
  options: ["`schedule(static)`", "`schedule(dynamic)` or `schedule(guided)`", "No schedule clause: OpenMP measures the costs and adapts", "`schedule(static, 1000000)`"]
  answer: B
  solution: |
    1. Unpredictable costs cannot be balanced by any fixed assignment made before the loop starts.
    2. Dynamic and guided schedules hand out chunks as threads become free, so a thread stuck on an expensive iteration simply takes fewer chunks. So **B**.
    3. A and D fix the assignment in advance; D with huge chunks gives a few threads all the work. C: the default is usually static and OpenMP does not measure costs.
- q: "Why does the task version of `fib` stop creating tasks below `n < 25`?"
  options: ["OpenMP allows at most 25 nested tasks", "Creating a task costs far more than computing a small Fibonacci number, so tiny tasks would make the program slower", "Below 25 the results would be wrong", "To avoid a data race on `a`"]
  answer: B
  solution: |
    1. Each task costs bookkeeping (allocation, queueing, possibly a steal), on the order of a microsecond.
    2. A call like `fib(10)` takes far less than that, so turning it into a task wastes time. The cutoff keeps each task's work much larger than its overhead. So **B**.
    3. A: there is no such limit. C: the arithmetic is the same either way. D: the race on `a` is prevented by `shared(a)` and `taskwait`, not by the cutoff.
:::

## Exercises

:::exercise [easy] Who runs iteration i?
Write `static_owner(n, p)` returning a list whose element `i` is the thread that runs iteration
`i` under `schedule(static)` (contiguous blocks, the first `n % p` threads getting one extra, as
GCC's runtime does), and `chunked_owner(n, p, c)` for `schedule(static, c)` (chunks of `c`
dealt round-robin).

```python starter
def static_owner(n, p):
    pass

def chunked_owner(n, p, c):
    pass
```

```python tests
assert static_owner(10, 4) == [0, 0, 0, 1, 1, 1, 2, 2, 3, 3]
assert static_owner(8, 4) == [0, 0, 1, 1, 2, 2, 3, 3]
assert static_owner(3, 4) == [0, 1, 2]
assert chunked_owner(10, 4, 1) == [0, 1, 2, 3, 0, 1, 2, 3, 0, 1]
assert chunked_owner(10, 3, 2) == [0, 0, 1, 1, 2, 2, 0, 0, 1, 1]
assert chunked_owner(5, 2, 10) == [0, 0, 0, 0, 0]
```

:::solution
```python
def static_owner(n, p):
    q, extra = divmod(n, p)
    owner = []
    for t in range(p):
        owner += [t] * (q + (1 if t < extra else 0))
    return owner

def chunked_owner(n, p, c):
    return [(i // c) % p for i in range(n)]
```
Static blocks are lesson 1's balanced block ranges. With a chunk size, iteration `i` belongs to
chunk `i // c`, and chunks go to threads in turn, so the owner is `(i // c) % p`. Note the last
test: a chunk bigger than the loop gives all the work to thread 0, a classic accident when
someone copies `schedule(static, 1024)` onto a short loop.
:::
:::

:::exercise [easy] Fix the data race
This loop normalises each row of a matrix so its entries sum to 1. It gives wrong results with
more than one thread. Find every data race, and write a corrected version (in C). Then explain
why `default(none)` would have caught the bug at compile time.

```c
double rowsum;
int j;
#pragma omp parallel for
for (int i = 0; i < n; i++) {
    rowsum = 0.0;
    for (j = 0; j < m; j++) rowsum += A[i][j];
    for (j = 0; j < m; j++) A[i][j] /= rowsum;
}
```

:::solution
Both `rowsum` and `j` are declared outside the parallel region, so they are **shared**. Every
thread resets, increments and reads the same `rowsum` and the same `j`: two data races. One
thread can divide its row by another thread's half-finished sum, and the shared `j` makes rows
skip or repeat columns. Note that `A` *should* be shared: each thread writes only its own rows
`A[i][...]`, so there is no conflict there.

```c
#pragma omp parallel for default(none) shared(A, n, m)
for (int i = 0; i < n; i++) {
    double rowsum = 0.0;                 /* private: declared inside */
    for (int j = 0; j < m; j++) rowsum += A[i][j];
    for (int j = 0; j < m; j++) A[i][j] /= rowsum;
}
```

With `default(none)` the compiler refuses to compile a region that uses a variable declared
outside it without listing it in a `shared` or `private` clause. Using the original code with
`default(none) shared(A, n, m)`, GCC reports that `rowsum` and `j` are "not specified in
enclosing parallel", forcing you to decide, and the right decision is "private".
:::
:::

:::exercise [medium] Simulate a dynamic schedule
Write `dynamic_loads(costs, p, c)` that simulates `schedule(dynamic, c)`: chunks of `c`
consecutive iterations are handed out in order, each to the thread that becomes free first
(lowest thread number on ties). Return the list of total work done by each thread.

```python starter
import heapq

def dynamic_loads(costs, p, c):
    pass
```

```python tests
assert dynamic_loads([1] * 8, 2, 1) == [4, 4]
assert dynamic_loads([4, 1, 1, 1, 1], 2, 1) == [4, 4]
assert dynamic_loads([4, 1, 1, 1, 1], 2, 2) == [5, 3], "chunks [4,1], [1,1], [1]"
assert dynamic_loads([], 3, 4) == [0, 0, 0]
assert max(dynamic_loads(list(range(4000)), 4, 16)) == 2023560
```

:::hint
Keep a heap of `(time_free, thread)`. For each chunk `costs[s:s+c]`, pop the first free thread,
add the chunk's cost to its load and to its free time, and push it back.
:::

:::solution
```python
import heapq

def dynamic_loads(costs, p, c):
    loads = [0] * p
    free = [(0, t) for t in range(p)]
    heapq.heapify(free)
    for s in range(0, len(costs), c):
        work = sum(costs[s:s + c])
        t_free, t = heapq.heappop(free)
        loads[t] += work
        heapq.heappush(free, (t_free + work, t))
    return loads
```
In the third test, thread 0 takes the chunk `[4, 1]` (cost 5) and thread 1 takes `[1, 1]`, then
thread 1 is free first and takes `[1]`: loads 5 and 3. With chunk size 1 the same tasks
balance perfectly (4 and 4). Bigger chunks mean fewer trips to the shared counter but coarser
balance: this is the granularity trade-off once again. The model ignores the per-chunk cost;
the next exercises bring it back.
:::
:::

:::exercise [medium] Guided chunk sizes
Under `schedule(guided, c)` each chunk is about the number of remaining iterations divided by
the number of threads (GCC uses the ceiling), but never smaller than `c` (except that the last
chunk may be smaller if fewer iterations remain). Write `guided_chunks(n, p, c=1)` returning the
list of chunk sizes in order.

```python starter
import math

def guided_chunks(n, p, c=1):
    pass
```

```python tests
assert guided_chunks(100, 4) == [25, 19, 14, 11, 8, 6, 5, 3, 3, 2, 1, 1, 1, 1]
assert sum(guided_chunks(4000, 4)) == 4000 and len(guided_chunks(4000, 4)) == 27
assert guided_chunks(100, 4, 10) == [25, 19, 14, 11, 10, 10, 10, 1]
assert guided_chunks(0, 4) == []
assert guided_chunks(3, 8) == [1, 1, 1]
```

:::solution
```python
import math

def guided_chunks(n, p, c=1):
    sizes = []
    remaining = n
    while remaining > 0:
        size = max(math.ceil(remaining / p), c)
        size = min(size, remaining)
        sizes.append(size)
        remaining -= size
    return sizes
```
The chunks shrink geometrically: each takes a $1/p$ share of what is left, so after $k$ chunks
about $n(1 - 1/p)^k$ remain, and the number of chunks grows only like $p \ln(n/c)$. Big early
chunks keep overhead low; small late chunks fill the gaps at the end so all threads finish
together. With a minimum chunk of 10, the tail is cut off at chunks of 10, then a final chunk of
whatever remains.
:::
:::

:::exercise [hard] Pick the schedule, overheads included
Real schedules have overheads: handing out a chunk under `dynamic` or `guided` costs `d` time
units (the shared counter's atomic operation, cache misses), while static assignment costs
nothing per chunk. Write `best_schedule(costs, p, d)` that evaluates `"static"`, `"static,1"`,
`"dynamic,1"`, `"dynamic,16"` and `"guided"` (minimum chunk 1) and returns the name with the
smallest makespan (the first in that list order on ties). For dynamic and guided, a thread pays
`d` before each chunk it takes, and chunks go to the first free thread (lowest number on ties).

```python starter
import heapq
import math

def best_schedule(costs, p, d):
    pass
```

```python tests
tri = list(range(4000))
assert best_schedule(tri, 4, 0) == "static,1"
assert best_schedule([5] * 1000, 4, 1) == "static", "equal costs: nothing beats static"
import random
rng = random.Random(1)
spiky = [rng.choice([1] * 30 + [3000]) for _ in range(2000)]
assert best_schedule(spiky, 4, 2) in ("dynamic,1", "dynamic,16", "guided")
assert best_schedule(spiky, 4, 1000) in ("static", "static,1")
```

:::hint
Write two helpers: `static_makespan(costs, owner, p)` from an owner list, and
`queue_makespan(costs, chunks, p, d)` for a list of `(start, stop)` chunks handed out from a heap,
adding `d` to each chunk's cost. Build the chunk lists for dynamic (fixed size) and guided
(`ceil(remaining / p)`), then compare all five.
:::

:::solution
```python
import heapq
import math

def best_schedule(costs, p, d):
    n = len(costs)

    def static_makespan(owner):
        loads = [0] * p
        for i, t in enumerate(owner):
            loads[t] += costs[i]
        return max(loads)

    def queue_makespan(chunks):
        free = [(0, t) for t in range(p)]
        heapq.heapify(free)
        for a, b in chunks:
            t_free, t = heapq.heappop(free)
            heapq.heappush(free, (t_free + d + sum(costs[a:b]), t))
        return max(t for t, _ in free)

    q, extra = divmod(n, p)
    block = []
    for t in range(p):
        block += [t] * (q + (1 if t < extra else 0))
    guided, s = [], 0
    while s < n:
        size = min(max(math.ceil((n - s) / p), 1), n - s)
        guided.append((s, s + size))
        s += size

    results = {
        "static": static_makespan(block),
        "static,1": static_makespan([i % p for i in range(n)]),
        "dynamic,1": queue_makespan([(i, i + 1) for i in range(n)]),
        "dynamic,16": queue_makespan([(i, min(i + 16, n)) for i in range(0, n, 16)]),
        "guided": queue_makespan(guided),
    }
    best = min(results.values())
    return next(name for name in results if results[name] == best)
```
With no overhead and smoothly varying costs, `static,1` balances perfectly at zero cost. With
equal costs, static blocks are already perfect and anything dynamic only adds overhead. With
rare, randomly placed expensive iterations ("spikes"), static assignments leave some thread
with more spikes than the others, and only a dynamic or guided schedule adapts; but if the
per-chunk overhead is huge, even an unlucky static split beats paying it thousands of times.
In real code the answer comes from measurement; this model tells you what to measure and why.
:::
:::

:::exercise [hard] Task granularity
For the task version of Fibonacci with cutoff `k` (calls with `n < k` run serially), write
`task_count(n, k)`, the number of OpenMP tasks created by `fib(n)` (each call with `n >= k`
creates exactly one task, for `fib(n-1)`), and `calls(n)`, the number of calls `fib_serial(n)`
makes in total (including itself). Then write `smallest_cutoff(n, min_calls_per_task)` returning
the smallest `k >= 2` for which the total number of calls divided by the number of tasks is at
least `min_calls_per_task` (count `task_count(n, k) + 1` tasks, so that the initial call counts
too).

```python starter
from functools import lru_cache

def task_count(n, k):
    pass

def calls(n):
    pass

def smallest_cutoff(n, min_calls_per_task):
    pass
```

```python tests
assert calls(0) == 1 and calls(1) == 1 and calls(2) == 3 and calls(5) == 15
assert task_count(10, 11) == 0, "below the cutoff: no tasks at all"
assert task_count(10, 10) == 1
assert task_count(10, 9) == 2, "fib(10) and fib(9) each create one task"
assert task_count(40, 25) == 2583
k = smallest_cutoff(40, 1000)
assert calls(40) / (task_count(40, k) + 1) >= 1000
assert calls(40) / (task_count(40, k - 1) + 1) < 1000
assert k == 15, k
```

:::hint
`calls(n) = 1 + calls(n-1) + calls(n-2)` with `calls(0) = calls(1) = 1`.
`task_count(n, k) = 0` if `n < k`, else `1 + task_count(n-1, k) + task_count(n-2, k)`. Memoise
both with `lru_cache` so that `n = 40` is instant. The total work is the same, `calls(n)`,
whatever the cutoff; only the number of tasks changes.
:::

:::solution
```python
from functools import lru_cache

@lru_cache(maxsize=None)
def task_count(n, k):
    if n < k:
        return 0
    return 1 + task_count(n - 1, k) + task_count(n - 2, k)

@lru_cache(maxsize=None)
def calls(n):
    if n < 2:
        return 1
    return 1 + calls(n - 1) + calls(n - 2)

def smallest_cutoff(n, min_calls_per_task):
    k = 2
    while calls(n) / (task_count(n, k) + 1) < min_calls_per_task:
        k += 1
    return k
```
`fib(40)` makes about 331 million calls. With cutoff 25 it creates 2,583 tasks, about 128,000
calls each: plenty of work per task, and still hundreds of tasks per thread, enough for work
stealing to balance. The number of tasks shrinks by a factor of about 1.6 (the golden ratio) for
each step up in cutoff, so the cutoff is a sensitive knob: too low and overhead dominates, too
high and there are too few tasks to keep every thread busy. A good rule is "thousands of tasks,
each worth many microseconds of work".
:::
:::

:::summary
- OpenMP adds parallelism to serial C, C++ or Fortran with **directives**; `-fopenmp` turns them on. Execution is **fork-join**: a `parallel` region runs on a **team** of threads and ends with a **barrier**.
- `#pragma omp parallel for` shares a canonical loop's iterations among the team. Variables declared outside are **shared**, those inside and the loop index are **private**; override with `private`, `firstprivate`, `lastprivate`, and use `default(none)` to catch mistakes.
- Accumulations need `reduction(op:var)`: private copies initialised to the identity, combined at the end. Floating-point results may differ slightly from the serial order. Use `atomic` for single updates and `critical` only for rare blocks.
- `schedule` decides the iteration assignment: `static` for equal costs, `static,1` for smoothly varying costs, `dynamic` or `guided` for unpredictable costs. Model the costs to choose.
- **Tasks** (`task`, `taskwait`, started from a `single` inside `parallel`) handle recursive parallelism, with a **cutoff** to keep tasks coarse.
- Time with `omp_get_wtime()`, check speed-ups against the models of lesson 2, and remember that OpenMP never checks that your iterations are really independent.
:::
