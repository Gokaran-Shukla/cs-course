---
title: "Locks, condition variables and semaphores"
minutes: 95
objectives:
  - "Protect a critical section with a lock, and explain how locks are built from atomic hardware instructions"
  - "Use condition variables correctly: wait in a `while` loop, holding the lock"
  - "Write a correct bounded buffer with locks and condition variables, and with semaphores"
  - "Explain the four conditions for deadlock and prevent it with a lock order"
---

The previous lesson ended with two threads that each added 1 to a counter a million times
and usually got the wrong answer. Add two lines, `pthread_mutex_lock(&m);` before the
increment and `pthread_mutex_unlock(&m);` after it, and the program prints 2,000,000 every
single time, on any machine, under any schedule. How can two function calls make a
three-instruction sequence behave as one indivisible step, when the hardware can still
interrupt between any two instructions? And once threads can exclude each other, how do
they *wait* for each other: a consumer for data, a parent for its child? This lesson builds
the three tools every concurrent program is made of, shows the classic ways each is
misused, and ends with the bug that appears once you have locks: deadlock.

## Locks

A **lock** (also called a **mutex**, for *mutual exclusion*) is a variable with two
operations. `lock` (or acquire) waits until no other thread holds the lock, then takes it;
`unlock` (or release) gives it up. If every thread acquires the same lock before entering a
critical section and releases it afterwards, at most one thread can be inside at a time.

```c
#include <stdio.h>
#include <pthread.h>

static int counter = 0;
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;

void *worker(void *arg) {
    for (int i = 0; i < 1000000; i++) {
        pthread_mutex_lock(&m);      /* enter the critical section */
        counter = counter + 1;
        pthread_mutex_unlock(&m);    /* leave it */
    }
    return NULL;
}

int main(void) {
    pthread_t p1, p2;
    pthread_create(&p1, NULL, worker, NULL);
    pthread_create(&p2, NULL, worker, NULL);
    pthread_join(p1, NULL);
    pthread_join(p2, NULL);
    printf("counter = %d\n", counter);
    return 0;
}
```

```text
$ gcc -pthread -o count_locked count_locked.c && ./count_locked
counter = 2000000
```

The lock does not stop interrupts. Thread 1 can still be descheduled between its load and
its store. But if thread 2 then tries to enter, `pthread_mutex_lock` makes it wait, so it
cannot touch `counter` until thread 1 finishes and unlocks. From every other thread's point
of view, the critical section happens atomically.

A good lock must give:

1. **Mutual exclusion**: never two holders at once (the whole point).
2. **Progress**: if the lock is free and threads want it, one of them gets it; no
   **deadlock** inside the lock itself.
3. **Fairness**: a thread that waits eventually gets the lock; no **starvation**.
4. **Performance**: little overhead when uncontended, and sensible behaviour when many
   threads compete.

Lock **granularity** is a design choice. One big lock around a whole data structure (a
**coarse-grained** lock) is simple and safe. Separate locks for separate parts (one per
hash-table bucket, say: **fine-grained** locking) let more threads work at once, but are
harder to get right. Early Linux had one "big kernel lock" for the entire kernel, and it took
years to break up.

## Building a lock

How would you implement `lock` yourself? Three attempts.

**Attempt 1: turn off interrupts.** On a single-core machine, a thread cannot be
interrupted if interrupts are disabled, so disabling them on entry and enabling them on
exit gives mutual exclusion. This is used *inside* the kernel for very short sections, but
it fails as a general lock: it is a privileged operation (a user program that disabled
interrupts and looped forever would own the machine, the very thing lesson 1's timer was
for); it does nothing on a multicore machine, where the other thread runs on another core;
and interrupts lost while disabled (a disk finishing, say) can cause trouble.

**Attempt 2: a flag in memory.** Let `flag = 0` mean free. To lock: wait while `flag` is
1, then set it to 1. To unlock: set it to 0.

```c
void lock(int *flag)   { while (*flag == 1) ; /* spin */  *flag = 1; }
void unlock(int *flag) { *flag = 0; }
```

This is the check-then-act bug from the last lesson, in the lock itself. The model below
shows it. Each thread is a generator; a `yield` ends one atomic step; a thread may also
yield a function meaning "I am asleep until this returns True". The runner picks a random
ready thread at every step, so each **seed** gives a different interleaving, and a counter
`inside` catches two threads in the critical section at once.

```python run
import random

def run(threads, seed=0, max_steps=100000):
    """threads: {name: generator}. A thread yields None after each atomic step, or a
    function that returns True when it may continue (until then it sleeps)."""
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def flag_lock(lock):
    while lock["flag"] == 1:      # test ...
        yield                     # spin
    yield                         # <- another thread can run between test and set
    lock["flag"] = 1              # ... then set

def test_and_set(lock):
    """The hardware does these two lines as ONE atomic instruction."""
    old = lock["flag"]
    lock["flag"] = 1
    return old

def tas_lock(lock):
    while test_and_set(lock) == 1:
        yield                     # spin until test_and_set returns 0

def worker(acquire, lock, shared):
    for _ in range(3):
        yield from acquire(lock)
        shared["inside"] += 1
        shared["worst"] = max(shared["worst"], shared["inside"])
        yield                     # do some work inside the critical section
        shared["inside"] -= 1
        lock["flag"] = 0          # unlock
        yield

for name, acquire in [("flag lock", flag_lock), ("test-and-set lock", tas_lock)]:
    broken = 0
    for seed in range(500):
        lock, shared = {"flag": 0}, {"inside": 0, "worst": 0}
        run({"T1": worker(acquire, lock, shared), "T2": worker(acquire, lock, shared)}, seed)
        broken += shared["worst"] > 1
    print(f"{name:18}: mutual exclusion broken in {broken} of 500 schedules")
```

**Attempt 3: help from the hardware.** The flag lock fails because testing the flag and
setting it are two steps. Every modern CPU provides an instruction that does both
**atomically**. **Test-and-set** writes 1 to a memory word and returns the old value, in
one indivisible action. If it returns 0, the lock was free and you now hold it; if it
returns 1, someone else holds it and you try again. A lock that loops like this is a
**spin lock**. As the model shows, it never lets two threads in.

Other atomic instructions do the same job. **Compare-and-swap** (CAS) sets a word to a new
value only if it still holds an expected old value, and reports whether it did; x86 calls it
`cmpxchg`. RISC-V, which you met in sys-240, offers atomic memory operations such as
`amoswap.w` (swap a register with memory: test-and-set is `amoswap` of the value 1) and the
pair **load-reserved / store-conditional** (`lr.w`/`sc.w`), where the store fails if any
other core wrote the word in between. **Fetch-and-add** atomically adds to a word and
returns its old value; it gives a **ticket lock**, which is fair:

```c
typedef struct { int ticket; int turn; } ticket_lock_t;

void lock(ticket_lock_t *l) {
    int my = fetch_and_add(&l->ticket, 1);   /* take a number */
    while (l->turn != my) ;                  /* wait until it is called */
}
void unlock(ticket_lock_t *l) { l->turn = l->turn + 1; }
```

Like the queue at a deli counter, threads are served strictly in the order they arrived,
so nobody starves, which a plain spin lock does not promise.

**Spinning versus sleeping.** A spinning thread burns CPU doing nothing useful. On one core
it is worse: if the lock holder has been descheduled, the spinner wastes its entire time
slice, since the holder cannot release the lock until it runs again. So real locks
**sleep**: a thread that fails to get the lock asks the kernel to block it, and `unlock`
wakes one sleeper. On Linux, `pthread_mutex_lock` uses a **futex** ("fast userspace mutex"):
when the lock is free, taking it is a single atomic instruction with no system call; only
when there is contention does the thread make a `futex` system call to sleep. Many locks are
**two-phase**: spin briefly (the holder may be about to release), then sleep.

## Condition variables

Locks solve atomicity. The other kind of bug, the order violation, needs a way to **wait
until something is true**: a parent waiting for a child thread to finish, a consumer
waiting for data. Spinning on a shared flag works but wastes the CPU and is easy to get
wrong. A **condition variable** (CV) is a queue that threads can sleep on until another
thread signals them. It has two main operations:

* `pthread_cond_wait(&cv, &m)`: the caller must hold lock `m`. Atomically **release** `m`
  and go to sleep on `cv`; when woken, **re-acquire** `m` before returning.
* `pthread_cond_signal(&cv)`: wake one thread sleeping on `cv` (if any).
  `pthread_cond_broadcast(&cv)` wakes them all.

A CV holds no state of its own. The thing waited for lives in an ordinary shared variable
protected by the lock, here `done`:

```c
static int done = 0;
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t  c = PTHREAD_COND_INITIALIZER;

void *child(void *arg) {
    printf("child\n");
    pthread_mutex_lock(&m);
    done = 1;                         /* change the state ...      */
    pthread_cond_signal(&c);          /* ... then tell any waiter  */
    pthread_mutex_unlock(&m);
    return NULL;
}

int main(void) {
    pthread_t p;
    pthread_create(&p, NULL, child, NULL);
    pthread_mutex_lock(&m);
    while (done == 0)                 /* check the state, in a loop */
        pthread_cond_wait(&c, &m);    /* release m, sleep, re-acquire m */
    pthread_mutex_unlock(&m);
    printf("parent: child has finished\n");
    return 0;
}
```

```text
child
parent: child has finished
```

Both pieces matter. Without `done`, if the child signalled *before* the parent waited, the
signal would wake nobody and the parent would then sleep forever: a CV does not remember
signals. Without the lock, the parent could check `done == 0`, be interrupted, the child set
`done` and signal, and then the parent sleep forever: the check-then-act race again. Holding
the lock while checking, and having `wait` release it atomically, closes that gap.

Why `while` and not `if`? Because almost every real system uses **Mesa semantics** (from the
Mesa language of Xerox PARC, 1980): a signal is only a **hint** that the state may have
changed. Between the signal and the moment the woken thread re-acquires the lock, another
thread may run and change the state back. POSIX also allows **spurious wakeups**, where
`wait` returns although nobody signalled. So **always re-check the condition in a `while`
loop after waking.** The rarely used alternative, **Hoare semantics**, hands the lock
directly to the woken thread so the condition is guaranteed, but it is harder to implement.

## The producer-consumer problem

The classic use of locks and CVs is the **bounded buffer**: **producer** threads put items
into a fixed-size buffer and **consumer** threads take them out. It is everywhere. A pipe
`ls | wc` is a bounded buffer in the kernel between two processes; a web server hands
connections from an accepting thread to worker threads through one. A producer must wait
when the buffer is **full**, a consumer when it is **empty**.

Here is a correct version in C. It uses **two** condition variables, one for each thing a
thread may wait for, and `while` loops around every wait.

```c
#define MAX 10
int buffer[MAX], fill_i = 0, use_i = 0, count = 0;
pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
pthread_cond_t  empty = PTHREAD_COND_INITIALIZER;   /* "there is space"  */
pthread_cond_t  fill  = PTHREAD_COND_INITIALIZER;   /* "there is data"   */

void put(int value) {
    pthread_mutex_lock(&m);
    while (count == MAX)
        pthread_cond_wait(&empty, &m);
    buffer[fill_i] = value;
    fill_i = (fill_i + 1) % MAX;        /* circular buffer */
    count++;
    pthread_cond_signal(&fill);         /* wake a consumer */
    pthread_mutex_unlock(&m);
}

int get(void) {
    pthread_mutex_lock(&m);
    while (count == 0)
        pthread_cond_wait(&fill, &m);
    int value = buffer[use_i];
    use_i = (use_i + 1) % MAX;
    count--;
    pthread_cond_signal(&empty);        /* wake a producer */
    pthread_mutex_unlock(&m);
    return value;
}
```

It looks simple, but each detail is there because the obvious simpler version fails. The
model below implements lock, CV `wait` and `signal`, and runs one producer and two
consumers with a buffer of size 1, over 300 random schedules. The first version uses one CV
and `if`; the second uses one CV and `while`.

```python run
import random
from collections import Counter

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None     # sleep until the lock is free
    lock["owner"] = me                          # check and take in one atomic step

def release(lock):
    lock["owner"] = None

def wait(cv, lock, me):
    cv.append(me)                               # join the CV's queue and
    release(lock)                               # release the lock, atomically
    yield lambda: me not in cv                  # sleep until signalled
    yield from acquire(lock, me)                # re-acquire before returning

def signal(cv):
    if cv:
        cv.pop(0)                               # wake the longest sleeper

def producer(me, buf, lock, cv, items, loop):
    for item in items:
        yield from acquire(lock, me)
        while len(buf["q"]) == buf["cap"]:
            yield from wait(cv, lock, me)
            if not loop:
                break                           # behaves like `if`
        buf["q"].append(item)
        signal(cv)
        release(lock)
        yield

def consumer(me, buf, lock, cv, n, loop):
    for _ in range(n):
        yield from acquire(lock, me)
        while len(buf["q"]) == 0:
            yield from wait(cv, lock, me)
            if not loop:
                break
        if buf["q"]:
            buf["q"].pop(0)
        else:
            buf["bug"] = True                   # tried to take from an empty buffer
        signal(cv)
        release(lock)
        yield

for loop in [False, True]:
    results = Counter()
    for seed in range(300):
        buf, lock, cv = {"q": [], "cap": 1, "bug": False}, {"owner": None}, []
        r = run({"P": producer("P", buf, lock, cv, range(6), loop),
                 "C1": consumer("C1", buf, lock, cv, 3, loop),
                 "C2": consumer("C2", buf, lock, cv, 3, loop)}, seed)
        results["took from empty buffer" if buf["bug"] else r] += 1
    print("one CV with", "while:" if loop else "if:   ", dict(results))
```

Both versions fail, in different ways.

:::example Why `if` breaks the buffer
**Problem.** With one producer P, two consumers C1 and C2, a buffer of size 1 and `if`
instead of `while`, find a schedule in which a consumer takes from an empty buffer.

**Plan.** We need a consumer to be woken when the buffer has data, but another consumer to
take that data before the woken one re-acquires the lock.

**Solution.**

1. C1 locks, sees the buffer empty, and waits (releasing the lock). C1 is asleep.
2. P locks, puts an item (the buffer is now full), signals, which marks C1 ready, and
   unlocks. C1 is ready but has not run yet.
3. C2 runs first: it locks, sees one item, takes it, and unlocks. The buffer is empty.
4. C1 finally runs. It re-acquires the lock inside `wait` and returns. With `if`, it does
   not re-check; it takes from the empty buffer.

**Check.** Mesa semantics allowed C2 to "sneak in" between the signal and C1's return. With
`while`, C1 would re-check, see the buffer empty, and wait again. That is the whole reason
for the rule "always wait in a `while` loop".
:::

The `while` version is safe but can **deadlock**: all three threads end up asleep. With one
CV, a consumer that empties the buffer may signal the *other consumer* instead of the
producer. That consumer re-checks, finds the buffer empty and sleeps; nobody is left awake
to wake the producer. The fix is the C code above: one CV for "there is space", on which
only producers wait, and one for "there is data", on which only consumers wait, so a signal
always reaches a thread of the right kind. (Another fix is `broadcast`, which wakes
everyone and lets each re-check, at the cost of waking threads needlessly.)

## Semaphores

Edsger Dijkstra introduced the **semaphore** in the 1960s as a single primitive that does
the jobs of both locks and condition variables. A semaphore is an integer with two atomic
operations. In POSIX:

* `sem_wait(&s)` (Dijkstra's **P**): decrement the value; if it is now negative, sleep.
* `sem_post(&s)` (Dijkstra's **V**): increment the value; if any thread is sleeping on
  `s`, wake one.

When the value is negative, its magnitude is the number of sleeping threads. The initial
value decides what the semaphore means:

| Initial value | Use | Pattern |
|---|---|---|
| 1 | a lock (a **binary semaphore**) | `sem_wait` before the critical section, `sem_post` after |
| 0 | ordering: wait for an event | the waiter calls `sem_wait`; the thread that makes the event happen calls `sem_post` |
| $N$ | counting $N$ resources | each user takes one with `sem_wait`, returns it with `sem_post` |

For ordering, the parent-waits-for-child example becomes two lines: the parent does
`sem_wait(&s)` with `s` starting at 0, the child does `sem_post(&s)`. If the child posts
first, the value becomes 1 and the parent's later wait passes straight through: unlike a
CV, a semaphore **remembers** posts.

The bounded buffer with semaphores uses all three patterns: `empty` counts free slots
(starting at the buffer size), `full` counts items (starting at 0), and `mutex` (starting at
1) protects the buffer's indices.

```c
sem_t empty, full, mutex;
/* sem_init(&empty, 0, MAX); sem_init(&full, 0, 0); sem_init(&mutex, 0, 1); */

void put(int value) {
    sem_wait(&empty);         /* wait for a free slot   */
    sem_wait(&mutex);
    /* ... store value, advance fill_i ... */
    sem_post(&mutex);
    sem_post(&full);          /* one more item          */
}

int get(void) {
    sem_wait(&full);          /* wait for an item       */
    sem_wait(&mutex);
    /* ... read value, advance use_i ... */
    sem_post(&mutex);
    sem_post(&empty);         /* one more free slot     */
    return value;
}
```

:::example The order of the waits matters
**Problem.** A programmer "simplifies" `get` to take `mutex` first and then wait on
`full`, reasoning that the lock should cover everything. Show that this can deadlock, and
check it with the model.

**Plan.** Find a state in which each thread waits for something only the other can provide.

**Solution.**

1. The buffer is empty. The consumer calls `sem_wait(&mutex)` and gets it (mutex: 1 to 0).
2. It calls `sem_wait(&full)`: full is 0, so it sleeps **while holding the mutex**.
3. The producer calls `sem_wait(&empty)` (fine, there is space) and then
   `sem_wait(&mutex)`: the mutex is held by the sleeping consumer, so the producer sleeps.
4. The consumer waits for the producer to post `full`; the producer waits for the consumer to
   post `mutex`. Neither can ever proceed: **deadlock**.

**Check.** The model's semaphores below run the correct and the "simplified" order over 300
schedules each.
:::

```python run
import random
from collections import Counter

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def sem_wait(s):
    while s["v"] <= 0:
        yield lambda: s["v"] > 0      # sleep until a post makes progress possible
    s["v"] -= 1

def sem_post(s):
    s["v"] += 1

def producer(buf, empty, full, mutex, items, wrong):
    for item in items:
        if wrong:
            yield from sem_wait(mutex); yield; yield from sem_wait(empty)
        else:
            yield from sem_wait(empty); yield; yield from sem_wait(mutex)
        buf.append(item); yield
        sem_post(mutex); sem_post(full); yield

def consumer(buf, empty, full, mutex, n, wrong):
    for _ in range(n):
        if wrong:
            yield from sem_wait(mutex); yield; yield from sem_wait(full)
        else:
            yield from sem_wait(full); yield; yield from sem_wait(mutex)
        buf.pop(0); yield
        sem_post(mutex); sem_post(empty); yield

for wrong in [False, True]:
    results = Counter()
    for seed in range(300):
        buf, empty, full, mutex = [], {"v": 2}, {"v": 0}, {"v": 1}
        results[run({"P": producer(buf, empty, full, mutex, range(8), wrong),
                     "C": consumer(buf, empty, full, mutex, 8, wrong)}, seed)] += 1
    print("mutex taken first:" if wrong else "mutex taken last: ", dict(results))
```

(This model's semaphore never goes below 0; it keeps sleepers in the runner instead. The
behaviour is the same as Dijkstra's version.) The rule: **never sleep while holding a lock
that the thread who will wake you needs.**

Semaphores are powerful and compact, but because one primitive plays several roles, code
using them can be harder to read than code with locks and condition variables. Many
modern guides prefer locks and CVs and reach for semaphores when counting is natural.

## Deadlock

A **deadlock** is a state in which a set of threads each wait for something held by
another thread of the set, so none can proceed. The simplest one needs just two threads and
two locks taken in opposite orders:

```c
/* thread 1 */                    /* thread 2 */
pthread_mutex_lock(&A);           pthread_mutex_lock(&B);
pthread_mutex_lock(&B);           pthread_mutex_lock(&A);
```

If thread 1 gets A and thread 2 gets B before either takes its second lock, each waits
forever for the other. Edward Coffman and colleagues (1971) showed that a deadlock needs
**all four** of these conditions:

1. **Mutual exclusion**: threads claim exclusive control of resources (such as locks).
2. **Hold-and-wait**: a thread holds some resources while waiting for others.
3. **No preemption**: a resource cannot be taken away from the thread holding it.
4. **Circular wait**: there is a cycle of threads, each waiting for a resource held by the next.

Break any one and deadlock is impossible. The most practical target is circular wait:
impose a **lock order**, a fixed global order on all locks, and always acquire locks in that
order. Then a cycle cannot form: a thread waiting for a lock always holds only locks
earlier in the order. A common trick when the locks are not known in advance (say, moving
money between two accounts) is to order them by memory address or by ID. The Linux kernel
documents its lock orders in comments, and has a tool, `lockdep`, that checks them at run
time.

```python run
import random
from collections import Counter

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None
    lock["owner"] = me

def transfer(me, first, second):
    yield from acquire(first, me); yield
    yield from acquire(second, me); yield
    second["owner"] = None
    first["owner"] = None

def ordered(x, y):
    return (x, y) if x["id"] < y["id"] else (y, x)    # global order: by id

for label in ["opposite orders", "global lock order"]:
    results = Counter()
    for seed in range(300):
        A, B = {"id": 1, "owner": None}, {"id": 2, "owner": None}
        if label == "opposite orders":
            t1, t2 = transfer("T1", A, B), transfer("T2", B, A)
        else:
            t1, t2 = transfer("T1", *ordered(A, B)), transfer("T2", *ordered(B, A))
        results[run({"T1": t1, "T2": t2}, seed)] += 1
    print(f"{label:17}: {dict(results)}")
```

Other approaches attack the other conditions: take all locks at once under one big lock
(no hold-and-wait, less concurrency), or use `pthread_mutex_trylock`, which fails instead of
waiting, and back off by releasing everything and retrying (preemption, but threads can then
**livelock**, endlessly retrying in step). Databases instead **detect** deadlocks: they
look for cycles in a waits-for graph and abort one transaction.

:::warning Common mistakes
1. **Forgetting to unlock on an early return or error path.** Every path out of a critical
   section must release the lock.
2. **Protecting a variable with a lock in one place but not another.** A lock only helps if
   *every* access to the shared data takes it. One unlocked read is a race.
3. **Waiting with `if` instead of `while`.** Mesa semantics and spurious wakeups mean the
   condition may be false when `wait` returns.
4. **Signalling without changing state, or changing state without the lock.** A CV has no
   memory; the condition lives in a variable that must be read and written under the lock.
5. **Using one condition variable for two different conditions** (space and data) and then
   calling `signal`, which may wake the wrong kind of thread.
6. **Sleeping while holding a lock** the waker needs, as in the semaphore buffer with the
   waits in the wrong order.
7. **Taking locks in inconsistent orders** in different parts of a program: a deadlock
   waiting for the right timing.
:::

:::quiz Quick check
- q: "Why can't a lock be built correctly from ordinary loads and stores of a flag, as in `while (flag == 1); flag = 1;`?"
  options: ["Loads are too slow", "Two threads can both see the flag as 0 before either sets it", "The flag must be a pointer", "It works on one core but not on many"]
  answer: B
  solution: |
    1. The test (`flag == 1`) and the set (`flag = 1`) are separate steps.
    2. Thread 1 can see 0 and be interrupted; thread 2 can then also see 0 and set it; thread 1 resumes and sets it too. Both are inside: **B**.
    3. A is irrelevant to correctness. C is nonsense. D is wrong: a timer interrupt on a single core is enough to cause the interleaving. (There are correct software-only algorithms, such as Peterson's, but they need more than one flag, and on modern CPUs also memory barriers.)
- q: "A consumer has been woken from `pthread_cond_wait`. What can it assume about the buffer?"
  options: ["The buffer is not empty", "It holds the lock, and must check the buffer again", "It does not hold the lock yet", "The producer is now asleep"]
  answer: B
  solution: |
    1. `pthread_cond_wait` re-acquires the lock before returning, so the thread holds the lock (C is wrong).
    2. Under Mesa semantics the signal was only a hint, another consumer may have emptied the buffer in between, and spurious wakeups are allowed. So A is not guaranteed and it must re-check in a `while` loop: **B**.
    3. Nothing is known about the producer's state (D).
- q: "What initial value should a semaphore have to make thread B wait until thread A has finished some step (A posts, B waits)?"
  options: ["`0`", "`1`", "`-1`", "The number of threads"]
  answer: A
  solution: |
    1. With value 0, B's `sem_wait` decrements to -1 and sleeps until A posts.
    2. If A posts first, the value becomes 1 and B's later wait passes immediately: the post is remembered.
    3. So **0**. With 1 (B), B would not wait at all; -1 (C) would need two posts; D is the counting pattern for resources.
- q: "Which changes make deadlock impossible in a program whose threads each take two locks? Select all that apply."
  type: multi
  options: ["All threads acquire locks in the same global order", "Use spin locks instead of sleeping locks", "Acquire both locks while holding a single global lock, so they are taken together", "Add `printf` calls between the two acquisitions"]
  answer: [A, C]
  solution: |
    1. A global order (A) removes circular wait: no cycle can form.
    2. Taking both under one global lock (C) makes acquiring the pair atomic, removing hold-and-wait between threads competing for the pair (as long as every thread takes the pair the same way).
    3. Spin locks (B) still wait forever, just more expensively: a spinning deadlock is still a deadlock.
    4. `printf` (D) changes timing, which may hide the deadlock but cannot remove it.
    5. So **A and C**.
:::

## Exercises

:::exercise [easy] Dijkstra's semaphore
Simulate one semaphore with Dijkstra's semantics. Write `semaphore(value, ops)`: `ops` is a
list of `("wait", name)` and `("post", name)`. A wait decrements the value and, if it is now
negative, puts `name` at the back of the sleep queue. A post increments the value and, if
the queue is not empty, wakes (removes) the thread at the front. Return
`(value, sleeping)` at the end, where `sleeping` is the queue as a list.

```python starter
def semaphore(value, ops):
    # your code here
    pass
```

```python tests
assert semaphore(1, [("wait", "A")]) == (0, []), "a binary semaphore used as a lock"
assert semaphore(1, [("wait", "A"), ("wait", "B")]) == (-1, ["B"])
assert semaphore(1, [("wait", "A"), ("wait", "B"), ("post", "A")]) == (0, []), "B is woken"
assert semaphore(0, [("post", "A"), ("wait", "B")]) == (0, []), "posts are remembered"
assert semaphore(0, [("wait", "B"), ("wait", "C"), ("post", "A")]) == (-1, ["C"])
assert semaphore(2, [("wait", "A"), ("wait", "B"), ("wait", "C"), ("wait", "D")]) == (-2, ["C", "D"])
```

:::solution
```python
def semaphore(value, ops):
    sleeping = []
    for op, name in ops:
        if op == "wait":
            value -= 1
            if value < 0:
                sleeping.append(name)
        else:
            value += 1
            if sleeping:
                sleeping.pop(0)
    return (value, sleeping)
```
The invariant to notice: whenever the value is negative, `-value` equals the number of
sleeping threads. With an initial value of 2 (two resources), the first two waits succeed
and the next two sleep. In the fourth test the post happens first, so the value is 1 when B
waits and B passes straight through.
:::
:::

:::exercise [easy] Fix the counter
The model below has two threads each incrementing `x` three times, with a gap between the
load and the store. Add the lock so that the final value is always 6. Use
`yield from acquire(lock, me)` and `release(lock)`.

```python starter
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None
    lock["owner"] = me

def release(lock):
    lock["owner"] = None

def worker(me, shared, lock):
    for _ in range(3):
        r = shared["x"]
        yield
        shared["x"] = r + 1
        yield
```

```python tests
for seed in range(300):
    shared, lock = {"x": 0}, {"owner": None}
    result = run({"A": worker("A", shared, lock), "B": worker("B", shared, lock)}, seed)
    assert result == "ok", f"seed {seed}: {result}"
    assert shared["x"] == 6, f"seed {seed}: lost an update, x = {shared['x']}"
```

:::solution
```python
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None
    lock["owner"] = me

def release(lock):
    lock["owner"] = None

def worker(me, shared, lock):
    for _ in range(3):
        yield from acquire(lock, me)
        r = shared["x"]
        yield
        shared["x"] = r + 1
        release(lock)
        yield
```
The lock must cover **both** the load and the store: the critical section is the whole
read-modify-write. Releasing between them (or locking only the store) would leave the gap in
which the other thread loads a stale value. The `yield` after `release` lets the other thread
run between iterations; it is outside the critical section.
:::
:::

:::exercise [medium] A correct bounded buffer
Using the model's lock and CVs, write `put(buf, lock, space, data, me, item)` and
`get(buf, lock, space, data, me)` (a generator that **returns** the item, used as
`x = yield from get(...)`). `buf["q"]` is a list and `buf["cap"]` its capacity. Use two CVs:
`space` (producers wait here) and `data` (consumers wait here). The tests run two producers
and two consumers with capacity 2 over 300 schedules and check that every item is consumed
exactly once, that the buffer never overflows, and that nothing deadlocks.

```python starter
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None
    lock["owner"] = me

def release(lock):
    lock["owner"] = None

def wait(cv, lock, me):
    cv.append(me)
    release(lock)
    yield lambda: me not in cv
    yield from acquire(lock, me)

def signal(cv):
    if cv:
        cv.pop(0)

def put(buf, lock, space, data, me, item):
    # your code here
    yield

def get(buf, lock, space, data, me):
    # your code here
    yield
```

```python tests
def producer(me, buf, lock, space, data, items):
    for item in items:
        yield from put(buf, lock, space, data, me, item)
        assert len(buf["q"]) <= buf["cap"], "buffer overflow"
        yield

def consumer(me, buf, lock, space, data, n, got):
    for _ in range(n):
        x = yield from get(buf, lock, space, data, me)
        got.append(x)
        yield

for seed in range(300):
    buf, lock, space, data, got = {"q": [], "cap": 2}, {"owner": None}, [], [], []
    r = run({"P1": producer("P1", buf, lock, space, data, range(0, 5)),
             "P2": producer("P2", buf, lock, space, data, range(10, 15)),
             "C1": consumer("C1", buf, lock, space, data, 5, got),
             "C2": consumer("C2", buf, lock, space, data, 5, got)}, seed)
    assert r == "ok", f"seed {seed}: {r}"
    assert sorted(got) == [0, 1, 2, 3, 4, 10, 11, 12, 13, 14], f"seed {seed}: got {sorted(got)}"
```

:::hint
Follow the C code in the lesson: lock; `while` the buffer is full (or empty), wait on the
right CV; change the buffer; signal the *other* CV; unlock. In `get`, remember the item in a
local variable before you release the lock, and `return` it at the end.
:::

:::solution
```python
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None
    lock["owner"] = me

def release(lock):
    lock["owner"] = None

def wait(cv, lock, me):
    cv.append(me)
    release(lock)
    yield lambda: me not in cv
    yield from acquire(lock, me)

def signal(cv):
    if cv:
        cv.pop(0)

def put(buf, lock, space, data, me, item):
    yield from acquire(lock, me)
    while len(buf["q"]) == buf["cap"]:
        yield from wait(space, lock, me)
    buf["q"].append(item)
    signal(data)                  # an item is available
    release(lock)

def get(buf, lock, space, data, me):
    yield from acquire(lock, me)
    while len(buf["q"]) == 0:
        yield from wait(data, lock, me)
    item = buf["q"].pop(0)
    signal(space)                 # a slot is free
    release(lock)
    return item
```
Each detail answers one failure from the lesson: `while` because a woken thread may find
the condition false again; two CVs so that a consumer's signal can only wake a producer and
vice versa; and every read and write of `buf` happens with the lock held. This is the core
of this module's project.
:::
:::

:::exercise [medium] Can these threads deadlock?
Each thread takes its locks one after another and holds them all until the end. Write
`can_deadlock(threads)`, where `threads` maps a thread name to the list of lock names it
acquires, in order. Return `True` if the program can deadlock. Build the **lock-order
graph**: an edge from lock `a` to lock `b` whenever some thread acquires `a` before `b`. A
deadlock is possible exactly when this graph has a cycle that uses edges from at least two
different threads; you may assume every thread's own list has no repeats, so its own edges
cannot form a cycle, and simply look for any cycle.

```python starter
def can_deadlock(threads):
    # your code here
    pass
```

```python tests
assert can_deadlock({"T1": ["A", "B"], "T2": ["B", "A"]}) is True
assert can_deadlock({"T1": ["A", "B"], "T2": ["A", "B"]}) is False
assert can_deadlock({"T1": ["A", "B"], "T2": ["B", "C"], "T3": ["C", "A"]}) is True, "a 3-cycle"
assert can_deadlock({"T1": ["A", "B", "C"], "T2": ["A", "C"], "T3": ["B", "C"]}) is False
assert can_deadlock({"T1": ["A"], "T2": ["B"]}) is False
assert can_deadlock({"T1": ["A", "B", "C"], "T2": ["C", "D"], "T3": ["D", "B"]}) is True
```

:::hint
Collect edges `(a, b)` for every pair `i < j` in each list (a thread holds every earlier lock
while acquiring a later one). Then detect a cycle with depth-first search, marking nodes
"in progress" and "done": reaching an in-progress node means a cycle (dsa-130's graph
lessons).
:::

:::solution
```python
def can_deadlock(threads):
    graph = {}
    for locks in threads.values():
        for i in range(len(locks)):
            for j in range(i + 1, len(locks)):
                graph.setdefault(locks[i], set()).add(locks[j])
                graph.setdefault(locks[j], set())

    state = {}                       # missing: unvisited; 1: in progress; 2: done

    def has_cycle(node):
        state[node] = 1
        for nxt in graph[node]:
            if state.get(nxt) == 1:
                return True          # back edge: a cycle
            if nxt not in state and has_cycle(nxt):
                return True
        state[node] = 2
        return False

    return any(n not in state and has_cycle(n) for n in graph)
```
An edge $a \to b$ means "some thread may hold $a$ while waiting for $b$". A cycle
$a \to b \to \dots \to a$ is a possible circular wait, the fourth Coffman condition. If the
graph is acyclic, it has a topological order, and that order is a global lock order the
program already obeys, so it cannot deadlock. In the last test, T1 orders B before C, T2
orders C before D, and T3 orders D before B: the cycle B, C, D.
:::
:::

:::exercise [hard] A readers-writer lock
Many data structures are read far more often than written. A **readers-writer lock** lets
any number of readers in together, but a writer only alone. Implement it with the model's
semaphores (`sem_wait` is a generator; `sem_post` is a function). `rw` is a dict with
`"readers"` (a count), `"guard"` (a semaphore protecting the count) and `"write"` (a
semaphore held by the writer, or by the readers as a group). The first reader in takes
`write`; the last reader out releases it.

```python starter
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def sem_wait(s):
    while s["v"] <= 0:
        yield lambda: s["v"] > 0
    s["v"] -= 1

def sem_post(s):
    s["v"] += 1

def new_rwlock():
    return {"readers": 0, "guard": {"v": 1}, "write": {"v": 1}}

def acquire_read(rw):
    # your code here
    yield

def release_read(rw):
    # your code here
    yield

def acquire_write(rw):
    # your code here
    yield

def release_write(rw):
    # your code here
    yield
```

```python tests
def reader(rw, st):
    for _ in range(2):
        yield from acquire_read(rw)
        st["r"] += 1
        assert st["w"] == 0, "a reader is inside with a writer"
        st["max_r"] = max(st["max_r"], st["r"])
        yield
        st["r"] -= 1
        yield from release_read(rw)
        yield

def writer(rw, st):
    for _ in range(2):
        yield from acquire_write(rw)
        st["w"] += 1
        assert st["w"] == 1 and st["r"] == 0, "a writer is not alone"
        yield
        st["w"] -= 1
        yield from release_write(rw)
        yield

most = 0
for seed in range(300):
    rw, st = new_rwlock(), {"r": 0, "w": 0, "max_r": 0}
    r = run({"R1": reader(rw, st), "R2": reader(rw, st), "R3": reader(rw, st),
             "W1": writer(rw, st), "W2": writer(rw, st)}, seed)
    assert r == "ok", f"seed {seed}: {r}"
    most = max(most, st["max_r"])
assert most >= 2, "readers should sometimes be inside together"
```

:::hint
`acquire_read`: wait on `guard`; add 1 to `readers`; if you are now the first reader
(`readers == 1`), wait on `write`; post `guard`. `release_read` mirrors it: the reader that
brings the count to 0 posts `write`. A writer simply waits on and posts `write`. Even
functions with nothing to wait for must be generators here, so keep a `yield` (or a
`yield from`) in each.
:::

:::solution
```python
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def sem_wait(s):
    while s["v"] <= 0:
        yield lambda: s["v"] > 0
    s["v"] -= 1

def sem_post(s):
    s["v"] += 1

def new_rwlock():
    return {"readers": 0, "guard": {"v": 1}, "write": {"v": 1}}

def acquire_read(rw):
    yield from sem_wait(rw["guard"])
    rw["readers"] += 1
    if rw["readers"] == 1:
        yield from sem_wait(rw["write"])   # first reader locks out writers
    sem_post(rw["guard"])
    yield

def release_read(rw):
    yield from sem_wait(rw["guard"])
    rw["readers"] -= 1
    if rw["readers"] == 0:
        sem_post(rw["write"])              # last reader lets writers in
    sem_post(rw["guard"])
    yield

def acquire_write(rw):
    yield from sem_wait(rw["write"])

def release_write(rw):
    sem_post(rw["write"])
    yield
```
The readers act as one group that holds `write`: the first one in takes it for all of them,
the last one out gives it back. `guard` makes the count and that decision atomic. Notice
that the first reader sleeps on `write` *while holding* `guard`, so later readers queue on
`guard` behind it; that is safe here because the writer never needs `guard`. This lock has a
known weakness: a steady stream of readers keeps `readers` above 0 forever, so a writer can
**starve**. Fixing that (for example, making new readers wait once a writer is waiting) is a
classic extension.
:::
:::

:::exercise [hard] A reusable barrier
A **barrier** makes a group of $n$ threads wait until all of them have arrived, then lets
them all continue. Parallel programs use one between phases of a computation, and they
reuse it. Implement `barrier_wait(b, me)` with the model's lock and CV (and `broadcast`,
which wakes every sleeper). `b` holds `"n"`, `"count"` (arrivals in this round), `"gen"`
(the round number), `"lock"` and `"cv"`. It must work when the same barrier is used for
several rounds in a row.

```python starter
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None
    lock["owner"] = me

def release(lock):
    lock["owner"] = None

def wait(cv, lock, me):
    cv.append(me)
    release(lock)
    yield lambda: me not in cv
    yield from acquire(lock, me)

def broadcast(cv):
    cv.clear()

def new_barrier(n):
    return {"n": n, "count": 0, "gen": 0, "lock": {"owner": None}, "cv": []}

def barrier_wait(b, me):
    # your code here
    yield
```

```python tests
def worker(me, b, log, rounds):
    for r in range(rounds):
        log.append(("arrive", me, r))
        yield
        yield from barrier_wait(b, me)
        log.append(("leave", me, r))
        yield

for seed in range(300):
    b, log = new_barrier(3), []
    res = run({t: worker(t, b, log, 3) for t in ["A", "B", "C"]}, seed)
    assert res == "ok", f"seed {seed}: {res}"
    for r in range(3):
        last_arrive = max(i for i, e in enumerate(log) if e[0] == "arrive" and e[2] == r)
        first_leave = min(i for i, e in enumerate(log) if e[0] == "leave" and e[2] == r)
        assert last_arrive < first_leave, f"seed {seed}: someone left round {r} early"
```

:::hint
Take the lock and count yourself in. If you are the last to arrive, start a new round
(reset the count, increase `gen`) and broadcast. Otherwise remember the round you arrived in
(`my_gen = b["gen"]`) and wait **while `b["gen"] == my_gen`**. Why not wait while
`count < n`? Because the last arrival resets `count` to 0, and a fast thread may already
have arrived for the *next* round before a slow one wakes up.
:::

:::solution
```python
import random

def run(threads, seed=0, max_steps=100000):
    rng = random.Random(seed)
    asleep = {}
    while threads:
        ready = [n for n in sorted(threads) if n not in asleep or asleep[n]()]
        if not ready:
            return "deadlock"
        n = rng.choice(ready)
        asleep.pop(n, None)
        try:
            cond = next(threads[n])
            if cond is not None:
                asleep[n] = cond
        except StopIteration:
            del threads[n]
        max_steps -= 1
        if max_steps == 0:
            return "too many steps"
    return "ok"

def acquire(lock, me):
    while lock["owner"] is not None:
        yield lambda: lock["owner"] is None
    lock["owner"] = me

def release(lock):
    lock["owner"] = None

def wait(cv, lock, me):
    cv.append(me)
    release(lock)
    yield lambda: me not in cv
    yield from acquire(lock, me)

def broadcast(cv):
    cv.clear()

def new_barrier(n):
    return {"n": n, "count": 0, "gen": 0, "lock": {"owner": None}, "cv": []}

def barrier_wait(b, me):
    yield from acquire(b["lock"], me)
    my_gen = b["gen"]
    b["count"] += 1
    if b["count"] == b["n"]:          # last to arrive: open the barrier
        b["count"] = 0
        b["gen"] += 1
        broadcast(b["cv"])
    else:
        while b["gen"] == my_gen:     # wait for THIS round to end
            yield from wait(b["cv"], b["lock"], me)
    release(b["lock"])
```
`broadcast`, not `signal`, because all $n - 1$ sleepers must go. The generation number is
what makes the barrier reusable: a thread's condition is "my round has ended", which stays
true even after the next round has started and `count` has been reset. Waiting on
`count < n` instead would make a slow waker see the new round's small count and sleep
again forever, a deadlock that appears only when the barrier is reused. Testing the
reuse is why the tests run three rounds.
:::
:::

:::summary
- A **lock** (mutex) gives **mutual exclusion**: acquire before a critical section, release after. A good lock also gives progress, fairness and good performance.
- Locks need **atomic hardware instructions** such as test-and-set, compare-and-swap, fetch-and-add (a fair **ticket lock**) or RISC-V's `amoswap` and `lr`/`sc`; a flag in ordinary memory is not enough. Real locks sleep rather than spin under contention (Linux **futex**).
- A **condition variable** lets a thread sleep until another signals. Hold the lock, keep the condition in a shared variable, and always **wait in a `while` loop** (Mesa semantics, spurious wakeups).
- The **bounded buffer** needs a lock, `while` loops and **two** CVs (space and data), or three **semaphores** (`empty`, `full`, `mutex`) with the counting waits taken *before* the mutex.
- A **semaphore** is a counter with `sem_wait` (P) and `sem_post` (V): initial value 1 for a lock, 0 for ordering, $N$ for $N$ resources. Unlike a CV, it remembers posts.
- **Deadlock** needs mutual exclusion, hold-and-wait, no preemption and circular wait. Prevent it most simply with a **global lock order**.
:::
