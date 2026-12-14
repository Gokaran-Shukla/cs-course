---
title: "Pseudocode and flowcharts"
minutes: 55
objectives:
  - "Write clear pseudocode with a small, consistent set of keywords"
  - "Draw and read flowcharts using the four standard symbols"
  - "Express sequence, selection and repetition in both notations"
  - "Translate pseudocode into working Python line by line, including a first `if` and `while`"
  - "Judge whether a piece of pseudocode is precise enough to code from"
---

Glance at the numbers 31, 87 and 54 and you know at once that 87 is the largest. Now try
telling a computer how you knew. You can't say "look at them": it can only compare two
numbers at a time, and it needs to be told what to do with the result of every
comparison. Experienced programmers rarely answer that kind of question by typing Python
straight away. They sketch the method first, in **pseudocode** or as a **flowchart**:
notations that are precise enough to be checked but free of the fussy rules of any real
language. This lesson teaches both, and then shows how a good sketch turns into Python
almost by itself.

## Pseudocode: precise English

**Pseudocode** ("pseudo" means false or imitation) is a description of an algorithm that
reads like structured English. It has no official standard: textbooks and exam boards
each use slightly different words. What matters is that it is **consistent** and
**unambiguous**. This course uses the following small vocabulary, with keywords in
capitals so they stand out:

| Pseudocode | Meaning | Python equivalent |
|---|---|---|
| `INPUT x` | get a value from the user and call it `x` | `x = input()` |
| `OUTPUT x` | show `x` | `print(x)` |
| `SET x TO expression` | calculate the expression and store it in `x` | `x = expression` |
| `IF condition THEN … ELSE … END IF` | do one thing or another (**selection**) | `if condition:` … `else:` |
| `WHILE condition DO … END WHILE` | repeat while the condition is true (**repetition**) | `while condition:` |
| `REPEAT … UNTIL condition` | repeat at least once, stop when the condition is true | (built from `while`) |
| `FOR EACH item IN collection DO … END FOR` | repeat once for every item | `for item in collection:` |

Four rules of thumb make pseudocode useful:

1. **One action per line.** "Read the numbers and add them" is two lines.
2. **Indent the steps that belong inside** an `IF` or a loop, and close every block with
   `END IF`, `END WHILE` or `END FOR`.
3. **Name your values.** `SET total TO total + mark` is clearer than "add it on".
4. **Stay language-neutral.** Write what to do, not Python's punctuation.

The hardest skill is choosing the right **level of detail**. Here are three attempts at
pseudocode for "find the average of a list of exam marks":

```text
Too vague                Just right                         Too code-like
-----------              ---------------------------------  -------------------------------
Work out the average.    SET total TO 0                      total=0;n=len(marks)
                         SET count TO 0                      for i in range(n):
                         FOR EACH mark IN marks DO               total+=marks[i]
                             SET total TO total + mark       print(total/n if n else 0)
                             SET count TO count + 1
                         END FOR
                         IF count = 0 THEN
                             OUTPUT "no marks"
                         ELSE
                             OUTPUT total / count
                         END IF
```

The vague version just restates the problem, so it helps no one. The code-like version
is tied to Python's syntax and hides decisions in punctuation. The middle version could be
handed to a programmer of *any* language, and it has already made one important design
decision explicit: what to do when there are no marks (dividing by zero would crash).

:::tip The test for "precise enough"
Pseudocode is precise enough when two different programmers, working separately, would
write programs that behave the same way on every input. If they could disagree ("what
happens on a tie?", "what if the list is empty?"), the pseudocode has a gap.
:::

## Flowcharts: algorithms as pictures

A **flowchart** draws an algorithm as boxes joined by arrows. Flowcharts were
standardised for engineering in the 1920s and became the standard way to plan programs in
the 1950s and 1960s. Programmers draw them less today for big programs, but for small
algorithms, and especially for explaining decisions and loops to someone else, nothing is
clearer. Four shapes are all you need. On paper they're drawn as the shapes named below;
in this course we draw them in plain text like this:

```text
( Start )              TERMINATOR  (rounded): where the algorithm starts or ends

/ INPUT c /            INPUT/OUTPUT (slanted): reading or showing a value

[ f = c * 9/5 + 32 ]   PROCESS (rectangle): a calculation or assignment

< c > 100 ? >          DECISION (diamond): a yes/no question with two labelled exits

     |
     v                 FLOW LINE: the arrow points to the step that comes next
```

Here is a flowchart for converting a temperature from Celsius to Fahrenheit. It is pure
**sequence**: one path from start to end.

```text
        ( Start )
            |
            v
      / INPUT c /
            |
            v
  [ f = c * 9 / 5 + 32 ]
            |
            v
      / OUTPUT f /
            |
            v
         ( End )
```

and the program it describes:

```python run
c = 25                 # in a full program: c = float(input("Celsius? "))
f = c * 9 / 5 + 32
print(c, "°C is", f, "°F")
```

A flowchart earns its keep when the path **branches** or **loops**, which a straight
list of lines can make hard to see. That's where we go next.

## Selection: IF, the diamond, and Python's `if`

**Selection** means choosing between paths. In pseudocode it is `IF … THEN … ELSE …
END IF`; in a flowchart it is a diamond with two exits, labelled *yes* and *no*.

```text
IF n MOD 2 = 0 THEN                      / INPUT n /
    OUTPUT "even"                             |
ELSE                                          v
    OUTPUT "odd"                     < n % 2 == 0 ? > --yes--> / OUTPUT "even" /
END IF                                        | no                     |
                                              v                        |
                                      / OUTPUT "odd" /                 |
                                              |                        |
                                              v                        |
                                           ( End ) <-------------------+
```

(`MOD` is the usual pseudocode name for the remainder, Python's `%`.)

You'll study selection properly in the *Control flow* module, but the Python version is
so close to the pseudocode that you can use it right now:

```python run
n = 7

if n % 2 == 0:
    print(n, "is even")
else:
    print(n, "is odd")

print("Done")      # not indented: runs whatever happened above
```

Read it line by line:

1. `if n % 2 == 0:` asks a yes/no question, called a **condition**. Python works it out
   as `True` or `False`. The line ends with a colon `:`.
2. The **indented** line below it (four spaces) runs **only if** the condition is `True`.
3. `else:` introduces the lines that run **only if** the condition is `False`.
4. The first line that is no longer indented, `print("Done")`, is back on the main path
   and always runs.

Change `n` to 10 and run it again. The **indentation** is not decoration: in Python it
is how you say which lines belong inside the `if`. Conditions are usually built from
**comparison operators**:

| Operator | Meaning | Example (with `x = 5`) |
|---|---|---|
| `==` | equal to | `x == 5` is `True` |
| `!=` | not equal to | `x != 5` is `False` |
| `<`, `>` | less than, greater than | `x > 3` is `True` |
| `<=`, `>=` | at most, at least | `x <= 4` is `False` |

:::important `=` is not `==`
A single `=` **stores** a value (`x = 5`); a double `==` **asks** whether two values are
equal (`x == 5`). Writing `if x = 5:` is a `SyntaxError` in Python. In pseudocode many
books write a single `=` for comparison; in Python you must always write `==`.
:::

:::example The largest of three numbers
**Problem.** Given three numbers `a`, `b` and `c`, output the largest. This is the puzzle
from lesson 1; now we'll write it properly, twice, and compare.

**Algorithm A: compare everything.** The largest is the one that is at least as big as
both others.

```text
INPUT a, b, c
IF a >= b AND a >= c THEN
    OUTPUT a
ELSE IF b >= a AND b >= c THEN
    OUTPUT b
ELSE
    OUTPUT c
END IF
```

**Algorithm B: best so far.** Keep a running champion and let each newcomer challenge it.

```text
INPUT a, b, c
SET best TO a
IF b > best THEN
    SET best TO b
END IF
IF c > best THEN
    SET best TO c
END IF
OUTPUT best
```

and its flowchart. Notice how both exits of each diamond meet again before the next step:

```text
              ( Start )
                  |
                  v
          / INPUT a, b, c /
                  |
                  v
             [ best = a ]
                  |
                  v
           < b > best ? > --yes--> [ best = b ]
                  | no                  |
                  v                     |
                  +<--------------------+
                  |
                  v
           < c > best ? > --yes--> [ best = c ]
                  | no                  |
                  v                     |
                  +<--------------------+
                  |
                  v
           / OUTPUT best /
                  |
                  v
               ( End )
```

**Solution (Python).** Translate Algorithm B line by line. An `IF` with no `ELSE` simply
has no `else:` part.

```python run
a = 31
b = 87
c = 54

best = a
if b > best:
    best = b
if c > best:
    best = c

print("The largest is", best)
```

**Check.** Test with the largest in each position and with ties: (87, 31, 54),
(31, 87, 54), (31, 54, 87), (5, 5, 5), (-3, -9, -1). Change the three numbers and run each
one; you should always get the right answer.

**Compare.** Both algorithms are correct. But imagine 100 numbers instead of 3. Algorithm
A's conditions would each need 99 comparisons, for 100 cases. Algorithm B just repeats the
same two lines once more for each new number, which a loop can do for you. Algorithm B
**scales**; Algorithm A doesn't. Choosing pseudocode that generalises is part of good
design.
:::

## Repetition: WHILE, the loop arrow, and Python's `while`

**Repetition** means going back and doing steps again. In a flowchart, it's an arrow that
points *backwards* (upwards) to an earlier decision. In pseudocode it's a loop keyword.
The most basic is `WHILE condition DO … END WHILE`: check the condition; if it's true, run
the steps inside and then check again; as soon as it's false, carry on after `END WHILE`.

:::example How long to double your money?
**Problem.** You put 1000 riyals in a savings account that pays 7% interest per year,
added at the end of each year. After how many whole years will you have at least 2000?

**Plan.** We don't know in advance how many years, so we need to repeat "add a year's
interest" *while* the balance is still below 2000, counting the years as we go.

```text
SET balance TO 1000
SET years TO 0
WHILE balance < 2000 DO
    SET balance TO balance * 1.07
    SET years TO years + 1
END WHILE
OUTPUT years, balance
```

```text
                 ( Start )
                     |
                     v
          [ balance = 1000, years = 0 ]
                     |
                     v
     +-----> < balance < 2000 ? > --no--> / OUTPUT years, balance / --> ( End )
     |               | yes
     |               v
     |    [ balance = balance * 1.07 ]
     |    [ years = years + 1        ]
     |               |
     +---------------+
```

**Solution (Python).** Python's `while` works just like the pseudocode: the indented
lines repeat for as long as the condition is `True`.

```python run
balance = 1000
years = 0

while balance < 2000:
    balance = balance * 1.07
    years = years + 1
    print("After year", years, f"the balance is {balance:.2f}")

print("It takes", years, "years to double.")
```

**Check.** $1000 \times 1.07^{10} \approx 1967.15$ (still short) and $1000 \times
1.07^{11} \approx 2104.85$ (doubled), so 11 years is right. A rule of thumb bankers use,
the **rule of 72**, says money doubles in about $72 \div 7 \approx 10.3$ years at 7%:
the same ballpark.

**Look back.** What makes the loop stop? Each pass multiplies `balance` by 1.07, so it
grows and must eventually reach 2000. If you forgot the line
`balance = balance * 1.07`, the condition would stay `True` for ever: an **infinite
loop**. Every loop needs something inside it that moves it towards stopping. (If you ever
run an infinite loop on this page, reload the page to stop it.)
:::

## From pseudocode to Python

Once your pseudocode is right, translating it is almost mechanical. Each pseudocode line
becomes one Python line:

| Pseudocode | Python |
|---|---|
| `INPUT year` | `year = int(input("Year? "))` |
| `SET leap TO FALSE` | `leap = False` |
| `IF year MOD 4 = 0 THEN` | `if year % 4 == 0:` |
| `ELSE IF condition THEN` | `elif condition:` |
| `ELSE` | `else:` |
| `END IF` / `END WHILE` | (nothing: stop indenting) |
| `WHILE x > 0 DO` | `while x > 0:` |
| `OUTPUT "Leap year"` | `print("Leap year")` |

Python's `elif` (short for "else if") lets you test a second condition only when the first
one was false, and you can chain as many as you need. Only the first `True` branch runs.

:::example Is it a leap year?
**Problem.** The Gregorian calendar has a leap year (with 29 February) when the year is
divisible by 4, **except** century years (divisible by 100), which are leap years only if
they're divisible by 400. So 2024 is a leap year, 2023 isn't, 1900 isn't, and 2000 is.
Write the algorithm and the program.

**Plan.** The rules overlap, so the *order* of the checks matters. Check the most specific
rule first: divisible by 400 is always leap; otherwise divisible by 100 is never leap;
otherwise divisible by 4 is leap; otherwise not.

```text
INPUT year
IF year MOD 400 = 0 THEN
    OUTPUT "leap"
ELSE IF year MOD 100 = 0 THEN
    OUTPUT "not leap"
ELSE IF year MOD 4 = 0 THEN
    OUTPUT "leap"
ELSE
    OUTPUT "not leap"
END IF
```

```text
            / INPUT year /
                  |
                  v
       < year % 400 == 0 ? > --yes--> / OUTPUT "leap" /
                  | no
                  v
       < year % 100 == 0 ? > --yes--> / OUTPUT "not leap" /
                  | no
                  v
       < year % 4 == 0 ? >   --yes--> / OUTPUT "leap" /
                  | no
                  v
          / OUTPUT "not leap" /       (every OUTPUT then flows to End)
```

**Solution.**

```python run
year = 1900

if year % 400 == 0:
    print(year, "is a leap year")
elif year % 100 == 0:
    print(year, "is not a leap year")
elif year % 4 == 0:
    print(year, "is a leap year")
else:
    print(year, "is not a leap year")
```

**Check.** Run it with 1900, 2000, 2023 and 2024. The test years were chosen
deliberately: one for each path through the flowchart. A flowchart makes it easy to list
the paths, so you can choose **one test per path**. That idea, called **path coverage**,
is how professional testers pick test cases.

**Look back.** Try swapping the order so that `year % 4 == 0` is checked first. Then
1900 (divisible by 4) is wrongly reported as a leap year, because the first `True` branch
wins and the century rule is never reached. In a chain of `elif`s, **order matters**.
:::

:::warning Common mistakes
1. **Pseudocode that restates the problem.** "Calculate the result" is not an algorithm.
   Every line should be one concrete action.
2. **A diamond with an unlabelled or missing exit.** Every decision has exactly two
   exits, *yes* and *no*, and both must lead somewhere.
3. **Loops that never end.** Nothing inside the loop changes the condition. Check that
   each pass moves towards stopping.
4. **`=` where you meant `==`** in Python conditions, and forgetting the colon `:` at the
   end of `if`, `elif`, `else` and `while` lines.
5. **Wrong indentation.** In Python, indentation decides which lines are inside an `if`
   or loop. A line indented by mistake runs only sometimes; a line not indented runs
   always. Use four spaces, consistently.
6. **Checks in the wrong order** in an `IF … ELSE IF` chain, as in the leap-year
   "look back".
7. **Too-detailed pseudocode.** If your pseudocode is full of brackets and semicolons,
   you're writing code, not designing.
:::

:::quiz Quick check
- q: "Which flowchart symbol represents a yes/no question?"
  options: ["The rectangle (process)", "The diamond (decision)", "The parallelogram (input/output)", "The rounded terminator"]
  answer: B
  solution: |
    1. A decision asks a question whose answer chooses the next step.
    2. The symbol with two labelled exits (yes/no) is the **diamond**: **B**.
    3. Rectangles are calculations, parallelograms are input/output, and terminators mark start and end.
- q: "What does this print?"
  code: |
    x = 12
    if x > 20:
        print("big")
    else:
        print("small")
    print("end")
  options: ["`big` then `end`", "`small` then `end`", "`small` only", "`end` only"]
  answer: B
  solution: |
    1. `x` is 12, so the condition `x > 20` is `False`.
    2. The `if` branch is skipped and the `else` branch prints `small`.
    3. `print("end")` is not indented, so it runs whatever happened: `end`.
    4. Output: **small**, then **end** (B).
- q: "How many times does the indented code run?"
  code: |
    n = 1
    while n < 20:
        n = n * 3
  options: ["2", "3", "4", "It never stops"]
  answer: B
  solution: |
    1. n = 1: `1 < 20` is True, so run: n becomes 3 (1st pass).
    2. n = 3: `3 < 20` is True: n becomes 9 (2nd pass).
    3. n = 9: `9 < 20` is True: n becomes 27 (3rd pass).
    4. n = 27: `27 < 20` is False, so the loop stops. It ran **3** times (B).
- q: "Which of these are good habits for pseudocode? Select all that apply."
  type: multi
  options: ["One action per line", "Indent the steps inside IF and WHILE", "Use exact Python syntax so it can be pasted in", "Say what happens in special cases such as an empty list"]
  answer: [A, B, D]
  solution: |
    1. A: one action per line keeps it precise. Good.
    2. B: indentation shows which steps are inside a block. Good.
    3. C: pseudocode should be language-neutral; tying it to Python's punctuation defeats the purpose. Not a good habit.
    4. D: special cases are where two programmers would otherwise disagree. Good.
    5. The answer is **A, B and D**.
- q: "In the leap-year chain, why must `year % 400 == 0` be checked before `year % 100 == 0`?"
  options: ["Because 400 is larger than 100", "Because Python requires conditions in decreasing order", "Because only the first true branch runs, and years like 2000 pass both tests but must be leap", "It doesn't matter; the order can be swapped"]
  answer: C
  solution: |
    1. In an `if/elif` chain, Python runs only the first branch whose condition is True.
    2. 2000 is divisible by both 100 and 400. If the 100 test came first, 2000 would be reported "not leap", which is wrong.
    3. So the more specific test (400) must come first: **C**. A and B describe no real rule; D is false, as the 2000 example shows.
:::

## Exercises

:::note How the coding exercises below are set up
From now on, some starters look like this:

```text
def largest(a, b, c):
    # your code here
    return result
```

The `def` line wraps your code in a **function**: a named piece of code that the tests can
run many times with different inputs, so your answer is checked on lots of cases, not
just one. You'll learn functions properly in the *Functions* module. For now, just:

* write your code on the **indented** lines, using the input names given (here `a`, `b`
  and `c`) as ordinary variables;
* store your answer in a variable and finish with `return` followed by that variable;
* indent everything inside by 4 spaces, and anything inside an `if` or `while` by 4 more.
:::

:::exercise [easy] Even or odd
Complete `parity(n)` so that it returns the string `"even"` if `n` is even and `"odd"`
otherwise. Write the pseudocode first (in a comment, if you like).

```python starter
def parity(n):
    result = ""
    # your code here
    return result

print(parity(7))
```
```python tests
assert parity(4) == "even", "4 is even"
assert parity(7) == "odd", "7 is odd"
assert parity(0) == "even", "0 is even (it divides by 2 with remainder 0)"
assert parity(-3) == "odd", "-3 is odd"
assert parity(1000001) == "odd", "1000001 is odd"
```

:::solution
```python
def parity(n):
    result = ""
    if n % 2 == 0:
        result = "even"
    else:
        result = "odd"
    return result

print(parity(7))
```
A number is even exactly when dividing by 2 leaves remainder 0. In Python, `-3 % 2` is
`1`, so negative odd numbers are handled correctly too.
:::
:::

:::exercise [easy] Read the flowchart
A cinema's ticket machine follows this flowchart. What does it output for ages 3, 5, 17,
18, 65 and 70? Then write the same algorithm in pseudocode.

```text
          / INPUT age /
               |
               v
        < age < 5 ? > --yes--> / OUTPUT 0 /
               | no
               v
        < age >= 65 ? > --yes--> / OUTPUT 7 /
               | no
               v
        < age < 18 ? > --yes--> / OUTPUT 6 /
               | no
               v
          / OUTPUT 12 /
```

:::solution
| Age | Path taken | Output |
|---|---|---|
| 3 | `age < 5` yes | 0 |
| 5 | no, `age >= 65` no, `age < 18` yes | 6 |
| 17 | no, no, yes | 6 |
| 18 | no, no, no | 12 |
| 65 | no, `age >= 65` yes | 7 |
| 70 | no, yes | 7 |

```text
INPUT age
IF age < 5 THEN
    OUTPUT 0
ELSE IF age >= 65 THEN
    OUTPUT 7
ELSE IF age < 18 THEN
    OUTPUT 6
ELSE
    OUTPUT 12
END IF
```
Ages 5, 17, 18 and 65 are **boundary values**: the exact points where the output changes.
They are the best test cases, because "less than" versus "less than or equal" mistakes
show up only there.
:::
:::

:::exercise [medium] Largest of three, for real
Complete `largest(a, b, c)` so it returns the largest of the three numbers, **without**
using Python's built-in `max`. Use Algorithm B (best so far).

```python starter
def largest(a, b, c):
    best = a
    # your code here
    return best

print(largest(31, 87, 54))
```
```python tests
assert largest(1, 2, 3) == 3, "largest last"
assert largest(3, 2, 1) == 3, "largest first"
assert largest(2, 3, 1) == 3, "largest in the middle"
assert largest(5, 5, 5) == 5, "all equal"
assert largest(7, 7, 2) == 7, "tie for largest"
assert largest(-3, -9, -1) == -1, "negative numbers"
assert largest(2.5, 2.25, 2.4) == 2.5, "decimals"
```

:::hint
Two `if` statements, one for `b` and one for `c`, each replacing `best` when the
newcomer is bigger.
:::

:::solution
```python
def largest(a, b, c):
    best = a
    if b > best:
        best = b
    if c > best:
        best = c
    return best

print(largest(31, 87, 54))
```
The two `if`s are **separate**, not an `if/else`: `c` must be compared with the best of
`a` and `b`, whatever happened with `b`. The tests deliberately include ties and negative
numbers. A common wrong attempt starts with `best = 0`, which fails when all three
numbers are negative.
:::
:::

:::exercise [medium] Marks to grades
A school converts marks out of 100 to grades: 70 or more is `"A"`, 60–69 `"B"`, 50–59
`"C"`, 40–49 `"D"`, below 40 `"F"`. Write the pseudocode, then complete `grade(mark)`.

```python starter
def grade(mark):
    g = ""
    # your code here
    return g

print(grade(65))
```
```python tests
assert grade(100) == "A"
assert grade(70) == "A", "70 is the lowest A"
assert grade(69) == "B", "69 is a B"
assert grade(60) == "B"
assert grade(59) == "C"
assert grade(50) == "C"
assert grade(49) == "D"
assert grade(40) == "D"
assert grade(39) == "F"
assert grade(0) == "F"
```

:::hint
Use an `if/elif/else` chain starting from the top grade: `if mark >= 70:` … `elif mark >= 60:` …
Because only the first true branch runs, each `elif` already knows the mark is below the
previous boundary.
:::

:::solution
```text
IF mark >= 70 THEN grade is "A"
ELSE IF mark >= 60 THEN grade is "B"
ELSE IF mark >= 50 THEN grade is "C"
ELSE IF mark >= 40 THEN grade is "D"
ELSE grade is "F"
```
```python
def grade(mark):
    g = ""
    if mark >= 70:
        g = "A"
    elif mark >= 60:
        g = "B"
    elif mark >= 50:
        g = "C"
    elif mark >= 40:
        g = "D"
    else:
        g = "F"
    return g

print(grade(65))
```
Checking from the top down means the `elif mark >= 60` branch only runs for marks that
already failed `mark >= 70`, so it covers exactly 60–69 without writing
`mark >= 60 and mark < 70`. If you checked from the bottom up (`mark >= 40` first),
every pass mark would get a `"D"`: order matters.
:::
:::

:::exercise [medium] Design a cash machine
Write pseudocode **and** a flowchart for a simplified cash machine:

* It asks for a PIN. The correct PIN is 4321. The user gets at most 3 attempts; after 3
  wrong attempts the machine keeps the card and stops.
* After a correct PIN it asks for an amount. The amount must be a multiple of 20 and no
  more than the balance (500). If it's valid, it pays out and shows the new balance;
  otherwise it shows a suitable message.

:::hint
Use a `WHILE` loop for the PIN with two things that can end it: the right PIN, or running
out of attempts. Keep a counter `attempts`. After the loop, check *why* it ended.
:::

:::solution
```text
SET balance TO 500
SET attempts TO 0
SET pin TO ""
WHILE pin ≠ "4321" AND attempts < 3 DO
    INPUT pin
    SET attempts TO attempts + 1
END WHILE
IF pin ≠ "4321" THEN
    OUTPUT "Card retained"
ELSE
    INPUT amount
    IF amount MOD 20 ≠ 0 THEN
        OUTPUT "Amount must be a multiple of 20"
    ELSE IF amount > balance THEN
        OUTPUT "Insufficient funds"
    ELSE
        SET balance TO balance - amount
        OUTPUT "Please take your cash", balance
    END IF
END IF
```

```text
            ( Start )
                |
   [ balance = 500, attempts = 0, pin = "" ]
                |
                v
  +--> < pin ≠ 4321 AND attempts < 3 ? > --no--+
  |             | yes                          |
  |             v                              v
  |       / INPUT pin /              < pin ≠ 4321 ? > --yes--> / OUTPUT "Card retained" /
  |             |                              | no
  |   [ attempts = attempts + 1 ]              v
  |             |                        / INPUT amount /
  +-------------+                              |
                                   < amount % 20 ≠ 0 ? > --yes--> / OUTPUT "multiple of 20" /
                                               | no
                                   < amount > balance ? > --yes--> / OUTPUT "insufficient" /
                                               | no
                                   [ balance = balance - amount ]
                                               |
                                    / OUTPUT cash, balance /     (all outputs lead to End)
```

The subtle point is *after* the loop: it can end for two reasons, so you must check which
one happened. Checking `attempts = 3` instead would be a bug: a user who gets the PIN right
on the third try has `attempts = 3` too.
:::
:::

:::exercise [hard] The middle of three
The **median** of three numbers is the middle one when they're sorted: the median of 7,
2 and 5 is 5. Complete `median3(a, b, c)` without sorting and without `max`, `min` or
`sorted`. Design it in pseudocode first.

```python starter
def median3(a, b, c):
    m = a
    # your code here
    return m

print(median3(7, 2, 5))
```
```python tests
assert median3(1, 2, 3) == 2
assert median3(1, 3, 2) == 2
assert median3(2, 1, 3) == 2
assert median3(2, 3, 1) == 2
assert median3(3, 1, 2) == 2
assert median3(3, 2, 1) == 2
assert median3(5, 5, 1) == 5, "ties: 1, 5, 5 sorted, middle is 5"
assert median3(2, 8, 8) == 8
assert median3(4, 4, 4) == 4
assert median3(-1, -7, 0) == -1
```

:::hint
A number is the median if it lies **between** the other two: `b <= a <= c` or
`c <= a <= b`. Python lets you write a chained comparison like `b <= a <= c` directly.
You can join two conditions with `or` (true if either is true).
:::

:::solution
```text
IF a is between b and c (either way round) THEN median is a
ELSE IF b is between a and c THEN median is b
ELSE median is c
END IF
```
```python
def median3(a, b, c):
    m = a
    if (b <= a <= c) or (c <= a <= b):
        m = a
    elif (a <= b <= c) or (c <= b <= a):
        m = b
    else:
        m = c
    return m

print(median3(7, 2, 5))
```
Using `<=` instead of `<` is what makes ties work: for (5, 5, 1), `c <= a <= b` is
`1 <= 5 <= 5`, which is true, so 5 is returned. With strict `<` none of the first two
conditions would hold and the code would wrongly return `c = 1`. The tests try all six
orderings of 1, 2, 3, which is the systematic way to test any "three numbers" algorithm.
:::
:::

:::exercise [hard] Making change with a loop
Turn the MAKE CHANGE algorithm from lesson 1 into code that really *repeats*. Complete
`count_coins(amount)` so it returns how many coins greedy change gives with coins of
50, 20, 10, 5, 2 and 1, using `while` loops and subtraction (not `//` or `%`).

```python starter
def count_coins(amount):
    count = 0
    # your code here: one while loop per coin
    return count

print(count_coins(87))
```
```python tests
assert count_coins(87) == 5, "87 = 50+20+10+5+2"
assert count_coins(99) == 6, "99 = 50+20+20+5+2+2"
assert count_coins(0) == 0, "no change, no coins"
assert count_coins(1) == 1
assert count_coins(100) == 2, "two 50s"
assert count_coins(4) == 2, "two 2s"
```

:::hint
For the 50s: `while amount >= 50:` then, indented, subtract 50 from `amount` and add 1 to
`count`. Repeat for each coin, largest first.
:::

:::solution
```python
def count_coins(amount):
    count = 0
    while amount >= 50:
        amount = amount - 50
        count = count + 1
    while amount >= 20:
        amount = amount - 20
        count = count + 1
    while amount >= 10:
        amount = amount - 10
        count = count + 1
    while amount >= 5:
        amount = amount - 5
        count = count + 1
    while amount >= 2:
        amount = amount - 2
        count = count + 1
    while amount >= 1:
        amount = amount - 1
        count = count + 1
    return count

print(count_coins(87))
```
This is the pseudocode's "while the coin is not bigger than the amount still owed, hand
one over" translated literally. It does more work than the `//` and `%` version (99 cents
takes 6 passes here, but 1000 cents would take 20 passes of the first loop), but it
follows the algorithm exactly, which makes it easy to check. Six near-identical loops are
a strong hint that a loop over a *list* of coins is coming in a later module.
:::
:::

:::exercise [hard] The Collatz sequence
Start with a whole number $n \ge 1$. If it's even, halve it; if it's odd, replace it with
$3n + 1$. Repeat until you reach 1. From 6: 6, 3, 10, 5, 16, 8, 4, 2, 1, which takes
**8 steps**. Nobody has ever proved that every starting number reaches 1: this is the
famous unsolved **Collatz conjecture**.

Write the pseudocode with a `WHILE` and an `IF` inside it, then complete
`collatz_steps(n)` to return the number of steps to reach 1.

```python starter
def collatz_steps(n):
    steps = 0
    # your code here
    return steps

print(collatz_steps(6))
```
```python tests
assert collatz_steps(1) == 0, "1 is already 1: zero steps"
assert collatz_steps(2) == 1
assert collatz_steps(6) == 8
assert collatz_steps(7) == 16
assert collatz_steps(27) == 111, "27 takes a famously long route"
```

:::hint
`WHILE n ≠ 1 DO`: inside, an `IF n MOD 2 = 0` with two branches, then add one to `steps`.
Use `//` to halve, so `n` stays a whole number.
:::

:::solution
```text
SET steps TO 0
WHILE n ≠ 1 DO
    IF n MOD 2 = 0 THEN
        SET n TO n / 2
    ELSE
        SET n TO 3 * n + 1
    END IF
    SET steps TO steps + 1
END WHILE
OUTPUT steps
```
```python
def collatz_steps(n):
    steps = 0
    while n != 1:
        if n % 2 == 0:
            n = n // 2
        else:
            n = 3 * n + 1
        steps = steps + 1
    return steps

print(collatz_steps(6))
```
Note the indentation: `steps = steps + 1` is inside the `while` but *after* the
`if/else`, so it runs once per step whichever branch was taken. Indent it one level more
and it would only count the odd steps. Starting from 27 the sequence climbs as high as
9232 before falling to 1 after 111 steps. Whether *every* number eventually reaches 1 is
unknown, which means nobody can prove this loop always stops: Knuth's finiteness property
is an open research question here!
:::
:::

:::summary
- **Pseudocode** is precise, language-neutral English: one action per line, keywords such as `INPUT`, `OUTPUT`, `SET`, `IF … END IF` and `WHILE … END WHILE`, and indentation to show what's inside.
- It is precise enough when two programmers would write programs that behave identically; special cases (ties, empty input) must be spelled out.
- **Flowcharts** use four shapes: terminator, input/output, process and decision (diamond, with labelled *yes*/*no* exits). Arrows pointing back up show loops.
- **Selection**: Python's `if` / `elif` / `else`, with a condition, a colon and an indented block. Only the first true branch runs, so order matters. `==` compares; `=` stores.
- **Repetition**: Python's `while` repeats its indented block while the condition is `True`. Something inside must move it towards stopping, or it loops for ever.
- Good pseudocode translates into Python almost line by line, and a flowchart's paths tell you which test cases to try.
:::
