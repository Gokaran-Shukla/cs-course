---
title: "Shared memory: threads, locks and atomics"
minutes: 90
objectives:
  - "Define a data race precisely and explain why a racy C program has undefined behaviour"
  - "Make a shared update correct with a mutex, an atomic operation or privatisation, and predict which is fastest"
  - "Use compare-and-swap to build lock-free updates, and check them by exploring every interleaving"
  - "Recognise contention and false sharing, and remove them by padding and privatising"
  - "Explain how a work-stealing scheduler balances fork-join parallelism"
---

Four threads add up 40 million numbers. You know from sys-241 that letting them all do
`total += x[i]` on a shared variable gives wrong answers, so you protect the update with a
mutex. Now the answer is right, and on the four-core machine used to write this lesson the
program takes **3.2 seconds**. Replace the mutex with an atomic add: **1.3 seconds**. Let each
thread add into its own private variable and combine the four partial sums at the end:
**0.008 seconds**, four hundred times faster than the mutex. All three are correct. This lesson is about why they differ so much, and about the
tools for writing shared-memory parallel code that is both correct and fast.

## Threads in a parallel program, and data races

sys-241 introduced threads: independent streams of execution that share one address space.
In a parallel program they are usually used in a **fork-join** pattern: the main thread
**forks** $p$ worker threads, each works on its own part of the data, and the main thread
**joins** them (waits for all to finish) before using the results.

```c
/* sum.c: four threads add up 40 million numbers three ways.
   gcc -O2 -pthread sum.c -o sum && ./sum                       */
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define N 40000000L
#define P 4

int *x;
long locked_total = 0;
pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
atomic_long atomic_total = 0;
long partial[P];

static double now(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}

void *with_mutex(void *arg) {
    long id = (long)arg;
    for (long i = id * (N / P); i < (id + 1) * (N / P); i++) {
        pthread_mutex_lock(&m);
        locked_total += x[i];
        pthread_mutex_unlock(&m);
    }
    return NULL;
}

void *with_atomic(void *arg) {
    long id = (long)arg;
    for (long i = id * (N / P); i < (id + 1) * (N / P); i++)
        atomic_fetch_add(&atomic_total, x[i]);
    return NULL;
}

void *privatised(void *arg) {
    long id = (long)arg, mine = 0;           /* private: lives in a register */
    for (long i = id * (N / P); i < (id + 1) * (N / P); i++)
        mine += x[i];
    partial[id] = mine;                      /* one shared write per thread */
    return NULL;
}

double run(void *(*f)(void *)) {             /* fork P threads, then join them */
    pthread_t t[P];
    double t0 = now();
    for (long i = 0; i < P; i++) pthread_create(&t[i], NULL, f, (void *)i);
    for (int i = 0; i < P; i++) pthread_join(t[i], NULL);
    return now() - t0;
}

int main(void) {
    x = malloc(N * sizeof *x);
    long serial = 0;
    for (long i = 0; i < N; i++) { x[i] = i % 7; serial += x[i]; }

    double tm = run(with_mutex);
    double ta = run(with_atomic);
    double tp = run(privatised);
    long ptotal = 0;
    for (int i = 0; i < P; i++) ptotal += partial[i];

    printf("serial answer   %ld\n", serial);
    printf("mutex           %ld  %.3f s\n", locked_total, tm);
    printf("atomic          %ld  %.3f s\n", (long)atomic_total, ta);
    printf("private + join  %ld  %.3f s\n", ptotal, tp);
    free(x);
    return 0;
}
```

```text
serial answer   119999995
mutex           119999995  3.205 s
atomic          119999995  1.379 s
private + join  119999995  0.008 s
```

Before we explain the timings, recall precisely what goes wrong without any protection.
Two memory accesses **conflict** if they touch the same location and at least one is a write.
The C and C++ standards (since C11 and C++11) define a **data race** as two conflicting
accesses from different threads, at least one of them not atomic, that are not ordered by
synchronisation (a lock released by one thread and then acquired by the other, a join, or
suitable atomic operations). The rule is blunt: **a program with a data race has undefined
behaviour**, in exactly the sense of prog-211 lesson 8. The compiler is allowed to assume that
no race happens. It may keep a shared variable in a register for a whole loop, so another
thread never sees the updates; it may merge or reorder stores. "It is only a counter, a slightly
wrong total is fine" is not a safe position: the standard promises nothing at all.

A **race condition** is the broader idea: the result depends on timing. Data races are the
low-level kind; a program can be free of data races and still have race conditions (two
correctly locked steps in the wrong order, for instance).

## Three ways to make a shared update correct

**1. Mutual exclusion.** Put the update in a **critical section** protected by a **mutex**
(sys-241 lesson 5). Correct, but every update now involves acquiring and releasing the lock,
and only one thread can be inside at a time, so the threads take turns: the loop has become
serial, with extra overhead. Worse, the lock's memory moves from core to core on every
acquisition. Heavy competition for one lock is called **contention**.

**2. Atomic operations.** Modern CPUs can do a small read-modify-write on one memory word
indivisibly. C11's `<stdatomic.h>` exposes them: `atomic_fetch_add(&x, v)` adds `v` to `x` and
returns the old value, as one **atomic** step that no other thread can interleave with. On x86
it compiles to a single `lock xadd` instruction. No lock, no system calls, so it is faster
than the mutex, but the cache line holding `x` still bounces between cores on every update:
the threads are still effectively serialised on one memory location.

**3. Privatisation.** Give each thread its own **private** accumulator, and combine the
private results once at the end. Each thread's loop touches only its own data and runs at full
speed (the compiler can keep `mine` in a register and use SIMD instructions); the $p$ partial
sums are combined in a few nanoseconds. This combine step is a **reduction**, and it is so
common that OpenMP (lesson 4) and MPI (lesson 5) both have built-in support for it.

The general rule: **synchronise as rarely as possible**. Sharing is what makes parallel
programs slow, and privatising data is the single most effective optimisation you have.

## Atomics and compare-and-swap

We can model atomicity in Python the way sys-241 did: each thread is a generator, and a
`yield` marks the end of one atomic step. The explorer below runs **every** possible
interleaving of three threads (re-running the program from the start for each schedule, since
generators cannot be copied), and records the final value of `x`.

```python run
from collections import Counter

def explore(threads, init):
    """Run every interleaving of generator-threads; count the final values of x."""
    results = Counter()
    def replay(schedule):
        mem = dict(init)
        gens = [f(mem) for f in threads]
        done = [False] * len(gens)
        for i in schedule:
            try:
                next(gens[i])
            except StopIteration:
                done[i] = True
        return mem, done
    def dfs(schedule):
        mem, done = replay(schedule)
        live = [i for i in range(len(threads)) if not done[i]]
        if not live:
            results[mem["x"]] += 1
            return
        for i in live:
            dfs(schedule + [i])
    dfs([])
    return results

def load_store_incr(mem):
    r = mem["x"]; yield            # load
    mem["x"] = r + 1; yield        # store (a different atomic step)

def fetch_add_incr(mem):
    mem["x"] += 1; yield           # one indivisible read-modify-write

for name, f in [("load then store", load_store_incr), ("atomic fetch_add", fetch_add_incr)]:
    res = explore([f, f, f], {"x": 0})
    print(f"{name:17}: possible final values {sorted(res)} over {sum(res.values())} schedules")
```

With separate load and store, three increments can leave `x` at 1, 2 or 3; with an atomic
fetch-and-add, every schedule gives 3.

Hardware offers a handful of fixed atomic operations (add, exchange, and, or), but you often
need an atomic update of some other kind: "set `x` to `max(x, v)`", "push onto a linked
list". The universal tool is **compare-and-swap** (**CAS**): `CAS(addr, expected, new)`
atomically checks whether `*addr` still equals `expected` and, if so, writes `new` and
returns true; otherwise it changes nothing and returns false. C11 spells it
`atomic_compare_exchange_strong`; x86 implements it with `lock cmpxchg`.

With CAS you can make any update on a single word atomic with a **CAS loop**: read the old
value, compute the new one privately, and try to install it; if another thread changed the
word in between, the CAS fails and you retry with the fresh value.

```c
/* atomic maximum with a CAS loop */
#include <stdatomic.h>
void atomic_max(atomic_long *x, long v) {
    long old = atomic_load(x);
    while (old < v && !atomic_compare_exchange_weak(x, &old, v))
        ;   /* on failure, old has been reloaded with the current value: try again */
}
```

Let us check a CAS-loop increment with the explorer.

```python run
from collections import Counter

def explore(threads, init):
    results = Counter()
    def replay(schedule):
        mem = dict(init)
        gens = [f(mem) for f in threads]
        done = [False] * len(gens)
        for i in schedule:
            try:
                next(gens[i])
            except StopIteration:
                done[i] = True
        return mem, done
    def dfs(schedule):
        mem, done = replay(schedule)
        live = [i for i in range(len(threads)) if not done[i]]
        if not live:
            results[mem["x"]] += 1
            return
        for i in live:
            dfs(schedule + [i])
    dfs([])
    return results

def cas(mem, key, expected, new):
    """The hardware does this whole function as ONE atomic instruction."""
    if mem[key] == expected:
        mem[key] = new
        return True
    return False

def cas_incr(mem):
    while True:
        old = mem["x"]; yield                      # step 1: read
        if cas(mem, "x", old, old + 1):            # step 2: try to install old + 1
            yield
            return
        yield                                      # failed: someone got there first; retry

res = explore([cas_incr, cas_incr, cas_incr], {"x": 0})
print("possible final values:", sorted(res), "over", sum(res.values()), "schedules")
```

Every one of the schedules ends with 3. The read and the CAS are separate steps, so another
thread *can* slip in between, but then the CAS notices that `x` is no longer `old` and refuses
to write. A failed CAS means some other thread succeeded, so the system as a whole always makes
progress: this property is called **lock-free**. Lock-free code cannot deadlock, and a thread
that is descheduled in the middle of its update cannot block anyone else, as it could while
holding a mutex.

:::aside The ABA problem and memory ordering
CAS compares *values*, not histories. If a thread reads `A`, another thread changes the word to
`B` and back to `A`, the first thread's CAS succeeds as if nothing happened. For a counter that
is harmless; for a lock-free linked list, where `A` is a pointer to a node that was removed,
freed and reallocated, it corrupts the structure. This is the **ABA problem**; fixes include
tagging pointers with a version counter and safe memory-reclamation schemes such as hazard
pointers or epochs.

Atomics also control **memory ordering** (sys-340 lesson 5). By default C11 atomics are
**sequentially consistent**, the strongest and slowest ordering. To publish data from one
thread to another, a **release** store of a flag and an **acquire** load of the same flag are
enough: everything written before the release is visible after the acquire.

```c
int data;                                  /* ordinary variable */
atomic_int ready = 0;
/* producer */  data = 42; atomic_store_explicit(&ready, 1, memory_order_release);
/* consumer */  while (!atomic_load_explicit(&ready, memory_order_acquire)) ;
                printf("%d\n", data);      /* guaranteed to print 42 */
```

Counters that are only read after a join can use `memory_order_relaxed`, which guarantees
atomicity but no ordering. Getting orderings wrong produces bugs that appear only on some
processors (often ARM, rarely x86), so use the defaults unless profiling says otherwise.
:::

## The hidden cost of sharing: contention and false sharing

Why was the atomic version still more than 150 times slower than the privatised one? Because of the
cache. Each core has its own cache, and a **cache-coherence protocol** (sys-340 lesson 4)
keeps the copies consistent: before a core can write a line, every other copy must be
invalidated, and the line, typically **64 bytes**, moves to the writing core. When four cores
take turns updating one variable, the line ping-pongs between them, and each transfer costs
tens to hundreds of cycles.

The surprise is that this happens even when threads update *different* variables, as long as
those variables sit in the same cache line. This is **false sharing**: the program shares no
data, but the hardware shares the line. Here is a C program in which each thread increments
only its own counter.

```c
/* falseshare.c: each thread increments ITS OWN counter.
   gcc -O2 -pthread falseshare.c -o fs && ./fs                 */
#include <pthread.h>
#include <stdio.h>
#include <time.h>

#define P 4
#define ITERS 100000000L

volatile long packed[P];                             /* 4 x 8 bytes: one cache line */
struct padded { volatile long v; char pad[56]; };    /* 64 bytes: a line each */
struct padded __attribute__((aligned(64))) spread[P];

static double now(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}
void *bump_packed(void *a) { long id = (long)a; for (long i = 0; i < ITERS; i++) packed[id]++; return NULL; }
void *bump_spread(void *a) { long id = (long)a; for (long i = 0; i < ITERS; i++) spread[id].v++; return NULL; }

double run(void *(*f)(void *)) {
    pthread_t t[P]; double t0 = now();
    for (long i = 0; i < P; i++) pthread_create(&t[i], NULL, f, (void *)i);
    for (int i = 0; i < P; i++) pthread_join(t[i], NULL);
    return now() - t0;
}

int main(void) {
    printf("packed counters: %.3f s\n", run(bump_packed));
    printf("padded counters: %.3f s\n", run(bump_spread));
    return 0;
}
```

```text
packed counters: 0.284 s
padded counters: 0.034 s
```

(`volatile` forces a real load and store on every increment, as a busier loop body would.)
Padding each counter to a full cache line made the same work about eight times faster. The
exact ratio depends on the processor, but false sharing is a common reason why a correct
parallel program gets *slower* as you add threads.

:::example Counting cache-line transfers
**Problem.** Four threads take turns, round-robin, each incrementing its own 8-byte counter
1,000 times. Model the coherence traffic: a write to a line whose current owner is another core
costs one transfer. Compare counters at byte offsets 0, 8, 16, 24 (packed) with offsets 0, 64,
128, 192 (padded).

**Plan.** Keep a dictionary from line number (`address // 64`) to owning thread. Replay the
writes, counting changes of owner.

**Solution.**

```python run
def transfers(offsets, rounds, line=64):
    owner = {}
    count = 0
    for _ in range(rounds):
        for t, addr in enumerate(offsets):       # round-robin: thread 0, 1, 2, 3, 0, ...
            ln = addr // line
            if owner.get(ln, t) != t:            # someone else owns the line: invalidate + move
                count += 1
            owner[ln] = t
    return count

packed = [0, 8, 16, 24]
padded = [0, 64, 128, 192]
print("packed lines:", sorted({a // 64 for a in packed}), " transfers:", transfers(packed, 1000))
print("padded lines:", sorted({a // 64 for a in padded}), " transfers:", transfers(padded, 1000))
```

1. Packed, all four counters live in line 0, so every write after the very first finds the
   line owned by the previous thread: 3,999 transfers for 4,000 writes.
2. Padded, each counter has its own line and its own owner: zero transfers.

**Check.** The model ignores timing (real threads do not take perfect turns) but captures the
mechanism, and it agrees with the measured slowdown. Two fixes exist: **padding** (C11's
`alignas(64)`, or a `pad` array as above) and, better, **privatisation**: accumulate in a local
variable and write the shared slot once, at the end, as `privatised` did.
:::

## Fork-join at scale: thread pools and work stealing

Creating a thread costs tens of microseconds, so real runtimes create a **thread pool** of
about one thread per core once, and hand it **tasks**: small units of work, such as "sum
elements 0 to 4095". Divide-and-conquer algorithms create tasks recursively: a task splits its
range in two, **spawns** one half as a new task and keeps working on the other.

How should the pool decide which thread runs which task? A central queue becomes a contention
hotspot. The standard answer, from the Cilk project at MIT in the 1990s (Robert Blumofe and
Charles Leiserson), is **work stealing**:

* each worker has its own **double-ended queue** (**deque**) of tasks;
* a worker pushes new tasks onto the **bottom** of its own deque and pops from the bottom
  (newest first), so it mostly works alone, with good cache locality;
* a worker whose deque is empty becomes a **thief**: it picks a random **victim** and steals
  from the **top** of the victim's deque, taking the *oldest* task, which in a divide-and-conquer
  computation is the *biggest* remaining piece of work.

Because thieves take big pieces, steals are rare, and Blumofe and Leiserson proved that work
stealing runs in expected time $T_1/p + O(T_\infty)$, matching Brent's bound from lesson 2.
Cilk, Intel TBB, Java's fork/join framework, Go's goroutine scheduler and Rust's Rayon all
steal work.

:::example Simulating work stealing
**Problem.** A fork-join sum over 4,096 elements: a task bigger than 16 elements spends one
time unit splitting itself into two halves; a leaf of $k$ elements costs $k$ units. All work
starts on worker 0. How close does work stealing get to linear speed-up, and how many steals
does it need?

**Plan.** Simulate in discrete time steps. Each worker either continues its current task, pops
its own deque at the bottom, or tries to steal from the top of a random victim.

**Solution.**

```python run
import random
from collections import deque

def work_stealing(n, grain, p, seed=0):
    rng = random.Random(seed)
    deques = [deque() for _ in range(p)]
    deques[0].append((0, n))                 # all work starts on worker 0
    busy = [0] * p                           # time units left on the current task
    t = steals = failed = work = 0
    while any(deques) or any(busy):
        for w in range(p):
            if busy[w] == 0:
                task = None
                if deques[w]:
                    task = deques[w].pop()               # own deque, bottom: newest
                else:
                    v = rng.randrange(p)
                    if v != w and deques[v]:
                        task = deques[v].popleft()       # victim's top: oldest, biggest
                        steals += 1
                    else:
                        failed += 1                      # nothing to steal: wasted step
                if task is not None:
                    lo, hi = task
                    if hi - lo > grain:                  # split: spawn both halves
                        mid = (lo + hi) // 2
                        deques[w].append((mid, hi))
                        deques[w].append((lo, mid))
                        busy[w] = 1
                    else:
                        busy[w] = hi - lo                # leaf: do the additions
                    work += busy[w]
            if busy[w] > 0:
                busy[w] -= 1
        t += 1
    return t, work, steals, failed

span = 8 + 16          # 8 levels of splitting (4096 -> 16), then one leaf of 16
for p in [1, 2, 4, 8, 16]:
    T, W, s, f = work_stealing(4096, 16, p)
    print(f"p={p:>2}: time {T:>4}  speed-up {W / T:5.2f}  steals {s:>3}  failed attempts {f:>3}"
          f"  Brent bound {W / p + span:7.1f}")
```

1. The work is 4,096 units of addition plus 255 splits: $T_1 = 4{,}351$. The span is 8
   splits plus one leaf of 16: $T_\infty = 24$.
2. With 16 workers the run takes 295 steps, a speed-up of 14.75, just inside Brent's bound of
   $4351/16 + 24 \approx 296$.
3. Only 68 steals were needed to spread 4,351 units of work over 16 workers, because every
   steal grabs a large subtree.

**Check.** The failed steal attempts happen mostly at the start (when only worker 0 has work)
and at the end (when the last leaves are running). That is exactly the $O(T_\infty)$ term:
idle time is tied to the span, not to the amount of work.
:::

:::warning Common mistakes
1. **"Benign" data races.** Any unsynchronised conflicting access in C or C++ is undefined
   behaviour, even a flag or a statistics counter. Use an atomic, even a relaxed one.
2. **Locking inside the inner loop.** A mutex per element serialises the loop and adds
   overhead. Privatise and combine once.
3. **Forgetting that atomics are not free.** An atomic on a shared location still moves the
   cache line on every update. Use them for occasional updates, not for every element.
4. **False sharing in per-thread arrays.** `partial[thread_id] += x[i]` inside the loop makes
   neighbouring threads fight over one line. Accumulate in a local variable, or pad.
5. **Check-then-act with atomics.** `if (atomic_load(&x) < v) atomic_store(&x, v);` is two
   atomic operations with a gap between them; another thread can act in the gap. Use a CAS
   loop for compound updates.
6. **Using `volatile` as synchronisation.** In C, `volatile` prevents some compiler
   optimisations but gives no atomicity and no ordering between threads. (Java's `volatile`
   is different.)
:::

:::quiz Quick check
- q: "Which pairs of accesses from two threads, with no synchronisation between them, form a data race? Select all that apply."
  type: multi
  options: ["Both threads read `x`", "One thread writes `x`, the other reads `x`", "Both threads write `x` with `atomic_store`", "Each thread writes its own element of an array: `a[0]` and `a[1]`", "Both threads write `x` with ordinary assignments"]
  answer: [B, E]
  solution: |
    1. A data race needs two conflicting accesses (same location, at least one write), at least one of them non-atomic, not ordered by synchronisation.
    2. A: two reads do not conflict. No race.
    3. B: a write and a read of the same location, both ordinary: a race.
    4. C: both accesses are atomic, so by definition no data race (the result may still depend on timing).
    5. D: different locations, so no conflict. (It may cause false sharing, a performance issue, but it is not a race.)
    6. E: two ordinary writes to the same location: a race.
    7. So **B and E**.
- q: "Four threads each run `atomic_fetch_add(&x, 1)` 1,000 times, starting from `x = 0`. What is `x` after all threads are joined?"
  options: ["Exactly 4,000", "Anything from 1,000 to 4,000", "Anything from 1 to 4,000", "Undefined behaviour"]
  answer: A
  solution: |
    1. Each `atomic_fetch_add` is one indivisible read-modify-write, so no update can be lost.
    2. There are 4,000 of them, so `x = 4000` exactly. So **A**.
    3. B and C describe non-atomic load/store increments. D would apply only to a data race, and atomic accesses do not race.
- q: "Why is the privatised sum so much faster than the atomic one?"
  options: ["Private variables use a faster kind of addition", "Each thread works in its own register and cache, with one shared write at the end, instead of moving a shared cache line on every update", "Atomics are implemented with mutexes", "The compiler removes the loop"]
  answer: B
  solution: |
    1. The atomic version updates one shared location 40 million times; the coherence protocol moves its cache line between cores on nearly every update, effectively serialising the threads.
    2. The private version touches shared memory once per thread; the loop runs from a register at full speed and can be vectorised. So **B**.
    3. A: the addition itself is the same. C: on x86 a fetch-and-add is a single `lock xadd` instruction, not a mutex. D: the compiler cannot remove the loop, since it must compute the sum of the array.
- q: "In work stealing, why does a thief take from the top (oldest end) of the victim's deque?"
  options: ["Because the top is always the smallest task", "Because in divide-and-conquer the oldest task is the biggest, so one steal gives the thief a lot of work", "Because the victim never uses the top", "To guarantee that tasks run in the order they were created"]
  answer: B
  solution: |
    1. A worker pushes subtasks as it splits; the earliest pushes are the halves split off near the root, which are the largest.
    2. Stealing one of those keeps the thief busy for a long time, so steals, and their synchronisation, are rare. So **B**.
    3. A is the opposite of the truth. C: the victim does eventually pop down to the top if nobody steals it. D: work stealing deliberately does not preserve creation order.
:::

## Exercises

:::exercise [easy] One counter per cache line
Write `padded_offsets(p, line=64, size=8)` returning the byte offsets of `p` counters of `size`
bytes, each starting its own cache line, and `lines_used(offsets, size=8, line=64)` returning the
set of cache-line numbers that the counters touch (a counter may straddle two lines).

```python starter
def padded_offsets(p, line=64, size=8):
    pass

def lines_used(offsets, size=8, line=64):
    pass
```

```python tests
assert padded_offsets(4) == [0, 64, 128, 192]
assert padded_offsets(3, line=128) == [0, 128, 256]
assert padded_offsets(2, line=64, size=100) == [0, 128], "a 100-byte counter needs two lines"
assert lines_used([0, 8, 16, 24]) == {0}
assert lines_used(padded_offsets(4)) == {0, 1, 2, 3}
assert lines_used([60]) == {0, 1}, "bytes 60..67 straddle lines 0 and 1"
```

:::solution
```python
def padded_offsets(p, line=64, size=8):
    stride = -(-size // line) * line        # round size up to a whole number of lines
    return [i * stride for i in range(p)]

def lines_used(offsets, size=8, line=64):
    used = set()
    for a in offsets:
        used.update(range(a // line, (a + size - 1) // line + 1))
    return used
```
The stride is the counter size rounded up to a multiple of the line size, `ceil(size / line) *
line`, written with the `-(-a // b)` ceiling trick. A counter occupies bytes `a` to
`a + size - 1`, so it touches every line from `a // line` to `(a + size - 1) // line`.
The last test shows why alignment matters: an unaligned 8-byte value can straddle two lines,
and an atomic operation on it may then be very slow or not atomic at all.
:::
:::

:::exercise [easy] Compare-and-swap
Implement `cas(mem, key, expected, new)` with the semantics of the hardware instruction (it
returns `True` and writes `new` if `mem[key] == expected`, otherwise returns `False` and changes
nothing), then use it to write `try_lock(mem)`, which acquires a spin lock stored in
`mem["lock"]` (0 free, 1 held) and returns whether it succeeded.

```python starter
def cas(mem, key, expected, new):
    pass

def try_lock(mem):
    pass
```

```python tests
m = {"x": 5}
assert cas(m, "x", 5, 7) is True and m["x"] == 7
assert cas(m, "x", 5, 9) is False and m["x"] == 7, "a failed CAS must not write"
L = {"lock": 0}
assert try_lock(L) is True and L["lock"] == 1
assert try_lock(L) is False and L["lock"] == 1
L["lock"] = 0
assert try_lock(L) is True
```

:::solution
```python
def cas(mem, key, expected, new):
    if mem[key] == expected:
        mem[key] = new
        return True
    return False

def try_lock(mem):
    return cas(mem, "lock", 0, 1)
```
A lock is acquired by changing it from free to held *atomically*: `cas(mem, "lock", 0, 1)`
succeeds for exactly one of several competing threads. A full spin lock just retries
`try_lock` in a loop. In real code, a thread that fails repeatedly should back off or sleep
rather than hammer the cache line.
:::
:::

:::exercise [medium] Lock-free maximum
Write a generator-thread `cas_max(v)` that returns a thread function updating `mem["x"]` to
`max(mem["x"], v)` with a CAS loop: read (one step), and if the value read is already at least
`v`, stop; otherwise try a CAS (one step) and retry on failure. Then write `racy_max(v)`, which
reads (one step) and, if smaller, plainly stores `v` (one step). The tests run every
interleaving with the explorer from the lesson (included in the starter).

```python starter
from collections import Counter

def explore(threads, init):
    results = Counter()
    def replay(schedule):
        mem = dict(init)
        gens = [f(mem) for f in threads]
        done = [False] * len(gens)
        for i in schedule:
            try:
                next(gens[i])
            except StopIteration:
                done[i] = True
        return mem, done
    def dfs(schedule):
        mem, done = replay(schedule)
        live = [i for i in range(len(threads)) if not done[i]]
        if not live:
            results[mem["x"]] += 1
            return
        for i in live:
            dfs(schedule + [i])
    dfs([])
    return results

def cas(mem, key, expected, new):
    if mem[key] == expected:
        mem[key] = new
        return True
    return False

def cas_max(v):
    def thread(mem):
        # your CAS loop here; yield after each atomic step
        yield
    return thread

def racy_max(v):
    def thread(mem):
        # read, yield, then store if smaller, yield
        yield
    return thread
```

```python tests
assert set(explore([cas_max(3), cas_max(8), cas_max(5)], {"x": 0})) == {8}
assert set(explore([cas_max(2), cas_max(1)], {"x": 4})) == {4}
assert 5 in set(explore([racy_max(8), racy_max(5)], {"x": 0})), "the racy version can lose the 8"
assert set(explore([racy_max(8), racy_max(5)], {"x": 0})) == {5, 8}
```

:::hint
`cas_max`: inside `while True:`, do `old = mem["x"]; yield`; then `if old >= v: return`;
then `if cas(mem, "x", old, v): yield; return`; otherwise `yield` and loop. The racy version can
lose: thread 8 reads 0, thread 5 reads 0, thread 8 stores 8, thread 5 stores 5.
:::

:::solution
```python
from collections import Counter

def explore(threads, init):
    results = Counter()
    def replay(schedule):
        mem = dict(init)
        gens = [f(mem) for f in threads]
        done = [False] * len(gens)
        for i in schedule:
            try:
                next(gens[i])
            except StopIteration:
                done[i] = True
        return mem, done
    def dfs(schedule):
        mem, done = replay(schedule)
        live = [i for i in range(len(threads)) if not done[i]]
        if not live:
            results[mem["x"]] += 1
            return
        for i in live:
            dfs(schedule + [i])
    dfs([])
    return results

def cas(mem, key, expected, new):
    if mem[key] == expected:
        mem[key] = new
        return True
    return False

def cas_max(v):
    def thread(mem):
        while True:
            old = mem["x"]; yield
            if old >= v:
                return                      # already big enough: nothing to do
            if cas(mem, "x", old, v):
                yield
                return
            yield                           # someone changed x: re-read and retry
    return thread

def racy_max(v):
    def thread(mem):
        old = mem["x"]; yield
        if old < v:
            mem["x"] = v
        yield
    return thread
```
The racy version is a check-then-act bug: the test `old < v` may be out of date by the time the
store happens, so a smaller value can overwrite a larger one. The CAS version makes the store
conditional on `x` still being the value that was tested; if not, it re-reads and decides
again. Note the early exit: if `x` is already large enough, no write happens at all, which also
avoids pulling the cache line into the modified state.
:::
:::

:::exercise [medium] Coherence traffic for any access pattern
Generalise the worked example. `writes` is a list of `(thread, byte_address)` pairs in the order
they happen. Write `coherence_transfers(writes, line=64)` returning the number of times a write
hits a line last written by a different thread. Then write `privatised(writes)` returning the
pattern you get if every thread instead accumulates privately and writes its own address once at
the end (one write per distinct thread, in order of each thread's first appearance).

```python starter
def coherence_transfers(writes, line=64):
    pass

def privatised(writes):
    pass
```

```python tests
w = [(0, 0), (1, 8), (0, 0), (1, 8)]
assert coherence_transfers(w) == 3
assert coherence_transfers([(0, 0), (1, 64), (0, 0), (1, 64)]) == 0
assert coherence_transfers([(0, 0), (0, 8), (0, 16)]) == 0, "one thread never conflicts with itself"
pattern = [(t, 8 * t) for _ in range(100) for t in range(4)]
assert coherence_transfers(pattern) == 399
assert privatised(pattern) == [(0, 0), (1, 8), (2, 16), (3, 24)]
assert coherence_transfers(privatised(pattern)) == 3
```

:::hint
Track `owner[line_number]`. A write costs a transfer if the line has an owner and that owner is
not the writer. For `privatised`, remember the last address each thread wrote and keep the
threads in first-appearance order (a dictionary preserves insertion order).
:::

:::solution
```python
def coherence_transfers(writes, line=64):
    owner = {}
    count = 0
    for t, addr in writes:
        ln = addr // line
        if ln in owner and owner[ln] != t:
            count += 1
        owner[ln] = t
    return count

def privatised(writes):
    last = {}
    for t, addr in writes:
        last[t] = addr
    return [(t, a) for t, a in last.items()]
```
Privatising turns 400 contended writes into 4 writes and 3 transfers, regardless of how many
iterations each thread does. Padding would bring the count to 0, but privatisation also cuts
the number of memory operations, which is why it wins even on a machine without false sharing.
:::
:::

:::exercise [hard] Work stealing with independent tasks
Simulate work stealing for a list of **independent** tasks (no splitting). `deques[w]` is the
initial list of task costs on worker `w` (bottom = end of the list). Each time step, every worker
in order `0, 1, ..., p-1`: if it has no current task, it pops the bottom of its own deque, or, if
that is empty, steals the **top** task of the victim with the most tasks in its deque (lowest
number on ties; a worker never steals from itself; stealing takes no extra time). Then a busy
worker does one unit of work. Return `(makespan, steals)`.

```python starter
from collections import deque

def steal_sim(deques):
    pass
```

```python tests
assert steal_sim([[1, 1, 1, 1], []]) == (2, 2), "worker 1 steals a task in each step; both finish at 2"
assert steal_sim([[3], [3]]) == (3, 0)
assert steal_sim([[5, 1, 1, 1, 1, 1], [], []]) == (5, 3)
assert steal_sim([[2] * 12, [], [], []]) == (6, 9), "12 tasks of 2 spread over 4 workers: each thief steals 3"
assert steal_sim([[]]) == (0, 0)
```

:::hint
Keep `busy[w]`, the units left on worker `w`'s current task. Loop while any deque is non-empty or
any worker is busy. Inside one step, handle the workers in order; a task stolen earlier in the
step is already gone when a later worker looks. Pick the victim with
`max(candidates, key=lambda v: (len(dq[v]), -v))`.
:::

:::solution
```python
from collections import deque

def steal_sim(deques):
    dq = [deque(d) for d in deques]
    p = len(dq)
    busy = [0] * p
    t = steals = 0
    while any(dq) or any(busy):
        for w in range(p):
            if busy[w] == 0:
                if dq[w]:
                    busy[w] = dq[w].pop()                     # own bottom
                else:
                    victims = [v for v in range(p) if v != w and dq[v]]
                    if victims:
                        v = max(victims, key=lambda v: (len(dq[v]), -v))
                        busy[w] = dq[v].popleft()             # victim's top
                        steals += 1
            if busy[w] > 0:
                busy[w] -= 1
        t += 1
    return t, steals
```
In the third test the expensive task is at the *top* of worker 0's deque (index 0), so worker 0
starts with the cheap tasks at the bottom while workers 1 and 2 steal from the top: worker 1
steals the 5 immediately and the rest is shared out. The makespan of 5 is optimal, since no
schedule can beat the longest task. Real schedulers choose victims at random rather than by
looking at every deque, because inspecting all deques would itself be a contention point;
random choice gives the same bound in expectation.
:::
:::

:::exercise [hard] A privatised parallel histogram
Histograms are a classic contention problem: many threads incrementing a few shared bins.
Write `parallel_histogram(data, nbins, p)` that splits `data` (integers in `0..nbins-1`) into
`p` contiguous blocks, builds one private histogram per block with `np.bincount`, then combines
the private histograms **pairwise in a tree** (round 1 adds histogram 1 into 0, 3 into 2, ...;
round 2 adds 2 into 0, 6 into 4, ...). Return `(histogram, rounds)`.

```python starter
import numpy as np

def parallel_histogram(data, nbins, p):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
data = rng.integers(0, 10, size=10_000)
for p in [1, 2, 3, 4, 7, 8, 16]:
    h, r = parallel_histogram(data, 10, p)
    assert np.array_equal(h, np.bincount(data, minlength=10)), p
    assert r == int(np.ceil(np.log2(p))), (p, r)
h, r = parallel_histogram(np.array([2, 2, 2]), 4, 5)
assert list(h) == [0, 0, 3, 0], "empty blocks contribute zeros"
```

:::hint
`np.array_split(data, p)` makes `p` nearly equal blocks (some may be empty). Use
`np.bincount(block, minlength=nbins)` for each. For the tree, use a stride `s = 1, 2, 4, ...`:
in each round, for every `i` that is a multiple of `2s`, add `hist[i + s]` into `hist[i]` if it
exists.
:::

:::solution
```python
import numpy as np

def parallel_histogram(data, nbins, p):
    blocks = np.array_split(np.asarray(data), p)
    hist = [np.bincount(b, minlength=nbins) for b in blocks]   # private: no sharing
    rounds = 0
    s = 1
    while s < p:
        for i in range(0, p, 2 * s):
            if i + s < p:
                hist[i] = hist[i] + hist[i + s]                # independent pairs: parallel
        s *= 2
        rounds += 1
    return hist[0], rounds
```
Every thread builds its own histogram with no synchronisation at all, and the combining takes
$\lceil \log_2 p \rceil$ rounds, each of which adds independent pairs and could itself run in
parallel. This is a **tree reduction** over arrays, exactly what OpenMP's array reductions and
MPI's `MPI_Reduce` do. The cost: $p$ copies of the histogram. For a million bins and 64 threads,
that memory (and the combine time) can outweigh the contention it avoids, and GPU codes
often privatise per block in fast shared memory instead (lesson 6).
:::
:::

:::summary
- A **data race** is two conflicting accesses (same location, one a write), at least one non-atomic, not ordered by synchronisation. In C and C++ it is **undefined behaviour**.
- Three fixes for a shared update: a **mutex** (correct but serialising), an **atomic** read-modify-write such as `atomic_fetch_add` (faster, still contended), and **privatisation** plus a final **reduction** (fastest by far). Synchronise as rarely as possible.
- **Compare-and-swap** builds any single-word atomic update as a retry loop; such **lock-free** code cannot deadlock but must watch for the **ABA problem**. Release/acquire atomics publish data safely between threads.
- Shared cache lines move between cores on every write: **contention**. Different variables in one 64-byte line cause **false sharing**; fix it by padding or, better, privatising.
- **Thread pools** run **tasks**; **work stealing** (own deque bottom, steal from a random victim's top) balances fork-join programs in expected time $T_1/p + O(T_\infty)$.
:::
