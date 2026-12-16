---
title: "Error handling"
minutes: 80
objectives:
  - "Distinguish unrecoverable errors (`panic!`) from recoverable ones (`Result<T, E>`) and choose between them"
  - "Handle a `Result` with `match`, `if let` and combinators such as `map_err`, `ok_or`, `and_then` and `unwrap_or_else`"
  - "Propagate errors with the `?` operator and explain what it expands to, including the `From` conversion"
  - "Define an error enum with `Display`, `std::error::Error` and `From` implementations, and know when `Box<dyn Error>` is enough"
  - "Collect an iterator of `Result`s, and decide where `unwrap` and `expect` are acceptable"
---

In C, `fopen` returns `NULL` on failure and leaves the reason in the global `errno`; `atoi`
returns 0 both for `"0"` and for `"banana"`; `read` returns -1. Nothing forces the caller to
look, and prog-211 was full of programs that crashed three functions later because nobody
checked. Python and Java use **exceptions**: failures jump up the call stack until someone
catches them, which is convenient but invisible: from a function's signature you cannot tell
what it might throw, and a forgotten `except` kills the program. Rust takes a third path.
Failures that callers should handle are ordinary **return values** of type `Result<T, E>`,
visible in every signature and impossible to ignore by accident, and a one-character
operator, `?`, makes passing them upwards as short as an exception. Bugs, the failures
nobody should handle, get a separate mechanism: the **panic**. This lesson teaches both and,
more importantly, when to use which.

## Two kinds of failure

| | Recoverable error | Unrecoverable error (bug) |
|---|---|---|
| Examples | file not found, bad user input, network timeout | index out of bounds, broken invariant, "impossible" state |
| Who should handle it | the caller, who knows the context | nobody: the program is wrong |
| Rust mechanism | return `Result<T, E>` | `panic!` |
| C equivalent | return code, `errno` | `assert`, or undefined behaviour |
| Python equivalent | exception you catch | exception you don't |

A **panic** stops the current thread. By default it **unwinds**: it walks back up the stack,
dropping every live value (so files are closed and memory freed), prints a message and, if
it was the main thread, exits with code 101. You trigger one with `panic!("message")`, and the
standard library panics on bugs such as an out-of-range index or `unwrap` on an error:

```rust
fn main() {
    let n: i32 = "4x2".parse().unwrap();
    println!("{n}");
}
```

```text
thread 'main' (17575) panicked at o2.rs:2:32:
called `Result::unwrap()` on an `Err` value: ParseIntError { kind: InvalidDigit }
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace
```

Setting `RUST_BACKTRACE=1` prints the chain of function calls that led to the panic. A
program can also be built with `panic = "abort"` in its Cargo profile, which skips the
unwinding and stops immediately: smaller binaries, used in embedded systems. Either way a
panic is a controlled, defined stop, never undefined behaviour.

## `Result<T, E>`

`Result` is an ordinary enum, like `Option` in lesson 4:

```rust
enum Result<T, E> {
    Ok(T),    // success, carrying the value
    Err(E),   // failure, carrying an error describing what went wrong
}
```

Functions that can fail return it. Parsing a string is the classic example:

```rust
fn main() {
    for s in ["42", "-17", "", "4x2", "99999999999", "-99999999999", "+5", "-", " 7"] {
        match s.parse::<i32>() {
            Ok(n) => println!("{s:?} -> Ok({n})"),
            Err(e) => println!("{s:?} -> Err: {e}"),
        }
    }
}
```

```text
"42" -> Ok(42)
"-17" -> Ok(-17)
"" -> Err: cannot parse integer from empty string
"4x2" -> Err: invalid digit found in string
"99999999999" -> Err: number too large to fit in target type
"-99999999999" -> Err: number too small to fit in target type
"+5" -> Ok(5)
"-" -> Err: invalid digit found in string
" 7" -> Err: invalid digit found in string
```

`parse::<i32>()` returns `Result<i32, ParseIntError>`. Compare `atoi`: here the failure
cases are distinguished, carry a message, and the success value cannot be reached without
going through the `Ok` arm. Note `" 7"`: Rust's parser does not skip whitespace, so real
code usually calls `.trim()` first.

Because `Result` is just an enum, everything from lesson 4 works on it: `match`, `if let
Ok(n) = ...`, `let Ok(n) = ... else { ... }`. And the compiler warns if you ignore one:
calling a function that returns a `Result` and dropping the value produces
"unused `Result` that must be used", because `Result` is marked `#[must_use]`.

Here is the same idea in Python, with tiny `Ok` and `Err` classes:

```python run
class Ok:
    def __init__(self, value): self.value = value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __repr__(self): return f"Err({self.error!r})"

def safe_div(a, b):
    return Err("division by zero") if b == 0 else Ok(a / b)

for a, b in [(1, 4), (3, 0)]:
    match safe_div(a, b):
        case Ok(value=v):
            print(f"{a}/{b} = {v}")
        case Err(error=e):
            print(f"{a}/{b} failed: {e}")
```

## The `?` operator

Most code that meets an error cannot fix it and should pass it to its caller. With `match`
that is verbose:

```rust
use std::fs;

fn read_number(path: &str) -> Result<i64, String> {
    let text = match fs::read_to_string(path) {
        Ok(t) => t,
        Err(e) => return Err(format!("cannot read {path}: {e}")),
    };
    match text.trim().parse::<i64>() {
        Ok(n) => Ok(n),
        Err(e) => Err(format!("{path} does not hold a number: {e}")),
    }
}

fn main() {
    match read_number("missing.txt") {
        Ok(n) => println!("got {n}"),
        Err(msg) => println!("error: {msg}"),
    }
}
```

```text
error: cannot read missing.txt: No such file or directory (os error 2)
```

The **`?` operator**, placed after an expression of type `Result`, means: *if this is `Ok(v)`,
the expression's value is `v`; if it is `Err(e)`, return `Err(e)` from the enclosing function
right now.* The same function becomes:

```rust
use std::fs;

fn read_number(path: &str) -> Result<i64, Box<dyn std::error::Error>> {
    let text = fs::read_to_string(path)?;
    let n = text.trim().parse::<i64>()?;
    Ok(n)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    fs::write("answer.txt", "42\n")?;
    println!("answer = {}", read_number("answer.txt")?);
    fs::write("bad.txt", "forty-two\n")?;
    println!("bad = {}", read_number("bad.txt")?);
    println!("not reached");
    Ok(())
}
```

```text
answer = 42
Error: ParseIntError { kind: InvalidDigit }
```

The program exits with code 1. When `main` returns `Err`, Rust prints `Error: ` followed by
the error's `Debug` form and exits with a failure code, so even `main` can use `?`.

Precisely, `expr?` expands to roughly this:

```rust
match expr {
    Ok(v) => v,
    Err(e) => return Err(From::from(e)),
}
```

The `From::from(e)` call is the clever part: it **converts** the error into the function's
declared error type. `read_to_string` fails with `std::io::Error` and `parse` with
`ParseIntError`, two different types, but both convert into `Box<dyn std::error::Error>`, a
boxed trait object that can hold any error (lesson 5). So one function can use `?` on many
error types, as long as each converts into its return type.

`?` works on `Option` too, in a function returning `Option`: `None` returns `None` early. You
saw that in lesson 5's Fibonacci iterator. It cannot be used in a function returning
anything else:

```rust
fn main() {
    let n: i32 = "12".parse()?;
    println!("{n}");
}
```

```text
error[E0277]: the `?` operator can only be used in a function that returns `Result` or `Option` (or another type that implements `FromResidual`)
 --> o5.rs:2:30
  |
1 | fn main() {
  | --------- this function should return `Result` or `Option` to accept `?`
2 |     let n: i32 = "12".parse()?;
  |                              ^ cannot use the `?` operator in a function that returns `()`
```

:::note `?` versus exceptions
`?` gives you most of the convenience of exceptions: one character per call that may fail,
with the happy path reading straight down the page. But unlike an exception, every
propagation point is **marked** in the source (you can see the `?`), every function's
failure type is in its **signature**, and the error travels as an ordinary return value, so
there is no hidden control flow and no run-time cost beyond a branch. A function without
`Result` in its signature cannot fail in a recoverable way: the type system tells you so.
:::

## Your own error types

`Box<dyn Error>` is perfect for applications and quick tools: any error converts into it, and
`main` can report it. A **library**, though, should let callers react to *specific*
failures, for instance to treat "file not found" differently from "corrupt file". That needs
an error type the caller can `match` on: an enum.

A good error type implements three traits:

* **`Display`**, for the human-readable message;
* **`std::error::Error`**, the standard error trait (its methods have defaults, so an empty
  `impl` is enough), which lets it go into `Box<dyn Error>` and be chained;
* **`From<OtherError>`** for each lower-level error it wraps, so `?` converts automatically.

```rust
use std::fmt;
use std::io;

#[derive(Debug)]
enum AppError {
    Io(io::Error),
    Parse(std::num::ParseIntError),
}

impl fmt::Display for AppError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            AppError::Io(e) => write!(f, "I/O error: {e}"),
            AppError::Parse(e) => write!(f, "parse error: {e}"),
        }
    }
}

impl std::error::Error for AppError {}

impl From<io::Error> for AppError {
    fn from(e: io::Error) -> Self { AppError::Io(e) }
}

impl From<std::num::ParseIntError> for AppError {
    fn from(e: std::num::ParseIntError) -> Self { AppError::Parse(e) }
}

fn read_number(path: &str) -> Result<i64, AppError> {
    let text = std::fs::read_to_string(path)?;     // io::Error -> AppError::Io
    Ok(text.trim().parse::<i64>()?)                // ParseIntError -> AppError::Parse
}

fn main() {
    std::fs::write("n.txt", "x1").unwrap();
    for path in ["missing.txt", "n.txt"] {
        match read_number(path) {
            Ok(n) => println!("{path}: {n}"),
            Err(AppError::Io(e)) if e.kind() == io::ErrorKind::NotFound => {
                println!("{path}: not found, using 0")
            }
            Err(e) => println!("{path}: {e}"),
        }
    }
}
```

```text
missing.txt: not found, using 0
n.txt: parse error: invalid digit found in string
```

The caller matched on one specific failure, a missing file, and recovered from it, while
reporting everything else. That is impossible with a plain `String` error, and clumsy with
`Box<dyn Error>` (which needs a run-time downcast).

Writing these impls by hand is repetitive, so most projects use two popular crates, named
here so you can look them up: **thiserror** generates `Display`, `Error` and `From` from
attributes on a library's error enum, and **anyhow** provides a convenient
`anyhow::Error` (like `Box<dyn Error>` with extras) and a `.context("...")` method that adds
a human explanation at each level, for applications. A common rule of thumb: thiserror in
libraries, anyhow in applications.

:::example A config parser with precise errors
**Problem.** Parse a config text of `key = value` lines into a struct with `threads: u32`
and `port: u16`. Blank lines and `#` comments are ignored, as are unknown keys. Report the
**line number** of a malformed line or a bad number, and name a missing required key.

**Plan.** An error enum with one variant per failure, carrying the details. Use `ok_or` to
turn an `Option` into a `Result`, `map_err` to wrap a low-level error with the line number,
and `?` everywhere.

**Solution.**

```rust
use std::fmt;
use std::num::ParseIntError;

#[derive(Debug)]
enum ConfigError {
    MissingEquals { line: usize },
    BadNumber { line: usize, source: ParseIntError },
    MissingKey(&'static str),
}

impl fmt::Display for ConfigError {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        match self {
            ConfigError::MissingEquals { line } => write!(f, "line {line}: expected key = value"),
            ConfigError::BadNumber { line, source } => write!(f, "line {line}: bad number ({source})"),
            ConfigError::MissingKey(k) => write!(f, "missing required key `{k}`"),
        }
    }
}

impl std::error::Error for ConfigError {}

#[derive(Debug)]
struct Config { threads: u32, port: u16 }

fn parse_config(text: &str) -> Result<Config, ConfigError> {
    let mut threads = None;
    let mut port = None;
    for (i, raw) in text.lines().enumerate() {
        let line = i + 1;
        let raw = raw.trim();
        if raw.is_empty() || raw.starts_with('#') {
            continue;
        }
        let (key, value) = raw.split_once('=').ok_or(ConfigError::MissingEquals { line })?;
        let value = value.trim();
        match key.trim() {
            "threads" => threads = Some(value.parse().map_err(|e| ConfigError::BadNumber { line, source: e })?),
            "port" => port = Some(value.parse().map_err(|e| ConfigError::BadNumber { line, source: e })?),
            _ => {}                                   // ignore unknown keys
        }
    }
    Ok(Config {
        threads: threads.ok_or(ConfigError::MissingKey("threads"))?,
        port: port.ok_or(ConfigError::MissingKey("port"))?,
    })
}

fn main() {
    let inputs = [
        "threads = 8\nport = 8080",
        "# comment\nthreads = 8\nport = 80800",
        "threads 8\nport = 1",
        "port = 22",
    ];
    for text in inputs {
        match parse_config(text) {
            Ok(cfg) => println!("ok: {cfg:?}"),
            Err(e) => println!("error: {e}"),
        }
    }
}
```

```text
ok: Config { threads: 8, port: 8080 }
error: line 3: bad number (number too large to fit in target type)
error: line 1: expected key = value
error: missing required key `threads`
```

1. `split_once('=')` returns `Option<(&str, &str)>`; `.ok_or(err)` turns `None` into
   `Err(err)` so `?` can propagate it.
2. `value.parse()` infers its target type from where the result goes (`threads` is
   `Option<u32>` because of the struct field), so port numbers are checked against the `u16`
   range: 80800 is too large.
3. `.map_err(|e| ...)` replaces the bare `ParseIntError` with a `BadNumber` that also records
   the line, keeping the original as `source`.

**Check.** Each of the four inputs produced the right message, and a caller could `match` on
`ConfigError::MissingKey` to supply a default instead.
:::

## Combinators and collecting results

Like `Option`, `Result` has methods for the common shapes of error handling:

| Method | Does |
|---|---|
| `r.map(f)` | applies `f` to an `Ok` value, leaves `Err` alone |
| `r.map_err(f)` | applies `f` to an `Err`, e.g. to add context or change the type |
| `r.and_then(f)` | chains another fallible step `f: T -> Result<U, E>` |
| `r.unwrap_or(d)`, `r.unwrap_or_else(f)` | the value, or a default |
| `r.ok()` | `Result<T, E>` to `Option<T>`, discarding the error |
| `opt.ok_or(e)`, `opt.ok_or_else(f)` | `Option<T>` to `Result<T, E>` |
| `r.is_ok()`, `r.is_err()` | tests |
| `r.expect("why it can't fail")` | the value, or panic with your message |

An iterator of `Result`s can be **collected into a `Result` of a collection**: you get
`Ok(vec)` if every item was `Ok`, or the **first** `Err`, and collection stops there. If you
would rather skip the bad items, `filter_map` with `.ok()` does that:

```rust
fn main() {
    let good: Result<Vec<i32>, _> = ["1", "2", "3"].iter().map(|s| s.parse::<i32>()).collect();
    let bad: Result<Vec<i32>, _> = ["1", "x", "3"].iter().map(|s| s.parse::<i32>()).collect();
    println!("{good:?}");
    println!("{bad:?}");
    let total: i32 = ["1", "x", "3"].iter().filter_map(|s| s.parse::<i32>().ok()).sum();
    println!("sum of the valid ones: {total}");
    let port = std::env::var("APP_PORT").ok().and_then(|s| s.parse::<u16>().ok()).unwrap_or(8080);
    println!("port {port}");
}
```

```text
Ok([1, 2, 3])
Err(ParseIntError { kind: InvalidDigit })
sum of the valid ones: 4
port 8080
```

The last line is a typical chain: read an environment variable (a `Result`), convert to
`Option`, try to parse it, and fall back to a default if anything along the way failed.

## When to panic

Use `Result` when failure is a normal possibility the caller could handle: I/O, parsing,
network, anything involving input from outside the program. Use a panic when continuing
would be wrong because the program itself is broken:

* **A broken invariant.** A function documented as "never called with an empty list" that
  receives one; a state machine in a state that should be impossible. `unreachable!()` and
  `assert!(cond, "msg")` say this explicitly.
* **`unwrap` and `expect` where you can prove success.** `"127.0.0.1".parse::<IpAddr>()` on a
  literal cannot fail; `.expect("hard-coded address is valid")` documents why. If the proof is
  only "probably", return a `Result` instead.
* **Tests, examples and prototypes**, where a crash with a message is exactly what you want.

Do not use panics for control flow. `std::panic::catch_unwind` exists for special cases
(stopping a panic at a C boundary, lesson 8, or in a thread pool), not as a `try/except`.

:::example Choosing between Result and panic
**Problem.** For each function, choose a return type: `T`, `Option<T>`, `Result<T, E>`, or `T`
with a panic on misuse. (a) `fn average(xs: &[f64]) -> ?` (b) `fn load_image(path: &Path) -> ?`
(c) `fn get_pixel(img: &Image, x: usize, y: usize) -> ?` called with coordinates from a loop
over the image's own size. (d) `fn find_user(id: u64) -> ?` in a database layer.

**Plan.** For each, ask: is failure a normal outcome the caller can act on, and does the
caller need to know *why* it failed?

**Solution.**

1. **(a) `Option<f64>`.** The average of an empty slice does not exist; that is a normal,
   reasonable input with exactly one way to fail, so `None` says everything. (Returning
   `NaN` would hide it.)
2. **(b) `Result<Image, ImageError>`.** Loading touches the outside world and can fail in
   several ways (missing file, permission denied, corrupt data, unsupported format), and the
   caller may handle each differently.
3. **(c) Panic on out-of-range** (via indexing), returning the pixel directly. The
   coordinates come from the image's own dimensions, so an out-of-range value is a bug in the
   caller. Many APIs also offer a non-panicking twin, as `Vec` offers `get` beside `[]`.
4. **(d) `Result<Option<User>, DbError>`.** Two different things can happen: the query fails
   (connection lost: an error), or it succeeds and finds nobody (a normal `None`).
   Flattening both into one `Option` or one error would lose that distinction.

**Check.** The types now document the behaviour: a reader of the signature knows what can
go wrong without reading the body. That is the payoff of errors as values.
:::

:::warning Common mistakes with errors
1. **`unwrap()` on anything from outside the program.** User input, files and the network
   *will* fail eventually; an `unwrap` there turns a recoverable error into a crash.
2. **Using `?` in a function that returns `()`.** Change the return type to a `Result` (for
   `main`, `Result<(), Box<dyn std::error::Error>>`) or handle the error with `match`.
3. **Losing the original error.** `map_err(|_| MyError::Bad)` throws away the cause. Keep it
   as a `source` field so the message chain survives.
4. **`String` as the error type in a library.** Callers cannot match on a string. Use an
   enum; save strings and `Box<dyn Error>` for applications.
5. **Ignoring a `Result`.** `file.write_all(data);` without `?` compiles with a warning and
   silently loses write errors. Read warnings about unused `Result`s.
6. **Panicking on bad input in a library.** Your caller cannot recover from a panic
   (reasonably); a library should return `Result` for anything its caller might pass
   wrongly, and panic only on its own bugs.
7. **Forgetting to `trim()` before `parse()`.** Lines read from files and stdin end with
   `\n`, and `"42\n".parse::<i32>()` is an error.
:::

:::quiz Quick check
- q: "What does `let n = s.parse::<i32>()?;` do when `s` is `\"abc\"`, inside a function returning `Result<i32, Box<dyn Error>>`?"
  options: ["Panics", "Sets `n` to 0", "Returns `Err(...)` from the function, converting the `ParseIntError` with `From`", "Fails to compile"]
  answer: C
  solution: |
    1. `parse` returns `Err(ParseIntError)` for `\"abc\"`.
    2. `?` on an `Err` returns early from the enclosing function with `Err(From::from(e))`.
    3. `Box<dyn Error>` implements `From` for every error type, so the conversion works. It never panics (A) or invents a value (B), and it compiles because the function returns a `Result` (D).
- q: "Which of these convert between `Option` and `Result`? Select all that apply."
  type: multi
  options: ["`opt.ok_or(err)`", "`res.ok()`", "`res.map_err(f)`", "`opt.ok_or_else(|| make_err())`", "`res.unwrap_or(0)`"]
  answer: [A, B, D]
  solution: |
    1. `ok_or` (A) and `ok_or_else` (D) turn `Option<T>` into `Result<T, E>`: `None` becomes `Err`.
    2. `.ok()` (B) turns `Result<T, E>` into `Option<T>`, discarding the error.
    3. `map_err` (C) changes the error inside a `Result`, still a `Result`.
    4. `unwrap_or` (E) extracts a plain value, not an `Option` or `Result`.
- q: "`[\"1\", \"x\", \"3\", \"y\"].iter().map(|s| s.parse::<i32>()).collect::<Result<Vec<_>, _>>()` gives what?"
  options: ["`Ok([1, 3])`", "`Err` for `\"x\"` only (the first failure)", "`Err` listing both `\"x\"` and `\"y\"`", "A panic"]
  answer: B
  solution: |
    1. Collecting into `Result<Vec<_>, _>` succeeds only if every item is `Ok`.
    2. It stops at the first `Err`, the failure for `\"x\"`, and returns it; `\"3\"` and `\"y\"` are never parsed.
    3. A describes `filter_map(... .ok())`; C would need a custom collector; no panic occurs (D).
- q: "Which situation calls for a panic rather than a `Result`?"
  options: ["The configuration file is missing", "A user typed letters into a number field", "An internal function finds that a sorted vector it built is not sorted", "A network request timed out"]
  answer: C
  solution: |
    1. A, B and D are failures of the outside world that the program should expect and handle: `Result`.
    2. C means the program's own logic is wrong: an invariant it established has been broken, and continuing could produce wrong answers.
    3. That is a bug, and a panic (for example via `assert!` or `debug_assert!`) is the right response.
:::

## Exercises

These exercises use `Ok` and `Err` classes like the ones in the lesson; each exercise
defines them in its starter so it runs on its own.

:::exercise [easy] Parsing like Rust
Write `parse_i32(s)` returning `Ok(n)` or `Err(message)` exactly as Rust's
`s.parse::<i32>()` does. An optional single `+` or `-` may come first; the rest must be one
or more ASCII digits (no spaces). The messages are those in the lesson: empty string,
invalid digit, too large, too small. The `i32` range is $-2^{31}$ to $2^{31}-1$.

```python starter
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def parse_i32(s):
    pass
```

```python tests
assert parse_i32("42") == Ok(42) and parse_i32("-17") == Ok(-17) and parse_i32("+5") == Ok(5)
assert parse_i32("") == Err("cannot parse integer from empty string")
assert parse_i32("4x2") == Err("invalid digit found in string")
assert parse_i32("-") == Err("invalid digit found in string")
assert parse_i32(" 7") == Err("invalid digit found in string"), "no whitespace allowed"
assert parse_i32("99999999999") == Err("number too large to fit in target type")
assert parse_i32("-99999999999") == Err("number too small to fit in target type")
assert parse_i32("2147483647") == Ok(2147483647) and parse_i32("-2147483648") == Ok(-2147483648)
assert parse_i32("2147483648") == Err("number too large to fit in target type")
assert parse_i32("٣") == Err("invalid digit found in string"), "only ASCII digits count"
```

:::solution
```python
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def parse_i32(s):
    if s == "":
        return Err("cannot parse integer from empty string")
    sign, digits = 1, s
    if s[0] in "+-":
        sign, digits = (-1 if s[0] == "-" else 1), s[1:]
    if digits == "" or any(c not in "0123456789" for c in digits):
        return Err("invalid digit found in string")
    n = sign * int(digits)
    if n > 2**31 - 1:
        return Err("number too large to fit in target type")
    if n < -2**31:
        return Err("number too small to fit in target type")
    return Ok(n)
```
The checks run in the order the cases are distinguishable: empty first (a separate error
kind), then the characters, then the range. Testing `c not in "0123456789"` rather than
`c.isdigit()` matters: Python's `isdigit` accepts digits from other scripts, such as the
Arabic-Indic `٣`, and Rust's integer parser accepts only ASCII. The asymmetric range is why
`"-2147483648"` parses but `"2147483648"` does not. The real implementation never builds a
big integer; it multiplies and adds digit by digit with `checked_mul` and `checked_add`, and
reports overflow the moment one of them returns `None`.
:::
:::

:::exercise [easy] Collecting results
Write `collect_results(results)`, the model of `.collect::<Result<Vec<_>, _>>()`: given an
iterable of `Ok`/`Err` values, return `Ok(list_of_values)` if all are `Ok`, otherwise the
first `Err`, without looking at any item after it.

```python starter
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def collect_results(results):
    pass
```

```python tests
assert collect_results([Ok(1), Ok(2)]) == Ok([1, 2])
assert collect_results([]) == Ok([])
assert collect_results([Ok(1), Err("x"), Err("y")]) == Err("x"), "the first error wins"
calls = []
def gen():
    for r in [Ok(1), Err("stop"), Ok(3)]:
        calls.append(r)
        yield r
assert collect_results(gen()) == Err("stop") and len(calls) == 2, "stop at the first error"
```

:::solution
```python
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def collect_results(results):
    values = []
    for r in results:
        if isinstance(r, Err):
            return r              # short-circuit: later items are never pulled
        values.append(r.value)
    return Ok(values)
```
Stopping at the first error is not just an optimisation. With a lazy iterator (lesson 5),
the items after the failure are never computed, so side effects in them (reading more of a
file, sending more requests) never happen. The generator test checks exactly that: only two
items were produced. The empty case returns `Ok([])`, since "all items succeeded" is
vacuously true.
:::
:::

:::exercise [medium] A model of the ? operator
Python has no `?`, but you can model it with an exception that never escapes. Write `q(result)`,
which returns the value of an `Ok` and, for an `Err`, raises a private exception carrying it;
and a decorator `returns_result` that catches that exception and returns the carried `Err`
from the decorated function. Then use them to write `sum_lines(text)`, which parses every
non-blank line (after stripping spaces) with `parse_i32` and returns `Ok(total)` or the first
parsing error. A `parse_i32` is provided.

```python starter
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def parse_i32(s):
    t = s[1:] if s[:1] in ("+", "-") else s
    if t.isdigit() and t.isascii():
        return Ok(int(s))
    return Err("invalid digit found in string")

def q(result):
    pass

def returns_result(func):
    pass

@returns_result
def sum_lines(text):
    pass
```

```python tests
assert sum_lines("1\n2\n3\n") == Ok(6)
assert sum_lines("") == Ok(0)
assert sum_lines("1\nx\n3") == Err("invalid digit found in string")
assert sum_lines("5\n\n  7 \n") == Ok(12)
@returns_result
def double_first(text):
    return Ok(2 * q(parse_i32(text.split(",")[0])))
assert double_first("21,x") == Ok(42) and double_first("x,21") == Err("invalid digit found in string")
@returns_result
def nested():
    @returns_result
    def inner():
        q(Err("inner failed"))
        return Ok("unreachable")
    r = inner()
    return Ok(("inner returned", r))
assert nested() == Ok(("inner returned", Err("inner failed"))), "? only leaves the innermost function"
```

:::hint
Define `class _Propagate(Exception)` holding the `Err`. The decorator's wrapper calls the
function inside `try:` and returns `p.err` in `except _Propagate as p:`. Because each
decorated function has its own `try`, an error propagates out of exactly one function, like
Rust's `?`.
:::

:::solution
```python
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def parse_i32(s):
    t = s[1:] if s[:1] in ("+", "-") else s
    if t.isdigit() and t.isascii():
        return Ok(int(s))
    return Err("invalid digit found in string")

class _Propagate(Exception):
    def __init__(self, err):
        self.err = err

def q(result):
    if isinstance(result, Err):
        raise _Propagate(result)
    return result.value

def returns_result(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except _Propagate as p:
            return p.err
    return wrapper

@returns_result
def sum_lines(text):
    total = 0
    for line in text.splitlines():
        if line.strip():
            total += q(parse_i32(line.strip()))
    return Ok(total)
```
The model shows what `?` is and what it is not. It *is* an early return: `q` leaves
`sum_lines` at the first bad line, and its caller receives an ordinary `Err` value. It is
*not* an exception that flies through many frames: the `nested` test shows that the error
stops at the boundary of the function that used `q`, and the outer function gets a value it
can inspect. In Rust that boundary is enforced by the type system, since every function that
uses `?` must itself return a `Result` (or `Option`), which is the "decorator" made
compulsory.
:::
:::

:::exercise [medium] Errors with line numbers
Write `parse_config(text)`, the Python model of the lesson's Rust config parser, returning
`Ok({"threads": t, "port": p})` or `Err(message)`. Use the same rules and messages as the
lesson's example, plus one new rule: a key appearing twice is
`` line N: duplicate key `KEY` ``. `threads` must fit in 32 unsigned bits and `port` in 16,
using the provided `parse_uint`, whose error messages go inside `bad number (...)`.
Split each line at the **first** `=`.

```python starter
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def parse_uint(s, bits):
    if s == "":
        return Err("cannot parse integer from empty string")
    digits = s[1:] if s[0] == "+" else s
    if digits == "" or any(c not in "0123456789" for c in digits):
        return Err("invalid digit found in string")
    n = int(digits)
    if n >= 2**bits:
        return Err("number too large to fit in target type")
    return Ok(n)

def parse_config(text):
    pass
```

```python tests
assert parse_config("threads = 8\nport = 8080") == Ok({"threads": 8, "port": 8080})
assert parse_config("# comment\nthreads = 8\nport = 80800") == Err("line 3: bad number (number too large to fit in target type)")
assert parse_config("threads 8\nport = 1") == Err("line 1: expected key = value")
assert parse_config("port = 22") == Err("missing required key `threads`")
assert parse_config("threads=4\n\n   \nport=1\ncolour = blue") == Ok({"threads": 4, "port": 1}), "unknown keys and blank lines are ignored"
assert parse_config("threads = 2\nthreads = 3\nport = 1") == Err("line 2: duplicate key `threads`")
assert parse_config("threads = -1\nport = 1") == Err("line 1: bad number (invalid digit found in string)")
assert parse_config("port = 1\nthreads = ") == Err("line 2: bad number (cannot parse integer from empty string)")
assert parse_config("a = b = c\nthreads=1\nport=2") == Ok({"threads": 1, "port": 2}), "split at the first ="
```

:::hint
Loop with `enumerate(text.splitlines(), 1)`. Check, in order: blank or comment (skip), no `=`
(error), duplicate key (error), then parse the known keys. Remember the duplicate check needs
the set of keys seen so far, including unknown ones.
:::

:::solution
```python
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value
    def __repr__(self): return f"Ok({self.value!r})"

class Err:
    def __init__(self, error): self.error = error
    def __eq__(self, o): return isinstance(o, Err) and o.error == self.error
    def __repr__(self): return f"Err({self.error!r})"

def parse_uint(s, bits):
    if s == "":
        return Err("cannot parse integer from empty string")
    digits = s[1:] if s[0] == "+" else s
    if digits == "" or any(c not in "0123456789" for c in digits):
        return Err("invalid digit found in string")
    n = int(digits)
    if n >= 2**bits:
        return Err("number too large to fit in target type")
    return Ok(n)

def parse_config(text):
    found = {}
    seen = set()
    for line, raw in enumerate(text.splitlines(), 1):
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        if "=" not in raw:
            return Err(f"line {line}: expected key = value")
        key, value = (part.strip() for part in raw.split("=", 1))
        if key in seen:
            return Err(f"line {line}: duplicate key `{key}`")
        seen.add(key)
        if key in ("threads", "port"):
            r = parse_uint(value, 32 if key == "threads" else 16)
            if isinstance(r, Err):                   # map_err: add the line number
                return Err(f"line {line}: bad number ({r.error})")
            found[key] = r.value
    for key in ("threads", "port"):                  # ok_or: absence becomes an error
        if key not in found:
            return Err(f"missing required key `{key}`")
    return Ok(found)
```
Each `return Err(...)` corresponds to a `?` in the Rust version, and the wrapping of the
low-level message with a line number is `map_err`. The low-level parser knows *what* went
wrong ("invalid digit") but not *where*; the config parser knows where but delegates the
what. Combining both in one message, while keeping the original as the `source`, is the
essence of good error reporting. Note that `"-1"` is rejected as an invalid digit, matching
Rust, whose unsigned parsers do not accept a minus sign at all.
:::
:::

:::exercise [hard] Error chains with context
Applications report errors as a chain from the general to the specific, in the style of the
anyhow crate. Write a class `Error(msg, cause=None)`; `context(result, msg)`, which leaves an
`Ok` unchanged and wraps an `Err`'s error in a new `Error(msg, cause)` (turning a plain
string error into an `Error` first); `chain(err)`, the list of messages from outermost to
root; `root_cause(err)`; and `report(err)` producing exactly:

```text
Error: failed to load settings.conf

Caused by:
    0: line 3: bad thread count
    1: invalid digit found in string
```

with no "Caused by" section when there is no cause.

```python starter
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value

class Err:
    def __init__(self, error): self.error = error

def parse_i32(s):
    t = s[1:] if s[:1] in ("+", "-") else s
    return Ok(int(s)) if t.isdigit() and t.isascii() else Err("invalid digit found in string")

class Error:
    def __init__(self, msg, cause=None):
        pass

def context(result, msg):
    pass

def chain(err):
    pass

def root_cause(err):
    pass

def report(err):
    pass
```

```python tests
r = context(parse_i32("8x"), "line 3: bad thread count")
r = context(r, "failed to load settings.conf")
assert isinstance(r, Err)
assert chain(r.error) == ["failed to load settings.conf", "line 3: bad thread count", "invalid digit found in string"]
assert root_cause(r.error) == "invalid digit found in string"
assert report(r.error) == ("Error: failed to load settings.conf\n\nCaused by:\n"
                           "    0: line 3: bad thread count\n    1: invalid digit found in string")
assert context(Ok(5), "never used") == Ok(5), "context leaves Ok untouched"
assert report(Error("disk full")) == "Error: disk full"
single = context(Err("timeout"), "fetching index")
assert report(single.error) == "Error: fetching index\n\nCaused by:\n    0: timeout"
```

:::hint
`chain` follows `.cause` links until `None`, collecting `.msg`. `report` takes the first
message for the headline and numbers the rest from 0.
:::

:::solution
```python
class Ok:
    def __init__(self, value): self.value = value
    def __eq__(self, o): return isinstance(o, Ok) and o.value == self.value

class Err:
    def __init__(self, error): self.error = error

def parse_i32(s):
    t = s[1:] if s[:1] in ("+", "-") else s
    return Ok(int(s)) if t.isdigit() and t.isascii() else Err("invalid digit found in string")

class Error:
    def __init__(self, msg, cause=None):
        self.msg, self.cause = msg, cause

def context(result, msg):
    if isinstance(result, Err):
        e = result.error
        cause = e if isinstance(e, Error) else Error(str(e))
        return Err(Error(msg, cause))
    return result

def chain(err):
    out = []
    while err is not None:
        out.append(err.msg)
        err = err.cause
    return out

def root_cause(err):
    return chain(err)[-1]

def report(err):
    msgs = chain(err)
    text = f"Error: {msgs[0]}"
    if len(msgs) > 1:
        text += "\n\nCaused by:"
        for i, m in enumerate(msgs[1:]):
            text += f"\n    {i}: {m}"
    return text
```
The chain is a singly linked list of errors, which is exactly how Rust's
`std::error::Error::source()` method works: each error may return a reference to the error
that caused it, and a reporter walks the links. Each layer of the program adds the context
it knows (the file name at the top, the line number in the middle) without destroying the
precise low-level cause at the bottom. A user sees *what* failed first; a developer can read
down to *why*. In Rust with anyhow, the two `context` calls are written
`parse(...).context("line 3: bad thread count")?` at each level.
:::
:::

:::exercise [hard] Auditing unwraps
This function is part of a command-line tool. Identify each place that can panic, say
whether the panic is acceptable, and rewrite the function to return
`Result<Vec<(String, u32)>, Box<dyn std::error::Error>>`, keeping panics only where they
document a true invariant.

```rust
fn load_scores(path: &str) -> Vec<(String, u32)> {
    let text = std::fs::read_to_string(path).unwrap();
    let mut out = Vec::new();
    for line in text.lines() {
        let parts: Vec<&str> = line.split(',').collect();
        let name = parts[0].to_string();
        let score: u32 = parts[1].trim().parse().unwrap();
        out.push((name, score));
    }
    out.sort_by(|a, b| b.1.cmp(&a.1));
    let best = out.first().unwrap();
    println!("best: {}", best.0);
    out
}
```

:::solution
Panic sites:

1. `read_to_string(...).unwrap()`: the file may be missing or unreadable. **Not acceptable**:
   that is outside input. Use `?`.
2. `parts[1]`: a line without a comma (including a blank last line) has only one part, so
   indexing panics. **Not acceptable**: malformed input. (`parts[0]` is always safe, because
   `split` always yields at least one piece.)
3. `.parse().unwrap()`: a non-numeric score. **Not acceptable**. Use `?` with context.
4. `out.first().unwrap()`: an empty file gives an empty vector. **Not acceptable** as a panic;
   an empty file is a legitimate input, so handle the `None`.
5. The sort comparator cannot panic (`u32` has a total order), so nothing to do.

```rust
use std::error::Error;

fn load_scores(path: &str) -> Result<Vec<(String, u32)>, Box<dyn Error>> {
    let text = std::fs::read_to_string(path)
        .map_err(|e| format!("cannot read {path}: {e}"))?;
    let mut out = Vec::new();
    for (i, line) in text.lines().enumerate() {
        if line.trim().is_empty() {
            continue;
        }
        let (name, score) = line
            .split_once(',')
            .ok_or_else(|| format!("line {}: expected name,score", i + 1))?;
        let score: u32 = score
            .trim()
            .parse()
            .map_err(|e| format!("line {}: bad score: {e}", i + 1))?;
        out.push((name.trim().to_string(), score));
    }
    out.sort_by(|a, b| b.1.cmp(&a.1));
    match out.first() {
        Some(best) => println!("best: {}", best.0),
        None => println!("no scores in {path}"),
    }
    Ok(out)
}
```

`format!(...)` builds a `String`, and `?` converts it into `Box<dyn Error>` because the
standard library implements `From<String>` for it, so simple messages need no custom type.
Every remaining failure is now a value with a message that names the file and line. No panic
is left, because nothing here is an internal invariant: every failure comes from the input.
The general rule: in code that handles external data, each `unwrap` is a bug report waiting
to happen; reserve it for values you constructed yourself and can prove valid.
:::
:::

:::summary
- Recoverable errors are values of type `Result<T, E>` (`Ok` or `Err`), visible in signatures and marked `#[must_use]`; bugs cause a **panic**, which unwinds the stack, drops values and stops the thread.
- `expr?` returns early with `Err(From::from(e))` on failure, converting the error into the function's error type; it works on `Option` too, and only in functions returning `Result` or `Option` (E0277).
- `main` may return `Result<(), Box<dyn Error>>`; an `Err` prints `Error: ...` and exits with code 1.
- Libraries define error enums implementing `Display`, `std::error::Error` and `From` for wrapped errors, so callers can `match` on causes; applications can use `Box<dyn Error>` (the crates thiserror and anyhow automate both styles).
- Combinators (`map`, `map_err`, `and_then`, `ok_or`, `ok`, `unwrap_or_else`) reshape results; an iterator of `Result`s collects into `Result<Vec<T>, E>`, stopping at the first error.
- Keep the cause when adding context, so errors read as a chain from general to specific.
- Use `unwrap`/`expect` only where success is provable or in tests; panic on broken invariants, never on bad input.
:::
