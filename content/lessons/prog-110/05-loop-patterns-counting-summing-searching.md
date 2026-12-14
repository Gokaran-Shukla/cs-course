---
title: "Loop patterns: counting, summing, searching"
minutes: 50
objectives:
  - "Recognise the accumulator, counter, search-with-flag, all/any and max/min patterns in code"
  - "Choose the right starting value for each pattern, including the identity element"
  - "Combine several patterns in a single pass over the data"
  - "Avoid the classic pattern bugs: a max that starts at 0, a flag that is reset, a division by a zero count"
---

A teacher has typed in the marks of a class: 72, 45, 88, 91, 60, 38, 77. She wants to
know four things. What is the average? How many students passed (50 or more)? What was
the top mark, and whose was it? Did anyone fail badly, below 40? Four different
questions, yet each answer comes from a loop with the same simple shape: set something
up **before** the loop, update it **inside** the loop, and use it **after** the loop.
Experienced programmers do not invent these loops each time; they recognise a handful of
**patterns** and fit them to the problem. This lesson teaches you the patterns that
cover most of the loops you will ever write.

## The shape of a pattern

Every pattern in this lesson has three parts:

```text
<initialise the result>            # BEFORE: a starting value
for item in data:
    <update the result using item> # INSIDE: once per item, often inside an if
<use the result>                   # AFTER: the answer is ready only now
```

The skill is choosing the right **starting value** and the right **update**. We will use
the marks as a running example, written as a list literal (lesson 4):

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
for m in marks:
    print(m, end=" ")
print()
print("There are", len(marks), "marks")
```

## The accumulator: summing and more

An **accumulator** is a variable that collects a running result as the loop goes: a
running total, a running product, a string being built up.

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
total = 0                  # initialise
for m in marks:
    total += m             # update
print("Total:", total)     # use
print("Average:", total / len(marks))
```

What should the accumulator start at? The value that **changes nothing** when you combine
it with the first item. Mathematicians call it the **identity element** of the operation:

| Accumulating with | Start at | Because |
|---|---|---|
| `+` (sum) | `0` | $0 + x = x$ |
| `*` (product) | `1` | $1 \times x = x$ |
| `+` on strings (joining) | `""` | `"" + s` is `s` |

Starting a product at 0 is a classic bug: everything times 0 is 0.

```python run
product = 1
for k in [2, 3, 7]:
    product *= k
print("Product:", product)

initials = ""
for name in ["Ada", "Grace", "Alan"]:
    initials += name[0]
print("Initials:", initials)
```

## The counter: how many?

A **counter** counts the items that satisfy a condition. It is an accumulator that adds
1 each time, but only inside an `if`:

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
passed = 0
for m in marks:
    if m >= 50:
        passed += 1
print(passed, "of", len(marks), "passed")
```

Two common slips: writing `passed += m` (that sums the passing marks rather than counting
them), and putting `passed = 0` inside the loop (resetting the count every time).

A counter and an accumulator together give an **average of the items that match**. Always
guard the division, because perhaps nothing matched:

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
total = 0
count = 0
for m in marks:
    if m >= 50:
        total += m
        count += 1
if count > 0:
    print("Average of the passing marks:", round(total / count, 2))
else:
    print("Nobody passed.")
```

## Searching: is there one? where is it? are they all?

### The flag pattern

To find out whether **any** item satisfies a condition, use a **flag**: a `bool`
variable that starts `False` ("not found yet") and is set to `True` when a match turns up.

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
found = False
for m in marks:
    if m < 40:
        found = True
print("Anyone below 40?", found)
```

The flag is **only ever set to `True` inside the loop**, never back to `False`. A very
common bug is to add `else: found = False`, so that a later non-matching item wipes out
an earlier match: the result then depends only on the *last* item.

### Where is it?

To know *where* the first match is, record its position. Use a value that cannot be a
real position, such as `-1`, to mean "not found". Only record the position if you have
not already found one, so that you keep the **first** match:

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
position = -1
for i in range(len(marks)):
    if marks[i] > 85 and position == -1:
        position = i
print("First mark above 85 is at position", position)
```

This loop keeps going after it has found the answer, which wastes time on long data. In
lesson 6 you will learn `break`, which stops a loop early.

### Every item: the "all" pattern

To check that **every** item satisfies a condition, flip the flag pattern: assume it is
true, and look for a **counterexample**.

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
all_passed = True
for m in marks:
    if m < 50:
        all_passed = False
print("Did everyone pass?", all_passed)
```

"Everyone passed" is the same as "nobody failed": this is De Morgan's law from lesson 1,
now applied to a whole collection. For an empty list, the "any" flag stays `False` and
the "all" flag stays `True`: in logic, every statement about the members of an empty
group is (vacuously) true.

:::tip Python already has some of these
For the simplest cases Python has built-ins: `sum(marks)`, `len(marks)`, `max(marks)`,
`min(marks)`, and the operator `in` (`38 in marks` is `True`). Use them in real code.
But real problems are rarely the simplest case: "the average of the passing marks", "the
student with the top mark", "the longest run of passing marks". For those you must
write the loop, and the patterns are how you write it quickly and correctly.
:::

## Best so far: maximum and minimum

To find the largest item, keep the **best so far** and replace it whenever you see
something better:

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
best = marks[0]               # start with the FIRST item
for m in marks:
    if m > best:
        best = m
print("Top mark:", best)
```

Why start with `marks[0]` and not with 0? Because 0 is not one of the data. If every
value were negative (temperatures in Siberia, say), a maximum that starts at 0 would
wrongly report 0:

```python run
temps = [-12, -5, -30, -8]
best = 0                     # WRONG starting value
for t in temps:
    if t > best:
        best = t
print("Wrong maximum:", best)

best = temps[0]              # RIGHT: start with real data
for t in temps:
    if t > best:
        best = t
print("Right maximum:", best)
```

If you need *where* the maximum is (this is called the **argmax**), track the position
too. With `>` a tie keeps the **first** best item; with `>=` it would keep the last.

```python run
names = ["Ali", "Bea", "Chen", "Dina", "Eve", "Femi", "Gus"]
marks = [72, 45, 88, 91, 60, 38, 77]
best_pos = 0
for i in range(1, len(marks)):
    if marks[i] > marks[best_pos]:
        best_pos = i
print("Top student:", names[best_pos], "with", marks[best_pos])
```

When the data arrive one at a time and there is no "first item" to start from (for
example in a sentinel loop), start with the special value `None` and treat the first item
as a special case: `if best is None or x > best: best = x`. (`is None` is the standard
way to test for `None`.)

:::example One pass, many answers
**Problem.** Answer all four of the teacher's questions about
`[72, 45, 88, 91, 60, 38, 77]` with a **single** loop: total (for the average), the
number who passed, the top mark, and whether anyone scored below 40.

**Plan.** Initialise four variables, one per pattern, then update all four inside one
loop:

* accumulator `total = 0`, add every mark;
* counter `passed = 0`, add 1 if the mark is at least 50;
* best so far `top = marks[0]`, replace if the mark is bigger;
* flag `low = False`, set to `True` if the mark is below 40.

**Solution.**

```python run
marks = [72, 45, 88, 91, 60, 38, 77]
total = 0
passed = 0
top = marks[0]
low = False
for m in marks:
    total += m
    if m >= 50:
        passed += 1
    if m > top:
        top = m
    if m < 40:
        low = True
print("Average:", round(total / len(marks), 2))
print("Passed:", passed)
print("Top mark:", top)
print("Anyone below 40?", low)
```

**Trace.** The values *after* each iteration:

| `m` | `total` | `passed` | `top` | `low` |
|---|---|---|---|---|
| (start) | 0 | 0 | 72 | `False` |
| 72 | 72 | 1 | 72 | `False` |
| 45 | 117 | 1 | 72 | `False` |
| 88 | 205 | 2 | 88 | `False` |
| 91 | 296 | 3 | 91 | `False` |
| 60 | 356 | 4 | 91 | `False` |
| 38 | 394 | 4 | 91 | `True` |
| 77 | 471 | 5 | 91 | `True` |

**Check.** Average $471 / 7 \approx 67.29$; 5 passed (all but 45 and 38); top 91; and 38
is below 40. Note the separate `if`s, not `elif`: each question is independent, and one
mark may matter to several of them.
:::

:::example Is a number prime?
**Problem.** A whole number $n \ge 2$ is **prime** if its only divisors are 1 and itself.
Decide whether `n` is prime, and if not, report its smallest divisor greater than 1.

**Plan.** This is a search: look for a divisor `d` with $2 \le d < n$. If one exists, `n`
is not prime. We can stop searching much earlier: if $n = a \times b$ with $a \le b$,
then $a \times a \le n$, so any composite number has a divisor $d$ with $d^2 \le n$.
Since we stop as soon as we find one, and the number of candidates is unknown, a `while`
loop fits.

**Solution.**

```python run
n = 91
d = 2
found_divisor = False
while d * d <= n and not found_divisor:
    if n % d == 0:
        found_divisor = True
    else:
        d += 1
if n < 2:
    print(n, "is not prime (primes start at 2)")
elif found_divisor:
    print(n, "is not prime: it is divisible by", d)
else:
    print(n, "is prime")
```

**Trace** for `n = 91`:

| `d` | `d * d <= 91` | `not found_divisor` | `91 % d` | action |
|---|---|---|---|---|
| 2 | `True` | `True` | 1 | `d = 3` |
| 3 | `True` | `True` | 1 | `d = 4` |
| 4 | `True` | `True` | 3 | `d = 5` |
| 5 | `True` | `True` | 1 | `d = 6` |
| 6 | `True` | `True` | 1 | `d = 7` |
| 7 | `True` | `True` | 0 | flag `True`, `d` stays 7 |
| 7 | `True` | `False` | | loop ends |

The output is `91 is not prime: it is divisible by 7` ($91 = 7 \times 13$, a number many
people guess is prime).

**Check.** Try `n = 97`: `d` runs from 2 to 9, since $10^2 = 100 > 97$; no divisor is
found, so 97 is prime. Only 8 candidates were tried instead of 95. For a number near a
billion, checking up to $\sqrt{n}$ means about 31,600 candidates instead of a billion.
The flag appears in the loop condition, so the loop stops as soon as a divisor turns up:
this is the "search" pattern with an early exit built in.
:::

:::example Is the password strong?
**Problem.** A website accepts a password only if it is at least 8 characters long and
contains at least one digit, at least one upper-case letter, and no spaces. Check
`"Secure2026"` and `"weak pass1"`.

**Plan.** Three flags over the characters: two "any" flags (`has_digit`, `has_upper`,
starting `False`) and one "all" flag (`no_spaces`, starting `True`, made `False` by a
counterexample). Then combine them with the length test.

**Solution.**

```python run
password = "Secure2026"
has_digit = False
has_upper = False
no_spaces = True
for ch in password:
    if ch.isdigit():
        has_digit = True
    if ch.isupper():
        has_upper = True
    if ch == " ":
        no_spaces = False
strong = len(password) >= 8 and has_digit and has_upper and no_spaces
print(password, "strong?", strong)
```

**Check.** `"Secure2026"` has 10 characters, digits, an upper-case `S` and no spaces, so
it is strong. Change the first line to `"weak pass1"`: it has a digit, but no capital
letter and a space, so `has_upper` stays `False`, `no_spaces` becomes `False`, and
`strong` is `False`. (Real password advice favours length over character rules; this
example is about the pattern.)
:::

## Common mistakes

:::warning Pattern bugs
1. **Initialising inside the loop.** `total = 0` inside the body resets it every time;
   at the end you have only the last item.
2. **The wrong starting value.** A product that starts at 0; a maximum that starts at 0
   (wrong when all values are negative). Start a max or min with the first item.
3. **Resetting a flag.** `else: found = False` makes the result depend only on the last
   item. Flags change in one direction only.
4. **Counting the items instead of the matches** (or summing instead of counting):
   `count += 1` belongs inside the `if`; `count += m` is a sum.
5. **Dividing by a count that might be zero.** Guard averages with `if count > 0`.
6. **Using the result too early.** Printing "not found" inside the loop, after the first
   non-matching item, instead of deciding after the loop has seen every item.
7. **Naming a variable `sum`, `max` or `min`.** This hides Python's built-in function of
   that name for the rest of the program. Use `total`, `best`, `smallest`.
:::

:::quiz Quick check
- q: "What does this print?"
  code: |
    found = False
    for x in [3, 8, 5]:
        if x > 6:
            found = True
        else:
            found = False
    print(found)
  options: ["`True`", "`False`", "`8`", "An error"]
  answer: B
  solution: |
    1. `x = 3`: not greater than 6, so the `else` sets `found = False`.
    2. `x = 8`: greater than 6, so `found = True`.
    3. `x = 5`: not greater than 6, so the `else` sets `found = False` again, wiping out the match.
    4. It prints **False**, even though 8 is in the list. This is the reset-the-flag bug: remove the `else` and the answer becomes `True`.
- q: "Which starting values for `best` give the correct maximum of `[-4, -9, -2]` with the loop `for t in data: if t > best: best = t`? Select all that apply."
  type: multi
  options: ["`best = 0`", "`best = data[0]`", "`best = -100`", "`best = -1`"]
  answer: [B, C]
  solution: |
    1. The correct maximum is -2.
    2. A: no value is greater than 0, so `best` stays 0. Wrong.
    3. B: starts at -4; -9 is not bigger; -2 is, so `best = -2`. Correct.
    4. C: -100 is below every value, so the loop finds -2. Correct, though only because we happen to know the data are above -100; `data[0]` is the safe choice.
    5. D: -1 is above every value, so `best` stays -1. Wrong.
- q: "What is `count` after this code?"
  code: |
    count = 0
    for ch in "banana":
        if ch == "a":
            count += 1
  options: ["`1`", "`3`", "`6`", "`2`"]
  answer: B
  solution: |
    1. The loop visits b, a, n, a, n, a.
    2. `count` increases at each `a`: positions 1, 3 and 5.
    3. So `count` is **3**. C counts every character (the increment outside the `if`).
- q: "Which describe the 'all' pattern correctly? Select all that apply."
  type: multi
  options: ["Start the flag at `True`", "Start the flag at `False`", "Set the flag to `False` when an item fails the test", "Set the flag to `True` when an item passes the test"]
  answer: [A, C]
  solution: |
    1. To check that every item passes, assume they all do (start at `True`, A) and look for a counterexample.
    2. A single failing item proves the claim false, so set the flag to `False` when an item fails (C).
    3. B and D describe the 'any' pattern, which answers a different question: whether at least one item passes.
:::

## Exercises

:::exercise [easy] Below freezing
Set `below_zero` to the number of temperatures in `temps` that are below 0.

```python starter
temps = [3.5, -1.0, -7.2, 0.0, 2.1, -0.5]
# your code here
print(below_zero)
```
```python tests
assert below_zero == 3, "three temperatures are below 0, got " + str(below_zero)
```

:::solution
```python
temps = [3.5, -1.0, -7.2, 0.0, 2.1, -0.5]
below_zero = 0
for t in temps:
    if t < 0:
        below_zero += 1
print(below_zero)
```
The counter pattern: start at 0, add 1 inside the `if`. `0.0` is not below 0, so the
strict `<` excludes it, which is what "below" means.
:::
:::

:::exercise [easy] Product of a list
Set `product` to the product of all the numbers in `nums`.

```python starter
nums = [4, 5, 2, 10]
# your code here
print(product)
```
```python tests
assert product == 400, "4 * 5 * 2 * 10 = 400, got " + str(product)
```

:::solution
```python
nums = [4, 5, 2, 10]
product = 1
for x in nums:
    product *= x
print(product)
```
The identity element for multiplication is 1. Starting at 0 would give 0 whatever the
list contains.
:::
:::

:::exercise [easy] Average rainfall
Set `average` to the mean of the values in `rain`, using an accumulator and a counter
(not `sum` or `len`). If the list is empty, set `average` to `0`.

```python starter
rain = [12.5, 0.0, 3.0, 22.5, 7.0]
# your code here
print(average)
```
```python tests
assert abs(average - 9.0) < 1e-9, "the mean is 45 / 5 = 9.0, got " + str(average)
```

:::solution
```python
rain = [12.5, 0.0, 3.0, 22.5, 7.0]
total = 0
count = 0
for r in rain:
    total += r
    count += 1
if count > 0:
    average = total / count
else:
    average = 0
print(average)
```
Total 45.0 over 5 values gives 9.0. The guard after the loop protects against an empty
list, where `count` would be 0 and the division would crash.
:::
:::

:::exercise [medium] Top student
Set `best_name` to the name of the student with the highest mark (the first one, if
there is a tie) and `best_mark` to that mark. Do not use `max`.

```python starter
names = ["Reem", "Omar", "Lina", "Sami", "Hana"]
marks = [81, 94, 77, 94, 60]
# your code here
print(best_name, best_mark)
```
```python tests
assert best_mark == 94, "the top mark is 94, got " + str(best_mark)
assert best_name == "Omar", "Omar and Sami tie on 94; the first one, Omar, should win. Got " + str(best_name)
```

:::hint
Track the position of the best mark, starting at 0. Loop over positions with
`range(1, len(marks))`. Use `>` (not `>=`) so that a tie keeps the earlier student.
:::

:::solution
```python
names = ["Reem", "Omar", "Lina", "Sami", "Hana"]
marks = [81, 94, 77, 94, 60]
best_pos = 0
for i in range(1, len(marks)):
    if marks[i] > marks[best_pos]:
        best_pos = i
best_name = names[best_pos]
best_mark = marks[best_pos]
print(best_name, best_mark)
```
Tracking the *position* rather than the mark lets us look up both the name and the mark
afterwards. At `i = 3`, Sami's 94 is not strictly greater than Omar's 94, so Omar stays.
With `>=`, Sami would win: the choice of operator decides how ties are broken.
:::
:::

:::exercise [medium] Prime test
Set `is_prime` to `True` if `n` is prime and `False` otherwise. Remember that numbers
below 2 are not prime. Only test divisors up to $\sqrt{n}$.

```python starter
n = 97
# your code here
print(is_prime)
```
```python tests
assert is_prime == True, "97 is prime"
assert n == 97, "leave n unchanged"
```

:::solution
```python
n = 97
is_prime = n >= 2
d = 2
while d * d <= n and is_prime:
    if n % d == 0:
        is_prime = False
    d += 1
print(is_prime)
```
This is the "all" pattern: assume prime (if `n >= 2`) and look for a counterexample, a
divisor. Putting the flag in the loop condition stops the search at the first divisor.
For `n = 0` or `1`, `is_prime` starts `False` and the loop never runs. For 97, `d` goes
from 2 to 9 and no divisor is found.
:::
:::

:::exercise [medium] Any and all
For the list `nums`, set `all_even` to `True` when every number is even, and
`has_multiple_of_7` to `True` when at least one number is a multiple of 7. Use one loop.

```python starter
nums = [12, 4, 28, 30, 6]
# your code here
print(all_even, has_multiple_of_7)
```
```python tests
assert all_even == True, "every number in the list is even"
assert has_multiple_of_7 == True, "28 is a multiple of 7"
```

:::solution
```python
nums = [12, 4, 28, 30, 6]
all_even = True
has_multiple_of_7 = False
for x in nums:
    if x % 2 != 0:
        all_even = False
    if x % 7 == 0:
        has_multiple_of_7 = True
print(all_even, has_multiple_of_7)
```
The two flags start at opposite values. "All" starts `True` and can only be knocked down
by a counterexample; "any" starts `False` and can only be raised by a match. Python's
built-ins `all(...)` and `any(...)` do the same job, as you will see in prog-112.
:::
:::

:::exercise [hard] Second largest
Set `second` to the second-largest **different** value in `nums` (for
`[5, 9, 9, 3]` it is 5). Use one pass and no sorting. If there is no such value (all the
numbers are equal), set `second` to `None`.

```python starter
nums = [41, 17, 88, 88, 63, 52]
# your code here
print(second)
```
```python tests
assert second == 63, "the largest is 88 and the second-largest different value is 63, got " + str(second)
```

:::hint
Keep two "best so far" variables, `first` and `second`, with `second = None` at the
start and `first = nums[0]`. For each `x`: if `x > first`, the old `first` moves down to
`second`; otherwise, if `x` is different from `first` and bigger than `second` (or
`second` is still `None`), it becomes the new `second`.
:::

:::solution
```python
nums = [41, 17, 88, 88, 63, 52]
first = nums[0]
second = None
for x in nums:
    if x > first:
        second = first
        first = x
    elif x != first and (second is None or x > second):
        second = x
print(second)
```
Trace: 41 (first 41); 17 (second 17); 88 (second 41, first 88); 88 (equal to first:
skipped); 63 (63 > 41: second 63); 52 (not > 63). Result 63. The `x != first` test is what
makes the values *different*: without it, the second 88 would become `second`. The
`second is None` test lets the first suitable value in, the "start with `None`" trick from
this lesson.
:::
:::

:::exercise [hard] Longest run
Set `longest` to the length of the longest run of identical consecutive characters in
`s` (in `"aabbbbccd"` it is 4, the run of `b`). An empty string has `longest = 0`.

```python starter
s = "xxyyyyzzzyyyyyy"
# your code here
print(longest)
```
```python tests
assert longest == 6, "the longest run is the final six y's, got " + str(longest)
```

:::hint
Combine a counter for the **current** run with a best-so-far for the **longest** run.
Compare each character with the one before it (use positions): if it is the same, the
current run grows; otherwise a new run of length 1 starts. Update the best after every
step.
:::

:::solution
```python
s = "xxyyyyzzzyyyyyy"
longest = 0
current = 0
for i in range(len(s)):
    if i > 0 and s[i] == s[i - 1]:
        current += 1
    else:
        current = 1
    if current > longest:
        longest = current
print(longest)
```
`current` is reset to 1 whenever a new character starts a run; `longest` keeps the
maximum ever seen. The guard `i > 0` stops us comparing the first character with
`s[-1]`, which in Python is the *last* character. Updating `longest` inside the loop,
after every character, matters: if we updated only when a run ended, the final run
(here the winner) would be missed.
:::
:::

:::exercise [hard] Counting primes
Set `prime_count` to the number of primes below `limit`. Use a `for` loop over the
candidates and, inside it, the prime test from this lesson. (A loop inside a loop is a
**nested loop**, the topic of the next lesson.)

```python starter
limit = 1000
# your code here
print(prime_count)
```
```python tests
assert prime_count == 168, "there are 168 primes below 1000, got " + str(prime_count)
```

:::solution
```python
limit = 1000
prime_count = 0
for n in range(2, limit):
    is_prime = True
    d = 2
    while d * d <= n and is_prime:
        if n % d == 0:
            is_prime = False
        d += 1
    if is_prime:
        prime_count += 1
print(prime_count)
```
The outer loop is a counter; the inner loop is the "all" search for one candidate. Note
that `is_prime = True` and `d = 2` are *inside* the outer loop: each candidate needs a
fresh search. Putting them before the outer loop is the "initialising in the wrong
place" bug and gives a badly wrong count. The prime number theorem says there are about
$n / \ln n$ primes below $n$: $1000 / \ln 1000 \approx 145$, the right size.
:::
:::

:::summary
- Most loops follow a pattern: **initialise** before, **update** inside, **use** after.
- **Accumulator**: start at the identity (0 for sums, 1 for products, `""` for strings) and combine each item.
- **Counter**: start at 0 and add 1 inside an `if`. With an accumulator it gives averages; guard against a zero count.
- **Search with a flag** ("any"): start `False`, set `True` on a match, never reset. Record the position with `-1` meaning "not found".
- **"All"**: start `True`, set `False` on a counterexample. Any and all are linked by De Morgan's law.
- **Best so far** (max/min): start with the first item (or `None`), not 0; track the position to get the argmax; `>` keeps the first of equal values.
- Several patterns can share one loop, so one pass answers several questions.
- Built-ins `sum`, `len`, `max`, `min`, `in` cover simple cases; the patterns cover the rest.
:::
