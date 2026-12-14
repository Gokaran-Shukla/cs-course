---
title: "Project: Rock, paper, scissors against the computer"
---

You've learned to think before you type: understand the problem, break it down, write
the algorithm in pseudocode, draw it, trace it, and debug it like a scientist. This
project asks you to do all of that, in that order, for a game everyone knows. The program
is small; the point is the **process**. By the end you'll have a working game *and* a
design folder that shows how you got there, which is exactly how professional software is
built.

## What you'll build

A program that plays rock, paper, scissors against the user, round after round, keeping
score until the user decides to stop. A session might look like this:

```text
Rock, paper, scissors! Type r, p or s (or q to quit).

Your move: r
You chose rock. I chose scissors. Rock blunts scissors: you win!
Score: you 1, me 0, draws 0

Your move: P
You chose paper. I chose paper. It's a draw.
Score: you 1, me 0, draws 1

Your move: banana
Sorry, I don't understand "banana". Type r, p, s or q.

Your move: s
You chose scissors. I chose rock. Rock blunts scissors: I win!
Score: you 1, me 1, draws 1

Your move: q
Final score: you 1, me 1, draws 1. It's a tie overall. Thanks for playing!
```

## Specification

Your program must:

1. **Explain the rules** briefly when it starts.
2. **Ask for the user's move** each round: `r`, `p` or `s`. Accept upper or lower case and
   ignore spaces around the letter (`" R "` means rock).
3. **Choose the computer's move at random**, with each of the three equally likely.
4. **Decide the round**: rock beats scissors, scissors beats paper, paper beats rock; the
   same move twice is a draw. Print both moves and the result in words.
5. **Keep score**: wins, losses and draws, printed after every round.
6. **Handle bad input politely**: anything that isn't `r`, `p`, `s` or `q` gets a helpful
   message and a new prompt. It must not crash, and must not count as a round.
7. **Stop when the user types `q`**, then print the final score and who won overall.

You'll hand in (to yourself, or to a study partner) a **design folder** containing:

* an IPO table and a decomposition tree,
* pseudocode for the whole program,
* a flowchart for **one round**,
* a test table (inputs, expected output, actual output),
* a short debugging log of at least two bugs you found and how.

## Leads

**Your first step is not code.** Take a sheet of paper and do Pólya's step 1: write out
all nine combinations of (your move, computer's move) in a table, with the result of each.

```text
              computer: rock   computer: paper   computer: scissors
you: rock          draw            ???                 ???
you: paper         ???             draw                ???
you: scissors      ???             ???                 draw
```

Fill in every `???`. This table **is** the core of your algorithm, and it doubles as your
first nine test cases. Once it's done, sketch the decomposition tree. A good root split is:

```text
Play rock, paper, scissors
├── Set up (welcome message, scores start at 0)
├── Play rounds until the user quits
│   ├── Get a valid move from the user (or "quit")
│   ├── Choose the computer's move
│   ├── Decide the result of the round
│   ├── Update the score
│   └── Show the result and the score
└── Show the final result
```

Split each branch further until every leaf is a line or two of Python you could write.

## Milestones

Work through these in order, and **run your program after every milestone**. (The
lessons this project draws on are named in brackets.)

### Milestone 1: design on paper

Write the IPO table, finish the decomposition tree, write pseudocode for the whole program,
and draw a flowchart for one round. (Lessons 2 and 3.)

:::hint
One round is a short sequence with one big decision in the middle. In pseudocode:
`INPUT move`, `SET computer TO a random choice`, then an `IF … ELSE IF … ELSE` that
decides the result, then `OUTPUT`. The game as a whole is a `WHILE` loop around the
round: `WHILE the user has not typed q DO … END WHILE`. Your flowchart for a round should
have one diamond for "draw?" and one for "did the user win?".
:::

### Milestone 2: decide one round, with no input and no randomness

Write just the "decide the result" part. Set both moves as fixed strings at the top,
for example `player = "rock"` and `computer = "scissors"`, and print the result. Then
change the two strings to check all nine cases from your table. (Lessons 3 and 4.)

:::hint
Check for a draw first (`player == computer`). Then the user wins in exactly three cases:
rock against scissors, scissors against paper, paper against rock. You can join
conditions with `and` and `or`, which you met informally in lesson 2:

```text
IF player = computer THEN result is "draw"
ELSE IF (player is rock AND computer is scissors) OR
        (player is scissors AND computer is paper) OR
        (player is paper AND computer is rock) THEN result is "you win"
ELSE result is "I win"
```

Every remaining case is a computer win, so the `ELSE` needs no condition. Trace all nine
cases on paper against your table before running anything.
:::

### Milestone 3: real input and a random opponent

Replace the fixed `player` with `input()`, turning `r`, `p` and `s` into the full words,
and replace the fixed `computer` with a random choice. Play a few rounds. (Module
found-101 for `input()`; lesson 2 for building incrementally.)

:::hint
Clean the input before using it: `move = input("Your move: ").strip().lower()` removes
spaces at both ends and turns capitals into small letters. Python's `random` module picks
at random:

```text
import random
computer = random.choice(["rock", "paper", "scissors"])
```

(The square brackets make a **list**; you'll study lists in the *Collections* module.
Here, `random.choice` simply picks one item from it.) While testing, put `random.seed(1)`
just after the `import` line: the "random" choices then come out the same every run, so a
bug you saw once can be made to happen again (Agans' rule 2: make it fail).
:::

### Milestone 4: rounds, quitting and bad input

Wrap the round in a `while` loop that keeps going until the user types `q`. Make anything
other than `r`, `p`, `s` or `q` print a polite message and skip the rest of that round.
(Lesson 3.)

:::hint
One clean structure is a variable `playing = True` and `while playing:`. Inside, read the
move first. Then an `if/elif` chain: if it's `q`, set `playing = False`; else if it's not
one of `r`, `p`, `s`, print the "don't understand" message; else play the round. Because
only one branch of the chain runs, a bad move never reaches the round. Trace the loop by
hand for the inputs `x`, `r`, `q` to check it does what you expect.
:::

### Milestone 5: keep score and finish properly

Add three counters that start at 0 and go up by one after each round. Print the score
after every round, and the final result after the loop ends. (Lesson 4: these are the
"running total" pattern.)

:::hint
`wins = wins + 1` in the branch where the user wins, and likewise for losses and draws.
The final result needs one more decision: compare `wins` with `losses` (three outcomes:
the user is ahead, the computer is ahead, or it's level). Check the boundary case where
the user quits immediately: the score is 0, 0, 0 and your message should still make
sense.
:::

### Milestone 6: test, trace and debug

Fill in your test table: the nine move combinations (use `random.seed` or temporarily
fix the computer's move), plus the input edge cases below. Fix anything that fails, and
record at least two bugs in your debugging log. (Lessons 4 and 5.)

:::hint
Testing the nine cases with a random opponent is awkward, which is a hint about design:
the "decide" part is easier to test when it's separate from the input and the
randomness. If you've done the exercises in this module, you can wrap it as
`def decide(player, computer):` returning `"draw"`, `"win"` or `"lose"`, and check it with
`assert decide("rock", "scissors") == "win"` and eight more lines, just like the
**Run tests** button does.
:::

## How to test

Use the method from lesson 4: **normal**, **boundary** and **unusual** inputs, with the
expected result written down *before* you run.

| Input(s) | Why | Expected |
|---|---|---|
| all nine move pairs | normal: every rule, both ways round | matches your paper table |
| `R`, `  s  `, `P` | upper case and spaces | treated as rock, scissors, paper |
| `rock` (the whole word) | a sensible user might type it | your choice: accept it, or a polite message; just be consistent |
| `x`, `banana`, empty input (just Enter) | invalid | polite message, no round counted, no crash |
| `q` as the very first input | boundary: zero rounds | final score 0, 0, 0 and a sensible message |
| `Q` | upper-case quit | quits |
| 30 rounds of `r` | is the computer really random? | roughly 10 each of rock, paper, scissors (count them) |

Then trace one complete round by hand with a trace table (variables `move`, `computer`,
`wins`, `losses`, `draws`, output) and compare it with what the program prints. If they
disagree, you've found either a bug or a gap in your understanding, and both are worth
finding.

## Stretch goals

* **Best of five.** Stop automatically as soon as someone has won 3 rounds.
* **Accept whole words** as well as letters, and print "Did you mean …?" for near misses
  such as `rok`.
* **The arithmetic trick.** Number the moves rock 0, paper 1, scissors 2. Then
  `(player - computer) % 3` is 0 for a draw, 1 when the player wins, and 2 when the
  computer wins. Check this against your table for all nine cases (a trace table is
  perfect for this), then explain *why* it works.
* **Rock, paper, scissors, lizard, Spock**, the five-move version from the television
  comedy *The Big Bang Theory*. With the order rock 0, Spock 1, paper 2, lizard 3,
  scissors 4, the player wins exactly when `(player - computer) % 5` is 1 or 2. Verify it
  for all 25 pairs before trusting it.
* **A computer that learns.** Count how often the user plays each move, and have the
  computer play whatever beats the user's favourite. Does it win more than a third of the
  time against your friends? (People are bad at being random: this is a real result from
  research on how humans play the game.)

Here's the arithmetic trick checked for three of the nine pairs, to get you started:

```python run
rock = 0
paper = 1
scissors = 2

print("paper vs rock:      ", (paper - rock) % 3)          # 1: player wins
print("rock vs scissors:   ", (rock - scissors) % 3)       # 1: player wins
print("scissors vs rock:   ", (scissors - rock) % 3)       # 2: computer wins
```

:::challenge Build your own
Use the same process (Pólya, a decomposition tree, pseudocode, a flowchart, incremental
coding, a test table and a debugging log) on a project of your own. Three ideas to start
from, each with a lead:

1. **The computer guesses your number.** You think of a number from 1 to 100; the
   computer guesses, and you reply "higher", "lower" or "correct". *Lead:* make the
   computer always guess the middle of the range that's still possible, exactly like
   divide and conquer in lesson 5. Before coding, prove on paper that it never needs more
   than 7 guesses ($2^7 = 128$), then make the program print how many guesses it took. What
   should it say if you cheat and your answers contradict each other?
2. **A vending machine.** The user picks an item and feeds in coins one at a time; the
   machine gives the item and the change in the fewest coins. *Lead:* start from MAKE
   CHANGE in lesson 1 and the `count_coins` exercise in lesson 3. Draw the flowchart for
   "insert coins until the price is covered" first, and decide what happens with an
   invalid coin and with "cancel" (give back exactly what was inserted).
3. **The river-crossing game.** The player types who crosses with the farmer
   (`w`, `g`, `c` or nothing), the program shows both banks after each crossing, and the
   game ends with a win or with something being eaten. *Lead:* reuse the state
   representation and the danger checks from the worked example in lesson 2; the hard part
   is drawing each bank as text from the four `"L"`/`"R"` variables. Then add a move
   counter and challenge players to finish in the minimum, 7.
:::
