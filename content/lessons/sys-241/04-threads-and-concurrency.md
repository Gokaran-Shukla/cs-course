---
title: "Threads and concurrency"
minutes: 80
objectives:
  - "Explain what a thread is and what threads of one process share and do not share"
  - "Create and join threads with the POSIX threads API"
  - "Explain why `counter = counter + 1` is not atomic, and define race condition, critical section and mutual exclusion"
  - "Model a concurrent program as interleavings of atomic steps, and search them for bugs"
---

Here is a C program that starts two threads, each adding 1 to a shared counter a million
times. When both have finished it prints the counter. The answer should be 2,000,000.
On the machine used to write this lesson, three runs in a row printed 1,083,756, then
1,247,019, then 2,000,000. Nothing in the program is random, there is no input, and yet
the result changes from run to run and is usually wrong. This lesson explains exactly how
that happens, gives you the vocabulary to talk about it, and shows you how to find such
bugs by systematically trying every possible order of events, which is the first step
to writing concurrent code that is correct every time.

## A process with several threads

So far each process has had one **thread of execution**: one program counter stepping
through the code, one set of registers, one stack. A **multi-threaded** process has
several. A **thread** is an independent stream of execution inside a process. All the
threads of a process share its **address space** (code, global variables, the heap) and its
open files, but each thread has its own:

* **registers**, including its own program counter and stack pointer;
* **stack**, for its own local variables and function calls;
* thread ID and scheduling state (running, ready, blocked), kept in a **thread control
  block**, the per-thread part of what lesson 2 called the PCB.

```text
   one process, three threads
 ┌─────────────────────────────────────────────┐
 │ code │ globals │ heap ...      (shared)       │
 │                                              │
 │  stack 1      stack 2      stack 3 (private) │
 └─────────────────────────────────────────────┘
   regs+PC 1    regs+PC 2    regs+PC 3 (private, saved in each thread's TCB)
```

The scheduler from lesson 3 schedules threads, not processes: on Linux each thread is a
schedulable task. Switching between two threads of the same process is cheaper than
switching processes, because the address space (and its page table, lesson 6) stays the
same.

Why use threads at all, when `fork` already gives you several processes?

1. **Parallelism.** A machine with 8 cores can run 8 threads at the same instant. Splitting
   a big computation across threads can make it nearly 8 times faster.
2. **Overlapping I/O.** While one thread is blocked waiting for the disk or the network,
   the others keep working. A web server can serve many clients without any one slow
   client stalling the rest.
3. **Sharing is easy.** Threads see the same memory, so they can hand data to each other
   with no copying. Processes need pipes, files or explicitly shared memory.

That third point is also the danger. Two words to keep apart: **concurrency** means
several tasks are in progress at overlapping times (they may take turns on one core);
**parallelism** means they literally run at the same instant on different cores. The bugs
in this lesson need only concurrency: a single core with a timer interrupt is enough.

## The POSIX threads API

On Unix, threads come from the **POSIX threads** library, **pthreads**. Two calls are all
you need to begin. `pthread_create` starts a new thread running a function you give it;
`pthread_join` waits for a thread to finish, much as `wait` waits for a child process.

```c
#include <stdio.h>
#include <pthread.h>

void *greet(void *arg) {
    char *name = arg;
    printf("hello from thread %s\n", name);
    return NULL;
}

int main(void) {
    pthread_t t1, t2;
    pthread_create(&t1, NULL, greet, "A");   /* start greet("A") in a new thread */
    pthread_create(&t2, NULL, greet, "B");
    pthread_join(t1, NULL);                  /* wait for both to finish */
    pthread_join(t2, NULL);
    printf("main: done\n");
    return 0;
}
```

```text
$ gcc -pthread -o greet greet.c
$ ./greet
hello from thread A
hello from thread B
main: done
$ ./greet
hello from thread B
hello from thread A
main: done
```

Once created, a thread is scheduled independently. Whether A or B prints first depends on
which the scheduler runs first, which depends on how many cores are free, on interrupts,
and on everything else the machine is doing. The program is **nondeterministic**: the same
input can produce different outputs. Only "main: done" is guaranteed to come last, because
`pthread_join` makes `main` wait.

Here is the counter program from the hook.

```c
#include <stdio.h>
#include <pthread.h>

static volatile int counter = 0;     /* shared by both threads */

void *worker(void *arg) {
    for (int i = 0; i < 1000000; i++)
        counter = counter + 1;
    return NULL;
}

int main(void) {
    pthread_t p1, p2;
    pthread_create(&p1, NULL, worker, NULL);
    pthread_create(&p2, NULL, worker, NULL);
    pthread_join(p1, NULL);
    pthread_join(p2, NULL);
    printf("counter = %d (expected 2000000)\n", counter);
    return 0;
}
```

```text
$ gcc -pthread -O0 -o count count.c
$ ./count
counter = 1083756 (expected 2000000)
$ ./count
counter = 1247019 (expected 2000000)
$ ./count
counter = 2000000 (expected 2000000)
```

(Your numbers will differ; that is the point.) The `volatile` keyword stops the compiler
from keeping `counter` in a register for the whole loop. It does **not** make the program
correct, as the output shows.

## Why `counter = counter + 1` goes wrong

One line of C is not one step for the processor. In the RISC-V assembly you met in
sys-240, `counter = counter + 1` compiles to three instructions, with the address of
`counter` in `a0`:

```text
lw   t0, 0(a0)      # load:  t0 = counter
addi t0, t0, 1      # add:   t0 = t0 + 1
sw   t0, 0(a0)      # store: counter = t0
```

Each thread has its **own** `t0` (registers are private), but `counter` is in shared
memory. A timer interrupt can arrive between any two instructions, and the scheduler may
then run the other thread. On a multicore machine the two threads do not even need an
interrupt: they run truly at the same time.

:::example A lost update, step by step
**Problem.** `counter` is 50. Thread 1 and thread 2 each execute the three instructions
once. Find an order of execution that leaves `counter` at 51 instead of 52.

**Plan.** The update is lost if both threads **load** before either **stores**: both then
compute 51 and both store 51.

**Solution.** Trace the order: thread 1 loads, the timer interrupts, thread 2 runs all
three instructions, then thread 1 finishes.

| Step | Thread 1 | Thread 2 | T1's `t0` | T2's `t0` | `counter` |
|---|---|---|---|---|---|
| 1 | `lw` |  | 50 | – | 50 |
| 2 | *interrupted* | `lw` | 50 | 50 | 50 |
| 3 |  | `addi` | 50 | 51 | 50 |
| 4 |  | `sw` | 50 | 51 | 51 |
| 5 | `addi` | *descheduled* | 51 | 51 | 51 |
| 6 | `sw` |  | 51 | 51 | **51** |

**Check.** Two increments ran, but `counter` rose by only 1: thread 1 stored a value it had
computed from the **stale** 50 it loaded at step 1, overwriting thread 2's work. Repeat
this a few hundred thousand times in a million iterations and you get the hook's output.
:::

This is the central problem of concurrency, and it has precise names.

* A **race condition** is a bug where the result depends on the timing or interleaving of
  threads. (A closely related term, a **data race**, means two threads access the same
  memory location at the same time, at least one of them writes, and nothing orders the
  accesses. In C a data race is undefined behaviour.)
* A **critical section** is a piece of code that accesses a shared resource and must not
  be executed by more than one thread at a time. Here it is the three instructions.
* **Mutual exclusion** is the property we want: if one thread is in the critical section,
  no other thread may enter it.
* An operation is **atomic** if it happens all at once, as far as any other thread can
  tell: no thread can ever see it half-done. We want the three instructions to behave as
  one atomic step.

A program whose output depends on interleaving is **indeterminate**. The bug may show
once in a million runs, vanish when you add a `printf` (which changes the timing), and
reappear on a customer's faster machine. Such bugs are nicknamed **heisenbugs**, after
Heisenberg: observing them changes them. Testing a concurrent program by running it a few
times proves very little. We need a way to reason about **every** possible interleaving.

## Modelling threads with generators

Browser Python cannot start real threads, and even real threads would only show us the
few interleavings that happened to occur. Instead we will build a **model**: each thread is
a Python **generator function** in which a `yield` marks the end of one atomic step. A
small runner decides which thread takes its next step, following a **schedule**: a list
of thread numbers. This gives us total control over the interleaving.

```python run
def incr(shared):
    r = shared["x"]          # step 1: load into this thread's private register r
    yield
    r = r + 1                # step 2: add
    yield
    shared["x"] = r          # step 3: store

def run(threads, schedule, shared):
    """Run generator-threads, taking one atomic step of thread i for each i in schedule."""
    gens = [t(shared) for t in threads]
    for i in schedule:
        try:
            next(gens[i])    # run thread i until its next yield (or until it ends)
        except StopIteration:
            pass             # that step finished the thread
    return shared

print("one after the other:", run([incr, incr], [0, 0, 0, 1, 1, 1], {"x": 50}))
print("the lost update:    ", run([incr, incr], [0, 1, 1, 1, 0, 0], {"x": 50}))
```

Each thread's local variable `r` lives in its own generator, exactly as each real thread has
its own registers. `shared` plays the role of memory. The second schedule is the table from
the worked example.

Now the powerful part: we can generate **every** schedule and run them all. Two threads
with 3 steps each can be interleaved in $\binom{6}{3} = 20$ ways (choose which 3 of the 6
time slots belong to thread 0). In general, threads with $a, b, c, \dots$ steps have
$\frac{(a + b + c + \cdots)!}{a!\,b!\,c!\cdots}$ interleavings, the **multinomial
coefficient**.

```python run
from collections import Counter

def incr(shared):
    r = shared["x"]; yield
    r = r + 1;       yield
    shared["x"] = r

def run(threads, schedule, shared):
    gens = [t(shared) for t in threads]
    for i in schedule:
        try:
            next(gens[i])
        except StopIteration:
            pass
    return shared

def interleavings(counts):
    """Every schedule in which thread i appears exactly counts[i] times."""
    if sum(counts) == 0:
        yield []
        return
    for i, c in enumerate(counts):
        if c > 0:
            counts[i] -= 1
            for rest in interleavings(counts):
                yield [i] + rest
            counts[i] += 1

results = Counter()
for s in interleavings([3, 3]):
    results[run([incr, incr], s, {"x": 0})["x"]] += 1
print("final value: number of schedules", dict(results))
```

Only 2 of the 20 schedules give the right answer: the two in which one thread runs all
three steps before the other loads. This kind of exhaustive search is called **model
checking**, and real tools (such as SPIN, TLA+'s TLC, and Microsoft Research's CHESS for
real threaded programs) do it for industrial systems. The catch is that the number of
interleavings explodes: two threads of 20 steps already have $\binom{40}{20} \approx 1.4
\times 10^{11}$. Models must be kept small, which is good discipline anyway.

:::example How often does the bug appear?
**Problem.** If the scheduler picked each of the 20 interleavings with equal probability,
what fraction of runs would lose an update? Is that a realistic estimate?

**Plan.** Use the count from the search, then think about real timing.

**Solution.**

1. 18 of the 20 interleavings give 1 instead of 2, so the model predicts 90% of runs fail.
2. Real schedules are far from uniform. A thread usually runs for a whole time slice
   (millions of instructions) before being interrupted, so on one core the bad
   interleavings need an interrupt to land in a window of two instructions. That is rare
   per increment, but the loop does a million increments, so it happens many times per run.
3. On a multicore machine both threads run at once, constantly, and the window is hit far
   more often: hence the hook's results, losing roughly half the updates.

**Check.** The model tells us *which* outcomes are possible (1 and 2) and that the bug is
real; it does not tell us how likely each is on real hardware. For correctness, possibility
is what matters: a bug that is possible will eventually happen.
:::

## Beyond counters: two classic patterns of bug

The lost update is one instance of a pattern called an **atomicity violation**: a sequence
of steps that was meant to be atomic is interrupted. A very common form is
**check-then-act**: a thread checks a condition and then acts on it, but the condition
changes in between.

```python run
def withdraw(amount):
    def thread(acct):
        if acct["balance"] >= amount:      # check
            yield                          # <- another thread may run here
            acct["balance"] -= amount      # act
    return thread

def run(threads, schedule, shared):
    gens = [t(shared) for t in threads]
    for i in schedule:
        try:
            next(gens[i])
        except StopIteration:
            pass
    return shared

print("sequential:", run([withdraw(80), withdraw(80)], [0, 0, 1, 1], {"balance": 100}))
print("interleaved:", run([withdraw(80), withdraw(80)], [0, 1, 0, 1], {"balance": 100}))
```

Each thread checked that the account held at least 80 and both were right when they
checked; then both withdrew, leaving -60. Double-spending, double-booking a seat and two
threads both creating "the" configuration file are all this bug. (In the model,
`acct["balance"] -= amount` counts as one step, which is generous; really it is a
load, a subtract and a store, so it could lose updates too.)

The second pattern is an **order violation**: thread B assumes thread A has already done
something, but nothing forces that order.

```c
/* thread A */                        /* thread B */
cfg = load_config();                  int port = cfg->port;   /* cfg may still be NULL */
```

If B happens to run first it dereferences a null pointer and crashes. Studies of real bugs
in large open-source programs (Lu and colleagues, 2008, studied MySQL, Apache, Mozilla and
OpenOffice) found that almost all non-deadlock concurrency bugs were one of these two
kinds. The tools that fix them, **locks** for atomicity and **condition variables** for
order, are the subject of the next lesson.

:::aside Why "just be careful" does not work on real hardware
Even code that *looks* safe can fail, because neither the compiler nor the CPU promises to
run your instructions in the order you wrote them when another thread is watching. A
compiler may keep a variable in a register or move a load earlier; a CPU may let a store sit
in a buffer while later loads go ahead. Within one thread you can never tell, but another
thread can. So a "ready" flag set after writing some data may become visible to another core
*before* the data. Correct concurrent code therefore relies on operations with defined
ordering guarantees: locks, or the **atomic** operations of C11 (`<stdatomic.h>`) and C++11,
which the CPU provides as special instructions. `volatile` is not one of them. Python's
CPython has a **global interpreter lock** (GIL) that lets only one thread run Python bytecode
at a time, but a thread can still be switched out between the bytecodes of `x += 1`, so
Python threads lose updates too.
:::

:::warning Common mistakes
1. **"It worked when I ran it."** A race may need a very unlucky timing. Passing tests
   says little; reason about all interleavings or use proven synchronisation.
2. **Thinking one line of code is one step.** `x++`, `x += 1` and `balance -= amount` are
   each a load, a computation and a store.
3. **Thinking `volatile` (or a single core) prevents races.** `volatile` only stops some
   compiler optimisations; a single core still interleaves threads at every timer interrupt.
4. **Forgetting that locals are private and globals are shared.** A variable on a thread's
   stack is private to it; a global, a `static` variable or anything on the heap that two
   threads can reach is shared and needs protection.
5. **Debugging with `printf`.** Adding output changes the timing, and the bug may vanish
   while you look for it.
:::

:::quiz Quick check
- q: "Which of these do two threads of the same process share? Select all that apply."
  type: multi
  options: ["Global variables", "The heap", "The stack", "The program counter", "Open file descriptors"]
  answer: [A, B, E]
  solution: |
    1. Threads share the address space, so globals (A) and the heap (B) are shared.
    2. Open files belong to the process, so the descriptor table (E) is shared too.
    3. Each thread has its own stack (C) for its local variables and calls, and its own registers, including the program counter (D); these are saved in its thread control block.
    4. So **A, B and E**.
- q: "Two threads each run `x = x + 1` once (load, add, store), starting from `x = 5`. Which final values are possible? Select all that apply."
  type: multi
  options: ["`5`", "`6`", "`7`", "`8`"]
  answer: [B, C]
  solution: |
    1. Each thread adds 1 to a value it loaded, and every load sees 5 or a value stored by the other thread.
    2. If both load 5 before either stores, both store 6: final **6** (B).
    3. If one thread finishes before the other loads, the second loads 6 and stores 7: final **7** (C).
    4. 5 (A) is impossible: at least one store happens and every store writes at least 6. 8 (D) would need three increments.
- q: "How many interleavings are there of two threads with 2 atomic steps each?"
  options: ["`4`", "`6`", "`12`", "`24`"]
  answer: B
  solution: |
    1. A schedule has 4 slots; choose which 2 belong to the first thread.
    2. $\binom{4}{2} = 6$: AABB, ABAB, ABBA, BAAB, BABA, BBAA. **B**.
    3. A counts each thread's choices separately ($2 \times 2$); C and D count orderings of 4 distinct steps without keeping each thread's own steps in order ($4!/2 = 12$, $4! = 24$), but a thread's steps always run in program order.
- q: "A program checks `if (seats_left > 0)` and then does `seats_left--` and books a seat. Two threads run it when one seat is left. What kind of bug can happen?"
  options: ["A deadlock", "An order violation", "A check-then-act atomicity violation", "Starvation"]
  answer: C
  solution: |
    1. Both threads may pass the check while `seats_left` is 1, before either decrements it.
    2. Both then book: the seat is sold twice and `seats_left` becomes -1.
    3. The check and the act were meant to be one atomic step: a **check-then-act atomicity violation**, C.
    4. A deadlock (A) needs threads waiting for each other; an order violation (B) is about one thread assuming another has already run; starvation (D) is about a thread never getting to run.
:::

## Exercises

:::exercise [easy] Counting interleavings
Write `n_interleavings(steps)` where `steps` is a list giving the number of atomic steps of
each thread. Return how many different interleavings exist (each thread's own steps stay in
order). Use the multinomial formula.

```python starter
from math import factorial

def n_interleavings(steps):
    # your code here
    pass
```

```python tests
assert n_interleavings([3, 3]) == 20
assert n_interleavings([2, 2]) == 6
assert n_interleavings([1, 1, 1]) == 6
assert n_interleavings([5]) == 1, "one thread has one order"
assert n_interleavings([2, 2, 2]) == 90
assert n_interleavings([20, 20]) == 137846528820
```

:::solution
```python
from math import factorial

def n_interleavings(steps):
    result = factorial(sum(steps))
    for s in steps:
        result //= factorial(s)
    return result
```
There are $(\sum s_i)!$ ways to order all the steps if they were all different, but each
thread's steps must stay in their program order, so we divide by $s_i!$ for each thread
(only one of the $s_i!$ orders of its own steps is allowed). With integer division the result
stays exact. Two threads of 20 steps already give about $1.4 \times 10^{11}$ interleavings:
the reason model checkers need small models.
:::
:::

:::exercise [easy] Run a schedule by hand
Two threads each do `x = x + 1` as three steps: load into a private register, add 1, store.
Write `final_x(x0, schedule)` that simulates them **without** generators: keep a register
per thread and a step counter per thread. `schedule` lists thread numbers (0 or 1), one per
step; each thread appears exactly 3 times.

```python starter
def final_x(x0, schedule):
    # your code here
    pass
```

```python tests
assert final_x(50, [0, 0, 0, 1, 1, 1]) == 52
assert final_x(50, [0, 1, 1, 1, 0, 0]) == 51, "the lost update"
assert final_x(0, [0, 1, 0, 1, 0, 1]) == 1
assert final_x(0, [1, 1, 1, 0, 0, 0]) == 2
assert final_x(7, [0, 0, 1, 0, 1, 1]) == 8
```

:::solution
```python
def final_x(x0, schedule):
    x = x0
    reg = [None, None]
    pc = [0, 0]                  # which step each thread does next
    for t in schedule:
        if pc[t] == 0:
            reg[t] = x           # load
        elif pc[t] == 1:
            reg[t] = reg[t] + 1  # add
        else:
            x = reg[t]           # store
        pc[t] += 1
    return x
```
Each thread needs only its own program counter and register, exactly the per-thread state the
lesson listed. In the last test thread 1 loads 7 at step 3, before thread 0 stores 8 at step
4, so thread 1 later stores 8 too: one update is lost.
:::
:::

:::exercise [medium] All possible outcomes
Thread A doubles `x` and thread B adds 3 to it. Each is three steps (load, compute, store).
Using the generator model, write `outcomes(x0)` returning the **sorted list of distinct**
final values over all interleavings.

```python starter
def double(s):
    r = s["x"]; yield
    r = r * 2;  yield
    s["x"] = r

def add3(s):
    r = s["x"]; yield
    r = r + 3;  yield
    s["x"] = r

def outcomes(x0):
    # your code here
    pass
```

```python tests
assert outcomes(1) == [2, 4, 5, 8], outcomes(1)
assert outcomes(0) == [0, 3, 6]
assert outcomes(3) == [6, 9, 12]
```

:::hint
Reuse `run` and `interleavings` from the lesson: generate every schedule with 3 steps per
thread, run each on a fresh dictionary, and collect the results in a set.
:::

:::solution
```python
def double(s):
    r = s["x"]; yield
    r = r * 2;  yield
    s["x"] = r

def add3(s):
    r = s["x"]; yield
    r = r + 3;  yield
    s["x"] = r

def run(threads, schedule, shared):
    gens = [t(shared) for t in threads]
    for i in schedule:
        try:
            next(gens[i])
        except StopIteration:
            pass
    return shared

def interleavings(counts):
    if sum(counts) == 0:
        yield []
        return
    for i, c in enumerate(counts):
        if c > 0:
            counts[i] -= 1
            for rest in interleavings(counts):
                yield [i] + rest
            counts[i] += 1

def outcomes(x0):
    found = set()
    for s in interleavings([3, 3]):
        found.add(run([double, add3], s, {"x": x0})["x"])
    return sorted(found)
```
From $x_0 = 1$: A then B gives $2 + 3 = 5$; B then A gives $(1 + 3) \cdot 2 = 8$; and the
two lost-update outcomes give just A's result, 2, or just B's, 4. The two serial orders are
the only "correct" results, and even they differ: without some ordering, a program like
this has no single right answer. When $x_0 = 3$ there are only three distinct values,
because the two lost-update results coincide: A's alone gives $3 \cdot 2 = 6$ and B's alone
gives $3 + 3 = 6$.
:::
:::

:::exercise [medium] Break the bank
Using the `withdraw` model from the lesson, write `bad_schedule()` that returns a schedule
(a list of 0s and 1s) for two threads, `withdraw(60)` and `withdraw(70)`, starting from
a balance of 100, under which the final balance is **negative**. Then write `all_balances()` returning the sorted list of every possible
final balance.

```python starter
def withdraw(amount):
    def thread(acct):
        if acct["balance"] >= amount:
            yield
            acct["balance"] -= amount
    return thread

def run(threads, schedule, shared):
    gens = [t(shared) for t in threads]
    for i in schedule:
        try:
            next(gens[i])
        except StopIteration:
            pass
    return shared

def bad_schedule():
    # your code here
    pass

def all_balances():
    # your code here
    pass
```

```python tests
s = bad_schedule()
assert sorted(s) == [0, 0, 1, 1], "each thread takes two steps"
assert run([withdraw(60), withdraw(70)], s, {"balance": 100})["balance"] < 0
assert all_balances() == [-30, 30, 40], all_balances()
```

:::hint
A thread whose check fails ends at its first step, so it may need only one step, but giving it
a second turn is harmless (the runner ignores finished threads). For `all_balances`, try every
arrangement of `[0, 0, 1, 1]`; `itertools.permutations` produces repeats, so collect results
in a set.
:::

:::solution
```python
from itertools import permutations

def withdraw(amount):
    def thread(acct):
        if acct["balance"] >= amount:
            yield
            acct["balance"] -= amount
    return thread

def run(threads, schedule, shared):
    gens = [t(shared) for t in threads]
    for i in schedule:
        try:
            next(gens[i])
        except StopIteration:
            pass
    return shared

def bad_schedule():
    return [0, 1, 0, 1]        # both check while the balance is still 100

def all_balances():
    found = set()
    for s in set(permutations([0, 0, 1, 1])):
        found.add(run([withdraw(60), withdraw(70)], list(s), {"balance": 100})["balance"])
    return sorted(found)
```
If thread 0 finishes first the balance is 40 and thread 1's check (40 ≥ 70) fails: 40.
If thread 1 finishes first, 30 is left and thread 0's check fails: 30. If both check before
either acts, both withdraw: $100 - 60 - 70 = -30$. The two serial results are the only
acceptable ones; the check and the subtraction must be made one atomic step, which a lock
will do in the next lesson.
:::
:::

:::exercise [hard] How low can it go?
Two threads each run this loop `n` times, sharing `x` (starting at 0). Each iteration is
**two** atomic steps: load `x` into a private register, then store register + 1.

```text
repeat n times:   r = x        # step 1
                  x = r + 1    # step 2
```

Write `possible_finals(n)` returning the sorted list of every possible final value of `x`.
Most people guess the minimum is `n`. Find out.

```python starter
def possible_finals(n):
    # your code here
    pass
```

```python tests
assert possible_finals(1) == [1, 2]
assert possible_finals(2) == [2, 3, 4], possible_finals(2)
assert possible_finals(3) == [2, 3, 4, 5, 6], possible_finals(3)
```

:::hint
Model each thread as a generator with a `for` loop containing the two steps and two
`yield`s; each thread then needs `2 * n` turns. Enumerate interleavings of `[2n, 2n]` as in
the lesson (for $n = 3$ there are $\binom{12}{6} = 924$, which is quick). To understand
why 2 is reachable, find the schedule: thread 0 loads 0 and waits a long time while thread 1
runs almost to the end; then thread 0 stores 1 ...
:::

:::solution
```python
def possible_finals(n):
    def worker(s):
        for _ in range(n):
            r = s["x"]
            yield
            s["x"] = r + 1
            yield

    def interleavings(counts):
        if sum(counts) == 0:
            yield []
            return
        for i, c in enumerate(counts):
            if c > 0:
                counts[i] -= 1
                for rest in interleavings(counts):
                    yield [i] + rest
                counts[i] += 1

    found = set()
    for sched in interleavings([2 * n, 2 * n]):
        shared = {"x": 0}
        gens = [worker(shared), worker(shared)]
        for i in sched:
            try:
                next(gens[i])
            except StopIteration:
                pass
        found.add(shared["x"])
    return sorted(found)
```
The minimum is **2** for every $n \ge 2$, not $n$. One schedule that reaches it:

1. Thread A loads 0 and pauses.
2. Thread B runs $n - 1$ complete iterations: `x` becomes $n - 1$.
3. A stores 1, wiping out all of B's work.
4. B loads that 1 and pauses.
5. A runs its remaining $n - 1$ iterations to the end.
6. B stores $1 + 1 = 2$, wiping out all of A's later work. Final: 2.

The lesson: once updates can be lost, almost *any* amount of work can be lost, not just a
little. "It is only off by a few" is never a safe assumption about a race.
:::
:::

:::exercise [hard] Beat the explosion with state caching
Enumerating schedules cannot scale: $n$ threads that each do one two-step increment
(`r = x`, then `x = r + 1`) have $(2n)!/2^n$ schedules, over 7 million for $n = 6$. But many
schedules lead to the **same state**. Write `possible_counts(n)` returning the sorted list of
possible final values of `x` (starting at 0) by searching **states** instead of schedules. A
state is the tuple `(x, pcs, regs)`: the shared value, each thread's next step (0, 1, or 2 for
finished) and each thread's register. Explore from the start state, generating the successor
states of each thread that is not finished, and never explore a state twice.

```python starter
def possible_counts(n):
    # your code here
    pass
```

```python tests
import time
assert possible_counts(1) == [1]
assert possible_counts(2) == [1, 2]
assert possible_counts(3) == [1, 2, 3]
t0 = time.time()
assert possible_counts(6) == [1, 2, 3, 4, 5, 6]
assert time.time() - t0 < 10, "too slow: are you caching visited states?"
```

:::hint
Use a stack (or queue) of states and a set `seen`. Tuples are hashable, so a state can go in a
set directly; build new tuples rather than changing old ones, for example
`pcs[:i] + (1,) + pcs[i + 1:]`. When every entry of `pcs` is 2, record `x` as a final value.
:::

:::solution
```python
def possible_counts(n):
    start = (0, (0,) * n, (None,) * n)          # x, each thread's pc, each register
    seen, stack, finals = set(), [start], set()
    while stack:
        state = stack.pop()
        if state in seen:
            continue
        seen.add(state)
        x, pcs, regs = state
        if all(pc == 2 for pc in pcs):
            finals.add(x)
            continue
        for i in range(n):
            if pcs[i] == 0:                     # step 1: load x into register i
                stack.append((x, pcs[:i] + (1,) + pcs[i + 1:], regs[:i] + (x,) + regs[i + 1:]))
            elif pcs[i] == 1:                   # step 2: store register + 1
                stack.append((regs[i] + 1, pcs[:i] + (2,) + pcs[i + 1:], regs))
    return sorted(finals)
```
Two schedules that reach the same `(x, pcs, regs)` have identical futures, so exploring one is
enough. For $n = 6$ this visits about 120,000 states instead of following 7.4 million schedules, each 12 steps long. Real
model checkers such as SPIN use exactly this **state caching** (with clever compression of the
`seen` set), plus **partial-order reduction**, which skips orderings of steps that do not
interact. The answer itself is the lesson of the previous exercise again: with lost updates,
any value from 1 to $n$ is possible.
:::
:::

:::summary
- A **thread** is a stream of execution inside a process. Threads share the address space (code, globals, heap) and open files, but each has its own registers, program counter and stack.
- `pthread_create` starts a thread running a function; `pthread_join` waits for it. Thread scheduling is **nondeterministic**.
- `counter = counter + 1` is a load, an add and a store. If threads interleave between them, updates are **lost**: a **race condition**. Code touching shared data that must not be run by two threads at once is a **critical section**; we need **mutual exclusion**, making it **atomic**.
- Model concurrency as **interleavings** of atomic steps: generator functions with `yield` between steps, run under a chosen schedule. There are $\frac{(\sum s_i)!}{\prod s_i!}$ interleavings; searching them all is **model checking**.
- Most real concurrency bugs are **atomicity violations** (such as check-then-act) or **order violations**. Testing rarely finds them; reasoning and proper synchronisation do.
:::
