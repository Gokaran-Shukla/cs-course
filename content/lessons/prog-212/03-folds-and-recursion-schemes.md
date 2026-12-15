---
title: "Folds and recursion schemes"
minutes: 65
objectives:
  - "Write structurally recursive functions on lists and trees"
  - "Explain `foldr` and `foldl`, trace them by hand, and say when they give different results"
  - "Express sum, length, map, filter and reverse as folds, and use `functools.reduce`"
  - "Generate data with an unfold and combine unfold and fold"
  - "Recognise folds over trees as one instance of a general recursion scheme"
---

`map` and `filter` from lesson 2 turn a list into another list. But a great deal of
everyday code turns a list into **one value**: a total, a count, a maximum, a joined string,
a yes-or-no answer. Look at five such functions:

```python run
def total(xs):
    acc = 0
    for x in xs: acc = acc + x
    return acc

def product(xs):
    acc = 1
    for x in xs: acc = acc * x
    return acc

def count(xs):
    acc = 0
    for x in xs: acc = acc + 1
    return acc

def biggest(xs):
    acc = float("-inf")
    for x in xs: acc = max(acc, x)
    return acc

def joined(words):
    acc = ""
    for w in words: acc = acc + w
    return acc

print(total([3, 1, 4]), product([3, 1, 4]), count([3, 1, 4]),
      biggest([3, 1, 4]), joined(["fo", "ld"]))
```

They are all the same loop: start with some value, then combine it with each element in
turn. Only two things vary: the starting value and the combining function. Abstract those
two and you get the single most important higher-order function in functional programming,
the **fold**. Once you can see folds, you will find them everywhere: in SQL's `SUM`, in
`"".join`, in big-data frameworks' `reduce` steps and, as you will see in this lesson, in
almost every recursive function over a data structure.

## Structural recursion on lists

Functional languages usually process lists by recursion, not loops. The trick is to view a
list the way lesson 1's linked list was built: a list is **either** empty, **or** a first
element (the **head**) followed by another list (the **tail**). A function that follows this
shape, with one case for each form and a recursive call on the tail, is **structurally
recursive**:

$$
\text{total}([\,]) = 0 \qquad \text{total}(x : xs) = x + \text{total}(xs)
$$

(Here $x : xs$ means "head $x$, tail $xs$", Haskell's notation.) In Python, with `xs[0]` as the
head and `xs[1:]` as the tail:

```python run
def total(xs):
    if not xs:                    # the empty case
        return 0
    return xs[0] + total(xs[1:])  # head combined with the result for the tail

def count(xs):
    if not xs:
        return 0
    return 1 + count(xs[1:])

print(total([3, 1, 4]), count([3, 1, 4]))
```

Structural recursion is easy to get right because the shape of the code mirrors the shape of
the data, and every call works on a strictly smaller list, so it must stop. (The slicing
`xs[1:]` copies the list, which makes these Python versions slow on long lists; Haskell's
lists, like lesson 1's pairs, take the tail in $O(1)$. Here we care about the idea.)

## `foldr`: replace the constructors

Write out `total([1, 2, 3])` by unfolding the recursion:

```text
total([1, 2, 3]) = 1 + total([2, 3])
                 = 1 + (2 + total([3]))
                 = 1 + (2 + (3 + total([])))
                 = 1 + (2 + (3 + 0))
```

`count`, `product` and the rest unfold identically, except for the operation and the final
value. So define a function that takes them as arguments:

$$
\text{foldr}(f, z, [x_1, x_2, \ldots, x_n]) = f(x_1, f(x_2, \ldots f(x_n, z)\ldots))
$$

The name means **fold from the right**: the innermost, first-computed application involves the
last element and `z`. Here is the direct recursive definition, and the same thing as a loop
that walks the list backwards:

```python run
def foldr(f, z, xs):
    if not xs:
        return z
    return f(xs[0], foldr(f, z, xs[1:]))

def foldr_loop(f, z, xs):
    acc = z
    for x in reversed(xs):        # last element first
        acc = f(x, acc)
    return acc

print(foldr(lambda x, acc: x + acc, 0, [1, 2, 3]))
print(foldr(lambda x, acc: 1 + acc, 0, [1, 2, 3]))
print(foldr_loop(lambda x, acc: x * acc, 1, [1, 2, 3, 4]))
print(foldr(lambda x, acc: f"({x} + {acc})", "0", [1, 2, 3]))   # show the shape
```

Notice the argument order of `f`: **element first, accumulated result second**,
`f(x, acc)`. That matches Haskell's `foldr`.

There is a beautiful way to picture `foldr`. Build the list from lesson 1's pairs, writing the
pair-maker as `:` and the empty list as `[]`. Then `foldr(f, z, xs)` **replaces every `:` by
`f` and the `[]` by `z`**, leaving the structure otherwise alone:

```text
   list [1, 2, 3]            foldr(f, z, [1, 2, 3])

        :                            f
       / \                          / \
      1   :                        1   f
         / \                          / \
        2   :                        2   f
           / \                          / \
          3   []                       3   z
```

Seen this way, many list functions are folds with the right replacements. Replacing `:` by
`:` and `[]` by `[]` copies the list; replacing `:` by "apply `g` to the head, then `:`" is
`map g`:

:::example map, filter and append as folds
**Problem.** Write `map`, `filter` and list concatenation using only `foldr`, and trace one of
them.

**Plan.** Each must rebuild a list, so the starting value is a list and `f` puts something on
the front of the accumulated list. For `map` it puts `g(x)`; for `filter` it puts `x` only if
`p(x)`; for concatenation `xs ++ ys`, fold over `xs` starting from `ys` instead of `[]`.

**Solution.**

```python run
def foldr(f, z, xs):
    acc = z
    for x in reversed(xs):
        acc = f(x, acc)
    return acc

def fmap(g, xs):
    return foldr(lambda x, acc: [g(x)] + acc, [], xs)

def ffilter(p, xs):
    return foldr(lambda x, acc: [x] + acc if p(x) else acc, [], xs)

def append(xs, ys):
    return foldr(lambda x, acc: [x] + acc, ys, xs)

print(fmap(lambda n: n * n, [1, 2, 3]))
print(ffilter(lambda n: n % 2, [1, 2, 3, 4, 5]))
print(append([1, 2], [3, 4]))
```

Trace `ffilter(odd, [1, 2, 3])`, working from the right as `foldr` does:

1. Start: `acc = []`.
2. `x = 3`: odd, so `acc = [3] + [] = [3]`.
3. `x = 2`: even, so `acc` stays `[3]`.
4. `x = 1`: odd, so `acc = [1] + [3] = [1, 3]`.

**Check.** The results are `[1, 4, 9]`, `[1, 3, 5]` and `[1, 2, 3, 4]`. The general lesson:
whenever a function is structurally recursive on a list, it can be written as a `foldr`, and
Graham Hutton's paper *A tutorial on the universality and expressiveness of fold* makes that
precise.
:::

## `foldl`, `reduce` and accumulators

The loops at the start of the lesson walk the list from the left, combining the
accumulator with each element as they go. That is the other fold, **fold from the left**:

$$
\text{foldl}(f, z, [x_1, \ldots, x_n]) = f(\ldots f(f(z, x_1), x_2)\ldots, x_n)
$$

Here `f` takes the **accumulator first and the element second**, `f(acc, x)`. Python's
standard library provides this as `functools.reduce(f, xs, z)` (note: the list comes before
the starting value).

```python run
from functools import reduce

def foldl(f, z, xs):
    acc = z
    for x in xs:
        acc = f(acc, x)
    return acc

print(foldl(lambda acc, x: acc + x, 0, [1, 2, 3]))
print(reduce(lambda acc, x: acc + x, [1, 2, 3], 0))
print(foldl(lambda acc, x: f"({acc} + {x})", "0", [1, 2, 3]))   # show the shape
```

The two folds bracket differently:

```text
foldr:   1 + (2 + (3 + 0))          foldl:   ((0 + 1) + 2) + 3
```

For `+` that makes no difference to the answer, but try subtraction:

```python run
from functools import reduce

xs = [1, 2, 3]
right = 1 - (2 - (3 - 0))
left = ((0 - 1) - 2) - 3
print("foldr (-) 0:", right)
print("foldl (-) 0:", left, "=", reduce(lambda acc, x: acc - x, xs, 0))

# Reversing a list is a natural foldl: put each element in front of what you have so far.
print(reduce(lambda acc, x: [x] + acc, [1, 2, 3, 4], []))
```

When do the two folds agree? When the operation is **associative**, $(a \oplus b) \oplus c =
a \oplus (b \oplus c)$, and the starting value is an **identity** for it, $z \oplus a = a
\oplus z = a$. An associative operation with an identity element is called a **monoid**:
$(+, 0)$, $(\times, 1)$, (string concatenation, `""`), (`max`, $-\infty$), (`and`, `True`) are
all monoids. Monoids matter far beyond this: because the bracketing does not matter, a
monoidal fold can be split into chunks, folded on many machines in parallel, and the chunk
results combined. That is exactly how big-data "reduce" steps work.

| | `foldr(f, z, xs)` | `foldl(f, z, xs)` / `reduce(f, xs, z)` |
|---|---|---|
| Bracketing | $x_1 \oplus (x_2 \oplus (\ldots \oplus z))$ | $((z \oplus x_1) \oplus x_2) \oplus \ldots$ |
| Order of `f`'s arguments | `f(element, acc)` | `f(acc, element)` |
| Natural for | rebuilding lists in order (`map`, `filter`) | running totals, reversing |
| As a loop | walks from the right | walks from the left |

## Recursion depth and tail calls

The recursive `foldr` makes one nested call per element, and Python keeps every unfinished
call on its **call stack** until the end. Python limits the stack depth (usually to about
1000 frames), so recursive list functions fail on long lists:

```python run
def total(xs):
    return 0 if not xs else xs[0] + total(xs[1:])

try:
    print(total(list(range(200))))
    print(total(list(range(100_000))))
except RecursionError as e:
    print("RecursionError:", e)
```

The left fold does not have this problem in its loop form, because the accumulator carries
everything forward. The recursive way to write it is:

```python run
def total_acc(xs, acc=0):
    if not xs:
        return acc
    return total_acc(xs[1:], acc + xs[0])   # nothing left to do after this call

print(total_acc([1, 2, 3, 4]))
```

A call that is the very last thing a function does, like `total_acc` calling itself, is a
**tail call**, and a function whose recursive calls are all tail calls is **tail-recursive**.
Many functional languages (Scheme, OCaml, Haskell in effect) run tail calls without growing the
stack, so tail recursion is as cheap as a loop there. Python deliberately does not, so in
Python the rule is: **think recursively, then write a loop or use `reduce`** when the input may
be long.

:::aside Folds in a lazy language
Haskell evaluates lazily (lesson 4), which turns the trade-off around. `foldr` can work on
**infinite** lists when `f` does not always need its second argument: `foldr (\x acc -> x > 10
|| acc) False [1..]` answers `True`, because `||` stops as soon as its left side is true. The
lazy `foldl`, meanwhile, builds a huge chain of unevaluated additions before doing any of them,
which is why Haskell programmers use the strict version `foldl'` (from `Data.List`) for sums
over long lists.
:::

## Folds you already use, and scans

Many Python built-ins are folds with a fixed operation:

| Built-in | Fold it performs |
|---|---|
| `sum(xs)` | `foldl(+, 0, xs)` |
| `math.prod(xs)` | `foldl(*, 1, xs)` |
| `max(xs)`, `min(xs)` | `foldl(max, first element, rest)` |
| `all(xs)`, `any(xs)` | `foldl(and, True, xs)`, `foldl(or, False, xs)` (stopping early) |
| `"".join(words)` | `foldl(+, "", words)` (but in linear time) |
| `len(xs)` | `foldl(lambda acc, _: acc + 1, 0, xs)` |

A **scan** is a fold that reports every intermediate accumulator, not just the last one.
Python's `itertools.accumulate` is a left scan (Haskell calls it `scanl`):

```python run
from itertools import accumulate
import operator

deposits = [100, -30, 50, -200, 80]
print("running balance:", list(accumulate(deposits)))
print("running maximum:", list(accumulate([3, 1, 4, 1, 5, 9, 2], max)))
print("factorials:", list(accumulate(range(1, 8), operator.mul)))
```

The last value of a scan is always the fold's result.

## Unfolds: the opposite of a fold

A fold *consumes* a list to produce a value. An **unfold** does the reverse: it *produces* a
list from a starting value, called a **seed**. You give it a step function that, from the
current seed, either says "stop" or returns the next element and the next seed:

```python run
def unfold(step, seed):
    out = []
    while True:
        result = step(seed)
        if result is None:          # stop
            return out
        value, seed = result
        out.append(value)

countdown = unfold(lambda n: None if n == 0 else (n, n - 1), 5)
print(countdown)

# Fibonacci numbers below 100: the seed is the pair of the last two numbers.
fibs = unfold(lambda ab: None if ab[0] >= 100 else (ab[0], (ab[1], ab[0] + ab[1])), (0, 1))
print(fibs)
```

Haskell's library calls this `unfoldr`, with `Nothing` meaning stop and `Just (value, seed)`
meaning continue. An unfold followed by a fold is a common and pleasing pattern: unfold to get
the pieces, fold to combine them. Factorial is `product(unfold(countdown))`.

:::example Digit sums: an unfold then a fold
**Problem.** The **digital root** of a number is what you get by summing its decimal digits
repeatedly until one digit remains: $9875 \to 9+8+7+5 = 29 \to 2+9 = 11 \to 1+1 = 2$. Write it
with an unfold and a fold.

**Plan.** The digits of $n$ come from repeatedly taking $n \bmod 10$ and continuing with
$n \,//\, 10$: an unfold whose seed is the remaining number. Summing them is a fold. Repeating
"sum the digits" until a single digit remains is an unfold too, of the sequence of sums,
whose last element is the answer.

**Solution.**

1. `digits(n)`: unfold with step `n -> None if n == 0 else (n % 10, n // 10)`. This yields the
   digits from least to most significant; for summing, the order does not matter.
2. `digit_sum(n)`: `reduce(add, digits(n), 0)`.
3. `digital_root(n)`: unfold the chain $n, \text{digit\_sum}(n), \ldots$ while the number has
   more than one digit, then take the last.

```python run
from functools import reduce
import operator

def unfold(step, seed):
    out = []
    while (r := step(seed)) is not None:
        value, seed = r
        out.append(value)
    return out

def digits(n):
    return unfold(lambda m: None if m == 0 else (m % 10, m // 10), n)

def digit_sum(n):
    return reduce(operator.add, digits(n), 0)

def digital_root(n):
    chain = unfold(lambda m: None if m is None else
                   (m, digit_sum(m) if m >= 10 else None), n)
    return chain[-1]

print(digits(9875), digit_sum(9875))
print(unfold(lambda m: None if m is None else (m, digit_sum(m) if m >= 10 else None), 9875))
print(digital_root(9875))
print(all(digital_root(n) == 1 + (n - 1) % 9 for n in range(1, 2000)))
```

**Check.** The chain is `[9875, 29, 11, 2]`, so the root is 2, as computed by hand. The last line
checks the classic shortcut, digital root $= 1 + (n-1) \bmod 9$, for every $n$ below 2000. (The
`:=` "walrus" operator assigns inside an expression; it just shortens the loop.)
:::

## Beyond lists: folding trees

Everything above works for any data type built from a few kinds of node. Take a binary
tree: it is **either** empty, **or** a node with a left subtree, a value and a right subtree. In
Python we can use `None` for empty and a tuple `(left, value, right)` for a node. A
structurally recursive function on trees has one case per form, and recurses on both subtrees:

```python run
#        5
#       / \
#      3   8
#     /   / \
#    1   7   9
tree = (((None, 1, None), 3, None), 5, ((None, 7, None), 8, (None, 9, None)))

def size(t):
    if t is None:
        return 0
    left, v, right = t
    return size(left) + 1 + size(right)

def total(t):
    if t is None:
        return 0
    left, v, right = t
    return total(left) + v + total(right)

print(size(tree), total(tree))
```

Same skeleton again. Abstracting it gives the **fold for trees**: replace the empty tree by a
value `z` and every node by a three-argument function `node(left_result, value,
right_result)`:

```python run
tree = (((None, 1, None), 3, None), 5, ((None, 7, None), 8, (None, 9, None)))

def fold_tree(node, z, t):
    if t is None:
        return z
    left, v, right = t
    return node(fold_tree(node, z, left), v, fold_tree(node, z, right))

size = lambda t: fold_tree(lambda l, v, r: l + 1 + r, 0, t)
total = lambda t: fold_tree(lambda l, v, r: l + v + r, 0, t)
height = lambda t: fold_tree(lambda l, v, r: 1 + max(l, r), 0, t)
in_order = lambda t: fold_tree(lambda l, v, r: l + [v] + r, [], t)

print(size(tree), total(tree), height(tree), in_order(tree))
```

Because the tree is a search tree (smaller values left, larger right), the in-order list comes
out sorted: `[1, 3, 5, 7, 8, 9]`.

This "fold for every data type" is a **recursion scheme**: a reusable pattern of recursion,
written once, which you then fill in with the parts specific to your problem. The fold is
formally called a **catamorphism** (from Greek *kata*, "downwards"), the unfold an
**anamorphism** ("upwards"), and an unfold followed by a fold a **hylomorphism**. These names
come from a famous 1991 paper by Erik Meijer, Maarten Fokkinga and Ross Paterson, *Functional
Programming with Bananas, Lenses, Envelopes and Barbed Wire*. You do not need the Greek, but the
idea is worth keeping: recursion over a data structure is rarely ad hoc. Learn the shape of the
data, and the shape of the recursion follows. You will use exactly this to evaluate and
simplify expression trees in this module's project.

:::warning Common mistakes
1. **Swapping `f`'s arguments.** `foldr` calls `f(element, acc)` but `foldl` and `reduce` call
   `f(acc, element)`. Writing `reduce(lambda x, acc: ...)` gives nonsense for
   non-symmetric operations.
2. **`reduce` without a starting value.** `reduce(f, [])` raises `TypeError`, and with no start
   the first element becomes the accumulator, which is wrong if the accumulator has a
   different type (a count, a list). Always pass the third argument unless you are sure.
3. **Assuming `foldr` and `foldl` agree.** They do only for monoids; for subtraction, division,
   list building or string building they differ.
4. **Forgetting the base case or making the input no smaller.** Structural recursion must
   recurse on a *part* of the input, or it never stops.
5. **Deep recursion in Python.** A recursive fold over 100,000 elements crashes with
   `RecursionError`. Use the loop forms or `reduce`.
6. **Quadratic list building.** `[x] + acc` copies `acc` every time, so building an $n$-element
   list this way costs $O(n^2)$. That is fine for learning; in production Python, append to a
   list or use a comprehension.
:::

:::quiz Quick check
- q: "What does `reduce(lambda acc, x: acc * 10 + x, [4, 0, 2], 0)` return?"
  options: ["`402`", "`204`", "`6`", "`40`"]
  answer: A
  solution: |
    1. `reduce` is a left fold: start with `acc = 0`.
    2. `x = 4`: `acc = 0 * 10 + 4 = 4`.
    3. `x = 0`: `acc = 4 * 10 + 0 = 40`.
    4. `x = 2`: `acc = 40 * 10 + 2 = 402`.
    5. The answer is **402**. B is what a right fold of the same digits would give; C is the plain sum; D stops one step early.
- q: "Which pairs (operation, starting value) are monoids, so that `foldl` and `foldr` always agree? Select all that apply."
  type: multi
  options: ["`(+, 0)` on numbers", "`(-, 0)` on numbers", "`(max, -inf)` on numbers", "string concatenation with `\"\"`", "`(/, 1)` on numbers"]
  answer: [A, C, D]
  solution: |
    1. Addition is associative with identity 0: A is a monoid.
    2. Subtraction is not associative: `(1 - 2) - 3 = -4` but `1 - (2 - 3) = 2`, so B is not.
    3. `max` is associative and `max(-inf, a) = a`: C is a monoid.
    4. Concatenation is associative and `"" + s = s + "" = s`: D is a monoid.
    5. Division is not associative, so E is not. The answer is **A, C and D**.
- q: "What does `foldr(lambda x, acc: acc + [x], [], [1, 2, 3])` return, with `foldr` as defined in the lesson?"
  options: ["`[1, 2, 3]`", "`[3, 2, 1]`", "`[[1], [2], [3]]`", "`6`"]
  answer: B
  solution: |
    1. `foldr` processes from the right: start with `acc = []`.
    2. `x = 3`: `acc = [] + [3] = [3]`.
    3. `x = 2`: `acc = [3] + [2] = [3, 2]`.
    4. `x = 1`: `acc = [3, 2] + [1] = [3, 2, 1]`.
    5. So it returns **`[3, 2, 1]`**: appending at the end while folding from the right reverses the list. A would need `[x] + acc`.
- q: "Why does the recursive `total(xs) = xs[0] + total(xs[1:])` fail on a list of 100,000 numbers in Python, while `reduce(operator.add, xs, 0)` works?"
  options: ["Integers overflow after 1000 additions", "Each recursive call waits for the next, so the call stack grows with the list and exceeds Python's recursion limit; `reduce` is a loop", "`reduce` uses parallel threads", "Slicing is not allowed on long lists"]
  answer: B
  solution: |
    1. `xs[0] + total(xs[1:])` cannot add until the inner call returns, so 100,000 calls are pending at once.
    2. Python stops at its recursion limit (about 1000) with `RecursionError`.
    3. `reduce` keeps one accumulator in a loop, using constant stack space: **B**.
    4. Python integers never overflow (A), `reduce` is single-threaded (C), and slicing long lists is allowed, just slow (D).
:::

## Exercises

:::exercise [easy] foldl by hand
Write `foldl(f, z, xs)` with a loop (`f` takes the accumulator first). Then use it, not `sum`
or `len`, to write `product(xs)` and `count_true(bools)` (the number of `True` values).

```python starter
def foldl(f, z, xs):
    pass

def product(xs):
    pass

def count_true(bools):
    pass
```

```python tests
assert foldl(lambda acc, x: acc - x, 0, [1, 2, 3]) == -6, "((0-1)-2)-3"
assert foldl(lambda acc, x: acc + x, "", ["a", "b", "c"]) == "abc"
assert product([2, 3, 4]) == 24
assert product([]) == 1, "the empty product is 1"
assert count_true([True, False, True, True]) == 3
assert count_true([]) == 0
```

:::solution
```python
def foldl(f, z, xs):
    acc = z
    for x in xs:
        acc = f(acc, x)
    return acc

def product(xs):
    return foldl(lambda acc, x: acc * x, 1, xs)

def count_true(bools):
    return foldl(lambda acc, b: acc + 1 if b else acc, 0, bools)
```
The starting value must be the identity for the operation: 1 for multiplication, so the empty
product is 1 (just as the empty sum is 0). `count_true` uses a counter as the accumulator, so
the accumulator's type (a number) differs from the elements' type (booleans): perfectly fine
for a fold.
:::
:::

:::exercise [easy] One-line reduces
Using `functools.reduce` with an explicit starting value, write `digits_to_int(ds)` (so
`[4, 0, 2]` gives `402`), `flatten(lists)` (one level, so `[[1, 2], [], [3]]` gives
`[1, 2, 3]`), and `compose_all(fs)` returning the right-to-left composition of a list of
functions (the identity for an empty list).

```python starter
from functools import reduce

def digits_to_int(ds):
    pass

def flatten(lists):
    pass

def compose_all(fs):
    pass
```

```python tests
assert digits_to_int([4, 0, 2]) == 402
assert digits_to_int([]) == 0
assert flatten([[1, 2], [], [3]]) == [1, 2, 3]
assert flatten([]) == []
inc = lambda x: x + 1
dbl = lambda x: x * 2
assert compose_all([inc, dbl])(5) == 11, "dbl runs first"
assert compose_all([])(7) == 7, "identity"
assert compose_all([str, inc, inc])(1) == "3"
```

:::solution
```python
from functools import reduce

def digits_to_int(ds):
    return reduce(lambda acc, d: acc * 10 + d, ds, 0)

def flatten(lists):
    return reduce(lambda acc, xs: acc + xs, lists, [])

def compose_all(fs):
    return reduce(lambda acc, f: (lambda x: acc(f(x))), fs, lambda x: x)
```
Each is a left fold whose starting value is the identity for its operation: 0 for "shift and
add a digit", `[]` for concatenation, and the identity function for composition. In
`compose_all` the accumulator is itself a function; each step wraps it so the new function
`f` runs *before* everything accumulated so far, giving `f1(f2(...(fn(x))))`. Functions are
values, so they can be accumulated like anything else.
:::
:::

:::exercise [medium] Everything is a foldr
Write `foldr(f, z, xs)` **without recursion** (so it works on long lists; `f` takes the
element first). Then write `my_map(g, xs)`, `my_filter(p, xs)` and `my_any(p, xs)` as single
calls to your `foldr`.

```python starter
def foldr(f, z, xs):
    pass

def my_map(g, xs):
    pass

def my_filter(p, xs):
    pass

def my_any(p, xs):
    pass
```

```python tests
assert foldr(lambda x, acc: x - acc, 0, [1, 2, 3]) == 2, "1 - (2 - (3 - 0))"
assert foldr(lambda x, acc: [x] + acc, [], [1, 2, 3]) == [1, 2, 3]
assert my_map(lambda n: n + 1, [1, 2, 3]) == [2, 3, 4]
assert my_filter(lambda n: n > 1, [3, 1, 2]) == [3, 2]
assert my_any(lambda n: n > 2, [1, 5]) is True
assert my_any(lambda n: n > 9, [1, 5]) is False
assert my_any(lambda n: True, []) is False
assert foldr(lambda x, acc: acc + 1, 0, list(range(20000))) == 20000, "no recursion limit"
```

:::hint
Walk the list backwards with `reversed`. For `my_any`, the accumulator is a boolean: the
answer for the rest of the list.
:::

:::solution
```python
def foldr(f, z, xs):
    acc = z
    for x in reversed(xs):
        acc = f(x, acc)
    return acc

def my_map(g, xs):
    return foldr(lambda x, acc: [g(x)] + acc, [], xs)

def my_filter(p, xs):
    return foldr(lambda x, acc: [x] + acc if p(x) else acc, [], xs)

def my_any(p, xs):
    return foldr(lambda x, acc: p(x) or acc, False, xs)
```
Walking from the right computes the innermost bracket first, which is what `foldr` means. For
`my_any`, `p(x) or acc` says "true if this element passes or any later one did"; with `False`
for the empty list, because no element of an empty list passes. (`p(x) or acc` returns `p(x)`
itself when it is true, so with a predicate that returns real booleans the result is a real
`bool`.)
:::
:::

:::exercise [medium] Unfolding numbers
Write `unfold(step, seed)` (as in the lesson: `step` returns `None` to stop or a pair
`(value, next_seed)`). Use it to write `to_base(n, b)`, the list of base-`b` digits of `n`,
most significant first (`to_base(0, b)` is `[0]`), and `collatz(n)`, the sequence that starts
at `n` and goes to `n // 2` if `n` is even and `3n + 1` if odd, ending with 1.

```python starter
def unfold(step, seed):
    pass

def to_base(n, b):
    pass

def collatz(n):
    pass
```

```python tests
assert unfold(lambda k: None if k > 3 else (k * k, k + 1), 1) == [1, 4, 9]
assert to_base(10, 2) == [1, 0, 1, 0]
assert to_base(255, 16) == [15, 15]
assert to_base(0, 7) == [0]
assert to_base(7, 10) == [7]
assert collatz(6) == [6, 3, 10, 5, 16, 8, 4, 2, 1]
assert collatz(1) == [1]
assert len(collatz(27)) == 112, "27 takes 111 steps to reach 1"
```

:::hint
`to_base`: unfold the least significant digits first (`n % b`, then continue with `n // b`)
and reverse the result. `collatz`: the seed can be the next number to output, with a special
value (such as `None` or `0`) meaning "1 has been output, stop".
:::

:::solution
```python
def unfold(step, seed):
    out = []
    while True:
        r = step(seed)
        if r is None:
            return out
        value, seed = r
        out.append(value)

def to_base(n, b):
    if n == 0:
        return [0]
    return unfold(lambda m: None if m == 0 else (m % b, m // b), n)[::-1]

def collatz(n):
    def step(m):
        if m == 0:
            return None
        nxt = 0 if m == 1 else (m // 2 if m % 2 == 0 else 3 * m + 1)
        return m, nxt
    return unfold(step, n)
```
Both are "produce one piece, continue with a smaller or different seed". `to_base` naturally
produces digits backwards, so we reverse at the end. In `collatz` the seed 0 can never occur in
a real sequence, so it works as a "finished" marker: after outputting 1 the next seed is 0, and
the step for 0 says stop. Nobody has proved that `collatz` stops for every starting number (the
Collatz conjecture), though it has been checked by computer for an enormous range.
:::
:::

:::exercise [hard] A fold for trees
Trees are `None` (empty) or `(left, value, right)`. Write `fold_tree(node, z, t)` as in the
lesson, then, **using only `fold_tree`** (no other recursion), write `height(t)`,
`tree_max(t)` (the largest value, or `None` for an empty tree), `mirror(t)` (swap left and
right everywhere) and `paths(t)`, the number of root-to-empty-subtree paths (an empty tree has
1 such path; every node adds the paths of its two subtrees).

```python starter
def fold_tree(node, z, t):
    pass

def height(t):
    pass

def tree_max(t):
    pass

def mirror(t):
    pass

def paths(t):
    pass
```

```python tests
leaf = lambda v: (None, v, None)
t = ((leaf(1), 3, None), 5, (leaf(7), 8, leaf(9)))
assert height(t) == 3 and height(None) == 0 and height(leaf(4)) == 1
assert tree_max(t) == 9 and tree_max(None) is None
assert tree_max(((leaf(50), 3, None), 5, None)) == 50, "the maximum may be anywhere"
assert mirror(t) == ((leaf(9), 8, leaf(7)), 5, (None, 3, leaf(1)))
assert mirror(mirror(t)) == t
assert mirror(None) is None
assert paths(None) == 1 and paths(leaf(1)) == 2 and paths(t) == 7
```

:::hint
For `tree_max`, the results from the subtrees may be `None`; collect the non-`None`
candidates among `l`, `v` and `r` and take their `max`. For `mirror`, the node function
receives the already-mirrored subtrees and just rebuilds a node with them in swapped
positions. `paths` is like `size` with a different starting value and node function.
:::

:::solution
```python
def fold_tree(node, z, t):
    if t is None:
        return z
    left, v, right = t
    return node(fold_tree(node, z, left), v, fold_tree(node, z, right))

def height(t):
    return fold_tree(lambda l, v, r: 1 + max(l, r), 0, t)

def tree_max(t):
    return fold_tree(lambda l, v, r: max(x for x in (l, v, r) if x is not None), None, t)

def mirror(t):
    return fold_tree(lambda l, v, r: (r, v, l), None, t)

def paths(t):
    return fold_tree(lambda l, v, r: l + r, 1, t)
```
Each function is just "what replaces the empty tree" and "what replaces a node". For `mirror`,
replacing the empty tree with `None` and each node with a node whose children are swapped
rebuilds the tree as its mirror image. Note that `mirror` folds into a *tree*: a fold's result can be any
type, including the type being folded. `paths` counts the empty subtrees: a tree with $n$ nodes
always has $n + 1$ of them, so `paths(t) == size(t) + 1`, a nice fact to check.
:::
:::

:::exercise [hard] Run-length encoding with folds
**Run-length encoding** compresses runs of equal items: `"aaabccdddd"` becomes
`[("a", 3), ("b", 1), ("c", 2), ("d", 4)]`. Write `encode(s)` as a single `foldr` (use your own
non-recursive `foldr`), and `decode(pairs)` as a single `functools.reduce`. Neither may mutate
anything it did not create in the same step.

```python starter
from functools import reduce

def foldr(f, z, xs):
    acc = z
    for x in reversed(xs):
        acc = f(x, acc)
    return acc

def encode(s):
    pass

def decode(pairs):
    pass
```

```python tests
assert encode("aaabccdddd") == [("a", 3), ("b", 1), ("c", 2), ("d", 4)]
assert encode("") == []
assert encode("x") == [("x", 1)]
assert encode("abab") == [("a", 1), ("b", 1), ("a", 1), ("b", 1)]
assert encode([1, 1, 2]) == [(1, 2), (2, 1)], "should work on lists too"
assert decode([("a", 3), ("b", 1)]) == "aaab"
assert decode([]) == ""
for s in ["", "z", "hello", "mississippi", "aaaaaaaaaab"]:
    assert decode(encode(s)) == s, f"round trip failed for {s!r}"
```

:::hint
Folding from the right, `acc` is the encoding of the **rest** of the string. If `acc` starts
with a run of the same character `x`, the new encoding is that run with its count increased by
one, followed by the rest of `acc`; otherwise it is `(x, 1)` in front of `acc`. Build new lists
with `+` and slices instead of changing `acc`.
:::

:::solution
```python
from functools import reduce

def foldr(f, z, xs):
    acc = z
    for x in reversed(xs):
        acc = f(x, acc)
    return acc

def encode(s):
    def step(x, acc):
        if acc and acc[0][0] == x:
            return [(x, acc[0][1] + 1)] + acc[1:]
        return [(x, 1)] + acc
    return foldr(step, [], list(s))

def decode(pairs):
    return reduce(lambda acc, pair: acc + pair[0] * pair[1], pairs, "")
```
Folding from the right means each step only has to look at the **first** run of what has
already been encoded, which sits right next to the current character. That is why `foldr` is
the natural choice: a left fold would have to look at the *last* run instead, which is just as
possible but less direct. `decode` is a left fold with the empty string as the identity for
concatenation, and `x * n` repeats a string `n` times. The round-trip test, `decode(encode(s))
== s` for many `s`, is a **property** test; in the project you will test your simplifier the
same way.
:::
:::

:::summary
- A list is either empty or a head followed by a tail; **structurally recursive** functions have one case for each and recurse on the tail.
- **`foldr(f, z, xs)`** computes $f(x_1, f(x_2, \ldots f(x_n, z)))$: it replaces each list constructor by `f` and the empty list by `z`. `map`, `filter`, `any`, append and most list functions are `foldr`s.
- **`foldl(f, z, xs)`**, Python's `functools.reduce(f, xs, z)`, computes $f(\ldots f(f(z, x_1), x_2)\ldots)$ with an **accumulator**. The two folds agree for **monoids**: associative operations with an identity.
- Recursive folds grow the call stack; Python does not optimise **tail calls**, so use loops or `reduce` for long inputs.
- Built-ins like `sum`, `max`, `all` and `"".join` are folds; a **scan** (`itertools.accumulate`) keeps every intermediate result.
- An **unfold** builds a list from a seed; an unfold followed by a fold is a common, clean pattern.
- Every recursive data type has its own fold, for example `fold_tree` for binary trees. Such reusable patterns of recursion are called **recursion schemes** (catamorphism = fold, anamorphism = unfold).
:::
