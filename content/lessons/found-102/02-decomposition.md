---
title: "Decomposition: breaking problems down"
minutes: 50
objectives:
  - "Apply Pólya's four steps (understand, plan, carry out, look back) to an unfamiliar problem"
  - "Draw a decomposition tree that breaks a problem into pieces small enough to code"
  - "Describe any program, and each of its parts, as input, process and output"
  - "Represent a puzzle's state so that every move can be checked"
  - "Use pattern recognition and abstraction to reuse solutions you already have"
---

"Write a program that splits a restaurant bill between friends, with a tip" sounds like
one problem, and if you stare at an empty editor trying to solve it all at once, it feels
bigger than it is. "Multiply 184 by 0.15" is something you can do in your sleep. The
distance between those two sentences is the skill of this lesson. Professional programmers
aren't people who can hold enormous problems in their heads; they're people who are very
good at **breaking problems down** until every piece is easy.

## Pólya's four steps

In 1945 the Hungarian mathematician George Pólya published *How to Solve It*, a short book
about how to attack problems you've never seen before. It was written for maths students,
but programmers have adopted it ever since, because it describes their daily work almost
exactly. Pólya's method has four steps.

| Step | What you do | Questions Pólya asks |
|---|---|---|
| **1. Understand the problem** | Make sure you know what is being asked before you try to answer it. | What is the unknown? What are the data? What is the condition linking them? Can you restate the problem in your own words? Can you draw a picture? |
| **2. Devise a plan** | Find a connection between the data and the unknown. | Have you seen this problem, or a similar one, before? Can you solve a part of it? Can you work backwards from the goal? Can you solve a simpler or special case first? |
| **3. Carry out the plan** | Do it, checking each step. | Can you see clearly that each step is correct? |
| **4. Look back** | Check, and learn from, what you did. | Can you check the result? Could you get it differently? Can you use the result, or the method, for some other problem? |

In programming terms:

1. **Understand**: what goes in (the **input**), what must come out (the **output**), and
   what rules connect them. Work one instance out by hand.
2. **Plan**: break the problem into smaller problems and decide the order to solve them.
   Write the plan down in plain words.
3. **Carry out**: write the code, one piece at a time, running it after each piece.
4. **Look back**: test it, including the awkward inputs, and ask what else it could do.

Beginners almost always skip step 1 and jump straight to step 3, typing code before they
know what it should do. That is the single most common reason they get stuck. Step 4 is
the second most skipped, and it's where most of the learning happens.

:::example Pólya on a timetable question
**Problem.** A shift starts at 09:45 and ends at 17:20. Write a program that prints how
long the shift is, in minutes.

**Step 1: understand.** The data are two times written as text, `"09:45"` and `"17:20"`.
The unknown is a number of minutes. The condition: it's the time from the first to the
second. Do one by hand: from 09:45 to 10:00 is 15 minutes, 10:00 to 17:00 is 7 hours
(420 minutes), 17:00 to 17:20 is 20 more, so 455 minutes.

**Step 2: plan.** Doing it by hand involved awkward "count up to the next hour" steps. Is
there a simpler related problem? Yes: if both times were a plain count of **minutes since
midnight**, the answer would be a single subtraction. So the plan is:

1. Split each time into its hours part and its minutes part.
2. Turn each into minutes since midnight: $\text{hours} \times 60 + \text{minutes}$.
3. Subtract.

**Step 3: carry out.** Recall from the last module that a string's characters are
numbered from 0, and that `text[:2]` means "the characters before position 2" and
`text[3:]` means "from position 3 to the end". In `"09:45"`, positions 0 and 1 hold `09`,
position 2 holds the colon, and positions 3 and 4 hold `45`.

```python run
start = "09:45"
end = "17:20"

# 1. split each time into hours and minutes (as whole numbers)
start_h = int(start[:2])
start_m = int(start[3:])
end_h = int(end[:2])
end_m = int(end[3:])

# 2. convert each to minutes since midnight
start_total = start_h * 60 + start_m
end_total = end_h * 60 + end_m
print("Minutes since midnight:", start_total, "and", end_total)

# 3. subtract
print("Shift length:", end_total - start_total, "minutes")
```

**Step 4: look back.** 455 matches the hand calculation. Now ask Pólya's question, *could
it fail?* A night shift from `"22:30"` to `"01:15"` gives $75 - 1350 = -1275$ minutes,
which is nonsense. The fix is a neat use of `%`: there are 1440 minutes in a day, and
`(end_total - start_total) % 1440` turns $-1275$ into $165$, the right answer
(2 hours 45 minutes), while leaving 455 unchanged. Python's `%` always gives a result
between 0 and 1439 here, even for a negative number. You'll do this as an exercise.
:::

## Decomposition trees

**Decomposition** means breaking a problem into smaller **sub-problems**, each of which
can be solved on its own. If a sub-problem is still too big, you break *it* down too,
and keep going until every piece is so small that you know exactly how to do it.

Drawing this as a **decomposition tree** makes it concrete. The whole problem is the
**root** at the top; each branch is a sub-problem; the pieces at the very ends, the
**leaves**, are small enough to solve directly. Here is the tree for the bill splitter:

```text
Split a restaurant bill
├── 1. Get the inputs
│   ├── 1a. bill amount
│   ├── 1b. tip percentage
│   └── 1c. number of people
├── 2. Work out the total
│   ├── 2a. tip = bill × percentage ÷ 100
│   └── 2b. total = bill + tip
├── 3. Work out each person's share
│   └── 3a. share = total ÷ people
└── 4. Show the result
    ├── 4a. print the tip and the total
    └── 4b. print the share to 2 decimal places
```

How do you know when to stop splitting? A good rule: **stop when a leaf can be written as
one or two lines of code you already know how to write.** "Work out the total" isn't a
leaf yet, because it hides two calculations; "tip = bill × percentage ÷ 100" is a leaf.

Notice also that the tree has an **order**. Branch 2 needs the results of branch 1, and
branch 3 needs the result of branch 2. Reading the leaves from top to bottom gives you the
order in which to write your program. That is **top-down design**: start from the whole
problem, split it, and only write code once you reach the leaves.

:::example Building the bill splitter leaf by leaf
**Problem.** Four friends' bill is 184.00 riyals. They want to add a 15% tip and split the
total equally. Print the tip, the total and each share.

**Plan.** Use the tree above. Write one leaf at a time and run after each one, so that if
something goes wrong you know it's in the last few lines you wrote.

**Solution.**

1. Leaves 1a–1c: store the inputs in variables. (We use fixed values so the program is
   easy to test; in the project you'll read them with `input()`.)
2. Leaves 2a–2b: compute the tip and the total.
3. Leaf 3a: compute the share.
4. Leaves 4a–4b: print, using an f-string with `:.2f` to show exactly two decimal places.

```python run
# 1. inputs
bill = 184.00
tip_percent = 15
people = 4

# 2. total
tip = bill * tip_percent / 100
total = bill + tip

# 3. share
share = total / people

# 4. output
print(f"Tip:   {tip:.2f}")
print(f"Total: {total:.2f}")
print(f"Each of {people} pays {share:.2f}")
```

**Check.** 15% of 184 is 27.60; the total is 211.60; a quarter of that is 52.90. The
program agrees. (If you print `tip` without `:.2f` you'll see `27.599999999999998`: the
tiny floating-point error you met in the last module. Formatting hides it in the output.)

**Look back.** Change `people` to 3. Each share shows as 70.53, but $3 \times 70.53 =
211.59$: the restaurant is a cent short! Rounding each share *down* loses money. Pólya's
"can you check the result?" just found a real bug in a real-looking program. A fix is to
round each share **up** to the next cent with `math.ceil`, which rounds a number up to
the next whole number:

```python run
import math

total = 211.60
people = 3
share = math.ceil(total / people * 100) / 100   # whole cents, rounded up
print(f"Each of {people} pays {share:.2f}, which covers {share * people:.2f}")
```

The friends now pay 211.62 between them: two cents over, which is fine for a tip.
Deciding which way to round is a **design decision**, and you only discover that you have
to make it by looking back.
:::

## Input, process, output

Every program, and every branch of a decomposition tree, can be described by three
questions:

* **Input**: what information comes in?
* **Process**: what is done to it?
* **Output**: what comes out?

This is called the **IPO model**. Writing an IPO table before you code is a quick way to
do Pólya's step 1 properly.

| | Bill splitter | Shift length |
|---|---|---|
| **Input** | bill, tip %, number of people | start time and end time, as `"HH:MM"` text |
| **Process** | tip = bill × % ÷ 100; total = bill + tip; share = total ÷ people | convert both to minutes since midnight; subtract, wrap with `% 1440` |
| **Output** | tip, total and share, to 2 decimal places | the length in minutes |

The IPO model also helps you see how pieces fit together: the output of one branch is the
input of the next. In the bill splitter, the output of "work out the total" (the variable
`total`) is the input of "work out each share". When pieces connect only through clear
inputs and outputs, you can build and test each one separately. In the *Functions* module
you'll turn each piece into its own named, reusable function; decomposition trees map
onto functions almost one to one.

## Representing a problem: state, moves and goal

Some problems aren't calculations at all but **puzzles**: you have to find a sequence of
moves. Decomposition still works, but first you must decide how to describe the situation
at any moment. This is the step beginners skip, and it's often the hardest.

* A **state** is a complete description of the situation at one moment.
* A **move** changes one state into another, following the rules.
* The **goal** is the state (or states) you want to reach.

Choosing what goes into the state is called **representation**, and a good representation
leaves out everything that doesn't matter. That's **abstraction**: keeping only the
details that affect the answer. In a river-crossing puzzle, the colour of the boat and the
width of the river don't matter. Which bank each character is on does.

:::example The river-crossing puzzle
**Problem.** This puzzle appears in a collection attributed to Alcuin of York, from
around 800 CE. A farmer must take a wolf, a goat and a cabbage across a river. The boat
holds the farmer and at most one passenger. If the farmer leaves the wolf alone with the
goat, the wolf eats the goat; if he leaves the goat alone with the cabbage, the goat eats
the cabbage. How does everyone get across safely?

**Step 1: understand.** The data: four characters, two banks, a two-seat boat, two
"eating" rules. The unknown: a sequence of crossings. The condition: no bank is ever
left in a dangerous state.

**Step 2: plan (choose a representation).** The state is "which bank is each of the four
on?", so four values, each `"L"` (left) or `"R"` (right). The start state is
L L L L and the goal is R R R R. A state is **dangerous** if:

* the wolf and goat are on the same bank and the farmer is not with them, or
* the goat and cabbage are on the same bank and the farmer is not with them.

Now think about the first move. The farmer must cross, taking at most one passenger:

* Take the wolf: goat and cabbage are left alone. Dangerous.
* Take the cabbage: wolf and goat are left alone. Dangerous.
* Cross alone: wolf and goat left alone. Dangerous.
* Take the goat: wolf and cabbage are left together, which is safe.

So the first move is forced: **take the goat**. Reasoning about the state, rather than
guessing, cut the choices from four to one.

**Step 3: carry out.** Continuing the same way gives seven crossings:

| Move | Crossing | Farmer | Wolf | Goat | Cabbage |
|---|---|---|---|---|---|
| start | | L | L | L | L |
| 1 | farmer takes goat → | R | L | R | L |
| 2 | farmer returns alone ← | L | L | R | L |
| 3 | farmer takes wolf → | R | R | R | L |
| 4 | farmer brings **goat back** ← | L | R | L | L |
| 5 | farmer takes cabbage → | R | R | L | R |
| 6 | farmer returns alone ← | L | R | L | R |
| 7 | farmer takes goat → | R | R | R | R |

Move 4 is the step most people miss: bringing something *back* feels like going
backwards, but it's the only way to stop the wolf eating the goat.

**Step 4: look back (check every state).** Checking seven states by hand is tedious and
error-prone, so let the computer do it. In Python, `==` asks "are these equal?" and gives
`True` or `False`; `!=` asks "are these different?"; and `and` gives `True` only when
both sides are `True`. (All three are covered properly in *Control flow*.)

```python run
farmer = "L"
wolf = "L"
goat = "L"
cabbage = "L"

# Move 1: farmer takes the goat across
farmer = "R"
goat = "R"
print("1:", farmer, wolf, goat, cabbage,
      "| goat eaten?", wolf == goat and farmer != goat,
      "| cabbage eaten?", goat == cabbage and farmer != goat)

# Move 2: farmer returns alone
farmer = "L"
print("2:", farmer, wolf, goat, cabbage,
      "| goat eaten?", wolf == goat and farmer != goat,
      "| cabbage eaten?", goat == cabbage and farmer != goat)

# Move 3: farmer takes the wolf across
farmer = "R"
wolf = "R"
print("3:", farmer, wolf, goat, cabbage,
      "| goat eaten?", wolf == goat and farmer != goat,
      "| cabbage eaten?", goat == cabbage and farmer != goat)

# Move 4: farmer brings the goat back
farmer = "L"
goat = "L"
print("4:", farmer, wolf, goat, cabbage,
      "| goat eaten?", wolf == goat and farmer != goat,
      "| cabbage eaten?", goat == cabbage and farmer != goat)

# Move 5: farmer takes the cabbage across
farmer = "R"
cabbage = "R"
print("5:", farmer, wolf, goat, cabbage,
      "| goat eaten?", wolf == goat and farmer != goat,
      "| cabbage eaten?", goat == cabbage and farmer != goat)

# Move 6: farmer returns alone
farmer = "L"
print("6:", farmer, wolf, goat, cabbage,
      "| goat eaten?", wolf == goat and farmer != goat,
      "| cabbage eaten?", goat == cabbage and farmer != goat)

# Move 7: farmer takes the goat across
farmer = "R"
goat = "R"
print("7:", farmer, wolf, goat, cabbage,
      "| goat eaten?", wolf == goat and farmer != goat,
      "| cabbage eaten?", goat == cabbage and farmer != goat)
```

Every line says `False` for both dangers, and the last state is R R R R. The solution is
checked. Try changing move 1 to take the wolf instead (`wolf = "R"` in place of
`goat = "R"`) and watch the checker shout `True`.

**Reflection.** The same representation (state, moves, goal, danger check) solves
every puzzle in the exercises below, and it's exactly how a computer solves puzzles: in
the *Algorithms* modules you'll write programs that search through all the states
automatically, a technique called **breadth-first search**.
:::

## Patterns and abstraction: the other half of decomposition

Decomposition breaks a problem into pieces. Two companion habits make the pieces easier
to solve. In her influential 2006 essay *Computational Thinking*, Jeannette Wing argued
that these habits are useful to everyone, not just programmers. They are usually listed
as four:

| Habit | Meaning | Example from this module |
|---|---|---|
| **Decomposition** | Break the problem into sub-problems. | Bill splitter → inputs, total, share, output. |
| **Pattern recognition** | Notice that a piece is like one you've solved before. | Seconds → h/min/s is the same as making change: "how many fit (`//`), what's left (`%`)". |
| **Abstraction** | Keep only the details that matter; ignore the rest. | River crossing: only "which bank?" matters, not the boat's colour. |
| **Algorithm design** | Write the step-by-step method. | MAKE CHANGE; the seven crossings. |

Pattern recognition is what Pólya meant by "Have you seen a related problem?". Converting
times to minutes since midnight is the same trick as converting a price in riyals and
halalas to halalas only: **convert everything to one small unit, do simple arithmetic,
then convert back.** Once you've seen it, you'll see it everywhere: dates as days since a
fixed day, angles as degrees, money as whole cents.

The opposite direction, building the whole from the bottom, also has a name.
**Bottom-up** development means writing and testing the small pieces (the leaves) first,
then combining them. In practice good programmers design top-down and build bottom-up:
they draw the tree from the root, then write and test the leaves one at a time, as in the
bill splitter above. This is called **incremental development**, and its golden rule is:

> **Write a little, run it, check it. Then write a little more.**

If you type fifty lines and then run them for the first time, and something is wrong,
the bug could be anywhere in fifty lines. If you run after every three lines, it's almost
certainly in the last three.

:::warning Common mistakes
1. **Coding before understanding.** If you can't say what the input and output are, or
   can't work one example by hand, you're not ready to code. Go back to Pólya's step 1.
2. **Stopping the tree too early.** A leaf like "work out the answer" is not a leaf. Keep
   splitting until each leaf is one or two lines you know how to write.
3. **Pieces that don't connect.** If branch 3 needs a value that no earlier branch
   produces, the tree has a gap. An IPO table for each branch exposes it.
4. **A representation that leaves out what matters,** or keeps what doesn't. For the
   river puzzle, forgetting where the *farmer* is makes the danger rule impossible to
   check.
5. **Skipping "look back".** The rounding bug in the bill splitter and the midnight bug in
   the shift calculator were both found only by asking "could this fail?".
6. **Writing everything, then running it once.** Build incrementally.
:::

:::quiz Quick check
- q: "Which is Pólya's **first** step?"
  options: ["Devise a plan", "Understand the problem", "Carry out the plan", "Look back"]
  answer: B
  solution: |
    1. Pólya's four steps, in order, are: understand the problem, devise a plan, carry out the plan, look back.
    2. So the first is **B**. Beginners often start at C (writing code), which is why they get stuck.
- q: "In a decomposition tree, when should you stop splitting a branch?"
  options: ["When the tree has exactly three levels", "When the branch has no more than two children", "When the leaf is small enough to write directly in a line or two of code", "Never; more splitting is always better"]
  answer: C
  solution: |
    1. The purpose of splitting is to reach pieces you know exactly how to solve.
    2. Once a leaf is one or two lines of code you can write, splitting it further adds nothing.
    3. A and B are arbitrary rules with no connection to difficulty; D would split forever.
    4. The answer is **C**.
- q: "What does `(75 - 1350) % 1440` evaluate to in Python?"
  options: ["`-1275`", "`165`", "`1275`", "An error, because the left side is negative"]
  answer: B
  solution: |
    1. Inside the brackets: `75 - 1350` is `-1275`.
    2. Python's `%` with a positive right-hand side always gives a result from 0 up to (but not including) that number.
    3. $-1275 + 1440 = 165$, which is in range, so the result is **165**.
    4. This is why `% 1440` fixes the overnight-shift bug.
- q: "For the river-crossing puzzle, which details belong in the state? Select all that apply."
  type: multi
  options: ["Which bank the farmer is on", "Which bank the goat is on", "The colour of the boat", "Which bank the cabbage is on"]
  answer: [A, B, D]
  solution: |
    1. The danger rules depend on who is on which bank, including the farmer (whose presence prevents eating).
    2. So the farmer's, goat's and cabbage's banks (A, B, D) are needed, as is the wolf's.
    3. The boat's colour affects nothing in the rules; leaving it out is **abstraction**.
    4. The answer is **A, B and D**.
- q: "Which habits are among the four parts of computational thinking? Select all that apply."
  type: multi
  options: ["Decomposition", "Pattern recognition", "Memorising syntax", "Abstraction"]
  answer: [A, B, D]
  solution: |
    1. The four habits usually listed are decomposition, pattern recognition, abstraction and algorithm design.
    2. A, B and D are on that list.
    3. Memorising syntax is useful but is about a particular language, not about how to think through a problem. The answer is **A, B and D**.
:::

## Exercises

:::exercise [easy] A tree for a school timetable printout
Draw a decomposition tree (in text, like the bill splitter's) for this task: *"Print a
student's timetable for Monday: each lesson's start time, end time, subject and room,
followed by the total number of minutes of lessons that day."* Go down to leaves you could
write in one or two lines of Python. Mark which branch needs the output of which.

:::solution
One good tree (yours may differ in detail and still be right):

```text
Print Monday's timetable
├── 1. Store the lessons
│   └── 1a. for each lesson: start "HH:MM", end "HH:MM", subject, room
├── 2. For each lesson, work out its length
│   ├── 2a. convert start to minutes since midnight
│   ├── 2b. convert end to minutes since midnight
│   └── 2c. length = end − start
├── 3. Print the timetable
│   └── 3a. one line per lesson: start–end  subject  room
└── 4. Print the total
    ├── 4a. total = sum of the lengths from 2c
    └── 4b. print "Total: ... minutes"
```

Branch 2 needs branch 1's times; branch 4 needs branch 2's lengths. Leaves 2a and 2b are
the *same* sub-problem as in the shift example: pattern recognition. Recognising that you
need it twice is a hint that, once you know functions, it should be written once and
reused.
:::
:::

:::exercise [easy] When does the train arrive?
A train leaves at 14:35 and the journey takes 170 minutes. Using the
"convert to minutes since midnight" pattern, set `arrive_h` and `arrive_m` to the arrival
time's hours and minutes. Make your code still work if the journey runs past midnight.

```python starter
depart_h = 14
depart_m = 35
journey = 170          # minutes

arrive_h = 0
arrive_m = 0

print(f"Arrives at {arrive_h:02d}:{arrive_m:02d}")
```
```python tests
assert arrive_h == 17, f"arrive_h should be 17, got {arrive_h}"
assert arrive_m == 25, f"arrive_m should be 25, got {arrive_m}"
```

:::hint
Convert the departure to minutes since midnight, add the journey, then turn the result
back into hours and minutes with `//` and `%`. For midnight, wrap the total with `% 1440`
first. (`:02d` in the f-string prints a whole number with at least 2 digits, so 7 shows
as `07`.)
:::

:::solution
```python
depart_h = 14
depart_m = 35
journey = 170          # minutes

arrival_total = (depart_h * 60 + depart_m + journey) % 1440
arrive_h = arrival_total // 60
arrive_m = arrival_total % 60

print(f"Arrives at {arrive_h:02d}:{arrive_m:02d}")
```
1. Departure in minutes: $14 \times 60 + 35 = 875$.
2. Add the journey: $875 + 170 = 1045$. `% 1440` leaves it unchanged (it is before midnight).
3. Back to hours and minutes: `1045 // 60` is 17 and `1045 % 60` is 25, so **17:25**.

A train leaving at 23:00 for 90 minutes would give $1380 + 90 = 1470$, and
`1470 % 1440` is 30, so 00:30: the wrap-around handles midnight for free.
:::
:::

:::exercise [medium] The overnight shift
Finish the shift calculator so that it works for any two times on consecutive days, as
in the "look back" step of the first worked example. Set `minutes` to the shift's length.

```python starter
start = "22:30"
end = "01:15"

minutes = 0

print("Shift length:", minutes, "minutes")
```
```python tests
assert minutes == 165, f"22:30 to 01:15 is 165 minutes, got {minutes}"
```

:::hint
Convert each time with `int(text[:2]) * 60 + int(text[3:])`, then use `% 1440` on the
difference.
:::

:::solution
```python
start = "22:30"
end = "01:15"

start_total = int(start[:2]) * 60 + int(start[3:])   # 1350
end_total = int(end[:2]) * 60 + int(end[3:])         # 75
minutes = (end_total - start_total) % 1440           # -1275 % 1440 = 165

print("Shift length:", minutes, "minutes")
```
The difference is $75 - 1350 = -1275$; adding a full day (1440) gives 165, which is
2 hours 45 minutes. For a daytime shift the difference is already between 0 and 1439,
so `% 1440` leaves it alone. One formula covers both cases.
:::
:::

:::exercise [medium] How many tins of paint?
A room is 4.2 m long, 3.6 m wide and 2.5 m high. The door covers 1.9 m² and the window
1.5 m². You'll paint the walls (not the ceiling) with **two coats**. One litre of paint
covers 10 m², and paint is sold in 2.5-litre tins. Draw a small decomposition tree, then
set `tins` to the number of tins to buy (a whole number).

```python starter
import math

length = 4.2
width = 3.6
height = 2.5
door = 1.9
window = 1.5

tins = 0

print("Buy", tins, "tins")
```
```python tests
assert tins == 3, f"you need 3 tins; got {tins}"
assert tins == int(tins), "tins must be a whole number"
```

:::hint
Leaves: perimeter of the room; wall area (perimeter × height); subtract door and window;
double for two coats; litres = area ÷ 10; tins = litres ÷ 2.5, **rounded up** with
`math.ceil` (you can't buy 2.848 tins).
:::

:::solution
```python
import math

length = 4.2
width = 3.6
height = 2.5
door = 1.9
window = 1.5

perimeter = 2 * (length + width)          # 15.6 m
wall_area = perimeter * height            # 39.0 m²
paint_area = wall_area - door - window    # 35.6 m²
total_area = paint_area * 2               # 71.2 m² for two coats
litres = total_area / 10                  # 7.12 litres
tins = math.ceil(litres / 2.5)            # 2.848 rounded up = 3

print("Buy", tins, "tins")
```
Each line is one leaf of the tree:

```text
Tins of paint
├── wall area = 2 × (length + width) × height
├── area to paint = wall area − door − window
├── total area = area to paint × coats
├── litres = total area ÷ coverage per litre
└── tins = litres ÷ tin size, rounded UP
```

The only design decision is the last one: rounding to the *nearest* whole number would
give 3 here but could leave you short in other rooms (2.3 tins rounds to 2), so always
round **up** when buying.
:::
:::

:::exercise [medium] The water-jug puzzle
You have a 3-litre jug, a 5-litre jug, a tap and a sink. Neither jug has markings. You may
fill a jug completely, empty it completely, or pour from one jug into the other until the
first is empty or the second is full. How can you measure exactly 4 litres?

Represent the state as a pair (litres in the 3-litre jug, litres in the 5-litre jug),
starting at (0, 0). Give the sequence of states.

:::hint
The goal is any state with 4 in the 5-litre jug. Try filling the 5-litre jug first and
pouring it into the 3-litre one. What's left in the big jug?
:::

:::solution
| Step | Action | State (3 L, 5 L) |
|---|---|---|
| 0 | start | (0, 0) |
| 1 | fill the 5 L jug | (0, 5) |
| 2 | pour 5 L into 3 L until full | (3, 2) |
| 3 | empty the 3 L jug | (0, 2) |
| 4 | pour the 2 L into the 3 L jug | (2, 0) |
| 5 | fill the 5 L jug | (2, 5) |
| 6 | pour 5 L into 3 L until full (only 1 L fits) | (3, 4) |

The 5-litre jug now holds **4 litres**, in six steps. The key idea is that the two-number
state captures everything; without writing it down most people lose track by step 4.
(There's also a solution that starts by filling the 3-litre jug, but it takes eight
steps. Can you find it?)
:::
:::

:::exercise [hard] Bridge and torch
Four people must cross a rickety bridge at night. They have one torch, and the bridge
holds at most two people at a time. Anyone crossing must carry the torch (so it must be
brought back each time). They walk at different speeds: 1, 2, 5 and 10 minutes to cross.
A pair walks at the slower person's pace. Can everyone cross in **17 minutes**?

Use Pólya: first understand (what is a state? what is a move?), then try the obvious
plan, then look back.

:::hint
The obvious plan, "the fastest person escorts everyone", takes 19 minutes. The slow two
cost a lot each time they appear. What if they crossed *together*, so their times overlap?
:::

:::solution
**State**: which bank each person and the torch are on. **Move**: one or two people cross
with the torch.

The obvious plan (1 escorts everyone): 1+10 cross (10), 1 back (1), 1+5 cross (5), 1 back
(1), 1+2 cross (2) = **19 minutes**. Too slow.

The trick is to send the two slowest together, so the 10-minute crossing also carries the
5-minute person "for free":

| Move | Who | Time | Total |
|---|---|---|---|
| 1 | 1 and 2 cross | 2 | 2 |
| 2 | 1 returns with the torch | 1 | 3 |
| 3 | 5 and 10 cross | 10 | 13 |
| 4 | 2 returns with the torch | 2 | 15 |
| 5 | 1 and 2 cross | 2 | **17** |

Look back: the greedy idea "always use the fastest escort" is the same mistake as greedy
change with 1, 3, 4-cent coins. A locally sensible choice is not always globally best.
:::
:::

:::exercise [hard] The Tower of Hanoi, and a pattern
Three pegs, A, B and C. On peg A sit discs of decreasing size, the largest at the bottom.
Move the whole tower to peg C. You may move one disc at a time, only the top disc of a
peg, and never put a larger disc on a smaller one.

1. List the moves for **2** discs and for **3** discs.
2. Use decomposition to explain how to move $n$ discs if you already know how to move
   $n - 1$.
3. Count the moves for 1, 2, 3 and 4 discs, spot the pattern, and say how many moves 10
   discs need.

:::hint
To move the biggest disc from A to C, everything above it must first be out of the way,
stacked on B. That "everything above it" is a smaller tower.
:::

:::solution
1. **2 discs:** small A→B, large A→C, small B→C (3 moves).
   **3 discs** (1 = smallest): 1 A→C, 2 A→B, 1 C→B, 3 A→C, 1 B→A, 2 B→C, 1 A→C (7 moves).
2. **Decomposition.** "Move $n$ discs from A to C" breaks into three sub-problems:

   ```text
   Move n discs from A to C (using B)
   ├── Move the top n−1 discs from A to B (using C)
   ├── Move the largest disc from A to C
   └── Move the n−1 discs from B to C (using A)
   ```

   The first and last branches are the *same problem* with one fewer disc, so they
   decompose the same way, down to the 1-disc tower, which is a single move. A problem
   that breaks into smaller copies of itself is **recursive**; you'll write this as a
   five-line recursive function in the *Functions* module.
3. Moves: 1, 3, 7, 15. Each is "twice the previous plus one" (two smaller towers plus the
   big disc), and each is one less than a power of two: $2^n - 1$. For 10 discs:
   $2^{10} - 1 = 1023$ moves. (Legend says monks are moving a 64-disc tower; at one move a
   second it would take $2^{64} - 1$ seconds, about 585 billion years.)
:::
:::

:::exercise [hard] Missionaries and cannibals
Three missionaries and three cannibals must cross a river in a boat that holds at most
two people and needs at least one to row. If on either bank the cannibals ever outnumber
the missionaries (when at least one missionary is there), the missionaries are in
trouble. Find a sequence of crossings that gets all six across. Represent the state as
(missionaries on the left, cannibals on the left, boat's bank).

:::hint
Start (3, 3, L), goal (0, 0, R). Getting the cannibals over first is safe, because a bank
with no missionaries can't put any in danger. The solution takes 11 crossings.
:::

:::solution
| Crossing | Who crosses | Left bank (M, C) | Right bank (M, C) | Boat |
|---|---|---|---|---|
| start | | (3, 3) | (0, 0) | L |
| 1 | 2 cannibals → | (3, 1) | (0, 2) | R |
| 2 | 1 cannibal ← | (3, 2) | (0, 1) | L |
| 3 | 2 cannibals → | (3, 0) | (0, 3) | R |
| 4 | 1 cannibal ← | (3, 1) | (0, 2) | L |
| 5 | 2 missionaries → | (1, 1) | (2, 2) | R |
| 6 | 1 missionary + 1 cannibal ← | (2, 2) | (1, 1) | L |
| 7 | 2 missionaries → | (0, 2) | (3, 1) | R |
| 8 | 1 cannibal ← | (0, 3) | (3, 0) | L |
| 9 | 2 cannibals → | (0, 1) | (3, 2) | R |
| 10 | 1 cannibal ← | (0, 2) | (3, 1) | L |
| 11 | 2 cannibals → | (0, 0) | (3, 3) | R |

Check each row: on every bank, either there are no missionaries or there are at least as
many missionaries as cannibals. Move 6 is this puzzle's "bring the goat back": it seems
to undo progress, but it's the only safe move. With a computer, you'd find this by
**searching** all reachable states, which is exactly what the *Algorithms* track teaches.
:::
:::

:::summary
- **Pólya's four steps**: understand the problem, devise a plan, carry out the plan, look back. Most beginner trouble comes from skipping the first or the last.
- **Decomposition** breaks a problem into sub-problems; a **decomposition tree** shows them, from the root (the whole problem) to the **leaves** (pieces you can code in a line or two).
- Describe every piece by its **input, process and output**; the output of one piece is the input of the next.
- Design **top-down**, build **bottom-up**, and develop **incrementally**: write a little, run it, check it.
- For puzzles, choose a **state**, the **moves** and the **goal**; a good representation keeps only what matters (**abstraction**).
- **Pattern recognition** lets you reuse solutions: "convert to one small unit, compute, convert back" handles times, money and dates.
- "Look back" finds real bugs: the overnight shift, the lost cent, the greedy trap.
:::
