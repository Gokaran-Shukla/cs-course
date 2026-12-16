---
title: "Traits and generics"
minutes: 85
objectives:
  - "Define traits with required and default methods, and implement them for your types"
  - "Write generic functions and types with trait bounds, using `impl Trait` and `where` clauses"
  - "Explain monomorphisation (static dispatch) and vtables (dynamic dispatch with `dyn Trait`), and choose between them"
  - "Use standard traits (`Debug`, `Display`, `Clone`, `PartialOrd`, `Add`, `Iterator`) and lazy iterator adapters"
  - "State the orphan rule and the dyn-compatibility rules, and read their errors"
---

The standard library's sort function works on a vector of integers, of strings, of floats,
of your own structs. In C, `qsort` achieves this by forgetting types: it takes `void *` and
a comparison function pointer, so a mistake in either is undefined behaviour, and every
comparison is an indirect call the compiler cannot inline. Python achieves it by checking
types at run time, on every comparison. Rust's `sort` is fully type-checked at compile
time **and** as fast as a hand-written sort for each element type. The tools that make this
possible are **traits**, which describe what a type can do, and **generics**, which let one
piece of code work for every type that can do it. This lesson covers both, and the two ways
Rust turns them into machine code: copying the code for each type, or looking functions up
in a table at run time.

## Traits: shared behaviour

A **trait** declares a set of methods that a type can provide. It is close to an
**interface** in Java or Go, or to an abstract base class in Python. A type **implements** a
trait with an `impl Trait for Type` block.

```rust
trait Shape {
    fn area(&self) -> f64;                  // required: every implementor writes it
    fn name(&self) -> String {              // provided: a default implementation
        String::from("shape")
    }
    fn describe(&self) -> String {
        format!("{} with area {:.2}", self.name(), self.area())
    }
}

struct Circle { r: f64 }
struct Square { side: f64 }

impl Shape for Circle {
    fn area(&self) -> f64 { std::f64::consts::PI * self.r * self.r }
    fn name(&self) -> String { String::from("circle") }
}

impl Shape for Square {
    fn area(&self) -> f64 { self.side * self.side }
}

fn print_it(s: &impl Shape) {               // generic: any type that implements Shape
    println!("{}", s.describe());
}

fn main() {
    print_it(&Circle { r: 1.0 });
    print_it(&Square { side: 2.0 });
}
```

```text
circle with area 3.14
shape with area 4.00
```

`area` is a **required method**: an `impl` must supply it or the program does not compile.
`name` and `describe` are **provided methods** with default bodies, which an `impl` may
override (`Circle` does for `name`) or inherit (`Square` does). Defaults can call required
methods, so a trait can offer a rich interface on top of a tiny core: the standard `Iterator`
trait has one required method, `next`, and over seventy provided ones.

Unlike classes, traits carry no data and there is no inheritance between structs. A type can
implement any number of traits, and you can implement your own traits for types you did not
write, including `i32` and `String`.

## Generics and trait bounds

A **generic** function has **type parameters**, written in angle brackets, which stand for
"some type, chosen by the caller". Here is a first attempt at a function that finds the
largest element of any slice:

```rust
fn largest<T>(xs: &[T]) -> &T {
    let mut best = &xs[0];
    for x in xs {
        if x > best {
            best = x;
        }
    }
    best
}
```

```text
error[E0369]: binary operation `>` cannot be applied to type `&T`
 --> m2.rs:4:14
  |
4 |         if x > best {
  |            - ^ ---- &T
  |            |
  |            &T
  |
help: consider restricting type parameter `T` with trait `PartialOrd`
  |
1 | fn largest<T: std::cmp::PartialOrd>(xs: &[T]) -> &T {
  |             ++++++++++++++++++++++
```

This error is the heart of Rust generics. The body is checked **once**, for an unknown `T`,
and may only use what `T` is *declared* to support. Nothing says that every `T` can be
compared, so `>` is not allowed. A **trait bound** `T: PartialOrd` adds that promise, and
then every caller must supply a `T` that keeps it:

```rust
fn largest<T: PartialOrd>(xs: &[T]) -> &T {
    let mut best = &xs[0];
    for x in xs {
        if x > best {
            best = x;
        }
    }
    best
}

fn main() {
    println!("{}", largest(&[3, 9, 2]));
    println!("{}", largest(&[1.5, -2.0]));
    println!("{}", largest(&["pear", "apple", "zucchini"]));
    let words = vec![String::from("b"), String::from("a")];
    println!("{}", largest(&words));
}
```

```text
9
1.5
zucchini
b
```

This is the opposite of C++ templates, which are checked only after substitution, when an
instantiation happens to fail, often with pages of errors from deep inside library code.
In Rust the contract is the signature: if the generic function compiles and the caller's
type satisfies the bounds, the call compiles.

Bounds can be combined and written in several equivalent ways:

```rust
fn show_max<T: PartialOrd + std::fmt::Display>(xs: &[T]) { /* ... */ }

fn show_max2<T>(xs: &[T])
where
    T: PartialOrd + std::fmt::Display,      // a where clause: tidier for long bounds
{ /* ... */ }

fn show_one(x: &impl std::fmt::Display) { /* ... */ }   // shorthand for one anonymous T
```

Types can be generic too: `Vec<T>`, `Option<T>`, `HashMap<K, V>` and your own
`struct Pair<T> { a: T, b: T }`, with `impl<T: PartialOrd> Pair<T> { ... }` adding methods
only when `T` supports what they need.

## Standard traits and operator overloading

Much of Rust's syntax is sugar for trait methods. `a + b` calls `Add::add(a, b)`; `a == b`
calls `PartialEq::eq`; `{}` in a format string calls `Display::fmt` and `{:?}` calls
`Debug::fmt`; a `for` loop calls `Iterator::next` until it returns `None`. Implementing those
traits makes your types work with the syntax:

```rust
use std::fmt;
use std::ops::Add;

#[derive(Debug, Clone, Copy, PartialEq)]
struct V2 { x: f64, y: f64 }

impl Add for V2 {
    type Output = V2;
    fn add(self, o: V2) -> V2 { V2 { x: self.x + o.x, y: self.y + o.y } }
}

impl fmt::Display for V2 {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "({}, {})", self.x, self.y)
    }
}

struct Countdown { n: u32 }

impl Iterator for Countdown {
    type Item = u32;                       // an associated type
    fn next(&mut self) -> Option<u32> {
        if self.n == 0 {
            None
        } else {
            self.n -= 1;
            Some(self.n + 1)
        }
    }
}

fn main() {
    let a = V2 { x: 1.0, y: 2.0 };
    let b = V2 { x: 0.5, y: -1.0 };
    println!("{} + {} = {}", a, b, a + b);
    println!("debug: {:?}", a + b);
    let v: Vec<u32> = Countdown { n: 5 }.collect();
    println!("{v:?}");
    let s: u32 = Countdown { n: 10 }.filter(|k| k % 3 == 0).map(|k| k * k).sum();
    println!("sum of squares of multiples of 3 up to 10: {s}");
}
```

```text
(1, 2) + (0.5, -1) = (1.5, 1)
debug: V2 { x: 1.5, y: 1.0 }
[5, 4, 3, 2, 1]
sum of squares of multiples of 3 up to 10: 126
```

`type Item = u32;` is an **associated type**: a type that each implementation chooses, once.
An iterator produces one kind of item, so `Item` is part of the trait rather than a generic
parameter (`Iterator<T>` would let one type be an iterator of several item types, which
makes no sense and would make type inference ambiguous).

Implementing the one required method `next` gave `Countdown` all the **iterator adapters**:
`filter`, `map`, `take`, `zip`, `enumerate`, `rev`, `sum`, `collect` and many more. Adapters
are **lazy**: `filter(...)` and `map(...)` only build a new iterator struct that wraps the
old one; no element is produced until something like `sum` or `collect` calls `next`. Each
adapter's `next` calls its inner iterator's `next`, so the whole chain processes one element
at a time with no intermediate vectors. After monomorphisation and inlining, the chain
usually compiles to the same loop you would write by hand: a zero-cost abstraction.

| Trait | What it gives | Usually obtained by |
|---|---|---|
| `Debug` | `{:?}` formatting | `#[derive(Debug)]` |
| `Display` | `{}` formatting, `.to_string()` | writing `impl` by hand |
| `Clone`, `Copy` | `.clone()`, implicit copies | derive |
| `PartialEq`, `Eq` | `==`, `!=` | derive |
| `PartialOrd`, `Ord` | `<`, `>`, sorting | derive (compares fields in order) |
| `Hash` | use as a `HashMap` key | derive |
| `Default` | `T::default()` | derive or by hand |
| `Add`, `Mul`, `Neg`, ... | operators | by hand |
| `Iterator` | `for` loops, adapters | by hand (`next`) |
| `From`, `Into` | conversions | by hand (lesson 6) |
| `Drop` | clean-up code | by hand (lesson 2) |

`PartialOrd` is "partial" because some values are incomparable: for floats, `NaN` is neither
less than, equal to, nor greater than anything. That is why you cannot call `.sort()` on a
`Vec<f64>`, which needs the total order `Ord`; use `v.sort_by(|a, b| a.total_cmp(b))`.

## Static dispatch: monomorphisation

How does one generic `largest` run on integers, floats and strings at full speed? The
compiler **monomorphises** it: for each concrete type a caller uses, it generates a separate
copy of the function with `T` replaced by that type, then optimises each copy on its own.
The program above contains four machine-code functions, `largest::<i32>`,
`largest::<f64>`, `largest::<&str>` and `largest::<String>`, and each `>` compiles to the
right instruction for its type: an integer compare, a floating-point compare, or a call to
the string comparison. Choosing the function at compile time is called **static dispatch**.

Here is the idea in Python: a "compiler" that stamps out one specialised function per type,
caching the copies it has made.

```python run
instances = {}

def monomorphise(generic, ty, impls):
    """Return the copy of `generic` specialised for type `ty`, making it on first use."""
    key = (generic.__name__, ty)
    if key not in instances:
        gt = impls[ty]["gt"]                      # resolve the trait method now, once
        def specialised(xs):
            return generic(xs, gt)
        specialised.__name__ = f"{generic.__name__}::<{ty}>"
        instances[key] = specialised
    return instances[key]

def largest(xs, gt):
    best = xs[0]
    for x in xs:
        if gt(x, best):
            best = x
    return best

impls = {"i32": {"gt": lambda a, b: a > b},
         "&str": {"gt": lambda a, b: a > b},
         "Reverse<i32>": {"gt": lambda a, b: a < b}}

for ty, data in [("i32", [3, 9, 2]), ("&str", ["pear", "apple"]), ("i32", [7, 1]),
                 ("Reverse<i32>", [3, 9, 2])]:
    f = monomorphise(largest, ty, impls)
    print(f.__name__, "->", f(data))
print("copies generated:", sorted(name for name, _ in instances), len(instances))
```

The second `i32` call reused the existing copy. The benefits of monomorphisation are speed
(no indirect calls; each copy can be inlined and vectorised) and full type information. The
costs are **compile time** and **code size**: a generic used with fifty types is compiled
fifty times. This is the main reason large Rust programs build slowly, and why binary size
matters in embedded work.

## Dynamic dispatch: trait objects and vtables

Sometimes you do not know the types at compile time, or you want one collection holding
different types. A `Vec<T>` holds only one `T`. For "a list of shapes, any shapes", Rust
offers **trait objects**, written `dyn Shape`:

```rust
trait Shape {
    fn area(&self) -> f64;
}
struct Circle { r: f64 }
struct Square { side: f64 }
impl Shape for Circle { fn area(&self) -> f64 { 3.14159 * self.r * self.r } }
impl Shape for Square { fn area(&self) -> f64 { self.side * self.side } }

fn main() {
    let shapes: Vec<Box<dyn Shape>> = vec![
        Box::new(Circle { r: 1.0 }),
        Box::new(Square { side: 2.0 }),
        Box::new(Circle { r: 0.5 }),
    ];
    let total: f64 = shapes.iter().map(|s| s.area()).sum();
    println!("total area {total:.3}");
    println!("&Circle    {} bytes", std::mem::size_of::<&Circle>());
    println!("&dyn Shape {} bytes", std::mem::size_of::<&dyn Shape>());
    println!("Box<dyn Shape> {} bytes", std::mem::size_of::<Box<dyn Shape>>());
}
```

```text
total area 7.927
&Circle    8 bytes
&dyn Shape 16 bytes
Box<dyn Shape> 16 bytes
```

`dyn Shape` is a type whose size is unknown at compile time (a circle and a square have
different sizes), so it always lives behind a pointer: `&dyn Shape`, `Box<dyn Shape>`. That
pointer is **fat**: one word points at the data and the other at a **vtable** ("virtual
method table"), a static table the compiler generates once per (type, trait) pair. It holds
the type's size, its alignment, a pointer to its drop function, and one function pointer per
trait method:

```text
 Box<dyn Shape> for a Square         vtable for (Square, Shape)  (in read-only data)
 +-----------+                       +------------------------------+
 | data  ----------> Square{2.0}     | drop_in_place::<Square>      |
 | vtable ---------------------->    | size  = 8                    |
 +-----------+                       | align = 8                    |
                                     | area  = <Square as Shape>::area |
                                     +------------------------------+
```

A call `s.area()` on a trait object becomes: load the vtable pointer, load the `area` slot,
and call through it, passing the data pointer as `self`. Choosing the function at run time
like this is **dynamic dispatch**, the same mechanism as C++ virtual functions. It costs an
indirect call per method (a few nanoseconds, more if it defeats inlining and branch
prediction) but generates only one copy of the calling code.

Unlike C++, the vtable pointer is not stored inside every object: a plain `Circle` is just
its `f64`. The vtable is attached only when you make a trait object, so types you never use
dynamically pay nothing.

| | Generics `<T: Shape>` / `impl Shape` | Trait objects `dyn Shape` |
|---|---|---|
| Dispatch | static: chosen at compile time | dynamic: via vtable at run time |
| Machine code | one copy per type used | one copy |
| Speed | fastest; can inline | an indirect call per method |
| Mixed types in one collection | no | yes: `Vec<Box<dyn Shape>>` |
| Pointer size | thin (8 bytes) | fat (16 bytes) |

Not every trait can be used as `dyn Trait`. A vtable needs one fixed function pointer per
method, so the trait must be **dyn compatible** (formerly called "object safe"): no method
may return `Self` by value or have its own generic type parameters, because there is no
single function to put in the table for those.

```rust
trait Duplicate {
    fn duplicate(&self) -> Self;
}
fn main() {
    let v: Vec<Box<dyn Duplicate>> = Vec::new();
}
```

```text
error[E0038]: the trait `Duplicate` is not dyn compatible
 --> m7.rs:5:24
  |
5 |     let v: Vec<Box<dyn Duplicate>> = Vec::new();
  |                        ^^^^^^^^^ `Duplicate` is not dyn compatible
  |
note: for a trait to be dyn compatible it needs to allow building a vtable
 --> m7.rs:2:28
  |
1 | trait Duplicate {
  |       --------- this trait is not dyn compatible...
2 |     fn duplicate(&self) -> Self;
  |                            ^^^^ ...because method `duplicate` references the `Self` type in its return type
  = help: consider moving `duplicate` to another trait
```

The caller of `duplicate` on a `dyn Duplicate` would not know how many bytes the returned
`Self` occupies, so it could not reserve space for it.

### The orphan rule

You may implement a trait for a type only if the trait **or** the type is defined in your own
crate (a **crate** is one compilation unit: a library or program). This **orphan rule**
guarantees that two libraries cannot both implement the same trait for the same type, which
would make the program ambiguous:

```rust
use std::fmt;
impl fmt::Display for Vec<i32> {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result { write!(f, "vec") }
}
```

```text
error[E0117]: only traits defined in the current crate can be implemented for types defined outside of the crate
 --> m6.rs:2:1
  |
2 | impl fmt::Display for Vec<i32> {
  | ^^^^^^^^^^^^^^^^^^^^^^--------
  |                       |
  |                       `Vec` is not defined in the current crate
  |
  = note: impl doesn't have any local type before any uncovered type parameters
  = note: define and implement a trait or new type instead
```

The note names the standard fix, the **newtype** from lesson 4: `struct Readings(Vec<i32>);`
is your type, so `impl fmt::Display for Readings` is allowed.

:::example Choosing static or dynamic dispatch
**Problem.** You are writing a plotting library. (a) A function `draw_all` draws a scene of
circles, lines and text labels in the order the user added them. (b) A function
`bounding_box` computes the box around a slice of points, where points may be `(f32, f32)`,
`(f64, f64)` or a user's own point type. Which dispatch should each use?

**Plan.** Ask two questions for each: is the set of types fixed or open, and does one
collection hold several types at once?

**Solution.**

1. **(a)** One collection holds different types, in a user-chosen order. A `Vec<T>` cannot do
   that, so there are two candidates:
   * `Vec<Box<dyn Drawable>>`: open to new types (users can implement `Drawable` for their own
     shapes), one indirect call per draw. Drawing is far slower than an indirect call, so the
     cost is invisible.
   * `Vec<Element>` with `enum Element { Circle(..), Line(..), Label(..) }`: a closed set,
     dispatched by `match`, no heap allocation per element, exhaustiveness checked.

   Choose `dyn Drawable` if users must add their own kinds of element; choose the enum if the
   library owns the full list.
2. **(b)** A slice is homogeneous, and the loop body is a few arithmetic operations per point,
   where an indirect call would cost more than the work. Use generics:
   `fn bounding_box<P: Point>(pts: &[P]) -> Rect`. Each point type gets its own optimised,
   possibly vectorised copy.

**Check.** The rule of thumb: generics by default; `dyn Trait` for heterogeneous collections,
plug-in architectures and to cut compile time or code size; an enum when the set of variants
is closed and known.
:::

:::example Implementing Iterator for a struct
**Problem.** Write an iterator over the Fibonacci numbers that fit in a `u64`, and use
adapters to sum the even ones below four million (Project Euler's second problem).

**Plan.** Store the two most recent numbers in a struct; `next` returns the current one and
advances. Use `checked_add` (lesson 1) to end cleanly instead of overflowing.

**Solution.**

```rust
struct Fib { a: u64, b: Option<u64> }

impl Iterator for Fib {
    type Item = u64;
    fn next(&mut self) -> Option<u64> {
        let b = self.b?;                    // None once we have overflowed: stop
        let out = self.a;
        self.b = self.a.checked_add(b);     // None if the next one would overflow
        self.a = b;
        Some(out)
    }
}

fn main() {
    let first: Vec<u64> = Fib { a: 0, b: Some(1) }.take(10).collect();
    println!("{first:?}");
    let s: u64 = Fib { a: 0, b: Some(1) }
        .take_while(|&x| x < 4_000_000)
        .filter(|x| x % 2 == 0)
        .sum();
    println!("even sum below 4 million: {s}");
    println!("Fibonacci numbers that fit in u64: {}", Fib { a: 0, b: Some(1) }.count());
}
```

```text
[0, 1, 1, 2, 3, 5, 8, 13, 21, 34]
even sum below 4 million: 4613732
Fibonacci numbers that fit in u64: 93
```

1. `self.b?` uses the `?` operator on an `Option`: if `self.b` is `None`, `next` returns `None`
   at once (lesson 6 explains `?` fully).
2. `take_while`, `filter` and `sum` come free with `Iterator`; nothing is computed until `sum`
   pulls values through.

**Check.** 4613732 is the known answer to Project Euler problem 2. `count()` shows the
sequence ends after 93 numbers instead of overflowing.
:::

:::warning Common mistakes with traits and generics
1. **Using an operation the bounds do not promise.** Inside a generic function you may only
   use what the bounds declare; add the bound the compiler suggests (`T: PartialOrd`,
   `T: Clone`, `T: std::fmt::Display`).
2. **Writing `Vec<Shape>` or `fn f(s: Shape)`.** A trait is not a type. Use a generic
   (`impl Shape`, `T: Shape`) or a trait object behind a pointer (`&dyn Shape`,
   `Box<dyn Shape>`).
3. **Reaching for `dyn` by habit from object-oriented languages.** Generics are the default
   in Rust; use `dyn` when you need mixed types or to limit code size.
4. **Calling `.sort()` on floats.** `f64` is only `PartialOrd`; use `sort_by` with
   `total_cmp` or `partial_cmp(...).unwrap()` if you know there are no `NaN`s.
5. **Forgetting that adapters are lazy.** `v.iter().map(|x| println!("{x}"));` does
   nothing (the compiler warns "unused `Map` that must be used"). Consume the iterator with
   `for`, `collect`, `sum` or `for_each`.
6. **Fighting the orphan rule.** You cannot implement a foreign trait for a foreign type;
   wrap the type in a newtype.
7. **Expecting a trait with `fn new() -> Self` or generic methods to work as `dyn Trait`.**
   Such methods break dyn compatibility; add `where Self: Sized` to them to exclude them from
   the vtable, or split the trait.
:::

:::quiz Quick check
- q: "What does monomorphisation do with `fn largest<T: PartialOrd>(xs: &[T]) -> &T` when it is called with `&[i32]`, `&[f64]` and again `&[i32]`?"
  options: ["Generates one copy that checks the type at run time", "Generates two copies: one for `i32` and one for `f64`", "Generates three copies, one per call", "Builds a vtable and calls `>` through it"]
  answer: B
  solution: |
    1. Monomorphisation makes one specialised copy per distinct concrete type.
    2. The two `i32` calls share `largest::<i32>`; the `f64` call uses `largest::<f64>`: two copies.
    3. A and D describe dynamic dispatch, which generics do not use; C confuses calls with types.
- q: "Which of these are true of `Box<dyn Shape>`? Select all that apply."
  type: multi
  options: ["It is 16 bytes: a data pointer and a vtable pointer", "Calling a method on it is an indirect call through a table", "Every `Circle` value stores a vtable pointer, even when not used as a trait object", "A `Vec<Box<dyn Shape>>` can hold circles and squares together"]
  answer: [A, B, D]
  solution: |
    1. A: a trait-object pointer is fat: data plus vtable.
    2. B: the method address is loaded from the vtable at run time.
    3. C is false: Rust attaches the vtable pointer to the reference, not to the object, so a plain `Circle` carries none.
    4. D: that is the main reason to use trait objects.
- q: "Why can't a trait with the method `fn duplicate(&self) -> Self` be used as `dyn Trait`?"
  options: ["Because `&self` methods are not allowed in traits", "Because the caller could not know the size of the returned value, so the vtable cannot have a single entry for it", "Because traits cannot mention `Self`", "Because of the orphan rule"]
  answer: B
  solution: |
    1. Through `dyn Trait`, the concrete type is unknown at compile time.
    2. Returning `Self` by value requires knowing its size to reserve space for it, which is impossible here.
    3. A and C are false: `&self` and `Self` are fine in traits generally; D is an unrelated rule about where impls may be written.
- q: "`v.iter().filter(|x| **x > 2).map(|x| x * 10)` on its own, with no further call. How many elements are processed?"
  options: ["All of them, twice", "All of them, once", "None", "Only the first"]
  answer: C
  solution: |
    1. `filter` and `map` are lazy adapters: they only build wrapper structs.
    2. Elements are pulled through only when something calls `next`, such as `collect`, `sum` or a `for` loop.
    3. With no consumer, nothing is processed (and the compiler warns that the iterator is unused).
:::

## Exercises

:::exercise [easy] Default methods
Model how a method call on a type is resolved against a trait. `impls` maps each type name to
a dictionary of the methods its `impl` block defines; `defaults` holds the trait's provided
methods. Write `resolve(impls, defaults, typ, method)` returning the function to call: the
type's own method if it defines one, else the default. Raise `TypeError` if the type does not
implement the trait at all, or if the method is required and the type did not define it.

```python starter
def resolve(impls, defaults, typ, method):
    pass
```

```python tests
defaults = {"name": lambda self: "shape"}
impls = {"Circle": {"area": lambda self: 3.0, "name": lambda self: "circle"},
         "Square": {"area": lambda self: 4.0},
         "Blob": {}}
assert resolve(impls, defaults, "Circle", "name")(None) == "circle"
assert resolve(impls, defaults, "Square", "name")(None) == "shape", "falls back to the default"
assert resolve(impls, defaults, "Square", "area")(None) == 4.0
for typ, m in [("Triangle", "area"), ("Blob", "area")]:
    try:
        resolve(impls, defaults, typ, m)
        assert False, f"{typ}.{m} should be an error"
    except TypeError:
        pass
```

:::solution
```python
def resolve(impls, defaults, typ, method):
    own = impls.get(typ)
    if own is None:
        raise TypeError(f"the trait is not implemented for `{typ}`")
    if method in own:
        return own[method]
    if method in defaults:
        return defaults[method]
    raise TypeError(f"`{typ}` does not implement required method `{method}`")
```
An override always wins over a default, and a default is shared by every type that does not
override it. The real compiler does this check when it compiles the `impl` block, not at the
call: an `impl Shape for Blob {}` without `area` is rejected at once with E0046 ("not all
trait items implemented"), so the second kind of `TypeError` can never happen at run time in
Rust.
:::
:::

:::exercise [easy] The iterator protocol
Rust's `Iterator::next` returns `Some(item)` or `None`. Model it in Python with `None` as the
end marker (our items are never `None`). Write a class `Countdown(n)` whose `next()` returns
`n, n-1, ..., 1` and then `None` forever, and a function `collect(it)` that calls `next` until
`None` and returns the list of items.

```python starter
class Countdown:
    def __init__(self, n):
        self.n = n

    def next(self):
        pass

def collect(it):
    pass
```

```python tests
assert collect(Countdown(5)) == [5, 4, 3, 2, 1]
assert collect(Countdown(0)) == []
c = Countdown(2)
assert collect(c) == [2, 1]
assert c.next() is None, "an exhausted iterator keeps returning None"
```

:::solution
```python
class Countdown:
    def __init__(self, n):
        self.n = n

    def next(self):
        if self.n == 0:
            return None
        self.n -= 1
        return self.n + 1

def collect(it):
    out = []
    while (x := it.next()) is not None:
        out.append(x)
    return out
```
This is a line-for-line translation of the Rust `Countdown`. The iterator holds its own state
and advances it on each call, which is why Rust's `next` takes `&mut self`. Python's built-in
protocol is the same idea with a different end signal: `__next__` raises `StopIteration`
instead of returning `None`, because Python has no `Option` type to make "no more items" an
ordinary value.
:::
:::

:::exercise [medium] Checking bounds and counting copies
Model what the compiler does with generic calls. `impls` maps each type to the set of traits it
implements; `bounds` maps each generic function to its list of trait bounds; `calls` is a
list of `(function, type)` calls. Write `check_calls(impls, bounds, calls)` returning
`(errors, instances)`. For each call, every bound the type lacks produces the error
``the trait bound `TYPE: TRAIT` is not satisfied in call to `FN` ``, in bound order. A call
with no errors needs the instance `(FN, TYPE)`; list each instance once, in order of first
need.

```python starter
def check_calls(impls, bounds, calls):
    pass
```

```python tests
impls = {"i32": {"Copy", "PartialOrd", "Display"}, "f64": {"Copy", "PartialOrd", "Display"},
         "String": {"PartialOrd", "Display", "Clone"}, "Point": {"Clone"}}
bounds = {"largest": ["PartialOrd"], "largest_copy": ["PartialOrd", "Copy"], "show": ["Display"]}
errs, inst = check_calls(impls, bounds, [("largest", "i32"), ("largest", "f64"), ("largest", "i32"), ("show", "String")])
assert errs == [] and inst == [("largest", "i32"), ("largest", "f64"), ("show", "String")]
errs, inst = check_calls(impls, bounds, [("largest_copy", "String")])
assert errs == ["the trait bound `String: Copy` is not satisfied in call to `largest_copy`"] and inst == []
errs, inst = check_calls(impls, bounds, [("show", "Point"), ("largest_copy", "Point"), ("show", "i32")])
assert errs == ["the trait bound `Point: Display` is not satisfied in call to `show`",
                "the trait bound `Point: PartialOrd` is not satisfied in call to `largest_copy`",
                "the trait bound `Point: Copy` is not satisfied in call to `largest_copy`"]
assert inst == [("show", "i32")]
errs, inst = check_calls(impls, bounds, [("show", "Unknown")])
assert len(errs) == 1, "an unknown type implements nothing"
```

:::hint
For each call, compute the list of missing bounds with a comprehension over `bounds[fn]`.
Use `impls.get(ty, set())` so unknown types implement nothing.
:::

:::solution
```python
def check_calls(impls, bounds, calls):
    errors, instances = [], []
    for fn, ty in calls:
        missing = [t for t in bounds[fn] if t not in impls.get(ty, set())]
        for t in missing:
            errors.append(f"the trait bound `{ty}: {t}` is not satisfied in call to `{fn}`")
        if not missing and (fn, ty) not in instances:
            instances.append((fn, ty))
    return errors, instances
```
This mirrors the two separate jobs of the compiler. **Type checking** happens per call site
and needs only the signature: does the argument type satisfy each bound? (This is rustc's
error E0277.) **Monomorphisation** happens later and needs only the set of distinct
`(function, type)` pairs; repeated calls reuse one copy. Because the body was checked once,
generically, against the bounds, no instantiation can fail after the bounds are satisfied,
which is why Rust never reports errors from inside a generic body at instantiation time, as
C++ templates do.
:::
:::

:::exercise [medium] Building vtables
Model trait objects. A vtable is a list with one slot per entry of `SLOTS` (given). Write
`make_vtable(impl, defaults)`, which fills each slot from `impl` or else from `defaults` and
raises `TypeError` naming the slot if neither has it; `dyn_call(fat, method, *args)`, where a
fat pointer is a tuple `(data, vtable)`, calling the slot's function with `data` as `self`; and
`drop_all(fats)`, which calls each object's `drop` slot in order, as dropping a
`Vec<Box<dyn Shape>>` does.

```python starter
SLOTS = ["drop", "size", "align", "area", "name"]

def make_vtable(impl, defaults):
    pass

def dyn_call(fat, method, *args):
    pass

def drop_all(fats):
    pass
```

```python tests
log = []
defaults = {"name": lambda d: "shape", "drop": lambda d: log.append(f"drop {d}")}
circle = make_vtable({"size": lambda d: 8, "align": lambda d: 8, "area": lambda d: 3 * d["r"] ** 2,
                      "name": lambda d: "circle"}, defaults)
square = make_vtable({"size": lambda d: 8, "align": lambda d: 8, "area": lambda d: d["side"] ** 2,
                      "drop": lambda d: log.append("square freed")}, defaults)
shapes = [({"r": 1}, circle), ({"side": 2}, square), ({"r": 2}, circle)]
assert [dyn_call(s, "area") for s in shapes] == [3, 4, 12]
assert [dyn_call(s, "name") for s in shapes] == ["circle", "shape", "circle"]
assert circle[SLOTS.index("size")](None) == 8
assert len(circle) == len(SLOTS)
assert square[SLOTS.index("name")] is defaults["name"], "the default is shared, not copied"
drop_all(shapes)
assert log == ["drop {'r': 1}", "square freed", "drop {'r': 2}"]
try:
    make_vtable({"size": lambda d: 1, "align": lambda d: 1}, defaults)
    assert False, "a missing required method must be an error"
except TypeError as e:
    assert "area" in str(e)
```

:::hint
`make_vtable` is a loop over `SLOTS`. In `dyn_call`, the slot number is `SLOTS.index(method)`:
in the real compiler that index is a constant fixed at compile time, so the call is just
"load the word at vtable + offset, and jump to it".
:::

:::solution
```python
SLOTS = ["drop", "size", "align", "area", "name"]

def make_vtable(impl, defaults):
    table = []
    for slot in SLOTS:
        if slot in impl:
            table.append(impl[slot])
        elif slot in defaults:
            table.append(defaults[slot])
        else:
            raise TypeError(f"missing method `{slot}`")
    return table

def dyn_call(fat, method, *args):
    data, vtable = fat
    return vtable[SLOTS.index(method)](data, *args)

def drop_all(fats):
    for fat in fats:
        dyn_call(fat, "drop")
```
All `Circle` objects share one vtable, built once (in Rust, at compile time, as static
data); each fat pointer just points to it. The call site does not know or care which type it
holds: it knows only the slot layout, which the trait fixes. The `drop`, `size` and `align`
slots are why `Box<dyn Shape>` can free its contents correctly without knowing the type:
dropping the box calls the drop slot and then frees `size` bytes with alignment `align`.
Default methods appear in the vtable like any other method, pointing at the shared default
code instantiated for that type.
:::
:::

:::exercise [hard] Lazy iterator adapters
Build the machinery behind `.filter().map().take()`. Each class has a `next()` returning an
item or `None` (items are never `None`). Write `Map(it, f)`, `Filter(it, pred)`, `Take(it, n)`
and `Zip(a, b)`, plus `collect(it)`. They must be **lazy**: constructing an adapter does no
work, and each `next` pulls only as many items from its source as it needs. In particular,
`Take` must not touch its source once it has produced `n` items, and `Zip` stops as soon as
either side is exhausted. `Counter` (given) is an infinite source that counts its calls.

```python starter
class Counter:
    def __init__(self):
        self.calls = 0
        self.n = 0
    def next(self):
        self.calls += 1
        self.n += 1
        return self.n - 1

class Map:
    def __init__(self, it, f):
        pass
    def next(self):
        pass

class Filter:
    def __init__(self, it, pred):
        pass
    def next(self):
        pass

class Take:
    def __init__(self, it, n):
        pass
    def next(self):
        pass

class Zip:
    def __init__(self, a, b):
        pass
    def next(self):
        pass

def collect(it):
    pass
```

```python tests
src = Counter()
assert collect(Take(Filter(src, lambda x: x % 2 == 0), 3)) == [0, 2, 4]
assert src.calls == 5, f"laziness: the source should be asked 5 times, not {src.calls}"
src = Counter()
pipeline = Map(Filter(src, lambda x: x % 3 == 0), lambda x: x * x)
assert src.calls == 0, "building an adapter does no work"
assert collect(Take(pipeline, 4)) == [0, 9, 36, 81]
src = Counter()
assert collect(Take(src, 0)) == [] and src.calls == 0
a, b = Counter(), Take(Counter(), 2)
assert collect(Zip(a, b)) == [(0, 0), (1, 1)]
assert a.calls == 3, "zip asks a, then finds b empty"
assert collect(Map(Take(Counter(), 3), lambda x: x + 10)) == [10, 11, 12]
```

:::hint
`Filter.next` loops, pulling from its source until an item passes or the source returns
`None`. `Take` keeps a countdown and returns `None` *before* calling its source when the
countdown is zero. The infinite `Counter` will hang your tests if any adapter is eager.
:::

:::solution
```python
class Counter:
    def __init__(self):
        self.calls = 0
        self.n = 0
    def next(self):
        self.calls += 1
        self.n += 1
        return self.n - 1

class Map:
    def __init__(self, it, f):
        self.it, self.f = it, f
    def next(self):
        x = self.it.next()
        return None if x is None else self.f(x)

class Filter:
    def __init__(self, it, pred):
        self.it, self.pred = it, pred
    def next(self):
        while True:
            x = self.it.next()
            if x is None or self.pred(x):
                return x

class Take:
    def __init__(self, it, n):
        self.it, self.n = it, n
    def next(self):
        if self.n == 0:
            return None
        self.n -= 1
        return self.it.next()

class Zip:
    def __init__(self, a, b):
        self.a, self.b = a, b
    def next(self):
        x = self.a.next()
        if x is None:
            return None
        y = self.b.next()
        if y is None:
            return None
        return (x, y)

def collect(it):
    out = []
    while (x := it.next()) is not None:
        out.append(x)
    return out
```
Each adapter is a struct holding its source plus a little state, exactly like Rust's
`std::iter::Map`, `Filter`, `Take` and `Zip`. A pipeline is a chain of nested structs, and
one `collect` drives the outermost `next`, which pulls one item at a time through the
whole chain. That is why adapters work on infinite sources and never allocate intermediate
lists. In Rust the nested types are concrete, e.g.
`Take<Map<Filter<Counter, F1>, F2>>`, so every `next` call is statically dispatched and the
compiler can inline the entire chain into one loop; in Python each `next` is a dynamic method
lookup, which is why the same pipeline is fast in Rust and slow in Python. Note the `Zip`
detail the test checks: `a` was asked a third time before `b` reported its end, so that
third item is lost, and Rust's `Zip` behaves the same way.
:::
:::

:::exercise [hard] Generics or trait objects?
For each design, say whether you would use generics, a trait object (`dyn`), or an enum, and
justify the choice in terms of dispatch cost, code size, flexibility and the language rules.

1. A `Logger` that an application chooses at start-up from a config file: console, file or
   network.
2. A numeric routine `dot(a, b)` used with `f32` and `f64` in a hot inner loop.
3. An abstract syntax tree for a small language with eight kinds of node.
4. A trait `Plugin` with a method `fn configure<T: Settings>(&mut self, s: &T)` that you want
   to store as `Vec<Box<dyn Plugin>>`.

:::solution
1. **Trait object**, `Box<dyn Logger>`. The type is decided at run time from a config file,
   so it cannot be a compile-time type parameter. Logging calls are rare compared with
   arithmetic, so an indirect call is negligible, and new logger kinds can be added without
   touching the code that uses them. (An enum also works if the set of loggers is fixed.)
2. **Generics**, `fn dot<T: Float>(a: &[T], b: &[T]) -> T` (with a numeric trait such as the
   one in the `num-traits` crate). Monomorphisation produces separate `f32` and `f64` loops,
   each fully inlined and vectorised with the right SIMD instructions. An indirect call per
   multiply-add would cost more than the arithmetic itself.
3. **An enum**, `enum Node { Num(i64), Var(String), Add(Box<Node>, Box<Node>), ... }`. The set
   of node kinds is closed and known; every pass over the tree (evaluation, printing, type
   checking) is a `match` that the compiler checks for exhaustiveness, so adding a ninth node
   kind flags every pass that must handle it. Trait objects would scatter each pass across
   eight `impl` blocks and lose that check.
4. **Not as written.** A generic method breaks dyn compatibility: the vtable would need one
   entry for every possible `T`, an unbounded set, and `configure` is generic so its copies
   are made only on demand at compile time. Fixes: take a trait object instead,
   `fn configure(&mut self, s: &dyn Settings)`; or mark the method `where Self: Sized` so it is
   left out of the vtable (then it cannot be called through `dyn Plugin`); or move it into a
   separate trait. The compiler reports the original design as E0038, naming the method.
:::
:::

:::summary
- A **trait** declares methods a type can provide; required methods must be implemented, provided methods have defaults that may be overridden.
- **Generic** code with **trait bounds** (`T: PartialOrd`, `impl Display`, `where` clauses) is checked once against the bounds; callers must satisfy them (E0369, E0277).
- **Monomorphisation** (static dispatch) generates one optimised copy per concrete type: fastest, but more compile time and code size.
- **Trait objects** `dyn Trait` live behind fat pointers (data plus **vtable**) and dispatch at run time through the vtable: one copy of the code, mixed types in one collection, an indirect call per method. Only **dyn-compatible** traits qualify (E0038).
- Operators, formatting, comparison and `for` loops are all trait methods (`Add`, `Display`, `Debug`, `PartialOrd`, `Iterator`); associated types like `Iterator::Item` are chosen once per implementation.
- Iterator adapters are **lazy** structs that pull one item at a time; after inlining they usually compile to a hand-written loop.
- The **orphan rule** (E0117) allows `impl Trait for Type` only if the trait or the type is local; use a newtype otherwise.
:::
