---
title: "Project: A complete program of your own"
lead: "Choose a text adventure, a budget tracker or a flashcard study app, and take it all the way: specification, package, tests, documentation and a finished 1.0."
---

Every module so far ended with a project that practised its own ideas. This one is
different: it practises *finishing*. You will choose one of three programs, write its
specification, build it in small steps as a package of modules, test it at every level,
document it and declare it done. Each option uses everything from the first level of the
programming track: control flow, functions, collections, strings, files, exceptions and
classes. None of them is hard line by line. What is hard, and what this project teaches, is
keeping a program of several hundred lines correct, understandable and *finished*.

Plan for a week or two of evenings. Follow the milestones in order, and keep the program
working at the end of every sitting (lesson 3).

## What you'll build

Choose **one** of these three. Each sample session shows the finished program; `>` is the
prompt, followed by what the user typed.

**Option A: a text adventure.** The player explores a small world of rooms joined by exits,
picks up and uses items, and wins by reaching a goal (say, escaping a lighthouse with the
lamp lit). The world is described in a data file, not in code, so a new adventure needs no
programming.

```text
Lighthouse keeper's cottage. A storm rattles the windows.
Exits: north, east. You see: matches.
> take matches
Taken: matches.
> go north
Spiral stair. It is too dark to climb any further.
Exits: south, up.
> go up
It is too dark to climb. You need light.
> inventory
You carry: matches.
> save
Game saved.
```

**Option B: a personal budget tracker.** The user records income and expenses with a date,
an amount, a category and a note, sets monthly budgets per category, and asks for reports.
Money is stored as whole cents, never as floats.

```text
> add 2026-12-03 -42.50 food Groceries
Added #1: 3 Dec 2026, -42.50, food (Groceries).
> add 2026-12-05 1800 salary December pay
Added #2: 5 Dec 2026, +1800.00, salary (December pay).
> budget food 300
Budget for food: 300.00 a month.
> report 2026-12
December 2026          spent    budget   left
  food                 42.50    300.00   257.50
Income 1800.00, spending 42.50, balance +1757.50.
> add 2026-12-07 12,5 food Bread
Please give the amount as a number, like -12.50.
```

**Option C: a flashcard study app.** The user keeps a deck of question and answer cards and
studies with the **Leitner system** (described by Sebastian Leitner in the 1970s): every card
sits in a box from 1 to 5; a correct answer moves it up a box, a wrong one sends it back to
box 1, and cards in higher boxes are shown less often. Today's session asks only the cards
that are due.

```text
> add perro | dog
Added card 1.
> add gato | cat
Added card 2.
> study
Session 1: 2 cards due.
perro? dog
Correct! (box 1 -> 2, next in 2 sessions)
gato? dog
Not quite: the answer is cat. (back to box 1)
Session 1: 1 of 2 right.
> stats
Box 1: 1 card   Box 2: 1 card   Box 3-5: none
```

## Specification

Whichever option you choose, your finished program must meet these **common requirements**:

1. **A written specification first** (`SPEC.md`): a problem statement, user stories, a
   MoSCoW scope with a "won't have" list, a table of commands with their replies, every
   error case with its message, and a sample session (lesson 1).
2. **A package** of at least four modules, for example `model`, `commands` (or `game`,
   `study`), `storage` and `__main__`, with docstrings, dependencies pointing one way and no
   circular imports. It starts with `python -m yourpackage` (lesson 2).
3. **A functional core and an imperative shell.** No function outside the shell calls
   `input` or `print`; `main` takes `input_fn` and `print_fn` so it can be driven by a script
   (lesson 3).
4. **Saved data.** Everything is saved to a JSON (or CSV) file after every change. A missing
   file means a fresh start; a damaged file is renamed with `.bad`, the user is warned, and
   the program carries on (prog-113, lesson 4).
5. **No crashes.** No input, however strange, produces a traceback. Every error gives the
   message your specification promises, and changes nothing.
6. **Tests at three levels**, run with one command: unit tests for every core function,
   integration tests (a round trip of the save file, including awkward text), and at least two
   end-to-end sessions, one of which restarts the program (lesson 4).
7. **Documentation**: a README with the sections from lesson 5, a docstring on every module
   and public function, at least three passing doctests, and a `help` command built from the
   command functions' docstrings.
8. **Finished**: version `1.0.0`, a `CHANGELOG.md`, a licence, and a written definition of
   done that you have ticked off, including a friend following the README on a fresh copy.

And the **requirements for your option**:

| Option A: adventure | Option B: budget | Option C: flashcards |
|---|---|---|
| The world (rooms, descriptions, exits, items, the goal) is loaded from a JSON file | Amounts are parsed from text like `-42.50` or `1800` into integer cents; anything else is rejected | Cards have a front, a back, a box (1 to 5) and the session in which they are next due |
| Commands: `look`, `go DIR`, `take ITEM`, `drop ITEM`, `use ITEM`, `inventory`, `save`, `load`, `help`, `quit` | Commands: `add DATE AMOUNT CATEGORY NOTE`, `list [MONTH]`, `remove N`, `budget CATEGORY AMOUNT`, `report MONTH`, `help`, `quit` | Commands: `add FRONT | BACK`, `list`, `edit N`, `remove N`, `study`, `stats`, `help`, `quit` |
| At least one puzzle: an exit or action that needs an item (a locked door, a dark stair) | Dates are validated (no 31 April, leap years right) with `datetime.date` | A box-`b` card waits $2^{b-1}$ sessions after a review |
| `save` and `load` keep the player's room, inventory and the state of the world | Reports total each category for a month and warn when spending passes the budget | Answers are compared ignoring case and extra spaces; `:q` ends a study session early |
| Reaching the goal prints a win message and the number of moves | Every entry is numbered; `remove` renumbers like the to-do program | `stats` shows how many cards are in each box |

## Leads

**First step.** Choose your option and write `SPEC.md` before any code. Start from the sample
session above and *extend it*: write out what happens for every command, every error and
every edge case on lesson 1's checklist. Then write the data model, as a sketch of the JSON
file, and list the functions with one-line docstrings. Expect this to take an evening; it will
save you several.

:::hint
Keep the first version small. A three-room adventure, a tracker without budgets, or a deck
without `edit` is a fine MVP; put everything else under "could have". The test: could you
describe every command's behaviour, including errors, on one page? If not, cut. Ask someone
to read your sample session and tell you what they would type next; their surprises are the
holes in your spec.
:::

### Milestone 1: the data model

Write the dataclasses (prog-114) and the invariants they must keep, with unit tests.

:::hint
*Adventure:* a `Room` has a name, a description, a dict of exits (`{"north": "stair"}`) and a
list of item names; a `World` holds rooms by name, the player's room, the inventory and a move
counter. Store rooms in a dict keyed by name, so exits are just names. *Budget:* an `Entry`
has a `datetime.date`, an `int` of cents, a category and a note. Parsing `"-42.50"` into
`-4250` deserves its own function and a dozen tests: try `"12,5"`, `"1.234"`, `"-0.5"`, `"."`.
*Flashcards:* a `Card` with `front`, `back`, `box`, `due`. Keep "what happens on review" as a
pure function, `review(card, correct, session)`, and test it before anything else.
:::

### Milestone 2: a walking skeleton

Build `main(input_fn, print_fn)` with a loop, `quit`, and "not built yet" for everything else
(lesson 3). Write the `scripted` helper and your first end-to-end test now.

:::hint
The skeleton and its test will feel pointless for ten minutes. They are the scaffolding every
later step stands on: from now on, each new command is "make one reply less useless, and add
a line to a script". Put the loop's decision-making in a `handle` function (or a dispatch
table, lesson 3) from the start.
:::

### Milestone 3: the core commands, test-first

Add one command at a time, red, green, refactor. Do the happy path first, then its errors.

:::hint
*Adventure:* `look` and `go` first; then `take`, `drop`, `inventory`; then the puzzle. A
puzzle is usually a condition on an exit: store it as data (`"locked": {"up": "lamp"}`) and
check it in `go`, rather than writing `if room == "stair" and ...` in code. *Budget:* `add`
and `list` first; then `report` (a dictionary of totals per category, prog-112); then
budgets. *Flashcards:* `add` and `list`, then `study`. Design `study` as a small class
(`StudySession` with `current()` and `answer(text)`), so the core never waits for input:
the shell asks, the core judges.
:::

### Milestone 4: saving and loading

Write `storage.py` with `save` and `load`, and a round-trip test before you connect them to
the program.

:::hint
Convert dataclasses with `dataclasses.asdict` and back with `Card(**d)`. Dates are not JSON:
store them as ISO text (`date.isoformat()`, `date.fromisoformat(text)`). Make the round-trip
test use awkward text (quotes, commas, accents, a newline) and, for the budget, negative
amounts and 29 February. Save to a temporary file and then `os.replace` it over the old one,
so a crash half-way through a save never leaves a half-written file.
:::

### Milestone 5: everything that can go wrong

Go through the error list in your spec and make each case a test, then make each test pass.
Then try to break the program on purpose.

:::hint
Typical gaps: empty input, numbers with spaces or signs, `go` with no direction, an item name
in a different case, a category name with a typo (`fod`), a deck with no cards when you type
`study`, a damaged or empty save file, a save file from an older version missing a field (use
`.get` with a default). Each message should tell the user what to type instead. A test that
feeds 1,000 random lines of junk to `handle` and checks only "no exception" is a cheap,
powerful safety net (lesson 4).
:::

### Milestone 6: split into a package

If you have been working in one file, split it now, guided by your tests: they should pass
unchanged before and after.

:::hint
Move code in this order: the data model (imports nothing of yours), then storage (imports the
model), then the commands, then the shell into `__main__.py`. Run the tests after each move.
Relative imports inside the package (`from .model import Card`); tests import from the
package (`from flashcards.model import Card`). If you meet a circular import, it is telling
you that something lives in the wrong module.
:::

### Milestone 7: the whole program

Write your end-to-end tests: the full sample session from your spec, compared line by line,
and a session that restarts the program and checks that everything was kept.

:::hint
Make randomness injectable, as with `input_fn`: pass a `random.Random(seed)` into the shell,
so a test can predict the order of flashcards or the outcome of a random event in the
adventure. For the budget, "today" is like randomness: pass the date in, rather than calling
`date.today()` inside the core, or your tests will break next month.
:::

### Milestone 8: document and finish

Write the README, the docstrings and doctests, the help command, the changelog and the licence.
Then work through your definition of done, and give the project to a friend.

:::hint
Build `help` from the dispatch table and the command functions' docstrings (lesson 5's
`build_help`), so it is never out of date. Delete debugging prints and dead code. Then watch
your friend follow the README without helping: every question they ask is a sentence missing
from it.
:::

## How to test

Here is a starting test plan for each option. Turn every row into an automatic test; then add
rows for everything in your own spec.

| Level | Option A: adventure | Option B: budget | Option C: flashcards |
|---|---|---|---|
| Unit | `go` with a valid, an invalid and a locked exit | `parse_amount` on `-42.50`, `1800`, `0.5`, `12,5`, `1.234`, `-`, `""` | `review` moves boxes 1 to 2, 5 stays 5, a wrong answer goes to 1 |
| Unit | `take` an item that is here, one that isn't, one already carried | `parse_date` on `2024-02-29` (valid), `2023-02-29`, `2026-04-31`, `2026-13-01` | `is_correct` ignores case and spacing but not wrong words |
| Unit | winning on exactly the move that reaches the goal | `report` totals and the over-budget warning at exactly the budget and one cent over | `due_cards` on session numbers just before, at and after `due` |
| Integration | save, load: same room, inventory, world state | save, load: same entries (negative, 29 Feb, notes with commas) | save, load: same cards, boxes and session |
| Integration | a damaged save file: warned, kept as `.bad`, a new game starts | an old save file without `budgets`: loads with none | an empty file: warned, kept, empty deck |
| End-to-end | the full sample session from `SPEC.md` | a month of entries, then `report`, then restart and `report` again | two study sessions with a restart between; only due cards are asked |
| Robustness | 1,000 random command lines: no crash | 1,000 random command lines: no crash | 1,000 random command lines: no crash |

Remember lesson 4's warnings: tests work in temporary folders, never on your real save file;
random tests use a fixed seed; and each test sets up its own data.

## Stretch goals

* **Undo** (all options): `undo` reverses the last change, as in lesson 3's exercise.
* **Adventure: a parser.** Accept `pick up the rusty key` and `n` for `go north` by ignoring
  filler words and keeping a table of synonyms.
* **Adventure: a world editor.** A second command-line tool that adds rooms and exits to the
  world file and checks it: every exit leads to a real room, and the goal is reachable
  (breadth-first search over rooms, or networkx).
* **Budget: import a bank statement.** Read a CSV export with its own column names, and
  categorise each line with rules such as "notes containing `TESCO` are `food`".
* **Budget: recurring entries.** `repeat monthly 2026-01-01 -900 rent Flat` adds the entry to
  each month's report without storing twelve copies.
* **Flashcards: import and export.** Read cards from a two-column CSV, and export a deck that a
  friend can import.
* **Flashcards: reverse cards.** Study a deck in both directions, each direction with its own
  box.
* **All options: a second interface.** Because your core never prints, you can write a second
  shell, such as a simple graphical one with `tkinter` on your own computer, without changing
  a line of the core. This is the strongest possible test of your design.

:::challenge Build your own
Once your 1.0 is out, here are larger directions, each with a concrete way in. Several reach
the edge of current research.

1. **A better memory model for flashcards.** The Leitner system is a rule of thumb. *Lead:*
   implement **SM-2**, the scheduling algorithm Piotr Woźniak published for SuperMemo in the
   late 1980s (the basis of Anki's classic scheduler): each card keeps an "ease factor" that
   changes with how hard you found it. Then read Burr Settles and Brendan Meeder, *A Trainable
   Spaced Repetition Model for Language Learning* (ACL 2016), which fits a memory "half-life"
   to Duolingo's learning data and released that dataset with the paper. The open-source
   **FSRS** (Free Spaced Repetition Scheduler) project carries this further and now ships in
   Anki. *First milestone:* add the half-life model's prediction, $p = 2^{-\Delta/h}$ (the
   probability of recall after $\Delta$ days with half-life $h$), to `stats`, and show which
   cards you are most likely to have forgotten.
2. **An adventure that a program can play.** Text adventures are a research test bed for AI
   agents that understand language and plan. *Lead:* read Hausknecht and others, *Interactive
   Fiction Games: A Colossal Adventure* (AAAI 2020), which introduced the **Jericho** framework,
   and look at Microsoft Research's **TextWorld**, which generates games for training agents.
   *First milestone:* give your game the interface these frameworks use,
   `step(command) -> (text, score, done)`, then write an agent that explores by breadth-first
   search over the commands it has seen succeed, and count how many moves it needs to win.
3. **Procedurally generated worlds.** *Lead:* generate the world file instead of writing it:
   random rooms on a grid, joined into a connected graph (a random spanning tree, then a few
   extra edges), with a key always placed somewhere reachable *before* its locked door. Read
   about the "lock and key" dungeon generators described in the procedural content generation
   literature, such as the free textbook *Procedural Content Generation in Games* (Shaker,
   Togelius and Nelson). *First milestone:* a generator plus a checker that proves, by search,
   that every generated world can be won.
4. **Plain-text accounting.** *Lead:* the **double-entry bookkeeping** behind real accounts
   records every transaction as movements between accounts that must sum to zero. The tools
   **Ledger**, **hledger** and **Beancount** keep a whole financial life in a text file. Read
   Beancount's documentation on its language, then *first milestone:* change your tracker so
   each entry moves money between two accounts (`assets:bank` to `expenses:food`), add an
   invariant check that every account balance can be recomputed from the entries, and export
   your data in a format hledger can read.
5. **Automatic categorisation.** *Lead:* turn notes into categories with a learned model:
   start with a hand-written **naive Bayes** classifier (word counts per category, then
   Bayes' rule), trained on the entries you have already categorised. *First milestone:*
   hold out the last 20% of your entries, report the accuracy, and compare with the simple
   keyword rules from the stretch goals.
6. **Tests that write themselves.** *Lead:* use **Hypothesis**'s stateful testing (its
   `RuleBasedStateMachine`) to generate random sequences of commands against your program and
   a simple model, exactly like lesson 4's model-based exercise but with automatic shrinking.
   Then try **mutmut** for mutation testing, and read about **Pynguin**, a research tool from
   the University of Passau that generates unit tests for Python automatically. *First
   milestone:* a mutation score for your core module, and one new test for each surviving
   mutant that matters.
:::

## Reference design

Only look at this once your own design exists: compare the structure, not the details. There
are many good designs, and yours may well be better for your option.

:::solution Show a reference design for all three options
The same layered shape works for all three:

```text
yourpackage/
    __init__.py     docstring, __version__ = "1.0.0"
    __main__.py     argparse options, then main(path, input_fn, print_fn, rng)
    model.py        dataclasses and pure rules           (imports nothing of yours)
    commands.py     handle(state, line) -> reply; one function per command,
                    a dispatch table, help built from docstrings   (imports model)
    storage.py      save(state, path), load(path) -> state; .bad on damage  (imports model)
tests/
    test_model.py  test_commands.py  test_storage.py  test_sessions.py
README.md  SPEC.md  CHANGELOG.md  LICENSE  pyproject.toml
```

**Option A, adventure.** The world file:

```text
{"start": "cottage", "goal": "lantern room",
 "rooms": {
   "cottage": {"description": "Lighthouse keeper's cottage. ...",
               "exits": {"north": "stair", "east": "yard"}, "items": ["matches"]},
   "stair":   {"description": "Spiral stair.", "exits": {"south": "cottage", "up": "lantern room"},
               "needs": {"up": "lit lamp"}, "items": []},
   ...},
 "uses": {"matches": {"with": "lamp", "makes": "lit lamp"}}}
```

`model.py` has `Room` and `World` (rooms by name, `here`, `inventory`, `moves`), and pure
functions `go(world, direction)`, `take(world, item)`, `use(world, item)`, each returning a
reply and changing the world. A puzzle is data (`needs`, `uses`), so `go` contains one general
check, `if needed and needed not in world.inventory`. Saving writes only what changes (the
player's room, the inventory, the items in each room), not the descriptions.

**Option B, budget.** `Entry(day: date, cents: int, category: str, note: str)` and a
`Ledger` holding the entries, in date order, and `budgets: dict[str, int]`. Pure functions:
`parse_amount(text) -> int`, `parse_date(text) -> date`, `month_report(ledger, year, month)
-> list of (category, spent, budget)`, and `format_report(...)`, kept separate so the numbers
can be tested without the layout. Money never touches a float: `parse_amount` splits on the
`.` and builds cents from the two integer parts.

**Option C, flashcards.** A complete, compact reference core follows. All the modules are
shown in one block so that it runs here, separated by banner comments; in your project each
banner starts a separate file. It includes unit, integration and end-to-end tests, and ends
with a short demo session.

```python run
import json, os, random, tempfile
from dataclasses import dataclass, asdict

# ================= flashcards/model.py =================
"""Cards and the Leitner system for deciding when to show them."""
BOXES = 5

@dataclass
class Card:
    front: str
    back: str
    box: int = 1        # Leitner box, 1 (new or forgotten) to 5 (well known)
    due: int = 0        # the session number from which the card is shown again

def interval(box):
    """Return how many sessions to wait before showing a card in this box.

    >>> [interval(b) for b in range(1, 6)]
    [1, 2, 4, 8, 16]
    """
    return 2 ** (box - 1)

def normalise(text):
    """Lower-case text and squash runs of spaces, so answers compare fairly."""
    return " ".join(text.split()).casefold()

def is_correct(card, answer):
    """Return True if answer matches the card's back, ignoring case and spacing."""
    return normalise(answer) == normalise(card.back)

def review(card, correct, session):
    """Move a card up a box if answered correctly, back to box 1 if not."""
    card.box = min(card.box + 1, BOXES) if correct else 1
    card.due = session + interval(card.box)

def due_cards(cards, session):
    """Return the cards due in this session, lowest box first."""
    return sorted((c for c in cards if c.due <= session), key=lambda c: c.box)

# ================= flashcards/storage.py =================
"""Save a deck to a JSON file and load it back."""

def save_deck(session, cards, path):
    """Save atomically: write a temporary file, then replace the old one."""
    data = {"session": session, "cards": [asdict(c) for c in cards]}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)

def load_deck(path, warn=print):
    """Return (session, cards); a missing file is an empty deck, a damaged one is kept as .bad."""
    if not os.path.exists(path):
        return 0, []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data["session"], [Card(**c) for c in data["cards"]]
    except (ValueError, KeyError, TypeError) as e:
        os.replace(path, path + ".bad")
        warn(f"Warning: the deck file was damaged ({type(e).__name__}) and was renamed to .bad.")
        return 0, []

# ================= flashcards/study.py (the core) =================
"""One study session: which card is next, and what to reply to an answer."""

class StudySession:
    def __init__(self, cards, session, rng):
        self.session = session
        self.queue = due_cards(cards, session)
        rng.shuffle(self.queue)
        self.queue.sort(key=lambda c: c.box)       # stable: shuffled within each box
        self.right = self.wrong = 0

    def current(self):
        """Return the card to ask next, or None when the session is over."""
        return self.queue[0] if self.queue else None

    def answer(self, text):
        """Mark the current card and return the reply to show."""
        card = self.queue.pop(0)
        correct = is_correct(card, text)
        review(card, correct, self.session)
        if correct:
            self.right += 1
            return "Correct!"
        self.wrong += 1
        return f"Not quite: the answer is {card.back}."

    def summary(self):
        total = self.right + self.wrong
        return f"Session {self.session}: {self.right} of {total} right."

# ================= flashcards/__main__.py (the shell) =================

def main(path, input_fn=input, print_fn=print, rng=None):
    rng = rng or random.Random()
    session, cards = load_deck(path, warn=print_fn)
    session += 1
    study = StudySession(cards, session, rng)
    if study.current() is None:
        print_fn("Nothing to study today. Well done!")
    while study.current() is not None:
        answer = input_fn(f"{study.current().front}? ")
        if answer.strip() == ":q":
            break
        print_fn(study.answer(answer))
        save_deck(session, cards, path)           # save after every answer
    save_deck(session, cards, path)
    print_fn(study.summary())

# ================= tests =================
def run_session(path, lines, seed=0):
    printed, feed = [], iter(lines)
    main(path, input_fn=lambda prompt="": next(feed), print_fn=printed.append,
         rng=random.Random(seed))
    return printed

def test_review_moves_boxes():
    c = Card("hola", "hello")
    review(c, True, session=1)
    assert (c.box, c.due) == (2, 3)
    review(c, False, session=3)
    assert (c.box, c.due) == (1, 4)

def test_answers_ignore_case_and_spaces():
    assert is_correct(Card("gato", "the cat"), "  The   CAT ")
    assert not is_correct(Card("gato", "the cat"), "cat")

def test_round_trip_and_damaged_file():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "deck.json")
        cards = [Card('say "hi"', "décir, ¡hola!", 3, 7)]
        save_deck(4, cards, path)
        assert load_deck(path) == (4, cards)
        with open(path, "w") as f:
            f.write("{oops")
        warnings = []
        assert load_deck(path, warn=warnings.append) == (0, [])
        assert os.path.exists(path + ".bad") and len(warnings) == 1

def test_two_sessions_end_to_end():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "deck.json")
        save_deck(0, [Card("perro", "dog"), Card("gato", "cat")], path)
        plan = [(["dog", "dog"], "Session 1: 1 of 2 right."),   # one right, one wrong
                (["cat"], "Session 2: 1 of 1 right."),          # only the missed card is due
                (["dog"], "Session 3: 1 of 1 right."),          # box 2 waits 2 sessions
                (["cat"], "Session 4: 1 of 1 right."),
                ([], "Session 5: 0 of 0 right.")]               # nothing due
        for answers, last_line in plan:
            out = run_session(path, answers)
            assert out[-1] == last_line, out
        assert out[0] == "Nothing to study today. Well done!", out

for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
        print("PASS", name)

with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "deck.json")
    save_deck(0, [Card("perro", "dog"), Card("gato", "cat"), Card("casa", "house")], path)
    my_answers = {"perro": "dog", "gato": "  CAT ", "casa": "home"}
    def show_input(prompt=""):
        answer = my_answers[prompt.rstrip("? ")]      # answer whichever card is asked
        print(prompt + answer)
        return answer
    main(path, input_fn=show_input, rng=random.Random(1))
```

How it fits together:

* `model` holds the rules: Leitner boxes as a pure `review` function and `interval` with a
  doctest. It knows nothing about files or the keyboard.
* `storage` saves the session number with the cards, writes atomically with `os.replace`,
  and keeps a damaged file as `.bad`.
* `StudySession` is the core of the `study` command: it decides which card comes next and
  what to reply, but never asks or prints. That is why the end-to-end test can play five
  sessions in a few milliseconds, with a seeded random generator making the order
  repeatable.
* `main` is the only code that talks to the user, and it is a dozen lines. Its replies are
  plainer than the sample session at the top of this page; reporting the box movement is a
  one-line change to `StudySession.answer`. The `add`,
  `list`, `edit`, `remove` and `stats` commands (left for you) belong in a `commands` module
  with a dispatch table, exactly as in the to-do program.
:::
