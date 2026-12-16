---
title: "Unsafe Rust and FFI"
minutes: 85
objectives:
  - "List the five operations that require `unsafe`, and explain what `unsafe` does and does not switch off"
  - "Create and dereference raw pointers, and state the conditions a dereference must meet"
  - "Build a safe abstraction over unsafe code, document its safety contract, and judge whether it is sound"
  - "Call C functions from Rust and Rust functions from C, using `extern \"C\"`, `CString`/`CStr` and `#[repr(C)]`"
  - "Name the kinds of undefined behaviour Rust code can still have, and the tools that find them"
---

Every guarantee in this module has rested on the compiler checking your code. But somebody
had to write `Vec::push`, which grows a raw heap buffer; `Mutex`, which talks to the
operating system; and `println!`, which ends in a system call written in C. None of these can
be expressed in safe Rust, because the compiler cannot verify them: they manipulate raw
memory, or call code it cannot see. Rust's answer is not to pretend such code does not exist,
but to fence it in. A small, clearly marked part of the language, **unsafe Rust**, lets you
do what C does, and the rule is that each unsafe block must be wrapped in a **safe
interface** that no caller can misuse. This lesson shows how to write such code
responsibly, and how to use the same tools to talk to C libraries, which is how Rust code
calls into the operating system, and how Python, Ruby and C programs call into Rust.

## What `unsafe` unlocks

Inside an `unsafe { ... }` block, or an `unsafe fn`, you may do exactly five things that safe
Rust forbids:

1. **Dereference a raw pointer** (`*const T` or `*mut T`).
2. **Call an `unsafe` function**, including functions from C.
3. **Access or modify a mutable `static`** variable.
4. **Implement an `unsafe` trait**, such as `Send` or `Sync` by hand.
5. **Read a field of a `union`**.

That is all. `unsafe` does **not** turn off the borrow checker, type checking or bounds
checks: references inside an unsafe block follow the same rules as everywhere else. It only
gives access to these five operations, whose correctness the compiler cannot check, and
moves the responsibility for them from the compiler to you.

:::definition Soundness
A function is **sound** if no safe code calling it, in any way the type system allows, can
cause undefined behaviour. A safe function containing an unsafe block must be sound. An
`unsafe fn` instead states a **safety contract** (conventionally in a `# Safety` section of
its documentation) that its callers must uphold, and the callers take on that duty by
writing `unsafe` themselves.
:::

The keyword therefore has two meanings that mirror each other. `unsafe fn` says "callers
must check something the compiler can't". An `unsafe { }` block says "I have checked it
here", and by convention it carries a `// SAFETY:` comment explaining why.

## Raw pointers

A **raw pointer** is a C pointer: an address with no lifetime, no aliasing guarantee, possibly
null, dangling or misaligned. Creating one is safe, because a pointer you never dereference
can do no harm. Dereferencing one needs `unsafe`:

```rust
fn main() {
    let mut x = 10;
    let r1 = &x as *const i32;       // creating raw pointers is safe
    let r2 = &mut x as *mut i32;
    println!("r1 = {r1:?}, r2 = {r2:?}");
    println!("{}", *r1);             // dereferencing is not
}
```

```text
error[E0133]: dereference of raw pointer is unsafe and requires unsafe block
 --> t1.rs:6:20
  |
6 |     println!("{}", *r1);             // dereferencing is not
  |                    ^^^ dereference of raw pointer
  |
  = note: raw pointers may be null, dangling or unaligned; they can violate aliasing rules and cause data races: all of these are undefined behavior
```

The note lists exactly the conditions you must now check yourself. In an unsafe block:

```rust
fn main() {
    let mut x = 10;
    let r1 = &raw const x;           // raw pointers, made without a reference
    let r2 = &raw mut x;
    unsafe {
        *r2 += 5;
        println!("x through r1 = {}", *r1);
    }
    let addr = 0x1234usize as *const i32;   // any address at all: still safe to create
    println!("a pointer to nowhere: {addr:?}");
}
```

```text
x through r1 = 15
a pointer to nowhere: 0x1234
```

Here a `*const` and a `*mut` to the same variable coexist, which references could never do.
That is legal because raw pointers carry no aliasing promise; the obligation is that every
dereference is to valid, initialised, properly aligned memory of the right type, and that the
accesses do not break the rules of any *references* that exist at the same time.
Dereferencing `addr` would be undefined behaviour, almost certainly a crash.

Raw pointers support C-style arithmetic: `p.add(n)` moves `n` elements forward (and is itself
`unsafe`, because going out of the allocation is undefined behaviour), `p.is_null()` tests for
null, and `p.read()` and `p.write(v)` copy values in and out.

## Safe abstractions: `split_at_mut`

The standard library's `split_at_mut` splits one mutable slice into two non-overlapping
mutable halves. The obvious implementation does not compile:

```rust
fn split_at_mut(v: &mut [i32], mid: usize) -> (&mut [i32], &mut [i32]) {
    (&mut v[..mid], &mut v[mid..])
}
```

```text
error[E0499]: cannot borrow `*v` as mutable more than once at a time
 --> t3.rs:2:26
  |
1 | fn split_at_mut(v: &mut [i32], mid: usize) -> (&mut [i32], &mut [i32]) {
  |                    - let's call the lifetime of this reference `'1`
2 |     (&mut v[..mid], &mut v[mid..])
  |     ---------------------^--------
  |     |     |              |
  |     |     |              second mutable borrow occurs here
  |     |     first mutable borrow occurs here
  |     returning this value requires that `*v` is borrowed for `'1`
  |
  = help: use `.split_at_mut(position)` to obtain two mutable non-overlapping sub-slices
```

The borrow checker reasons about *whole values*: two `&mut` borrows of `v` overlap, full
stop. It does not do the arithmetic to see that `[0, mid)` and `[mid, len)` are disjoint. You
can see it; so you check it yourself, once, in unsafe code, and wrap it in a safe function:

```rust
use std::slice;

fn split_at_mut(v: &mut [i32], mid: usize) -> (&mut [i32], &mut [i32]) {
    let len = v.len();
    let ptr = v.as_mut_ptr();
    assert!(mid <= len, "mid out of range");
    // SAFETY: the two ranges [0, mid) and [mid, len) do not overlap and both lie
    // inside the original slice, which stays mutably borrowed for the lifetime
    // of the two results.
    unsafe {
        (
            slice::from_raw_parts_mut(ptr, mid),
            slice::from_raw_parts_mut(ptr.add(mid), len - mid),
        )
    }
}

fn main() {
    let mut v = vec![1, 2, 3, 4, 5, 6];
    let (left, right) = split_at_mut(&mut v, 2);
    left[0] = 100;
    right[0] = 300;
    println!("{v:?}");
}
```

```text
[100, 2, 300, 4, 5, 6]
```

Why is this function **sound**? Consider every way safe code could call it:

* `mid > len` would make the second slice start past the end. The `assert!` turns that into
  a panic **before** any unsafe code runs. Without the assertion the function would be
  unsound, even though no test with sensible inputs would notice.
* The two slices cannot overlap, so creating two `&mut` to them breaks no aliasing rule.
* The signature ties both results to the lifetime of the input `&mut`, so the caller cannot
  use `v` again (or free it) while the halves are alive. Lifetimes enforce the rest of the
  contract for us.

This is the pattern that runs through the whole standard library: a few lines of unsafe code,
a precise argument for why they are correct, and a safe signature that makes misuse
impossible. Python's `memoryview` gives a feel for the idea: two writable views into one
buffer, which are harmless only because they do not overlap.

```python run
buf = bytearray(b"abcdef")
view = memoryview(buf)
mid = 2
left, right = view[:mid], view[mid:]       # two writable views, disjoint ranges
left[0] = ord("X")
right[0] = ord("Y")
print(buf)                                  # both writes landed in the same buffer
overlap = view[1:4]                          # nothing stops an overlapping view in Python
overlap[0] = ord("!")
print(buf, "<- left[1] changed behind left's back")
```

Python allows the overlapping view; Rust's safe API does not, and the unsafe inside
`split_at_mut` is justified precisely because it never creates one.

:::example Wrapping a C function safely
**Problem.** The C library function `getenv` returns a pointer to the value of an
environment variable, or a null pointer. Wrap it as a safe Rust function
`env_var(name: &str) -> Option<String>`.

**Plan.** Identify every way the raw C interface could go wrong, and handle each one before
or after the unsafe call: the string format, null, and ownership of the result.

**Solution.**

1. C strings are NUL-terminated byte arrays; Rust strings are not. `CString::new(name)`
   allocates a copy with a `\0` appended, and fails if `name` contains an interior NUL
   (which would cut the C string short). We turn that failure into `None` with `.ok()?`.
2. The pointer passed to C must stay valid during the call: `c_name` lives until the end of
   the function, so `c_name.as_ptr()` is valid.
3. `getenv` may return null: check `p.is_null()` before touching it.
4. A non-null result points into memory the C library owns, so we must not free it or keep
   it. `CStr::from_ptr(p)` views it as a borrowed C string, and `.to_string_lossy()` copies
   it into an owned Rust `String`, replacing invalid UTF-8 if any.

```rust
use std::ffi::{CStr, CString, c_char, c_int};

unsafe extern "C" {
    fn abs(x: c_int) -> c_int;
    fn strlen(s: *const c_char) -> usize;
    fn getenv(name: *const c_char) -> *const c_char;
}

fn c_abs(x: i32) -> i32 {
    unsafe { abs(x) }             // SAFETY: abs is defined for all ints except INT_MIN
}

fn env_var(name: &str) -> Option<String> {
    let c_name = CString::new(name).ok()?;          // adds the '\0'; fails on interior NUL
    // SAFETY: c_name is a valid NUL-terminated string that outlives the call.
    let p = unsafe { getenv(c_name.as_ptr()) };
    if p.is_null() {
        return None;
    }
    // SAFETY: getenv returned a non-null pointer to a NUL-terminated string.
    let s = unsafe { CStr::from_ptr(p) };
    Some(s.to_string_lossy().into_owned())
}

fn main() {
    println!("abs(-42) = {}", c_abs(-42));
    let msg = CString::new("hello, C").unwrap();
    println!("strlen = {}", unsafe { strlen(msg.as_ptr()) });
    println!("HOME is set: {}", env_var("HOME").is_some());
    println!("NO_SUCH_VAR: {:?}", env_var("NO_SUCH_VAR_12345"));
    println!("interior NUL: {:?}", CString::new("a\0b"));
}
```

```text
abs(-42) = 42
strlen = 8
HOME is set: true
NO_SUCH_VAR: None
interior NUL: Err(NulError(1, [97, 0, 98]))
```

**Check.** No caller of `env_var` can cause undefined behaviour: every input string either
converts or gives `None`, null is handled, and the result is an owned copy. Two caveats remain
honest: `c_abs(i32::MIN)` is undefined behaviour in C (the result does not fit), so a truly
sound wrapper would check for it; and `getenv` is not thread-safe if another thread modifies
the environment. In real code you would use `std::env::var`, which does all this for you.
:::

## Undefined behaviour still exists

Unsafe code can cause **undefined behaviour** (UB), with all the consequences you met in
prog-211: the optimiser assumes UB never happens, so a program with UB may do anything. In
Rust, UB includes:

* dereferencing a dangling, null or misaligned pointer;
* a data race;
* creating two live `&mut` to the same data, or writing through a pointer while a `&`
  reference to the same data is live (Rust's aliasing rules apply to references even when
  they were made from raw pointers);
* producing an **invalid value**: a `bool` other than 0 or 1, a `char` that is not a Unicode
  scalar value, a null reference or `Box`, an enum with an impossible tag, a `&str` that is
  not UTF-8;
* reading uninitialised memory as an integer or other value;
* calling a function with the wrong ABI or signature, for example a C function declared with
  the wrong argument types.

The invalid-value rule surprises C programmers: in Rust, merely *creating* a `bool` holding
the byte 3 is UB, even if you never branch on it, because the niche optimisation from lesson
4 may have used that bit pattern to mean `None`.

Tools help. **Miri** is an interpreter for Rust's mid-level intermediate representation that
executes your tests while checking every memory access against these rules; it is installed
as a component of the nightly toolchain and run with `cargo miri test`. The sanitizers you
used with C (AddressSanitizer, ThreadSanitizer) also work on Rust with nightly compiler flags.
But tools only check the paths your tests run: soundness is an argument about all inputs,
and that argument is your job.

## Talking to C: FFI

A **foreign function interface** (FFI) lets code in one language call functions in another.
C's calling convention is the lingua franca: almost every language can call C and be called
as C. Rust uses three tools for it:

* **`extern "C"`** marks a function as using the C **ABI** (application binary interface: how
  arguments are passed in registers and on the stack). An `unsafe extern "C" { ... }` block
  *declares* C functions for Rust to call; the compiler cannot check those declarations
  against the C headers, which is why calling them is unsafe.
* **`#[repr(C)]`** makes a struct use C's layout: fields in declaration order, padded by C's
  rules. Without it Rust may reorder fields.
* **`CString`** (owned) and **`CStr`** (borrowed) convert between Rust strings and
  NUL-terminated C strings; types like `c_int`, `c_char` and `c_double` in `std::ffi` match
  the C types on the target platform.

Layout differences are easy to see:

```rust
use std::mem::{align_of, offset_of, size_of};

struct Plain { a: u8, b: u32, c: u16 }

#[repr(C)]
struct CLayout { a: u8, b: u32, c: u16 }

fn main() {
    println!("Rust layout: size {:2}, offsets a={} b={} c={}", size_of::<Plain>(),
             offset_of!(Plain, a), offset_of!(Plain, b), offset_of!(Plain, c));
    println!("repr(C):     size {:2}, offsets a={} b={} c={}", size_of::<CLayout>(),
             offset_of!(CLayout, a), offset_of!(CLayout, b), offset_of!(CLayout, c));
    println!("alignment of both: {} {}", align_of::<Plain>(), align_of::<CLayout>());
}
```

```text
Rust layout: size  8, offsets a=6 b=0 c=4
repr(C):     size 12, offsets a=0 b=4 c=8
alignment of both: 4 4
```

The current compiler placed the fields in decreasing order of alignment, saving 4 bytes of
padding. That order is not guaranteed and may change between compiler versions, which is
exactly why a struct shared with C must say `#[repr(C)]`.

:::example Calling Rust from C
**Problem.** Write two Rust functions that a C program can call: one that adds two 64-bit
integers, and one that counts the vowels in a C string. Build them as a static library and
call them from C.

**Plan.** Use `pub extern "C" fn` for the C calling convention, `#[unsafe(no_mangle)]` so
the symbol keeps its plain name, C-compatible types, and a null check. The function taking a
pointer must be an `unsafe fn` with a documented contract, since Rust cannot verify what C
passes.

**Solution.**

```rust
use std::ffi::{CStr, c_char};

/// Adds two numbers. Callable from C as `int64_t rs_add(int64_t, int64_t)`.
#[unsafe(no_mangle)]
pub extern "C" fn rs_add(a: i64, b: i64) -> i64 {
    a.wrapping_add(b)
}

/// Counts the vowels in a NUL-terminated string; returns -1 for a null pointer.
///
/// # Safety
/// `s` must be null or point to a valid NUL-terminated string.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn rs_count_vowels(s: *const c_char) -> i64 {
    if s.is_null() {
        return -1;
    }
    // SAFETY: the caller promises s is a valid NUL-terminated string.
    let bytes = unsafe { CStr::from_ptr(s) }.to_bytes();
    bytes.iter().filter(|b| b"aeiouAEIOU".contains(b)).count() as i64
}
```

```c
#include <stdint.h>
#include <stdio.h>

int64_t rs_add(int64_t a, int64_t b);
int64_t rs_count_vowels(const char *s);

int main(void)
{
    printf("rs_add(40, 2) = %lld\n", (long long)rs_add(40, 2));
    printf("vowels in \"Ferris the crab\" = %lld\n",
           (long long)rs_count_vowels("Ferris the crab"));
    printf("vowels in NULL = %lld\n", (long long)rs_count_vowels(NULL));
    return 0;
}
```

```text
$ rustc --edition 2024 --crate-type=staticlib -O mathlib.rs -o libmathlib.a
$ cc main.c -L. -lmathlib -lpthread -ldl -lm -o main
$ ./main
rs_add(40, 2) = 42
vowels in "Ferris the crab" = 4
vowels in NULL = -1
```

1. `wrapping_add` makes overflow defined and panic-free. That matters: a Rust panic must not
   unwind into C code, which knows nothing about Rust's unwinding. If an `extern "C"` function
   panics, Rust aborts the process instead.
2. The extra libraries (`-lpthread -ldl -lm`) are what Rust's standard library needs from the
   system; Cargo prints the exact list when you build a staticlib.

**Check.** The C side sees ordinary C functions. Everything unsafe is at the boundary, in one
`unsafe` block with a stated reason; the vowel counting itself is safe Rust. In real projects,
the tool **cbindgen** writes the C header from the Rust code, **bindgen** does the opposite
(Rust declarations from C headers), and **PyO3** builds Python extension modules in Rust,
which is how libraries such as Polars and the `cryptography` package are built.
:::

### Mutable statics and unions

A `static mut` is a global variable anyone can change. Since two threads could change it at
once, every access is unsafe:

```rust
static mut COUNTER: u32 = 0;

fn bump() {
    // SAFETY: this program is single-threaded, so no other access can overlap.
    unsafe { COUNTER += 1; }
}

fn main() {
    bump();
    bump();
    let n = unsafe { COUNTER };
    println!("counter = {n}");
}
```

```text
counter = 2
```

You almost never need one: an `AtomicU32` or a `Mutex` in a plain `static` (lesson 7) is
safe. A **`union`** is C's union, all fields sharing the same bytes; reading a field is unsafe
because the bytes may not be a valid value of that field's type. Unions exist mainly for FFI;
enums are the safe, tagged alternative.

:::warning Common mistakes with unsafe code
1. **Thinking `unsafe` turns off the borrow checker.** It does not; it only permits the five
   operations. References inside unsafe blocks obey all the usual rules.
2. **Unsafe blocks with no safety argument.** Write a `// SAFETY:` comment naming every
   condition and why it holds. If you cannot write it, the code is probably unsound.
3. **Trusting inputs in a safe function.** A safe function must be sound for **all** inputs;
   `split_at_mut` without its `assert!` would let safe code cause UB.
4. **Making two `&mut` from raw pointers to the same data.** Raw pointers may alias; the
   references you make from them may not.
5. **Passing a temporary's pointer to C.** `CString::new(s).unwrap().as_ptr()` in one
   expression drops the `CString` at the end of the statement, leaving C a dangling pointer.
   Bind the `CString` to a variable first.
6. **Forgetting `#[repr(C)]`** on a struct shared with C, or declaring a C function with the
   wrong types: both are UB the compiler cannot detect.
7. **Letting a panic cross into C**, or freeing C's memory with Rust's allocator (or the
   reverse). Memory must be freed by the allocator that allocated it; export a `free`
   function from whichever side allocated.
:::

:::quiz Quick check
- q: "Which operations require an `unsafe` block? Select all that apply."
  type: multi
  options: ["Creating a raw pointer with `&raw const x`", "Dereferencing a raw pointer", "Calling a function declared in an `extern \"C\"` block", "Indexing a slice past its end", "Reading a field of a `union`"]
  answer: [B, C, E]
  solution: |
    1. Creating a raw pointer (A) is safe: an unused pointer can do no harm.
    2. Dereferencing one (B), calling foreign functions (C) and reading union fields (E) are three of the five unsafe operations.
    3. Indexing past the end (D) is a bounds-checked panic in safe code, not an unsafe operation, and `unsafe` does not turn bounds checks off.
- q: "What does it mean for a safe function containing an `unsafe` block to be sound?"
  options: ["It has no `unsafe` blocks", "It passes all its tests", "No safe caller, with any arguments, can make it cause undefined behaviour", "It never panics"]
  answer: C
  solution: |
    1. Soundness is a property over all possible uses from safe code, not over tested inputs (B).
    2. It may contain unsafe blocks (A is the opposite) and may panic (D): a panic is defined behaviour, as `split_at_mut`'s assertion shows.
    3. So the answer is C.
- q: "Why does a struct passed to a C library need `#[repr(C)]`?"
  options: ["Rust structs cannot contain C types otherwise", "Without it, Rust may reorder fields and choose different padding, so C would read the wrong bytes", "It makes the struct `Send`", "It is needed to make the struct `Copy`"]
  answer: B
  solution: |
    1. Rust's default layout is unspecified; the compiler may reorder fields to reduce padding.
    2. C expects declaration order with C's padding rules; `#[repr(C)]` guarantees exactly that.
    3. A, C and D are unrelated: field types, `Send` and `Copy` do not depend on `repr`.
- q: "In `let p = CString::new(\"hi\").unwrap().as_ptr(); unsafe { puts(p); }`, what is wrong?"
  options: ["Nothing", "`puts` needs a `&str`", "The temporary `CString` is dropped at the end of the first statement, so `p` dangles", "`CString::new` cannot fail, so `unwrap` is wrong"]
  answer: C
  solution: |
    1. The `CString` is a temporary that is never bound to a variable.
    2. Temporaries are dropped at the end of the statement, freeing the buffer.
    3. `p` therefore points into freed memory when `puts` runs: use after free. Bind the `CString` to a variable first. (`CString::new` can fail on an interior NUL, so D is wrong too.)
:::

## Exercises

:::exercise [easy] C struct layout
Write `c_layout(fields)` for `#[repr(C)]` structs. Each field is `(size, align)`. Place fields
in declaration order, each at the next offset that is a multiple of its alignment; the struct's
size is the end of the last field rounded up to the largest alignment (an empty struct has
size 0 here). Return `(offsets, size)`.

```python starter
def c_layout(fields):
    pass
```

```python tests
U8, U16, U32, U64 = (1, 1), (2, 2), (4, 4), (8, 8)
assert c_layout([U8, U32, U16]) == ([0, 4, 8], 12), "the lesson's CLayout"
assert c_layout([U32, U16, U8]) == ([0, 4, 6], 8)
assert c_layout([U8, U64]) == ([0, 8], 16)
assert c_layout([]) == ([], 0)
assert c_layout([U8, U8, U8]) == ([0, 1, 2], 3)
assert c_layout([U64, U8]) == ([0, 8], 16), "trailing padding keeps arrays aligned"
```

:::solution
```python
def c_layout(fields):
    offsets, offset, align = [], 0, 1
    for size, a in fields:
        offset = (offset + a - 1) // a * a      # pad up to this field's alignment
        offsets.append(offset)
        offset += size
        align = max(align, a)
    return offsets, (offset + align - 1) // align * align
```
These are the C rules from prog-211. The trailing padding in `[U64, U8]` (9 bytes used, 16
total) exists so that in an array of these structs, every element's `u64` is still 8-aligned.
Because C fixes the order, programmers order fields by hand (largest first) to save space;
compare `[U8, U32, U16]` at 12 bytes with `[U32, U16, U8]` at 8. (Rust's `repr(C)` of a
field-less struct actually has size 0, as here; in C an empty struct is not allowed at all.)
:::
:::

:::exercise [easy] What Rust's default layout does
The current Rust compiler, for a plain struct, places fields in **decreasing order of
alignment** (keeping declaration order among equal alignments), then applies the same padding
rules. This order is not guaranteed by the language, but it is what you saw in the lesson.
Write `rust_layout(fields)` returning `(offsets, size)`, where `offsets[i]` is the offset of
the `i`-th *declared* field.

```python starter
def rust_layout(fields):
    pass
```

```python tests
U8, U16, U32, U64 = (1, 1), (2, 2), (4, 4), (8, 8)
assert rust_layout([U8, U32, U16]) == ([6, 0, 4], 8), "matches offset_of! in the lesson"
assert rust_layout([U8, U64, U8]) == ([8, 0, 9], 16)
assert rust_layout([U16, U8, U16, U8]) == ([0, 4, 2, 5], 6)
assert rust_layout([]) == ([], 0)
assert rust_layout([U8]) == ([0], 1)
```

:::solution
```python
def rust_layout(fields):
    order = sorted(range(len(fields)), key=lambda i: -fields[i][1])   # stable sort
    offsets = [0] * len(fields)
    offset, align = 0, 1
    for i in order:
        size, a = fields[i]
        offset = (offset + a - 1) // a * a
        offsets[i] = offset
        offset += size
        align = max(align, a)
    return offsets, (offset + align - 1) // align * align
```
Sorting by decreasing alignment means each field's offset is already a multiple of its
alignment, so padding is needed only at the very end. That never does worse than declaration
order and often saves space; the three test structs match what `offset_of!` reports for real
Rust structs. The freedom to reorder is also why code must never assume a plain Rust struct's
layout, for example by casting its pointer to a C struct pointer. `#[repr(C)]` gives up the
optimisation in exchange for a stable, documented layout.
:::
:::

:::exercise [medium] A bump arena
An **arena** (or bump allocator) hands out memory from one big block by moving a pointer
forward, and frees everything at once. It is the fastest allocator there is, and the idea
behind the arena pattern from lesson 2. Write a class `Arena(capacity)` with
`alloc(size, align)`, returning the offset of a new block aligned to `align`, or `None` (and
no change) if it does not fit; `used()`, the current top; and `reset()`, which frees
everything. Keep a count of live allocations in `self.count`.

```python starter
class Arena:
    def __init__(self, capacity):
        self.capacity = capacity
        self.top = 0
        self.count = 0

    def alloc(self, size, align):
        pass

    def reset(self):
        pass

    def used(self):
        pass
```

```python tests
a = Arena(32)
assert a.alloc(1, 1) == 0
assert a.alloc(8, 8) == 8, "aligned up from 1 to 8"
assert a.alloc(4, 4) == 16
assert a.used() == 20 and a.count == 3
assert a.alloc(16, 8) is None, "24 + 16 > 32"
assert a.used() == 20, "a failed allocation changes nothing"
assert a.alloc(12, 4) == 20 and a.used() == 32
assert a.alloc(0, 1) == 32, "a zero-size allocation at the very end still fits"
a.reset()
assert a.used() == 0 and a.count == 0 and a.alloc(32, 16) == 0
```

:::hint
Round `self.top` up to the alignment to get the start; check `start + size` against the
capacity *before* changing anything.
:::

:::solution
```python
class Arena:
    def __init__(self, capacity):
        self.capacity = capacity
        self.top = 0
        self.count = 0

    def alloc(self, size, align):
        start = (self.top + align - 1) // align * align
        if start + size > self.capacity:
            return None
        self.top = start + size
        self.count += 1
        return start

    def reset(self):
        self.top = 0
        self.count = 0

    def used(self):
        return self.top
```
Allocation is one round-up, one comparison and one addition: no free lists, no headers, no
search. The price is that individual blocks cannot be freed. Arenas suit workloads with a
clear phase structure: a compiler allocating a syntax tree that dies all at once, a game
allocating per-frame data, a request handler. In Rust, the `bumpalo` crate implements exactly
this, and its safe API uses lifetimes to tie every allocated reference to the arena, so a
`reset` while any reference is alive is a compile error. That is the unsafe-inside,
safe-outside pattern again: the pointer arithmetic is unsafe, the interface is not.
:::
:::

:::exercise [medium] Checking slice contracts
`slice::from_raw_parts_mut(ptr, n)` is `unsafe` because the caller must guarantee that the
range lies inside the buffer and that no other live slice overlaps a mutable one. Write
`check_slices(length, ops)` that checks a sequence of slice creations on one buffer of
`length` elements. Operations are `("mut", name, start, n)`, `("shared", name, start, n)` and
`("end", name)`. Return a list of `(index, message)`: `"out of bounds"` if the range leaves
the buffer (or is negative), or `"overlaps NAME"` naming the first live slice it conflicts
with (two slices conflict if their ranges share an element and at least one is `mut`). A slice
with an error is not created.

```python starter
def check_slices(length, ops):
    pass
```

```python tests
assert check_slices(6, [("mut", "l", 0, 2), ("mut", "r", 2, 4)]) == [], "split_at_mut(2)"
assert check_slices(6, [("mut", "l", 0, 3), ("mut", "r", 3, 4)]) == [(1, "out of bounds")]
assert check_slices(6, [("mut", "l", 0, 3), ("mut", "r", 2, 3)]) == [(1, "overlaps l")]
assert check_slices(6, [("shared", "a", 0, 4), ("shared", "b", 2, 4)]) == [], "shared slices may overlap"
assert check_slices(6, [("shared", "a", 0, 4), ("mut", "m", 3, 1)]) == [(1, "overlaps a")]
assert check_slices(6, [("mut", "m", 0, 6), ("end", "m"), ("mut", "n", 0, 6)]) == []
assert check_slices(4, [("mut", "e", 2, 0), ("mut", "f", 0, 4)]) == [], "empty slices overlap nothing"
assert check_slices(4, [("mut", "x", -1, 2)]) == [(0, "out of bounds")]
```

:::hint
Half-open ranges `[s1, s1+n1)` and `[s2, s2+n2)` share an element exactly when both are
non-empty and `s1 < s2 + n2 and s2 < s1 + n1`.
:::

:::solution
```python
def check_slices(length, ops):
    live = {}
    errors = []
    for i, op in enumerate(ops):
        if op[0] == "end":
            live.pop(op[1], None)
            continue
        kind, name, start, n = op
        if start < 0 or n < 0 or start + n > length:
            errors.append((i, "out of bounds"))
            continue
        clash = None
        for other, (k2, s2, n2) in live.items():
            overlap = n > 0 and n2 > 0 and start < s2 + n2 and s2 < start + n
            if overlap and "mut" in (kind, k2):
                clash = other
                break
        if clash is None:
            live[name] = (kind, start, n)
        else:
            errors.append((i, f"overlaps {clash}"))
    return errors
```
This checker is the safety contract of `from_raw_parts_mut`, executed. `split_at_mut`'s
argument is exactly that its two calls always pass both checks: the ranges `[0, mid)` and
`[mid, len)` are in bounds (given the assertion) and disjoint. Miri performs a far more
detailed version of this check (its "Stacked Borrows" and "Tree Borrows" models track every
reference's permissions on every byte) while running your tests. Note the empty-slice case: a
zero-length slice touches no element, so it can sit anywhere, even at the very end.
:::
:::

:::exercise [hard] A generational arena
Linked structures with back-pointers are awkward with references (lesson 2), so Rust programs
often store nodes in a vector and refer to them by index. Plain indices have a flaw: after a
slot is freed and reused, an old index silently refers to the *new* value, a logical
use-after-free. **Generational indices** fix it. Write `GenArena` with `alloc(value)` returning
a handle `(index, generation)`; `get(handle)` returning the value or `None` if the handle is
stale; `free_slot(handle)` returning `True`, or `False` if the handle was already stale (a
double free); and `len()`. Reuse freed slots (last freed, first reused), bumping the slot's
generation each time it is freed. Values are never `None`.

```python starter
class GenArena:
    def __init__(self):
        self.values, self.gens, self.free = [], [], []

    def alloc(self, value):
        pass

    def get(self, handle):
        pass

    def free_slot(self, handle):
        pass

    def __len__(self):
        pass
```

```python tests
ar = GenArena()
a = ar.alloc("apple"); b = ar.alloc("banana")
assert a == (0, 0) and b == (1, 0)
assert ar.get(a) == "apple" and len(ar) == 2
assert ar.free_slot(a) is True
assert ar.get(a) is None, "a freed handle reads nothing"
assert ar.free_slot(a) is False, "double free is detected"
c = ar.alloc("cherry")
assert c == (0, 1), "slot 0 is reused with a new generation"
assert ar.get(a) is None, "the stale handle does not see the new value"
assert ar.get(c) == "cherry" and len(ar) == 2
assert ar.get((7, 0)) is None
ar.free_slot(b); ar.free_slot(c)
assert len(ar) == 0
d = ar.alloc("date")
assert d == (0, 2), "last freed, first reused"
```

:::hint
Keep three parallel structures: `values[i]` (or `None` when free), `gens[i]`, and a stack
`free` of free slot indices. A handle is valid when its index is in range, its generation
equals `gens[index]` and the slot holds a value.
:::

:::solution
```python
class GenArena:
    def __init__(self):
        self.values, self.gens, self.free = [], [], []

    def alloc(self, value):
        if self.free:
            i = self.free.pop()            # reuse the most recently freed slot
            self.values[i] = value
        else:
            i = len(self.values)
            self.values.append(value)
            self.gens.append(0)
        return (i, self.gens[i])

    def get(self, handle):
        i, g = handle
        if i < len(self.values) and self.gens[i] == g and self.values[i] is not None:
            return self.values[i]
        return None

    def free_slot(self, handle):
        if self.get(handle) is None:
            return False                   # stale: already freed (or never valid)
        i, _ = handle
        self.values[i] = None
        self.gens[i] += 1                  # every outstanding handle to slot i is now stale
        self.free.append(i)
        return True

    def __len__(self):
        return len(self.values) - len(self.free)
```
The generation is a version number for each slot. Freeing bumps it, so every handle made
before the free now carries an old generation and is rejected: use-after-free and double free
become `None` and `False` instead of silent corruption. This is a *safe* design: handles are
plain `Copy` numbers that the borrow checker does not need to track, and mistakes are caught
at run time cheaply. Crates such as `slotmap`, `generational-arena` and `thunderdome` implement
it, and it is common in game engines' entity-component systems. Compare the
three approaches you have now met: references (checked at compile time, but restrictive),
raw pointers (unrestricted, unchecked) and generational indices (flexible, checked at run
time).
:::
:::

:::exercise [hard] Review the unsafe code
Each function below compiles. For each, decide whether it is **sound**, and if not, give a
safe call that causes undefined behaviour and a fix.

```rust
// (a)
fn first_unchecked(v: &[u32]) -> u32 {
    unsafe { *v.get_unchecked(0) }
}

// (b)
fn as_bytes(x: &u32) -> &[u8] {
    unsafe { std::slice::from_raw_parts(x as *const u32 as *const u8, 4) }
}

// (c)
fn to_bool(b: u8) -> bool {
    unsafe { std::mem::transmute::<u8, bool>(b) }
}

// (d)
fn make_vec(n: usize) -> Vec<u64> {
    let mut v = Vec::with_capacity(n);
    unsafe { v.set_len(n); }
    v
}
```

:::solution
* **(a) Unsound.** `get_unchecked` skips the bounds check; its contract is that the index is
  in bounds. Safe code can call `first_unchecked(&[])`, reading past an empty slice: UB. Fix:
  `assert!(!v.is_empty())` before the unsafe block, or simply `v[0]` (the bounds check is
  nearly free and often optimised away), or return `Option<u32>` with `v.first().copied()`.
* **(b) Sound.** For any valid `&u32`, its 4 bytes are initialised, any byte value is a valid
  `u8`, `u8` has alignment 1, and the returned slice borrows from `x` with the same lifetime
  (by elision), so it cannot outlive it and nobody can write to `x` while it lives. (The
  standard library offers `x.to_ne_bytes()`, which copies instead.)
* **(c) Unsound.** A `bool` must be 0 or 1; `to_bool(3)` produces an invalid value, which is
  UB the moment it exists (lesson 4's niche optimisation may treat bit pattern 3 as something
  else entirely). Fix: `b != 0`, or return `Option<bool>` that is `None` for values other
  than 0 and 1.
* **(d) Unsound.** `set_len`'s contract requires the first `n` elements to be initialised;
  `with_capacity` only reserves memory. `make_vec(4)` returns a vector whose elements are
  uninitialised memory, and reading them is UB. Fix: `vec![0; n]`, or write each element
  through `v.as_mut_ptr().add(i).write(...)` (or `spare_capacity_mut`) *before* calling
  `set_len`.

The pattern in all four: the unsafe call has a contract, and the question is whether the
*safe* function's signature lets callers break it. (a), (c) and (d) take arbitrary inputs
the contract does not allow; (b) cannot be called with anything that breaks its contract.
A good habit when reviewing: for every unsafe call, look up its `# Safety` section and check
each condition against the worst input the safe signature admits.
:::
:::

:::summary
- `unsafe` permits exactly five operations: dereferencing raw pointers, calling unsafe functions (including C), using `static mut`, implementing unsafe traits and reading union fields. It does not switch off borrow checking or bounds checks.
- A safe function containing unsafe code must be **sound**: no safe caller can cause undefined behaviour with any input. An `unsafe fn` instead documents a `# Safety` contract for its callers; unsafe blocks carry `// SAFETY:` comments.
- Raw pointers (`*const T`, `*mut T`) may be null, dangling or aliased; creating them is safe, dereferencing is not.
- The standard library's core pattern is a small unsafe block behind a safe API whose types (lifetimes, `&mut`) and checks (`assert!`) uphold the contract, as in `split_at_mut`.
- Undefined behaviour in Rust includes dangling or misaligned accesses, data races, aliasing `&mut`, invalid values (a `bool` of 3) and uninitialised reads; Miri and sanitizers find it on the paths tests run.
- FFI uses `extern "C"` for the C ABI, `#[unsafe(no_mangle)]` to export symbols, `#[repr(C)]` for C-compatible layout, and `CString`/`CStr` for strings; panics must not cross into C, and memory is freed by the allocator that allocated it.
- Tools: bindgen and cbindgen generate bindings; PyO3 builds Python extensions in Rust.
:::
