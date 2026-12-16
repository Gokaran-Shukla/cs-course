---
title: "Concurrency"
minutes: 90
objectives:
  - "Start threads with `std::thread::spawn` and `std::thread::scope`, move data into them and collect their results"
  - "Define a data race and explain how ownership, borrowing and the `Send` and `Sync` traits rule data races out at compile time"
  - "Share state with `Arc<Mutex<T>>`, `RwLock` and atomics, and pass messages with channels"
  - "Split a computation over threads with scoped threads and borrowed slices"
  - "Recognise the concurrency bugs Rust does not prevent, such as deadlocks, and avoid them with lock ordering"
---

Your laptop probably has eight or more processor cores, and a program written the way you
have written every program so far uses one of them. Using the rest means running several
**threads** at once, and that is where the nastiest bugs in computing live: two threads
updating the same counter and losing updates, one thread reading a structure while another
is half-way through changing it. These **data races** depend on timing, so they pass every
test on your machine and fail once a week in production. In C they are undefined behaviour;
in Python the Global Interpreter Lock hides many of them but also stops your threads from
running Python code in parallel. Rust's claim, which the community calls **fearless
concurrency**, is bold: a safe Rust program that compiles has no data races. This lesson
shows how the ownership rules you already know make that claim true, and which concurrency
bugs remain your job.

## Threads

A **thread** is an independent sequence of execution within a program. Threads share the
program's memory, which makes communication cheap and mistakes easy. In Rust,
`std::thread::spawn` takes a **closure** (an anonymous function, lesson 4) and runs it on a
new operating-system thread, returning a **`JoinHandle`**. Calling `.join()` on the handle
waits for the thread to finish and returns the closure's result.

A first attempt to use a local variable in a thread fails:

```rust
use std::thread;

fn main() {
    let name = String::from("data");
    let handle = thread::spawn(|| {
        println!("worker sees {name}");
    });
    handle.join().unwrap();
}
```

```text
error[E0373]: closure may outlive the current function, but it borrows `name`, which is owned by the current function
 --> r1.rs:5:32
  |
5 |     let handle = thread::spawn(|| {
  |                                ^^ may outlive borrowed value `name`
6 |         println!("worker sees {name}");
  |                                ---- `name` is borrowed here
  |
note: function requires argument type to outlive `'static`
help: to force the closure to take ownership of `name` (and any other referenced variables), use the `move` keyword
  |
5 |     let handle = thread::spawn(move || {
  |                                ++++
```

(The `note` line is trimmed; the full message also shows the span it refers to.)

The closure *borrows* `name`. But a spawned thread may run longer than the function that
spawned it (nothing forces `main` to call `join`), so the borrow could outlive `name`: the
use-after-free bug, across threads. `spawn` therefore requires its closure to be `'static`:
it may hold no borrows of local variables. The fix is a **`move` closure**, which takes
ownership of everything it uses:

```rust
use std::thread;

fn main() {
    let mut handles = Vec::new();
    for id in 0..4u64 {
        let label = format!("worker {id}");
        handles.push(thread::spawn(move || {
            let sum: u64 = (id * 1_000_000..(id + 1) * 1_000_000).sum();
            (label, sum)
        }));
    }
    let mut total = 0;
    for h in handles {
        let (label, sum) = h.join().unwrap();
        println!("{label} summed {sum}");
        total += sum;
    }
    println!("total {total} (expected {})", (0..4_000_000u64).sum::<u64>());
}
```

```text
worker 0 summed 499999500000
worker 1 summed 1499999500000
worker 2 summed 2499999500000
worker 3 summed 3499999500000
total 7999998000000 (expected 7999998000000)
```

Each thread owns its `label` and its copy of `id`, and hands its result back through `join`.
`join` returns a `Result`, which is `Err` if the thread panicked: a panic stops only its own
thread, and the parent decides what to do about it.

## Data races, and why they cannot compile

A **data race** happens when two threads access the same memory location at the same time,
at least one of them writes, and nothing orders the accesses. The classic victim is
`counter += 1`, which is really three steps: **load** the counter into a register, **add**
one, **store** it back. If two threads interleave those steps, one update can be lost. Here
every possible interleaving of two threads that each do one increment is enumerated:

```python run
from itertools import permutations

def run(schedule):
    """schedule: a sequence of thread ids; each thread does load then store."""
    counter, reg, step = 0, {}, {0: 0, 1: 0}
    for t in schedule:
        if step[t] == 0:
            reg[t] = counter            # load
        else:
            counter = reg[t] + 1        # add and store
        step[t] += 1
    return counter

for schedule in sorted(set(permutations([0, 0, 1, 1]))):
    print(schedule, "->", run(schedule))
```

Four of the six schedules lose an update. With a million increments per thread, real
programs lose thousands, and the number changes from run to run. Worse, in C and C++ a data
race is undefined behaviour, so the compiler may optimise assuming it never happens, with
stranger results than lost updates.

Now notice what a data race needs: **shared** access to the same data **plus** at least one
**write**, at the same time. That is aliasing plus mutation: exactly what the borrowing
rules of lesson 3 forbid. Rust applies the same rules across threads. Here two threads try
to increment one counter through `thread::scope` (explained below), which lets threads
borrow local variables:

```rust
use std::thread;

fn main() {
    let mut count = 0;
    thread::scope(|s| {
        s.spawn(|| count += 1);
        s.spawn(|| count += 1);
    });
    println!("{count}");
}
```

```text
error[E0499]: cannot borrow `count` as mutable more than once at a time
 --> r5.rs:7:17
  |
5 |     thread::scope(|s| {
  |                    - has type `&'1 Scope<'1, '_>`
6 |         s.spawn(|| count += 1);
  |         ----------------------
  |         |       |  |
  |         |       |  first borrow occurs due to use of `count` in closure
  |         |       first mutable borrow occurs here
  |         argument requires that `count` is borrowed for `'1`
7 |         s.spawn(|| count += 1);
  |                 ^^ ----- second borrow occurs due to use of `count` in closure
  |                 |
  |                 second mutable borrow occurs here
```

It is error E0499, the same "two mutable borrows" error you met with no threads at all. No
new rule was needed: the borrow checker never cared whether the two `&mut` were in one
thread or two.

## `Send` and `Sync`

Borrowing covers references. But some types share data *internally*. An `Rc<T>`
("reference counted"), Rust's single-threaded shared pointer, keeps a count that every
clone increments without any synchronisation; two threads cloning the same `Rc` would race on
the count. Rust must stop such a type from crossing between threads, and it does so with two
**marker traits**, which have no methods and only label types:

:::definition Send and Sync
* A type is **`Send`** if it is safe to **move** a value of it to another thread.
* A type is **`Sync`** if it is safe to **share** a reference to it between threads;
  precisely, `T` is `Sync` exactly when `&T` is `Send`.
:::

The compiler implements both automatically: a struct is `Send` if all its fields are, and
likewise for `Sync`. The few types that are not are marked in the standard library, and
`thread::spawn` requires its closure (and everything the closure owns) to be `Send`:

```rust
use std::rc::Rc;
use std::thread;

fn main() {
    let counter = Rc::new(5);
    let c = Rc::clone(&counter);
    let h = thread::spawn(move || {
        println!("{c}");
    });
    h.join().unwrap();
}
```

```text
error[E0277]: `Rc<i32>` cannot be sent between threads safely
 --> r3.rs:7:27
  |
7 |       let h = thread::spawn(move || {
  |               ------------- ^------
...
  | |_____^ `Rc<i32>` cannot be sent between threads safely
  |
  = help: within `{closure@r3.rs:7:27: 7:34}`, the trait `Send` is not implemented for `Rc<i32>`
note: required because it's used within this closure
```

(Some lines of the message are trimmed.)

| Type | `Send` | `Sync` | Why |
|---|---|---|---|
| `i32`, `String`, `Vec<T>` (with `T` Send/Sync) | yes | yes | plain owned data |
| `Rc<T>` | no | no | unsynchronised reference count |
| `Arc<T>` (with `T: Send + Sync`) | yes | yes | atomic ("thread-safe") reference count |
| `Cell<T>`, `RefCell<T>` | yes (if `T` is) | no | mutation through `&` without locking |
| `Mutex<T>` (with `T: Send`) | yes | yes | the lock serialises all access |
| `&T` | if `T: Sync` | if `T: Sync` | sharing a reference is sharing the value |
| raw pointers `*const T`, `*mut T` | no | no | the compiler cannot check them (lesson 8) |

This is the whole mechanism. There is no special analysis of threads: data races are
excluded because (1) safe code cannot create two `&mut` to the same data, in any thread,
and (2) types that allow mutation through a shared reference are marked not `Sync`, unless,
like `Mutex` and atomics, they synchronise that mutation themselves.

## Sharing state: `Arc`, `Mutex` and atomics

To let several threads update one counter, you need two things: shared ownership across
threads, and synchronised mutation. **`Arc<T>`** (atomically reference counted) gives the
first: each clone is another owner, and the value is dropped when the last `Arc` goes. A
**`Mutex<T>`** (mutual exclusion lock) gives the second: it owns the data, and the only way to
reach the data is `lock()`, which waits until no other thread holds the lock.

```rust
use std::sync::{Arc, Mutex};
use std::thread;

fn main() {
    let counter = Arc::new(Mutex::new(0u64));
    let mut handles = vec![];
    for _ in 0..8 {
        let counter = Arc::clone(&counter);
        handles.push(thread::spawn(move || {
            for _ in 0..100_000 {
                let mut guard = counter.lock().unwrap();
                *guard += 1;
            }                                   // guard dropped: mutex unlocked
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
    println!("count = {}", *counter.lock().unwrap());
    println!("strong references left: {}", Arc::strong_count(&counter));
}
```

```text
count = 800000
strong references left: 1
```

Two design choices make Rust's `Mutex` hard to misuse, compared with C's `pthread_mutex_t`:

* **The lock owns the data.** In C, the mutex and the data it protects are separate
  variables connected only by a comment, so nothing stops you from touching the data without
  locking. In Rust the data is *inside* the `Mutex<u64>`, and `lock()` is the only door.
* **Unlocking is automatic.** `lock()` returns a **`MutexGuard`**, a smart pointer to the
  data whose `Drop` releases the lock (RAII, lesson 2). You cannot forget to unlock, even on
  an early return or a panic.

`lock()` returns a `Result` because of **poisoning**: if a thread panics while holding the
lock, the data may be half-updated, so later `lock()` calls return `Err` to warn you.
`.unwrap()` there means "if another thread crashed mid-update, crash too", which is usually
right.

For a single number, a lock is overkill. **Atomic types** such as `AtomicU64` provide
operations like `fetch_add` that the processor performs indivisibly, with no lock at all:

```rust
use std::sync::atomic::{AtomicU64, Ordering};
use std::thread;

static HITS: AtomicU64 = AtomicU64::new(0);

fn main() {
    thread::scope(|s| {
        for _ in 0..8 {
            s.spawn(|| {
                for _ in 0..100_000 {
                    HITS.fetch_add(1, Ordering::Relaxed);
                }
            });
        }
    });
    println!("hits = {}", HITS.load(Ordering::Relaxed));
}
```

```text
hits = 800000
```

The `Ordering` argument says how this operation is ordered relative to *other* memory
accesses. `Relaxed` guarantees only that the counter itself is updated atomically, which is
all a counter needs; flags that publish other data need `Release` on the write and `Acquire`
on the read. Memory orderings are a deep topic (Mara Bos's book *Rust Atomics and Locks*
covers it well); when unsure, use a `Mutex`.

A **`RwLock<T>`** (reader-writer lock) allows many readers *or* one writer at a time: aliasing
XOR mutability again, enforced at run time. It suits data that is read often and changed
rarely, such as a configuration.

## Message passing with channels

Another way to avoid sharing is not to share: give each piece of data to one thread at a time
and send it between threads as messages. A Go proverb puts it as "Do not communicate by
sharing memory; instead, share memory by communicating." Rust's standard library offers
**channels**: `mpsc::channel()` returns a sender `tx` and a receiver `rx` ("mpsc" means
multiple producer, single consumer):

```rust
use std::sync::mpsc;
use std::thread;

fn main() {
    let (tx, rx) = mpsc::channel();
    for id in 0..3 {
        let tx = tx.clone();
        thread::spawn(move || {
            for k in 0..2 {
                tx.send(format!("worker {id} item {k}")).unwrap();
            }
        });                                     // this thread's tx is dropped here
    }
    drop(tx);                                   // drop the original sender too
    let mut got: Vec<String> = rx.iter().collect();   // ends when all senders are gone
    got.sort();
    println!("{} messages: {:?}", got.len(), got);
}
```

```text
6 messages: ["worker 0 item 0", "worker 0 item 1", "worker 1 item 0", "worker 1 item 1", "worker 2 item 0", "worker 2 item 1"]
```

(The messages arrive in an order that varies between runs, so the program sorts them.)
`send` **moves** the value into the channel, so after sending, the sender can no longer
touch it: ownership travels with the message, and no two threads ever hold the same `String`.
The receiving loop ends when every sender has been dropped, which is why the original `tx`
must be dropped explicitly; forgetting that is a classic way to make a program hang. A
`sync_channel(n)` has a bounded buffer of `n` messages, and `send` blocks when it is full,
which stops a fast producer from flooding a slow consumer with unbounded memory
(**backpressure**).

## Scoped threads and data parallelism

`thread::spawn` needs `'static` closures, so to give threads parts of a local vector you
would have to clone the data or wrap it in an `Arc`. **Scoped threads** remove that need:
`thread::scope(|s| { ... })` guarantees that every thread spawned with `s.spawn` has finished
before `scope` returns, so those threads may borrow local data.

:::example A parallel sum without copying
**Problem.** Sum ten million numbers using 8 threads, without copying the data or using
`Arc`.

**Plan.** Split the slice into 8 borrowed chunks with `chunks`, spawn a scoped thread per
chunk that sums its piece, then add the partial sums.

**Solution.**

```rust
use std::thread;

fn parallel_sum(data: &[u64], parts: usize) -> u64 {
    let chunk = data.len().div_ceil(parts);
    thread::scope(|s| {
        let handles: Vec<_> = data
            .chunks(chunk)
            .map(|piece| s.spawn(move || piece.iter().sum::<u64>()))
            .collect();
        handles.into_iter().map(|h| h.join().unwrap()).sum()
    })
}

fn main() {
    let data: Vec<u64> = (1..=10_000_000).collect();
    println!("sum = {}", parallel_sum(&data, 8));
    println!("check {}", 10_000_000u64 * 10_000_001 / 2);
}
```

```text
sum = 50000005000000
check 50000005000000
```

1. `div_ceil` rounds up, so 8 chunks cover all the data (the last one may be shorter).
2. Each `piece` is a `&[u64]` borrowed from `data`. The `move` closure moves the *reference*
   (a `Copy` fat pointer) into the thread, not the numbers.
3. `&[u64]` is `Send` because `u64` is `Sync`, and the borrows are allowed because the scope
   guarantees the threads end before `data` could be dropped.
4. The `.collect()` into `handles` matters: it spawns all threads *before* any `join`.
   Without it, the lazy iterator would spawn one thread, join it, spawn the next, and run
   sequentially.

**Check.** The result matches Gauss's formula $n(n+1)/2$. The threads only read, so shared
borrows suffice and no lock is needed. If a thread tried to write into `data`, it would need
`&mut`, and the chunks would have to be disjoint `&mut` slices from `chunks_mut`, which the
borrow checker can verify.
:::

For real data-parallel work, the popular **rayon** crate does this for you: changing
`data.iter().sum()` to `data.par_iter().sum()` splits the work across a thread pool with work
stealing, and the same `Send`/`Sync` rules guarantee it is race-free.

:::example From a compile error to three correct counters
**Problem.** A program counts events from several threads with
`let count = Rc::new(RefCell::new(0));`, cloning the `Rc` into each thread. It does not
compile. Find a correct version, then compare three designs.

**Plan.** Read what each error says is missing, then pick the cheapest type that supplies it.

**Solution.**

1. `Rc` fails with "`Rc<RefCell<i32>>` cannot be sent between threads safely": its count is
   not atomic. Replace it with `Arc`.
2. `Arc<RefCell<i32>>` still fails, with "`RefCell<i32>` cannot be shared between threads
   safely", because `RefCell` is not `Sync`: its borrow flag is not synchronised. The help
   line in the message suggests a thread-safe alternative.
3. Design A, `Arc<Mutex<i32>>`: correct and general; every increment takes and releases a lock.
4. Design B, `AtomicU64` (in a `static` or an `Arc`): correct, no lock, the cheapest for a
   single counter.
5. Design C, no sharing: each thread counts in a local variable and returns its count from
   `join` (or sends it on a channel), and the main thread adds them up. No synchronisation
   inside the loop at all, which makes it the fastest when the threads do not need to see
   each other's counts while running.

**Check.** All three print 800000 for 8 threads of 100,000 increments; only the `Rc` and
`RefCell` versions failed, and they failed at compile time. Design C is the general lesson of
parallel programming: the best shared state is none.
:::

## What Rust does not prevent

"No data races" is a precise promise, and it is narrower than "no concurrency bugs".

* **Deadlocks.** Thread 1 locks `a` then waits for `b`; thread 2 locks `b` then waits for
  `a`. Both wait forever. Nothing in the type system prevents this. The standard defence is
  **lock ordering**: give every lock a rank and always acquire locks in increasing rank.
  Then no cycle of waiting can form.
* **Race conditions at a higher level.** Each step can be correctly locked and the logic
  still wrong: `if map.lock().unwrap().contains_key(k) { map.lock().unwrap().insert(...) }`
  releases the lock between the check and the insert, so two threads can both see "absent".
  Hold one guard across the whole check-then-act.
* **Holding a lock too long**, for example across slow I/O, which serialises the program, or
  across a call that locks the same mutex again: Rust's `Mutex` is not re-entrant, so that
  deadlocks the thread against itself.
* **Starvation and unfairness**, where one thread rarely gets the lock.

:::warning Common mistakes with threads
1. **Forgetting `move` on a `thread::spawn` closure** (E0373). Spawned closures must own what
   they use; clone what several threads need first.
2. **Using `Rc` or `RefCell` across threads.** Use `Arc` and `Mutex`/`RwLock`/atomics; the
   compiler names the missing `Send` or `Sync`.
3. **Keeping the `MutexGuard` alive too long.** A guard lives until the end of its scope.
   Put the locked work in a small block, or call `drop(guard)` before slow work.
4. **Spawning and joining in the same lazy chain.** `.map(spawn).map(join)` runs threads one
   after another; `collect` the handles first.
5. **A receiver that never finishes.** `for msg in rx` ends only when every `Sender` clone is
   dropped, including the one in the spawning thread.
6. **Locking two mutexes in different orders in different places.** That is a deadlock waiting
   to happen; fix a global order.
7. **Using `Ordering::Relaxed` to publish data.** Relaxed suits counters; a flag that says
   "the data is ready" needs `Release`/`Acquire`.
:::

:::quiz Quick check
- q: "Why does `thread::spawn(|| println!(\"{name}\"))` fail when `name` is a local `String`?"
  options: ["Strings cannot be printed from threads", "The closure borrows `name`, but the thread might outlive the function that owns it", "`println!` is not thread-safe", "Threads must return a value"]
  answer: B
  solution: |
    1. Without `move`, the closure captures `name` by reference.
    2. `spawn` requires a `'static` closure because nothing guarantees the thread ends before the current function returns and drops `name`.
    3. That is E0373; `move ||` fixes it by moving `name` into the closure. A, C and D are false: `println!` locks stdout internally, and threads may return `()`.
- q: "Which types can be moved into a thread spawned with `thread::spawn`? Select all that apply."
  type: multi
  options: ["`Arc<Mutex<Vec<i32>>>`", "`Rc<String>`", "`String`", "`Arc<RefCell<i32>>`", "`std::sync::mpsc::Sender<String>`"]
  answer: [A, C, E]
  solution: |
    1. A: `Arc<T>` is `Send` when `T` is `Send + Sync`, and `Mutex<Vec<i32>>` is both.
    2. B: `Rc` is never `Send`.
    3. C: an owned `String` is `Send`.
    4. D: `Arc<T>` needs `T: Sync`, and `RefCell` is not `Sync`.
    5. E: a `Sender<String>` is `Send`, which is how producers get their end of a channel.
- q: "Two threads each lock mutex `a` and then mutex `b`, always in that order. Which statement is true?"
  options: ["They can deadlock on each other", "They cannot deadlock on each other through these two locks", "Rust rejects this at compile time", "They have a data race"]
  answer: B
  solution: |
    1. A deadlock needs a cycle: someone holding `b` while waiting for `a`.
    2. With a single global order (`a` before `b`), whoever holds `b` already holds `a`, so nobody can hold `b` while waiting for `a`.
    3. Rust does not check lock order at all (C is false), and mutexes prevent data races (D is false).
- q: "What does `counter.fetch_add(1, Ordering::Relaxed)` on an `AtomicU64` guarantee?"
  options: ["That the increment is never lost, even with many threads", "That all other memory writes become visible to other threads first", "That the threads run in a fixed order", "Nothing; it is a data race"]
  answer: A
  solution: |
    1. Atomic read-modify-write operations are indivisible: no other thread can interleave between the load and the store.
    2. So every increment counts: A.
    3. `Relaxed` makes no promise about the ordering of *other* memory accesses (B needs `Release`/`Acquire`), and atomics impose no thread schedule (C). They are the opposite of a data race (D).
:::

## Exercises

Browser Python cannot run threads, so these exercises model concurrency deterministically:
you control the schedule, which is exactly what makes concurrency bugs easy to study.

:::exercise [easy] Counting schedules
Write `interleavings(a, b)` returning every way to merge the step lists `a` and `b` into one
list that keeps each thread's steps in its own order. The number of results should be
$\binom{m+n}{m}$, which is why testing every schedule of real threads is hopeless.

```python starter
def interleavings(a, b):
    pass
```

```python tests
from math import comb
assert interleavings([], []) == [[]]
assert interleavings(["a1"], ["b1"]) == [["a1", "b1"], ["b1", "a1"]]
assert len(interleavings(list("abc"), list("xy"))) == comb(5, 2) == 10
res = interleavings(["a1", "a2"], ["b1", "b2"])
assert len(res) == 6 and all(r.index("a1") < r.index("a2") and r.index("b1") < r.index("b2") for r in res)
assert len({tuple(r) for r in res}) == 6, "no duplicates"
assert len(interleavings(list(range(4)), list("wxyz"))) == 70
```

:::solution
```python
def interleavings(a, b):
    if not a:
        return [list(b)]
    if not b:
        return [list(a)]
    return ([[a[0]] + rest for rest in interleavings(a[1:], b)] +
            [[b[0]] + rest for rest in interleavings(a, b[1:])])
```
Every merged schedule starts with either `a`'s first step or `b`'s first step, and the rest
is a merge of what remains: a recursion that mirrors Pascal's rule
$\binom{m+n}{m} = \binom{m+n-1}{m-1} + \binom{m+n-1}{m}$. Two threads of just 20 steps each
have $\binom{40}{20} \approx 1.4 \times 10^{11}$ schedules. That is why concurrency bugs
escape testing, and why Rust's approach, ruling the bug class out by types rather than by
exploring schedules, scales.
:::
:::

:::exercise [easy] Replaying a schedule
Each thread increments a shared counter some number of times, and each increment is two steps:
a **load** of the counter into the thread's register, then a **store** of register + 1.
`run_schedule(schedule)` gets a list of thread ids, one per step (a thread's steps alternate
load, store, load, store, ...), and returns the final counter.

```python starter
def run_schedule(schedule):
    pass
```

```python tests
assert run_schedule([0, 0, 1, 1]) == 2
assert run_schedule([0, 1, 0, 1]) == 1, "both load 0: one update lost"
assert run_schedule([0, 1, 1, 0]) == 1
assert run_schedule([0, 0, 0, 0, 1, 1, 1, 1]) == 4
assert run_schedule([0, 1, 1, 1, 1, 0, 0, 0]) == 2, "thread 0 overwrites thread 1's two increments"
assert run_schedule([0, 1, 2, 0, 1, 2]) == 1
assert run_schedule([]) == 0
```

:::solution
```python
def run_schedule(schedule):
    counter = 0
    regs = {}
    steps = {}
    for t in schedule:
        n = steps.get(t, 0)
        if n % 2 == 0:
            regs[t] = counter          # load
        else:
            counter = regs[t] + 1      # store the stale value + 1
        steps[t] = n + 1
    return counter
```
The bug lives in the gap between load and store: any store by another thread in that gap is
overwritten by a value computed from stale data. The fifth test is the dramatic case: thread
1's two increments vanish because thread 0 loaded before them and stored after. A `Mutex`
closes the gap by making load and store one critical section; an atomic `fetch_add` closes
it in hardware with a single indivisible instruction.
:::
:::

:::exercise [medium] Send and Sync, mechanically
Write `send_sync(t)` returning a pair `(is_send, is_sync)` for a type written as a string. Leaf
types `i32`, `u64`, `f64`, `bool`, `char`, `String`, `AtomicU64` are both. Then, with `T`'s
answers written $S_T$ and $Y_T$:

* `Vec<T>`, `Box<T>`, `Option<T>`: $(S_T, Y_T)$; `Rc<T>`: (no, no); raw pointers `*const T`,
  `*mut T`: (no, no);
* `Arc<T>`: both equal to $S_T \wedge Y_T$; `Mutex<T>`: $(S_T, S_T)$;
  `RwLock<T>`: $(S_T, S_T \wedge Y_T)$; `RefCell<T>`, `Cell<T>`: $(S_T, \text{no})$;
* `&T`: $(Y_T, Y_T)$; `&mut T`: $(S_T, Y_T)$.

```python starter
LEAF = {"i32", "u64", "bool", "String", "AtomicU64", "f64", "char"}

def send_sync(t):
    pass
```

```python tests
assert send_sync("i32") == (True, True)
assert send_sync("Rc<i32>") == (False, False)
assert send_sync("Arc<i32>") == (True, True)
assert send_sync("RefCell<i32>") == (True, False)
assert send_sync("Arc<RefCell<i32>>") == (False, False), "the lesson's error: Arc needs Sync contents"
assert send_sync("Arc<Mutex<Vec<String>>>") == (True, True), "the standard shared-state type"
assert send_sync("Mutex<RefCell<i32>>") == (True, True), "a Mutex makes a Send type Sync"
assert send_sync("RwLock<Cell<u64>>") == (True, False), "readers share: contents must be Sync"
assert send_sync("&RefCell<i32>") == (False, False), "&T is Send only if T is Sync"
assert send_sync("&mut RefCell<i32>") == (True, False)
assert send_sync("Vec<Rc<String>>") == (False, False)
assert send_sync("Box<*const u64>") == (False, False)
assert send_sync("Mutex<Rc<i32>>") == (False, False), "a Mutex cannot fix a type that is not Send"
assert send_sync("Option<&i32>") == (True, True)
```

:::hint
Handle prefixes first (`&mut `, `&`, `*const `, `*mut `), then split `Name<inner>` at the first
`<` and drop the final `>`. Recurse on the inner type, then apply the table.
:::

:::solution
```python
LEAF = {"i32", "u64", "bool", "String", "AtomicU64", "f64", "char"}

def send_sync(t):
    t = t.strip()
    if t in LEAF:
        return (True, True)
    if t.startswith("&mut "):
        return send_sync(t[5:])
    if t.startswith("&"):
        s, y = send_sync(t[1:])
        return (y, y)
    if t.startswith("*const ") or t.startswith("*mut "):
        return (False, False)
    name, inner = t.split("<", 1)
    s, y = send_sync(inner[:-1])
    if name in ("Vec", "Box", "Option"):
        return (s, y)
    if name == "Rc":
        return (False, False)
    if name == "Arc":
        return (s and y, s and y)
    if name == "Mutex":
        return (s, s)
    if name == "RwLock":
        return (s, s and y)
    if name in ("RefCell", "Cell"):
        return (s, False)
    raise ValueError(f"unknown type {t}")
```
Each rule has a reason. `Arc<T>` lets several threads hold `&T` at once, so `T` must be
`Sync`; and the last `Arc` to be dropped, in any thread, drops `T`, so `T` must be `Send`.
`Mutex<T>` gives one thread at a time exclusive access, which needs only `T: Send` for the
mutex to be shared, which is why it turns a non-`Sync` `RefCell` into something shareable.
`RwLock` lets several readers hold `&T` simultaneously, so it also needs `T: Sync`. `&T` being
sendable is the definition of `Sync`. The compiler derives all of this from a handful of
`unsafe impl` declarations in the standard library plus the automatic rule "a struct is
`Send`/`Sync` if all its fields are": a type-level proof of thread safety.
:::
:::

:::exercise [medium] Finding lock-order cycles
A potential deadlock exists when threads can acquire locks in a cyclic order. Each thread is
a list of operations `"lock X"` and `"unlock X"`. Build the **lock-order graph**: an edge
`A -> B` whenever some thread acquires `B` while holding `A`. Write `lock_order_cycle(threads)`
returning a cycle as a list of lock names that starts and ends with the same lock, such as
`["a", "b", "a"]`, or `None`. Search from locks in sorted order and visit neighbours in sorted
order, so the answer is deterministic.

```python starter
def lock_order_cycle(threads):
    pass
```

```python tests
t1 = ["lock a", "lock b", "unlock b", "unlock a"]
t2 = ["lock b", "lock a", "unlock a", "unlock b"]
assert lock_order_cycle([t1, t1]) is None
assert lock_order_cycle([t1, t2]) == ["a", "b", "a"]
assert lock_order_cycle([["lock a", "unlock a", "lock b", "unlock b"],
                         ["lock b", "unlock b", "lock a", "unlock a"]]) is None, "never held together"
t3 = ["lock c", "lock a", "unlock a", "unlock c"]
assert lock_order_cycle([["lock a", "lock b", "unlock b", "unlock a"],
                         ["lock b", "lock c", "unlock c", "unlock b"], t3]) == ["a", "b", "c", "a"]
assert lock_order_cycle([["lock a", "lock b", "lock c", "unlock c", "unlock b", "unlock a"],
                         ["lock c", "lock d", "unlock d", "unlock c"]]) is None
assert lock_order_cycle([]) is None
```

:::hint
Track the list of locks each thread currently holds while walking its operations. For cycle
detection use depth-first search with three states (unvisited, on the current path, finished):
meeting a lock that is on the current path closes a cycle, and the path from that lock onward
is the cycle.
:::

:::solution
```python
def lock_order_cycle(threads):
    edges = {}
    for seq in threads:
        held = []
        for op in seq:
            kind, lock = op.split()
            if kind == "lock":
                for h in held:
                    edges.setdefault(h, set()).add(lock)
                held.append(lock)
            else:
                held.remove(lock)

    state = {}
    def dfs(u, path):
        state[u] = "active"
        path.append(u)
        for v in sorted(edges.get(u, ())):
            if state.get(v) == "active":
                return path[path.index(v):] + [v]
            if v not in state:
                cycle = dfs(v, path)
                if cycle:
                    return cycle
        state[u] = "done"
        path.pop()
        return None

    for u in sorted(edges):
        if u not in state:
            cycle = dfs(u, [])
            if cycle:
                return cycle
    return None
```
A cycle in the lock-order graph is a *potential* deadlock: it is found even if the test run
never actually deadlocked, because it only needs each thread's acquisition order, not an
unlucky schedule. This is how lock-order checkers such as the Linux kernel's lockdep work. The
three-lock example shows why reviewing code pairwise is not enough: no two threads conflict
directly, yet `a -> b -> c -> a` can deadlock all three. Acyclic means safe: if every thread
acquires locks consistently with one global order, the graph is a sub-graph of that order and
has no cycle.
:::
:::

:::exercise [hard] The Eraser lockset algorithm
Rust prevents data races by construction; tools for C and C++ detect them at run time. Write
`eraser(trace)`, a simplified version of the Eraser algorithm (Savage and others, 1997). The
trace is a list of `(thread, op, arg)` with `op` in `lock`, `unlock`, `read`, `write`. For each
variable:

* It starts **exclusive** to the first thread that accesses it; that thread's accesses are not
  checked.
* The first access by a different thread makes it **shared**: its **candidate set** becomes the
  set of locks that thread holds at that moment.
* Every later access, by any thread, intersects the candidate set with the accessing thread's
  held locks.
* When the candidate set becomes empty, report the variable (once). Return the reported
  variables in order of detection.

```python starter
def eraser(trace):
    pass
```

```python tests
ok_trace = [(1, "lock", "m"), (1, "write", "x"), (1, "unlock", "m"),
            (2, "lock", "m"), (2, "write", "x"), (2, "unlock", "m")]
assert eraser(ok_trace) == []
assert eraser([(1, "write", "x"), (2, "write", "x")]) == ["x"]
assert eraser([(1, "write", "x"), (1, "read", "x"), (1, "write", "x")]) == [], "one thread alone needs no lock"
assert eraser([(1, "write", "x"), (2, "lock", "m"), (2, "read", "x"), (2, "unlock", "m"),
               (1, "lock", "m"), (1, "write", "x"), (1, "unlock", "m")]) == [], "x was handed over, then always used under m"
assert eraser([(1, "lock", "a"), (1, "write", "x"), (1, "unlock", "a"),
               (2, "lock", "b"), (2, "write", "x"), (2, "unlock", "b"),
               (1, "lock", "a"), (1, "write", "x"), (1, "unlock", "a")]) == ["x"], "different locks protect nothing"
trace = [(1, "lock", "m"), (1, "write", "y"), (1, "unlock", "m"), (1, "write", "z"),
         (2, "lock", "m"), (2, "write", "y"), (2, "write", "z"), (2, "unlock", "m"),
         (1, "write", "z")]
assert eraser(trace) == ["z"]
```

:::hint
Keep three dictionaries: the set of locks each thread holds, each variable's exclusive owner,
and each variable's candidate set (present only once the variable is shared). An access is
"checked" when the variable is already shared or the accessing thread is not its owner.
:::

:::solution
```python
def eraser(trace):
    held = {}       # thread -> set of locks it holds
    owner = {}      # variable -> exclusive owner thread
    cands = {}      # variable -> candidate lock set, once shared
    races = []
    for t, op, arg in trace:
        h = held.setdefault(t, set())
        if op == "lock":
            h.add(arg)
        elif op == "unlock":
            h.discard(arg)
        else:
            x = arg
            if x not in owner:
                owner[x] = t                     # first touch: exclusive
            elif x in cands or owner[x] != t:
                if x not in cands:
                    cands[x] = set(h)            # becomes shared
                else:
                    cands[x] &= h                # refine
                if not cands[x] and x not in races:
                    races.append(x)
    return races
```
The candidate set holds the locks that have protected *every* shared access so far; if it
becomes empty, no single lock consistently guards the variable, so some schedule can race.
Like the lock-order checker, Eraser finds bugs that did not happen in the observed run, but
it can also report false alarms (for example, data protected by a protocol other than locks),
and it only checks paths the test executed. The exclusive phase avoids alarms for variables
that are initialised by one thread and then handed over. Compare Rust: the compiler requires
the protecting lock to *own* the data (`Mutex<T>`), so "this variable is always accessed
under that lock" is not a property inferred from traces but a fact of the types.
:::
:::

:::exercise [hard] A tiny model checker
Explore **every** schedule of a few threads exhaustively. Each thread is a list of operations:
`"load"` (copy the shared counter into the thread's register), `"store"` (set the counter to
register + 1), `"lock X"` (wait until `X` is free, then take it) and `"unlock X"`. Write
`explore(threads)` returning `(finals, deadlock)`: the set of counter values in which all
threads can finish, and whether some reachable state has unfinished threads none of which can
move.

```python starter
def explore(threads):
    pass
```

```python tests
inc = ["load", "store"]
assert explore([inc, inc]) == ({1, 2}, False)
locked = ["lock m", "load", "store", "unlock m"]
assert explore([locked, locked]) == ({2}, False)
assert explore([locked, locked, locked]) == ({3}, False)
assert explore([inc, inc, inc]) == ({1, 2, 3}, False)
assert explore([locked, inc]) == ({1, 2}, False), "a lock only helps if everyone takes it"
ab = ["lock a", "lock b", "load", "store", "unlock b", "unlock a"]
ba = ["lock b", "lock a", "load", "store", "unlock a", "unlock b"]
assert explore([ab, ba]) == ({2}, True), "some schedules finish, some deadlock"
assert explore([ab, ab]) == ({2}, False)
assert explore([inc * 2, inc * 2]) == ({2, 3, 4}, False)
```

:::hint
A state is `(program counters, registers, set of held locks, counter)`, all hashable (tuples
and a `frozenset`). From each state, try to advance each unfinished thread by one operation;
a `lock` on a held lock cannot move. Depth-first search with a `seen` set of states. If no
thread can move: all finished means record the counter, otherwise it is a deadlock.
:::

:::solution
```python
def explore(threads):
    finals, deadlock = set(), False
    seen = set()

    def step(pcs, regs, locks, counter):
        nonlocal deadlock
        key = (pcs, regs, locks, counter)
        if key in seen:
            return
        seen.add(key)
        moved = False
        for i, prog in enumerate(threads):
            if pcs[i] == len(prog):
                continue
            kind, *arg = prog[pcs[i]].split()
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if kind == "lock":
                if arg[0] in locks:
                    continue                      # blocked
                moved = True
                step(npcs, regs, locks | {arg[0]}, counter)
            elif kind == "unlock":
                moved = True
                step(npcs, regs, locks - {arg[0]}, counter)
            elif kind == "load":
                moved = True
                step(npcs, regs[:i] + (counter,) + regs[i + 1:], locks, counter)
            elif kind == "store":
                moved = True
                step(npcs, regs, locks, regs[i] + 1)
        if not moved:
            if all(pcs[i] == len(p) for i, p in enumerate(threads)):
                finals.add(counter)
            else:
                deadlock = True

    n = len(threads)
    step(tuple([0] * n), tuple([0] * n), frozenset(), 0)
    return finals, deadlock
```
This is **explicit-state model checking**, the technique behind tools such as SPIN and TLA+'s
TLC, and, closer to home, **loom**, a Rust crate that runs a concurrent Rust test under every
interleaving its model permits. The `seen` set merges schedules that reach the same state,
which is what keeps exploration feasible for small models. The results show the whole story
of this lesson: unlocked increments lose updates; consistently locked ones never do; a lock
that only one thread takes protects nothing; and two locks taken in opposite orders produce a
deadlock in some schedules, even though every run you happened to try might have finished.
:::
:::

:::summary
- `thread::spawn` runs a `'static` closure on a new thread; use `move` closures to give threads ownership, and `join` to wait for results (a panicking thread gives `Err`).
- A **data race** is unsynchronised concurrent access with at least one write; Rust excludes it with the same rule as lesson 3, aliasing XOR mutability, applied across threads.
- `Send` (safe to move to another thread) and `Sync` (safe to share by reference) are automatic marker traits; `Rc`, `Cell` and `RefCell` lack them, and the compiler refuses to let them cross threads (E0277).
- Share state with `Arc<Mutex<T>>` (the lock owns the data, the guard unlocks on drop), `RwLock` for read-mostly data, and atomics like `AtomicU64` for counters and flags.
- Channels (`mpsc`) move ownership of messages between threads; receiving ends when all senders are dropped; bounded channels give backpressure.
- `thread::scope` lets threads borrow local data, ideal for splitting slices; the rayon crate automates data parallelism.
- Rust does not prevent deadlocks or higher-level race conditions; use a global lock order and hold one guard across check-then-act.
:::
