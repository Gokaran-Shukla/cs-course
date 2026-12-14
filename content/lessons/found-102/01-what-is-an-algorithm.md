---
title: "What is an algorithm?"
minutes: 45
objectives:
  - "Define an algorithm and name the five properties every algorithm must have"
  - "Spot ambiguous or incomplete instructions and rewrite them precisely"
  - "Recognise sequence, selection and repetition in everyday procedures"
  - "Compare two correct algorithms for the same problem by counting the work they do"
  - "Show that an algorithm is wrong by finding a single counterexample"
---

A shop assistant owes you 87 cents. Without a pause they hand over a 50, a 20, a 10, a 5
and a 2: five coins, the fewest possible. Nobody taught them a formula, yet they get it
right for 87 cents, for 43 cents, for any amount at all. Could you write their method down
so precisely that a machine with no common sense whatsoever could follow it and never make
a mistake? If you can, you have written an **algorithm**, and you have done the most
important part of programming before typing a single line of code.

## Recipes for a machine with no common sense

An **algorithm** is a finite list of precise, unambiguous steps that turns some **input**
into the desired **output**, and does so for every possible input of the right kind.

The word comes from the name of Muhammad ibn Mūsā al-Khwārizmī, a mathematician who worked
in Baghdad's House of Wisdom in the ninth century. His book on calculating with the new
Hindu-Arabic numerals was translated into Latin as *Algoritmi de numero Indorum*
("al-Khwārizmī on the Indian numbers"), and his name slowly turned into our word.

Two more words are worth having from the start:

* A **problem** is a general task, such as "find the largest of three numbers".
* An **instance** of the problem is one particular case of it, such as "find the largest
  of 4, 9 and 2".

An algorithm solves the *problem*: it must work on every instance, not just the one you
happened to try. That single requirement is what separates an algorithm from a lucky guess.

A cooking recipe is the usual first comparison, and it is a good one up to a point. A
recipe has inputs (ingredients), steps in order, and an output (dinner). But recipes lean
heavily on the cook's common sense:

* "Add salt **to taste**." How much is that?
* "Bake **until golden**." What exactly counts as golden?
* "Beat the eggs." With what? For how long?

A human cook fills these gaps without noticing. A computer cannot. It does *exactly* what
the instructions say, nothing more, and it never guesses what you meant. Teachers have a
famous demonstration of this: students write instructions for making a jam sandwich, and
the teacher follows them with ruthless literalness. "Put the jam on the bread" gets the
whole unopened jar placed on top of the loaf. The class laughs, and then learns the
lesson for life: **an instruction is only as good as its least ambiguous reading.**

:::definition Ambiguous
An instruction is **ambiguous** if it can reasonably be read in more than one way, or if
following it needs knowledge the follower doesn't have. Algorithms must contain no
ambiguous steps.
:::

## The five properties of an algorithm

In *The Art of Computer Programming*, Donald Knuth listed five properties that every
algorithm must have. They make a handy checklist for anything you write.

| Property | Meaning | A step that breaks it |
|---|---|---|
| **Finiteness** | It always stops after a finite number of steps. | "Keep adding 2, starting from 0, until you reach 7." (You never land on 7.) |
| **Definiteness** | Every step is precise and has exactly one meaning. | "Add a little salt." |
| **Input** | It takes zero or more inputs from a stated set. | "Divide by the number" when nobody says which number. |
| **Output** | It produces at least one result related to the input. | A procedure that computes a total and then never reports it. |
| **Effectiveness** | Every step is basic enough to actually be carried out. | "Write down the exact value of $\pi$." (It has infinitely many digits.) |

Look at the first row again. "Keep adding 2 until you reach 7" sounds harmless, but
starting from 0 you get 0, 2, 4, 6, 8, 10, … and never hit 7 exactly. A computer would
keep going for ever. The fix is a stopping condition that is *guaranteed* to happen:
"until the number is **greater than or equal to** 7". You will meet this exact bug again in
real code, where it is called an **infinite loop**.

:::tip An algorithm is not a program
An algorithm is the *method*; a **program** is that method written in a particular
programming language. The change-making algorithm is the same whether you write it in
English, Python, C or as a flowchart on a whiteboard. That is why good programmers design
the algorithm first and only then choose how to write it down.
:::

## Three building blocks: sequence, selection and repetition

Here is the shop assistant's method, written as an algorithm. The coins are the euro
cent coins: 50, 20, 10, 5, 2 and 1.

```text
Algorithm: MAKE CHANGE
Input:  an amount owed, in whole cents (0 or more)
Output: how many of each coin to hand over

1. Take the coins in order from largest to smallest: 50, 20, 10, 5, 2, 1.
2. For each coin in that order:
     a. While the coin is not bigger than the amount still owed:
          hand over one of that coin, and
          subtract its value from the amount still owed.
3. When every coin has been considered, stop. The amount owed is now 0.
```

Read it slowly, and notice that three different kinds of step appear:

1. **Sequence**: steps happen one after another, in the order written. Step 1 comes before
   step 2, and inside step 2a the coin is handed over *before* its value is subtracted.
2. **Selection**: a choice. "Is the coin bigger than the amount still owed?" decides
   whether to hand one over or move on to the next coin.
3. **Repetition**: doing something again and again. "For each coin" repeats step 2 six
   times, and "while the coin is not bigger…" can repeat 2a several times for one coin.

A remarkable fact of computer science is that **these three building blocks are enough**.
Every algorithm that any computer can carry out can be built from sequence, selection and
repetition. (Corrado Böhm and Giuseppe Jacopini proved a version of this in 1966.) In the
module *Control flow* you'll learn Python's `if` statement for selection and its `while`
and `for` loops for repetition. Today you can already do a great deal with sequence alone,
plus the two arithmetic operators from the last module that are perfect for this job:
`//` (whole-number division) and `%` (remainder).

```python run
print(87 // 50, "fifty, with", 87 % 50, "cents still owed")
print(37 // 20, "twenty, with", 37 % 20, "cents still owed")
```

`87 // 50` is how many whole 50s fit into 87 (one), and `87 % 50` is what is left over
(37). So "hand over 50s while you can" can be done in one step, with no repetition at all.

:::example Making change for 87 cents
**Problem.** Write a program that works out the coins for 87 cents, using as few coins as
possible, and prints how many of each coin to give and the total number of coins.

**Plan.** Follow MAKE CHANGE, but replace each "while the coin fits, hand one over" with a
single `//` (how many of this coin) and a single `%` (what is left owed afterwards).
Keep a variable `amount` for the amount still owed and update it after each coin.

**Solution.**

1. Set `amount = 87`.
2. For the 50s: `fifties = amount // 50`, then `amount = amount % 50`.
3. Repeat the same two lines for 20, 10, 5 and 2.
4. Whatever is left must be paid in 1-cent coins.
5. Print each count and their sum.

```python run
amount = 87          # cents still owed

fifties = amount // 50
amount = amount % 50
twenties = amount // 20
amount = amount % 20
tens = amount // 10
amount = amount % 10
fives = amount // 5
amount = amount % 5
twos = amount // 2
amount = amount % 2
ones = amount        # whatever is left is paid in 1-cent coins

print("50c:", fifties, " 20c:", twenties, " 10c:", tens)
print(" 5c:", fives, "  2c:", twos, "  1c:", ones)
print("Coins used:", fifties + twenties + tens + fives + twos + ones)
```

**Check.** The program gives one each of 50, 20, 10, 5 and 2. Their values add up to
$50 + 20 + 10 + 5 + 2 = 87$, so the change is right, and 5 coins matches what the shop
assistant did. Now change the first line to `amount = 99` and predict the answer before
running: 50 + 20 + 20 + 5 + 2 + 2, which is 6 coins.

**Reflection.** The same pattern, "how many fit (`//`), then what's left (`%`)",
appears all over programming: seconds into hours, minutes and seconds; a number into its
digits; days into weeks. Spotting a pattern you've solved before is one of the habits
this module is about.
:::

## Same problem, different algorithms

There is usually more than one correct algorithm for a problem, and they can differ
enormously in how much work they do.

The story goes that around 1786 a schoolteacher in Brunswick set his class a long, dull
task to keep them quiet: add up all the whole numbers from 1 to 100. One boy, the
nine-year-old Carl Friedrich Gauss, wrote the answer almost at once. Here are two
algorithms for the problem.

**Algorithm A (one at a time).** Start a running total at 0. Add 1, then 2, then 3, and
so on up to 100.

**Algorithm B (Gauss's pairing).** Write the numbers forwards and backwards and add the
columns:

```text
   1 +   2 +   3 + ... +  99 + 100
 100 +  99 +  98 + ... +   2 +   1
 -----------------------------------
 101 + 101 + 101 + ... + 101 + 101     (100 columns)
```

The two rows together add up to $100 \times 101 = 10100$, so one row is half of that,
$5050$. In general,

$$1 + 2 + \dots + n = \frac{n(n+1)}{2}.$$

Both algorithms are correct. The difference is the **amount of work**. Algorithm A does
one addition per number: 100 additions for $n = 100$, a million for $n = 1{,}000{,}000$.
Algorithm B does one addition, one multiplication and one division, *whatever* $n$ is.

Here are both in Python. Algorithm A needs repetition, so it uses a `while` loop. You
will learn loops properly in the *Control flow* module; for now read it as "repeat the
indented lines for as long as `k <= n` is true".

```python run
n = 100

# Algorithm A: add the numbers one at a time
total = 0
k = 1
additions = 0
while k <= n:              # repeat the indented lines while k is at most n
    total = total + k
    additions = additions + 1
    k = k + 1
print("Algorithm A:", total, "using", additions, "additions")

# Algorithm B: Gauss's formula
print("Algorithm B:", n * (n + 1) // 2, "using 3 operations")
```

Change `n = 100` to `n = 1000000` and run it again. Algorithm A visibly takes longer;
Algorithm B answers instantly. Measuring how the work grows as the input grows is called
**algorithm analysis**, and it is a central topic of the *Data Structures and Algorithms*
track. Today's point is simpler: **before you code, ask whether there is a smarter
method.**

## Is it correct? Examples versus counterexamples

How do you know an algorithm is right? Trying it on a few instances is a good start, and
you should always do it. But examples can only ever show that it works *on those
examples*.

The opposite direction is much stronger. A **counterexample** is a single instance on
which the algorithm gives the wrong answer. **One counterexample is enough to prove an
algorithm wrong**, no matter how many examples it passed.

MAKE CHANGE is an example of a **greedy algorithm**: at every step it grabs the biggest
thing that fits and never reconsiders. For euro coins, greedy always finds the fewest
coins. But imagine a country whose only coins are 1, 3 and 4 cents, and you owe 6 cents.

```python run
# Greedy change with coins of 4, 3 and 1 cents
amount = 6
fours = amount // 4
amount = amount % 4
threes = amount // 3
amount = amount % 3
ones = amount
print("Greedy gives:", fours, "x 4c,", threes, "x 3c,", ones, "x 1c")
print("Coins used:", fours + threes + ones)
print("But 3c + 3c = 6c uses only 2 coins!")
```

Greedy takes a 4 first and is then stuck paying the remaining 2 with two 1s: three coins.
Two 3s would do it with two. So "greedy change gives the fewest coins" is **false in
general**; it is true only for some coin systems, called *canonical* ones, and the euro
is one of them. The algorithm didn't change; the input set did. That is why the **Input**
property in Knuth's list matters: an algorithm's correctness is always relative to the
inputs it promises to handle.

:::example The largest of three cards
**Problem.** Three cards lie face down, each with a whole number on it. Write an algorithm
that a robot could follow to announce the largest number. The robot can turn a card over,
compare two numbers, and remember one number at a time in its "memory".

**Plan (Pólya would say: understand first).** The input is three numbers; the output is
one number, the largest. The robot can only compare two numbers at a time, so the trick
is to keep a **best so far** and compare each new card against it.

**Solution.**

```text
Algorithm: LARGEST OF THREE
1. Turn over card 1. Remember its number as BEST.
2. Turn over card 2. If its number is greater than BEST, remember it as BEST instead.
3. Turn over card 3. If its number is greater than BEST, remember it as BEST instead.
4. Announce BEST.
```

**Check.** Test it on instances chosen to put the largest card in every position, plus
the awkward cases:

| Cards | After step 1 | After step 2 | After step 3 | Announced | Correct? |
|---|---|---|---|---|---|
| 9, 3, 5 | 9 | 9 | 9 | 9 | yes |
| 3, 9, 5 | 3 | 9 | 9 | 9 | yes |
| 3, 5, 9 | 3 | 5 | 9 | 9 | yes |
| 7, 7, 7 | 7 | 7 | 7 | 7 | yes (a tie) |
| -4, -8, -1 | -4 | -4 | -1 | -1 | yes (negatives) |

Every step is definite ("greater than" has one meaning), there are exactly four steps
(finite), there's an input and an output, and each step is something the robot can do.
It passes Knuth's checklist.

**Reflection.** This "best so far" idea scales: for a thousand cards you just repeat
step 2 for each new card. In lesson 3 you'll write it as pseudocode and in Python.
:::

:::aside The oldest algorithm still in daily use
Around 300 BCE Euclid described a method for the **greatest common divisor** (gcd) of two
whole numbers: the largest number that divides both. *While the second number isn't 0,
replace the pair (a, b) by (b, the remainder of a divided by b). When the second number is
0, the first one is the gcd.* For 48 and 18: (48, 18) → (18, 12) → (12, 6) → (6, 0), so
the gcd is 6. Your phone runs this algorithm every time it sets up a secure connection,
because the cryptography behind it (RSA) needs gcd calculations.

```python run
a = 48
b = 18
while b != 0:          # != means "is not equal to"
    print("pair:", a, b)
    r = a % b
    a = b
    b = r
print("gcd:", a)
```
Why does it always stop? The remainder `a % b` is always smaller than `b`, so the second
number shrinks every time, and a whole number that keeps shrinking must reach 0. That
argument is a tiny **proof of finiteness**, the kind you'll write properly in the
*Discrete Mathematics* module.
:::

:::warning Common mistakes when writing algorithms
1. **Leaning on common sense.** "Sort out the change" or "pick the obvious one" mean
   nothing to a machine. If a step needs judgement, break it into steps that don't.
2. **No guaranteed stop.** "Until you reach 7", "until it looks right". Make the stopping
   condition something that is certain to become true.
3. **Forgetting the awkward inputs.** Ties, zero, negative numbers, an amount of 0 cents,
   an empty list. Most real bugs live in these corners.
4. **Believing examples are proof.** Ten passing examples don't show an algorithm is
   correct; one failing example shows it is wrong. Hunt for counterexamples.
5. **Confusing the algorithm with the code.** If the method is wrong, no amount of
   careful Python will fix it. Get the method right first.
:::

:::quiz Quick check
- q: "Which of these is **not** one of Knuth's properties of an algorithm?"
  options: ["Finiteness: it always stops", "Definiteness: each step has one meaning", "It is written in a programming language", "It produces at least one output"]
  answer: C
  solution: |
    1. Knuth's five properties are finiteness, definiteness, input, output and effectiveness.
    2. A, B and D are on that list.
    3. C is not: an algorithm is a *method*, and it can be written in English, pseudocode, a flowchart or any programming language. A program is an algorithm written in a programming language, but the algorithm itself isn't tied to one. The answer is **C**.
- q: "Which instructions are too ambiguous for a machine to follow? Select all that apply."
  type: multi
  options: ["Add salt to taste", "Set the oven to 180 °C", "Bake until golden", "Stir for exactly 2 minutes"]
  answer: [A, C]
  solution: |
    1. A needs a judgement ("to taste") that a machine can't make: ambiguous.
    2. B names an exact temperature: precise.
    3. C needs a judgement of colour with no stated test: ambiguous.
    4. D names an exact action and time: precise.
    5. So the ambiguous ones are **A and C**.
- q: "Using greedy change with coins of 4, 3 and 1 cents, how many coins are given for 6 cents?"
  options: ["2", "3", "4", "6"]
  answer: B
  solution: |
    1. Greedy takes the largest coin that fits first: one 4c, leaving 2c.
    2. 3c doesn't fit into 2c, so it moves on.
    3. The 2c left is paid with two 1c coins.
    4. Total: 1 + 0 + 2 = **3** coins. (The best answer, two 3c coins, is 2, which is why this is a counterexample to greedy being optimal; but the question asks what greedy *gives*.)
- q: "What does Gauss's formula give for $1 + 2 + \\dots + 1000$?"
  options: ["500000", "500500", "1001000", "501000"]
  answer: B
  solution: |
    1. The formula is $n(n+1)/2$ with $n = 1000$.
    2. $1000 \times 1001 = 1001000$.
    3. Halve it: $500500$. The answer is **B**. C forgot to halve; A used $n \times n / 2$.
- q: "In MAKE CHANGE, which building blocks appear? Select all that apply."
  type: multi
  options: ["Sequence", "Selection", "Repetition"]
  answer: [A, B, C]
  solution: |
    1. Sequence: steps happen in the written order (consider a coin, hand it over, subtract).
    2. Selection: "is the coin bigger than the amount still owed?" chooses what happens next.
    3. Repetition: "for each coin" and "while the coin fits" repeat steps.
    4. All three appear: **A, B and C**.
:::

## Exercises

:::exercise [easy] Seconds into hours, minutes and seconds
A stopwatch shows a total number of seconds. Using `//` and `%` only (no loops), set the
variables `hours`, `minutes` and `seconds` so that `total = 7384` becomes 2 hours,
3 minutes and 4 seconds. Your code should still work if someone changes `total`.

```python starter
total = 7384

hours = 0      # replace with a calculation
minutes = 0    # replace with a calculation
seconds = 0    # replace with a calculation

print(hours, "h", minutes, "min", seconds, "s")
```
```python tests
assert hours == 2, f"hours should be 2, got {hours}"
assert minutes == 3, f"minutes should be 3, got {minutes}"
assert seconds == 4, f"seconds should be 4, got {seconds}"
assert hours * 3600 + minutes * 60 + seconds == total, "the three parts must add back up to total"
assert 0 <= minutes < 60 and 0 <= seconds < 60, "minutes and seconds must each be between 0 and 59"
```

:::hint
It's the change-making pattern with "coins" worth 3600 and 60. How many whole hours fit
into `total`? What's left after taking them out?
:::

:::solution
```python
total = 7384

hours = total // 3600
rest = total % 3600
minutes = rest // 60
seconds = rest % 60

print(hours, "h", minutes, "min", seconds, "s")
```
1. `7384 // 3600` is 2: two whole hours fit.
2. `7384 % 3600` is 184 seconds left over.
3. `184 // 60` is 3 whole minutes, and `184 % 60` is 4 seconds.

This is exactly MAKE CHANGE with "coins" of 3600 and 60 seconds. Recognising that is
worth more than the answer itself.
:::
:::

:::exercise [easy] Taking a number apart
Set `n = 472`. Using `//` and `%`, set `hundreds`, `tens` and `ones` to its three digits,
and `digit_sum` to their sum (4 + 7 + 2 = 13). It should work for any three-digit `n`.

```python starter
n = 472

hundreds = 0
tens = 0
ones = 0
digit_sum = 0

print(hundreds, tens, ones, "sum:", digit_sum)
```
```python tests
assert hundreds == 4, f"hundreds should be 4, got {hundreds}"
assert tens == 7, f"tens should be 7, got {tens}"
assert ones == 2, f"ones should be 2, got {ones}"
assert digit_sum == 13, f"digit_sum should be 13, got {digit_sum}"
assert hundreds * 100 + tens * 10 + ones == n, "the digits must rebuild n"
```

:::hint
`n % 10` is the last digit. `n // 10` chops the last digit off. What is `n // 100`?
:::

:::solution
```python
n = 472

hundreds = n // 100        # 472 // 100 = 4
tens = (n // 10) % 10      # 472 // 10 = 47, and 47 % 10 = 7
ones = n % 10              # 472 % 10 = 2
digit_sum = hundreds + tens + ones

print(hundreds, tens, ones, "sum:", digit_sum)
```
Dividing by 10 with `//` shifts the number one place to the right (dropping the last
digit), and `% 10` reads the last digit. Combining the two lets you reach any digit.
:::
:::

:::exercise [easy] Is it an algorithm?
For each procedure, say which of Knuth's five properties (finiteness, definiteness,
input, output, effectiveness) it breaks, if any.

1. "Start at 1. Keep doubling the number until it equals 100. Then print it."
2. "Take two whole numbers. Print the larger one."
3. "Take a positive whole number. Print a number that is roughly half of it."
4. "Take a list of names. Sort them alphabetically." (No output step.)
5. "Print every digit of $\sqrt{2}$."

:::solution
1. **Finiteness.** 1, 2, 4, 8, 16, 32, 64, 128, … never equals 100, so it never stops.
   Fix: "until it is at least 100".
2. **None.** It has an input (two numbers), one definite step, an output, and it stops.
   (If the numbers are equal, "the larger" is either one; you might add "if equal, print
   either" to be fully definite.)
3. **Definiteness.** "Roughly half" has many readings (7 → 3? 4? 3.5?). Fix: "print
   `n // 2`".
4. **Output.** It does work but never reports a result. Fix: add "print the sorted list".
5. **Finiteness** (and effectiveness): $\sqrt 2$ is irrational, with infinitely many
   digits, so printing all of them never ends.
:::
:::

:::exercise [medium] Change for 4.63 euros
Euro coins come in 200, 100, 50, 20, 10, 5, 2 and 1 cents. Set `amount = 463` and compute
`total_coins`, the number of coins greedy change hands over. Print how many of each coin
are used as well.

```python starter
amount = 463

total_coins = 0   # replace this with your calculation

print("Coins used:", total_coins)
```
```python tests
assert total_coins == 6, f"463 cents needs 6 coins (2x200, 50, 10, 2, 1); got {total_coins}"
```

:::hint
Copy the pattern from the worked example, adding lines for the 200 and 100 coins at the
start. Keep a running `amount` that you update with `%` after each coin.
:::

:::solution
```python
amount = 463

c200 = amount // 200
amount = amount % 200
c100 = amount // 100
amount = amount % 100
c50 = amount // 50
amount = amount % 50
c20 = amount // 20
amount = amount % 20
c10 = amount // 10
amount = amount % 10
c5 = amount // 5
amount = amount % 5
c2 = amount // 2
amount = amount % 2
c1 = amount

total_coins = c200 + c100 + c50 + c20 + c10 + c5 + c2 + c1
print("200:", c200, "100:", c100, "50:", c50, "20:", c20)
print("10:", c10, "5:", c5, "2:", c2, "1:", c1)
print("Coins used:", total_coins)
```
463 → two 200s (63 left) → no 100 → one 50 (13 left) → no 20 → one 10 (3 left) → no 5 →
one 2 (1 left) → one 1. That is 2 + 1 + 1 + 1 + 1 = 6 coins, and
$400 + 50 + 10 + 2 + 1 = 463$. The program is long and repetitive; once you know loops,
it shrinks to a few lines that work for *any* list of coins.
:::
:::

:::exercise [medium] Sum of a range, the smart way
Generalise Gauss's trick. Set `a = 17` and `b = 92`, and compute `total`, the sum
$a + (a+1) + \dots + b$, **without a loop**, using a formula. Use `//` so the answer is a
whole number.

```python starter
a = 17
b = 92

total = 0   # use a formula

print("Sum from", a, "to", b, "is", total)
```
```python tests
assert total == sum(range(a, b + 1)), f"expected {sum(range(a, b + 1))}, got {total}"
assert isinstance(total, int), "use // so that total is a whole number (int), not a float"
```

:::hint
Pair the first number with the last, the second with the second-to-last, and so on. What
does each pair add up to? How many numbers are there from `a` to `b` inclusive? (Careful:
from 3 to 5 there are 3 numbers, not 2.)
:::

:::solution
```python
a = 17
b = 92

count = b - a + 1                # how many numbers: 76
total = (a + b) * count // 2     # each pair sums to a + b

print("Sum from", a, "to", b, "is", total)
```
1. Writing the numbers forwards and backwards, every column adds to $a + b = 109$.
2. There are $b - a + 1 = 76$ columns. (Forgetting the $+1$ is the classic
   **off-by-one error**.)
3. Two rows add to $109 \times 76 = 8284$, so one row is $8284 / 2 = 4142$.

$(a+b)$ times the count is always even (if the count is odd, $a + b$ is even), so `//`
loses nothing.
:::
:::

:::exercise [hard] When greedy goes wrong
Imagine a country whose only coins are 25, 10 and 1 cents (American coins without the
5-cent nickel).

1. What does greedy change give for 30 cents? What is the best possible?
2. What is the **smallest** amount for which greedy fails to use the fewest coins? Argue
   why no smaller amount fails.

:::hint
Below 25, greedy uses only 10s and 1s. Can a different mix of 10s and 1s ever beat it?
From 25 upwards, compare "one 25 plus ones" with "some 10s plus ones".
:::

:::solution
1. Greedy takes 25, then five 1s: **6 coins**. The best is three 10s: **3 coins**.
2. **30 is the smallest failing amount.**
   * For amounts below 25, only 10s and 1s fit. Using fewer 10s than greedy would replace
     one 10 by ten 1s, which is worse. So greedy is best.
   * For 25 to 29, greedy uses 1 coin of 25 plus $(n - 25)$ ones: at most 5 coins. Without
     the 25, you'd need two 10s and $(n - 20)$ ones: at least 7 coins. So greedy wins.
   * At 30, greedy uses 6 coins but three 10s use 3: the first counterexample.

The lesson: an algorithm can be right for one input set (euro coins) and wrong for another
(25-10-1 coins). Always say which inputs an algorithm is meant for.
:::
:::

:::exercise [hard] Euclid by hand
Use Euclid's algorithm (from the "Going deeper" box) to find the gcd of 1071 and 462 by
hand. Write down every pair, and say how many times the remainder was computed. Then check
your answer by running the box's code with the new numbers.

:::hint
$1071 = 2 \times 462 + 147$, so the first remainder is 147.
:::

:::solution
| Pair (a, b) | a % b |
|---|---|
| (1071, 462) | 147 |
| (462, 147) | 21 |
| (147, 21) | 0 |
| (21, 0) | stop |

The remainder was computed **3 times**, and the gcd is **21**. Check: $1071 = 21 \times 51$
and $462 = 21 \times 22$, and 51 and 22 share no common factor, so nothing larger than 21
divides both. Euclid's algorithm needed 3 steps; trying every possible divisor from 462
downwards would have needed hundreds. Same problem, very different amounts of work.
:::
:::

:::exercise [hard] The second largest of four
Write an algorithm, in numbered English steps like LARGEST OF THREE, that a robot could
follow to announce the **second largest** of four cards. The robot can remember **two**
numbers, which you can call FIRST and SECOND. Decide what "second largest" means when
there are ties (for 9, 9, 4, 2, is it 9 or 4?) and say so. Test your algorithm on at least
four instances, including one with a tie.

:::hint
Start with FIRST = the larger of cards 1 and 2 and SECOND = the smaller. Each new card can
be bigger than FIRST, between the two, or no bigger than SECOND. What should happen in each
case?
:::

:::solution
We decide that ties count separately, so for 9, 9, 4, 2 the second largest is 9 (it is
the second card when the cards are sorted from largest to smallest).

```text
Algorithm: SECOND LARGEST OF FOUR
1. Turn over cards 1 and 2. Set FIRST to the larger and SECOND to the smaller
   (if they are equal, set both to that number).
2. For each of cards 3 and 4, in turn, with its number X:
     a. If X is greater than FIRST: set SECOND to FIRST, then set FIRST to X.
     b. Otherwise, if X is greater than SECOND: set SECOND to X.
     c. Otherwise: do nothing.
3. Announce SECOND.
```

| Cards | After step 1 (F, S) | After card 3 | After card 4 | Answer |
|---|---|---|---|---|
| 5, 8, 3, 7 | (8, 5) | (8, 5) | (8, 7) | 7 |
| 1, 2, 3, 4 | (2, 1) | (3, 2) | (4, 3) | 3 |
| 9, 9, 4, 2 | (9, 9) | (9, 9) | (9, 9) | 9 |
| 4, 3, 9, 9 | (4, 3) | (9, 4) | (9, 9) | 9 |

The last row is a good test: card 4 is 9, which is **not** greater than FIRST (9), but is
greater than SECOND (4), so step 2b sets SECOND to 9. Answer 9, matching our tie rule.

The order inside 2a matters: if you set FIRST to X *before* copying FIRST into SECOND, the
old largest is lost and SECOND becomes X too. Sequence is a building block for a reason.
:::
:::

:::summary
- An **algorithm** is a finite list of precise steps that turns input into output for *every* instance of a problem, not just one example.
- Knuth's five properties: **finiteness**, **definiteness**, **input**, **output**, **effectiveness**. Use them as a checklist.
- Every algorithm is built from **sequence**, **selection** and **repetition**.
- `//` and `%` together answer "how many fit, and what's left?", a pattern behind change-making, time conversion and digit extraction.
- Different correct algorithms can do wildly different amounts of work (adding 1 to $n$ one by one versus Gauss's $n(n+1)/2$).
- Examples can't prove an algorithm correct; **one counterexample** proves it wrong. Greedy change works for euro coins but fails for 1, 3, 4 cents.
:::
