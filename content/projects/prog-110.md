---
title: "Project: A number-guessing game"
---

You have learnt the three building blocks of every program: sequence, selection and
repetition. Now put them together in a complete, playable game. It is small enough to
finish in an evening, yet it uses every idea from this module: conditions, `if`/`elif`,
`while` and `for` loops, validation, counters, flags, `break`, `continue` and loop
`else`. Build it yourself first; a reference solution is at the very end, folded away.

## What you'll build

The computer picks a secret whole number from 1 to 100. You guess; after each guess it
says whether you were too high or too low. You have at most 7 guesses. Nonsense input
(like `fifty` or `250`) is politely rejected and does not use up a guess. When a game ends,
you may play again, and at the very end the game reports your statistics. A session
might look like this:

```text
Welcome to Guess the Number!

I am thinking of a number from 1 to 100.
You have 7 guesses.
Guess 1: 50
Too high.
Guess 2: twenty
Please type a whole number from 1 to 100.
Guess 2: 25
Too low.
Guess 3: 37
Correct! You needed 3 guesses.
Play again? (y/n): n

You played 1 game(s) and won 1.
Your best game took 3 guess(es).
Thanks for playing!
```

## Specification

Your program must:

1. Pick a secret number with `random.randint(1, 100)` at the start of each game.
2. Tell the player the range and how many guesses they have.
3. For each guess, print `Too low.`, `Too high.` or a congratulation that says how many
   guesses were used.
4. Reject any input that is not a whole number from 1 to 100, with a helpful message,
   **without** counting it as a guess.
5. End the game after 7 valid guesses, revealing the secret number.
6. Ask `Play again? (y/n)` and accept only `y` or `n` (ignoring capitals and spaces).
7. When the player stops, print the number of games played, the number won and the
   fewest guesses in a won game (only if they won at least one).

Why 7 guesses? Because 7 is exactly enough for a player with the perfect strategy:
guess the middle of the range that is still possible, and halve the possibilities each
time. Since $2^7 = 128 \ge 100$, seven halvings always reach the answer. This program
checks that claim for every possible secret; it uses only nested loops and the
best-so-far pattern:

```python run
worst = 0
for secret in range(1, 101):
    low, high = 1, 100
    guesses = 0
    while True:
        guess = (low + high) // 2        # the middle of what is still possible
        guesses += 1
        if guess == secret:
            break
        elif guess < secret:
            low = guess + 1
        else:
            high = guess - 1
    if guesses > worst:
        worst = guesses
print("Worst case with the halving strategy:", worst, "guesses")
```

This strategy is called **binary search**, one of the most important algorithms in
computer science. You will study it properly in the Algorithms track.

## Leads

**First step.** Before writing any loop, write a program that plays **one guess**: pick
the secret, read one guess with `int(input(...))`, and print `Too low.`, `Too high.` or
`Correct!`. While you develop, print the secret at the start (`print("secret is",
secret)`) so you can test every branch on purpose; delete that line at the end.

Then grow the program one milestone at a time, running it after each one. Never write the
whole thing and then test it: if it fails, you will not know where.

### Milestone 1: keep guessing until correct

Wrap the guessing in a loop that ends when the guess is right, and count the guesses.

:::hint
You do not know how many guesses it will take, so this is indefinite iteration: a
`while` loop. Either use a priming read (lesson 3) or `while True:` with a `break` in the
`Correct` branch (lesson 6). Keep a counter `guesses = 0` before the loop and add 1 for
each guess.
:::

### Milestone 2: reject bad input

Typing `abc` currently crashes the program with a `ValueError`. Make it ask again, and
make sure bad input does not count as a guess. Also reject numbers outside 1 to 100.

:::hint
Read the input as text first. `text.isdigit()` is `True` only for non-empty strings of
digits, so test it *before* calling `int(text)`; short-circuiting (lesson 1) makes
`text.isdigit() and 1 <= int(text) <= 100` safe. Inside the guessing loop, `continue`
(lesson 6) is a neat way to skip the rest of the iteration for bad input, as long as the
guess counter is only increased *after* the input has passed the check.
:::

### Milestone 3: a limit of 7 guesses

End the game after 7 valid guesses and reveal the number, but only if the player did not
win.

:::hint
Change the loop to `while guesses < 7:`. The tricky part is printing "Out of guesses"
only when the player ran out, not when they won. Either keep a flag `won = False` set in
the `Correct` branch and test it after the loop, or use the loop's `else` clause, which
runs only when the loop was **not** ended by `break` (lesson 6).
:::

### Milestone 4: play again

After each game, ask `Play again? (y/n)`. Answer `y` starts a fresh game with a new
secret; `n` ends the program. Anything else should be asked again.

:::hint
Put the whole game inside an outer `while True:` loop: a **nested loop**, with the
guessing loop inside the game loop. Remember that a `break` in the inner loop leaves
only the inner loop. The secret and the guess counter must be reset **inside** the outer
loop, at the start of each game; putting them before it is the "initialised in the wrong
place" bug from lesson 5. `.strip().lower()` cleans up the answer, and a small
validation loop accepts only `y` or `n`.
:::

### Milestone 5: statistics

Count the games played and won, and remember the fewest guesses in a won game. Print a
summary at the end.

:::hint
These are lesson 5's patterns: two counters (`games`, `wins`) and a best-so-far (`best`).
They must survive from one game to the next, so initialise them **before** the outer
loop. Since there is no first value to start the minimum with, start `best = None` and
update with `if best is None or guesses < best:`.
:::

### Milestone 6: polish

Use named settings at the top (`LOW`, `HIGH`, `MAX_GUESSES`) instead of writing 1, 100
and 7 throughout, so that one change adjusts the whole game. Get the plurals right
(`1 guess`, `2 guesses`), and make every message friendly.

:::hint
A conditional expression (lesson 2) handles plurals:
`"guess" if guesses == 1 else "guesses"`. After introducing `LOW` and `HIGH`, search your
code for any remaining `1` or `100` that should use them.
:::

## How to test

A random secret makes testing hard, because you cannot predict the right answer. Two
tricks help:

* **Fix the secret while testing.** Temporarily replace `random.randint(LOW, HIGH)` by a
  number you choose, such as `secret = 42`, or call `random.seed(1)` once at the top, which
  makes the "random" numbers the same on every run.
* **Write a test plan first**, then play through it, ticking off each line.

| Test | Input (secret is 42) | Expected |
|---|---|---|
| Low guess | `10` | `Too low.` |
| High guess | `90` | `Too high.` |
| Win | `42` | `Correct!` with the right count |
| Win on the first guess | `42` straight away | `1 guess`, not `1 guesses` |
| Win on the last guess | 6 wrong guesses, then `42` | a win, **not** "Out of guesses" |
| Run out | 7 wrong guesses | "Out of guesses", reveals 42 |
| Boundaries | `1`, `100` | accepted |
| Just outside | `0`, `101` | rejected, guess count unchanged |
| Not a number | `abc`, `4.5`, `-3`, an empty answer | rejected, no crash |
| Replay | `y` | a new game with fresh guess count |
| Bad replay answer | `maybe`, then `n` | asks again, then ends |
| Statistics | win one game, lose one | `2 game(s)`, `won 1`, correct best |

The "win on the last guess" row catches the most common bug in this project: an
"out of guesses" message that also appears after a last-gasp win.

## Stretch goals

* **Difficulty levels.** Let the player choose easy (1 to 50, 10 guesses), normal or hard
  (1 to 1000, 10 guesses). Is 10 guesses fair for 1 to 1000? Work out the answer with
  $2^{10}$.
* **Warmer or colder.** After the first guess, also say whether the new guess is closer
  to the secret than the previous one. You will need to remember the previous guess.
* **Repeated guesses.** Warn the player if they guess a number they have already shown to
  be impossible (for example, guessing 30 after being told 40 is too low). Keep `low` and
  `high` bounds as the player learns more.
* **The computer guesses.** Reverse the roles: you think of a number and the computer finds
  it by binary search, using your answers `h`, `l` or `c`. Detect cheating: if your
  answers contradict each other, the range becomes empty.
* **Bulls and cows.** Turn it into the classic code-breaking game: a secret 4-digit code
  with different digits; for each guess, report how many digits are right and in the right
  place ("bulls") and how many are right but in the wrong place ("cows"). Nested loops over
  the digits of the two codes do the counting.

:::challenge Build your own
Now design a program of your own using only what this module taught. Here are three
ideas, each with a lead to get you started. Plan it in pseudocode first (found-102),
then build it milestone by milestone.

1. **Times-table trainer.** Ask the player 10 random multiplication questions, check each
   answer, and report the score, the longest streak of correct answers and which tables
   they got wrong. *Lead:* start with a `for` loop of 10 questions using `random.randint(2, 12)`
   twice; the score is a counter, and the longest streak of correct answers is exactly the
   "longest run" exercise from lesson 5 (a current-run counter plus a best-so-far).
2. **Pig, the dice game.** Two players (you and the computer) take turns rolling a die,
   adding each roll to a turn total; rolling a 1 loses the whole turn total, and a player
   may "hold" to bank it. First to 100 wins. *Lead:* one outer loop for the game (until
   someone reaches 100), one inner `while True` loop for a single turn that ends with
   `break` on a 1 or on "hold". Give the computer the simple rule "hold at 20 or more" and
   see whether you can beat it.
3. **Goldbach explorer.** Goldbach's conjecture (1742, still unproved) says every even
   number greater than 2 is the sum of two primes: $28 = 5 + 23 = 11 + 17$. Write a
   program that, for each even number up to 1,000, finds how many ways it can be written
   this way, and reports the number with the most ways. *Lead:* reuse the prime test from
   lesson 5 or the `for`-`else` version from lesson 6 inside a loop over `p` from 2 to
   `n // 2`, checking whether both `p` and `n - p` are prime; the "most ways" is the
   best-so-far pattern with an argmax.
:::

## Reference solution

Only open this after you have a working game of your own. There are many good solutions;
compare the structure with yours rather than the exact wording.

:::solution Show a reference solution
```python
import random

LOW, HIGH = 1, 100
MAX_GUESSES = 7

games = 0
wins = 0
best = None                      # fewest guesses in a won game

print("Welcome to Guess the Number!")
while True:                      # one iteration = one game
    secret = random.randint(LOW, HIGH)
    games += 1
    print(f"\nI am thinking of a number from {LOW} to {HIGH}.")
    print(f"You have {MAX_GUESSES} guesses.")
    guesses = 0
    while guesses < MAX_GUESSES:
        text = input(f"Guess {guesses + 1}: ").strip()
        if not text.isdigit() or not (LOW <= int(text) <= HIGH):
            print(f"Please type a whole number from {LOW} to {HIGH}.")
            continue             # an invalid guess does not count
        guess = int(text)
        guesses += 1
        if guess < secret:
            print("Too low.")
        elif guess > secret:
            print("Too high.")
        else:
            print(f"Correct! You needed {guesses} guess{'' if guesses == 1 else 'es'}.")
            wins += 1
            if best is None or guesses < best:
                best = guesses
            break
    else:
        print(f"Out of guesses! The number was {secret}.")

    again = input("Play again? (y/n): ").strip().lower()
    while again not in ("y", "n"):
        again = input("Please type y or n: ").strip().lower()
    if again == "n":
        break

print(f"\nYou played {games} game(s) and won {wins}.")
if best is not None:
    print(f"Your best game took {best} guess(es).")
print("Thanks for playing!")
```

How it fits together:

* The **outer** `while True` loop is one game per iteration; it ends with `break` when the
  player answers `n`. Statistics live outside it; the secret and guess count are reset
  inside it.
* The **inner** loop is limited to `MAX_GUESSES` valid guesses. Invalid input hits
  `continue` *before* `guesses += 1`, so it costs nothing. (This is safe in a `while` loop
  only because the loop's progress depends on valid guesses, and the player can always
  type one.)
* A correct guess `break`s out of the inner loop, so its `else` ("no break") runs only
  when the player ran out of guesses: exactly the "win on the last guess" case from the
  test plan.
* `again not in ("y", "n")` checks that the answer is one of the two allowed strings.
  The round brackets make a **tuple**, which you will meet in prog-112; you could equally
  write `again != "y" and again != "n"` (De Morgan again).
:::
