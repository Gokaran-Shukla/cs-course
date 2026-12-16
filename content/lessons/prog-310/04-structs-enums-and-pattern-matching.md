---
title: "Structs, enums and pattern matching"
minutes: 80
objectives:
  - "Define structs with methods that take `&self`, `&mut self` or `self`, and choose the right one"
  - "Model data with enums whose variants carry different data, including `Option<T>`"
  - "Use `match`, `if let`, `while let` and `let else` with destructuring, guards, ranges and `@` bindings"
  - "Explain exhaustiveness checking and why it replaces null pointers and missing `default:` cases"
  - "Estimate the memory layout of an enum: tag, payload, padding and the niche optimisation"
---

Tony Hoare, who invented the null reference in 1965 while designing the language ALGOL W,
called it his "billion-dollar mistake" in a 2009 talk: decades of crashes, from C's
segmentation faults to Java's `NullPointerException` to Python's `'NoneType' object has no
attribute ...`, all come from a value that *might* be absent being used as if it were
present. In prog-211 you also met the C `switch` with a forgotten `case`, and the tagged
`union` whose tag nobody checked. Rust removes all three problems with one feature: the
**enum**, a type whose values are one of several variants, each carrying its own data,
together with the **`match`** expression, which forces you to handle every variant before
the program compiles. This lesson builds custom types with structs and enums and shows the
pattern-matching tools that take them apart.

## Structs and methods

A **struct** groups named fields into one type, like a C `struct`. Behaviour goes in a
separate **`impl` block**, which holds the type's **methods** (functions whose first
parameter is some form of `self`) and **associated functions** (functions with no `self`,
called with `Type::name`, often used as constructors).

```rust
#[derive(Debug, Clone, PartialEq)]
struct Rect {
    width: f64,
    height: f64,
}

impl Rect {
    fn new(width: f64, height: f64) -> Rect {   // associated function: no self
        Rect { width, height }                   // field init shorthand
    }
    fn area(&self) -> f64 {                      // borrows self for reading
        self.width * self.height
    }
    fn scale(&mut self, k: f64) {                // borrows self for writing
        self.width *= k;
        self.height *= k;
    }
    fn into_square(self) -> Rect {               // takes ownership of self
        let side = self.area().sqrt();
        Rect { width: side, height: side }
    }
}

fn main() {
    let mut r = Rect::new(2.0, 8.0);
    println!("{:?} has area {}", r, r.area());
    r.scale(0.5);
    println!("scaled: {:?}", r);
    let wide = Rect { width: 10.0, ..r.clone() };   // struct update syntax
    println!("{wide:#?}");
    let sq = r.into_square();
    println!("square: {sq:?}");
}
```

```text
Rect { width: 2.0, height: 8.0 } has area 16
scaled: Rect { width: 1.0, height: 4.0 }
Rect {
    width: 10.0,
    height: 4.0,
}
square: Rect { width: 2.0, height: 2.0 }
```

The three kinds of `self` are the three ways of receiving any value from lessons 2 and 3:

| Receiver | Means | Use it when the method... | After the call |
|---|---|---|---|
| `&self` | shared borrow | only reads | the value is unchanged and usable |
| `&mut self` | mutable borrow | changes the value in place | the value is changed and usable |
| `self` | move | consumes or transforms the value | the old variable is gone |

`#[derive(Debug, Clone, PartialEq)]` asks the compiler to write three standard trait
implementations (lesson 5): `Debug` enables `{:?}` and the pretty form `{:#?}`, `Clone` gives
`.clone()`, and `PartialEq` gives `==`. The convention `into_...` for a method that takes
`self` signals that the original is consumed. There are also **tuple structs** with unnamed
fields, such as `struct Meters(f64);`, accessed as `m.0`. Wrapping a number in a one-field
tuple struct is called the **newtype** pattern: `Meters` and `Seconds` are both `f64` inside,
but the compiler will not let you add one to the other, at no run-time cost.

## Enums: one of several shapes

A struct is an "and": a `Rect` has a width **and** a height. An **enum** is an "or": a value
is one of its **variants**, and each variant can carry different data. (Type theorists call
structs **product types** and enums **sum types**; Rust's enums are also called **tagged
unions** or **algebraic data types**.)

```rust
#[derive(Debug)]
enum Shape {
    Circle { radius: f64 },
    Rect { w: f64, h: f64 },
    Triangle(f64, f64, f64),          // tuple-like variant
}

fn area(s: &Shape) -> f64 {
    match s {
        Shape::Circle { radius } => std::f64::consts::PI * radius * radius,
        Shape::Rect { w, h } => w * h,
        Shape::Triangle(a, b, c) => {
            let p = (a + b + c) / 2.0;                 // Heron's formula
            (p * (p - a) * (p - b) * (p - c)).sqrt()
        }
    }
}

fn main() {
    let shapes = vec![
        Shape::Circle { radius: 1.0 },
        Shape::Rect { w: 2.0, h: 3.0 },
        Shape::Triangle(3.0, 4.0, 5.0),
    ];
    for s in &shapes {
        println!("{:?} -> area {:.3}", s, area(s));
    }
}
```

```text
Circle { radius: 1.0 } -> area 3.142
Rect { w: 2.0, h: 3.0 } -> area 6.000
Triangle(3.0, 4.0, 5.0) -> area 6.000
```

`match` compares a value against **patterns**, top to bottom, and runs the first arm that
fits. A pattern like `Shape::Rect { w, h }` both checks the variant and **destructures** it,
binding its fields to new variables. Because `s` is a `&Shape`, the bindings are references
(`w: &f64`); arithmetic on `&f64` works directly, which is why the code needs no `*`.

In C you would write this as a `struct` with an `int tag` field and a `union` of the three
payloads, and nothing would stop you from reading `u.circle.radius` when the tag says
`RECT`. In Rust the only way to reach a variant's data is through a pattern that has
checked the tag.

Python 3.10 added a `match` statement with very similar patterns, so you can feel the idea
here. Python checks nothing at compile time, though, which is the point we come to next:

```python run
import math

def area(shape):
    match shape:
        case ("circle", r):
            return math.pi * r * r
        case ("rect", w, h):
            return w * h
        case ("triangle", a, b, c):
            p = (a + b + c) / 2
            return math.sqrt(p * (p - a) * (p - b) * (p - c))

for s in [("circle", 1.0), ("rect", 2.0, 3.0), ("triangle", 3.0, 4.0, 5.0), ("hexagon", 1.0)]:
    print(s, "->", area(s))
```

The hexagon silently produced `None`, the "absent value" that will crash somewhere far away.

## Exhaustiveness: the compiler counts your cases

Every `match` in Rust must be **exhaustive**: its patterns together must cover every
possible value of the type. Forget a variant and the program does not compile:

```rust
fn perimeter(s: &Shape) -> f64 {
    match s {
        Shape::Circle { radius } => 2.0 * std::f64::consts::PI * radius,
        Shape::Rect { w, h } => 2.0 * (w + h),
    }
}
```

```text
error[E0004]: non-exhaustive patterns: `&Shape::Triangle(_, _, _)` not covered
 --> j3.rs:3:11
  |
3 |     match s {
  |           ^ pattern `&Shape::Triangle(_, _, _)` not covered
  |
note: `Shape` defined here
 --> j3.rs:1:6
  |
1 | enum Shape { Circle { radius: f64 }, Rect { w: f64, h: f64 }, Triangle(f64, f64, f64) }
  |      ^^^^^                                                    -------- not covered
  = note: the matched value is of type `&Shape`
help: ensure that all possible cases are being handled by adding a match arm with a wildcard pattern or an explicit pattern as shown
  |
5 ~         Shape::Rect { w, h } => 2.0 * (w + h),
6 ~         &Shape::Triangle(_, _, _) => todo!(),
  |
```

This matters most when a program grows. Add a `Hexagon` variant to `Shape` next year, and the
compiler lists every `match` in the code base that now needs a new arm. In C or Python you
would have to find them yourself. The **wildcard** pattern `_` matches anything, which makes
any `match` exhaustive; use it deliberately, since it also switches this protection off for
that `match`. The compiler also warns about **unreachable** arms, patterns that can never be
reached because earlier arms already cover everything they match.

Patterns can do much more than name a variant:

```rust
fn classify(n: i32) -> &'static str {
    match n {
        i32::MIN..=-1 => "negative",
        0 => "zero",
        1 | 2 | 3 => "small",
        x if x % 2 == 0 => "big and even",
        _ => "big and odd",
    }
}

fn describe(p: (i32, i32)) -> String {
    match p {
        (0, 0) => String::from("origin"),
        (x, 0) | (0, x) => format!("on an axis at distance {}", x.abs()),
        (x, y) if x == y => format!("on the diagonal at {x}"),
        (x @ 1..=9, y) => format!("x is the digit {x}, y is {y}"),
        _ => String::from("somewhere else"),
    }
}

fn main() {
    for n in [-5, 0, 2, 10, 11] {
        println!("{n:3}: {}", classify(n));
    }
    for p in [(0, 0), (0, -4), (3, 3), (7, 1), (20, 1)] {
        println!("{p:?}: {}", describe(p));
    }
}
```

```text
 -5: negative
  0: zero
  2: small
 10: big and even
 11: big and odd
(0, 0): origin
(0, -4): on an axis at distance 4
(3, 3): on the diagonal at 3
(7, 1): x is the digit 7, y is 1
(20, 1): somewhere else
```

| Pattern | Matches |
|---|---|
| `0`, `'a'`, `"text"` | a literal value |
| `1..=9`, `'a'..='z'` | an inclusive range |
| `p \| q` | either pattern |
| `x` | anything, binding it to `x` |
| `_` | anything, binding nothing |
| `(a, b)`, `Point { x, y }`, `Some(v)` | destructures a tuple, struct or variant |
| `x @ 1..=9` | checks the subpattern and binds the whole value to `x` |
| `p if cond` | a **match guard**: the pattern, plus an extra condition |

One subtlety: the compiler cannot see inside guards, so for exhaustiveness it treats an arm
with a guard as possibly failing. That is why `classify` needs the final `_` even though
"even" and "odd" cover every big number.

## Option: absence as a value

Rust has no null. A value that may be missing has type **`Option<T>`**, an ordinary enum from
the standard library:

```rust
enum Option<T> {
    None,
    Some(T),
}
```

(`<T>` makes it **generic**: `Option<i32>`, `Option<String>` and so on; lesson 5 covers
generics.) The key fact is that `Option<i32>` and `i32` are **different types**. You cannot
use an `Option<i32>` where an `i32` is needed, so you cannot forget to check:

```rust
fn main() {
    let maybe: Option<i32> = Some(5);
    let n = maybe + 1;
}
```

```text
error[E0369]: cannot add `{integer}` to `Option<i32>`
 --> j5.rs:3:19
  |
3 |     let n = maybe + 1;
  |             ----- ^ - {integer}
  |             |
  |             Option<i32>
```

Here are the usual ways to get at the value:

```rust
fn find(haystack: &[i32], needle: i32) -> Option<usize> {
    for (i, &x) in haystack.iter().enumerate() {
        if x == needle {
            return Some(i);
        }
    }
    None
}

fn main() {
    let data = [4, 8, 15, 16, 23, 42];
    match find(&data, 15) {
        Some(i) => println!("15 is at index {i}"),
        None => println!("15 is missing"),
    }
    if let Some(i) = find(&data, 99) {
        println!("99 is at {i}");
    } else {
        println!("99 is missing");
    }
    let doubled = find(&data, 23).map(|i| i * 2);
    println!("doubled index: {doubled:?}, default: {}", find(&data, 7).unwrap_or(usize::MAX));

    let mut stack = vec![1, 2, 3];
    while let Some(top) = stack.pop() {
        print!("{top} ");
    }
    println!();
}
```

```text
15 is at index 2
99 is missing
doubled index: Some(8), default: 18446744073709551615
3 2 1 
```

* **`if let PATTERN = value { ... } else { ... }`** is a `match` with one interesting arm and a
  fallback.
* **`while let`** loops for as long as the pattern matches: here, until `pop` returns `None`.
* **Combinators** transform the `Option` without unpacking it: `.map(f)` applies `f` inside a
  `Some` and leaves `None` alone; `.and_then(f)` chains a function that itself returns an
  `Option`; `.unwrap_or(d)` gives a default. `|i| i * 2` is a **closure**, an anonymous
  function, like Python's `lambda i: i * 2`.
* **`.unwrap()`** returns the value or **panics** on `None`. It is fine in tests and
  throwaway code and a smell elsewhere, since it turns a type-checked absence back into a
  crash. `.expect("reason")` is the same with a message.

A fourth form, **`let else`**, binds a pattern or leaves the function, keeping the happy path
unindented:

```rust
fn parse_number(s: &str) -> Option<i32> {
    let Ok(n) = s.trim().parse::<i32>() else {
        return None;
    };
    Some(n * 10)
}
```

(`parse` returns a `Result`, `Option`'s sibling for errors, with variants `Ok` and `Err`: the
whole of lesson 6.)

:::example A traffic light as a state machine
**Problem.** Model a traffic light that cycles Red, Green, Amber, Red on a timer, but goes to
Red at once in an emergency, whatever its state. Make it impossible to forget a case.

**Plan.** The states are an enum, the events are an enum, and the transition is a `match` on
the *pair* (state, event). Exhaustiveness then checks all $3 \times 2 = 6$ combinations.

**Solution.**

1. Define the types. `Copy` is fine: they carry no data.

```rust
#[derive(Debug, Clone, Copy, PartialEq)]
enum Light { Red, Green, Amber }

#[derive(Debug, Clone, Copy)]
enum Event { Timer, Emergency }

fn next(light: Light, event: Event) -> Light {
    match (light, event) {
        (_, Event::Emergency) => Light::Red,
        (Light::Red, Event::Timer) => Light::Green,
        (Light::Green, Event::Timer) => Light::Amber,
        (Light::Amber, Event::Timer) => Light::Red,
    }
}

fn main() {
    let mut light = Light::Red;
    for e in [Event::Timer, Event::Timer, Event::Emergency, Event::Timer] {
        let new = next(light, e);
        println!("{light:?} --{e:?}--> {new:?}");
        light = new;
    }
}
```

```text
Red --Timer--> Green
Green --Timer--> Amber
Amber --Emergency--> Red
Red --Timer--> Green
```

2. The first arm, `(_, Event::Emergency)`, covers three pairs at once; the other three arms
   cover the timer pairs one by one. Together they cover all six.

**Check.** Delete the `Amber` arm and the compiler reports
`non-exhaustive patterns: `(Light::Amber, Event::Timer)` not covered`. Put a seventh arm
`(Light::Red, Event::Emergency) => ...` at the end and it warns that the arm is unreachable,
because the first arm already handles it. A state machine written this way cannot silently
ignore a combination, which is exactly the bug a forgotten `case` in a C `switch` produces.
:::

## How enums are laid out in memory

An enum value must have room for its **largest** variant plus a **tag** (also called the
**discriminant**) saying which variant it is. The compiler places the tag first and then lays
out each variant's fields after it, filling the gap after the tag with small fields and
inserting padding so every field is aligned (the same alignment rules as C structs in
prog-211, except that Rust may reorder fields). The total is rounded up to a multiple of the
largest alignment.

Some types have impossible bit patterns, called **niches**: a reference or `Box` is never
null, a `bool` is only 0 or 1, a `NonZeroU32` is never 0, and a `String`'s capacity never
exceeds `isize::MAX`. The compiler stores the tag *inside* such a niche when it can, so no
extra space is needed. This **niche optimisation** is why `Option<&T>` costs nothing over a
C pointer: `None` is represented as the null address.

```rust
use std::mem::size_of;
use std::num::NonZeroU32;
#[allow(dead_code)]
enum Shape { Circle { radius: f64 }, Rect { w: f64, h: f64 }, Triangle(f64, f64, f64) }
#[allow(dead_code)]
enum Message { Quit, Move { x: i32, y: i32 }, Write(String) }

fn main() {
    println!("u8           {:2}   Option<u8>          {:2}", size_of::<u8>(), size_of::<Option<u8>>());
    println!("u32          {:2}   Option<u32>         {:2}", size_of::<u32>(), size_of::<Option<u32>>());
    println!("&u32         {:2}   Option<&u32>        {:2}", size_of::<&u32>(), size_of::<Option<&u32>>());
    println!("Box<u32>     {:2}   Option<Box<u32>>    {:2}", size_of::<Box<u32>>(), size_of::<Option<Box<u32>>>());
    println!("NonZeroU32   {:2}   Option<NonZeroU32>  {:2}", size_of::<NonZeroU32>(), size_of::<Option<NonZeroU32>>());
    println!("String       {:2}   Option<String>      {:2}", size_of::<String>(), size_of::<Option<String>>());
    println!("Shape        {:2}   Message             {:2}", size_of::<Shape>(), size_of::<Message>());
}
```

```text
u8            1   Option<u8>           2
u32           4   Option<u32>          8
&u32          8   Option<&u32>         8
Box<u32>      8   Option<Box<u32>>     8
NonZeroU32    4   Option<NonZeroU32>   4
String       24   Option<String>      24
Shape        32   Message             24
```

:::example Working out an enum's size
**Problem.** Explain the sizes `Option<u32>` = 8 and `Shape` = 32 from the table above, and
why `Message` is 24 rather than 32.

**Plan.** Apply the layout rule: tag, then fields aligned, then round up to the largest
alignment. Then look for a niche.

**Solution.**

1. `Option<u32>`: the tag is one byte at offset 0. `Some`'s `u32` needs 4-byte alignment, so
   it goes at offset 4 and ends at 8. Every bit pattern of a `u32` is a valid number, so there
   is no niche. Total **8** bytes: half of it is tag and padding.
2. `Shape`: tag at offset 0; the largest variant, `Triangle`, has three `f64`s, each
   8-aligned, at offsets 8, 16 and 24, ending at 32. The alignment is 8 and 32 is a multiple
   of 8: **32** bytes. A `Circle` wastes 16 of them.
3. `Message` without a niche: `Write(String)` puts the 24-byte `String` at offset 8, giving
   32. But a `String`'s capacity field can never exceed `isize::MAX`, so values above that are
   a niche. The compiler encodes `Quit` and `Move` as impossible capacities, and stores
   `Move`'s two `i32`s in the other bytes. Total **24**, the size of a `String` alone.

**Check.** `size_of` confirms all three. The practical lesson: an enum is as big as its
biggest variant, so a rarely used huge variant makes every value huge. The standard fix is
to box it, `Big(Box<HugeStruct>)`, so that variant holds an 8-byte pointer instead.
:::

:::warning Common mistakes with structs, enums and matching
1. **Reaching for `_ =>` by habit.** A wildcard makes the `match` exhaustive forever, so
   adding a variant later produces no error where you need one. List variants explicitly
   when each one deserves thought.
2. **Putting a catch-all arm first.** Arms are tried top to bottom; `x => ...` or `_ => ...`
   before specific arms makes them unreachable (the compiler warns).
3. **`unwrap()` everywhere.** Each `unwrap` is a possible panic. Prefer `match`, `if let`,
   `unwrap_or`, `map` or `?` (lesson 6).
4. **Taking `self` when `&self` would do.** A method with `self` consumes the value; callers
   then cannot use it again. Use `self` only for transformations like `into_square`.
5. **Expecting a guard to count for exhaustiveness.** `x if x > 0` and `x if x <= 0` cover all
   integers, but the compiler does not analyse guards and will ask for another arm.
6. **Mixing up a variable pattern and a constant.** In `match n { limit => ... }`, `limit` is
   a *new binding* that matches everything, not a comparison with an existing variable named
   `limit`. Compare with a guard, `x if x == limit`, or use a `const` written in capitals.
7. **Huge enum variants.** One large variant makes every value of the enum that large; box
   the large payload.
:::

:::quiz Quick check
- q: "Which method signature fits a method that sorts a struct's internal vector in place?"
  options: ["`fn sort(self)`", "`fn sort(&self)`", "`fn sort(&mut self)`", "`fn sort()`"]
  answer: C
  solution: |
    1. Sorting changes the vector, so the method needs to write to `self`.
    2. It should leave the struct usable afterwards, so it should borrow, not take ownership.
    3. `&mut self` is a mutable borrow: **C**. A would consume the struct; B can only read; D has no `self`, so it is an associated function with no access to any instance.
- q: "Which of these are true of `match` in Rust? Select all that apply."
  type: multi
  options: ["Arms are tried from top to bottom", "Every possible value must be covered by some arm", "A guard `if cond` is taken into account when checking exhaustiveness", "`match` is an expression, so it can produce a value"]
  answer: [A, B, D]
  solution: |
    1. A: the first matching arm wins.
    2. B: non-exhaustive matches are error E0004.
    3. C is false: guards are treated as possibly failing, so they do not help cover cases.
    4. D: `let area = match s { ... };` is common, and every arm must then have the same type.
- q: "What is `size_of::<Option<&u64>>()` on a 64-bit machine?"
  options: ["`8`", "`9`", "`16`", "`1`"]
  answer: A
  solution: |
    1. A reference is 8 bytes and is never null.
    2. The niche optimisation uses the null address to represent `None`, so no tag is needed.
    3. The total is 8 bytes, the same as a C pointer. B ignores alignment and the niche; C is what you would get with a separate tag and padding.
- q: "`match n { 0 => \"zero\", x if x > 0 => \"positive\" }` with `n: i32`. What happens?"
  options: ["It compiles and returns `\"positive\"` for negative numbers", "It fails to compile: non-exhaustive patterns", "It compiles but panics on negative numbers", "It compiles with a warning only"]
  answer: B
  solution: |
    1. The arms cover 0 and, with a guard, positive numbers.
    2. Negative numbers are covered by no arm, and the guard is not trusted for exhaustiveness anyway.
    3. So the compiler reports E0004. Rust never inserts a run-time panic for a missing arm; that is the point of the check.
:::

## Exercises

:::exercise [easy] Option combinators
Model Rust's `Option` in Python with a class `Some` (provided) and Python's `None` standing
for Rust's `None`. Write `map_opt(opt, f)`, `and_then(opt, f)` and `unwrap_or(opt, default)`.
Note that `Some(None)` is a present value that happens to be `None`, and must not be confused
with absence: this is one of the things a real `Option` type gets right.

```python starter
class Some:
    def __init__(self, value):
        self.value = value
    def __eq__(self, other):
        return isinstance(other, Some) and self.value == other.value
    def __repr__(self):
        return f"Some({self.value!r})"

def map_opt(opt, f):
    pass

def and_then(opt, f):
    pass

def unwrap_or(opt, default):
    pass
```

```python tests
assert map_opt(Some(3), lambda x: x * 2) == Some(6)
assert map_opt(None, lambda x: x * 2) is None
half = lambda x: Some(x // 2) if x % 2 == 0 else None
assert and_then(Some(8), half) == Some(4)
assert and_then(Some(7), half) is None
assert and_then(None, half) is None
assert and_then(and_then(Some(8), half), half) == Some(2)
assert unwrap_or(Some(None), 5) is None, "Some(None) is not None"
assert unwrap_or(None, 5) == 5
assert map_opt(Some(None), lambda x: x is None) == Some(True)
```

:::solution
```python
class Some:
    def __init__(self, value):
        self.value = value
    def __eq__(self, other):
        return isinstance(other, Some) and self.value == other.value
    def __repr__(self):
        return f"Some({self.value!r})"

def map_opt(opt, f):
    match opt:
        case Some(value=v):
            return Some(f(v))
        case None:
            return None

def and_then(opt, f):
    match opt:
        case Some(value=v):
            return f(v)          # f already returns an Option: do not wrap it again
        case None:
            return None

def unwrap_or(opt, default):
    return opt.value if isinstance(opt, Some) else default
```
`map` wraps the function's result in `Some`; `and_then` does not, because its function
returns an `Option` itself. Using `map` with `half` would give `Some(Some(4))`, a nested
option, which is why chains of fallible steps use `and_then`. In Python, using bare values
and `None` cannot distinguish "absent" from "present and equal to `None`"; wrapping present
values in `Some` makes the two cases different shapes, which is what Rust's enum does.
:::
:::

:::exercise [easy] Which variants are missing?
Write `missing(variants, arms)`: `variants` lists an enum's variant names, and `arms` lists
the patterns of a `match`, each a variant name or `"_"`. Return the variants not covered, in
declaration order (an empty list means the match is exhaustive).

```python starter
def missing(variants, arms):
    pass
```

```python tests
assert missing(["Circle", "Rect", "Triangle"], ["Circle", "Rect"]) == ["Triangle"]
assert missing(["Circle", "Rect"], ["Rect", "Circle"]) == []
assert missing(["Red", "Amber", "Green"], ["Red", "_"]) == []
assert missing(["None", "Some"], []) == ["None", "Some"]
assert missing(["A", "B", "C"], ["C", "C", "A"]) == ["B"]
```

:::solution
```python
def missing(variants, arms):
    if "_" in arms:
        return []                  # a wildcard covers everything
    return [v for v in variants if v not in arms]
```
For a plain enum of fieldless variants, exhaustiveness is set coverage: the arms must
include every variant or a wildcard. Duplicate arms do not hurt coverage, but the second
copy is unreachable. The real algorithm, which must also handle nested patterns, tuples,
ranges and slices, generalises this idea; the hard exercise below does it for tuples.
:::
:::

:::exercise [medium] An expression evaluator
Arithmetic expressions are a classic enum: `enum Expr { Num(i64), Neg(Box<Expr>),
Add(Box<Expr>, Box<Expr>), Mul(...), Div(...) }`. (The `Box` is needed because a type cannot
contain itself directly: its size would be infinite.) Model it with tuples `("num", n)`,
`("neg", e)`, `("add", a, b)`, `("mul", a, b)`, `("div", a, b)` and write `evaluate(e)` with
Python's `match`. Division is integer division and must raise `ZeroDivisionError` for a zero
divisor; anything that is not an expression raises `ValueError`.

```python starter
def evaluate(e):
    pass
```

```python tests
two_plus_three_times_four = ("add", ("num", 2), ("mul", ("num", 3), ("num", 4)))
assert evaluate(("num", 7)) == 7
assert evaluate(two_plus_three_times_four) == 14
assert evaluate(("neg", ("add", ("num", 1), ("num", 1)))) == -2
assert evaluate(("div", ("num", 7), ("num", 2))) == 3
try:
    evaluate(("div", ("num", 1), ("num", 0))); assert False
except ZeroDivisionError:
    pass
try:
    evaluate(("pow", ("num", 2), ("num", 3))); assert False, "unknown variants must be rejected"
except ValueError:
    pass
```

:::hint
One `case` per variant, calling `evaluate` recursively on the sub-expressions. The last
`case _:` plays the role that exhaustiveness checking plays in Rust: here you must remember
it yourself.
:::

:::solution
```python
def evaluate(e):
    match e:
        case ("num", n):
            return n
        case ("neg", x):
            return -evaluate(x)
        case ("add", a, b):
            return evaluate(a) + evaluate(b)
        case ("mul", a, b):
            return evaluate(a) * evaluate(b)
        case ("div", a, b):
            d = evaluate(b)
            if d == 0:
                raise ZeroDivisionError("division by zero")
            return evaluate(a) // d
        case _:
            raise ValueError(f"not an expression: {e!r}")
```
The Rust version has the same shape, with one arm per variant and recursion on the boxed
children:

```rust
fn eval(e: &Expr) -> i64 {
    match e {
        Expr::Num(n) => *n,
        Expr::Neg(x) => -eval(x),
        Expr::Add(a, b) => eval(a) + eval(b),
        Expr::Mul(a, b) => eval(a) * eval(b),
        Expr::Div(a, b) => eval(a) / eval(b),
    }
}
```

Rust needs no `_` arm: the type allows only these five variants, and the compiler checks
that all five are handled. (Rust's integer division by zero panics; a careful version would
return `Option<i64>` or a `Result`, using `checked_div`.)
:::
:::

:::exercise [medium] Sizing an enum
Write `enum_size(variants)` using this lesson's layout rule. Each variant is a list of
fields `(size, align)`. The tag is one byte at offset 0. Within each variant, place the fields
in increasing order of alignment, each at the first offset after the previous one that is a
multiple of its alignment. The enum's size is the largest variant end, rounded up to the
largest alignment of any field (at least 1). Assume at least two variants and no niches.

```python starter
def enum_size(variants):
    pass
```

```python tests
U8, U16, U32, U64, F64 = (1, 1), (2, 2), (4, 4), (8, 8), (8, 8)
assert enum_size([[], [], []]) == 1, "a fieldless enum is just its tag"
assert enum_size([[U8], [U16]]) == 4
assert enum_size([[U32], [U8]]) == 8, "Option<u32>-like"
assert enum_size([[U8, U32], [U64]]) == 16
assert enum_size([[U16, U8, U8], []]) == 6
assert enum_size([[U8], [U8, U8]]) == 3
assert enum_size([[U64], [U32, U32], []]) == 16
assert enum_size([[U32, U8, U8, U8], []]) == 8, "small fields fill the gap after the tag"
assert enum_size([[F64], [F64, F64], [F64, F64, F64]]) == 32, "the Shape enum"
```

:::hint
Rounding `x` up to a multiple of `a` is `(x + a - 1) // a * a`. Each variant starts at
offset 1, just after the tag.
:::

:::solution
```python
def enum_size(variants):
    align, biggest = 1, 1
    for fields in variants:
        offset = 1                                   # just after the one-byte tag
        for size, a in sorted(fields, key=lambda f: f[1]):
            offset = (offset + a - 1) // a * a + size
            align = max(align, a)
        biggest = max(biggest, offset)
    return (biggest + align - 1) // align * align
```
Every test value matches what `std::mem::size_of` reports for the corresponding Rust enum
with integer fields (integers have no niches, so the model applies). Placing small fields
first lets them share the padding after the tag: `[U32, U8, U8, U8]` packs the three bytes
at offsets 1 to 3 and the `u32` at 4, for 8 bytes, where the opposite order would need 12.
Rust is free to do this because, unlike C, it does not promise to keep fields in declaration
order unless you write `#[repr(C)]` (lesson 8). The final rounding makes arrays of the enum
keep every element aligned.
:::
:::

:::exercise [hard] Exhaustiveness for tuples
Matching on a tuple of enums needs every *combination* covered. Write
`check_match(domains, arms)`. `domains` lists, for each tuple position, the variant names of
that position's enum; `arms` is a list of tuples whose entries are variant names or `"_"`.
Return `(missing, unreachable)`: `missing` is the list of uncovered value tuples, in the
order `itertools.product` generates them; `unreachable` lists the indices of arms that match
no value left uncovered by earlier arms.

```python starter
from itertools import product

def check_match(domains, arms):
    pass
```

```python tests
B = ["false", "true"]
assert check_match([B, B], [("false", "_"), ("true", "_")]) == ([], [])
assert check_match([B, B], [("true", "true"), ("false", "false")]) == ([("false", "true"), ("true", "false")], [])
assert check_match([B, B], [("_", "_"), ("true", "true")]) == ([], [1]), "an arm after a catch-all is unreachable"
Light = ["Red", "Amber", "Green"]
Ev = ["Timer", "Emergency"]
arms = [("_", "Emergency"), ("Red", "Timer"), ("Amber", "Timer"), ("Green", "Timer"), ("Red", "Emergency")]
assert check_match([Light, Ev], arms) == ([], [4])
assert check_match([Light, Ev], arms[:3]) == ([("Green", "Timer")], [])
assert check_match([["A"]], []) == ([("A",)], [])
assert check_match([B, Light], [("true", "_"), ("false", "Red"), ("_", "Red")]) == (
    [("false", "Amber"), ("false", "Green")], [2])
```

:::hint
Enumerate every value tuple with `product(*domains)`. Walk the arms in order, keeping a set of
values already covered; an arm is unreachable if every value it matches is already in the
set. A pattern matches a value if each position is `"_"` or equal.
:::

:::solution
```python
from itertools import product

def check_match(domains, arms):
    def matches(arm, value):
        return all(p == "_" or p == v for p, v in zip(arm, value))

    values = list(product(*domains))
    covered = set()
    unreachable = []
    for i, arm in enumerate(arms):
        new = [v for v in values if v not in covered and matches(arm, v)]
        if not new:
            unreachable.append(i)
        covered.update(new)
    missing = [v for v in values if v not in covered]
    return missing, unreachable
```
This is the traffic-light example from the lesson, checked mechanically: arm 4,
`(Red, Emergency)`, is unreachable because arm 0's `(_, Emergency)` already took it. Our
version enumerates every combination, which costs the *product* of the domain sizes: fine for
small enums, hopeless for integers or nested types. The real compiler uses an algorithm based
on Luc Maranget's paper "Warnings for pattern matching" (2007), which works on the patterns
themselves, splitting the value space into constructors only where the patterns distinguish
them, so a wildcard over `i64` never enumerates $2^{64}$ values.
:::
:::

:::exercise [hard] Simplifying expressions
Write `simplify(e)` for the expression tuples of the medium exercise, extended with variables
`("var", name)`. Simplify bottom-up (children first), then apply: constant folding of `add` and
`mul` on two numbers; `x + 0` and `0 + x` become `x`; `x * 0` and `0 * x` become `0`;
`x * 1` and `1 * x` become `x`; `neg` of a number folds; `neg(neg(x))` becomes `x`. Leave
anything else unchanged (you need not handle `div`).

```python starter
def simplify(e):
    pass
```

```python tests
x = ("var", "x")
assert simplify(("add", ("num", 2), ("num", 3))) == ("num", 5)
assert simplify(("add", x, ("num", 0))) == x
assert simplify(("mul", ("num", 1), x)) == x
assert simplify(("mul", x, ("add", ("num", 1), ("num", -1)))) == ("num", 0), "inner folds to 0 first"
assert simplify(("neg", ("neg", x))) == x
assert simplify(("neg", ("num", 4))) == ("num", -4)
assert simplify(("add", x, ("var", "y"))) == ("add", x, ("var", "y"))
assert simplify(("mul", ("add", x, ("num", 0)), ("mul", ("num", 2), ("num", 3)))) == ("mul", x, ("num", 6))
assert simplify(("neg", ("neg", ("neg", x)))) == ("neg", x)
```

:::hint
Match the outer shape first to simplify the children, then match the *rebuilt* node against
the rewrite rules, most specific first: two numbers before "one side is zero". Or-patterns
like `case ("add", ("num", 0), other) | ("add", other, ("num", 0)):` handle both orders in one
arm, exactly as Rust's `|` patterns do.
:::

:::solution
```python
def simplify(e):
    match e:
        case ("num", _) | ("var", _):
            return e
        case ("neg", x):
            x = simplify(x)
            match x:
                case ("num", n):
                    return ("num", -n)
                case ("neg", inner):
                    return inner
                case _:
                    return ("neg", x)
        case (op, a, b):
            a, b = simplify(a), simplify(b)
            match (op, a, b):
                case ("add", ("num", x), ("num", y)):
                    return ("num", x + y)
                case ("mul", ("num", x), ("num", y)):
                    return ("num", x * y)
                case ("add", ("num", 0), other) | ("add", other, ("num", 0)):
                    return other
                case ("mul", ("num", 0), _) | ("mul", _, ("num", 0)):
                    return ("num", 0)
                case ("mul", ("num", 1), other) | ("mul", other, ("num", 1)):
                    return other
                case _:
                    return (op, a, b)
```
Simplifying children first is what makes `x * (1 + -1)` collapse: the inner sum becomes
`0`, and only then does the `x * 0` rule see a zero. Arm order matters: two numbers are folded
before the zero and one rules, though here either order gives the same answer. Nested
patterns let each rule read like the algebra it encodes. This is how real compilers write
peephole optimisations, and pattern matching on enums is one reason Rust (like OCaml and
Haskell before it) is popular for writing compilers and interpreters. One caution: `x * 0 = 0`
is only valid because these expressions have no side effects; a rule that deletes `x` would
be wrong if evaluating `x` printed something.
:::
:::

:::summary
- A **struct** groups named fields; behaviour goes in an `impl` block with methods taking `&self` (read), `&mut self` (modify) or `self` (consume), and associated functions like `new`.
- An **enum** is a sum type: each value is one of several variants, each with its own data. Its data is reachable only through a pattern that has checked the variant.
- `match` tries patterns top to bottom and must be **exhaustive** (E0004); the compiler also warns about unreachable arms. Guards are not counted for exhaustiveness.
- Patterns destructure tuples, structs and variants, and support literals, ranges, `|`, `_`, `@` bindings and `if` guards.
- `Option<T>` replaces null: `Some(v)` or `None`, a different type from `T`, so absence cannot be ignored. Use `match`, `if let`, `while let`, `let else` and combinators like `map`, `and_then`, `unwrap_or`; use `unwrap` sparingly.
- An enum is as large as its largest variant plus a tag and padding; the **niche optimisation** hides the tag in impossible bit patterns, so `Option<&T>` and `Option<Box<T>>` are pointer-sized. Box huge variants.
:::
