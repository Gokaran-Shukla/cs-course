---
title: "Property-based testing"
minutes: 85
objectives:
  - "Express what code should do as properties that hold for every input, using round trips, invariants, oracles, idempotence and metamorphic relations"
  - "Build random input generators from small combinable pieces, and make runs reproducible with seeds"
  - "Write a property-based test runner by hand, including shrinking to a minimal counterexample"
  - "Test a stateful object against a simple model with random sequences of operations"
---

Here is a tiny compression scheme called **run-length encoding**: `"aaabcc"` becomes
`"3a1b2c"`, three `a`s, one `b`, two `c`s. A student writes `encode` and `decode`, then tests
them carefully: the empty string, one character, `"aaabcc"`, `"abab"`, `"aaaa"`. All five
pass. The code still has a bug that corrupts data, and none of the hand-picked examples could
have found it, because the student did not think of the input that triggers it. Nobody
does; that is what makes it a bug. Suppose instead the test said: *for every string `s`,
`decode(encode(s)) == s`*, and the computer tried hundreds of strings, then cut the first
failure down to the smallest one that still fails. In a fraction of a second it would report:
`'aaaaaaaaaa'`. Ten `a`s become `"10a"`, and `decode` reads that as one `1` followed by the
character `0`. This lesson builds that machine from scratch.

## From examples to properties

An **example-based test** checks one input against one expected output that you worked out:
`assert encode("aaabcc") == "3a1b2c"`. A **property** is a statement that should be true for
*every* valid input, such as `decode(encode(s)) == s`. **Property-based testing** checks a
property on many generated inputs and, when it finds a failure, reports a small
**counterexample**: an input for which the property is false.

The idea comes from **QuickCheck**, a Haskell library by Koen Claessen and John Hughes (2000).
In Python the standard tool is **Hypothesis**, by David MacIver. In se-170 you met test cases
as typical, boundary, edge and error cases; property-based testing generates hundreds of them
for you, including combinations you would never think to write.

The two styles work together. Examples pin down specific behaviour that is easy to state
("`"aaabcc"` encodes to `"3a1b2c"`"). Properties describe behaviour across the whole input
space and are relentless at finding the corner you forgot. Here is the student's code checked
against the round-trip property on a few hundred random strings, written in plain Python:

```python run
import random

def encode(s):
    out, i = [], 0
    while i < len(s):
        j = i
        while j < len(s) and s[j] == s[i]:
            j += 1
        out.append(f"{j - i}{s[i]}")
        i = j
    return "".join(out)

def decode(code):
    return "".join(code[i + 1] * int(code[i]) for i in range(0, len(code), 2))

for example in ["", "x", "aaabcc", "abab", "aaaa"]:            # the student's tests
    assert decode(encode(example)) == example
print("five examples pass")

rng = random.Random(1)
for run in range(300):
    s = "".join(rng.choice("ab") for _ in range(rng.randint(0, 20)))
    try:
        ok = decode(encode(s)) == s
    except Exception:
        ok = False
    if not ok:
        print(f"run {run + 1}: property fails for {s!r} (encoded as {encode(s)!r})")
        break
```

It finds a failure, but look at it: a long, messy string. You can see the bug in it only after
some staring. The rest of the lesson fixes that, and makes the approach reusable.

## Generators: describing the inputs

A **generator** (in Hypothesis, a **strategy**) is a recipe for producing random inputs of
some kind. The simplest design is a function that takes a random number generator and returns
one value. Passing the random number generator in, instead of calling `random.randint`
directly, is dependency injection from lesson 2: with `random.Random(seed)` the same seed
always produces the same inputs, so every failure can be **reproduced**.

Generators **compose**: a generator of lists is built from a generator of its elements, so a
few small pieces describe an enormous range of inputs.

```python run
import random

def integers(lo, hi):
    return lambda rng: rng.randint(lo, hi)

def text(alphabet, max_size=20):
    return lambda rng: "".join(rng.choice(alphabet) for _ in range(rng.randint(0, max_size)))

def lists(element, max_size=10):
    return lambda rng: [element(rng) for _ in range(rng.randint(0, max_size))]

def pairs(first, second):
    return lambda rng: (first(rng), second(rng))

rng = random.Random(7)
small_ints = integers(-5, 5)
print("ints:   ", [small_ints(rng) for _ in range(8)])
print("text:   ", [text("abc", 6)(rng) for _ in range(4)])
print("lists:  ", lists(small_ints, 4)(rng), lists(small_ints, 4)(rng))
print("nested: ", lists(lists(integers(0, 9), 3), 3)(rng))
print("pairs:  ", pairs(text("xy", 3), integers(1, 3))(rng))

again = random.Random(7)
print("same seed, same first value:", small_ints(again))
```

Choosing generators well matters as much as choosing properties. A good generator produces
**small values often** (most bugs show up on small inputs, and small inputs are fast), covers
the **edge cases** (empty lists, zero, negative numbers, repeated items), and occasionally
produces **big or unusual** ones. Hypothesis deliberately weights its strategies towards
boundaries such as 0, -1, the empty string and very large integers. A generator that draws
uniformly from `-10**9` to `10**9` will almost never produce 0 or a repeated value, and so
will miss every bug that needs one.

## Shrinking: from a messy failure to a minimal one

Random counterexamples are big and noisy. **Shrinking** turns one into a *minimal*
counterexample: one where every smaller candidate passes. The algorithm is simple and greedy.

1. From the failing value, produce a list of **simpler candidates**: for a list, the same list
   with one element removed, or with one element itself shrunk; for an integer, `0`, half of
   it, or one step closer to 0; for a string, one character removed or replaced by a simpler
   one.
2. Try each candidate. As soon as one **still fails**, move to it and start again from step 1.
3. When no candidate fails, stop: you have a counterexample that cannot be simplified in any
   single step.

Every candidate is strictly simpler than the value it came from, so the process always ends.
Here is a complete property-based tester with shrinking, about forty lines:

```python run
import random

def integers(lo, hi):
    return lambda rng: rng.randint(lo, hi)

def text(alphabet, max_size=20):
    return lambda rng: "".join(rng.choice(alphabet) for _ in range(rng.randint(0, max_size)))

def lists(element, max_size=10):
    return lambda rng: [element(rng) for _ in range(rng.randint(0, max_size))]

def holds(prop, x):
    """True if the property holds for x; an exception counts as a failure."""
    try:
        return bool(prop(x))
    except Exception:
        return False

def shrinks(x):
    """Yield values that are one step simpler than x."""
    if isinstance(x, int) and x != 0:
        yield 0
        yield int(x / 2)                       # halve towards 0
        yield x - 1 if x > 0 else x + 1        # one step towards 0
    elif isinstance(x, str):
        for i in range(len(x)):
            yield x[:i] + x[i + 1:]            # drop one character
        for i, c in enumerate(x):
            if c != x[0]:
                yield x[:i] + x[0] + x[i + 1:] # make it more like the first character
    elif isinstance(x, list):
        for i in range(len(x)):
            yield x[:i] + x[i + 1:]            # drop one element
        for i, item in enumerate(x):
            for smaller in shrinks(item):
                yield x[:i] + [smaller] + x[i + 1:]

def shrink(x, prop):
    steps = 0
    while True:
        for candidate in shrinks(x):
            if not holds(prop, candidate):
                x, steps = candidate, steps + 1
                break
        else:
            return x, steps

def for_all(gen, prop, runs=300, seed=1):
    rng = random.Random(seed)
    for i in range(runs):
        x = gen(rng)
        if not holds(prop, x):
            small, steps = shrink(x, prop)
            print(f"FAILED after {i + 1} runs (seed {seed})")
            print(f"  original counterexample: {x!r}")
            print(f"  shrunk in {steps} steps to: {small!r}")
            return small
    print(f"OK, passed {runs} runs")
    return None

# --- the run-length code under test ---
def encode(s):
    out, i = [], 0
    while i < len(s):
        j = i
        while j < len(s) and s[j] == s[i]:
            j += 1
        out.append(f"{j - i}{s[i]}")
        i = j
    return "".join(out)

def decode(code):
    return "".join(code[i + 1] * int(code[i]) for i in range(0, len(code), 2))

for_all(text("ab"), lambda s: decode(encode(s)) == s)
for_all(lists(integers(-50, 50)), lambda xs: sorted(sorted(xs)) == sorted(xs))
```

The first call reports a messy original and the shrunk counterexample `'bbbbbbbbbb'`: ten
copies of one character, the smallest input that breaks the code. Now the bug is obvious. The
second property (sorting twice is the same as sorting once) passes.

:::note How real libraries shrink
Our shrinker works on the *value*, so it can produce candidates the generator never would: an
`integers(1, 100)` generator might fail on 37, and our shrinker would then try 0, which is
outside its range. Hypothesis avoids this by recording the random choices the generator made
and shrinking *those*, then regenerating the value, so every shrunk value is one the generator
could have produced. It also remembers past failures in a small database and tries them first
next time.
:::

With Hypothesis installed (`python -m pip install hypothesis`), the same test is a pytest
function with a decorator:

```python
from hypothesis import given, strategies as st

@given(st.text(alphabet="ab"))
def test_decode_inverts_encode(s):
    assert decode(encode(s)) == s
```

and pytest reports the shrunk input as a **falsifying example**, something like
`Falsifying example: test_decode_inverts_encode(s='aaaaaaaaaa')`.

## Finding good properties

The hard part of property-based testing is thinking of properties. You rarely know the exact
output for a random input, but you nearly always know *something* about it. These patterns
cover most cases:

| Pattern | Statement | Examples |
|---|---|---|
| **Round trip** | doing then undoing gives back the input | `decode(encode(s)) == s`; `json.loads(json.dumps(d)) == d`; parse then print |
| **Invariant** | some quantity is preserved | sorting keeps the same items (`Counter(sorted(xs)) == Counter(xs)`); a transfer keeps the total money |
| **Oracle** (or **model**) | agrees with a simpler, slower, obviously correct version | fast `median` against `sorted(xs)[len(xs) // 2]`; your hash map against a `dict` |
| **Idempotence** | doing it twice is the same as once | `normalise(normalise(s)) == normalise(s)`; `sorted(sorted(xs)) == sorted(xs)` |
| **Metamorphic** | a known change to the input causes a known change to the output | `max(xs + [m + 1]) == m + 1`; shuffling a list does not change its `sum`; doubling every price doubles the total |
| **Easy to check** | the answer is hard to find but easy to verify | `math.prod(factors(n)) == n` and every factor is prime; a sudoku solution obeys the rules |
| **Does not crash** | no unexpected exception on any valid input | a parser on random text raises only `ValueError`, never `IndexError` |

The last one sounds weak but finds a surprising number of bugs. **Fuzzing**, the security
world's version of the same idea, feeds programs random or mutated input looking for crashes;
tools such as AFL and libFuzzer have found thousands of security holes this way.

Properties should be **combined**. "The output is sorted" alone accepts a function that returns
`[]`; "the output has the same items as the input" alone accepts a function that returns the
input unchanged. Together they pin sorting down completely, just as in the postcondition for
`merge_sorted` in lesson 1. A property is a specification, checked by machine.

:::example An oracle finds a median bug
**Problem.** A teammate wrote a "fast" median that avoids sorting the whole list. Test it
against an obviously correct oracle.

**Plan.** The oracle sorts and takes the middle, averaging the two middle values for an even
length. The property: for every non-empty list, both give the same answer. Lists of small
integers make repeated values common, and the minimum size is 1 because the median of an empty
list is undefined (that is the precondition).

**Solution.**

1. Write the oracle, as simply as possible, so that it is obviously right.
2. State the property as "fast equals oracle".
3. Run it with a generator of non-empty lists and read the shrunk counterexample.

```python run
import random

def lists(element, min_size=0, max_size=10):
    return lambda rng: [element(rng) for _ in range(rng.randint(min_size, max_size))]

def integers(lo, hi):
    return lambda rng: rng.randint(lo, hi)

def holds(prop, x):
    try:
        return bool(prop(x))
    except Exception:
        return False

def shrinks(xs):
    for i in range(len(xs)):
        yield xs[:i] + xs[i + 1:]
    for i, v in enumerate(xs):
        for smaller in ([0, int(v / 2), v - 1 if v > 0 else v + 1] if v else []):
            yield xs[:i] + [smaller] + xs[i + 1:]

def for_all(gen, prop, runs=300, seed=1):
    rng = random.Random(seed)
    for i in range(runs):
        x = gen(rng)
        if not holds(prop, x):
            while True:
                for c in shrinks(x):
                    if c and not holds(prop, c):     # keep the precondition: non-empty
                        x = c
                        break
                else:
                    print(f"FAILED; minimal counterexample: {x!r}")
                    return x
    print(f"OK, passed {runs} runs")

def median_oracle(xs):
    s = sorted(xs)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2

def fast_median(xs):
    """Median by stripping off the smallest and largest values until 1 or 2 are left."""
    xs = list(xs)
    while len(xs) > 2:
        low, high = min(xs), max(xs)
        xs = [x for x in xs if x != low and x != high]
    return xs[0] if len(xs) == 1 else (xs[0] + xs[1]) / 2

bad = for_all(lists(integers(-9, 9), min_size=1), lambda xs: fast_median(xs) == median_oracle(xs))
print("oracle says:", median_oracle(bad))
try:
    print("fast says:", fast_median(bad))
except Exception as e:
    print("fast crashes:", type(e).__name__, e)
```

4. The minimal counterexample is `[0, 0, 0]`. Trace it: the smallest and largest values
   are both 0, and the list comprehension keeps only items that are neither, so it strips
   *every* item, not one from each end. The list is empty, and `xs[0]` raises `IndexError`.
   The same mistake gives wrong answers, rather than a crash, for lists such as
   `[1, 1, 2, 5]`, where both `1`s are stripped at once.

**Check.** The original random failure was a longer list with repeated values; shrinking
removed everything irrelevant and kept the essence of the bug: *repeated extreme values*. A
hand-written suite of "typical" lists with distinct values would never have found it, and the
oracle needed no knowledge of how `fast_median` works. The fix is to remove one copy of each
(`xs.remove(low)` then `xs.remove(high)`), and the counterexample becomes a regression test.
:::

## Testing state: models and operation sequences

Properties are not only for pure functions. To test an object with state, such as a queue or
a cache, generate a random **sequence of operations**, apply them both to the real object and
to a **model**: a simple, obviously correct stand-in (often a plain list or dictionary). After
every operation the two must agree. This is **model-based** (or **stateful**) testing, and
Hypothesis supports it with rule-based state machines.

The trick that makes it work with our shrinker is to encode operations as plain values. Below,
an operation is an integer: `0` means "pop", and any other number means "push that number".
Shrinking a number towards 0 turns a push into a pop, and removing a list element removes an
operation, so every shrunk candidate is still a valid sequence.

:::example A ring buffer that breaks after wrapping round
**Problem.** A **ring buffer** stores up to `capacity` items in a fixed-size list, with a
`start` index that moves forward as items are popped and wraps round to the beginning. Test
this implementation against a list as a model.

**Plan.** Generate lists of operations. Apply each to both the buffer and the model,
recording the *outcome*: the popped value, or the name of the exception raised. The property
is that every outcome agrees. Shrinking will then give the shortest failing sequence.

**Solution.**

1. Write the model operations as plain list operations with the same capacity rule.
2. Compare outcomes step by step; any disagreement means the property fails.
3. Run and read the shrunk sequence.

```python run
import random

def lists(element, max_size=10):
    return lambda rng: [element(rng) for _ in range(rng.randint(0, max_size))]

def integers(lo, hi):
    return lambda rng: rng.randint(lo, hi)

def shrinks(xs):
    for i in range(len(xs)):
        yield xs[:i] + xs[i + 1:]
    for i, v in enumerate(xs):
        for smaller in ([0, v // 2, v - 1] if v > 0 else []):
            yield xs[:i] + [smaller] + xs[i + 1:]

def for_all(gen, prop, runs=300, seed=1):
    rng = random.Random(seed)
    for i in range(runs):
        x = gen(rng)
        if not prop(x):
            while True:
                for c in shrinks(x):
                    if not prop(c):
                        x = c
                        break
                else:
                    print(f"FAILED; minimal operation sequence: {x}")
                    return x
    print(f"OK, passed {runs} runs")

class RingBuffer:
    def __init__(self, capacity):
        self.items = [None] * capacity
        self.start = 0
        self.size = 0

    def push(self, x):
        if self.size == len(self.items):
            raise OverflowError("buffer full")
        self.items[(self.start + self.size) % len(self.items)] = x
        self.size += 1

    def pop(self):
        if self.size == 0:
            raise IndexError("buffer empty")
        x = self.items[self.start]
        self.start += 1
        self.size -= 1
        return x

def outcome(operation, *args):
    try:
        return operation(*args)
    except Exception as e:
        return type(e).__name__

def agrees_with_model(ops, capacity=3):
    real, model = RingBuffer(capacity), []
    def model_push(x):
        if len(model) == capacity:
            raise OverflowError
        model.append(x)
    def model_pop():
        if not model:
            raise IndexError
        return model.pop(0)
    for op in ops:
        if op == 0:
            got, want = outcome(real.pop), outcome(model_pop)
        else:
            got, want = outcome(real.push, op), outcome(model_push, op)
        if got != want:
            return False
    return True

ops = for_all(lists(integers(0, 9), max_size=30), agrees_with_model)
print("as operations:", ["pop" if op == 0 else f"push {op}" for op in ops])
```

4. The minimal sequence is four push/pop pairs. After three pops `start` is 3, which is past
   the end of a three-slot list, so the fourth pop fails with `IndexError` while the model
   happily returns 1. The fix is `self.start = (self.start + 1) % len(self.items)`.

**Check.** With the fix, the property passes 300 runs. Notice that the bug needs *more pops than
the capacity*, in total, which no single small unit test of "push two, pop two" would reach.
Random sequences of operations explore orders and combinations of calls that are hard to
imagine and tedious to write by hand.
:::

:::warning Common mistakes
1. **Re-implementing the code in the test.** If the property computes the expected answer the
   same way the code does, it shares the code's bugs. An oracle must be *simpler* and
   *different*: sorting instead of a clever selection algorithm.
2. **Properties that are too weak.** "The result is a list" or "it does not crash" alone let
   almost anything through. Combine several properties until together they rule out every
   wrong answer you can think of.
3. **Generators that miss the interesting cases.** Uniform values from a huge range almost never
   repeat or hit 0. Use small ranges, small sizes and deliberate edge cases.
4. **Ignoring preconditions.** If `median` needs a non-empty list, generate non-empty lists
   (or skip invalid inputs); otherwise every "failure" is the empty list.
5. **Unreproducible failures.** Always seed the random generator and print the seed, so the
   failure you saw can be run again under a debugger.
6. **Throwing away the counterexample.** When a property finds a bug, add the shrunk input as an
   ordinary example test. It documents the bug and guards against a regression even if future
   random runs happen not to generate it.
:::

:::quiz Quick check
- q: "Which property best tests a function `compress(data)` together with `decompress(blob)`?"
  options: ["`len(compress(d)) < len(d)` for every `d`", "`decompress(compress(d)) == d` for every `d`", "`compress(d) != d` for every `d`", "`compress(compress(d)) == compress(d)`"]
  answer: B
  solution: |
    1. A compressor and decompressor are inverses, so the natural property is a **round trip**: **B**.
    2. A is false in general: no lossless compressor can shrink every input (there are fewer short strings than long ones), and tiny inputs often grow.
    3. C says nothing about correctness. D is idempotence, which compression does not have.
- q: "A property fails on a list of 40 numbers. After shrinking, the report shows `[0, -1]`. What does that mean?"
  options: ["The bug only happens for lists of exactly 40 numbers", "Every simplification of `[0, -1]` the shrinker tried makes the property pass", "`[0, -1]` is the only failing input", "The shrinker failed and should be run again"]
  answer: B
  solution: |
    1. Shrinking stops when no simpler candidate still fails, so `[0, -1]` is **locally minimal**: dropping an element or moving a number towards 0 makes the property pass: **B**.
    2. A is wrong: a 2-element list fails too. C is wrong: the 40-element list also failed, and many others may. D is wrong: stopping is the expected result.
- q: "`normalise(normalise(s)) == normalise(s)` is an example of which kind of property?"
  options: ["Round trip", "Oracle", "Idempotence", "Metamorphic relation"]
  answer: C
  solution: |
    1. Applying an operation twice gives the same as applying it once: **idempotence**, **C**.
    2. A round trip (A) undoes an operation with a second, different one. An oracle (B) compares with another implementation. A metamorphic relation (D) relates the outputs for two *different* inputs.
- q: "Which of these are good reasons to seed the random generator in a property-based test? Select all that apply."
  type: multi
  options: ["So that a failure can be reproduced and debugged", "So that the test is not flaky in continuous integration", "So that the test finds more bugs", "So that shrinking can work"]
  answer: [A, B]
  solution: |
    1. A: the same seed generates the same inputs, so a reported failure can be rerun exactly.
    2. B: a fixed seed makes every run identical, so the result does not change between runs (many teams also run extra unseeded runs separately to explore new inputs).
    3. C is false: a fixed seed explores *fewer* distinct inputs over time than fresh randomness.
    4. D is false: shrinking works from the failing value whether or not the generator was seeded.
    5. So **A and B**.
:::

## Exercises

:::exercise [easy] A string generator
Write `strings(alphabet, max_size)` that returns a generator: a function taking a
`random.Random` object and returning a string of length 0 to `max_size` (inclusive) made only
of characters from `alphabet`.

```python starter
import random

def strings(alphabet, max_size):
    # your code here
    pass
```

```python tests
import random
gen = strings("xyz", 5)
rng = random.Random(3)
samples = [gen(rng) for _ in range(500)]
assert all(isinstance(s, str) for s in samples)
assert all(0 <= len(s) <= 5 for s in samples), "lengths must be 0..max_size"
assert all(set(s) <= set("xyz") for s in samples), "only characters from the alphabet"
assert {len(s) for s in samples} == set(range(6)), "every length 0..5 should appear"
assert "" in samples, "the empty string should come up"
a = [strings("ab", 8)(random.Random(9)) for _ in range(1)]
b = [strings("ab", 8)(random.Random(9)) for _ in range(1)]
assert a == b, "the same seed must give the same string"
```

:::solution
```python
import random

def strings(alphabet, max_size):
    def generate(rng):
        length = rng.randint(0, max_size)
        return "".join(rng.choice(alphabet) for _ in range(length))
    return generate
```
`strings` returns a closure that remembers `alphabet` and `max_size` (prog-210, lesson 4). All
randomness comes from the `rng` passed in, so the same seed reproduces the same strings. Note
that `randint` includes both ends, so the empty string and the longest length both occur.
:::
:::

:::exercise [easy] A round-trip checker
Write `round_trip_holds(forward, back, x)` that returns `True` when `back(forward(x))` is close
to `x` (use `math.isclose` with `abs_tol=1e-9`), and `False` otherwise, including when either
function raises an exception.

```python starter
import math

def round_trip_holds(forward, back, x):
    # your code here
    pass
```

```python tests
c_to_f = lambda c: c * 9 / 5 + 32
f_to_c = lambda f: (f - 32) * 5 / 9
wrong_f_to_c = lambda f: f - 32 * 5 / 9
assert all(round_trip_holds(c_to_f, f_to_c, c) for c in [-40, 0, 36.6, 100, 1e6])
assert not round_trip_holds(c_to_f, wrong_f_to_c, 100), "the wrong inverse must be caught"
assert round_trip_holds(math.exp, math.log, 2.5)
assert not round_trip_holds(math.log, math.exp, -1), "an exception counts as failure"
```

:::solution
```python
import math

def round_trip_holds(forward, back, x):
    try:
        return math.isclose(back(forward(x)), x, rel_tol=1e-9, abs_tol=1e-9)
    except Exception:
        return False
```
Floating-point arithmetic rounds, so an exact `==` would reject correct conversions.
`math.isclose` with a small tolerance accepts the round trip while still rejecting the buggy
inverse, which misses by about 150 degrees. Treating an exception as a failure matches the
lesson's `holds`: crashing on a valid input is a violation too (`math.log(-1)` raises
`ValueError`).
:::
:::

:::exercise [medium] Write code to satisfy properties
Write `normalise_spaces(s)` so that, for any string of letters and spaces, the result (1) has
no leading or trailing spaces, (2) never contains two spaces in a row, (3) contains the same
words in the same order as `s.split()`, and (4) is idempotent. The tests check all four
properties on 500 random strings.

```python starter
def normalise_spaces(s):
    # your code here
    pass
```

```python tests
import random
rng = random.Random(0)
for _ in range(500):
    s = "".join(rng.choice("ab  ") for _ in range(rng.randint(0, 15)))
    out = normalise_spaces(s)
    assert out == out.strip(), f"leading/trailing space for {s!r}: {out!r}"
    assert "  " not in out, f"double space for {s!r}: {out!r}"
    assert out.split() == s.split(), f"words changed for {s!r}: {out!r}"
    assert normalise_spaces(out) == out, f"not idempotent for {s!r}"
assert normalise_spaces("  hello   world ") == "hello world"
assert normalise_spaces("   ") == ""
```

:::solution
```python
def normalise_spaces(s):
    return " ".join(s.split())
```
`str.split()` with no argument splits on runs of whitespace and ignores leading and trailing
whitespace, and joining with single spaces rebuilds the string. Each property rules out a
different wrong answer: returning `s.strip()` breaks property 2, returning `""` breaks
property 3, and so on. The four together specify the function completely.
:::
:::

:::exercise [medium] Shrink an integer
Write `minimise(n, fails)`: starting from an integer `n` for which `fails(n)` is true, repeatedly
try the candidates `0`, `int(n / 2)` and one step towards 0 (in that order), moving to the first
candidate that still fails, until none does. Return the final value.

```python starter
def minimise(n, fails):
    # your code here
    pass
```

```python tests
assert minimise(1000, lambda n: n >= 37) == 37
assert minimise(-500, lambda n: n <= -21) == -21
assert minimise(9, lambda n: True) == 0, "if everything fails, 0 is simplest"
assert minimise(64, lambda n: n > 3) == 4
calls = []
def counting(n):
    calls.append(n)
    return n >= 10
assert minimise(10, counting) == 10
assert sorted(set(calls)) == [0, 5, 9], "from 10 the candidates are 0, 5 and 9"
```

:::hint
Use a `while True` loop around a `for` loop over the candidates, with `break` when one still
fails and the loop's `else` clause to return when none does, just like `shrink` in the lesson.
Skip generating candidates when `n` is already 0.
:::

:::solution
```python
def minimise(n, fails):
    while n != 0:
        candidates = [0, int(n / 2), n - 1 if n > 0 else n + 1]
        for c in candidates:
            if fails(c):
                n = c
                break
        else:
            return n
    return n
```
Halving moves quickly towards the answer, and the single steps finish the job: from 1000 with
`n >= 37` the value goes 500, 250, 125, 62, then (31 passes) 61, 60, ... down to 37. Every
candidate is closer to 0 than `n`, so the loop must end. Because the candidates are tried in a
fixed order, the result is deterministic.
:::
:::

:::exercise [hard] Shrink a list
Write `shrink_list(xs, fails)`, a greedy shrinker for lists of integers. The result must still
fail, and it must be **locally minimal**: removing any single element, or moving any single
element one step towards 0, makes `fails` false. Use the lesson's `shrinks` idea: first try
removing elements, then try shrinking individual elements.

```python starter
def shrink_list(xs, fails):
    # your code here
    pass
```

```python tests
def check(xs, fails):
    out = shrink_list(xs, fails)
    assert fails(out), f"the result {out} must still fail"
    for i in range(len(out)):
        assert not fails(out[:i] + out[i + 1:]), f"{out}: removing index {i} still fails"
        v = out[i]
        if v != 0:
            step = v - 1 if v > 0 else v + 1
            assert not fails(out[:i] + [step] + out[i + 1:]), f"{out}: element {i} could be smaller"
    return out

assert check([5, 3, 9, 1, 12], lambda xs: sum(xs) > 10) == [11]
check([4, -7, 2, 8, -1], lambda xs: len(xs) >= 2 and xs[0] > xs[1])
dup = check([3, 3, 1, 3], lambda xs: len(xs) != len(set(xs)))
assert len(dup) == 2 and dup[0] == dup[1], f"two equal items expected, got {dup}"
check(list(range(20)), lambda xs: any(x > 15 for x in xs))
```

:::hint
Write a helper that yields candidates: `xs` with element `i` removed for each `i`, then `xs`
with element `i` replaced by `0`, `int(v / 2)` and one step towards 0 (skipping elements that are
already 0). Loop: take the first candidate that still fails, and stop when none does. A candidate
"one step towards 0" is always among those tried, which is what makes the result locally minimal.
:::

:::solution
```python
def shrink_list(xs, fails):
    def candidates(xs):
        for i in range(len(xs)):
            yield xs[:i] + xs[i + 1:]
        for i, v in enumerate(xs):
            if v != 0:
                for smaller in (0, int(v / 2), v - 1 if v > 0 else v + 1):
                    yield xs[:i] + [smaller] + xs[i + 1:]

    while True:
        for c in candidates(xs):
            if fails(c):
                xs = c
                break
        else:
            return xs
```
Removing elements first gets rid of irrelevant data quickly, then shrinking values simplifies
what is left. The loop stops only when no candidate fails; since removing each element and
stepping each element towards 0 are among the candidates, the result is locally minimal by
construction. For the duplicates example the answer is `[3, 3]`, about as clear as a bug report
can be: "two equal items". (Shrinking either 3 alone breaks the tie, so a greedy shrinker
cannot reach `[0, 0]`; Hypothesis has extra passes that shrink several elements together.)
:::
:::

:::exercise [hard] A model-based test for a min-stack
`MinStack` keeps a stack of numbers and answers `minimum()` in constant time by remembering the
current minimum. It has a bug. Write `agrees(ops)` that runs a list of operations on a fresh
`MinStack` and on a plain list model and returns `False` as soon as they disagree. An
operation is an integer: `0` means `pop()`, `-1` means `minimum()`, and any positive number `k`
means `push(k)`. Compare outcomes the way the lesson does: the returned value, or the name of
the exception raised (the model should raise `IndexError` for `pop` or `minimum` on an empty
stack). Then set `failing` to a short list of operations for which `agrees` returns `False`.

```python starter
class MinStack:
    def __init__(self):
        self.items = []
        self.current_min = None

    def push(self, x):
        self.items.append(x)
        if self.current_min is None or x < self.current_min:
            self.current_min = x

    def pop(self):
        return self.items.pop()

    def minimum(self):
        if not self.items:
            raise IndexError("empty stack")
        return self.current_min

def agrees(ops):
    # your code here
    pass

failing = []
```

```python tests
assert agrees([]) is True
assert agrees([4, 7, -1, 0, -1]) is True, "popping a non-minimum is fine"
assert agrees([0]) is True, "both raise IndexError on an empty pop"
assert agrees([-1]) is True, "both raise IndexError on an empty minimum"
assert agrees([5, 3, 0, -1]) is False, "after popping the minimum 3, minimum() should be 5"
assert len(failing) <= 6 and agrees(failing) is False, "failing must make agrees return False"
```

:::hint
Keep a list `model`. For `0`: real outcome `outcome(stack.pop)`, model outcome from a small
function that raises `IndexError` if the list is empty and otherwise returns `model.pop()`. For
`-1`: the model's minimum is `min(model)`, but `min` of an empty list raises `ValueError`, so
raise `IndexError` yourself. For a push, compare `None` with `None`. The bug: what happens to
`current_min` when the minimum is popped?
:::

:::solution
```python
class MinStack:
    def __init__(self):
        self.items = []
        self.current_min = None

    def push(self, x):
        self.items.append(x)
        if self.current_min is None or x < self.current_min:
            self.current_min = x

    def pop(self):
        return self.items.pop()

    def minimum(self):
        if not self.items:
            raise IndexError("empty stack")
        return self.current_min

def outcome(operation, *args):
    try:
        return operation(*args)
    except Exception as e:
        return type(e).__name__

def agrees(ops):
    stack, model = MinStack(), []

    def model_pop():
        if not model:
            raise IndexError("empty")
        return model.pop()

    def model_min():
        if not model:
            raise IndexError("empty")
        return min(model)

    for op in ops:
        if op == 0:
            got, want = outcome(stack.pop), outcome(model_pop)
        elif op == -1:
            got, want = outcome(stack.minimum), outcome(model_min)
        else:
            got, want = outcome(stack.push, op), outcome(model.append, op)
        if got != want:
            return False
    return True

failing = [5, 3, 0, -1]
```
The model is deliberately naive: `min(model)` is slow but obviously right. The bug is that
`pop` never updates `current_min`, so after pushing 5 and 3 and popping 3, `minimum()` still
says 3. The usual fix keeps a second stack of minimums, pushing `min(x, previous minimum)` on
each push and popping it on each pop. Running `agrees` under the lesson's `for_all` with
operations drawn from `integers(-1, 9)` would find a sequence like `failing` within a few runs.
:::
:::

:::summary
- A **property** is a statement that holds for every valid input; **property-based testing** checks it on many generated inputs and reports a **counterexample**. The idea comes from QuickCheck; in Python the standard library for it is Hypothesis.
- **Generators** (strategies) produce random inputs; pass in a seeded `random.Random` so every run is reproducible, and build complex generators from simple ones. Favour small values and edge cases.
- **Shrinking** greedily replaces a failing input with simpler ones that still fail, until it reaches a locally minimal counterexample that makes the bug obvious.
- Useful property patterns: round trip, invariant, oracle or model, idempotence, metamorphic relation, easy-to-verify answers, and "never crashes". Combine several so that together they rule out every wrong answer.
- **Model-based testing** checks a stateful object against a simple model on random sequences of operations, and shrinking gives the shortest failing sequence.
- Keep each shrunk counterexample as an ordinary regression test.
:::
