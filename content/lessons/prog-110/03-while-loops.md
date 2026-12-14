---
title: "While loops"
minutes: 50
objectives:
  - "Write a `while` loop with the three parts every loop needs: initialise, test, update"
  - "Trace a `while` loop by hand with a trace table and predict how many times it runs"
  - "Recognise and avoid infinite loops and off-by-one errors"
  - "Write sentinel loops and input-validation loops"
  - "Use `while` to process the digits of a number and to run algorithms such as Euclid's"
---

You put 1,000 riyals in a savings account that pays 5% interest a year. How many years
until your money has doubled? You could work it out year by year with a calculator:
1,050, then 1,102.50, then 1,157.63… and keep going until you pass 2,000. Notice what you
are doing: **repeating** the same step, and before each repetition **checking** whether
you are done. You do not know in advance how many steps it will take. That is exactly
what a `while` loop does. Repetition is the third and last building block of programs,
after sequence and selection; with these three you can, in principle, compute anything
that any computer can.

## The `while` loop

A **`while` loop** repeats a block of code for as long as a condition stays true:

```python run
n = 5
while n > 0:
    print(n)
    n = n - 1
print("Liftoff!")
```

It looks like an `if`, and it starts the same way: Python evaluates the condition, and if
it is true, runs the indented body. The difference is what happens at the end of the
body: instead of moving on, Python **jumps back to the condition** and tests it again.
Only when the condition is false does it continue after the loop.

```text
            +-----------+
   +------> |  n > 0 ?  | --- no ---> print("Liftoff!")
   |        +-----------+
   |              | yes
   |              v
   |        +-----------+
   |        |  print(n) |
   |        | n = n - 1 |
   |        +-----------+
   |              |
   +--------------+
```

Each run of the body is called an **iteration**. A **trace table** shows the state at
every test of the condition; it is the best tool for understanding a loop:

| Test number | `n` | `n > 0` | What happens |
|---|---|---|---|
| 1 | 5 | `True` | print 5, `n` becomes 4 |
| 2 | 4 | `True` | print 4, `n` becomes 3 |
| 3 | 3 | `True` | print 3, `n` becomes 2 |
| 4 | 2 | `True` | print 2, `n` becomes 1 |
| 5 | 1 | `True` | print 1, `n` becomes 0 |
| 6 | 0 | `False` | leave the loop, print `Liftoff!` |

The condition was tested 6 times and the body ran 5 times. A loop's condition is always
tested **one more time** than its body runs: the last test is the one that fails.

### The three parts of every loop

Almost every `while` loop has three parts. Learn to look for them:

1. **Initialise**: before the loop, give the **loop variable** (the one the condition
   depends on) its starting value: `n = 5`.
2. **Test**: the condition decides whether to run the body again: `n > 0`.
3. **Update**: somewhere in the body, change the loop variable so that the condition
   will eventually become false: `n = n - 1`.

Forget part 1 and you get a `NameError`. Forget part 3 and the loop never ends.

:::tip A shorter update
`n = n - 1` is so common that Python has a shorthand, `n -= 1`. Likewise `total += x`
means `total = total + x`, and `*=`, `/=`, `//=`, `%=` work the same way. These are called
**augmented assignments**. We use them from now on.
:::

:::example How long until my money doubles?
**Problem.** 1,000 riyals earn 5% interest per year, added at the end of each year. After
how many whole years is the balance at least 2,000?

**Plan.** Keep a `balance` and a count of `years`. While the balance is below 2,000, add
one year's interest and count the year. When the loop ends, `years` is the answer.

* Initialise: `balance = 1000`, `years = 0`.
* Test: `balance < 2000`.
* Update: `balance *= 1.05` and `years += 1`.

**Solution.**

```python run
balance = 1000
years = 0
while balance < 2000:
    balance *= 1.05
    years += 1
print("Years needed:", years)
print("Final balance:", round(balance, 2))
```

**Trace** (balances rounded to two places), first and last few rows:

| Test | `years` | `balance` | `balance < 2000` |
|---|---|---|---|
| 1 | 0 | 1000.00 | `True` |
| 2 | 1 | 1050.00 | `True` |
| 3 | 2 | 1102.50 | `True` |
| … | … | … | … |
| 14 | 13 | 1885.65 | `True` |
| 15 | 14 | 1979.93 | `True` |
| 16 | 15 | 2078.93 | `False` |

The loop stops with `years = 15`.

**Check.** Bankers use the "rule of 72": money at $r$% doubles in about $72 / r$ years,
here $72/5 \approx 14.4$ years. Since interest is only added at year ends, 15 whole years
is right. The exact value is $\ln 2 / \ln 1.05 \approx 14.2$ years. Try changing the rate
to 0.08: the rule of 72 predicts about 9 years.
:::

## Infinite loops and off-by-one errors

If the condition never becomes false, the loop runs forever. This is an
**infinite loop**, and it is the classic `while` bug. Here is one. **Do not run it**: it
is shown as plain text on purpose.

```python
n = 5
while n > 0:
    print(n)
# forgot n -= 1, so n stays 5 and n > 0 is true forever
```

:::warning An infinite loop freezes this page
The code on this page runs inside your browser tab. If you write an infinite loop and
press **Run**, the tab stops responding, because it is busy running your loop forever.
If that happens, close or reload the tab (your edits will be lost). Before you run a
`while` loop, check that its body really moves the loop variable towards making the
condition false. In a terminal you can stop a runaway Python program with
<kbd>Ctrl</kbd>+<kbd>C</kbd>.
:::

Infinite loops come from three sources:

1. **No update**, as above.
2. **An update in the wrong direction**: `while n > 0: n += 1` moves away from the exit.
3. **A condition that skips over its target**: `n = 1` then `while n != 10: n += 2`
   visits 1, 3, 5, 7, 9, 11, 13… and is never *exactly* 10. Prefer `<` or `>` to `!=`
   in loop conditions when you can: `while n < 10` stops safely.

The opposite mistake is a loop that runs **one time too many or too few**. This is an
**off-by-one error**, and it usually comes from choosing `<` versus `<=`, or from
starting the count at 0 versus 1. Compare:

```python run
i = 1
total = 0
while i < 5:          # stops before 5
    total += i
    i += 1
print("1 + 2 + 3 + 4 =", total)

i = 1
total = 0
while i <= 5:         # includes 5
    total += i
    i += 1
print("1 + 2 + 3 + 4 + 5 =", total)
```

The fix is to check the **first and last iterations** in your head (or in a trace
table): what is the loop variable on the first pass, and on the last?

:::aside Going deeper: proving that a loop is correct
Computer scientists reason about loops with two tools.

A **loop variant** is a whole number that is never negative and strictly decreases on
every iteration. If you can find one, the loop must stop, because a non-negative whole
number cannot decrease forever. In the countdown, `n` itself is the variant. In
`while i <= 5: ... i += 1`, the variant is `5 - i + 1`.

A **loop invariant** is a statement that is true before the loop and stays true after
every iteration. For the summing loop above, the invariant is
"`total` equals $1 + 2 + \dots + (i-1)$". It holds at the start (`i = 1`, empty sum 0),
each iteration keeps it true, and when the loop ends with `i = 6`, it tells us
`total` $= 1 + \dots + 5$. This is how programs are proved correct; you will use
invariants seriously in the Algorithms track.
:::

## Sentinel loops: repeat until a special value

Often a program reads values until the user signals that they are finished, for example
by typing `done`. A special value that marks the end of the data is called a
**sentinel**, and the loop is a **sentinel loop**.

The standard shape uses a **priming read**: read the first value *before* the loop, and
read the next value at the *end* of the body. That way the condition always tests a fresh
value, and the sentinel itself is never processed as data:

```python starter
total = 0
count = 0
text = input("Enter a mark (or 'done'): ")        # priming read
while text != "done":
    total += float(text)
    count += 1
    text = input("Enter a mark (or 'done'): ")    # read the next value
if count > 0:
    print("Average of", count, "marks:", total / count)
else:
    print("No marks entered.")
```

Press **Run** and type a few marks, one at a time, then `done`. A pop-up asks for each
input. Notice how the `if` after the loop handles the case where the very first input
is `done` (the body never runs, `count` stays 0, and dividing would crash).

Here is the same idea without a human: keep rolling a die until you get a six. Here the
"sentinel" is the roll of 6. `random.randint(1, 6)` gives a random whole number from 1
to 6; `import random` loads Python's random-number **module** (more on modules later).

```python run
import random
rolls = 1
roll = random.randint(1, 6)          # priming roll
while roll != 6:
    print("Rolled", roll)
    roll = random.randint(1, 6)
    rolls += 1
print("Rolled a 6 after", rolls, "rolls")
```

Run it several times: the number of rolls changes every time. On average it takes 6
rolls, but it could take 1 or 30. A `while` loop is the right tool precisely because the
number of iterations is unknown.

## Validation loops: ask until the answer is acceptable

Users type unexpected things. A **validation loop** keeps asking until the input is
acceptable, so the rest of the program can trust it:

```python run
text = input("Rate the film from 1 to 10: ")
while not (text.isdigit() and 1 <= int(text) <= 10):
    print("Please type a whole number from 1 to 10.")
    text = input("Rate the film from 1 to 10: ")
rating = int(text)
print("Thanks! You gave it", rating)
```

Try typing `eleven`, then `0`, then `11`, then `7`. Three ideas are combined here:

* `text.isdigit()` is `True` when the string is non-empty and contains only the digits
  0 to 9. It protects `int(text)` from crashing on input like `"eleven"`.
* **Short-circuiting** (lesson 1) makes the protection work: when `isdigit()` is `False`,
  `and` stops, and `int(text)` is never called.
* The condition is written as `not (valid)`: "keep asking while the input is *not*
  valid". Writing the valid condition first and negating it is much less error-prone
  than writing the invalid condition directly.

:::note Why validate?
Validation is the first line of defence for every real program. In the Security track
you will see that many famous attacks began with a program that trusted its input.
:::

## Loops that take numbers apart

A beautiful use of `while` combines it with `//` and `%`. For a positive whole number
`n`, `n % 10` is its last digit and `n // 10` is the number with the last digit removed.
Repeating this peels the digits off one by one, from the right, until nothing is left.

:::example The sum of the digits
**Problem.** Find the sum of the digits of 4096 (that is, $4 + 0 + 9 + 6 = 19$) using
arithmetic only.

**Plan.** While `n` is greater than 0: add its last digit (`n % 10`) to a running total,
then remove that digit (`n //= 10`). When `n` reaches 0, every digit has been added.

**Solution.**

```python run
n = 4096
digit_sum = 0
while n > 0:
    digit_sum += n % 10
    n //= 10
print("Digit sum:", digit_sum)
```

**Trace.**

| Test | `n` | `n > 0` | `n % 10` | `digit_sum` after body | `n` after body |
|---|---|---|---|---|---|
| 1 | 4096 | `True` | 6 | 6 | 409 |
| 2 | 409 | `True` | 9 | 15 | 40 |
| 3 | 40 | `True` | 0 | 15 | 4 |
| 4 | 4 | `True` | 4 | 19 | 0 |
| 5 | 0 | `False` | | | |

**Check.** $4 + 0 + 9 + 6 = 19$. The loop ran 4 times for a 4-digit number. The variant
is `n` itself: it is a non-negative whole number and `//= 10` strictly decreases it while
it is positive, so the loop must end. What happens for `n = 0`? The body never runs and
the answer is 0, which is correct.
:::

:::example Euclid's algorithm for the greatest common divisor
**Problem.** The **greatest common divisor** (gcd) of two positive whole numbers is the
largest number that divides both. Find gcd(1071, 462).

**Plan.** Euclid's algorithm, written down around 300 BC and one of the oldest
algorithms still in use: replace the pair $(a, b)$ by $(b, a \bmod b)$ and repeat until
$b$ is 0. Then $a$ is the gcd. It works because any number that divides both $a$ and $b$
also divides $a \bmod b$, and the other way round, so the gcd never changes, while the
numbers keep shrinking.

**Solution.** Python's **simultaneous assignment** `a, b = b, a % b` computes both new
values from the *old* ones before assigning, which is exactly what we need.

```python run
a, b = 1071, 462
while b != 0:
    a, b = b, a % b
print("gcd =", a)
```

**Trace.**

| Test | `a` | `b` | `b != 0` | `a % b` |
|---|---|---|---|---|
| 1 | 1071 | 462 | `True` | 147 |
| 2 | 462 | 147 | `True` | 21 |
| 3 | 147 | 21 | `True` | 0 |
| 4 | 21 | 0 | `False` | |

The answer is 21.

**Check.** $1071 = 3^2 \cdot 7 \cdot 17$ and $462 = 2 \cdot 3 \cdot 7 \cdot 11$, so the
common factors are $3 \cdot 7 = 21$. Euclid needed only 3 iterations; trying every
candidate divisor from 462 downwards would take 441. Good algorithms matter. Why is
`b != 0` safe here, given the warning about `!=` above? Because `a % b` is always smaller
than `b`, so `b` shrinks by at least 1 each time and must land exactly on 0.
:::

## Common mistakes

:::warning What goes wrong with `while`
1. **Forgetting the update** (or updating the wrong variable): an infinite loop that
   freezes the page.
2. **Updating in the wrong direction**, or with a step that jumps over a `!=` target.
3. **Off-by-one**: `<` where you needed `<=`, or a counter starting at 0 instead of 1.
   Check the first and last iterations.
4. **Forgetting to initialise** the loop variable or the running total before the loop
   (`NameError`), or initialising it *inside* the loop, so it is reset every time.
5. **Processing the sentinel as data**, for example adding `"done"` to the total. Use the
   priming-read shape: read, test, process, read.
6. **Using `if` where you need `while`** for validation: an `if` asks again only once.
7. **Putting a line inside the loop that belongs after it** (or vice versa), such as
   printing the final answer on every iteration.
:::

:::quiz Quick check
- q: "How many times does the body of this loop run?"
  code: |
    i = 0
    while i < 10:
        i += 3
  options: ["3", "4", "10", "It never stops"]
  answer: B
  solution: |
    1. Trace `i` at each test: 0 (`True`), 3 (`True`), 6 (`True`), 9 (`True`), 12 (`False`).
    2. The condition was true 4 times, so the body ran **4** times.
    3. A (3) forgets the run that takes `i` from 9 to 12; C confuses the limit with the number of iterations; D is wrong because `i` grows towards the limit and `<` cannot be jumped over.
- q: "What does this print?"
  code: |
    n = 352
    count = 0
    while n > 0:
        n //= 10
        count += 1
    print(count)
  options: ["`2`", "`3`", "`10`", "`352`"]
  answer: B
  solution: |
    1. Each iteration removes one digit: 352 becomes 35, then 3, then 0.
    2. `count` goes 1, 2, 3, and then `n > 0` is `False`.
    3. It prints **3**: the number of digits of 352.
- q: "Which of these loops never stop? Select all that apply."
  type: multi
  options: ["`k = 1` then `while k != 8: k += 2`", "`k = 1` then `while k < 8: k += 2`", "`k = 10` then `while k > 0: k += 1`", "`k = 10` then `while k > 0: k //= 2`"]
  answer: [A, C]
  solution: |
    1. A: `k` takes the values 1, 3, 5, 7, 9, 11, … and is never exactly 8, so `k != 8` stays `True` forever.
    2. B: the same values, but `k < 8` becomes `False` at 9, so it stops.
    3. C: `k` grows from 10 upwards, so `k > 0` stays `True` forever.
    4. D: 10, 5, 2, 1, 0: when `k` is 0 the loop stops.
    5. So the infinite loops are **A and C**.
- q: "In a sentinel loop with a priming read, where is the second `input` call?"
  options: ["Before the loop only", "At the start of the loop body", "At the end of the loop body", "After the loop"]
  answer: C
  solution: |
    1. The priming read (before the loop) gets the first value so the condition has something to test.
    2. Each iteration processes the current value and then reads the next one, so the next read goes at the **end** of the body (C).
    3. If the read were at the start of the body (B), the first value would be thrown away and the sentinel would be processed as data.
:::

## Exercises

:::exercise [easy] Add up to n
Use a `while` loop to set `total` to $1 + 2 + \dots + n$. Do not use the formula.

```python starter
n = 100
total = 0
# your loop here
print(total)
```
```python tests
assert total == 5050, "1 + 2 + ... + 100 should be 5050, got " + str(total)
```

:::solution
```python
n = 100
total = 0
i = 1
while i <= n:
    total += i
    i += 1
print(total)
```
Initialise the counter `i` at 1; test `i <= n` (we want to include `n` itself); update
with `i += 1`. Gauss is said to have found the shortcut $n(n+1)/2 = 5050$ as a
schoolboy, which is a good check on the loop.
:::
:::

:::exercise [easy] Countdown text
Build the string `"5 4 3 2 1 Liftoff!"` in the variable `text`, using a `while` loop that
counts down from `start`. Use `str(n)` to turn a number into a string.

```python starter
start = 5
text = ""
# your loop here
print(text)
```
```python tests
assert text == "5 4 3 2 1 Liftoff!", "got " + repr(text)
```

:::solution
```python
start = 5
text = ""
n = start
while n > 0:
    text += str(n) + " "
    n -= 1
text += "Liftoff!"
print(text)
```
Each iteration appends the number and a space; after the loop we append the final word.
Adding `"Liftoff!"` *inside* the loop would add it five times: decide carefully which
lines belong in the body.
:::
:::

:::exercise [easy] Fix the off-by-one
This loop should set `product` to $1 \times 2 \times \dots \times n$ (that is,
$n!$, "n factorial"), but the answer is wrong. Find and fix the bug.

```python starter
n = 5
product = 1
i = 1
while i < n:
    product *= i
    i += 1
print(product)
```
```python tests
assert product == 120, "5! = 1*2*3*4*5 = 120, got " + str(product)
```

:::solution
```python
n = 5
product = 1
i = 1
while i <= n:
    product *= i
    i += 1
print(product)
```
With `i < n` the last iteration has `i = 4`, so the loop computes $1 \cdot 2 \cdot 3 \cdot 4 = 24$
and never multiplies by 5. Changing the test to `i <= n` includes the last factor. Note
also that `product` starts at 1, not 0: anything times 0 is 0.
:::
:::

:::exercise [medium] Count the digits
Set `digits` to the number of digits of the non-negative whole number `n`, using `//`.
Be careful: 0 has one digit.

```python starter
n = 0
# your code here
print(digits)
```
```python tests
assert digits == 1, "0 has 1 digit, got " + str(digits)
```

:::hint
The loop `while n > 0: n //= 10` runs once per digit, except that for `n = 0` it does not
run at all. Handle 0 separately, or use a condition that makes the body run at least once.
:::

:::solution
```python
n = 0
digits = 1
while n >= 10:
    n //= 10
    digits += 1
print(digits)
```
Start at 1 digit (every number has at least one) and add a digit each time the number is
still 10 or more. For 4096: 4096 → 409 → 40 → 4, three extra digits, total 4. For 0 the
loop never runs and the answer is 1. The "obvious" version starting at 0 with
`while n > 0` gives 0 for `n = 0`: a classic edge case.
:::
:::

:::exercise [medium] The Collatz sequence
Start from a positive whole number `n`. If it is even, halve it; if it is odd, replace it
by $3n + 1$. Repeat until you reach 1. Set `steps` to the number of steps this takes (for
6: 6 → 3 → 10 → 5 → 16 → 8 → 4 → 2 → 1 is 8 steps).

```python starter
n = 27
steps = 0
# your loop here
print(steps)
```
```python tests
assert steps == 111, "27 takes 111 steps to reach 1, got " + str(steps)
```

:::solution
```python
n = 27
steps = 0
while n != 1:
    if n % 2 == 0:
        n //= 2
    else:
        n = 3 * n + 1
    steps += 1
print(steps)
```
An `if`/`else` inside the loop body chooses the rule for each step. Use `//` rather than
`/` so that `n` stays an `int`. The **Collatz conjecture** says this loop stops for every
starting number; it has been checked for all numbers up to about $10^{20}$, but nobody has
proved it. This is a rare loop for which no one knows a variant! Starting from 27, the
values climb as high as 9,232 before falling to 1.
:::
:::

:::exercise [medium] The next power of two
Set `power` to the smallest power of two ($1, 2, 4, 8, \dots$) that is greater than or
equal to `n` (for $n \ge 1$). Computers often round sizes up like this when they reserve
memory.

```python starter
n = 1000
# your code here
print(power)
```
```python tests
assert power == 1024, "the smallest power of 2 that is at least 1000 is 1024, got " + str(power)
```

:::solution
```python
n = 1000
power = 1
while power < n:
    power *= 2
print(power)
```
Start at $2^0 = 1$ and keep doubling while we are still below `n`. For `n = 1000` the
values go 1, 2, 4, …, 512, 1024, and `1024 < 1000` is `False`, so we stop. If `n` is
itself a power of two (say 64), the loop stops exactly on it, because `64 < 64` is
`False`: that is why the test is `<`, not `<=`.
:::
:::

:::exercise [hard] Reverse a number and test for palindromes
Set `reversed_n` to the digits of `n` in reverse order (1230 becomes 321, as an `int`),
and `is_palindrome` to `True` when `n` reads the same both ways (like 12321). Use only
arithmetic: no strings.

```python starter
n = 12321
# your code here
print(reversed_n, is_palindrome)
```
```python tests
assert reversed_n == 12321, "12321 reversed is 12321, got " + str(reversed_n)
assert is_palindrome == True, "12321 is a palindrome"
assert n == 12321, "keep the original n unchanged (work on a copy)"
```

:::hint
Work on a copy, `m = n`, so that you can compare with `n` at the end. Each step, take the
last digit `m % 10`, and "push" it onto the end of the result:
`reversed_n = reversed_n * 10 + digit`.
:::

:::solution
```python
n = 12321
m = n
reversed_n = 0
while m > 0:
    reversed_n = reversed_n * 10 + m % 10
    m //= 10
is_palindrome = reversed_n == n
print(reversed_n, is_palindrome)
```
Trace for 123: `m`=123, result 0 → 3; `m`=12, result 3 → 32; `m`=1, result 32 → 321;
`m`=0, stop. Multiplying by 10 shifts the digits left to make room for the new one. We
loop on the copy `m` because the loop destroys it, and we still need `n` for the final
comparison. (For 1230 the result is 321, since a number cannot start with 0, so 1230 is
correctly *not* a palindrome.)
:::
:::

:::exercise [hard] gcd and lcm
Set `g` to the greatest common divisor of `a` and `b` using Euclid's algorithm, and `l`
to their **least common multiple** (the smallest positive number both divide). Keep the
original `a` and `b` unchanged.

```python starter
a, b = 84, 120
# your code here
print(g, l)
```
```python tests
assert g == 12, "gcd(84, 120) = 12, got " + str(g)
assert l == 840, "lcm(84, 120) = 840, got " + str(l)
assert (a, b) == (84, 120), "keep a and b unchanged"
```

:::hint
Copy `a` and `b` into `x` and `y` and run Euclid on the copies. For the lcm, use the fact
that $\gcd(a, b) \cdot \operatorname{lcm}(a, b) = a \cdot b$.
:::

:::solution
```python
a, b = 84, 120
x, y = a, b
while y != 0:
    x, y = y, x % y
g = x
l = a * b // g
print(g, l)
```
Trace: (84, 120) → (120, 84) → (84, 36) → (36, 12) → (12, 0), so `g = 12`. Note that the
first step simply swaps the numbers when `x < y`, so the order of the inputs does not
matter. Then `l = 84 * 120 // 12 = 840`. Using `//` keeps the answer an `int`; the
division is exact because the gcd divides `a`.
:::
:::

:::exercise [hard] Square roots by Newton's method
To find $\sqrt{a}$ for $a > 0$, start with a guess $x = a$ and repeatedly replace it by
the average of $x$ and $a/x$:
$$x \leftarrow \tfrac{1}{2}\left(x + \frac{a}{x}\right).$$
Stop when $|x^2 - a| < 10^{-12}$. Set `root` to the result and `iterations` to the number
of updates. (This is the method your calculator effectively uses.)

```python starter
a = 2
# your code here
print(root, iterations)
```
```python tests
assert abs(root - 2 ** 0.5) < 1e-9, "root should be close to 1.41421356..., got " + str(root)
assert 1 <= iterations <= 10, "Newton's method should need only a handful of iterations, got " + str(iterations)
```

:::hint
Initialise `x = a` and `iterations = 0`. The loop condition is the *opposite* of the
stopping rule: keep going while `abs(x * x - a) >= 1e-12`.
:::

:::solution
```python
a = 2
x = a
iterations = 0
while abs(x * x - a) >= 1e-12:
    x = (x + a / x) / 2
    iterations += 1
root = x
print(root, iterations)
```
For `a = 2` the guesses are 2, 1.5, 1.41667, 1.4142157, 1.41421356237…, and the loop
stops after 5 updates. Newton's method roughly *doubles the number of correct digits*
each iteration, which is why it is so fast. The stopping rule uses a tolerance rather
than `x * x == a`, because floats are almost never exactly equal (lesson 1): with `==`
this loop might never stop.
:::
:::

:::summary
- `while condition:` repeats its body as long as the condition is true, re-testing before every iteration. The condition is tested once more than the body runs.
- Every loop needs: **initialise** the loop variable, **test** it, **update** it in the body so the test eventually fails.
- An **infinite loop** (no update, wrong direction, `!=` jumped over) freezes this page: check the update before you run. **Off-by-one** errors come from `<` versus `<=` and starting values; check the first and last iterations.
- **Trace tables** show the variables at each test and are the best way to understand or debug a loop.
- **Sentinel loops** read until a special value, using a priming read before the loop and the next read at the end of the body. **Validation loops** repeat `while not (valid)`.
- `n % 10` and `n // 10` peel digits off a number; Euclid's algorithm `a, b = b, a % b` finds the gcd quickly.
- `x += 1`, `total *= r` and friends are shorthand for `x = x + 1` and so on.
:::
