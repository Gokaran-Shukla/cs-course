---
title: "Build your own: Beginner projects"
lead: "You can now write real programs with loops, functions, files, classes and tests, so it's time to build something that is unmistakably yours."
---

Level 1 gave you the full toolkit of a working programmer in miniature: control flow,
functions, collections, files, classes, a first taste of proof and of algorithm efficiency,
Git, pytest and pandas. Each module ended with a set project. Now you choose. This page gives
you ideas and leads, but the decisions, and the credit, are yours.

## Why build your own

At this level a project of your own does three things that exercises cannot. It makes you
**design**: decide what the program should do before you know how. It makes you **combine**:
a flashcard app needs classes *and* files *and* dates *and* tests. And it makes you
**finish**: the last 20% of a project (error messages, edge cases, the README) teaches more
than the first 80%.

**How to choose.** Use the method from *From idea to specification*: write down three ideas,
then for each one ask "would I use this?", "can I describe the first version in two
sentences?" and "do I know at least 70% of what I need?". Pick the one with the most yeses.
The other 30% is what you are about to learn.

**How to scope it.** Write a one-page specification with three lists: **Must** (the smallest
version you would be proud to show), **Should** (what makes it good) and **Could** (dreams).
Build all of Must before you touch Should. Most projects that fail, fail because they
started with Could.

**How to finish.** Work in small steps, as in *Building in small steps*: one feature, one
test, one Git commit. Never leave the program broken at the end of a session. Set a deadline,
two to four weeks for most ideas below, and when you reach it, ship what you have.

**How to show it.** A GitHub repository with a clear README, tests that pass, and a short
write-up of what you learned. The *Show your work* section below gives a checklist.

:::note What "done" means at this level
Your project is done when:

1. it does everything on your **Must** list, and handles bad input with a clear message
   instead of a crash;
2. it is split into functions (and classes where they help), none longer than about 30 lines;
3. it has automated tests with pytest covering the core logic, and they all pass;
4. it lives in a Git repository with a sensible history and a README with a usage example;
5. somebody else has used it, and you fixed at least one thing they found.
:::

## Project ideas

### 1. A Wordle assistant

Load a list of five-letter words, let the user type each guess and the colours they got
back, and show which words are still possible. Then go further: suggest the guess that
eliminates the most candidates on average.

**What you'll practise:** *Collections: lists, tuples, dictionaries and sets*; *Strings, files
and errors*; *Functions*; *Algorithmic thinking and efficiency*.

**Leads**

- **First step:** write a function `feedback(guess, answer)` that returns a pattern such as
  `"GY..G"` (green, yellow, grey), and test it with pytest on at least ten hand-checked cases.
- **Milestones:**
    1. Filter the word list using one guess and its feedback.
    2. An interactive loop for a whole game.
    3. A "best next guess" that, for each candidate guess, groups the remaining answers by the
       feedback they would give and prefers guesses that split them into many small groups.
    4. Measure: run your assistant against every possible answer and report the average
       number of guesses.
- **The hard part:** repeated letters. If the answer is `ROBOT` and the guess is `BOOKS`,
  which `O` is green and which is yellow? Mark greens first, then count the letters left over
  for yellows. Write tests for every repeated-letter case you can think of before you code it.
- **Tools:** Python, `collections.Counter`, pytest, any public list of five-letter English words.
- **Read:** the 3Blue1Brown video *Solving Wordle using information theory*; Aditya
  Bhargava, *Grokking Algorithms*.

**Stretch goals:** a "hard mode" solver; compare your best-guess strategy with a random one
and plot the distribution of game lengths.

### 2. Conway's Game of Life

A grid of cells, each alive or dead, evolves by four simple rules, and from them come
gliders, oscillators and even patterns that build other patterns. Build the simulation,
display it, and load famous patterns from files.

**What you'll practise:** *Making decisions and repeating: control flow* (nested loops);
*Functions*; *Collections* (lists of lists, sets); *Working with data* (plotting).

**Leads**

- **First step:** represent a 10×10 grid as a list of lists of `0` and `1`, and write
  `count_neighbours(grid, row, col)`.
- **Milestones:**
    1. One correct step of the rules, checked against a "blinker" (three cells in a row that
       flip between horizontal and vertical).
    2. Print many generations in the terminal, or show them with matplotlib's `imshow`.
    3. Read starting patterns from a text file where `#` is alive and `.` is dead.
    4. Switch to storing only the live cells in a `set` of `(row, col)` tuples, so the world
       can be unbounded, and compare the speed of the two versions.
- **The hard part:** updating the grid while you are still reading it. Every cell must see
  the *old* generation, so build a new grid and swap at the end. If your glider falls apart,
  this is almost certainly the bug.
- **Tools:** Python, matplotlib (`FuncAnimation` for animation), pytest.
- **Read:** Martin Gardner's October 1970 *Mathematical Games* column in *Scientific
  American*, which introduced Life to the world; the LifeWiki pattern collection.

**Stretch goals:** detect when a pattern becomes stable or repeats; the Gosper glider gun;
other rule sets such as HighLife.

### 3. Maze generator and solver

Generate random mazes, print or plot them, and solve them, showing the path. You will meet
your first **graph** without needing the word yet: every cell is a node and every open
wall is an edge.

**What you'll practise:** *Functions* (recursion); *Collections* (sets, dictionaries);
*Objects and classes*; *Working with data* (plotting).

**Leads**

- **First step:** design how to store a maze. A good choice: a dictionary from each cell
  `(r, c)` to the set of neighbouring cells you can walk to.
- **Milestones:**
    1. Print a hand-made 3×3 maze as text art.
    2. Generate mazes with the **recursive backtracker**: start anywhere, walk to a random
       unvisited neighbour, knock down the wall, and back up when you are stuck.
    3. Solve with recursion: from a cell, try each open neighbour you have not visited.
    4. Draw maze and solution with matplotlib.
- **The hard part:** recursion depth. Python stops recursion after about 1,000 calls, so a
  50×50 maze can crash. Find out why, then rewrite the generator with an explicit stack
  (a list you `append` to and `pop` from).
- **Tools:** Python, `random`, matplotlib, pytest (test that every cell is reachable).
- **Read:** Jamis Buck, *Mazes for Programmers*.

**Stretch goals:** other algorithms (Kruskal's, Wilson's) and how their mazes *look*
different; find the shortest path with breadth-first search, ahead of Level 2.

### 4. A flashcard app with spaced repetition

Memory research shows that reviewing just before you would forget is far more efficient
than cramming. Build a flashcard app that schedules each card's next review based on how
well you knew it, and saves everything between sessions.

**What you'll practise:** *Objects and classes* (dataclasses); *Strings, files and errors*
(JSON); *Capstone: building a complete program*; *Tools of the trade* (pytest, Git).

**Leads**

- **First step:** a `Card` dataclass with `front`, `back`, `box` and `due` fields, and a
  function that saves a list of cards to JSON and loads it back.
- **Milestones:**
    1. The **Leitner system**: five boxes; a correct answer moves a card up a box (reviewed
       less often), a wrong answer sends it back to box 1.
    2. Store due dates with the `datetime` module and only show cards that are due.
    3. Import a deck from a CSV file.
    4. Statistics: cards learned, accuracy per day, a plot of reviews over time.
- **The hard part:** testing code that depends on *today's date*. Pass `today` into your
  functions as a parameter instead of calling `date.today()` inside them; then your tests can
  pretend it is any day they like.
- **Tools:** Python, `dataclasses`, `json`, `csv`, `datetime`, pytest.
- **Read:** descriptions of the Leitner box system and of Piotr Woźniak's SM-2 algorithm
  (the basis of SuperMemo and Anki).

**Stretch goals:** implement SM-2 and compare it with Leitner on your own study data; a
simple graphical interface with `tkinter`.

### 5. A Markov-chain text generator

Feed in a book; out comes new text that sounds eerily like it. A **Markov chain** model
records, for each word, which words followed it and how often, then generates text by
repeatedly choosing a likely next word. It is the great-great-grandparent of today's
language models.

**What you'll practise:** *Collections* (dictionaries of lists or Counters); *Strings, files
and errors*; *Functions*.

**Leads**

- **First step:** pick a public-domain book from Project Gutenberg as a text file and count
  its words with a dictionary.
- **Milestones:**
    1. Build `next_words`: a dictionary from each word to a Counter of the words that follow it.
    2. Generate 50 words by starting from a random word and choosing each next word with
       `random.choices`, weighted by the counts.
    3. Use pairs of words as the key (an order-2 model) and compare how readable it is.
    4. Train on two authors and see whether a friend can tell which generated text is which.
- **The hard part:** punctuation and capitals. Decide whether "the", "The" and "the," are
  the same word. Write a cleaning function, test it, and keep full stops as their own tokens
  so your sentences can end.
- **Tools:** Python, `collections.Counter`, `random`, Project Gutenberg texts.
- **Read:** Claude Shannon's 1948 paper *A Mathematical Theory of Communication*, which
  generates English this way in its early pages; Allen Downey, *Think Python* (the Markov
  analysis case study).

**Stretch goals:** a character-level model; measure how many generated 5-word phrases
appear word for word in the original book (this is the problem of **memorisation**).

### 6. Your own budget analyser

Most banks let you download your transactions as a CSV file. Build a tool that loads the
file, assigns each transaction to a category by rules you write, and produces a monthly
report with plots: where does your money actually go?

**What you'll practise:** *Working with data* (pandas, cleaning, grouping, plotting);
*Strings, files and errors* (CSV); *Functions*.

**Leads**

- **First step:** make a **fake** CSV of 30 transactions with the same columns as your bank's
  export, and develop with that. Your real data never goes into Git.
- **Milestones:**
    1. Load and clean: parse dates, turn amounts into numbers, handle the bank's odd formats.
    2. Categorise with keyword rules stored in a JSON file ("SUPERMARKET" → groceries).
    3. A monthly table of spending by category with `groupby`.
    4. Two clear plots and a short text summary ("You spent 18% more on eating out than last month").
- **The hard part:** messy real-world data, such as refunds, transfers between your own
  accounts and descriptions that change. List every oddity in your README; reporting what you
  could not clean is part of honest analysis.
- **Tools:** pandas, matplotlib, a `.gitignore` file that excludes your real CSV.
- **Read:** Wes McKinney, *Python for Data Analysis*.

**Stretch goals:** a budget per category with warnings; detect recurring payments
automatically.

### 7. The great sorting race

Implement selection sort, insertion sort and a sort of your own invention, then time them,
count their comparisons, and animate them as bars swapping places. Make the difference
between $O(n^2)$ and $O(n \log n)$ something you can *see*.

**What you'll practise:** *Algorithmic thinking and efficiency* (measuring running time,
Big-O, searching and sorting); *Working with data* (plotting); *Tools of the trade* (pytest).

**Leads**

- **First step:** write the sorts and a pytest test that compares each against Python's
  `sorted` on 1,000 random lists, including empty lists and lists with repeats.
- **Milestones:**
    1. Count comparisons and swaps, not just time.
    2. Time each sort for sizes 100 to 10,000 and plot on a log-log scale; the slope tells you
       the exponent.
    3. Try inputs that are random, already sorted, reversed and "nearly sorted". Insertion sort
       will surprise you.
    4. An animation of each sort with matplotlib.
- **The hard part:** fair timing. Run each measurement several times and take the minimum,
  use `time.perf_counter`, and never time the creation of the random list along with the sort.
- **Tools:** Python, `time.perf_counter` or `timeit`, matplotlib, pytest.
- **Read:** Aditya Bhargava, *Grokking Algorithms*; the *Big-O notation* lesson.

**Stretch goals:** merge sort (a preview of Level 2); compare with Python's built-in sort,
which uses an algorithm called Timsort, and find out why it is so fast on nearly sorted data.

### 8. A conjecture explorer

Mathematicians test ideas on examples before they try to prove them. Build a small
laboratory that tests number-theory statements on thousands of cases, hunts for
counterexamples, and plots patterns. Then prove the ones you can.

**What you'll practise:** *Mathematical thinking* (direct proof, counterexamples, induction);
*Functions*; *Working with data* (plotting).

**Leads**

- **First step:** write `is_prime(n)` and test the claim "$n^2 + n + 41$ is prime for every
  $n \ge 0$". Find the first counterexample.
- **Milestones:**
    1. Check Goldbach's conjecture (every even number above 2 is the sum of two primes) up to
       100,000, and plot how many ways each number can be written that way.
    2. Plot the number of Collatz steps for every start up to 100,000.
    3. Find a statement your explorer *supports* and prove it by induction (for example, a
       formula for the sum of the first $n$ odd numbers).
    4. Write up one conjecture, your evidence and your proof or counterexample.
- **The hard part:** speed. Checking primes one by one is slow; build a **sieve of
  Eratosthenes** once and reuse it.
- **Tools:** Python, matplotlib, pytest.
- **Read:** Daniel Velleman, *How to Prove It*; Richard Hammack, *Book of Proof*; the
  problems on Project Euler.

**Stretch goals:** perfect numbers and why they are linked to Mersenne primes; record your
experiments in a Jupyter notebook.

### 9. A text adventure engine

Not a text adventure: an *engine* for them. The rooms, items, exits and puzzles live in a
JSON file, and your Python program reads any such file and runs the game. Then write two
games for it.

**What you'll practise:** *Objects and classes* (composition, special methods);
*Strings, files and errors* (JSON, raising your own errors); *Capstone: building a complete
program* (modules and packages).

**Leads**

- **First step:** design the JSON format for a two-room world with one item, on paper.
- **Milestones:**
    1. `Room`, `Item` and `Player` classes, loaded from the JSON file.
    2. A command parser for `go north`, `take lamp`, `inventory`, `look`.
    3. Locked doors and keys, described in the data, not in code.
    4. Save and load a game in progress.
- **The hard part:** validating the world file. What if an exit points to a room that does
  not exist? Write a checker that raises a clear, custom exception naming the bad room
  *before* the game starts.
- **Tools:** Python, `json`, `dataclasses`, pytest.
- **Read:** the history of *Colossal Cave Adventure* by Will Crowther and Don Woods, and of
  *Zork*.

**Stretch goals:** non-player characters who move; a map drawn automatically from the
world file.

### 10. A data story from public data

Choose a question you care about (Is your city getting hotter? Which countries' life
expectancy improved fastest? Which bus routes are most crowded?), find a public dataset that
can answer it, and write a short, honest report with three to five plots.

**What you'll practise:** *Working with data* (all of it); *Strings, files and errors*;
*Mathematical thinking* (careful claims).

**Leads**

- **First step:** write your question as one sentence, then find a dataset. Good sources:
  Our World in Data, Gapminder, NASA's GISTEMP temperature record, your city's or country's
  open-data portal, and Kaggle.
- **Milestones:**
    1. Load the data and describe it: rows, columns, missing values, odd values.
    2. Clean it and save the cleaning steps as a script, so anyone can repeat them.
    3. Three to five plots, each with a title, axis labels and units, and a one-sentence takeaway.
    4. A one-page report: question, data, method, findings, limitations.
- **The hard part:** not fooling yourself. Correlation is not causation, averages hide
  spread, and a y-axis that does not start at zero can mislead. Write a "limitations"
  paragraph as carefully as the findings.
- **Tools:** pandas, matplotlib, Jupyter.
- **Read:** Cole Nussbaumer Knaflic, *Storytelling with Data*; Edward Tufte, *The Visual
  Display of Quantitative Information*.

**Stretch goals:** a second dataset joined to the first; a short slide deck of your findings.

### 11. A command-line habit tracker, built like a professional

Record habits ("read 20 pages", "walk") from the terminal, see your streaks, and get a
weekly summary. The *idea* is simple on purpose: the real goal is to build it the way
professionals do, with a clean package, a command-line interface, thorough tests and a tidy
Git history.

**What you'll practise:** *Tools of the trade* (the shell, Git, GitHub, pytest, debugger);
*Capstone: building a complete program*; *Objects and classes*; *Strings, files and errors*.

**Leads**

- **First step:** create the repository, a `README.md`, a `tests/` folder and one failing
  test, and commit before writing any real code.
- **Milestones:**
    1. Commands: `habit add`, `habit done`, `habit list`, built with `argparse`.
    2. Storage in a JSON file, with an exception and a friendly message if the file is damaged.
    3. Streak calculation, with tests for gaps, leap years and the turn of the year.
    4. At least 25 tests, all passing, and a commit history where every commit does one thing.
- **The hard part:** streaks across month and year boundaries. Use `datetime.date`
  arithmetic, never your own day counting, and write the tests first.
- **Tools:** Python, `argparse`, `json`, `datetime`, pytest, Git, GitHub.
- **Read:** David Thomas and Andrew Hunt, *The Pragmatic Programmer*; Scott Chacon and Ben
  Straub, *Pro Git*.

**Stretch goals:** run the tests automatically on every push with GitHub Actions; a
`pyproject.toml` so the tracker installs with `pip install .`.

### 12. A cipher breaker

Encrypt messages with the Caesar and Vigenère ciphers, then break them without the key,
using **frequency analysis**: in English, `E` is the most common letter, and a long enough
ciphertext cannot hide that.

**What you'll practise:** *Strings, files and errors*; *Collections* (dictionaries,
Counters); *Functions*; *Working with data* (plotting letter frequencies).

**Leads**

- **First step:** a tested `caesar(text, shift)` that leaves spaces and punctuation alone.
- **Milestones:**
    1. Break Caesar automatically: try all 26 shifts and score each result by how close its
       letter frequencies are to English (a **chi-squared** score is a good choice).
    2. Vigenère encryption and decryption with a keyword.
    3. Find the Vigenère key length (look up the **index of coincidence** or the Kasiski
       examination), then break each column as a Caesar cipher.
    4. Test your breaker on texts of different lengths and plot how often it succeeds.
- **The hard part:** finding the key length. Try every length from 1 to 20 and print your
  score for each; the right one (and its multiples) should stand out.
- **Tools:** Python, `collections.Counter`, matplotlib, a long English text for reference
  frequencies.
- **Read:** Simon Singh, *The Code Book*.

**Stretch goals:** a substitution-cipher breaker that uses common letter pairs; a short
essay on why the one-time pad cannot be broken this way.

## Frontier directions

Level 1 ideas reach further than you might think. Each direction below is an active area
where professionals and researchers are working today, and each one has a doorway you can
walk through with what you already know.

### The Collatz conjecture

**The question.** Start with any positive whole number. If it is even, halve it; if odd,
triple it and add one. Repeat. Does every starting number eventually reach 1? Nobody knows.

**Why it matters.** It is a tiny program whose behaviour nobody can predict, which makes it a
perfect example of how hard it can be to reason about even simple code. Computers have
checked every starting number up to beyond 10²⁰, and in 2019 Terence Tao proved that almost
all starting numbers reach values that are almost bounded, but the full conjecture is open.

**A first experiment.** Find which starting number below one million takes the most steps to
reach 1, and plot the step counts. Which features of the plot surprise you?

**Leads.** Jeffrey Lagarias's edited volume *The Ultimate Challenge: The 3x+1 Problem*;
Terence Tao's 2019 paper *Almost all orbits of the Collatz map attain almost bounded values*.

### Primes and the safety of the internet

**The question.** How are the prime numbers spread out? Are there infinitely many **twin
primes**, pairs like 11 and 13 that differ by 2?

**Why it matters.** Public-key cryptography, which protects every online payment, depends on
facts about primes, such as how hard it is to factor a product of two large ones. In 2013
Yitang Zhang proved that there are infinitely many pairs of primes less than 70 million
apart; a large online collaboration (Polymath) and James Maynard's work brought that gap down
to 246. Getting it to 2 is open.

**A first experiment.** With your sieve, count twin primes below 10⁶ and 10⁷ and compare
with the prediction of the Hardy–Littlewood conjecture (look up its formula).

**Leads.** Marcus du Sautoy, *The Music of the Primes*; the Polymath8 project on bounded gaps
between primes. In this course: *Discrete mathematics* and *Cryptography*.

### From Markov chains to language models

**The question.** How do modern **language models** produce fluent text, and what are they
actually learning?

**Why it matters.** Your Markov generator predicts the next word from the last one or two.
Today's large language models do the same job, predicting the next piece of text, but look
back over thousands of words using a design called the **transformer**. Understanding what
happens inside them is one of the most important open problems in AI.

**A first experiment.** For your Markov model, measure how often the most likely next word
is the one the book actually used. Plot this accuracy for order 1, 2 and 3 models. Why does
it go up and then the text get *less* original?

**Leads.** Shannon's 1948 paper; *Attention Is All You Need* by Vaswani and colleagues
(2017), which introduced the transformer; in this course, *Transformers and large
language models* at Level 4.

### P versus NP

**The question.** If a solution to a problem is easy to *check*, is it always easy to *find*?
This is the **P versus NP** question, and there is a million-dollar prize from the Clay
Mathematics Institute for answering it.

**Why it matters.** Scheduling, route planning, protein design and breaking codes all hide
problems of this kind. If P = NP, much of modern cryptography would collapse; most
researchers believe P ≠ NP, but no one can prove it.

**A first experiment.** Write a brute-force solver for **subset sum**: given a list of
numbers, is there a subset that adds up to a target? Time it for lists of 10, 15, 20 and 25
numbers and plot the times. Then write a function that *checks* a proposed subset, and time
that. Compare the two curves.

**Leads.** Lance Fortnow, *The Golden Ticket: P, NP, and the Search for the Impossible*. In
this course: *Computability and complexity* at Level 3.

### Reading the climate record

**The question.** How much has the world warmed, how fast, and how much more will it warm
for each doubling of carbon dioxide (the **climate sensitivity**)?

**Why it matters.** The latest IPCC assessment narrowed the likely range of climate
sensitivity to about 2.5 to 4 °C, but the uncertainty that remains still matters enormously
for planning. Much of climate science is careful data analysis of exactly the kind you
learned in *Working with data*.

**A first experiment.** Load a global temperature record (NASA's GISTEMP or the UK's
HadCRUT) with pandas, compute the average of each decade, and fit a straight line to the
last 50 years with `numpy.polyfit`. How many degrees per decade do you get?

**Leads.** The IPCC Sixth Assessment Report, *Summary for Policymakers*; the Berkeley Earth,
GISTEMP and HadCRUT datasets; Our World in Data's climate pages.

### Keeping open-source software alive

**The question.** Much of the world's software rests on libraries maintained by a handful of
unpaid volunteers. How do we keep it secure and sustainable?

**Why it matters.** In 2024 a backdoor was discovered in xz Utils, a compression library
present in many Linux systems, planted by someone who had spent years gaining the
maintainers' trust. It was caught almost by chance. Security, funding and community health of
open source are now serious research and policy topics.

**A first experiment.** Choose a Python library you used in Level 1. Read its issue tracker,
find an issue labelled "good first issue", and try to reproduce the bug on your own computer.
Write down every step; that is how contributors start.

**Leads.** Nadia Eghbal, *Working in Public: The Making and Maintenance of Open Source
Software*; Karl Fogel, *Producing Open Source Software*. In this course: *Large-scale
software engineering* at Level 3.

### Programming for biology

**The question.** How do we find genes, compare species and trace diseases using the billions
of letters of DNA that sequencing machines produce every day?

**Why it matters.** **Bioinformatics** turned biology into a data science. Tracking virus
variants during the COVID-19 pandemic relied on algorithms that compare sequences quickly.

**A first experiment.** Write functions that count the letters in a DNA string, compute its
GC content (the fraction of G and C) and produce its **reverse complement** (reverse it and
swap A↔T and C↔G). Test them, then solve the first ten problems on the Rosalind site.

**Leads.** Phillip Compeau and Pavel Pevzner, *Bioinformatics Algorithms: An Active Learning
Approach*; the Rosalind problem collection; NCBI's GenBank database.

## Show your work

You now have Git and GitHub, so use them properly. A clean repository is the portfolio that
gets you into a course, an internship or a research group.

**The repository.** Each project in its own repository, with this layout:

```text
habit-tracker/
├── README.md          what it is, how to install and run it, an example session
├── LICENSE            MIT is a good default for small projects
├── .gitignore         keep private data and clutter out of Git
├── habit/             your package (the code)
├── tests/             pytest tests
└── examples/          sample input files, never your real data
```

**The README.** Answer, in this order: what is it (one sentence), why it exists, how to
install it, how to use it (a copy-pasteable example and its output), how to run the tests,
what you learned, and what you would do next. Add a screenshot or a plot if it has one.

**The history.** Commit small, working steps with messages that say *why*: "Handle leap
years in streak count", not "fix". Your history is a record of your thinking.

**The write-up.** Write 500 to 1,000 words on one thing that was hard and how you solved it:
the repeated-letter rule in Wordle, the recursion limit in your maze, the messy bank data. Put
it in the repository as `NOTES.md`, or on a blog. Explaining a problem clearly is a skill
researchers and engineers are judged on every day.

**Share it.** Show it to a friend, a class or an online community for beginners, and ask for
one piece of feedback. Then act on it, and say so in your README.

:::challenge Capstone challenge: Your personal learning assistant
Build a complete, tested, documented application that helps you learn: a **study assistant**
that combines several Level 1 projects into one coherent tool.

It should:

1. manage flashcard decks with spaced repetition (classes, JSON storage, dates);
2. import decks from CSV, and refuse bad files with clear, specific error messages;
3. log every study session and produce a weekly report with at least two plots made with
   pandas and matplotlib;
4. include a "quiz me on algorithms" mode that times your answers and uses binary search
   somewhere sensible (for example, to find a card by its date in a sorted history);
5. come with at least 40 pytest tests, a README with an example session, and a Git history of
   at least 30 meaningful commits.

Then use it yourself for two weeks to learn something real, such as the vocabulary of a new
language or the lesson titles of Level 2. Finish with a short report: what the data says
about how you learned, what you changed in the program after using it, and what you would
build next. A tool you built and then actually used is the best proof that you are a
programmer.
:::
