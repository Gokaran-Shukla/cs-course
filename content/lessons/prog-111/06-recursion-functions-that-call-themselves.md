---
title: "Recursion: functions that call themselves"
minutes: 60
objectives:
  - "Explain what recursion is and identify the base case and recursive case of a recursive function"
  - "Trace a recursive call by drawing the call stack as it grows and unwinds"
  - "Write recursive functions for factorial, power, sum of digits and string problems"
  - "Explain why naive recursive Fibonacci is slow by counting its calls"
  - "Diagnose and fix a `RecursionError`, and choose between recursion and a loop"
---

How many ways can you arrange 4 books on a shelf? Any of the 4 can go first. Once it's
placed, you are left with exactly the same problem, only smaller: arrange the remaining 3
books. So the answer for 4 books is $4 \times$ (the answer for 3 books), the answer for 3 is
$3 \times$ (the answer for 2), and so on, down to 1 book, which can be arranged in only one
way. You have just solved a problem by describing it **in terms of a smaller version of
itself**. That way of thinking is called **recursion**, and it is one of the most beautiful
ideas in computer science. With it you can write in four lines programs that would take
twenty with loops, and you will need it later for trees, sorting, searching, parsing and
much more. This lesson teaches you to write recursive functions, and, just as important, to
see exactly what the computer does when it runs them.

## A function that calls itself

You know that a function can call other functions. It can also call **itself**. A function
that does so is a **recursive function**, and the call to itself is a **recursive call**.
Here's the simplest example:

```python run
def countdown(n):
    if n == 0:
        print("Liftoff!")
    else:
        print(n)
        countdown(n - 1)

countdown(3)
```

Follow the flow of execution:

1. `countdown(3)`: 3 is not 0, so print `3` and call `countdown(2)`.
2. `countdown(2)`: print `2`, call `countdown(1)`.
3. `countdown(1)`: print `1`, call `countdown(0)`.
4. `countdown(0)`: `n == 0`, so print `Liftoff!` and **don't** call anything. This call ends.
5. Now each earlier call, which was waiting for its recursive call to finish, ends in turn.

The idea "a function calling itself" can sound like a paradox, like a dictionary that
defines a word using the same word. It isn't, for one reason: **each call works on a smaller
problem**, and there is a smallest problem that is answered directly, without another call.

## Base case and recursive case

Every correct recursive function has two parts:

* a **base case**: an input simple enough to answer **directly**, with no recursive call
  (here, `n == 0`);
* a **recursive case**: for every other input, the function calls itself on a **smaller**
  input, and uses the result to build its own answer.

The recursive case must always move **towards** the base case. If it doesn't, the calls never
stop.

Now the book problem. The number of ways to arrange $n$ items is called **$n$ factorial**,
written $n!$. Mathematicians define it recursively:

$$
n! = \begin{cases} 1 & \text{if } n = 0 \\ n \times (n-1)! & \text{if } n > 0 \end{cases}
$$

(Why is $0! = 1$? There is exactly one way to arrange no books: do nothing. It also makes the
formula work, since $1! = 1 \times 0! = 1$.) The Python translates the definition almost word for
word:

```python run
def factorial(n):
    if n == 0:                       # base case
        return 1
    return n * factorial(n - 1)     # recursive case

print(factorial(4))
print(factorial(10))
for k in range(6):
    print(k, factorial(k))
```

This is the great appeal of recursion: when a problem is *defined* recursively, the code is
the definition.

## What really happens: the call stack

In lesson 3 you saw that every call gets its own **frame** holding its local variables, and
that frames are stacked on the **call stack**. Recursion uses exactly the same machinery.
Calling `factorial` from inside `factorial` simply pushes another frame, with its own `n`.
There is no confusion between the different `n`s, because each lives in its own frame.

Here's `factorial(4)` as the stack **grows** (each call is waiting for the one above it):

```text
 call factorial(4)          call factorial(3)          ...            call factorial(0)

                                                                     +----------------+
                                                                     | n = 0          |  base case!
                                                                     +----------------+
                                                                     | n = 1  1 * ?   |
                                                     ...             +----------------+
                                                                     | n = 2  2 * ?   |
                            +----------------+                       +----------------+
                            | n = 3  3 * ?   |                       | n = 3  3 * ?   |
 +----------------+         +----------------+                       +----------------+
 | n = 4  4 * ?   |         | n = 4  4 * ?   |                       | n = 4  4 * ?   |
 +----------------+         +----------------+                       +----------------+
 | global         |         | global         |                       | global         |
 +----------------+         +----------------+                       +----------------+
```

Five frames for `factorial` exist at once, each with a different `n`, and four of them are
paused in the middle of the expression `n * factorial(n - 1)`, waiting for the `?` to be
filled in. Then the base case returns 1 and the stack **unwinds**: each frame receives the
value it was waiting for, finishes its multiplication, returns, and disappears.

```text
 factorial(0) returns 1                           (frame for n=0 removed)
 factorial(1) computes 1 * 1 = 1, returns 1       (frame for n=1 removed)
 factorial(2) computes 2 * 1 = 2, returns 2
 factorial(3) computes 3 * 2 = 6, returns 6
 factorial(4) computes 4 * 6 = 24, returns 24     (back to the caller)
```

You can also see it as a chain of substitutions, like algebra:

```text
factorial(4)
= 4 * factorial(3)
= 4 * (3 * factorial(2))
= 4 * (3 * (2 * factorial(1)))
= 4 * (3 * (2 * (1 * factorial(0))))
= 4 * (3 * (2 * (1 * 1)))          <- the base case stops the expansion
= 24
```

Let's make Python draw this for us. This version takes an extra `depth` parameter (with a
default, as in lesson 5) purely so that it can indent its messages to show how deep the stack
is:

```python run
def factorial(n, depth=0):
    indent = "    " * depth
    print(indent + "factorial(" + str(n) + ") called")
    if n == 0:
        print(indent + "base case, return 1")
        return 1
    result = n * factorial(n - 1, depth + 1)
    print(indent + "factorial(" + str(n) + ") returns " + str(result))
    return result

factorial(4)
```

Read the output as a picture: the indentation going right is the stack growing, and coming
back left is the stack unwinding. Notice that **all the multiplication happens on the way
back**, after the base case.

## Thinking recursively: the leap of faith

Tracing every frame is great for understanding, but it is not how experienced programmers
*write* recursive functions. They use a three-step recipe, sometimes called the
**recursive leap of faith**:

1. **Base case.** What is the simplest input, and what is its answer?
2. **Trust.** *Assume* the function already works for any smaller input. Don't trace it; trust
   it, exactly as you trust `len` or `print`.
3. **Combine.** How do you build the answer for the full input from the answer for a smaller
   one?

If the base case is right, and the combine step is right *assuming smaller calls are right*,
then the whole function is right. (This is the same logic as **proof by induction** in
mathematics, which you'll meet in the *Discrete mathematics* module.)

Let's apply the recipe to computing $b^e$ (for a whole number $e \ge 0$) without the `**`
operator:

1. **Base case:** $b^0 = 1$.
2. **Trust:** assume `power(b, e - 1)` correctly gives $b^{e-1}$.
3. **Combine:** $b^e = b \times b^{e-1}$.

```python run
def power(b, e):
    if e == 0:
        return 1
    return b * power(b, e - 1)

print(power(2, 10), power(3, 4), power(7, 0))
```

:::example Sum of the digits
**Problem.** Write a recursive function `sum_digits(n)` that returns the sum of the decimal
digits of a non-negative whole number. For example, `sum_digits(4096)` is $4 + 0 + 9 + 6 = 19$.

**Plan.** Use the recipe. Two facts about decimal numbers help: `n % 10` is the **last digit**
(`4096 % 10` is 6) and `n // 10` is the number **with its last digit removed** (`4096 // 10` is
409).

1. **Base case:** a single-digit number (`n < 10`) is its own digit sum.
2. **Trust:** assume `sum_digits(n // 10)` correctly sums all the digits except the last.
3. **Combine:** add the last digit: `n % 10 + sum_digits(n // 10)`.

**Solution.**

```python run
def sum_digits(n):
    if n < 10:
        return n
    return n % 10 + sum_digits(n // 10)

print(sum_digits(4096))
print(sum_digits(7))
print(sum_digits(999999))
```

**Check.** Trace by substitution:

```text
sum_digits(4096)
= 6 + sum_digits(409)
= 6 + (9 + sum_digits(40))
= 6 + (9 + (0 + sum_digits(4)))
= 6 + (9 + (0 + 4))                 <- base case: 4 < 10
= 19
```

Also, `sum_digits(999999)` should be $6 \times 9 = 54$. ✓ Each recursive call removes one
digit, so the input always gets smaller and must eventually have a single digit: the
recursion is guaranteed to stop.
:::

:::example Reversing a string
**Problem.** Write `reverse(s)` that returns the string `s` backwards, using recursion and no
slicing tricks such as `s[::-1]`.

**Plan.** For strings, "smaller" means **shorter**. `s[0]` is the first character and
`s[1:]` is everything after it (a **slice**: from position 1 to the end).

1. **Base case:** the empty string `""` reversed is `""`. (A one-character string would also
   work as a base case, but the empty one is simpler and handles `reverse("")` too.)
2. **Trust:** assume `reverse(s[1:])` correctly reverses all but the first character.
3. **Combine:** the first character must end up **last**: `reverse(s[1:]) + s[0]`.

**Solution.**

```python run
def reverse(s):
    if s == "":
        return ""
    return reverse(s[1:]) + s[0]

print(reverse("stressed"))
print(reverse("a"))
print(repr(reverse("")))
```

**Check.**

```text
reverse("abc")
= reverse("bc") + "a"
= (reverse("c") + "b") + "a"
= ((reverse("") + "c") + "b") + "a"
= (("" + "c") + "b") + "a"
= "cba"
```

`"stressed"` reversed is `"desserts"`. ✓ (`repr` shows the empty string with its quotes, so
you can see that it is there.)
:::

## Fibonacci, and the cost of repeated work

The **Fibonacci numbers** start 0, 1, and then each number is the sum of the two before it:
0, 1, 1, 2, 3, 5, 8, 13, 21, ... They turn up in rabbit populations (Fibonacci's original
1202 puzzle), sunflower spirals and the analysis of algorithms. Their definition is
recursive with **two** base cases and **two** recursive calls:

$$
F(0) = 0, \qquad F(1) = 1, \qquad F(n) = F(n-1) + F(n-2) \text{ for } n \ge 2
$$

```python run
def fib(n):
    if n < 2:              # base cases: fib(0) = 0, fib(1) = 1
        return n
    return fib(n - 1) + fib(n - 2)

for k in range(11):
    print(k, fib(k))
```

It's correct and elegant. But try `fib(35)` and you'll wait several seconds; `fib(50)` would
take hours. Why? Draw the **call tree** for `fib(5)`: each call that isn't a base case
splits into two more calls.

```text
                              fib(5)
                  ______________|______________
                 |                             |
              fib(4)                         fib(3)
          _______|_______                 _____|_____
         |               |               |           |
      fib(3)           fib(2)          fib(2)      fib(1)
     ___|___          ___|___         ___|___
    |       |        |       |       |       |
  fib(2)  fib(1)   fib(1)  fib(0)  fib(1)  fib(0)
  __|__
 |     |
fib(1) fib(0)
```

`fib(3)` is computed **twice**, `fib(2)` **three** times, and `fib(1)` five times. The function
keeps re-solving problems it has already solved. Let's count the calls with... a recursive
function! Calling `fib(n)` makes one call, plus all the calls made by `fib(n - 1)` and by
`fib(n - 2)`:

```python run
def fib_calls(n):
    """Return how many calls fib(n) makes in total, including itself."""
    if n < 2:
        return 1
    return 1 + fib_calls(n - 1) + fib_calls(n - 2)

for n in [5, 10, 15, 20, 25]:
    print("fib(" + str(n) + ") makes", fib_calls(n), "calls")
```

`fib(5)` makes 15 calls (count the tree!), and every 5 steps the number of calls grows about
11 times. Computing `fib(40)` this way would take over 300 million calls. This kind of growth,
where the work multiplies by a constant factor each time $n$ goes up by one, is called
**exponential**, and it is the enemy of fast programs. You'll learn to measure it precisely
in the module *Algorithmic thinking and efficiency*.

The lesson is not "recursion is slow". The lesson is: **recursion that solves the same
sub-problem many times is slow**. A loop that remembers the last two values needs only $n$
steps:

```python run
def fib_loop(n):
    a, b = 0, 1                 # F(0), F(1)
    for i in range(n):
        a, b = b, a + b         # slide the window along by one
    return a

print(fib_loop(10), fib_loop(50), fib_loop(100))
```

:::aside Going deeper: memoisation
You can keep the elegant recursive definition *and* make it fast, by having the function
remember answers it has already computed. This trick is called **memoisation**, and Python
provides it ready-made as a **decorator** (a line starting with `@` that wraps a function):

```python run
from functools import lru_cache

@lru_cache(maxsize=None)
def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)

print(fib(100))
```

Now each `fib(k)` is computed once and then looked up, so `fib(100)` is instant. This idea,
"solve each sub-problem once and reuse the answer", grows into a whole technique called
**dynamic programming**, which you'll study in *Algorithm design techniques*.
:::

## When recursion goes wrong

### No base case, or one you never reach

What if the recursion never stops? Each call adds a frame to the stack, and the stack can't
grow forever. Python sets a limit (normally 1,000 frames) and, when it is exceeded, stops
with a **`RecursionError`**:

```python run expect-error
def forever(n):
    return forever(n - 1)      # no base case!

forever(10)
```

```text
RecursionError: maximum recursion depth exceeded
```

The same happens if there *is* a base case but the input never reaches it. Our `factorial`
only stops at exactly 0, so a negative argument steps right past it: $-1, -2, -3, \dots$

```python run expect-error
def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)

factorial(-1)
```

When you see a `RecursionError`, ask three questions:

1. **Is there a base case?**
2. **Does every recursive call make the problem smaller?** (A call `f(n)` inside `f(n)`, or
   `f(n + 1)` when the base case is at 0, never gets closer.)
3. **Can every input reach the base case?** Here, negative numbers can't. A safer base case is
   `if n <= 0: return 1`, or better, reject negative input explicitly.

### Recursion that is simply too deep

Even a correct recursive function fails if the input needs more frames than the limit
allows:

```python run
import sys
print("The recursion limit is", sys.getrecursionlimit())
```

```python run expect-error
def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)

print(factorial(5000))    # needs about 5,000 frames
```

`factorial(5000)` is perfectly well defined; it just needs 5,000 frames at once. You *can*
raise the limit with `sys.setrecursionlimit`, but that is a sticking plaster: every frame uses
memory, and a very deep stack can crash the whole Python process. The real fixes are to
write the function with a loop, or to use a recursive algorithm that goes less deep (you'll
write one in the *Fast power* exercise below).

### Recursion or a loop?

Anything you can do with recursion you can also do with loops, and vice versa. So when should
you use which?

| Use recursion when... | Use a loop when... |
|---|---|
| the problem is defined recursively (factorial, Fibonacci, fractals) | you are simply repeating a step a known number of times |
| the data is nested: folders inside folders, expressions inside expressions, trees | the data is a flat sequence (a string, a range of numbers) |
| the problem splits into smaller *independent* parts (sorting halves, Towers of Hanoi) | the depth could be thousands or millions of levels |
| the recursive version is much clearer | the recursive version repeats work (naive Fibonacci) |

For counting down or summing 1 to $n$, a loop is the natural Python choice; we used such
examples here because they are the clearest way to *learn* recursion. In later modules you'll
meet problems, like walking a family tree or a folder hierarchy, where recursion is by far the
easiest tool.

:::warning Common mistakes
1. **Missing base case.** The function always calls itself, leading to `RecursionError`.
2. **A base case that some inputs skip past**, like `n == 0` with a negative or non-integer
   `n`. Use `<=`, or check the input.
3. **The recursive call doesn't shrink the problem**: `f(n)` calling `f(n)`, or calling with
   the same string instead of `s[1:]`.
4. **Forgetting to `return` the recursive result.** Writing `factorial(n - 1)` on its own line,
   or `n * factorial(n - 1)` without `return`, makes the function return `None`, and the caller
   then fails with `TypeError: unsupported operand type(s) for *: 'int' and 'NoneType'`.
5. **Printing instead of returning** in the base case. The base case's value must be
   *returned* so the waiting frames can use it.
6. **Ignoring repeated work.** Two recursive calls on overlapping sub-problems (like naive
   Fibonacci) can make the number of calls explode. Count calls, or use a loop or memoisation.
7. **Using recursion for very long inputs.** Recursion depth grows with the input; a string
   of 10,000 characters processed one character per call will exceed the limit.
:::

:::quiz Quick check
- q: "What does `mystery(4)` return?"
  code: |
    def mystery(n):
        if n == 0:
            return 0
        return n + mystery(n - 1)
  options: ["`4`", "`10`", "`24`", "`0`"]
  answer: B
  solution: |
    1. Substitute: `mystery(4) = 4 + mystery(3)`.
    2. `= 4 + (3 + mystery(2)) = 4 + (3 + (2 + mystery(1)))`.
    3. `= 4 + (3 + (2 + (1 + mystery(0)))) = 4 + 3 + 2 + 1 + 0`.
    4. That is **10**: the function sums 1 to n. 24 would be the product (factorial); 0 is just the base case's value; 4 ignores the recursion.
- q: "At the deepest point of evaluating `factorial(3)` (with base case `n == 0`), how many `factorial` frames are on the call stack?"
  options: ["1", "3", "4", "Python reuses one frame for all calls"]
  answer: C
  solution: |
    1. `factorial(3)` calls `factorial(2)`, which calls `factorial(1)`, which calls `factorial(0)`.
    2. None of them can finish until `factorial(0)` returns, so all are on the stack at once.
    3. That is frames for n = 3, 2, 1 and 0: **4** frames.
    4. 3 forgets the base-case call. Python does not reuse frames (D): each call has its own `n`.
- q: "Which of these recursive functions will raise `RecursionError` for the call shown? Select all that apply."
  type: multi
  options: ["`def f(n): return f(n - 1)` called as `f(5)`", "`def g(n): return 1 if n == 0 else g(n - 2)` called as `g(5)`", "`def h(n): return 1 if n <= 0 else h(n - 2)` called as `h(5)`", "`def k(s): return 0 if s == '' else 1 + k(s[1:])` called as `k('abc')`"]
  answer: [A, B]
  solution: |
    1. A has no base case at all: it recurses forever, so `RecursionError`.
    2. B steps 5, 3, 1, -1, ... and never hits exactly 0: `RecursionError`.
    3. C steps 5, 3, 1, -1, and `-1 <= 0` stops it: returns 1.
    4. D removes one character per call: 'abc', 'bc', 'c', '' then stops, returning 3.
    5. So the answer is **A and B**.
- q: "Why is the naive recursive `fib(n)` slow for large n?"
  options: ["Because recursion in Python is always slower than loops", "Because it recomputes the same smaller Fibonacci numbers many times, so the number of calls grows exponentially", "Because the numbers become too large to add", "Because each call uses `print`"]
  answer: B
  solution: |
    1. Each call `fib(n)` makes two calls, `fib(n-1)` and `fib(n-2)`, and these overlap: `fib(n-2)` is also computed inside `fib(n-1)`.
    2. So the same values are computed again and again; the total number of calls grows exponentially (`fib(5)` makes 15 calls, `fib(25)` over 240,000): **B**.
    3. A is too general: recursion that doesn't repeat work (like `factorial`) is fine. C is wrong: Python integers can be as large as needed. D is wrong: there is no `print`.
:::

## Exercises

:::exercise [easy] Sum from 1 to n
Write a **recursive** function `sum_to(n)` that returns $1 + 2 + \dots + n$ for a whole
number `n >= 0` (with `sum_to(0) == 0`). No loops.

```python starter
def sum_to(n):
    pass
```
```python tests
assert sum_to(0) == 0, "base case"
assert sum_to(1) == 1
assert sum_to(4) == 10
assert sum_to(100) == 5050, "Gauss's famous sum"
```

:::hint
Base case: `n == 0` gives 0. Combine: the sum to `n` is `n` plus the sum to `n - 1`.
:::

:::solution
```python
def sum_to(n):
    if n == 0:
        return 0
    return n + sum_to(n - 1)
```
Leap of faith: if `sum_to(n - 1)` is right, adding `n` gives `sum_to(n)`. For `n = 100` this uses
101 frames, well within the limit. (The formula $\frac{n(n+1)}{2}$ gives the same answer
instantly: a reminder that the best solution isn't always a loop *or* recursion.)
:::
:::

:::exercise [easy] Countdown as a string
Write a recursive `countdown_text(n)` that **returns** (not prints) a countdown string. For
`n = 3` it returns `"3 2 1 Liftoff!"`; for `n = 0` it returns `"Liftoff!"`.

```python starter
def countdown_text(n):
    pass
```
```python tests
assert countdown_text(0) == "Liftoff!"
assert countdown_text(1) == "1 Liftoff!"
assert countdown_text(3) == "3 2 1 Liftoff!"
assert countdown_text(10).startswith("10 9 8")
```

:::solution
```python
def countdown_text(n):
    if n == 0:
        return "Liftoff!"
    return str(n) + " " + countdown_text(n - 1)
```
This is the `countdown` from the start of the lesson, rewritten to *return* its result. The
base case returns the final word; each recursive case puts its own number in front of the
shorter countdown.
:::
:::

:::exercise [easy] Recursive power
Write a recursive `power(b, e)` that returns $b^e$ for a whole number `e >= 0`, without using
`**` or `pow`.

```python starter
def power(b, e):
    pass
```
```python tests
assert power(2, 0) == 1, "anything to the power 0 is 1"
assert power(2, 10) == 1024
assert power(5, 3) == 125
assert power(-3, 3) == -27
assert power(1.5, 2) == 2.25
```

:::solution
```python
def power(b, e):
    if e == 0:
        return 1
    return b * power(b, e - 1)
```
Base case $b^0 = 1$; combine with $b^e = b \times b^{e-1}$. Each call reduces `e` by one, so
`power(2, 10)` makes 11 calls. The hard exercise *Fast power* below does far better.
:::
:::

:::exercise [medium] Count a character
Write a recursive `count_char(s, ch)` that returns how many times the single character `ch`
appears in the string `s`. No loops, and don't use the `count` method.

```python starter
def count_char(s, ch):
    pass
```
```python tests
assert count_char("banana", "a") == 3
assert count_char("banana", "z") == 0
assert count_char("", "a") == 0, "empty string"
assert count_char("aaaa", "a") == 4
assert count_char("Mississippi", "s") == 4
```

:::hint
Base case: the empty string contains no characters. Otherwise look at `s[0]`: it contributes
1 if it equals `ch`, else 0, and the rest of the string, `s[1:]`, is a smaller problem.
:::

:::solution
```python
def count_char(s, ch):
    if s == "":
        return 0
    if s[0] == ch:
        return 1 + count_char(s[1:], ch)
    return count_char(s[1:], ch)
```
Every call removes one character with `s[1:]`, so the string gets shorter until it is empty.
`ch` is passed along unchanged: not every argument needs to shrink, only the one that
measures the size of the problem.
:::
:::

:::exercise [medium] Palindromes
A **palindrome** reads the same forwards and backwards, like `"racecar"` or `"noon"`. Write a
recursive `is_palindrome(s)` that returns `True` or `False`. Don't use `reverse` or slicing
with `[::-1]`.

```python starter
def is_palindrome(s):
    pass
```
```python tests
assert is_palindrome("racecar") is True
assert is_palindrome("noon") is True, "even length"
assert is_palindrome("abca") is False
assert is_palindrome("a") is True, "one character"
assert is_palindrome("") is True, "the empty string reads the same both ways"
assert is_palindrome("ab") is False
```

:::hint
A string is a palindrome if its first and last characters match **and** the middle part
(`s[1:-1]`, everything except the first and last) is a palindrome. Strings of length 0 or 1
are the base case.
:::

:::solution
```python
def is_palindrome(s):
    if len(s) <= 1:
        return True
    if s[0] != s[-1]:
        return False
    return is_palindrome(s[1:-1])
```
Each call strips two characters, one from each end. The base case `len(s) <= 1` covers both
odd lengths (ending at one character) and even lengths (ending at the empty string). If the
ends ever differ we return `False` immediately, without recursing further.
:::
:::

:::exercise [medium] Digital root
Repeatedly summing the digits of a number until one digit is left gives its **digital
root**: $9875 \to 9+8+7+5 = 29 \to 2+9 = 11 \to 1+1 = 2$. Write `sum_digits(n)` (as in the
worked example) and a recursive `digital_root(n)` that uses it, for `n >= 0`.

```python starter
def sum_digits(n):
    pass

def digital_root(n):
    pass
```
```python tests
assert sum_digits(9875) == 29
assert digital_root(9875) == 2
assert digital_root(7) == 7, "a single digit is its own root"
assert digital_root(0) == 0
assert digital_root(999999999) == 9
assert digital_root(123456789) == 9
```

:::hint
`digital_root`: if `n < 10` the answer is `n`. Otherwise the digital root of `n` is the digital
root of `sum_digits(n)`, which is a smaller number.
:::

:::solution
```python
def sum_digits(n):
    if n < 10:
        return n
    return n % 10 + sum_digits(n // 10)

def digital_root(n):
    if n < 10:
        return n
    return digital_root(sum_digits(n))
```
`digital_root` is recursive, and it calls another recursive function to make its problem
smaller. For any number with two or more digits, the digit sum is smaller than the number,
so the recursion must reach a single digit. A curious fact you can check: the digital root of
a positive `n` is `1 + (n - 1) % 9`.
:::
:::

:::exercise [hard] Fast power
`power(b, e)` above makes `e + 1` calls, so `power(2, 5000)` hits the recursion limit. Write
`fast_power(b, e)` that needs only about $\log_2 e$ levels of recursion, using these facts for
whole `e >= 0`:

$$
b^0 = 1, \qquad b^e = \left(b^{e/2}\right)^2 \text{ if } e \text{ is even}, \qquad b^e = b \times b^{e-1} \text{ if } e \text{ is odd}.
$$

Don't use `**` or `pow`.

```python starter
def fast_power(b, e):
    pass
```
```python tests
assert fast_power(2, 0) == 1
assert fast_power(2, 10) == 1024
assert fast_power(3, 5) == 243, "odd exponent"
assert fast_power(7, 13) == 96889010407
assert fast_power(2, 5000) == 2 ** 5000, "must not exceed the recursion limit"
assert fast_power(10, 100) == 10 ** 100
```

:::hint
For an even `e`, compute `half = fast_power(b, e // 2)` **once** and return `half * half`.
Calling `fast_power(b, e // 2) * fast_power(b, e // 2)` would give the right answer but double
the work at every level.
:::

:::solution
```python
def fast_power(b, e):
    if e == 0:
        return 1
    if e % 2 == 0:
        half = fast_power(b, e // 2)
        return half * half
    return b * fast_power(b, e - 1)
```
Each even step **halves** `e`, and an odd step is always followed by an even one, so the depth
is at most about $2 \log_2 e$: for `e = 5000` that is under 30 levels instead of 5,001. This
algorithm, **exponentiation by squaring**, is used every time your browser sets up a secure
connection, where the exponents have hundreds of digits.
:::
:::

:::exercise [hard] Paths through a grid
A city is a grid of blocks. You start at the top-left corner and want to reach the corner
`rows` blocks down and `cols` blocks to the right, moving only **down** or **right**. Write a
recursive `grid_paths(rows, cols)` that returns the number of different routes.

```text
grid_paths(1, 2) == 3:   RRD   RDR   DRR
```

```python starter
def grid_paths(rows, cols):
    pass
```
```python tests
assert grid_paths(0, 0) == 1, "already there: one (empty) route"
assert grid_paths(0, 5) == 1, "a straight line: one route"
assert grid_paths(1, 2) == 3
assert grid_paths(2, 2) == 6
assert grid_paths(3, 3) == 20
assert grid_paths(5, 5) == 252
```

:::hint
Every route's first move is either down (leaving a `(rows - 1, cols)` grid) or right (leaving
`(rows, cols - 1)`). Add the two counts. Base case: if either `rows` or `cols` is 0, there is
only one route, straight along the edge.
:::

:::solution
```python
def grid_paths(rows, cols):
    if rows == 0 or cols == 0:
        return 1
    return grid_paths(rows - 1, cols) + grid_paths(rows, cols - 1)
```
This is the "split by the first choice" pattern: count the routes that start by going down,
plus those that start by going right; the two groups never overlap. Like Fibonacci, it makes
two overlapping calls and so repeats work (try `grid_paths(15, 15)` and wait). The answer is
also the binomial coefficient $\binom{rows + cols}{rows}$, for example $\binom{10}{5} = 252$,
which you'll meet in *Discrete mathematics*.
:::
:::

:::exercise [hard] Towers of Hanoi
In the **Towers of Hanoi** puzzle, `n` discs of different sizes sit on peg A, largest at the
bottom. Move them all to peg C, one disc at a time, never putting a larger disc on a smaller
one, using peg B as a spare. Write `hanoi_moves(n, source="A", target="C", spare="B")` that
returns the moves as a string such as `"A->B A->C B->C"` (moves separated by single spaces;
the empty string for `n = 0`).

```python starter
def hanoi_moves(n, source="A", target="C", spare="B"):
    pass
```
```python tests
assert hanoi_moves(0) == ""
assert hanoi_moves(1) == "A->C"
assert hanoi_moves(2) == "A->B A->C B->C"
assert hanoi_moves(3) == "A->C A->B C->B A->C B->A B->C A->C"
assert len(hanoi_moves(5).split()) == 31, "n discs need 2**n - 1 moves"
assert hanoi_moves(1, "X", "Y", "Z") == "X->Y"
```

:::hint
Leap of faith: to move `n` discs from source to target, (1) move the top `n - 1` discs from
source to **spare** (using target as the spare), (2) move the largest disc from source to
target, (3) move the `n - 1` discs from spare to target (using source as the spare). Be
careful to put spaces only *between* moves: treat `n == 1` as a base case too.
:::

:::solution
```python
def hanoi_moves(n, source="A", target="C", spare="B"):
    if n == 0:
        return ""
    if n == 1:
        return source + "->" + target
    first = hanoi_moves(n - 1, source, spare, target)
    middle = source + "->" + target
    last = hanoi_moves(n - 1, spare, target, source)
    return first + " " + middle + " " + last
```
The three steps are the whole algorithm; trusting the recursive calls is what makes it
possible to write without tracing hundreds of moves. The number of moves $M(n)$ satisfies
$M(n) = 2M(n-1) + 1$ with $M(0) = 0$, which gives $M(n) = 2^n - 1$: 31 moves for 5 discs. The
defaults let a casual caller write `hanoi_moves(3)`, while the recursion passes all four
arguments, swapping the roles of the pegs at each level.
:::
:::

:::summary
- A **recursive function** calls itself. It needs a **base case** answered directly and a **recursive case** that calls itself on a **smaller** input and combines the result.
- Each call gets its own **frame** on the **call stack**. The stack grows until the base case, then **unwinds** as each waiting call finishes its work.
- Write recursion with the **leap of faith**: get the base case right, trust the smaller call, and combine.
- Classic patterns: numbers shrink with `n - 1` or `n // 10`; strings shrink with `s[1:]` or `s[1:-1]`.
- Naive Fibonacci repeats work, so its number of calls grows **exponentially**; a loop or **memoisation** fixes it.
- A **`RecursionError`** means too many frames: a missing or unreachable base case, a call that doesn't shrink the problem, or an input that is simply too deep (limit about 1,000).
- Prefer recursion for naturally recursive or nested problems; prefer loops for simple repetition and very deep processing.
:::
