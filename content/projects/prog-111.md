---
title: "Project: A tested maths library"
---

In this module you learnt to package code into functions, pass values in and get answers
out, keep variables safely local, document and test your work, design flexible signatures,
and think recursively. This project puts all six lessons to work. You'll build **`mathlib`**:
a small library of number-theory functions (primes, greatest common divisors, factorials,
Fibonacci numbers and a converter between number bases), every one of them documented and
backed by a suite of tests that you can rerun in a second.

That is how real software libraries are made. Python's own `math` module contains functions
very much like the ones you'll write, and somebody wrote tests for every one of them. By the
end you'll have something you can import into later projects, and, more importantly, the habit
of never calling a function "finished" until a test says so.

## What you'll build

A single Python file containing these functions, each with a docstring and a `test_...`
function:

| Function | Returns | Example |
|---|---|---|
| `is_prime(n)` | `True` if `n` is prime | `is_prime(97)` is `True` |
| `count_primes(limit)` | how many primes are at most `limit` | `count_primes(100)` is `25` |
| `nth_prime(k)` | the `k`-th prime (the 1st is 2) | `nth_prime(10)` is `29` |
| `gcd(a, b)` | the greatest common divisor | `gcd(84, 36)` is `12` |
| `lcm(a, b)` | the least common multiple | `lcm(4, 6)` is `12` |
| `factorial(n)` | $n!$, computed with a loop | `factorial(5)` is `120` |
| `factorial_rec(n)` | $n!$, computed recursively | `factorial_rec(5)` is `120` |
| `fibonacci(n)` | the `n`-th Fibonacci number, $F(0) = 0$ | `fibonacci(10)` is `55` |
| `to_base(n, base=2)` | `n` written in another base, as a string | `to_base(255, 16)` is `"FF"` |
| `from_base(text, base=2)` | the number a string represents in that base | `from_base("FF", 16)` is `255` |

and a `run_all_tests()` function that runs every test and prints a short report:

```text
test_is_prime ........ ok
test_primes .......... ok
test_gcd_lcm ......... ok
test_factorial ....... ok
test_fibonacci ....... ok
test_bases ........... ok
All 6 test groups passed.
```

## The specification

**Every function must:**

1. Have a docstring with a summary line, its parameters (with their allowed values) and what
   it returns (lesson 4).
2. **Return** its result rather than print it (lesson 2). Only `run_all_tests` and an optional
   `main` may print.
3. Use no global variables except constants written in `UPPER_CASE`, such as the digit
   alphabet for base conversion (lesson 3).
4. Return `None` for inputs it cannot handle (for example `to_base(5, 1)`, since base 1 makes
   no sense, or `factorial(-3)`), and say so in its docstring. (In the module *Strings, files and
   errors* you'll learn the professional alternative: raising an error.)

**Particular requirements:**

5. `is_prime` must try divisors only up to $\sqrt{n}$, so that `is_prime(1_000_003)` is
   instant.
6. `gcd` must use **Euclid's algorithm**, written recursively (lesson 6). `lcm` must use `gcd`.
7. `factorial` and `factorial_rec` must agree for every `n` from 0 to 20, and a test must check
   that they do.
8. `fibonacci` must be fast enough to compute `fibonacci(200)` instantly (lesson 6 explains why
   the naive recursive version is not).
9. `to_base` and `from_base` must work for every base from 2 to 36, using the digits
   `0`–`9` then `A`–`Z`, with `base=2` as the default (lesson 5). They must be exact inverses:
   `from_base(to_base(n, b), b) == n`.

**The test suite must** contain at least 30 `assert` lines in total, covering typical cases,
boundary cases (0, 1, 2, the smallest and largest bases) and at least one test that checks your
function against an independent source of truth.

## Leads

### First step: write the skeleton, with tests first

Don't write any real code yet. Start a new file, `mathlib.py` (or use the runnable box below),
and write every function as a **stub**: its header, its docstring, and `pass`. Then write the
test functions, filled with `assert` lines whose expected answers you've worked out **by
hand**. This is test-first development from lesson 4: by the time you write the first real
line of code, you'll already know exactly what "correct" means and how to check it.

Here's a skeleton to start from. It runs, but every function is a stub: the `TODO`s are yours.

```python run
"""mathlib: a small library of tested number-theory functions."""

DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def is_prime(n):
    """Return True if the whole number n is prime, False otherwise."""
    pass  # TODO


def gcd(a, b):
    """Return the greatest common divisor of whole numbers a and b (Euclid's algorithm)."""
    pass  # TODO


def test_is_prime():
    assert is_prime(2) is True, "2 is the smallest prime"
    assert is_prime(1) is False, "1 is not prime"
    # TODO: many more cases


def test_gcd_lcm():
    assert gcd(84, 36) == 12, "worked by hand: 84 = 2*2*3*7, 36 = 2*2*3*3"
    # TODO: many more cases


def run_all_tests():
    tests = [test_is_prime, test_gcd_lcm]   # a list of the test functions
    passed = 0
    for test in tests:
        name = test.__name__
        try:
            test()
            print(name.ljust(20, "."), "ok")
            passed = passed + 1
        except AssertionError as problem:
            print(name.ljust(20, "."), "FAILED:", problem)
    print(passed, "of", len(tests), "test groups passed.")


run_all_tests()
```

When you run it, both test groups fail. That's the point: **red** first, then make them
**green**. (`try`/`except` lets `run_all_tests` carry on after a failure instead of stopping;
you'll study it properly in the module *Strings, files and errors*. `test.__name__` is the
function's name as a string, and `ljust(20, ".")` pads it with dots to 20 characters.)

### Milestone 1: primes

Write `is_prime(n)`, then `count_primes(limit)` and `nth_prime(k)`, which both **use**
`is_prime`.

:::hint
If `n` has a divisor `d` bigger than $\sqrt{n}$, then `n // d` is a divisor *smaller* than
$\sqrt{n}$. So you only need to try `d` while `d * d <= n`. A `while` loop expresses this
neatly, and avoids floating-point square roots altogether. Handle `n < 2` first. For
`nth_prime(k)`, count primes upwards from 2 until you've seen `k` of them, and return early
from inside the loop (lesson 2).
:::

**Test it:** every prime below 30 (2, 3, 5, 7, 11, 13, 17, 19, 23, 29) and some non-primes,
especially **squares of primes** such as 4, 9, 25 and 49: they are where `d * d < n` (instead
of `<=`) goes wrong. Check `is_prime(0)`, `is_prime(1)` and a negative number. `count_primes(100)`
is 25 and `count_primes(1000)` is 168; `nth_prime(1)` is 2 and `nth_prime(100)` is 541.
Finally, `is_prime(1_000_003)` should be `True` and return instantly. (Underscores in a number
are allowed purely for readability.)

### Milestone 2: gcd and lcm

Write `gcd(a, b)` recursively using Euclid's algorithm, then `lcm(a, b)` using `gcd`.

:::hint
Euclid noticed around 300 BCE that any number dividing both `a` and `b` also divides
`a % b`, so $\gcd(a, b) = \gcd(b, a \bmod b)$. The second argument gets smaller each time, so
use **base case** `b == 0`, where the answer is `a`. Follow the leap-of-faith recipe from
lesson 6: base case, trust the smaller call, combine (here there's nothing to combine: just
return the recursive result). For `lcm`, use $\text{lcm}(a, b) = \frac{a \times b}{\gcd(a, b)}$
with integer division `//`, and think about what `lcm(0, 5)` should be.
:::

**Test it:** `gcd(84, 36)` is 12, `gcd(17, 5)` is 1 (no common factor), `gcd(0, 9)` is 9,
`gcd(9, 0)` is 9, and the order of arguments mustn't matter: `gcd(36, 84)` is 12 too.
`lcm(4, 6)` is 12 and `lcm(7, 3)` is 21. Now add an **independent check**: Python's built-in
`math.gcd` was written and tested by other people, so it makes a trustworthy oracle. Loop over
all `a` and `b` from 0 to 50 and assert that your `gcd(a, b) == math.gcd(a, b)`. That's 2,601
test cases in three lines.

### Milestone 3: factorial, two ways

Write `factorial(n)` with a loop and `factorial_rec(n)` with recursion. Both return `None` for
negative `n`.

:::hint
The loop version is the accumulator pattern: start a product at 1 and multiply by every number
from 2 to `n`. The recursive version is the definition from lesson 6. Guard against negative
input *before* the recursion, or `factorial_rec(-1)` will recurse until it hits the
`RecursionError` limit.
:::

**Test it:** `factorial(0)` is 1 (the boundary case everyone forgets), `factorial(5)` is 120,
`factorial(10)` is 3,628,800. Then the agreement test from the spec: for every `n` in
`range(21)`, assert `factorial(n) == factorial_rec(n)`. Two different implementations agreeing
is strong evidence that both are right. Compare with `math.factorial` as well. Finally,
call `factorial(2000)`: the loop version copes easily (Python integers never overflow), but
`factorial_rec(2000)` would exceed the recursion limit. Write that difference in the docstring.

### Milestone 4: Fibonacci, fast

Write `fibonacci(n)` so that `fibonacci(200)` is instant.

:::hint
Don't use the naive two-call recursion: lesson 6 showed that `fib(40)` makes over 300 million
calls. Keep just the last two values in two variables and slide them along with a loop:
`a, b = b, a + b`. Make sure `fibonacci(0)` is 0 and `fibonacci(1)` is 1.
:::

**Test it:** the first values 0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55 and `fibonacci(50)`, which is
12,586,269,025. Then use **mathematical identities** as tests, which check thousands of values
without you computing any by hand:

* the sum of the first `n` Fibonacci numbers: $F(0) + F(1) + \dots + F(n) = F(n+2) - 1$;
* a beautiful one that links two of your functions: $\gcd(F(m), F(n)) = F(\gcd(m, n))$.

Loop over a range of `m` and `n` and assert each identity. If both hold for all `m, n` up to 40,
your `fibonacci` and `gcd` are very probably right.

### Milestone 5: converting between bases

Write `to_base(n, base=2)` and `from_base(text, base=2)` for bases 2 to 36 and `n >= 0`.

:::hint
**To a base:** repeatedly divide by the base. `n % base` is the last digit and `n // base` is
what's left, exactly like `sum_digits` in lesson 6, so a recursive version is natural:
`to_base(n // base, base) + DIGITS[n % base]`, with a base case for `n < base`. (Watch out for
`n == 0`, which should give `"0"`.) **From a base:** read the digits left to right, keeping a
running value; each new digit means `value = value * base + digit`. `DIGITS.index(ch)` turns a
character back into its digit value. Convert `text` to upper case first, so `"ff"` works too.
:::

**Test it:** `to_base(10)` is `"1010"`, `to_base(255, 16)` is `"FF"`, `to_base(0, 7)` is `"0"`,
`to_base(35, 36)` is `"Z"`, and an invalid base gives `None`. Then compare with Python's built-ins:
`from_base(text, b)` must equal `int(text, b)` for any valid text, and `to_base(n, 2)` must equal
`bin(n)[2:]` (`bin(10)` is `"0b1010"`; `[2:]` drops the `0b`). Finally the **round-trip test**,
the most powerful test in the whole project: for every base from 2 to 36 and every `n` from 0
to 500, assert `from_base(to_base(n, b), b) == n`. Converters that are exact inverses are very
hard to get wrong by accident.

### Milestone 6: polish, report and demo

Add every test function to `run_all_tests`, check that you have at least 30 `assert` lines,
and read every docstring as if you'd never seen the code. Then write a `main()` that shows the
library off, for example a table of the numbers 1 to 20 with columns for "prime?", factorial,
Fibonacci and binary.

:::hint
Keep `main` and `run_all_tests` as the only functions that print. Use default arguments where
they make calls read well, as in `to_base(n)` for binary. If a docstring is hard to write, the
function is probably doing two jobs: split it. Use `print(str(x).rjust(8))` to right-align
numbers into columns.
:::

**Test it:** run `run_all_tests()` after every change, however small. Then do one deliberate
experiment from lesson 4: break a function on purpose (change `<=` to `<` in `is_prime`) and
check that at least one test fails. If none does, your tests have a gap. Find it and fill it.

### Tools

- **The runnable boxes on these pages** are enough for the whole project; paste your file into
  one and press **Run**.
- **Python on your own computer** (with an editor such as *IDLE* or *Thonny*) lets you save
  `mathlib.py` as a file and, from another file in the same folder, write `import mathlib` and
  call `mathlib.gcd(12, 18)`. That is how libraries are used.
- **Python's own `math` module** (`math.gcd`, `math.lcm`, `math.factorial`, `math.isqrt`) and
  the built-ins `int(text, base)` and `bin`, as independent oracles for your tests.
- **Reading:** Allen B. Downey, *Think Python* (3rd ed.), chapters 3, 6 and 9, on functions,
  return values and testing.

## Stretch goals

1. **Prime factorisation.** Write `factorise(n)` that returns a string like `"2 x 2 x 3 x 7"`
   for 84. Test it by multiplying the factors back together. Then write
   `count_divisors(n)` using the factorisation.
2. **Negative numbers in any base.** Extend `to_base` and `from_base` so that `to_base(-10)`
   is `"-1010"`, and keep the round-trip test passing for negative `n`.
3. **Time it.** Use the `time` module (`time.perf_counter()` before and after) to compare your
   square-root `is_prime` with the naive version that tries every divisor up to `n - 1`, for
   `n` around one million. How many times faster is it, and why?
4. **Extended Euclid.** Write `egcd(a, b)` returning a tuple `(g, x, y)` with
   `a * x + b * y == g`. Its recursion is a small step up from `gcd`, and it is the basis of
   modular inverses used in RSA encryption. Test the equation for many `a` and `b`.
5. **Roman numerals.** Add `to_roman(n)` and `from_roman(text)` for 1 to 3999, with a
   round-trip test like the one for bases.

:::challenge Build your own
You now have a toolkit of tested functions and the habits to build more. Choose one of these
ideas, or invent your own, and build it from a blank page: write the docstrings and tests
first, then the code.

**1. Number personality.** Write `describe_number(n)` that returns a short profile of any
number: prime or not, perfect or not, its digit sum and digital root, how many Collatz steps
it takes, whether it's a palindrome in base 10 *and* in base 2, and its Fibonacci position if
it is one. Print profiles for your birthday, your house number and 2026.
*Lead:* this is composition from lesson 2. Each fact is one small function (several you've
already written in this module's exercises), and `describe_number` just calls them and
assembles a string. Test each small function separately; then `describe_number` needs only a
couple of tests of its own.

**2. Fraction calculator.** Represent a fraction as a pair of whole numbers
`(numerator, denominator)` and write `simplify`, `add`, `multiply` and `to_string`, so that
`to_string(add((1, 2), (1, 3)))` is `"5/6"`.
*Lead:* `simplify` divides both parts by their `gcd`, and every other function returns a
simplified tuple, so results are always in lowest terms. To add $\frac{a}{b} + \frac{c}{d}$, use
the numerator $ad + cb$ over the denominator $bd$, then simplify. Decide what to do with a zero
or negative denominator, write it in the docstring, and test it. A great independent check:
Python's `fractions.Fraction` does the same job.

**3. Recursive text art.** Draw fractal patterns with characters: a ruler whose marks have
lengths 1, 2, 1, 3, 1, 2, 1, 4, ... or a Sierpinski triangle made of `*` characters.
*Lead:* think recursively. A ruler of order `n` is a ruler of order `n - 1`, then one mark of
length `n`, then another ruler of order `n - 1`; order 0 is empty. Make the function *return*
a string of lines (joined with `"\n"`) rather than print, so you can test it: the ruler of
order `n` should have $2^n - 1$ lines. The Sierpinski triangle of order `n` is three copies of
order `n - 1`: one centred on top, two side by side below.

Whatever you build, finish with a test suite that runs in a second, then show your library to
someone else and ask them to try to break it. Every input that breaks it is a new test.
:::
