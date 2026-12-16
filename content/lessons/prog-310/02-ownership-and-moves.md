---
title: "Ownership and moves"
minutes: 75
objectives:
  - "State the three ownership rules and predict when Rust frees a value"
  - "Explain why assigning a `String` moves it, while assigning an `i32` copies it"
  - "Choose between moving, cloning and returning ownership when calling functions"
  - "Read and fix the errors E0382 (use of moved value) and E0507 (cannot move out)"
  - "Predict the order in which values are dropped, including `Drop` implementations"
---

In prog-211 you wrote functions like `char *copy_text(const char *t)` that `malloc` a block
and hand it back, and you wrote a comment above them: *"the caller must free the result"*.
That comment was the only thing standing between your program and a leak or a double free,
and nothing checked it. Rust turns that comment into part of the type system. Every value
has exactly one **owner**; ownership can be handed over, but never duplicated by accident;
and when the owner goes away, the value is freed, exactly once, at a point the compiler
chooses and you can predict. This lesson is about those rules: what owning means, how
ownership moves, and how to read the errors you get when you break the rules.

## Where a String lives

To understand ownership you need a picture of memory. A Rust `String` is the growable,
heap-allocated text buffer you built by hand in C. The `String` value itself is three
machine words on the stack: a pointer to the heap buffer, the **length** (bytes in use) and
the **capacity** (bytes allocated).

```text
   stack (variable s)              heap
  +----------+------+-----+      +---+---+---+---+---+---+---+---+
  | ptr  ----------------------> | h | e | l | l | o |   |   |   |
  | len = 5  |      |     |      +---+---+---+---+---+---+---+---+
  | cap = 8  |      |     |        (capacity 8, 5 bytes in use)
  +----------+------+-----+
```

You can watch the buffer grow, by doubling, just like the dynamic array from prog-211:

```rust
fn main() {
    let mut s = String::new();
    println!("size of String on the stack: {} bytes", std::mem::size_of::<String>());
    let mut last = s.capacity();
    for i in 0..40 {
        s.push('x');
        if s.capacity() != last {
            println!("len {:2}: capacity {:2} -> {:2}", i + 1, last, s.capacity());
            last = s.capacity();
        }
    }
}
```

```text
size of String on the stack: 24 bytes
len  1: capacity  0 ->  8
len  9: capacity  8 -> 16
len 17: capacity 16 -> 32
len 33: capacity 32 -> 64
```

An empty `String` allocates nothing (capacity 0); the first push allocates 8 bytes and each
later growth doubles. `Vec<T>` has the same three-word layout. Because the stack part is
small and fixed-size while the heap part can be huge, the question "what happens when I
copy this variable?" has two possible answers, and Rust's answer is the subject of this
lesson.

## The three rules, and drop

:::definition The ownership rules
1. Each value in Rust has an **owner**, a variable (or a field, or a slot in a collection).
2. There can be only **one owner at a time**.
3. When the owner goes **out of scope**, the value is **dropped**: its destructor runs and
   its memory, including any heap memory it manages, is freed.
:::

A **scope** is the block `{ ... }` a variable is declared in. **Dropping** a value means
running its clean-up code. For a `String` that is a call to the allocator's free; for a file
it is closing the file; for a lock it is unlocking. You can write your own clean-up code by
implementing the **`Drop` trait** (traits are lesson 5; for now treat this as "a function
Rust calls automatically when the value dies"). This little type announces its own death:

```rust
struct Noisy(&'static str);

impl Drop for Noisy {
    fn drop(&mut self) {
        println!("drop {}", self.0);
    }
}

fn consume(n: Noisy) {
    println!("consume got {}", n.0);
}   // n goes out of scope here

fn main() {
    let _a = Noisy("a");
    let b = Noisy("b");
    {
        let _c = Noisy("c");
        println!("inner scope ends");
    }
    consume(b);
    let _d = Noisy("d");
    println!("main ends");
}
```

```text
inner scope ends
drop c
consume got b
drop b
main ends
drop d
drop a
```

Three things to notice:

* `c` is dropped as soon as its inner block ends, not at the end of `main`.
* `b` is dropped **inside `consume`**, because calling `consume(b)` handed ownership to the
  parameter `n`, and `n`'s scope is the body of `consume`.
* At the end of `main`, the remaining variables are dropped in **reverse order of
  declaration**: `d` before `a`. Later variables may refer to earlier ones, so they must go
  first.

This pattern, tying the release of a resource to the end of a scope, is called **RAII**
(Resource Acquisition Is Initialisation), a name inherited from C++. It means you never write
`free`, `close` or `unlock` by hand, so you can never forget one or do one twice.

Here is a Python model of the rules for a toy language, which we will extend through the
lesson. `let x = String` creates an owned heap value, `let n = 5` a plain integer, `let y = x`
assigns, `use x` reads, and `{` `}` open and close scopes:

```python run
def run(program):
    """A toy ownership checker. Returns a log of drops and errors."""
    scopes = [[]]            # each scope: variable names in declaration order
    state = {}               # name -> "owned", "moved" or "copy"
    log = []
    for lineno, line in enumerate(program.strip().splitlines(), 1):
        words = line.split()
        if words == ["{"]:
            scopes.append([])
        elif words == ["}"]:
            for name in reversed(scopes.pop()):
                if state.pop(name) == "owned":
                    log.append(f"drop {name}")
        elif words[0] == "let":                   # let x = String | 5 | y
            name, value = words[1], words[3]
            if value == "String":
                state[name] = "owned"
            elif value.isdigit():
                state[name] = "copy"
            else:                                 # let x = y: move or copy
                if state.get(value) == "moved":
                    log.append(f"line {lineno}: use of moved value `{value}`")
                    continue
                state[name] = state[value]
                if state[value] == "owned":
                    state[value] = "moved"
            scopes[-1].append(name)
        elif words[0] == "use":
            if state.get(words[1]) == "moved":
                log.append(f"line {lineno}: borrow of moved value `{words[1]}`")
    for name in reversed(scopes.pop()):           # end of main
        if state.pop(name) == "owned":
            log.append(f"drop {name}")
    return log

program = """
let a = String
let n = 5
let m = n
{
let b = a
use b
}
use n
use a
let c = String
"""
for event in run(program):
    print(event)
```

The model already shows the central idea: `let b = a` changes `a`'s state to *moved*, `b` is
dropped when its inner scope closes, and the later `use a` is an error. Nothing is dropped
twice, and the moved-from `a` is not dropped at all.

## Moves

What should `let s2 = s1;` do when `s1` is a `String`? There are three options.

1. **Copy the three stack words only.** Now `s1` and `s2` both point at the same heap
   buffer. When both go out of scope, both would free it: a **double free**.
2. **Copy the heap buffer too** (a "deep copy"). Safe, but it makes every assignment and
   every function call potentially expensive and hides that cost.
3. **Copy the three stack words and declare `s1` dead.** Only `s2` owns the buffer now, so
   it is freed exactly once, and nothing was duplicated.

Rust does option 3, and calls it a **move**:

```text
 after  let s2 = s1;

   s1 (moved: unusable)           heap
  +----------+                  +---+---+---+---+---+
  | ptr      |                  | h | e | l | l | o |
  | len      |          +-----> +---+---+---+---+---+
  | cap      |          |
  +----------+          |
   s2                   |
  +----------+          |
  | ptr  ---------------+
  | len = 5  |
  | cap = 5  |
  +----------+
```

The bits of `s1` are still physically on the stack, but the compiler will not let you use
them:

```rust
fn main() {
    let s1 = String::from("hello");
    let s2 = s1;
    println!("{s1}, world");
    println!("{s2}");
}
```

```text
error[E0382]: borrow of moved value: `s1`
 --> b1.rs:4:16
  |
2 |     let s1 = String::from("hello");
  |         -- move occurs because `s1` has type `String`, which does not implement the `Copy` trait
3 |     let s2 = s1;
  |              -- value moved here
4 |     println!("{s1}, world");
  |                ^^ value borrowed here after move
  |
help: consider cloning the value if the performance cost is acceptable
  |
3 |     let s2 = s1.clone();
  |                ++++++++
```

Read the story in the labels: *move occurs because `s1` has type `String`* (it is not
`Copy`), *value moved here* (line 3), *value borrowed here after move* (line 4). Error
**E0382** is the error you will meet most often in Rust; it is the compile-time version of a
use-after-free.

A move is cheap: it copies three words, never the heap data, no matter how large the string
is. In the compiled program a move is a `memcpy` of 24 bytes, and often the optimiser removes
even that. The "deadness" of `s1` exists only in the compiler.

Moves happen everywhere a value is used **by value**: assignment, passing an argument,
returning from a function, putting a value into a collection, and iterating over a
collection with `for x in v`.

:::example Moving into a function
**Problem.** Why does this fail, and what are the possible fixes?

```rust
fn shout(s: String) -> String {
    s.to_uppercase()
}

fn main() {
    let name = String::from("ferris");
    let loud = shout(name);
    println!("{loud}");
    println!("{name}");
}
```

**Plan.** Find where ownership of the `String` goes, then read the compiler's story.

**Solution.**

1. `shout` takes a parameter of type `String`: by value. Calling `shout(name)` moves the
   `String` into the parameter `s`.
2. `s` is dropped at the end of `shout`. (`to_uppercase` built a *new* `String`, which is
   returned and moved into `loud`.)
3. So on the last line `name` no longer owns anything. The compiler says so:

```text
error[E0382]: borrow of moved value: `name`
 --> b3.rs:9:16
  |
6 |     let name = String::from("ferris");
  |         ---- move occurs because `name` has type `String`, which does not implement the `Copy` trait
7 |     let loud = shout(name);
  |                      ---- value moved here
8 |     println!("{loud}");
9 |     println!("{name}");
  |                ^^^^ value borrowed here after move
  |
note: consider changing this parameter type in function `shout` to borrow instead if owning the value isn't necessary
 --> b3.rs:1:13
  |
1 | fn shout(s: String) -> String {
  |    -----    ^^^^^^ this parameter takes ownership of the value
  |    |
  |    in this function
```

4. The fixes, from worst to best:
   * `shout(name.clone())`: gives `shout` its own copy. Works, but allocates for nothing.
   * Make `shout` return the original too, `fn shout(s: String) -> (String, String)`, and
     write `let (name, loud) = shout(name);`. Works, but clumsy.
   * Change the parameter to **borrow** instead of own: `fn shout(s: &str) -> String`,
     called as `shout(&name)`. `shout` only reads the text, so it has no reason to own it.

**Check.** The note in the error suggests exactly the third fix. A function should take
ownership only when it needs to keep or destroy the value; reading needs only a borrow, the
subject of lesson 3.
:::

## Copy and Clone

Integers do not behave like this:

```rust
#[derive(Debug, Clone, Copy)]
struct Point { x: f64, y: f64 }

fn main() {
    let a = 5;
    let b = a;              // i32 is Copy: a is still usable
    println!("a = {a}, b = {b}");

    let p = Point { x: 1.0, y: 2.0 };
    let q = p;              // Point is Copy too
    println!("{:?} {:?}", p, q);

    let s1 = String::from("hello");
    let s2 = s1.clone();    // deep copy: a second heap buffer
    println!("s1 = {s1}, s2 = {s2}");
    println!("s1 buffer at {:p}", s1.as_ptr());
    println!("s2 buffer at {:p}", s2.as_ptr());
}
```

```text
a = 5, b = 5
Point { x: 1.0, y: 2.0 } Point { x: 1.0, y: 2.0 }
s1 = hello, s2 = hello
s1 buffer at 0x559448976d60
s2 buffer at 0x559448976d80
```

(The addresses differ on every run; what matters is that they differ from each other.)

A type is **`Copy`** when copying its bits is a complete, independent copy: it owns no heap
memory or other resource that would be freed twice. For a `Copy` type, assignment copies and
the original stays valid. **`Clone`** is the explicit, possibly expensive duplicate: you call
`.clone()` and the type decides what that means (for `String`, allocate a new buffer and copy
the bytes into it).

| Type | `Copy`? | Why |
|---|---|---|
| `i32`, `u8`, `f64`, `bool`, `char`, `usize`... | yes | plain bits, no resources |
| `&T` (shared reference) | yes | copying a pointer to read-only data is harmless |
| `&mut T` | no | there must be only one at a time (lesson 3) |
| tuples, arrays, structs of `Copy` fields | yes, if declared | `#[derive(Clone, Copy)]` |
| `String`, `Vec<T>`, `Box<T>` | no | they own heap memory |
| anything with a `Drop` implementation | no | dropping twice would run clean-up twice |

You opt in with `#[derive(Clone, Copy)]`, and the compiler refuses if any field is not
`Copy`:

```rust
#[derive(Clone, Copy)]
struct Named { name: String }
```

```text
error[E0204]: the trait `Copy` cannot be implemented for this type
 --> d3.rs:2:8
  |
1 | #[derive(Clone, Copy)]
  |                 ---- in this derive macro expansion
2 | struct Named { name: String }
  |        ^^^^^   ------------ this field does not implement `Copy`
```

:::note Why move by default?
C++ chose the opposite default: assignment *copies*, possibly expensively, and moving needs
`std::move`, after which the old object is in a "valid but unspecified" state that you can
still, wrongly, use. Rust's choice makes the cheap operation the default, makes the
expensive one visible (`.clone()` stands out in code review), and makes the moved-from
object unusable rather than half-alive.
:::

## Ownership across functions and loops

Passing and returning values move ownership in and out of functions. A function that builds a
value and returns it hands ownership to the caller, which is how Rust says "the caller must
free the result" without a comment:

```rust
fn make_greeting(name: &str) -> String {
    let mut s = String::from("Hello, ");
    s.push_str(name);
    s                        // ownership of the new String moves to the caller
}

fn main() {
    let g = make_greeting("Ferris");
    println!("{g}");
    let names = vec![String::from("a"), String::from("b")];
    for n in names {         // the loop takes ownership of each String
        println!("got {n}");
    }
    // names cannot be used here: the for loop consumed it
}
```

```text
Hello, Ferris
got a
got b
```

(`&str` is a borrowed view of some text, which lesson 3 explains; string literals like
`"Ferris"` have this type.)

`for n in names` moves the whole vector into the loop, which hands out each element by value
and frees the vector's buffer at the end. To loop without consuming, write `for n in &names`,
which borrows. A move inside a loop body is caught too, because the second iteration would
use a moved value:

```rust
fn main() {
    let words = String::from("one two");
    for _ in 0..2 {
        let taken = words;
        println!("{taken}");
    }
}
```

```text
error[E0382]: use of moved value: `words`
 --> b6.rs:4:21
  |
2 |     let words = String::from("one two");
  |         ----- move occurs because `words` has type `String`, which does not implement the `Copy` trait
3 |     for _ in 0..2 {
  |     ------------- inside of this loop
4 |         let taken = words;
  |                     ^^^^^ value moved here, in previous iteration of loop
```

The compiler checks moves along **every path** through the program, including loop
back-edges and both branches of an `if`. If a value is moved in only one branch, it counts as
possibly moved afterwards, and using it is an error.

Assigning a new value to a variable that still owns something drops the old value first, at
the moment of assignment. And a `Box<T>` is the simplest owning pointer: one heap allocation
holding a `T`, freed when the box is dropped. It is what `malloc(sizeof(T))` plus a
guaranteed `free` looks like:

```rust
fn length(s: String) -> (String, usize) {
    let n = s.len();
    (s, n)               // give the String back along with the answer
}

fn main() {
    let s = String::from("borrow me");
    let (s, n) = length(s);
    println!("'{s}' has {n} bytes");
    let b: Box<i64> = Box::new(41);
    let c = *b + 1;
    println!("boxed {b}, plus one {c}, Box size {} bytes", std::mem::size_of::<Box<i64>>());
}
```

```text
'borrow me' has 9 bytes
boxed 41, plus one 42, Box size 8 bytes
```

Notice `let (s, n) = length(s);`: a new `s` **shadows** the old one. Shadowing (declaring a
new variable with the same name) is common and idiomatic in Rust. The "pass it in, get it
back" dance in `length` works, but it is tedious; it is exactly the problem that borrowing
solves.

## Moving out of collections and fields

You cannot move a value out of the middle of a vector by indexing, because that would leave
a hole the vector would later try to drop:

```rust
fn main() {
    let v = vec![String::from("x"), String::from("y")];
    let first = v[0];
    println!("{first}");
}
```

```text
error[E0507]: cannot move out of index of `Vec<String>`
 --> d5.rs:3:17
  |
3 |     let first = v[0];
  |                 ^^^^ move occurs because value has type `String`, which does not implement the `Copy` trait
  |
help: consider borrowing here
  |
3 |     let first = &v[0];
  |                 +
help: consider cloning the value if the performance cost is acceptable
  |
3 |     let first = v[0].clone();
  |                     ++++++++
```

You have three honest options: borrow it (`&v[0]`), clone it, or use a method that removes it
and keeps the vector consistent: `v.remove(i)` (shifts the rest down), `v.swap_remove(i)`
(moves the last element into the gap, $O(1)$), `v.pop()`, or `std::mem::take(&mut v[i])`,
which swaps in an empty default value and gives you the old one:

```rust
fn main() {
    let mut v = vec![String::from("x"), String::from("y")];
    let first = std::mem::take(&mut v[0]);   // leaves an empty String behind
    let second = v.swap_remove(1);            // removes and returns it
    println!("{first:?} {second:?} {v:?}");
}
```

```text
"x" "y" [""]
```

Moving a field out of a local struct is allowed: it is a **partial move**. The struct then
cannot be used as a whole, but its other fields still can:

```rust
struct Person { name: String, age: u32 }
fn main() {
    let p = Person { name: String::from("Ada"), age: 36 };
    let n = p.name;            // move one field out
    println!("{n} {}", p.age); // fine: age is Copy and was not moved
    println!("{}", p.name);
}
```

```text
error[E0382]: borrow of moved value: `p.name`
 --> b8.rs:6:20
  |
4 |     let n = p.name;          // move one field out
  |             ------ value moved here
5 |     println!("{n} {}", p.age); // fine: age is Copy and was not moved
6 |     println!("{}", p.name);
  |                    ^^^^^^ value borrowed here after move
```

:::example Predicting drops
**Problem.** Predict, line by line, what this program prints.

```rust
struct Noisy(&'static str);
impl Drop for Noisy {
    fn drop(&mut self) { println!("drop {}", self.0); }
}
fn pass_through(n: Noisy) -> Noisy {
    println!("in pass_through");
    n
}
fn swallow(n: Noisy) {
    println!("swallow {}", n.0);
}
fn main() {
    let mut x = Noisy("one");
    x = Noisy("two");
    let y = pass_through(x);
    let z = Noisy("three");
    swallow(z);
    let _w = Noisy("four");
    println!("end of main, y holds {}", y.0);
}
```

**Plan.** Track, for each `Noisy`, who owns it, and where that owner's scope ends.

**Solution.**

1. `x` owns "one". Assigning `x = Noisy("two")` drops the old value first: prints `drop one`.
2. `pass_through(x)` moves "two" into `n`, prints `in pass_through`, and returns `n`, moving it
   back out into `y`. Nothing is dropped, because ownership left the function.
3. `z` owns "three"; `swallow(z)` moves it into `n`, prints `swallow three`, and `n` dies at
   the end of `swallow`: prints `drop three`.
4. `_w` owns "four". Then `end of main, y holds two` is printed.
5. At the end of `main` the live owners are dropped in reverse declaration order. `z` and `x`
   were moved from, so they own nothing. That leaves `_w` (declared last), then `y`:
   `drop four`, `drop two`.

```text
drop one
in pass_through
swallow three
drop three
end of main, y holds two
drop four
drop two
```

**Check.** Each `Noisy` was dropped exactly once, and the compiler knew every drop point
without running the program. (It also warns that the value "one" was never read before
being overwritten, which is true.)
:::

:::warning Common mistakes with ownership
1. **Using a variable after passing it to a function.** If the parameter type is `String`
   or `Vec<T>` (no `&`), the call moves the value. Usually the function should take `&str`
   or `&[T]` instead.
2. **`for x in v` when you meant `for x in &v`.** The first consumes the vector; afterwards
   `v` is gone.
3. **`let _ = value;` to "keep" a value.** The pattern `_` does not bind, so the value is
   dropped **immediately**. A guard object written `let _ = lock.lock();` unlocks at once.
   Use a named binding such as `let _guard = ...;`, which lives to the end of the scope.
4. **Cloning to silence the compiler.** `.clone()` fixes E0382, but it copies the whole heap
   buffer. Ask first whether the receiver needed to own the value at all.
5. **Expecting `v[i]` to give you the element.** For non-`Copy` elements it is E0507: borrow
   with `&v[i]`, or remove with `remove`, `swap_remove`, `pop` or `std::mem::take`.
6. **Thinking a move copies the heap data.** A move copies only the stack part (24 bytes for
   a `String`), never the buffer. Moves are cheap; that is why they are the default.
:::

:::quiz Quick check
- q: "After `let a = vec![1, 2, 3]; let b = a;`, which statement is true?"
  options: ["`a` and `b` share the same heap buffer and both may be used", "The heap buffer was copied, so `a` and `b` are independent", "`b` owns the buffer and `a` can no longer be used", "It does not compile"]
  answer: C
  solution: |
    1. `Vec<i32>` owns heap memory, so it is not `Copy`.
    2. Assignment therefore moves: the three stack words are copied into `b` and `a` becomes unusable.
    3. A would lead to a double free; B describes `.clone()`, which was not called; D is wrong because the code itself is fine until `a` is used.
- q: "Which of these types are `Copy`? Select all that apply."
  type: multi
  options: ["`u64`", "`String`", "`(i32, char)`", "`&str`", "`Box<u8>`"]
  answer: [A, C, D]
  solution: |
    1. `u64` (A) is plain bits.
    2. `String` (B) owns a heap buffer: not `Copy`.
    3. A tuple of `Copy` types (C) is `Copy`.
    4. `&str` (D) is a shared reference, and all shared references are `Copy`.
    5. `Box<u8>` (E) owns a heap allocation: not `Copy`.
- q: "In `fn main() { let a = Noisy(\"a\"); let b = Noisy(\"b\"); }`, in what order are they dropped?"
  options: ["`a` then `b`", "`b` then `a`", "In an unspecified order", "Neither: `main` never returns normally"]
  answer: B
  solution: |
    1. Local variables are dropped at the end of their scope in reverse order of declaration.
    2. `b` was declared last, so it is dropped first: `b`, then `a`.
    3. The order is fully specified (C is wrong), and `main` does return normally (D is wrong).
- q: "What does `let _ = Noisy(\"x\");` followed by `println!(\"hi\");` print?"
  options: ["`hi` then `drop x`", "`drop x` then `hi`", "Only `hi`: the value is leaked", "It does not compile"]
  answer: B
  solution: |
    1. The pattern `_` matches the value but does not bind it to any variable.
    2. With no owner, the temporary value is dropped at the end of the statement.
    3. So `drop x` is printed first, then `hi`. A would need a named binding like `_x`.
:::

## Exercises

:::exercise [easy] Can it be Copy?
Write `can_derive_copy(fields)`, which takes a list of field types (as strings) and returns
whether `#[derive(Clone, Copy)]` would be accepted. The primitive integer types, `f32`,
`f64`, `bool` and `char` are `Copy`; so is any shared reference (a type starting with `&`
but not `&mut`). Treat every other type as not `Copy`.

```python starter
def can_derive_copy(fields):
    pass
```

```python tests
assert can_derive_copy(["f64", "f64"])
assert can_derive_copy([]), "a struct with no fields can be Copy"
assert not can_derive_copy(["u32", "String"])
assert can_derive_copy(["&str", "usize"]), "shared references are Copy"
assert not can_derive_copy(["&mut i32"]), "a &mut is unique, so never Copy"
assert not can_derive_copy(["Vec<u8>"]) and not can_derive_copy(["Box<i32>"])
assert can_derive_copy(["char", "bool", "i128"])
```

:::solution
```python
COPY = {"i8", "i16", "i32", "i64", "i128", "isize",
        "u8", "u16", "u32", "u64", "u128", "usize",
        "f32", "f64", "bool", "char"}

def can_derive_copy(fields):
    for t in fields:
        t = t.strip()
        if t in COPY:
            continue
        if t.startswith("&") and not t.startswith("&mut"):
            continue
        return False
    return True
```
A struct is `Copy` only if copying its bits gives a complete, independent copy, which is
true only if every field has that property. One field that owns a resource (`String`) or
must be unique (`&mut`) spoils it. The empty struct is trivially `Copy`, which is why the
loop starts by assuming yes. The real compiler applies the same rule recursively: a tuple or
array is `Copy` exactly when its element types are.
:::
:::

:::exercise [easy] Drop order
A program's variables are given as a nested list: a string is a variable declared in that
scope, and a sub-list is an inner block, in source order. Write `drop_order(scope)` returning
the names in the order Rust drops them. Inner blocks drop their own variables when they end;
each scope drops in reverse declaration order.

```python starter
def drop_order(scope):
    pass
```

```python tests
assert drop_order([]) == []
assert drop_order(["a", "b"]) == ["b", "a"]
assert drop_order(["a", ["b", "c"], "d"]) == ["c", "b", "d", "a"]
assert drop_order([["x"], ["y", ["z"]]]) == ["x", "z", "y"]
assert drop_order(["a", ["b"], "c", ["d", "e"]]) == ["b", "e", "d", "c", "a"]
```

:::solution
```python
def drop_order(scope):
    order, names = [], []
    for item in scope:
        if isinstance(item, list):
            order += drop_order(item)    # the inner block ends here
        else:
            names.append(item)
    return order + names[::-1]           # then this scope ends
```
Walk the scope in source order. An inner block finishes, and drops everything in it, at the
point where it appears, so its drops come out immediately. This scope's own variables are
dropped only when it ends, in reverse. The recursion mirrors the nesting of blocks, exactly as
the compiler's own drop elaboration does.
:::
:::

:::exercise [medium] A move checker
Write `move_errors(program)` for the toy language, returning the list of line numbers
(counting from 1) that use a moved value. Statements: `let x = String`, `let x = 5`,
`let x = y` (moves `y` if it owns a `String`, copies it if it is an integer), `use x`, and
`give x`, which passes `x` by value to a function (moving it if it is a `String`). A
statement that uses a moved value is an error and has no other effect.

```python starter
def move_errors(program):
    pass
```

```python tests
assert move_errors("let a = String\nuse a\nuse a") == []
assert move_errors("let a = String\nlet b = a\nuse a") == [3]
assert move_errors("let n = 7\nlet m = n\nuse n\nuse m") == []
assert move_errors("let s = String\ngive s\nuse s") == [3]
assert move_errors("let s = String\ngive s\ngive s") == [3], "giving twice is a use after move"
assert move_errors("let n = 1\ngive n\ngive n") == [], "Copy values are copied into the call"
assert move_errors("let a = String\nlet b = a\nlet c = a\nuse b") == [3]
assert move_errors("let a = String\nlet b = a\nlet c = b\nuse c\nuse a\nuse b") == [5, 6]
```

:::hint
Keep a dictionary from name to `"owned"`, `"copy"` or `"moved"`. A by-value read of an
`"owned"` variable (in `let x = y` or `give y`) turns it into `"moved"`; a read of a
`"moved"` variable is an error.
:::

:::solution
```python
def move_errors(program):
    state, errors = {}, []
    for lineno, line in enumerate(program.strip().splitlines(), 1):
        w = line.split()
        if w[0] == "let":
            name, value = w[1], w[3]
            if value == "String":
                state[name] = "owned"
            elif value.isdigit():
                state[name] = "copy"
            elif state.get(value) == "moved":
                errors.append(lineno)
            else:
                state[name] = state[value]
                if state[value] == "owned":
                    state[value] = "moved"
        elif w[0] == "use":
            if state.get(w[1]) == "moved":
                errors.append(lineno)
        elif w[0] == "give":
            if state.get(w[1]) == "moved":
                errors.append(lineno)
            elif state.get(w[1]) == "owned":
                state[w[1]] = "moved"
    return errors
```
Each variable is a tiny state machine: *owned* can become *moved*, *copy* never changes, and
any by-value read of *moved* is an error. `give` and `let x = y` are the same operation
(a by-value use), which is why passing an argument moves exactly like assignment. Real
Rust tracks this per path through the control-flow graph; our programs are straight lines,
so one pass suffices.
:::
:::

:::exercise [medium] Fix the program
This program has three ownership errors. Find each one, explain it, and fix it while
keeping the output the same in spirit (print the word count, the total bytes, the first
word, and the label).

```rust
fn total_len(words: Vec<String>) -> usize {
    let mut n = 0;
    for w in words {
        n += w.len();
    }
    n
}

fn main() {
    let words = vec![String::from("own"), String::from("ership")];
    let first = words[0];
    let n = total_len(words);
    println!("{} words, {} bytes, first {}", words.len(), n, first);
    let label = String::from("total");
    let copy = label;
    println!("{label}: {n}");
}
```

:::solution
The compiler reports:

```text
error[E0507]: cannot move out of index of `Vec<String>`
error[E0382]: borrow of moved value: `words`
error[E0382]: borrow of moved value: `label`
```

1. `let first = words[0];` tries to move a `String` out of the vector (E0507). Fix: clone it,
   `words[0].clone()`, or borrow it (but a borrow would then conflict with fix 2, because
   `words` is moved while `first` still points into it).
2. `total_len(words)` moves the vector into the function, so `words.len()` afterwards is a use
   after move (E0382). Fix: compute `words.len()` before the call.
3. `let copy = label;` moves the `String`, so `{label}` later is a use after move. Fix:
   `label.clone()` if you really want two strings.

```rust
fn main() {
    let words = vec![String::from("own"), String::from("ership")];
    let first = words[0].clone();
    let count = words.len();
    let n = total_len(words);
    println!("{} words, {} bytes, first {}", count, n, first);
    let label = String::from("total");
    let copy = label.clone();
    println!("{label}: {n} ({copy})");
}
```

```text
2 words, 9 bytes, first own
total: 9 (total)
```

The *better* fix, which lesson 3 makes possible, is to change `total_len` to borrow:
`fn total_len(words: &[String]) -> usize`, called as `total_len(&words)`. Then `words` is
never moved, `first` can be a borrow `&words[0]`, and no clone is needed at all.
:::
:::

:::exercise [hard] An ownership interpreter
Extend the lesson's `run(program)` into a fuller model. It returns a log (a list of strings)
of drops and errors, in order. Statements:

* `let x = String`, `let x = 5`, `let x = y` (move or copy), `let x = clone y` (a new
  independent value of the same kind as `y`; an error if `y` was moved);
* `set x = String`: assign a new `String` to an existing variable, dropping the old value
  first (log `drop x`) if `x` currently owns one; afterwards `x` owns the new value;
* `give x`: pass `x` by value to a function that drops it; log `drop x (in callee)` if it was
  an owned `String`;
* `use x`; `{` and `}`.

Errors are logged as `line N: use of moved value `x`` for `let ... = x`, `clone x` and
`give x`, and `line N: borrow of moved value `x`` for `use x`. A statement with an error
has no other effect. At each scope's end (and at the end of the program) drop owned
variables in reverse declaration order.

```python starter
def run(program):
    pass
```

```python tests
assert run("let a = String\nlet b = String") == ["drop b", "drop a"]
assert run("let a = String\nlet b = a\nuse b") == ["drop b"], "a was moved, so only b is dropped"
assert run("let a = String\n{\nlet b = String\n}\nuse a") == ["drop b", "drop a"]
assert run("let a = String\nlet b = clone a\nuse a") == ["drop b", "drop a"]
assert run("let s = String\ngive s\nuse s") == ["drop s (in callee)", "line 3: borrow of moved value `s`"]
assert run("let x = String\nset x = String\nuse x") == ["drop x", "drop x"], "old value dropped at the assignment, new one at the end"
assert run("let x = String\nlet y = x\nset x = String") == ["drop y", "drop x"], "assigning to a moved-from variable drops nothing"
assert run("let n = 3\nlet m = n\ngive n\nuse n") == []
assert run("let a = String\nlet b = a\nlet c = clone a") == ["line 3: use of moved value `a`", "drop b"]
assert run("let a = String\n{\nlet b = a\n}\nuse a") == ["drop b", "line 5: borrow of moved value `a`"]
```

:::hint
Factor out a helper `take(name, lineno)` for every by-value read: it logs the error and
returns `None` for a moved value, marks an owned value as moved, and returns the kind. Note
that `set x = String` on a moved-from `x` revives it: Rust allows assigning a fresh value to a
moved-from variable, and then drops that new value normally.
:::

:::solution
```python
def run(program):
    scopes = [[]]
    state = {}
    log = []

    def close(scope):
        for name in reversed(scope):
            if state.pop(name) == "owned":
                log.append(f"drop {name}")

    def take(name, lineno):
        """Read `name` by value. Returns its kind, or None after logging an error."""
        kind = state.get(name)
        if kind == "moved":
            log.append(f"line {lineno}: use of moved value `{name}`")
            return None
        if kind == "owned":
            state[name] = "moved"
        return kind

    for lineno, line in enumerate(program.strip().splitlines(), 1):
        w = line.split()
        if w == ["{"]:
            scopes.append([])
        elif w == ["}"]:
            close(scopes.pop())
        elif w[0] == "let":
            name, rest = w[1], w[3:]
            if rest == ["String"]:
                kind = "owned"
            elif rest[0].isdigit():
                kind = "copy"
            elif rest[0] == "clone":
                if state.get(rest[1]) == "moved":
                    log.append(f"line {lineno}: use of moved value `{rest[1]}`")
                    continue
                kind = state[rest[1]]
            else:
                kind = take(rest[0], lineno)
                if kind is None:
                    continue
            state[name] = kind
            scopes[-1].append(name)
        elif w[0] == "set":
            name = w[1]
            if state.get(name) == "owned":
                log.append(f"drop {name}")
            state[name] = "owned"
        elif w[0] == "use":
            if state.get(w[1]) == "moved":
                log.append(f"line {lineno}: borrow of moved value `{w[1]}`")
        elif w[0] == "give":
            if take(w[1], lineno) == "owned":
                log.append(f"drop {w[1]} (in callee)")
    close(scopes.pop())
    return log
```
The interpreter tracks precisely the information the compiler tracks for **drop
elaboration**, the compiler pass that decides where to insert destructor calls. A variable
that might own something at the end of its scope gets a drop; a variable that was
definitely moved from gets none. (When a value is moved in only one branch of an `if`, real
Rust adds a hidden boolean **drop flag** and checks it at run time; our straight-line
programs never need one.) Clone does not mark its source as moved, because it reads through
a borrow and builds a new owner. Every `String` in every test is dropped exactly once, which
is the guarantee that rules out double frees and, in safe code, leaks of this kind.
:::
:::

:::exercise [hard] Why not reference counting everywhere?
Python's solution to "who frees this?" is reference counting. Rust offers it too, as an
opt-in type `Rc<T>` (and `Arc<T>` for threads), but makes single ownership the default.
Explain, in a few paragraphs: (a) what a reference count costs at run time compared with a
move; (b) one kind of bug reference counting cannot prevent but single ownership with
borrowing does; (c) one structure that is natural with `Rc` and awkward with single
ownership, and what Rust programmers do instead.

:::solution
**(a) Cost.** An `Rc<T>` stores a counter next to the value on the heap. Every clone of the
handle increments the counter, every drop decrements it and compares with zero; `Arc` must
do this with atomic instructions, which are many times slower than a plain add when cores
contend for the cache line. The counter also adds a heap allocation and a word of memory.
A move costs nothing at run time beyond copying a few bytes (often optimised away), and a
borrow costs nothing at all. Single ownership makes the common case free and leaves the
counting to the few places that need shared ownership.

**(b) Bugs.** Reference counting decides *when to free*, but it does not stop two holders from
*mutating* shared data at the same time. Two `Rc` handles to the same vector, one iterating and
one pushing, is the iterator-invalidation bug again; that is why `Rc<T>` only gives shared
(`&T`) access, and mutation through it needs a run-time-checked cell (`RefCell`), which panics
on conflicting borrows. Reference counting also leaks **cycles**: two objects pointing at each
other never reach count zero. Python adds a cycle collector for that; Rust offers `Weak`
pointers and otherwise accepts the leak.

**(c) Awkward structures.** Graphs and doubly linked lists, where a node has several owners or
a back-pointer to its parent, have no single owner per node. With `Rc` and `Weak` you can model
them directly (children own nodes via `Rc`, parents are reached via `Weak`), but the code is
verbose and pays counting costs. The usual idiomatic alternative is an **arena**: store all
nodes in one `Vec<Node>` that owns them, and link nodes by `usize` indices instead of
pointers. The vector is the single owner, the indices are plain `Copy` numbers, and the whole
graph is freed at once when the vector is dropped. Lesson 8's arena allocator builds this
idea.
:::
:::

:::summary
- A `String` or `Vec` is three words on the stack (pointer, length, capacity) managing a heap buffer.
- Every value has exactly one owner; when the owner's scope ends the value is **dropped**, in reverse declaration order, running any `Drop` implementation (RAII).
- Using a non-`Copy` value by value (assignment, argument, return, `for x in v`) **moves** it: only the stack words are copied, and the source becomes unusable (error E0382).
- `Copy` types (integers, floats, `bool`, `char`, shared references, and structs/tuples of them) are duplicated bit for bit; `Clone` is an explicit, possibly expensive duplicate.
- Returning a value moves ownership to the caller, replacing C's "caller must free" comment with a checked rule.
- You cannot move out of an index (E0507): borrow, clone, or use `remove`, `swap_remove`, `pop` or `std::mem::take`.
- `let _ = value;` drops immediately; give a guard a name like `_guard` to keep it alive.
- Passing ownership in and back out is clumsy; borrowing, the next lesson, is the usual way to let a function read a value it does not own.
:::
