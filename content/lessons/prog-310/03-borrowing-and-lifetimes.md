---
title: "Borrowing and lifetimes"
minutes: 85
objectives:
  - "Lend values with shared (`&T`) and mutable (`&mut T`) references, and state the borrowing rules"
  - "Explain non-lexical lifetimes: a borrow lasts until its last use, not to the end of its scope"
  - "Use string and array slices, and explain why `&str` is a 16-byte fat pointer"
  - "Read and fix E0499, E0502, E0506, E0597 and E0106"
  - "Write lifetime annotations such as `fn longest<'a>(x: &'a str, y: &'a str) -> &'a str`, and apply the elision rules"
---

At the end of the last lesson, to let a function measure a string without destroying it, we
had to pass the string in and hand it back out: `let (s, n) = length(s);`. Nobody writes
real code like that. In C you would pass a pointer, `size_t length(const char *s)`, and the
function would look at the string through it. But a C pointer carries no promise: the
function might keep it after the string is freed, or another pointer might change the
string while this one reads it. In prog-211 those were the bugs you hunted with Valgrind.
Rust's answer is the **reference**, a pointer that comes with compile-time guarantees, and
the rules that make those guarantees hold. This lesson covers the borrowing rules and the
**lifetimes** that let the compiler check them across function boundaries, which is the part
of Rust most learners find hardest, and most rewarding once it clicks.

## References: borrowing without owning

A **reference** is a pointer to a value owned by someone else. Creating one is called
**borrowing**. There are two kinds:

* `&x` creates a **shared reference** of type `&T`. Through it you may read `x` but not
  change it. Any number may exist at once.
* `&mut x` creates a **mutable reference** of type `&mut T`. Through it you may read and
  change `x`. While it exists, it is the **only** way to reach `x`.

```rust
fn calculate_length(s: &String) -> usize {
    s.len()
}

fn add_exclamation(s: &mut String) {
    s.push('!');
}

fn main() {
    let mut s = String::from("hello");
    let n = calculate_length(&s);     // lend s for reading
    add_exclamation(&mut s);          // lend s for writing
    println!("'{s}' was {n} bytes before the change");
}
```

```text
'hello!' was 5 bytes before the change
```

```text
   main's stack                      heap
  +------------------+             +---+---+---+---+---+
  | s: ptr ------------------------>| h | e | l | l | o |
  |    len 5, cap 5  |             +---+---+---+---+---+
  +------------------+
          ^
          |   calculate_length's stack
  +-------|----------+
  | s: &String ------+   (8 bytes: just the address of main's s)
  +------------------+
```

The reference is a plain address, 8 bytes on a 64-bit machine, exactly like a C pointer, and
following it costs the same. When `calculate_length` returns, its parameter goes away, but
because a reference does not own anything, nothing is dropped: `s` still owns its buffer.
Methods auto-borrow: `s.len()` really calls `String::len(&s)`, and `s.push('!')` calls
`String::push(&mut s, '!')`. The `.` operator also follows references automatically, so
you rarely write `*` to **dereference** (read through) a reference, except for simple values
like `*x + 1` where `x: &i32`.

## The borrowing rules

:::definition The borrowing rules
1. At any given time, a value may have **either** one mutable reference **or** any number of
   shared references, but not both.
2. References must always be **valid**: a reference may not outlive the value it points to.
3. While a value is borrowed, its owner may not move it, change it or drop it in ways that
   conflict with the borrow.
:::

Rule 1 is lesson 1's *aliasing XOR mutability*. Here it is broken three ways, each with its
own error code. Two mutable borrows at once:

```rust
fn main() {
    let mut s = String::from("hello");
    let r1 = &mut s;
    let r2 = &mut s;
    r1.push('!');
    r2.push('?');
    println!("{s}");
}
```

```text
error[E0499]: cannot borrow `s` as mutable more than once at a time
 --> g2.rs:4:14
  |
3 |     let r1 = &mut s;
  |              ------ first mutable borrow occurs here
4 |     let r2 = &mut s;
  |              ^^^^^^ second mutable borrow occurs here
5 |     r1.push('!');
  |     -- first borrow later used here
```

A shared borrow and a mutable one (`push` needs `&mut v`), the classic dangling pointer into
a vector that might reallocate:

```rust
fn main() {
    let mut v = vec![1, 2, 3];
    let first = &v[0];
    v.push(4);
    println!("{first}");
}
```

```text
error[E0502]: cannot borrow `v` as mutable because it is also borrowed as immutable
 --> g11.rs:4:5
  |
3 |     let first = &v[0];
  |                  - immutable borrow occurs here
4 |     v.push(4);
  |     ^^^^^^^^^ mutable borrow occurs here
5 |     println!("{first}");
  |                ----- immutable borrow later used here
```

And assigning to the owner while a borrow is live:

```rust
fn main() {
    let mut x = 10;
    let r = &x;
    x = 20;
    println!("{r}");
}
```

```text
error[E0506]: cannot assign to `x` because it is borrowed
 --> g12.rs:4:5
  |
3 |     let r = &x;
  |             -- `x` is borrowed here
4 |     x = 20;
  |     ^^^^^^ `x` is assigned to here but it was already borrowed
5 |     println!("{r}");
  |                - borrow later used here
```

Look at the last label in every one of these errors: *borrow later used here*. That is the
key to the next idea.

### Non-lexical lifetimes

How long does a borrow last? Not until the end of the reference variable's scope, but until
the **last use** of the reference. This rule, introduced in 2018 and called **non-lexical
lifetimes** (NLL), means this program compiles:

```rust
fn main() {
    let mut s = String::from("hello");
    let r1 = &s;
    let r2 = &s;
    println!("{r1} and {r2}");    // last use of r1 and r2
    let r3 = &mut s;              // fine: no shared borrow is live any more
    r3.push_str(", world");
    println!("{r3}");
}
```

```text
hello and hello
hello, world
```

`r1` and `r2` are still *in scope* when `r3` is created, but they are never used again, so
their borrows have ended. The compiler computes, for every reference, the set of program
points where it is **live** (might still be used later) and checks the rules only there.
Here is that computation as a Python model, for a toy language in which `let r = & x` and
`let m = &mut x` borrow, and `use r` or `write m` use a reference:

```python run
def liveness(program):
    """For each reference: (target, kind, line created, line of last use)."""
    refs = {}
    for n, line in enumerate(program.strip().splitlines(), 1):
        w = line.split()
        if w[0] == "let" and len(w) == 5 and w[3] in ("&", "&mut"):
            refs[w[1]] = [w[4], w[3], n, n]
        elif w[0] in ("use", "write") and w[1] in refs:
            refs[w[1]][3] = n                 # the borrow lasts until here
    return refs

def conflicts(program):
    refs = liveness(program)
    out = []
    for r, (t, k, c, u) in refs.items():
        for r2, (t2, k2, c2, u2) in refs.items():
            # r2 is created while r is live, on the same value, and one is &mut
            if t == t2 and c < c2 <= u and "&mut" in (k, k2):
                out.append(f"line {c2}: `{r2}` ({k2}) conflicts with live `{r}` ({k})")
    return out

program = """
let s = String
let r1 = & s
let r2 = & s
use r1
use r2
let r3 = &mut s
write r3
"""
for r, info in liveness(program).items():
    print(r, "borrows", info[0], f"as {info[1]:4}, live on lines {info[2]}..{info[3]}")
print("conflicts:", conflicts(program))
print("if r1 were used again at the end:",
      conflicts(program + "use r1\n"))
```

Adding one late `use r1` stretches `r1`'s live range across the creation of `r3`, and the
same program is rejected. The rule is the same as before; only the *length* of the borrow
changed.

## Slices: borrowing part of a collection

A **slice** is a reference to a contiguous run of elements inside a collection that someone
else owns. `&[T]` is a slice of an array or vector; `&str` is a slice of UTF-8 text. A slice
is a **fat pointer**: an address plus a length, 16 bytes, whereas a reference to a whole
`String` is a plain 8-byte address.

```text
  let s = String::from("hello world");   let w: &str = &s[0..5];

   s: ptr ----------> | h | e | l | l | o |   | w | o | r | l | d |
      len 11              ^
      cap 11              |
   w: ptr ----------------+
      len 5
```

Slicing uses ranges of **byte** positions: `&s[0..5]`, `&s[6..]`, `&s[..]`. String literals
such as `"hello"` are `&str` slices pointing into the program's read-only data. Because
`&String` converts automatically to `&str` (a **deref coercion**), a function that takes
`&str` accepts both, so idiomatic functions take `&str`, not `&String`, and `&[T]`, not
`&Vec<T>`.

Text in Rust is always valid UTF-8, where a character may take 1 to 4 bytes. Slicing in the
middle of a character would create invalid text, so it panics:

```rust
fn main() {
    let s = String::from("héllo");
    println!("{} bytes, {} chars", s.len(), s.chars().count());
    println!("{}", &s[0..3]);
    println!("{}", &s[0..2]);
}
```

```text
6 bytes, 5 chars
hé

thread 'main' (16426) panicked at h1.rs:5:22:
end byte index 2 is not a char boundary; it is inside 'é' (bytes 1..3 of string)
```

:::example The first-word bug
**Problem.** A function returns the first word of a text. The caller then clears the text
and prints the word. In C, the returned pointer would now point at a buffer whose contents
changed underneath it. What does Rust do?

```rust
fn first_word(s: &str) -> &str {
    for (i, b) in s.bytes().enumerate() {
        if b == b' ' {
            return &s[..i];
        }
    }
    s
}

fn main() {
    let mut text = String::from("hello world");
    let word = first_word(&text);
    text.clear();
    println!("first word: {word}");
}
```

**Plan.** Work out what `word` borrows from, how long that borrow is live, and whether
`text.clear()` falls inside it.

**Solution.**

1. `first_word` takes a `&str` and returns a `&str`. The returned slice points into the
   argument, so `word` borrows `text` (the next sections show how the compiler knows this
   from the signature alone).
2. `word` is used on the last line, so its shared borrow of `text` is live from line 12 to
   line 14.
3. `text.clear()` calls `String::clear(&mut text)`, a mutable borrow, on line 13, inside the
   shared borrow's live range. Rule 1 forbids it:

```text
error[E0502]: cannot borrow `text` as mutable because it is also borrowed as immutable
  --> g8.rs:13:5
   |
12 |     let word = first_word(&text);
   |                           ----- immutable borrow occurs here
13 |     text.clear();
   |     ^^^^^^^^^^^^ mutable borrow occurs here
14 |     println!("first word: {word}");
   |                            ---- immutable borrow later used here
```

**Check.** Move the `println!` above `text.clear()` and it compiles, because the borrow
then ends before the mutation. If you returned an index (`usize`) instead of a slice, the
program would compile and print garbage or panic: an index is not tied to the string, so the
compiler cannot help. Returning a borrow lets the type system keep the two in step.
:::

## Dangling references and lifetimes

Rule 2 says a reference may not outlive its value. The simplest violation is returning a
reference to a local variable, prog-211's "returning the address of a local" bug:

```rust
fn dangle() -> &String {
    let s = String::from("hello");
    &s
}
```

```text
error[E0106]: missing lifetime specifier
 --> g4.rs:1:16
  |
1 | fn dangle() -> &String {
  |                ^ expected named lifetime parameter
  |
  = help: this function's return type contains a borrowed value, but there is no value for it to be borrowed from
help: consider using the `'static` lifetime, but this is uncommon unless you're returning a borrowed value from a `const` or a `static`
  |
1 | fn dangle() -> &'static String {
  |                 +++++++
help: instead, you are more likely to want to return an owned value
  |
1 - fn dangle() -> &String {
1 + fn dangle() -> String {
  |
```

The compiler's reasoning: a returned reference must point at something that outlives the
call. The function has no reference parameters, so it can only point at a local, which dies
when the function returns. The second `help` is the right fix: return the `String` itself,
moving ownership out.

Inside one function the same rule appears as E0597:

```rust
fn main() {
    let r;
    {
        let x = 5;
        r = &x;
    }
    println!("r: {r}");
}
```

```text
error[E0597]: `x` does not live long enough
 --> g5.rs:5:13
  |
4 |         let x = 5;
  |             - binding `x` declared here
5 |         r = &x;
  |             ^^ borrowed value does not live long enough
6 |     }
  |     - `x` dropped here while still borrowed
7 |     println!("r: {r}");
  |                   - borrow later used here
```

To check this, the compiler gives every reference a **lifetime**: the region of the program
in which the reference must stay valid. It must fit inside the region where the referent is
alive. Here `x` is alive on lines 4 to 6, but `r`'s borrow must last until line 7. The
compiler infers lifetimes inside a function body by itself. It needs your help only at
**function boundaries**, because it checks each function separately, using only the
signatures of the functions it calls.

## Lifetime annotations

This function returns whichever of two strings is longer:

```rust
fn longest(x: &str, y: &str) -> &str {
    if x.len() >= y.len() { x } else { y }
}
```

```text
error[E0106]: missing lifetime specifier
 --> g10.rs:1:33
  |
1 | fn longest(x: &str, y: &str) -> &str {
  |               ----     ----     ^ expected named lifetime parameter
  |
  = help: this function's return type contains a borrowed value, but the signature does not say whether it is borrowed from `x` or `y`
help: consider introducing a named lifetime parameter
  |
1 | fn longest<'a>(x: &'a str, y: &'a str) -> &'a str {
  |           ++++     ++          ++          ++
```

A caller of `longest` has to know how long the result stays valid, and the answer depends on
which argument it came from, which depends on run-time lengths. So the signature must say.
A **lifetime parameter**, written with an apostrophe like `'a`, names a region:

```rust
fn longest<'a>(x: &'a str, y: &'a str) -> &'a str {
    if x.len() >= y.len() { x } else { y }
}
```

Read it as a contract: *"for some region `'a` in which both `x` and `y` are valid, the result
is valid for `'a` too."* At a call site the compiler picks `'a` as the overlap of the two
arguments' regions: in practice, the shorter one. Annotations **describe** relationships
between lifetimes; they never make anything live longer.

The body is checked against the contract too: if `longest` tried to return a reference to a
local `String`, the body would not satisfy "the result lives for `'a`", and it would not
compile.

:::example Reasoning at the call site
**Problem.** Does this compile? If not, why, and how would you fix it?

```rust
fn main() {
    let string1 = String::from("long string is long");
    let result;
    {
        let string2 = String::from("xyz");
        result = longest(string1.as_str(), string2.as_str());
    }
    println!("The longest string is {result}");
}
```

**Plan.** Find the region `'a` the compiler must choose, then check every use of `result`
against it.

**Solution.**

1. `string1` lives until the end of `main`; `string2` lives only until the inner `}`.
2. `'a` must be a region in which **both** arguments are valid, so it ends at the inner `}`.
3. `result` has type `&'a str`, so it may be used only within `'a`. It is used after the inner
   block, outside `'a`.
4. The compiler reports it as a problem with the shorter-lived argument:

```text
error[E0597]: `string2` does not live long enough
  --> g6.rs:10:44
   |
 9 |         let string2 = String::from("xyz");
   |             ------- binding `string2` declared here
10 |         result = longest(string1.as_str(), string2.as_str());
   |                                            ^^^^^^^ borrowed value does not live long enough
11 |     }
   |     - `string2` dropped here while still borrowed
12 |     println!("The longest string is {result}");
   |                                      ------ borrow later used here
```

5. You can see the result would be `string1` at run time, which is still alive, but the
   compiler does not run the program: it checks against the signature, which promises only
   `'a`. Two fixes: print inside the inner block, or, if the function really returns only
   from its first argument, say so in the signature:

```rust
fn first_of<'a, 'b>(x: &'a str, _y: &'b str) -> &'a str {
    x
}
```

   With `first_of`, the call compiles and prints `long string is long`, because the result is
   tied only to `string1`.

**Check.** The signature is the whole story. A caller of `longest` must assume the worst
case, that the result came from the shorter-lived argument, because the signature allows
that. This is what makes the check **modular**: changing a function's body can never break
its callers as long as the signature still holds.
:::

## Elision, structs with references and `'static`

Most functions that take and return references need no annotations, because the compiler
fills them in by three **lifetime elision rules**:

1. Each reference parameter without a lifetime gets its own distinct lifetime.
2. If there is exactly one input lifetime, it is given to every reference in the output.
3. If a method has `&self` or `&mut self`, the lifetime of `self` is given to every reference
   in the output.

If the rules do not determine the output's lifetime, you get E0106 and must write it. So
`fn first_word(s: &str) -> &str` is rule 2 (one input, so the output borrows from `s`), and
`longest(x: &str, y: &str) -> &str` fails because rule 1 gives two lifetimes and neither
rule 2 nor rule 3 applies.

A struct that holds a reference needs a lifetime parameter, saying that a value of the
struct may not outlive what it borrows:

```rust
struct Excerpt<'a> {
    part: &'a str,
}

impl<'a> Excerpt<'a> {
    fn announce(&self, msg: &str) -> &str {    // rule 3: output borrows from self
        println!("Attention: {msg}");
        self.part
    }
}

fn main() {
    let novel = String::from("Call me Ishmael. Some years ago...");
    let first = novel.split('.').next().unwrap();
    let e = Excerpt { part: first };
    println!("{}", e.announce("an excerpt"));
    let s: &'static str = "I live for the whole program";
    println!("{s}");
    println!("&str is {} bytes, &String is {} bytes",
             std::mem::size_of::<&str>(), std::mem::size_of::<&String>());
}
```

```text
Attention: an excerpt
Call me Ishmael
I live for the whole program
&str is 16 bytes, &String is 8 bytes
```

The special lifetime **`'static`** means "valid for the whole run of the program". String
literals are `&'static str` because they live in the executable's read-only data. When the
compiler suggests adding `'static` to fix an error, it is usually the wrong fix: the real
problem is that you are returning a borrow of something that dies, and the cure is to return
an owned value.

:::warning Common mistakes with borrowing and lifetimes
1. **Holding a reference across a mutation.** `let first = &v[0]; v.push(x); use(first)`
   is E0502. Copy the value out first (`let first = v[0];` for `Copy` types), or finish
   using the reference before mutating.
2. **Taking `&String` or `&Vec<T>` as a parameter.** Take `&str` or `&[T]`; they accept more
   callers (literals, slices, arrays) and cost the same.
3. **Returning a reference to a local.** No annotation can fix it; return the owned value.
4. **Adding `'static` because the compiler suggested it.** It demands that the data live
   forever, which a local never does. Read the whole error first.
5. **Thinking a lifetime annotation extends a lifetime.** `'a` only names a relationship
   the compiler then checks; it never changes when anything is dropped.
6. **Slicing text by character count.** `&s[0..n]` counts *bytes* and panics inside a
   multi-byte character. Use `s.chars()` or `s.char_indices()` to work with characters.
7. **Expecting the compiler to "see" which branch runs.** Lifetimes are checked from
   signatures and all possible paths, never from the values a run would produce.
:::

:::quiz Quick check
- q: "Which of these compile? Select all that apply."
  type: multi
  options: ["`let mut s = String::new(); let a = &s; let b = &s; println!(\"{a}{b}\");`", "`let mut s = String::new(); let a = &mut s; let b = &mut s; a.push('x'); b.push('y');`", "`let mut s = String::new(); let a = &s; println!(\"{a}\"); s.push('x');`", "`let mut v = vec![1]; let f = &v[0]; v.push(2); println!(\"{f}\");`"]
  answer: [A, C]
  solution: |
    1. A: two shared borrows at once are allowed.
    2. B: two mutable borrows whose live ranges overlap (a is used after b is created): E0499.
    3. C: `a` is last used in the `println!`, so the shared borrow has ended before `push` takes a mutable one. NLL accepts it.
    4. D: `f` is used after `push`, so the shared and mutable borrows overlap: E0502.
- q: "What is the size of a `&str` on a 64-bit machine, and why?"
  options: ["8 bytes: it is a pointer", "16 bytes: a pointer and a length", "24 bytes: pointer, length and capacity", "It depends on the length of the text"]
  answer: B
  solution: |
    1. A `&str` is a slice: it must say where the text starts and how many bytes it has.
    2. That is a pointer plus a `usize` length: 8 + 8 = 16 bytes, a fat pointer.
    3. A is the size of `&String` (a thin pointer to the `String`); C is the size of a `String` itself, which also has a capacity; D is wrong because the text lives elsewhere.
- q: "By the elision rules, which signature compiles without explicit lifetimes?"
  options: ["`fn pick(a: &str, b: &str) -> &str`", "`fn make() -> &str`", "`fn trim_end(s: &str, n: usize) -> &str`", "`fn both(a: &[i32], b: &[i32]) -> &i32`"]
  answer: C
  solution: |
    1. C has exactly one reference parameter, so rule 2 gives its lifetime to the output.
    2. A and D have two reference inputs and no `self`, so neither rule 2 nor rule 3 applies: E0106.
    3. B has no reference inputs, so there is nothing for the output to borrow from: E0106.
- q: "In `fn longest<'a>(x: &'a str, y: &'a str) -> &'a str`, what does `'a` become at a call where `x` lives for the whole of `main` and `y` only for an inner block?"
  options: ["The lifetime of `x`", "The lifetime of `y` (the overlap of the two)", "`'static`", "The call does not compile"]
  answer: B
  solution: |
    1. `'a` must be a region in which both arguments are valid.
    2. The largest such region is the overlap, which ends when `y` is dropped.
    3. So the result may be used only while `y` is alive. The call itself compiles (D is wrong); only a use of the result after `y` dies is an error.
:::

## Exercises

:::exercise [easy] The elision rules
Write `elided_output(params)`. `params` is a list of parameter types, such as `"&str"`,
`"usize"`, `"&mut Vec<i32>"`, `"&self"` or `"&mut self"`. The function's output is a single
reference with no lifetime written. Return the index of the parameter whose lifetime the
elision rules give the output, or `None` if the rules do not decide it (error E0106).
Assume no explicit lifetimes appear in the parameters.

```python starter
def elided_output(params):
    pass
```

```python tests
assert elided_output(["&str"]) == 0
assert elided_output(["&str", "usize"]) == 0
assert elided_output(["usize", "&[i32]"]) == 1
assert elided_output(["&str", "&str"]) is None, "two inputs: which one? E0106"
assert elided_output([]) is None, "nothing to borrow from"
assert elided_output(["String", "i32"]) is None, "owned parameters give no lifetime"
assert elided_output(["&self", "&str"]) == 0, "methods borrow from self"
assert elided_output(["&mut self", "&str", "&str"]) == 0
assert elided_output(["&mut Vec<i32>"]) == 0
```

:::solution
```python
def elided_output(params):
    for i, p in enumerate(params):            # rule 3: methods borrow from self
        if p in ("&self", "&mut self"):
            return i
    refs = [i for i, p in enumerate(params) if p.startswith("&")]
    if len(refs) == 1:                        # rule 2: exactly one input lifetime
        return refs[0]
    return None                               # E0106: the signature must say
```
Rule 1 is implicit: each reference parameter has its own lifetime, so counting reference
parameters counts input lifetimes. Rule 3 is checked first because it applies even when
there are several references: a method that returns a reference is most often returning
part of `self`. Owned parameters (`String`, `i32`) have no lifetime, so they never count.
(The real rules count lifetimes rather than parameters, so a parameter like `&&str` or a
struct with a lifetime parameter can contribute more than one; our model ignores those.)
:::
:::

:::exercise [easy] Which ones compile?
For each fragment, say whether it compiles. If not, give the error code and the line that
breaks the rule; if it does, explain why.

```rust
// (a)
let mut v = vec![1, 2, 3];
let total: i32 = v.iter().sum();
v.push(total);

// (b)
let mut s = String::from("a");
let r = &mut s;
println!("{s}");
r.push('b');

// (c)
let mut n = 5;
let r = &mut n;
*r += 1;
println!("{n}");

// (d)
let s = String::from("hi");
let r = &s;
let t = s;
println!("{r}");
```

:::solution
* **(a) Compiles.** `v.iter()` borrows `v` only for the duration of `.sum()`; the borrow ends
  on that line, so `v.push(total)` may take a mutable borrow afterwards.
* **(b) Does not compile: E0502.** `println!("{s}")` reads `s` (a shared borrow) while the
  mutable borrow `r` is live, because `r` is used on the next line. Swap the last two lines
  and it compiles.
* **(c) Compiles.** `r` is last used in `*r += 1`, so the mutable borrow has ended when
  `println!` reads `n`. It prints `6`.
* **(d) Does not compile: E0505** ("cannot move out of `s` because it is borrowed").
  `let t = s;` moves the `String` while `r` still points at it and is used afterwards; the
  move would leave `r` pointing at a value with a new owner, which could drop it. This is
  rule 3: an owner may not move a value while it is borrowed.
:::
:::

:::exercise [medium] Does not live long enough
Write `dangling(program)` for a toy language with `{` and `}` blocks, `let x = 5`
(declare a value), `let r` (declare a reference, unset), `let r = & x` and `r = & x`
(borrow `x`), and `use r`. Return a list of messages `` `x` does not live long enough ``,
one per dropped variable, in the order the errors are first found, for every `use` of a
reference whose target's scope has already ended. Beware shadowing: a new `let x` declares a
new variable, and an old reference still points at the old one.

```python starter
def dangling(program):
    pass
```

```python tests
assert dangling("let x = 5\nlet r = & x\nuse r") == []
assert dangling("let r\n{\nlet x = 5\nr = & x\n}\nuse r") == ["`x` does not live long enough"]
assert dangling("let r\n{\nlet x = 5\nr = & x\nuse r\n}") == [], "used before x is dropped"
assert dangling("let r\nlet x = 5\n{\nr = & x\n}\nuse r") == [], "x lives in the outer scope"
assert dangling("let a\nlet b\n{\nlet x = 1\nlet y = 2\na = & x\nb = & y\n}\nuse b\nuse a\nuse b") == ["`y` does not live long enough", "`x` does not live long enough"]
assert dangling("let r\n{\nlet x = 1\nr = & x\n}\nlet x = 2\nuse r") == ["`x` does not live long enough"], "a new x does not revive the old one"
assert dangling("let r\n{\nlet x = 1\n}\nlet x = 2\nr = & x\nuse r") == [], "r borrows the new, live x"
```

:::hint
Give every declaration a unique identity, for example the pair `(name, line)`, and keep a
dictionary from each name to the identity it currently refers to. A reference records the
*identity* it borrows, and closing a block marks the identities declared in it as dropped.
:::

:::solution
```python
def dangling(program):
    current = {}           # name -> id of the variable that name refers to now
    scopes = [[]]          # ids declared in each open scope
    dropped = set()        # ids whose scope has ended
    borrow_of = {}         # reference name -> id of the variable it points at
    errors = []
    for n, line in enumerate(program.strip().splitlines(), 1):
        w = line.split()
        if w == ["{"]:
            scopes.append([])
        elif w == ["}"]:
            dropped.update(scopes.pop())
        elif w[0] == "let":
            vid = (w[1], n)
            current[w[1]] = vid
            scopes[-1].append(vid)
            if len(w) == 5 and w[3] == "&":
                borrow_of[w[1]] = current[w[4]]
        elif len(w) == 4 and w[1] == "=" and w[2] == "&":
            borrow_of[w[0]] = current[w[3]]
        elif w[0] == "use":
            target = borrow_of.get(w[1])
            if target in dropped:
                msg = f"`{target[0]}` does not live long enough"
                if msg not in errors:
                    errors.append(msg)
    return errors
```
The error is not at the line where the reference is created, nor where the value is dropped,
but where the two facts collide: a use of the reference after the drop. That is why rustc's
E0597 message has three labels (borrowed here, dropped here, later used here). Identities
matter because names are not variables: after shadowing, `x` names a different, live value,
and resolving names at the moment of borrowing is what the compiler's name resolution does
before borrow checking ever starts.
:::
:::

:::exercise [medium] Slicing UTF-8 text
Model Rust's string slicing. `str_slice(s, a, b)` returns the text of bytes `a..b` of the
UTF-8 encoding of `s` (assume `0 <= a <= b`). It raises `Panic` with these messages,
checked in this order:

* `end byte index B is out of bounds for string of length L` if `b` is past the end;
* `start byte index A is not a char boundary; it is inside 'C' (bytes I..J of string)` if
  `a` falls strictly inside the encoding of character `C`, which occupies bytes `I..J`;
* the same with `end byte index B` for `b`.

```python starter
class Panic(Exception):
    pass

def str_slice(s, a, b):
    pass
```

```python tests
assert str_slice("hello world", 0, 5) == "hello"
assert str_slice("héllo", 0, 3) == "hé", "é takes two bytes"
assert str_slice("héllo", 3, 6) == "llo"
assert str_slice("héllo", 6, 6) == ""
def panics(a, b, s="héllo"):
    try:
        str_slice(s, a, b)
    except Panic as e:
        return str(e)
    return None
assert panics(0, 2) == "end byte index 2 is not a char boundary; it is inside 'é' (bytes 1..3 of string)"
assert panics(2, 4) == "start byte index 2 is not a char boundary; it is inside 'é' (bytes 1..3 of string)"
assert panics(0, 10) == "end byte index 10 is out of bounds for string of length 6"
assert panics(0, 2, "日本") == "end byte index 2 is not a char boundary; it is inside '日' (bytes 0..3 of string)"
assert str_slice("日本", 3, 6) == "本"
assert panics(1, 1, "€") is not None, "even an empty slice must start on a boundary"
```

:::hint
Walk through the characters, adding `len(ch.encode("utf-8"))` to a running byte offset to
find each character's byte range `I..J`. An index is a boundary if it is 0, the total length,
or the start of some character.
:::

:::solution
```python
class Panic(Exception):
    pass

def str_slice(s, a, b):
    data = s.encode("utf-8")
    if b > len(data):
        raise Panic(f"end byte index {b} is out of bounds for string of length {len(data)}")
    spans = []                             # (char, start, end) in bytes
    pos = 0
    for ch in s:
        n = len(ch.encode("utf-8"))
        spans.append((ch, pos, pos + n))
        pos += n

    def check(index, which):
        for ch, i, j in spans:
            if i < index < j:
                raise Panic(f"{which} byte index {index} is not a char boundary; "
                            f"it is inside '{ch}' (bytes {i}..{j} of string)")

    check(a, "start")
    check(b, "end")
    return data[a:b].decode("utf-8")
```
A `&str` promises valid UTF-8, and every function that reads one relies on that promise. A
slice that starts or ends inside a multi-byte character would break the promise for
everyone, so the slicing operation checks it at run time, the same way vector indexing checks
bounds. Rust indexes strings by bytes, not characters, because finding the $n$-th character
of UTF-8 text takes $O(n)$ time; hiding that cost behind `s[n]` would be a performance trap,
so Rust makes you write `s.chars().nth(n)` and see it.
:::
:::

:::exercise [hard] A non-lexical borrow checker
Write `borrow_check(program)` for the toy language: `let x = String` or `let x = 10`
(owners), `let r = & x`, `let m = &mut x` (borrows), `use r` (read through a reference),
`write m` (write through a mutable reference), `read x` and `write x` (the owner reads or
assigns directly). A borrow is live from the line after it is created up to and including
its last `use`/`write`/`read`. Return a list of `(line, code, ref)` tuples, where `ref` is
the first conflicting live reference (in order of creation):

* `let r = & x` while a `&mut` of `x` is live: `E0502`;
* `let m = &mut x` while a `&mut` of `x` is live: `E0499`; while only shared ones are live: `E0502`;
* `write x` while any borrow of `x` is live: `E0506`;
* `read x` while a `&mut` of `x` is live: `E0503`.

```python starter
def borrow_check(program):
    pass
```

```python tests
assert borrow_check("let s = String\nlet a = & s\nlet b = & s\nuse a\nuse b") == []
assert borrow_check("let s = String\nlet a = & s\nuse a\nlet m = &mut s\nwrite m") == [], "NLL: a is dead before m"
assert borrow_check("let s = String\nlet a = & s\nlet m = &mut s\nuse a") == [(3, "E0502", "a")]
assert borrow_check("let s = String\nlet a = &mut s\nlet b = &mut s\nwrite a\nwrite b") == [(3, "E0499", "a")]
assert borrow_check("let s = String\nlet m = &mut s\nlet r = & s\nwrite m") == [(3, "E0502", "m")]
assert borrow_check("let x = 10\nlet r = & x\nwrite x\nuse r") == [(3, "E0506", "r")]
assert borrow_check("let x = 10\nlet r = & x\nread x\nuse r") == [], "reading while shared-borrowed is fine"
assert borrow_check("let x = 10\nlet m = &mut x\nread x\nwrite m") == [(3, "E0503", "m")]
assert borrow_check("let x = 10\nlet m = &mut x\nwrite m\nread x\nwrite x") == [], "m's last use is line 3"
assert borrow_check("let a = String\nlet b = String\nlet ra = &mut a\nlet rb = &mut b\nwrite ra\nwrite rb") == [], "borrows of different values never conflict"
assert borrow_check("let s = String\nlet r = & s\nlet m = &mut s") == [], "an unused borrow is dead at once"
```

:::hint
Do it in two passes, like the compiler. Pass 1 records, for each reference, its target, its
kind, the line it was created and the line of its last use. Pass 2 walks the lines again; at
line `n` the live borrows are those with `created < n <= last_use`. Remember that `write m`
and `write x` look alike: the difference is whether the name is a reference.
:::

:::solution
```python
def borrow_check(program):
    lines = [l.split() for l in program.strip().splitlines()]
    refs = {}                                  # name -> [target, kind, created, last_use]
    for n, w in enumerate(lines, 1):           # pass 1: liveness
        if w[0] == "let" and len(w) == 5 and w[3] in ("&", "&mut"):
            refs[w[1]] = [w[4], "shared" if w[3] == "&" else "mut", n, n]
        elif w[0] in ("use", "write", "read") and w[1] in refs:
            refs[w[1]][3] = n

    def live_on(target, n):
        return [(r, k) for r, (t, k, c, u) in refs.items() if t == target and c < n <= u]

    errors = []
    for n, w in enumerate(lines, 1):           # pass 2: check each action
        if w[0] == "let" and len(w) == 5 and w[3] in ("&", "&mut"):
            live = live_on(w[4], n)
            muts = [r for r, k in live if k == "mut"]
            if w[3] == "&" and muts:
                errors.append((n, "E0502", muts[0]))
            elif w[3] == "&mut" and live:
                r, k = live[0]
                errors.append((n, "E0499" if k == "mut" else "E0502", r))
        elif w[0] in ("write", "read") and w[1] not in refs:
            live = live_on(w[1], n)
            muts = [r for r, k in live if k == "mut"]
            if w[0] == "write" and live:
                errors.append((n, "E0506", live[0][0]))
            elif w[0] == "read" and muts:
                errors.append((n, "E0503", muts[0]))
    return errors
```
This is the shape of rustc's real borrow checker, simplified to straight-line code. The
real one works on the **MIR** (mid-level intermediate representation), a control-flow graph
of the function. Pass 1 becomes a **liveness analysis**, a backwards data-flow computation
over that graph, giving each borrow the set of program points where it may still be used.
Pass 2 walks every statement and checks each access against the borrows live at that point.
Because liveness is computed per point rather than per scope, a borrow that is never used
again ends immediately, which is exactly the non-lexical behaviour you saw. Different error
codes are just different access kinds (borrow, assign, read) meeting different live borrow
kinds.
:::
:::

:::exercise [hard] Designing a signature
You are writing a tokenizer that hands out words from a text without copying them:

```rust
struct Tokens<'t> {
    text: &'t str,
    pos: usize,
}
```

(a) Write the signature (not the body) of a method `next_word` that returns the next word as
a `&str` borrowed from the **text**, not from the `Tokens` value. Explain why the elided
signature `fn next_word(&mut self) -> &str` would be a problem for a caller who wants to keep
two words at once. (b) Explain why `fn longest<'a>(x: &'a str, y: &'a str) -> &'a str` is a
correct but conservative signature, and when the two-parameter form
`fn first_of<'a, 'b>(x: &'a str, y: &'b str) -> &'a str` is better.

:::solution
**(a)** Tie the output to the text's lifetime `'t`, not to the borrow of `self`:

```rust
impl<'t> Tokens<'t> {
    fn next_word(&mut self) -> Option<&'t str> {
        // skip spaces, find the end of the word, advance self.pos,
        // and return Some(&self.text[start..end]), or None at the end
        todo!()
    }
}
```

(Returning `Option` lets it signal the end of the text; `Option` is lesson 4.) With the
elided form `fn next_word(&mut self) -> &str`, rule 3 gives the output the lifetime of the
`&mut self` borrow. Then the word counts as borrowing the `Tokens` value *mutably* for as long
as the word is used, so a second call to `next_word` (another `&mut self`) while the first word
is alive is E0499. The words do not point into `Tokens` at all; they point into the text,
which outlives it. Writing `&'t str` tells the compiler exactly that, and the caller can hold
any number of words while calling `next_word` again. This is why Rust's standard iterators
over slices, like `split_whitespace`, return items whose lifetime is the text's.

**(b)** `longest` may return either argument, so its result must be valid wherever *both*
are, which is what one shared `'a` expresses. It is correct, and for a function that really can
return either, it is the only honest signature. But it is conservative: it shortens the result's
lifetime to the shorter argument's even if, as in `first_of`, the result can only ever come
from one of them. When the function returns only from `x`, giving `y` its own lifetime `'b`
frees callers to drop `y` early, as in the lesson's example where `string2` dies before the
result is used. The general principle: a signature should state the weakest requirement the
body actually needs, because every requirement in it is a constraint on every caller.
:::
:::

:::summary
- A reference borrows a value without owning it: `&T` for reading (any number at once), `&mut T` for reading and writing (only one, with no shared ones).
- A borrow lasts until the reference's **last use** (non-lexical lifetimes), not to the end of its scope.
- Error codes: E0499 two `&mut`, E0502 shared plus mutable, E0506 assigning to a borrowed value, E0505 moving a borrowed value, E0597 a value dropped while still borrowed, E0106 a missing lifetime in a signature.
- Slices `&str` and `&[T]` are 16-byte fat pointers (address plus length); prefer them to `&String` and `&Vec<T>` as parameters. String slicing is by bytes and panics inside a multi-byte character.
- A **lifetime** is the region in which a reference must stay valid; annotations like `'a` describe relationships between lifetimes and never extend them.
- The compiler checks each function against the **signatures** of the functions it calls, so lifetimes in signatures are a contract between caller and callee.
- The three elision rules let you omit lifetimes in most signatures; structs holding references need a lifetime parameter; `'static` means valid for the whole program.
:::
