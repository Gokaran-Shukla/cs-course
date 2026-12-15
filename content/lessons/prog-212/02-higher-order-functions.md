---
title: "Higher-order functions"
minutes: 60
objectives:
  - "Treat functions as values: store them, pass them as arguments and return them"
  - "Use `map`, `filter`, `sorted` with `key`, `any` and `all` in place of hand-written loops"
  - "Build new functions from old ones with closures, partial application and currying"
  - "Compose small functions into pipelines"
  - "Recognise and avoid the late-binding closure trap and the exhausted-iterator trap"
---

Here are three functions from a real code base. Read them side by side:

```python run
def squares(xs):
    out = []
    for x in xs:
        out.append(x * x)
    return out

def shout(words):
    out = []
    for w in words:
        out.append(w.upper() + "!")
    return out

def lengths(words):
    out = []
    for w in words:
        out.append(len(w))
    return out

print(squares([1, 2, 3]), shout(["hi", "yo"]), lengths(["tea", "coffee"]))
```

Twelve of the fifteen lines are identical. The only thing that changes is *what is done to
each item*, and that thing is a function. If you could pass "the thing to do" as an
argument, you would write the loop once and never again. That is the whole idea of a
**higher-order function**: a function that takes other functions as arguments, returns a
function, or both. It is the main tool functional programmers use to remove repetition, and
it is the reason a Haskell programmer almost never writes a loop.

## Functions are values

In Python, a function is an object like any other (prog-210). The name `len` is a variable
that happens to refer to a function object. You can assign it to another name, put it in a
list or a dictionary, and pass it to another function. Languages where functions can be used
like any other value are said to have **first-class functions**.

```python run
measure = len                       # no brackets: the function itself, not a call
print(measure("hello"))

operations = {"+": lambda a, b: a + b,
              "-": lambda a, b: a - b,
              "*": lambda a, b: a * b}
for symbol in ["+", "-", "*"]:
    print(7, symbol, 3, "=", operations[symbol](7, 3))
```

The dictionary above is a **dispatch table**: instead of an `if`/`elif` chain choosing what
to do, you look the behaviour up. The values in it were made with **`lambda`**, which builds a
small function without a name. `lambda a, b: a + b` means exactly the same as

```python
def add(a, b):
    return a + b
```

except that it has no name and its body must be a single expression (no statements, no
assignments, no loops). Use `lambda` for short throwaway functions passed as arguments; if it
needs a name or more than one line of thought, use `def`.

Now the three functions from the start become one higher-order function and three short
calls:

```python run
def apply_to_all(f, xs):
    out = []
    for x in xs:
        out.append(f(x))
    return out

print(apply_to_all(lambda x: x * x, [1, 2, 3]))
print(apply_to_all(lambda w: w.upper() + "!", ["hi", "yo"]))
print(apply_to_all(len, ["tea", "coffee"]))
```

## `map` and `filter`

`apply_to_all` is so useful that every functional language has it built in, under the name
**`map`**: apply a function to every element of a sequence. Its partner **`filter`** keeps the
elements for which a **predicate** (a function returning `True` or `False`) holds.

```text
map(f, [x1, x2, x3])        ->  [f(x1), f(x2), f(x3)]
filter(p, [x1, x2, x3])     ->  the xi for which p(xi) is True, in order
```

```python run
nums = [3, 8, 1, 6, 5, 2]
print(list(map(lambda n: n * 10, nums)))
print(list(filter(lambda n: n % 2 == 0, nums)))
print(list(map(str.upper, ["a", "b"])))           # a method used as a plain function
print(list(map(lambda a, b: a + b, [1, 2, 3], [10, 20, 30])))   # two sequences at once
```

Two Python details matter here.

First, Python's `map` and `filter` return **lazy iterators** (prog-210), not lists: they
produce elements only when asked, and only once. That is why the examples wrap them in
`list(...)`. A lazy pipeline can process a file bigger than memory, but an iterator that has
been used up stays empty:

```python run
evens = filter(lambda n: n % 2 == 0, range(10))
print("first pass: ", list(evens))
print("second pass:", list(evens))       # already exhausted
```

Second, Python also has **comprehensions**, which express map and filter in one piece of
syntax. These pairs are equivalent:

| Higher-order call | Comprehension |
|---|---|
| `list(map(f, xs))` | `[f(x) for x in xs]` |
| `list(filter(p, xs))` | `[x for x in xs if p(x)]` |
| `list(map(f, filter(p, xs)))` | `[f(x) for x in xs if p(x)]` |

Python programmers usually prefer the comprehension when they would otherwise need a
`lambda`, and `map` when the function already has a name (`map(int, line.split())` reads
beautifully). Both are the same idea; Haskell has both too.

## Functions that make functions

A higher-order function can also *return* a function. The returned function remembers the
variables of the function that made it, even after that function has finished: this is a
**closure** (prog-210).

```python run
def make_multiplier(k):
    def times(x):
        return k * x          # k is remembered from the enclosing call
    return times

double = make_multiplier(2)
triple = make_multiplier(3)
print(double(21), triple(21))
print(list(map(make_multiplier(100), [1, 2, 3])))
```

Fixing some arguments of a function to get a function of the rest is called **partial
application**. The standard library does it for you with `functools.partial`:

```python run
from functools import partial

def power(base, exponent):
    return base ** exponent

square = partial(power, exponent=2)
two_to_the = partial(power, 2)            # fixes the first positional argument
print(square(9), two_to_the(10))

parse_binary = partial(int, base=2)
print(list(map(parse_binary, ["101", "1111", "10000"])))
```

Taking this to its logical end gives **currying**: turning a function of several arguments
into a chain of functions of one argument each. A curried `add` takes `a` and returns a
function that takes `b` and returns `a + b`:

```python run
def add(a, b):
    return a + b

def curried_add(a):
    return lambda b: a + b

print(add(3, 4), curried_add(3)(4))
add_ten = curried_add(10)                # partial application comes for free
print(list(map(add_ten, [1, 2, 3])))
```

Currying looks odd in Python, where you would rarely write `f(3)(4)`. In Haskell it is the
default: **every** function takes one argument at a time, so a type like
`Int -> Int -> Int` means "takes an `Int` and returns a function `Int -> Int`". You will see
this in lesson 4; it is named after the logician Haskell Curry, like the language itself.

## Composition and pipelines

In mathematics, the **composition** of $f$ and $g$ is the function $f \circ g$ defined by
$(f \circ g)(x) = f(g(x))$: first apply $g$, then $f$. Composition is a higher-order function
that takes two functions and returns a new one:

```python run
def compose(f, g):
    return lambda x: f(g(x))

strip_then_upper = compose(str.upper, str.strip)
print(repr(strip_then_upper("   hello  ")))

inc = lambda x: x + 1
dbl = lambda x: 2 * x
print(compose(inc, dbl)(5), compose(dbl, inc)(5))    # order matters: 11 versus 12
```

Note the order: `compose(f, g)` runs `g` first. Reading right to left is the mathematical
convention and Haskell's (`f . g`). Many people find a **pipeline** that runs left to right
easier for long chains, so it is common to define both:

```python run
def pipe(*functions):
    def run(x):
        for f in functions:
            x = f(x)
        return x
    return run

clean = pipe(str.strip, str.lower, lambda s: s.replace(" ", "-"))
print(clean("  Functional Programming Rocks  "))
```

Small, single-purpose functions plus composition is the functional programmer's way to build
large behaviour: each piece is pure and testable on its own, and the glue is a single,
well-understood operation. Writing a function purely as a composition of others, without
naming its argument (`clean = pipe(...)` above), is called **point-free style**. Used with
taste, it is crisp; overused, it becomes a puzzle.

:::example A word-frequency pipeline
**Problem.** Given a paragraph of text, list the three most common words of at least four
letters, ignoring case and punctuation, as `(word, count)` pairs.

**Plan.** Break it into small pure steps: lower-case the text; replace punctuation with
spaces; split into words; keep long words; count; take the top three. Each step is a function
from one value to the next, so the whole job is their composition.

**Solution.**

1. Write each step as a function (several already exist: `str.lower`, `str.split`).
2. Use `partial` or `lambda` to fix the extra arguments of steps that need them.
3. Glue them with `pipe` and test on a sample.

```python run
from collections import Counter
from functools import partial
import string

def pipe(*fs):
    def run(x):
        for f in fs:
            x = f(x)
        return x
    return run

def remove_punctuation(text):
    return "".join(" " if ch in string.punctuation else ch for ch in text)

def keep_long(words, n):
    return [w for w in words if len(w) >= n]

def top(counter, k):
    return counter.most_common(k)

top_words = pipe(
    str.lower,
    remove_punctuation,
    str.split,
    partial(keep_long, n=4),
    Counter,
    partial(top, k=3),
)

text = """The cat sat. The cat ran! Then the other cat, the small one,
sat with the dog; the dog and the cat were then friends. Friends, then."""
print(top_words(text))
```

**Check.** Counting by hand: `then` appears 3 times, `friends` 2, `with`, `other`, `small`,
`were` once each; `cat` and `dog` are too short. The output starts `[('then', 3),
('friends', 2), ...]` and the third entry is one of the single-count words (`Counter` keeps
first-seen order among ties, so it is `other`). Each step can be tested on its own, and
changing the rules (say, five letters) means changing one argument, not rewriting a loop.
:::

## Key functions and other higher-order tools

You have been using higher-order functions for a while without the name. `sorted`, `min`
and `max` accept a **key function** that says what to compare:

```python run
people = [("Ada", 36), ("Alan", 41), ("Grace", 85), ("Linus", 21)]
print(sorted(people, key=lambda p: p[1]))            # by age
print(max(people, key=lambda p: len(p[0])))          # longest name
print(sorted(people, key=lambda p: (-len(p[0]), p[0])))   # longest first, then by name

from operator import itemgetter
print(sorted(people, key=itemgetter(1), reverse=True)[0])  # oldest

print(any(age > 80 for _, age in people), all(age > 18 for _, age in people))
```

The `operator` module provides ready-made functions for Python's operators
(`operator.add`, `operator.mul`, `itemgetter`, `attrgetter`), so you need fewer lambdas.
`itertools` adds more higher-order tools such as `takewhile`, `dropwhile` and `accumulate`,
and `functools` has `partial`, `lru_cache` (lesson 1) and `reduce` (lesson 3).

:::example Building validators from small pieces
**Problem.** A sign-up form needs password rules: at least 8 characters, contains a digit,
contains an upper-case letter, and is not one of a few banned passwords. Rules change often.
Build them so that a new rule is one line and the checker reports *which* rules failed.

**Plan.** A rule is a predicate `str -> bool`. Write small functions that *make* predicates
(`min_length(8)`), and combinators that *combine* them (`negate`, `all_of`). A **combinator**
is a higher-order function that builds new functions from existing ones with no other
inputs. The checker is a function returning the names of failed rules.

**Solution.**

1. Predicate factories return closures.
2. Combinators take predicates and return a predicate.
3. `make_checker` takes named rules and returns a function that runs them all.

```python run
def min_length(n):
    return lambda s: len(s) >= n

def contains(test):
    return lambda s: any(test(ch) for ch in s)

def negate(p):
    return lambda s: not p(s)

def all_of(*ps):
    return lambda s: all(p(s) for p in ps)

def one_of(options):
    return lambda s: s in options

def make_checker(rules):
    return lambda s: [name for name, p in rules.items() if not p(s)]

rules = {
    "at least 8 characters": min_length(8),
    "has a digit": contains(str.isdigit),
    "has a capital": contains(str.isupper),
    "not a banned password": negate(one_of({"Password1", "Qwerty123"})),
}
check = make_checker(rules)

for pw in ["cat", "longbutweak", "Password1", "Tr1ckyEnough"]:
    print(f"{pw!r:16} fails: {check(pw)}")

strong = all_of(*rules.values())
print("strong?", strong("Tr1ckyEnough"), strong("cat"))
```

**Check.** `"cat"` fails the length, digit and capital rules; `"longbutweak"` fails only the
digit and capital rules; `"Password1"` passes everything except the ban; `"Tr1ckyEnough"`
passes everything. Adding a rule such as "no spaces" is one new dictionary line:
`"no spaces": negate(contains(str.isspace))`.
:::

:::warning Common mistakes
1. **Calling instead of passing.** `map(len(), words)` calls `len` with no arguments and
   crashes. Pass the function itself: `map(len, words)`.
2. **Reusing an exhausted iterator.** `m = map(f, xs)` can be consumed once. Convert it with
   `list(m)` if you need it twice.
3. **The late-binding closure trap.** `[lambda: i for i in range(3)]` makes three functions
   that all return `2`, because each looks up `i` when *called*, after the loop has finished.
   Bind the current value with a default argument (`lambda i=i: i`) or a factory function
   like `make_multiplier`.
4. **Getting composition backwards.** `compose(f, g)` runs `g` first. If your pipeline gives
   strange results, check the order.
5. **Over-clever one-liners.** Three nested `lambda`s with `map` inside `filter` inside
   `sorted` are hard to read. Give intermediate functions names; a comprehension is often
   clearer than `map` with a `lambda`.
6. **`map` silently stops at the shortest input.** `map(f, xs, ys)` ignores the extra items
   of the longer sequence, just like `zip`.
:::

Run this to see the late-binding trap and its fix for yourself:

```python run
broken = [lambda: i for i in range(3)]
fixed = [lambda i=i: i for i in range(3)]
print([f() for f in broken], [f() for f in fixed])
```

:::quiz Quick check
- q: "What does this print?"
  code: |
    def twice(f):
        return lambda x: f(f(x))
    print(twice(lambda x: x * 3)(2))
  options: ["`6`", "`12`", "`18`", "`36`"]
  answer: C
  solution: |
    1. `twice(g)` returns a function that applies `g` two times.
    2. Here `g(x) = 3x`, so the result is `g(g(2))`.
    3. `g(2) = 6`, then `g(6) = 18`, so it prints **18**.
    4. 6 applies `g` once; 12 and 36 come from adding or squaring by mistake.
- q: "Which expressions give `[1, 9, 25]`? Select all that apply."
  type: multi
  options: ["`[x * x for x in [1, 2, 3, 4, 5] if x % 2 == 1]`", "`list(map(lambda x: x * x, filter(lambda x: x % 2, [1, 2, 3, 4, 5])))`", "`list(filter(lambda x: x % 2, map(lambda x: x * x, [1, 2, 3, 4, 5])))`", "`map(lambda x: x * x, [1, 3, 5])`"]
  answer: [A, B, C]
  solution: |
    1. A keeps the odd numbers 1, 3, 5 and squares them: `[1, 9, 25]`.
    2. B filters first (`x % 2` is 1, a true value, for odd x), then squares: `[1, 9, 25]`.
    3. C squares first (`[1, 4, 9, 16, 25]`) then keeps the odd squares; an odd square comes from an odd number, so it is also `[1, 9, 25]`.
    4. D gives a lazy `map` object, not a list; printing it shows `<map object ...>`. So the answer is **A, B and C**.
- q: "With `compose = lambda f, g: lambda x: f(g(x))`, what is `compose(len, str.strip)('  ab ')`?"
  options: ["`2`", "`5`", "An error, because `len` runs first on the string", "`'ab'`"]
  answer: A
  solution: |
    1. `compose(f, g)(x)` is `f(g(x))`, so `g = str.strip` runs first.
    2. `str.strip('  ab ')` is `'ab'`.
    3. `len('ab')` is **2**. B is the length before stripping; C gets the order backwards (and `len` of a string would not be an error anyway); D forgets the final `len`.
- q: "What does `[f(10) for f in [lambda x: x + k for k in range(3)]]` give?"
  options: ["`[10, 11, 12]`", "`[12, 12, 12]`", "`[10, 10, 10]`", "An error"]
  answer: B
  solution: |
    1. The inner comprehension makes three lambdas that refer to the variable `k`, not to its value at creation time.
    2. They are called after that comprehension has finished, when `k` is 2.
    3. So each returns `10 + 2 = 12`, giving **`[12, 12, 12]`**: the late-binding trap. A is what you would get with `lambda x, k=k: x + k`.
:::

## Exercises

:::exercise [easy] Apply it n times
Write `apply_twice(f, x)` that returns `f(f(x))`, and `apply_n(f, n, x)` that applies `f`
to `x` exactly `n` times (`n = 0` returns `x` unchanged).

```python starter
def apply_twice(f, x):
    pass

def apply_n(f, n, x):
    pass
```

```python tests
assert apply_twice(lambda x: x + 3, 10) == 16
assert apply_twice(str.upper, "hi") == "HI"
assert apply_n(lambda x: x * 2, 10, 1) == 1024, "2 doubled ten times"
assert apply_n(lambda x: x * 2, 0, 7) == 7, "zero applications return x"
assert apply_n(lambda s: s + "!", 3, "go") == "go!!!"
```

:::solution
```python
def apply_twice(f, x):
    return f(f(x))

def apply_n(f, n, x):
    for _ in range(n):
        x = f(x)
    return x
```
Both take a function as an argument, so both are higher-order. `apply_n` rebinds its local
`x` each round, which is invisible outside, so it stays pure as long as `f` is.
:::
:::

:::exercise [easy] Your own map and filter
Write `my_map(f, xs)` and `my_filter(p, xs)` that return **lists**, using a loop (not the
built-ins or comprehensions).

```python starter
def my_map(f, xs):
    pass

def my_filter(p, xs):
    pass
```

```python tests
assert my_map(lambda x: x + 1, [1, 2, 3]) == [2, 3, 4]
assert my_map(len, ["a", "bb", ""]) == [1, 2, 0]
assert my_map(abs, []) == []
assert my_filter(lambda x: x > 2, [5, 1, 3, 2]) == [5, 3], "keep order"
assert my_filter(str.isdigit, "a1b22") == ["1", "2", "2"], "should work on any iterable"
assert my_filter(lambda x: True, []) == []
```

:::solution
```python
def my_map(f, xs):
    out = []
    for x in xs:
        out.append(f(x))
    return out

def my_filter(p, xs):
    out = []
    for x in xs:
        if p(x):
            out.append(x)
    return out
```
These are the loops from the start of the lesson with the varying part turned into a
parameter. Note that `my_map` and `my_filter` are pure even though they use `append`: the
list they mutate is their own, created inside the call.
:::
:::

:::exercise [medium] Compose any number of functions
Write `compose(*fs)` that returns the composition of all its arguments, applied **right to
left**: `compose(f, g, h)(x) == f(g(h(x)))`. `compose()` with no arguments returns the
identity function.

```python starter
def compose(*fs):
    pass
```

```python tests
inc = lambda x: x + 1
dbl = lambda x: x * 2
assert compose(inc, dbl)(5) == 11, "dbl first, then inc"
assert compose(dbl, inc)(5) == 12
assert compose(str, inc, dbl)(4) == "9"
assert compose()(42) == 42, "no functions: identity"
assert compose(inc)(1) == 2
f = compose(inc, inc, inc)
assert f(0) == 3 and f(10) == 13, "the result must be reusable"
```

:::hint
Loop over `reversed(fs)` inside the returned function. Be careful to keep `fs` intact so the
returned function can be called many times.
:::

:::solution
```python
def compose(*fs):
    def composed(x):
        for f in reversed(fs):
            x = f(x)
        return x
    return composed
```
The returned closure remembers the tuple `fs`. Each call starts from the new `x` and applies
the functions last-to-first. With no functions the loop does nothing and `x` comes straight
back, which is the identity: composition's "zero", just as 0 is for addition. (In lesson 3 you
will write this as a one-line fold.)
:::
:::

:::exercise [medium] Partition
Write `partition(p, xs)` that returns a pair of lists `(yes, no)`: the elements for which
`p` is true and those for which it is false, each in their original order. Then use it, with
`lambda`, to write `split_by_sign(nums)` returning `(non_negative, negative)`.

```python starter
def partition(p, xs):
    pass

def split_by_sign(nums):
    pass
```

```python tests
assert partition(lambda x: x % 2 == 0, [1, 2, 3, 4, 5]) == ([2, 4], [1, 3, 5])
assert partition(str.isupper, "aBcD") == (["B", "D"], ["a", "c"])
assert partition(lambda x: True, []) == ([], [])
assert split_by_sign([3, -1, 0, -7, 2]) == ([3, 0, 2], [-1, -7])
yes, no = partition(lambda w: len(w) > 3, ["tea", "coffee", "milk", "ox"])
assert yes == ["coffee", "milk"] and no == ["tea", "ox"]
```

:::hint
One loop with two output lists is fastest. A version with two comprehensions is shorter;
both are fine, but the comprehension version calls `p` twice per element.
:::

:::solution
```python
def partition(p, xs):
    yes, no = [], []
    for x in xs:
        (yes if p(x) else no).append(x)
    return yes, no

def split_by_sign(nums):
    return partition(lambda n: n >= 0, nums)
```
`(yes if p(x) else no)` chooses which list to append to: a conditional expression whose value
is a list object. `split_by_sign` is a one-liner because all the work lives in the general
higher-order function; that is the payoff of abstracting the loop once.
:::
:::

:::exercise [hard] Curry anything
Write `curry(f, n)` that turns a function of `n` positional arguments into a curried function
taking them one at a time: `curry(f, 3)(a)(b)(c) == f(a, b, c)`. Partial results must be
reusable: after `g = curry(f, 3)(1)`, both `g(2)(3)` and `g(5)(6)` work.

```python starter
def curry(f, n):
    pass
```

```python tests
def vol(a, b, c):
    return a * b * c

cv = curry(vol, 3)
assert cv(2)(3)(4) == 24
g = cv(1)
assert g(2)(3) == 6 and g(5)(6) == 30, "partial results must be reusable"
assert curry(lambda a, b: a - b, 2)(10)(3) == 7, "order of arguments preserved"
assert curry(lambda x: x * 10, 1)(4) == 40
join3 = curry(lambda a, b, c: a + b + c, 3)
hello = join3("Hello")(", ")
assert hello("Ada") == "Hello, Ada" and hello("Alan") == "Hello, Alan"
```

:::hint
Write a helper that takes the arguments collected **so far** (a tuple). If it has `n` of them,
call `f`. Otherwise return a function of one more argument that calls the helper with a
*new* tuple, `so_far + (x,)`. Never append to a shared list: that is exactly what would break
reuse.
:::

:::solution
```python
def curry(f, n):
    def collect(so_far):
        if len(so_far) == n:
            return f(*so_far)
        return lambda x: collect(so_far + (x,))
    return collect(())
```
Each partial application builds a new tuple, so `g = cv(1)` holds `(1,)` forever, and `g(2)`
and `g(5)` extend it into different new tuples. If you had collected arguments in one list
with `append`, `g(2)(3)` would leave `[1, 2, 3]` behind and the next call `g(5)` would see the
wrong arguments: immutability from lesson 1 is what makes partial results reusable.
:::
:::

:::exercise [hard] Memoise with a higher-order function
Write `memoize(f)` that returns a new function behaving like `f` (for any number of hashable
positional arguments) but calling `f` at most once per distinct argument tuple. So that you
can watch the cache, `memoize` returns a **pair** `(fast_f, size)`, where `fast_f` is the
memoised function and `size()` returns the number of results stored so far.

```python starter
def memoize(f):
    pass
```

```python tests
calls = []
def slow_add(a, b):
    calls.append((a, b))
    return a + b

fast, size = memoize(slow_add)
assert fast(1, 2) == 3 and fast(1, 2) == 3 and fast(2, 1) == 3
assert calls == [(1, 2), (2, 1)], "f must be called once per distinct arguments"
assert size() == 2

def fib(n):
    return n if n < 2 else fast_fib(n - 1) + fast_fib(n - 2)
fast_fib, fib_size = memoize(fib)
assert fast_fib(80) == 23416728348467685, "recursive calls must go through the cache"
assert fib_size() == 81

other, other_size = memoize(lambda x: x * 2)
assert other(4) == 8 and other_size() == 1 and size() == 2, "each memoised function has its own cache"
```

:::hint
Keep a dictionary in the enclosing function. The returned function takes `*args`, looks the
tuple `args` up, and only calls `f` on a miss. `size` is a second closure over the same
dictionary.
:::

:::solution
```python
def memoize(f):
    cache = {}

    def fast(*args):
        if args not in cache:
            cache[args] = f(*args)
        return cache[args]

    def size():
        return len(cache)

    return fast, size
```
Both closures share the same `cache` dictionary, created fresh on every call to `memoize`, so
each memoised function gets its own. The dictionary is mutated, but only `fast` and `size` can
reach it, so from outside `fast` behaves exactly like the pure `f`, only faster. This is the
idea behind `functools.lru_cache`. The `fib` test works because `fib`'s recursive calls go
through `fast_fib`; computing `fib(80)` with the plain recursive definition would take
billions of calls.
:::
:::

:::summary
- Functions are **first-class** values in Python: you can name them, store them in data structures, pass them and return them. A **higher-order function** takes or returns functions.
- `lambda` makes a small anonymous function whose body is one expression.
- **`map`** applies a function to every element and **`filter`** keeps elements satisfying a **predicate**; in Python both are lazy iterators, and comprehensions express the same ideas.
- Functions that return functions create **closures**. Fixing some arguments is **partial application** (`functools.partial`); taking arguments one at a time is **currying**, Haskell's default.
- **Composition** $(f \circ g)(x) = f(g(x))$ glues small pure functions into pipelines; `compose` runs right to left, `pipe` left to right.
- **Key functions** (`sorted`, `min`, `max`), `any`/`all`, `operator` and **combinators** that build predicates from predicates are everyday higher-order tools.
- Watch for the late-binding closure trap and for iterators that are used up after one pass.
:::
