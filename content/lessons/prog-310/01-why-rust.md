---
title: "Why Rust?"
minutes: 70
objectives:
  - "Explain the trade-off between manual memory management and garbage collection, and the third option Rust takes"
  - "Name the classes of memory bug that Rust rules out at compile time, and those it turns into run-time panics"
  - "Read and write small Rust programs with `let`, `mut`, functions, `if`, loops and blocks as expressions"
  - "Read a Rust compiler error: its code, its labelled spans and its suggested fix"
---

In 2019 Microsoft's security team reported that about 70% of the security vulnerabilities
it fixed each year were **memory-safety bugs**: use-after-free, buffer overflows, double
frees and their relatives. The Chromium browser team found the same 70% figure a year
later. Then Google published something more hopeful: in Android, as new code was written
in memory-safe languages (mostly Rust and Kotlin) instead of C and C++, the share of
vulnerabilities that were memory-safety bugs fell from 76% in 2019 to 24% in 2024. You
spent the whole of prog-211 learning to avoid these bugs in C by care and discipline, with
Valgrind and AddressSanitizer as a safety net. This module is about a language that
makes most of them impossible to compile, without giving up the speed and control of C.
This first lesson explains what that promise means, what it costs, and how to read your
first Rust programs.

## Two old bargains and a third

Every program that builds data structures at run time has to answer one question: **who
frees the memory, and when?** For fifty years there were two main answers.

**Manual management** (C, C++). You call `malloc` and `free` yourself. You get full control
and predictable performance, with no hidden pauses. The price is that every `free` is a
promise you can break: free too early and you get a **use-after-free**; free twice and you
get a **double free**; never free and you get a **leak**. The compiler checks none of it.

**Garbage collection** (Python, Java, Go, JavaScript). A run-time system, the **garbage
collector** (GC), finds memory that no live variable can reach any more and frees it for
you. Use-after-free and double free disappear. The price is paid at run time: extra memory
headroom, CPU time spent tracing or counting references, and in many collectors pauses
whose timing you do not control. Python uses **reference counting** (each object counts
the references to it and is freed when the count hits zero) plus a cycle collector:

```python run
import sys

data = [1, 2, 3]
print("references to the list:", sys.getrefcount(data) - 1)   # -1: getrefcount's own argument
alias = data
print("after alias = data:     ", sys.getrefcount(data) - 1)
del alias
print("after del alias:        ", sys.getrefcount(data) - 1)
```

Every assignment in Python updates a counter like this, behind your back. That bookkeeping
is cheap for one object and expensive for billions, and it is why a Python list of a
million integers uses several times more memory than a C array of the same numbers.

**Rust** takes a third route. Each value has exactly one **owner**, a variable responsible
for it. When the owner goes out of scope, the value is freed, automatically, at a point the
compiler knows exactly. Other code may **borrow** the value through references, and the
compiler checks, before the program ever runs, that no borrow outlives the value and that
nobody changes the value while someone else is reading it. There is no garbage collector
and no reference count (unless you ask for one), so freeing costs what a hand-written
`free` costs. The bookkeeping happens at compile time, inside a part of the compiler
called the **borrow checker**.

| | C | Python | Rust |
|---|---|---|---|
| Who frees memory | you, by hand | the garbage collector | the compiler inserts the free when the owner's scope ends |
| Use-after-free, double free | possible; found by tools, if at all | impossible | rejected at compile time |
| Run-time cost of memory management | none beyond the allocator | counting/tracing, pauses | none beyond the allocator |
| Out-of-bounds index | undefined behaviour | `IndexError` | a **panic** (a clean, defined crash) |
| Data race between threads | undefined behaviour | prevented by the GIL, mostly | rejected at compile time |

A **panic** in Rust is a controlled stop: the thread unwinds its stack, freeing everything
it owns, prints a message, and the program exits with an error code. Unlike undefined
behaviour, it never silently corrupts memory or keeps running with garbage.

:::definition Zero-cost abstraction
An abstraction is **zero-cost** when using it is no slower than the code you would have
written by hand without it. Bjarne Stroustrup's phrasing for C++: "what you don't use, you
don't pay for; what you do use, you couldn't hand-code any better." Rust's ownership
checks, generics and iterators are designed this way: they exist only at compile time.
:::

## A first look at Rust

Rust programs are built with **Cargo**, Rust's build tool and package manager. `cargo new
hello` creates a project whose `src/main.rs` holds a starter program; `cargo run` compiles
and runs it. Here is a slightly bigger program to read line by line:

```rust
fn main() {
    let x = 5;
    let y = {
        let x_squared = x * x;
        x_squared + 1          // no semicolon: this is the block's value
    };
    let parity = if y % 2 == 0 { "even" } else { "odd" };
    println!("y = {y} is {parity}");
    let mut n = 27u64;
    let mut steps = 0;
    while n != 1 {
        n = if n % 2 == 0 { n / 2 } else { 3 * n + 1 };
        steps += 1;
    }
    println!("27 reaches 1 after {steps} steps");
    for i in 1..=3 {
        println!("{i} squared is {}", i * i);
    }
}
```

```text
y = 26 is even
27 reaches 1 after 111 steps
1 squared is 1
2 squared is 4
3 squared is 9
```

What to notice, compared with C and Python:

* **`fn main()`** is the entry point, as in C. Braces delimit blocks, as in C.
* **`let`** introduces a variable. Its type is **inferred** when the compiler can work it
  out (`x` is `i32`, Rust's default integer); you can write it explicitly with
  `let x: i32 = 5;`. Rust is statically typed like C: every variable has one type, fixed at
  compile time.
* Variables are **immutable by default**. To change one you must say so: `let mut n`.
* **Blocks are expressions.** A block `{ ... }` has a value: the value of its last
  expression, if that expression has *no* semicolon. So `y` gets `26`. The same is true of
  `if`/`else`, which is why `parity` needs no ternary operator.
* **`println!`** has a `!` because it is a **macro**, code that expands into other code at
  compile time. `{y}` inside the string prints the variable `y`; `{}` takes the next
  argument. The macro checks the format string against the arguments at compile time, so a
  mismatch like C's `printf("%d", "text")` cannot compile.
* `27u64` is the literal 27 with type `u64` (unsigned 64-bit). Integer types name their size:
  `i8`, `i16`, `i32`, `i64`, `i128` and unsigned `u8` to `u128`, plus `usize`, the
  pointer-sized unsigned type used for lengths and indices.
* `1..=3` is an inclusive **range** (1, 2, 3); `1..3` would exclude the 3, like Python's
  `range(1, 3)`.

A function with parameters and a return type looks like this; the type of every parameter
must be written out, because Rust infers types inside functions but never across their
signatures:

```rust
fn sum_even_squares(xs: &[i64]) -> i64 {
    let mut total = 0;
    for &x in xs {
        if x % 2 == 0 {
            total += x * x;
        }
    }
    total
}

fn main() {
    let data = vec![1, 2, 3, 4, 5, 6];
    println!("sum of even squares = {}", sum_even_squares(&data));
}
```

```text
sum of even squares = 56
```

`vec![...]` builds a `Vec<i64>`, a growable array on the heap (the dynamic array you built by
hand in prog-211). `&data` lends it to the function as a **slice**, `&[i64]`: a pointer plus
a length, so the function can see the numbers but not keep or change them. The last line
of the function, `total` without a semicolon, is its return value. You will learn exactly
what `&` means in lesson 3; for now read it as "let the function look at this".

## The compiler as a teacher

Rust's compiler rejects more programs than C's, so you will read many error messages. They
are unusually good, and learning to read them is the single most useful Rust skill. Try to
change an immutable variable:

```rust
fn main() {
    let count = 0;
    count = count + 1;
    println!("{count}");
}
```

```text
error[E0384]: cannot assign twice to immutable variable `count`
 --> a2.rs:3:5
  |
2 |     let count = 0;
  |         ----- first assignment to `count`
3 |     count = count + 1;
  |     ^^^^^^^^^^^^^^^^^ cannot assign twice to immutable variable
  |
help: consider making this binding mutable
  |
2 |     let mut count = 0;
  |         +++
```

Read it in four parts:

1. **The code and headline.** `E0384` is an error code; `rustc --explain E0384` prints a page
   explaining it with examples. The headline says what rule was broken.
2. **The location.** `a2.rs:3:5` is file, line, column.
3. **The labelled spans.** `^^^^` marks the offending code; `----` marks related code, with
   a label saying why it matters. Many borrow errors show three or four labels that tell a
   little story: "borrowed here", "moved here", "used here".
4. **The `help`.** Often an exact fix, with `+++` under the characters to add. It is
   usually, but not always, the fix you want: the compiler suggests the smallest change
   that compiles, not necessarily the best design.

Uninitialised variables, a classic source of undefined behaviour in C (prog-211 lesson 8),
are simply refused:

```rust
fn main() {
    let x: i32;
    println!("{}", x);
}
```

```text
error[E0381]: used binding `x` isn't initialized
 --> a5.rs:3:20
  |
2 |     let x: i32;
  |         - binding declared here but left uninitialized
3 |     println!("{}", x);
  |                    ^ `x` used here but it isn't initialized
```

:::example Iterator invalidation: Python, C and Rust
**Problem.** Remove every even number from a list while looping over it. This is a classic
bug, called **iterator invalidation**: changing a collection while something is walking
through it. Compare what three languages do.

**Plan.** Run the Python version, reason about the C version, then compile the Rust version.

**Solution.**

1. Python runs the loop and gives a wrong answer silently:

```python run
nums = [2, 4, 5, 6]
for x in nums:
    if x % 2 == 0:
        nums.remove(x)
print(nums)      # we wanted [5]
```

   The list iterator keeps an index. Removing `2` shifts `4` into position 0, the iterator
   moves on to position 1 and never sees the `4`. The result is `[4, 5]`.

2. In C, the equivalent with a dynamic array that *grows* while you iterate is worse: if
   appending calls `realloc` and the block moves, the loop's pointer now points into freed
   memory. That is a use-after-free, and it might "work" for years.

3. Rust refuses to compile it. Here we append to a vector while iterating over it:

```rust
fn main() {
    let mut v = vec![1, 2, 3, 4];
    for x in &v {
        if *x % 2 == 0 {
            v.push(*x * 10);
        }
    }
    println!("{:?}", v);
}
```

```text
error[E0502]: cannot borrow `v` as mutable because it is also borrowed as immutable
 --> a1.rs:5:13
  |
3 |     for x in &v {
  |              --
  |              |
  |              immutable borrow occurs here
  |              immutable borrow later used here
4 |         if *x % 2 == 0 {
5 |             v.push(*x * 10);
  |             ^^^^^^^^^^^^^^^ mutable borrow occurs here
```

**Check.** The error names the exact rule: while the loop holds a shared ("immutable")
borrow of `v`, nobody may take a mutable borrow to change it. The fix is to build a new
vector (`let evens: Vec<i32> = v.iter().filter(...)...`) or to use `v.retain(|x| x % 2 != 0)`,
a method designed to remove elements safely. Rust turned a silent wrong answer (Python) or
memory corruption (C) into a compile error.
:::

## What Rust rules out, and what it does not

The rule behind that error is the heart of the language:

:::important Aliasing XOR mutability
At any moment, a value may have **either** any number of readers (shared references,
written `&T`) **or** exactly one writer (a mutable reference, `&mut T`), **never both**.
:::

**Aliasing** means two names that refer to the same memory. Aliasing alone is harmless, and
mutation alone is harmless; the bugs come from the combination, when one name changes or
frees memory that another name is still using. Here is that rule as a tiny Python checker,
which tracks the live borrows of a single value:

```python run
def check(events):
    """events: ('shared', name), ('mut', name) or ('end', name)."""
    shared, mut = set(), None
    for i, (kind, name) in enumerate(events):
        if kind == "shared":
            if mut is not None:
                return f"event {i}: cannot borrow shared while {mut} is a live &mut"
            shared.add(name)
        elif kind == "mut":
            if mut is not None or shared:
                return f"event {i}: cannot borrow &mut while {sorted(shared) or mut} live"
            mut = name
        elif kind == "end":
            shared.discard(name)
            if mut == name:
                mut = None
    return "ok"

print(check([("shared", "a"), ("shared", "b"), ("end", "a"), ("end", "b"), ("mut", "w")]))
print(check([("shared", "loop"), ("mut", "push")]))      # the iterator example
print(check([("mut", "w"), ("shared", "r")]))
```

Here is what the rule, together with ownership and a few run-time checks, buys you. Compare
it with the C bugs you met in prog-211:

| Bug class (prog-211) | Rust's answer | When |
|---|---|---|
| Use-after-free, dangling pointer | borrow checker: a reference cannot outlive its value | compile time |
| Double free | each value has one owner, freed once | compile time |
| Uninitialised read | every variable must be initialised before use | compile time |
| Null pointer dereference | no null references; "maybe absent" is `Option<T>` (lesson 4) | compile time |
| Data race | `Send`/`Sync` traits and borrowing rules (lesson 7) | compile time |
| Iterator invalidation | aliasing XOR mutability | compile time |
| Buffer overflow | bounds check on every index | run time (panic) |
| Integer overflow | panic in debug builds, wraps in release builds | run time |
| Memory leak | not prevented (leaking is "safe"), but rare in practice | none |
| Deadlock, logic errors | not prevented | none |

Bounds checks happen at run time, because the index is often not known until then:

```rust
fn main() {
    let v = vec![10, 20, 30];
    let i = v.len() + 2;
    println!("{}", v[i]);
}
```

```text
thread 'main' (15303) panicked at a4.rs:4:21:
index out of bounds: the len is 3 but the index is 5
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

(The number after `'main'` is the thread's id and changes from run to run; older Rust
versions do not print it.) When you would rather handle a missing element than crash,
`v.get(i)` returns an `Option` that is either `Some(&value)` or `None`.

Integer overflow is treated specially. A **debug build** (`cargo build`, the default while
developing) checks every arithmetic operation and panics with `attempt to add with overflow`.
A **release build** (`cargo build --release`) leaves the checks out for speed and wraps
around in two's complement, which is *defined* behaviour in Rust, unlike signed overflow in C.
When you want a particular behaviour regardless of build, say so:

```rust
fn main() {
    let small: u8 = 250;
    println!("checked:  {:?}", small.checked_add(10));
    println!("wrapping: {}", small.wrapping_add(10));
    println!("saturate: {}", small.saturating_add(10));
}
```

```text
checked:  None
wrapping: 4
saturate: 255
```

:::aside Safe and unsafe Rust
Everything above is about **safe Rust**, the default. A small, clearly marked subset,
**unsafe Rust**, lets you dereference raw pointers and call C code; the compiler then trusts
you, exactly as a C compiler does. The point is not that unsafe code never exists, but that
it is rare, fenced in with the keyword `unsafe`, and wrapped in safe interfaces, so a
memory bug can only come from those few lines. Lesson 8 shows how this works.
:::

## The costs

Rust is not free of trade-offs, and it is worth being honest about them before you invest a
module in it.

* **A steep start.** Programs that are fine in C or Python are rejected until you learn to
  structure data so ownership is clear. Linked structures with many parents (doubly linked
  lists, graphs with back-pointers) need different designs: indices into a vector, or
  reference-counted pointers. Most learners report a few frustrating weeks, after which the
  borrow checker starts to feel like a reviewer catching real bugs.
* **Slow compiles.** Generics are compiled separately for each type they are used with
  (lesson 5), and the checks take time. Large Rust projects compile more slowly than
  equivalent C or Go.
* **Leaks and deadlocks remain possible**, as do logic bugs. Safety is about memory and
  data races, not correctness in general.
* **A younger ecosystem** than C's, though its package registry, crates.io, is large, and
  Cargo is far easier than C's build systems.

In return you get C-like speed, no garbage collector (so Rust runs in kernels, embedded
devices and browsers via WebAssembly), whole classes of bugs removed, and a type system that
makes large refactors safe. Rust has been used in the Linux kernel since version 6.1, in
Firefox, in Android, and in the core of many cloud services.

:::warning Common mistakes when starting Rust
1. **Forgetting `mut`.** Every variable you change needs `let mut`. Error E0384 tells you.
2. **A stray semicolon at the end of a function.** `fn f() -> i32 { 5; }` fails with
   "mismatched types: expected `i32`, found `()`": the semicolon turns the expression `5`
   into a statement, so the block's value is `()`, the empty **unit** type. Delete the
   semicolon.
3. **Mixing integer types.** `let a: i32 = 1; let b: i64 = 2; a + b` does not compile:
   Rust never converts between numeric types implicitly. Write `a as i64 + b` or, better,
   `i64::from(a) + b`, which cannot lose information.
4. **Indexing with the wrong type.** Indices must be `usize`. `v[i]` with `i: i32` fails;
   use `usize` for anything that counts or indexes.
5. **Fighting the borrow checker with `.clone()` everywhere.** Cloning makes errors go
   away by copying data. Sometimes that is right; often it hides a design problem. Read the
   error's story first.
6. **Thinking a release build is "the same but faster".** Overflow checks vanish in release
   builds, so test in debug mode, and use `checked_`, `wrapping_` or `saturating_` methods
   where overflow is possible on purpose.
:::

:::quiz Quick check
- q: "What does this Rust function return? `fn f() -> i32 { let a = 3; a * 2 }`"
  options: ["`6`", "`()`", "It does not compile because there is no `return`", "`3`"]
  answer: A
  solution: |
    1. The last line `a * 2` has no semicolon, so it is the block's value.
    2. `a` is 3, so the value is 6, which matches the return type `i32`.
    3. A `return` keyword is only needed to leave early; B would need a trailing semicolon; D ignores the multiplication.
- q: "Which bugs does safe Rust reject at compile time? Select all that apply."
  type: multi
  options: ["Use-after-free", "Reading an uninitialised variable", "Indexing past the end of a `Vec` with a run-time index", "Changing a vector while iterating over it", "A deadlock between two mutexes"]
  answer: [A, B, D]
  solution: |
    1. Use-after-free (A) is caught by the borrow checker: a reference may not outlive its value.
    2. Uninitialised reads (B) are error E0381.
    3. An out-of-bounds index (C) depends on run-time values, so it is caught at run time with a panic, not at compile time.
    4. Changing a vector while iterating (D) breaks aliasing XOR mutability: error E0502.
    5. Deadlocks (E) are not prevented at all; they are a logic error.
- q: "`let x: u8 = 255; let y = x + 1;` with `x` read from input at run time. What happens in a debug build and in a release build?"
  options: ["Both panic", "Debug panics; release gives `0`", "Debug gives `0`; release panics", "Both give `256`"]
  answer: B
  solution: |
    1. A `u8` holds 0 to 255, so 255 + 1 overflows.
    2. Debug builds check arithmetic and panic with "attempt to add with overflow".
    3. Release builds omit the check and wrap around: 256 mod 256 = 0.
    4. 256 cannot be stored in a `u8`, so D is impossible.
- q: "Why does the aliasing XOR mutability rule forbid `v.push(...)` inside `for x in &v`?"
  options: ["Because `push` might reallocate the buffer the loop is reading, leaving `x` dangling", "Because vectors are immutable in Rust", "Because `for` loops cannot contain function calls", "Because `push` is slow"]
  answer: A
  solution: |
    1. The loop holds a shared borrow of `v` for its whole duration.
    2. `push` needs a mutable borrow, and may move the elements to a larger heap block.
    3. The loop's reference would then point into freed memory: exactly the use-after-free the rule prevents.
    4. B is wrong (`let mut v` is mutable); C and D are not rules of Rust.
:::

## Exercises

The exercises model Rust's rules in Python, so you can run and test them here. Rust code
cannot run in the browser; to try the Rust snippets, install Rust with the official
`rustup` installer and use `cargo new` on your own machine.

:::exercise [easy] Checked indexing
Model Rust's two ways of indexing a vector. `get(v, i)` returns `v[i]` if `0 <= i < len(v)`
and `None` otherwise (like `v.get(i)`). `index(v, i)` returns `v[i]` or raises the provided
`Panic` exception with the message `index out of bounds: the len is L but the index is I`.
Note that Python's negative indices must **not** work: a `usize` cannot be negative.

```python starter
class Panic(Exception):
    pass

def get(v, i):
    pass

def index(v, i):
    pass
```

```python tests
v = [10, 20, 30]
assert get(v, 0) == 10 and get(v, 2) == 30
assert get(v, 3) is None, "past the end gives None"
assert get(v, -1) is None, "negative indices are not allowed"
assert index(v, 1) == 20
try:
    index(v, 5)
    assert False, "index 5 should panic"
except Panic as e:
    assert str(e) == "index out of bounds: the len is 3 but the index is 5", str(e)
try:
    index([], 0)
    assert False, "indexing an empty vector should panic"
except Panic as e:
    assert "the len is 0" in str(e)
```

:::solution
```python
class Panic(Exception):
    pass

def get(v, i):
    if 0 <= i < len(v):
        return v[i]
    return None

def index(v, i):
    if not 0 <= i < len(v):
        raise Panic(f"index out of bounds: the len is {len(v)} but the index is {i}")
    return v[i]
```
Both functions do the same comparison; they differ only in what happens on failure.
`get` makes the failure a value the caller must handle, and `index` makes it a crash. Rust
offers both because sometimes an out-of-range index is an expected case (searching) and
sometimes it is a bug (then crashing loudly is the safe choice). The check `0 <= i` stands in
for Rust's type system: a `usize` simply has no negative values.
:::
:::

:::exercise [easy] Three kinds of u8 addition
Write `checked_add_u8(a, b)`, `wrapping_add_u8(a, b)` and `saturating_add_u8(a, b)` for
`a`, `b` in 0..=255, matching Rust's `u8` methods: `checked` returns `None` on overflow,
`wrapping` wraps modulo 256, `saturating` sticks at 255.

```python starter
def checked_add_u8(a, b):
    pass

def wrapping_add_u8(a, b):
    pass

def saturating_add_u8(a, b):
    pass
```

```python tests
assert checked_add_u8(250, 10) is None
assert checked_add_u8(250, 5) == 255
assert wrapping_add_u8(250, 10) == 4, "matches the Rust output in the lesson"
assert saturating_add_u8(250, 10) == 255
assert wrapping_add_u8(255, 255) == 254
for a in range(0, 256, 17):
    for b in range(0, 256, 13):
        s = a + b
        assert checked_add_u8(a, b) == (s if s <= 255 else None)
        assert saturating_add_u8(a, b) == min(s, 255)
```

:::solution
```python
def checked_add_u8(a, b):
    s = a + b
    return s if s <= 255 else None

def wrapping_add_u8(a, b):
    return (a + b) % 256

def saturating_add_u8(a, b):
    return min(a + b, 255)
```
Python integers never overflow, so we compute the exact sum and then decide what Rust would
do. Wrapping is arithmetic modulo $2^8$: that is what the hardware's adder does when it
throws away the carry out of the top bit. Saturating arithmetic is common in audio and
image code, where a too-loud sample should clip at the maximum rather than wrap to silence.
:::
:::

:::exercise [medium] Debug and release builds
Write `add_i32(a, b, build)` that models `a + b` on two `i32` values. In a `"debug"` build it
raises `Panic("attempt to add with overflow")` if the true sum is outside
$[-2^{31}, 2^{31}-1]$; in a `"release"` build it wraps in two's complement. Then write
`mul_i32` the same way (message `attempt to multiply with overflow`).

```python starter
class Panic(Exception):
    pass

def add_i32(a, b, build):
    pass

def mul_i32(a, b, build):
    pass
```

```python tests
MAX, MIN = 2**31 - 1, -2**31
assert add_i32(1, 2, "debug") == 3
assert add_i32(MAX, 1, "release") == MIN, "wraps to the most negative value"
assert add_i32(MIN, -1, "release") == MAX
try:
    add_i32(MAX, 1, "debug"); assert False, "should panic"
except Panic as e:
    assert str(e) == "attempt to add with overflow"
assert mul_i32(65536, 65536, "release") == 0
assert mul_i32(-1, MIN, "release") == MIN, "-MIN does not fit, wraps back to MIN"
try:
    mul_i32(-1, MIN, "debug"); assert False
except Panic as e:
    assert "multiply" in str(e)
assert mul_i32(-46341, 46340, "debug") == -46341 * 46340
```

:::hint
Write one helper `wrap(x)` that maps any Python integer to the `i32` with the same low 32
bits: take `x % 2**32`, and if that is at least `2**31`, subtract `2**32`.
:::

:::solution
```python
class Panic(Exception):
    pass

def wrap(x):
    x %= 2**32
    return x - 2**32 if x >= 2**31 else x

def fits(x):
    return -2**31 <= x <= 2**31 - 1

def add_i32(a, b, build):
    s = a + b
    if build == "debug" and not fits(s):
        raise Panic("attempt to add with overflow")
    return wrap(s)

def mul_i32(a, b, build):
    p = a * b
    if build == "debug" and not fits(p):
        raise Panic("attempt to multiply with overflow")
    return wrap(p)
```
Two's complement wrapping keeps the low 32 bits of the exact result and reinterprets bit 31
as the sign; `wrap` does exactly that. Note the asymmetry of `i32`: its range is $-2^{31}$ to
$2^{31}-1$, so $-(-2^{31})$ does not fit and wraps back to itself. In C, signed overflow
is undefined behaviour and the optimiser may assume it never happens; in Rust it is
either a panic or a well-defined wrap, never undefined.
:::
:::

:::exercise [medium] Which line does Rust stop?
For each C fragment, say whether the Rust equivalent is rejected **at compile time**,
**panics at run time**, or is **allowed**, and name the rule or check involved.

1. `int *p = malloc(sizeof *p); free(p); *p = 3;`
2. `int a[4]; int i = read_int(); a[i] = 1;` (with `i` = 7)
3. `int x; printf("%d", x);`
4. `char *s = malloc(100);` and the program never frees it.
5. `int *p = NULL; *p = 1;`
6. Two threads each run `counter++` on a shared global `int counter`.

:::solution
1. **Compile time.** In Rust the `Box` is freed when its owner is dropped or moved into a
   function that drops it; using the old variable afterwards is "use of moved value" (E0382)
   or, for a reference, "does not live long enough" (E0597). This is the use-after-free bug.
2. **Run time.** The index comes from input, so the compiler cannot know it. The bounds
   check panics with "index out of bounds: the len is 4 but the index is 7" instead of
   writing past the array.
3. **Compile time.** E0381, "used binding `x` isn't initialized".
4. **Allowed.** Leaking memory is not unsafe, and Rust even has `Box::leak` and
   `std::mem::forget` to do it on purpose. In practice ownership frees things
   automatically, so leaks come from reference cycles or deliberate leaking, not from
   forgetting a `free`.
5. **Compile time**, in a sense: safe Rust has no null references. A reference `&i32`
   always points at a valid `i32`; a value that might be absent has type `Option<&i32>`, and
   you cannot use it without first handling the `None` case.
6. **Compile time.** A plain `static mut` cannot be touched outside `unsafe`, and sharing a
   variable between threads requires a type that is safe to share (`Sync`), such as an
   atomic integer or a `Mutex`. The data race does not compile (lesson 7).
:::
:::

:::exercise [hard] A borrow tracker with uses
Extend the lesson's checker. Events are `("shared", r)`, `("mut", r)`, `("use", r)` and
`("end", r)`, where `r` names a reference to one value. `check(events)` returns the index of
the **first** event that breaks a rule, or `None` if all is well. The rules:

* Creating a `mut` reference while any reference is live is an error.
* Creating a `shared` reference while a `mut` reference is live is an error.
* `use` or `end` of a reference that is not live (never created, or already ended) is an error.
* Reusing a name that is still live in a new `shared` or `mut` is an error.

```python starter
def check(events):
    pass
```

```python tests
assert check([]) is None
assert check([("shared", "a"), ("shared", "b"), ("use", "a"), ("end", "a"), ("end", "b")]) is None
assert check([("shared", "a"), ("mut", "m")]) == 1
assert check([("mut", "m"), ("use", "m"), ("end", "m"), ("shared", "a")]) is None
assert check([("mut", "m"), ("shared", "a")]) == 1
assert check([("shared", "a"), ("end", "a"), ("use", "a")]) == 2, "use after end"
assert check([("use", "ghost")]) == 0
assert check([("shared", "a"), ("shared", "a")]) == 1, "name already live"
assert check([("mut", "m"), ("end", "m"), ("mut", "n"), ("end", "n"), ("mut", "m")]) is None
assert check([("shared", "a"), ("end", "a"), ("end", "a")]) == 2
```

:::hint
Keep two pieces of state: a set of live shared names and the live mutable name (or `None`).
A name is "live" if it is in either. Check each rule in order and return `i` as soon as one
fails.
:::

:::solution
```python
def check(events):
    shared, mut = set(), None
    for i, (kind, r) in enumerate(events):
        live = r in shared or r == mut
        if kind in ("shared", "mut"):
            if live:
                return i
            if kind == "mut":
                if mut is not None or shared:
                    return i
                mut = r
            else:
                if mut is not None:
                    return i
                shared.add(r)
        elif kind in ("use", "end"):
            if not live:
                return i
            if kind == "end":
                shared.discard(r)
                if mut == r:
                    mut = None
    return None
```
The state is exactly what the borrow checker tracks for one value: a set of readers and at
most one writer. The real checker does this for every value, along every path through the
program, and it computes the "end" events itself, as the last use of each reference
(lesson 3). The rule "use after end is an error" is the dangling-reference rule: a borrow
that has finished cannot be used again.
:::
:::

:::exercise [hard] A list that detects invalidation
Python silently gives a wrong answer when you change a list while iterating. Java's
collections throw `ConcurrentModificationException` instead, using a modification counter.
Build that run-time check: a class `CheckedList` with `append(x)`, `remove(x)` and
`__iter__`. Each change increments `self.version`; the iterator remembers the version when it
started and raises `RuntimeError("list changed during iteration")` on its next step if the
version has changed.

```python starter
class CheckedList:
    def __init__(self, items=()):
        self.items = list(items)
        self.version = 0

    def append(self, x):
        pass

    def remove(self, x):
        pass

    def __iter__(self):
        pass
```

```python tests
cl = CheckedList([1, 2, 3])
assert list(cl) == [1, 2, 3]
cl.append(4)
assert list(cl) == [1, 2, 3, 4]
try:
    for x in cl:
        if x == 2:
            cl.remove(x)
    assert False, "should have raised"
except RuntimeError as e:
    assert "changed during iteration" in str(e)
cl2 = CheckedList([5, 6])
seen = []
for x in cl2:
    seen.append(x)
cl2.append(7)          # change after the loop is fine
assert seen == [5, 6] and list(cl2) == [5, 6, 7]
cl3 = CheckedList([1])
try:
    for x in cl3:
        cl3.append(x)
    assert False, "append during iteration must be caught"
except RuntimeError:
    pass
```

:::hint
Write `__iter__` as a generator: record `start = self.version`, then loop over indices
`i = 0, 1, ...`; before yielding each item, compare `self.version` with `start`.
:::

:::solution
```python
class CheckedList:
    def __init__(self, items=()):
        self.items = list(items)
        self.version = 0

    def append(self, x):
        self.items.append(x)
        self.version += 1

    def remove(self, x):
        self.items.remove(x)
        self.version += 1

    def __iter__(self):
        start = self.version
        i = 0
        while True:
            if self.version != start:
                raise RuntimeError("list changed during iteration")
            if i >= len(self.items):
                return
            yield self.items[i]
            i += 1
```
The check happens at the top of each step, so a change made in the loop body is caught on
the next step, including the step that would have ended the loop. This is the run-time
version of what Rust checks at compile time. Compare the costs: the run-time check costs a
counter and a comparison on every step, and the bug is found only if a test happens to
trigger it. Rust's borrow checker costs nothing at run time and rejects the program before
it ever runs, on every path, whether or not a test covers it.
:::
:::

:::summary
- Memory management has three main designs: manual (C: fast, unsafe), garbage collection (Python, Java: safe, with run-time cost) and ownership (Rust: safe, with the checking done at compile time).
- Each Rust value has one owner and is freed when the owner's scope ends; other code borrows it through references the compiler checks.
- The core rule is **aliasing XOR mutability**: many shared `&T` readers or one `&mut T` writer, never both.
- Safe Rust rejects use-after-free, double free, uninitialised reads, null dereferences, iterator invalidation and data races at compile time; bounds are checked at run time with a panic.
- Integer overflow panics in debug builds and wraps in release builds; `checked_`, `wrapping_` and `saturating_` methods make the choice explicit.
- Variables are immutable unless declared `mut`; blocks and `if` are expressions whose value is their last expression without a semicolon.
- Read compiler errors as a story: the code (`rustc --explain`), the labelled spans, then the `help`.
- The costs are a steep learning curve and slower compiles; leaks, deadlocks and logic bugs are still possible.
:::
