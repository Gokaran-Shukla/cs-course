---
title: "For loops and range"
minutes: 45
objectives:
  - "Write `for` loops over a `range`, a string, or a short sequence of values"
  - "Use `range(stop)`, `range(start, stop)` and `range(start, stop, step)`, and predict exactly which numbers each produces"
  - "Explain why ranges are half-open and count the items in any range"
  - "Choose between `for` and `while` for a given problem, and convert one into the other"
---

In the very first lesson of this course you printed the 7 times table by writing almost
the same line five times, and we promised that loops would shrink it. Here is the full
table up to 12, in two lines:

```python run
for i in range(1, 13):
    print("7 x", i, "=", 7 * i)
```

Change `13` to `1001` and you have a thousand lines, still from two lines of code.
This lesson is about the `for` loop, the loop you will write more than any other, and
about `range`, the function that tells it which numbers to visit.

## The `for` loop

A **`for` loop** runs its body once for **each item** in a sequence of items, with a
variable taking the value of each item in turn:

```text
for i in range(1, 13):        <- for, a variable name, in, something to loop over, colon
    print("7 x", i, "=", 7*i) <- the body, indented, runs once per item
```

The variable after `for` (here `i`) is the **loop variable**. Python sets it to the first
item and runs the body, then sets it to the second item and runs the body again, and so
on until the items run out. You never write the "initialise, test, update" steps that a
`while` loop needs (lesson 3): the `for` loop does all three for you. That is why `for`
loops almost never become infinite loops by accident.

A trace of a smaller loop:

```python run
total = 0
for i in range(1, 5):
    total += i
    print("i =", i, " total =", total)
print("After the loop: i =", i, " total =", total)
```

| Iteration | `i` | `total` after the body |
|---|---|---|
| 1 | 1 | 1 |
| 2 | 2 | 3 |
| 3 | 3 | 6 |
| 4 | 4 | 10 |

After the loop, `i` keeps its last value, 4. (If the loop runs zero times, the loop
variable is never created at all.)

## `range` in depth

The function **`range`** produces a sequence of whole numbers. It has three forms:

| Call | Numbers produced | Meaning |
|---|---|---|
| `range(5)` | 0, 1, 2, 3, 4 | from 0 up to, but **not including**, 5 |
| `range(2, 6)` | 2, 3, 4, 5 | from 2 up to, but not including, 6 |
| `range(0, 20, 5)` | 0, 5, 10, 15 | from 0, in steps of 5, stopping before 20 |
| `range(10, 0, -3)` | 10, 7, 4, 1 | counting **down** in steps of 3, stopping before 0 |

The arguments are called **start** (default 0), **stop**, and **step** (default 1). A
`range` does not store all its numbers; it produces them one at a time as the loop asks
for them, so `range(1_000_000_000)` uses almost no memory. To *see* all the numbers at
once, wrap it in `list(...)`, which makes a **list** (a sequence you will study properly
in prog-112):

```python run
print(list(range(5)))
print(list(range(2, 6)))
print(list(range(0, 20, 5)))
print(list(range(10, 0, -3)))
print(list(range(5, 2)))         # start is already past stop: empty
print(list(range(5, 2, -1)))     # counting down works with a negative step
```

### Why stop is excluded

The rule "start is included, stop is excluded" makes `range` a **half-open interval**,
written $[\text{start}, \text{stop})$ in maths. It seems odd at first, but it has three
lovely consequences:

1. `range(n)` has **exactly n items**: `range(5)` is 0 to 4, five numbers. In general,
   with step 1, `range(a, b)` has `b - a` items.
2. Ranges join without gaps or overlaps: `range(0, 5)` followed by `range(5, 10)` covers
   0 to 9 exactly once.
3. It matches positions in a string, which start at 0: a string of length `n` has
   positions `range(n)`.

The computer scientist Edsger Dijkstra wrote a famous one-page note, *Why numbering should
start at zero*, arguing for exactly this convention.

```python run
print(len(range(5)), len(range(2, 6)), len(range(0, 20, 5)))
word = "python"
for i in range(len(word)):
    print(i, word[i])
```

Here `word[i]` is **indexing** (from found-101): the character at position `i`, counting
from 0. `len(word)` is 6, so `range(len(word))` is exactly the valid positions 0 to 5.

:::definition Counting the items in a range
With a positive step $s$, `range(a, b, s)` produces $a, a + s, a + 2s, \dots$ while the
value is less than $b$. The number of items is
$$\max\!\left(0, \left\lceil \frac{b - a}{s} \right\rceil\right),$$
where $\lceil x \rceil$ (the **ceiling**) rounds up to a whole number. For example
`range(0, 20, 5)` has $\lceil 20/5 \rceil = 4$ items, and `range(1, 10, 3)` (1, 4, 7) has
$\lceil 9/3 \rceil = 3$. For a negative step the numbers go down while they are
*greater* than $b$.
:::

A few things `range` refuses to do:

```python run expect-error
print(list(range(1, 10, 0)))    # ValueError: a step of 0 would never get anywhere
```

```python run expect-error
print(list(range(0, 1, 0.1)))   # TypeError: range only works with whole numbers
```

For steps like 0.1, loop over whole numbers and divide: `for k in range(11): x = k / 10`.

:::example Sum of the first n squares
**Problem.** Compute $1^2 + 2^2 + \dots + n^2$ for $n = 10$, and check it against the
formula $\frac{n(n+1)(2n+1)}{6}$.

**Plan.** Start a running total at 0. For each `k` from 1 to `n` inclusive, add `k * k`.
"1 to n inclusive" is `range(1, n + 1)`, because the stop is excluded.

**Solution.**

```python run
n = 10
total = 0
for k in range(1, n + 1):
    total += k * k
print("Loop:", total)
print("Formula:", n * (n + 1) * (2 * n + 1) // 6)
```

**Trace** (first and last rows):

| Iteration | `k` | `k * k` | `total` after |
|---|---|---|---|
| 1 | 1 | 1 | 1 |
| 2 | 2 | 4 | 5 |
| 3 | 3 | 9 | 14 |
| … | … | … | … |
| 9 | 9 | 81 | 285 |
| 10 | 10 | 100 | 385 |

**Check.** Both lines print 385. The loop ran exactly `len(range(1, 11)) = 10` times.
Writing `range(1, n)` would be an off-by-one error that misses $10^2$, giving 285.
:::

## Looping over strings and other sequences

A `for` loop can go over anything that produces items one at a time; such a thing is
called an **iterable**. A `range` is one; a **string** is another, producing its
characters one by one:

```python run
for ch in "Thuwal":
    print(ch)
```

Often you want the characters on one line. `print` normally ends with a new line, but its
`end` argument changes that:

```python run
for ch in "loop":
    print(ch, end="-")
print()          # finish the line
for i in range(5):
    print(i, end=" ")
print()
```

You can also loop over a few values written directly in square brackets. This is a
**list literal**; you will study lists properly in prog-112, but looping over one is
easy:

```python run
for planet in ["Mercury", "Venus", "Earth"]:
    print(planet, "has", len(planet), "letters")
for t in [21.5, 23.0, 19.8]:
    print(t, "degrees is", round(t * 9 / 5 + 32, 1), "Fahrenheit")
```

Looping over the items directly (`for ch in word`) is simpler and less error-prone than
looping over positions (`for i in range(len(word))`). Use positions only when you really
need them, for example to compare a character with its neighbour.

:::aside Both at once: `enumerate`
If you need each item *and* its position, `enumerate` gives you both:

```python run
for position, ch in enumerate("abc"):
    print(position, ch)
```

`for position, ch in ...` unpacks each pair into two variables. You will see this
pattern often in real Python code.
:::

:::example Counting vowels
**Problem.** Count the vowels (a, e, i, o, u, in either case) in the sentence
`"Programs must be written for people to read"`.

**Plan.** Loop over the characters. For each one, convert it to lower case and check
whether it is one of the five vowels; if so, add 1 to a counter. The operator `in` tests
whether one string appears inside another: `"e" in "aeiou"` is `True`.

**Solution.**

```python run
sentence = "Programs must be written for people to read"
vowels = 0
for ch in sentence:
    if ch.lower() in "aeiou":
        vowels += 1
print("Vowels:", vowels)
```

**Trace** for the first word, `"Programs"`:

| `ch` | `ch.lower()` | in `"aeiou"`? | `vowels` |
|---|---|---|---|
| `P` | `p` | no | 0 |
| `r` | `r` | no | 0 |
| `o` | `o` | yes | 1 |
| `g` | `g` | no | 1 |
| `r` | `r` | no | 1 |
| `a` | `a` | yes | 2 |
| `m` | `m` | no | 2 |
| `s` | `s` | no | 2 |

**Check.** Count by hand: Pr**o**gr**a**ms (2), m**u**st (1), b**e** (1), wr**i**tt**e**n (2),
f**o**r (1), p**eo**pl**e** (3), t**o** (1), r**ea**d (2): 13 vowels. The program prints 13.
The quotation is from the classic textbook *Structure and Interpretation of Computer
Programs* by Abelson and Sussman.
:::

## `for` or `while`?

Every `for` loop over a range can be written as a `while` loop:

| `for` | equivalent `while` |
|---|---|
| `for i in range(a, b):` | `i = a` |
| `    body` | `while i < b:` |
| | `    body` |
| | `    i += 1` |

The `for` version is shorter and cannot forget the update. So the rule of thumb is:

* Use **`for`** for **definite iteration**: you know what you are looping over (the
  numbers 1 to n, the characters of a string, the items of a list), even if *how many*
  depends on the data.
* Use **`while`** for **indefinite iteration**: you loop until something happens (the
  user types `done`, the balance reaches 2,000, the guess is close enough), and you
  cannot know in advance when.

One difference trips people up. In a `for` loop, changing the loop variable inside the
body does **not** change which item comes next: the next item is fetched fresh from the
range.

```python run
for i in range(4):
    print("got", i)
    i = 100            # has no effect on the next iteration
print("done")
```

In a `while` loop, by contrast, changing the loop variable changes everything, because
the condition tests it. If you need to skip ahead unpredictably, use a `while` loop.

:::example A savings table
**Problem.** Print a table of the balance at the end of each of the first 5 years for
1,000 riyals at 5% interest, then the total interest earned.

**Plan.** This is definite iteration: exactly 5 years. Use `for year in range(1, 6)`.
Each year multiply the balance by 1.05 and print a row. f-strings (found-101) format the
numbers: `{balance:9.2f}` means "as a float with 2 decimals, in a column 9 wide".

**Solution.**

```python run
balance = 1000.0
print("Year   Balance")
for year in range(1, 6):
    balance *= 1.05
    print(f"{year:4}  {balance:9.2f}")
print(f"Interest earned: {balance - 1000:.2f}")
```

**Check.** Year 1 is 1050.00 and year 2 is 1102.50, as in lesson 3. Year 5 is
$1000 \times 1.05^5 = 1276.28$, and the interest is 276.28. Compare this with lesson 3's
doubling program: there we did not know how many years, so we used `while`; here we do,
so `for` is the natural choice.
:::

## Common mistakes

:::warning What goes wrong with `for` and `range`
1. **Forgetting that stop is excluded.** `range(1, 10)` stops at 9. For 1 to n inclusive,
   write `range(1, n + 1)`.
2. **Counting down without a negative step.** `range(10, 0)` is empty, so the loop
   silently does nothing. Write `range(10, 0, -1)` (which stops at 1) or
   `range(10, -1, -1)` (which includes 0).
3. **Looping over a number.** `for i in 10:` gives
   `TypeError: 'int' object is not iterable`. You meant `range(10)`.
4. **Resetting the total inside the loop.** `total = 0` must come *before* the loop, or
   it is reset on every iteration.
5. **Expecting `i = ...` inside a `for` body to change the next iteration.** It does not.
6. **Float steps.** `range` only accepts whole numbers. Loop over integers and divide.
7. **Using `range(len(s))` when you only need the characters.** `for ch in s` is simpler.
:::

:::quiz Quick check
- q: "Which numbers does `range(3, 12, 4)` produce?"
  options: ["`3, 7, 11`", "`3, 7, 11, 15`", "`3, 7`", "`4, 8`"]
  answer: A
  solution: |
    1. Start at 3, add 4 each time: 3, 7, 11, 15, ...
    2. Keep only values less than the stop, 12: 3, 7 and 11. 15 is not less than 12.
    3. So the answer is **3, 7, 11** (A). B includes 15, which is past the stop; C stops too early (11 < 12, so it is included); D starts from the step instead of the start.
- q: "Which of these produce exactly the numbers 0, 2, 4, 6, 8? Select all that apply."
  type: multi
  options: ["`range(0, 10, 2)`", "`range(0, 9, 2)`", "`range(0, 8, 2)`", "`range(10, 0, -2)`", "`range(0, 11, 2)`"]
  answer: [A, B]
  solution: |
    1. A: from 0 in steps of 2 while less than 10: 0, 2, 4, 6, 8. Correct.
    2. B: while less than 9: 0, 2, 4, 6, 8 (10 is not reached, and 9 is never a value anyway). Correct: different stops can give the same numbers.
    3. C: while less than 8: 0, 2, 4, 6. The 8 is excluded, so it is wrong.
    4. D: counts down: 10, 8, 6, 4, 2. Wrong numbers and wrong order.
    5. E: while less than 11: 0, 2, 4, 6, 8, 10. One number too many.
    6. So the answer is **A and B**.
- q: "What does this print?"
  code: |
    s = 0
    for k in range(1, 10, 2):
        s += k
    print(s)
  options: ["`25`", "`45`", "`20`", "`16`"]
  answer: A
  solution: |
    1. `range(1, 10, 2)` produces 1, 3, 5, 7, 9 (each odd number below 10).
    2. Add them: 1 + 3 = 4, + 5 = 9, + 7 = 16, + 9 = 25.
    3. It prints **25**. B is the sum of 1 to 9; D forgets the last item 9 (an off-by-one slip).
- q: "How many times does `print` run in `for ch in \"a b\": print(ch)`?"
  options: ["2", "3", "1", "4"]
  answer: B
  solution: |
    1. A `for` loop over a string visits every character.
    2. `"a b"` has three characters: `a`, a space, and `b`.
    3. So `print` runs **3** times (one of the lines it prints looks empty because it is a space). A forgets that a space is a character.
:::

## Exercises

:::exercise [easy] Multiples of 3 or 5
Set `total` to the sum of all the natural numbers below 1000 that are multiples of 3 or
of 5. (This is problem 1 of *Project Euler*, a famous collection of maths programming
puzzles.)

```python starter
total = 0
# your loop here
print(total)
```
```python tests
assert total == 233168, "the sum should be 233168, got " + str(total)
```

:::solution
```python
total = 0
for n in range(1, 1000):
    if n % 3 == 0 or n % 5 == 0:
        total += n
print(total)
```
"Below 1000" means up to 999, which is exactly what `range(1, 1000)` gives. Using `or`
means numbers like 15 that are multiples of both are counted once, not twice.
:::
:::

:::exercise [easy] Factorial with `for`
Set `fact` to $n! = 1 \times 2 \times \dots \times n$ using a `for` loop.

```python starter
n = 10
# your code here
print(fact)
```
```python tests
assert fact == 3628800, "10! = 3628800, got " + str(fact)
```

:::solution
```python
n = 10
fact = 1
for k in range(2, n + 1):
    fact *= k
print(fact)
```
A product starts at 1 (multiplying by 1 changes nothing). Starting the range at 2 skips
the useless multiplication by 1, and `n + 1` makes sure `n` itself is included. For
`n = 0` the loop does not run and `fact` stays 1, which is correct: $0! = 1$.
:::
:::

:::exercise [easy] Countdown with `range`
Build the string `"10 9 8 7 6 5 4 3 2 1 "` (each number followed by a space) in `text`,
using a single `for` loop over a `range` with a negative step.

```python starter
text = ""
# your loop here
print(text)
```
```python tests
assert text == "10 9 8 7 6 5 4 3 2 1 ", "got " + repr(text)
```

:::solution
```python
text = ""
for n in range(10, 0, -1):
    text += str(n) + " "
print(text)
```
`range(10, 0, -1)` starts at 10 and stops *before* 0, so the last value is 1. Compare
lesson 3's `while` version: the `for` loop needs no separate counter and no update line.
:::
:::

:::exercise [medium] Reverse a string
Set `backwards` to the string `word` written backwards, using a loop (not slicing).

```python starter
word = "stressed"
# your code here
print(backwards)
```
```python tests
assert backwards == "desserts", "stressed backwards is desserts, got " + repr(backwards)
```

:::hint
Start with an empty string. For each character, put it at the **front** of the result:
`backwards = ch + backwards`.
:::

:::solution
```python
word = "stressed"
backwards = ""
for ch in word:
    backwards = ch + backwards
print(backwards)
```
Trace for `"abc"`: `""` → `"a"` → `"ba"` → `"cba"`. Adding each new character in front
reverses the order. An alternative loops over positions backwards,
`for i in range(len(word) - 1, -1, -1): backwards += word[i]`; notice how much harder it
is to get those three range arguments right.
:::
:::

:::exercise [medium] Count characters by kind
For the string `s`, set `letters`, `digits` and `spaces` to the number of letters,
digits and spaces in it. The string methods `ch.isalpha()` and `ch.isdigit()` test a
single character.

```python starter
s = "Flight SV 1172 departs at 14:35"
# your code here
print(letters, digits, spaces)
```
```python tests
assert letters == 17, "there are 17 letters, got " + str(letters)
assert digits == 8, "there are 8 digits, got " + str(digits)
assert spaces == 5, "there are 5 spaces, got " + str(spaces)
```

:::solution
```python
s = "Flight SV 1172 departs at 14:35"
letters = 0
digits = 0
spaces = 0
for ch in s:
    if ch.isalpha():
        letters += 1
    elif ch.isdigit():
        digits += 1
    elif ch == " ":
        spaces += 1
print(letters, digits, spaces)
```
Three counters, each starting at 0, and one `if`/`elif` chain inside one loop: a single
pass over the string answers all three questions. The colon is none of the three kinds,
so no branch counts it.
:::
:::

:::exercise [medium] Approximating pi
The Leibniz series says
$$\frac{\pi}{4} = 1 - \frac13 + \frac15 - \frac17 + \dots$$
Set `approx` to 4 times the sum of the first `n` terms. The term number `k` (starting
from 0) is $\frac{(-1)^k}{2k + 1}$.

```python starter
n = 100000
# your code here
print(approx)
```
```python tests
import math
assert abs(approx - math.pi) < 1e-4, "with 100000 terms, approx should be within 0.0001 of pi, got " + str(approx)
assert abs(approx - math.pi) > 1e-12, "use the series, not math.pi!"
```

:::solution
```python
n = 100000
total = 0.0
for k in range(n):
    total += (-1) ** k / (2 * k + 1)
approx = 4 * total
print(approx)
```
`range(n)` gives exactly `n` terms, numbered 0 to `n - 1`. `(-1) ** k` is 1 for even `k`
and -1 for odd `k`, which makes the signs alternate. The series converges very slowly:
the error after `n` terms is about $1/n$, so 100,000 terms give only about 5 correct
digits. In the Numerical Methods track you will meet series that gain a digit per term.
:::
:::

:::exercise [hard] FizzBuzz
For each number from 1 to `n`, write `Fizz` if it is divisible by 3, `Buzz` if by 5,
`FizzBuzz` if by both, and otherwise the number itself. Join the results with single
spaces into the string `result` (no space at the end). This is a famous interview
question: it checks that you can combine loops, conditions and edge cases.

```python starter
n = 15
# your code here
print(result)
```
```python tests
assert result == "1 2 Fizz 4 Buzz Fizz 7 8 Fizz Buzz 11 Fizz 13 14 FizzBuzz", "got " + repr(result)
```

:::hint
Test "divisible by both" first (why?). To avoid a trailing space, add a space *before*
every word except the first: `if i > 1: result += " "`.
:::

:::solution
```python
n = 15
result = ""
for i in range(1, n + 1):
    if i > 1:
        result += " "
    if i % 15 == 0:
        result += "FizzBuzz"
    elif i % 3 == 0:
        result += "Fizz"
    elif i % 5 == 0:
        result += "Buzz"
    else:
        result += str(i)
print(result)
```
The `FizzBuzz` test must come first: 15 is also divisible by 3, and in an `elif` chain the
first true branch wins (lesson 2), so testing 3 first would print `Fizz`. Divisible by 3
and by 5 is the same as divisible by 15 because 3 and 5 share no factor. The separator
trick, "add a space before every item but the first", is worth remembering; in prog-112
you will meet `" ".join(...)`, which does it for you.
:::
:::

:::exercise [hard] Fibonacci numbers
The Fibonacci numbers start $F_0 = 0$, $F_1 = 1$, and each next one is the sum of the two
before: 0, 1, 1, 2, 3, 5, 8, 13, … Set `fib` to $F_n$ using a `for` loop and two
variables (no lists).

```python starter
n = 30
# your code here
print(fib)
```
```python tests
assert fib == 832040, "F(30) = 832040, got " + str(fib)
```

:::hint
Keep `a` and `b` as two consecutive Fibonacci numbers, starting with $F_0, F_1$. Each
iteration moves the pair one step along: `a, b = b, a + b`. After `n` steps, `a` is $F_n$.
:::

:::solution
```python
n = 30
a, b = 0, 1
for _ in range(n):
    a, b = b, a + b
fib = a
print(fib)
```
Invariant: after `k` iterations, `a` is $F_k$ and `b` is $F_{k+1}$. It holds at the start
(`k = 0`: 0 and 1), and each simultaneous assignment moves both one step, so after `n`
iterations `a` is $F_n$. The loop variable is not used in the body, so it is named `_`,
the usual Python signal for "I don't need this value". Without simultaneous assignment
you would need a temporary variable: `t = a + b; a = b; b = t`.
:::
:::

:::exercise [hard] Caesar cipher
Julius Caesar hid messages by shifting each letter 3 places along the alphabet (a → d,
x → a, wrapping round at the end). Set `secret` to `message` shifted by `shift`, for
lower-case letters; leave every other character (spaces, punctuation) unchanged. Use
`ord(ch)` (a character's code; `ord("a")` is 97) and `chr(code)` (the character with
that code).

```python starter
message = "attack at dawn!"
shift = 3
# your code here
print(secret)
```
```python tests
assert secret == "dwwdfn dw gdzq!", "got " + repr(secret)
```

:::hint
Turn a letter into its position 0 to 25 with `ord(ch) - ord("a")`, add the shift, wrap
with `% 26`, and turn it back with `chr(position + ord("a"))`.
:::

:::solution
```python
message = "attack at dawn!"
shift = 3
secret = ""
for ch in message:
    if "a" <= ch <= "z":
        position = ord(ch) - ord("a")
        new_position = (position + shift) % 26
        secret += chr(new_position + ord("a"))
    else:
        secret += ch
print(secret)
```
The chained comparison `"a" <= ch <= "z"` (lesson 1) tests for a lower-case letter using
character codes. `% 26` makes the alphabet wrap: `w` is position 22, plus 3 is 25 (`z`),
but `x` is 23, plus 3 is 26, and `26 % 26` is 0 (`a`). To decrypt, use `shift = -3`:
Python's `%` always gives a result from 0 to 25 for a positive divisor, even for negative
numbers, so the wrap works backwards too. The Security track shows how to break this
cipher in seconds by counting letters.
:::
:::

:::summary
- `for x in iterable:` runs the body once per item, with `x` set to each item in turn. No initialise/test/update is needed, so `for` loops rarely run forever.
- `range(stop)`, `range(start, stop)`, `range(start, stop, step)`: start included, stop **excluded** (half-open). `range(n)` has n items; `range(1, n + 1)` is 1 to n.
- Count down with a negative step: `range(10, 0, -1)` is 10 to 1. A step of 0 or a float argument is an error. `list(range(...))` shows the numbers.
- Strings are iterable: `for ch in s` visits each character. `for x in [a, b, c]` visits a few given values. `print(..., end=" ")` keeps output on one line.
- Prefer looping over items to looping over positions; use `range(len(s))` or `enumerate` only when you need the position.
- Use `for` for definite iteration (you know what to loop over), `while` for indefinite iteration (loop until something happens). Reassigning the loop variable in a `for` body does not affect the next iteration.
:::
