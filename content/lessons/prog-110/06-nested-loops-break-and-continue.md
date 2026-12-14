---
title: "Nested loops, break and continue"
minutes: 50
objectives:
  - "Write and trace nested loops, and count how many times the inner body runs"
  - "Write inner loops whose range depends on the outer loop variable"
  - "Use `break` to leave a loop early and `continue` to skip to the next iteration"
  - "Use the `else` clause of a loop to detect that a search found nothing"
  - "Leave two nested loops at once with a flag, and judge when `break` and `continue` make code clearer"
---

A bicycle lock has three dials, each showing a digit from 0 to 9. How many codes are
there, and how would a program try them all? Think of a car's odometer: the last dial
turns all the way round, 0 to 9, before the middle dial moves on by one; the middle dial
turns all the way round before the first dial moves. That is a loop inside a loop inside
a loop, and it visits $10 \times 10 \times 10 = 1000$ codes. In this lesson you learn to
write such **nested loops**, and two keywords, `break` and `continue`, that give you
fine control over when a loop stops.

## Loops inside loops

A loop's body can contain any statements, including another loop. The inner loop then
runs **completely**, from start to finish, for **each** iteration of the outer loop:

```python run
for row in range(1, 3):
    for col in range(1, 4):
        print("row", row, "col", col)
    print("-- end of row", row)
```

Trace it: every value of `col` comes round once for every value of `row`.

| Outer `row` | Inner `col` | Printed |
|---|---|---|
| 1 | 1 | `row 1 col 1` |
| 1 | 2 | `row 1 col 2` |
| 1 | 3 | `row 1 col 3` |
| 1 | (inner loop done) | `-- end of row 1` |
| 2 | 1 | `row 2 col 1` |
| 2 | 2 | `row 2 col 2` |
| 2 | 3 | `row 2 col 3` |
| 2 | (inner loop done) | `-- end of row 2` |

The innermost body ran $2 \times 3 = 6$ times. In general, if the outer loop runs $m$
times and the inner loop $n$ times for each, the inner body runs $m \times n$ times.
This multiplication is worth remembering: three nested loops of 1,000 each run a
**billion** times. In the Algorithms track this becomes the study of **running time**.

:::example A multiplication grid
**Problem.** Print the 1 to 5 multiplication grid as a neat table, with a header row and
column.

**Plan.** Each row of the table is one iteration of an outer loop over `i`. Inside, an
inner loop over `j` prints the products `i * j` **on the same line**, using `end=""`.
After the inner loop finishes, a plain `print()` ends the line. The f-string `{x:4}` pads
each number to 4 characters so the columns line up.

**Solution.**

```python run
n = 5
print("   |", end="")
for j in range(1, n + 1):
    print(f"{j:4}", end="")
print()
print("---+" + "-" * (4 * n))
for i in range(1, n + 1):
    print(f"{i:2} |", end="")
    for j in range(1, n + 1):
        print(f"{i * j:4}", end="")
    print()
```

**Trace** of the row `i = 3`. Before the inner loop, the label ` 3 |` has been printed;
the last column shows what the inner loop has added after it so far:

| `j` | `i * j` | Added after the label so far |
|---|---|---|
| 1 | 3 | `   3` |
| 2 | 6 | `   3   6` |
| 3 | 9 | `   3   6   9` |
| 4 | 12 | `   3   6   9  12` |
| 5 | 15 | `   3   6   9  12  15` |
| (done) | | `print()` ends the line |

**Check.** The grid is symmetric ($i \times j = j \times i$), the diagonal holds the
squares 1, 4, 9, 16, 25, and the bottom-right corner is 25. Change `n` to 12 for a full
school times table. Where does the `print()` that ends each line go? Inside the outer
loop but after the inner loop; put it inside the inner loop and every number gets its own
line.
:::

## Inner loops that depend on the outer loop

The inner range can use the outer loop variable. This is how you draw triangles:

```python run
n = 5
for row in range(1, n + 1):
    for col in range(row):
        print("*", end="")
    print()
```

Row 1 has 1 star, row 2 has 2, …, row 5 has 5. In total the inner body runs
$1 + 2 + 3 + 4 + 5 = 15$ times. In general $1 + 2 + \dots + n = \frac{n(n+1)}{2}$.

A very common case is visiting every **pair** of different items exactly once, with the
second position always after the first:

```python run
items = ["A", "B", "C", "D"]
for i in range(len(items)):
    for j in range(i + 1, len(items)):
        print(items[i] + items[j], end=" ")
print()
```

That prints the 6 pairs AB AC AD BC BD CD. Starting the inner loop at `i + 1` avoids
pairing an item with itself and avoids printing both AB and BA. For $n$ items there are
$\frac{n(n-1)}{2}$ pairs: a handshake count.

## `break`: leave the loop now

The statement **`break`** ends the loop it is in **immediately**: Python jumps to the
first line after the loop, skipping the rest of the body and any remaining iterations.

```python run
for n in range(100, 200):
    if n % 17 == 0:
        print("First multiple of 17 from 100:", n)
        break
print("Loop finished")
```

Without `break` it would print every multiple of 17 between 100 and 199. With it, the
loop stops at the first one, 102. In lesson 5 the search patterns kept looping after
finding the answer; `break` lets a search stop as soon as it succeeds.

### `while True` with `break`

`break` makes possible a loop whose condition is simply `True`: it would run forever,
except that a `break` inside it leaves at the right moment. This is the natural shape
when the exit test belongs in the **middle** of the body, sometimes called the
**loop and a half**. Compare it with lesson 3's priming read: there is now only one
`input` line.

```python run
while True:
    text = input("Choose a number from 1 to 10: ")
    if text.isdigit() and 1 <= int(text) <= 10:
        break
    print("That is not a number from 1 to 10. Try again.")
print("You chose", int(text))
```

Menus are the other classic use:

```python run
balance = 100
while True:
    print("1) Deposit  2) Withdraw  3) Balance  5) Quit")
    choice = input("Choice: ")
    if choice == "1":
        balance += float(input("Amount to deposit: "))
    elif choice == "2":
        amount = float(input("Amount to withdraw: "))
        if amount <= balance:
            balance -= amount
        else:
            print("Not enough money.")
    elif choice == "3":
        print("Balance:", balance)
    elif choice == "5":
        print("Goodbye!")
        break
    else:
        print("Unknown choice.")
print("Final balance:", balance)
```

:::warning `while True` needs a reachable `break`
A `while True` loop is an infinite loop unless some path through its body reaches a
`break`. On this page, an infinite loop freezes the tab (lesson 3). Before you run one,
check that the `break` is not inside a branch that can never be taken.
:::

## `continue`: skip to the next iteration

The statement **`continue`** abandons the *current* iteration and jumps straight back to
the top of the loop for the next one (in a `for` loop, the next item; in a `while` loop,
the next test of the condition).

```python run
readings = [12.0, -999, 14.5, 13.2, -999, 15.1]   # -999 marks a broken sensor
total = 0
count = 0
for r in readings:
    if r == -999:
        continue          # skip bad data
    total += r
    count += 1
print("Average of", count, "good readings:", round(total / count, 2))
```

`continue` is handy for **filtering**: dealing with the cases you want to skip at the top
of the body, so that the main work below is not buried inside an `if`. The same program
without `continue` would put the two update lines under `if r != -999:`; both are
correct, so choose whichever reads better.

There is one serious trap. In a `while` loop, `continue` jumps back to the condition, so
any update *below* the `continue` is skipped too. This loop never ends. **Do not run
it**:

```python
i = 0
while i < 10:
    if i % 3 == 0:
        continue      # skips i += 1, so i stays 0 for ever
    print(i)
    i += 1
```

Fix it by updating *before* the `continue` (or by using a `for` loop, which updates for
you).

## The `else` clause of a loop

Python lets a `for` or `while` loop have an **`else`** block. It runs when the loop
finishes **normally**, that is, without a `break`. If a `break` ended the loop, the
`else` is skipped. A good way to remember it is to read the `else` as **"no break"**.

Its natural use is a search, where the `break` means "found it" and the `else` means
"looked everywhere, found nothing":

```python run
n = 37
for d in range(2, n):
    if n % d == 0:
        print(n, "is divisible by", d)
        break
else:
    print(n, "is prime")
```

Look at the indentation: the `else` lines up with the **`for`**, not with the `if`. That
is how Python knows it belongs to the loop. Replace 37 by 39 and the `break` runs, so the
`else` does not.

:::example Listing the primes with `for`-`else`
**Problem.** Print every prime from 2 to 30.

**Plan.** An outer loop over the candidates `n`. For each one, an inner search for a
divisor `d`; finding one means `n` is not prime, so `break`. If the inner loop finishes
without a `break`, its `else` runs and prints `n`. Lesson 5 showed that we only need to
try `d` up to $\sqrt{n}$. We must *not* stop the search at $\sqrt{n}$ with a second
`break`, because any `break` skips the `else` and `n` would wrongly count as not prime.
Instead we make the range itself end there: `range(2, int(n ** 0.5) + 1)`.

**Solution.**

```python run
for n in range(2, 31):
    for d in range(2, int(n ** 0.5) + 1):
        if n % d == 0:
            break
    else:
        print(n, end=" ")
print()
```

**Trace** of the inner loop for two values of `n`:

| `n` | inner range | `d` | `n % d` | Result |
|---|---|---|---|---|
| 9 | `range(2, 4)`: 2, 3 | 2 | 1 | keep looking |
| 9 | | 3 | 0 | `break`: `else` skipped, 9 not printed |
| 7 | `range(2, 3)`: 2 | 2 | 1 | keep looking |
| 7 | | (range used up) | | no `break`: `else` prints 7 |
| 2 | `range(2, 2)`: empty | | | no iterations, no `break`: `else` prints 2 |

**Check.** The output is `2 3 5 7 11 13 17 19 23 29`: the ten primes up to 30. The last
row of the trace is the subtle one: when the range is empty the loop finishes "normally"
straight away, so the `else` runs and 2 (and 3) are correctly reported as prime.
`int(n ** 0.5)` rounds the square root down; the `+ 1` is needed because the stop of a
range is excluded.
:::

## Leaving nested loops

`break` leaves only the **innermost** loop that contains it. The outer loop carries on:

```python run
for i in range(3):
    for j in range(3):
        if j == 1:
            break           # leaves the j loop only
        print(i, j)
print("done")
```

This prints `0 0`, `1 0`, `2 0`: each inner loop stops at `j == 1`, but the outer loop
runs all three times. To stop *both* loops, set a flag before breaking, and test it in
the outer loop:

:::example A special Pythagorean triple
**Problem.** There is exactly one set of whole numbers $a < b < c$ with
$a^2 + b^2 = c^2$ and $a + b + c = 1000$. Find it, and the product $abc$. (This is
problem 9 of *Project Euler*.)

**Plan.** Try every pair $a < b$; the third side is then fixed, $c = 1000 - a - b$, so we
need only two nested loops instead of three. Keep only $c > b$. When the triple is found,
record it, set a flag and `break`; the outer loop checks the flag and breaks too.
Rough cost: about $1000 \times 1000 / 2 = 500{,}000$ pairs at most, which takes a fraction
of a second.

**Solution.**

```python run
found = False
for a in range(1, 1000):
    for b in range(a + 1, 1000):
        c = 1000 - a - b
        if c <= b:
            break               # c only gets smaller as b grows
        if a * a + b * b == c * c:
            found = True
            break               # leaves the b loop
    if found:
        break                   # leaves the a loop
print(a, b, c, "product:", a * b * c)
```

**Trace** of the key moments:

| `a` | `b` | `c` | Event |
|---|---|---|---|
| 1 | 2 … 499 | 997 … 500 | no triple; at `b = 500`, `c = 499 <= b`: inner `break` |
| 2 … 199 | | | no triple found for any of these `a` |
| 200 | 201 … 374 | 599 … 426 | no triple |
| 200 | 375 | 425 | $200^2 + 375^2 = 180625 = 425^2$: flag, `break` |
| 200 | | | outer loop sees `found`: `break` |

**Check.** $200 + 375 + 425 = 1000$ and $40000 + 140625 = 180625 = 425^2$. The product is
31,875,000. Notice the *first* `break` in the inner loop: it is an optimisation, not the
answer. Because $c$ decreases as $b$ increases, once $c \le b$ no later $b$ can work, so
we stop that inner loop early. (In the next module you will put loops like this inside a
**function**, where `return` leaves every loop at once.)
:::

## Using `break` and `continue` well

`break`, `continue` and loop `else` are powerful, but each one makes the flow of control
jump, and too many jumps make a loop hard to follow. Some guidelines:

* Use `break` for **searches** (stop when found) and for `while True` loops whose exit
  test is naturally in the middle.
* Use `continue` for **filtering out** cases at the top of the body.
* If a loop has several `break`s and `continue`s, consider rewriting it with a clear
  condition or a flag instead.
* Use loop `else` only for "searched everything, found nothing", and consider a comment
  such as `# no break` beside it, because many programmers (in Python and other
  languages) do not know the feature.

## Common mistakes

:::warning What goes wrong with nested loops, `break` and `continue`
1. **Reusing the outer loop's variable name** for the inner loop (`for i ...: for i ...:`).
   The inner loop overwrites it. Use different names, such as `row` and `col`, or `i`
   and `j`.
2. **Initialising in the wrong loop.** A per-row total belongs inside the outer loop,
   before the inner loop; a grand total belongs before both.
3. **Expecting `break` to leave every loop.** It leaves only the innermost one; use a
   flag (or, after the next module, a function with `return`).
4. **`continue` before the update in a `while` loop**: an infinite loop.
5. **Misplacing a loop's `else`.** It must line up with `for`/`while`. Lined up with an
   `if` inside the loop, it becomes that `if`'s `else`, a completely different program.
6. **Forgetting that the `else` also runs when the loop body never ran** (an empty
   range): that is usually what you want, but check.
7. **Underestimating nested loops.** $m \times n$ iterations add up fast; three nested
   loops over 10,000 items each would take hours.
:::

:::quiz Quick check
- q: "How many times does `print` run?"
  code: |
    for i in range(4):
        for j in range(i):
            print(i, j)
  options: ["4", "6", "10", "16"]
  answer: B
  solution: |
    1. The inner range depends on `i`: `range(0)`, `range(1)`, `range(2)`, `range(3)`.
    2. They have 0, 1, 2 and 3 items.
    3. Total: 0 + 1 + 2 + 3 = **6** (B). D would be right if both loops ran 4 times; C counts 1 + 2 + 3 + 4.
- q: "What does this print?"
  code: |
    for n in [4, 6, 9, 10]:
        if n % 2 == 1:
            break
        print(n, end=" ")
    else:
        print("all even", end="")
  options: ["`4 6 `", "`4 6 10 `", "`4 6 all even`", "`4 6 10 all even`"]
  answer: A
  solution: |
    1. `n = 4`: even, so print `4 `. `n = 6`: even, print `6 `.
    2. `n = 9`: odd, so `break` runs and the loop stops; 10 is never reached.
    3. Because the loop ended with `break`, the `else` is skipped.
    4. Output: `4 6 ` (**A**). B would need `continue` instead of `break`; C and D would need the loop to end without a `break`.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["`break` inside an inner loop also stops the outer loop", "`continue` skips the rest of the current iteration only", "A loop's `else` runs when the loop ends without `break`", "A loop's `else` runs when the condition of a `while` loop is false at the very first test"]
  answer: [B, C, D]
  solution: |
    1. A is false: `break` leaves only the innermost loop that contains it.
    2. B is true: `continue` jumps to the next iteration; the loop itself carries on.
    3. C is true: that is the definition of a loop's `else` ("no break").
    4. D is true: if the condition is false immediately, the loop ends normally (with zero iterations and no `break`), so the `else` runs.
- q: "What is `total` after this code?"
  code: |
    total = 0
    for k in range(1, 8):
        if k % 2 == 0:
            continue
        total += k
  options: ["`16`", "`12`", "`28`", "`7`"]
  answer: A
  solution: |
    1. `range(1, 8)` gives 1 to 7.
    2. Even values (2, 4, 6) hit `continue`, so they are skipped.
    3. The odd values are added: 1 + 3 + 5 + 7 = **16** (A). B is the sum of the even values; C is the sum of all of them.
:::

## Exercises

:::exercise [easy] A triangle of stars
Build the string `pattern` that shows a right triangle of `n` rows, row `k` having `k`
stars, with rows separated by `"\n"` (the newline character) and no newline at the end.
For `n = 3` it is `"*\n**\n***"`. Use nested loops (not `"*" * k`).

```python starter
n = 4
pattern = ""
# your loops here
print(pattern)
```
```python tests
assert pattern == "*\n**\n***\n****", "got " + repr(pattern)
```

:::solution
```python
n = 4
pattern = ""
for row in range(1, n + 1):
    if row > 1:
        pattern += "\n"
    for col in range(row):
        pattern += "*"
print(pattern)
```
The inner loop's range depends on `row`. The separator trick from lesson 4 (add the
newline *before* every row except the first) avoids a trailing newline. Printing the
string shows the triangle, because `print` turns each `"\n"` into a line break.
:::
:::

:::exercise [easy] The first multiple of 7
Set `first` to the smallest multiple of 7 that is strictly greater than `n`, using a
`while True` loop with `break`.

```python starter
n = 100
# your code here
print(first)
```
```python tests
assert first == 105, "the first multiple of 7 above 100 is 105, got " + str(first)
```

:::solution
```python
n = 100
first = n + 1
while True:
    if first % 7 == 0:
        break
    first += 1
print(first)
```
Start just above `n` (the multiple must be *strictly* greater) and step up until the
test succeeds. The loop must end, because among any 7 consecutive numbers one is a
multiple of 7. (Arithmetic gives it directly, `n + 7 - n % 7`, but the loop shows the
`while True` shape.)
:::
:::

:::exercise [easy] Skip the multiples of 3
Set `total` to the sum of the numbers from 1 to 20 that are **not** multiples of 3, using
`continue` to skip the multiples.

```python starter
total = 0
# your loop here
print(total)
```
```python tests
assert total == 147, "1 + ... + 20 = 210, minus 3 + 6 + ... + 18 = 63, gives 147; got " + str(total)
```

:::solution
```python
total = 0
for k in range(1, 21):
    if k % 3 == 0:
        continue
    total += k
print(total)
```
Multiples of 3 hit `continue` and never reach `total += k`. In a `for` loop this is safe,
because the loop fetches the next `k` itself; the same code in a `while` loop would need
the update *before* the `continue`.
:::
:::

:::exercise [medium] Pairs that add up
Set `pairs` to the number of pairs of positions `i < j` in `nums` with
`nums[i] + nums[j] == target`.

```python starter
nums = [1, 5, 3, 3, 7, 2, 4, -1]
target = 6
# your code here
print(pairs)
```
```python tests
assert pairs == 4, "there are 4 pairs (one of them uses the -1), got " + str(pairs)
```

:::hint
Use the "every pair once" loops from this lesson: `i` over all positions and `j` from
`i + 1`. Inside, it is the counter pattern from lesson 5.
:::

:::solution
```python
nums = [1, 5, 3, 3, 7, 2, 4, -1]
target = 6
pairs = 0
for i in range(len(nums)):
    for j in range(i + 1, len(nums)):
        if nums[i] + nums[j] == target:
            pairs += 1
print(pairs)
```
The four pairs are 1 + 5 (positions 0 and 1), 3 + 3 (positions 2 and 3), 7 + (-1)
(positions 4 and 7) and 2 + 4 (positions 5 and 6). The 7 + (-1) pair is the one people
miss when counting by hand; add `print(i, j)` inside the `if` to see all four. Starting
`j` at `i + 1` stops a pair being counted twice (`i, j` and `j, i`) and stops the `3` at position 2 being paired with itself.
:::
:::

:::exercise [medium] Prime with `for`-`else`
Set `is_prime` for the number `n` using a `for` loop with `break` and an `else` clause.
Numbers below 2 are not prime.

```python starter
n = 221
# your code here
print(is_prime)
```
```python tests
assert is_prime == False, "221 = 13 * 17, so it is not prime"
```

:::solution
```python
n = 221
if n < 2:
    is_prime = False
else:
    for d in range(2, int(n ** 0.5) + 1):
        if n % d == 0:
            is_prime = False
            break
    else:
        is_prime = True
print(is_prime)
```
The `else` belongs to the `for` (same indentation) and runs only if no divisor caused a
`break`. For 221, the loop tries 2, 3, …, 13 and breaks at 13, since $221 = 13 \times 17$.
Both paths set `is_prime`, so the `print` is always safe.
:::
:::

:::exercise [medium] Lock codes
A lock has three dials, each 0 to 9. Using three nested loops, set `count` to the number
of codes whose three digits add up to exactly 10, and `first_code` to the first such code
in dial order, written as a three-character string (such as `"019"`).

```python starter
# your code here
print(count, first_code)
```
```python tests
assert count == 63, "63 codes have digits adding up to 10, got " + str(count)
assert first_code == "019", "the first code in order is 019, got " + repr(first_code)
```

:::hint
Loop `a`, `b`, `c` over `range(10)`. Start `first_code` as `""`, and only set it when it is
still `""` (the "first match" idea from lesson 5). `str(a) + str(b) + str(c)` builds the
string.
:::

:::solution
```python
count = 0
first_code = ""
for a in range(10):
    for b in range(10):
        for c in range(10):
            if a + b + c == 10:
                count += 1
                if first_code == "":
                    first_code = str(a) + str(b) + str(c)
print(count, first_code)
```
The innermost body runs $10^3 = 1000$ times, once per code, in odometer order 000, 001,
…, 999. The first code that sums to 10 is 019. Counting with a formula is harder than it
looks (the "stars and bars" method from combinatorics gives 66, then you must remove the
3 cases where one digit would have to be 10), which is why brute force by nested loops is
so useful for checking such answers.
:::
:::

:::exercise [hard] The first pair, then stop
Find the **first** pair of positions `i < j` (in the order of the nested loops) with
`nums[i] + nums[j] == target`. Set `first_i` and `first_j` to them, or both to `-1` if
there is no such pair. Both loops must stop as soon as the pair is found: use a flag.

```python starter
nums = [8, 3, 11, 6, 2, 9]
target = 11
# your code here
print(first_i, first_j)
```
```python tests
assert (first_i, first_j) == (0, 1), "8 + 3 = 11 at positions 0 and 1, got " + str((first_i, first_j))
```

:::hint
Set `first_i = first_j = -1` and `found = False` before the loops. In the inner loop, when
the sum matches, record `i` and `j`, set `found = True` and `break`. After the inner
loop, inside the outer loop, `if found: break`.
:::

:::solution
```python
nums = [8, 3, 11, 6, 2, 9]
target = 11
first_i = -1
first_j = -1
found = False
for i in range(len(nums)):
    for j in range(i + 1, len(nums)):
        if nums[i] + nums[j] == target:
            first_i = i
            first_j = j
            found = True
            break
    if found:
        break
print(first_i, first_j)
```
The inner `break` stops the search over `j`; the flag carries the news out to the outer
loop, whose `break` stops the search over `i`. Without the outer `break`, the program
would carry on and, depending on how you wrote the recording, might overwrite the first
pair with a later one (here 2 + 9 at positions 4 and 5). Try `target = 100`: no pair
exists, the loops run to completion, and both stay `-1`.
:::
:::

:::exercise [hard] Perfect numbers
A number is **perfect** if it equals the sum of its divisors smaller than itself:
$28 = 1 + 2 + 4 + 7 + 14$. Set `perfect_sum` to the sum of all perfect numbers below
10,000. Make it fast by finding divisors in pairs, only trying `d` up to $\sqrt{n}$.

```python starter
limit = 10000
# your code here
print(perfect_sum)
```
```python tests
assert perfect_sum == 8658, "the perfect numbers below 10000 are 6, 28, 496 and 8128, which add to 8658; got " + str(perfect_sum)
```

:::hint
For each `n` from 2 to `limit - 1`, start a divisor total at 1 (1 divides everything).
For `d` from 2 while `d * d <= n`: if `d` divides `n`, add both `d` and its partner
`n // d`, but add only one of them when they are equal ($d^2 = n$).
:::

:::solution
```python
limit = 10000
perfect_sum = 0
for n in range(2, limit):
    divisor_total = 1
    d = 2
    while d * d <= n:
        if n % d == 0:
            divisor_total += d
            partner = n // d
            if partner != d:
                divisor_total += partner
        d += 1
    if divisor_total == n:
        perfect_sum += n
print(perfect_sum)
```
Divisors come in pairs $d \times (n/d) = n$, and in each pair one is at most $\sqrt n$,
so trying `d` up to $\sqrt n$ finds them all with about 100 tries per number instead of
up to 10,000: roughly 670,000 inner iterations in total instead of 50 million. The
`partner != d` test stops a square's root being counted twice (for 16, 4 × 4). Euclid
proved that $2^{p-1}(2^p - 1)$ is perfect whenever $2^p - 1$ is prime; whether any *odd*
perfect number exists is one of the oldest unsolved problems in mathematics.
:::
:::

:::exercise [hard] A number pyramid
Build `pyramid`, a string of `n` lines separated by `"\n"` (no newline at the end). Line
`k` (from 1) has `n - k` spaces, then the digits counting up from 1 to `k` and back down
to 1. For `n = 3`:

```text
  1
 121
12321
```

```python starter
n = 4
pyramid = ""
# your loops here
print(pyramid)
```
```python tests
assert pyramid == "   1\n  121\n 12321\n1234321", "got " + repr(pyramid)
```

:::hint
Inside the outer loop over `k`, use three inner loops one after another: spaces with
`range(n - k)`, digits up with `range(1, k + 1)`, digits down with `range(k - 1, 0, -1)`.
:::

:::solution
```python
n = 4
pyramid = ""
for k in range(1, n + 1):
    if k > 1:
        pyramid += "\n"
    for s in range(n - k):
        pyramid += " "
    for d in range(1, k + 1):
        pyramid += str(d)
    for d in range(k - 1, 0, -1):
        pyramid += str(d)
print(pyramid)
```
One outer loop, three inner loops in sequence (not nested in each other). Getting the
three ranges right is the whole exercise: `range(k - 1, 0, -1)` counts down from `k - 1`
to 1, and is empty when `k = 1`, so the top line is just `1`. Line `k` has
$(n - k) + k + (k - 1) = n + k - 1$ characters, which is a quick way to check the output.
:::
:::

:::summary
- A **nested loop** runs its inner loop completely for each iteration of the outer loop; the inner body runs $m \times n$ times. Inner ranges may depend on the outer variable (triangles: $n(n+1)/2$; pairs with `j` from `i + 1`: $n(n-1)/2$).
- `print(..., end="")` builds a line piece by piece; a plain `print()` after the inner loop ends it.
- `break` leaves the innermost loop at once. `while True` with a `break` in the middle suits validation and menus, but check that the `break` is reachable.
- `continue` skips to the next iteration; in a `while` loop, never put it before the update.
- A loop's `else` runs only if the loop ended **without** `break` (including when it ran zero times): read it as "no break". It is ideal for "searched everything, found nothing".
- To leave two loops at once, set a flag before `break` and test it in the outer loop.
- Use `break`/`continue` to make searches and filters clearer, not to tangle the flow.
:::
